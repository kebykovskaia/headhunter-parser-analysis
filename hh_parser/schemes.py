"""Схема выходного датасета"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class Vacancy(BaseModel):
    """Очищенная и нормализованная вакансия."""

    id: str
    salary_from: int | None = None
    salary_to: int | None = None
    area: str | None = None
    experience: str | None = None
    description_clean: str = ""
    key_skills: list[str] = Field(default_factory=list)

    @field_validator("key_skills", mode="before")
    @classmethod
    def _coerce_skills(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return list(v)
