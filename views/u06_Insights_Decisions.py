"""Universal BI — Automated Insights, Priority-Ranked Decision Comparison, What-If Simulator & Forecasting."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import PALETTE
from src.ui_components import (
    apply_plotly_theme,
    get_universal_workspace,
    render_ask_ai_popover,
    render_kpi_row,
    render_page_header,
)
from src.universal.intelligence import (
    compare_business_decisions,
    generate_structured_insights,
    run_universal_forecast_and_anomalies,
    run_universal_scenario,
)
from src.universal.profiler import classify_columns, infer_business_domain

ws = get_universal_workspace()

render_page_header(
    eyebrow="Universal BI · Decision Intelligence, Simulation & Forecasting",
    title="Insights, Strategic Decisions, What-If Lab & Forecasting",
    subtitle=(
        "Move from observation to evidence-backed action: inspect structured findings, rank strategic options "
        "by business priorities, simulate deterministic what-if levers, and run validated time-series forecasts."
    ),
)

rec = ws.get_active()
if rec is None:
    st.info("Import a dataset on **Home** first to unlock Decision Intelligence, Scenario Simulation, and Forecasting.")
    st.stop()

ds_names = list(ws.datasets.keys())
sel_ds = st.selectbox("Active Dataset", options=ds_names, index=ds_names.index(rec.name), key="intel_ds")
ws.active_dataset_name = sel_ds
rec = ws.datasets[sel_ds]

df = rec.active_df
roles = rec.profile["roles"] if (rec.profile and rec.profile.get("generated_at_version") == rec.version) else classify_columns(df)
dom = rec.profile["domain_info"] if (rec.profile and rec.profile.get("generated_at_version") == rec.version) else infer_business_domain(df, roles)

tab_ins, tab_dec, tab_sim, tab_fc = st.tabs(
    [
        "Automated Insights",
        "Decision Comparison & Priority Ranker",
        "What-If Scenario Simulator",
        "Forecasting & Anomaly Detection",
    ]
)

# ==========================================================================
# TAB 1: STRUCTURED INSIGHTS
# ==========================================================================
with tab_ins:
    with st.spinner("Mining verified insights..."):
        insights = generate_structured_insights(ws, rec)

    if not insights:
        st.info("No numeric measures or dimensions detected to mine automated insights.")
    else:
        for idx, ins in enumerate(insights):
            variant = ins.get("severity", "cyan")
            st.markdown(
                f"""
                <div class="qb-finding {variant}" style="margin-bottom: 0.7rem;">
                    <div class="qb-finding-tag">Insight #{idx + 1:02d} · Verified Pattern</div>
                    <div class="qb-finding-title">{ins['title']}</div>
                    <div class="qb-finding-body">
                        <strong>1. Observation:</strong> {ins['observation']}<br/>
                        <strong>2. Supporting Evidence:</strong> {ins['evidence']}<br/>
                        <strong>3. Possible Explanation:</strong> {ins['possible_explanation']}<br/>
                        <strong>4. Business Implication:</strong> {ins['implication']}<br/>
                        <strong>5. Recommended Next Step:</strong> {ins['next_step']}<br/>
                        <strong>6. Confidence / Limitations:</strong> {ins['limitations']}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            render_ask_ai_popover(
                context_id=f"insight_{idx}_{rec.version}",
                label=f"Ask AI · Insight #{idx + 1}",
                context_payload=ins,
                default_question=f"What assumptions underlie '{ins['title']}' and how should we validate it?",
            )

# ==========================================================================
# TAB 2: PRIORITY-RANKED DECISION COMPARISON
# ==========================================================================
with tab_dec:
    st.markdown("**Rank Strategic Options by Your Business Priorities**")
    priorities = st.multiselect(
        "Select Business Priorities (updates ranking live)",
        options=[
            "Profitability",
            "Revenue Growth",
            "Retention",
            "Efficiency",
            "Customer Satisfaction",
            "Risk Reduction",
        ],
        default=["Profitability", "Efficiency"],
        key="dec_priorities",
    )
    dec_df = compare_business_decisions(rec, priorities)
    st.dataframe(dec_df, use_container_width=True, hide_index=True)

    if len(dec_df) > 0:
        top_opt = dec_df.iloc[0]
        render_ask_ai_popover(
            context_id=f"decision_top_{'_'.join(priorities)}",
            label="Ask AI about Top Ranked Decision",
            context_payload=top_opt.to_dict(),
            default_question=f"Why is '{top_opt['Decision Option']}' ranked #1 for {', '.join(priorities)} and what are its biggest blind spots?",
        )

