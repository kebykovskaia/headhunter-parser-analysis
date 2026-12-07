"""Оркестрация: fetch → preprocess → датасет + сохранение."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import List, Optional

from .fetcher import FetcherConfig, HHFetcher
from .preprocessor import raw_to_clean
from .schemes import Vacancy

logger = logging.getLogger(__name__)


def build_dataset(
    query: str,
    *,
    area: int = 1,
    config: Optional[FetcherConfig] = None,
) -> List[Vacancy]:
    """Полный пайплайн: сбор + предобработка."""
    fetcher = HHFetcher(config)
    raw_items = fetcher.search(query, area=area)
    logger.info("Собрано %d «сырых» вакансий", len(raw_items))

    dataset: List[Vacancy] = []
    for raw in raw_items:
        try:
            cleaned = raw_to_clean(raw)
            dataset.append(Vacancy(**cleaned))
        except Exception as e:
            logger.warning("Не удалось нормализовать вакансию %s: %s", raw.get("id"), e)

    return dataset


def save_to_json(vacancies: List[Vacancy], filename: str = "vacancies.json"):
    """Сохранить датасет в JSON."""
    p = Path(filename)
    p.parent.mkdir(parents=True, exist_ok=True)

    records = [v.model_dump() for v in vacancies]
    with open(p, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    logger.info("Сохранено %d вакансий в %s", len(vacancies), p)


def save_to_csv(vacancies: List[Vacancy], filename: str = "vacancies.csv"):
    """Сохранить датасет в CSV."""
    import csv

    p = Path(filename)
    p.parent.mkdir(parents=True, exist_ok=True)

    if not vacancies:
        logger.warning("Нет данных для сохранения в CSV")
        return

    records = [v.model_dump() for v in vacancies]
    fieldnames = records[0].keys()

    with open(p, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in records:
            row_copy = dict(row)
            row_copy["key_skills"] = "; ".join(row_copy["key_skills"])
            writer.writerow(row_copy)

    logger.info("Сохранено %d вакансий в %s", len(vacancies), p)