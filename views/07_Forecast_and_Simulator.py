"""Page 7: Bonus B (4-Week Night Demand Forecast) & Bonus C (Business Scenario Simulator)."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.cached_queries import cached_night_forecast, cached_night_scenario
from src.config import CANONICAL_CITIES, PALETTE
from src.ui_components import (
    apply_plotly_theme,
    format_inr,
    render_kpi_row,
    render_page_header,
)

# 1. Immediate header
render_page_header(
    eyebrow="Decision Support · Predictive & Prescriptive Analytics",
    title="4-Week Night Demand Forecast & What-If Scenario Simulator",
    subtitle=(
        "Combines statistical forecasting (Weeks 17–20 with prediction intervals and baseline benchmarks) "
        "with an interactive unit-economics policy simulator to test restructuring strategies before execution."
    ),
)

tab_fc, tab_sim = st.tabs(["Bonus B · 4-Week Night Demand Forecast", "Bonus C · Business Scenario Simulator"])

# ==========================================================================
# TAB 1: FOUR-WEEK NIGHT DEMAND FORECAST (BONUS B — CACHED)
# ==========================================================================
with tab_fc:
    fc_cities = st.multiselect(
        "Forecast City Scope", options=CANONICAL_CITIES, default=CANONICAL_CITIES, key="fc_cities"
    )
    if not fc_cities:
        st.warning("Select at least one city.")
    else:
        with st.spinner("Generating demand forecast..."):
            fc = cached_night_forecast(tuple(sorted(fc_cities)), horizon_weeks=4)

        comb = fc["combined_weekly"]
        hist = comb[comb["type"] == "Historical"]
        fut = comb[comb["type"] == "Forecast"]
        best_bt = fc["evaluation_table"].iloc[0]

        render_kpi_row(
            [
                {
                    "label": "4-Week Projected Night Orders",
                    "value": f"{fc['total_4w_forecast']:,.0f}",
                    "delta": f"Weeks 17–20 · ~{fc['total_4w_forecast'] / 4:,.0f} orders/week",
                    "tone": "neu",
                },
                {
                    "label": "95% Prediction Band (4W Total)",
                    "value": f"{fc['total_4w_ci95_low']:,.0f} – {fc['total_4w_ci95_high']:,.0f}",
                    "delta": "Reflects residual volatility & horizon uncertainty",
                    "tone": "neu",
                },
                {
                    "label": "Selected Forecasting Model",
                    "value": "Damped Holt" if "Holt" in best_bt["model"] else best_bt["model"].split("(")[0].strip()[:16],
                    "delta": f"Holdout Weekly MAPE: {best_bt['weekly_MAPE_pct']:.2f}%",
                    "tone": "pos",
                },
                {
                    "label": "Naive 4W Baseline Benchmark",
                    "value": f"{fc['total_4w_baseline']:,.0f}",
                    "delta": f"Delta vs baseline: {fc['total_4w_forecast'] - fc['total_4w_baseline']:+,.0f} orders",
                    "tone": "neu",
                },
            ]
        )

        st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)

        fig_fc = go.Figure()
        bridge_x = [hist["week_label"].iloc[-1]] + fut["week_label"].tolist()
        bridge_y = [hist["orders"].iloc[-1]] + fut["orders"].tolist()

        fig_fc.add_trace(
            go.Scatter(
                x=hist["week_label"],
                y=hist["orders"],
                mode="lines+markers+text",
                name="Observed Historical Orders",
                line=dict(color=PALETTE["accent_violet"], width=2.8),
                marker=dict(size=7),
                text=[f"{int(v):,}" for v in hist["orders"]],
                textposition="top center",
                textfont=dict(size=10),
            )
        )
        fig_fc.add_trace(
            go.Scatter(
                x=fut["week_label"].tolist() + fut["week_label"].tolist()[::-1],
                y=fut["ci_95_high"].tolist() + fut["ci_95_low"].tolist()[::-1],
                fill="toself",
                fillcolor="rgba(139, 92, 246, 0.14)",
                line=dict(color="rgba(255,255,255,0)"),
                name="95% Prediction Interval",
                hoverinfo="skip",
            )
        )
        fig_fc.add_trace(
            go.Scatter(
                x=fut["week_label"].tolist() + fut["week_label"].tolist()[::-1],
                y=fut["ci_80_high"].tolist() + fut["ci_80_low"].tolist()[::-1],
                fill="toself",
                fillcolor="rgba(6, 182, 212, 0.20)",
                line=dict(color="rgba(255,255,255,0)"),
                name="80% Prediction Interval",
                hoverinfo="skip",
            )
        )
        fig_fc.add_trace(
            go.Scatter(
                x=bridge_x,
                y=bridge_y,
                mode="lines+markers+text",
                name=f"Forecast ({fc['best_model']})",
                line=dict(color=PALETTE["accent_cyan"], width=3, dash="dash"),
                marker=dict(size=8),
                text=[""] + [f"{v:,.0f}" for v in fut["orders"]],
                textposition="top center",
                textfont=dict(size=10, color=PALETTE["accent_cyan"]),
            )
        )
        fig_fc.add_trace(
            go.Scatter(
                x=fut["week_label"],
                y=fut["baseline_orders"],
                mode="lines+markers",
                name="Naive 4-Week Rolling Baseline",
                line=dict(color=PALETTE["control"], width=1.8, dash="dot"),
            )
        )
        fig_fc.update_xaxes(categoryorder="array", categoryarray=comb["week_label"].tolist())
        fig_fc.update_layout(yaxis_title="Weekly Night Delivered Orders")
        apply_plotly_theme(fig_fc, title="Historical Night Demand (W09–W16) & 4-Week Forecast (W17–W20)", height=420)
        st.plotly_chart(fig_fc, use_container_width=True)

        f_left, f_right = st.columns([1.15, 1.0])
        with f_left:
            st.markdown("**Model Backtest Comparison (2-Week Holdout: Weeks 15–16)**")
            st.dataframe(
                fc["evaluation_table"].rename(
                    columns={
                        "model": "Model",
                        "daily_MAE": "Daily MAE",
                        "daily_RMSE": "Daily RMSE",
                        "daily_MAPE_pct": "Daily MAPE (%)",
                        "weekly_MAE": "Weekly MAE",
                        "weekly_MAPE_pct": "Weekly MAPE (%)",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        with f_right:
            st.markdown("**Weekly Forecast Table (Weeks 17–20)**")
            st.dataframe(
                fc["forecast_weekly"][["week_label", "orders", "ci_80_low", "ci_80_high", "ci_95_low", "ci_95_high", "baseline_orders"]].rename(
                    columns={
                        "week_label": "Week",
                        "orders": "Point Forecast",
                        "ci_80_low": "80% Low",
                        "ci_80_high": "80% High",
                        "ci_95_low": "95% Low",
                        "ci_95_high": "95% High",
                        "baseline_orders": "Baseline",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

        st.markdown(
            """
            <div class="qb-finding warn" style="margin-top: 0.6rem;">
                <div class="qb-finding-tag">Forecast Limitations &amp; Uncertainty Disclosure</div>
                <div class="qb-finding-body">
                    Forecasts are statistical planning bands, not guaranteed outcomes. Key limitations:
                    <ul>
                        <li>Only 8 weeks (56 days) of post-launch history exist—insufficient to model monthly or festival seasonality.</li>
                        <li>Weeks 9–15 contain a decaying Free-Delivery novelty bump (+36.6% decaying to 0% in W16); permanent policy changes (e.g., store consolidation or fee increases) will shift the realized baseline.</li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# ==========================================================================
