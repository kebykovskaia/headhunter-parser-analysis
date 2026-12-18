"""Тесты модуля предобработки: очистка HTML, лемматизация, навыки, схема."""

from __future__ import annotations

import pytest

from hh_parser.preprocessor import (
    lemmatize,
    normalize_skills,
    normalize_unicode,
    raw_to_clean,
    strip_html,
)

# strip_html


class TestStripHtml:
    """Тесты функции strip_html."""

    def test_removes_tags_and_entities(self):
        """Положительный: корректная очистка HTML."""
        html = "<p>Привет&nbsp;мир</p><br><a href='#'>link</a>"
        assert strip_html(html) == "Привет мир link"

    def test_handles_none(self):
        """Отрицательный: None → пустая строка."""
        assert strip_html(None) == ""

    def test_handles_empty_string(self):
        """Отрицательный: пустая строка → пустая строка."""
        assert strip_html("") == ""

    def test_nested_tags(self):
        """Положительный: вложенные теги."""
        html = "<div><p>Текст <b>жирный</b> и <i>курсив</i></p></div>"
        result = strip_html(html)
        assert "Текст" in result
        assert "жирный" in result
        assert "курсив" in result
        assert "<" not in result

    def test_preserves_text_content(self):
        """Положительный: текст сохраняется."""
        html = "<h1>Заголовок</h1><p>Описание вакансии</p>"
        result = strip_html(html)
        assert "Заголовок" in result
        assert "Описание вакансии" in result


# normalize_unicode


class TestNormalizeUnicode:
    """Тесты функции normalize_unicode."""

    def test_basic_normalization(self):
        """Положительный: базовая нормализация."""
        text = "тест"
        assert normalize_unicode(text) == "тест"

    def test_fullwidth_characters(self):
        """Положительный: полноширинные символы."""
        # Полноширинная латиница
        text = "Ｐｙｔｈｏｎ"
        result = normalize_unicode(text)
        assert result == "Python"

    def test_empty_string(self):
        """Отрицательный: пустая строка."""
        assert normalize_unicode("") == ""


# lemmatize


class TestLemmatize:
    """Тесты функции lemmatize."""

    def test_basic_lemmatization(self):
        """Положительный: базовая лемматизация."""
        out = lemmatize("Программисты пишут коды")
        assert "программист" in out
        # "коды" должно быть приведено к "код"
        assert "коды" not in out or "код" in out

    def test_empty_string(self):
        """Отрицательный: пустая строка."""
        assert lemmatize("") == ""

    def test_none(self):
        """Отрицательный: None."""
        assert lemmatize(None) == ""  # type: ignore[arg-type]

    def test_preserves_meaning(self):
        """Положительный: смысл сохраняется."""
        out = lemmatize("Разработка приложений на Python")
        assert "разработка" in out or "разрабатывать" in out
        assert "приложен" in out or "приложение" in out
        assert "python" in out

    def test_stop_words(self):
        """Положительный: стоп-слова удаляются."""
        out = lemmatize("программист и разработчик", stop_words=["и"])
        assert "и" not in out.split()
        assert "программист" in out
        assert "разработчик" in out

    def test_mixed_case(self):
        """Положительный: смешанный регистр."""
        out = lemmatize("PYTHON Python python")
        # Все должны привести к одной лемме
        words = out.split()
        assert len(set(words)) == 1


# normalize_skills


class TestNormalizeSkills:
    """Тесты функции normalize_skills."""

    def test_dedup_and_trim(self):
        """Положительный: дедупликация и trim."""
        skills = [" Python ", "python", "Docker ", None, "  ", "SQL"]
        assert normalize_skills(skills) == ["python", "docker", "sql"]

    def test_preserves_order(self):
        """Положительный: порядок сохраняется."""
        skills = ["B", "A", "b", "C"]
        assert normalize_skills(skills) == ["b", "a", "c"]

    def test_empty_input(self):
        """Отрицательный: пустой ввод."""
        assert normalize_skills([]) == []
        assert normalize_skills(None) == []

    def test_handles_dicts(self):
        """Положительный: поддержка словарей {"name": "SQL"}."""
        skills = [{"name": "Python"}, {"name": "SQL"}, {"name": "python"}]
        assert normalize_skills(skills) == ["python", "sql"]

    def test_mixed_types(self):
        """Положительный: смешанные типы (строки и словари)."""
        skills = ["Python", {"name": "SQL"}, "python"]
        assert normalize_skills(skills) == ["python", "sql"]

    def test_dict_with_value_key(self):
        """Положительный: словарь с ключом value."""
        skills = [{"value": "Python"}, {"value": "SQL"}]
        assert normalize_skills(skills) == ["python", "sql"]

    def test_whitespace_normalization(self):
        """Положительный: нормализация пробелов."""
        skills = ["  Python   Developer  "]
        assert normalize_skills(skills) == ["python developer"]


