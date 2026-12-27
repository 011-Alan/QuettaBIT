"""Universal BI — Interactive Data Studio, Version Control, NL AI Editing & =AI() Formulas."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.ui_components import (
    get_universal_workspace,
    render_kpi_row,
    render_page_header,
)
from src.universal.studio import (
    apply_approved_proposal,
    evaluate_safe_column_formula,
    execute_ai_formula,
    propose_nl_transformation,
)

ws = get_universal_workspace()

render_page_header(
    eyebrow="Universal BI · Interactive Data Studio",
    title="Spreadsheet Editor, AI Transformations & =AI() Formula Bar",
    subtitle=(
        "Paginated spreadsheet editor with full version history (Original / Processed / User-Modified), "
        "safe calculated columns, approval-gated Gemini editing, and batched =AI() spreadsheet formulas."
    ),
)

rec = ws.get_active()
if rec is None:
    st.info("Import a dataset on **Home** to open it in Data Studio.")
    st.stop()

# Top control bar: Dataset switch + Undo / Redo / Restore / Export
c1, c2, c3, c4, c5 = st.columns([1.8, 0.8, 0.8, 1.1, 1.1])
with c1:
    ds_names = list(ws.datasets.keys())
    sel_ds = st.selectbox("Active Table", options=ds_names, index=ds_names.index(rec.name), key="studio_ds")
    ws.active_dataset_name = sel_ds
    rec = ws.datasets[sel_ds]
with c2:
    st.markdown("<div style='height: 1.65rem;'></div>", unsafe_allow_html=True)
    if st.button("Undo", disabled=not bool(rec.undo_stack), use_container_width=True):
        rec.undo()
        st.rerun()
with c3:
    st.markdown("<div style='height: 1.65rem;'></div>", unsafe_allow_html=True)
    if st.button("Redo", disabled=not bool(rec.redo_stack), use_container_width=True):
        rec.redo()
        st.rerun()
with c4:
    st.markdown("<div style='height: 1.65rem;'></div>", unsafe_allow_html=True)
    if st.button("Restore Original", use_container_width=True):
        rec.restore_original()
        st.rerun()
with c5:
    st.markdown("<div style='height: 1.65rem;'></div>", unsafe_allow_html=True)
    csv_data = rec.active_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Export CSV",
        data=csv_data,
        file_name=f"{rec.name}_v{rec.version}.csv",
        mime="text/csv",
        use_container_width=True,
    )

render_kpi_row(
    [
        {"label": "Active Version", "value": f"v{rec.version}", "delta": rec.processing_status, "tone": "pos"},
        {"label": "Active Rows × Cols", "value": f"{rec.n_rows:,} × {rec.n_cols}", "delta": f"Original: {len(rec.original_df):,} × {len(rec.original_df.columns)}", "tone": "neu"},
        {"label": "AI-Generated Columns", "value": f"{len(rec.ai_columns)}", "delta": ", ".join(rec.ai_columns[:2]) if rec.ai_columns else "Original columns preserved", "tone": "neu"},
        {"label": "Logged Transformations", "value": f"{len(rec.audit_trail)}", "delta": f"Undo depth: {len(rec.undo_stack)}", "tone": "neu"},
    ]
)

st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)

tab_grid, tab_ai_edit, tab_formula, tab_schema, tab_ver = st.tabs(
    [
        "Interactive Table Editor",
        "AI Natural-Language Editor",
        "=AI() Spreadsheet Formulas",
        "Columns & Calculated Fields",
        "Version Comparison & Audit",
    ]
)

# ==========================================================================
# TAB 1: PAGINATED SPREADSHEET TABLE EDITOR
# ==========================================================================
with tab_grid:
    df = rec.active_df
    f1, f2, f3, f4 = st.columns([1.6, 1.3, 1.1, 1.0])
    with f1:
        search_txt = st.text_input("Search rows (case-insensitive)", value="", placeholder="Search any cell...")
    with f2:
        visible_cols = st.multiselect(
            "Visible Columns", options=list(df.columns), default=list(df.columns), key=f"vis_{rec.name}_{rec.version}"
        )
    with f3:
        sort_col = st.selectbox("Sort By", options=["(Original Order)"] + list(df.columns), key=f"sort_{rec.name}")
    with f4:
        page_size = st.selectbox("Rows / Page", options=[25, 50, 100, 250], index=1)

    view_df = df.copy()
    if search_txt.strip():
        mask = view_df.astype(str).apply(lambda s: s.str.contains(search_txt.strip(), case=False, na=False)).any(axis=1)
        view_df = view_df[mask]
    if sort_col != "(Original Order)" and sort_col in view_df.columns:
        view_df = view_df.sort_values(sort_col, kind="mergesort")

    total_matched = len(view_df)
    total_pages = max((total_matched + page_size - 1) // page_size, 1)
    p_col1, p_col2 = st.columns([1.0, 3.0])
    page_num = p_col1.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1)
    start_i = (page_num - 1) * page_size
    end_i = min(start_i + page_size, total_matched)
    p_col2.caption(
        f"Displaying rows **{start_i + 1:,}–{end_i:,}** of **{total_matched:,}** matched rows "
        f"(paginated for low latency). Edit cells directly below and click **Save Table Edits**."
    )

    cols_to_show = visible_cols if visible_cols else list(df.columns)
    page_slice = view_df.iloc[start_i:end_i][cols_to_show]

    # Show Excel-style column letter legend so =AI("...", A2:E2) references are effortless!
    letter_map = " · ".join(f"**{chr(65 + i) if i < 26 else f'C{i+1}'}**=`{c}`" for i, c in enumerate(list(df.columns)[:12]))
    st.caption(f"Column Letters: {letter_map}")

    edited_slice = st.data_editor(
        page_slice,
        use_container_width=True,
        num_rows="dynamic",
        key=f"editor_{rec.name}_v{rec.version}_p{page_num}",
    )

    if st.button("Save Table Edits to Active Dataset", type="primary"):
        updated_full = df.copy()
        # Apply updates to existing row indices & append newly added rows
        common_idx = edited_slice.index.intersection(updated_full.index)
        for c in cols_to_show:
            updated_full.loc[common_idx, c] = edited_slice.loc[common_idx, c]
        # Detect deleted rows on this page
        deleted_idx = page_slice.index.difference(edited_slice.index)
        if len(deleted_idx):
            updated_full = updated_full.drop(index=deleted_idx)
        # Detect newly appended rows
        new_rows = edited_slice.loc[edited_slice.index.difference(df.index)]
        if len(new_rows):
            updated_full = pd.concat([updated_full, new_rows], ignore_index=True)

        rec.push_change(
            updated_full.reset_index(drop=True),
            action="Manual Spreadsheet Edit",
            category="manual_edit",
            columns_affected=cols_to_show,
            details=f"Saved manual edits on page {page_num} ({len(deleted_idx)} deleted, {len(new_rows)} added).",
        )
        st.success("Saved edits cleanly! Downstream dashboards & insights will recalculate automatically.")
        st.rerun()

# ==========================================================================
# TAB 2: AI-ASSISTED NATURAL-LANGUAGE EDITING (APPROVAL-GATED)
# ==========================================================================
with tab_ai_edit:
    st.markdown("**Request a Data Transformation in Plain English**")
    st.caption(
        "Gemini/QuettaBIT proposes the exact transformation, affected columns, row impact, and risks BEFORE modifying any data."
    )
    e1, e2 = st.columns([1.0, 2.5])
    target_col = e1.selectbox("Optional Target Column", options=["(Auto-detect)"] + list(rec.active_df.columns))
    nl_prompt = e2.text_input(
        "Transformation Instruction",
        placeholder="e.g., Replace missing values in revenue using the median | Create a margin column using revenue minus cost | Remove duplicate records",
    )

    if st.button("Generate Transformation Proposal", type="primary") and nl_prompt.strip():
        prop = propose_nl_transformation(
            rec,
            nl_prompt.strip(),
            selected_column=None if target_col == "(Auto-detect)" else target_col,
            api_key_override=st.session_state.get("universal_gemini_key"),
        )
        st.session_state["studio_pending_proposal"] = prop

    prop = st.session_state.get("studio_pending_proposal")
    if prop:
        if prop["status"] == "error":
            st.error(prop["message"])
        elif prop["status"] == "explanation":
            st.info(f"**{prop['title']}**\n\n{prop['explanation']}")
            st.json(prop["details"], expanded=False)
        elif prop["status"] == "proposal":
            st.markdown(
                f"""
                <div class="qb-finding cyan">
                    <div class="qb-finding-tag">Proposed Transformation · Approval Required</div>
                    <div class="qb-finding-title">{prop['title']}</div>
                    <div class="qb-finding-body">
                        <strong>Columns Affected:</strong> {', '.join(prop.get('columns_affected', []))}<br/>
                        <strong>Records Affected:</strong> {prop.get('records_affected', 0):,}<br/>
                        <strong>Expected Outcome:</strong> {prop.get('expected_outcome', '')}<br/>
                        <strong>Potential Risks:</strong> {prop.get('potential_risks', '')}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            pa, pb = st.columns(2)
            if pa.button("Approve & Execute Transformation", type="primary", use_container_width=True):
                msg = apply_approved_proposal(rec, prop)
                st.session_state.pop("studio_pending_proposal", None)
                st.success(msg)
                st.rerun()
            if pb.button("Reject Proposal", use_container_width=True):
                st.session_state.pop("studio_pending_proposal", None)
                st.rerun()

