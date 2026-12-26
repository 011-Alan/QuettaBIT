"""Comprehensive automated verification suite for QuettaBIT analytical modules."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from src.ai_engine import ask_ai_analyst
from src.customer_analysis import (
    analyze_night_to_day_behavior,
    build_customer_summary,
    compute_customer_kpis,
    compute_night_cohort_retention,
)
from src.data_cleaning import run_cleaning_pipeline
from src.data_loader import load_raw_dataset
from src.database import QuettaDB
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
from src.unit_economics import (
    pnl_by_city,
    pnl_by_experiment_group,
    pnl_by_hour_band,
    pnl_by_period,
    pnl_by_store,
    pnl_by_week,
)
from src.validation import validate_cleaned_dataset


def main() -> None:
    print("1. Loading raw dataset & running cleaning pipeline...")
    raw = load_raw_dataset()
    bundle = run_cleaning_pipeline(raw)
    checks = validate_cleaned_dataset(bundle)
    failed = [c for c in checks if not c["passed"]]
    assert not failed, f"Validation failures: {failed}"
    print(f"   PASS: All {len(checks)} data validation assertions passed.")

    print("2. Building DuckDB and verifying all 12 mandatory questions (SQL == Pandas)...")
    db = QuettaDB(bundle)
    qs = compute_all_business_questions(db, bundle)
    assert len(qs) == 12

    delivered = bundle["orders_delivered"]
    grid = bundle["store_night_grid"]
    post = delivered[delivered["since_launch"]]

    # Cross-verify Q1
    assert int(qs[0]["table"]["delivered_orders_16w"].iloc[0]) == len(delivered) == 316981

    # Cross-verify Q2 Net GMV by city
    q2_sql = qs[1]["table"].set_index("city")["net_gmv_inr"]
    q2_pd = post.groupby("city").apply(lambda d: (d["gmv"] - d["refund_amount"]).sum(), include_groups=False)
    for c in q2_sql.index:
        assert abs(q2_sql[c] - q2_pd[c]) < 0.05, f"Q2 mismatch for {c}"

    # Cross-verify Q3 Night share
    assert abs(float(qs[2]["table"]["night_order_share_pct"].iloc[0]) - 100.0 * post["is_night"].mean()) < 1e-3

    # Cross-verify Q4 AOV
    q4_sql = qs[3]["table"].set_index("period_type")["avg_order_value_gmv_inr"]
    q4_pd = post.groupby("period_type")["gmv"].mean()
    for p in ("Day", "Night"):
        assert abs(q4_sql[p] - q4_pd[p]) < 0.02

    # Cross-verify Q5 On-Time %
    q5_sql = qs[4]["table"].set_index("period_type")["on_time_pct"]
    q5_pd = post.groupby("period_type")["is_on_time"].mean() * 100.0
    for p in ("Day", "Night"):
        assert abs(q5_sql[p] - q5_pd[p]) < 0.02

    # Cross-verify Q6 Contribution Margin per Order (SQL vs unit_economics module)
    q6_sql = qs[5]["table"].set_index("period_type")["cm_per_order_inr"]
    pnl_p = pnl_by_period(delivered, grid, since_launch_only=True).set_index("period_type")
    for p in ("Day", "Night"):
        assert abs(q6_sql[p] - pnl_p.loc[p, "cm_per_order"]) < 0.02

    # Cross-verify Q7 Worst city night CM/order
    q7_sql = qs[6]["table"]
    pnl_c = pnl_by_city(delivered, grid, period_filter="Night")
    assert q7_sql.iloc[0]["city"] == pnl_c.iloc[0]["city"] == "Hyderabad"
    assert abs(q7_sql.iloc[0]["cm_per_night_order_inr"] - pnl_c.iloc[0]["cm_per_order"]) < 0.02

    # Cross-verify Q8 Night repeat rate
    cust_df = build_customer_summary(delivered, bundle["customers"])
    cust_kpis = compute_customer_kpis(cust_df)
    assert abs(float(qs[7]["table"]["night_repeat_rate_pct"].iloc[0]) - cust_kpis["night_repeat_rate_pct"]) < 0.02

    # Cross-verify Q9 Refund rate
    q9_sql = qs[8]["table"].set_index("period_type")["refund_rate_gmv_pct"]
    for p in ("Day", "Night"):
        assert abs(q9_sql[p] - pnl_p.loc[p, "refund_rate_pct"]) < 0.02

    # Cross-verify Q10 Duplicates
    assert int(qs[9]["table"]["duplicate_rows_removed_total"].iloc[0]) == 3702
    assert int(qs[9]["table"]["duplicate_rows_removed_non_test"].iloc[0]) == 3685

    # Cross-verify Q11 UTC rows
    assert int(qs[10]["table"]["utc_raw_rows"].iloc[0]) == 102224

    # Cross-verify Q12 Experiment lift
    q12_sql = qs[11]["table"].set_index("experiment_group")
    u_exp = build_user_experiment_table(delivered, bundle["customers"], bundle["experiment_assignment"])
    readout = run_experiment_readout(u_exp).set_index("metric")
    assert abs(
        float(q12_sql.loc["free_delivery", "pct_lift_vs_control"])
        - float(readout.loc["Night Orders / Assigned User", "rel_lift_pct"])
    ) < 0.05
    print("   PASS: All 12 mandatory business questions verified (SQL == Pandas).")

    print("3. Verifying Unit Economics slices (hour band, weekly, store, experiment group)...")
    hb = pnl_by_hour_band(delivered, grid, night_allocation_mode="equal_hour")
    assert abs(hb["night_store_cost"].sum() - 2060800.0) < 0.01
    wk = pnl_by_week(delivered, grid, period_filter="Night", since_launch_only=True)
    assert len(wk) == 8 and abs(wk["night_store_cost"].sum() - 2060800.0) < 0.01
    st = pnl_by_store(delivered, grid)
    assert len(st) == 16 and abs(st["night_store_cost"].sum() - 2060800.0) < 0.01
    eg = pnl_by_experiment_group(delivered, grid, period_filter="Night")
    assert len(eg) == 2 and abs(eg["night_store_cost"].sum() - 2060800.0) < 0.01
    print("   PASS: All unit economics slices reconcile to ₹2,060,800.00 night store cost.")

    print("4. Verifying Experiment Lab, Customer Intelligence, Forecasting, Scenario & AI Engine...")
    rand = run_randomization_checks(u_exp)
    assert rand["n_free_delivery"] == 21098 and rand["n_control"] == 20902
    nov = compute_weekly_novelty_effect(delivered, bundle["experiment_assignment"], bundle["customers"])
    assert len(nov["weekly_table"]) == 8 and nov["decay_slope_pp_per_week"] < -3.0
    het = compute_city_experiment_heterogeneity(u_exp)
    assert len(het) == 4

    n2d = analyze_night_to_day_behavior(cust_df)
    assert len(n2d["comparison_table"]) == 5
    ret = compute_night_cohort_retention(delivered)
    assert ret.shape == (8, 8)

    fc = build_night_demand_forecast(delivered)
    print(f"   Forecast best model: {fc['best_model']} | 4-week total = {fc['total_4w_forecast']:,.1f}")
    print(fc["evaluation_table"].to_string(index=False))
    assert fc["total_4w_forecast"] > 10000

    scen = run_night_scenario(
        delivered,
        grid,
        bundle["cost_sheet"],
        night_delivery_fee_inr=25.0,
        night_stores_per_city={"Bengaluru": 4, "Mumbai": 4, "Gurugram": 2, "Hyderabad": 2},
    )
    print(f"   Scenario (₹25 fee + 4/4/2/2 stores): CM shifts from ₹{scen['baseline']['contribution_margin']:,.0f} -> ₹{scen['simulated']['contribution_margin']:,.0f} (₹{scen['simulated']['cm_per_order']:,.2f}/order)")
    assert scen["simulated"]["contribution_margin"] > 0

    ai_res = ask_ai_analyst("Why are night operations losing money?", db, bundle)
    assert ai_res["can_answer"] and len(ai_res["verified_findings"]) >= 2
    ai_oos = ask_ai_analyst("What was our competitor Blinkit's warehouse rent?", db, bundle)
    assert not ai_oos["can_answer"]
    print("   PASS: Experiment, Customer, Forecast, Scenario, and AI Engine all verified!")
    print("\nALL TESTS PASSED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
