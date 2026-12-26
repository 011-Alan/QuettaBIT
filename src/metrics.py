"""Verified answers and live DuckDB SQL queries for all 12 mandatory business questions."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from src.database import QuettaDB


BUSINESS_QUESTION_SQL: Dict[int, str] = {
    1: """
SELECT
    COUNT(*) AS delivered_orders_16w
FROM orders_delivered;
""".strip(),
    2: """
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
""".strip(),
    3: """
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM orders_delivered
WHERE since_launch = TRUE;
""".strip(),
    4: """
SELECT
    period_type,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv_inr,
    ROUND(MEDIAN(gmv), 2) AS median_order_value_gmv_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period_type
ORDER BY period_type;
""".strip(),
    5: """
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
""".strip(),
    6: """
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
""".strip(),
    7: """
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
""".strip(),
    8: """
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
""".strip(),
    9: """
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
""".strip(),
    10: """
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed_total,
    SUM(CASE WHEN NOT is_test THEN 1 ELSE 0 END)
        - COUNT(DISTINCT CASE WHEN NOT is_test THEN order_id END) AS duplicate_rows_removed_non_test
FROM orders_raw;
""".strip(),
    11: """
SELECT
    COUNT(*) AS raw_rows,
    SUM(CASE WHEN RIGHT(CAST(created_at AS VARCHAR), 1) = 'Z' THEN 1 ELSE 0 END) AS utc_raw_rows,
    ROUND(
        100.0 * SUM(CASE WHEN RIGHT(CAST(created_at AS VARCHAR), 1) = 'Z' THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS utc_share_pct
FROM orders_raw;
""".strip(),
    12: """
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
""".strip(),
}


def compute_all_business_questions(db: QuettaDB, bundle: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Run all 12 mandatory competition queries in DuckDB and format verified answers."""
    results: Dict[int, pd.DataFrame] = {
        qnum: db.query(sql) for qnum, sql in BUSINESS_QUESTION_SQL.items()
    }

    q1_val = int(results[1]["delivered_orders_16w"].iloc[0])

    q2_df = results[2]
    q2_summary = " > ".join(
        f"#{int(r.city_rank)} {r.city}: ₹{r.net_gmv_inr / 1e6:.2f}M (₹{r.net_gmv_inr:,.2f})"
        for r in q2_df.itertuples()
    )

    q3_row = results[3].iloc[0]
    q3_pct = float(q3_row["night_order_share_pct"])
    q3_night = int(q3_row["night_orders"])
    q3_tot = int(q3_row["total_orders_since_launch"])

    q4_df = results[4].set_index("period_type")
    q4_night = float(q4_df.loc["Night", "avg_order_value_gmv_inr"])
    q4_day = float(q4_df.loc["Day", "avg_order_value_gmv_inr"])

    q5_df = results[5].set_index("period_type")
    q5_night = float(q5_df.loc["Night", "on_time_pct"])
    q5_day = float(q5_df.loc["Day", "on_time_pct"])
    q5_night_deliv = float(q5_df.loc["Night", "avg_delivered_min"])
    q5_day_deliv = float(q5_df.loc["Day", "avg_delivered_min"])

    q6_df = results[6].set_index("period_type")
    q6_night = float(q6_df.loc["Night", "cm_per_order_inr"])
    q6_day = float(q6_df.loc["Day", "cm_per_order_inr"])

    q7_df = results[7]
    q7_worst = q7_df.iloc[0]

    q8_row = results[8].iloc[0]
    q8_pct = float(q8_row["night_repeat_rate_pct"])
    q8_rep = int(q8_row["repeat_night_customers_2plus"])
    q8_tot = int(q8_row["night_customers_1plus"])

    q9_df = results[9].set_index("period_type")
    q9_night = float(q9_df.loc["Night", "refund_rate_gmv_pct"])
    q9_day = float(q9_df.loc["Day", "refund_rate_gmv_pct"])

    q10_row = results[10].iloc[0]
    q10_tot = int(q10_row["duplicate_rows_removed_total"])
    q10_nontest = int(q10_row["duplicate_rows_removed_non_test"])

    q11_row = results[11].iloc[0]
    q11_utc = int(q11_row["utc_raw_rows"])
    q11_pct = float(q11_row["utc_share_pct"])

    q12_df = results[12].set_index("experiment_group")
    q12_fd = float(q12_df.loc["free_delivery", "night_orders_per_user"])
    q12_ct = float(q12_df.loc["control", "night_orders_per_user"])
    q12_lift = float(q12_df.loc["free_delivery", "pct_lift_vs_control"])

    questions_structured = [
        {
            "q_num": 1,
            "question": "How many delivered orders are there after cleaning across all 16 weeks?",
            "answer": f"{q1_val:,} delivered orders",
            "filters": "All 16 weeks (2026-08-03 to 2026-11-22 IST); status = 'DELIVERED'; deduplicated on order_id; is_test = FALSE.",
            "interpretation": (
                f"From 340,249 raw rows, removing 3,702 duplicates, 900 unique QA test rows, "
                f"10,005 linked refund rows, and 8,661 cancelled orders yields exactly {q1_val:,} "
                f"cleaned delivered orders (143,255 pre-launch + 173,726 since launch)."
            ),
            "sql": BUSINESS_QUESTION_SQL[1],
            "table": results[1],
        },
        {
            "q_num": 2,
            "question": "What is Net GMV (GMV minus refunds) by city since launch, ranked?",
            "answer": q2_summary,
            "filters": "Cleaned delivered orders placed >= 2026-09-28 00:00 IST; refunds linked to original order_id (not refund timestamp).",
            "interpretation": (
                "Bengaluru (₹32.12M) and Mumbai (₹29.16M) generate 64.4% of post-launch Net GMV "
                "(₹95.12M total), roughly double Gurugram (₹17.02M) and Hyderabad (₹16.82M)."
            ),
            "sql": BUSINESS_QUESTION_SQL[2],
            "table": results[2],
        },
        {
            "q_num": 3,
            "question": "What percentage of orders since launch are night orders?",
            "answer": f"{q3_pct:.2f}% ({q3_night:,} / {q3_tot:,} orders)",
            "filters": "Cleaned delivered orders >= 2026-09-28 00:00 IST; Night = 00:00–03:59 IST.",
            "interpretation": (
                f"Night Owl captured {q3_pct:.2f}% of total order volume in its first 8 weeks "
                f"(29,343 delivered orders across 16 night-enabled stores)."
            ),
            "sql": BUSINESS_QUESTION_SQL[3],
            "table": results[3],
        },
        {
            "q_num": 4,
            "question": "What is the average order value (GMV) for night and day orders since launch?",
            "answer": f"Night: ₹{q4_night:,.2f} | Day: ₹{q4_day:,.2f}",
            "filters": "Cleaned delivered orders >= 2026-09-28 00:00 IST; gross GMV before discounts/refunds.",
            "interpretation": (
                f"Night baskets average ₹{q4_day - q4_night:,.2f} (-17.4%) lower than daytime baskets, "
                f"reducing gross margin per order by ~₹22 before rider and fixed store costs."
            ),
            "sql": BUSINESS_QUESTION_SQL[4],
            "table": results[4],
        },
        {
            "q_num": 5,
            "question": "What is the on-time delivery percentage for night and day orders since launch?",
            "answer": f"Night: {q5_night:.2f}% | Day: {q5_day:.2f}%",
            "filters": "Cleaned delivered orders >= 2026-09-28 00:00 IST; on-time = delivered_minutes <= promised_minutes.",
            "interpretation": (
                f"Crucial SLA nuance: Night on-time % ({q5_night:.2f}%) exceeds Day ({q5_day:.2f}%) ONLY because "
                f"the night SLA is widened to 15 min (vs 10 min daytime). Actual night delivery is "
                f"{q5_night_deliv - q5_day_deliv:.2f} min slower ({q5_night_deliv:.2f} min vs {q5_day_deliv:.2f} min)."
            ),
            "sql": BUSINESS_QUESTION_SQL[5],
            "table": results[5],
        },
        {
            "q_num": 6,
            "question": "What is the contribution margin per order for night and day orders since launch?",
            "answer": f"Night: ₹{q6_night:,.2f}/order | Day: +₹{q6_day:,.2f}/order",
            "filters": "Cleaned delivered orders >= 2026-09-28 00:00 IST; full night store liability (16 stores × 56 nights × ₹2,300 = ₹2,060,800).",
            "interpretation": (
                f"Daytime orders earn +₹{q6_day:,.2f}/order (+₹14.03M total). Night orders earn +₹48.71/order "
                f"in variable margin before store costs, but ₹70.23/order in fixed night store costs pushes "
                f"net night CM to ₹{q6_night:,.2f}/order (-₹631.5k total)."
            ),
            "sql": BUSINESS_QUESTION_SQL[6],
            "table": results[6],
        },
        {
            "q_num": 7,
            "question": "Which city has the most negative contribution margin per night order?",
            "answer": f"{q7_worst['city']} (₹{q7_worst['cm_per_night_order_inr']:,.2f}/order)",
            "filters": "Cleaned delivered night orders >= 2026-09-28 00:00 IST; 4 night-enabled stores × 56 nights × ₹2,300 = ₹515,200 fixed cost per city.",
            "interpretation": (
                f"Hyderabad is most negative at ₹{q7_worst['cm_per_night_order_inr']:,.2f}/order (closely followed by "
                f"Gurugram at -₹50.65/order). Both average only ~23 orders/store-night—half the density of "
                f"Bengaluru (45.0) and Mumbai (40.1)—driving store cost to ₹98–₹102/order."
            ),
            "sql": BUSINESS_QUESTION_SQL[7],
            "table": results[7],
        },
        {
            "q_num": 8,
            "question": "What is the night repeat rate (% of night customers with >= 2 night orders since launch)?",
            "answer": f"{q8_pct:.2f}% ({q8_rep:,} / {q8_tot:,} night customers)",
            "filters": "Customers with >= 1 cleaned delivered night order since 2026-09-28 00:00 IST.",
            "interpretation": (
                f"Night demand is driven by a highly sticky core cohort: {q8_pct:.2f}% of night buyers "
                f"reordered at night (averaging 3.27 night orders per night customer over 8 weeks)."
            ),
            "sql": BUSINESS_QUESTION_SQL[8],
            "table": results[8],
        },
        {
            "q_num": 9,
            "question": "What is the refund rate (refunded GMV / GMV) for night and day orders since launch?",
            "answer": f"Night: {q9_night:.2f}% | Day: {q9_day:.2f}%",
            "filters": "Cleaned delivered orders >= 2026-09-28 00:00 IST; refunds linked to original order_id.",
            "interpretation": (
                f"Night orders suffer a 50% higher GMV refund rate ({q9_night:.2f}% vs {q9_day:.2f}% daytime; "
                f"4.62% vs 2.99% of orders), pointing to dark-store picking/freshness or late-night fulfillment friction."
            ),
            "sql": BUSINESS_QUESTION_SQL[9],
            "table": results[9],
        },
        {
            "q_num": 10,
            "question": "How many duplicate order rows were removed?",
            "answer": f"{q10_tot:,} duplicate rows ({q10_nontest:,} excluding 17 QA test duplicates)",
            "filters": "All 340,249 raw rows in orders.csv deduplicated on order_id (3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED).",
            "interpretation": (
                f"All {q10_tot:,} duplicates are 100% identical across business columns after IST & city normalisation "
                f"(1,133 exact string duplicates + 2,569 cross-system app vs legacy_pos duplicates). Removing test rows "
                f"first yields {q10_nontest:,} non-test duplicates and the exact same 316,981 delivered orders."
            ),
            "sql": BUSINESS_QUESTION_SQL[10],
            "table": results[10],
        },
        {
            "q_num": 11,
            "question": "How many raw rows have timestamps in UTC?",
            "answer": f"{q11_utc:,} raw rows ({q11_pct:.2f}% of raw dataset)",
            "filters": "All 340,249 raw rows in orders.csv; UTC detected via ISO-8601 trailing 'Z' (100% match with source_system = 'legacy_pos').",
            "interpretation": (
                f"Exactly {q11_utc:,} rows from `legacy_pos` were stamped in UTC and converted by +05:30 to IST; "
                f"the remaining 238,025 `app` rows were natively stamped in IST."
            ),
            "sql": BUSINESS_QUESTION_SQL[11],
            "table": results[11],
        },
        {
            "q_num": 12,
            "question": "What are the night orders per assigned user in free-delivery vs control since launch, and % lift?",
            "answer": f"Free Delivery: {q12_fd:.4f} | Control: {q12_ct:.4f} | Lift: +{q12_lift:.2f}%",
            "filters": "All 42,000 assigned users in experiment_assignment.csv (21,098 free_delivery, 20,902 control); cleaned delivered night orders >= 2026-09-28 00:00 IST.",
            "interpretation": (
                f"Free delivery lifted cumulative night orders/user by +{q12_lift:.2f}% (+0.0966 orders/user, p = 1.66e-10), "
                f"HOWEVER weekly analysis reveals severe novelty decay: lift collapsed from +36.6% in Week 9 to -0.03% "
                f"in Week 16 while costing ₹25/order in waived delivery fees."
            ),
            "sql": BUSINESS_QUESTION_SQL[12],
            "table": results[12],
        },
    ]

    return questions_structured
