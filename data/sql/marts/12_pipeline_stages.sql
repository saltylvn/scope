-- Open pipeline by stage, in stage order, with the weighted value each stage is worth.
SELECT
  w.stage,
  w.stage_order,
  w.win_rate,
  count(d.id) AS open_deals,
  coalesce(sum(d.amount), 0) AS open_amount,
  round(coalesce(sum(d.amount), 0) * w.win_rate, 2) AS weighted_amount,
  count(d.id) FILTER (WHERE d.is_stale) AS stale_deals,
  count(d.id) FILTER (WHERE d.is_past_due) AS past_due_deals
FROM stage_win_rates w
LEFT JOIN marts.deals d ON d.stage = w.stage AND d.status = 'open'
GROUP BY w.stage, w.stage_order, w.win_rate
ORDER BY w.stage_order
