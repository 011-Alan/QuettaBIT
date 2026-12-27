"""Page 4: Experiment Lab — Free-Delivery A/B Test, Statistical Rigor & Novelty Effect."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import CANONICAL_CITIES, PALETTE
from src.experiment_analysis import (
    build_user_experiment_table,
    compute_city_experiment_heterogeneity,
    compute_weekly_novelty_effect,
    run_experiment_readout,
    run_randomization_checks,
)
from src.ui_components import (
    apply_plotly_theme,
    format_inr,
    get_app_state,
    render_kpi_row,
    render_page_header,
)

state = get_app_state()
bundle = state["bundle"]
delivered = bundle["orders_delivered"]
customers = bundle["customers"]
exp = bundle["experiment_assignment"]

render_page_header(
    eyebrow="Experiment Lab · Causal Inference & Statistical Readout",
    title="Night Free-Delivery A/B Experiment Readout",
    subtitle=(
        "Customer-level randomized evaluation of Free Delivery (₹0 night fee) vs Control (₹25 night fee) "
        "across 42,000 assigned users since 28 Sep 2026 IST. All tests respect customer-level randomization."
    ),
)

sel_cities = st.multiselect(
    "Filter Experiment Cities", options=CANONICAL_CITIES, default=CANONICAL_CITIES, key="exp_cities"
)
if not sel_cities:
    st.warning("Select at least one city.")
    st.stop()

user_df = build_user_experiment_table(delivered, customers, exp, cities=sel_cities)
rand = run_randomization_checks(user_df)
readout = run_experiment_readout(user_df)
novelty = compute_weekly_novelty_effect(delivered, exp, customers, cities=sel_cities)
city_het = compute_city_experiment_heterogeneity(user_df)

r_idx = readout.set_index("metric")
freq_row = r_idx.loc["Night Orders / Assigned User"]
conv_row = r_idx.loc["Night Conversion Rate (Eligible Users)"]
vcm_row = r_idx.loc["Night Variable CM / Assigned User (Pre-Store)"]
wk_nov = novelty["weekly_table"]

render_kpi_row(
    [
        {
            "label": "Night Orders / Assigned User (Q12)",
            "value": f"+{freq_row['rel_lift_pct']:.2f}%",
            "delta": f"FD {freq_row['free_delivery']:.4f} vs Ctrl {freq_row['control']:.4f} (p = {freq_row['p_value']:.2e})",
            "tone": "pos",
        },
        {
            "label": "Night Conversion (All Assigned)",
            "value": f"{conv_row['abs_diff']:+.2f} pp",
            "delta": f"FD {conv_row['free_delivery']:.2f}% vs Ctrl {conv_row['control']:.2f}% (p = {conv_row['p_value']:.3f}, NS)",
            "tone": "neu",
        },
        {
            "label": "Variable CM / Assigned User",
            "value": f"{format_inr(vcm_row['abs_diff'], 2)}",
            "delta": f"FD ₹{vcm_row['free_delivery']:.2f} vs Ctrl ₹{vcm_row['control']:.2f} (p = {vcm_row['p_value']:.2e})",
            "tone": "neg",
        },
        {
            "label": "Week 16 Residual Lift",
            "value": f"{wk_nov.iloc[-1]['lift_pct']:+.2f}%",
            "delta": f"Down from +{wk_nov.iloc[0]['lift_pct']:.1f}% in W09 (Pure Novelty Decay)",
            "tone": "neg",
        },
    ]
)

st.markdown(
    f"""
    <div class="qb-finding neg" style="margin-top: 0.9rem;">
        <div class="qb-finding-tag">Experiment Verdict · Do Not Roll Out Free Delivery</div>
        <div class="qb-finding-title">Cumulative +{freq_row['rel_lift_pct']:.2f}% order lift masks a temporary novelty spike that decayed to {wk_nov.iloc[-1]['lift_pct']:+.2f}% by Week 16 while destroying ₹{abs(vcm_row['abs_diff']):.2f}/user in variable margin</div>
        <div class="qb-finding-body">
            <strong>Initial novelty effect (W09–W10):</strong> +36.6% and +27.2% surges immediately post-launch.
            <strong>Rapid decay (W11–W15):</strong> Lift fell to +7.5%–14.4% (slope {novelty['decay_slope_pp_per_week']:.2f} pp/week, p = {novelty['decay_p_value']:.4f}).
            <strong>Sustained effect (W16):</strong> Indistinguishable from zero ({wk_nov.iloc[-1]['lift_pct']:+.2f}%, p = {wk_nov.iloc[-1]['p_value']:.3f}).
            Because conversion (+0.35 pp, p = 0.377) and daytime spillover (+0.03 orders, p = 0.275) are statistically null,
            waiving ₹25/order permanently is strictly value-destructive.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# Section A: Weekly Novelty Decay Chart (Hero Experiment Visual)
