"""Page 1: Executive Overview — CFO Command Center for Zippto Night Owl."""

from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.config import CANONICAL_CITIES, PALETTE
from src.customer_analysis import build_customer_summary, compute_customer_kpis
from src.experiment_analysis import compute_weekly_novelty_effect
from src.unit_economics import (
    compute_pnl_summary,
    pnl_by_city,
    pnl_by_period,
    pnl_by_week,
)
from src.ui_components import (
    apply_plotly_theme,
    format_inr,
    get_app_state,
    render_finding_card,
    render_kpi_row,
    render_page_header,
)

state = get_app_state()
bundle = state["bundle"]
delivered = bundle["orders_delivered"]
grid = bundle["store_night_grid"]
customers = bundle["customers"]
exp = bundle["experiment_assignment"]

render_page_header(
    eyebrow="QuettaBIT · Executive Command Center",
    title="Zippto Business Performance & Night Owl Readout",
    subtitle=(
        "Verified unit economics, operational reliability, and strategic decision signals "
        "across 16 weeks of cleaned Zippto delivery data (Night Owl launched 28 Sep 2026 IST)."
    ),
)

# Compact top filter strip
f_col1, f_col2, f_col3 = st.columns([2.2, 1.8, 1.2])
with f_col1:
    selected_cities = st.multiselect(
        "City Scope",
        options=CANONICAL_CITIES,
        default=CANONICAL_CITIES,
        key="exec_cities",
    )
with f_col2:
    window_mode = st.radio(
        "Analysis Window",
        options=["Since Launch (Weeks 9–16)", "All 16 Weeks (W1–W16)"],
        horizontal=True,
        key="exec_window",
    )
with f_col3:
    period_scope = st.selectbox(
        "Segment Focus",
        options=["All Orders", "Night Only (00:00–04:00 IST)", "Day Only (06:00–24:00 IST)"],
        key="exec_period",
    )

if not selected_cities:
    st.warning("Select at least one city to display metrics.")
    st.stop()

since_launch_only = window_mode.startswith("Since Launch")

df_f = delivered[delivered["city"].isin(selected_cities)]
grid_f = grid[grid["city"].isin(selected_cities)]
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

pnl_view = compute_pnl_summary(df_view, store_cost_view)
cust_df = build_customer_summary(delivered, customers, cities=selected_cities)
cust_kpis = compute_customer_kpis(cust_df)

# Repeat rate corresponding to selected segment
if period_scope.startswith("Night"):
    repeat_label = "Night Repeat Rate"
    repeat_val = f"{cust_kpis['night_repeat_rate_pct']:.1f}%"
    repeat_delta = f"{cust_kpis['night_repeat_users']:,} / {cust_kpis['night_users']:,} night buyers"
elif period_scope.startswith("Day"):
    repeat_label = "Day Repeat Rate"
    repeat_val = f"{cust_kpis['day_repeat_rate_pct']:.1f}%"
    repeat_delta = f"Avg {cust_kpis['avg_day_orders_per_day_user']:.2f} day orders/buyer"
else:
    repeat_label = "Repeat Customer Rate"
    repeat_val = f"{cust_kpis['overall_repeat_rate_pct']:.1f}%"
    repeat_delta = f"Night repeat: {cust_kpis['night_repeat_rate_pct']:.1f}%"

# Primary KPI Strip (2 clean rows of 4 + 3 cards for optimal readability)
render_kpi_row(
    [
        {
            "label": "Delivered Orders",
            "value": f"{pnl_view['orders']:,}",
            "delta": f"{window_mode.split('(')[0].strip()} · {len(selected_cities)} cities",
            "tone": "neu",
        },
        {
            "label": "Net GMV (After Refunds)",
            "value": format_inr(pnl_view["net_gmv_after_refund"], compact=True),
            "delta": f"Gross {format_inr(pnl_view['gmv'], compact=True)} · Refund {pnl_view['refund_rate_pct']:.2f}%",
            "tone": "neu",
        },
        {
            "label": "Average Order Value",
            "value": format_inr(pnl_view["aov"], decimals=2),
            "delta": f"Net Rev {format_inr(pnl_view['net_revenue_per_order'], decimals=2)}/order",
            "tone": "neu",
        },
        {
            "label": "Total Contribution Margin",
            "value": format_inr(pnl_view["contribution_margin"], compact=True),
            "delta": f"{pnl_view['cm_pct_of_net_revenue']:.1f}% of Net Revenue",
            "tone": "pos" if pnl_view["contribution_margin"] >= 0 else "neg",
        },
    ]
)

