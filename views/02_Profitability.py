"""Page 2: Profitability Intelligence — Cached, Tabbed & Progressive Unit Economics."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.cached_queries import (
    cached_pnl_by_city,
    cached_pnl_by_experiment_group,
    cached_pnl_by_hour_band,
    cached_pnl_by_period,
    cached_pnl_by_store,
    cached_pnl_by_week,
)
from src.config import CANONICAL_CITIES, PALETTE
from src.ui_components import (
    apply_plotly_theme,
    format_inr,
    get_app_state,
    render_kpi_row,
    render_page_header,
)

# 1. Render header & filters immediately
render_page_header(
    eyebrow="Profitability Intelligence · Unit Economics",
    title="Contribution Margin Build-Up & Loss-Driver Diagnostics",
    subtitle=(
        "Full 10-step P&L reconciliation using Zippto's official cost sheet (22% gross margin on net GMV, "
        "₹7 packaging, hourly rider cost, and ₹2,300/store-night across all 896 night-enabled store-nights)."
    ),
)

fc1, fc2, fc3 = st.columns([2.2, 1.5, 1.5])
with fc1:
    sel_cities = st.multiselect(
        "Filter Cities", options=CANONICAL_CITIES, default=CANONICAL_CITIES, key="prof_cities"
    )
with fc2:
    wk_range = st.slider(
        "Post-Launch Week Range", min_value=9, max_value=16, value=(9, 16), key="prof_weeks"
    )
with fc3:
    alloc_mode = st.selectbox(
        "Hourly Store-Cost Allocation",
        options=["equal_hour", "proportional"],
        format_func=lambda x: (
            "Equal per Operating Hour (₹575/store-hr)"
            if x == "equal_hour"
            else "Proportional to Order Volume"
        ),
        key="prof_alloc",
    )

if not sel_cities:
    st.warning("Please select at least one city.")
    st.stop()

cities_key = tuple(sorted(sel_cities))
weeks_key = tuple(range(wk_range[0], wk_range[1] + 1))

# 2. Primary KPIs first (cached)
with st.spinner("Preparing profitability analysis..."):
    period_df = cached_pnl_by_period(cities_key, since_launch_only=True, weeks=weeks_key).set_index("period_type")
    night_row = period_df.loc["Night"]
    day_row = period_df.loc["Day"]

render_kpi_row(
    [
        {
            "label": "Night Contribution Margin",
            "value": format_inr(night_row["contribution_margin"], compact=True),
            "delta": f"{format_inr(night_row['cm_per_order'], 2)} / night order",
            "tone": "pos" if night_row["contribution_margin"] >= 0 else "neg",
        },
        {
            "label": "Night Variable CM (Pre-Store)",
            "value": format_inr(night_row["cm_before_store"], compact=True),
            "delta": f"+{format_inr(night_row['cm_before_store_per_order'], 2)} / order (Positive!)",
            "tone": "pos",
        },
        {
            "label": "Fixed Night Store Liability",
            "value": format_inr(night_row["night_store_cost"], compact=True),
            "delta": f"{format_inr(night_row['night_store_cost_per_order'], 2)} / night order",
            "tone": "neg",
        },
        {
            "label": "Day Contribution Margin",
            "value": format_inr(day_row["contribution_margin"], compact=True),
            "delta": f"+{format_inr(day_row['cm_per_order'], 2)} / day order",
            "tone": "pos",
        },
    ]
)

st.markdown(
    f"""
    <div class="qb-finding neg" style="margin-top: 0.9rem;">
        <div class="qb-finding-tag">Direct Answer · Are Night Orders Profitable?</div>
        <div class="qb-finding-title">In aggregate, NO ({format_inr(night_row['cm_per_order'], 2)}/order) — yet variable unit economics are positive (+{format_inr(night_row['cm_before_store_per_order'], 2)}/order)</div>
        <div class="qb-finding-body">
            Night orders are dragged below breakeven by three compounding factors: (1) <strong>Fixed store overhead</strong>
            ({format_inr(night_row['night_store_cost_per_order'], 2)}/order across 16 stores, peaking at ₹101.80/order in Hyderabad),
            (2) <strong>Elevated night rider payout</strong> (₹58 vs ₹34.81 daytime average), and
            (3) <strong>Waived ₹25 delivery fee</strong> on 53.7% of night orders during the Free-Delivery experiment (plus ₹100 smaller basket AOV).
            Crucially, <strong>Control-group orders in Bengaluru (+₹10.67/ord) and Mumbai (+₹4.52/ord) are already contribution-positive</strong>.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# 3. Above-the-fold: 10-Step P&L Waterfall & Table
