# F1 Team & Session Explorer
## 1. What this project is trying to answer

A practice-session timing sheet can tell you who set the fastest lap. It is much less useful for understanding how a team ran its session. A driver might complete a short run on soft tyres while a teammate spends most of the session on a different compound. Comparing their best times without that context is easy, but it does not answer a particularly useful question.

This project starts with a narrower question: within one session and tyre compound, what do the recorded laps look like for a team and its two drivers? The explorer lets you move from a team summary to driver statistics, teammate comparisons, stints and individual laps. You can check the observations behind a number instead of treating the summary as the whole story.

The included example uses OpenF1 data for Singapore 2023 Practice 1 and Practice 2, with session keys 9158 and 9159. There are 950 source laps. The validation rules accept 803; the default pace filter selects 413 of those for pace comparisons. These numbers describe this saved example, not every F1 session.

### Why the data pipeline matters

The interesting engineering problem is making the result repeatable. If a comparison changes, it should be possible to tell whether the source files changed, the filtering rule changed, or the report changed. That is why the project saves raw snapshots, records file hashes and keeps completed analysis runs in separate folders.

Python handles downloads, validation, file management and loading. SQLite holds related records and calculates the summaries. Streamlit is the interface for exploring those results. The analysis can also run entirely from the command line.

### What the project cannot tell you

A lower median lap time does not establish that a driver or car is better. Fuel loads, traffic, weather and run plans are not controlled. Tyre age is displayed, but the comparisons are not adjusted for it. Think of this as a way to inspect practice data and ask better questions, rather than a model of true race pace.

This is a student portfolio project developed with AI assistance. The design, calculations and limitations are documented so the work can be inspected and explained.

---
# Get it running
## 2. Start with the saved example

Open the f1-team-session-explorer folder in VS Code using File > Open Folder. Open Terminal > New Terminal there. The commands below are relative to that folder, not to projects/f1. Python 3.10 or later is needed for the pipeline.

```text
python projects/f1/tool.py build
python projects/f1/tool.py report teams --session 9158 --team Ferrari
```

The first command reads the bundled snapshot and builds a new analysis run. It does not contact OpenF1. The second reads the published database and prints Ferrari's team summaries for Practice 1. A successful build prints the new run's folder.

To open the app on Windows, set up its optional dependencies once:

```text
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-app.txt
.venv/Scripts/python.exe -m streamlit run projects/app.py
```

On macOS or Linux, replace .venv/Scripts/python.exe with .venv/bin/python. Open the local address printed in the terminal, usually http://localhost:8501. Leave the terminal running while you use the app; Ctrl+C stops it.

### A useful first pass through the app

Choose Practice 1, then Ferrari. Open Drivers and compare the compounds and sample counts before comparing medians. Next open Teammates. Finally, open Individual laps and look at one driver's lap sequence. A slow lap that disappears from a pace summary may still be present in this view because it passed validation but failed the pace filter.

Stints is useful for seeing how laps are grouped into tyre runs. Team pace combines eligible laps for each team and compound. It is a lap-weighted average: the driver with more eligible laps contributes more observations.

### If it does not open

If Python cannot find the script, check that the terminal is at the repository root. If Streamlit is missing, run the installation command with the same virtual-environment Python used to launch the app. If the app asks you to build the data, run tool.py build first. The app reads existing results; it does not build or download them for you.

---
# Follow one lap through the code
## 3. From source files to related tables

Start reading in projects/f1/tool.py. Its build_snapshot function coordinates the work. Follow its call to read_snapshot in ingest.py, then transform in transform.py. That gives you the main path through the project without having to read every file at once.

### The snapshot is the input contract

A snapshot contains sessions, drivers, laps and stints for each requested session. manifest.json lists the files, source URLs, retrieval times, row counts and SHA-256 hashes. A hash acts like a fingerprint of the file's bytes. read_snapshot checks those fingerprints before using the records. It also checks counts, session identities and the expected endpoint set. A hash proves the file matches the saved manifest; it does not prove OpenF1's data is correct or complete.

### Validate the parent before the child

transform.py accepts sessions first, then drivers, then stints and laps. A lap referring to a driver who was not accepted for that session cannot become a usable lap. contracts.py contains the field-level rules; transform.py adds these relationship checks. Invalid records go into quarantine with a reason. An exact repeated payload is counted as a duplicate; a different payload for an already accepted key is rejected as a conflict.

The identity of a lap is the combination of session_key, driver_number and lap_number. Driver number alone is not enough: lap 10 for driver 16 in Practice 1 is a different observation from lap 10 in Practice 2. A composite key makes that distinction explicit.

### Add the tyre context without duplicating the lap

For an illustrative driver, suppose stint 1 covers laps 2 through 8 and stint 2 covers laps 9 through 15. Lap 10 belongs to stint 2. The code searches ranges for the same driver and session and attaches a stint only when exactly one range matches.

No match produces a missing status; overlapping matches produce ambiguous. Those laps remain in the lap table with no assigned stint. They cannot enter compound-based pace comparisons. Choosing an arbitrary match could put a lap on the wrong tyre; joining every match could count it twice.

The database then enforces the relationships again through primary keys, foreign keys and checks in sql/explorer_schema.sql. Python explains why a record was rejected; SQLite prevents inconsistent rows from being loaded accidentally.

---
# Understand the calculations
## 4. Valid data and useful pace data are different