# TAB 2: BUSINESS SCENARIO SIMULATOR (BONUS C — @st.fragment ISOLATED)
# ==========================================================================
with tab_sim:
    @st.fragment
    def _render_scenario_simulator() -> None:
        st.markdown(
            """
            <span class="qb-badge qb-badge-sim">HYPOTHETICAL SCENARIO ENGINE</span>
            <span style="font-size: 0.84rem; color: #A3A3A3; margin-left: 0.5rem;">
                Simulated outputs below are hypothetical what-if projections layered on the verified 8-week post-launch Night baseline—not observed historical results.
            </span>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)

        preset = st.selectbox(
            "Load Executive Preset Strategy",
            options=[
                "Custom Configuration",
                "CFO Recommended: End Free Delivery (₹25 Fee) + Consolidate HYD & GUR (4→2 Hubs)",
                "Pricing Only: End Free Delivery (₹25 Fee Across All Users, Keep 16 Stores)",
                "Operating Window Cut: Close 02:00–04:00 IST + ₹25 Delivery Fee",
                "Stress Test: Rider Costs +20% (Status Quo)",
                "Observed Historical Baseline (No Changes)",
            ],
            index=1,
            key="sim_preset",
        )

        def_fee_override = True
        def_fee_val = 25.0
        def_rider_pct = 0
        def_disc_pct = 0
        def_dem_pct = -7 if "End Free Delivery" in preset or "Close 02:00" in preset else 0
        def_ref_pct = 0
        def_hours = [0, 1] if "Close 02:00" in preset else [0, 1, 2, 3]
        def_scale_hr = True
        def_stores = {"Bengaluru": 4, "Mumbai": 4, "Gurugram": 4, "Hyderabad": 4}
        def_ret = 80

        if preset.startswith("CFO Recommended"):
            def_stores = {"Bengaluru": 4, "Mumbai": 4, "Gurugram": 2, "Hyderabad": 2}
        elif preset.startswith("Pricing Only"):
            def_stores = {"Bengaluru": 4, "Mumbai": 4, "Gurugram": 4, "Hyderabad": 4}
        elif preset.startswith("Stress Test"):
            def_fee_override = False
            def_rider_pct = 20
            def_dem_pct = 0
        elif preset.startswith("Observed Historical"):
            def_fee_override = False
            def_dem_pct = 0

        col_ctrl, col_out = st.columns([1.0, 1.55])

        with col_ctrl:
            st.markdown("**Pricing & Cost Levers**")
            use_uniform_fee = st.checkbox(
                "Set Uniform Night Delivery Fee (End Free-Delivery Split)",
                value=def_fee_override,
                key=f"fee_chk_{preset}",
            )
            night_fee = (
                st.slider(
                    "Night Delivery Fee (₹ / order)",
                    min_value=0,
                    max_value=50,
                    value=int(def_fee_val),
                    step=5,
                    key=f"fee_val_{preset}",
                )
                if use_uniform_fee
                else None
            )
            rider_pct = st.slider("Rider Cost Change (%)", -30, 50, def_rider_pct, 5, key=f"rider_{preset}")
            disc_pct = st.slider("Promo Discount Spend Change (%)", -100, 100, def_disc_pct, 10, key=f"disc_{preset}")
            dem_pct = st.slider(
                "Exogenous Demand Elasticity / Volume Change (%)",
                -40,
                40,
                def_dem_pct,
                1,
                help="E.g., -7% reflects ending the temporary free-delivery volume lift and reverting to Control order rate.",
                key=f"dem_{preset}",
            )
            ref_pct = st.slider("Refund Rate Change (%)", -50, 50, def_ref_pct, 5, key=f"ref_{preset}")

            st.markdown("**Operating Hours & Store Footprint**")
            op_hours = st.multiselect(
                "Active Night Operating Hours (IST)",
                options=[0, 1, 2, 3],
                default=def_hours,
                format_func=lambda h: f"{h:02d}:00–{h + 1:02d}:00 IST",
                key=f"hrs_{preset}",
            )
            scale_with_hrs = st.checkbox(
                "Night store cost scales with operating hours",
                value=def_scale_hr,
                help="If checked, closing 02:00–04:00 halves store-night cost from ₹2,300 to ₹1,150.",
                key=f"scale_{preset}",
            )

            st.markdown("**Night-Enabled Stores per City (0–4)**")
            sc1, sc2 = st.columns(2)
            stores_cfg = {
                "Bengaluru": sc1.slider("Bengaluru", 0, 4, def_stores["Bengaluru"], key=f"st_ben_{preset}"),
                "Mumbai": sc2.slider("Mumbai", 0, 4, def_stores["Mumbai"], key=f"st_mum_{preset}"),
                "Gurugram": sc1.slider("Gurugram", 0, 4, def_stores["Gurugram"], key=f"st_gur_{preset}"),
                "Hyderabad": sc2.slider("Hyderabad", 0, 4, def_stores["Hyderabad"], key=f"st_hyd_{preset}"),
            }

            cons_ret = st.slider(
                "Demand Retained When Consolidating Stores (%)",
                min_value=0,
                max_value=100,
                value=def_ret,
                step=5,
                help="Fraction of orders from closed night stores successfully routed to remaining hub stores in that city.",
                key=f"ret_{preset}",
            )

        sim = cached_night_scenario(
            rider_cost_multiplier=1.0 + rider_pct / 100.0,
            night_delivery_fee_inr=float(night_fee) if night_fee is not None else None,
            discount_multiplier=1.0 + disc_pct / 100.0,
            demand_multiplier=1.0 + dem_pct / 100.0,
            refund_rate_multiplier=1.0 + ref_pct / 100.0,
            operating_hours=tuple(sorted(op_hours)),
            store_cost_scales_with_hours=scale_with_hrs,
            stores_items=tuple(sorted(stores_cfg.items())),
            consolidation_demand_retention=cons_ret / 100.0,
        )

        with col_out:
            b = sim["baseline"]
            s = sim["simulated"]
            d = sim["delta"]

            render_kpi_row(
                [
                    {
                        "label": "Simulated 8W Night CM",
                        "value": format_inr(s["contribution_margin"], compact=True),
                        "delta": f"{format_inr(d['contribution_margin'], compact=True)} vs Baseline ({format_inr(b['contribution_margin'], compact=True)})",
                        "tone": "pos" if s["contribution_margin"] >= 0 else "neg",
                    },
                    {
                        "label": "Simulated CM / Order",
                        "value": format_inr(s["cm_per_order"], 2),
                        "delta": f"{d['cm_per_order']:+.2f} vs ₹{b['cm_per_order']:.2f} baseline",
                        "tone": "pos" if s["cm_per_order"] >= 0 else "neg",
                    },
                    {
                        "label": "Simulated Night Orders",
                        "value": f"{s['orders']:,.0f}",
                        "delta": f"{d['orders']:+,.0f} ({100 * d['orders'] / max(b['orders'], 1):+.1f}%)",
                        "tone": "neu",
                    },
                ]
            )

            st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)

            cdf = sim["city_breakdown"]
            fig_sim = go.Figure()
            fig_sim.add_trace(
                go.Bar(
                    name="Observed Baseline CM (₹k)",
                    x=cdf["city"],
                    y=cdf["base_cm"] / 1e3,
                    marker_color=PALETTE["control"],
                    text=[f"₹{v / 1e3:.1f}k" for v in cdf["base_cm"]],
                    textposition="outside",
                )
            )
            fig_sim.add_trace(
                go.Bar(
                    name="Simulated Scenario CM (₹k)",
                    x=cdf["city"],
                    y=cdf["sim_cm"] / 1e3,
                    marker_color=[PALETTE["positive"] if v >= 0 else PALETTE["negative"] for v in cdf["sim_cm"]],
                    text=[f"₹{v / 1e3:+.1f}k" for v in cdf["sim_cm"]],
                    textposition="outside",
                )
            )
            fig_sim.add_hline(y=0, line_dash="dash", line_color=PALETTE["text_muted"])
            fig_sim.update_layout(barmode="group", yaxis_title="8-Week Night Contribution Margin (₹k)")
            apply_plotly_theme(fig_sim, title="City-Level Contribution Margin: Observed Baseline vs Hypothetical Scenario", height=360)
            st.plotly_chart(fig_sim, use_container_width=True)

            st.markdown("**City-by-City Scenario Impact Table (Hypothetical 8-Week Projection)**")
            disp_c = cdf[
                ["city", "base_stores", "sim_stores", "base_orders", "sim_orders", "base_cm", "sim_cm", "cm_delta", "sim_cm_per_order"]
            ].rename(
                columns={
                    "city": "City",
                    "base_stores": "Base Stores",
                    "sim_stores": "Sim Stores",
                    "base_orders": "Base Ord",
                    "sim_orders": "Sim Ord",
                    "base_cm": "Base CM (₹)",
                    "sim_cm": "Sim CM (₹)",
                    "cm_delta": "CM Uplift (₹)",
                    "sim_cm_per_order": "Sim CM/Ord (₹)",
                }
            )
            st.dataframe(
                disp_c.style.format(
                    {
                        "Base Ord": "{:,.0f}",
                        "Sim Ord": "{:,.0f}",
                        "Base CM (₹)": "₹{:,.0f}",
                        "Sim CM (₹)": "₹{:,.0f}",
                        "CM Uplift (₹)": "₹{:+,.0f}",
                        "Sim CM/Ord (₹)": "₹{:+,.2f}",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

    _render_scenario_simulator()
