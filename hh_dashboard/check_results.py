"""Сверка с CSV команды. Пример: python check_results.py hhru_analytics/results"""

import csv
import io
import sys
from collections import Counter
from pathlib import Path

from hh_dashboard.core import FILES, analyze, export_csv, load


def records(text):
    return Counter(tuple(sorted(row.items())) for row in csv.DictReader(io.StringIO(text)))


def check(folder):
    rows = load(Path(__file__).with_name("vacancies.json").read_bytes())
    tables, mode = analyze(rows)
    print(mode)
    for name, table in zip(FILES, tables, strict=True):
        expected = records((folder / name).read_text(encoding="utf-8-sig"))
        actual = records(export_csv(table).decode("utf-8-sig"))
        if expected != actual:
            raise ValueError(f"{name}: {sum((expected - actual).values())} missing rows")
        print(name, len(table), "OK")


if __name__ == "__main__":
    check(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("hhru_analytics/results"))
