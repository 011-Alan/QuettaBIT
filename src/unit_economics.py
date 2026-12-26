"""Complete unit-economics and P&L build-up calculations for Zippto."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from src.config import HOUR_BANDS, NIGHT_HOURS_IST


def _filter_orders_and_grid(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    since_launch_only: bool = True,
    cities: Optional[List[str]] = None,
    weeks: Optional[List[int]] = None,
    experiment_groups: Optional[List[str]] = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Filter delivered orders and store-night grid consistently."""
    df = delivered
    grid = store_night_grid

    if since_launch_only:
        df = df[df["since_launch"]]

    if cities:
        df = df[df["city"].isin(cities)]
        grid = grid[grid["city"].isin(cities)]

    if weeks:
        df = df[df["week_num"].isin(weeks)]
        grid = grid[grid["week_num"].isin(weeks)]

    if experiment_groups:
        df = df[df["experiment_group"].isin(experiment_groups)]

    return df, grid


def compute_pnl_summary(
    orders_df: pd.DataFrame,
    night_store_cost_total: float,
) -> Dict[str, float]:
    """Compute the complete 10-step unit economics build-up for any order slice."""
    n = int(len(orders_df))
    gmv = float(orders_df["gmv"].sum())
    discount = float(orders_df["discount"].sum())
    refunded_gmv = float(orders_df["refund_amount"].sum())
    net_gmv_after_discount = gmv - discount
    net_gmv_after_refund = gmv - refunded_gmv
    gross_margin_goods = float(orders_df["gross_margin_goods"].sum())
    delivery_fee = float(orders_df["delivery_fee"].sum())
    net_revenue = float(orders_df["net_revenue"].sum())
    rider_cost = float(orders_df["rider_cost_per_order"].sum())
    packaging_cost = float(orders_df["packaging_cost"].sum())
    cm_before_store = net_revenue - rider_cost - packaging_cost
    contribution_margin = cm_before_store - night_store_cost_total

    def safe_div(num: float, den: float) -> float:
        return num / den if den else 0.0

    return {
        "orders": n,
        "gmv": gmv,
        "discount": discount,
        "net_gmv_after_discount": net_gmv_after_discount,
        "refunded_gmv": refunded_gmv,
        "net_gmv_after_refund": net_gmv_after_refund,
        "gross_margin_goods": gross_margin_goods,
        "delivery_fee": delivery_fee,
        "net_revenue": net_revenue,
        "rider_cost": rider_cost,
        "packaging_cost": packaging_cost,
        "night_store_cost": float(night_store_cost_total),
        "cm_before_store": cm_before_store,
        "contribution_margin": contribution_margin,
        "aov": safe_div(gmv, n),
        "discount_per_order": safe_div(discount, n),
        "delivery_fee_per_order": safe_div(delivery_fee, n),
        "net_revenue_per_order": safe_div(net_revenue, n),
        "rider_cost_per_order": safe_div(rider_cost, n),
        "packaging_cost_per_order": safe_div(packaging_cost, n),
        "night_store_cost_per_order": safe_div(night_store_cost_total, n),
        "cm_before_store_per_order": safe_div(cm_before_store, n),
        "cm_per_order": safe_div(contribution_margin, n),
        "cm_pct_of_net_revenue": safe_div(contribution_margin, net_revenue) * 100.0,
        "cm_pct_of_gmv": safe_div(contribution_margin, gmv) * 100.0,
        "refund_rate_pct": safe_div(refunded_gmv, gmv) * 100.0,
        "on_time_pct": float(orders_df["is_on_time"].mean() * 100.0) if n else 0.0,
    }


def pnl_by_period(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    since_launch_only: bool = True,
    cities: Optional[List[str]] = None,
    weeks: Optional[List[int]] = None,
) -> pd.DataFrame:
    """Day vs Night complete P&L comparison using full store-night cost liability."""
    df, grid = _filter_orders_and_grid(
        delivered, store_night_grid, since_launch_only, cities, weeks
    )
    total_night_store_cost = float(grid["night_store_cost"].sum())

    rows = []
    for period, store_cost in [("Day", 0.0), ("Night", total_night_store_cost)]:
        sub = df[df["period_type"] == period]
        summary = compute_pnl_summary(sub, store_cost)
        summary["period_type"] = period
        rows.append(summary)

    # Also add Overall
    overall = compute_pnl_summary(df, total_night_store_cost)
    overall["period_type"] = "All Orders"
    rows.append(overall)
    return pd.DataFrame(rows)


def pnl_by_city(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    period_filter: str = "Night",
    since_launch_only: bool = True,
    weeks: Optional[List[int]] = None,
) -> pd.DataFrame:
    """City-level profitability (supports 'Night', 'Day', or 'All')."""
    df, grid = _filter_orders_and_grid(
        delivered, store_night_grid, since_launch_only, None, weeks
    )
    if period_filter in ("Night", "Day"):
        df = df[df["period_type"] == period_filter]

    rows = []
    for city in sorted(df["city"].dropna().unique()):
        sub = df[df["city"] == city]
        if period_filter == "Day":
            sn_cost = 0.0
            sn_count = 0
            zero_sn = 0
        else:
            c_grid = grid[grid["city"] == city]
            sn_cost = float(c_grid["night_store_cost"].sum())
            sn_count = int(len(c_grid))
            zero_sn = int(c_grid["is_zero_order_night"].sum())

        summary = compute_pnl_summary(sub, sn_cost)
        summary["city"] = city
        summary["store_nights"] = sn_count
        summary["zero_order_store_nights"] = zero_sn
        summary["orders_per_store_night"] = (
            summary["orders"] / sn_count if sn_count else np.nan
        )
        rows.append(summary)

    res = pd.DataFrame(rows)
    if not res.empty:
        res = res.sort_values("cm_per_order", ascending=True).reset_index(drop=True)
    return res


