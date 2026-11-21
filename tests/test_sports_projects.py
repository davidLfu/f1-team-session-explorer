import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"projects"))
"""Behavior tests for the three Python and SQL sports data projects."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
PROJECTS = Path(__file__).resolve().parents[1] / 'projects'
sys.path.insert(0, str(PROJECTS))
from common import clean, read_csv, wilson
from run_all import load
f1 = load('f1')

class SportsTests(unittest.TestCase):

    def test_f1_reconciles_laps_and_is_reproducible(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            report = f1.run(output=output)
            self.assertEqual(report['input_rows'], 475)
            self.assertEqual(report['accepted_rows'], 402)
            summary = read_csv(output / 'driver_pace.csv')
            self.assertEqual(sum((int(r['timed_laps']) for r in summary)), 402)
            before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in output.iterdir()}
            f1.run(output=output)
            after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in output.iterdir()}
            self.assertEqual(before, after)

    def test_f1_rejects_nonfinite_and_inconsistent_sectors(self):
        row = next((r for r in json.loads((PROJECTS / 'f1/data/laps.json').read_text()) if f1.validate(r) is None))
        self.assertIsNotNone(f1.validate(dict(row, lap_duration=float('nan'))))
        self.assertIsNotNone(f1.validate(dict(row, duration_sector_1=9999)))
        self.assertIsNotNone(f1.validate(dict(row, is_pit_out_lap=True)))

    def test_key_replay_and_conflict_are_different(self):
        rows = [dict(id=1, value=2), dict(id=1, value=2), dict(id=1, value=3)]
        accepted, rejected, duplicates = clean(rows, ('id',), lambda r: None)
        self.assertEqual((len(accepted), len(rejected), duplicates), (1, 1, 1))

    def test_wilson_handles_small_samples_and_empty_cohort(self):
        self.assertEqual(wilson(0, 0), (None, None))
        low, high = wilson(0, 1)
        self.assertEqual(low, 0)
        self.assertGreater(high, 0.7)
if __name__ == '__main__':
    unittest.main()
