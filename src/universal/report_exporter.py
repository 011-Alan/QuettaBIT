"""Exportable Executive Report Generator for Universal BI workspaces."""

from __future__ import annotations

import time
from typing import Any, Dict, List

import pandas as pd

from src.universal.dashboard_gen import generate_dynamic_kpis
from src.universal.intelligence import generate_structured_insights
from src.universal.profiler import classify_columns, infer_business_domain
from src.universal.workspace import DatasetRecord, UniversalWorkspace


def build_executive_markdown_report(
    workspace: UniversalWorkspace, rec: DatasetRecord
) -> str:
    """Compile a clean, self-contained Markdown executive report from verified workspace results."""
    df = rec.active_df
    roles = rec.profile["roles"] if rec.profile else classify_columns(df)
    dom = rec.profile["domain_info"] if rec.profile else infer_business_domain(df, roles)
    kpis = generate_dynamic_kpis(df, roles, dom)
    insights = generate_structured_insights(workspace, rec)

    lines: List[str] = [
        f"# QuettaBIT Executive Intelligence Report — `{rec.name}`",
        "",
        f"- **Generated:** {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **Source File:** `{rec.source_filename}` ({rec.file_format})",
        f"- **Inferred Domain:** {dom['domain']} ({dom['confidence']} confidence)",
        f"- **Active Dimensions:** {rec.n_rows:,} rows × {rec.n_cols} columns (Version v{rec.version})",
        "",
        "---",
        "## 1. Key Performance Indicators (Verified)",
        "",
        "| KPI | Value | Detail |",
        "|---|---:|---|",
    ]
    for k in kpis:
        lines.append(f"| {k['label']} | **{k['value']}** | {k['delta']} |")

    lines.extend(["", "## 2. Automated Business Insights", ""])
    for idx, ins in enumerate(insights, start=1):
        lines.extend(
            [
                f"### {idx}. {ins['title']}",
                f"- **Observation:** {ins['observation']}",
                f"- **Evidence:** {ins['evidence']}",
                f"- **Possible Explanation:** {ins['possible_explanation']}",
                f"- **Business Implication:** {ins['implication']}",
                f"- **Recommended Next Step:** {ins['next_step']}",
                f"- **Limitations:** {ins['limitations']}",
                "",
            ]
        )

    lines.extend(["## 3. Data Cleaning & Transformation Audit Trail", ""])
    if rec.audit_trail:
        lines.append("| Timestamp | Action | Category | Columns | Rows Before → After | Details |")
        lines.append("|---|---|---|---|---|---|")
        for a in rec.audit_trail:
            cols = ", ".join(a.columns_affected[:4])
            lines.append(
                f"| {a.timestamp} | {a.action} | {a.category} | `{cols}` | {a.rows_before:,} → {a.rows_after:,} | {a.details} |"
            )
    else:
        lines.append("_No transformations applied yet — reporting directly on imported dataset._")

    lines.extend(["", "## 4. Metric Capability & Limitations Disclosure", ""])
    caps = dom["metric_capabilities"]
    lines.append("- **Directly Supported:** " + "; ".join(caps["directly_supported"]))
    if caps["reliably_derived"]:
        lines.append("- **Reliably Derived:** " + "; ".join(caps["reliably_derived"]))
    if caps["requires_additional"]:
        lines.append("- **Requires Additional Data:** " + "; ".join(caps["requires_additional"]))
    lines.append("- **Cannot Be Calculated:** " + "; ".join(caps["cannot_calculate"]))
    lines.append("")
    lines.append("_Report generated deterministically by QuettaBIT. All numerical values originate from Python/DuckDB._")
    return "\n".join(lines)
