SELECT period, metric, CAST(target AS DOUBLE) AS target, owner_id FROM goals ORDER BY period, metric
