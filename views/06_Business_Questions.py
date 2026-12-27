"""Page 6: All 12 Mandatory Business Questions — Cached DuckDB SQL Ledger."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.cached_queries import cached_business_questions
from src.ui_components import render_kpi_row, render_page_header

# 1. Render header immediately
render_page_header(
    eyebrow="Competition Mandatory Deliverables · SQL-Verified Answers",
    title="The 12 Business Questions — Verified Answer Ledger",
    subtitle=(
        "Every answer below is executed against QuettaBIT's in-memory DuckDB analytical engine "
        "on cleaned Zippto data, cached for instant access, and cross-verified against Pandas."
    ),
)

with st.spinner("Executing verified DuckDB business queries..."):
    questions = cached_business_questions()

render_kpi_row(
    [
        {
            "label": "Questions Answered",
            "value": f"{len(questions)} / 12",
            "delta": "100% SQL + Pandas cross-verified",
            "tone": "pos",
        },
        {
            "label": "Analytical Engine",
            "value": "DuckDB",
            "delta": "In-memory SQL on cleaned tables",
            "tone": "neu",
        },
        {
            "label": "Night Window",
            "value": "00:00–04:00",
            "delta": "Strictly IST (UTC +05:30 converted)",
            "tone": "neu",
        },
        {
            "label": "Launch Cutoff",
            "value": "28 Sep 2026",
            "delta": "00:00 IST (Weeks 9–16 = 56 nights)",
            "tone": "neu",
        },
    ]
)

st.markdown("<div class='qb-section-title'>Structured Summary Answer Table</div>", unsafe_allow_html=True)

summary_df = pd.DataFrame(
    [
        {
            "Q#": f"Q{q['q_num']:02d}",
            "Business Question": q["question"],
            "Verified Answer": q["answer"],
            "Key Filters & Denominator": q["filters"],
            "Executive Interpretation": q["interpretation"],
        }
        for q in questions
    ]
)

st.dataframe(summary_df, use_container_width=True, hide_index=True, height=465)

csv_bytes = summary_df.to_csv(index=False).encode("utf-8")
st.download_button(
    label="Download Verified 12-Question Answer Table (CSV)",
    data=csv_bytes,
    file_name="quettabit_zippto_12_business_questions.csv",
    mime="text/csv",
)

st.markdown(
    "<div class='qb-section-title'>Inspect Analytical Logic, DuckDB SQL &amp; Result Tables</div>",
    unsafe_allow_html=True,
)


@st.fragment
def _render_question_drawers() -> None:
    search_q = st.text_input(
        "Filter questions by keyword (e.g., refund, margin, duplicate, UTC, experiment)",
        value="",
        placeholder="Type keyword to filter...",
    )
    for q in questions:
        if search_q.strip():
            needle = search_q.strip().lower()
            hay = (q["question"] + " " + q["answer"] + " " + q["interpretation"]).lower()
            if needle not in hay:
                continue

        with st.expander(f"Q{q['q_num']:02d}. {q['question']}  —  {q['answer']}", expanded=(q["q_num"] == 6)):
            st.markdown(f"**Verified Answer:** `{q['answer']}`")
            st.markdown(f"**Filters & Scope:** {q['filters']}")
            st.markdown(f"**Analytical Interpretation:** {q['interpretation']}")

            tab_sql, tab_res = st.tabs(["DuckDB SQL Query", "Live Query Result"])
            with tab_sql:
                st.code(q["sql"], language="sql")
            with tab_res:
                st.dataframe(q["table"], use_container_width=True, hide_index=True)


_render_question_drawers()
