-- Activity counts per week (the last 26 weeks), by type and direction, for the weekly review.
SELECT
  date_trunc('week', a.occurred_at)::DATE AS week,
  a.type,
  a.direction,
  count(*) AS activities
FROM activities a CROSS JOIN meta m
WHERE a.occurred_at >= m.now_ts - INTERVAL 182 DAY
GROUP BY ALL
ORDER BY week, a.type, a.direction
