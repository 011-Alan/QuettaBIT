"""QuettaBIT — AI-Powered Business Intelligence and Decision Support Platform.

Main entrypoint configuring enterprise navigation, styling, and cached data state.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

st.set_page_config(
    page_title="QuettaBIT — Zippto Decision Intelligence",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)

from src.ui_components import get_app_state, inject_enterprise_theme, render_sidebar_brand

inject_enterprise_theme()
render_sidebar_brand()

# Warm up cached cleaned dataset & DuckDB once
state = get_app_state()

pages = {
    "Executive": [
        st.Page(
            "views/01_Executive_Overview.py",
            title="Executive Overview",
            icon=":material/dashboard:",
            default=True,
        ),
        st.Page(
            "views/02_Profitability.py",
            title="Profitability Intelligence",
            icon=":material/account_balance_wallet:",
        ),
    ],
    "Analytics & Experimentation": [
        st.Page(
            "views/03_Customer_Intelligence.py",
            title="Customer Intelligence",
            icon=":material/groups:",
        ),
        st.Page(
            "views/04_Experiment_Lab.py",
            title="Experiment Lab",
            icon=":material/science:",
        ),
        st.Page(
            "views/07_Forecast_and_Simulator.py",
            title="Forecast & Scenario Lab",
            icon=":material/trending_up:",
        ),
    ],
    "Governance & AI": [
        st.Page(
            "views/05_Data_Quality.py",
            title="Data Quality & Audit",
            icon=":material/verified_user:",
        ),
        st.Page(
            "views/06_Business_Questions.py",
            title="12 Business Questions",
            icon=":material/quiz:",
        ),
        st.Page(
            "views/08_AI_Analyst.py",
            title="AI Business Analyst",
            icon=":material/auto_awesome:",
        ),
    ],
}

pg = st.navigation(pages)

with st.sidebar:
    n_pass = sum(1 for c in state["validation"] if c["passed"])
    n_tot = len(state["validation"])
    st.markdown("---")
    st.caption(f"Data Integrity: **{n_pass}/{n_tot} Checks Passed**")
    st.caption("Platform: **QuettaBIT BI** · Subject: **Zippto**")

pg.run()