# ==========================================================================
# TAB 3: UNIVERSAL WHAT-IF SCENARIO SIMULATOR
# ==========================================================================
with tab_sim:
    st.markdown(
        """
        <span class="qb-badge qb-badge-sim">HYPOTHETICAL SCENARIO SIMULATOR</span>
        <span style="font-size: 0.84rem; color: #A3A3A3; margin-left: 0.5rem;">
            Deterministic sensitivity calculator—clearly separated from observed historical actuals and statistical forecasts.
        </span>
        """,
        unsafe_allow_html=True,
    )
    measures = roles["measures"]
    if not measures:
        st.warning("No numeric measure columns detected for scenario simulation.")
    else:
        kc = dom["key_columns"]
        def_val = kc.get("revenue") if kc.get("revenue") in measures else measures[0]
        def_cost = kc.get("cost") if kc.get("cost") in measures else "(None)"
        def_disc = kc.get("discount") if kc.get("discount") in measures else "(None)"

        s_left, s_right = st.columns([1.0, 1.5])
        with s_left:
            val_col = st.selectbox("Primary Value / Revenue Column", options=measures, index=measures.index(def_val))
            cost_opts = ["(None)"] + measures
            cost_col = st.selectbox("Cost / Expense Column (Optional)", options=cost_opts, index=cost_opts.index(def_cost) if def_cost in cost_opts else 0)
            disc_col = st.selectbox("Discount Column (Optional)", options=cost_opts, index=cost_opts.index(def_disc) if def_disc in cost_opts else 0)

            price_pct = st.slider("Unit Price / Value Change (%)", -30, 50, 5, 1)
            vol_pct = st.slider("Volume / Demand / Conversion Change (%)", -40, 60, 0, 1)
            cost_pct = st.slider("Operating / Unit Cost Change (%)", -40, 50, -10, 1)
            disc_pct = st.slider("Discount Spend Change (%)", -100, 100, 0, 5)
            extra_fixed = st.number_input("Additional Fixed Marketing / OpEx Spend", value=0.0, step=1000.0)

        sim = run_universal_scenario(
            rec,
            value_col=val_col,
            cost_col=None if cost_col == "(None)" else cost_col,
            discount_col=None if disc_col == "(None)" else disc_col,
            price_change_pct=float(price_pct),
            volume_change_pct=float(vol_pct),
            cost_change_pct=float(cost_pct),
            discount_change_pct=float(disc_pct),
            extra_fixed_spend=float(extra_fixed),
        )

        with s_right:
            b, s, d = sim["baseline"], sim["simulated"], sim["delta"]
            render_kpi_row(
                [
                    {
                        "label": f"Simulated {val_col}",
                        "value": f"{s['value']:,.0f}",
                        "delta": f"{d['value']:+,.0f} ({d['value_pct']:+.1f}% vs baseline)",
                        "tone": "pos" if d["value"] >= 0 else "neg",
                    },
                    {
                        "label": "Simulated Net Margin",
                        "value": f"{s['net_margin']:,.0f}",
                        "delta": f"{d['net_margin']:+,.0f} ({d['net_margin_pct']:+.1f}% vs baseline)",
                        "tone": "pos" if d["net_margin"] >= 0 else "neg",
                    },
                    {
                        "label": "Simulated Volume (Rows)",
                        "value": f"{s['volume']:,.0f}",
                        "delta": f"{d['volume']:+,.0f} ({d['volume_pct']:+.1f}%)",
                        "tone": "neu",
                    },
                ]
            )

            st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)
            cats = [val_col, "Discounts", "Total Cost", "Net Margin"]
            base_vals = [b["value"], b["discount"], b["cost"], b["net_margin"]]
            sim_vals = [s["value"], s["discount"], s["cost"], s["net_margin"]]
            fig_s = go.Figure()
            fig_s.add_trace(go.Bar(name="Observed Baseline", x=cats, y=base_vals, marker_color=PALETTE["control"]))
            fig_s.add_trace(go.Bar(name="Hypothetical Scenario", x=cats, y=sim_vals, marker_color=PALETTE["accent_turquoise"]))
            fig_s.update_layout(barmode="group", yaxis_title="Value")
            apply_plotly_theme(fig_s, title="Baseline vs Hypothetical Scenario Impact", height=350)
            st.plotly_chart(fig_s, use_container_width=True)

            with st.expander("Scenario Assumptions & Risks", expanded=False):
                for a in sim["assumptions"]:
                    st.markdown(f"- {a}")

