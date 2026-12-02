"""Validate parents, deduplicate records, and range-join laps to tyre stints."""

from collections import Counter, defaultdict
from contracts import session_reason, driver_reason, stint_reason, lap_reason
from common import clean


def transform(data):
    """Return validated tables, rejected records and counts for one snapshot.

    Parents are accepted before their children. A lap with uncertain tyre
    context is retained, but never assigned an arbitrary stint.
    """
    quarantine, accounting = [], {}

    def process(endpoint, keys, validator):
        accepted, rejected, duplicates = clean(data[endpoint], keys, validator)
        quarantine.extend(dict(endpoint=endpoint, **record) for record in rejected)
        accounting[endpoint] = dict(
            input=len(data[endpoint]),
            accepted=len(accepted),
            rejected=len(rejected),
            duplicates=duplicates,
        )
        return accepted

    # Establish the accepted session and driver keys before checking child records.
    sessions = process("sessions", ("session_key",), session_reason)
    session_ids = {record["session_key"] for record in sessions}

    def valid_driver(record):
        reason = driver_reason(record)
        if reason:
            return reason
        if record["session_key"] not in session_ids:
            return "unknown session"
        return None

    drivers = process("drivers", ("session_key", "driver_number"), valid_driver)
    driver_ids = {
        (record["session_key"], record["driver_number"]) for record in drivers
    }

    def valid_stint(record):
        reason = stint_reason(record)
        if reason:
            return reason
        driver_key = (record["session_key"], record["driver_number"])
        if driver_key not in driver_ids:
            return "unknown session driver"
        return None

    stints = process(
        "stints", ("session_key", "driver_number", "stint_number"), valid_stint
    )
    stints_by_driver = defaultdict(list)
    for stint in stints:
        stints_by_driver[(stint["session_key"], stint["driver_number"])].append(stint)

    def valid_lap(record):
        reason = lap_reason(record)
        if reason:
            return reason
        driver_key = (record["session_key"], record["driver_number"])
        if driver_key not in driver_ids:
            return "unknown session driver"
        return None

    laps = process("laps", ("session_key", "driver_number", "lap_number"), valid_lap)
    enriched_laps = []
    for record in laps:
        matches = [
            stint
            for stint in stints_by_driver[
                (record["session_key"], record["driver_number"])
            ]
            if stint["lap_start"] <= record["lap_number"] <= stint["lap_end"]
        ]
        # Keep unmatched laps visible; overlapping ranges must not double-count them.
        if len(matches) == 1:
            status = "matched"
        elif not matches:
            status = "missing"
        else:
            status = "ambiguous"
        stint = matches[0] if status == "matched" else None
        enriched_laps.append(
            {
                **record,
                "stint_number": stint["stint_number"] if stint else None,
                "stint_status": status,
            }
        )
    issues = Counter(rejected_record["reason"] for rejected_record in quarantine)
    report = dict(
        endpoints=accounting,
        exclusion_reasons=dict(issues),
        stint_join=dict(Counter(record["stint_status"] for record in enriched_laps)),
    )
    report["session_coverage"] = [
        dict(
            session_key=session["session_key"],
            registered_drivers=sum(
                driver["session_key"] == session["session_key"] for driver in drivers
            ),
            drivers_with_accepted_laps=len(
                {
                    record["driver_number"]
                    for record in enriched_laps
                    if record["session_key"] == session["session_key"]
                }
            ),
            source_laps=sum(
                record.get("session_key") == session["session_key"]
                for record in data["laps"]
            ),
            accepted_laps=sum(
                record["session_key"] == session["session_key"]
                for record in enriched_laps
            ),
        )
        for session in sessions
    ]
    if not sessions or not drivers or not enriched_laps:
        raise ValueError(
            "No usable session/driver/lap data; existing output is preserved"
        )
    return sessions, drivers, stints, enriched_laps, quarantine, report
