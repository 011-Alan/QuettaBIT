"""Page 3: Customer Intelligence & Bonus A — Night-to-Day Purchasing Behaviour."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import CANONICAL_CITIES, PALETTE
from src.customer_analysis import (
    analyze_night_to_day_behavior,
    build_customer_summary,
    compute_customer_kpis,
    compute_night_cohort_retention,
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

render_page_header(
    eyebrow="Customer Intelligence · Retention & Cross-Channel Behaviour",
    title="Customer Frequency, Retention Cohorts & Night-to-Day Analysis",
    subtitle=(
        "Evaluates repeat engagement across Day and Night segments, tracks weekly Night Owl cohorts, "
        "and rigorously tests whether night shoppers also order more during the day (Bonus A)."
    ),
)

sel_cities = st.multiselect(
    "Filter Cities", options=CANONICAL_CITIES, default=CANONICAL_CITIES, key="cust_cities"
)
if not sel_cities:
    st.warning("Select at least one city.")
    st.stop()

cust_df = build_customer_summary(delivered, customers, cities=sel_cities)
kpis = compute_customer_kpis(cust_df)
n2d = analyze_night_to_day_behavior(cust_df)
cohort_ret = compute_night_cohort_retention(delivered, cities=sel_cities)

# Top KPI Cards
render_kpi_row(
    [
        {
            "label": "Night Repeat Rate (Q8)",
            "value": f"{kpis['night_repeat_rate_pct']:.2f}%",
            "delta": f"{kpis['night_repeat_users']:,} / {kpis['night_users']:,} night customers (2+ orders)",
            "tone": "pos",
        },
        {
            "label": "Day Repeat Rate (Post-Launch)",
            "value": f"{kpis['day_repeat_rate_pct']:.2f}%",
            "delta": f"{kpis['day_users']:,} active daytime customers",
            "tone": "pos",
        },
        {
            "label": "Avg Night Orders / Night Buyer",
            "value": f"{kpis['avg_night_orders_per_night_user']:.2f}",
            "delta": "Across Weeks 9–16 (8 weeks)",
            "tone": "neu",
        },
        {
            "label": "Night Customer Penetration",
            "value": f"{100.0 * kpis['night_users'] / max(kpis['total_registered'], 1):.2f}%",
            "delta": f"{kpis['night_users']:,} of {kpis['total_registered']:,} registered users",
            "tone": "neu",
        },
    ]
)

# --------------------------------------------------------------------------
# BONUS A: Do Customers Who Order at Night Also Order More During the Day?
# --------------------------------------------------------------------------
st.markdown(
    "<div class='qb-section-title'>Bonus A · Do Night Customers Also Order More During the Day?</div>",
    unsafe_allow_html=True,
)

did_diff = n2d["did_orders_diff"]
did_p = n2d["did_orders_p"]
post_diff = n2d["post_day_orders_diff"]
post_p = n2d["post_day_orders_p"]

st.markdown(
    f"""
    <div class="qb-finding cyan">
        <div class="qb-finding-tag">Descriptive vs Causal Discipline · Difference-in-Differences Check</div>
        <div class="qb-finding-title">No meaningful daytime uplift: Night users place virtually identical daytime orders as Non-Night users ({post_diff:+.4f} orders, p = {post_p:.4f})</div>
        <div class="qb-finding-body">
            Comparing Night users (n = {n2d['n_night_users']:,}) against Non-Night users (n = {n2d['n_non_night_users']:,})
            across both Pre-Launch (W1–W8) and Post-Launch (W9–W16) shows a Difference-in-Differences daytime order change of
            <strong>{did_diff:+.4f} orders</strong> (p = {did_p:.4f}, not statistically significant).
            <br/><strong>Methodological caution:</strong> Night usage is self-selected (observational, not randomly assigned),
            so this comparison is <em>descriptive/quasi-experimental</em> rather than strictly causal. Even so, combined with
            the randomized Free-Delivery experiment's null daytime spillover (p = 0.275), the evidence consistently indicates
            <strong>night orders are incremental (no cannibalization), but generate NO daytime halo effect</strong>.
            Night Owl must therefore justify itself on standalone unit economics.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

b_left, b_right = st.columns([1.2, 1.0])

with b_left:
    comp = n2d["comparison_table"].copy()
    comp_disp = pd.DataFrame(
        {
            "Metric": comp["metric"],
            "Night Users": comp["night_users_mean"].round(3),
            "Non-Night Users": comp["non_night_users_mean"].round(3),
            "Diff (Night − Non)": comp["diff"].round(4),
            "95% CI": [f"[{lo:+.3f}, {hi:+.3f}]" for lo, hi in zip(comp["ci_low"], comp["ci_high"])],
            "p-value": [f"{p:.4f}" for p in comp["p_value"]],
        }
    )
    st.markdown("**Pre- vs Post-Launch Daytime Comparison (Welch's t-test)**")
    st.dataframe(comp_disp, use_container_width=True, hide_index=True)

