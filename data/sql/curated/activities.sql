-- Latest version of each activitie by id: a later sync replaces an earlier one.
SELECT * EXCLUDE (rn)
FROM (
  SELECT *, row_number() OVER (PARTITION BY id ORDER BY synced_at DESC) AS rn
  FROM mapped_activities
)
WHERE rn = 1
ORDER BY id
