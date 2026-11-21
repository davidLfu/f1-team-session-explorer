import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"projects"))
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from test_f1_explorer import fixture, snapshot
from ingest import download, read_snapshot
from run_all import load

class FocusTests(unittest.TestCase):

    def test_resume_reuses_verified_downloads(self):
        with tempfile.TemporaryDirectory() as folder:
            data = fixture()
            calls = []

            def fail(url):
                endpoint = url.split('/v1/')[1].split('?')[0]
                if endpoint == 'laps':
                    raise RuntimeError('interrupted')
                return data[endpoint]
            with self.assertRaises(RuntimeError):
                download([1], folder, fail)
            incomplete = next(Path(folder).iterdir())

            def finish(url):
                endpoint = url.split('/v1/')[1].split('?')[0]
                calls.append(endpoint)
                return data[endpoint]
            completed = download([1], folder, finish, resume=incomplete)
            self.assertEqual(calls, ['laps', 'stints'])
            self.assertEqual(read_snapshot(completed)[1], data)

    def test_resume_rejects_corrupted_checkpoint_data(self):
        with tempfile.TemporaryDirectory() as folder:
            data = fixture()

            def fail(url):
                if '/drivers?' in url:
                    raise RuntimeError('interrupted')
                return data['sessions']
            with self.assertRaises(RuntimeError):
                download([1], folder, fail)
            incomplete = next(Path(folder).iterdir())
            (incomplete / '1_sessions.json').write_text('[]')
            with self.assertRaisesRegex(ValueError, 'integrity mismatch'):
                download([1], folder, lambda _: self.fail('must not fetch'), resume=incomplete)
if __name__ == '__main__':
    unittest.main()
