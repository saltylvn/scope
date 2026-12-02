-- Contacts created in the last 90 days and how fast someone first reached out.
-- In target: first outbound activity within 60 minutes (business hours come in task 4.3).
WITH first_out AS (
  SELECT contact_id, min(occurred_at) AS first_response_at
  FROM activities
  WHERE direction = 'outbound' AND contact_id IS NOT NULL
  GROUP BY contact_id
)
SELECT
  c.id,
  c.company_id,
  co.name AS company_name,
  c.source,
  c.created_at,
  f.first_response_at,
  CAST(floor(epoch(f.first_response_at - c.created_at) / 60) AS BIGINT) AS response_minutes,
  CASE
    WHEN f.first_response_at IS NULL THEN 'waiting'
    WHEN f.first_response_at <= c.created_at + INTERVAL 60 MINUTE THEN 'in_target'
    ELSE 'slow'
  END AS status,
  date_diff('hour', c.created_at, coalesce(f.first_response_at, m.now_ts)) AS hours_open
FROM contacts c
CROSS JOIN meta m
LEFT JOIN companies co ON co.id = c.company_id
LEFT JOIN first_out f ON f.contact_id = c.id
WHERE c.created_at >= m.now_ts - INTERVAL 90 DAY
ORDER BY c.created_at DESC, c.id
