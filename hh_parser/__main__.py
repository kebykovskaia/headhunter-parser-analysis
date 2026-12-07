"""Точка входа с CLI: python -m hh_parser [команда] [аргументы]."""
import argparse
import json
import logging
import sys
from pathlib import Path

from .fetcher import FetcherConfig
from .pipeline import build_dataset


def parse_args():
    parser = argparse.ArgumentParser(
        description="Парсер вакансий hh.ru",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Команды:
  parse    Запустить парсинг и сохранить результат в файл

Использование:
  python -m hh_parser parse --query "Python" --max-vacancies 200
  python -m hh_parser parse --query "Data Scientist" --area 2 --output data/ds.json
  make parse              # стандартный запуск
  make parse-quick        # быстрый тест (10 вакансий)
  make parse-full         # полный прогон (500 вакансий)
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Доступные команды")

    # Подкоманда parse
    parse_parser = subparsers.add_parser("parse", help="Запустить парсинг и сохранить в файл")
    parse_parser.add_argument("--query", "-q", type=str, default="Python",
                              help="Поисковый запрос")
    parse_parser.add_argument("--area", "-a", type=int, default=1,
                              help="ID региона (1 — Москва, 2 — СПб)")
    parse_parser.add_argument("--max-vacancies", "-n", type=int, default=200,
                              help="Макс. количество вакансий")
    parse_parser.add_argument("--max-pages", type=int, default=12,
                              help="Макс. страниц поиска")
    parse_parser.add_argument("--delay-min", type=float, default=6.0,
                              help="Мин. задержка между запросами, сек")
    parse_parser.add_argument("--delay-max", type=float, default=12.0,
                              help="Макс. задержка между запросами, сек")
    parse_parser.add_argument("--no-description", action="store_true",
                              help="Не загружать описания (быстрее)")
    parse_parser.add_argument("--output", "-o", type=str, default=None,
                              help="Путь к выходному файлу (по умолчанию: data/vacancies.json)")
    parse_parser.add_argument("--verbose", "-v", action="store_true",
                              help="Подробные логи")

    return parser.parse_args()


def setup_logging(verbose: bool):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
    )


def ensure_output_dir(output_path: str):
    """Создать папку для файла, если её нет."""
    p = Path(output_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def print_summary(dataset, output_path: str):
    """Вывести сводку по собранным данным."""
    print("\n" + "=" * 70)
    print("СВОДКА ПО ДАННЫМ")
    print("=" * 70)
    print(f"Всего вакансий: {len(dataset)}")
    print(f"Файл сохранён:  {output_path}")
    print(f"Размер файла:   {Path(output_path).stat().st_size / 1024:.1f} КБ")

    if dataset:
        # Статистика по зарплатам
        salaries = [v for v in dataset if v.salary_from is not None]
        print(f"\n💰 Вакансий с зарплатой: {len(salaries)}/{len(dataset)} "
              f"({len(salaries)*100//len(dataset)}%)")

        if salaries:
            sal_from = [v.salary_from for v in salaries if v.salary_from]
            if sal_from:
                print(f"   Мин. зарплата: {min(sal_from):,.0f}")
                print(f"   Макс. зарплата: {max(sal_from):,.0f}")
                print(f"   Медиана: {sorted(sal_from)[len(sal_from)//2]:,.0f}")

        # Статистика по регионам
        areas = {}
        for v in dataset:
            area = v.area or "Не указан"
            areas[area] = areas.get(area, 0) + 1
        print(f"\n Топ регионов:")
        for area, count in sorted(areas.items(), key=lambda x: -x[1])[:5]:
            print(f"   {area}: {count}")

        # Статистика по работодателям
        employers = {}
        for v in dataset:
            emp = v.employer or "Не указан"
            employers[emp] = employers.get(emp, 0) + 1
        print(f"\n🏢 Топ работодателей:")
        for emp, count in sorted(employers.items(), key=lambda x: -x[1])[:5]:
            print(f"   {emp}: {count}")

    print("=" * 70)
    # print("\n Готово! Данные можно открывать в Jupyter / pandas / Excel")
    # print(f"   Пример загрузки в Python:")
    # print(f"   import json")
    # print(f"   with open('{output_path}', encoding='utf-8') as f:")
    # print(f"       data = json.load(f)")
    # print()


def run_parse(args):
    """Запуск парсинга с сохранением в файл."""
    cfg = FetcherConfig(
        max_pages=args.max_pages,
        max_vacancies=args.max_vacancies,
        delay_min=args.delay_min,
        delay_max=args.delay_max,
        fetch_description=not args.no_description,
    )

    logger = logging.getLogger(__name__)
    logger.info(" Запуск парсера hh.ru")
    logger.info("Запрос: %s", args.query)
    logger.info("Регион: %d", args.area)
    logger.info("Макс. вакансий: %d", args.max_vacancies)

    dataset = build_dataset(args.query, area=args.area, config=cfg)

    # Определяем путь сохранения
    output_path = args.output or "data/vacancies.json"
    output_path = ensure_output_dir(output_path)

    # Сохраняем в JSON
    records = [v.model_dump() for v in dataset]
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    logger.info("Сохранено %d вакансий в %s", len(dataset), output_path)

    # Выводим сводку
    print_summary(dataset, str(output_path))


def main():
    args = parse_args()
    setup_logging(args.verbose)

    if args.command == "parse":
        run_parse(args)
    else:
        print("Не указана команда. Используйте: python -m hh_parser parse")
        print("   Или: make parse")
        sys.exit(1)


if __name__ == "__main__":
    main()