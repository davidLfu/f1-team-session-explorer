"""OpenF1 lap-data quality and driver pace mart; no external dependencies."""

import json
from collections import defaultdict
from pathlib import Path
from statistics import median, pstdev
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import audit, clean, positive, write_csv
from warehouse import build, query

HERE = Path(__file__).resolve().parent


def validate(row):
    for key in ("session_key", "driver_number", "lap_number"):
        if type(row.get(key)) is not int or row[key] <= 0:
            return f"invalid {key}"
    if not positive(row.get("lap_duration")):
        return "missing or invalid timed lap"
    if row.get("is_pit_out_lap") is not False:
        return "pit-out or unknown pit-out flag"
    sectors = [row.get(f"duration_sector_{i}") for i in range(1, 4)]
    if not all(positive(value) for value in sectors):
        return "incomplete sectors"
    if abs(sum(sectors) - row["lap_duration"]) > 0.1:
        return "sector total mismatch over 0.1 seconds"
    return None


def run(source=None, output=None):
    source = Path(source) if source else HERE / "data/laps.json"
    output = Path(output) if output else HERE / "output"
    output.mkdir(parents=True, exist_ok=True)
    rows = json.loads(source.read_text(encoding="utf-8"))
    accepted, rejected, duplicates = clean(
        rows, ("session_key", "driver_number", "lap_number"), validate
    )
    write_csv(
        output / "fact_laps.csv",
        [
            {
                k: r[k]
                for k in ("session_key", "driver_number", "lap_number", "lap_duration")
            }
            for r in accepted
        ],
        ["session_key", "driver_number", "lap_number", "lap_duration"],
    )
    database = build(
        HERE,
        output,
        [
            (
                "dim_sessions",
                ["session_key"],
                [
                    dict(session_key=k)
                    for k in sorted({r["session_key"] for r in accepted})
                ],
            ),
            (
                "dim_session_drivers",
                ["session_key", "driver_number"],
                [
                    dict(session_key=s, driver_number=d)
                    for s, d in sorted(
                        {(r["session_key"], r["driver_number"]) for r in accepted}
                    )
                ],
            ),
            (
                "fact_laps",
                ["session_key", "driver_number", "lap_number", "lap_duration"],
                accepted,
            ),
        ],
    )
    query(database, HERE / "sql/driver_rankings.sql", output / "driver_rankings.csv")
    groups = defaultdict(list)
    for row in accepted:
        groups[(row["session_key"], row["driver_number"])].append(row["lap_duration"])
    summary = []
    for (session, driver), values in sorted(groups.items()):
        mid = median(values)
        summary.append(
            dict(
                session_key=session,
                driver_number=driver,
                timed_laps=len(values),
                median_seconds=round(mid, 3),
                best_seconds=min(values),
                lap_std_seconds=round(pstdev(values), 3),
                median_abs_deviation_seconds=round(
                    median(abs(v - mid) for v in values), 3
                ),
            )
        )
    columns = [
        "session_key",
        "driver_number",
        "timed_laps",
        "median_seconds",
        "best_seconds",
        "lap_std_seconds",
        "median_abs_deviation_seconds",
    ]
    write_csv(output / "driver_pace.csv", summary, columns)
    report = audit(output, source, rows, accepted, rejected, duplicates)
    lines = [
        "# F1 lap quality and pace",
        "",
        f"Source rows: {len(rows)}. Analysis-ready laps: {len(accepted)}. Excluded: {len(rejected)}.",
        "",
        "| Driver number | Timed laps | Median lap (s) | MAD (s) |",
        "| --- | --- | --- | --- |",
    ]
    for r in sorted(summary, key=lambda r: r["median_seconds"]):
        lines.append(
            f'| {r["driver_number"]} | {r["timed_laps"]} | {r["median_seconds"]} | {r["median_abs_deviation_seconds"]} |'
        )
    lines += [
        "",
        "Descriptive session summary only. Fuel, tyres, traffic, weather, and run plans are uncontrolled. Exclusions include ordinary untimed and pit-out laps, not just source errors. No race-strategy or driver-ability conclusion is justified.",
    ]
    (output / "findings.md").write_text("\n".join(lines), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
