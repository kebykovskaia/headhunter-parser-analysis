"""Сбор вакансий через HTML hh.ru (HH-Lux-InitialState) с обходом защиты."""

from __future__ import annotations

import html
import json
import logging
import random
import re
import time
from dataclasses import dataclass
from typing import Any

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

HH_SEARCH_URL = "https://hh.ru/search/vacancy"
HH_VACANCY_URL = "https://hh.ru/vacancy/{vacancy_id}"
MAX_PAGES_PER_SEARCH = 100

# Маппинг кодов опыта hh.ru → человекочитаемый вид
_EXPERIENCE_MAP = {
    "noExperience": "Нет опыта",
    "between1And3": "От 1 года до 3 лет",
    "between3And6": "От 3 до 6 лет",
    "moreThan6": "Более 6 лет",
}


@dataclass
class FetcherConfig:
    """Конфигурация сборщика."""

    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
    timeout: float = 20.0
    delay_min: float = 6.0
    delay_max: float = 12.0
    max_pages: int = 12
    max_vacancies: int = 100
    items_per_page: int = 50
    fetch_description: bool = True
    proxies: list[str] | None = None


class HHFetcher:
    """Парсер вакансий через HTML hh.ru."""

    def __init__(self, config: FetcherConfig | None = None):
        self.config = config or FetcherConfig()
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.config.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
            }
        )

    def _get_proxy(self) -> dict[str, str] | None:
        if not self.config.proxies:
            return None
        proxy_url = random.choice(self.config.proxies)
        return {"http": proxy_url, "https": proxy_url}

    def _random_delay(self, multiplier: float = 1.0):
        delay = random.uniform(self.config.delay_min, self.config.delay_max) * multiplier
        time.sleep(delay)

    def _fetch_vacancy_details(self, vacancy_url: str) -> dict[str, Any]:
        """Получить описание И навыки со страницы полной вакансии.

        Возвращает:
            {"description": str|None, "key_skills": List[str]}
        """
        result: dict[str, Any] = {"description": None, "key_skills": []}

        if not vacancy_url:
            return result

        proxies = self._get_proxy()
        try:
            response = self.session.get(vacancy_url, timeout=self.config.timeout, proxies=proxies)
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            logger.warning("Ошибка при загрузке страницы %s: %s", vacancy_url, e)
            return result

        html = response.text

        # Описание
        soup = BeautifulSoup(html, "html.parser")
        desc_block = soup.find(attrs={"data-qa": "vacancy-description"})
        if desc_block:
            result["description"] = desc_block.decode_contents()
        else:
            fallback = soup.find("div", class_=re.compile(r"vacancy-description", re.I))
            if fallback:
                result["description"] = fallback.decode_contents()

        # Навыки
        result["key_skills"] = self._extract_skills_from_html(html)

        return result

    @staticmethod
    def _extract_skills_from_html(html: str) -> list[str]:
        """Извлечь ключевые навыки со страницы полной вакансии.

        Использует два источника:
        1. HH-Lux-InitialState (JSON внутри <template>)
        2. HTML-селектор li[data-qa='skills-element'] (fallback)
        """
        skills: list[str] = []
        soup = BeautifulSoup(html, "html.parser")

        # Источник 1: HH-Lux-InitialState
        template_tag = soup.find("template", id="HH-Lux-InitialState")
        if template_tag and template_tag.text:
            try:
                import html as html_module

                data = json.loads(html_module.unescape(template_tag.text))
                vacancy_data = data.get("vacancyFull", {}).get("vacancy", {})
                raw_skills = vacancy_data.get("keySkills") or []
                if isinstance(raw_skills, list):
                    for s in raw_skills:
                        if isinstance(s, str) and s:
                            skills.append(s)
                        elif isinstance(s, dict):
                            name = s.get("name", "")
                            if name:
                                skills.append(name)
            except Exception:
                pass

        # Если нашли в JSON — возвращаем
        if skills:
            return skills

        # Источник 2: HTML-селектор li[data-qa='skills-element']
        for li in soup.select("li[data-qa='skills-element']"):
            # Текст может быть вложен в div с классом magritte-tag__label
            label = li.select_one("[class*='tag__label']")
            text = label.get_text(strip=True) if label else li.get_text(" ", strip=True)
            if text and len(text) < 100:  # фильтр мусора
                skills.append(text)

        return skills

    def _parse_search_page(self, html_text: str) -> list[dict[str, Any]]:
        """Парсинг страницы поиска через HH-Lux-InitialState."""
        soup = BeautifulSoup(html_text, "html.parser")
        template_tag = soup.find("template", id="HH-Lux-InitialState")

        if not template_tag:
            logger.warning("Тег <template> не найден — возможно, капча или блокировка")
            return []

        try:
            data = json.loads(html.unescape(template_tag.text))
        except Exception as e:
            logger.error("Ошибка парсинга JSON: %s", e)
            return []

        vacancy_results = data.get("vacancySearchResult", {}).get("vacancies", [])
        if not vacancy_results:
            logger.info("Вакансий на странице не найдено")
            return []

        return vacancy_results

    # ===== УСТОЙЧИВОЕ ИЗВЛЕЧЕНИЕ ПОЛЕЙ =====
    @staticmethod
    def _extract_vacancy_from_search(item: dict[str, Any]) -> dict[str, Any]:
        """Извлечь поля вакансии из элемента поиска.

        Устойчив к разным форматам полей: словарь, строка, None.
        """
        vacancy_id = str(item.get("vacancyId") or item.get("id") or "")

        # Название
        name = item.get("name") or ""
        if not isinstance(name, str):
            name = str(name)

        # Компания — может быть строкой или словарём
        company = item.get("company")
        if isinstance(company, dict):
            employer = company.get("name", "") or company.get("visibleName", "")
        elif isinstance(company, str):
            employer = company
        else:
            employer = ""

        # Ссылки
        links = item.get("links") or {}
        if isinstance(links, str):
            links = {}
        vacancy_url = links.get("desktop", "") if isinstance(links, dict) else ""

        # Зарплата
        compensation = item.get("compensation")
        salary_from = salary_to = None
        if isinstance(compensation, dict):
            salary_from = compensation.get("from")
            salary_to = compensation.get("to")
        elif isinstance(compensation, str):
            m = re.search(r"от\s*([\d\s]+)\s*до\s*([\d\s]+)", compensation)
            if m:
                salary_from = int(re.sub(r"\D", "", m.group(1)))
                salary_to = int(re.sub(r"\D", "", m.group(2)))

        # Регион
        area_obj = item.get("area")
        if isinstance(area_obj, dict):
            area_name = area_obj.get("name")
        elif isinstance(area_obj, str):
            area_name = area_obj
        else:
            area_name = None

        # Опыт
        work_experience = item.get("workExperience")
        if isinstance(work_experience, dict):
            experience = work_experience.get("name") or _EXPERIENCE_MAP.get(
                work_experience.get("id"), work_experience.get("id")
            )
        elif isinstance(work_experience, str):
            experience = _EXPERIENCE_MAP.get(work_experience, work_experience)
        else:
            experience = None

        # Навыки
        key_skills_raw = item.get("keySkills") or []
        skills: list[str] = []
        if isinstance(key_skills_raw, list):
            for s in key_skills_raw:
                if isinstance(s, dict):
                    skills.append(s.get("name", ""))
                elif isinstance(s, str):
                    skills.append(s)
        skills = [s for s in skills if s]

        return {
            "id": vacancy_id,
            "name": name,
            "employer": employer,
            "url": vacancy_url,
            "salary": {"from": salary_from, "to": salary_to},
            "area": {"name": area_name},
            "experience": {"name": experience},
            "key_skills": [{"name": s} for s in skills],
            "description": None,
        }

    # ===== ПУБЛИЧНЫЙ МЕТОД ПОИСКА =====
    def search(self, query: str, *, area: int = 1) -> list[dict[str, Any]]:
        """Поиск вакансий с пагинацией."""
        all_vacancies: list[dict[str, Any]] = []
        base_url = HH_SEARCH_URL

        for page in range(self.config.max_pages):
            if len(all_vacancies) >= self.config.max_vacancies:
                logger.info("Достигнут лимит %d вакансий", self.config.max_vacancies)
                break

            params = {
                "text": query,
                "area": area,
                "page": page,
                "items_on_page": self.config.items_per_page,
            }

            logger.info("=== Страница поиска %d/%d ===", page + 1, self.config.max_pages)

            proxies = self._get_proxy()
            try:
                response = self.session.get(
                    base_url, params=params, timeout=self.config.timeout, proxies=proxies
                )
                response.raise_for_status()
            except requests.exceptions.RequestException as e:
                logger.error("Ошибка при запросе страницы поиска: %s", e)
                self._random_delay(multiplier=2.0)
                continue

            items = self._parse_search_page(response.text)
            if not items:
                logger.info("Вакансий на странице не найдено — останавливаемся")
                break

            logger.info("Найдено %d вакансий на странице", len(items))

            for idx, item in enumerate(items, start=1):
                if len(all_vacancies) >= self.config.max_vacancies:
                    break

                try:
                    vacancy = self._extract_vacancy_from_search(item)

                    if self.config.fetch_description and vacancy["url"]:
                        logger.info(
                            "  [%d/%d] Загрузка: %s...",
                            idx,
                            len(items),
                            vacancy["name"][:60],
                        )
                        details = self._fetch_vacancy_details(vacancy["url"])
                        vacancy["description"] = details.get("description")
                        vacancy["key_skills"] = [{"name": s} for s in details.get("key_skills", [])]
                        self._random_delay()

                    all_vacancies.append(vacancy)

                except Exception as e:
                    logger.warning("Ошибка обработки вакансии: %s", e)
                    continue

            if len(all_vacancies) < self.config.max_vacancies:
                self._random_delay(multiplier=2.0)

        logger.info("Всего собрано вакансий: %d", len(all_vacancies))
        return all_vacancies
