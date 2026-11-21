# F1 explorer: design and decisions

## User and purpose

A sports analyst wants to inspect one team's session, compare teammates within a compound, and trace an aggregate back to its laps. The tool supports recurring analysis by selecting source sessions and report parameters instead of changing Python code.

## Module boundaries

| Module | Responsibility |
| --- | --- |
| `ingest.py` | Explicit OpenF1 downloads, bounded retry policy, versioned raw files and manifests |
| `contracts.py` | Record-level session, driver, stint and lap contracts |
| `transform.py` | Reconciled record outcomes, parent checks, stint-range joins and coverage |
| `tool.py` | CLI, database load, report bundle creation and publication pointer |
| `analysis.py` | Read-only SQL reports with bound filter parameters |
| `../app.py` | Streamlit interface shared with NFL |
| `sql/explorer_schema.sql` | Tables, constraints and reusable analysis views |
| `sql/team_pace.sql`, `teammates.sql`, `stint_pace.sql` | Analysis contracts |

## Source and ingestion

For each requested session, fetch session metadata, drivers, laps and stints. A manifest records source URLs, UTC retrieval time, counts and SHA-256 hashes. Readback verifies every hash, row count, session identity and expected endpoint entry. Sessions/drivers/laps must be nonempty at ingestion; missing stint data may be usable for lap inspection.

Three attempts are made for transport failures and HTTP 429/500/502/503/504, with short bounded exponential backoff. Other HTTP errors and invalid JSON fail explicitly. This is not a complete production rate-limit implementation: it does not interpret Retry-After or use a distributed quota. Failed downloads leave diagnostic files, but never update `latest.json`. Successful snapshots are retained rather than overwriting raw data.

## Grains and identifiers

Sessions use the source session key. Driver identity is scoped to `(session_key, driver_number)` so names and team membership can change between sessions without rewriting history. Source team names identify labels, not guaranteed permanent constructor entities across renames. Stints use `(session_key, driver_number, stint_number)` and laps use `(session_key, driver_number, lap_number)`.

## Transformation and join policy

Validate parents before children. Exact duplicate payloads are skipped; a differing payload for a valid prior key is quarantined, with first valid payload retained. There is no inferred correction winner. Invalid records remain in quarantine, and each endpoint reconciles input = accepted + rejected + duplicates.

Driver/session-indexed stint lists restrict range-join candidates. A lap gets a stint only when exactly one accepted stint range contains it. No matches means `missing`; multiple matches means `ambiguous`. Both remain in lap reports with null stint identity. They are excluded from compound reports rather than duplicated or arbitrarily assigned. There is no claim that zero missing joins proves complete source data.

## Pace policy

Valid timed laps still include slow running. Driver/team/teammate pace reports use a configurable ratio, default `1.07`, against each driver's best accepted lap **within the same session and compound**. The database stores the chosen ratio. This is an analysis heuristic, not an official lap-validity rule; all accepted laps remain inspectable in lap/stint reports.

SQL computes medians with ordered row numbers, including even-size groups, and ranks within session and compound. Team means are lap-weighted: a driver with more eligible laps contributes more observations. Teammate gaps compare median A minus median B and require a configurable minimum of three eligible laps per driver. Negative means A's median is lower; it does not establish a skill advantage. Estimated tyre age refers to the start of a lap.

## Publication and recovery

Build in a new `output/explorer/runs/<id>` directory. Commit the SQLite load, check foreign keys, then produce all CSVs, audit JSON and findings. Only after success atomically replace `current.json`. Readers resolve the published run and open its database read-only. Older runs remain available. A failed build leaves the prior run current; incomplete run directories can be investigated manually.

One writer per output/snapshot directory is assumed. No automatic cleanup policy exists. This is a full snapshot rebuild, not incremental ingestion, a live consumer, or a history-merging engine. Report generation and source loading are bounded by local memory and SQLite; distributed scale has not been demonstrated.

## Limits

No fuel, weather, traffic or track-status controls. Tyre age is displayed, not statistically adjusted. In-laps/cooldown laps are not conclusively classified by the ratio. Rejecting records can introduce selection bias. No official classification, causal inference, optimal-strategy or driver-skill conclusion follows. Team names are source labels, not cross-year master data. No live access is included; historical OpenF1 data is used with source attribution.

## Endpoint download recovery

Ingest checkpoints each completed endpoint with its hash, record count and retrieval timestamp. Use `python projects/f1/tool.py ingest --sessions 9158 9159 --resume PATH_TO_INCOMPLETE_SNAPSHOT` (and the same `--destination` if customized). Resume checks session selection and checkpoint integrity before fetching only unfinished endpoints. Corrupt checkpoint data fails explicitly; start a new snapshot in that case. Completed snapshots are immutable through resume. Endpoint timestamps may differ across a resumed download; this is a historical batch, not an atomic upstream snapshot. Builds restart from saved inputs and publish a new complete bundle rather than resuming partial SQL transactions.
