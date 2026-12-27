"""Universal BI — Home & Multi-File Onboarding Welcome Screen."""

from __future__ import annotations

import streamlit as st

from src.ui_components import (
    get_universal_workspace,
    render_kpi_row,
    render_page_header,
)
from src.universal.profiler import lightweight_profile
from src.universal.workspace import (
    ingest_bytes_into_workspace,
    inspect_excel_sheets,
    load_sample_workspace,
)

ws = get_universal_workspace()

render_page_header(
    eyebrow="QuettaBIT · Universal Decision Intelligence Platform",
    title="Every bit of data. A bigger picture.",
    subtitle=(
        "Import one or multiple business datasets (CSV, Excel, JSON, Parquet, or ZIP), watch QuettaBIT "
        "explain every cleaning decision, edit interactively with spreadsheet =AI() formulas, and generate "
        "verified dashboards, forecasts, and scenario simulations."
    ),
)

# Workspace live status strip
total_rows = sum(r.n_rows for r in ws.datasets.values())
total_mem = sum(r.memory_mb for r in ws.datasets.values())
active = ws.get_active()

render_kpi_row(
    [
        {
            "label": "Active Workspace Mode",
            "value": "Universal BI",
            "delta": "Isolated from Zippto Competition Mode",
            "tone": "pos",
        },
        {
            "label": "Imported Datasets",
            "value": f"{len(ws.datasets)}",
            "delta": f"Active: {active.name}" if active else "Upload or load a sample below",
            "tone": "neu",
        },
        {
            "label": "Total Workspace Rows",
            "value": f"{total_rows:,}",
            "delta": f"{total_mem:.2f} MB in memory",
            "tone": "neu",
        },
        {
            "label": "Supported Formats",
            "value": "6 Formats",
            "delta": "CSV · XLSX · XLS · JSON · Parquet · ZIP",
            "tone": "neu",
        },
    ]
)

st.markdown("<div class='qb-section-title'>1. Import One or Multiple Datasets</div>", unsafe_allow_html=True)

up_col, sample_col = st.columns([1.45, 1.0])

with up_col:
    uploaded_files = st.file_uploader(
        "Upload CSV, XLSX, XLS, JSON, Parquet, or ZIP archives (multi-file supported)",
        type=["csv", "xlsx", "xls", "json", "parquet", "zip"],
        accept_multiple_files=True,
        key="home_multi_uploader",
    )

    if uploaded_files:
        # Check if any uploaded file is Excel with multiple sheets so user can pick worksheets!
        sheet_selections = {}
        for uf in uploaded_files:
            if uf.name.lower().endswith((".xlsx", ".xls")):
                sheets = inspect_excel_sheets(uf.getvalue(), uf.name)
                if len(sheets) > 1:
                    sheet_selections[uf.name] = st.multiselect(
                        f"Select worksheets from `{uf.name}`",
                        options=sheets,
                        default=sheets,
                        key=f"sheets_{uf.name}",
                    )

        custom_prefix = st.text_input(
            "Optional custom dataset name (applies when importing a single table)",
            value="",
            placeholder="Leave blank to use filename",
            key="home_custom_name",
        )

        if st.button("Import Selected Files into Data Workspace", type="primary", use_container_width=True):
            imported_names = []
            for uf in uploaded_files:
                try:
                    recs = ingest_bytes_into_workspace(
                        ws,
                        uf.getvalue(),
                        uf.name,
                        custom_name=custom_prefix.strip() if (custom_prefix.strip() and len(uploaded_files) == 1) else None,
                        selected_sheets=sheet_selections.get(uf.name),
                    )
                    for r in recs:
                        r.profile = {"lightweight": lightweight_profile(r.active_df), "generated_at_version": 0}
                        imported_names.append(f"`{r.name}` ({r.n_rows:,} × {r.n_cols})")
                except Exception as exc:
                    st.error(f"Failed to import `{uf.name}`: {exc}")
            if imported_names:
                st.success(f"Imported {len(imported_names)} dataset(s) with lightweight profile: " + ", ".join(imported_names))
                st.rerun()

with sample_col:
    st.markdown("**Or Launch an Instant Multi-Industry Sample Workspace**")
    st.caption(
        "Each sample includes realistic business schemas and planted quality anomalies so you can immediately "
        "test Processing Journey, Relationship Discovery, Data Studio, =AI() formulas, and Dynamic Dashboards."
    )
    if st.button("Load Retail E-Commerce (2 Tables: Orders + Customers)", use_container_width=True):
        recs = load_sample_workspace(ws, "retail_ecommerce")
        st.success(f"Loaded {len(recs)} related tables (`retail_orders`, `retail_customers`). Open Data Workspace or Processing Journey!")
        st.rerun()

    if st.button("Load Healthcare Clinic Operations (Wait Times & Readmissions)", use_container_width=True):
        recs = load_sample_workspace(ws, "healthcare_ops")
        st.success(f"Loaded `{recs[0].name}` ({recs[0].n_rows:,} visits).")
        st.rerun()

    if st.button("Load SaaS Finance P&L (24-Month Regional MRR & Costs)", use_container_width=True):
        recs = load_sample_workspace(ws, "saas_finance")
        st.success(f"Loaded `{recs[0].name}` ({recs[0].n_rows:,} monthly regional periods).")
        st.rerun()

# Show quick summary if datasets are already loaded
if ws.datasets:
    st.markdown("<div class='qb-section-title'>Active Workspace Datasets</div>", unsafe_allow_html=True)
    st.dataframe(ws.metadata_table(), use_container_width=True, hide_index=True)

    st.markdown("<div class='qb-section-title'>Recommended Next Steps</div>", unsafe_allow_html=True)
    n1, n2, n3 = st.columns(3)
    with n1:
        st.markdown(
            """
            <div class="qb-finding cyan">
                <div class="qb-finding-tag">Step 01 · Explainable Processing</div>
                <div class="qb-finding-title">Run the 13-Stage Processing Journey</div>
                <div class="qb-finding-body">Watch schema detection, missingness/skewness audits, join discovery, and approve explainable cleaning steps.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with n2:
        st.markdown(
            """
            <div class="qb-finding">
                <div class="qb-finding-tag">Step 02 · Data Studio &amp; =AI()</div>
                <div class="qb-finding-title">Edit Interactively &amp; Run =AI() Formulas</div>
                <div class="qb-finding-body">Edit cells, create calculated columns, apply natural-language edits with approval, and run batched spreadsheet AI formulas.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with n3:
        st.markdown(
            """
            <div class="qb-finding pos">
                <div class="qb-finding-tag">Step 03 · Decision Intelligence</div>
                <div class="qb-finding-title">Explore Dynamic Dashboard &amp; Scenarios</div>
                <div class="qb-finding-body">Inspect auto-selected KPIs &amp; charts, ask contextual AI about any metric, forecast time series, and simulate what-if levers.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