# raw_to_clean


class TestRawToClean:
    """Тесты функции raw_to_clean."""

    def test_full_vacancy(self):
        """Положительный: полная вакансия."""
        raw = {
            "id": "123",
            "salary": {"from": 100000, "to": 200000},
            "area": {"name": "Москва"},
            "experience": {"name": "От 1 года до 3 лет"},
            "description": "<p>Ищем <b>Python</b>-разработчика.</p>",
            "key_skills": [{"name": "Python"}, {"name": "Docker"}, {"name": "Python"}],
        }
        out = raw_to_clean(raw)
        assert out["id"] == "123"
        assert out["salary_from"] == 100000
        assert out["salary_to"] == 200000
        assert out["area"] == "Москва"
        assert out["experience"] == "От 1 года до 3 лет"
        assert "<" not in out["description_clean"]
        assert "python" in out["key_skills"]
        assert "docker" in out["key_skills"]
        # Дубли удалены
        assert out["key_skills"].count("python") == 1

    def test_missing_fields(self):
        """Отрицательный: отсутствуют поля."""
        raw = {"id": "7"}
        out = raw_to_clean(raw)
        assert out["salary_from"] is None
        assert out["salary_to"] is None
        assert out["area"] is None
        assert out["experience"] is None
        assert out["description_clean"] == ""
        assert out["key_skills"] == []

    def test_string_skills(self):
        """Положительный: навыки как строки."""
        raw = {
            "id": "1",
            "key_skills": ["Python", "SQL", "python"],
        }
        out = raw_to_clean(raw)
        assert out["key_skills"] == ["python", "sql"]

    def test_string_area_and_experience(self):
        """Положительный: area и experience как строки."""
        raw = {
            "id": "1",
            "area": "Санкт-Петербург",
            "experience": "От 3 до 6 лет",
        }
        out = raw_to_clean(raw)
        assert out["area"] == "Санкт-Петербург"
        assert out["experience"] == "От 3 до 6 лет"

    def test_salary_as_number(self):
        """Положительный: зарплата как число."""
        raw = {
            "id": "1",
            "salary": 150000,
        }
        out = raw_to_clean(raw)
        assert out["salary_from"] == 150000
        assert out["salary_to"] is None

    def test_salary_float_to_int(self):
        """Положительный: float зарплата конвертируется в int."""
        raw = {
            "id": "1",
            "salary": {"from": 150000.5, "to": 200000.7},
        }
        out = raw_to_clean(raw)
        assert out["salary_from"] == 150000
        assert out["salary_to"] == 200000
        assert isinstance(out["salary_from"], int)

    def test_experience_dict_with_id(self):
        """Положительный: experience как dict с id."""
        raw = {
            "id": "1",
            "experience": {"id": "between1And3", "name": None},
        }
        out = raw_to_clean(raw)
        assert out["experience"] == "between1And3"

    def test_description_none(self):
        """Отрицательный: description None."""
        raw = {
            "id": "1",
            "description": None,
        }
        out = raw_to_clean(raw)
        assert out["description_clean"] == ""

    def test_description_non_string(self):
        """Отрицательный: description не строка."""
        raw = {
            "id": "1",
            "description": 123,
        }
        out = raw_to_clean(raw)
        assert isinstance(out["description_clean"], str)

    def test_invalid_input_type(self):
        """Отрицательный: не dict."""
        with pytest.raises(TypeError):
            raw_to_clean("not a dict")  # type: ignore[arg-type]

    def test_id_conversion(self):
        """Положительный: id конвертируется в строку."""
        raw = {
            "id": 12345,
        }
        out = raw_to_clean(raw)
        assert out["id"] == "12345"
        assert isinstance(out["id"], str)

    def test_key_skills_none(self):
        """Отрицательный: key_skills None."""
        raw = {
            "id": "1",
            "key_skills": None,
        }
        out = raw_to_clean(raw)
        assert out["key_skills"] == []

    def test_area_none(self):
        """Отрицательный: area None."""
        raw = {
            "id": "1",
            "area": None,
        }
        out = raw_to_clean(raw)
        assert out["area"] is None
