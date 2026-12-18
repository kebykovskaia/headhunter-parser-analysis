from collections import Counter
from html import escape
from statistics import mean, median

from hh_dashboard.core import TITLES
from hh_dashboard.research import describe


def fmt(x):
    return "—" if x is None else f"{x:,.0f}".replace(",", " ")


def money_unit(rows):
    if not rows or rows[0]["currency"] == "RUB":
        return "₽"
    return rows[0]["currency"]


def metrics(rows):
    unit = money_unit(rows)
    values = [r["salary_estimate"] for r in rows if r["salary_estimate"] is not None]
    return [
        ("Вакансии", fmt(len(rows))),
        ("С зарплатой", fmt(len(values))),
        ("Медиана, " + unit, fmt(median(values) if values else None)),
        ("Средняя, " + unit, fmt(mean(values) if values else None)),
    ]


def charts(tables, minimum=3, limit=10, unit="₽"):
    # По порядку вкладок собираю четыре набора данных для графиков.
    skills, counts, sources, pairs = tables
    ranked = sorted(skills, key=lambda x: -x["high_salary_count"] - x["low_salary_count"])
    first = [(r["skill"], r["high_salary_count"], r["low_salary_count"]) for r in ranked]
    second = [
        (str(r["keyword_count"]), r["median_salary"], r["average_salary"])
        for r in counts
        if r["vacancy_count"] >= minimum
    ]
    extra = Counter()
    for r in sources:
        extra.update(s for s in r["only_description"].split(", ") if s)
    third = [(s, n) for s, n in extra.most_common(limit)]
    fourth = [
        (r["skill_combination"], r["median_salary"], r["average_salary"])
        for r in pairs
        if r["vacancy_count"] >= minimum
    ]
    fourth.sort(key=lambda x: -x[1])
    pay = ["Медиана, " + unit, "Средняя, " + unit]
    return [
        (
            "Как часто встречаются навыки в двух группах зарплат?",
            ["От медианы", "Ниже медианы"],
            first[:limit],
            "Число вакансий с навыком. Одна вакансия может содержать несколько навыков.",
        ),
        (
            "Как меняется зарплата с числом навыков?",
            pay,
            second,
            f"Показано число разных терминов в описании. В группе от {minimum} вакансий с зарплатой.",
        ),
        (
            "Что встречается только в описании?",
            ["Вакансии"],
            third,
            f"В {sum(bool(r['only_description']) for r in sources)} из {len(sources)} вакансий найдены навыки, пропущенные в тегах работодателя.",
        ),
        (
            "У каких пар выше медиана зарплаты?",
            pay,
            fourth[:limit],
            f"Для каждой пары есть минимум {minimum} вакансий с зарплатой. Связь не доказывает причинность.",
        ),
    ]


def insight(i, data, unit="₽"):
    if not data:
        return "Недостаточно данных. Попробуйте уменьшить минимальный размер группы."
    if i == 0:
        s, a, b = data[0]
        return f"{s} встречается в {a + b} вакансиях с зарплатой, из них {a} — в группе от медианы."
    if i == 1:
        s, m, _ = max(data, key=lambda x: x[1])
        return f"Наибольшая медиана среди показанных групп — {fmt(m)} {unit}. Число навыков в этой группе — {s}."
    if i == 2:
        return f"Чаще всего в тегах пропущен термин {data[0][0]} ({data[0][1]} вакансий)."
    return f"Первая пара по медиане — {data[0][0]} ({fmt(data[0][1])} {unit})."


NOTE = (
    "Для диапазона берём середину, для одной границы — её значение. "
    "Если валюта не указана, считаем суммы в рублях. Найденные термины — кандидаты в навыки. "
    "Вкладки 1, 2 и 4 используют перестановочные тесты, 3 — знаковый тест. Для четырёх проверок умножаем p на 4. Связь не доказывает причинность."
)


