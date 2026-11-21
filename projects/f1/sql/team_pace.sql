-- Lap-weighted mean; sessions and compounds never pooled together.
SELECT session_key,session_name,team_name,compound,
       COUNT(*) AS timed_laps,COUNT(DISTINCT driver_number) AS represented_drivers,
       ROUND(AVG(lap_duration),3) AS mean_seconds,
       MIN(lap_duration) AS best_seconds
FROM pace_laps
WHERE stint_status='matched' AND (:session IS NULL OR session_key=:session)
  AND (:team IS NULL OR team_name=:team)
GROUP BY session_key,team_name,compound
ORDER BY session_key,compound,mean_seconds,team_name;
