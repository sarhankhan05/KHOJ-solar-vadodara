"""Headless smoke tests for the Streamlit UI using streamlit.testing.v1.AppTest."""

import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")


class TestApp(unittest.TestCase):
    def test_app_runs_without_exception(self):
        app = AppTest.from_file(APP_PATH, default_timeout=60)
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.title), 1)
        self.assertGreaterEqual(len(app.metric), 6)

    def test_offset_slider_updates_recommended_size(self):
        app = AppTest.from_file(APP_PATH, default_timeout=60)
        app.run()
        first = app.metric[0].value
        app.sidebar.slider[0].set_value(100).run()
        self.assertNotEqual(app.metric[0].value, first)


if __name__ == "__main__":
    unittest.main()
