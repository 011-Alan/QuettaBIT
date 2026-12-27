"""Bonus C: Business Scenario Simulator (What-If Engine) for Zippto Night Owl."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd


def run_night_scenario(
    delivered: pd.DataFrame,
    store_night_grid: pd.DataFrame,
    cost_sheet: Dict[str, Any],
    *,
    rider_cost_multiplier: float = 1.0,
    night_delivery_fee_inr: float | None = None,
    discount_multiplier: float = 1.0,
    demand_multiplier: float = 1.0,
    refund_rate_multiplier: float = 1.0,
    operating_hours: List[int] = [0, 1, 2, 3],
    store_cost_scales_with_hours: bool = True,
    store_cost_multiplier: float = 1.0,
    night_stores_per_city: Dict[str, int] | None = None,
    consolidation_demand_retention: float = 0.85,
) -> Dict[str, Any]:
    """Simulate financial & operational impact of policy levers on 8-week post-launch Night Owl.

    All outputs are explicitly hypothetical scenario projections layered on top of the
    verified 8-week (56-night) historical post-launch baseline.
    """
    gross_margin = float(cost_sheet["gross_margin_on_goods"])
    packaging_per_order = float(cost_sheet["packaging_cost_per_order"])
    base_store_cost_per_night = float(
        cost_sheet["night_store_cost_per_store_per_night_inr"]
    )
    n_nights = int(store_night_grid["order_date"].nunique())

    base_night = delivered[delivered["since_launch"] & delivered["is_night"]].copy()

    # Baseline actuals
    base_orders = int(len(base_night))
    base_gmv = float(base_night["gmv"].sum())
    base_refunds = float(base_night["refund_amount"].sum())
    base_net_rev = float(base_night["net_revenue"].sum())
    base_rider = float(base_night["rider_cost_per_order"].sum())
    base_pkg = float(base_night["packaging_cost"].sum())
    base_store = float(store_night_grid["night_store_cost"].sum())
    base_cm = base_net_rev - base_rider - base_pkg - base_store
    base_cm_per_order = base_cm / base_orders if base_orders else 0.0

    # Default stores per city = 4 each
    default_stores = (
        store_night_grid.groupby("city")["store_id"].nunique().to_dict()
    )
    active_stores = night_stores_per_city if night_stores_per_city is not None else default_stores

    # Filter operating hours
    valid_hours = [h for h in operating_hours if h in (0, 1, 2, 3)]
    hour_fraction = len(valid_hours) / 4.0 if valid_hours else 0.0
    store_hour_factor = hour_fraction if store_cost_scales_with_hours else (1.0 if valid_hours else 0.0)

    city_rows = []
    for city in sorted(default_stores.keys()):
        c_base = base_night[base_night["city"] == city]
        c_base_orders = int(len(c_base))
        c_base_store_cost = default_stores[city] * n_nights * base_store_cost_per_night
        c_base_cm = (
            float(c_base["net_revenue"].sum())
            - float(c_base["rider_cost_per_order"].sum())
            - float(c_base["packaging_cost"].sum())
            - c_base_store_cost
        )

        # Subset by operating hours
        c_hr = c_base[c_base["hour_ist"].isin(valid_hours)]
        n_target_stores = int(active_stores.get(city, default_stores[city]))
        n_orig_stores = int(default_stores[city])

        if n_target_stores <= 0 or len(c_hr) == 0:
            sim_orders = 0.0
            sim_gmv = 0.0
            sim_discount = 0.0
            sim_deliv_fee = 0.0
            sim_net_rev = 0.0
            sim_rider = 0.0
            sim_pkg = 0.0
            sim_store = 0.0
            sim_refunds = 0.0
        else:
            # If consolidating stores (e.g., 4 -> 2), retain a configurable fraction of reduced-store demand
            if n_target_stores < n_orig_stores:
                kept_share = n_target_stores / n_orig_stores
                lost_store_share = 1.0 - kept_share
                store_retention = kept_share + lost_store_share * consolidation_demand_retention
            else:
                store_retention = 1.0

            vol_factor = demand_multiplier * store_retention
            sim_orders = float(len(c_hr)) * vol_factor
            avg_gmv = float(c_hr["gmv"].mean())
            avg_disc = float(c_hr["discount"].mean()) * discount_multiplier
            avg_fee = (
                float(night_delivery_fee_inr)
                if night_delivery_fee_inr is not None
                else float(c_hr["delivery_fee"].mean())
            )
            avg_rider = float(c_hr["rider_cost_per_order"].mean()) * rider_cost_multiplier
            base_ref_rate = float(c_hr["refund_amount"].sum() / c_hr["gmv"].sum()) if c_hr["gmv"].sum() else 0.0

            sim_gmv = sim_orders * avg_gmv
            sim_discount = sim_orders * avg_disc
            sim_deliv_fee = sim_orders * avg_fee
            sim_net_rev = gross_margin * (sim_gmv - sim_discount) + sim_deliv_fee
            sim_rider = sim_orders * avg_rider
            sim_pkg = sim_orders * packaging_per_order
            sim_store = (
                n_target_stores
                * n_nights
                * base_store_cost_per_night
                * store_hour_factor
                * max(0.0, float(store_cost_multiplier))
            )
            sim_refunds = sim_gmv * min(base_ref_rate * refund_rate_multiplier, 1.0)

        sim_cm = sim_net_rev - sim_rider - sim_pkg - sim_store
        city_rows.append(
            {
                "city": city,
                "base_stores": n_orig_stores,
                "sim_stores": n_target_stores,
                "base_orders": c_base_orders,
                "sim_orders": round(sim_orders, 0),
                "base_cm": round(c_base_cm, 2),
                "sim_cm": round(sim_cm, 2),
                "cm_delta": round(sim_cm - c_base_cm, 2),
                "base_cm_per_order": round(c_base_cm / c_base_orders, 2) if c_base_orders else 0.0,
                "sim_cm_per_order": round(sim_cm / sim_orders, 2) if sim_orders > 0 else 0.0,
                "sim_net_rev": round(sim_net_rev, 2),
                "sim_store_cost": round(sim_store, 2),
                "sim_rider_cost": round(sim_rider, 2),
                "sim_pkg_cost": round(sim_pkg, 2),
                "sim_gmv": round(sim_gmv, 2),
                "sim_refunds": round(sim_refunds, 2),
            }
        )

    city_df = pd.DataFrame(city_rows)
    sim_orders_tot = float(city_df["sim_orders"].sum())
    sim_net_rev_tot = float(city_df["sim_net_rev"].sum())
    sim_cm_tot = float(city_df["sim_cm"].sum())
    sim_store_tot = float(city_df["sim_store_cost"].sum())
    sim_rider_tot = float(city_df["sim_rider_cost"].sum())
    sim_gmv_tot = float(city_df["sim_gmv"].sum())
    sim_refunds_tot = float(city_df["sim_refunds"].sum())

    return {
        "is_hypothetical": True,
        "baseline": {
            "orders": base_orders,
            "gmv": base_gmv,
            "net_revenue": base_net_rev,
            "rider_cost": base_rider,
            "packaging_cost": base_pkg,
            "night_store_cost": base_store,
            "contribution_margin": base_cm,
            "cm_per_order": base_cm_per_order,
            "refunded_gmv": base_refunds,
            "refund_rate_pct": (base_refunds / base_gmv * 100.0) if base_gmv else 0.0,
        },
        "simulated": {
            "orders": sim_orders_tot,
            "gmv": sim_gmv_tot,
            "net_revenue": sim_net_rev_tot,
            "rider_cost": sim_rider_tot,
            "packaging_cost": float(city_df["sim_pkg_cost"].sum()),
            "night_store_cost": sim_store_tot,
            "contribution_margin": sim_cm_tot,
            "cm_per_order": (sim_cm_tot / sim_orders_tot) if sim_orders_tot > 0 else 0.0,
            "refunded_gmv": sim_refunds_tot,
            "refund_rate_pct": (sim_refunds_tot / sim_gmv_tot * 100.0) if sim_gmv_tot else 0.0,
        },
        "delta": {
            "orders": sim_orders_tot - base_orders,
            "net_revenue": sim_net_rev_tot - base_net_rev,
            "contribution_margin": sim_cm_tot - base_cm,
            "cm_per_order": (
                (sim_cm_tot / sim_orders_tot) if sim_orders_tot > 0 else 0.0
            )
            - base_cm_per_order,
        },
        "city_breakdown": city_df,
    }