st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)

render_kpi_row(
    [
        {
            "label": "Contribution Margin / Order",
            "value": format_inr(pnl_view["cm_per_order"], decimals=2),
            "delta": f"Pre-store: {format_inr(pnl_view['cm_before_store_per_order'], decimals=2)}/order",
            "tone": "pos" if pnl_view["cm_per_order"] >= 0 else "neg",
        },
        {
            "label": "On-Time Delivery %",
            "value": f"{pnl_view['on_time_pct']:.2f}%",
            "delta": "Delivered within SLA (10m Day / 15m Night)",
            "tone": "pos" if pnl_view["on_time_pct"] >= 75 else "neu",
        },
        {
            "label": repeat_label,
            "value": repeat_val,
            "delta": repeat_delta,
            "tone": "pos",
        },
    ]
)

# --------------------------------------------------------------------------
# Three Automatically Calculated Executive Findings (post-launch verified)
# --------------------------------------------------------------------------
st.markdown("<div class='qb-section-title'>Key Automated Findings (Post-Launch Verified)</div>", unsafe_allow_html=True)

period_tbl = pnl_by_period(delivered, grid, since_launch_only=True, cities=selected_cities).set_index("period_type")
city_night_tbl = pnl_by_city(delivered, grid, period_filter="Night", since_launch_only=True)
city_night_sel = city_night_tbl[city_night_tbl["city"].isin(selected_cities)]
novelty_res = compute_weekly_novelty_effect(delivered, exp, customers, cities=selected_cities)
wk_nov = novelty_res["weekly_table"]

night_cm_ord = float(period_tbl.loc["Night", "cm_per_order"])
night_var_cm = float(period_tbl.loc["Night", "cm_before_store_per_order"])
night_store_ord = float(period_tbl.loc["Night", "night_store_cost_per_order"])
night_cm_tot = float(period_tbl.loc["Night", "contribution_margin"])
day_cm_ord = float(period_tbl.loc["Day", "cm_per_order"])

worst_city = city_night_sel.iloc[0]
best_city = city_night_sel.iloc[-1]
w9_lift = float(wk_nov.iloc[0]["lift_pct"])
w16_lift = float(wk_nov.iloc[-1]["lift_pct"])

c1, c2, c3 = st.columns(3)
with c1:
    render_finding_card(
        tag="Finding 01 · Unit Economics",
        title=f"Night loses {format_inr(night_cm_ord, 2)}/order—driven by fixed store cost, not variable ops",
        body=(
            f"Every night order contributes +{format_inr(night_var_cm, 2)} before store overhead, "
            f"meaning delivery operations cover rider (₹58) and packaging (₹7) costs. "
            f"Losses stem from spreading fixed night store costs ({format_inr(night_store_ord, 2)}/order) "
            f"across insufficient volume while waiving ₹25 delivery fees on 54% of night orders."
        ),
        evidence=(
            f"Night CM {format_inr(night_cm_tot, compact=True)} ({format_inr(night_cm_ord, 2)}/ord) vs "
            f"Day +{format_inr(day_cm_ord, 2)}/ord."
        ),
        variant="neg",
    )
with c2:
    render_finding_card(
        tag="Finding 02 · City Dispersion",
        title=f"{worst_city['city']} ({format_inr(worst_city['cm_per_order'], 2)}/ord) drags down near-breakeven hubs",
        body=(
            f"Night economics split sharply by density. {best_city['city']} averages "
            f"{best_city['orders_per_store_night']:.1f} orders/store-night ({format_inr(best_city['cm_per_order'], 2)}/order), "
            f"whereas {worst_city['city']} averages only {worst_city['orders_per_store_night']:.1f} orders/store-night, "
            f"inflating store cost to {format_inr(worst_city['night_store_cost_per_order'], 2)}/order."
        ),
        evidence=(
            f"Restructuring low-density hubs beats shutting down night ops across all cities."
        ),
        variant="warn",
    )
with c3:
    render_finding_card(
        tag="Finding 03 · Experiment Decay",
        title=f"Free-delivery lift decayed from {w9_lift:+.1f}% (W09) to {w16_lift:+.1f}% (W16)",
        body=(
            "The free-delivery promotion produced an initial novelty surge that fully evaporated within 8 weeks "
            "(trend slope "
            f"{novelty_res['decay_slope_pp_per_week']:.2f} pp/week, p = {novelty_res['decay_p_value']:.4f}), "
            "while costing ₹25 in waived fee revenue on every treatment night order with zero daytime halo."
        ),
        evidence=(
            "Immediate recommendation: terminate free delivery and reinstate the ₹25 night fee."
        ),
        variant="cyan",
    )

