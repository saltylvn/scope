-- Latest version of each contact by id: a later sync replaces an earlier one.
SELECT * EXCLUDE (rn)
FROM (
  SELECT *, row_number() OVER (PARTITION BY id ORDER BY synced_at DESC) AS rn
  FROM mapped_contacts
)
WHERE rn = 1
ORDER BY id
