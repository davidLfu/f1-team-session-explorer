"""Read-only, parameterized exploration of a published F1 warehouse."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORTS = ("drivers", "teams", "teammates", "stints", "laps")


def current_run(output):
    root = Path(output).resolve()
    pointer = json.loads((root / "current.json").read_text(encoding="utf-8"))
    run = (root / pointer["run"]).resolve()
    if not run.is_relative_to(root) or not (run / "warehouse.sqlite").is_file():
        raise ValueError("Invalid published run pointer")
    return run


def connect(database):
    conn = sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def report(database, name, session=None, team=None, min_laps=3):
    if name not in REPORTS or min_laps < 1:
        raise ValueError("Invalid report or minimum lap count")
    params = dict(session=session, team=team, min_laps=min_laps)
    if name in ("teams", "teammates", "stints"):
        filename = {
            "teams": "team_pace",
            "teammates": "teammates",
            "stints": "stint_pace",
        }[name]
        sql = (HERE / "sql" / (filename + ".sql")).read_text(encoding="utf-8")
    else:
        view = "driver_compound_pace" if name == "drivers" else "lap_context"
        sql = f"SELECT * FROM {view} WHERE (:session IS NULL OR session_key=:session) AND (:team IS NULL OR team_name=:team) ORDER BY session_key,team_name,driver_number"
    with closing(connect(database)) as conn:
        return [dict(row) for row in conn.execute(sql, params)]
