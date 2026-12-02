-- Build facts: which company, which source, and the date everything is computed as of.
SELECT
  org_id,
  company_name,
  source_system,
  as_of,
  CAST(as_of + INTERVAL 1 DAY AS TIMESTAMPTZ) AS now_ts,
  date_trunc('quarter', as_of)::DATE AS quarter_start,
  (date_trunc('quarter', as_of) + INTERVAL 3 MONTH - INTERVAL 1 DAY)::DATE AS quarter_end,
  strftime(as_of, '%Y') || '-Q' || CAST(quarter(as_of) AS VARCHAR) AS quarter_label
FROM build_info
