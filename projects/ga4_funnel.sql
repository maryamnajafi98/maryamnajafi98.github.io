-- BigQuery Standard SQL. Source: Google GA4 obfuscated ecommerce sample (Google Merchandise Store).
-- Run in BigQuery (a free sandbox project is enough). Use a dry run first to check bytes scanned.
-- Ordered session funnel: product view -> add to cart -> begin checkout -> purchase.
-- Source/medium are the user's first-acquisition fields in this export (traffic_source),
-- not session attribution. The dataset has no marketing costs, so this does not measure ROAS.
WITH events AS (
  SELECT
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id' LIMIT 1) AS sid,
    event_timestamp,
    event_name,
    traffic_source.source AS source,
    traffic_source.medium AS medium
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND user_pseudo_id IS NOT NULL
),
sessions AS (
  SELECT
    user_pseudo_id,
    sid,
    ARRAY_AGG(source IGNORE NULLS ORDER BY event_timestamp LIMIT 1)[SAFE_OFFSET(0)] AS src,
    ARRAY_AGG(medium IGNORE NULLS ORDER BY event_timestamp LIMIT 1)[SAFE_OFFSET(0)] AS med,
    MIN(IF(event_name = 'view_item', event_timestamp, NULL)) AS viewed
  FROM events
  WHERE sid IS NOT NULL
  GROUP BY user_pseudo_id, sid
),
carts AS (
  SELECT s.user_pseudo_id, s.sid, s.src, s.med, s.viewed,
    MIN(IF(e.event_name = 'add_to_cart' AND e.event_timestamp >= s.viewed, e.event_timestamp, NULL)) AS carted
  FROM sessions s
  JOIN events e ON e.user_pseudo_id = s.user_pseudo_id AND e.sid = s.sid
  GROUP BY s.user_pseudo_id, s.sid, s.src, s.med, s.viewed
),
checks AS (
  SELECT c.user_pseudo_id, c.sid, c.src, c.med, c.viewed, c.carted,
    MIN(IF(e.event_name = 'begin_checkout' AND e.event_timestamp >= c.carted, e.event_timestamp, NULL)) AS checkout
  FROM carts c
  JOIN events e ON e.user_pseudo_id = c.user_pseudo_id AND e.sid = c.sid
  GROUP BY c.user_pseudo_id, c.sid, c.src, c.med, c.viewed, c.carted
),
funnel AS (
  SELECT k.src, k.med, k.viewed, k.carted, k.checkout,
    MIN(IF(e.event_name = 'purchase' AND e.event_timestamp >= k.checkout, e.event_timestamp, NULL)) AS purchased_at
  FROM checks k
  JOIN events e ON e.user_pseudo_id = k.user_pseudo_id AND e.sid = k.sid
  GROUP BY k.user_pseudo_id, k.sid, k.src, k.med, k.viewed, k.carted, k.checkout
)
SELECT
  COALESCE(src, 'unknown') AS first_user_source,
  COALESCE(med, 'unknown') AS first_user_medium,
  COUNT(*) AS sessions,
  COUNTIF(viewed IS NOT NULL) AS product_view_sessions,
  COUNTIF(carted IS NOT NULL) AS cart_sessions,
  COUNTIF(checkout IS NOT NULL) AS checkout_sessions,
  COUNTIF(purchased_at IS NOT NULL) AS purchase_sessions,
  SAFE_DIVIDE(COUNTIF(carted IS NOT NULL), COUNTIF(viewed IS NOT NULL)) AS view_to_cart_rate,
  SAFE_DIVIDE(COUNTIF(checkout IS NOT NULL), COUNTIF(carted IS NOT NULL)) AS cart_to_checkout_rate,
  SAFE_DIVIDE(COUNTIF(purchased_at IS NOT NULL), COUNTIF(checkout IS NOT NULL)) AS checkout_to_purchase_rate,
  SAFE_DIVIDE(COUNTIF(purchased_at IS NOT NULL), COUNT(*)) AS session_conversion_rate
FROM funnel
GROUP BY first_user_source, first_user_medium
ORDER BY sessions DESC;
