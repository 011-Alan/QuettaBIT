-- =============================================================================
-- QuettaBIT Analytical SQL Queries (DuckDB Dialect)
-- Business: Zippto Night Owl (16 Weeks: 2026-08-03 to 2026-11-22 IST)
-- Night Window: 00:00 - 03:59 IST | Day Window: 04:00 - 23:59 IST (all non-night) | Launch Cutoff: 2026-09-28 00:00 IST
-- =============================================================================

-- Q1. Delivered orders after cleaning across all 16 weeks
SELECT
    COUNT(*) AS delivered_orders_16w
FROM orders_delivered;

-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked
SELECT
    RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3. Share of orders since launch that are night orders (%)
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM orders_delivered
WHERE since_launch = TRUE;

-- Q4. Average order value (GMV) for night and day orders since launch
SELECT
    period_type,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv_inr,
    ROUND(MEDIAN(gmv), 2) AS median_order_value_gmv_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type;

-- Q5. On-time delivery percentage for night and day orders since launch
SELECT
    period_type,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
    ROUND(AVG(promised_minutes), 1) AS avg_promised_min,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type;

-- Q6. Contribution margin per order for night and day orders since launch
--     Includes complete night store cost liability across all night-enabled store-nights
--     (16 night-enabled stores x 56 nights x INR 2,300 = INR 2,060,800)
WITH store_cost_liability AS (
    SELECT SUM(night_store_cost) AS total_night_store_cost
    FROM store_night_grid
),
order_agg AS (
    SELECT
        period_type,
        COUNT(*) AS orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM orders_delivered
    WHERE since_launch = TRUE
    GROUP BY period_type
)
SELECT
    o.period_type,
    o.orders,
    ROUND(o.net_revenue, 2) AS net_revenue_inr,
    ROUND(o.rider_cost, 2) AS rider_cost_inr,
    ROUND(o.packaging_cost, 2) AS packaging_cost_inr,
    ROUND(CASE WHEN o.period_type = 'Night' THEN s.total_night_store_cost ELSE 0.0 END, 2) AS night_store_cost_inr,
    ROUND(
        o.net_revenue - o.rider_cost - o.packaging_cost
        - CASE WHEN o.period_type = 'Night' THEN s.total_night_store_cost ELSE 0.0 END,
        2
    ) AS total_contribution_margin_inr,
    ROUND(
        (
            o.net_revenue - o.rider_cost - o.packaging_cost
            - CASE WHEN o.period_type = 'Night' THEN s.total_night_store_cost ELSE 0.0 END
        ) / o.orders,
        2
    ) AS cm_per_order_inr
FROM order_agg o
CROSS JOIN store_cost_liability s
ORDER BY o.period_type;

-- Q7. City with the most negative contribution margin per night order
WITH city_store_cost AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        SUM(night_store_cost) AS night_store_cost_inr
    FROM store_night_grid
    GROUP BY city
),
city_night_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue_inr,
        SUM(rider_cost_per_order) AS rider_cost_inr,
        SUM(packaging_cost) AS packaging_cost_inr
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    s.store_nights,
    ROUND(o.night_orders * 1.0 / s.store_nights, 2) AS orders_per_store_night,
    ROUND(s.night_store_cost_inr / o.night_orders, 2) AS store_cost_per_order_inr,
    ROUND(o.net_revenue_inr - o.rider_cost_inr - o.packaging_cost_inr - s.night_store_cost_inr, 2) AS total_cm_inr,
    ROUND((o.net_revenue_inr - o.rider_cost_inr - o.packaging_cost_inr - s.night_store_cost_inr) / o.night_orders, 2) AS cm_per_night_order_inr
FROM city_night_orders o
JOIN city_store_cost s ON o.city = s.city
ORDER BY cm_per_night_order_inr ASC;

-- Q8. Night repeat rate (% of customers with >= 1 night order who placed >= 2)
WITH night_customer_counts AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers_1plus,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers_2plus,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM night_customer_counts;

-- Q9. Refund rate (refunded GMV as % of GMV) for night and day orders since launch
SELECT
    period_type,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN is_refunded THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_gmv_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type;

-- Q10. Duplicate order rows removed from raw orders.csv
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed_total,
    SUM(CASE WHEN NOT is_test THEN 1 ELSE 0 END)
        - COUNT(DISTINCT CASE WHEN NOT is_test THEN order_id END) AS duplicate_rows_removed_non_test
FROM orders_raw;

-- Q11. Raw rows with timestamps in UTC
SELECT
    COUNT(*) AS raw_rows,
    SUM(CASE WHEN RIGHT(CAST(created_at AS VARCHAR), 1) = 'Z' THEN 1 ELSE 0 END) AS utc_raw_rows,
    ROUND(
        100.0 * SUM(CASE WHEN RIGHT(CAST(created_at AS VARCHAR), 1) = 'Z' THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS utc_share_pct
FROM orders_raw;

-- Q12. Experiment: Night orders per assigned user in free_delivery vs control and % lift
WITH user_night_orders AS (
    SELECT
        e.experiment_group,
        e.customer_id,
        COALESCE(o.night_orders, 0) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN (
        SELECT customer_id, COUNT(*) AS night_orders
        FROM orders_delivered
        WHERE since_launch = TRUE AND is_night = TRUE
        GROUP BY customer_id
    ) o ON e.customer_id = o.customer_id
),
grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS night_orders_per_user
    FROM user_night_orders
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 4) AS night_orders_per_user,
    ROUND(
        100.0 * (
            MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END) OVER ()
            - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ()
        ) / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER (),
        2
    ) AS pct_lift_vs_control
FROM grp
ORDER BY experiment_group;