def pnl_by_hour_band(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    since_launch_only: bool = True,
    cities: Optional[List[str]] = None,
    weeks: Optional[List[int]] = None,
    night_allocation_mode: str = "equal_hour",
) -> pd.DataFrame:
    """Profitability by hour band.

    `night_allocation_mode`:
      - 'equal_hour': splits ₹2,300/store-night equally across the 4 operating night hours
        (₹575 per store-night-hour), revealing true marginal economics of keeping stores open at 02:00-04:00.
      - 'proportional': allocates store-night fixed cost proportionally by order volume.
    """
    df, grid = _filter_orders_and_grid(
        delivered, store_night_grid, since_launch_only, cities, weeks
    )
    total_night_store_cost = float(grid["night_store_cost"].sum())
    total_night_orders = int((df["is_night"]).sum())

    rows = []
    for label, hours in HOUR_BANDS:
        sub = df[df["hour_ist"].isin(hours)]
        is_night_band = all(h in NIGHT_HOURS_IST for h in hours)
        if not is_night_band:
            alloc_cost = 0.0
        elif night_allocation_mode == "equal_hour":
            alloc_cost = total_night_store_cost * (len(hours) / len(NIGHT_HOURS_IST))
        else:
            alloc_cost = (
                total_night_store_cost * (len(sub) / total_night_orders)
                if total_night_orders
                else 0.0
            )
        summary = compute_pnl_summary(sub, alloc_cost)
        summary["hour_band"] = label
        summary["period_type"] = "Night" if is_night_band else "Day"
        summary["start_hour"] = min(hours)
        rows.append(summary)

    return pd.DataFrame(rows)


def pnl_by_week(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    period_filter: str = "All",
    since_launch_only: bool = False,
    cities: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Weekly profitability trend across Weeks 1–16 (or 9–16)."""
    df, grid = _filter_orders_and_grid(
        delivered, store_night_grid, since_launch_only, cities, None
    )
    if period_filter in ("Night", "Day"):
        df = df[df["period_type"] == period_filter]

    rows = []
    for wk in sorted(df["week_num"].unique()):
        sub = df[df["week_num"] == wk]
        if period_filter == "Day" or wk < 9:
            sn_cost = 0.0
        else:
            sn_cost = float(grid.loc[grid["week_num"] == wk, "night_store_cost"].sum())
        summary = compute_pnl_summary(sub, sn_cost)
        summary["week_num"] = int(wk)
        summary["week_label"] = f"W{int(wk):02d}"
        summary["week_start"] = sub["order_date"].min()
        rows.append(summary)
    return pd.DataFrame(rows)


def pnl_by_store(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    cities: Optional[List[str]] = None,
    weeks: Optional[List[int]] = None,
) -> pd.DataFrame:
    """Night profitability for each of the 16 night-enabled dark stores."""
    df, grid = _filter_orders_and_grid(
        delivered, store_night_grid, True, cities, weeks
    )
    df_night = df[df["is_night"]]

    rows = []
    for (city, store_id), g_sub in grid.groupby(["city", "store_id"]):
        sub = df_night[df_night["store_id"] == store_id]
        sn_cost = float(g_sub["night_store_cost"].sum())
        sn_count = int(len(g_sub))
        summary = compute_pnl_summary(sub, sn_cost)
        summary["city"] = city
        summary["store_id"] = store_id
        summary["store_nights"] = sn_count
        summary["orders_per_store_night"] = (
            summary["orders"] / sn_count if sn_count else 0.0
        )
        rows.append(summary)

    res = pd.DataFrame(rows)
    if not res.empty:
        res = res.sort_values("cm_per_order", ascending=True).reset_index(drop=True)
    return res


def pnl_by_experiment_group(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    period_filter: str = "Night",
    cities: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Profitability breakdown comparing free_delivery vs control groups since launch."""
    df, grid = _filter_orders_and_grid(
        delivered, store_night_grid, True, cities, None
    )
    if period_filter in ("Night", "Day"):
        df = df[df["period_type"] == period_filter]

    total_sn_cost = (
        0.0 if period_filter == "Day" else float(grid["night_store_cost"].sum())
    )
    total_orders = len(df)

    rows = []
    for grp in ["control", "free_delivery"]:
        sub = df[df["experiment_group"] == grp]
        # Allocate shared fixed store cost proportionally by order share for per-group P&L view
        alloc_cost = (
            total_sn_cost * (len(sub) / total_orders) if total_orders else 0.0
        )
        summary = compute_pnl_summary(sub, alloc_cost)
        summary["experiment_group"] = grp
        rows.append(summary)
    return pd.DataFrame(rows)
