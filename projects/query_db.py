"""Run a project's saved SQL analysis against its built SQLite database."""

import argparse
import csv
import sys
from pathlib import Path
from warehouse import query

HERE = Path(__file__).resolve().parent
QUERIES = {
    "f1": ("driver_rankings",),
    "nfl": ("rest_cohorts", "team_standings"),
    "valorant": ("map_metrics",),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", choices=QUERIES)
    parser.add_argument("analysis", help="Name of a SQL file without its extension")
    args = parser.parse_args()
    if args.analysis not in QUERIES[args.project]:
        parser.error(f"Choose one of {QUERIES[args.project]}")
    project = HERE / args.project
    database = project / "output/warehouse.sqlite"
    if not database.exists():
        parser.error("Run the project pipeline first to build its database")
    rows = query(database, project / "sql" / f"{args.analysis}.sql")
    if rows:
        writer = csv.DictWriter(
            sys.stdout, fieldnames=list(rows[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)
