"""Локальный просмотр без установки библиотек. Читает только vacancies.json."""

import webbrowser
from contextlib import suppress
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from hh_dashboard.core import FILES, export_csv, load, select, study
from hh_dashboard.report import report


def render(url, records):
    request = urlsplit(url)
    query = parse_qs(request.query)
    form = '<form action="/" style="padding:18px;background:white;border-radius:14px;margin-bottom:16px">'
    filters = {}
    for key, label in [("area", "Город"), ("experience", "Опыт"), ("currency", "Валюта")]:
        values = sorted({r[key] for r in records})
        value = query.get(key, [""])[0]
        if key == "currency" and values and value not in values:
            value = values[0]
        if value not in values:
            value = ""
        filters[key] = value
        form += f'<label>{label} <select name="{key}">'
        if key != "currency":
            form += '<option value="">Все</option>'
        for item in values:
            checked = " selected" if item == value else ""
            form += f"<option{checked}>{escape(item)}</option>"
        form += "</select></label> "
    # При первом открытии словарь включён. После отправки формы учитываю галочку.
    original = query.get("original", ["1"])[0] == "1"
    checked = " checked" if original else ""
    form += f'<label><input type="checkbox" name="original" value="1"{checked}> Словарь навыков</label> '
    form += '<input type="hidden" name="original" value="0">'
    paid = query.get("paid") == ["1"]
    checked = " checked" if paid else ""
    form += f'<label><input type="checkbox" name="paid" value="1"{checked}> С зарплатой</label> '
    form += '<button>Применить</button> <a href="/">Сбросить</a></form>'
    rows = select(
        records,
        [filters["area"]] if filters["area"] else [],
        [filters["experience"]] if filters["experience"] else [],
        paid,
    )
    rows = [r for r in rows if r["currency"] == filters["currency"]]
    tables, mode, tests = study(rows, original)
    context = " · ".join(
        [
            mode,
            filters["currency"],
            filters["area"] or "Все города",
            filters["experience"] or "Любой опыт",
            "С зарплатой" if paid else "Все вакансии",
        ]
    )
    if request.path == "/statistics.csv":
        return "text/csv", "statistics.csv", export_csv([t for t in tests if t])
    if request.path[1:] in FILES:
        name = request.path[1:]
        return "text/csv", name, export_csv(tables[FILES.index(name)])
    page = report(rows, tables, context=context, tests=tests)
    if request.path == "/report.html":
        return "text/html", "report.html", page.encode()
    if request.path != "/":
        return None
    suffix = "?" + escape(urlencode(query, doseq=True))
    form += f'<a href="/report.html{suffix}">Скачать HTML</a>'
    if any(tests):
        form += f' <a href="/statistics.csv{suffix}">Статистика CSV</a>'
    form += "<style>select,button{padding:9px;border:1px solid #ccc;border-radius:6px;margin:5px}button{background:#2759bf;color:white;cursor:pointer}</style>"
    page = page.replace("<main>", "<main>" + form)
    for i, name in enumerate(FILES):
        if tables[i]:
            page = page.replace(
                f'<section id="s{i}">',
                f'<section id="s{i}"><a style="float:right" href="/{name}{suffix}">CSV ↓</a>',
            )
    return "text/html", "", page.encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return
        response = render(self.path, self.server.records)
        if not response:
            self.send_error(404)
            return
        mime, name, body = response
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if name:
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.records = load(Path(__file__).with_name("vacancies.json").read_bytes())
        address = f"http://127.0.0.1:{server.server_port}/"
        print(address, "  Ctrl+C - stop")
        webbrowser.open(address)
        with suppress(KeyboardInterrupt):
            server.serve_forever()
