"""F1 explorer: versioned ingestion, validated builds, and parameterized reports."""

import argparse
import json
import logging
import sqlite3
import sys
import uuid
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from ingest import download, read_snapshot
from transform import transform
from analysis import REPORTS, current_run, report
from common import write_csv

DEFAULT_OUTPUT = HERE / "output/explorer"
DEFAULT_SNAPSHOTS = HERE / "data/snapshots"


def build_snapshot(snapshot, output=DEFAULT_OUTPUT, pace_ratio=1.07):
    if not isinstance(pace_ratio, (int, float)) or not 1 <= pace_ratio <= 2:
        raise ValueError("Pace ratio must be between 1 and 2")
    manifest, data = read_snapshot(snapshot)
    sessions, drivers, stints, laps, quarantine, quality = transform(data)
    output = Path(output)
    run = output / "runs" / uuid.uuid4().hex
    run.mkdir(parents=True)
    tables = [
        ("analysis_policy", ["pace_ratio"], [dict(pace_ratio=pace_ratio)]),
        (
            "sessions",
            [
                "session_key",
                "meeting_key",
                "session_name",
                "session_type",
                "circuit_short_name",
                "date_start",
            ],
            sessions,
        ),
        (
            "teams",
            ["team_name"],
            [dict(team_name=t) for t in sorted({r["team_name"] for r in drivers})],
        ),
        (
            "session_drivers",
            ["session_key", "driver_number", "full_name", "team_name"],
            drivers,
        ),
        (
            "stints",
            [
                "session_key",
                "driver_number",
                "stint_number",
                "lap_start",
                "lap_end",
                "compound",
                "tyre_age_at_start",
            ],
            stints,
        ),
        (
            "laps",
            [
                "session_key",
                "driver_number",
                "lap_number",
                "lap_duration",
                "stint_number",
                "stint_status",
            ],
            laps,
        ),
    ]
    database = run / "warehouse.sqlite"
    with closing(sqlite3.connect(database)) as conn:
        conn.executescript(
            (HERE / "sql/explorer_schema.sql").read_text(encoding="utf-8")
        )
        with conn:
            for table, columns, rows in tables:
                conn.executemany(
                    f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
                    [tuple(r.get(k) for k in columns) for r in rows],
                )
            if conn.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Referential integrity failure")
    quality["source_manifest"] = manifest
    quality["pace_ratio"] = pace_ratio
    with closing(sqlite3.connect(database)) as conn:
        quality["pace_laps"] = conn.execute(
            "SELECT COUNT(*) FROM pace_laps"
        ).fetchone()[0]
    quality["scope"] = "Historical batch; source coverage is not certified as complete."
    (run / "quality_report.json").write_text(
        json.dumps(quality, indent=2), encoding="utf-8"
    )
    (run / "quarantine.json").write_text(
        json.dumps(quarantine, indent=2), encoding="utf-8"
    )
    for name in REPORTS:
        rows = report(database, name)
        if rows:
            write_csv(run / f"{name}.csv", rows, list(rows[0]))
        else:
            (run / f"{name}.csv").write_text("", encoding="utf-8")
    lines = [
        "# F1 Team & Session Explorer",
        "",
        f"Sessions loaded: {len(sessions)}; teams: {len({r['team_name'] for r in drivers})}; accepted laps: {len(laps)}.",
        "",
        "## Session coverage",
        "",
    ]
    for session in sessions:
        key = session["session_key"]
        lines.append(
            f"- {key}: {session['circuit_short_name']} / {session['session_name']}; {sum(r['session_key']==key for r in laps)} accepted laps."
        )
    lines += [
        "",
        f"Stint joins: {quality['stint_join']}. Unmatched/ambiguous laps remain in lap reports but are excluded from compound comparisons.",
        "",
        "## Interpretation",
        "",
        f"Team/driver/teammate pace reports use laps within {pace_ratio} times each driver's best accepted lap on that compound in that session. This configurable heuristic removes slow running but is not an official validity or accuracy rule. All accepted laps remain in laps/stints reports. Team means are lap-weighted. Teammate comparisons require three pace laps per driver by default. Tyre age, traffic, fuel, weather, and track status remain uncontrolled. No causal or official-ranking claim is made.",
    ]
    (run / "findings.md").write_text("\n".join(lines), encoding="utf-8")
    # Publish one pointer only after the database and every report succeeds.
    pointer = output / f"current-{uuid.uuid4().hex}.tmp"
    pointer.write_text(
        json.dumps(dict(run=run.relative_to(output).as_posix())), encoding="utf-8"
    )
    pointer.replace(output / "current.json")
    return run


def latest_snapshot(root=DEFAULT_SNAPSHOTS):
    root = Path(root).resolve()
    path = (root / json.loads((root / "latest.json").read_text())["snapshot"]).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Invalid snapshot pointer")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    ingest = sub.add_parser("ingest")
    ingest.add_argument("--sessions", nargs="+", type=int, required=True)
    ingest.add_argument("--destination", type=Path, default=DEFAULT_SNAPSHOTS)
    ingest.add_argument(
        "--resume",
        type=Path,
        help="Incomplete snapshot directory; reuse verified endpoint downloads",
    )
    build = sub.add_parser("build")
    build.add_argument("--snapshot", type=Path)
    build.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    build.add_argument("--pace-ratio", type=float, default=1.07)
    explore = sub.add_parser("report")
    explore.add_argument("name", choices=REPORTS)
    explore.add_argument("--session", type=int)
    explore.add_argument("--team")
    explore.add_argument("--min-laps", type=int, default=3)
    explore.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        if args.command == "ingest":
            print(download(args.sessions, args.destination, resume=args.resume))
        elif args.command == "build":
            print(
                build_snapshot(
                    args.snapshot or latest_snapshot(), args.output, args.pace_ratio
                )
            )
        else:
            print(
                json.dumps(
                    report(
                        current_run(args.output) / "warehouse.sqlite",
                        args.name,
                        args.session,
                        args.team,
                        args.min_laps,
                    ),
                    indent=2,
                )
            )
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        parser.exit(1, f"F1 tool failed: {exc}\n")


if __name__ == "__main__":
    main()
