-- GoogleSQL. Bind inclusive shard dates @start_date and @end_date as DATE.
WITH source_events AS (
  SELECT
    TRIM(user_pseudo_id) AS pseudo_id,
    (SELECT MAX(param.value.int_value)
     FROM UNNEST(event_params) AS param
     WHERE param.key = 'ga_session_id') AS ga_session_id,
    event_name,
    event_timestamp,
    event_bundle_sequence_id,
    LOWER(TRIM(traffic_source.source)) AS first_source,
    LOWER(TRIM(traffic_source.medium)) AS first_medium,
    LOWER(TRIM(device.category)) AS device_category,
    SAFE_CAST(ecommerce.purchase_revenue_in_usd AS NUMERIC) AS purchase_usd,
    TRIM(ecommerce.transaction_id) AS order_id,
    SAFE_CAST(event_value_in_usd AS NUMERIC) AS event_usd,
    (SELECT MAX(UPPER(TRIM(param.value.string_value)))
     FROM UNNEST(event_params) AS param
     WHERE param.key = 'currency') AS currency,
    (SELECT MAX(COALESCE(
       SAFE_CAST(param.value.double_value AS NUMERIC),
       SAFE_CAST(param.value.float_value AS NUMERIC),
       CAST(param.value.int_value AS NUMERIC)
     ))
     FROM UNNEST(event_params) AS param
     WHERE param.key = 'value') AS reported_value
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN FORMAT_DATE('%Y%m%d', @start_date)
                         AND FORMAT_DATE('%Y%m%d', @end_date)
    AND event_name IN ('page_view', 'view_item', 'add_to_cart', 'begin_checkout', 'purchase')
),
identified AS (
  SELECT DISTINCT
    TO_HEX(SHA256(pseudo_id)) AS user_id,
    TO_HEX(SHA256(TO_JSON_STRING(STRUCT(pseudo_id, ga_session_id)))) AS session_id,
    event_name,
    event_timestamp,
    event_bundle_sequence_id,
    CASE
      WHEN first_source = '(direct)' AND COALESCE(first_medium, '') IN ('(none)', '') THEN 'Direct'
      WHEN first_medium = 'organic' THEN 'Organic Search'
      WHEN first_medium IN ('paidsearch', 'paid_search', 'paid search') THEN 'Paid Search'
      WHEN first_medium IN ('cpc', 'ppc')
        AND REGEXP_CONTAINS(first_source, r'^(google|bing|yahoo|baidu|duckduckgo|yandex)(\..*)?$')
      THEN 'Paid Search'
      WHEN first_medium IN ('social', 'social-network', 'social-media', 'paid_social', 'paid social') THEN 'Social'
      WHEN first_medium = 'email' THEN 'Email'
      WHEN first_medium = 'referral' THEN 'Referral'
      WHEN COALESCE(first_medium, '') IN ('', '(none)', '(not set)', '(data deleted)', '<other>', 'null') THEN 'Unknown'
      ELSE 'Other'
    END AS channel,
    CASE
      WHEN device_category IN ('desktop', 'mobile', 'tablet') THEN INITCAP(device_category)
      ELSE 'Unknown'
    END AS device,
    CASE WHEN event_name = 'purchase' AND purchase_usd >= 0 THEN ROUND(purchase_usd, 2) END AS revenue_usd,
    CASE
      WHEN event_name = 'purchase'
        AND LOWER(order_id) NOT IN ('', '(not set)', '(data deleted)', '<other>', 'null')
      THEN TO_HEX(SHA256(order_id))
    END AS transaction_id,
    CASE
      WHEN event_name = 'begin_checkout' THEN ROUND(COALESCE(
        IF(event_usd >= 0, event_usd, NULL),
        IF(currency = 'USD' AND reported_value >= 0, reported_value, NULL)
      ), 2)
    END AS cart_value_usd
  FROM source_events
  WHERE LOWER(pseudo_id) NOT IN ('', '(not set)', '(data deleted)', '<other>', 'null')
    AND ga_session_id > 0
    AND event_timestamp > 0
),
ranked AS (
  SELECT
    -- Descending stage rank makes equal timestamps ineligible for advancement.
    CONCAT(CASE event_name
      WHEN 'purchase' THEN '0'
      WHEN 'begin_checkout' THEN '1'
      WHEN 'add_to_cart' THEN '2'
      WHEN 'view_item' THEN '3'
      ELSE '4'
    END, '-', TO_HEX(SHA256(TO_JSON_STRING(event)))) AS event_id,
    event.*,
    ROW_NUMBER() OVER (
      PARTITION BY session_id, event_name
      ORDER BY event_timestamp, event_bundle_sequence_id, TO_JSON_STRING(event)
    ) AS event_number
  FROM identified AS event
)
SELECT
  event_id,
  user_id,
  session_id,
  FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ', TIMESTAMP_MICROS(event_timestamp), 'UTC') AS occurred_at,
  IF(event_name = 'page_view', 'landing', event_name) AS event_name,
  channel,
  device,
  revenue_usd,
  transaction_id,
  cart_value_usd
FROM ranked
WHERE event_name <> 'page_view' OR event_number = 1
ORDER BY occurred_at, event_id;
