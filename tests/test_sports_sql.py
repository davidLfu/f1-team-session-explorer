import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"projects"))
"""Verify SQL outputs independently and exercise real database constraints."""
import json
import sqlite3
import sys
import tempfile
import unittest
from collections import defaultdict
from contextlib import closing
from pathlib import Path
PROJECTS = Path(__file__).resolve().parents[1] / 'projects'
sys.path.insert(0, str(PROJECTS))
from common import read_csv
from run_all import load
from warehouse import build

class SQLTests(unittest.TestCase):

    def test_f1_sql_ranking_matches_independent_raw_lap_minima(self):
        module = load('f1')
        expected = defaultdict(list)
        for row in json.loads((PROJECTS / 'f1/data/laps.json').read_text()):
            if module.validate(row) is None:
                expected[row['session_key'], row['driver_number']].append(row['lap_duration'])
        with tempfile.TemporaryDirectory() as folder:
            module.run(output=folder)
            results = read_csv(Path(folder) / 'driver_rankings.csv')
            for row in results:
                values = expected[int(row['session_key']), int(row['driver_number'])]
                self.assertEqual(int(row['timed_laps']), len(values))
                self.assertEqual(float(row['best_seconds']), min(values))
            self.assertEqual(min((int(r['best_lap_rank']) for r in results)), 1)

    def test_f1_window_rank_resets_by_session_and_preserves_ties(self):
        module = load('f1')
        base = next((r for r in json.loads((PROJECTS / 'f1/data/laps.json').read_text()) if module.validate(r) is None))
        rows = [dict(base, session_key=s, driver_number=d) for s in (1, 2) for d in (1, 2)]
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'laps.json'
            source.write_text(json.dumps(rows))
            module.run(source, Path(folder) / 'output')
            results = read_csv(Path(folder) / 'output/driver_rankings.csv')
            self.assertEqual(len(results), 4)
            self.assertTrue(all((r['best_lap_rank'] == '1' for r in results)))
            self.assertTrue(all((float(r['gap_to_session_best_seconds']) == 0 for r in results)))

    def test_each_database_enforces_duplicate_and_domain_constraints(self):
        cases = {'f1': ('INSERT INTO fact_laps SELECT * FROM fact_laps LIMIT 1', 'INSERT INTO fact_laps VALUES (999999, 1, 1, 90)', 'UPDATE fact_laps SET lap_duration = -1')}
        for name, statements in cases.items():
            with self.subTest(project=name), tempfile.TemporaryDirectory() as folder:
                load(name).run(output=folder)
                with closing(sqlite3.connect(Path(folder) / 'warehouse.sqlite')) as conn:
                    conn.execute('PRAGMA foreign_keys = ON')
                    self.assertEqual(conn.execute('PRAGMA foreign_key_check').fetchall(), [])
                    for sql in statements:
                        with self.assertRaises(sqlite3.IntegrityError):
                            conn.execute(sql)
                        conn.rollback()

    def test_failed_rebuild_preserves_last_good_database(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            module = load('f1')
            module.run(output=output)
            before = (output / 'warehouse.sqlite').read_bytes()
            with self.assertRaises(sqlite3.IntegrityError):
                build(PROJECTS / 'f1', output, [('dim_sessions', ['session_key'], [dict(session_key=-1)])])
            self.assertEqual((output / 'warehouse.sqlite').read_bytes(), before)
            self.assertFalse((output / 'warehouse.build.sqlite').exists())
if __name__ == '__main__':
    unittest.main()
