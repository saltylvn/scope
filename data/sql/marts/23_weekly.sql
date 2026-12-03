-- The last 12 complete weeks (Monday to Sunday, in the org's time zone), one row per week, for
-- the weekly business review (task 4.7, design §8). Each review compares a week with the week
-- before and with the average of the eight weeks before it, so 12 weeks give four reviews.
--
-- The measures are the design's list: pipeline created, deals won and lost, speed-to-lead, and
-- client health changes. Pace is not here: it is a quarter-to-date figure and has no history.
WITH weeks AS (
  SELECT CAST(unnest(generate_series(
    date_trunc('week', timezone(m.time_zone, m.now_ts)) - INTERVAL 12 WEEK,
    date_trunc('week', timezone(m.time_zone, m.now_ts)) - INTERVAL 1 WEEK,
    INTERVAL 1 WEEK)) AS DATE) AS week
  FROM meta m
),
local_deals AS (
  SELECT
    date_trunc('week', timezone(m.time_zone, d.created_at))::DATE AS created_week,
    date_trunc('week', timezone(m.time_zone, d.closed_at))::DATE AS closed_week,
    d.amount, d.status
  FROM marts.deals d CROSS JOIN meta m
),
local_leads AS (
  SELECT
    date_trunc('week', timezone(m.time_zone, l.created_at))::DATE AS week,
    l.status, l.business_response_minutes
  FROM marts.leads l CROSS JOIN meta m
),
-- A client "went quiet" in the week its 45 days without a reply or meeting ran out (red).
quiet AS (
  SELECT
    date_trunc('week', timezone(m.time_zone, c.last_two_way_at + INTERVAL 46 DAY))::DATE AS week,
    count(*) AS clients
  FROM marts.clients c CROSS JOIN meta m
  WHERE c.health = 'red' AND c.last_two_way_at IS NOT NULL
  GROUP BY 1
)
SELECT
  w.week,
  (SELECT count(*) FROM local_deals d WHERE d.created_week = w.week) AS deals_created,
  (SELECT coalesce(sum(d.amount), 0) FROM local_deals d WHERE d.created_week = w.week)
    AS pipeline_created_amount,
  (SELECT count(*) FROM local_deals d WHERE d.closed_week = w.week AND d.status = 'won')
    AS deals_won,
  (SELECT coalesce(sum(d.amount), 0) FROM local_deals d
    WHERE d.closed_week = w.week AND d.status = 'won') AS won_amount,
  (SELECT count(*) FROM local_deals d WHERE d.closed_week = w.week AND d.status = 'lost')
    AS deals_lost,
  (SELECT count(*) FROM local_leads l WHERE l.week = w.week) AS new_leads,
  (SELECT median(l.business_response_minutes) FROM local_leads l WHERE l.week = w.week)
    AS median_response_minutes,
  (SELECT round(count(*) FILTER (WHERE l.status = 'in_target') / nullif(count(*), 0), 4)
    FROM local_leads l WHERE l.week = w.week) AS leads_in_target_rate,
  coalesce((SELECT q.clients FROM quiet q WHERE q.week = w.week), 0) AS clients_went_quiet
FROM weeks w
ORDER BY w.week
