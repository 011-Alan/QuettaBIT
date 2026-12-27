"""Comprehensive automated test suite for QuettaBIT Mode A (Universal BI), Security & Performance."""

from __future__ import annotations

import io
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from src.universal.ai_assistant import ask_universal_ai
from src.universal.dashboard_gen import build_dynamic_dashboard
from src.universal.intelligence import (
    compare_business_decisions,
    generate_structured_insights,
    run_universal_forecast_and_anomalies,
    run_universal_scenario,
)
from src.universal.profiler import (
    apply_cleaning_recommendation,
    run_explainable_processing_journey,
)
from src.universal.relationships import discover_relationships, execute_validated_join
from src.universal.report_exporter import build_executive_markdown_report
from src.universal.studio import (
    apply_approved_proposal,
    evaluate_safe_column_formula,
    execute_ai_formula,
    propose_nl_transformation,
)
from src.universal.workspace import (
    UniversalWorkspace,
    ingest_bytes_into_workspace,
    load_sample_workspace,
)


def main() -> None:
    print("=== 1. MULTI-FORMAT INGESTION & SECURITY TESTS ===")
    ws = UniversalWorkspace()

    # CSV
    csv_bytes = b"id,city,revenue,cost\n1,Delhi,100,60\n2,Mumbai,250,120\n"
    r_csv = ingest_bytes_into_workspace(ws, csv_bytes, "test_sales.csv")
    assert len(r_csv) == 1 and r_csv[0].n_rows == 2

    # Multi-sheet XLSX
    xl_buf = io.BytesIO()
    with pd.ExcelWriter(xl_buf, engine="openpyxl") as writer:
        pd.DataFrame({"k": [1, 2], "val": [10.0, 20.0]}).to_excel(writer, sheet_name="SheetA", index=False)
        pd.DataFrame({"k": [1, 2], "cat": ["X", "Y"]}).to_excel(writer, sheet_name="SheetB", index=False)
    r_xl = ingest_bytes_into_workspace(ws, xl_buf.getvalue(), "workbook.xlsx")
    assert len(r_xl) == 2

    # JSON
    json_bytes = b'[{"a": 1, "b": "hello"}, {"a": 2, "b": "world"}]'
    r_json = ingest_bytes_into_workspace(ws, json_bytes, "records.json")
    assert r_json[0].n_rows == 2

    # Parquet
    pq_buf = io.BytesIO()
    pd.DataFrame({"p": [1, 2, 3], "v": [10.5, 20.5, 30.5]}).to_parquet(pq_buf, index=False)
    r_pq = ingest_bytes_into_workspace(ws, pq_buf.getvalue(), "metrics.parquet")
    assert r_pq[0].n_rows == 3

    # ZIP with valid CSV + malicious path-traversal entry (must safely ignore traversal!)
    z_buf = io.BytesIO()
    with zipfile.ZipFile(z_buf, "w") as zf:
        zf.writestr("../../evil.csv", "a,b\n1,2\n")
        zf.writestr("clean_data.csv", "order_id,amount\nO1,99.5\nO2,149.0\n")
    r_zip = ingest_bytes_into_workspace(ws, z_buf.getvalue(), "bundle.zip")
    assert len(r_zip) == 1 and r_zip[0].name == "clean_data"
    print("   PASS: CSV, multi-sheet XLSX, JSON, Parquet, ZIP, & path-traversal guard verified.")

    print("=== 2. EXPLAINABLE PROCESSING, CLEANING, UNDO & RELATIONSHIPS ===")
    ws2 = UniversalWorkspace()
    recs = load_sample_workspace(ws2, "retail_ecommerce")
    assert len(recs) == 2
    orders_rec = ws2.datasets["retail_orders"]
    orig_rows = orders_rec.n_rows

    prof = run_explainable_processing_journey(ws2, orders_rec, auto_apply_safe=False)
    assert len(orders_rec.processing_stages) == 13
    assert prof["domain_info"]["domain"] == "E-Commerce & Retail"
    # Verify skewed revenue gets median recommendation while symmetric rating gets mean!
    rec_pairs = {(item["column"], item["action_type"]) for item in orders_rec.cleaning_recommendations}
    assert ("revenue", "impute_median") in rec_pairs, f"Expected median for skewed revenue, got {rec_pairs}"
    assert ("revenue", "winsorize") in rec_pairs, f"Expected extreme outlier flag for revenue, got {rec_pairs}"
    assert ("customer_rating", "impute_mean") in rec_pairs, f"Expected mean for symmetric rating, got {rec_pairs}"
    assert ("channel", "impute_mode") in rec_pairs, f"Expected mode for categorical channel, got {rec_pairs}"

    # Apply exact dedup & verify undo restores exact row count
    dedup_item = next(i for i in orders_rec.cleaning_recommendations if i["action_type"] == "drop_duplicates")
    apply_cleaning_recommendation(orders_rec, dedup_item)
    assert orders_rec.n_rows == orig_rows - 24
    assert orders_rec.undo() is True
    assert orders_rec.n_rows == orig_rows

    # Multi-dataset Relationship Discovery & Validated Join
    rels = discover_relationships(ws2)
    assert any(r["left_column"] == "customer_id" and r["right_column"] == "customer_id" for r in rels)
    cust_rel = next(r for r in rels if r["left_column"] == "customer_id")
    assert "Safe" in cust_rel["risk"]
    joined = execute_validated_join(ws2, cust_rel, how="left")
    assert joined.n_rows == orders_rec.n_rows and "region" in joined.active_df.columns
    print("   PASS: 13-stage journey, Median/Mean/Mode explainable imputation, Undo, & PK/FK join verified.")

    print("=== 3. DATA STUDIO, SAFE FORMULAS, NL EDITING & =AI() BATCH ENGINE ===")
    # AST formula works & rejects arbitrary code injection
    calc_s = evaluate_safe_column_formula(orders_rec.active_df, "revenue - discount - cost")
    assert len(calc_s) == orders_rec.n_rows
    blocked = False
    try:
        evaluate_safe_column_formula(orders_rec.active_df, "__import__('os').system('echo pwned')")
    except ValueError:
        blocked = True
    assert blocked, "Arbitrary code execution in formula evaluator was NOT blocked!"

    # NL proposal -> approval -> cache key version bump
    v_before = orders_rec.version
    prop = propose_nl_transformation(orders_rec, "Replace missing values in revenue using the median")
    assert prop["status"] == "proposal" and prop["op_type"] == "fill_missing"
    apply_approved_proposal(orders_rec, prop)
    assert orders_rec.version == v_before + 1 and int(orders_rec.active_df["revenue"].isna().sum()) == 0

    # Batched =AI() spreadsheet formula (must create [AI]-labeled column, never overwrite original)
    ai_out = execute_ai_formula(
        ws2, orders_rec, '=AI("Classify as High, Medium, or Low value", A2:G2)', "value_band", apply_row_count=15
    )
    assert ai_out["column_created"].startswith("[AI] ")
    assert ai_out["rows_processed"] == 15
    assert ai_out["column_created"] in orders_rec.active_df.columns
    assert ai_out["column_created"] not in orders_rec.original_df.columns
    print("   PASS: AST-safe formulas, injection block, NL proposal/approval, & batched =AI() verified.")

    print("=== 4. DYNAMIC DASHBOARD, DECISION INTELLIGENCE, FORECASTING & AI HONESTY ===")
    dash = build_dynamic_dashboard(ws2, orders_rec, orders_rec.active_df)
    assert 4 <= len(dash["kpis"]) <= 7 and len(dash["charts"]) >= 4

    insights = generate_structured_insights(ws2, orders_rec)
    assert len(insights) >= 3
    dec_df = compare_business_decisions(orders_rec, ["Profitability", "Retention"])
    assert len(dec_df) >= 4
    scen = run_universal_scenario(orders_rec, value_col="revenue", cost_col="cost", price_change_pct=5.0, cost_change_pct=-10.0)
    assert scen["delta"]["net_margin"] > 0

    fc = run_universal_forecast_and_anomalies(ws2, orders_rec, "order_date", "revenue", horizon_periods=4)
    assert fc["suitable"] and len(fc["forecast"]) == 4

    # Verify forecast refuses tiny insufficient datasets (<12 rows)
    tiny_rec = ws2.add_dataset("tiny", pd.DataFrame({"dt": ["2026-01-01", "2026-01-02"], "v": [1, 2]}), "tiny.csv", "CSV")
    fc_tiny = run_universal_forecast_and_anomalies(ws2, tiny_rec, "dt", "v")
    assert not fc_tiny["suitable"]

    # AI honesty & DuckDB read-only guard
    ai_ans = ask_universal_ai(ws2, orders_rec, "Which product_category drives the most revenue?")
    assert len(ai_ans["calculated_facts"]) >= 2
    ai_oos = ask_universal_ai(ws2, orders_rec, "How did local weather and GDP inflation affect us?")
    assert "does not contain" in ai_oos["calculated_facts"][0].lower()

    sql_blocked = False
    try:
        ws2.run_duckdb_query("DROP TABLE retail_orders;")
    except ValueError:
        sql_blocked = True
    assert sql_blocked, "Destructive SQL was NOT blocked!"

    md = build_executive_markdown_report(ws2, orders_rec)
    assert "# QuettaBIT Executive Intelligence Report" in md
    print("   PASS: Dynamic dashboard, insights, decisions, scenarios, forecast guard, AI honesty & SQL guard verified.")

    print("=== 5. PERFORMANCE SCALING BENCHMARK (SMALL / MEDIUM / LARGE) ===")
    rng = np.random.default_rng(7)
    for label, n_rows in [("Small (200 rows)", 200), ("Medium (5,000 rows)", 5000), ("Large (50,000 rows)", 50000)]:
        big_df = pd.DataFrame(
            {
                "id": np.arange(n_rows),
                "date": pd.date_range("2025-01-01", periods=n_rows, freq="h"),
                "category": rng.choice(["A", "B", "C", "D"], size=n_rows),
                "revenue": rng.lognormal(5.0, 0.5, size=n_rows).round(2),
                "cost": rng.lognormal(4.5, 0.4, size=n_rows).round(2),
            }
        )
        t0 = time.perf_counter()
        ws_p = UniversalWorkspace()
        r_p = ws_p.add_dataset("perf_ds", big_df, "perf.csv", "CSV")
        run_explainable_processing_journey(ws_p, r_p, auto_apply_safe=False)
        build_dynamic_dashboard(ws_p, r_p, r_p.active_df)
        ms = (time.perf_counter() - t0) * 1000.0
        print(f"   {label:24s}: 13-stage journey + dynamic dashboard = {ms:7.1f} ms")

    print("\nALL UNIVERSAL BI TESTS PASSED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
