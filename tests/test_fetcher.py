"""Тесты парсера hh.ru: парсинг HTML, извлечение полей, поиск."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest
import requests
import responses

from hh_parser.fetcher import (
    _EXPERIENCE_MAP,
    HH_SEARCH_URL,
    FetcherConfig,
    HHFetcher,
)

# ===== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ =====


def make_search_html(data: dict) -> str:
    """Обернуть данные в HTML с <template id="HH-Lux-InitialState">.

    Именно в таком виде hh.ru отдаёт страницу поиска, и именно так
    её парсит HHFetcher._parse_search_page.
    """
    json_str = json.dumps(data, ensure_ascii=False)
    return (
        "<html><body>"
        f'<template style="display:none" id="HH-Lux-InitialState">{json_str}</template>'
        "</body></html>"
    )


# ===== ФИКСТУРЫ =====

# Данные страницы поиска (HH-Lux-InitialState)
SEARCH_INITIAL_STATE = {
    "vacancySearchResult": {
        "vacancies": [
            {
                "vacancyId": 140129923,
                "name": "Продуктовый аналитик (антифрод)",
                "company": {
                    "id": 1455,
                    "name": "HeadHunter",
                    "visibleName": "HeadHunter::Analytics/Data Science",
                },
                "links": {
                    "desktop": "https://hh.ru/vacancy/140129923",
                    "mobile": "https://m.hh.ru/vacancy/140129923",
                },
                "compensation": {
                    "from": 150000,
                    "to": 250000,
                    "currencyCode": "RUR",
                },
                "area": {"id": 1, "name": "Москва"},
                "workExperience": "between3And6",
                "keySkills": ["SQL", "Python", "Tableau", "FineBI", "A/B тесты", "Superset"],
            },
            {
                "vacancyId": 140294757,
                "name": "Senior Python Developer",
                "company": "Yandex",  # строка вместо словаря
                "links": "https://hh.ru/vacancy/140294757",  # строка вместо dict
                "compensation": "от 300 000 до 500 000 ₽",  # строка вместо dict
                "area": "Санкт-Петербург",  # строка вместо dict
                "workExperience": {"id": "moreThan6", "name": "Более 6 лет"},
                "keySkills": [{"name": "Python"}, {"name": "Django"}, {"name": "PostgreSQL"}],
            },
            {
                "vacancyId": 139475199,
                "name": "Data Scientist",
                "company": None,
                "links": None,
                "compensation": None,
                "area": None,
                "workExperience": None,
                "keySkills": None,
            },
        ]
    }
}

# HTML полной страницы вакансии (с HH-Lux-InitialState + data-qa)
VACANCY_HTML = """
<html>
<body>
<template style="display:none" id="HH-Lux-InitialState">
{
  "vacancyFull": {
    "vacancy": {
      "vacancyId": 140129923,
      "name": "Продуктовый аналитик (антифрод)",
      "workExperience": "between3And6",
      "employmentForm": "FULL",
      "workScheduleByDays": ["FIVE_ON_TWO_OFF"],
      "workFormats": ["REMOTE", "HYBRID"],
      "keySkills": ["SQL", "Python", "Tableau", "FineBI", "A/B тесты", "Superset"],
      "compensation": {"noCompensation": true},
      "area": {"id": 1, "name": "Москва"},
      "description": "<p>Привет! На связи hh.ru</p>"
    }
  }
}
</template>
<div data-qa="vacancy-description">
  <p>Привет! На связи hh.ru</p>
  <h2>Чем предстоит заниматься:</h2>
  <ul>
    <li>Проводить анализ пользовательского поведения</li>
    <li>Формировать гипотезы</li>
  </ul>
</div>
<ul>
  <li data-qa="skills-element"><div class="magritte-tag__label___YHV-o">SQL</div></li>
  <li data-qa="skills-element"><div class="magritte-tag__label___YHV-o">Python</div></li>
  <li data-qa="skills-element"><div class="magritte-tag__label___YHV-o">Tableau</div></li>
</ul>
</body>
</html>
"""

# HTML с HTML-сущностями (&#34; и т.д.) — как в реальном hh.ru
VACANCY_HTML_ENTITIES = (
    "<html><body>"
    '<template id="HH-Lux-InitialState">'
    "{&#34;vacancyFull&#34;:{&#34;vacancy&#34;:"
    "{&#34;vacancyId&#34;:140129923,"
    "&#34;keySkills&#34;:[&#34;SQL&#34;,&#34;Python&#34;,&#34;Tableau&#34;]}}}"
    "</template>"
    '<div data-qa="vacancy-description"><p>Описание вакансии</p></div>'
    "</body></html>"
)

# HTML без HH-Lux-InitialState — только fallback-селекторы
VACANCY_HTML_FALLBACK = """
<html>
<body>
<div data-qa="vacancy-description">
  <p>Fallback описание</p>
