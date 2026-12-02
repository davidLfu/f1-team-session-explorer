"""Source contracts; excluded laps remain available in the audit trail."""

import math
from datetime import datetime


def integer(value):
    return type(value) is int and value > 0


def text(value):
    return isinstance(value, str) and bool(value.strip())


def finite_positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def session_reason(row):
    if not integer(row.get("session_key")) or not integer(row.get("meeting_key")):
        return "invalid session or meeting key"
    if not all(
        text(row.get(k))
        for k in ("session_name", "session_type", "circuit_short_name", "date_start")
    ):
        return "missing session metadata"
    try:
        if datetime.fromisoformat(row["date_start"]).tzinfo is None:
            return "session timestamp has no timezone"
    except ValueError:
        return "invalid session timestamp"
    return None


def driver_reason(row):
    if not all(integer(row.get(k)) for k in ("session_key", "driver_number")):
        return "invalid driver identity"
    if not all(text(row.get(k)) for k in ("full_name", "team_name")):
        return "missing driver or team name"
    return None


def stint_reason(row):
    if not all(
        integer(row.get(k))
        for k in (
            "session_key",
            "driver_number",
            "stint_number",
            "lap_start",
            "lap_end",
        )
    ):
        return "invalid or incomplete stint bounds"
    if row["lap_end"] < row["lap_start"]:
        return "reversed stint bounds"
    if not text(row.get("compound")):
        return "missing compound"
    age = row.get("tyre_age_at_start")
    if age is not None and (type(age) is not int or age < 0):
        return "invalid tyre age"
    return None


def lap_reason(row):
    if not all(
        integer(row.get(k)) for k in ("session_key", "driver_number", "lap_number")
    ):
        return "invalid lap key"
    if not finite_positive(row.get("lap_duration")):
        return "untimed or invalid duration"
    if row.get("is_pit_out_lap") is not False:
        return "pit-out or unknown pit-out flag"
    sectors = [row.get(f"duration_sector_{n}") for n in range(1, 4)]
    if not all(finite_positive(v) for v in sectors):
        return "missing or invalid sectors"
    if abs(sum(sectors) - row["lap_duration"]) > 0.1:
        return "sector sum mismatch"
    return None
