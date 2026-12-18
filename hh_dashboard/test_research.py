import json
import unittest

from hh_dashboard.core import load, study
from hh_dashboard.offline import render
from hh_dashboard.research import compare, discover, permutation, ranks
from hh_dashboard.test_dashboard import sample


class Research(unittest.TestCase):
    def test_not_it(self):
        rows = [
            dict(
                sample(),
                description_clean="работа с пациентами, массаж",
                key_skills=["с", "массаж"],
            )
        ]
        self.assertEqual(discover(rows)[0], [["массаж"]])

    def test_no_tags(self):
        rows = [
            dict(sample(), description_clean=text, key_skills=[])
            for text in ["осмотр пациента", "осмотр автомобиля"]
        ]
        self.assertEqual(discover(rows)[0], [["пациента"], ["автомобиля"]])

    def test_ties(self):
        self.assertEqual(ranks([4, 4, 7]), [-0.5, -0.5, 1])

    def test_constant(self):
        self.assertEqual(permutation([1, 1, 1], sum), (3, 1))

    def test_empty(self):
        self.assertEqual(compare([], []), [None] * 4)

    def test_correlation(self):
        rows = [dict(salary_estimate=i, key_skills=[]) for i in range(10)]
        terms = [[str(x) for x in range(i)] for i in range(10)]
        result = compare(rows, terms)[1]
        self.assertEqual(result["Эффект"], 1)
        self.assertLess(result["p с поправкой"], 0.05)

    def test_legacy(self):
        rows = load(json.dumps([sample()]))
        self.assertEqual(len(study(rows)[0][3]), 1)
        self.assertEqual(len(study(rows, False)[0][3]), 0)

    def test_currency(self):
        rows = load(
            json.dumps([dict(sample(), currency="EUR"), dict(sample(), id=2, currency="RUB")])
        )
        body = render("/skill_sources_comparison.csv?currency=EUR", rows)[2]
        self.assertEqual(len(body.splitlines()), 2)

    def test_default_rubles(self):
        rows = load(json.dumps([sample(), dict(sample(), id=2, currency="RUR")]))
        self.assertEqual([r["currency"] for r in rows], ["RUB", "RUB"])

    def test_ruble_report(self):
        rows = load(json.dumps([sample()]))
        page = render("/report.html", rows)[2].decode()
        self.assertIn("Медиана, ₽", page)
        self.assertIn("Средняя, ₽", page)
        self.assertNotIn("несопоставимы", page)

    def test_foreign_currency_kept(self):
        rows = load(json.dumps([dict(sample(), currency="EUR")]))
        page = render("/report.html?currency=EUR", rows)[2].decode()
        self.assertIn("Медиана, EUR", page)
        self.assertNotIn("Медиана, ₽", page)

    def test_dictionary_default(self):
        rows = load(json.dumps([sample()]))
        self.assertEqual(study(rows)[1], "Словарь навыков")
        self.assertIn("Словарь навыков", render("/", rows)[2].decode())
        auto = render("/?original=0", rows)[2].decode()
        self.assertIn("Термины из тегов выборки", auto)
        self.assertNotIn('name="original" value="1" checked', auto)