# --------------------------------------------------------------------------
# Core Executive Charts (Clean 2x2 Grid)
# --------------------------------------------------------------------------
st.markdown("<div class='qb-section-title'>Performance Diagnostics</div>", unsafe_allow_html=True)

row1_l, row1_r = st.columns(2)

with row1_l:
    # Chart 1: Night vs Day Per-Order Unit Economics
    categories = ["Net Revenue", "Rider Cost", "Packaging", "Night Store Cost", "Contribution Margin"]
    day_vals = [
        float(period_tbl.loc["Day", "net_revenue_per_order"]),
        -float(period_tbl.loc["Day", "rider_cost_per_order"]),
        -float(period_tbl.loc["Day", "packaging_cost_per_order"]),
        0.0,
        float(period_tbl.loc["Day", "cm_per_order"]),
    ]
    night_vals = [
        float(period_tbl.loc["Night", "net_revenue_per_order"]),
        -float(period_tbl.loc["Night", "rider_cost_per_order"]),
        -float(period_tbl.loc["Night", "packaging_cost_per_order"]),
        -float(period_tbl.loc["Night", "night_store_cost_per_order"]),
        float(period_tbl.loc["Night", "cm_per_order"]),
    ]
    fig1 = go.Figure()
    fig1.add_trace(
        go.Bar(
            name="Day Orders",
            x=categories,
            y=day_vals,
            marker_color=PALETTE["day"],
            text=[f"₹{v:+.1f}" for v in day_vals],
            textposition="outside",
            textfont=dict(size=10),
        )
    )
    fig1.add_trace(
        go.Bar(
            name="Night Orders",
            x=categories,
            y=night_vals,
            marker_color=PALETTE["night"],
            text=[f"₹{v:+.1f}" for v in night_vals],
            textposition="outside",
            textfont=dict(size=10),
        )
    )
    fig1.update_layout(barmode="group", yaxis_title="₹ per Order")
    apply_plotly_theme(fig1, title="Per-Order Unit Economics: Day vs Night (Since Launch)", height=370)
    st.plotly_chart(fig1, use_container_width=True)

with row1_r:
    # Chart 2: Weekly Net Revenue & Contribution Margin Trend (Weeks 1-16)
    wk_all = pnl_by_week(delivered, grid, period_filter="All", since_launch_only=False, cities=selected_cities)
    fig2 = make_subplots(specs=[[{"secondary_y": True}]])
    fig2.add_trace(
        go.Bar(
            x=wk_all["week_label"],
            y=wk_all["net_revenue"] / 1e6,
            name="Net Revenue (₹M)",
            marker_color="rgba(139, 92, 246, 0.32)",
            marker_line_color=PALETTE["accent_violet"],
            marker_line_width=1,
        ),
        secondary_y=False,
    )
    fig2.add_trace(
        go.Scatter(
            x=wk_all["week_label"],
            y=wk_all["contribution_margin"] / 1e6,
            name="Contribution Margin (₹M)",
            mode="lines+markers",
            line=dict(color=PALETTE["accent_cyan"], width=2.5),
            marker=dict(size=6),
        ),
        secondary_y=False,
    )
    fig2.add_shape(
        type="line",
        x0="W09",
        x1="W09",
        y0=0,
        y1=1,
        yref="paper",
        line=dict(color=PALETTE["accent_violet"], width=1.8, dash="dot"),
    )
    fig2.add_annotation(
        x="W09",
        y=0.98,
        yref="paper",
        text="Night Launch (W09)",
        showarrow=False,
        xanchor="left",
        xshift=6,
        font=dict(color=PALETTE["accent_violet"], size=11),
    )
    fig2.update_yaxes(title_text="₹ Millions", secondary_y=False)
    apply_plotly_theme(fig2, title="Weekly Net Revenue & Contribution Margin (16 Weeks)", height=370)
    st.plotly_chart(fig2, use_container_width=True)

row2_l, row2_r = st.columns(2)