st.markdown("<div class='qb-section-title'>10-Step Unit Economics Build-Up (Night vs Day)</div>", unsafe_allow_html=True)

w_col, t_col = st.columns([1.25, 1.0])

with w_col:
    wf_labels = [
        "Goods Margin (22% Net GMV)",
        "+ Delivery Fee",
        "= Net Revenue",
        "− Rider Cost",
        "− Packaging",
        "= Variable CM",
        "− Night Store Cost",
        "= Contribution Margin",
    ]
    n_ord = max(night_row["orders"], 1)
    wf_vals = [
        night_row["gross_margin_goods"] / n_ord,
        night_row["delivery_fee"] / n_ord,
        0,
        -night_row["rider_cost"] / n_ord,
        -night_row["packaging_cost"] / n_ord,
        0,
        -night_row["night_store_cost"] / n_ord,
        0,
    ]
    wf_measures = ["relative", "relative", "total", "relative", "relative", "total", "relative", "total"]
    wf_text = [
        f"+₹{wf_vals[0]:.2f}",
        f"+₹{wf_vals[1]:.2f}",
        f"₹{night_row['net_revenue_per_order']:.2f}",
        f"-₹{night_row['rider_cost_per_order']:.2f}",
        f"-₹{night_row['packaging_cost_per_order']:.2f}",
        f"+₹{night_row['cm_before_store_per_order']:.2f}",
        f"-₹{night_row['night_store_cost_per_order']:.2f}",
        f"₹{night_row['cm_per_order']:.2f}",
    ]
    fig_wf = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=wf_measures,
            x=wf_labels,
            y=wf_vals,
            text=wf_text,
            textposition="outside",
            connector={"line": {"color": PALETTE["border_subtle"], "width": 1}},
            increasing={"marker": {"color": PALETTE["positive"]}},
            decreasing={"marker": {"color": PALETTE["negative"]}},
            totals={"marker": {"color": PALETTE["accent_violet"]}},
        )
    )
    fig_wf.update_layout(yaxis_title="₹ per Night Order")
    apply_plotly_theme(fig_wf, title="Night Order Per-Order Profit Bridge (₹/Order)", height=410, show_legend=False)
    st.plotly_chart(fig_wf, use_container_width=True)

with t_col:
    pnl_steps = [
        ("1. Gross GMV", "gmv"),
        ("2. Promo Discounts", "discount"),
        ("3. Net GMV (GMV − Discount)", "net_gmv_after_discount"),
        ("4. Gross Margin on Goods (22%)", "gross_margin_goods"),
        ("5. Delivery Fee Revenue", "delivery_fee"),
        ("6. Net Revenue", "net_revenue"),
        ("7. Rider Cost", "rider_cost"),
        ("8. Packaging Cost (₹7/ord)", "packaging_cost"),
        ("9. Night Store Fixed Cost", "night_store_cost"),
        ("10. Contribution Margin", "contribution_margin"),
    ]
    table_rows = [
        {
            "P&L Line Item": label,
            "Night Total": format_inr(float(night_row[key]), 0),
            "Night / Ord": format_inr(float(night_row[key]) / max(night_row["orders"], 1), 2),
            "Day Total": format_inr(float(day_row[key]), 0),
            "Day / Ord": format_inr(float(day_row[key]) / max(day_row["orders"], 1), 2),
        }
        for label, key in pnl_steps
    ]
    st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True, height=405)

# 4. Below-the-fold: Tabbed Deep-Dives (fast cached slices, clean organization)
st.markdown("<div class='qb-section-title'>Detailed Margin Diagnostics</div>", unsafe_allow_html=True)

tab_ch, tab_wk, tab_store = st.tabs(
    ["City & Hour-Band Margins", "Weekly & Experiment P&L", "Dark-Store Root-Cause Drill-Down"]
)

