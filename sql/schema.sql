-- =============================================================================
-- Zippto Night Owl: DuckDB Analytical Schema & Loading Views
-- Source: data/processed/ (cleaned, validated Phase 2 outputs)
--         data/raw/cost_rider_by_hour.csv (read-only reference table)
-- =============================================================================

CREATE OR REPLACE TABLE orders AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    city,
    raw_city,
    created_at_raw,
    source_system,
    CAST(was_utc AS BOOLEAN) AS was_utc,
    CAST(created_at_ist AS TIMESTAMPTZ) AS created_at_ist,
    CAST(order_date AS DATE) AS order_date,
    CAST(hour AS INTEGER) AS hour,
    CAST(week_number AS INTEGER) AS week_number,
    day_night,
    CAST(is_night AS BOOLEAN) AS is_night,
    CAST(is_post_launch AS BOOLEAN) AS is_post_launch,
    period,
    CAST(in_16_week_window AS BOOLEAN) AS in_16_week_window,
    status,
    CAST(gmv AS DOUBLE) AS gmv,
    CAST(discount AS DOUBLE) AS discount,
    CAST(delivery_fee AS DOUBLE) AS delivery_fee,
    NULLIF(promo_code, '') AS promo_code,
    CAST(promised_minutes AS INTEGER) AS promised_minutes,
    CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
    CAST(is_on_time AS BOOLEAN) AS is_on_time,
    CAST(is_test AS BOOLEAN) AS is_test
