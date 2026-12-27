"""Shared pure-black (#000000) enterprise UI kit, global CSS, Plotly styling, and cached state for QuettaBIT."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import plotly.graph_objects as go
import streamlit as st

from src.cache_store import load_or_build_cleaned_state
from src.config import PALETTE
from src.database import QuettaDB


@st.cache_resource(show_spinner=False)
def get_app_state() -> Dict[str, Any]:
    """Load pre-cleaned Parquet tables (or build once from raw CSV) and cache in memory."""
    bundle, validation_checks, from_cache = load_or_build_cleaned_state()
    return {
        "bundle": bundle,
        "validation": validation_checks,
        "from_parquet_cache": from_cache,
    }


@st.cache_resource(show_spinner=False)
def get_db_connection() -> QuettaDB:
    """Lazily initialize and cache the reusable in-memory DuckDB analytical engine."""
    state = get_app_state()
    return QuettaDB(state["bundle"])


def get_universal_workspace():
    """Return the session-scoped UniversalWorkspace instance (isolated from Zippto Competition)."""
    from src.universal.workspace import UniversalWorkspace

    if "universal_workspace" not in st.session_state:
        st.session_state["universal_workspace"] = UniversalWorkspace()
    return st.session_state["universal_workspace"]


def record_runtime_metric(stage: str, duration_ms: float, detail: str = "") -> None:
    """Record a lightweight session-scoped timing entry for Developer Performance Diagnostics."""
    import time

    if "qb_runtime_metrics" not in st.session_state:
        st.session_state["qb_runtime_metrics"] = []
    st.session_state["qb_runtime_metrics"].append(
        {
            "time": time.strftime("%H:%M:%S"),
            "stage": stage,
            "ms": round(float(duration_ms), 2),
            "detail": detail,
        }
    )
    if len(st.session_state["qb_runtime_metrics"]) > 100:
        st.session_state["qb_runtime_metrics"] = st.session_state["qb_runtime_metrics"][-100:]


def render_developer_diagnostics_sidebar() -> None:
    """Developer-only performance diagnostics panel (shown only when ?dev=1 or explicitly enabled).

    Never exposes API keys, secrets, or sensitive host paths to ordinary users.
    """
    qp = st.query_params
    url_dev = str(qp.get("dev", "")).lower() in ("1", "true", "yes")
    dev_enabled = st.toggle("Dev Perf Diagnostics", value=url_dev, key="qb_dev_diag_toggle")
    if not dev_enabled:
        return

    with st.expander("Performance Telemetry (Dev)", expanded=True):
        try:
            state = get_app_state()
            lt = state["bundle"].get("load_timings", {})
            df_mb = sum(
                v.memory_usage(deep=True).sum() / (1024 * 1024)
                for v in state["bundle"].values()
                if hasattr(v, "memory_usage")
            )
            st.caption(
                f"**Cache Mode:** `{lt.get('mode', 'unknown')}`  \n"
                f"**Data Load:** `{lt.get('total_load_ms', 0):.1f} ms` "
                f"(DL `{lt.get('download_ms', 0):.0f}` · EX `{lt.get('extract_ms', 0):.0f}` · "
                f"PQ `{lt.get('parquet_load_ms', 0):.0f}` · CLN `{lt.get('clean_ms', 0):.0f}`)  \n"
                f"**DataFrame RAM:** `{df_mb:.1f} MB`"
            )
        except Exception:
            st.caption("Dataset not yet loaded in this session.")

        metrics = st.session_state.get("qb_runtime_metrics", [])
        if metrics:
            import pandas as pd

            st.dataframe(
                pd.DataFrame(metrics[-12:]).iloc[::-1],
                use_container_width=True,
                hide_index=True,
                height=200,
            )


def render_ask_ai_popover(
    context_id: str,
    label: str,
    context_payload: Dict[str, Any],
    default_question: str = "What key pattern or risk does this reveal?",
) -> None:
    """Reusable contextual 'Ask AI about this' control attachable to any KPI, chart, table, or finding."""
    from src.universal.ai_assistant import ask_universal_ai

    ws = get_universal_workspace()
    rec = ws.get_active()
    if rec is None:
        return

    with st.popover(f"Ask AI · {label}", use_container_width=False):
        st.caption(f"Context: **{label}** · Dataset `{rec.name}` (v{rec.version})")
        q_val = st.text_input(
            "Question about this item",
            value=default_question,
            key=f"ctx_q_{context_id}",
        )
        if st.button("Ask QuettaBIT AI", key=f"ctx_btn_{context_id}", type="primary"):
            hist = ws.contextual_ai_history.get(context_id, [])
            with st.spinner("Verifying metrics & generating contextual explanation..."):
                res = ask_universal_ai(
                    ws,
                    rec,
                    q_val,
                    context_object=context_payload,
                    conversation_history=hist,
                    api_key_override=st.session_state.get("universal_gemini_key"),
                )
            hist.append({"q": q_val, "res": res})
            ws.contextual_ai_history[context_id] = hist[-5:]

        for entry in reversed(ws.contextual_ai_history.get(context_id, [])):
            r = entry["res"]
            st.markdown(f"**Q:** {entry['q']}")
            st.caption(f"Engine: {r['mode']} · {r['duration_ms']} ms")
            if r["calculated_facts"]:
                st.markdown('<span class="qb-badge qb-badge-verified">CALCULATED FACTS</span>', unsafe_allow_html=True)
                for f_item in r["calculated_facts"][:4]:
                    st.markdown(f"- {f_item}")
            if r["ai_interpretation"]:
                st.markdown('<span class="qb-badge qb-badge-stat">AI INTERPRETATION</span>', unsafe_allow_html=True)
                for i_item in r["ai_interpretation"][:3]:
                    st.markdown(f"- {i_item}")
            st.markdown("---")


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
    """Enforce strict pure-black (#000000) backgrounds across every Streamlit surface, sidebar, card, and widget."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        /* =================================================================
           1. GLOBAL PURE-BLACK CANVAS (#000000 EVERYWHERE — ZERO NAVY)
           ================================================================= */
        :root {{
            --background-color: #000000;
            --secondary-background-color: #000000;
            --text-color: #F5F5F5;
            --primary-color: #8B5CF6;
        }}

        html, body, .stApp,
        [data-testid="stApp"],
        [data-testid="stAppViewContainer"],
        [data-testid="stAppViewBlockContainer"],
        [data-testid="stMain"],
        [data-testid="stMainBlockContainer"],
        [data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        [data-testid="stBottom"],
        [data-testid="stVerticalBlock"],
        [data-testid="stHorizontalBlock"],
        section.main,
        .block-container {{
            background-color: #000000 !important;
            background-image: none !important;
            color: {PALETTE["text_primary"]} !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
            font-variant-numeric: tabular-nums;
        }}

        [data-testid="stHeader"] {{
            border-bottom: 1px solid #151515 !important;
        }}

        .block-container,
        [data-testid="stMainBlockContainer"] {{
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1460px;
        }}

        /* =================================================================
           2. SIDEBAR & ALL NESTED NAVIGATION CONTAINERS (#000000)
           ================================================================= */
        section[data-testid="stSidebar"],
        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div,
        [data-testid="stSidebar"] > div > div,
        [data-testid="stSidebarContent"],
        [data-testid="stSidebarHeader"],
        [data-testid="stSidebarUserContent"],
        [data-testid="stSidebarNav"],
        [data-testid="stSidebarNavItems"],
        [data-testid="stSidebarNav"] ul,
        [data-testid="stSidebarNav"] li,
        [data-testid="stSidebar"] nav,
        [data-testid="stSidebar"] section {{
            background-color: #000000 !important;
            background: #000000 !important;
            color: {PALETTE["text_primary"]} !important;
        }}

        [data-testid="stSidebar"] {{
            border-right: 1px solid {PALETTE["border"]} !important;
        }}

        [data-testid="stSidebarNavSeparator"],
        [data-testid="stSidebar"] hr {{
            border-color: {PALETTE["border"]} !important;
        }}

        [data-testid="stSidebarNavItems"] li a,
        [data-testid="stSidebarNavLink"] {{
            background-color: #000000 !important;
            color: {PALETTE["text_secondary"]} !important;
            border-radius: 6px !important;
            border-left: 2px solid transparent !important;
            transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease !important;
        }}

        [data-testid="stSidebarNavItems"] li a:hover,
        [data-testid="stSidebarNavLink"]:hover {{
            background-color: #151515 !important;
            color: {PALETTE["text_primary"]} !important;
        }}

        [data-testid="stSidebarNavItems"] li a[aria-current="page"],
        [data-testid="stSidebarNavLink"][aria-current="page"] {{
            background-color: #151515 !important;
            color: {PALETTE["text_primary"]} !important;
            border-left: 3px solid {PALETTE["accent_violet"]} !important;
            font-weight: 600 !important;
        }}

        [data-testid="stSidebarNavItems"] li a[aria-current="page"] svg,
        [data-testid="stSidebarNavLink"][aria-current="page"] svg {{
            color: {PALETTE["accent_violet"]} !important;
        }}

        /* Brand block in sidebar */
        .qb-brand {{
            background: #000000 !important;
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
            background: {PALETTE["accent_violet"]};
            box-shadow: 0 0 8px rgba(139, 92, 246, 0.45);
            display: inline-block;
        }}
        .qb-brand-sub {{
            font-size: 0.75rem;
            color: {PALETTE["text_secondary"]};
            margin-top: 0.2rem;
        }}
        .qb-context-pill {{
            margin-top: 0.65rem;
            padding: 0.45rem 0.65rem;
            background: #000000 !important;
            border: 1px solid {PALETTE["border"]};
            border-radius: 6px;
            font-size: 0.72rem;
            color: {PALETTE["text_secondary"]};
        }}
        .qb-context-pill strong {{
            color: {PALETTE["accent_cyan"]};
        }}

        /* =================================================================
           3. PAGE HEADER & SECTION TITLES
           ================================================================= */
        .qb-header {{
            background: #000000 !important;
            padding-bottom: 1rem;
            margin-bottom: 1.25rem;
            border-bottom: 1px solid {PALETTE["border"]};
        }}
        .qb-eyebrow {{
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: {PALETTE["accent_violet"]};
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
            max-width: 940px;
        }}
        .qb-section-title {{
            font-size: 1.05rem;
            font-weight: 600;
            color: {PALETTE["text_primary"]};
            margin: 1.45rem 0 0.65rem 0;
            letter-spacing: -0.01em;
        }}

        /* =================================================================
           4. KPI CARDS & METRICS (#000000 + 1px solid #262626)
           ================================================================= */
        .qb-kpi-card,
        [data-testid="stMetric"],
        [data-testid="metric-container"] {{
            background: #000000 !important;
            background-color: #000000 !important;
            background-image: none !important;
            border: 1px solid #262626 !important;
            border-radius: 10px !important;
            padding: 1rem 1.15rem !important;
            transition: border-color 0.15s ease, background-color 0.15s ease;
            height: 100%;
        }}
        .qb-kpi-card:hover,
        [data-testid="stMetric"]:hover,
        [data-testid="metric-container"]:hover {{
            background-color: #151515 !important;
            border-color: #333333 !important;
        }}
        .qb-kpi-label {{
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {PALETTE["text_secondary"]};
            margin-bottom: 0.45rem;
        }}
        .qb-kpi-value {{
            font-size: 1.6rem;
            font-weight: 700;
            letter-spacing: -0.025em;
            color: {PALETTE["text_primary"]};
            line-height: 1.15;
        }}
        .qb-kpi-delta {{
            font-size: 0.78rem;
            margin-top: 0.45rem;
            font-weight: 500;
        }}
        .qb-delta-pos {{ color: {PALETTE["positive"]}; }}
        .qb-delta-neg {{ color: {PALETTE["negative"]}; }}
        .qb-delta-neu {{ color: {PALETTE["text_secondary"]}; }}

        /* =================================================================
           5. FINDING / INSIGHT CARDS & STATUS BADGES (#000000)
           ================================================================= */
        .qb-finding {{
            background: #000000 !important;
            background-color: #000000 !important;
            background-image: none !important;
            border: 1px solid #262626;
            border-left: 3px solid {PALETTE["accent_violet"]};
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
            line-height: 1.35;
        }}
        .qb-finding-body {{
            font-size: 0.84rem;
            color: {PALETTE["text_secondary"]};
            line-height: 1.55;
        }}
        .qb-finding-evidence {{
            margin-top: 0.65rem;
            padding-top: 0.55rem;
            border-top: 1px solid {PALETTE["border"]};
            font-size: 0.78rem;
            color: {PALETTE["text_primary"]};
        }}

        .qb-badge {{
            display: inline-block;
            padding: 0.18rem 0.55rem;
            border-radius: 4px;
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }}
        .qb-badge-verified {{ background: rgba(16, 185, 129, 0.12); color: #10B981; border: 1px solid rgba(16, 185, 129, 0.35); }}
        .qb-badge-stat {{ background: rgba(139, 92, 246, 0.14); color: #A78BFA; border: 1px solid rgba(139, 92, 246, 0.38); }}
        .qb-badge-hyp {{ background: rgba(245, 158, 11, 0.12); color: #F59E0B; border: 1px solid rgba(245, 158, 11, 0.35); }}
        .qb-badge-sim {{ background: rgba(6, 182, 212, 0.12); color: #06B6D4; border: 1px solid rgba(6, 182, 212, 0.35); }}
        .qb-badge-risk {{ background: rgba(244, 63, 94, 0.12); color: #F43F5E; border: 1px solid rgba(244, 63, 94, 0.35); }}

        /* =================================================================
           6. TABLES & DATAFRAMES (#000000 + #262626 BORDER)
           ================================================================= */
        [data-testid="stDataFrame"],
        [data-testid="stTable"] {{
            background-color: #000000 !important;
            border: 1px solid #262626 !important;
            border-radius: 8px !important;
            overflow: hidden;
        }}
        [data-testid="stTable"] table {{
            background-color: #000000 !important;
            color: {PALETTE["text_primary"]} !important;
        }}
        [data-testid="stTable"] thead tr th {{
            background-color: #000000 !important;
            color: {PALETTE["text_secondary"]} !important;
            border-bottom: 1px solid #262626 !important;
        }}
        [data-testid="stTable"] tbody tr:nth-child(odd) {{
            background-color: #000000 !important;
        }}
        [data-testid="stTable"] tbody tr:nth-child(even) {{
            background-color: #0A0A0A !important;
        }}

        /* =================================================================
           7. FORMS, WIDGETS, DROPDOWNS, TABS, EXPANDERS, DIALOGS, CHAT
           ================================================================= */
        label, [data-testid="stWidgetLabel"] p {{
            color: {PALETTE["text_secondary"]} !important;
            font-size: 0.82rem !important;
            font-weight: 500 !important;
        }}
        [data-testid="stCaptionContainer"] {{
            color: {PALETTE["text_muted"]} !important;
        }}

        /* Selectbox & Multiselect containers */
        [data-baseweb="select"] > div {{
            background-color: #000000 !important;
            border: 1px solid #262626 !important;
            color: {PALETTE["text_primary"]} !important;
            border-radius: 6px !important;
        }}
        [data-baseweb="select"] > div:hover {{
            background-color: #151515 !important;
            border-color: #333333 !important;
        }}
        [data-baseweb="select"] > div:focus-within {{
            border-color: {PALETTE["accent_violet"]} !important;
            box-shadow: 0 0 0 1px rgba(139, 92, 246, 0.35) !important;
        }}

        /* Multiselect chips */
        [data-baseweb="tag"] {{
            background-color: rgba(139, 92, 246, 0.16) !important;
            border: 1px solid rgba(139, 92, 246, 0.45) !important;
            color: {PALETTE["text_primary"]} !important;
            border-radius: 5px !important;
        }}
        [data-baseweb="tag"] span {{
            color: {PALETTE["text_primary"]} !important;
        }}

        /* Popovers, Dropdown Menus, Tooltips & Modals */
        [data-baseweb="popover"],
        [data-baseweb="popover"] > div,
        [data-baseweb="menu"],
        [role="listbox"],
        [data-baseweb="tooltip"],
        [role="dialog"],
        [data-testid="stModal"] > div {{
            background-color: #0A0A0A !important;
            border: 1px solid #262626 !important;
            color: {PALETTE["text_primary"]} !important;
        }}
        [role="option"] {{
            background-color: #0A0A0A !important;
            color: {PALETTE["text_primary"]} !important;
        }}
        [role="option"]:hover,
        [role="option"][aria-selected="true"] {{
            background-color: #151515 !important;
            color: {PALETTE["text_primary"]} !important;
        }}

        /* Text inputs, number inputs, date inputs, chat inputs */
        [data-baseweb="input"],
        [data-baseweb="base-input"],
        [data-baseweb="textarea"],
        [data-testid="stTextInput"] input,
        [data-testid="stNumberInput"] input,
        [data-testid="stDateInput"] input,
        [data-testid="stChatInput"] textarea {{
            background-color: #000000 !important;
            color: {PALETTE["text_primary"]} !important;
            border-color: #262626 !important;
            border-radius: 6px !important;
        }}
        [data-baseweb="input"]:focus-within,
        [data-baseweb="textarea"]:focus-within {{
            border-color: {PALETTE["accent_violet"]} !important;
        }}
        input::placeholder, textarea::placeholder {{
            color: {PALETTE["text_muted"]} !important;
        }}

        /* Buttons */
        .stButton > button,
        .stDownloadButton > button,
        [data-testid="stFormSubmitButton"] > button {{
            background-color: #000000 !important;
            color: {PALETTE["text_primary"]} !important;
            border: 1px solid #262626 !important;
            border-radius: 6px !important;
            font-weight: 500 !important;
            transition: border-color 0.15s ease, background-color 0.15s ease !important;
        }}
        .stButton > button:hover,
        .stDownloadButton > button:hover,
        [data-testid="stFormSubmitButton"] > button:hover {{
            background-color: #151515 !important;
            border-color: {PALETTE["accent_violet"]} !important;
            color: {PALETTE["text_primary"]} !important;
        }}
        .stButton > button[kind="primary"],
        [data-testid="stFormSubmitButton"] > button[kind="primary"] {{
            background-color: {PALETTE["accent_violet"]} !important;
            border-color: {PALETTE["accent_violet"]} !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }}
        .stButton > button[kind="primary"]:hover,
        [data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {{
            background-color: #7C3AED !important;
            border-color: #7C3AED !important;
        }}

        /* Tabs */
        [data-baseweb="tab-list"] {{
            background-color: #000000 !important;
            border-bottom: 1px solid #262626 !important;
            gap: 0.5rem;
        }}
        [data-baseweb="tab"] {{
            background-color: transparent !important;
            color: {PALETTE["text_secondary"]} !important;
            font-weight: 500 !important;
        }}
        [data-baseweb="tab"]:hover {{
            color: {PALETTE["text_primary"]} !important;
        }}
        [data-baseweb="tab"][aria-selected="true"] {{
            color: {PALETTE["text_primary"]} !important;
            font-weight: 600 !important;
        }}
        [data-baseweb="tab-highlight"] {{
            background-color: {PALETTE["accent_violet"]} !important;
        }}

        /* Expanders */
        [data-testid="stExpander"] {{
            background-color: #000000 !important;
            border: 1px solid #262626 !important;
            border-radius: 8px !important;
        }}
        [data-testid="stExpander"] summary {{
            background-color: #000000 !important;
            color: {PALETTE["text_primary"]} !important;
        }}
        [data-testid="stExpander"] summary:hover {{
            background-color: #151515 !important;
        }}
        [data-testid="stExpanderDetails"] {{
            background-color: #000000 !important;
            border-top: 1px solid #262626 !important;
        }}

        /* Forms & Chat Messages */
        [data-testid="stForm"],
        [data-testid="stChatMessage"] {{
            background-color: #000000 !important;
            border: 1px solid #262626 !important;
            border-radius: 8px !important;
        }}

        /* Radio & Checkbox text */
        [data-testid="stRadio"] label,
        [data-testid="stCheckbox"] label {{
            color: {PALETTE["text_primary"]} !important;
        }}

        /* Code blocks & inline code */
        pre, code, [data-testid="stCodeBlock"], [data-testid="stCodeBlock"] pre {{
            background-color: #000000 !important;
            border-color: #262626 !important;
            color: {PALETTE["text_primary"]} !important;
        }}
        [data-testid="stCodeBlock"] {{
            border: 1px solid #262626 !important;
            border-radius: 8px !important;
        }}

        /* Alerts */
        [data-testid="stAlert"] {{
            background-color: #000000 !important;
            border: 1px solid #262626 !important;
            color: {PALETTE["text_primary"]} !important;
            border-radius: 8px !important;
        }}

        /* Plotly chart wrapper */
        [data-testid="stPlotlyChart"] {{
            background-color: #000000 !important;
            border: 1px solid #262626 !important;
            border-radius: 10px;
            padding: 0.35rem 0.35rem 0.1rem 0.35rem;
        }}

        /* Dividers */
        hr {{
            border-color: #262626 !important;
        }}

        /* Hide default Streamlit menu/footer chrome */
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand() -> None:
    """Render QuettaBIT product identity & Zippto dataset context in the pure-black sidebar."""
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
    """Render a consistent pure-black enterprise page header."""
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
    """Render a responsive row of pure-black (#000000) KPI cards with #262626 borders."""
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
    variant: str = "violet",
) -> None:
    """Render a structured executive finding card on pure black (#000000)."""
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
    """Apply uniform pure-black (#000000) enterprise styling to any Plotly figure."""
    top_margin = 76 if (title and show_legend) else (52 if title else 28)
    fig.update_layout(
        template="plotly_dark",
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
        paper_bgcolor="#000000",
        plot_bgcolor="#000000",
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
            bgcolor="#151515",
            bordercolor="#262626",
            font=dict(color=PALETTE["text_primary"], size=12, family="Inter, sans-serif"),
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor="#262626",
        tickfont=dict(color=PALETTE["text_secondary"], size=11),
        title_font=dict(color=PALETTE["text_secondary"], size=11),
    )
    fig.update_yaxes(
        gridcolor="#1C1C1C",
        zerolinecolor="#262626",
        tickfont=dict(color=PALETTE["text_secondary"], size=11),
        title_font=dict(color=PALETTE["text_secondary"], size=11),
    )
    return fig
