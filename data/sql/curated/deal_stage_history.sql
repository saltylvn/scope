-- Each stage a deal entered, once, from the latest sync that reported it.
SELECT * EXCLUDE (rn)
FROM (
  SELECT *,
    row_number() OVER (PARTITION BY deal_id, stage, entered_at ORDER BY synced_at DESC) AS rn
  FROM mapped_deal_stage_history
)
WHERE rn = 1
ORDER BY deal_id, entered_at
