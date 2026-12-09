"""Схема выходного датасета"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class Vacancy(BaseModel):
    """Очищенная и нормализованная вакансия."""

    id: str
    salary_from: Optional[int] = None
    salary_to: Optional[int] = None
    area: Optional[str] = None
    experience: Optional[str] = None
    description_clean: str = ""
    key_skills: List[str] = Field(default_factory=list)

    @field_validator("key_skills", mode="before")
    @classmethod
    def _coerce_skills(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return list(v)