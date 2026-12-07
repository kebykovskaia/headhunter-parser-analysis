"""Схема выходного датасета."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class Vacancy(BaseModel):
    """Очищенная и нормализованная вакансия."""

    id: Optional[str] = None
    name: str = ""
    employer: str = ""
    salary_from: Optional[float] = None
    salary_to: Optional[float] = None
    currency: Optional[str] = None
    area: str = ""
    url: str = ""
    published_at: Optional[str] = None
    description: Optional[str] = None
    key_skills: List[str] = Field(default_factory=list)
    experience: Optional[str] = None
    work_format: Optional[str] = None

    @field_validator("key_skills", mode="before")
    @classmethod
    def _coerce_skills(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return list(v)