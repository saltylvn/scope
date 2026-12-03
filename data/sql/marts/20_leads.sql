-- Contacts created in the last 90 days and how fast someone first reached out (task 4.3).
--
-- Speed is counted in business minutes: only the minutes inside the org's working hours, on its
-- working days, in its own time zone (meta: time_zone, business_days, day_start_minute,
-- day_end_minute). A lead that arrives on Friday evening and hears back at 9:10 on Monday took
-- 10 business minutes. The wall-clock minutes are kept beside it.
--
-- Time-zone conversion needs DuckDB's ICU, which the pipeline has and the browser does not, so it
-- happens here; the browser only reads the result.
WITH first_out AS (
  SELECT contact_id, min(occurred_at) AS first_response_at
  FROM activities
  WHERE direction = 'outbound' AND contact_id IS NOT NULL
  GROUP BY contact_id
),
spans AS (
  SELECT
    c.id,
    timezone(m.time_zone, c.created_at) AS start_local,
    timezone(m.time_zone, coalesce(f.first_response_at, m.now_ts)) AS end_local
  FROM contacts c
  CROSS JOIN meta m
  LEFT JOIN first_out f ON f.contact_id = c.id
  WHERE c.created_at >= m.now_ts - INTERVAL 90 DAY
),
days AS (
  SELECT s.id, s.start_local, s.end_local, d.day
  FROM spans s,
    LATERAL (
      SELECT CAST(unnest(generate_series(
        date_trunc('day', s.start_local), date_trunc('day', s.end_local), INTERVAL 1 DAY))
        AS TIMESTAMP) AS day
    ) d
),
business AS (
  SELECT
    days.id,
    sum(greatest(0,
      epoch(
        least(days.end_local, days.day + to_minutes(m.day_end_minute))
        - greatest(days.start_local, days.day + to_minutes(m.day_start_minute))
      ) / 60
    )) AS minutes
  FROM days CROSS JOIN meta m
  WHERE list_contains(m.business_days, isodow(days.day))
  GROUP BY days.id
)
SELECT
  c.id,
  c.company_id,
  co.name AS company_name,
  c.source,
  c.created_at,
  f.first_response_at,
  CAST(floor(epoch(f.first_response_at - c.created_at) / 60) AS BIGINT) AS response_minutes,
  CASE WHEN f.first_response_at IS NOT NULL
    THEN CAST(floor(coalesce(b.minutes, 0)) AS BIGINT) END AS business_response_minutes,
  CAST(floor(coalesce(b.minutes, 0)) AS BIGINT) AS business_minutes_open,
  CASE
    WHEN f.first_response_at IS NULL THEN 'waiting'
    WHEN coalesce(b.minutes, 0) <= m.lead_target_minutes THEN 'in_target'
    ELSE 'slow'
  END AS status,
  f.first_response_at IS NULL AND coalesce(b.minutes, 0) > m.lead_target_minutes AS is_overdue,
  date_diff('hour', c.created_at, coalesce(f.first_response_at, m.now_ts)) AS hours_open
FROM contacts c
CROSS JOIN meta m
LEFT JOIN companies co ON co.id = c.company_id
LEFT JOIN first_out f ON f.contact_id = c.id
LEFT JOIN business b ON b.id = c.id
WHERE c.created_at >= m.now_ts - INTERVAL 90 DAY
ORDER BY c.created_at DESC, c.id
