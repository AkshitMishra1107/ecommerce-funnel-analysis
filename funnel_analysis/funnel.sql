-- The runner loads the canonical CSV as input_events and sets the time zone to UTC.
CREATE TEMP TABLE normalized_events AS
WITH cleaned AS (
    SELECT
        nullif(trim(event_id), '') AS event_id,
        nullif(trim(user_id), '') AS user_id,
        nullif(trim(session_id), '') AS session_id,
        try_cast(trim(occurred_at) AS TIMESTAMPTZ) AS occurred_at,
        lower(nullif(trim(event_name), '')) AS event_name,
        coalesce(nullif(trim(channel), ''), 'Unknown') AS channel,
        coalesce(nullif(trim(device), ''), 'Unknown') AS device,
        nullif(trim(revenue_usd), '') AS revenue_text,
        nullif(trim(transaction_id), '') AS transaction_id,
        nullif(trim(cart_value_usd), '') AS cart_value_text
    FROM input_events
)
SELECT
    *,
    CASE WHEN regexp_full_match(revenue_text, '[0-9]+(\.[0-9]{1,2})?')
        THEN try_cast(revenue_text AS DECIMAL(18, 2))
    END AS revenue_usd,
    event_id IS NOT NULL
        AND user_id IS NOT NULL
        AND session_id IS NOT NULL
        AND coalesce(isfinite(occurred_at), false)
        AND coalesce(event_name IN ('landing', 'view_item', 'add_to_cart', 'begin_checkout', 'purchase'), false)
        AS is_valid
FROM cleaned;

-- Keep the earliest valid payload for each event ID. Remaining fields break exact-time
-- conflicts deterministically, independent of file order. Identical rows are interchangeable.
CREATE TEMP TABLE ordered_events AS
WITH deduplicated AS (
    SELECT event_id, user_id, session_id, occurred_at, event_name, channel, device, revenue_text,
           revenue_usd, transaction_id
    FROM normalized_events
    WHERE is_valid
    QUALIFY row_number() OVER (
        PARTITION BY event_id
        ORDER BY occurred_at, user_id, session_id, event_name, channel, device,
                 transaction_id NULLS LAST, revenue_text NULLS LAST, cart_value_text NULLS LAST
    ) = 1
)
SELECT
    *,
    row_number() OVER (
        PARTITION BY user_id, session_id
        ORDER BY occurred_at, event_id
    ) AS event_index
FROM deduplicated;

-- A stage only receives credit when it follows the previously credited stage in the same
-- session. The first eligible occurrence preserves the most opportunities for later stages.
CREATE TEMP TABLE journeys AS
WITH landings AS (
    SELECT user_id, session_id, occurred_at::DATE AS cohort_date, channel, device,
           event_index AS landing_index
    FROM ordered_events
    WHERE event_name = 'landing'
    QUALIFY row_number() OVER (PARTITION BY user_id, session_id ORDER BY event_index) = 1
),
views AS (
    SELECT l.user_id, l.session_id, min(e.event_index) AS view_index
    FROM landings AS l
    JOIN ordered_events AS e USING (user_id, session_id)
    WHERE e.event_name = 'view_item' AND e.event_index > l.landing_index
    GROUP BY l.user_id, l.session_id
),
carts AS (
    SELECT v.user_id, v.session_id, min(e.event_index) AS cart_index
    FROM views AS v
    JOIN ordered_events AS e USING (user_id, session_id)
    WHERE e.event_name = 'add_to_cart' AND e.event_index > v.view_index
    GROUP BY v.user_id, v.session_id
),
checkouts AS (
    SELECT c.user_id, c.session_id, min(e.event_index) AS checkout_index
    FROM carts AS c
    JOIN ordered_events AS e USING (user_id, session_id)
    WHERE e.event_name = 'begin_checkout' AND e.event_index > c.cart_index
    GROUP BY c.user_id, c.session_id
)
SELECT l.user_id, l.session_id, l.cohort_date, l.channel, l.device,
       v.view_index, c.cart_index, k.checkout_index
FROM landings AS l
LEFT JOIN views AS v USING (user_id, session_id)
LEFT JOIN carts AS c USING (user_id, session_id)
LEFT JOIN checkouts AS k USING (user_id, session_id);

CREATE TEMP TABLE qualifying_purchases AS
SELECT e.event_id, e.user_id, e.session_id, e.occurred_at, e.transaction_id, e.revenue_text,
       e.revenue_usd
FROM journeys AS j
JOIN ordered_events AS e USING (user_id, session_id)
WHERE e.event_name = 'purchase' AND e.event_index > j.checkout_index;

-- Globally deduplicate transactions across sessions and segments. A retry can supply a usable
-- amount when the first purchase reported none, while preserving that first event's attribution.
CREATE TEMP TABLE attributed_orders AS
SELECT
    transaction_id,
    first(user_id ORDER BY occurred_at, event_id) AS user_id,
    first(session_id ORDER BY occurred_at, event_id) AS session_id,
    any_value(revenue_usd ORDER BY occurred_at, event_id) AS revenue_usd
FROM qualifying_purchases
WHERE transaction_id IS NOT NULL
GROUP BY transaction_id;

