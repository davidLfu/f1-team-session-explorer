"""Shared file contracts, key checks, and auditable batch outputs. Python 3.10+."""

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


def read_csv(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows, columns):
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def clean(rows, key_fields, validator):
    """Return (accepted, rejected, duplicate_count), accounting for every input.

    Validate before reserving a key: an invalid early record must not block a
    later valid one. Exact repeats are skipped; conflicting valid payloads are
    quarantined because the source does not provide an authoritative version.
    """
    accepted, rejected, seen = [], [], {}
    duplicates = 0
    for index, row in enumerate(rows, 1):
        reason = validator(row)
        if reason is None:
            key = tuple(row[field] for field in key_fields)
            if key in seen:
                if seen[key] == row:
                    duplicates += 1
                    continue
                reason = "conflicting payload for existing key"
            else:
                seen[key] = row
        if reason:
            rejected.append(dict(row_number=index, reason=reason, record=row))
        else:
            accepted.append(row)
    assert len(rows) == len(accepted) + len(rejected) + duplicates
    return accepted, rejected, duplicates


def audit(output, source, rows, accepted, rejected, duplicates):
    """Reconcile row counts and save source identity plus rejected payloads."""
    assert (
        len(rows) == len(accepted) + len(rejected) + duplicates
    ), "Unaccounted input records"
    report = dict(
        source=str(source.name),
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        input_rows=len(rows),
        accepted_rows=len(accepted),
        rejected_rows=len(rejected),
        duplicate_rows=duplicates,
        rejection_reasons=dict(Counter(r["reason"] for r in rejected)),
    )
    (output / "quality_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    (output / "quarantine.json").write_text(
        json.dumps(rejected, indent=2), encoding="utf-8"
    )
    return report


def wilson(wins, total):
    """95% Wilson interval for a binomial proportion; descriptive, not causal."""
    if not total:
        return None, None
    z = 1.959963984540054
    p = wins / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    radius = (
        z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    )
    return round(center - radius, 4), round(center + radius, 4)
