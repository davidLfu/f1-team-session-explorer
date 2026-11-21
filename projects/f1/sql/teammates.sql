-- Compare within session and compound; suppress tiny samples.
SELECT a.session_key,a.session_name,a.team_name,a.compound,
       a.full_name AS driver_a,b.full_name AS driver_b,
       a.timed_laps AS laps_a,b.timed_laps AS laps_b,
       a.median_seconds AS median_a,b.median_seconds AS median_b,
       ROUND(a.median_seconds-b.median_seconds,3) AS a_minus_b_seconds
FROM driver_compound_pace a JOIN driver_compound_pace b
 ON a.session_key=b.session_key AND a.team_name=b.team_name
 AND a.compound=b.compound AND a.driver_number < b.driver_number
WHERE a.timed_laps >= :min_laps AND b.timed_laps >= :min_laps
 AND (:session IS NULL OR a.session_key=:session)
 AND (:team IS NULL OR a.team_name=:team)
ORDER BY a.session_key,a.team_name,a.compound;
