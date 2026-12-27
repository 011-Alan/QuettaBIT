"""Universal BI — Central Data Workspace & Multi-Dataset Relationship Discovery."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.ui_components import (
    get_universal_workspace,
    render_kpi_row,
    render_page_header,
)
from src.universal.profiler import lightweight_profile
from src.universal.relationships import discover_relationships, execute_validated_join
from src.universal.workspace import ingest_bytes_into_workspace

ws = get_universal_workspace()

render_page_header(
    eyebrow="Universal BI · Data Workspace & Relationship Graph",
    title="Multi-Dataset Workspace & Join Validator",
    subtitle=(
        "Manage imported datasets, inspect lightweight column metadata before running heavy analytics, "
        "and discover validated cross-table primary/foreign key joins with row-expansion protection."
    ),
)

if not ws.datasets:
    st.info("No datasets imported yet. Go to **Home** to upload CSV/Excel/JSON/Parquet/ZIP files or load a sample workspace.")
    st.stop()

# Summary KPIs
render_kpi_row(
    [
        {
            "label": "Datasets in Workspace",
            "value": f"{len(ws.datasets)}",
            "delta": f"{sum(1 for r in ws.datasets.values() if r.selected_for_analysis)} selected for analysis",
            "tone": "pos",
        },
        {
            "label": "Combined Rows",
            "value": f"{sum(r.n_rows for r in ws.datasets.values()):,}",
            "delta": f"{sum(r.memory_mb for r in ws.datasets.values()):.2f} MB RAM",
            "tone": "neu",
        },
        {
            "label": "Discovered Relationships",
            "value": f"{len(ws.relationships)}",
            "delta": f"{len(ws.approved_joins)} materialized joins",
            "tone": "neu",
        },
        {
            "label": "Active Dataset",
            "value": ws.get_active().name[:18],
            "delta": f"v{ws.get_active().version} · {ws.get_active().processing_status}",
            "tone": "pos",
        },
    ]
)

st.markdown("<div class='qb-section-title'>Imported Datasets Inventory</div>", unsafe_allow_html=True)
st.dataframe(ws.metadata_table(), use_container_width=True, hide_index=True)

# Dataset Management Controls
st.markdown("<div class='qb-section-title'>Manage Active Dataset</div>", unsafe_allow_html=True)

ds_names = list(ws.datasets.keys())
c1, c2, c3, c4 = st.columns([1.4, 1.3, 1.0, 1.0])
with c1:
    chosen = st.selectbox(
        "Active Dataset",
        options=ds_names,
        index=ds_names.index(ws.active_dataset_name) if ws.active_dataset_name in ds_names else 0,
        key="dw_active_sel",
    )
    ws.active_dataset_name = chosen
rec = ws.datasets[chosen]

with c2:
    new_nm = st.text_input("Rename Dataset", value=rec.name, key=f"dw_rename_{rec.name}")
    if st.button("Apply Name", key="dw_rename_btn") and new_nm.strip() and new_nm.strip() != rec.name:
        ws.rename_dataset(rec.name, new_nm.strip())
        st.rerun()

with c3:
    rec.selected_for_analysis = st.checkbox(
        "Include in Workspace Analysis",
        value=rec.selected_for_analysis,
        key=f"dw_sel_{rec.name}",
    )
    if st.button("Remove Dataset", key="dw_remove_btn"):
        ws.remove_dataset(rec.name)
        st.rerun()

with c4:
    repl_file = st.file_uploader(
        "Replace Dataset File",
        type=["csv", "xlsx", "xls", "json", "parquet"],
        key=f"dw_repl_{rec.name}",
    )
    if repl_file is not None and st.button("Confirm Replace", key="dw_repl_btn"):
        ingest_bytes_into_workspace(ws, repl_file.getvalue(), repl_file.name, custom_name=rec.name, replace_if_exists=True)
        st.success(f"Replaced `{rec.name}` with `{repl_file.name}`.")
        st.rerun()

# Tabbed Preview, Metadata & Relationship Discovery
tab_prev, tab_meta, tab_rel = st.tabs(
    ["Lightweight Data Preview", "Column Metadata Inspector", "Multi-Dataset Relationship Discovery & Joins"]
)

with tab_prev:
    st.caption(f"Showing first 100 rows of `{rec.name}` ({rec.n_rows:,} total rows × {rec.n_cols} cols). Use **Data Studio** for full paginated editing.")
    st.dataframe(rec.active_df.head(100), use_container_width=True, hide_index=True)

with tab_meta:
    lp = lightweight_profile(rec.active_df)
    st.dataframe(pd.DataFrame(lp["columns_meta"]), use_container_width=True, hide_index=True)

with tab_rel:
    if len(ws.datasets) < 2:
        st.info("Import at least **2 datasets** (or load the 2-table *Retail E-Commerce* sample on Home) to discover cross-table primary/foreign key joins.")
    else:
        if st.button("Scan All Workspace Tables for Relationships", type="primary"):
            with st.spinner("Validating key uniqueness, overlap coverage, and cardinality..."):
                ws.relationships = discover_relationships(ws)

        if not ws.relationships:
            st.caption("Click **Scan All Workspace Tables for Relationships** above to inspect candidate joins.")
        else:
            rel_df = pd.DataFrame(ws.relationships)[
                [
                    "left_table", "left_column", "right_table", "right_column",
                    "relationship_type", "cardinality", "matching_keys",
                    "left_coverage_pct", "right_coverage_pct", "risk",
                ]
            ]
            st.dataframe(rel_df, use_container_width=True, hide_index=True)

            st.markdown("**Inspect & Materialize a Validated Join**")
            rel_labels = [
                f"{r['left_table']}.{r['left_column']} ↔ {r['right_table']}.{r['right_column']} ({r['cardinality']} · {r['risk']})"
                for r in ws.relationships
            ]
            sel_rel_idx = st.selectbox("Select Candidate Join", options=range(len(rel_labels)), format_func=lambda i: rel_labels[i])
            sel_rel = ws.relationships[sel_rel_idx]

            if sel_rel["risk"] == "High Fan-Out Risk":
                st.warning(f"**Fan-Out Warning:** {sel_rel['explanation']}")
            else:
                st.info(sel_rel["explanation"])

            jc1, jc2, jc3 = st.columns([1.0, 1.4, 1.0])
            join_how = jc1.selectbox("Join Type", options=["left", "inner", "outer"], index=0)
            out_name = jc2.text_input(
                "Output Joined Dataset Name",
                value=f"{sel_rel['left_table']}_x_{sel_rel['right_table']}",
            )
            if jc3.button("Approve & Create Joined Dataset", type="primary"):
                new_rec = execute_validated_join(ws, sel_rel, how=join_how, output_name=out_name.strip() or None)
                ws.active_dataset_name = new_rec.name
                st.success(f"Created validated joined dataset `{new_rec.name}` ({new_rec.n_rows:,} rows × {new_rec.n_cols} cols)!")
                st.rerun()

            if ws.approved_joins:
                st.markdown("**Workspace Relationship & Join History**")
                st.dataframe(pd.DataFrame(ws.approved_joins), use_container_width=True, hide_index=True)
