"""Automatic Schema-Adaptive Dashboard & Chart Generation Engine for Universal BI."""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.config import PALETTE
from src.ui_components import apply_plotly_theme
from src.universal.profiler import classify_columns, infer_business_domain
from src.universal.workspace import DatasetRecord, UniversalWorkspace


def _fmt_number(val: float, col_name: str = "") -> str:
    low = col_name.lower()
    is_currency = any(h in low for h in ("rev", "gmv", "sales", "price", "cost", "profit", "margin", "spend", "mrr", "arr", "amount", "discount"))
    is_pct = "pct" in low or "rate" in low or "%" in low
    sign = "-" if val < 0 else ""
    av = abs(val)
    if is_pct:
        return f"{val:.2f}%"
    prefix = "$" if is_currency else ""
    if av >= 1e9:
        return f"{sign}{prefix}{av / 1e9:.2f}B"
    if av >= 1e6:
        return f"{sign}{prefix}{av / 1e6:.2f}M"
    if av >= 1e3:
        return f"{sign}{prefix}{av / 1e3:.1f}k"
    return f"{sign}{prefix}{av:,.2f}"


def generate_dynamic_kpis(df: pd.DataFrame, roles: Dict[str, Any], domain_info: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Automatically generate 4–7 verified KPI cards strictly supported by the active dataset."""
    kpis: List[Dict[str, Any]] = [
        {
            "id": "kpi_records",
            "label": "Total Records",
            "value": f"{len(df):,}",
            "delta": f"{len(df.columns)} columns · {domain_info['domain']}",
            "tone": "neu",
            "explanation": "Exact row count of the currently filtered active dataset.",
            "columns_used": [],
        }
    ]

    key_cols = domain_info.get("key_columns", {})
    entity_col = key_cols.get("entity_id")
    if entity_col and entity_col in df.columns:
        uniq = int(df[entity_col].nunique(dropna=True))
        rep_rate = float((df.groupby(entity_col).size() >= 2).mean() * 100.0) if uniq > 0 else 0.0
        kpis.append(
            {
                "id": f"kpi_entities_{entity_col}",
                "label": f"Unique {entity_col.replace('_', ' ').title()}",
                "value": f"{uniq:,}",
                "delta": f"Repeat rate: {rep_rate:.1f}% (2+ records)",
                "tone": "pos" if rep_rate >= 30 else "neu",
                "explanation": f"Distinct non-null entities in `{entity_col}` and percentage appearing 2+ times.",
                "columns_used": [entity_col],
            }
        )

    # Top numeric measures (up to 4)
    seen_measures: List[str] = []
    priority_list = [
        key_cols.get("revenue"),
        key_cols.get("profit"),
        key_cols.get("cost"),
    ] + roles["measures"]

    for m in priority_list:
        if not m or m not in df.columns or m in seen_measures:
            continue
        if len(kpis) >= 6:
            break
        s = pd.to_numeric(df[m], errors="coerce").dropna()
        if s.empty:
            continue
        seen_measures.append(m)
        is_rate = any(h in m.lower() for h in ("rate", "pct", "rating", "score", "days", "minutes", "time"))
        val = float(s.mean()) if is_rate else float(s.sum())
        agg_label = "Mean" if is_rate else "Total"
        sub = f"Median: {_fmt_number(float(s.median()), m)}" if is_rate else f"Avg / Row: {_fmt_number(float(s.mean()), m)}"
        tone = "pos" if ("profit" in m.lower() or "margin" in m.lower()) and val > 0 else (
            "neg" if ("profit" in m.lower() or "margin" in m.lower()) and val < 0 else "neu"
        )
        kpis.append(
            {
                "id": f"kpi_{m}",
                "label": f"{agg_label} {m.replace('_', ' ').title()}",
                "value": _fmt_number(val, m),
                "delta": sub,
                "tone": tone,
                "explanation": f"{agg_label} computed over {len(s):,} non-null observations in `{m}`.",
                "columns_used": [m],
            }
        )

    # Derived margin KPI if revenue & cost exist without explicit profit column
    rev_c, cost_c, prof_c = key_cols.get("revenue"), key_cols.get("cost"), key_cols.get("profit")
    if rev_c and cost_c and not prof_c and rev_c in df.columns and cost_c in df.columns and len(kpis) < 7:
        rev_s = pd.to_numeric(df[rev_c], errors="coerce").sum()
        cost_s = pd.to_numeric(df[cost_c], errors="coerce").sum()
        margin = float(rev_s - cost_s)
        pct = (margin / rev_s * 100.0) if rev_s else 0.0
        kpis.append(
            {
                "id": "kpi_derived_margin",
                "label": "Derived Gross Margin",
                "value": _fmt_number(margin, "profit"),
                "delta": f"{pct:.1f}% of {rev_c} ({rev_c} − {cost_c})",
                "tone": "pos" if margin >= 0 else "neg",
                "explanation": f"Deterministically derived as SUM({rev_c}) − SUM({cost_c}).",
                "columns_used": [rev_c, cost_c],
            }
        )

    # Data completeness KPI
    comp_pct = float((1.0 - df.isna().mean().mean()) * 100.0) if len(df) else 100.0
    if len(kpis) < 7:
        kpis.append(
            {
                "id": "kpi_completeness",
                "label": "Data Completeness",
                "value": f"{comp_pct:.1f}%",
                "delta": f"{int(df.isna().sum().sum()):,} missing cells",
                "tone": "pos" if comp_pct >= 98 else ("warn" if comp_pct >= 90 else "neg"),
                "explanation": "Share of non-null cells across all columns in the active slice.",
                "columns_used": list(df.columns),
            }
        )

    return kpis[:7]


def build_dynamic_dashboard(
    workspace: UniversalWorkspace,
    rec: DatasetRecord,
    df_filtered: pd.DataFrame,
    enabled_chart_ids: Optional[List[str]] = None,
    on_step: Optional[Callable[[str, float], None]] = None,
) -> Dict[str, Any]:
    """Dynamically construct KPIs & schema-matched Plotly charts with real timing telemetry."""
    t_total = time.perf_counter()

    def _emit(step_label: str, t0: float) -> float:
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if on_step:
            on_step(step_label, ms)
        return ms

    t0 = time.perf_counter()
    if rec.profile and rec.profile.get("generated_at_version") == rec.version:
        roles = rec.profile["roles"]
        domain_info = rec.profile["domain_info"]
    else:
        roles = classify_columns(rec.active_df)
        domain_info = infer_business_domain(rec.active_df, roles)
    _emit("Identified schema roles & business metrics", t0)

    t0 = time.perf_counter()
    kpis = generate_dynamic_kpis(df_filtered, roles, domain_info)
    _emit(f"Computed {len(kpis)} verified KPI cards", t0)

    charts: List[Dict[str, Any]] = []
    dates = [c for c in roles["dates"] if c in df_filtered.columns]
    measures = [c for c in roles["measures"] if c in df_filtered.columns]
    dims = [c for c in roles["dimensions"] if c in df_filtered.columns]

    def _want(cid: str) -> bool:
        return enabled_chart_ids is None or cid in enabled_chart_ids

    # Chart 1: Time-Series Line Chart (if date + measure exist)
    if dates and measures and _want("chart_timeseries"):
        t0 = time.perf_counter()
        dcol, mcol = dates[0], measures[0]
        tmp = df_filtered[[dcol, mcol]].copy()
        tmp[dcol] = pd.to_datetime(tmp[dcol], errors="coerce", format="mixed")
        tmp[mcol] = pd.to_numeric(tmp[mcol], errors="coerce")
        tmp = tmp.dropna()
        if len(tmp) >= 3:
            span_days = (tmp[dcol].max() - tmp[dcol].min()).days
            freq = "ME" if span_days > 365 else ("W-MON" if span_days > 75 else "D")
            freq_label = "Monthly" if freq == "ME" else ("Weekly" if freq == "W-MON" else "Daily")
            ts = tmp.set_index(dcol)[mcol].resample(freq).sum().reset_index()
            fig = go.Figure(
                go.Scatter(
                    x=ts[dcol],
                    y=ts[mcol],
                    mode="lines+markers",
                    name=mcol,
                    line=dict(color=PALETTE["accent_turquoise"], width=2.6),
                    marker=dict(size=6, color=PALETTE["accent_violet"]),
                    fill="tozeroy",
                    fillcolor="rgba(64, 224, 208, 0.08)",
                )
            )
            fig.update_layout(xaxis_title=dcol, yaxis_title=f"{mcol} (Sum)")
            apply_plotly_theme(fig, title=f"{freq_label} Trend: {mcol} over {dcol}", height=360, show_legend=False)
            pct_chg = ((ts[mcol].iloc[-1] - ts[mcol].iloc[0]) / abs(ts[mcol].iloc[0]) * 100.0) if len(ts) >= 2 and ts[mcol].iloc[0] != 0 else 0.0
            charts.append(
                {
                    "id": "chart_timeseries",
                    "title": f"{freq_label} Trend: {mcol}",
                    "chart_type": "Line Chart (Time Series)",
                    "figure": fig,
                    "columns_used": [dcol, mcol],
                    "aggregation": f"{freq_label} SUM({mcol})",
                    "why_selected": f"Detected temporal column `{dcol}` ({span_days} days span) paired with primary measure `{mcol}`.",
                    "finding": f"{freq_label} `{mcol}` spans {len(ts)} periods, moving {pct_chg:+.1f}% from first to latest period (peak {_fmt_number(float(ts[mcol].max()), mcol)}).",
                    "limitations": "Partial boundary periods at the start/end of the date range may appear lower than full periods.",
                    "data_summary": ts.tail(8).to_dict(orient="records"),
                }
            )
            _emit(f"Built Time-Series chart ({mcol})", t0)

    # Chart 2: Category Comparison Bar Chart (if dimension + measure exist)
    if dims and measures and _want("chart_category_bar"):
        t0 = time.perf_counter()
        dim_c, mcol = dims[0], measures[0]
        grp = (
            df_filtered.groupby(dim_c, dropna=False, observed=True)[mcol]
            .agg(["sum", "mean", "count"])
            .reset_index()
            .sort_values("sum", ascending=False)
            .head(12)
        )
        grp[dim_c] = grp[dim_c].fillna("Missing").astype(str)
        fig = go.Figure(
            go.Bar(
                x=grp[dim_c],
                y=grp["sum"],
                marker_color=[
                    PALETTE["accent_turquoise"] if i == 0 else PALETTE["accent_violet"]
                    for i in range(len(grp))
                ],
                text=[_fmt_number(v, mcol) for v in grp["sum"]],
                textposition="outside",
                hovertemplate="%{x}<br>Total: %{y:,.2f}<br>Count: %{customdata:,}<extra></extra>",
                customdata=grp["count"],
            )
        )
        fig.update_layout(xaxis_title=dim_c, yaxis_title=f"Total {mcol}")
        apply_plotly_theme(fig, title=f"Top {dim_c} by Total {mcol}", height=360, show_legend=False)
        top_row = grp.iloc[0]
        share = (top_row["sum"] / grp["sum"].sum() * 100.0) if grp["sum"].sum() else 0.0
        charts.append(
            {
                "id": "chart_category_bar",
                "title": f"Category Comparison: {mcol} by {dim_c}",
                "chart_type": "Bar Chart (Category Comparison)",
                "figure": fig,
                "columns_used": [dim_c, mcol],
                "aggregation": f"SUM({mcol}) grouped by {dim_c} (Top 12)",
                "why_selected": f"Categorical dimension `{dim_c}` has concise cardinality suitable for ranked comparison of `{mcol}`.",
                "finding": f"'{top_row[dim_c]}' leads with {_fmt_number(float(top_row['sum']), mcol)} ({share:.1f}% of displayed total across {int(top_row['count']):,} rows).",
                "limitations": "Limited to top 12 categories by total value for legibility.",
                "data_summary": grp.head(8).to_dict(orient="records"),
            }
        )
        _emit(f"Built Category Bar chart ({dim_c})", t0)

    # Chart 3: Distribution Histogram (primary numeric measure)
    if measures and _want("chart_distribution"):
        t0 = time.perf_counter()
        mcol = measures[0]
        s = pd.to_numeric(df_filtered[mcol], errors="coerce").dropna()
        if len(s) >= 5:
            # Cap extreme display tail only at 99.5th pct if heavily skewed, noting honestly
            fig = go.Figure(
                go.Histogram(
                    x=s,
                    nbinsx=35,
                    marker_color=PALETTE["accent_violet"],
                    opacity=0.85,
                )
            )
            med = float(s.median())
            mean = float(s.mean())
            fig.add_vline(x=med, line_dash="dash", line_color=PALETTE["positive"])
            fig.add_vline(x=mean, line_dash="dot", line_color=PALETTE["warning"])
            fig.update_layout(xaxis_title=mcol, yaxis_title="Frequency (Rows)")
            apply_plotly_theme(
                fig,
                title=f"Distribution of {mcol} (Median: {_fmt_number(med, mcol)} | Mean: {_fmt_number(mean, mcol)})",
                height=350,
                show_legend=False,
            )
            skew = float(s.skew())
            charts.append(
                {
                    "id": "chart_distribution",
                    "title": f"Distribution: {mcol}",
                    "chart_type": "Histogram (Distribution)",
                    "figure": fig,
                    "columns_used": [mcol],
                    "aggregation": "35-bin frequency histogram",
                    "why_selected": f"Reveals skewness, dispersion, and potential outliers in `{mcol}`.",
                    "finding": f"Skewness = {skew:+.2f} ({'right-skewed' if skew > 0.5 else 'left-skewed' if skew < -0.5 else 'roughly symmetric'}); IQR = [{s.quantile(0.25):,.2f}, {s.quantile(0.75):,.2f}].",
                    "limitations": "Histogram binning smooths micro-clusters; inspect exact quantiles in Data Studio for precision.",
                    "data_summary": {"mean": round(mean, 2), "median": round(med, 2), "std": round(float(s.std()), 2), "skew": round(skew, 3)},
                }
            )
            _emit(f"Built Distribution Histogram ({mcol})", t0)

    # Chart 4: Measure Relationship Scatter Plot (2+ numeric measures)
    if len(measures) >= 2 and _want("chart_scatter"):
        t0 = time.perf_counter()
        mx, my = measures[0], measures[1]
        sub = df_filtered[[mx, my] + ([dims[0]] if dims else [])].dropna()
        # Efficient downsampling ONLY for scatter plotting (> 2,500 points) while computing correlation on 100% of rows!
        corr = float(sub[mx].corr(sub[my])) if len(sub) >= 3 else 0.0
        plot_sub = sub.sample(2500, random_state=42) if len(sub) > 2500 else sub
        fig = go.Figure()
        if dims:
            dcol = dims[0]
            top_cats = plot_sub[dcol].astype(str).value_counts().head(5).index.tolist()
            palette_cycle = [
                PALETTE["accent_turquoise"],
                PALETTE["accent_violet"],
                PALETTE["positive"],
                PALETTE["warning"],
                PALETTE["negative"],
            ]
            for idx_c, cat in enumerate(top_cats):
                cs = plot_sub[plot_sub[dcol].astype(str) == cat]
                fig.add_trace(
                    go.Scattergl(
                        x=cs[mx],
                        y=cs[my],
                        mode="markers",
                        name=cat,
                        marker=dict(size=6, opacity=0.72, color=palette_cycle[idx_c % len(palette_cycle)]),
                    )
                )
        else:
            fig.add_trace(
                go.Scattergl(
                    x=plot_sub[mx],
                    y=plot_sub[my],
                    mode="markers",
                    name="Records",
                    marker=dict(size=6, opacity=0.72, color=PALETTE["accent_turquoise"]),
                )
            )
        fig.update_layout(xaxis_title=mx, yaxis_title=my)
        apply_plotly_theme(fig, title=f"Relationship: {mx} vs {my} (Pearson r = {corr:+.3f})", height=360)
        charts.append(
            {
                "id": "chart_scatter",
                "title": f"Relationship: {mx} vs {my}",
                "chart_type": "Scatter Plot (Bivariate Relationship)",
                "figure": fig,
                "columns_used": [mx, my] + ([dims[0]] if dims else []),
                "aggregation": f"Exact Pearson r on {len(sub):,} rows (WebGL scatter)",
                "why_selected": f"Tests co-movement and outlier structure between top two numeric measures `{mx}` and `{my}`.",
                "finding": f"Linear correlation r = {corr:+.3f} ({'strong' if abs(corr) >= 0.7 else 'moderate' if abs(corr) >= 0.35 else 'weak'} {'positive' if corr >= 0 else 'negative'} association).",
                "limitations": "Correlation does not imply causation; non-linear relationships may not be captured by Pearson r.",
                "data_summary": {"pearson_r": round(corr, 4), "n_observations": len(sub)},
            }
        )
        _emit(f"Built Scatter Plot ({mx} vs {my})", t0)

    # Chart 5: Composition Stacked Bar (2+ dimensions + measure)
    if len(dims) >= 2 and measures and _want("chart_composition"):
        t0 = time.perf_counter()
        d1, d2, mcol = dims[0], dims[1], measures[0]
        top_d1 = df_filtered.groupby(d1, observed=True)[mcol].sum().nlargest(8).index
        top_d2 = df_filtered[d2].astype(str).value_counts().head(5).index
        sub = df_filtered[df_filtered[d1].isin(top_d1)].copy()
        sub[d2] = sub[d2].astype(str).where(sub[d2].astype(str).isin(top_d2), "Other")
        piv = sub.groupby([d1, d2], observed=True)[mcol].sum().unstack(fill_value=0)
        palette_cycle = [
            PALETTE["accent_turquoise"],
            PALETTE["accent_violet"],
            PALETTE["positive"],
            PALETTE["warning"],
            PALETTE["negative"],
            "#737373",
        ]
        fig = go.Figure()
        for idx_c, col_c in enumerate(piv.columns):
            fig.add_trace(
                go.Bar(
                    name=str(col_c),
                    x=piv.index.astype(str),
                    y=piv[col_c],
                    marker_color=palette_cycle[idx_c % len(palette_cycle)],
                )
            )
        fig.update_layout(barmode="stack", xaxis_title=d1, yaxis_title=f"Total {mcol}")
        apply_plotly_theme(fig, title=f"Composition: {mcol} by {d1} & {d2}", height=360)
        charts.append(
            {
                "id": "chart_composition",
                "title": f"Composition: {d1} × {d2}",
                "chart_type": "Stacked Bar (Composition)",
                "figure": fig,
                "columns_used": [d1, d2, mcol],
                "aggregation": f"SUM({mcol}) cross-tabulated by {d1} and {d2}",
                "why_selected": f"Shows how secondary dimension `{d2}` contributes inside each `{d1}` bucket.",
                "finding": f"Cross-section across top {len(piv)} `{d1}` segments split by {len(piv.columns)} `{d2}` groups.",
                "limitations": "Smaller secondary categories beyond top 5 are grouped into 'Other'.",
                "data_summary": piv.round(2).to_dict(),
            }
        )
        _emit(f"Built Composition Stacked Bar ({d1} × {d2})", t0)

    # Chart 6: Correlation Heatmap (3+ numeric measures)
    if len(measures) >= 3 and _want("chart_correlation"):
        t0 = time.perf_counter()
        top_m = measures[:8]
        corr_mat = df_filtered[top_m].apply(pd.to_numeric, errors="coerce").corr().round(2)
        z = corr_mat.to_numpy(dtype=float, copy=True)
        fig = go.Figure(
            go.Heatmap(
                z=z,
                x=corr_mat.columns.tolist(),
                y=corr_mat.index.tolist(),
                text=[[f"{v:+.2f}" if not np.isnan(v) else "" for v in row] for row in z],
                texttemplate="%{text}",
                textfont=dict(size=10, color="#FFFFFF"),
                colorscale=[
                    [0.0, "#F43F5E"],
                    [0.5, "#0A0A0A"],
                    [1.0, "#00FA9A"],
                ],
                zmin=-1,
                zmax=1,
            )
        )
        fig.update_yaxes(autorange="reversed")
        apply_plotly_theme(fig, title="Correlation Matrix Across Numeric Measures", height=360, show_legend=False)
        charts.append(
            {
                "id": "chart_correlation",
                "title": "Measure Correlation Heatmap",
                "chart_type": "Correlation Heatmap",
                "figure": fig,
                "columns_used": top_m,
                "aggregation": "Pairwise Pearson correlation",
                "why_selected": f"Dataset has {len(top_m)} numeric measures; heatmap exposes collinearity and key drivers immediately.",
                "finding": "Green cells indicate strong positive co-movement; red cells indicate inverse relationships.",
                "limitations": "Measures linear correlation only; verify causal mechanism before acting.",
                "data_summary": corr_mat.to_dict(),
            }
        )
        _emit("Built Correlation Heatmap", t0)

    total_ms = round((time.perf_counter() - t_total) * 1000.0, 2)
    workspace.record_perf("Dynamic Dashboard Build", total_ms, f"{len(kpis)} KPIs + {len(charts)} charts")

    return {
        "roles": roles,
        "domain_info": domain_info,
        "kpis": kpis,
        "charts": charts,
        "total_build_ms": total_ms,
    }
