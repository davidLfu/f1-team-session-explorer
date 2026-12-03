"""Build the saved F1 snapshot and export typed, related tables for Power BI.

Run from the repository root: python powerbi/export.py
No extra Python packages or SQLite driver for Power BI are needed.
"""

from contextlib import closing
import argparse
import csv
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "projects/f1"))
from tool import build_snapshot, latest_snapshot


def export_data(destination=None, snapshot=None):
    """Rebuild from one complete snapshot; never concatenate historical runs."""
    destination = Path(destination or ROOT / "powerbi/data")
    destination.mkdir(parents=True, exist_ok=True)
    snapshot = Path(snapshot) if snapshot else latest_snapshot()
    queries = {
        "Sessions": "SELECT * FROM sessions ORDER BY session_key",
        "Teams": "SELECT * FROM teams ORDER BY team_name",
        "Drivers": """SELECT session_key || ':' || driver_number AS driver_key,
            session_key, driver_number, full_name, team_name
            FROM session_drivers ORDER BY session_key, driver_number""",
        "Laps": """SELECT l.*, l.session_key || ':' || l.driver_number AS driver_key,
            CASE WHEN p.lap_number IS NULL THEN 0 ELSE 1 END AS is_pace_lap
            FROM lap_context l LEFT JOIN pace_laps p
            USING(session_key, driver_number, lap_number)
            ORDER BY l.session_key, l.driver_number, l.lap_number""",
    }
    # Reuse the tested pipeline rather than reproduce its validation in Power Query.
    with tempfile.TemporaryDirectory() as temporary:
        run = build_snapshot(snapshot, Path(temporary))
        counts = {}
        with closing(sqlite3.connect(run / "warehouse.sqlite")) as connection:
            for table, sql in queries.items():
                cursor = connection.execute(sql)
                columns = [column[0] for column in cursor.description]
                rows = cursor.fetchall()
                with (destination / f"{table}.csv").open(
                    "w", newline="", encoding="utf-8"
                ) as handle:
                    writer = csv.writer(handle, lineterminator="\n")
                    writer.writerow(columns)
                    writer.writerows(rows)
                counts[table] = len(rows)
        quality = json.loads((run / "quality_report.json").read_text(encoding="utf-8"))
    manifest = {
        "tables": counts,
        "pace_ratio": quality["pace_ratio"],
        "pace_laps": quality["pace_laps"],
        "source_manifest": quality["source_manifest"],
        "scope": "One complete historical snapshot; refresh Power BI after export finishes.",
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="CSV output folder; default powerbi/data"
    )
    parser.add_argument(
        "--snapshot", type=Path, help="Complete snapshot directory; default latest"
    )
    arguments = parser.parse_args()
    result = export_data(arguments.output, arguments.snapshot)
    print(
        json.dumps(
            {"tables": result["tables"], "pace_laps": result["pace_laps"]}, indent=2
        )
    )
