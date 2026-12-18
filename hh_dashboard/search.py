"""Запуск поиска из интерфейса."""

import logging
from pathlib import Path
from threading import Lock

from hh_parser import runner
from hhru_analytics import analytics

# Парсер всегда пишет в один файл. Два поиска не должны смешаться.
search_lock = Lock()


class Progress(logging.Handler):
    # Читаю сообщения самого парсера. Время загрузки заранее неизвестно.
    def __init__(self, update, limit):
        super().__init__()
        self.update = update
        self.limit = limit
        self.current = 0

    def emit(self, record):
        if "Загрузка:" in record.getMessage():
            self.current += 1
            self.update(
                min(0.95, (self.current - 1) / self.limit),
                f"Загружаю описание {self.current} из {self.limit}…",
            )


def collect(query, area, limit, update):
    log = logging.getLogger("hh_parser.fetcher")
    handler = Progress(update, limit)
    old_level = log.level
    update(0, "Ищу вакансии на hh.ru…")
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    try:
        return runner.run_parser(
            query, area=area, max_vacancies=limit, max_pages=(limit + 49) // 50
        )
    finally:
        log.removeHandler(handler)
        log.setLevel(old_level)


def search(query, area, limit, update=lambda value, text: None):
    query = query.strip()
    if not query:
        raise ValueError("Введите название вакансии или навык.")
    path = Path(runner.DEFAULT_OUTPUT_PATH)
    with search_lock:
        old = path.read_bytes() if path.exists() else None
        try:
            result = collect(query, area, limit, update)
            if not result.count:
                raise ValueError("Нет результатов. Проверьте запрос и доступ к hh.ru.")

            # Открываю именно тот файл, который только что создал парсер.
            update(1.0, f"Получено вакансий — {result.count}. Удаляю повторы и считаю зарплаты…")
            frame = analytics.load_data(result.file_path)
            frame = analytics.clean_data(frame)
            frame = analytics.calculate_salary(frame)
            # В графиках пропуски обозначаю через None, в pandas они записаны как NaN.
            rows = frame.astype(object).where(frame.notna(), None).to_dict("records")
            for row in rows:
                row["id"] = str(row["id"])
                row["area"] = row["area"] or "Не указано"
                row["experience"] = row["experience"] or "Не указано"
                row["currency"] = "RUB"
            return rows
        except Exception:
            # Если поиск сорвался, возвращаю предыдущий файл.
            if old is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(old)
            raise
