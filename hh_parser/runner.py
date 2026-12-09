"""Программный запуск парсера — одна функция для аналитика."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

from .fetcher import FetcherConfig, HHFetcher
from .preprocessor import raw_to_clean

logger = logging.getLogger(__name__)

# Фиксированный путь сохранения
DEFAULT_OUTPUT_PATH = "data/vacancies.json"


@dataclass
class ParseResult:
    """Результат работы парсера."""

    count: int
    requested: int
    file_path: str
    query: str
    area: int
    vacancies: List[Dict]


def run_parser(
    query: str = "Python",
    *,
    area: int = 1,
    max_vacancies: int = 100,
    fetch_description: bool = True,
    delay_min: float = 6.0,
    delay_max: float = 12.0,
    max_pages: int = 20,
    verbose: bool = False,
) -> ParseResult:
    """Запустить парсинг вакансий hh.ru.

    Датасет ВСЕГДА сохраняется в data/vacancies.json.
    Если на hh.ru вакансий меньше чем max_vacancies — ошибки не будет,
    соберётся всё что есть.
    """
    if verbose:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%H:%M:%S",
        )
    else:
        logging.basicConfig(level=logging.WARNING)

    logger.info("🚀 Запуск парсера: query=%r, area=%d, max=%d", query, area, max_vacancies)

    cfg = FetcherConfig(
        max_pages=max_pages,
        max_vacancies=max_vacancies,
        delay_min=delay_min,
        delay_max=delay_max,
        fetch_description=fetch_description,
    )

    fetcher = HHFetcher(cfg)
    raw_items = fetcher.search(query, area=area)
    logger.info("Сырых вакансий с поиска: %d", len(raw_items))

    vacancies: List[Dict] = []
    for raw in raw_items:
        try:
            cleaned = raw_to_clean(raw)
            vacancies.append(cleaned)
        except Exception as e:
            logger.warning("Пропуск вакансии %s: %s", raw.get("id"), e)

    logger.info("Обработано вакансий: %d", len(vacancies))

    # ВСЕГДА сохраняем в фиксированный путь
    output_path = Path(DEFAULT_OUTPUT_PATH)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(vacancies, f, ensure_ascii=False, indent=2)
    logger.info("💾 Сохранено в %s", output_path)

    return ParseResult(
        count=len(vacancies),
        requested=max_vacancies,
        file_path=str(output_path),
        query=query,
        area=area,
        vacancies=vacancies,
    )


def load_parsed(path: str = DEFAULT_OUTPUT_PATH) -> List[Dict]:
    """Загрузить сохранённый JSON с вакансиями.

    По умолчанию загружает из data/vacancies.json.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Файл не найден: {path}")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def to_pandas(vacancies: List[Dict]):
    """Конвертировать список вакансий в pandas DataFrame."""
    try:
        import pandas as pd
    except ImportError:
        raise ImportError("Установите pandas: pip install pandas")

    df = pd.DataFrame(vacancies)
    if "key_skills" in df.columns:
        df["key_skills_str"] = df["key_skills"].apply(
            lambda x: ", ".join(x) if isinstance(x, list) else ""
        )
    return df