from pathlib import Path

import pandas as pd
import streamlit as st

from hh_dashboard.core import FILES, TITLES, export_csv, load, select, study
from hh_dashboard.report import NOTE, charts, insight, metrics, report
from hh_dashboard.research import describe


def read_vacancies():
    path = Path(__file__).with_name("vacancies.json")
    options = ["Поиск на hh.ru", "Файл JSON"]
    if path.exists():
        options.append("Пример")
    source = st.sidebar.radio("Источник", options)
    if source == "Поиск на hh.ru":
        from hh_dashboard.search import search

        regions = {"Москва": 1, "Санкт-Петербург": 2, "Вся Россия": 113, "Другой регион": None}
        with st.container(border=True):
            st.subheader("Поиск вакансий на hh.ru")
            left, middle, right = st.columns([3, 2, 2])
            query = left.text_input(
                "Направление или навык", "Python", placeholder="Например, аналитик данных"
            )
            place = middle.selectbox("Город или регион", list(regions))
            area = regions[place]
            if area is None:
                area = middle.number_input("Код региона hh.ru", min_value=1, value=1)
                place = f"Регион {area}"
            limit = right.number_input("Количество вакансий", 1, 300, 5)
            st.caption(
                "Загрузка одного описания занимает около 6–12 секунд плюс время ответа сайта."
            )
            run = st.button("Собрать и проанализировать", type="primary")

        # При смене фильтра повторно на сайт не захожу.
        if run:
            st.session_state.pop("search_result", None)
            for key in ("cities", "levels", "paid"):
                st.session_state.pop(key, None)
            bar = st.progress(0, text="Помещаю запрос в очередь…")
            try:
                with st.spinner("Идёт сбор вакансий на hh.ru…"):
                    rows = search(query, area, limit, bar.progress)
                label = f"hh.ru · {query.strip()} · {place} · уникальных вакансий {len(rows)} из {limit}"
                st.session_state.search_result = rows, label
            except Exception as error:
                st.error(f"Поиск не завершён. {error}")
                st.stop()
            finally:
                bar.empty()
        if "search_result" not in st.session_state:
            st.caption("После поиска здесь появятся зарплаты, навыки и таблицы для скачивания.")
            st.stop()
        rows, label = st.session_state.search_result
        if not any(r["description_clean"] for r in rows):
            st.warning("Описания не загрузились. Анализ навыков по тексту ограничен.")
        return rows, label

    try:
        if source == "Файл JSON":
            upload = st.sidebar.file_uploader("Файл с вакансиями", type="json")
            if upload is None:
                st.info("Загрузи JSON с вакансиями в меню слева.")
                st.stop()
            return load(upload.getvalue()), "Загруженный JSON"
        return load(path.read_bytes()), "Пример из проекта"
    except (ValueError, OSError) as error:
        st.error(f"Не получилось прочитать вакансии. {error}")
        st.stop()


def draw_chart(number, data, labels):
    # Нумерация вкладок в Python начинается с нуля.
    names = ["Навык", "Число навыков", "Навык", "Пара"]
    axis = names[number]
    frame = pd.DataFrame(data, columns=[axis] + labels)
    colors = ["#3264DA", "#E6A113"]

    scale = "Число вакансий"
    if number in (1, 3):
        scale = "Зарплата, " + unit
    if number == 0:
        # Streamlit ставит «Ниже медианы» первой в легенде.
        colors.reverse()

    if number == 1:
        # Иначе 10 может оказаться перед 2, как при сортировке строк.
        frame[axis] = frame[axis].astype(int)
        st.line_chart(frame, x=axis, y=labels, y_label=scale, color=colors)
    else:
        height = max(250, len(data) * 43)
        st.bar_chart(
            frame,
            x=axis,
            y=labels,
            x_label=scale,
            y_label=axis,
            horizontal=True,
            stack=False,
            color=colors[: len(labels)],
            height=height,
        )


def show_tab(number, graph, table, test, unit):
    title, labels, data, caption = graph
    st.subheader(title)
    st.caption(caption)
    if data:
        draw_chart(number, data, labels)
    st.info(insight(number, data, unit))
    st.write(describe(test))

    # На графике только первые строки, а в CSV нужна вся таблица.
    if table:
        filename = FILES[number]
        st.download_button("Скачать CSV", export_csv(table), filename, "text/csv", key=filename)
        with st.expander("Показать всю таблицу"):
            frame = pd.DataFrame(table)
            frame = frame.rename(
                columns={"median_salary": "Медиана, " + unit, "average_salary": "Средняя, " + unit}
            )
            st.dataframe(frame, hide_index=True)


st.set_page_config(page_title="Навыки и зарплаты", page_icon="📊", layout="wide")
st.title("Навыки и зарплаты")
records, source_label = read_vacancies()
st.caption(source_label)
st.sidebar.header("Фильтры")
if not records:
    st.info("В файле нет вакансий.")
    st.stop()

# В нашем файле суммы в рублях. Другие валюты считаю отдельно.
currencies = sorted({row["currency"] for row in records})
currency = currencies[0]
if len(currencies) > 1:
    currency = st.sidebar.selectbox("Валюта", currencies)
    records = [row for row in records if row["currency"] == currency]
unit = "₽" if currency == "RUB" else currency

cities = sorted({row["area"] for row in records})
experience = sorted({row["experience"] for row in records})
areas = st.sidebar.multiselect("Город", cities, placeholder="Все города", key="cities")
levels = st.sidebar.multiselect("Опыт", experience, placeholder="Любой опыт", key="levels")
paid = st.sidebar.checkbox("Только с зарплатой", key="paid")
original = st.sidebar.toggle(
    "Словарь навыков", value=True, help="Отключите для автоматического поиска терминов по выборке."
)
minimum = st.sidebar.slider("Минимум вакансий в группе или паре", 1, 25, 3)
limit = st.sidebar.slider("Сколько навыков и пар показать", 3, 25, 10)

# Сначала применяю фильтры, потом заново считаю зарплаты.
rows = select(records, areas, levels, paid)
if not rows:
    st.info("Таких вакансий нет. Измени фильтры.")
    st.stop()

with st.spinner("Анализирую навыки и зарплаты…"):
    tables, mode, tests = study(rows, original)
st.sidebar.caption(mode)
columns = st.columns(4)
for i, (name, value) in enumerate(metrics(rows)):
    columns[i].metric(name, value, border=True)

city_text = ", ".join(areas) or "Все города"
level_text = ", ".join(levels) or "Любой опыт"
context = f"{source_label} · {mode} · {currency} · {city_text} · {level_text}"
if paid:
    context += " · Только с зарплатой"

with st.expander("Как считаются показатели"):
    st.write(NOTE)

html = report(rows, tables, minimum, limit, context, tests)
statistics = [test for test in tests if test]
left, right = st.columns(2)
left.download_button("Скачать отчёт HTML", html, "report.html", "text/html", type="primary")
right.download_button(
    "Статистика CSV", export_csv(statistics), "statistics.csv", "text/csv", disabled=not statistics
)

# У каждой вкладки свой график, таблица и проверка гипотезы.
tabs = st.tabs(TITLES)
graphs = charts(tables, minimum, limit, unit)
for i in range(4):
    with tabs[i]:
        show_tab(i, graphs[i], tables[i], tests[i], unit)
