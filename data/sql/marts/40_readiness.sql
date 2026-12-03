-- The AI readiness check (task 4.6, design §13): one row per rule-based check, in five areas.
-- Each check counts the records that pass (`good`) out of those it looks at (`total`) and turns
-- the share into points: 100 when 98% or more pass, 0 when 60% or fewer do, in a straight line
-- between. Agents learn from every record, so 85% complete is not "85% ready". An area's score is
-- the average of its checks' points; the words around the numbers (what to fix, which agents are
-- safe to switch on) are in scope_pipeline/readiness.py.
--
-- Areas: completeness, pipeline hygiene, activity logging, duplicates, freshness.
WITH open_deals AS (
  SELECT * FROM marts.deals WHERE status = 'open'
),
deal_windows AS (
  -- An activity "belongs to" a deal when it happened at that company while the deal was open.
  SELECT DISTINCT a.id, a.deal_id
  FROM activities a
  JOIN deals d ON d.company_id = a.company_id
    AND a.occurred_at BETWEEN d.created_at AND coalesce(d.closed_at, a.occurred_at)
  WHERE a.direction <> 'internal'
),
closed_with_activity AS (
  SELECT d.id, count(a.id) AS logged
  FROM deals d
  LEFT JOIN activities a ON a.deal_id = d.id
  WHERE d.is_won IS NOT NULL
  GROUP BY d.id
),
first_seen AS (
  SELECT id, email_hash,
    row_number() OVER (PARTITION BY email_hash ORDER BY created_at, id) AS n
  FROM contacts WHERE email_hash IS NOT NULL
),
company_names AS (
  SELECT id, row_number() OVER (PARTITION BY lower(trim(name)) ORDER BY created_at, id) AS n
  FROM companies
),
touched AS (
  SELECT DISTINCT company_id FROM activities, meta m
  WHERE company_id IS NOT NULL AND occurred_at >= m.now_ts - INTERVAL 365 DAY
),
checks AS (
  SELECT 'completeness' AS area, 1 AS ord, 'contacts_with_email' AS id,
    count(*) FILTER (WHERE email_hash IS NOT NULL) AS good, count(*) AS total FROM contacts
  UNION ALL
  SELECT 'completeness', 2, 'contacts_with_company',
    count(*) FILTER (WHERE company_id IS NOT NULL), count(*) FROM contacts
  UNION ALL
  SELECT 'completeness', 3, 'open_deals_with_amount',
    count(*) FILTER (WHERE amount > 0), count(*) FROM open_deals
  UNION ALL
  SELECT 'completeness', 4, 'open_deals_with_close_date',
    count(*) FILTER (WHERE close_date IS NOT NULL), count(*) FROM open_deals
  UNION ALL
  SELECT 'completeness', 5, 'open_deals_with_owner',
    count(*) FILTER (WHERE owner_name IS NOT NULL), count(*) FROM open_deals
  UNION ALL
  SELECT 'hygiene', 1, 'open_deals_moving', count(*) FILTER (WHERE NOT is_stale), count(*)
  FROM open_deals
  UNION ALL
  SELECT 'hygiene', 2, 'open_deals_on_time', count(*) FILTER (WHERE NOT is_past_due), count(*)
  FROM open_deals
  UNION ALL
  SELECT 'activity', 1, 'activities_linked_to_deal',
    count(*) FILTER (WHERE deal_id IS NOT NULL), count(*) FROM deal_windows
  UNION ALL
  SELECT 'activity', 2, 'closed_deals_with_activity',
    count(*) FILTER (WHERE logged > 0), count(*) FROM closed_with_activity
  UNION ALL
  SELECT 'duplicates', 1, 'unique_contacts', count(*) FILTER (WHERE n = 1), count(*)
  FROM first_seen
  UNION ALL
  SELECT 'duplicates', 2, 'unique_companies', count(*) FILTER (WHERE n = 1), count(*)
  FROM company_names
  UNION ALL
  SELECT 'freshness', 1, 'companies_touched_this_year',
    count(*) FILTER (WHERE t.company_id IS NOT NULL), count(*)
  FROM companies c LEFT JOIN touched t ON t.company_id = c.id
  UNION ALL
  SELECT 'freshness', 2, 'activity_in_last_two_days',
    CAST(max(occurred_at) >= any_value(m.now_ts) - INTERVAL 2 DAY AS INTEGER), 1
  FROM activities, meta m
)
SELECT
  area,
  ord,
  id,
  good,
  total,
  rate,
  round(greatest(0, least(1, (rate - 0.6) / 0.38)) * 100) AS points
FROM (
  -- A check with nothing to look at passes: an empty pipeline has no stale deals.
  SELECT *, CASE WHEN total = 0 THEN 1.0 ELSE good / total END AS rate FROM checks
)
ORDER BY CASE area WHEN 'completeness' THEN 1 WHEN 'hygiene' THEN 2 WHEN 'activity' THEN 3
  WHEN 'duplicates' THEN 4 ELSE 5 END, ord
