CREATE TABLE dim_sessions (
    session_key INTEGER PRIMARY KEY CHECK (session_key > 0)
);
-- Driver number is scoped to a session; it is not a permanent person ID.
CREATE TABLE dim_session_drivers (
    session_key INTEGER NOT NULL REFERENCES dim_sessions(session_key),
    driver_number INTEGER NOT NULL CHECK (driver_number > 0),
    PRIMARY KEY (session_key, driver_number)
);
CREATE TABLE fact_laps (
    session_key INTEGER NOT NULL,
    driver_number INTEGER NOT NULL,
    lap_number INTEGER NOT NULL CHECK (lap_number > 0),
    lap_duration REAL NOT NULL CHECK (lap_duration > 0),
    PRIMARY KEY (session_key, driver_number, lap_number),
    FOREIGN KEY (session_key, driver_number)
        REFERENCES dim_session_drivers(session_key, driver_number)
);
CREATE INDEX idx_laps_session_duration ON fact_laps(session_key, lap_duration);
