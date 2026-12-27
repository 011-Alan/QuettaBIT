"""Universal BI — Animated 13-Stage Explainable Data Processing Journey & Cleaning Approval."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.ui_components import (
    get_universal_workspace,
    render_ask_ai_popover,
    render_kpi_row,
    render_page_header,
)
from src.universal.profiler import (
    apply_cleaning_recommendation,
    run_explainable_processing_journey,
)

ws = get_universal_workspace()

render_page_header(
    eyebrow="Universal BI · Explainable Data Processing Journey",
    title="Visual Processing Pipeline & Cleaning Decision Governance",
    subtitle=(
        "Watch QuettaBIT inspect, profile, and diagnose your dataset step-by-step in real time. "
        "Every cleaning recommendation cites statistical evidence, considers alternatives, and respects risk tiers."
    ),
)

rec = ws.get_active()
if rec is None:
    st.info("Import a dataset on **Home** first to launch the Explainable Data Processing Journey.")
    st.stop()

# Controls bar
c1, c2, c3, c4 = st.columns([1.4, 1.4, 1.1, 1.0])
with c1:
    ds_names = list(ws.datasets.keys())
    sel_ds = st.selectbox("Target Dataset", options=ds_names, index=ds_names.index(rec.name))
    ws.active_dataset_name = sel_ds
    rec = ws.datasets[sel_ds]
with c2:
    auto_safe = st.checkbox(
        "Auto-apply Safe Operations (duplicates, trim, date parse)",
        value=False,
        help="Recommended and High-Risk operations ALWAYS require manual approval below.",
    )
with c3:
    run_clicked = st.button("Run Processing Journey", type="primary", use_container_width=True)
with c4:
    if st.button("Undo Last Change", disabled=not bool(rec.undo_stack), use_container_width=True):
        rec.undo()
        st.rerun()

# Run real animated 13-stage journey using st.status + live progress bar (reflecting actual backend timings!)
if run_clicked or not rec.processing_stages:
    prog = st.progress(0.0, text="Starting 13-stage explainable processing journey...")
    with st.status(f"Processing `{rec.name}` ({rec.n_rows:,} rows × {rec.n_cols} cols)...", expanded=True) as status_box:

        def _on_stage(stage_obj):
            pct = stage_obj["stage_num"] / 13.0
            prog.progress(pct, text=f"Stage {stage_obj['stage_num']}/13: {stage_obj['title']} ({stage_obj['duration_ms']} ms)")
            st.write(f"**Stage {stage_obj['stage_num']:02d} · {stage_obj['title']}** — {stage_obj['summary']} `({stage_obj['duration_ms']} ms)`")

        run_explainable_processing_journey(ws, rec, auto_apply_safe=auto_safe, on_stage=_on_stage)
        status_box.update(label=f"Completed all 13 stages on `{rec.name}`", state="complete", expanded=False)
    prog.empty()

# Top summary KPIs
prof = rec.profile or {}
dom = prof.get("domain_info", {})
roles = prof.get("roles", {})
total_journey_ms = sum(s["duration_ms"] for s in rec.processing_stages)

render_kpi_row(
    [
        {
            "label": "Inferred Business Domain",
            "value": dom.get("domain", "General")[:20],
            "delta": f"Confidence: {dom.get('confidence', 'N/A')}",
            "tone": "pos",
        },
        {
            "label": "Total Pipeline Time",
            "value": f"{total_journey_ms:.1f} ms",
            "delta": "13 real timed backend stages",
            "tone": "neu",
        },
        {
            "label": "Cleaning Proposals",
            "value": f"{len(rec.cleaning_recommendations)}",
            "delta": f"Dataset version v{rec.version} · {len(rec.audit_trail)} logged ops",
            "tone": "neu",
        },
        {
            "label": "Detected Schema Roles",
            "value": f"{len(roles.get('measures', []))}M / {len(roles.get('dimensions', []))}D",
            "delta": f"{len(roles.get('dates', []))} dates · {len(roles.get('identifiers', []))} IDs",
            "tone": "neu",
        },
    ]
)

tab_stages, tab_clean, tab_cap = st.tabs(
    ["13-Stage Processing Timeline", "Explainable Cleaning Approval Queue", "Domain & Metric Capability Matrix"]
)

with tab_stages:
    for stg in rec.processing_stages:
        with st.expander(
            f"Stage {stg['stage_num']:02d} · {stg['title']}  —  {stg['status']} ({stg['duration_ms']} ms)",
            expanded=(stg["stage_num"] in (5, 8, 10)),
        ):
            st.markdown(f"**Operation:** {stg['operation']}")
            st.markdown(f"**Result:** {stg['summary']}")
            st.markdown(f"**Why This Method:** {stg['rationale']}")
            if stg["details"]:
                st.json(stg["details"], expanded=False)

with tab_clean:
    if not rec.cleaning_recommendations:
        st.success("No outstanding data quality issues detected on the active dataset!")
    else:
        tier_meta = {
            "safe_auto": ("SAFE AUTOMATIC", "qb-badge-verified"),
            "recommended": ("RECOMMENDED · APPROVAL REQUIRED", "qb-badge-stat"),
            "high_risk": ("HIGH-RISK · EXPLICIT CONFIRMATION", "qb-badge-risk"),
        }
        for idx, item in enumerate(rec.cleaning_recommendations):
            badge_lbl, badge_cls = tier_meta.get(item["risk_tier"], ("REVIEW", "qb-badge-hyp"))
            st.markdown(
                f"""
                <div class="qb-finding {'neg' if item['risk_tier']=='high_risk' else ('pos' if item['risk_tier']=='safe_auto' else 'cyan')}" style="margin-bottom: 0.65rem;">
                    <span class="qb-badge {badge_cls}">{badge_lbl}</span>
                    <div class="qb-finding-title" style="margin-top: 0.4rem;">{item['issue']} — Column `{item['column']}` ({item['affected_rows']:,} rows / {item['affected_pct']}%)</div>
                    <div class="qb-finding-body">
                        <strong>Selected Method:</strong> {item['method']}<br/>
                        <strong>Why Selected:</strong> {item['why_selected']}<br/>
                        <strong>Alternatives Considered:</strong> {item['alternatives']}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            ac1, ac2, ac3 = st.columns([1.2, 1.2, 2.0])
            with ac1:
                if item["risk_tier"] == "high_risk":
                    confirm = st.checkbox("Confirm high-risk action", key=f"hr_chk_{idx}_{rec.version}")
                    if st.button("Apply High-Risk Action", key=f"apply_clean_{idx}_{rec.version}", disabled=not confirm):
                        res = apply_cleaning_recommendation(rec, item)
                        run_explainable_processing_journey(ws, rec, auto_apply_safe=False)
                        st.success(f"Applied: {res['before']} → {res['after']}")
                        st.rerun()
                else:
                    if st.button("Approve & Apply", key=f"apply_clean_{idx}_{rec.version}", type="primary"):
                        res = apply_cleaning_recommendation(rec, item)
                        run_explainable_processing_journey(ws, rec, auto_apply_safe=False)
                        st.success(f"Applied: {res['before']} → {res['after']}")
                        st.rerun()
            with ac2:
                render_ask_ai_popover(
                    context_id=f"clean_{idx}_{item['id']}",
                    label=f"Ask AI about `{item['column']}`",
                    context_payload=item,
                    default_question=f"Why was '{item['method']}' recommended over alternatives for `{item['column']}`?",
                )

    if rec.audit_trail:
        st.markdown("<div class='qb-section-title'>Transformation Audit Trail</div>", unsafe_allow_html=True)
        audit_rows = [
            {
                "Time": a.timestamp,
                "Action": a.action,
                "Tier": a.category,
                "Columns": ", ".join(a.columns_affected[:4]),
                "Rows": f"{a.rows_before:,} → {a.rows_after:,}",
                "Details": a.details,
            }
            for a in reversed(rec.audit_trail)
        ]
        st.dataframe(pd.DataFrame(audit_rows), use_container_width=True, hide_index=True)

with tab_cap:
    caps = dom.get("metric_capabilities", {})
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown('<span class="qb-badge qb-badge-verified">DIRECTLY SUPPORTED</span>', unsafe_allow_html=True)
        for m in caps.get("directly_supported", []):
            st.markdown(f"- {m}")
        st.markdown('<span class="qb-badge qb-badge-sim">RELIABLY DERIVED</span>', unsafe_allow_html=True)
        for m in caps.get("reliably_derived", []):
            st.markdown(f"- {m}")
    with col_b:
        st.markdown('<span class="qb-badge qb-badge-hyp">REQUIRES ADDITIONAL DATA</span>', unsafe_allow_html=True)
        for m in caps.get("requires_additional", []):
            st.markdown(f"- {m}")
        st.markdown('<span class="qb-badge qb-badge-risk">CANNOT BE CALCULATED</span>', unsafe_allow_html=True)
        for m in caps.get("cannot_calculate", []):
            st.markdown(f"- {m}")
