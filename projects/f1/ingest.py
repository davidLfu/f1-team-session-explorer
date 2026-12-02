"""Versioned, auditable OpenF1 snapshots. Network access is always explicit."""

import hashlib
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LOG = logging.getLogger(__name__)
ENDPOINTS = ("sessions", "drivers", "laps", "stints")


def fetch_json(url, attempts=3, opener=urlopen, sleeper=time.sleep):
    for attempt in range(attempts):
        try:
            request = Request(url, headers={"User-Agent": "DavidFu-DataPortfolio/2.0"})
            with opener(request, timeout=30) as response:
                data = json.load(response)
            if not isinstance(data, list) or any(not isinstance(r, dict) for r in data):
                raise ValueError(f"Expected array of objects from {url}")
            return data
        except (HTTPError, URLError, TimeoutError) as exc:
            retryable = not isinstance(exc, HTTPError) or exc.code in (
                429,
                500,
                502,
                503,
                504,
            )
            if isinstance(exc, HTTPError):
                exc.close()
            if not retryable or attempt == attempts - 1:
                raise RuntimeError(f"Download failed: {url}: {exc}") from exc
            LOG.warning("Retry %s/%s: %s", attempt + 1, attempts, url)
            sleeper(min(2**attempt, 4))


def download(session_keys, destination, fetcher=fetch_json, resume=None):
    keys = sorted(set(session_keys))
    if not keys or any(type(k) is not int or k <= 0 for k in keys):
        raise ValueError("Supply positive integer session keys")
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    if resume is not None:
        snapshot = Path(resume).resolve()
        if snapshot.parent != destination.resolve():
            raise ValueError("Resume snapshot must belong to the destination directory")
        if (snapshot / "manifest.json").exists():
            raise ValueError(
                "Snapshot is already complete; build it or start a new download"
            )
        manifest = json.loads(
            (snapshot / "checkpoint.json").read_text(encoding="utf-8")
        )
        if manifest.get("schema_version") != 1 or manifest.get("session_keys") != keys:
            raise ValueError("Resume checkpoint does not match requested sessions")
    else:
        name = (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + "-"
            + uuid.uuid4().hex[:8]
        )
        snapshot = destination / name
        snapshot.mkdir()
        manifest = dict(
            schema_version=1,
            fetched_at_utc=datetime.now(timezone.utc).isoformat(),
            session_keys=keys,
            provider="OpenF1",
            files=[],
        )
        save_checkpoint(snapshot, manifest)
    LOG.info("Snapshot directory (use --resume after interruption): %s", snapshot)
    completed = {}
    for entry in manifest["files"]:
        pair = (entry["session_key"], entry["endpoint"])
        expected = f"{pair[0]}_{pair[1]}.json"
        if (
            pair[0] not in keys
            or pair[1] not in ENDPOINTS
            or pair in completed
            or entry["path"] != expected
        ):
            raise ValueError("Invalid checkpoint entry")
        payload = (snapshot / expected).read_bytes()
        rows = json.loads(payload)
        if (
            hashlib.sha256(payload).hexdigest() != entry["sha256"]
            or not isinstance(rows, list)
            or len(rows) != entry["records"]
            or any(
                not isinstance(r, dict) or r.get("session_key") != pair[0] for r in rows
            )
        ):
            raise ValueError("Checkpoint file integrity mismatch; start a new snapshot")
        completed[pair] = entry
    for key in keys:
        for endpoint in ENDPOINTS:
            if (key, endpoint) in completed:
                continue
            url = f"https://api.openf1.org/v1/{endpoint}?session_key={key}"
            rows = fetcher(url)
            if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
                raise ValueError("Expected an array of records")
            if endpoint != "stints" and not rows:
                raise ValueError(
                    f"No {endpoint} data for session {key}; snapshot not published"
                )
            if any(r.get("session_key") != key for r in rows):
                raise ValueError(f"Unexpected session in {endpoint} response")
            filename = f"{key}_{endpoint}.json"
            payload = json.dumps(rows, indent=2, allow_nan=False).encode("utf-8")
            (snapshot / filename).write_bytes(payload)
            manifest["files"].append(
                dict(
                    path=filename,
                    endpoint=endpoint,
                    session_key=key,
                    source_url=url,
                    records=len(rows),
                    sha256=hashlib.sha256(payload).hexdigest(),
                    fetched_at_utc=datetime.now(timezone.utc).isoformat(),
                )
            )
            save_checkpoint(snapshot, manifest)
            LOG.info("Saved %s: %s rows", filename, len(rows))
    (snapshot / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    pointer = destination / "latest.tmp"
    pointer.write_text(json.dumps(dict(snapshot=snapshot.name)), encoding="utf-8")
    pointer.replace(destination / "latest.json")
    return snapshot


def read_snapshot(snapshot):
    snapshot = Path(snapshot).resolve()
    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1:
        raise ValueError("Unsupported snapshot version")
    data = {endpoint: [] for endpoint in ENDPOINTS}
    pairs = set()
    for entry in manifest["files"]:
        path = (snapshot / entry["path"]).resolve()
        if not path.is_relative_to(snapshot):
            raise ValueError("Snapshot path escapes its directory")
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != entry["sha256"]:
            raise ValueError(f"Snapshot hash mismatch: {entry['path']}")
        rows = json.loads(payload)
        endpoint, key = entry["endpoint"], entry["session_key"]
        if endpoint not in data or (key, endpoint) in pairs:
            raise ValueError("Invalid or duplicate manifest entry")
        if (
            not isinstance(rows, list)
            or len(rows) != entry["records"]
            or any(not isinstance(r, dict) or r.get("session_key") != key for r in rows)
        ):
            raise ValueError("Snapshot count or session mismatch")
        pairs.add((key, endpoint))
        data[endpoint].extend(rows)
    if pairs != {
        (key, endpoint) for key in manifest["session_keys"] for endpoint in ENDPOINTS
    }:
        raise ValueError("Incomplete snapshot manifest")
    return manifest, data


def save_checkpoint(snapshot, manifest):
    temporary = snapshot / "checkpoint.tmp"
    temporary.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    temporary.replace(snapshot / "checkpoint.json")
