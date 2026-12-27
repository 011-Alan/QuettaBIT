"""Page 8: AI Business Analyst — On-Demand Lazy Execution over Verified Python/DuckDB Tools."""

from __future__ import annotations

import json
import os

import streamlit as st

from src.ai_engine import ask_ai_analyst
from src.ui_components import get_app_state, get_db_connection, record_runtime_metric, render_page_header

# 1. Immediate header & UI controls (zero analytical work on initial page load!)
render_page_header(
    eyebrow="AI Decision Intelligence · Gemini Interprets, Python & SQL Verify",
    title="QuettaBIT AI Business Analyst",
    subtitle=(
        "Ask natural-language business questions about Zippto. Every numerical figure is computed strictly "
        "by validated Python & DuckDB analytical functions—zero unrestricted SQL, zero fabricated figures."
    ),
)

has_env_key = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
has_secret_key = False
try:
    has_secret_key = "GEMINI_API_KEY" in st.secrets and bool(str(st.secrets["GEMINI_API_KEY"]).strip())
except Exception:
    has_secret_key = False

with st.expander("AI Engine Configuration & Reliability Guardrails", expanded=False):
    st.markdown(
        """
        **Architecture Guarantee:**
        1. **No Unrestricted SQL:** Questions route strictly to vetted analytical functions (`get_city_profitability`,
           `get_hourly_margin`, `get_customer_retention`, `get_experiment_results`, `get_weekly_trends`,
           `get_refund_analysis`, `run_scenario_analysis`, `get_forecast_summary`, `get_data_quality_summary`).
        2. **Zero Number Fabrication:** Gemini receives only verified JSON outputs from Python/DuckDB and synthesises
           structured narratives separating *Verified Findings*, *Statistical Findings*, *Hypotheses*, *Recommendations*, and *Limitations*.
        3. **Graceful Offline Fallback:** If no Gemini API key is configured, QuettaBIT automatically operates in
           *Verified Deterministic Engine* mode using the exact same verified analytical tools.
        """
    )
    user_key = st.text_input(
        "Optional Gemini API Key (session-only, never stored)",
        type="password",
        placeholder="Leave blank to use server secret or Verified Deterministic Mode",
        key="gemini_session_key",
    )

status_label = (
    "Gemini API Connected"
    if (has_env_key or has_secret_key or bool(user_key.strip()))
    else "Verified Deterministic Mode (Gemini API Key Optional)"
)
st.markdown(
    f'<span class="qb-badge qb-badge-verified">{status_label}</span>',
    unsafe_allow_html=True,
)
st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)

EXAMPLE_QUESTIONS = [
    "Why are night operations losing money?",
    "Which city should Zippto prioritise?",
    "Does free delivery improve customer retention?",
    "Are night customers more valuable?",
    "What happens if rider costs increase by 20%?",
    "Should Zippto continue midnight operations?",
    "Which hour band should management investigate first?",
    "What is driving the negative contribution margin?",
]

if "ai_history" not in st.session_state:
    st.session_state["ai_history"] = []

st.markdown("**Quick Executive Questions (1-Click Verified Analysis)**")
triggered_question = None
q_cols = st.columns(2)
for idx, ex_q in enumerate(EXAMPLE_QUESTIONS):
    if q_cols[idx % 2].button(ex_q, use_container_width=True, key=f"ex_q_{idx}"):
        triggered_question = ex_q

with st.form("ai_question_form", clear_on_submit=True):
    q_input = st.text_input(
        "Or Ask Any Custom Business Question",
        value="",
        placeholder="e.g., What happens if we end free delivery and consolidate Gurugram and Hyderabad to 2 stores?",
    )
    submitted = st.form_submit_button("Analyze with Verified Data", type="primary")

# 2. Lazy execution: only fetch DB/state & run analytical tools when user asks a question!
active_q = triggered_question or (q_input.strip() if submitted and q_input.strip() else None)
if active_q:
    with st.spinner("Executing verified Python/DuckDB functions and synthesising briefing..."):
        state = get_app_state()
        db = get_db_connection()
        res = ask_ai_analyst(
            active_q,
            db=db,
            bundle=state["bundle"],
            api_key_override=user_key if user_key.strip() else None,
        )
        record_runtime_metric("AI Analyst Response", res.get("duration_ms", 0.0), res.get("mode", "")[:24])
        st.session_state["ai_history"].insert(0, {"question": active_q, "response": res})

if not st.session_state["ai_history"]:
    st.info(
        "Select one of the executive questions above or type your own business question to run a verified briefing. "
        "Try also testing data honesty with an out-of-scope question (e.g., *'What is our SKU-level margin or competitor Blinkit's warehouse rent?'*)."
    )
else:
    for item in st.session_state["ai_history"]:
        q_txt = item["question"]
        r = item["response"]
        st.markdown("---")
        st.markdown(f"### Q: {q_txt}")
        st.caption(f"Engine: **{r['mode']}**")

        if not r["can_answer"]:
            st.warning("Out-of-Scope / Data Unavailable")

        if r["verified_findings"]:
            st.markdown('<span class="qb-badge qb-badge-verified">VERIFIED FINDINGS</span>', unsafe_allow_html=True)
            for bullet in r["verified_findings"]:
                st.markdown(f"- {bullet}")

        if r["statistical_findings"]:
            st.markdown('<span class="qb-badge qb-badge-stat">STATISTICAL FINDINGS</span>', unsafe_allow_html=True)
            for bullet in r["statistical_findings"]:
                st.markdown(f"- {bullet}")

        if r["hypotheses"]:
            st.markdown('<span class="qb-badge qb-badge-hyp">HYPOTHESES</span>', unsafe_allow_html=True)
            for bullet in r["hypotheses"]:
                st.markdown(f"- {bullet}")

        if r["recommendations"]:
            st.markdown('<span class="qb-badge qb-badge-sim">RECOMMENDATIONS</span>', unsafe_allow_html=True)
            for bullet in r["recommendations"]:
                st.markdown(f"- {bullet}")

        if r["assumptions_and_limitations"]:
            st.markdown('<span class="qb-badge qb-badge-risk">ASSUMPTIONS &amp; LIMITATIONS</span>', unsafe_allow_html=True)
            for bullet in r["assumptions_and_limitations"]:
                st.markdown(f"- {bullet}")

        if r["supporting_payloads"]:
            with st.expander("Inspect Verified Analytical Functions, Filters & Raw Evidence", expanded=False):
                for p in r["supporting_payloads"]:
                    st.markdown(
                        f"**Function:** `{p['function']}`  \n"
                        f"**Time Period:** {p['time_period']}  \n"
                        f"**Filters:** {p['filters']}"
                    )
                    if "sql" in p:
                        st.code(p["sql"], language="sql")
                    st.code(json.dumps(p, indent=2, default=str)[:4000], language="json")
