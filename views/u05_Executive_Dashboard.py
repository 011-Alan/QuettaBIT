"""Universal BI — Dynamic Auto-Generated Dashboard, Exploratory Analysis & Contextual Ask AI."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import PALETTE
from src.ui_components import (
    apply_plotly_theme,
    get_universal_workspace,
    render_ask_ai_popover,
    render_kpi_row,
    render_page_header,
)
from src.universal.dashboard_gen import build_dynamic_dashboard
from src.universal.profiler import classify_columns

ws = get_universal_workspace()

render_page_header(
    eyebrow="Universal BI · Adaptive Executive Dashboard & Explorer",
    title="Dynamic Auto-Generated Dashboard",
    subtitle=(
        "Automatically selects relevant KPIs and charts tailored to your dataset's schema, "
        "explains every visual choice, supports custom component selection, and embeds contextual 'Ask AI about this' everywhere."
    ),
)

rec = ws.get_active()
if rec is None:
    st.info("Import a dataset on **Home** (or load a sample workspace) to generate your tailored dashboard.")
    st.stop()

# Top bar: Dataset selector + View mode switcher
tc1, tc2 = st.columns([1.4, 2.0])
with tc1:
    ds_names = list(ws.datasets.keys())
    sel_ds = st.selectbox("Active Dataset", options=ds_names, index=ds_names.index(rec.name), key="dash_ds")
    ws.active_dataset_name = sel_ds
    rec = ws.datasets[sel_ds]
with tc2:
    dash_mode = st.radio(
        "Workspace View",
        options=["Executive Overview", "Exploratory Analysis", "DuckDB SQL Explorer"],
        horizontal=True,
        key="dash_view_mode",
    )

df = rec.active_df
roles = rec.profile["roles"] if (rec.profile and rec.profile.get("generated_at_version") == rec.version) else classify_columns(df)

# Dynamic adaptive filters based on actual dataset dimensions & dates
df_filtered = df
dims = [c for c in roles["dimensions"] if c in df.columns]
if dims:
    f_cols = st.columns(min(len(dims), 3))
    for idx_d, dcol in enumerate(dims[:3]):
        uniq_vals = sorted(df[dcol].dropna().astype(str).unique().tolist())
        if 1 < len(uniq_vals) <= 40:
            chosen_vals = f_cols[idx_d].multiselect(
                f"Filter {dcol}",
                options=uniq_vals,
                default=[],
                placeholder=f"All {dcol} ({len(uniq_vals)})",
                key=f"df_{rec.name}_{dcol}",
            )
            if chosen_vals:
                df_filtered = df_filtered[df_filtered[dcol].astype(str).isin(chosen_vals)]

if df_filtered.empty:
    st.warning("No rows match the current filters. Clear one or more filters above.")
    st.stop()

# ==========================================================================
# VIEW 1: EXECUTIVE OVERVIEW (DYNAMIC DASHBOARD + CUSTOMIZATION + ASK AI)
# ==========================================================================
if dash_mode == "Executive Overview":
    all_chart_choices = {
        "chart_timeseries": "Time-Series Trend",
        "chart_category_bar": "Category Comparison Bar",
        "chart_distribution": "Measure Distribution Histogram",
        "chart_scatter": "Bivariate Scatter Relationship",
        "chart_composition": "Stacked Composition Bar",
        "chart_correlation": "Measure Correlation Heatmap",
    }
    with st.expander("Customize Dashboard Components (Add / Remove Charts)", expanded=False):
        enabled_charts = st.multiselect(
            "Visible Chart Modules",
            options=list(all_chart_choices.keys()),
            default=list(all_chart_choices.keys()),
            format_func=lambda k: all_chart_choices[k],
            key=f"cust_charts_{rec.name}",
        )

    # Real component-construction status animation on first build or dataset edit
    build_sig = f"{rec.cache_key}:{len(df_filtered)}:{tuple(enabled_charts)}"
    is_new_build = st.session_state.get("last_dash_build_sig") != build_sig

    if is_new_build:
        with st.status(f"Assembling tailored dashboard for `{rec.name}`...", expanded=False) as sb:
            def _log_step(lbl: str, ms: float):
                st.write(f"- {lbl} `({ms} ms)`")

            dash = build_dynamic_dashboard(ws, rec, df_filtered, enabled_chart_ids=enabled_charts, on_step=_log_step)
            sb.update(label=f"Dashboard ready ({len(dash['kpis'])} KPIs · {len(dash['charts'])} charts · {dash['total_build_ms']} ms)", state="complete")
        st.session_state["last_dash_build_sig"] = build_sig
    else:
        dash = build_dynamic_dashboard(ws, rec, df_filtered, enabled_chart_ids=enabled_charts)

    # Render dynamic KPI cards (split neatly into 1 or 2 rows)
    kpis = dash["kpis"]
    if len(kpis) <= 4:
        render_kpi_row(kpis)
    else:
        render_kpi_row(kpis[:4])
        st.markdown("<div style='height: 0.65rem;'></div>", unsafe_allow_html=True)
        render_kpi_row(kpis[4:])

    # Contextual Ask AI for any KPI
    kpi_ai_cols = st.columns([1.4, 2.6])
    with kpi_ai_cols[0]:
        sel_kpi_lbl = st.selectbox("Inspect / Question a KPI", options=[k["label"] for k in kpis], key="dash_kpi_q_sel")
        sel_kpi_obj = next(k for k in kpis if k["label"] == sel_kpi_lbl)
    with kpi_ai_cols[1]:
        st.markdown("<div style='height: 1.55rem;'></div>", unsafe_allow_html=True)
        render_ask_ai_popover(
            context_id=f"kpi_{sel_kpi_obj['id']}",
            label=f"KPI: {sel_kpi_obj['label']}",
            context_payload=sel_kpi_obj,
            default_question=f"What is driving {sel_kpi_obj['label']} ({sel_kpi_obj['value']}) and what should I check next?",
        )

    # Render schema-adaptive charts in a clean 2-column grid with explanations & inline Ask AI
    st.markdown("<div class='qb-section-title'>Automatically Selected Visualisations</div>", unsafe_allow_html=True)
    charts = dash["charts"]
    if not charts:
        st.info("No numeric measures or enabled chart modules available for plotting.")
    else:
        for row_start in range(0, len(charts), 2):
            row_charts = charts[row_start : row_start + 2]
            cols = st.columns(len(row_charts))
            for col_slot, ch in zip(cols, row_charts):
                with col_slot:
                    st.plotly_chart(ch["figure"], use_container_width=True)
                    ec1, ec2 = st.columns([1.4, 1.0])
                    with ec1:
                        with st.expander(f"Why this chart? ({ch['chart_type']})", expanded=False):
                            st.markdown(f"**Columns Used:** `{', '.join(ch['columns_used'])}`")
                            st.markdown(f"**Aggregation:** {ch['aggregation']}")
                            st.markdown(f"**Why Selected:** {ch['why_selected']}")
                            st.markdown(f"**Key Finding:** {ch['finding']}")
                            st.markdown(f"**Limitations:** {ch['limitations']}")
                    with ec2:
                        render_ask_ai_popover(
                            context_id=f"chart_{ch['id']}_{rec.version}",
                            label=ch["chart_type"].split("(")[0].strip(),
                            context_payload={
                                "title": ch["title"],
                                "columns_used": ch["columns_used"],
                                "aggregation": ch["aggregation"],
                                "finding": ch["finding"],
                                "data_summary": ch["data_summary"],
                            },
                            default_question=f"What trend or anomaly does '{ch['title']}' reveal?",
                        )

# ==========================================================================
# VIEW 2: EXPLORATORY ANALYSIS (CUSTOM AD-HOC CHART BUILDER)
# ==========================================================================
elif dash_mode == "Exploratory Analysis":
    st.markdown("<div class='qb-section-title'>Custom Exploratory Chart Builder</div>", unsafe_allow_html=True)
    all_cols = list(df_filtered.columns)
    num_cols = roles["measures"] if roles["measures"] else all_cols

    b1, b2, b3, b4 = st.columns(4)
    chart_kind = b1.selectbox("Chart Type", options=["Bar (Aggregated)", "Line", "Box Plot", "Scatter", "Histogram"])
    x_col = b2.selectbox("X Axis", options=all_cols, index=0)
    y_col = b3.selectbox("Y Axis (Measure)", options=num_cols, index=0)
    agg_fn = b4.selectbox("Aggregation (for Bar/Line)", options=["sum", "mean", "median", "count"], index=0)

    fig = go.Figure()
    if chart_kind == "Bar (Aggregated)":
        g = df_filtered.groupby(x_col, dropna=False, observed=True)[y_col].agg(agg_fn).reset_index().sort_values(y_col, ascending=False).head(20)
        fig.add_trace(go.Bar(x=g[x_col].astype(str), y=g[y_col], marker_color=PALETTE["accent_turquoise"]))
    elif chart_kind == "Line":
        g = df_filtered.groupby(x_col, dropna=False, observed=True)[y_col].agg(agg_fn).reset_index().sort_values(x_col)
        fig.add_trace(go.Scatter(x=g[x_col], y=g[y_col], mode="lines+markers", line=dict(color=PALETTE["accent_violet"], width=2.4)))
    elif chart_kind == "Box Plot":
        top_x = df_filtered[x_col].astype(str).value_counts().head(10).index
        sub = df_filtered[df_filtered[x_col].astype(str).isin(top_x)]
        fig.add_trace(go.Box(x=sub[x_col].astype(str), y=pd.to_numeric(sub[y_col], errors="coerce"), marker_color=PALETTE["accent_violet"]))
    elif chart_kind == "Scatter":
        sub = df_filtered[[x_col, y_col]].dropna()
        if len(sub) > 3000:
            sub = sub.sample(3000, random_state=42)
        fig.add_trace(go.Scattergl(x=sub[x_col], y=sub[y_col], mode="markers", marker=dict(color=PALETTE["accent_turquoise"], opacity=0.7)))
    else:
        fig.add_trace(go.Histogram(x=pd.to_numeric(df_filtered[y_col], errors="coerce").dropna(), nbinsx=40, marker_color=PALETTE["accent_violet"]))

    fig.update_layout(xaxis_title=x_col, yaxis_title=f"{agg_fn.upper()}({y_col})" if chart_kind in ("Bar (Aggregated)", "Line") else y_col)
    apply_plotly_theme(fig, title=f"Exploratory {chart_kind}: {y_col} by {x_col}", height=420, show_legend=False)
    st.plotly_chart(fig, use_container_width=True)

# ==========================================================================
# VIEW 3: READ-ONLY DUCKDB SQL EXPLORER ACROSS ALL WORKSPACE TABLES
# ==========================================================================
else:
    st.markdown("<div class='qb-section-title'>Read-Only DuckDB SQL Explorer</div>", unsafe_allow_html=True)
    safe_tbl = "".join(c if (c.isalnum() or c == "_") else "_" for c in rec.name)
    avail_tables = ["".join(c if (c.isalnum() or c == "_") else "_" for c in n) for n in ws.datasets.keys()]
    st.caption(f"Registered DuckDB tables: `{', '.join(avail_tables)}` (SELECT / WITH read-only queries only)")
    default_sql = f"SELECT * FROM {safe_tbl} LIMIT 25;"
    sql_in = st.text_area("DuckDB SQL Query", value=default_sql, height=130)
    if st.button("Execute Read-Only Query", type="primary"):
        try:
            res_df = ws.run_duckdb_query(sql_in)
            st.success(f"Returned {len(res_df):,} rows × {len(res_df.columns)} columns.")
            st.dataframe(res_df, use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"SQL Error: {exc}")
