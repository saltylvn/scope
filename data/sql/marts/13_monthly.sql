-- The last 24 months: pipeline created, deals won and lost, by calendar month.
WITH months AS (
  SELECT CAST(unnest(generate_series(
    date_trunc('month', m.as_of) - INTERVAL 23 MONTH,
    date_trunc('month', m.as_of),
    INTERVAL 1 MONTH)) AS DATE) AS month
  FROM meta m
)
SELECT
  months.month,
  count(d.id) FILTER (WHERE date_trunc('month', d.created_at)::DATE = months.month)
    AS created_deals,
  CAST(coalesce(sum(d.amount) FILTER (
    WHERE date_trunc('month', d.created_at)::DATE = months.month), 0) AS DOUBLE) AS created_amount,
  count(d.id) FILTER (WHERE d.is_won AND date_trunc('month', d.closed_at)::DATE = months.month)
    AS won_deals,
  CAST(coalesce(sum(d.amount) FILTER (
    WHERE d.is_won AND date_trunc('month', d.closed_at)::DATE = months.month), 0) AS DOUBLE)
    AS won_amount,
  count(d.id) FILTER (
    WHERE NOT d.is_won AND date_trunc('month', d.closed_at)::DATE = months.month) AS lost_deals
FROM months
LEFT JOIN deals d ON true
GROUP BY months.month
ORDER BY months.month
