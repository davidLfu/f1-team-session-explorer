"""Transactional SQLite batch rebuilds and SQL-driven report exports."""

import sqlite3
from contextlib import closing
from pathlib import Path

from common import write_csv


def build(project, output, tables):
    """Build a staging database; publish only after constraints and commit succeed.

    Table and column identifiers are internal constants, never source data.
    Values always use bound parameters. Callers supply parent tables first.
    """
    staging = output / "warehouse.build.sqlite"
    destination = output / "warehouse.sqlite"
    if staging.exists():
        staging.unlink()
    try:
        with closing(sqlite3.connect(staging)) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.executescript((project / "sql/schema.sql").read_text(encoding="utf-8"))
            with conn:
                for table, columns, rows in tables:
                    placeholders = ",".join("?" for _ in columns)
                    conn.executemany(
                        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({placeholders})",
                        [tuple(row[column] for column in columns) for row in rows],
                    )
                if conn.execute("PRAGMA foreign_key_check").fetchall():
                    raise ValueError("Warehouse contains orphan records")
        staging.replace(destination)
    except Exception:
        if staging.exists():
            staging.unlink()
        raise
    return destination


def query(database, sql_file, output=None):
    with closing(sqlite3.connect(database)) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(Path(sql_file).read_text(encoding="utf-8"))
        columns = [column[0] for column in cursor.description]
        rows = [dict(row) for row in cursor]
    if output is not None:
        write_csv(output, rows, columns)
    return rows