FROM read_csv_auto('data/processed/cleaned_orders.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE refunds AS
SELECT
    refund_order_id,
    base_order_id,
    customer_id,
    store_id,
    rider_id,
    city,
    raw_city,
    created_at_raw,
    source_system,
    CAST(was_utc AS BOOLEAN) AS was_utc,
    CAST(created_at_ist AS TIMESTAMPTZ) AS created_at_ist,
    CAST(refund_date AS DATE) AS refund_date,
    CAST(hour AS INTEGER) AS hour,
    CAST(week_number AS INTEGER) AS week_number,
    day_night,
    CAST(is_night AS BOOLEAN) AS is_night,
    CAST(is_post_launch AS BOOLEAN) AS is_post_launch,
    CAST(in_16_week_window AS BOOLEAN) AS in_16_week_window,
    status,
    CAST(gmv AS DOUBLE) AS gmv,
    CAST(refund_amount AS DOUBLE) AS refund_amount,
    CAST(original_order_gmv AS DOUBLE) AS original_order_gmv,
    CAST(original_order_date AS DATE) AS original_order_date,
    original_day_night,
    CAST(original_is_post_launch AS BOOLEAN) AS original_is_post_launch,
    CAST(is_partial_refund AS BOOLEAN) AS is_partial_refund,
    CAST(discount AS DOUBLE) AS discount,
    CAST(delivery_fee AS DOUBLE) AS delivery_fee,
    NULLIF(promo_code, '') AS promo_code,
    CAST(promised_minutes AS INTEGER) AS promised_minutes,
    CAST(is_test AS BOOLEAN) AS is_test
FROM read_csv_auto('data/processed/cleaned_refunds.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE cancelled_orders AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    city,
    CAST(created_at_ist AS TIMESTAMPTZ) AS created_at_ist,
    CAST(order_date AS DATE) AS order_date,
    CAST(hour AS INTEGER) AS hour,
    CAST(week_number AS INTEGER) AS week_number,
    day_night,
    CAST(is_night AS BOOLEAN) AS is_night,
    CAST(is_post_launch AS BOOLEAN) AS is_post_launch,
    status,
    CAST(gmv AS DOUBLE) AS gmv,
    CAST(discount AS DOUBLE) AS discount,
    CAST(delivery_fee AS DOUBLE) AS delivery_fee
FROM read_csv_auto('data/processed/cleaned_cancelled_orders.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE customers AS
SELECT
    customer_id,
    city,
    CAST(signup_date AS DATE) AS signup_date
FROM read_csv_auto('data/processed/cleaned_customers.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE stores AS
SELECT
    store_id,
    city,
    CAST(night_enabled AS BOOLEAN) AS night_enabled
FROM read_csv_auto('data/processed/cleaned_stores.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE riders AS
SELECT
    rider_id,
    city
FROM read_csv_auto('data/processed/cleaned_riders.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE experiment_assignment AS
SELECT
    customer_id,
    experiment_group,
    CAST(assigned_at AS DATE) AS assigned_at
FROM read_csv_auto('data/processed/cleaned_experiment_assignment.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE cost_rider_by_hour AS
SELECT
    CAST(hour AS INTEGER) AS hour,
    CAST(rider_cost_per_order AS DOUBLE) AS rider_cost_per_order
FROM read_csv_auto('data/raw/cost_rider_by_hour.csv', header = true);

-- Cost parameters table (loaded from data/raw/cost_sheet.json by Python loader)
CREATE OR REPLACE TABLE cost_params (
    gross_margin_on_goods DOUBLE,
    packaging_cost_per_order DOUBLE,
    night_store_cost_per_store_per_night_inr DOUBLE
);

-- Cleaning audit summary metrics (populated from data_quality_summary.json)
CREATE OR REPLACE TABLE audit_metrics (
    metric_name VARCHAR,
    metric_value BIGINT,
    notes VARCHAR
);

-- Full spine of post-launch store-nights for night-enabled stores (16 stores x 56 nights = 896)
CREATE OR REPLACE VIEW post_launch_night_store_spine AS
WITH night_dates AS (
    SELECT CAST(d AS DATE) AS order_date
    FROM generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) AS t(d)
)
SELECT
    s.store_id,
    s.city,
    nd.order_date
FROM stores s
CROSS JOIN night_dates nd
WHERE s.night_enabled = TRUE;

-- Order-level unit economics view (post-launch & pre-launch)
-- Fixed night store cost (INR 2,300/store/night) applies ONLY to night-enabled stores
-- for post-launch nights (00:00-04:00 IST), allocated across that store-night's orders.
CREATE OR REPLACE VIEW order_unit_economics AS
WITH night_store_order_counts AS (
    SELECT
        o.store_id,
        o.order_date,
        COUNT(*) AS store_night_orders
    FROM orders o
    INNER JOIN stores s ON o.store_id = s.store_id
    WHERE o.is_post_launch = TRUE
      AND o.is_night = TRUE
      AND s.night_enabled = TRUE
    GROUP BY 1, 2
),
params AS (
    SELECT * FROM cost_params LIMIT 1
)
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    s.night_enabled,
    o.rider_id,
    o.city,
    o.order_date,
    o.hour,
    o.week_number,
    o.day_night,
    o.is_night,
    o.is_post_launch,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    o.is_on_time,
    COALESCE(r.refund_amount, 0.0) AS refund_amount,
    o.gmv - COALESCE(r.refund_amount, 0.0) AS net_gmv,
    p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
    cr.rider_cost_per_order AS rider_cost,
    p.packaging_cost_per_order AS packaging_cost,
    CASE
        WHEN o.is_post_launch = TRUE AND o.is_night = TRUE AND s.night_enabled = TRUE
        THEN p.night_store_cost_per_store_per_night_inr / NULLIF(nso.store_night_orders, 0)
        ELSE 0.0
    END AS allocated_night_store_cost,
    (p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
        - cr.rider_cost_per_order
        - p.packaging_cost_per_order
        - CASE
            WHEN o.is_post_launch = TRUE AND o.is_night = TRUE AND s.night_enabled = TRUE
            THEN p.night_store_cost_per_store_per_night_inr / NULLIF(nso.store_night_orders, 0)
            ELSE 0.0
          END AS contribution_margin
FROM orders o
INNER JOIN stores s ON o.store_id = s.store_id
INNER JOIN cost_rider_by_hour cr ON o.hour = cr.hour
CROSS JOIN params p
LEFT JOIN refunds r ON o.order_id = r.base_order_id
LEFT JOIN night_store_order_counts nso
    ON o.store_id = nso.store_id AND o.order_date = nso.order_date;