# ==========================================================================
# TAB 4: UNIVERSAL FORECASTING & ANOMALY DETECTION
# ==========================================================================
with tab_fc:
    dates = roles["dates"]
    measures = roles["measures"]
    if not dates or not measures:
        st.warning("Forecasting requires at least one datetime column and one numeric measure column in the active dataset.")
    else:
        fc1, fc2, fc3 = st.columns([1.2, 1.2, 1.0])
        f_date = fc1.selectbox("Date / Time Column", options=dates, key="ufc_date")
        f_target = fc2.selectbox("Target Measure to Forecast", options=measures, key="ufc_target")
        f_horizon = fc3.slider("Forecast Horizon (Periods)", min_value=3, max_value=12, value=6, key="ufc_h")

        with st.spinner("Validating time-series history & fitting forecast models..."):
            fc_res = run_universal_forecast_and_anomalies(ws, rec, f_date, f_target, horizon_periods=f_horizon)

        if not fc_res["suitable"]:
            st.warning(f"Forecast withheld to prevent misleading projections: {fc_res['reason']}")
        else:
            hist = fc_res["historical"]
            fut = fc_res["forecast"]
            anoms = fc_res["anomalies"]
            best_row = fc_res["evaluation"].iloc[0]

            render_kpi_row(
                [
                    {"label": "Winning Model", "value": fc_res["best_model"].split()[0] + " " + fc_res["best_model"].split()[1], "delta": f"Holdout MAPE: {best_row['MAPE (%)']:.2f}%", "tone": "pos"},
                    {"label": f"Frequency ({len(hist)} pts)", "value": fc_res["freq_name"], "delta": f"Horizon: +{f_horizon} periods", "tone": "neu"},
                    {"label": f"Projected {f_horizon}-Period Sum", "value": f"{fut['forecast'].sum():,.0f}", "delta": f"Baseline: {fut['baseline'].sum():,.0f}", "tone": "neu"},
                    {"label": "Time-Series Anomalies", "value": f"{len(anoms)}", "delta": "Robust MAD |z| ≥ 2.8", "tone": "warn" if len(anoms) else "pos"},
                ]
            )

            st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)

            fig_f = go.Figure()
            fig_f.add_trace(
                go.Scatter(x=hist["period"], y=hist["actual"], mode="lines+markers", name="Historical Actuals", line=dict(color=PALETTE["accent_violet"], width=2.6))
            )
            if len(anoms):
                fig_f.add_trace(
                    go.Scatter(
                        x=anoms["period"],
                        y=anoms["actual"],
                        mode="markers",
                        name="Flagged Anomalies",
                        marker=dict(color=PALETTE["negative"], size=11, symbol="diamond"),
                    )
                )
            fig_f.add_trace(
                go.Scatter(
                    x=fut["period"].tolist() + fut["period"].tolist()[::-1],
                    y=fut["ci_95_high"].tolist() + fut["ci_95_low"].tolist()[::-1],
                    fill="toself",
                    fillcolor="rgba(64, 224, 208, 0.14)",
                    line=dict(color="rgba(255,255,255,0)"),
                    name="95% Prediction Interval",
                    hoverinfo="skip",
                )
            )
            fig_f.add_trace(
                go.Scatter(x=fut["period"], y=fut["forecast"], mode="lines+markers", name=f"Forecast ({fc_res['best_model']})", line=dict(color=PALETTE["accent_turquoise"], width=2.8, dash="dash"))
            )
            fig_f.add_trace(
                go.Scatter(x=fut["period"], y=fut["baseline"], mode="lines", name="Naive Rolling Baseline", line=dict(color=PALETTE["control"], width=1.8, dash="dot"))
            )
            fig_f.update_layout(xaxis_title=f_date, yaxis_title=f_target)
            apply_plotly_theme(fig_f, title=f"{fc_res['freq_name']} Forecast & Anomaly Detection: {f_target}", height=400)
            st.plotly_chart(fig_f, use_container_width=True)

            ec1, ec2 = st.columns(2)
            with ec1:
                st.markdown("**Holdout Benchmark vs Naive Baseline**")
                st.dataframe(fc_res["evaluation"], use_container_width=True, hide_index=True)
            with ec2:
                st.markdown("**Flagged Time-Series Anomalies**")
                if len(anoms):
                    st.dataframe(anoms[["period", "actual", "robust_z", "anomaly_reason"]], use_container_width=True, hide_index=True)
                else:
                    st.success("Zero extreme time-series anomalies detected (|robust z| < 2.8).")
