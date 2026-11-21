"""Optional Streamlit tests; skipped when UI dependencies are not installed."""
import importlib.util
import unittest
from pathlib import Path
HAS_STREAMLIT = importlib.util.find_spec('streamlit') is not None
APP = Path(__file__).resolve().parents[1] / 'projects/app.py'

@unittest.skipUnless(HAS_STREAMLIT, 'Install requirements-app.txt to test the UI')
class AppTests(unittest.TestCase):

    def test_f1_team_session_and_all_breakdowns(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(APP), default_timeout=30).run()
        self.assertFalse(app.exception)
        app.sidebar.selectbox[0].set_value(9159).run()
        app.sidebar.selectbox[1].set_value('Ferrari').run()
        for view in ('Drivers', 'Teammates', 'Stints', 'Individual laps', 'Team pace'):
            app.sidebar.selectbox[2].set_value(view).run()
            self.assertFalse(app.exception, view)
            self.assertTrue(len(app.dataframe) > 0, view)
            self.assertTrue(len(app.dataframe[0].value) > 0, view)
if __name__ == '__main__':
    unittest.main()
