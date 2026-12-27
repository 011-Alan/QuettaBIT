"""Universal BI — Conversational Gemini AI Analyst over Arbitrary Datasets."""

from __future__ import annotations

import json

import streamlit as st

from src.ui_components import get_universal_workspace, render_page_header
from src.universal.ai_assistant import ask_universal_ai, get_gemini_api_key
from src.universal.profiler import classify_columns

ws = get_universal_workspace()

render_page_header(
    eyebrow="Universal BI · Controlled Gemini Decision Analyst",
    title="Ask the Data — Universal AI Analyst",
    subtitle=(
        "Ask natural-language questions about any imported dataset. Python & DuckDB compute every metric "
        "and statistical test; Gemini interprets only verified tool outputs and never invents figures."
    ),
)

rec = ws.get_active()
if rec is None:
    st.info("Import a dataset on **Home** first to converse with QuettaBIT AI Analyst.")
    st.stop()

ds_names = list(ws.datasets.keys())
sel_ds = st.selectbox("Target Dataset", options=ds_names, index=ds_names.index(rec.name), key="uai_ds")
ws.active_dataset_name = sel_ds
rec = ws.datasets[sel_ds]

has_key = bool(get_gemini_api_key(st.session_state.get("universal_gemini_key")))
u_st = st.session_state.get("universal_gemini_last_status")
if u_st and u_st.get("connected"):
    badge_cls, badge_txt = "qb-badge-verified", f"Gemini Verified ({u_st.get('model')})"
elif u_st and u_st.get("error"):
    badge_cls, badge_txt = "qb-badge-risk", f"Gemini Unavailable ({u_st.get('error')}) · Deterministic Fallback"
elif has_key:
    badge_cls, badge_txt = "qb-badge-stat", "Gemini Key Configured (Pending Verification — Ask a Question)"
else:
    badge_cls, badge_txt = "qb-badge-stat", "Verified Deterministic Fallback (Configure GEMINI_API_KEY in Settings)"
st.markdown(f'<span class="qb-badge {badge_cls}">{badge_txt}</span>', unsafe_allow_html=True)
st.markdown("<div style='height: 0.65rem;'></div>", unsafe_allow_html=True)

roles = rec.profile["roles"] if rec.profile else classify_columns(rec.active_df)
m0 = roles["measures"][0] if roles["measures"] else (rec.active_df.columns[0] if len(rec.active_df.columns) else "value")
d0 = roles["dimensions"][0] if roles["dimensions"] else "group"

quick_qs = [
    f"Give me an executive overview of {rec.name} and key data quality risks.",
    f"Which {d0} contributes the most to {m0}?",
    f"Compare the top two {d0} groups on {m0} — is the difference statistically significant?",
    f"Profile the distribution and skewness of {m0}.",
]

st.markdown("**Quick Dataset-Aware Prompts**")
trig = None
qc = st.columns(2)
for i, qq in enumerate(quick_qs):
    if qc[i % 2].button(qq, key=f"uai_q_{i}", use_container_width=True):
        trig = qq

with st.form("uai_form", clear_on_submit=True):
    user_q = st.text_input(
        "Ask a Question About Your Active Dataset",
        placeholder=f"e.g., Why is {m0} higher in certain {d0} segments? Or test honesty by asking about weather/competitors!",
    )
    sub = st.form_submit_button("Analyze with Verified Tools", type="primary")

active_q = trig or (user_q.strip() if sub and user_q.strip() else None)
if active_q:
    with st.spinner("Running controlled Python tools & synthesising answer..."):
        res = ask_universal_ai(
            ws,
            rec,
            active_q,
            conversation_history=ws.ai_chat_history,
            api_key_override=st.session_state.get("universal_gemini_key"),
        )
        ws.ai_chat_history.insert(0, {"dataset": rec.name, "question": active_q, "response": res})
        st.session_state["universal_gemini_last_status"] = {
            "connected": bool(res.get("gemini_connected")),
            "model": res.get("gemini_model"),
            "error": res.get("gemini_error"),
        }

if not ws.ai_chat_history:
    st.info("Click one of the quick prompts above or enter a custom question to run a verified briefing.")
else:
    for item in ws.ai_chat_history[:12]:
        r = item["response"]
        st.markdown("---")
        st.markdown(f"### Q ({item['dataset']}): {item['question']}")
        st.caption(f"Engine: **{r['mode']}** · Latency: `{r['duration_ms']} ms`")

        if r["calculated_facts"]:
            st.markdown('<span class="qb-badge qb-badge-verified">CALCULATED FACTS (PYTHON / DUCKDB)</span>', unsafe_allow_html=True)
            for b in r["calculated_facts"]:
                st.markdown(f"- {b}")

        if r["ai_interpretation"]:
            st.markdown('<span class="qb-badge qb-badge-stat">AI INTERPRETATION</span>', unsafe_allow_html=True)
            for b in r["ai_interpretation"]:
                st.markdown(f"- {b}")

        if r["recommended_next_steps"]:
            st.markdown('<span class="qb-badge qb-badge-sim">RECOMMENDED NEXT STEPS</span>', unsafe_allow_html=True)
            for b in r["recommended_next_steps"]:
                st.markdown(f"- {b}")

        if r["limitations"]:
            st.markdown('<span class="qb-badge qb-badge-risk">LIMITATIONS &amp; SCOPE</span>', unsafe_allow_html=True)
            for b in r["limitations"]:
                st.markdown(f"- {b}")

        with st.expander("Inspect Verified Tool Payloads", expanded=False):
            st.code(json.dumps(r["payloads"], indent=2, default=str)[:4500], language="json")
