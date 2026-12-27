"""Vectorized unit-economics and P&L build-up calculations for Zippto."""

from __future__ import annotations

from typing import Dict, List, Optional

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
    hour_bands: Optional[List[str]] = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Filter delivered orders and store-night grid using a single combined boolean mask."""
    mask = np.ones(len(delivered), dtype=bool)
    if since_launch_only:
        mask &= delivered["since_launch"].to_numpy(dtype=bool)
    if cities:
        mask &= delivered["city"].isin(cities).to_numpy()
    if weeks:
        mask &= delivered["week_num"].isin(weeks).to_numpy()
    if experiment_groups:
        mask &= delivered["experiment_group"].isin(experiment_groups).to_numpy()
    if hour_bands:
        mask &= delivered["hour_band"].isin(hour_bands).to_numpy()
    df = delivered.loc[mask]

    g_mask = np.ones(len(store_night_grid), dtype=bool)
    if cities:
        g_mask &= store_night_grid["city"].isin(cities).to_numpy()
    if weeks:
        g_mask &= store_night_grid["week_num"].isin(weeks).to_numpy()
    grid = store_night_grid.loc[g_mask]
    return df, grid


def _finalize_pnl_columns(agg: pd.DataFrame) -> pd.DataFrame:
    """Compute derived per-order and percentage unit-economics metrics vectorized."""
    n = agg["orders"].replace(0, np.nan)
    agg["net_gmv_after_discount"] = agg["gmv"] - agg["discount"]
    agg["net_gmv_after_refund"] = agg["gmv"] - agg["refunded_gmv"]
    agg["cm_before_store"] = agg["net_revenue"] - agg["rider_cost"] - agg["packaging_cost"]
    agg["contribution_margin"] = agg["cm_before_store"] - agg["night_store_cost"]

    agg["aov"] = (agg["gmv"] / n).fillna(0.0)
    agg["discount_per_order"] = (agg["discount"] / n).fillna(0.0)
    agg["delivery_fee_per_order"] = (agg["delivery_fee"] / n).fillna(0.0)
    agg["net_revenue_per_order"] = (agg["net_revenue"] / n).fillna(0.0)
    agg["rider_cost_per_order"] = (agg["rider_cost"] / n).fillna(0.0)
    agg["packaging_cost_per_order"] = (agg["packaging_cost"] / n).fillna(0.0)
    agg["night_store_cost_per_order"] = (agg["night_store_cost"] / n).fillna(0.0)
    agg["cm_before_store_per_order"] = (agg["cm_before_store"] / n).fillna(0.0)
    agg["cm_per_order"] = (agg["contribution_margin"] / n).fillna(0.0)
    agg["cm_pct_of_net_revenue"] = (
        agg["contribution_margin"] / agg["net_revenue"].replace(0, np.nan) * 100.0
    ).fillna(0.0)
    agg["cm_pct_of_gmv"] = (
        agg["contribution_margin"] / agg["gmv"].replace(0, np.nan) * 100.0
    ).fillna(0.0)
    agg["refund_rate_pct"] = (
        agg["refunded_gmv"] / agg["gmv"].replace(0, np.nan) * 100.0
    ).fillna(0.0)
    agg["on_time_pct"] = (agg["on_time_orders"] / n * 100.0).fillna(0.0)
    return agg.drop(columns=["on_time_orders"])


def _group_order_agg(df: pd.DataFrame, group_cols: List[str]) -> pd.DataFrame:
    return df.groupby(group_cols, as_index=False, observed=True).agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        discount=("discount", "sum"),
        refunded_gmv=("refund_amount", "sum"),
        gross_margin_goods=("gross_margin_goods", "sum"),
        delivery_fee=("delivery_fee", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost_per_order", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        on_time_orders=("is_on_time", "sum"),
    )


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
    hour_bands: Optional[List[str]] = None,
    experiment_groups: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Day vs Night complete P&L comparison using a single vectorized groupby."""
    df, grid = _filter_orders_and_grid(
        delivered,
        store_night_grid,
        since_launch_only,
        cities,
        weeks,
        experiment_groups=experiment_groups,
        hour_bands=hour_bands,
    )
    if hour_bands is not None or experiment_groups is not None:
        total_night_store_cost = float(df.loc[df["is_night"], "allocated_night_store_cost"].sum())
    else:
        total_night_store_cost = float(grid["night_store_cost"].sum())

    agg = _group_order_agg(df, ["period_type"])
    # Ensure both Day and Night rows exist even if one is empty
    for p in ("Day", "Night"):
        if p not in agg["period_type"].values:
            agg = pd.concat(
                [agg, pd.DataFrame([{"period_type": p, "orders": 0, "gmv": 0.0, "discount": 0.0,
                                     "refunded_gmv": 0.0, "gross_margin_goods": 0.0, "delivery_fee": 0.0,
                                     "net_revenue": 0.0, "rider_cost": 0.0, "packaging_cost": 0.0,
                                     "on_time_orders": 0}])],
                ignore_index=True,
            )

    # Append All Orders row
    all_row = {col: agg[col].sum() for col in agg.columns if col != "period_type"}
    all_row["period_type"] = "All Orders"
    agg = pd.concat([agg, pd.DataFrame([all_row])], ignore_index=True)

    agg["night_store_cost"] = np.where(
        agg["period_type"] == "Day", 0.0, total_night_store_cost
    )
    return _finalize_pnl_columns(agg)


