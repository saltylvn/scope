-- For deals closed in the last 365 days: of those that reached each open stage, the share
-- that were won. The stage order is where the stage usually falls in a deal's history.
WITH closed AS (
  SELECT d.id, d.is_won
  FROM deals d CROSS JOIN meta m
  WHERE d.is_won IS NOT NULL AND d.closed_at >= m.now_ts - INTERVAL 365 DAY
),
positions AS (
  SELECT stage,
    avg(row_number) AS avg_position
  FROM (
    SELECT stage, row_number() OVER (PARTITION BY deal_id ORDER BY entered_at) AS row_number
    FROM deal_stage_history
  )
  WHERE stage NOT IN ('closed_won', 'closed_lost')
  GROUP BY stage
),
reached AS (
  SELECT DISTINCT h.stage, c.id, c.is_won
  FROM deal_stage_history h JOIN closed c ON c.id = h.deal_id
  WHERE h.stage NOT IN ('closed_won', 'closed_lost')
)
SELECT
  p.stage,
  CAST(rank() OVER (ORDER BY p.avg_position, p.stage) AS INTEGER) AS stage_order,
  count(r.id) AS closed_deals,
  count(r.id) FILTER (WHERE r.is_won) AS won_deals,
  CASE WHEN count(r.id) = 0 THEN 0
       ELSE round(count(r.id) FILTER (WHERE r.is_won) / count(r.id), 4) END AS win_rate
FROM positions p
LEFT JOIN reached r ON r.stage = p.stage
GROUP BY p.stage, p.avg_position
ORDER BY stage_order