with b_right:
    inten = n2d["intensity_table"]
    fig_int = go.Figure()
    fig_int.add_trace(
        go.Bar(
            name="Pre-Launch Day Orders (W1–W8)",
            x=inten["night_bucket"],
            y=inten["pre_day_orders"],
            marker_color=PALETTE["control"],
            text=[f"{v:.2f}" for v in inten["pre_day_orders"]],
            textposition="outside",
        )
    )
    fig_int.add_trace(
        go.Bar(
            name="Post-Launch Day Orders (W9–W16)",
            x=inten["night_bucket"],
            y=inten["post_day_orders"],
            marker_color=PALETTE["accent_blue"],
            text=[f"{v:.2f}" for v in inten["post_day_orders"]],
            textposition="outside",
        )
    )
    fig_int.update_layout(barmode="group", yaxis_title="Avg Daytime Orders / Customer")
    apply_plotly_theme(fig_int, title="Daytime Orders by Night Ordering Intensity", height=320)
    st.plotly_chart(fig_int, use_container_width=True)

# --------------------------------------------------------------------------
# Segments & Frequency Distributions
# --------------------------------------------------------------------------
st.markdown("<div class='qb-section-title'>Customer Segmentation &amp; Order Frequency Distribution</div>", unsafe_allow_html=True)

s_col1, s_col2 = st.columns(2)

with s_col1:
    seg_df = (
        cust_df.groupby("channel_segment", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_orders=("post_total_orders", "mean"),
            avg_gmv=("post_total_gmv", "mean"),
            avg_cm=("post_total_cm", "mean"),
        )
        .sort_values("customers", ascending=False)
    )
    fig_seg = go.Figure(
        go.Bar(
            x=seg_df["channel_segment"],
            y=seg_df["customers"],
            marker_color=[PALETTE["day"], PALETTE["night"], PALETTE["accent_cyan"], PALETTE["text_muted"]][: len(seg_df)],
            text=[f"{int(n):,}<br>({100 * n / len(cust_df):.1f}%)" for n in seg_df["customers"]],
            textposition="outside",
        )
    )
    fig_seg.update_layout(yaxis_title="Customers")
    apply_plotly_theme(fig_seg, title="Post-Launch Customer Channel Segments", height=350, show_legend=False)
    st.plotly_chart(fig_seg, use_container_width=True)

with s_col2:
    night_only_u = cust_df[cust_df["post_night_orders"] >= 1]
    freq_counts = (
        night_only_u["post_night_orders"]
        .clip(upper=10)
        .astype(int)
        .value_counts()
        .sort_index()
    )
    labels = [f"{k}+" if k == 10 else str(k) for k in freq_counts.index]
    fig_fr = go.Figure(
        go.Bar(
            x=labels,
            y=freq_counts.values,
            marker_color=PALETTE["accent_violet"],
            text=[f"{int(v):,}" for v in freq_counts.values],
            textposition="outside",
        )
    )
    fig_fr.update_layout(xaxis_title="Night Orders per Customer (Weeks 9–16)", yaxis_title="Customers")
    apply_plotly_theme(fig_fr, title="Night Order Frequency Distribution (Among Night Buyers)", height=350, show_legend=False)
    st.plotly_chart(fig_fr, use_container_width=True)

# --------------------------------------------------------------------------
# Weekly Night Cohort Retention Heatmap
# --------------------------------------------------------------------------
st.markdown("<div class='qb-section-title'>Night Owl Weekly Cohort Retention Matrix (Weeks 9–16)</div>", unsafe_allow_html=True)

z_vals = cohort_ret.to_numpy(dtype=float, copy=True)
# Mask upper-right triangle (weeks not yet elapsed) as NaN so heatmap stays honest
for r_idx in range(z_vals.shape[0]):
    for c_idx in range(z_vals.shape[1]):
        if r_idx + c_idx >= z_vals.shape[0]:
            z_vals[r_idx, c_idx] = np.nan

text_vals = [
    ["" if np.isnan(val) else f"{val:.1f}%" for val in row]
    for row in z_vals
]

fig_coh = go.Figure(
    go.Heatmap(
        z=z_vals,
        x=cohort_ret.columns.tolist(),
        y=cohort_ret.index.tolist(),
        text=text_vals,
        texttemplate="%{text}",
        textfont=dict(size=11, color="#F5F5F5"),
        colorscale=[
            [0.0, "#0A0A0A"],
            [0.25, "#2E1065"],
            [0.60, "#8B5CF6"],
            [1.0, "#06B6D4"],
        ],
        zmin=0,
        zmax=100,
        hovertemplate="Cohort %{y}<br>%{x}: %{z:.1f}% retained<extra></extra>",
        colorbar=dict(title="Retention %", ticksuffix="%"),
    )
)
fig_coh.update_yaxes(autorange="reversed")
apply_plotly_theme(fig_coh, title="Percentage of Night Cohort Returning in Subsequent Weeks", height=380, show_legend=False)
st.plotly_chart(fig_coh, use_container_width=True)
