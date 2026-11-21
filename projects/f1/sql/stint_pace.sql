SELECT session_key,session_name,team_name,full_name,stint_number,compound,
       COUNT(*) AS timed_laps,MIN(lap_number) AS first_accepted_lap,
       MAX(lap_number) AS last_accepted_lap,MIN(tyre_age_laps) AS first_tyre_age,
       ROUND(AVG(lap_duration),3) AS mean_seconds,MIN(lap_duration) AS best_seconds
FROM lap_context WHERE stint_status='matched'
 AND (:session IS NULL OR session_key=:session) AND (:team IS NULL OR team_name=:team)
GROUP BY session_key,driver_number,stint_number
ORDER BY session_key,team_name,full_name,stint_number;
