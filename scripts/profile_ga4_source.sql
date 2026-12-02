-- GoogleSQL. Bind inclusive @start_date and @end_date as DATE.
SELECT
  MIN(event_date) AS first_event_date,
  MAX(event_date) AS last_event_date,
  COUNT(DISTINCT event_date) AS source_days,
  COUNT(*) AS source_events,
  COUNTIF(event_name = 'session_start') AS session_start_events,
  COUNTIF(event_name = 'page_view') AS page_view_events,
  COUNTIF(event_name = 'view_item') AS product_view_events,
  COUNTIF(event_name = 'add_to_cart') AS add_to_cart_events,
  COUNTIF(event_name = 'begin_checkout') AS checkout_events,
  COUNTIF(event_name = 'purchase') AS purchase_events,
  COUNTIF(event_name = 'purchase' AND ecommerce.purchase_revenue_in_usd >= 0)
    AS purchase_events_with_usd,
  COUNTIF(
    event_name = 'purchase'
    AND LOWER(TRIM(ecommerce.transaction_id)) NOT IN ('', '(not set)', '(data deleted)', '<other>', 'null')
  ) AS purchase_events_with_transaction_id
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN FORMAT_DATE('%Y%m%d', @start_date)
                       AND FORMAT_DATE('%Y%m%d', @end_date);
