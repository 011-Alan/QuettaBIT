"""Streamlit-cached (@st.cache_data) analytical query layer for instant filter & page response.

Every function accepts immutable hashable filter keys (tuples, bools, strings, ints)
and reuses the shared @st.cache_resource cleaned state so 317k+ rows are never recomputed
redundantly on reruns or page switches.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from src.customer_analysis import (
    analyze_night_to_day_behavior,
    build_customer_summary,
    compute_customer_kpis,
    compute_night_cohort_retention,
)
from src.experiment_analysis import (
    build_user_experiment_table,
    compute_city_experiment_heterogeneity,
    compute_weekly_novelty_effect,
    run_experiment_readout,
    run_randomization_checks,
)
from src.forecasting import build_night_demand_forecast
from src.metrics import compute_all_business_questions
from src.scenario_analysis import run_night_scenario
from src.ui_components import get_app_state, get_db_connection
from src.unit_economics import (
    compute_pnl_summary,
    pnl_by_city,
    pnl_by_experiment_group,
    pnl_by_hour_band,
    pnl_by_period,
    pnl_by_store,
    pnl_by_week,
)


def _norm_cities(cities: List[str]) -> Tuple[str, ...]:
    return tuple(sorted(cities))


def _norm_weeks(weeks: Optional[List[int]]) -> Optional[Tuple[int, ...]]:
    return tuple(sorted(weeks)) if weeks is not None else None


@st.cache_data(show_spinner=False)
def cached_exec_kpis(
    cities: Tuple[str, ...],
    since_launch_only: bool,
    period_scope: str,
) -> Dict[str, Any]:
    state = get_app_state()
    delivered = state["bundle"]["orders_delivered"]
    grid = state["bundle"]["store_night_grid"]

    df_f = delivered[delivered["city"].isin(cities)]
    grid_f = grid[grid["city"].isin(cities)]
    if since_launch_only:
        df_f = df_f[df_f["since_launch"]]

    if period_scope.startswith("Night"):
        df_view = df_f[df_f["is_night"]]
        store_cost_view = float(grid_f["night_store_cost"].sum())
    elif period_scope.startswith("Day"):
        df_view = df_f[~df_f["is_night"]]
        store_cost_view = 0.0
    else:
        df_view = df_f
        store_cost_view = float(grid_f["night_store_cost"].sum())

    return compute_pnl_summary(df_view, store_cost_view)


@st.cache_data(show_spinner=False)
def cached_pnl_by_period(
    cities: Tuple[str, ...],
    since_launch_only: bool = True,
    weeks: Optional[Tuple[int, ...]] = None,
) -> pd.DataFrame:
    state = get_app_state()
    return pnl_by_period(
        state["bundle"]["orders_delivered"],
        state["bundle"]["store_night_grid"],
        since_launch_only=since_launch_only,
        cities=list(cities),
        weeks=list(weeks) if weeks is not None else None,
    )


@st.cache_data(show_spinner=False)
def cached_pnl_by_city(
    period_filter: str = "Night",
    since_launch_only: bool = True,
    weeks: Optional[Tuple[int, ...]] = None,
) -> pd.DataFrame:
    state = get_app_state()
    return pnl_by_city(
        state["bundle"]["orders_delivered"],
        state["bundle"]["store_night_grid"],
        period_filter=period_filter,
        since_launch_only=since_launch_only,
        weeks=list(weeks) if weeks is not None else None,
    )


@st.cache_data(show_spinner=False)
def cached_pnl_by_hour_band(
    cities: Tuple[str, ...],
    since_launch_only: bool = True,
    weeks: Optional[Tuple[int, ...]] = None,
    alloc_mode: str = "equal_hour",
) -> pd.DataFrame:
    state = get_app_state()
    return pnl_by_hour_band(
        state["bundle"]["orders_delivered"],
        state["bundle"]["store_night_grid"],
        since_launch_only=since_launch_only,
        cities=list(cities),
        weeks=list(weeks) if weeks is not None else None,
        night_allocation_mode=alloc_mode,
    )


@st.cache_data(show_spinner=False)
def cached_pnl_by_week(
    cities: Tuple[str, ...],
    period_filter: str = "All",
    since_launch_only: bool = False,
) -> pd.DataFrame:
    state = get_app_state()
    return pnl_by_week(
        state["bundle"]["orders_delivered"],
        state["bundle"]["store_night_grid"],
        period_filter=period_filter,
        since_launch_only=since_launch_only,
        cities=list(cities),
    )


@st.cache_data(show_spinner=False)
def cached_pnl_by_store(
    cities: Tuple[str, ...],
    weeks: Optional[Tuple[int, ...]] = None,
) -> pd.DataFrame:
    state = get_app_state()
    return pnl_by_store(
        state["bundle"]["orders_delivered"],
        state["bundle"]["store_night_grid"],
        cities=list(cities),
        weeks=list(weeks) if weeks is not None else None,
    )


@st.cache_data(show_spinner=False)
def cached_pnl_by_experiment_group(
    cities: Tuple[str, ...],
    period_filter: str = "Night",
) -> pd.DataFrame:
    state = get_app_state()
    return pnl_by_experiment_group(
        state["bundle"]["orders_delivered"],
        state["bundle"]["store_night_grid"],
        period_filter=period_filter,
        cities=list(cities),
    )


@st.cache_data(show_spinner=False)
def cached_hourly_demand(cities: Tuple[str, ...]) -> pd.DataFrame:
    state = get_app_state()
    delivered = state["bundle"]["orders_delivered"]
    post_f = delivered[delivered["since_launch"] & delivered["city"].isin(cities)]
    return (
        post_f.groupby("hour_ist", as_index=False)
        .agg(orders=("order_id", "count"))
        .set_index("hour_ist")
        .reindex(range(24), fill_value=0)
        .reset_index()
    )


@st.cache_data(show_spinner=False)
def cached_customer_summary(cities: Tuple[str, ...]) -> pd.DataFrame:
    state = get_app_state()
    return build_customer_summary(
        state["bundle"]["orders_delivered"],
        state["bundle"]["customers"],
        cities=list(cities),
    )


@st.cache_data(show_spinner=False)
def cached_customer_kpis(cities: Tuple[str, ...]) -> Dict[str, Any]:
    return compute_customer_kpis(cached_customer_summary(cities))


@st.cache_data(show_spinner=False)
def cached_night_to_day(cities: Tuple[str, ...]) -> Dict[str, Any]:
    return analyze_night_to_day_behavior(cached_customer_summary(cities))


@st.cache_data(show_spinner=False)
def cached_cohort_retention(cities: Tuple[str, ...]) -> pd.DataFrame:
    state = get_app_state()
    return compute_night_cohort_retention(
        state["bundle"]["orders_delivered"], cities=list(cities)
    )


@st.cache_data(show_spinner=False)
def cached_weekly_novelty(cities: Tuple[str, ...]) -> Dict[str, Any]:
    state = get_app_state()
    return compute_weekly_novelty_effect(
        state["bundle"]["orders_delivered"],
        state["bundle"]["experiment_assignment"],
        state["bundle"]["customers"],
        cities=list(cities),
    )


@st.cache_data(show_spinner=False)
def cached_experiment_user_table(cities: Tuple[str, ...]) -> pd.DataFrame:
    state = get_app_state()
    return build_user_experiment_table(
        state["bundle"]["orders_delivered"],
        state["bundle"]["customers"],
        state["bundle"]["experiment_assignment"],
        cities=list(cities),
    )


@st.cache_data(show_spinner=False)
def cached_experiment_readout(cities: Tuple[str, ...]) -> pd.DataFrame:
    return run_experiment_readout(cached_experiment_user_table(cities))


@st.cache_data(show_spinner=False)
def cached_randomization_checks(cities: Tuple[str, ...]) -> Dict[str, Any]:
    return run_randomization_checks(cached_experiment_user_table(cities))


@st.cache_data(show_spinner=False)
def cached_city_heterogeneity(cities: Tuple[str, ...]) -> pd.DataFrame:
    return compute_city_experiment_heterogeneity(cached_experiment_user_table(cities))


@st.cache_data(show_spinner=False)
def cached_utc_hour_comparison() -> pd.DataFrame:
    state = get_app_state()
    delivered = state["bundle"]["orders_delivered"]
    post_d = delivered[delivered["since_launch"]]
    raw_hr = post_d["created_at"].astype(str).str.slice(11, 13).astype(int)
    before_counts = raw_hr.value_counts().reindex(range(24), fill_value=0)
    after_counts = post_d["hour_ist"].value_counts().reindex(range(24), fill_value=0)
    return pd.DataFrame(
        {
            "hour": [f"{h:02d}:00" for h in range(24)],
            "before_utc_fix": before_counts.values,
            "after_ist_fix": after_counts.values,
        }
    )


@st.cache_data(show_spinner=False)
def cached_business_questions() -> List[Dict[str, Any]]:
    state = get_app_state()
    db = get_db_connection()
    return compute_all_business_questions(db, state["bundle"])


@st.cache_data(show_spinner=False)
def cached_night_forecast(cities: Tuple[str, ...], horizon_weeks: int = 4) -> Dict[str, Any]:
    state = get_app_state()
    return build_night_demand_forecast(
        state["bundle"]["orders_delivered"],
        cities=list(cities),
        horizon_weeks=horizon_weeks,
    )


@st.cache_data(show_spinner=False)
def cached_night_scenario(
    rider_cost_multiplier: float,
    night_delivery_fee_inr: Optional[float],
    discount_multiplier: float,
    demand_multiplier: float,
    refund_rate_multiplier: float,
    operating_hours: Tuple[int, ...],
    store_cost_scales_with_hours: bool,
    stores_items: Tuple[Tuple[str, int], ...],
    consolidation_demand_retention: float,
) -> Dict[str, Any]:
    state = get_app_state()
    return run_night_scenario(
        state["bundle"]["orders_delivered"],
        state["bundle"]["store_night_grid"],
        state["bundle"]["cost_sheet"],
        rider_cost_multiplier=rider_cost_multiplier,
        night_delivery_fee_inr=night_delivery_fee_inr,
        discount_multiplier=discount_multiplier,
        demand_multiplier=demand_multiplier,
        refund_rate_multiplier=refund_rate_multiplier,
        operating_hours=list(operating_hours),
        store_cost_scales_with_hours=store_cost_scales_with_hours,
        night_stores_per_city=dict(stores_items),
        consolidation_demand_retention=consolidation_demand_retention,
    )
