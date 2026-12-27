"""QuettaBIT — Dual-Mode Universal BI & Zippto Competition Decision Intelligence Platform.

Mode A: Universal BI (arbitrary multi-file datasets, explainable processing, Data Studio, =AI(),
        dynamic dashboards, decision intelligence, forecasting, scenarios, reports & telemetry).
Mode B: Zippto Competition (100% preserved competition workspace with all M1–M7 & Bonus deliverables).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

st.set_page_config(
    page_title="QuettaBIT — Decision Intelligence Platform",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)

from src.ui_components import inject_enterprise_theme

# 1. Paint strict pure-black (#000000) enterprise shell immediately (zero blocking!)
inject_enterprise_theme()

with st.sidebar:
    st.markdown(
        """
        <div class="qb-brand">
            <div class="qb-brand-title">
                <span class="qb-brand-dot"></span> QuettaBIT
            </div>
            <div class="qb-brand-sub">Every bit of data. A bigger picture.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    app_mode = st.radio(
        "Platform Mode",
        options=["Mode A · Universal BI", "Mode B · Zippto Competition"],
        index=0,
        key="quettabit_platform_mode",
        help="Switch cleanly between Universal Multi-File BI and the preserved Zippto Night Owl Competition workspace.",
    )

if app_mode.startswith("Mode A"):
    pages = {
        "Workspace": [
            st.Page("views/u01_Home.py", title="Home & Import", icon=":material/home:", default=True),
            st.Page("views/u02_Data_Workspace.py", title="Data Workspace & Joins", icon=":material/table_chart:"),
            st.Page("views/u03_Processing_Journey.py", title="Processing Journey", icon=":material/timeline:"),
            st.Page("views/u04_Data_Studio.py", title="Data Studio & =AI()", icon=":material/edit_note:"),
        ],
        "Intelligence": [
            st.Page("views/u05_Executive_Dashboard.py", title="Executive Dashboard", icon=":material/dashboard:"),
            st.Page("views/u06_Insights_Decisions.py", title="Insights & Decisions", icon=":material/psychology:"),
            st.Page("views/u07_Universal_AI_Analyst.py", title="AI Analyst", icon=":material/auto_awesome:"),
        ],
        "Output & System": [
            st.Page("views/u08_Reports_Settings.py", title="Reports & Telemetry", icon=":material/summarize:"),
        ],
    }
    context_html = """
        <div class="qb-context-pill">
            Mode: <strong>Universal BI</strong><br/>
            Engine: DuckDB · Pandas · Gemini
        </div>
    """
else:
    pages = {
        "Executive": [
            st.Page("views/01_Executive_Overview.py", title="Executive Overview", icon=":material/dashboard:", default=True),
            st.Page("views/02_Profitability.py", title="Profitability Intelligence", icon=":material/account_balance_wallet:"),
        ],
        "Analytics & Experimentation": [
            st.Page("views/03_Customer_Intelligence.py", title="Customer Intelligence", icon=":material/groups:"),
            st.Page("views/04_Experiment_Lab.py", title="Experiment Lab", icon=":material/science:"),
            st.Page("views/07_Forecast_and_Simulator.py", title="Forecast & Scenario Lab", icon=":material/trending_up:"),
        ],
        "Governance & AI": [
            st.Page("views/05_Data_Quality.py", title="Data Quality & Audit", icon=":material/verified_user:"),
            st.Page("views/06_Business_Questions.py", title="12 Business Questions", icon=":material/quiz:"),
            st.Page("views/08_AI_Analyst.py", title="AI Business Analyst", icon=":material/auto_awesome:"),
        ],
    }
    context_html = """
        <div class="qb-context-pill">
            Mode: <strong>Zippto Competition</strong><br/>
            Window: Aug 3 – Nov 22, 2026 (IST)<br/>
            Integrity: 12/12 Checks Validated
        </div>
    """

pg = st.navigation(pages)

with st.sidebar:
    st.markdown(context_html, unsafe_allow_html=True)
    st.caption("Platform: **QuettaBIT 2.0**")

pg.run()
