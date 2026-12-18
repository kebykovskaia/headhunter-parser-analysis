from pathlib import Path

from hh_dashboard.core import FILES, export_csv, load, study
from hh_dashboard.report import report


def main():
    root = Path(__file__).resolve().parent
    rows = load((root / "vacancies.json").read_bytes())
    if len({r["currency"] for r in rows}) > 1:
        raise ValueError("Разные валюты. Выберите одну в интерфейсе.")
    tables, mode, tests = study(rows)
    print(mode, len(rows), [len(t) for t in tables])
    (root / "report.html").write_text(
        report(
            rows,
            tables,
            context=mode + " · " + (rows[0]["currency"] if rows else "RUB"),
            tests=tests,
        ),
        encoding="utf-8",
    )
    folder = root / "export"
    folder.mkdir(exist_ok=True)
    (folder / "statistics.csv").write_bytes(export_csv([t for t in tests if t]))
    for name, table in zip(FILES, tables, strict=True):
        (folder / name).write_bytes(export_csv(table))


if __name__ == "__main__":
    main()