# --------------------------------------------------------------------------
st.markdown("<div class='qb-section-title'>Weekly Treatment Effect &amp; Novelty Decay Trajectory (Weeks 9–16)</div>", unsafe_allow_html=True)

n_left, n_right = st.columns([1.45, 1.0])

with n_left:
    fig_nov = go.Figure()
    # 95% CI ribbon
    fig_nov.add_trace(
        go.Scatter(
            x=wk_nov["week_label"].tolist() + wk_nov["week_label"].tolist()[::-1],
            y=wk_nov["lift_ci_high"].tolist() + wk_nov["lift_ci_low"].tolist()[::-1],
            fill="toself",
            fillcolor="rgba(6, 182, 212, 0.14)",
            line=dict(color="rgba(255,255,255,0)"),
            name="95% Confidence Interval",
            hoverinfo="skip",
        )
    )
    fig_nov.add_trace(
        go.Scatter(
            x=wk_nov["week_label"],
            y=wk_nov["lift_pct"],
            mode="lines+markers+text",
            name="Weekly Lift (%)",
            line=dict(color=PALETTE["accent_cyan"], width=3),
            marker=dict(
                size=9,
                color=[
                    PALETTE["positive"] if sig else PALETTE["negative"]
                    for sig in wk_nov["significant"]
                ],
                line=dict(color="#000000", width=1.5),
            ),
            text=[f"{v:+.1f}%" for v in wk_nov["lift_pct"]],
            textposition="top center",
            textfont=dict(size=11, color=PALETTE["text_primary"]),
        )
    )
    fig_nov.add_hline(y=0, line_dash="dash", line_color=PALETTE["text_muted"])
    fig_nov.update_layout(yaxis_title="Relative Lift vs Control (%)")
    apply_plotly_theme(
        fig_nov,
        title=f"Weekly Lift in Night Orders/User (Decay Slope: {novelty['decay_slope_pp_per_week']:.2f} pp/wk, R² = {novelty['decay_r_squared']:.2f})",
        height=370,
    )
    st.plotly_chart(fig_nov, use_container_width=True)

with n_right:
    fig_grp = go.Figure()
    fig_grp.add_trace(
        go.Scatter(
            x=wk_nov["week_label"],
            y=wk_nov["fd_per_user"],
            name="Free Delivery",
            mode="lines+markers",
            line=dict(color=PALETTE["free_delivery"], width=2.5),
        )
    )
    fig_grp.add_trace(
        go.Scatter(
            x=wk_nov["week_label"],
            y=wk_nov["ct_per_user"],
            name="Control (₹25 Fee)",
            mode="lines+markers",
            line=dict(color=PALETTE["control"], width=2.5, dash="dot"),
        )
    )
    fig_grp.update_layout(yaxis_title="Night Orders / Assigned User")
    apply_plotly_theme(fig_grp, title="Weekly Order Rate Convergence: Treatment vs Control", height=370)
    st.plotly_chart(fig_grp, use_container_width=True)