def report(rows, tables, minimum=3, limit=10, context="Все вакансии", tests=None):
    unit = money_unit(rows)
    # Собираю страницу по частям, чтобы она открывалась без интернета.
    parts = [
        '<!doctype html><html lang="ru"><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Вакансии · Обзор рынка</title>",
        STYLE,
        "<main><header><b>АиП &nbsp; / &nbsp; HEADHUNTER</b><h1>Навыки и зарплаты</h1>",
        f"<div>{escape(context)}</div></header><aside>",
    ]
    for label, value in metrics(rows):
        parts.append(f"<div>{label}<strong>{value}</strong></div>")
    parts.append("</aside><p>" + NOTE + "</p><nav>")
    for i, title in enumerate(TITLES):
        parts.append(f'<a href="#s{i}">{i + 1:02} &nbsp;{title}</a>')
    parts.append(
        "</nav><details><summary>Как читать статистику</summary>"
        "<p>Первая проверка сравнивает доли для самого частого термина с тремя и более "
        "наблюдениями в выборках с ним и без него. Вторая оценивает ранговую связь. "
        "Третья сравнивает количество найденных терминов с числом тегов. "
        "N исключает равенства, эффект равен разности долей положительных и отрицательных сдвигов. "
        "Четвёртая сравнивает самую частую подходящую пару с вакансиями, где есть только один из двух терминов. "
        "В каждой группе нужно от трёх вакансий. Применяется 1999 перестановок. "
        "Проверяемая пара может отличаться от лидера графика по медиане. "
        "Результаты разведочные, особенно при повторном подборе фильтров.</p></details>"
    )
    for i, (title, legends, data, caption) in enumerate(charts(tables, minimum, limit, unit)):
        parts.append(
            f'<section id="s{i}"><b>0{i + 1} &nbsp; / &nbsp; {TITLES[i]}</b>'
            f"<h2>{title}</h2><p>{caption}</p>"
        )
        parts.append('<div class="key">' + "".join(f"<span>{x}</span>" for x in legends) + "</div>")
        top = max([1] + [v for row in data for v in row[1:]])
        for label, *values in data:
            parts.append(f'<div class="row"><div>{escape(str(label))}</div><div>')
            for v in values:
                parts.append(
                    f'<div class="bar"><i style="width:{v / top * 100:.3f}%"></i>'
                    f"<small>{fmt(v)}</small></div>"
                )
            parts.append("</div></div>")
        parts.append(f"<footer>{escape(insight(i, data, unit))}</footer>")
        if tests:
            parts.append(f"<p>{escape(describe(tests[i]))}</p>")
        table = tables[i]
        if table:
            parts.append(
                "<details><summary>Все строки таблицы · "
                + str(len(table))
                + "</summary><table><tr>"
                + "".join(f"<th>{escape(k)}</th>" for k in table[0])
                + "</tr>"
            )
            for row in table:
                parts.append(
                    "<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in row.values()) + "</tr>"
                )
            parts.append("</table></details>")
        parts.append("</section>")
    return "".join(parts) + "</main></html>"


STYLE = """<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5fb;color:#142747;font:16px/1.5 Segoe UI,Arial,sans-serif}
main{width:min(100% - 28px,1020px);margin:32px auto}header,section,aside{border-radius:20px;padding:clamp(16px,4vw,36px)}
header{background:#102344;color:white;border-left:9px solid #ffcb45}header b{color:#ffda76}b{color:#2958bd;letter-spacing:1.5px;font-size:13px}
h1{font-size:clamp(28px,5vw,47px);margin:10px 0}h2{margin:10px 0;line-height:1.2}
aside,section{margin:15px 0;background:white;border:1px solid #dee5f3}aside{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
strong{display:block;font-size:clamp(21px,3vw,32px);color:#152b51}p,aside{font-size:14px;color:#51627a}
nav,.key{display:flex;flex-wrap:wrap;gap:12px;margin:20px 0}a{color:#174bb1;font-weight:600;text-decoration:none;padding:6px 10px;background:#e1eaff;border-radius:8px}
a:hover{background:#ffdf88}.row{display:grid;grid-template-columns:26% 1fr;align-items:center;padding:7px 0;border-top:1px solid #edf1f8;font-size:14px;overflow-wrap:anywhere}
.row>div+div{padding-right:60px}.bar{display:flex;align-items:center;height:18px}.bar i,span:before{background:#3768da;border-radius:3px;height:11px}
.bar+.bar i,span+span:before{background:#f5b530}span:before{content:'';display:inline-block;width:11px;margin-right:6px}
small{white-space:nowrap;margin-left:6px;font-size:12px}footer{margin-top:16px;padding:13px;background:#edf4ff;border-radius:9px}
details{overflow:auto;margin-top:18px}summary{cursor:pointer;color:#2856b4}table{border-collapse:collapse;font-size:13px}td,th{border-bottom:1px solid #ddd;padding:8px;text-align:left}
@media(max-width:640px){aside{grid-template-columns:1fr 1fr}.row{grid-template-columns:34% 1fr;font-size:12px}}
@media print{nav,details{display:none}.row,footer{break-inside:avoid}*{print-color-adjust:exact}}
</style>"""
