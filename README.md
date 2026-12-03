<p align="center">
  <img src="docs/cover.png" alt="F1 Team & Session Explorer - illustrated project cover" width="880">
</p>

# F1 Team & Session Explorer

Reproducible session analysis with Python, SQLite, Streamlit and Power BI.

[![Project checks](https://github.com/davidLfu/f1-team-session-explorer/actions/workflows/checks.yml/badge.svg)](https://github.com/davidLfu/f1-team-session-explorer/actions/workflows/checks.yml)

[Quick start](#try-the-saved-example) · [Power BI](powerbi/README.md) · [Walkthrough](docs/walkthrough.md) · [PDF guide](docs/walkthrough.pdf) · [Code map](projects/f1/README.md)

---

Practice lap times are easy to rank and harder to compare fairly. Drivers use different tyres, complete different numbers of laps and follow different run plans. This project makes it easier to look at those differences before drawing a conclusion from a timing sheet.

The app explores team, driver, teammate, stint and lap data from Singapore 2023 Practice 1 and Practice 2. Its main engineering focus is reproducibility: keeping the original source files, recording the analysis settings and making sure an interrupted build does not replace the last usable result.

### At a glance

| Source | Included example | Analysis focus |
| --- | --- | --- |
| OpenF1 historical data | Singapore 2023 FP1 + FP2 | Reproducibility and team comparisons |

**Saved snapshot:** 950 source laps / 803 accepted laps / 413 pace-filtered laps.

## Try the saved example

Open this repository folder in a terminal. Python 3.10+ is required; the pipeline itself has no external dependencies.

```sh
python projects/f1/tool.py build
python projects/f1/tool.py report teams --session 9158 --team Ferrari
```

This uses the included OpenF1 snapshot, so you do not need an API key or a network connection. The build prints the folder containing the new database and reports. The report command then shows Ferrari's Practice 1 summaries.

For the app, run these commands from the same folder on Windows:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-app.txt
.venv/Scripts/python.exe -m streamlit run projects/app.py
```

On macOS/Linux, use `.venv/bin/python` instead. Open the local URL printed by Streamlit. Start with Practice 1, Ferrari and Drivers; compare sample counts and compounds, then inspect the individual laps behind the medians. Keep the terminal running while using the app.

## Power BI report

An editable two-page Power BI project is included alongside the Streamlit app. It has related data tables, slicers and DAX measures, with a Python exporter that reuses this project's SQL pipeline. See the [Power BI setup and model guide](powerbi/README.md) for opening and refreshing it. Desktop rendering and refresh still need verification in Power BI Desktop; the definitions and exported data have been checked separately.

## How the result is built

`ingest.py` saves session, driver, lap and stint data with a manifest of file hashes and counts. `transform.py` validates those records and attaches tyre context by matching each lap to a stint range for the same driver and session. If ranges overlap, the lap stays inspectable but does not enter a compound comparison.

SQL calculates the summaries in SQLite. The default pace filter keeps laps within 1.07 times each driver's best accepted lap in the same session and compound. A valid but slow lap can therefore appear in the lap report while being absent from a pace summary. The filter is an analysis heuristic, not an official classification rule.

Every build writes a new run folder. Only after the database and reports finish does it update `projects/f1/output/explorer/current.json`. The app follows that pointer. A failed later build leaves the previous completed result available.

## What the example shows

The bundled snapshot contains 950 source laps, of which 803 pass validation and 413 enter the default pace comparison. All 803 accepted laps have one unambiguous stint match in this snapshot. The [walkthrough](docs/walkthrough.md) explains what those counts mean and how to change the threshold without overwriting your default analysis.

Team means are weighted by lap count. Teammate gaps compare medians and require at least three eligible laps per driver by default. Neither controls for fuel, traffic, weather or practice run plans, so a faster observed median is not evidence of a driver's underlying skill advantage.

## Where to read next

- [Walkthrough, with setup and worked examples](docs/walkthrough.md) / [PDF version](docs/walkthrough.pdf)
- [Code reading map](projects/f1/README.md)
- [Design and recovery details](projects/f1/ARCHITECTURE.md)

`projects/f1/tool.py` is the current explorer entry point. `projects/f1/pipeline.py` is an earlier one-session exercise retained with its tests. `python projects/run_all.py` builds both.

After building, run `python -m unittest discover -s tests -v`. There are 18 pipeline tests and one optional Streamlit test at this revision. GitHub Actions builds the example and runs both kinds of checks.

## Scope and attribution

This is a historical batch-analysis project, not a live race feed or a production service. The data comes from [OpenF1](https://openf1.org/docs/), an unofficial source. Source URLs and retrieval metadata are included in the snapshot manifest. Cover artwork is an illustration rather than an app screenshot.

Developed with AI assistance as a student portfolio project. The documentation describes the implemented behavior and the assumptions needed to interpret it.

---

**More projects:** [NFL Team & Game Explorer](https://github.com/davidLfu/nfl-team-game-explorer) · [VALORANT Round-Event Analytics](https://github.com/davidLfu/valorant-round-event-analytics)