with tab_ch:
    c_left, c_right = st.columns(2)
    with c_left:
        with st.spinner("Loading city margins..."):
            city_n = cached_pnl_by_city(period_filter="Night", since_launch_only=True, weeks=weeks_key)
            city_n = city_n[city_n["city"].isin(sel_cities)].sort_values("cm_per_order")
        bar_cols = [PALETTE["positive"] if v >= 0 else PALETTE["negative"] for v in city_n["cm_per_order"]]
        fig_c = go.Figure(
            go.Bar(
                x=city_n["city"],
                y=city_n["cm_per_order"],
                marker_color=bar_cols,
                text=[
                    f"₹{v:.2f}/ord<br>({o:.1f} ord/sn)"
                    for v, o in zip(city_n["cm_per_order"], city_n["orders_per_store_night"])
                ],
                textposition="outside",
            )
        )
        fig_c.add_hline(y=0, line_color=PALETTE["text_muted"], line_dash="dash")
        fig_c.update_layout(yaxis_title="Contribution Margin per Night Order (₹)")
        apply_plotly_theme(fig_c, title="Night Contribution Margin per Order by City", height=370, show_legend=False)
        st.plotly_chart(fig_c, use_container_width=True)

    with c_right:
        with st.spinner("Loading hourly margins..."):
            hb_df = cached_pnl_by_hour_band(
                cities_key, since_launch_only=True, weeks=weeks_key, alloc_mode=alloc_mode
            )
        hb_colors = [PALETTE["positive"] if v >= 0 else PALETTE["negative"] for v in hb_df["cm_per_order"]]
        fig_hb = go.Figure(
            go.Bar(
                x=hb_df["hour_band"],
                y=hb_df["cm_per_order"],
                marker_color=hb_colors,
                text=[f"₹{v:.1f}" for v in hb_df["cm_per_order"]],
                textposition="outside",
            )
        )
        fig_hb.add_hline(y=0, line_color=PALETTE["text_muted"], line_dash="dash")
        fig_hb.update_layout(yaxis_title="CM / Order (₹)", xaxis_tickangle=-25)
        apply_plotly_theme(
            fig_hb,
            title=f"Contribution Margin per Order by Hour Band ({'Equal-Hour Split' if alloc_mode == 'equal_hour' else 'Volume-Proportional'})",
            height=370,
            show_legend=False,
        )
        st.plotly_chart(fig_hb, use_container_width=True)

with tab_wk:
    w_left, w_right = st.columns([1.3, 1.0])
    with w_left:
        wk_n = cached_pnl_by_week(cities_key, period_filter="Night", since_launch_only=True)
        wk_n = wk_n[wk_n["week_num"].isin(weeks_key)]
        fig_wk = go.Figure(
            go.Bar(
                x=wk_n["week_label"],
                y=wk_n["contribution_margin"] / 1e3,
                name="Night Total CM (₹k)",
                marker_color=PALETTE["negative"],
                text=[f"₹{v / 1e3:.1f}k" for v in wk_n["contribution_margin"]],
                textposition="outside",
            )
        )
        fig_wk.update_layout(yaxis_title="Weekly Night CM (₹ Thousands)")
        apply_plotly_theme(fig_wk, title="Weekly Night Contribution Margin Trajectory (W09–W16)", height=340, show_legend=False)
        st.plotly_chart(fig_wk, use_container_width=True)

    with w_right:
        eg_df = cached_pnl_by_experiment_group(cities_key, period_filter="Night")
        fig_eg = go.Figure()
        fig_eg.add_trace(
            go.Bar(
                name="Variable CM / Order (Pre-Store)",
                x=eg_df["experiment_group"],
                y=eg_df["cm_before_store_per_order"],
                marker_color=PALETTE["accent_cyan"],
                text=[f"+₹{v:.2f}" for v in eg_df["cm_before_store_per_order"]],
                textposition="outside",
            )
        )
        fig_eg.add_trace(
            go.Bar(
                name="Net CM / Order (After Store Cost)",
                x=eg_df["experiment_group"],
                y=eg_df["cm_per_order"],
                marker_color=PALETTE["accent_violet"],
                text=[f"₹{v:.2f}" for v in eg_df["cm_per_order"]],
                textposition="outside",
            )
        )
        fig_eg.add_hline(y=0, line_color=PALETTE["text_muted"], line_dash="dash")
        fig_eg.update_layout(barmode="group", yaxis_title="₹ per Night Order")
        apply_plotly_theme(fig_eg, title="Night Margin: Control (₹25 Fee) vs Free Delivery (₹0)", height=340)
        st.plotly_chart(fig_eg, use_container_width=True)

