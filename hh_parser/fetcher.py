"""Сбор вакансий через HTML-парсинг hh.ru с обходом защиты."""
from __future__ import annotations

import html
import json
import logging
import random
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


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
    max_vacancies: int = 500
    items_per_page: int = 50
    fetch_description: bool = True
    proxies: Optional[List[str]] = None


class HHFetcher:
    """Парсер вакансий через HTML hh.ru."""

    def __init__(self, config: Optional[FetcherConfig] = None):
        self.config = config or FetcherConfig()
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": self.config.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        })

    def _get_proxy(self) -> Optional[Dict[str, str]]:
        """Возвращает случайный прокси из пула или None."""
        if not self.config.proxies:
            return None
        proxy_url = random.choice(self.config.proxies)
        return {"http": proxy_url, "https": proxy_url}

    def _random_delay(self, multiplier: float = 1.0):
        """Случайная задержка между запросами."""
        delay = random.uniform(self.config.delay_min, self.config.delay_max) * multiplier
        time.sleep(delay)

    def _fetch_description(self, vacancy_url: str) -> Optional[str]:
        """Получить описание вакансии со страницы."""
        if not vacancy_url:
            return None

        proxies = self._get_proxy()
        try:
            response = self.session.get(
                vacancy_url, timeout=self.config.timeout, proxies=proxies
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            logger.warning("Ошибка при загрузке описания %s: %s", vacancy_url, e)
            return None

        soup = BeautifulSoup(response.text, "html.parser")

        # Основной селектор
        desc_block = soup.find(attrs={"data-qa": "vacancy-description"})
        if desc_block:
            return desc_block.get_text(separator="\n", strip=True)

        # Fallback
        fallback = soup.find("div", class_=re.compile(r"vacancy-description", re.I))
        if fallback:
            return fallback.get_text(separator="\n", strip=True)

        return None

    def _parse_page(self, html_text: str) -> List[Dict[str, Any]]:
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

    def _extract_vacancy(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Извлечь поля вакансии из JSON."""
        name = item.get("name", "Не указано")
        employer = item.get("company", {}).get("name", "Не указан")
        compensation = item.get("compensation") or {}
        links = item.get("links") or {}
        vacancy_url = links.get("desktop", "")
        vacancy_id = vacancy_url.rstrip("/").split("/")[-1] if vacancy_url else None

        # Дата публикации
        pub_time = item.get("publicationTime")
        published_at = None
        if isinstance(pub_time, dict):
            published_at = pub_time.get("$")

        return {
            "id": vacancy_id,
            "name": name,
            "employer": employer,
            "salary_from": compensation.get("from"),
            "salary_to": compensation.get("to"),
            "currency": compensation.get("currencyCode"),
            "area": item.get("area", {}).get("name", "Не указан"),
            "url": vacancy_url,
            "published_at": published_at,
        }

    def search(self, query: str, *, area: int = 1) -> List[Dict[str, Any]]:
        """Поиск вакансий с пагинацией."""
        all_vacancies: List[Dict[str, Any]] = []
        base_url = "https://hh.ru/search/vacancy"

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

            items = self._parse_page(response.text)
            if not items:
                logger.info("Вакансий на странице не найдено — останавливаемся")
                break

            logger.info("Найдено %d вакансий на странице", len(items))

            for idx, item in enumerate(items, start=1):
                if len(all_vacancies) >= self.config.max_vacancies:
                    break

                try:
                    vacancy = self._extract_vacancy(item)

                    # Получение описания
                    if self.config.fetch_description and vacancy["url"]:
                        logger.info(
                            "  [%d/%d] Описание: %s...",
                            idx, len(items), vacancy["name"][:60],
                        )
                        vacancy["description"] = self._fetch_description(vacancy["url"])
                        self._random_delay()

                    all_vacancies.append(vacancy)

                except Exception as e:
                    logger.warning("Ошибка обработки вакансии: %s", e)
                    continue

            # Задержка перед следующей страницей
            if len(all_vacancies) < self.config.max_vacancies:
                self._random_delay(multiplier=2.0)

        logger.info("Всего собрано вакансий: %d", len(all_vacancies))
        return all_vacancies