with row2_l:
    # Chart 3: City Performance — Net GMV (Since Launch) & Night CM/Order
    city_all_post = pnl_by_city(delivered, grid, period_filter="All", since_launch_only=True)
    city_all_post = city_all_post[city_all_post["city"].isin(selected_cities)].merge(
        city_night_sel[["city", "cm_per_order"]].rename(columns={"cm_per_order": "night_cm_per_order"}),
        on="city",
        how="left",
    ).sort_values("net_gmv_after_refund", ascending=False)

    fig3 = make_subplots(specs=[[{"secondary_y": True}]])
    fig3.add_trace(
        go.Bar(
            x=city_all_post["city"],
            y=city_all_post["net_gmv_after_refund"] / 1e6,
            name="Post-Launch Net GMV (₹M)",
            marker_color=PALETTE["accent_indigo"],
            text=[f"₹{v / 1e6:.1f}M" for v in city_all_post["net_gmv_after_refund"]],
            textposition="outside",
        ),
        secondary_y=False,
    )
    fig3.add_trace(
        go.Scatter(
            x=city_all_post["city"],
            y=city_all_post["night_cm_per_order"],
            name="Night CM / Order (₹)",
            mode="lines+markers+text",
            line=dict(color=PALETTE["negative"], width=2.5),
            marker=dict(size=9),
            text=[f"₹{v:.1f}" for v in city_all_post["night_cm_per_order"]],
            textposition="bottom center",
            textfont=dict(color=PALETTE["text_primary"], size=11),
        ),
        secondary_y=True,
    )
    fig3.update_yaxes(title_text="Net GMV (₹M)", secondary_y=False)
    fig3.update_yaxes(title_text="Night CM / Order (₹)", secondary_y=True, showgrid=False)
    apply_plotly_theme(fig3, title="City Scale (Net GMV) vs Night Profitability (Since Launch)", height=360)
    st.plotly_chart(fig3, use_container_width=True)

with row2_r:
    # Chart 4: Hourly Demand Profile (Post-Launch IST)
    post_f = delivered[delivered["since_launch"] & delivered["city"].isin(selected_cities)]
    hr = (
        post_f.groupby("hour_ist", as_index=False)
        .agg(orders=("order_id", "count"))
        .set_index("hour_ist")
        .reindex(range(24), fill_value=0)
        .reset_index()
    )
    colors_hr = [
        PALETTE["night"] if h in (0, 1, 2, 3) else PALETTE["day"]
        for h in hr["hour_ist"]
    ]
    fig4 = go.Figure(
        go.Bar(
            x=[f"{h:02d}:00" for h in hr["hour_ist"]],
            y=hr["orders"],
            marker_color=colors_hr,
            hovertemplate="Hour %{x} IST<br>Orders: %{y:,}<extra></extra>",
        )
    )
    fig4.add_vrect(
        x0=-0.5,
        x1=3.5,
        fillcolor="rgba(139, 92, 246, 0.12)",
        line_width=0,
        annotation_text="Night Owl (00:00–04:00 IST)",
        annotation_position="top left",
        annotation_font=dict(color=PALETTE["accent_violet"], size=11),
    )
    fig4.update_layout(yaxis_title="Delivered Orders (W09–W16)", xaxis_title="Hour of Day (IST)")
    apply_plotly_theme(fig4, title="Hourly Order Demand Profile (Since Launch, IST)", height=360, show_legend=False)
    st.plotly_chart(fig4, use_container_width=True)

# Executive Recommendation Callout
st.markdown(
    """
    <div class="qb-finding pos" style="margin-top: 0.75rem;">
        <div class="qb-finding-tag">CFO Strategic Recommendation · Do Not Shut Down — Restructure</div>
        <div class="qb-finding-title">End Free Delivery immediately, retain 4 night hubs in Bengaluru &amp; Mumbai, and consolidate Hyderabad &amp; Gurugram to 2 hub stores (or 00:00–02:00 IST)</div>
        <div class="qb-finding-body">
            Ending the free-delivery promotion alone flips <strong>Bengaluru</strong> to positive contribution margin (+₹72.6k projected over 8 weeks at control volume)
            and brings <strong>Mumbai</strong> to near-breakeven (-₹9.1k). Combining the ₹25 delivery fee restoration with 4→2 hub consolidation in
            <strong>Gurugram</strong> and <strong>Hyderabad</strong> shifts aggregate Night Owl from <strong>-₹631.5k loss</strong> into positive standalone profitability.
            Explore exact sensitivities in <em>Profitability Intelligence</em> and <em>Forecast &amp; Scenario Lab</em>.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)