CREATE TEMP VIEW funnel_totals AS
WITH session_purchases AS (
    SELECT user_id, session_id,
           count(*) AS eligible_purchase_events,
           count(transaction_id) AS events_with_transaction_id,
           count(revenue_usd) AS events_with_usd_amount
    FROM qualifying_purchases
    GROUP BY user_id, session_id
),
session_orders AS (
    SELECT user_id, session_id, count(*) AS orders, count(revenue_usd) AS orders_with_revenue,
           sum(revenue_usd) AS actual_revenue_usd
    FROM attributed_orders
    GROUP BY user_id, session_id
)
SELECT
    grouping(j.channel) AS overall,
    j.channel,
    j.device,
    min(j.cohort_date)::VARCHAR AS cohort_start,
    max(j.cohort_date)::VARCHAR AS cohort_end,
    count(*) AS landing,
    count(j.view_index) AS view_item,
    count(j.cart_index) AS add_to_cart,
    count(j.checkout_index) AS begin_checkout,
    count(p.session_id) AS purchase,
    coalesce(sum(p.eligible_purchase_events), 0) AS eligible_purchase_events,
    coalesce(sum(p.events_with_transaction_id), 0) AS events_with_transaction_id,
    coalesce(sum(p.events_with_usd_amount), 0) AS events_with_usd_amount,
    coalesce(sum(s.orders), 0) AS orders,
    coalesce(sum(s.orders_with_revenue), 0) AS orders_with_revenue,
    coalesce(sum(s.actual_revenue_usd), 0) AS actual_revenue_usd
FROM journeys AS j
LEFT JOIN session_purchases AS p USING (user_id, session_id)
LEFT JOIN session_orders AS s USING (user_id, session_id)
GROUP BY GROUPING SETS ((), (j.channel, j.device));

CREATE TEMP VIEW quality_totals AS
WITH raw AS (
    SELECT
        count(*) AS input_rows,
        count(*) FILTER (WHERE NOT is_valid) AS invalid_rows,
        count(*) FILTER (WHERE event_id IS NULL) AS rows_missing_event_id,
        count(*) FILTER (WHERE user_id IS NULL OR session_id IS NULL) AS rows_missing_session_identity,
        count(*) FILTER (WHERE NOT coalesce(isfinite(occurred_at), false)) AS rows_invalid_timestamp,
        count(*) FILTER (
            WHERE event_name IS NULL
                OR event_name NOT IN ('landing', 'view_item', 'add_to_cart', 'begin_checkout', 'purchase')
        ) AS rows_invalid_event_name
    FROM normalized_events
),
cleaned AS (
    SELECT
        count(*) AS valid_events,
        count(DISTINCT (user_id, session_id)) AS observed_sessions,
        count(*) FILTER (WHERE event_name = 'purchase') AS purchase_events
    FROM ordered_events
),
stage_ties AS (
    SELECT user_id, session_id
    FROM ordered_events
    GROUP BY user_id, session_id, occurred_at
    HAVING count(DISTINCT event_name) > 1
),
eligible AS (
    SELECT
        count(*) AS eligible_purchase_events,
        count(*) FILTER (WHERE transaction_id IS NULL) AS purchase_events_missing_transaction_id,
        count(*) FILTER (WHERE revenue_text IS NULL) AS purchase_events_missing_revenue,
        count(*) FILTER (WHERE revenue_text IS NOT NULL AND revenue_usd IS NULL) AS purchase_events_invalid_revenue
    FROM qualifying_purchases
),
repeated_events AS (
    SELECT event_id
    FROM normalized_events
    WHERE is_valid
    GROUP BY event_id
    HAVING count(*) > 1
),
event_conflicts AS (
    SELECT n.event_id
    FROM normalized_events AS n
    JOIN repeated_events AS r USING (event_id)
    WHERE n.is_valid
    GROUP BY n.event_id
    HAVING count(DISTINCT (
        n.user_id, n.session_id, n.occurred_at, n.event_name, n.channel,
        n.device, n.transaction_id, n.revenue_text, n.cart_value_text
    )) > 1
),
order_conflicts AS (
    SELECT transaction_id
    FROM qualifying_purchases
    WHERE transaction_id IS NOT NULL
    GROUP BY transaction_id
    HAVING count(DISTINCT revenue_usd) > 1
)
SELECT
    raw.*,
    valid_events,
    input_rows - invalid_rows - valid_events AS duplicate_event_rows,
    (SELECT count(*) FROM event_conflicts) AS conflicting_event_ids,
    observed_sessions,
    observed_sessions - (SELECT count(*) FROM journeys) AS sessions_without_landing,
    (SELECT count(DISTINCT (user_id, session_id)) FROM stage_ties) AS sessions_with_tied_funnel_stages,
    eligible.*,
    purchase_events - eligible_purchase_events AS purchase_events_without_ordered_checkout,
    eligible_purchase_events - purchase_events_missing_transaction_id - (SELECT count(*) FROM attributed_orders)
        AS duplicate_transaction_rows,
    (SELECT count(*) FROM order_conflicts) AS conflicting_transaction_values,
    (SELECT count(*) FROM attributed_orders WHERE revenue_usd IS NULL) AS orders_without_revenue
FROM raw
CROSS JOIN cleaned
CROSS JOIN eligible;
