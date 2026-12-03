-- Build facts: which company, which source, the date everything is computed as of, and the
-- org settings that shape the marts (Settings, tasks 4.1 and 4.3).
SELECT
  org_id,
  company_name,
  source_system,
  as_of,
  CAST(as_of + INTERVAL 1 DAY AS TIMESTAMPTZ) AS now_ts,
  date_trunc('quarter', as_of)::DATE AS quarter_start,
  (date_trunc('quarter', as_of) + INTERVAL 3 MONTH - INTERVAL 1 DAY)::DATE AS quarter_end,
  strftime(as_of, '%Y') || '-Q' || CAST(quarter(as_of) AS VARCHAR) AS quarter_label,
  time_zone,
  lead_target_minutes,
  business_days,
  day_start_minute,
  day_end_minute
FROM build_info
