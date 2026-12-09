"""Очистка текста, лемматизация, нормализация навыков."""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable, List, Optional

from bs4 import BeautifulSoup

try:
    import pymorphy3
except ImportError:
    pymorphy3 = None


_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_NON_WORD_RE = re.compile(r"[^0-9a-zA-Zа-яА-ЯёЁ\-]+")


def strip_html(text: Optional[str]) -> str:
    """Удаляет HTML-теги и декодирует сущности."""
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    cleaned = soup.get_text(separator=" ", strip=True)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def normalize_unicode(text: str) -> str:
    return unicodedata.normalize("NFKC", text)


def lemmatize(text: str, *, stop_words: Optional[Iterable[str]] = None) -> str:
    """Лемматизация русского текста."""
    if not text:
        return ""

    text = normalize_unicode(text).lower()
    tokens = _NON_WORD_RE.split(text)
    tokens = [t for t in tokens if t]

    stop = set(stop_words or [])

    if pymorphy3 is None:
        return " ".join(t for t in tokens if t not in stop)

    morph = pymorphy3.MorphAnalyzer()
    lemmas: List[str] = []
    for tok in tokens:
        if tok in stop:
            continue
        lemma = morph.parse(tok)[0].normal_form
        lemmas.append(lemma)
    return " ".join(lemmas)


def normalize_skills(skills: Optional[Iterable]) -> List[str]:
    """Унификация списка навыков."""
    if not skills:
        return []
    seen = set()
    out: List[str] = []
    for raw in skills:
        if raw is None:
            continue
        # Поддержка словарей {"name": "SQL"}
        if isinstance(raw, dict):
            s = raw.get("name") or raw.get("value") or ""
        else:
            s = str(raw)
        s = s.strip().lower()
        s = re.sub(r"\s+", " ", s)
        if not s or s in seen:
            continue
        seen.add(s)
        out.append(s)
    return out


def raw_to_clean(raw: dict) -> dict:
    """Преобразует «сырой» JSON вакансии в схему Vacancy (только 7 полей ТЗ)."""
    if not isinstance(raw, dict):
        raise TypeError(f"Ожидался dict, получен {type(raw).__name__}: {raw!r:.100}")

    # Зарплата
    salary = raw.get("salary")
    salary_from = salary_to = None
    if isinstance(salary, dict):
        salary_from = salary.get("from")
        salary_to = salary.get("to")
    elif isinstance(salary, (int, float)):
        salary_from = int(salary)

    if salary_from is not None:
        salary_from = int(salary_from)
    if salary_to is not None:
        salary_to = int(salary_to)

    # Регион
    area_obj = raw.get("area")
    if isinstance(area_obj, dict):
        area = area_obj.get("name")
    elif isinstance(area_obj, str):
        area = area_obj
    else:
        area = None

    # Опыт
    exp_obj = raw.get("experience")
    if isinstance(exp_obj, dict):
        experience = exp_obj.get("name") or exp_obj.get("id")
    elif isinstance(exp_obj, str):
        experience = exp_obj
    else:
        experience = None

    # Описание
    description_raw = raw.get("description") or ""
    if not isinstance(description_raw, str):
        description_raw = str(description_raw) if description_raw else ""
    description_clean = lemmatize(strip_html(description_raw))

    # Навыки
    key_skills_raw = raw.get("key_skills") or []
    if isinstance(key_skills_raw, str):
        key_skills_raw = [key_skills_raw]
    key_skills = normalize_skills(key_skills_raw)

    return {
        "id": str(raw.get("id", "")),
        "salary_from": salary_from,
        "salary_to": salary_to,
        "area": area,
        "experience": experience,
        "description_clean": description_clean,
        "key_skills": key_skills,
    }