# --------------------------------------------------------------------------
# Section B: Full Customer-Level Statistical Readout Table
# --------------------------------------------------------------------------
st.markdown("<div class='qb-section-title'>Complete Customer-Level Statistical Readout (95% CIs &amp; Robustness Checks)</div>", unsafe_allow_html=True)

disp_readout = pd.DataFrame(
    {
        "Metric": readout["metric"],
        "Denominator": readout["denominator"],
        "Free Delivery": [
            f"{v:.2f}%" if u == "%" else (f"₹{v:.2f}" if u == "₹" else f"{v:.4f}")
            for v, u in zip(readout["free_delivery"], readout["unit"])
        ],
        "Control": [
            f"{v:.2f}%" if u == "%" else (f"₹{v:.2f}" if u == "₹" else f"{v:.4f}")
            for v, u in zip(readout["control"], readout["unit"])
        ],
        "Diff (95% CI)": [
            f"{d:+.3f} [{lo:+.3f}, {hi:+.3f}]"
            for d, lo, hi in zip(readout["abs_diff"], readout["ci_low"], readout["ci_high"])
        ],
        "Rel Lift": [f"{v:+.2f}%" for v in readout["rel_lift_pct"]],
        "Test": readout["test_used"],
        "p-value": [f"{p:.2e}" if p < 0.001 else f"{p:.4f}" for p in readout["p_value"]],
        "MW U p-val": [
            "—" if pd.isna(p) else (f"{p:.2e}" if p < 0.001 else f"{p:.4f}")
            for p in readout["mw_p_value"]
        ],
    }
)
st.dataframe(disp_readout, use_container_width=True, hide_index=True)

# --------------------------------------------------------------------------
# Section C: Randomization / SRM Checks & City Subgroup Effects
# --------------------------------------------------------------------------
st.markdown("<div class='qb-section-title'>Randomization Integrity &amp; City Subgroup Heterogeneity</div>", unsafe_allow_html=True)

r_col, h_col = st.columns([1.2, 1.0])

with r_col:
    st.markdown(
        f"**Randomization & Pre-Experiment Balance** (Free Delivery n = {rand['n_free_delivery']:,} | Control n = {rand['n_control']:,})"
    )
    bal = rand["balance_table"].copy()
    bal["p_value"] = bal["p_value"].apply(lambda p: f"{p:.4f}")
    bal["smd"] = bal["smd"].apply(lambda x: "—" if pd.isna(x) else f"{x:.4f}")
    st.dataframe(
        bal.rename(
            columns={
                "check": "Balance Check",
                "free_delivery": "Free Delivery",
                "control": "Control",
                "test": "Test",
                "statistic": "Statistic",
                "p_value": "p-value",
                "smd": "|SMD|",
                "verdict": "Assessment",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        "Note: Account tenure shows p = 0.0088 due to large sample size (N = 42,000), but the standardized mean difference "
        "(|SMD| < 0.03) is practically negligible, and both pre-launch orders (p = 0.826) and pre-launch GMV (p = 0.534) are balanced."
    )

with h_col:
    fig_het = go.Figure()
    fig_het.add_trace(
        go.Bar(
            name="Order Frequency Lift (%)",
            x=city_het["city"],
            y=city_het["lift_pct"],
            marker_color=PALETTE["accent_cyan"],
            text=[f"+{v:.1f}%" for v in city_het["lift_pct"]],
            textposition="outside",
        )
    )
    fig_het.add_trace(
        go.Bar(
            name="Variable CM Impact (₹/User)",
            x=city_het["city"],
            y=city_het["var_cm_diff_per_user"],
            marker_color=PALETTE["negative"],
            text=[f"₹{v:.1f}" for v in city_het["var_cm_diff_per_user"]],
            textposition="outside",
        )
    )
    fig_het.add_hline(y=0, line_color=PALETTE["text_muted"], line_dash="dash")
    fig_het.update_layout(barmode="group", yaxis_title="Lift (%) / CM Delta (₹/User)")
    apply_plotly_theme(fig_het, title="Treatment Effect Consistency Across Cities", height=320)
    st.plotly_chart(fig_het, use_container_width=True)
