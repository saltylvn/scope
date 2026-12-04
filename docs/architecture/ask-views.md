# Ask-your-data: approved views

Generated from `data/metrics.yaml` by `python -m scope_pipeline.ask --docs`; do not edit
by hand (a test fails when this file is out of date). The Analyst may read these views
and nothing else (design 9.4, build plan 6.1). Each is one SELECT over the marts.

## `ask_period`

One row with the dates every answer is measured against.

| Column | Meaning |
|---|---|
| `company_name` | The business these numbers belong to. |
| `as_of` | The day the data was built; "today" in every answer. |
| `quarter_label` | The current quarter, for example 2026-Q4. |
| `quarter_start` | First day of the current quarter. |
| `quarter_end` | Last day of the current quarter. |

```sql
SELECT company_name, as_of, quarter_label, quarter_start, quarter_end FROM meta
```

## `ask_deals`

One row per deal, open or closed.

| Column | Meaning |
|---|---|
| `id` | The deal's id in the CRM. |
| `company_name` | The customer the deal is with. |
| `owner_name` | The salesperson who owns the deal. |
| `stage` | The deal's current pipeline stage. |
| `status` | open, won or lost. |
| `amount` | The deal's value in US dollars. |
| `close_date` | The expected (open) or recorded (closed) close date. |
| `created_on` | The day the deal was created. |
| `closed_on` | The day the deal was won or lost; empty while open. |
| `days_since_touch` | Days since the last activity on the deal. |
| `is_stale` | True when an open deal has been in its stage and without activity for over 30 days. |
| `is_past_due` | True when an open deal's close date has passed. |

```sql
SELECT id, company_name, owner_name, stage, status, amount, close_date,
       CAST(created_at AS DATE) AS created_on, CAST(closed_at AS DATE) AS closed_on,
       days_since_touch, is_stale, is_past_due
FROM deals
```

## `ask_leads`

One row per inbound lead.

| Column | Meaning |
|---|---|
| `id` | The lead's id in the CRM. |
| `company_name` | The company the lead came from. |
| `source` | Where the lead came from, for example website or referral. |
| `created_on` | The day the lead arrived. |
| `status` | in_target (answered within the target), slow (answered late) or waiting. |
| `business_response_minutes` | Business minutes until the first reply; empty while waiting. |
| `business_minutes_open` | Business minutes from arrival to the reply, or to now while waiting. |
| `is_overdue` | True when a waiting lead is past the response target. |

```sql
SELECT id, company_name, source, CAST(created_at AS DATE) AS created_on, status,
       business_response_minutes, business_minutes_open, is_overdue
FROM leads
```

## `ask_clients`

One row per customer, with its health and next renewal.

| Column | Meaning |
|---|---|
| `name` | The customer's name. |
| `owner_name` | The account owner. |
| `health` | green, yellow (to watch) or red (at risk). |
| `days_since_two_way` | Days since the last reply or meeting. |
| `acts_30d` | Activities with the customer in the last 30 days. |
| `next_renewal_date` | The customer's next renewal; empty if none. |
| `renewal_amount` | The value of that renewal in US dollars. |
| `days_to_renewal` | Days until that renewal. |
| `reasons` | Why the customer is yellow or red, separated by semicolons. |

```sql
SELECT name, owner_name, health, days_since_two_way, acts_30d, next_renewal_date,
       renewal_amount, days_to_renewal, array_to_string(reasons, '; ') AS reasons
FROM clients
```

## `ask_monthly`

One row per calendar month of deal activity.

| Column | Meaning |
|---|---|
| `month` | The first day of the month. |
| `created_deals` | Deals created that month. |
| `created_amount` | Value of deals created that month, in US dollars. |
| `won_deals` | Deals won that month. |
| `won_amount` | Value of deals won that month, in US dollars. |
| `lost_deals` | Deals lost that month. |

```sql
SELECT month, created_deals, created_amount, won_deals, won_amount, lost_deals FROM monthly
```

## `ask_weekly`

One row per week (Monday start) of the weekly review's measures.

| Column | Meaning |
|---|---|
| `week` | The Monday the week starts. |
| `deals_created` | Deals created that week. |
| `pipeline_created_amount` | Value of deals created that week, in US dollars. |
| `deals_won` | Deals won that week. |
| `won_amount` | Value of deals won that week, in US dollars. |
| `deals_lost` | Deals lost that week. |
| `new_leads` | Leads that arrived that week. |
| `median_response_minutes` | Median business minutes to first reply for that week's leads. |
| `leads_in_target_rate` | Share of that week's leads answered within the target, 0 to 1. |
| `clients_went_quiet` | Customers whose last reply or meeting crossed 45 days that week. |

```sql
SELECT week, deals_created, pipeline_created_amount, deals_won, won_amount, deals_lost,
       new_leads, median_response_minutes, leads_in_target_rate, clients_went_quiet
FROM weekly
```

## `ask_stages`

One row per open pipeline stage, in pipeline order.

| Column | Meaning |
|---|---|
| `stage` | The stage's name. |
| `stage_order` | Its place in the pipeline, 1 first. |
| `win_rate` | Share of deals that reached this stage in the last year and were won, 0 to 1. |
| `open_deals` | Open deals in the stage now. |
| `open_amount` | Their value in US dollars. |
| `weighted_amount` | Their value counted at the stage's win rate. |
| `stale_deals` | Open deals in the stage that are stale (see ask_deals.is_stale). |
| `past_due_deals` | Open deals in the stage past their close date. |

```sql
SELECT stage, stage_order, win_rate, open_deals, open_amount, weighted_amount,
       stale_deals, past_due_deals
FROM pipeline_stages
```
