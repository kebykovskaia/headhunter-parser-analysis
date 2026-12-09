"""Оркестрация: fetch → preprocess → датасет + сохранение."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import List, Optional

from .fetcher import FetcherConfig, HHFetcher
from .preprocessor import raw_to_clean
from .runner import DEFAULT_OUTPUT_PATH
from .schemes import Vacancy

logger = logging.getLogger(__name__)


def build_dataset(
    query: str,
    *,
    area: int = 1,
    config: Optional[FetcherConfig] = None,
) -> List[Vacancy]:
    """Полный пайплайн: сбор + предобработка. Возвращает список Vacancy."""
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


def save_to_json(vacancies: List[Vacancy], filename: str = DEFAULT_OUTPUT_PATH):
    """Сохранить датасет в JSON (по умолчанию в data/vacancies.json)."""
    p = Path(filename)
    p.parent.mkdir(parents=True, exist_ok=True)

    records = [v.model_dump() for v in vacancies]
    with open(p, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    logger.info("Сохранено %d вакансий в %s", len(vacancies), p)