</div>
<ul>
  <li data-qa="skills-element"><div class="magritte-tag__label___YHV-o">Git</div></li>
  <li data-qa="skills-element"><div class="magritte-tag__label___YHV-o">Docker</div></li>
</ul>
</body>
</html>
"""


@pytest.fixture
def fetcher():
    """Экземпляр HHFetcher с нулевыми задержками для быстрых тестов."""
    cfg = FetcherConfig(
        delay_min=0.0,
        delay_max=0.0,
        fetch_description=False,
    )
    return HHFetcher(cfg)


# ===== ТЕСТЫ _parse_search_page =====


class TestParseSearchPage:
    """_parse_search_page — метод экземпляра (не staticmethod),
    поэтому вызываем через созданный HHFetcher."""

    def test_parse_search_page_extracts_vacancies(self, fetcher):
        html = make_search_html(SEARCH_INITIAL_STATE)
        items = fetcher._parse_search_page(html)
        assert len(items) == 3
        assert items[0]["vacancyId"] == 140129923
        assert items[0]["name"] == "Продуктовый аналитик (антифрод)"

    def test_parse_search_page_empty_template(self, fetcher):
        html = make_search_html({"vacancySearchResult": {"vacancies": []}})
        items = fetcher._parse_search_page(html)
        assert items == []

    def test_parse_search_page_no_template(self, fetcher):
        html = "<html><body>Капча или блокировка</body></html>"
        items = fetcher._parse_search_page(html)
        assert items == []

    def test_parse_search_page_invalid_json(self, fetcher):
        html = '<html><body><template id="HH-Lux-InitialState">not json</template></body></html>'
        items = fetcher._parse_search_page(html)
        assert items == []

    def test_parse_search_page_with_html_entities(self, fetcher):
        """HTML сущности (&#34;) — в этом HTML нет vacancySearchResult,
        поэтому вернётся []."""
        items = fetcher._parse_search_page(VACANCY_HTML_ENTITIES)
        assert items == []


# ===== ТЕСТЫ _extract_vacancy_from_search (staticmethod) =====


class TestExtractVacancyFromSearch:
    """_extract_vacancy_from_search — @staticmethod, вызываем через класс."""

    def test_extract_standard_dict_fields(self):
        item = SEARCH_INITIAL_STATE["vacancySearchResult"]["vacancies"][0]
        result = HHFetcher._extract_vacancy_from_search(item)

        assert result["id"] == "140129923"
        assert result["name"] == "Продуктовый аналитик (антифрод)"
        # fetcher.py берёт company["name"] приоритетно над visibleName
        assert result["employer"] == "HeadHunter"
        assert result["url"] == "https://hh.ru/vacancy/140129923"
        assert result["salary"] == {"from": 150000, "to": 250000}
        assert result["area"] == {"name": "Москва"}
        assert result["experience"] == {"name": "От 3 до 6 лет"}
        assert len(result["key_skills"]) == 6
        assert result["key_skills"][0] == {"name": "SQL"}
        assert result["description"] is None

    def test_extract_string_fields_fallback(self):
        item = SEARCH_INITIAL_STATE["vacancySearchResult"]["vacancies"][1]
        result = HHFetcher._extract_vacancy_from_search(item)

        assert result["id"] == "140294757"
        assert result["name"] == "Senior Python Developer"
        assert result["employer"] == "Yandex"  # строка
        assert result["url"] == ""  # links — строка, не dict
        assert result["salary"] == {"from": 300000, "to": 500000}  # парсинг из строки
        assert result["area"] == {"name": "Санкт-Петербург"}  # строка
        assert result["experience"] == {"name": "Более 6 лет"}  # dict с name
        assert result["key_skills"] == [
            {"name": "Python"},
            {"name": "Django"},
            {"name": "PostgreSQL"},
        ]

    def test_extract_none_fields(self):
        item = SEARCH_INITIAL_STATE["vacancySearchResult"]["vacancies"][2]
        result = HHFetcher._extract_vacancy_from_search(item)

        assert result["id"] == "139475199"
        assert result["name"] == "Data Scientist"
        assert result["employer"] == ""
        assert result["url"] == ""
        assert result["salary"] == {"from": None, "to": None}
        assert result["area"] == {"name": None}
        assert result["experience"] == {"name": None}
        assert result["key_skills"] == []
        assert result["description"] is None

    def test_extract_experience_mapping(self):
        for code, expected in _EXPERIENCE_MAP.items():
            item = {"vacancyId": 1, "workExperience": code}
            result = HHFetcher._extract_vacancy_from_search(item)
            assert result["experience"]["name"] == expected, f"Код {code} не замаплен"

    def test_extract_unknown_experience_code(self):
        item = {"vacancyId": 1, "workExperience": "between2And4"}
        result = HHFetcher._extract_vacancy_from_search(item)
        assert result["experience"]["name"] == "between2And4"

    def test_extract_skills_from_dict_and_string(self):
        item = {
            "vacancyId": 1,
            "keySkills": [
                "Python",  # строка
                {"name": "Django"},  # объект
                "",  # пустая строка — должна быть отфильтрована
                {"name": ""},  # пустой name — должна быть отфильтрована
                "SQL",
            ],
        }
        result = HHFetcher._extract_vacancy_from_search(item)
        skills = [s["name"] for s in result["key_skills"]]
        assert skills == ["Python", "Django", "SQL"]


# ===== ТЕСТЫ _extract_skills_from_html (staticmethod) =====


class TestExtractSkillsFromHtml:
    def test_extract_skills_from_initial_state(self):
        skills = HHFetcher._extract_skills_from_html(VACANCY_HTML)
        assert skills == ["SQL", "Python", "Tableau", "FineBI", "A/B тесты", "Superset"]

    def test_extract_skills_from_html_entities(self):
        skills = HHFetcher._extract_skills_from_html(VACANCY_HTML_ENTITIES)
        assert skills == ["SQL", "Python", "Tableau"]

    def test_extract_skills_fallback_to_html_selector(self):
        skills = HHFetcher._extract_skills_from_html(VACANCY_HTML_FALLBACK)
        assert skills == ["Git", "Docker"]

    def test_extract_skills_empty_html(self):
        skills = HHFetcher._extract_skills_from_html("<html></html>")
        assert skills == []

    def test_extract_skills_filters_long_text(self):
        html = (
            "<html><body>"
            '<li data-qa="skills-element">Короткий навык</li>'
            '<li data-qa="skills-element">' + "A" * 101 + "</li>"
            "</body></html>"
        )
        skills = HHFetcher._extract_skills_from_html(html)
        assert skills == ["Короткий навык"]


# ===== ТЕСТЫ _fetch_vacancy_details =====


class TestFetchVacancyDetails:
    @responses.activate
    def test_fetch_details_success(self, fetcher):
        url = "https://hh.ru/vacancy/140129923"
        responses.add(responses.GET, url, body=VACANCY_HTML, status=200)

        result = fetcher._fetch_vacancy_details(url)

        assert result["description"] is not None
        assert "Привет! На связи hh.ru" in result["description"]
        assert "SQL" in result["key_skills"]
        assert "Python" in result["key_skills"]

    @responses.activate
    def test_fetch_details_network_error(self, fetcher):
        """Важно: requests.exceptions.ConnectionError, а не встроенный."""
        url = "https://hh.ru/vacancy/140129923"
        responses.add(
            responses.GET,
            url,
            body=requests.exceptions.ConnectionError("Network error"),
        )

        result = fetcher._fetch_vacancy_details(url)

        assert result["description"] is None
        assert result["key_skills"] == []

    @responses.activate
    def test_fetch_details_404(self, fetcher):
        url = "https://hh.ru/vacancy/999999"
        responses.add(responses.GET, url, status=404)

        result = fetcher._fetch_vacancy_details(url)

        assert result["description"] is None
        assert result["key_skills"] == []

    def test_fetch_details_empty_url(self, fetcher):
        result = fetcher._fetch_vacancy_details("")

        assert result["description"] is None
        assert result["key_skills"] == []


# ===== ТЕСТЫ search =====


class TestSearch:
    """search() вызывает _parse_search_page, который ждёт HTML
    с <template id="HH-Lux-InitialState">, а не чистый JSON."""

    @responses.activate
    def test_search_single_page(self, fetcher):
        responses.add(
            responses.GET,
            HH_SEARCH_URL,
            body=make_search_html(SEARCH_INITIAL_STATE),
            status=200,
        )

        cfg = FetcherConfig(
            max_pages=5,
            max_vacancies=3,  # ← БЫЛО 10, СТАЛО 3
            fetch_description=False,
            delay_min=0.0,
            delay_max=0.0,
        )
        fetcher.config = cfg
        results = fetcher.search("Python", area=1)

        assert len(results) == 3
        assert results[0]["id"] == "140129923"
        assert results[0]["name"] == "Продуктовый аналитик (антифрод)"

    @responses.activate
    def test_search_stops_at_max_vacancies(self, fetcher):
        vacancies_page1 = [
            {
                "vacancyId": i,
                "name": f"Vacancy {i}",
                "company": {"name": "Company"},
                "links": {"desktop": f"https://hh.ru/vacancy/{i}"},
                "compensation": None,
                "area": {"name": "Москва"},
                "workExperience": "between1And3",
                "keySkills": [],
            }
            for i in range(50)
        ]
        responses.add(
            responses.GET,
            HH_SEARCH_URL,
            body=make_search_html({"vacancySearchResult": {"vacancies": vacancies_page1}}),
            status=200,
        )

        cfg = FetcherConfig(
            max_pages=5,
            max_vacancies=10,
            fetch_description=False,
            delay_min=0.0,
            delay_max=0.0,
        )
        fetcher.config = cfg
        results = fetcher.search("Python", area=1)

        assert len(results) == 10

    @responses.activate
    def test_search_stops_on_empty_page(self, fetcher):
        responses.add(
            responses.GET,
            HH_SEARCH_URL,
            body=make_search_html({"vacancySearchResult": {"vacancies": []}}),
            status=200,
        )

        cfg = FetcherConfig(
            max_pages=5,
            max_vacancies=100,
            fetch_description=False,
            delay_min=0.0,
            delay_max=0.0,
        )
        fetcher.config = cfg
        results = fetcher.search("Python", area=1)

        assert len(results) == 0

    @responses.activate
    def test_search_handles_network_error(self, fetcher):
        """Сетевая ошибка — переходим к следующей странице."""
        # Первая страница — сетевая ошибка (requests.exceptions.ConnectionError!)
        responses.add(
            responses.GET,
            HH_SEARCH_URL,
            body=requests.exceptions.ConnectionError("Network error"),
        )
        # Вторая страница — успех
        responses.add(
            responses.GET,
            HH_SEARCH_URL,
            body=make_search_html(
                {
                    "vacancySearchResult": {
                        "vacancies": [
                            {
                                "vacancyId": 1,
                                "name": "Vacancy 1",
                                "company": {"name": "Company"},
                                "links": {"desktop": "https://hh.ru/vacancy/1"},
                                "compensation": None,
                                "area": {"name": "Москва"},
                                "workExperience": "between1And3",
                                "keySkills": [],
                            }
                        ]
                    }
                }
            ),
            status=200,
        )

        cfg = FetcherConfig(
            max_pages=2,
            max_vacancies=10,
            fetch_description=False,
            delay_min=0.0,
            delay_max=0.0,
        )
        fetcher.config = cfg
        results = fetcher.search("Python", area=1)

        assert len(results) == 1


# ===== ТЕСТЫ FetcherConfig =====


class TestFetcherConfig:
    def test_default_config(self):
        cfg = FetcherConfig()
        assert cfg.max_vacancies == 100
        assert cfg.max_pages == 12
        assert cfg.delay_min == 6.0
        assert cfg.delay_max == 12.0
        assert cfg.fetch_description is True
        assert cfg.proxies is None

    def test_custom_config(self):
        cfg = FetcherConfig(
            max_vacancies=500,
            max_pages=20,
            delay_min=1.0,
            delay_max=3.0,
            fetch_description=False,
            proxies=["http://proxy1:8080"],
        )
        assert cfg.max_vacancies == 500
        assert cfg.max_pages == 20
        assert cfg.fetch_description is False
        assert len(cfg.proxies) == 1


# ===== ТЕСТЫ _get_proxy =====


class TestGetProxy:
    def test_no_proxies(self):
        cfg = FetcherConfig(proxies=None)
        fetcher = HHFetcher(cfg)
        assert fetcher._get_proxy() is None

    def test_empty_proxies(self):
        cfg = FetcherConfig(proxies=[])
        fetcher = HHFetcher(cfg)
        assert fetcher._get_proxy() is None

    def test_single_proxy(self):
        cfg = FetcherConfig(proxies=["http://proxy1:8080"])
        fetcher = HHFetcher(cfg)
        proxy = fetcher._get_proxy()
        assert proxy == {"http": "http://proxy1:8080", "https": "http://proxy1:8080"}

    @patch("hh_parser.fetcher.random.choice")
    def test_multiple_proxies_random_choice(self, mock_choice):
        mock_choice.return_value = "http://proxy2:8080"
        cfg = FetcherConfig(proxies=["http://proxy1:8080", "http://proxy2:8080"])
        fetcher = HHFetcher(cfg)
        proxy = fetcher._get_proxy()
        assert proxy["http"] == "http://proxy2:8080"
        mock_choice.assert_called_once()
