"""Подготовка данных и совместимый с hhru_analytics резервный расчёт."""

import csv
import io
import json
import math
import re
from collections import Counter, defaultdict
from itertools import combinations
from statistics import mean, median

FILES = [
    "high_salary_skills.csv",
    "keyword_salary_analysis.csv",
    "skill_sources_comparison.csv",
    "skill_combinations.csv",
]
TITLES = ["Навыки и зарплата", "Число навыков", "Источники навыков", "Пары навыков"]
FIELDS = {"id", "salary_from", "salary_to", "area", "experience", "description_clean", "key_skills"}
# Список навыков для воспроизводимости при запуске вне репозитория.
SKILLS = [
    "Python",
    "Java",
    "C++",
    "JavaScript",
    "Go",
    "PHP",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "Django",
    "Flask",
    "FastAPI",
    "React",
    "Docker",
    "Kubernetes",
    "Git",
    "Linux",
    "Kafka",
    "API",
]
PATTERNS = {s: re.compile(r"(?<!\w)" + re.escape(s) + r"(?!\w)", re.I) for s in SKILLS}


def load(raw):
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("Ожидается массив вакансий в JSON.")
    rows = []
    seen = set()
    for i, x in enumerate(data, 1):
        if not isinstance(x, dict) or not FIELDS.issubset(x):
            raise ValueError(f"Запись {i}. Проверьте поля: {', '.join(sorted(FIELDS))}.")
        uid = str(x["id"] or "").strip()
        if not uid:
            raise ValueError(f"Запись {i} без идентификатора.")
        # Повторный id не должен влиять на среднюю зарплату.
        if uid in seen:
            continue
        seen.add(uid)
        skills = x["key_skills"] or []
        if not isinstance(skills, list) or not all(isinstance(s, str) for s in skills):
            raise ValueError(f"Запись {i}. key_skills должен быть списком строк.")
        values = []
        for field in ("salary_from", "salary_to"):
            if x[field] not in (None, ""):
                try:
                    value = float(x[field])
                    if not math.isfinite(value) or value < 0:
                        raise ValueError
                except (TypeError, ValueError, OverflowError):
                    raise ValueError(f"Запись {i}. Проверьте {field}.") from None
                values.append(value)
        row = {k: x[k] for k in FIELDS}
        row["id"] = uid
        for key in ("area", "experience"):
            row[key] = str(x[key] or "Не указано")
        row["key_skills"] = sorted({s.strip().lower() for s in skills if s.strip()})
        row["description_clean"] = str(x["description_clean"] or "")
        # Беру середину вилки. Если граница одна, среднее равно ей.
        row["salary_estimate"] = None
        if values:
            row["salary_estimate"] = mean(values)
        currency = x.get("currency") or x.get("salary_currency") or "RUB"
        currency = str(currency).strip().upper()
        if currency in ("RUR", "РУБ", "РУБ.", "РУБЛИ", "₽", ""):
            currency = "RUB"
        row["currency"] = currency
        rows.append(row)
    return rows


def select(rows, areas=(), levels=(), paid_only=False):
    # Пустой список городов означает, что подходят все города.
    selected = []
    for row in rows:
        if areas and row["area"] not in areas:
            continue
        if levels and row["experience"] not in levels:
            continue
        if paid_only and row["salary_estimate"] is None:
            continue
        selected.append(row)
    return selected


def stats(values):
    return dict(
        vacancy_count=len(values),
        average_salary=round(mean(values), 2),
        median_salary=round(median(values), 2),
    )


def calculate(rows, terms=None):
    salaries = [r["salary_estimate"] for r in rows if r["salary_estimate"] is not None]
    mid = median(salaries) if salaries else None
    high, low = Counter(), Counter()
    groups, pairs = defaultdict(list), defaultdict(list)
    sources = []
    for idx, r in enumerate(rows):
        words = (
            terms[idx]
            if terms is not None
            else sorted(s for s, p in PATTERNS.items() if p.search(r["description_clean"]))
        )
        tags = set(r["key_skills"])
        found = {s.lower() for s in words}
        sources.append(
            dict(
                id=r["id"],
                key_skills_count=len(tags),
                extracted_skills_count=len(found),
                common_skills=", ".join(sorted(tags & found)),
                only_key_skills=", ".join(sorted(tags - found)),
                only_description=", ".join(sorted(found - tags)),
            )
        )
        pay = r["salary_estimate"]
        if pay is None:
            continue
        if pay >= mid:
            high.update(words)
        else:
            low.update(words)
        groups[len(words)].append(pay)
        for pair in combinations(words, 2):
            pairs[" + ".join(pair)].append(pay)
    return [
        [
            dict(skill=s, high_salary_count=high[s], low_salary_count=low[s])
            for s in sorted(high.keys() | low.keys())
        ],
        [dict(keyword_count=n, **stats(groups[n])) for n in sorted(groups)],
        sources,
        [dict(skill_combination=p, **stats(v)) for p, v in pairs.items()],
    ]


def analyze(rows, terms=None):
    """В общем репозитории используем функции команды напрямую."""
    from importlib.util import find_spec

    if not find_spec("hhru_analytics") or not find_spec("pandas") or not rows:
        return calculate(rows, terms), "Автономный расчёт"
    import pandas as pd

    from hhru_analytics import analytics as a

    df = pd.DataFrame(rows)
    if terms is None:
        df = a.extract_skills(df)
    else:
        # Меняю только список найденных слов, расчёты остаются общими.
        df["extracted_skills"] = terms
    # Из pandas получаю обычные списки словарей, по одному на вкладку.
    sources = a.compare_skill_sources(df).to_dict("records")
    if df["salary_estimate"].isna().all():
        return [[], [], sources, []], "hhru_analytics"

    skills = a.analyze_high_salary_skills(df.copy()).to_dict("records")
    numbers = a.analyze_keyword_salary(df.copy()).to_dict("records")
    pairs = a.analyze_skill_combinations(df.copy()).to_dict("records")
    return [skills, numbers, sources, pairs], "hhru_analytics"


def study(rows, original=True):
    from hh_dashboard.research import compare, discover

    if original:
        tables, mode = analyze(rows)
        if mode == "hhru_analytics":
            from hhru_analytics.analytics import find_skills

            terms = [find_skills(r["description_clean"]) for r in rows]
        else:
            terms = [
                [s for s, p in PATTERNS.items() if p.search(r["description_clean"])] for r in rows
            ]
        mode = "Словарь навыков"
    else:
        terms, mode = discover(rows)
        tables, _ = analyze(rows, terms)
    return tables, mode, compare(rows, terms)


def export_csv(table):
    out = io.StringIO(newline="")
    # Excel иногда принимает текст за формулу. Ниже добавляю апостроф.
    writer = csv.writer(out)
    if table:
        writer.writerow(table[0])
    for row in table:
        cells = []
        for value in row.values():
            if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                value = "'" + value
            cells.append(value)
        writer.writerow(cells)
    return out.getvalue().encode("utf-8-sig")