A valid timed lap can still be much slower than representative running. The default rule keeps laps within 1.07 times that driver's best accepted lap in the same session and compound. It is an adjustable analysis choice, not the sport's official 107-percent qualifying rule.

Suppose a driver's best accepted soft-tyre lap is 100 seconds. The default threshold is 107 seconds. A 106-second lap enters the pace comparison; a 120-second lap does not. The latter still appears in individual-lap and stint reports if it passed validation. Filtering it out of one calculation is different from declaring it invalid source data.

The pace_laps view calculates the reference best with MIN over groups of session, driver and compound. Partitioning matters: a driver's hard-tyre laps are not judged against their soft-tyre best, and Practice 1 is not mixed with Practice 2.

### Mean, median and teammate gaps

The mean adds the times and divides by the number of eligible laps. The median is the middle time after sorting. For illustrative times 100, 101, 102 and 106, the mean is 102.25 seconds and the median is 101.5. The SQL uses row numbers and group sizes to select the middle row or average the two middle rows. This handles both odd and even sample sizes.

A teammate gap is median A minus median B for the same session and compound. A negative result means A's observed median is lower. The default requires at least three pace laps for each driver. Three is a minimum reporting threshold, not evidence that the comparison is statistically convincing.

Team means weight each eligible lap equally. If one driver contributes ten laps and the other three, the result is not the simple average of their two driver means. Check timed_laps before interpreting either a team mean or a teammate gap.

### Check a design choice yourself

```text
python projects/f1/tool.py build --pace-ratio 1.05 --output tmp/f1-study
python projects/f1/tool.py report drivers --output tmp/f1-study
```

Compare this run's pace_laps count and driver medians with the default run. The app continues to use the default output directory. A tighter filter can change the sample as well as the estimate, so a cleaner-looking number is not automatically a better answer.

---
# Reproduce a result and recover a run
## 5. Why there are snapshots, runs and pointers

There are two separate stages. A snapshot saves source data. A run applies validation, a pace policy and SQL reports to a snapshot. You can rebuild the same source under a different policy without downloading it again.

projects/f1/data/snapshots/latest.json points to the latest completed snapshot. projects/f1/output/explorer/current.json points to the latest completed analysis run. Open current.json and follow its run value to find warehouse.sqlite, quality_report.json, quarantine.json, findings.md and five report CSVs.

tool.py builds each run in a new folder. It loads the database, checks foreign keys, writes the reports and only then replaces current.json. If report creation fails halfway through, the previous pointer remains usable. An incomplete folder may be left for inspection, but the app does not choose it just because it is newer.

### Refreshing the source is an explicit action

```text
python projects/f1/tool.py ingest --sessions 9158 9159
python projects/f1/tool.py build
```

The ingest command uses the network. Replace the session keys with the historical sessions you want. Each new snapshot contains exactly the requested session set; it does not append all earlier snapshots. To build an older source, use build --snapshot followed by that snapshot's directory.

### What resume actually means

After each endpoint download, ingest.py saves a checkpoint. If the connection fails, rerun the same ingest command with --resume followed by the printed incomplete snapshot directory. Use the same session list and destination. Completed files are checked against their saved hashes and counts before being reused; only unfinished endpoints are fetched.

Resume applies to downloads, not to a half-finished SQL transaction. A failed database build starts again from the saved snapshot. Corrupted checkpoints fail validation instead of being trusted. The downloader retries selected temporary HTTP and connection failures up to three attempts, but does not implement a production rate-limit service.

This design assumes one writer per output directory. It does not merge history, clean up old runs automatically or provide a live race feed. A resumed download may also contain endpoint responses captured at different times.

---
# Read, check and explain it
## 6. A practical route through the repository

Read tool.py for the overall sequence, ingest.py for source handling, contracts.py and transform.py for record decisions, and sql/explorer_schema.sql for the model and calculations. Then read analysis.py and its report SQL. Leave projects/app.py until last: it displays results, while the earlier files explain how those results were produced.

The original projects/f1/pipeline.py is a smaller one-session exercise retained for its existing tests. It is not the entry point for the newer explorer. python projects/run_all.py builds both; tool.py build builds the explorer directly. This distinction explains why some baseline reports contain 402 accepted laps while the two-session explorer contains 803.

### What the tests establish

```text
python -m unittest discover -s tests -v
```

The pipeline tests check examples such as even-sized medians, overlapping stint ranges, source tampering, repeated builds and interrupted downloads. An overlap test matters because a plausible-looking average can still be wrong if a join doubled the lap rows. A failed-build test matters because a good previous result should remain readable after a later attempt fails.

There are 18 pipeline tests and one optional app test in this standalone repository at this revision. The app test needs Streamlit installed and the saved example built first. GitHub Actions installs the app dependencies and runs the build and test suite. Passing tests demonstrates those checked behaviors, not that every upstream record or analytic conclusion is correct.

### Questions worth being able to answer

Take one Ferrari lap and find its session, driver and stint records. Explain why its key needs three fields. Then find a lap excluded by the pace policy and explain why it still belongs in the individual-lap report. Finally, explain what would remain visible if a new build failed before current.json changed.

### What would improve the project next

A useful next step is testing the sensitivity of the pace summaries across several sessions and thresholds, with sample counts shown alongside each comparison. Another is adding track-status context, with explicit rules for joining it to laps. Neither extension removes the need to discuss unobserved fuel loads or practice run plans.

Source: OpenF1, https://openf1.org/docs/. This is an independent analysis of an unofficial data source. It is not affiliated with Formula 1, its teams or OpenF1.
