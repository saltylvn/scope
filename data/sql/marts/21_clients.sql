-- Customers with a green / yellow / red health score and the reasons behind it.
--   red:    no two-way contact (inbound activity or a meeting) for more than 45 days
--   yellow: no two-way contact for more than 21 days
-- A renewal closing within 45 days, and activity falling, are listed as reasons.
WITH acts AS (
  SELECT a.company_id, a.occurred_at, a.direction, a.type
  FROM activities a WHERE a.company_id IS NOT NULL
),
per_client AS (
  SELECT
    c.id,
    max(a.occurred_at) FILTER (WHERE a.direction = 'inbound' OR a.type = 'meeting')
      AS last_two_way_at,
    max(a.occurred_at) FILTER (WHERE a.direction = 'outbound') AS last_outbound_at,
    count(a.occurred_at) FILTER (WHERE a.occurred_at >= m.now_ts - INTERVAL 30 DAY) AS acts_30d,
    count(a.occurred_at) FILTER (
      WHERE a.occurred_at < m.now_ts - INTERVAL 30 DAY
        AND a.occurred_at >= m.now_ts - INTERVAL 90 DAY) AS acts_prior_60d
  FROM companies c
  CROSS JOIN meta m
  LEFT JOIN acts a ON a.company_id = c.id
  WHERE c.lifecycle = 'customer'
  GROUP BY c.id
),
renewals AS (
  SELECT company_id, min(close_date) AS next_renewal_date,
    CAST(arg_min(amount, close_date) AS DOUBLE) AS renewal_amount
  FROM deals WHERE is_won IS NULL AND deal_type = 'renewal'
  GROUP BY company_id
),
scored AS (
  SELECT
    p.*,
    c.name,
    o.name AS owner_name,
    r.next_renewal_date,
    r.renewal_amount,
    date_diff('day', p.last_two_way_at, m.now_ts) AS days_since_two_way,
    date_diff('day', m.as_of, r.next_renewal_date) AS days_to_renewal
  FROM per_client p
  CROSS JOIN meta m
  JOIN companies c ON c.id = p.id
  LEFT JOIN owners o ON o.id = c.owner_id
  LEFT JOIN renewals r ON r.company_id = p.id
)
SELECT
  id,
  name,
  owner_name,
  last_two_way_at,
  days_since_two_way,
  last_outbound_at,
  acts_30d,
  acts_prior_60d,
  next_renewal_date,
  renewal_amount,
  days_to_renewal,
  CASE
    WHEN days_since_two_way IS NULL OR days_since_two_way > 45 THEN 'red'
    WHEN days_since_two_way > 21 THEN 'yellow'
    ELSE 'green'
  END AS health,
  list_filter([
    CASE WHEN days_since_two_way IS NULL THEN 'No two-way contact on record'
         WHEN days_since_two_way > 21
         THEN 'No reply or meeting in ' || days_since_two_way || ' days' END,
    CASE WHEN days_since_two_way > 21 AND last_outbound_at > last_two_way_at
         THEN 'We kept reaching out with no reply' END,
    CASE WHEN days_to_renewal BETWEEN 0 AND 45
         THEN 'Renewal closes in ' || days_to_renewal || ' days' END,
    -- the last 30 days at under half the monthly rate of the 60 days before
    CASE WHEN acts_prior_60d >= 4 AND acts_30d * 4 < acts_prior_60d
         THEN 'Activity down sharply on the previous two months' END
  ], lambda x: x IS NOT NULL) AS reasons
FROM scored
ORDER BY CASE health WHEN 'red' THEN 0 WHEN 'yellow' THEN 1 ELSE 2 END,
         days_since_two_way DESC NULLS FIRST, name
