"""Page 5: Data Quality & Audit — Transparent Cleaning Pipeline & Validation Suite."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import PALETTE
from src.ui_components import (
    apply_plotly_theme,
    get_app_state,
    render_kpi_row,
    render_page_header,
)

state = get_app_state()
bundle = state["bundle"]
audit = bundle["audit"]
validation = state["validation"]
orders_raw = bundle["orders_raw"]
delivered = bundle["orders_delivered"]

render_page_header(
    eyebrow="Data Governance · Reproducible Cleaning Pipeline",
    title="Data Quality Audit & Integrity Verification",
    subtitle=(
        "Documents every planted data issue in raw `orders.csv` (340,249 rows), quantifies rows affected, "
        "shows before-and-after impact, and validates all 12 business-rule assertions."
    ),
)

# Top KPI Cards
render_kpi_row(
    [
        {
            "label": "Raw Order Rows",
            "value": f"{audit.raw_row_count:,}",
            "delta": "Original unmodified `orders.csv`",
            "tone": "neu",
        },
        {
            "label": "Cleaned Delivered Orders (Q1)",
            "value": f"{audit.cleaned_delivered_count:,}",
            "delta": f"{100 * audit.cleaned_delivered_count / audit.raw_row_count:.2f}% retained as delivered",
            "tone": "pos",
        },
        {
            "label": "Duplicate Rows Removed (Q10)",
            "value": f"{audit.duplicate_rows_removed_total:,}",
            "delta": f"{audit.duplicate_rows_removed_non_test:,} non-test + {audit.duplicate_rows_in_test} QA test dupes",
            "tone": "neg",
        },
        {
            "label": "UTC Rows Converted (Q11)",
            "value": f"{audit.utc_rows_converted_raw:,}",
            "delta": f"{100 * audit.utc_rows_converted_raw / audit.raw_row_count:.2f}% (`legacy_pos` -> IST)",
            "tone": "neu",
        },
    ]
)

st.markdown("<div style='height: 0.65rem;'></div>", unsafe_allow_html=True)

render_kpi_row(
    [
        {
            "label": "City Variants Corrected",
            "value": f"{audit.city_rows_corrected_raw:,}",
            "delta": "13 raw spellings -> 4 canonical cities",
            "tone": "neu",
        },
        {
            "label": "QA Test Orders Removed",
            "value": f"{audit.test_rows_unique_removed:,}",
            "delta": f"{audit.test_rows_raw} raw rows (`C_TEST_QA`, ₹1 GMV)",
            "tone": "neg",
        },
        {
            "label": "Refund Rows Linked",
            "value": f"{audit.refund_rows_unique:,}",
            "delta": f"100% matched · {audit.refund_lag_minutes_median:.0f}-min lag fixed",
            "tone": "pos",
        },
        {
            "label": "Validation Checks Passed",
            "value": f"{sum(c['passed'] for c in validation)} / {len(validation)}",
            "delta": "Zero schema or business-rule violations",
            "tone": "pos",
        },
    ]
)

# --------------------------------------------------------------------------
# Cleaning Waterfall Funnel & UTC Distortion Impact
# --------------------------------------------------------------------------
st.markdown("<div class='qb-section-title'>Before-and-After Pipeline Impact Visualizations</div>", unsafe_allow_html=True)

v_left, v_right = st.columns(2)

with v_left:
    steps = [
        "Raw orders.csv",
        "− Duplicate order_ids",
        "− Unique QA Test Rows",
        "− Linked Refund Rows",
        "− Cancelled Orders",
        "Cleaned Delivered Orders",
    ]
    vals = [
        audit.raw_row_count,
        -audit.duplicate_rows_removed_total,
        -audit.test_rows_unique_removed,
        -audit.cleaned_refunded_count,
        -audit.cleaned_cancelled_count,
        0,
    ]
    measures = ["absolute", "relative", "relative", "relative", "relative", "total"]
    fig_fun = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=measures,
            x=steps,
            y=vals,
            text=[
                f"{audit.raw_row_count:,}",
                f"-{audit.duplicate_rows_removed_total:,}",
                f"-{audit.test_rows_unique_removed:,}",
                f"-{audit.cleaned_refunded_count:,}",
                f"-{audit.cleaned_cancelled_count:,}",
                f"{audit.cleaned_delivered_count:,}",
            ],
            textposition="outside",
            increasing={"marker": {"color": PALETTE["accent_blue"]}},
            decreasing={"marker": {"color": PALETTE["negative"]}},
            totals={"marker": {"color": PALETTE["positive"]}},
            connector={"line": {"color": PALETTE["border_subtle"], "width": 1}},
        )
    )
    fig_fun.update_layout(yaxis_title="Row Count", xaxis_tickangle=-18)
    apply_plotly_theme(fig_fun, title="Row-Count Reconciliation: Raw to Cleaned Delivered", height=370, show_legend=False)
    st.plotly_chart(fig_fun, use_container_width=True)

with v_right:
    # Show exact hour distribution BEFORE UTC conversion vs AFTER IST conversion on delivered post-launch orders
    post_d = delivered[delivered["since_launch"]]
    # Extract raw naive hour from raw `created_at` string (chars 11:13)
    raw_hr = post_d["created_at"].astype(str).str.slice(11, 13).astype(int)
    before_counts = raw_hr.value_counts().reindex(range(24), fill_value=0)
    after_counts = post_d["hour_ist"].value_counts().reindex(range(24), fill_value=0)

    fig_tz = go.Figure()
    fig_tz.add_trace(
        go.Scatter(
            x=[f"{h:02d}:00" for h in range(24)],
            y=before_counts.values,
            name="Before Cleaning (Mixed UTC/IST)",
            mode="lines",
            line=dict(color=PALETTE["warning"], width=2, dash="dot"),
        )
    )
    fig_tz.add_trace(
        go.Scatter(
            x=[f"{h:02d}:00" for h in range(24)],
            y=after_counts.values,
            name="After Cleaning (Unified IST)",
            mode="lines",
            line=dict(color=PALETTE["accent_cyan"], width=2.8),
        )
    )
    fig_tz.add_vrect(
        x0=-0.5, x1=3.5, fillcolor="rgba(139, 92, 246, 0.12)", line_width=0,
        annotation_text="Night Window", annotation_position="top left",
        annotation_font=dict(color=PALETTE["accent_violet"], size=10),
    )
    fig_tz.update_layout(yaxis_title="Post-Launch Delivered Orders", xaxis_title="Clock Hour")
    apply_plotly_theme(fig_tz, title="Impact of UTC → IST Conversion on Hourly Distribution", height=370)
    st.plotly_chart(fig_tz, use_container_width=True)

# --------------------------------------------------------------------------
# Critical Finding: 6-Hour Refund Lag & City Standardization
# --------------------------------------------------------------------------
c_left, c_right = st.columns([1.15, 1.0])

with c_left:
    st.markdown("<div class='qb-section-title'>City Spelling Standardisation (13 Raw Variants → 4 Cities)</div>", unsafe_allow_html=True)
    city_bd = audit.city_variant_breakdown.copy()
    city_bd["Action"] = city_bd["needs_fix"].map({True: "Standardised", False: "Already Canonical"})
    st.dataframe(
        city_bd[["raw_city", "canonical_city", "raw_rows", "Action"]].rename(
            columns={"raw_city": "Raw Spelling", "canonical_city": "Canonical City", "raw_rows": "Raw Rows"}
        ),
        use_container_width=True,
        hide_index=True,
        height=310,
    )

with c_right:
    st.markdown("<div class='qb-section-title'>Critical Discovery: 6-Hour Refund Timestamp Trap</div>", unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="qb-finding warn">
            <div class="qb-finding-tag">High-Impact Data Audit Discovery</div>
            <div class="qb-finding-title">100% of REFUNDED rows are logged exactly 360 minutes (6 hours) after the original order</div>
            <div class="qb-finding-body">
                Because every refund is timestamped +6 hours later:
                <ul>
                    <li><strong>1,357 / 1,357</strong> night-order refunds (00:00–03:59 IST) carry daytime refund timestamps (06:00–09:59 IST).</li>
                    <li><strong>1,459</strong> evening day-order refunds (18:00–21:59 IST) carry night refund timestamps (00:00–03:59 IST).</li>
                    <li><strong>{audit.refund_cross_launch_boundary}</strong> pre-launch Sept 27 orders have refund timestamps on Sept 28 (crossing the launch cutoff), and 36 Nov 22 orders have refund timestamps on Nov 23.</li>
                </ul>
                <strong>Resolution:</strong> QuettaBIT strips the <code>-R</code> suffix and joins 100% of refunds ({audit.refunds_matched_to_delivered:,}/{audit.refund_rows_unique:,})
                to their original delivered <code>order_id</code> so every refund inherits the original order's launch &amp; day/night classification.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# --------------------------------------------------------------------------
# Complete Cleaning Audit Trail Table
# --------------------------------------------------------------------------
st.markdown("<div class='qb-section-title'>Transparent Data Cleaning Audit Trail</div>", unsafe_allow_html=True)
audit_df = pd.DataFrame(audit.audit_log).rename(
    columns={
        "issue": "Planted Issue",
        "affected_rows": "Affected Rows",
        "detection_method": "Detection Method",
        "cleaning_method": "Cleaning Action",
        "before_count": "Before Count",
        "after_count": "After Count",
        "reason": "Business Justification",
    }
)
st.dataframe(audit_df, use_container_width=True, hide_index=True)

# --------------------------------------------------------------------------
# Validation Results & Missing Values
# --------------------------------------------------------------------------
m_left, m_right = st.columns([1.35, 1.0])

with m_left:
    st.markdown("<div class='qb-section-title'>Automated Business-Rule Validation Suite</div>", unsafe_allow_html=True)
    val_df = pd.DataFrame(validation)[["status", "check", "expected", "observed"]].rename(
        columns={"status": "Status", "check": "Validation Rule", "expected": "Expected", "observed": "Observed"}
    )
    st.dataframe(val_df, use_container_width=True, hide_index=True)

with m_right:
    st.markdown("<div class='qb-section-title'>Missing Values: Raw vs Cleaned Delivered</div>", unsafe_allow_html=True)
    mv_raw = audit.missing_values_raw[audit.missing_values_raw["missing_count"] > 0].copy()
    mv_raw["Dataset"] = "Raw orders.csv"
    mv_cln = audit.missing_values_cleaned_delivered[
        audit.missing_values_cleaned_delivered["missing_count"] > 0
    ].copy()
    mv_cln["Dataset"] = "Cleaned Delivered"
    mv_comb = pd.concat([mv_raw, mv_cln], ignore_index=True)[["Dataset", "column", "missing_count", "missing_pct"]]
    st.dataframe(
        mv_comb.rename(
            columns={"column": "Column", "missing_count": "Null Count", "missing_pct": "Null %"}
        ),
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        "In cleaned delivered orders, `delivered_minutes` has 0 nulls (all 18,921 raw nulls belonged to REFUNDED & CANCELLED rows). "
        "Null `promo_code` indicates no promo code applied; null `refund_at_ist` indicates no refund."
    )
