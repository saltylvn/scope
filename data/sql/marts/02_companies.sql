SELECT c.id, c.name, c.lifecycle, c.created_at, o.name AS owner_name
FROM companies c
LEFT JOIN owners o ON o.id = c.owner_id
ORDER BY c.name
