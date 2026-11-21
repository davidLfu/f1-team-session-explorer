-- One row per session/driver, ranked within session by best accepted lap.
WITH pace AS (
    SELECT d.session_key, d.driver_number, COUNT(*) AS timed_laps,
           MIN(l.lap_duration) AS best_seconds,
           ROUND(AVG(l.lap_duration), 3) AS mean_seconds
    FROM dim_session_drivers d
    JOIN fact_laps l USING (session_key, driver_number)
    GROUP BY d.session_key, d.driver_number
)
SELECT *, DENSE_RANK() OVER (
    PARTITION BY session_key ORDER BY best_seconds
) AS best_lap_rank,
ROUND(best_seconds - MIN(best_seconds) OVER (
    PARTITION BY session_key
), 3) AS gap_to_session_best_seconds
FROM pace
ORDER BY session_key, best_lap_rank, driver_number;
