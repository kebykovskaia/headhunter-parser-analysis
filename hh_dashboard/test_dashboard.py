import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode

from hh_dashboard.core import FILES, calculate, export_csv, load, select
from hh_dashboard.offline import Handler, render
from hh_dashboard.report import charts, report


def sample():
    return dict(
        id=1,
        area="Москва",
        experience="Нет опыта",
        salary_from=100,
        salary_to=200,
        key_skills=["Python"],
        description_clean="Python SQL",
    )


class Tests(unittest.TestCase):
    def test_duplicates(self):
        rows = load(json.dumps([sample(), sample()]))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["salary_estimate"], 150)

    def test_missing(self):
        rows = load(json.dumps([dict(sample(), salary_from=None, salary_to=None)]))
        a, b, c, d = calculate(rows)
        self.assertFalse(a or b or d)
        self.assertEqual(c[0]["only_description"], "sql")
        self.assertFalse(select(rows, paid_only=True))

    def test_single_bound(self):
        self.assertEqual(
            load(json.dumps([dict(sample(), salary_to=None)]))[0]["salary_estimate"], 100
        )

    def test_invalid(self):
        for raw in ["{}", "[{}]", "broken", json.dumps([dict(sample(), salary_to="NaN")])]:
            with self.assertRaises(ValueError):
                load(raw)

    def test_empty(self):
        self.assertIn("Недостаточно данных", report([], calculate([])))

    def test_filters(self):
        rows = load(json.dumps([sample()]))
        self.assertFalse(select(rows, ["Казань"]))
        self.assertFalse(select(rows, levels=["Опыт"]))
        self.assertEqual(select(rows, ["Москва"], ["Нет опыта"]), rows)

    def test_pairs(self):
        rows = load(json.dumps([sample(), dict(sample(), id=2, salary_from=300, salary_to=400)]))
        tables = calculate(rows)
        self.assertEqual(tables[0][0]["high_salary_count"], 1)
        self.assertEqual(tables[3][0]["median_salary"], 250)
        self.assertFalse(charts(tables)[3][2])
        self.assertTrue(charts(tables, 2)[3][2])

    def test_export(self):
        self.assertIn("'=123", export_csv([{"value": "=123"}]).decode())
        self.assertNotIn("<script>", report([], calculate([]), context="<script>"))

    def test_http(self):
        rows = load(
            json.dumps(
                [dict(sample(), key_skills=["Python", "SQL"]), dict(sample(), id=2, area="Казань")]
            )
        )
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.records = rows
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                for path in ["", "report.html", *FILES]:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    conn.request("GET", "/" + path + "?" + urlencode({"area": "Москва"}))
                    res = conn.getresponse()
                    self.assertEqual(res.status, 200)
                    body = res.read().decode("utf-8-sig")
                    self.assertTrue(body)
                    if path == FILES[2]:
                        self.assertEqual(len(body.splitlines()), 2)
                    if path == "report.html":
                        self.assertNotIn("<form", body)
                        self.assertIn("Москва", body)
                    conn.close()
            finally:
                server.shutdown()

    def test_dataset(self):
        path = Path(__file__).with_name("vacancies.json")
        if not path.exists():
            self.skipTest("Нет файла примера")
        rows = load(path.read_bytes())
        self.assertIsNone(render("/../app.py", rows))
        self.assertEqual(len(calculate(rows)[2]), len(rows))


if __name__ == "__main__":
    unittest.main()
