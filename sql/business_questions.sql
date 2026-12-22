-- =============================================================================
-- Zippto Night Owl: All 12 Business Questions (DuckDB SQL)
-- Definitions from data/raw/questions.md:
--   - Night        = orders placed 00:00-04:00 IST (hour IN 0,1,2,3)
--   - Since launch = orders placed >= 2026-09-28 00:00 IST
--   - Cleaned data = delivered orders only; refunds linked via base_order_id
-- =============================================================================

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
-- QUERY_ID: q01_delivered_orders
SELECT
    COUNT(*) AS delivered_orders
FROM orders;

-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
-- QUERY_ID: q02_net_gmv_by_city
WITH city_metrics AS (
    SELECT
        city,
        COUNT(*) AS delivered_orders,
        ROUND(SUM(gmv), 2) AS gross_gmv,
        ROUND(SUM(refund_amount), 2) AS refunded_gmv,
        ROUND(SUM(net_gmv), 2) AS net_gmv
    FROM order_unit_economics
    WHERE is_post_launch = TRUE
    GROUP BY city
)
SELECT
    RANK() OVER (ORDER BY net_gmv DESC) AS city_rank,
    city,
    delivered_orders,
    gross_gmv,
    refunded_gmv,
    net_gmv
FROM city_metrics
ORDER BY city_rank;

-- Q3: What share of orders since launch are night orders (%)?
-- QUERY_ID: q03_night_order_share
SELECT
    COUNT(*) AS total_orders_since_launch,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM orders
WHERE is_post_launch = TRUE;

-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
-- QUERY_ID: q04_aov_night_vs_day
SELECT
    day_night,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv
FROM orders
WHERE is_post_launch = TRUE
GROUP BY day_night
ORDER BY day_night DESC;

-- Q5: What is the on-time % (delivered within promised minutes) for night and day since launch?
-- QUERY_ID: q05_on_time_pct_night_vs_day
SELECT
    day_night,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 4) AS on_time_pct
FROM orders
WHERE is_post_launch = TRUE
GROUP BY day_night
ORDER BY day_night DESC;

-- Q6: Contribution margin per order for night and day since launch
-- (net revenue after discounts, minus rider cost, packaging and night store cost,
--  including store-nights with no orders from post_launch_night_store_spine).
-- QUERY_ID: q06_contribution_margin_night_vs_day
WITH order_agg AS (
    SELECT
        day_night,
        COUNT(*) AS delivered_orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM order_unit_economics
    WHERE is_post_launch = TRUE
    GROUP BY day_night
),
fixed_night_cost AS (
    SELECT
        COUNT(*) * (SELECT night_store_cost_per_store_per_night_inr FROM cost_params LIMIT 1) AS total_night_store_fixed_cost,
        COUNT(*) AS total_store_nights
    FROM post_launch_night_store_spine
)
SELECT
    oa.day_night,
    oa.delivered_orders,
    ROUND(oa.total_net_revenue, 2) AS total_net_revenue,
    ROUND(oa.total_rider_cost, 2) AS total_rider_cost,
    ROUND(oa.total_packaging_cost, 2) AS total_packaging_cost,
    ROUND(CASE WHEN oa.day_night = 'night' THEN fnc.total_night_store_fixed_cost ELSE 0.0 END, 2) AS total_night_store_fixed_cost,
    ROUND(
        oa.total_net_revenue
        - oa.total_rider_cost
        - oa.total_packaging_cost
        - CASE WHEN oa.day_night = 'night' THEN fnc.total_night_store_fixed_cost ELSE 0.0 END,
        2
    ) AS total_contribution_margin,
    ROUND(oa.total_net_revenue / oa.delivered_orders, 2) AS net_revenue_per_order,
    ROUND(oa.total_rider_cost / oa.delivered_orders, 2) AS rider_cost_per_order,
    ROUND(oa.total_packaging_cost / oa.delivered_orders, 2) AS packaging_cost_per_order,
    ROUND(
        CASE WHEN oa.day_night = 'night' THEN fnc.total_night_store_fixed_cost / oa.delivered_orders ELSE 0.0 END,
        2
    ) AS night_store_cost_per_order,
    ROUND(
        (
            oa.total_net_revenue
            - oa.total_rider_cost
            - oa.total_packaging_cost
            - CASE WHEN oa.day_night = 'night' THEN fnc.total_night_store_fixed_cost ELSE 0.0 END
        ) / oa.delivered_orders,
        2
    ) AS contribution_margin_per_order
