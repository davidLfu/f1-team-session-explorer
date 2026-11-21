# F1 design notes

These notes expand the implementation behind [the walkthrough](../../docs/walkthrough.md). File references are relative to `projects/f1` unless stated otherwise.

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
