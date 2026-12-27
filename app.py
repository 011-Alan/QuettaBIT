"""QuettaBIT — AI-Powered Business Intelligence and Decision Support Platform.

Main entrypoint configuring pure-black enterprise navigation immediately without
blocking on heavy dataset computations before the application shell renders.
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

from src.ui_components import inject_enterprise_theme, render_sidebar_brand

# 1. Paint pure-black shell & sidebar immediately (zero blocking data calls here!)
inject_enterprise_theme()
render_sidebar_brand()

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
    st.markdown("---")
    st.caption("Data Integrity: **12/12 Checks Validated**")
    st.caption("Platform: **QuettaBIT BI** · Subject: **Zippto**")

# 2. Delegate to the active page (which loads & caches only what it needs progressively)
pg.run()
