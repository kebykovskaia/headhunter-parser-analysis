"""Проверяем всю цепочку без запросов на сайт."""

from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from hh_dashboard.search import search
from hh_parser import runner
from hhru_analytics import analytics


@pytest.fixture
def output(tmp_path, monkeypatch):
    path = tmp_path / "vacancies.json"
    monkeypatch.setattr(runner, "DEFAULT_OUTPUT_PATH", str(path))
    return path


def test_full_search(output):
    # Подменяю только ответ сайта. Парсер и аналитика работают как при запуске.
    item = dict(
        id="101",
        description="Python SQL",
        key_skills=["Python"],
        salary={"from": 100000, "to": 200000},
        area="Москва",
    )
    with (
        patch.object(runner.HHFetcher, "search", return_value=[item, item]) as fetch,
        patch.object(analytics, "load_data", wraps=analytics.load_data) as read,
        patch.object(
            analytics, "analyze_skill_combinations", wraps=analytics.analyze_skill_combinations
        ) as pairs,
    ):
        app = AppTest.from_file("hh_dashboard/app.py", default_timeout=45).run()
        assert app.radio[0].value == "Поиск на hh.ru"
        assert not app.metric and not app.tabs and not app.exception
        fetch.assert_not_called()
        app.text_input[0].set_value("SQL")
        app.selectbox[0].set_value("Санкт-Петербург")
        app.number_input[0].set_value(2)
        app.button[0].click().run()
        assert not app.exception and not app.error
        read.assert_called_once_with(str(output))
        pairs.assert_called_once()
        assert len(app.tabs) == 4
        assert [m.value for m in app.metric] == ["1", "1", "150 000", "150 000"]
        assert app.dataframe[-1].value.iloc[0]["skill_combination"] == "Python + SQL"
        assert len(app.get("download_button")) == 6
        app.checkbox[0].check().run()
        app.toggle[0].set_value(False).run()
        assert not app.exception and len(app.tabs) == 4
        fetch.assert_called_once_with("SQL", area=2)
        fetch.return_value = []
        app.button[0].click().run()
        assert app.error and not app.metric
        assert len(runner.load_parsed(str(output))) == 2


def test_empty_query(output):
    with pytest.raises(ValueError):
        search(" ", 1, 5)
    assert not output.exists()


def test_no_salary(output):
    with patch.object(runner.HHFetcher, "search", return_value=[dict(id="10")]):
        rows = search("SQL", 2, 1)
        assert rows[0]["salary_estimate"] is None
        assert rows[0]["currency"] == "RUB"


def test_error(output):
    output.write_bytes(b"[]")
    with patch.object(runner.HHFetcher, "search", side_effect=OSError), pytest.raises(OSError):
        search("Python", 1, 1)
    assert output.read_bytes() == b"[]"


def test_progress(output):
    import logging

    log = logging.getLogger("hh_parser.fetcher")
    previous = log.level
    messages = []

    def response(query, area):
        log.info("  [%d/%d] Загрузка: %s...", 1, 50, "SQL")
        return [dict(id="12", description="SQL")]

    with patch.object(runner.HHFetcher, "search", side_effect=response):
        search("SQL", 1, 1, lambda value, text: messages.append(text))
    assert "Ищу вакансии" in messages[0]
    assert "1 из 1" in messages[1]
    assert "Получено вакансий" in messages[-1]
    assert log.level == previous


def test_other_region(output):
    with patch.object(runner.HHFetcher, "search", return_value=[]) as fetch:
        app = AppTest.from_file("hh_dashboard/app.py", default_timeout=30).run()
        app.selectbox[0].set_value("Другой регион").run()
        app.number_input[0].set_value(88)
        app.button[0].click().run()
        fetch.assert_called_once_with("Python", area=88)
        assert app.error and not app.metric
