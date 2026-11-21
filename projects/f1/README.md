# F1 Team & Session Explorer

A reusable Python/SQL analysis tool for an analyst exploring team and driver performance within historical F1 sessions. The upgraded explorer is the primary F1 project; `pipeline.py` and the original SQL reports remain as the tested baseline demo.

## Quick start

From the portfolio root:

```text
python projects/f1/tool.py build
python projects/f1/tool.py report teams --session 9158 --team Ferrari
python projects/f1/tool.py report teammates --session 9158 --team Ferrari --min-laps 3
python projects/f1/tool.py report stints --session 9159 --team McLaren
```

Use `python projects/f1/tool.py report laps --session 9158 --team Ferrari` for accepted lap records including those excluded by the pace heuristic. No network requests occur during a build or report.

Launch the local interactive explorer with `.venv/Scripts/python.exe -m streamlit run projects/app.py`. See [the main run guide](https://github.com/davidLfu/sports-data-portfolio/blob/main/START_HERE.md) for environment setup and testing.

## Real data included

The versioned snapshot contains Singapore 2023 Practice 1 (9158) and Practice 2 (9159), downloaded from [OpenF1](https://openf1.org/docs/). Eight source files cover session metadata, drivers, laps and stints. Their manifest preserves source URLs, retrieval time, counts and hashes. There are 950 source laps, 803 accepted laps and 413 heuristic pace laps under the default 1.07 ratio. All 803 accepted laps have unambiguous stint matches in this snapshot. These counts describe source coverage, not proof of complete event coverage.

## Download another session set

```text
python projects/f1/tool.py ingest --sessions 9158 9159
python projects/f1/tool.py build --pace-ratio 1.07
```

Replace the session keys with historical IDs from OpenF1. A download publishes the snapshot pointer only after all endpoints succeed. A build publishes its run pointer only after the database and reports succeed. Choose a previous manifest directory explicitly with `build --snapshot PATH`. The selected snapshot replaces the analysis scope; it does not merge historical snapshots automatically.

## Analysis available

- Session and team filtering through bound SQL parameters.
- Driver/compound medians, means, sample counts and descriptive window-function ranks.
- Team/compound lap-weighted pace summaries.
- Teammate comparisons with minimum sample thresholds.
- Stint breakdowns and estimated tyre age at lap start.
- Individual-lap tables and charts, CSV downloads, quality and provenance inspection.

The latest completed bundle is referenced by `output/explorer/current.json`; the run directory contains `warehouse.sqlite`, five report CSVs, quarantine, quality JSON and findings. The app resolves that pointer rather than guessing the newest directory.

## Engineering and interpretation

Read [ARCHITECTURE.md](ARCHITECTURE.md) for contracts, keys, range joins, retry policy, medians, pace filtering, publication and failure recovery. Practice timing is strongly affected by tyre age, fuel, traffic and run plans; those are not controlled. No official ranking, strategy optimization or causal claim is made. Retain attribution and review upstream terms before public redistribution. OpenF1 is unofficial and is not affiliated with Formula 1.

This project was developed with AI assistance. Review the code and implement a documented contribution before presenting independent ownership.
