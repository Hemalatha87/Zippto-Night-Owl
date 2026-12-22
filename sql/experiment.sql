-- =============================================================================
-- Zippto Night Owl: Intent-to-Treat (ITT) Experiment Evaluation (DuckDB SQL)
-- Compares free_delivery vs control across ALL 42,000 assigned customers
-- (including zero-order users).
-- =============================================================================

-- Customer-level ITT table for post-launch night orders
-- QUERY_ID: exp_customer_level_summary
WITH cust_night AS (
    SELECT
        o.customer_id,
        COUNT(*) AS night_orders,
        SUM(o.gmv) AS night_gmv,
        SUM(o.net_revenue) AS night_net_revenue,
        SUM(o.contribution_margin) AS night_contribution_margin,
        SUM(o.delivery_fee) AS night_delivery_fee,
        SUM(o.discount) AS night_discount,
        SUM(o.refund_amount) AS night_refund_amount
    FROM order_unit_economics o
    WHERE o.is_post_launch = TRUE
      AND o.is_night = TRUE
    GROUP BY o.customer_id
)
SELECT
    ea.experiment_group,
    COUNT(*) AS assigned_users,
    SUM(CASE WHEN COALESCE(cn.night_orders, 0) >= 1 THEN 1 ELSE 0 END) AS converted_users,
    ROUND(100.0 * SUM(CASE WHEN COALESCE(cn.night_orders, 0) >= 1 THEN 1 ELSE 0 END) / COUNT(*), 4) AS conversion_rate_pct,
    SUM(COALESCE(cn.night_orders, 0)) AS total_night_orders,
    ROUND(AVG(COALESCE(cn.night_orders, 0)), 6) AS night_orders_per_user,
    ROUND(AVG(COALESCE(cn.night_gmv, 0.0)), 4) AS gmv_per_user,
    ROUND(AVG(COALESCE(cn.night_net_revenue, 0.0)), 4) AS net_revenue_per_user,
    ROUND(AVG(COALESCE(cn.night_contribution_margin, 0.0)), 4) AS contribution_per_user,
    ROUND(SUM(COALESCE(cn.night_net_revenue, 0.0)), 2) AS total_net_revenue,
    ROUND(SUM(COALESCE(cn.night_contribution_margin, 0.0)), 2) AS total_contribution_margin,
    ROUND(SUM(COALESCE(cn.night_delivery_fee, 0.0)), 2) AS total_delivery_fee_collected
FROM experiment_assignment ea
INNER JOIN customers c ON ea.customer_id = c.customer_id
LEFT JOIN cust_night cn ON ea.customer_id = cn.customer_id
GROUP BY ea.experiment_group
ORDER BY ea.experiment_group DESC;

-- Randomization Balance Check by City
-- QUERY_ID: exp_balance_by_city
SELECT
    c.city,
    ea.experiment_group,
    COUNT(*) AS assigned_users,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY c.city), 4) AS city_group_share_pct
FROM experiment_assignment ea
INNER JOIN customers c ON ea.customer_id = c.customer_id
GROUP BY c.city, ea.experiment_group
ORDER BY c.city, ea.experiment_group DESC;

-- Pre-launch Placebo Check (night orders before 2026-09-28 by future assignment group)
-- QUERY_ID: exp_prelaunch_placebo
WITH pre_night AS (
    SELECT
        o.customer_id,
        COUNT(*) AS pre_night_orders
    FROM orders o
    WHERE o.is_post_launch = FALSE
      AND o.is_night = TRUE
    GROUP BY o.customer_id
)
SELECT
    ea.experiment_group,
    COUNT(*) AS assigned_users,
    SUM(COALESCE(pn.pre_night_orders, 0)) AS pre_launch_night_orders,
    ROUND(AVG(COALESCE(pn.pre_night_orders, 0)), 6) AS pre_launch_night_orders_per_user
FROM experiment_assignment ea
LEFT JOIN pre_night pn ON ea.customer_id = pn.customer_id
GROUP BY ea.experiment_group
ORDER BY ea.experiment_group DESC;
