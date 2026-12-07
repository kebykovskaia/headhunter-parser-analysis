"""Очистка текста, лемматизация, нормализация навыков."""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable, List, Optional, Tuple

from bs4 import BeautifulSoup

try:
    import pymorphy3
except ImportError:
    pymorphy3 = None


_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_NON_WORD_RE = re.compile(r"[^0-9a-zA-Zа-яА-ЯёЁ\-]+")


def strip_html(text: Optional[str]) -> str:
    # Удаляет HTML-теги и декодирует сущности
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    cleaned = soup.get_text(separator=" ", strip=True)  # ← изменил '\n' на ' '
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()  # ← эта строка уже убирает лишние пробелы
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
    # Унификация списка навыков
    if not skills:
        return []
    seen = set()
    out: List[str] = []
    for raw in skills:
        if raw is None:
            continue
        s = str(raw).strip().lower()
        s = re.sub(r"\s+", " ", s)
        if not s or s in seen:
            continue
        seen.add(s)
        out.append(s)
    return out


def parse_salary(salary_text: Optional[str]) -> Tuple[Optional[float], Optional[float], Optional[str]]:
    """Парсинг зарплаты из текста.

    Возвращает (salary_from, salary_to, currency).
    """
    if not salary_text:
        return None, None, None

    cleaned = salary_text.replace("\u202f", "").replace(" ", "")
    currency = None
    lower_text = salary_text.lower()

    if "руб" in lower_text or "₽" in salary_text:
        currency = "RUR"
    elif "$" in salary_text or "usd" in lower_text:
        currency = "USD"
    elif "€" in salary_text or "eur" in lower_text:
        currency = "EUR"

    numbers = re.findall(r"\d+", cleaned)
    salary_from = float(numbers[0]) if len(numbers) >= 1 else None
    salary_to = float(numbers[1]) if len(numbers) >= 2 else None

    return salary_from, salary_to, currency


def raw_to_clean(raw: dict) -> dict:
    # Преобразует «сырой» JSON вакансии в схему Vacancy
    # Если зарплата уже есть в числовом виде — используем её
    sal_from = raw.get("salary_from")
    sal_to = raw.get("salary_to")
    currency = raw.get("currency")

    # Если нет — пытаемся распарсить из описания
    if sal_from is None and sal_to is None:
        description = raw.get("description", "")
        sal_from, sal_to, parsed_currency = parse_salary(description)
        if parsed_currency and not currency:
            currency = parsed_currency

    description_clean = lemmatize(strip_html(raw.get("description") or ""))

    return {
        "id": str(raw.get("id", "")),
        "name": raw.get("name", ""),
        "employer": raw.get("employer", ""),
        "salary_from": sal_from,
        "salary_to": sal_to,
        "currency": currency,
        "area": raw.get("area", ""),
        "url": raw.get("url", ""),
        "published_at": raw.get("published_at"),
        "description_clean": description_clean,
        "description": raw.get("description"),
        "key_skills": raw.get("key_skills", []),
        "experience": raw.get("experience"),
        "work_format": raw.get("work_format"),
    }