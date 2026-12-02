# Reading the F1 code

[Project overview](../../README.md) · [Walkthrough](../../docs/walkthrough.md) · [PDF guide](../../docs/walkthrough.pdf)

Start with [the repository README](../../README.md) to run the example. The [walkthrough](../../docs/walkthrough.md) explains the pipeline with worked examples; [the PDF](../../docs/walkthrough.pdf) contains the same material.

## Read in execution order

| File | What to look for |
| --- | --- |
| `tool.py` | `build_snapshot`: how source reading, transformation, loading and report publication fit together. |
| `ingest.py` | `read_snapshot` checks hashes and manifest coverage; `download` and `save_checkpoint` handle explicit downloads and recovery. |
| `contracts.py` | What makes an individual session, driver, stint or lap usable. |
| `transform.py` | Parent validation, duplicate accounting and the three possible stint-join outcomes. |
| `sql/explorer_schema.sql` | Composite keys, `lap_context`, `pace_laps` and the median calculation. |
| `analysis.py` | How report names and bound session/team parameters become read-only queries. |
| `sql/team_pace.sql`, `sql/teammates.sql`, `sql/stint_pace.sql` | The specific grouping and sample rules for each report. |
| `../app.py` | How the standalone F1 interface selects and displays those reports. |

Paths in this table are relative to this folder. Commands in the main README are relative to the repository root.

## Two entry points, for different versions

`tool.py build` is the current two-session explorer. `pipeline.py` is the earlier one-session example with a smaller schema. It remains because the baseline validation and SQL tests still use it. `../run_all.py` builds both. The baseline's output database is not the explorer's current database.

For the explorer, follow `output/explorer/current.json` to a run directory. Avoid choosing a directory by modification time: a failed attempt may have created a newer incomplete folder. For architecture details, read [the design notes](ARCHITECTURE.md).
