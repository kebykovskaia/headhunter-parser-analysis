import unittest
from importlib.util import find_spec
from pathlib import Path


@unittest.skipUnless(
    find_spec("streamlit") and Path(__file__).with_name("vacancies.json").exists(),
    "Нужны Streamlit и пример vacancies.json",
)
class Interface(unittest.TestCase):
    def test_dashboard(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file("hh_dashboard/app.py", default_timeout=30).run()
        app.radio[0].set_value("Пример").run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.tabs), 4)
        self.assertEqual(len(app.metric), 4)
        self.assertIn("₽", app.metric[2].label)
        self.assertIn("₽", app.metric[3].label)
        app.checkbox[0].check().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, app.metric[1].value)
        self.assertTrue(app.toggle[0].value)
        app.toggle[0].set_value(False).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.tabs), 4)

    def test_filters_and_exports(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file("hh_dashboard/app.py", default_timeout=30).run()
        app.radio[0].set_value("Пример").run()
        self.assertEqual(len(app.get("download_button")), 6)
        self.assertEqual([x.value for x in app.metric[:2]], ["299", "76"])
        app.multiselect[0].select("Москва").run()
        self.assertFalse(app.exception)
        self.assertLess(int(app.metric[0].value), 299)
        app.multiselect[1].select("Нет опыта").run()
        self.assertFalse(app.exception)
        self.assertTrue(app.toggle[0].value)
        app.toggle[0].set_value(False).run()
        self.assertFalse(app.exception)
