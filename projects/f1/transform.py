"""Validate parents, deduplicate records, and range-join laps to tyre stints."""
from collections import Counter, defaultdict
from contracts import session_reason, driver_reason, stint_reason, lap_reason
from common import clean


def transform(data):
    quarantine, accounting = [], {}

    def process(endpoint, keys, validator):
        accepted, rejected, duplicates = clean(data[endpoint], keys, validator)
        quarantine.extend(dict(endpoint=endpoint, **r) for r in rejected)
        accounting[endpoint] = dict(input=len(data[endpoint]), accepted=len(accepted),
                                    rejected=len(rejected), duplicates=duplicates)
        return accepted

    sessions = process("sessions", ("session_key",), session_reason)
    session_ids = {r["session_key"] for r in sessions}

    def valid_driver(r):
        return driver_reason(r) or ("unknown session" if r["session_key"] not in session_ids else None)

    drivers = process("drivers", ("session_key", "driver_number"), valid_driver)
    driver_ids = {(r["session_key"], r["driver_number"]) for r in drivers}

    def valid_stint(r):
        return stint_reason(r) or ("unknown session driver" if (r["session_key"], r["driver_number"]) not in driver_ids else None)

    stints = process("stints", ("session_key", "driver_number", "stint_number"), valid_stint)
    by_driver = defaultdict(list)
    for stint in stints:
        by_driver[(stint["session_key"],stint["driver_number"])].append(stint)

    def valid_lap(r):
        return lap_reason(r) or ("unknown session driver" if (r["session_key"], r["driver_number"]) not in driver_ids else None)

    laps = process("laps", ("session_key", "driver_number", "lap_number"), valid_lap)
    joined = []
    for r in laps:
        matches = [s for s in by_driver[(r["session_key"],r["driver_number"])]
                   if s["lap_start"] <= r["lap_number"] <= s["lap_end"]]
        status = "matched" if len(matches) == 1 else "missing" if not matches else "ambiguous"
        stint = matches[0] if status == "matched" else None
        joined.append({**r, "stint_number": stint["stint_number"] if stint else None, "stint_status": status})
    issues = Counter(q["reason"] for q in quarantine)
    report = dict(endpoints=accounting, exclusion_reasons=dict(issues),
                  stint_join=dict(Counter(r["stint_status"] for r in joined)))
    report["session_coverage"] = [dict(session_key=s["session_key"],
        registered_drivers=sum(d["session_key"]==s["session_key"] for d in drivers),
        drivers_with_accepted_laps=len({r["driver_number"] for r in joined if r["session_key"]==s["session_key"]}),
        source_laps=sum(r.get("session_key")==s["session_key"] for r in data["laps"]),
        accepted_laps=sum(r["session_key"]==s["session_key"] for r in joined)) for s in sessions]
    if not sessions or not drivers or not joined:
        raise ValueError("No usable session/driver/lap data; existing output is preserved")
    return sessions, drivers, stints, joined, quarantine, report
