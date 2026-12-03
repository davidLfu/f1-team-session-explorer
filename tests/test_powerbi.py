"""Check the exported model inputs without requiring Power BI Desktop."""

import base64
import csv
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PowerBIExportTests(unittest.TestCase):
    def test_export_and_model_agree(self):
        spec = importlib.util.spec_from_file_location(
            "powerbi_export", ROOT / "powerbi/export.py"
        )
        exporter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(exporter)
        model = json.loads(
            next((ROOT / "powerbi").glob("*.SemanticModel/model.bim")).read_text()
        )["model"]
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            result = exporter.export_data(folder)
            self.assertEqual(result["tables"], EXPECTED)
            tables = {}
            for table in model["tables"]:
                name = table["name"]
                path = folder / (name + ".csv")
                with path.open(newline="", encoding="utf-8") as handle:
                    reader = csv.DictReader(handle)
                    self.assertEqual(
                        reader.fieldnames, [c["sourceColumn"] for c in table["columns"]]
                    )
                    tables[name] = list(reader)
                # Initial embedded refresh and subsequent folder refresh start with the same data.
                expression = table["partitions"][0]["source"]["expression"]
                encoded = next(
                    line for line in expression if "Binary.FromText" in line
                ).split('"')[1]
                self.assertEqual(base64.b64decode(encoded), path.read_bytes())
            for relation in model["relationships"]:
                parent = [
                    row[relation["toColumn"]] for row in tables[relation["toTable"]]
                ]
                self.assertEqual(
                    len(parent), len(set(parent)), "Lookup keys must be unique"
                )
                self.assertNotIn("", parent)
                children = {
                    row[relation["fromColumn"]] for row in tables[relation["fromTable"]]
                }
                self.assertTrue(
                    children <= set(parent), "Every fact row needs a matching lookup"
                )
            self.check_sport(tables)
            first = {p.name: p.read_bytes() for p in folder.iterdir()}
            exporter.export_data(folder)
            self.assertEqual(first, {p.name: p.read_bytes() for p in folder.iterdir()})

    def test_visual_fields_exist(self):
        model = json.loads(
            next((ROOT / "powerbi").glob("*.SemanticModel/model.bim")).read_text()
        )["model"]
        tables = {t["name"]: t for t in model["tables"]}
        for path in (ROOT / "powerbi").rglob("visual.json"):
            visual = json.loads(path.read_text())["visual"]
            for role in visual["query"]["queryState"].values():
                for projection in role["projections"]:
                    kind, field = next(iter(projection["field"].items()))
                    table = tables[field["Expression"]["SourceRef"]["Entity"]]
                    members = table["measures" if kind == "Measure" else "columns"]
                    self.assertIn(
                        field["Property"], [m["name"] for m in members], str(path)
                    )

    def check_sport(self, tables):
        laps = tables["Laps"]
        self.assertEqual(sum(int(row["is_pace_lap"]) for row in laps), 413)
        keys = [(r["session_key"], r["driver_number"], r["lap_number"]) for r in laps]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(float(r["lap_duration"]) > 0 for r in laps))


EXPECTED = {"Sessions": 2, "Teams": 10, "Drivers": 40, "Laps": 803}
