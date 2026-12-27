"""Universal BI — Executive Reports, Developer Performance Telemetry & Settings."""

from __future__ import annotations

import io
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import PALETTE
from src.ui_components import (
    apply_plotly_theme,
    get_universal_workspace,
    render_kpi_row,
    render_page_header,
)
from src.universal.ai_assistant import get_gemini_api_key
from src.universal.report_exporter import build_executive_markdown_report

ws = get_universal_workspace()

render_page_header(
    eyebrow="Universal BI · Reports, Telemetry & System Settings",
    title="Executive Reports, Performance Diagnostics & Configuration",
    subtitle=(
        "Generate downloadable executive intelligence reports, inspect real-time execution latency "
        "across every pipeline stage, and manage API keys and workspace state securely."
    ),
)

tab_rep, tab_perf, tab_set = st.tabs(
    ["Reports & Dataset Exports", "Developer Performance Telemetry", "Settings & API Configuration"]
)

with tab_rep:
    rec = ws.get_active()
    if rec is None:
        st.info("Import a dataset on **Home** to generate executive reports and clean exports.")
    else:
        ds_names = list(ws.datasets.keys())
        sel_ds = st.selectbox("Dataset for Report & Export", options=ds_names, index=ds_names.index(rec.name), key="rep_ds")
        rec = ws.datasets[sel_ds]

        md_report = build_executive_markdown_report(ws, rec)

        ex1, ex2, ex3 = st.columns(3)
        ex1.download_button(
            "Download Executive Report (.md)",
            data=md_report.encode("utf-8"),
            file_name=f"quettabit_report_{rec.name}_v{rec.version}.md",
            mime="text/markdown",
            type="primary",
            use_container_width=True,
        )
        ex2.download_button(
            "Download Active Dataset (.csv)",
            data=rec.active_df.to_csv(index=False).encode("utf-8"),
            file_name=f"{rec.name}_v{rec.version}.csv",
            mime="text/csv",
            use_container_width=True,
        )
        pq_buf = io.BytesIO()
        rec.active_df.to_parquet(pq_buf, index=False)
        ex3.download_button(
            "Download Active Dataset (.parquet)",
            data=pq_buf.getvalue(),
            file_name=f"{rec.name}_v{rec.version}.parquet",
            mime="application/octet-stream",
            use_container_width=True,
        )

        st.markdown("<div class='qb-section-title'>Live Executive Report Preview</div>", unsafe_allow_html=True)
        st.markdown(md_report)

with tab_perf:
    st.markdown("**Real-Time Internal Performance Telemetry (Measured Execution Latencies)**")
    if not ws.perf_log:
        st.caption("No Universal BI operations recorded yet. Import a dataset or run Processing Journey to populate live telemetry.")
    else:
        perf_df = pd.DataFrame(ws.perf_log)
        render_kpi_row(
            [
                {"label": "Logged Operations", "value": f"{len(perf_df)}", "delta": "Real measured timings (no mock data)", "tone": "neu"},
                {"label": "Median Latency", "value": f"{perf_df['duration_ms'].median():.1f} ms", "delta": f"Mean: {perf_df['duration_ms'].mean():.1f} ms", "tone": "pos"},
                {"label": "Fastest Operation", "value": f"{perf_df['duration_ms'].min():.1f} ms", "delta": str(perf_df.loc[perf_df['duration_ms'].idxmin(), 'stage'])[:22], "tone": "pos"},
                {"label": "Slowest Operation", "value": f"{perf_df['duration_ms'].max():.1f} ms", "delta": str(perf_df.loc[perf_df['duration_ms'].idxmax(), 'stage'])[:22], "tone": "warn"},
            ]
        )
        st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)
        fig_p = go.Figure(
            go.Bar(
                x=perf_df["stage"].tail(20),
                y=perf_df["duration_ms"].tail(20),
                marker_color=PALETTE["accent_turquoise"],
                text=[f"{v:.1f} ms" for v in perf_df["duration_ms"].tail(20)],
                textposition="outside",
            )
        )
        fig_p.update_layout(yaxis_title="Execution Time (ms)", xaxis_tickangle=-25)
        apply_plotly_theme(fig_p, title="Recent Backend Operation Latencies (ms)", height=360, show_legend=False)
        st.plotly_chart(fig_p, use_container_width=True)
        st.dataframe(perf_df.iloc[::-1], use_container_width=True, hide_index=True)

with tab_set:
    st.markdown("**Gemini API Configuration**")
    env_present = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    active_key = get_gemini_api_key(st.session_state.get("universal_gemini_key"))
    st.markdown(
        f"- Server Environment Variable (`GEMINI_API_KEY`): **{'Configured' if env_present else 'Not Set'}**\n"
        f"- Active Session Status: **{'Connected (Gemini 2.5 Flash)' if active_key else 'Offline Fallback Mode (Deterministic Python/DuckDB)'}**"
    )
    sess_key = st.text_input(
        "Session-Only Gemini API Key (optional, stored only in volatile browser session memory)",
        type="password",
        value=st.session_state.get("universal_gemini_key", ""),
        placeholder="Paste GEMINI_API_KEY here or configure st.secrets['GEMINI_API_KEY'] in Streamlit Community Cloud",
    )
    if st.button("Save Session Key"):
        st.session_state["universal_gemini_key"] = sess_key.strip()
        st.success("Updated session Gemini API key.")
        st.rerun()

    st.markdown("---")
    st.markdown("**Workspace Reset & Security**")
    st.caption(
        "Security controls active: ZIP path-traversal & zip-bomb limits, read-only DuckDB SQL guards, "
        "AST-only calculated column formulas (zero eval), and immutable original dataset preservation."
    )
    if st.button("Clear All Universal BI Datasets (Zippto Competition Mode Unaffected)"):
        st.session_state.pop("universal_workspace", None)
        st.success("Universal BI workspace reset cleanly.")
        st.rerun()