with tab_store:
    @st.fragment
    def _render_store_drilldown(city_opts: list[str], wk_key: tuple[int, ...]) -> None:
        drill_city = st.selectbox("Inspect City in Detail", options=city_opts, key="prof_drill_city")
        drill_key = (drill_city,)
        with st.spinner(f"Loading dark-store economics for {drill_city}..."):
            store_df = cached_pnl_by_store(drill_key, weeks=wk_key)
            eg_city = cached_pnl_by_experiment_group(drill_key, period_filter="Night").set_index("experiment_group")

        ctrl_var_cm = float(eg_city.loc["control", "cm_before_store_per_order"]) if "control" in eg_city.index else 61.8
        breakeven_ord_sn = 2300.0 / max(ctrl_var_cm, 1.0)
        actual_ord_sn = float(store_df["orders_per_store_night"].mean())

        d_col1, d_col2 = st.columns([1.15, 1.0])
        with d_col1:
            st.markdown(
                f"**{drill_city} Night Store Economics** — Average density is **{actual_ord_sn:.1f} orders/store-night** "
                f"vs breakeven threshold of **{breakeven_ord_sn:.1f} orders/store-night** at Control economics (₹25 fee, "
                f"variable CM ₹{ctrl_var_cm:.2f}/order)."
            )
            disp_store = store_df[
                ["store_id", "orders", "orders_per_store_night", "aov", "cm_before_store_per_order", "night_store_cost_per_order", "cm_per_order", "contribution_margin"]
            ].rename(
                columns={
                    "store_id": "Store",
                    "orders": "Night Orders",
                    "orders_per_store_night": "Ord / Store-Night",
                    "aov": "AOV (₹)",
                    "cm_before_store_per_order": "Var CM / Ord (₹)",
                    "night_store_cost_per_order": "Store Cost / Ord (₹)",
                    "cm_per_order": "Net CM / Ord (₹)",
                    "contribution_margin": "Total CM (₹)",
                }
            )
            st.dataframe(
                disp_store.style.format(
                    {
                        "Night Orders": "{:,.0f}",
                        "Ord / Store-Night": "{:.1f}",
                        "AOV (₹)": "₹{:,.2f}",
                        "Var CM / Ord (₹)": "₹{:,.2f}",
                        "Store Cost / Ord (₹)": "₹{:,.2f}",
                        "Net CM / Ord (₹)": "₹{:,.2f}",
                        "Total CM (₹)": "₹{:,.0f}",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

        with d_col2:
            city_hb = cached_pnl_by_hour_band(
                drill_key, since_launch_only=True, weeks=wk_key, alloc_mode="equal_hour"
            )
            city_hb_night = city_hb[city_hb["period_type"] == "Night"]
            fig_dh = go.Figure(
                go.Bar(
                    x=city_hb_night["hour_band"],
                    y=city_hb_night["cm_per_order"],
                    marker_color=[
                        PALETTE["positive"] if v >= 0 else PALETTE["negative"]
                        for v in city_hb_night["cm_per_order"]
                    ],
                    text=[
                        f"₹{v:.1f} ({int(o):,} ord)"
                        for v, o in zip(city_hb_night["cm_per_order"], city_hb_night["orders"])
                    ],
                    textposition="outside",
                )
            )
            fig_dh.add_hline(y=0, line_color=PALETTE["text_muted"], line_dash="dash")
            fig_dh.update_layout(yaxis_title="CM / Order (₹, Equal-Hour Split)")
            apply_plotly_theme(fig_dh, title=f"{drill_city}: Night Hourly Margin Profile", height=300, show_legend=False)
            st.plotly_chart(fig_dh, use_container_width=True)

    _render_store_drilldown(sel_cities, weeks_key)

with st.expander("Methodology Note: Store-Night Fixed Cost Allocation & Zero-Order Nights"):
    grid = get_app_state()["bundle"]["store_night_grid"]
    n_grid_tot = len(grid)
    n_zero = int(grid["is_zero_order_night"].sum())
    st.markdown(
        f"""
        - **Complete Liability First**: QuettaBIT builds a complete `store_night_grid` via Cartesian product of all
          **16 night-enabled stores** (`stores.night_enabled == True`, 4 per city) × **56 post-launch nights**
          (`2026-09-28` to `2026-11-22 IST`) = **896 store-nights**, yielding a fixed liability of
          `896 × ₹2,300 = ₹2,060,800`.
        - **Zero-Order Store-Nights**: In this dataset, all {n_grid_tot} store-nights recorded between 10 and 66 delivered night orders
          (`zero-order store-nights = {n_zero}`). Every aggregate profitability query sums `store_night_grid.night_store_cost`
          directly before dividing by orders so zero-order store-nights can never be omitted.
        - **Refund Treatment**: Following `cost_sheet.json` verbatim, `Net revenue = 22% × (GMV − discount) + delivery fee`.
          Refunded GMV (2.72% Night vs 1.81% Day) is tracked separately on the original order; deducting 22% gross margin on refunded GMV
          would reduce Night CM/order by an additional ₹2.84 (to −₹24.36/order).
        """
    )
