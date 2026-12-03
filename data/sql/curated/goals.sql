-- One target per period, metric, and owner (a null owner is the company-wide goal).
SELECT * EXCLUDE (rn)
FROM (
  SELECT *,
    row_number() OVER (PARTITION BY period, metric, owner_id ORDER BY synced_at DESC) AS rn
  FROM mapped_goals
)
WHERE rn = 1
ORDER BY period, metric
