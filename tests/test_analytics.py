"""Comprehensive automated verification & hackathon audit suite for QuettaBIT."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from src.ai_engine import (
    VerifiedAnalyticsToolbox,
    _build_gemini_tool_declarations,
    ask_ai_analyst,
)
from src.config import HOUR_BANDS, NIGHT_HOURS_IST
from src.customer_analysis import (
    analyze_night_to_day_behavior,
    build_customer_summary,
    compute_customer_kpis,
    compute_night_cohort_retention,
)
from src.data_cleaning import _assign_hour_band, run_cleaning_pipeline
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

    print("1b. Verifying exhaustive 00:00–23:59 Day/Night & 04:00–05:59 IST classification...")
    covered_hours = sorted(h for _, hrs in HOUR_BANDS for h in hrs)
    assert covered_hours == list(range(24)), f"HOUR_BANDS must cover 0..23 exactly once; got {covered_hours}"
    assert NIGHT_HOURS_IST == (0, 1, 2, 3)
    for h in range(24):
        band = _assign_hour_band(h)
        assert "(Other)" not in band, f"Hour {h} fell into fallback band {band}"
    assert _assign_hour_band(4) == "04:00–06:00 (Early Morning)"
    assert _assign_hour_band(5) == "04:00–06:00 (Early Morning)"

    delivered = bundle["orders_delivered"]
    grid = bundle["store_night_grid"]
    post = delivered[delivered["since_launch"]]
    assert ((~delivered["hour_ist"].isin([0, 1, 2, 3])) == (delivered["period_type"] == "Day")).all()
    print("   PASS: Exhaustive 24-hour partitioning verified (Night = 00:00–03:59, Day = 04:00–23:59).")

    print("2. Building DuckDB and verifying all 12 mandatory questions (SQL == Pandas)...")
    db = QuettaDB(bundle)
    qs = compute_all_business_questions(db, bundle)
    assert len(qs) == 12

    # Q1: Delivered orders (all 16 weeks)
    assert int(qs[0]["table"]["delivered_orders_16w"].iloc[0]) == len(delivered) == 316981

    # Q2: Net GMV by city since launch, ranked
    q2_sql = qs[1]["table"].set_index("city")["net_gmv_inr"]
    q2_pd = post.groupby("city", observed=True).apply(
        lambda d: (d["gmv"] - d["refund_amount"]).sum(), include_groups=False
    )
    assert list(q2_sql.index) == ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    for c in q2_sql.index:
        assert abs(q2_sql[c] - q2_pd[c]) < 0.05, f"Q2 mismatch for {c}"

    # Q3: Night order share since launch
    assert abs(float(qs[2]["table"]["night_order_share_pct"].iloc[0]) - 100.0 * post["is_night"].mean()) < 1e-3

    # Q4: Night & Day AOV
    q4_sql = qs[3]["table"].set_index("period_type")["avg_order_value_gmv_inr"]
    q4_pd = post.groupby("period_type", observed=True)["gmv"].mean()
    for p in ("Day", "Night"):
        assert abs(q4_sql[p] - q4_pd[p]) < 0.02

    # Q5: On-Time %
    q5_sql = qs[4]["table"].set_index("period_type")["on_time_pct"]
    q5_pd = post.groupby("period_type", observed=True)["is_on_time"].mean() * 100.0
    for p in ("Day", "Night"):
        assert abs(q5_sql[p] - q5_pd[p]) < 0.02

    # Q6: Contribution Margin per Order (SQL == unit_economics)
    q6_sql = qs[5]["table"].set_index("period_type")["cm_per_order_inr"]
    pnl_p = pnl_by_period(delivered, grid, since_launch_only=True).set_index("period_type")
    for p in ("Day", "Night"):
        assert abs(q6_sql[p] - pnl_p.loc[p, "cm_per_order"]) < 0.02

    # Q7: Most negative night city CM/order
    q7_sql = qs[6]["table"]
    pnl_c = pnl_by_city(delivered, grid, period_filter="Night")
    assert q7_sql.iloc[0]["city"] == pnl_c.iloc[0]["city"] == "Hyderabad"
    assert abs(q7_sql.iloc[0]["cm_per_night_order_inr"] - pnl_c.iloc[0]["cm_per_order"]) < 0.02

    # Q8: Night repeat rate
    cust_df = build_customer_summary(delivered, bundle["customers"])
    cust_kpis = compute_customer_kpis(cust_df)
    assert abs(float(qs[7]["table"]["night_repeat_rate_pct"].iloc[0]) - cust_kpis["night_repeat_rate_pct"]) < 0.02

    # Q9: Refund rate
    q9_sql = qs[8]["table"].set_index("period_type")["refund_rate_gmv_pct"]
    for p in ("Day", "Night"):
        assert abs(q9_sql[p] - pnl_p.loc[p, "refund_rate_pct"]) < 0.02

    # Q10: Duplicates removed
    assert int(qs[9]["table"]["duplicate_rows_removed_total"].iloc[0]) == 3702
    assert int(qs[9]["table"]["duplicate_rows_removed_non_test"].iloc[0]) == 3685

    # Q11: UTC raw rows
    assert int(qs[10]["table"]["utc_raw_rows"].iloc[0]) == 102224

    # Q12: Experiment lift
    q12_sql = qs[11]["table"].set_index("experiment_group")
    u_exp = build_user_experiment_table(delivered, bundle["customers"], bundle["experiment_assignment"])
    readout = run_experiment_readout(u_exp).set_index("metric")
    assert abs(
        float(q12_sql.loc["free_delivery", "pct_lift_vs_control"])
        - float(readout.loc["Night Orders / Assigned User", "rel_lift_pct"])
    ) < 0.05
    print("   PASS: All 12 mandatory business questions verified (SQL == Pandas).")

    print("3. Verifying Unit Economics slices, zero-order store-nights & filter combinations...")
    hb = pnl_by_hour_band(delivered, grid, night_allocation_mode="equal_hour")
    assert len(hb) == 10  # includes 04:00–06:00 (Early Morning) Day band
    assert abs(hb["night_store_cost"].sum() - 2060800.0) < 0.01
    wk = pnl_by_week(delivered, grid, period_filter="Night", since_launch_only=True)
    assert len(wk) == 8 and abs(wk["night_store_cost"].sum() - 2060800.0) < 0.01
    st = pnl_by_store(delivered, grid)
    assert len(st) == 16 and abs(st["night_store_cost"].sum() - 2060800.0) < 0.01
    eg = pnl_by_experiment_group(delivered, grid, period_filter="Night")
    assert len(eg) == 2 and abs(eg["night_store_cost"].sum() - 2060800.0) < 0.01

    # Synthetic zero-order store-night test: add 2 synthetic zero-order store-nights (+₹4,600)
    extra_zero_grid = pd.concat(
        [
            grid,
            pd.DataFrame(
                [
                    {
                        "store_id": "S_ZERO_1", "city": "Hyderabad",
                        "order_date": pd.Timestamp("2026-11-22"), "week_num": 16,
                        "order_date_str": "2026-11-22", "night_orders": 0,
                        "night_store_cost": 2300.0, "is_zero_order_night": True,
                        "allocated_cost_per_order": np.nan,
                    },
                    {
                        "store_id": "S_ZERO_2", "city": "Gurugram",
                        "order_date": pd.Timestamp("2026-11-22"), "week_num": 16,
                        "order_date_str": "2026-11-22", "night_orders": 0,
                        "night_store_cost": 2300.0, "is_zero_order_night": True,
                        "allocated_cost_per_order": np.nan,
                    },
                ]
            ),
        ],
        ignore_index=True,
    )
    pnl_z = pnl_by_period(delivered, extra_zero_grid, since_launch_only=True).set_index("period_type")
    assert abs(pnl_z.loc["Night", "night_store_cost"] - (2060800.0 + 4600.0)) < 0.01, "Zero-order store-nights dropped!"

    # Dashboard filter combination checks (City + Week + Hour Band + Experiment Group + Empty Slice)
    f_period = pnl_by_period(
        delivered, grid, since_launch_only=True,
        cities=["Bengaluru", "Mumbai"], weeks=[12, 13, 14],
        hour_bands=["00:00–01:00 (Night)", "18:00–22:00 (Evening Peak)"],
        experiment_groups=["control"],
    )
    assert int(f_period.set_index("period_type").loc["All Orders", "orders"]) > 0
    f_empty = pnl_by_period(
        delivered, grid, since_launch_only=True,
        cities=["Bengaluru"], hour_bands=["04:00–06:00 (Early Morning)"],
    )
    assert int(f_empty.set_index("period_type").loc["All Orders", "orders"]) == 0
    print("   PASS: Unit economics, zero-order store-nights, and dashboard filter slices verified.")

    print("4. Verifying Experiment Lab, Customer Intelligence, Forecasting & Scenario Engine...")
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
    assert fc["total_4w_forecast"] > 10000 and fc["total_4w_ci95_low"] < fc["total_4w_forecast"] < fc["total_4w_ci95_high"]

    scen_cfo = run_night_scenario(
        delivered, grid, bundle["cost_sheet"],
        night_delivery_fee_inr=25.0, demand_multiplier=0.93,
        night_stores_per_city={"Bengaluru": 4, "Mumbai": 4, "Gurugram": 2, "Hyderabad": 2},
        consolidation_demand_retention=0.80,
    )
    assert abs(scen_cfo["simulated"]["contribution_margin"] - 90504.07) < 5.0

    scen_store = run_night_scenario(delivered, grid, bundle["cost_sheet"], store_cost_multiplier=0.75)
    assert abs(scen_store["delta"]["contribution_margin"] - (2060800.0 * 0.25)) < 1.0
    print("   PASS: Experiment, Customer, Forecast & Scenario engines verified.")

    print("5. Verifying AI Analyst Tool-Calling Schemas, Validation Guards & Section 13 Edge Cases...")
    tool_spec = _build_gemini_tool_declarations()
    assert len(tool_spec.function_declarations) == 11

    tb = VerifiedAnalyticsToolbox(db, bundle)
    assert tb.execute_tool("drop_table_orders", {}) is None, "Unknown tool must be rejected!"
    assert tb.execute_tool("get_city_profitability", {"period": "INVALID"})["function"] == "get_city_profitability(period='Night')"

    # Test all 6 representative edge-case natural-language prompts + out-of-scope refusal
    ai_cases = [
        ("What happens if night orders decrease by 20%?", "run_scenario_analysis", "demand_multiplier=0.8"),
        ("Which city loses the most money at night?", "get_city_profitability", "Hyderabad"),
        ("Why is the night margin negative?", "get_period_comparison", "21.52"),
        ("How much loss would occur over one year?", "get_annualized_run_rate", "52"),
        ("Is free delivery actually profitable?", "get_experiment_results", "14.85"),
        ("What happens if store costs are reduced by 25%?", "run_scenario_analysis", "store_cost_multiplier=0.75"),
    ]
    for q_text, expected_fn, expected_token in ai_cases:
        res = ask_ai_analyst(q_text, db, bundle, api_key_override=None)
        assert res["can_answer"], f"Expected answerable for: {q_text}"
        assert res["finding"], f"Concise finding missing for: {q_text}"
        fns = [p["function"] for p in res["supporting_payloads"]]
        assert any(f.startswith(expected_fn) for f in fns), f"Expected {expected_fn} for '{q_text}', got {fns}"
        blob = " ".join([res["finding"], res["reason"], res["impact"], *res["verified_findings"], *res["statistical_findings"], *fns])
        assert expected_token in blob, f"Expected token '{expected_token}' in response for '{q_text}'"

    # Verify annualized projection discloses run-rate assumption
    ann_res = ask_ai_analyst("How much loss would occur over one year?", db, bundle, api_key_override=None)
    assert any("assumes" in lim.lower() or "run-rate" in lim.lower() for lim in ann_res["assumptions_and_limitations"])

    # Out-of-scope honesty check
    ai_oos = ask_ai_analyst("What was our competitor Blinkit's warehouse rent?", db, bundle, api_key_override=None)
    assert not ai_oos["can_answer"]
    print("   PASS: AI Analyst tool declarations, guards, 6 edge cases & out-of-scope refusal verified!")

    print("\nALL AUDIT & REGRESSION TESTS PASSED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