def pnl_by_city(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    period_filter: str = "Night",
    since_launch_only: bool = True,
    weeks: Optional[List[int]] = None,
    hour_bands: Optional[List[str]] = None,
    experiment_groups: Optional[List[str]] = None,
) -> pd.DataFrame:
    """City-level profitability (single-pass vectorized groupby)."""
    df, grid = _filter_orders_and_grid(
        delivered,
        store_night_grid,
        since_launch_only,
        None,
        weeks,
        experiment_groups=experiment_groups,
        hour_bands=hour_bands,
    )
    if period_filter in ("Night", "Day"):
        df = df[df["period_type"] == period_filter]

    agg = _group_order_agg(df, ["city"])
    if period_filter == "Day":
        agg["night_store_cost"] = 0.0
        agg["store_nights"] = 0
        agg["zero_order_store_nights"] = 0
    else:
        g_city = grid.groupby("city", as_index=False, observed=True).agg(
            night_store_cost=("night_store_cost", "sum"),
            store_nights=("store_id", "count"),
            zero_order_store_nights=("is_zero_order_night", "sum"),
        )
        if hour_bands is not None or experiment_groups is not None:
            alloc_city = (
                df[df["is_night"]]
                .groupby("city", as_index=False, observed=True)["allocated_night_store_cost"]
                .sum()
                .rename(columns={"allocated_night_store_cost": "alloc_cost"})
            )
            g_city = g_city.merge(alloc_city, on="city", how="left")
            g_city["night_store_cost"] = g_city["alloc_cost"].fillna(0.0)
            g_city = g_city.drop(columns=["alloc_cost"])
        agg = agg.merge(g_city, on="city", how="left")
        agg["night_store_cost"] = agg["night_store_cost"].fillna(0.0)
        agg["store_nights"] = agg["store_nights"].fillna(0).astype(int)
        agg["zero_order_store_nights"] = agg["zero_order_store_nights"].fillna(0).astype(int)

    agg = _finalize_pnl_columns(agg)
    agg["orders_per_store_night"] = np.where(
        agg["store_nights"] > 0, agg["orders"] / agg["store_nights"], np.nan
    )
    return agg.sort_values("cm_per_order", ascending=True).reset_index(drop=True)


