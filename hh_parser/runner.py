"""Программный запуск парсера — одна функция для аналитика."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional, Union

from .fetcher import FetcherConfig, HHFetcher
from .preprocessor import raw_to_clean
from .schemes import Vacancy

logger = logging.getLogger(__name__)


@dataclass
class ParseResult:
    """Результат работы парсера."""

    count: int                          # сколько реально собрано
    requested: int                      # сколько запрашивали
    file_path: Optional[str]            # путь к сохранённому файлу (или None)
    query: str
    area: int
    vacancies: List[Dict]               # список словарей (для работы в памяти)


def run_parser(
    query: str = "Python",
    *,
    area: int = 1,
    max_vacancies: int = 100,
    output: Optional[str] = None,
    fetch_description: bool = True,
    delay_min: float = 6.0,
    delay_max: float = 12.0,
    max_pages: int = 20,
    verbose: bool = False,
) -> ParseResult:

    # Настройка логирования
    if verbose:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%H:%M:%S",
        )
    else:
        logging.basicConfig(level=logging.WARNING)

    logger.info("🚀 Запуск парсера: query=%r, area=%d, max=%d", query, area, max_vacancies)

    # Конфигурация
    cfg = FetcherConfig(
        max_pages=max_pages,
        max_vacancies=max_vacancies,
        delay_min=delay_min,
        delay_max=delay_max,
        fetch_description=fetch_description,
    )

    # Сбор данных
    fetcher = HHFetcher(cfg)
    raw_items = fetcher.search(query, area=area)
    logger.info("Сырых вакансий с поиска: %d", len(raw_items))

    # Предобработка
    vacancies: List[Dict] = []
    for raw in raw_items:
        try:
            cleaned = raw_to_clean(raw)
            vacancies.append(cleaned)
        except Exception as e:
            logger.warning("Пропуск вакансии %s: %s", raw.get("id"), e)

    logger.info("Обработано вакансий: %d", len(vacancies))

    # Сохранение в файл (если указан путь)
    file_path: Optional[str] = None
    if output:
        p = Path(output)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(vacancies, f, ensure_ascii=False, indent=2)
        file_path = str(p)
        logger.info("💾 Сохранено в %s", file_path)

    return ParseResult(
        count=len(vacancies),
        requested=max_vacancies,
        file_path=file_path,
        query=query,
        area=area,
        vacancies=vacancies,
    )


def load_parsed(path: str) -> List[Dict]:

    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Файл не найден: {path}")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def to_pandas(vacancies: List[Dict]):

    try:
        import pandas as pd
    except ImportError:
        raise ImportError("Установите pandas: pip install pandas")

    df = pd.DataFrame(vacancies)
    # Развернуть список навыков в строку для удобства
    if "key_skills" in df.columns:
        df["key_skills_str"] = df["key_skills"].apply(
            lambda x: ", ".join(x) if isinstance(x, list) else ""
        )
    return df