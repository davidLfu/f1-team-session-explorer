"""Integration and failure-path tests for the versioned F1 explorer."""
import importlib.util
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError

F1=Path(__file__).resolve().parents[1]/"projects/f1"
sys.path.insert(0,str(F1))
sys.path.insert(0,str(F1.parent))
from ingest import download, read_snapshot, fetch_json
from tool import build_snapshot, latest_snapshot
from transform import transform
from analysis import current_run, report


def fixture():
    session=dict(session_key=1,meeting_key=1,session_name="Practice 1",session_type="Practice",circuit_short_name="Test",date_start="2024-01-01T12:00:00+00:00")
    drivers=[dict(session_key=1,driver_number=d,full_name=f"Driver {d}",team_name="Test Team") for d in (1,2)]
    stints=[dict(session_key=1,driver_number=d,stint_number=1,lap_start=1,lap_end=9,compound="SOFT",tyre_age_at_start=0) for d in (1,2)]
    laps=[dict(session_key=1,driver_number=d,lap_number=n,lap_duration=t,is_pit_out_lap=False,duration_sector_1=t/3,duration_sector_2=t/3,duration_sector_3=t/3)
          for d in (1,2) for n,t in enumerate((90+d,92+d,120+d),1)]
    return dict(sessions=[session],drivers=drivers,stints=stints,laps=laps)


def snapshot(root,data):
    return download([1],root,lambda url:data[url.split('/v1/')[1].split('?')[0]])


class ExplorerTests(unittest.TestCase):
    def test_range_join_does_not_duplicate_laps_or_guess_overlap(self):
        data=fixture()
        data["stints"].append(dict(data["stints"][0],stint_number=2,lap_start=2,lap_end=3))
        _,_,_,laps,_,quality=transform(data)
        self.assertEqual(len(laps),6)
        ambiguous=[r for r in laps if r["stint_status"]=="ambiguous"]
        self.assertEqual(len(ambiguous),2)
        self.assertTrue(all(r["stint_number"] is None for r in ambiguous))
        self.assertEqual(quality["stint_join"]["ambiguous"],2)

    def test_parent_join_quarantines_unknown_driver_and_counts_every_row(self):
        data=fixture()
        data["laps"].extend([dict(data["laps"][0]),dict(data["laps"][0],driver_number=99)])
        *_,quality=transform(data)
        counts=quality["endpoints"]["laps"]
        self.assertEqual(counts,dict(input=8,accepted=6,rejected=1,duplicates=1))

    def test_median_filter_and_parameterized_team_query(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            run=build_snapshot(snapshot(root/"data",fixture()),root/"output")
            rows=report(run/"warehouse.sqlite","drivers",team="Test Team")
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[0]["timed_laps"],2)
            self.assertEqual(rows[0]["median_seconds"],92.0)
            self.assertEqual(report(run/"warehouse.sqlite","teams",team="' OR 1=1 --"),[])
            self.assertEqual(report(run/"warehouse.sqlite","teammates",min_laps=3),[])
            self.assertEqual(len(report(run/"warehouse.sqlite","teammates",min_laps=2)),1)
            self.assertEqual(len(report(run/"warehouse.sqlite","laps")),6)
            with closing(sqlite3.connect(run/"warehouse.sqlite")) as conn:
                conn.execute("PRAGMA foreign_keys=ON")
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute("UPDATE laps SET stint_number=99")

    def test_even_median_and_rebuild_equivalence(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=snapshot(root/"data",fixture())
            first=build_snapshot(source,root/"output",pace_ratio=2)
            second=build_snapshot(source,root/"output",pace_ratio=2)
            self.assertEqual(report(first/"warehouse.sqlite","drivers"),report(second/"warehouse.sqlite","drivers"))
            self.assertEqual(current_run(root/"output"),second.resolve())

    def test_tampered_snapshot_does_not_replace_published_run(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=snapshot(root/"data",fixture())
            run=build_snapshot(source,root/"output")
            (source/"1_laps.json").write_text("[]")
            with self.assertRaisesRegex(ValueError,"hash mismatch"):
                build_snapshot(source,root/"output")
            self.assertEqual(current_run(root/"output"),run.resolve())

    def test_failed_download_keeps_previous_snapshot_pointer(self):
        with tempfile.TemporaryDirectory() as folder:
            first=snapshot(folder,fixture())
            def failure(url):
                raise RuntimeError("source unavailable")
            with self.assertRaises(RuntimeError):
                download([1],folder,failure)
            self.assertEqual(latest_snapshot(folder),first.resolve())

    def test_transient_http_failure_retries_but_404_does_not(self):
        calls=[]
        def fail(request,timeout):
            calls.append(request.full_url)
            raise HTTPError(request.full_url,503,"Unavailable",None,None)
        delays=[]
        with self.assertRaises(RuntimeError):
            fetch_json("https://example.invalid",opener=fail,sleeper=delays.append)
        self.assertEqual(len(calls),3)
        self.assertEqual(delays,[1,2])
        def missing(request,timeout):
            raise HTTPError(request.full_url,404,"Not found",None,None)
        with self.assertRaises(RuntimeError):
            fetch_json("https://example.invalid",opener=missing,sleeper=lambda _:self.fail("404 must not retry"))

    def test_missing_stints_preserves_laps_and_has_empty_compound_report(self):
        data=fixture();data["stints"]=[]
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            run=build_snapshot(snapshot(root/"data",data),root/"output")
            self.assertEqual(len(report(run/"warehouse.sqlite","laps")),6)
            self.assertEqual(report(run/"warehouse.sqlite","drivers"),[])


if __name__=="__main__":
    unittest.main()