def pnl_by_hour_band(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    since_launch_only: bool = True,
    cities: Optional[List[str]] = None,
    weeks: Optional[List[int]] = None,
    night_allocation_mode: str = "equal_hour",
) -> pd.DataFrame:
    """Profitability by hour band using single-pass groupby."""
    df, grid = _filter_orders_and_grid(
        delivered, store_night_grid, since_launch_only, cities, weeks
    )
    total_night_store_cost = float(grid["night_store_cost"].sum())
    total_night_orders = int(df["is_night"].sum())

    agg = _group_order_agg(df, ["hour_band"])
    meta_rows = []
    for label, hours in HOUR_BANDS:
        is_night_band = all(h in NIGHT_HOURS_IST for h in hours)
        meta_rows.append(
            {
                "hour_band": label,
                "period_type": "Night" if is_night_band else "Day",
                "start_hour": min(hours),
                "n_hours": len(hours),
            }
        )
    meta_df = pd.DataFrame(meta_rows)
    res = meta_df.merge(agg, on="hour_band", how="left")
    num_cols = [
        "orders", "gmv", "discount", "refunded_gmv", "gross_margin_goods",
        "delivery_fee", "net_revenue", "rider_cost", "packaging_cost", "on_time_orders",
    ]
    for c in num_cols:
        res[c] = res[c].fillna(0.0)

    if night_allocation_mode == "equal_hour":
        res["night_store_cost"] = np.where(
            res["period_type"] == "Night",
            total_night_store_cost * (res["n_hours"] / len(NIGHT_HOURS_IST)),
            0.0,
        )
    else:
        res["night_store_cost"] = np.where(
            res["period_type"] == "Night",
            (total_night_store_cost * res["orders"] / total_night_orders)
            if total_night_orders
            else 0.0,
            0.0,
        )

    return _finalize_pnl_columns(res).drop(columns=["n_hours"])


def pnl_by_week(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    period_filter: str = "All",
    since_launch_only: bool = False,
    cities: Optional[List[str]] = None,
    weeks: Optional[List[int]] = None,
    hour_bands: Optional[List[str]] = None,
    experiment_groups: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Weekly profitability trend using single-pass groupby."""
    df, grid = _filter_orders_and_grid(
        delivered,
        store_night_grid,
        since_launch_only,
        cities,
        weeks,
        experiment_groups=experiment_groups,
        hour_bands=hour_bands,
    )
    if period_filter in ("Night", "Day"):
        df = df[df["period_type"] == period_filter]

    agg = _group_order_agg(df, ["week_num"])
    wk_start = df.groupby("week_num", as_index=False)["order_date"].min().rename(
        columns={"order_date": "week_start"}
    )
    agg = agg.merge(wk_start, on="week_num", how="left")

    if period_filter == "Day":
        agg["night_store_cost"] = 0.0
    elif hour_bands is not None or experiment_groups is not None:
        g_wk = (
            df[df["is_night"]]
            .groupby("week_num", as_index=False)["allocated_night_store_cost"]
            .sum()
            .rename(columns={"allocated_night_store_cost": "night_store_cost"})
        )
        agg = agg.merge(g_wk, on="week_num", how="left")
        agg["night_store_cost"] = agg["night_store_cost"].fillna(0.0)
    else:
        g_wk = grid.groupby("week_num", as_index=False)["night_store_cost"].sum()
        agg = agg.merge(g_wk, on="week_num", how="left")
        agg["night_store_cost"] = agg["night_store_cost"].fillna(0.0)

    agg["week_label"] = agg["week_num"].apply(lambda w: f"W{int(w):02d}")
    return _finalize_pnl_columns(agg).sort_values("week_num").reset_index(drop=True)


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

    g_store = grid.groupby(["city", "store_id"], as_index=False, observed=True).agg(
        night_store_cost=("night_store_cost", "sum"),
        store_nights=("order_date", "count"),
    )
    agg = _group_order_agg(df_night, ["store_id"])
    res = g_store.merge(agg, on="store_id", how="left")
    for c in [
        "orders", "gmv", "discount", "refunded_gmv", "gross_margin_goods",
        "delivery_fee", "net_revenue", "rider_cost", "packaging_cost", "on_time_orders",
    ]:
        res[c] = res[c].fillna(0.0)

    res = _finalize_pnl_columns(res)
    res["orders_per_store_night"] = np.where(
        res["store_nights"] > 0, res["orders"] / res["store_nights"], 0.0
    )
    return res.sort_values("cm_per_order", ascending=True).reset_index(drop=True)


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

    total_sn_cost = 0.0 if period_filter == "Day" else float(grid["night_store_cost"].sum())
    agg = _group_order_agg(df, ["experiment_group"])
    tot_ord = agg["orders"].sum()
    agg["night_store_cost"] = (
        total_sn_cost * (agg["orders"] / tot_ord) if tot_ord else 0.0
    )
    return _finalize_pnl_columns(agg).sort_values("experiment_group").reset_index(drop=True)
