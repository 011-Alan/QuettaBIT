"""Customer intelligence, retention cohorts, and Bonus A (Night-vs-Day behaviour)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def build_customer_summary(
    delivered: pd.DataFrame,
    customers: pd.DataFrame,
    cities: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Build per-customer behavioural profiles across pre-launch (W1–W8) and post-launch (W9–W16)."""
    cust = customers.copy()
    df = delivered
    if cities:
        cust = cust[cust["city"].isin(cities)]
        df = df[df["city"].isin(cities)]

    pre = df[~df["since_launch"]]
    post = df[df["since_launch"]]
    post_day = post[~post["is_night"]]
    post_night = post[post["is_night"]]

    pre_g = pre.groupby("customer_id", as_index=False).agg(
        pre_day_orders=("order_id", "count"),
        pre_day_gmv=("gmv", "sum"),
    )
    post_day_g = post_day.groupby("customer_id", as_index=False).agg(
        post_day_orders=("order_id", "count"),
        post_day_gmv=("gmv", "sum"),
        post_day_cm=("contribution_margin", "sum"),
    )
    post_night_g = post_night.groupby("customer_id", as_index=False).agg(
        post_night_orders=("order_id", "count"),
        post_night_gmv=("gmv", "sum"),
        post_night_cm=("contribution_margin", "sum"),
        first_night_week=("week_num", "min"),
        active_night_weeks=("week_num", "nunique"),
    )

    u = (
        cust.merge(pre_g, on="customer_id", how="left")
        .merge(post_day_g, on="customer_id", how="left")
        .merge(post_night_g, on="customer_id", how="left")
    )

    zero_cols = [
        "pre_day_orders", "pre_day_gmv",
        "post_day_orders", "post_day_gmv", "post_day_cm",
        "post_night_orders", "post_night_gmv", "post_night_cm",
        "active_night_weeks",
    ]
    for c in zero_cols:
        u[c] = u[c].fillna(0.0)

    u["post_total_orders"] = u["post_day_orders"] + u["post_night_orders"]
    u["post_total_gmv"] = u["post_day_gmv"] + u["post_night_gmv"]
    u["post_total_cm"] = u["post_day_cm"] + u["post_night_cm"]
    u["is_night_user"] = u["post_night_orders"] >= 1
    u["is_day_user"] = u["post_day_orders"] >= 1
    u["day_orders_delta"] = u["post_day_orders"] - u["pre_day_orders"]
    u["day_gmv_delta"] = u["post_day_gmv"] - u["pre_day_gmv"]

    # Channel segment
    u["channel_segment"] = np.select(
        [
            (u["post_night_orders"] >= 1) & (u["post_day_orders"] >= 1),
            (u["post_night_orders"] >= 1) & (u["post_day_orders"] == 0),
            (u["post_night_orders"] == 0) & (u["post_day_orders"] >= 1),
        ],
        ["Omnichannel (Day + Night)", "Night-Only", "Day-Only"],
        default="Inactive Post-Launch",
    )

    # Frequency tier (post-launch total orders)
    u["frequency_tier"] = pd.cut(
        u["post_total_orders"],
        bins=[-0.1, 0.5, 1.5, 4.5, 9.5, 1000],
        labels=["Inactive (0)", "One-Time (1)", "Occasional (2–4)", "Regular (5–9)", "Power (10+)"],
    ).astype(str)

    return u


def compute_customer_kpis(cust_df: pd.DataFrame) -> Dict[str, Any]:
    """Compute core customer intelligence & repeat metrics."""
    active_post = cust_df[cust_df["post_total_orders"] >= 1]
    night_users = cust_df[cust_df["post_night_orders"] >= 1]
    day_users = cust_df[cust_df["post_day_orders"] >= 1]

    night_repeat_rate = (
        float((night_users["post_night_orders"] >= 2).mean() * 100.0)
        if len(night_users)
        else 0.0
    )
    day_repeat_rate = (
        float((day_users["post_day_orders"] >= 2).mean() * 100.0)
        if len(day_users)
        else 0.0
    )
    overall_repeat_rate = (
        float((active_post["post_total_orders"] >= 2).mean() * 100.0)
        if len(active_post)
        else 0.0
    )

    return {
        "total_registered": int(len(cust_df)),
        "active_post_launch": int(len(active_post)),
        "night_users": int(len(night_users)),
        "night_repeat_users": int((night_users["post_night_orders"] >= 2).sum()),
        "night_repeat_rate_pct": night_repeat_rate,
        "day_users": int(len(day_users)),
        "day_repeat_rate_pct": day_repeat_rate,
        "overall_repeat_rate_pct": overall_repeat_rate,
        "avg_night_orders_per_night_user": float(night_users["post_night_orders"].mean()) if len(night_users) else 0.0,
        "avg_day_orders_per_day_user": float(day_users["post_day_orders"].mean()) if len(day_users) else 0.0,
    }


