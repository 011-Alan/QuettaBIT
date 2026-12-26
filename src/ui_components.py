"""Shared enterprise UI kit, theme CSS, Plotly styling, and cached data state for QuettaBIT."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import plotly.graph_objects as go
import streamlit as st

from src.config import PALETTE
from src.data_cleaning import run_cleaning_pipeline
from src.data_loader import load_raw_dataset
from src.database import QuettaDB
from src.validation import validate_cleaned_dataset


@st.cache_resource(show_spinner="Loading & verifying Zippto dataset (340k rows)...")
def get_app_state() -> Dict[str, Any]:
    """Load raw files once, run reproducible cleaning & validation, and build DuckDB."""
    raw = load_raw_dataset()
    bundle = run_cleaning_pipeline(raw)
    validation_checks = validate_cleaned_dataset(bundle)
    db = QuettaDB(bundle)
    return {
        "bundle": bundle,
        "db": db,
        "validation": validation_checks,
    }


def format_inr(value: float, decimals: int = 0, compact: bool = False) -> str:
    """Format INR currency consistently with sign placement."""
    sign = "-" if value < 0 else ""
    v = abs(float(value))
    if compact:
        if v >= 1e7:
            return f"{sign}₹{v / 1e7:.2f} Cr"
        if v >= 1e6:
            return f"{sign}₹{v / 1e6:.2f}M"
        if v >= 1e3:
            return f"{sign}₹{v / 1e3:.1f}k"
    return f"{sign}₹{v:,.{decimals}f}"


def inject_enterprise_theme() -> None:
    """Inject refined dark-navy enterprise SaaS CSS for QuettaBIT."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            font-variant-numeric: tabular-nums;
        }}

        /* Main container spacing */
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1420px;
        }}

        /* Sidebar refinement */
        [data-testid="stSidebar"] {{
            background-color: #080D1A;
            border-right: 1px solid {PALETTE["border"]};
        }}

        /* Brand block in sidebar */
        .qb-brand {{
            padding: 0.75rem 0.25rem 1rem 0.25rem;
            border-bottom: 1px solid {PALETTE["border"]};
            margin-bottom: 0.75rem;
        }}
        .qb-brand-title {{
            font-size: 1.25rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: {PALETTE["text_primary"]};
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}
        .qb-brand-dot {{
            width: 10px;
            height: 10px;
            border-radius: 3px;
            background: linear-gradient(135deg, {PALETTE["accent_indigo"]}, {PALETTE["accent_cyan"]});
            display: inline-block;
        }}
        .qb-brand-sub {{
            font-size: 0.75rem;
            color: {PALETTE["text_secondary"]};
            margin-top: 0.2rem;
        }}
        .qb-context-pill {{
            margin-top: 0.65rem;
            padding: 0.35rem 0.6rem;
            background: #111827;
            border: 1px solid {PALETTE["border_subtle"]};
            border-radius: 6px;
            font-size: 0.72rem;
            color: {PALETTE["text_secondary"]};
        }}
        .qb-context-pill strong {{
            color: {PALETTE["accent_cyan"]};
        }}

        /* Page header */
        .qb-header {{
            padding-bottom: 1rem;
            margin-bottom: 1.25rem;
            border-bottom: 1px solid {PALETTE["border"]};
        }}
        .qb-eyebrow {{
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: {PALETTE["accent_cyan"]};
            margin-bottom: 0.25rem;
        }}
        .qb-title {{
            font-size: 1.75rem;
            font-weight: 700;
            letter-spacing: -0.025em;
            color: {PALETTE["text_primary"]};
            margin: 0;
            line-height: 1.2;
        }}
        .qb-subtitle {{
            font-size: 0.92rem;
            color: {PALETTE["text_secondary"]};
            margin-top: 0.35rem;
            max-width: 920px;
        }}

        /* KPI Cards */
        .qb-kpi-card {{
            background: {PALETTE["bg_card"]};
            border: 1px solid {PALETTE["border"]};
            border-radius: 10px;
            padding: 1rem 1.15rem;
            transition: border-color 0.15s ease;
            height: 100%;
        }}
        .qb-kpi-card:hover {{
            border-color: {PALETTE["border_subtle"]};
        }}
        .qb-kpi-label {{
            font-size: 0.74rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {PALETTE["text_secondary"]};
            margin-bottom: 0.4rem;
        }}
        .qb-kpi-value {{
            font-size: 1.55rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: {PALETTE["text_primary"]};
            line-height: 1.15;
        }}
        .qb-kpi-delta {{
            font-size: 0.78rem;
            margin-top: 0.4rem;
            font-weight: 500;
        }}
        .qb-delta-pos {{ color: {PALETTE["positive"]}; }}
        .qb-delta-neg {{ color: {PALETTE["negative"]}; }}
        .qb-delta-neu {{ color: {PALETTE["text_secondary"]}; }}

        /* Finding / Insight cards */
        .qb-finding {{
            background: {PALETTE["bg_card"]};
            border: 1px solid {PALETTE["border"]};
            border-left: 3px solid {PALETTE["accent_indigo"]};
            border-radius: 8px;
            padding: 1rem 1.15rem;
            height: 100%;
        }}
        .qb-finding.neg {{ border-left-color: {PALETTE["negative"]}; }}
        .qb-finding.pos {{ border-left-color: {PALETTE["positive"]}; }}
        .qb-finding.cyan {{ border-left-color: {PALETTE["accent_cyan"]}; }}
        .qb-finding.warn {{ border-left-color: {PALETTE["warning"]}; }}
        .qb-finding-tag {{
            font-size: 0.68rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: {PALETTE["accent_cyan"]};
            margin-bottom: 0.35rem;
        }}
        .qb-finding-title {{
            font-size: 0.98rem;
            font-weight: 600;
            color: {PALETTE["text_primary"]};
            margin-bottom: 0.45rem;
            line-height: 1.3;
        }}
        .qb-finding-body {{
            font-size: 0.84rem;
            color: {PALETTE["text_secondary"]};
            line-height: 1.5;
        }}
        .qb-finding-evidence {{
            margin-top: 0.65rem;
            padding-top: 0.55rem;
            border-top: 1px solid {PALETTE["border"]};
            font-size: 0.78rem;
            color: #CBD5E1;
        }}

        /* Section headers */
        .qb-section-title {{
            font-size: 1.05rem;
            font-weight: 600;
            color: {PALETTE["text_primary"]};
            margin: 1.4rem 0 0.6rem 0;
            letter-spacing: -0.01em;
        }}

        /* Status Badges */
        .qb-badge {{
            display: inline-block;
            padding: 0.18rem 0.55rem;
            border-radius: 4px;
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
        }}
        .qb-badge-verified {{ background: rgba(16, 185, 129, 0.14); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.3); }}
        .qb-badge-stat {{ background: rgba(99, 102, 241, 0.16); color: #A5B4FC; border: 1px solid rgba(99, 102, 241, 0.35); }}
        .qb-badge-hyp {{ background: rgba(245, 158, 11, 0.14); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.3); }}
        .qb-badge-sim {{ background: rgba(6, 182, 212, 0.14); color: #22D3EE; border: 1px solid rgba(6, 182, 212, 0.3); }}
        .qb-badge-risk {{ background: rgba(244, 63, 94, 0.14); color: #FB7185; border: 1px solid rgba(244, 63, 94, 0.3); }}

        /* Subtle dataframe polish */
        [data-testid="stDataFrame"] {{
            border: 1px solid {PALETTE["border"]};
            border-radius: 8px;
        }}

        /* Hide default Streamlit hamburger footer clutter */
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand() -> None:
    """Render QuettaBIT product identity & Zippto dataset context in the sidebar."""
    with st.sidebar:
        st.markdown(
            """
            <div class="qb-brand">
                <div class="qb-brand-title">
                    <span class="qb-brand-dot"></span> QuettaBIT
                </div>
                <div class="qb-brand-sub">Every bit of data. A bigger picture.</div>
                <div class="qb-context-pill">
                    Client: <strong>Zippto</strong> · Night Owl BI<br/>
                    Window: Aug 3 – Nov 22, 2026 (IST)
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_page_header(eyebrow: str, title: str, subtitle: str) -> None:
    """Render a consistent enterprise page header."""
    st.markdown(
        f"""
        <div class="qb-header">
            <div class="qb-eyebrow">{eyebrow}</div>
            <h1 class="qb-title">{title}</h1>
            <div class="qb-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_row(kpis: List[Dict[str, str]]) -> None:
    """Render a responsive row of enterprise KPI cards."""
    cols = st.columns(len(kpis))
    for col, k in zip(cols, kpis):
        tone = k.get("tone", "neu")
        delta_cls = (
            "qb-delta-pos"
            if tone == "pos"
            else ("qb-delta-neg" if tone == "neg" else "qb-delta-neu")
        )
        col.markdown(
            f"""
            <div class="qb-kpi-card">
                <div class="qb-kpi-label">{k['label']}</div>
                <div class="qb-kpi-value">{k['value']}</div>
                <div class="qb-kpi-delta {delta_cls}">{k.get('delta', '')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_finding_card(
    tag: str,
    title: str,
    body: str,
    evidence: str,
    variant: str = "indigo",
) -> None:
    """Render a structured executive finding card (What happened / Why / Evidence)."""
    cls = variant if variant in ("neg", "pos", "cyan", "warn") else ""
    st.markdown(
        f"""
        <div class="qb-finding {cls}">
            <div class="qb-finding-tag">{tag}</div>
            <div class="qb-finding-title">{title}</div>
            <div class="qb-finding-body">{body}</div>
            <div class="qb-finding-evidence"><strong>Evidence:</strong> {evidence}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_plotly_theme(
    fig: go.Figure,
    title: Optional[str] = None,
    height: int = 380,
    show_legend: bool = True,
) -> go.Figure:
    """Apply uniform dark-navy enterprise styling to any Plotly figure."""
    top_margin = 76 if (title and show_legend) else (52 if title else 28)
    fig.update_layout(
        title=dict(
            text=title or "",
            font=dict(size=14, color=PALETTE["text_primary"], family="Inter, sans-serif"),
            x=0.0,
            xanchor="left",
            y=0.96,
            yanchor="top",
        )
        if title
        else None,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(17,24,39,0.55)",
        font=dict(color=PALETTE["text_secondary"], family="Inter, sans-serif", size=12),
        height=height,
        margin=dict(l=52, r=24, t=top_margin, b=48),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11, color=PALETTE["text_secondary"]),
        ),
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor=PALETTE["border_subtle"],
            font=dict(color=PALETTE["text_primary"], size=12, family="Inter, sans-serif"),
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor=PALETTE["border"],
        tickfont=dict(color=PALETTE["text_secondary"], size=11),
    )
    fig.update_yaxes(
        gridcolor=PALETTE["border"],
        zerolinecolor=PALETTE["border_subtle"],
        tickfont=dict(color=PALETTE["text_secondary"], size=11),
    )
    return fig
