PRAGMA foreign_keys = ON;
CREATE TABLE analysis_policy (pace_ratio REAL NOT NULL CHECK(pace_ratio >= 1));
CREATE TABLE sessions (
 session_key INTEGER PRIMARY KEY, meeting_key INTEGER NOT NULL,
 session_name TEXT NOT NULL, session_type TEXT NOT NULL,
 circuit_short_name TEXT NOT NULL, date_start TEXT NOT NULL
);
CREATE TABLE teams (team_name TEXT PRIMARY KEY NOT NULL);
CREATE TABLE session_drivers (
 session_key INTEGER NOT NULL REFERENCES sessions(session_key),
 driver_number INTEGER NOT NULL CHECK(driver_number > 0),
 full_name TEXT NOT NULL, team_name TEXT NOT NULL REFERENCES teams(team_name),
 PRIMARY KEY(session_key, driver_number)
);
CREATE TABLE stints (
 session_key INTEGER NOT NULL, driver_number INTEGER NOT NULL,
 stint_number INTEGER NOT NULL CHECK(stint_number > 0),
 lap_start INTEGER NOT NULL CHECK(lap_start > 0), lap_end INTEGER NOT NULL,
 compound TEXT NOT NULL, tyre_age_at_start INTEGER CHECK(tyre_age_at_start >= 0),
 PRIMARY KEY(session_key, driver_number, stint_number),
 FOREIGN KEY(session_key, driver_number) REFERENCES session_drivers(session_key, driver_number),
 CHECK(lap_end >= lap_start)
);
CREATE TABLE laps (
 session_key INTEGER NOT NULL, driver_number INTEGER NOT NULL,
 lap_number INTEGER NOT NULL CHECK(lap_number > 0),
 lap_duration REAL NOT NULL CHECK(lap_duration > 0),
 stint_number INTEGER, stint_status TEXT NOT NULL CHECK(stint_status IN ('matched','missing','ambiguous')),
 PRIMARY KEY(session_key, driver_number, lap_number),
 FOREIGN KEY(session_key, driver_number) REFERENCES session_drivers(session_key, driver_number),
 FOREIGN KEY(session_key, driver_number, stint_number) REFERENCES stints(session_key, driver_number, stint_number),
 CHECK((stint_status = 'matched' AND stint_number IS NOT NULL) OR (stint_status <> 'matched' AND stint_number IS NULL))
);
CREATE INDEX idx_driver_team ON session_drivers(team_name, session_key);
CREATE INDEX idx_stints_compound ON stints(compound, session_key);
CREATE VIEW lap_context AS
SELECT l.*, d.full_name, d.team_name, s.session_name, s.session_type,
       s.circuit_short_name, t.compound, t.tyre_age_at_start,
       CASE WHEN t.tyre_age_at_start IS NOT NULL
            THEN t.tyre_age_at_start + l.lap_number - t.lap_start END AS tyre_age_laps
FROM laps l JOIN session_drivers d USING(session_key,driver_number)
JOIN sessions s USING(session_key)
LEFT JOIN stints t USING(session_key,driver_number,stint_number);
-- Median is calculated in SQLite using row numbers, including even-size groups.
CREATE VIEW pace_laps AS
WITH marked AS (
 SELECT *, MIN(lap_duration) OVER(PARTITION BY session_key,driver_number,compound) AS reference_best
 FROM lap_context WHERE stint_status='matched'
)
SELECT * FROM marked WHERE lap_duration <= reference_best * (SELECT pace_ratio FROM analysis_policy);
CREATE VIEW driver_compound_pace AS
WITH ordered AS (
 SELECT *, ROW_NUMBER() OVER(PARTITION BY session_key,driver_number,compound ORDER BY lap_duration,lap_number) AS rn,
 COUNT(*) OVER(PARTITION BY session_key,driver_number,compound) AS n
 FROM pace_laps
), summary AS (
 SELECT session_key,session_name,team_name,driver_number,full_name,compound,
 COUNT(*) AS timed_laps, MIN(lap_duration) AS best_seconds,
 ROUND(AVG(lap_duration),3) AS mean_seconds,
 ROUND(AVG(CASE WHEN rn IN ((n+1)/2,(n+2)/2) THEN lap_duration END),3) AS median_seconds
 FROM ordered GROUP BY session_key,driver_number,compound
)
SELECT *, DENSE_RANK() OVER(PARTITION BY session_key,compound ORDER BY median_seconds) AS descriptive_pace_rank
FROM summary;