def analyze_night_to_day_behavior(cust_df: pd.DataFrame) -> Dict[str, Any]:
    """Bonus A: Test whether customers who order at night also order more during the day.

    Performs BOTH:
      1. Cross-sectional comparison (Post-launch daytime orders & GMV: Night users vs Non-night users)
      2. Difference-in-Differences (DiD) comparing change in daytime orders from Pre-launch (W1–W8)
         to Post-launch (W9–W16) between Night users and Non-night users to control for baseline activity.
    """
    from scipy import stats

    night_u = cust_df[cust_df["is_night_user"]]
    non_night_u = cust_df[~cust_df["is_night_user"]]

    def compare(col: str) -> Dict[str, float]:
        a = night_u[col].to_numpy(dtype=float)
        b = non_night_u[col].to_numpy(dtype=float)
        t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
        diff = float(np.mean(a) - np.mean(b))
        se = float(np.sqrt(np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b)))
        return {
            "night_users_mean": float(np.mean(a)),
            "non_night_users_mean": float(np.mean(b)),
            "diff": diff,
            "ci_low": diff - 1.96 * se,
            "ci_high": diff + 1.96 * se,
            "t_stat": float(t_stat),
            "p_value": float(p_val),
        }

    post_day_ord = compare("post_day_orders")
    pre_day_ord = compare("pre_day_orders")
    did_ord = compare("day_orders_delta")
    post_day_gmv = compare("post_day_gmv")
    did_gmv = compare("day_gmv_delta")

    comparison_df = pd.DataFrame(
        [
            {"metric": "Pre-Launch Daytime Orders (W1–W8)", **pre_day_ord},
            {"metric": "Post-Launch Daytime Orders (W9–W16)", **post_day_ord},
            {"metric": "DiD: Change in Daytime Orders (Post − Pre)", **did_ord},
            {"metric": "Post-Launch Daytime GMV (₹)", **post_day_gmv},
            {"metric": "DiD: Change in Daytime GMV (₹)", **did_gmv},
        ]
    )

    # Also examine by night order intensity bucket (0, 1, 2-3, 4+ night orders)
    tmp = cust_df.copy()
    tmp["night_bucket"] = pd.cut(
        tmp["post_night_orders"],
        bins=[-0.1, 0.5, 1.5, 3.5, 1000],
        labels=["0 Night Orders", "1 Night Order", "2–3 Night Orders", "4+ Night Orders"],
    ).astype(str)
    intensity_df = (
        tmp.groupby("night_bucket", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            pre_day_orders=("pre_day_orders", "mean"),
            post_day_orders=("post_day_orders", "mean"),
            day_orders_delta=("day_orders_delta", "mean"),
            post_day_gmv=("post_day_gmv", "mean"),
            post_night_orders=("post_night_orders", "mean"),
            post_total_cm=("post_total_cm", "mean"),
        )
    )
    order_map = {
        "0 Night Orders": 0,
        "1 Night Order": 1,
        "2–3 Night Orders": 2,
        "4+ Night Orders": 3,
    }
    intensity_df["_ord"] = intensity_df["night_bucket"].map(order_map)
    intensity_df = intensity_df.sort_values("_ord").drop(columns=["_ord"]).reset_index(drop=True)

    return {
        "comparison_table": comparison_df,
        "intensity_table": intensity_df,
        "n_night_users": int(len(night_u)),
        "n_non_night_users": int(len(non_night_u)),
        "did_orders_diff": did_ord["diff"],
        "did_orders_p": did_ord["p_value"],
        "post_day_orders_diff": post_day_ord["diff"],
        "post_day_orders_p": post_day_ord["p_value"],
    }


def compute_night_cohort_retention(
    delivered: pd.DataFrame,
    cities: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Weekly retention matrix for Night Owl customer cohorts (Weeks 9–16)."""
    df = delivered[delivered["since_launch"] & delivered["is_night"]]
    if cities:
        df = df[df["city"].isin(cities)]

    first_wk = df.groupby("customer_id")["week_num"].min().rename("cohort_week")
    merged = df[["customer_id", "week_num"]].drop_duplicates().merge(
        first_wk, on="customer_id"
    )
    merged["weeks_since_first"] = merged["week_num"] - merged["cohort_week"]

    cohort_counts = (
        merged.groupby(["cohort_week", "weeks_since_first"])["customer_id"]
        .nunique()
        .unstack(fill_value=0)
    )
    cohort_sizes = cohort_counts[0]
    retention_pct = cohort_counts.divide(cohort_sizes, axis=0) * 100.0
    retention_pct.index = [f"W{int(w):02d} (n={int(cohort_sizes.loc[w]):,})" for w in retention_pct.index]
    retention_pct.columns = [f"Week +{int(c)}" for c in retention_pct.columns]
    return retention_pct.round(1)
