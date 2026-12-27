"""Page 1: Executive Overview — Streamlit-Native Staged & @st.fragment Dashboard."""

from __future__ import annotations

import time

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.cached_queries import (
    cached_customer_kpis,
    cached_exec_kpis,
    cached_hourly_demand,
    cached_pnl_by_city,
    cached_pnl_by_period,
    cached_pnl_by_week,
    cached_weekly_novelty,
)
from src.config import CANONICAL_CITIES, HOUR_BANDS, PALETTE
from src.ui_components import (
    apply_plotly_theme,
    format_inr,
    record_runtime_metric,
    render_finding_card,
    render_kpi_row,
    render_page_header,
)

# Stage 1: Paint page title immediately (zero blocking!)
render_page_header(
    eyebrow="QuettaBIT · Executive Command Center",
    title="Zippto Business Performance & Night Owl Readout",
    subtitle=(
        "Verified unit economics, operational reliability, and strategic decision signals "
        "across 16 weeks of cleaned Zippto delivery data (Night Owl launched 28 Sep 2026 IST)."
    ),
)


@st.fragment
def _render_executive_dashboard() -> None:
    """Isolated fragment so filter changes rerun only Executive Overview in milliseconds."""
    t_frag = time.perf_counter()

    # Interactive filter bar (City, Window, Segment, Week Range, Hour Band, Experiment Group)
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
            options=["All Orders", "Night Only (00:00–04:00 IST)", "Day Only (04:00–24:00 IST)"],
            key="exec_period",
        )

    all_hour_band_labels = [label for label, _ in HOUR_BANDS]
    since_launch_only = window_mode.startswith("Since Launch")
    min_wk = 9 if since_launch_only else 1

    f2_col1, f2_col2, f2_col3 = st.columns([1.4, 2.4, 1.4])
    with f2_col1:
        exec_wk_range = st.slider(
            "Week Range",
            min_value=min_wk,
            max_value=16,
            value=(min_wk, 16),
            key=f"exec_wks_{min_wk}",
        )
    with f2_col2:
        selected_hour_bands = st.multiselect(
            "Hour Band Filter (Optional)",
            options=all_hour_band_labels,
            default=[],
            placeholder="All Hour Bands",
            key="exec_hour_bands",
        )
    with f2_col3:
        exp_filter = st.selectbox(
            "Experiment Group",
            options=["All Users", "free_delivery", "control"],
            key="exec_exp_group",
        )

    if not selected_cities:
        st.warning("Select at least one city to display metrics.")
        return

    cities_key = tuple(sorted(selected_cities))
    weeks_key = tuple(range(exec_wk_range[0], exec_wk_range[1] + 1))
    hb_key = tuple(sorted(selected_hour_bands)) if selected_hour_bands else None
    exp_key = (exp_filter,) if exp_filter != "All Users" else None

    # Stage 2–4: Load & display verified KPI cards immediately
    t_kpi = time.perf_counter()
    try:
        with st.spinner("Preparing financial metrics..."):
            pnl_view = cached_exec_kpis(
                cities_key,
                since_launch_only,
                period_scope,
                weeks=weeks_key,
                hour_bands=hb_key,
                experiment_groups=exp_key,
            )
            cust_kpis = cached_customer_kpis(cities_key)
    except Exception as exc:
        st.error(f"Unable to load competition dataset: {exc}")
        return
    record_runtime_metric("Executive KPIs", (time.perf_counter() - t_kpi) * 1000.0, f"{len(selected_cities)} cities")

    if hb_key is not None or exp_key is not None or exec_wk_range != (min_wk, 16):
        repeat_label = "Repeat Customer Rate (Filtered)"
        repeat_val = f"{pnl_view['slice_repeat_rate_pct']:.1f}%"
        repeat_delta = f"{pnl_view['slice_active_customers']:,} active customers in slice"
    elif period_scope.startswith("Night"):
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

    # Stage 5: Three Automated Executive Findings (concise Finding / Reason / Impact / Action)
    st.markdown("<div class='qb-section-title'>Key Automated Findings (Post-Launch Verified)</div>", unsafe_allow_html=True)
    period_tbl_all = cached_pnl_by_period(cities_key, since_launch_only=True).set_index("period_type")
    period_tbl = cached_pnl_by_period(
        cities_key,
        since_launch_only=since_launch_only,
        weeks=weeks_key,
        hour_bands=hb_key,
        experiment_groups=exp_key,
    ).set_index("period_type")
    city_night_tbl = cached_pnl_by_city(period_filter="Night", since_launch_only=True)
    city_night_sel = city_night_tbl[city_night_tbl["city"].isin(selected_cities)]
    novelty_res = cached_weekly_novelty(cities_key)
    wk_nov = novelty_res["weekly_table"]

    night_cm_ord = float(period_tbl_all.loc["Night", "cm_per_order"])
    night_var_cm = float(period_tbl_all.loc["Night", "cm_before_store_per_order"])
    night_store_ord = float(period_tbl_all.loc["Night", "night_store_cost_per_order"])
    night_cm_tot = float(period_tbl_all.loc["Night", "contribution_margin"])
    day_cm_ord = float(period_tbl_all.loc["Day", "cm_per_order"])
    worst_city = city_night_sel.iloc[0]
    best_city = city_night_sel.iloc[-1]
    w9_lift = float(wk_nov.iloc[0]["lift_pct"])
    w16_lift = float(wk_nov.iloc[-1]["lift_pct"])

    c1, c2, c3 = st.columns(3)
    with c1:
        render_finding_card(
            tag="Finding 01 · Unit Economics",
            title=f"Night loses {format_inr(night_cm_ord, 2)}/order",
            body=(
                f"<strong>Reason:</strong> Fixed store cost ({format_inr(night_store_ord, 2)}/ord) exceeds positive variable CM (+{format_inr(night_var_cm, 2)}/ord).<br/>"
                f"<strong>Impact:</strong> {format_inr(night_cm_tot, compact=True)} 8-week loss vs Day +{format_inr(day_cm_ord, 2)}/ord.<br/>"
                "<strong>Action:</strong> Cut fixed store overhead and restore the ₹25 delivery fee."
            ),
            evidence=f"Variable CM +{format_inr(night_var_cm, 2)}/ord · Store Cost −{format_inr(night_store_ord, 2)}/ord.",
            variant="neg",
        )
    with c2:
        render_finding_card(
            tag="Finding 02 · City Dispersion",
            title=f"{worst_city['city']} loses {format_inr(worst_city['cm_per_order'], 2)}/night order",
            body=(
                f"<strong>Reason:</strong> Low density ({worst_city['orders_per_store_night']:.1f} ord/store-night vs {best_city['city']} {best_city['orders_per_store_night']:.1f}).<br/>"
                f"<strong>Impact:</strong> Hyderabad &amp; Gurugram drive 83.8% of total night losses.<br/>"
                "<strong>Action:</strong> Consolidate low-density hubs (4 → 2 stores) instead of full shutdown."
            ),
            evidence=f"{best_city['city']} ({format_inr(best_city['cm_per_order'], 2)}/ord) is already profitable in Control.",
            variant="warn",
        )
    with c3:
        render_finding_card(
            tag="Finding 03 · Experiment Decay",
            title=f"Free-delivery lift decayed to {w16_lift:+.2f}% by W16",
            body=(
                f"<strong>Reason:</strong> Initial W09 novelty ({w9_lift:+.1f}%) faded at {novelty_res['decay_slope_pp_per_week']:.2f} pp/wk (p = {novelty_res['decay_p_value']:.4f}).<br/>"
                "<strong>Impact:</strong> Waiving ₹25/order destroyed ₹12.48/user in variable CM with null conversion lift.<br/>"
                "<strong>Action:</strong> End Free Delivery immediately across all cities."
            ),
            evidence="Cumulative +14.85% lift masks zero sustained Week 16 effect.",
            variant="cyan",
        )

    # Stage 6: Core Visualisations (all 4 charts dynamically respect City, Week, Hour Band & Experiment filters)
    st.markdown("<div class='qb-section-title'>Performance Diagnostics</div>", unsafe_allow_html=True)
    t_ch = time.perf_counter()

    if pnl_view["orders"] == 0:
        st.info("No delivered orders match the active filter combination (e.g., 04:00–06:00 IST has zero orders). Broaden filters to inspect charts.")
        return

    row1_l, row1_r = st.columns(2)

    with row1_l:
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
        if int(period_tbl.loc["Day", "orders"]) > 0:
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
        if int(period_tbl.loc["Night", "orders"]) > 0:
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
        apply_plotly_theme(fig1, title="Per-Order Unit Economics: Day vs Night (Filtered)", height=370)
        st.plotly_chart(fig1, use_container_width=True)

    with row1_r:
        wk_period_arg = "Night" if period_scope.startswith("Night") else ("Day" if period_scope.startswith("Day") else "All")
        wk_all = cached_pnl_by_week(
            cities_key,
            period_filter=wk_period_arg,
            since_launch_only=since_launch_only,
            weeks=weeks_key,
            hour_bands=hb_key,
            experiment_groups=exp_key,
        )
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
        if "W09" in wk_all["week_label"].values and len(wk_all) > 1 and not since_launch_only:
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
        apply_plotly_theme(fig2, title=f"Weekly Net Revenue & Contribution Margin (W{exec_wk_range[0]:02d}–W{exec_wk_range[1]:02d})", height=370)
        st.plotly_chart(fig2, use_container_width=True)

    row2_l, row2_r = st.columns(2)

    with row2_l:
        city_all_post = cached_pnl_by_city(
            period_filter=wk_period_arg,
            since_launch_only=since_launch_only,
            weeks=weeks_key,
            hour_bands=hb_key,
            experiment_groups=exp_key,
        )
        city_night_filt = cached_pnl_by_city(
            period_filter="Night",
            since_launch_only=since_launch_only,
            weeks=weeks_key,
            hour_bands=hb_key,
            experiment_groups=exp_key,
        )
        city_all_post = (
            city_all_post[city_all_post["city"].isin(selected_cities)]
            .merge(
                city_night_filt[["city", "cm_per_order"]].rename(
                    columns={"cm_per_order": "night_cm_per_order"}
                ),
                on="city",
                how="left",
            )
            .sort_values("net_gmv_after_refund", ascending=False)
        )
        fig3 = make_subplots(specs=[[{"secondary_y": True}]])
        fig3.add_trace(
            go.Bar(
                x=city_all_post["city"],
                y=city_all_post["net_gmv_after_refund"] / 1e6,
                name="Net GMV (₹M)",
                marker_color=PALETTE["accent_violet"],
                text=[f"₹{v / 1e6:.2f}M" for v in city_all_post["net_gmv_after_refund"]],
                textposition="outside",
            ),
            secondary_y=False,
        )
        if city_all_post["night_cm_per_order"].notna().any():
            fig3.add_trace(
                go.Scatter(
                    x=city_all_post["city"],
                    y=city_all_post["night_cm_per_order"],
                    name="Night CM / Order (₹)",
                    mode="lines+markers+text",
                    line=dict(color=PALETTE["negative"], width=2.5),
                    marker=dict(size=9),
                    text=[f"₹{v:.1f}" if pd.notna(v) else "" for v in city_all_post["night_cm_per_order"]],
                    textposition="bottom center",
                    textfont=dict(color=PALETTE["text_primary"], size=11),
                ),
                secondary_y=True,
            )
        fig3.update_yaxes(title_text="Net GMV (₹M)", secondary_y=False)
        fig3.update_yaxes(title_text="Night CM / Order (₹)", secondary_y=True, showgrid=False)
        apply_plotly_theme(fig3, title="City Scale (Net GMV) vs Night Profitability (Filtered)", height=360)
        st.plotly_chart(fig3, use_container_width=True)

    with row2_r:
        hr = cached_hourly_demand(
            cities_key,
            since_launch_only=since_launch_only,
            weeks=weeks_key,
            hour_bands=hb_key,
            experiment_groups=exp_key,
        )
        colors_hr = [PALETTE["night"] if h in (0, 1, 2, 3) else PALETTE["day"] for h in hr["hour_ist"]]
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
        fig4.update_layout(yaxis_title="Delivered Orders", xaxis_title="Hour of Day (IST · Day = 04:00–24:00)")
        apply_plotly_theme(fig4, title="Hourly Order Demand Profile (Filtered, IST)", height=360, show_legend=False)
        st.plotly_chart(fig4, use_container_width=True)

    record_runtime_metric("Executive Charts (4)", (time.perf_counter() - t_ch) * 1000.0, "Plotly render")
    record_runtime_metric("Executive Fragment Total", (time.perf_counter() - t_frag) * 1000.0, window_mode)


_render_executive_dashboard()

st.markdown(
    """
    <div class="qb-finding pos" style="margin-top: 0.75rem;">
        <div class="qb-finding-tag">CFO Decision · Restructure, Do Not Shut Down</div>
        <div class="qb-finding-title">End Free Delivery + Consolidate Hyderabad &amp; Gurugram (4 → 2 Hubs)</div>
        <div class="qb-finding-body">
            <strong>Finding:</strong> Ending Free Delivery (−7% vol) turns Bengaluru positive (+₹71.5k, +₹7.63/ord) and Mumbai breakeven (−₹0.06/ord).<br/>
            <strong>Impact:</strong> Adding 4→2 hub consolidation in Hyderabad &amp; Gurugram (80% retention) flips Night Owl from −₹631.5k to <strong>+₹90.5k (+₹3.44/ord)</strong>.<br/>
            <strong>Action:</strong> Reinstate ₹25 fee in Week 17; pilot 2-hub routing in Hyderabad before rolling out to Gurugram.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)
