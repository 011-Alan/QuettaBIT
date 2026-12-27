"""Page 8: AI Business Analyst — Gemini Function Calling + Verified Python/DuckDB Tools."""

from __future__ import annotations

import json
import os

import streamlit as st

from src.ai_engine import ask_ai_analyst
from src.ui_components import get_app_state, get_db_connection, record_runtime_metric, render_page_header

# 1. Immediate header & UI controls (zero analytical work on initial page load!)
render_page_header(
    eyebrow="AI Decision Intelligence · Gemini Function Calling + Verified Python/SQL",
    title="QuettaBIT AI Business Analyst",
    subtitle=(
        "Ask natural-language questions about Zippto. Gemini selects strictly vetted analytical functions, "
        "Python & DuckDB compute every figure, and answers are delivered in a concise executive format."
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
        1. **Gemini Function Calling (No Unrestricted SQL):** Gemini selects only from 11 whitelisted Python/DuckDB functions with validated arguments.
        2. **Zero Number Fabrication:** Every metric originates strictly from verified tool outputs.
        3. **Graceful Offline Fallback:** If Gemini is unconfigured or unavailable, QuettaBIT runs the exact same verified analytical tools deterministically.
        """
    )
    user_key = st.text_input(
        "Optional Gemini API Key (session-only, never stored)",
        type="password",
        placeholder="Leave blank to use server secret or Verified Deterministic Mode",
        key="gemini_session_key",
    )

has_any_key = has_env_key or has_secret_key or bool(user_key.strip())

EXAMPLE_QUESTIONS = [
    "Why are night operations losing money?",
    "Which city loses the most money at night?",
    "Is free delivery actually profitable?",
    "What happens if night orders decrease by 20%?",
    "How much loss would occur over one year?",
    "What happens if store costs are reduced by 25%?",
    "Which hour band should management investigate first?",
    "Are night customers more valuable during the day?",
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
        placeholder="e.g., What happens if rider costs increase by 20%?",
    )
    submitted = st.form_submit_button("Analyze with Verified Data", type="primary")

# 2. Lazy execution: only fetch DB/state & run analytical tools when user asks a question
active_q = triggered_question or (q_input.strip() if submitted and q_input.strip() else None)
if active_q:
    with st.spinner("Running verified analytical tools & synthesising briefing..."):
        state = get_app_state()
        db = get_db_connection()
        res = ask_ai_analyst(
            active_q,
            db=db,
            bundle=state["bundle"],
            api_key_override=user_key if user_key.strip() else None,
        )
        record_runtime_metric("AI Analyst Response", res.get("duration_ms", 0.0), res.get("mode", "")[:24])
        st.session_state["gemini_last_status"] = {
            "connected": bool(res.get("gemini_connected")),
            "model": res.get("gemini_model"),
            "error": res.get("gemini_error"),
        }
        st.session_state["ai_history"].insert(0, {"question": active_q, "response": res})

# Honest connection status badge — NEVER claims Connected until an actual API call succeeds!
last_st = st.session_state.get("gemini_last_status")
if last_st and last_st.get("connected"):
    badge_cls = "qb-badge-verified"
    status_label = f"Gemini Verified ({last_st.get('model')})"
elif last_st and last_st.get("error"):
    badge_cls = "qb-badge-risk"
    status_label = f"Gemini Unavailable ({last_st.get('error')}) · Deterministic Engine Active"
elif has_any_key:
    badge_cls = "qb-badge-stat"
    status_label = "Gemini API Key Configured (Pending Verification — Ask a Question)"
else:
    badge_cls = "qb-badge-stat"
    status_label = "Verified Deterministic Engine (No Gemini API Key Set)"

st.markdown(f'<span class="qb-badge {badge_cls}">{status_label}</span>', unsafe_allow_html=True)
st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)

if not st.session_state["ai_history"]:
    st.info(
        "Select a question above or type your own. Try testing data honesty with an out-of-scope question "
        "(e.g., *'What is our SKU-level margin or competitor Blinkit's warehouse rent?'*)."
    )
else:
    for item in st.session_state["ai_history"]:
        q_txt = item["question"]
        r = item["response"]
        st.markdown("---")
        st.markdown(f"### Q: {q_txt}")
        st.caption(f"Engine: **{r['mode']}** · Latency: `{r.get('duration_ms', 0):.0f} ms`")

        if not r["can_answer"]:
            st.warning("Out-of-Scope / Data Unavailable")

        # Concise Finding / Reason / Impact / Action summary card
        summary_lines = []
        if r.get("finding"):
            summary_lines.append(f"**Finding:** {r['finding']}")
        if r.get("reason"):
            summary_lines.append(f"**Reason:** {r['reason']}")
        if r.get("impact"):
            summary_lines.append(f"**Impact:** {r['impact']}")
        if r.get("action"):
            summary_lines.append(f"**Action:** {r['action']}")
        if summary_lines:
            st.markdown("  \n".join(summary_lines))

        # Supporting details collapsed cleanly on demand
        has_details = any(
            r.get(k) for k in ("verified_findings", "statistical_findings", "hypotheses", "recommendations", "assumptions_and_limitations")
        )
        if has_details:
            with st.expander("Supporting Metrics, Statistical Tests & Assumptions", expanded=False):
                if r.get("verified_findings"):
                    st.markdown('<span class="qb-badge qb-badge-verified">VERIFIED METRICS</span>', unsafe_allow_html=True)
                    for b in r["verified_findings"]:
                        st.markdown(f"- {b}")
                if r.get("statistical_findings"):
                    st.markdown('<span class="qb-badge qb-badge-stat">STATISTICAL TESTS</span>', unsafe_allow_html=True)
                    for b in r["statistical_findings"]:
                        st.markdown(f"- {b}")
                if r.get("hypotheses"):
                    st.markdown('<span class="qb-badge qb-badge-hyp">HYPOTHESES</span>', unsafe_allow_html=True)
                    for b in r["hypotheses"]:
                        st.markdown(f"- {b}")
                if r.get("recommendations"):
                    st.markdown('<span class="qb-badge qb-badge-sim">RECOMMENDATIONS</span>', unsafe_allow_html=True)
                    for b in r["recommendations"]:
                        st.markdown(f"- {b}")
                if r.get("assumptions_and_limitations"):
                    st.markdown('<span class="qb-badge qb-badge-risk">ASSUMPTIONS &amp; LIMITATIONS</span>', unsafe_allow_html=True)
                    for b in r["assumptions_and_limitations"]:
                        st.markdown(f"- {b}")

        if r["supporting_payloads"]:
            with st.expander("Inspect Analytical Functions, Filters & Raw Evidence", expanded=False):
                st.caption(f"Tool Selection: **{r.get('tools_selected_by', 'Deterministic Router')}**")
                for p in r["supporting_payloads"]:
                    st.markdown(
                        f"**Function:** `{p['function']}`  \n"
                        f"**Time Period:** {p['time_period']}  \n"
                        f"**Filters:** {p['filters']}"
                    )
                    if "sql" in p:
                        st.code(p["sql"], language="sql")
                    st.code(json.dumps(p, indent=2, default=str)[:4000], language="json")
