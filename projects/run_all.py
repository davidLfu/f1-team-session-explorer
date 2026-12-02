"""Run this standalone portfolio project, offline from stored snapshots."""

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(
        name + "_pipeline", HERE / name / "pipeline.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == "__main__":
    print(json.dumps(load("f1").run(), indent=2))
    sys.path.insert(0, str(HERE / "f1"))
    from tool import build_snapshot, latest_snapshot

    print("F1 explorer:", build_snapshot(latest_snapshot()))