FROM order_agg oa
CROSS JOIN fixed_night_cost fnc
ORDER BY oa.day_night DESC;

-- Q7: Which city has the most negative contribution margin per night order?
-- QUERY_ID: q07_worst_city_night_margin
WITH city_night_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM order_unit_economics
    WHERE is_post_launch = TRUE
      AND is_night = TRUE
    GROUP BY city
),
city_fixed_cost AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        COUNT(*) * (SELECT night_store_cost_per_store_per_night_inr FROM cost_params LIMIT 1) AS total_night_store_fixed_cost
    FROM post_launch_night_store_spine
    GROUP BY city
)
SELECT
    cno.city,
    cno.night_orders,
    cfc.store_nights,
    ROUND(cno.total_net_revenue, 2) AS total_net_revenue,
    ROUND(cno.total_rider_cost, 2) AS total_rider_cost,
    ROUND(cno.total_packaging_cost, 2) AS total_packaging_cost,
    ROUND(cfc.total_night_store_fixed_cost, 2) AS total_night_store_fixed_cost,
    ROUND(
        cno.total_net_revenue
        - cno.total_rider_cost
        - cno.total_packaging_cost
        - cfc.total_night_store_fixed_cost,
        2
    ) AS total_contribution_margin,
    ROUND(
        (
            cno.total_net_revenue
            - cno.total_rider_cost
            - cno.total_packaging_cost
            - cfc.total_night_store_fixed_cost
        ) / cno.night_orders,
        2
    ) AS contribution_margin_per_night_order
FROM city_night_orders cno
INNER JOIN city_fixed_cost cfc ON cno.city = cfc.city
ORDER BY contribution_margin_per_night_order ASC;

-- Q8: Night repeat rate: of customers with >= 1 night order since launch, what % placed >= 2?
-- QUERY_ID: q08_night_repeat_rate
WITH cust_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM orders
    WHERE is_post_launch = TRUE
      AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night_orders;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
-- QUERY_ID: q09_refund_rate_night_vs_day
SELECT
    day_night,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN refund_amount > 0 THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 4) AS refund_rate_gmv_pct
FROM order_unit_economics
WHERE is_post_launch = TRUE
GROUP BY day_night
ORDER BY day_night DESC;

-- Q10: How many duplicate order rows did you remove?
-- QUERY_ID: q10_duplicates_removed
SELECT
    metric_value AS duplicate_rows_removed,
    notes
FROM audit_metrics
WHERE metric_name = 'total_duplicate_rows_removed';

-- Q11: How many raw rows have timestamps stamped in UTC?
-- QUERY_ID: q11_raw_utc_rows
SELECT
    metric_value AS raw_utc_timestamp_rows,
    notes
FROM audit_metrics
WHERE metric_name = 'raw_utc_timestamp_rows';

-- Q12: Experiment: night orders per assigned user (free_delivery vs control) since launch & % lift.
-- QUERY_ID: q12_experiment_night_orders_per_user
WITH user_night AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        COUNT(o.order_id) AS night_orders
    FROM experiment_assignment ea
    LEFT JOIN orders o
        ON ea.customer_id = o.customer_id
       AND o.is_post_launch = TRUE
       AND o.is_night = TRUE
    GROUP BY 1, 2
),
grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS night_orders_per_user
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.total_night_orders,
    ROUND(g.night_orders_per_user, 6) AS night_orders_per_user,
    ROUND(
        100.0 * (
            g.night_orders_per_user
            - (SELECT night_orders_per_user FROM grp WHERE experiment_group = 'control')
        ) / (SELECT night_orders_per_user FROM grp WHERE experiment_group = 'control'),
        4
    ) AS lift_vs_control_pct
FROM grp g
ORDER BY g.experiment_group DESC;