# ==========================================================================
# TAB 3: SPREADSHEET-STYLE =AI("instruction", A2:E2) FORMULA BAR
# ==========================================================================
with tab_formula:
    st.markdown("**QuettaBIT Spreadsheet `=AI(...)` Formula Bar**")
    st.caption(
        'Write Excel-style AI formulas such as `=AI("Classify this row as high, medium or low value", A2:G2)` '
        'or `=AI("Summarise this record", A2:E2)`. Executes in batches (never 1 API call per cell) into a clearly labeled `[AI]` column—original columns are never overwritten.'
    )

    sample_formulas = [
        '=AI("Classify this record as High, Medium, or Low value", A2:G2)',
        '=AI("Summarise the key attributes of this row", A2:E2)',
        '=AI("Extract the primary category or region", A2:D2)',
    ]
    sf_cols = st.columns(3)
    for i, sf in enumerate(sample_formulas):
        if sf_cols[i].button(sf, key=f"sf_btn_{i}", use_container_width=True):
            st.session_state["ai_formula_input"] = sf

    fc1, fc2, fc3 = st.columns([2.6, 1.1, 0.9])
    formula_str = fc1.text_input(
        "Formula Bar",
        value=st.session_state.get("ai_formula_input", sample_formulas[0]),
        key="ai_formula_box",
    )
    out_col_name = fc2.text_input("New [AI] Column Name", value="classification")
    batch_rows = fc3.number_input("Rows to Process", min_value=1, max_value=100, value=min(20, max(rec.n_rows, 1)))

    if st.button("Execute Batched =AI() Formula", type="primary"):
        try:
            with st.spinner(f"Running batched =AI() formula across {batch_rows} rows..."):
                out = execute_ai_formula(
                    ws,
                    rec,
                    formula_str,
                    target_column_name=out_col_name,
                    apply_row_count=int(batch_rows),
                    api_key_override=st.session_state.get("universal_gemini_key"),
                )
            st.success(
                f"Populated `{out['column_created']}` across rows {out['row_range']} ({out['rows_processed']} cells) "
                f"in {out['duration_ms']} ms via **{out['engine_used']}**."
            )
            st.dataframe(out["preview"], use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Formula error: {exc}")

# ==========================================================================
# TAB 4: SCHEMA OPERATIONS (RENAME, CAST, DROP, CALCULATED COLUMNS)
# ==========================================================================
with tab_schema:
    sc1, sc2 = st.columns(2)
    with sc1:
        st.markdown("**Create Safe Calculated Column**")
        calc_name = st.text_input("New Column Name", placeholder="e.g., gross_margin")
        calc_expr = st.text_input("Arithmetic Expression", placeholder="e.g., revenue - discount - cost")
        if st.button("Add Calculated Column", type="primary") and calc_name.strip() and calc_expr.strip():
            try:
                series = evaluate_safe_column_formula(rec.active_df, calc_expr)
                new_df = rec.active_df.copy()
                new_df[calc_name.strip()] = series
                rec.push_change(
                    new_df,
                    action=f"Add Calculated Column `{calc_name.strip()}`",
                    category="manual_edit",
                    columns_affected=[calc_name.strip()],
                    details=f"`{calc_name.strip()}` = `{calc_expr}`",
                )
                st.success(f"Added `{calc_name.strip()}`!")
                st.rerun()
            except Exception as exc:
                st.error(f"Invalid formula: {exc}")

    with sc2:
        st.markdown("**Rename, Cast, or Drop Column**")
        op_col = st.selectbox("Select Column", options=list(rec.active_df.columns), key="schema_op_col")
        ren_to = st.text_input("Rename To", value=op_col, key=f"ren_{op_col}")
        cast_to = st.selectbox("Convert Data Type", options=["(Keep Current)", "float64", "int64", "string", "datetime"])
        b1, b2 = st.columns(2)
        if b1.button("Apply Column Update"):
            ndf = rec.active_df.copy()
            details = []
            if cast_to == "float64":
                ndf[op_col] = pd.to_numeric(ndf[op_col], errors="coerce")
                details.append("cast to float64")
            elif cast_to == "int64":
                ndf[op_col] = pd.to_numeric(ndf[op_col], errors="coerce").round().astype("Int64")
                details.append("cast to Int64")
            elif cast_to == "string":
                ndf[op_col] = ndf[op_col].astype(str)
                details.append("cast to string")
            elif cast_to == "datetime":
                ndf[op_col] = pd.to_datetime(ndf[op_col], errors="coerce", format="mixed")
                details.append("cast to datetime")
            if ren_to.strip() and ren_to.strip() != op_col:
                ndf = ndf.rename(columns={op_col: ren_to.strip()})
                details.append(f"renamed to {ren_to.strip()}")
            if details:
                rec.push_change(ndf, action="Schema Update", category="manual_edit", columns_affected=[op_col], details=", ".join(details))
                st.rerun()
        if b2.button("Drop Column"):
            if len(rec.active_df.columns) > 1:
                ndf = rec.active_df.drop(columns=[op_col])
                rec.push_change(ndf, action=f"Drop Column `{op_col}`", category="high_risk", columns_affected=[op_col], details=f"Removed `{op_col}`.")
                st.rerun()

# ==========================================================================
# TAB 5: VERSION COMPARISON & AUDIT TRAIL
# ==========================================================================
with tab_ver:
    v_comp = pd.DataFrame(
        [
            {"Version State": "1. Original Imported", "Rows": len(rec.original_df), "Columns": len(rec.original_df.columns), "Missing Cells": int(rec.original_df.isna().sum().sum())},
            {"Version State": "2. Processed Snapshot", "Rows": len(rec.processed_df), "Columns": len(rec.processed_df.columns), "Missing Cells": int(rec.processed_df.isna().sum().sum())},
            {"Version State": f"3. Active User-Modified (v{rec.version})", "Rows": len(rec.active_df), "Columns": len(rec.active_df.columns), "Missing Cells": int(rec.active_df.isna().sum().sum())},
        ]
    )
    st.dataframe(v_comp, use_container_width=True, hide_index=True)

    if rec.audit_trail:
        st.markdown("**Complete Transformation Audit Log**")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Timestamp": a.timestamp,
                        "Action": a.action,
                        "Category": a.category,
                        "AI Generated": "Yes" if a.is_ai_generated else "No",
                        "Rows": f"{a.rows_before:,} → {a.rows_after:,}",
                        "Details": a.details,
                    }
                    for a in reversed(rec.audit_trail)
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.caption("No edits recorded yet.")
