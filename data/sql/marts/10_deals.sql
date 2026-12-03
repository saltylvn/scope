-- Every deal with the facts the screens drill into. A deal is stale when it is open and has
-- had neither a stage change nor any activity for 30 days.
WITH last_stage AS (
  SELECT deal_id, max(entered_at) AS stage_entered_at FROM deal_stage_history GROUP BY deal_id
),
last_touch AS (
  SELECT deal_id, max(occurred_at) AS last_activity_at
  FROM activities WHERE deal_id IS NOT NULL GROUP BY deal_id
)
SELECT
  d.id,
  d.company_id,
  c.name AS company_name,
  o.name AS owner_name,
  d.pipeline,
  d.stage,
  CAST(d.amount AS DOUBLE) AS amount,
  d.close_date,
  d.created_at,
  d.closed_at,
  d.is_won,
  d.deal_type,
  CASE WHEN d.is_won IS NULL THEN 'open' WHEN d.is_won THEN 'won' ELSE 'lost' END AS status,
  s.stage_entered_at,
  t.last_activity_at,
  date_diff('day', greatest(s.stage_entered_at, coalesce(t.last_activity_at, s.stage_entered_at)),
            m.now_ts) AS days_since_touch,
  (d.is_won IS NULL
    AND s.stage_entered_at < m.now_ts - INTERVAL 30 DAY
    AND (t.last_activity_at IS NULL OR t.last_activity_at < m.now_ts - INTERVAL 30 DAY)
  ) AS is_stale,
  (d.is_won IS NULL AND d.close_date < m.as_of) AS is_past_due
FROM deals d
CROSS JOIN meta m
LEFT JOIN companies c ON c.id = d.company_id
LEFT JOIN owners o ON o.id = d.owner_id
LEFT JOIN last_stage s ON s.deal_id = d.id
LEFT JOIN last_touch t ON t.deal_id = d.id
ORDER BY d.created_at DESC, d.id
