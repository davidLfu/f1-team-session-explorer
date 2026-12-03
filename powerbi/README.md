# F1 in Power BI

Two pages explore the saved Singapore 2023 practice sessions: **Team & driver pace** and **Individual laps**.

## Open the report

1. Download or clone the **whole repository**, keeping the folders together.
2. Install [Power BI Desktop for Windows](https://www.microsoft.com/en-us/power-platform/products/power-bi/desktop).
3. Open `powerbi/F1Explorer.pbip` in Desktop. If your version requires it, enable Power BI Project support under File > Options and settings > Options > Preview features, then restart.
4. Click **Refresh**. The model includes the saved example as embedded CSV data, so the first refresh does not need a local path or API key.
5. Follow the page suggestions below. Save your work in Desktop; you can also save a `.pbix` copy there.

These are editable PBIP project files, not screenshots or a prebuilt PBIX. The definitions were checked against Microsoft's JSON schemas and the exported data is covered by Python tests. **Power BI Desktop was unavailable during development, so opening, executing the DAX/Power Query, and checking the rendered visuals still need verification in Desktop.**

## Refresh from the Python exports

From the repository root:

```sh
python powerbi/export.py
```

This rebuilds the saved source data using the existing Python/SQL pipeline and writes CSV tables to `powerbi/data`. It does not fetch live data. Wait for the command to finish before refreshing Power BI.

In Desktop, use **Transform data > Manage parameters**, set `DataFolder` to the full path of your `powerbi/data` folder, then choose **Close & Apply**. For example, `C:\Projects\f1-team-session-explorer\powerbi\data`. Subsequent refreshes will read those CSVs.

Leaving `DataFolder` empty uses the original embedded example, even after you rerun Python. The embedded example is deliberately fixed; use the folder parameter to see updated exports. This is a local import report, not a live connection or an automatically scheduled Power BI Service refresh.

## How the pieces fit

`export.py` calls the existing pipeline rather than reimplementing its cleaning rules. CSV files are the bridge between SQLite and Power BI, so no SQLite ODBC driver is required. `manifest.json` records source information and exported counts.

The `.SemanticModel/model.bim` file contains the tables, relationships, Power Query loading steps and DAX measures. The `.Report` directory contains the page layouts. `measures.dax` is a readable reference copy of the measures already installed in the model; you do not need to paste them manually. If you change a measure in Desktop, update that reference copy too.

Python and SQL still do the data preparation. Power Query (M) reads the exported tables, and DAX calculates results under the report's current filters. The larger JSON files are Power BI's storage format, not extra Python code to learn.

## Start with these questions

On **Team & driver pace**, select one session and one tyre compound. Select Ferrari to compare its drivers, or clear Team to compare the field. Read the pace-lap count alongside the median: a small sample deserves caution. Mean and median pace intentionally stay blank when multiple sessions or compounds remain in context.

On **Individual laps**, select one session and driver to display the lap-time line. The table also includes accepted laps excluded by the pace filter. `is_pace_lap = 1` marks the laps used in pace summaries. A blank chart generally means you still have more than one driver or session selected.

## Model and calculations

| Table | One row represents | Relationship |
| --- | --- | --- |
| Sessions | A practice session | Filters Laps by session_key |
| Teams | A team | Filters Laps by team_name |
| Drivers | A driver in a session | Filters Laps by driver_key |
| Laps | An accepted driver lap in a session | Central fact table |

All relationships filter from the lookup table toward Laps. Driver numbers repeat across sessions, so `driver_key` combines session and driver number. The driver slicer uses a readable name, and the session selection determines which laps it can include.

The saved example contains **803 accepted laps**, **413 pace-filtered laps**, **2 sessions**, **40 driver-session records** and **10 teams**. Accepted laps and pace laps are different populations. Python/SQL sets pace eligibility using the project's existing threshold; Power BI does not invent a second filter.

Mean pace averages the eligible lap times; median pace takes their median. A team mean is weighted by its number of eligible laps, not an equal average of driver means. The lap chart includes all accepted laps under the current filters. Neither view controls for fuel, traffic or run plans, so it cannot establish who is intrinsically faster.

## Using another saved session snapshot

First collect a complete snapshot using the existing [F1 instructions](../projects/f1/README.md). Then export it:

```sh
python powerbi/export.py --snapshot path/to/complete/snapshot
```

Use the same table columns, set `DataFolder`, and refresh. The exporter replaces its CSV tables; it does not append every old run. The counts above only describe the bundled example.
