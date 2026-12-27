"""Controlled Universal Gemini AI Assistant & Contextual 'Ask AI About This' Engine.

Architecture rule: Gemini interprets, proposes tools, and explains; Python & DuckDB compute every number.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from src.universal.profiler import classify_columns, infer_business_domain
from src.universal.workspace import DatasetRecord, UniversalWorkspace


def get_gemini_api_key(override: Optional[str] = None) -> Optional[str]:
    """Read Gemini API key securely: session override -> st.secrets['GEMINI_API_KEY'] -> env fallback."""
    if override and override.strip():
        return override.strip()
    try:
        import streamlit as st
        if "GEMINI_API_KEY" in st.secrets and str(st.secrets["GEMINI_API_KEY"]).strip():
            return str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        pass
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if key and key.strip():
        return key.strip()
    return None


class UniversalAnalyticsTools:
    """Strictly controlled Python/DuckDB analytical tool registry for Universal BI."""

    def __init__(self, workspace: UniversalWorkspace, rec: DatasetRecord):
        self.workspace = workspace
        self.rec = rec
        self.df = rec.active_df

    def inspect_dataset(self) -> Dict[str, Any]:
        roles = self.rec.profile["roles"] if self.rec.profile else classify_columns(self.df)
        dom = self.rec.profile["domain_info"] if self.rec.profile else infer_business_domain(self.df, roles)
        return {
            "tool": "inspect_dataset()",
            "dataset": self.rec.name,
            "rows": self.rec.n_rows,
            "columns": self.rec.n_cols,
            "domain": dom["domain"],
            "measures": roles["measures"][:8],
            "dimensions": roles["dimensions"][:8],
            "dates": roles["dates"][:4],
            "missing_cells": int(self.df.isna().sum().sum()),
        }

    def profile_column(self, column: str) -> Dict[str, Any]:
        if column not in self.df.columns:
            return {"tool": f"profile_column('{column}')", "error": f"Column '{column}' does not exist."}
        s = self.df[column]
        out: Dict[str, Any] = {
            "tool": f"profile_column('{column}')",
            "dtype": str(s.dtype),
            "missing": int(s.isna().sum()),
            "missing_pct": round(float(s.isna().mean() * 100.0), 2),
            "unique": int(s.nunique(dropna=True)),
        }
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            v = s.dropna()
            if len(v):
                out.update(
                    {
                        "sum": round(float(v.sum()), 2),
                        "mean": round(float(v.mean()), 2),
                        "median": round(float(v.median()), 2),
                        "std": round(float(v.std()), 2),
                        "min": round(float(v.min()), 2),
                        "max": round(float(v.max()), 2),
                        "skew": round(float(v.skew()), 3) if len(v) >= 3 else 0.0,
                    }
                )
        else:
            out["top_values"] = s.dropna().astype(str).value_counts().head(6).to_dict()
        return out

    def run_aggregation(self, group_col: str, measure_col: str, top_n: int = 8) -> Dict[str, Any]:
        if group_col not in self.df.columns or measure_col not in self.df.columns:
            return {"tool": "run_aggregation()", "error": "Requested column(s) not present in dataset."}
        g = (
            self.df.groupby(group_col, dropna=False, observed=True)[measure_col]
            .agg(["count", "sum", "mean", "median"])
            .sort_values("sum", ascending=False)
            .head(top_n)
            .reset_index()
        )
        g[group_col] = g[group_col].fillna("Missing").astype(str)
        return {
            "tool": f"run_aggregation(group_col='{group_col}', measure_col='{measure_col}')",
            "rows": g.round(2).to_dict(orient="records"),
        }

    def compare_groups(self, group_col: str, measure_col: str) -> Dict[str, Any]:
        from scipy import stats

        if group_col not in self.df.columns or measure_col not in self.df.columns:
            return {"tool": "compare_groups()", "error": "Requested columns not in dataset."}
        top2 = self.df[group_col].dropna().value_counts().head(2).index.tolist()
        if len(top2) < 2:
            return {"tool": "compare_groups()", "error": f"Need at least 2 groups in `{group_col}`."}
        a = pd.to_numeric(self.df.loc[self.df[group_col] == top2[0], measure_col], errors="coerce").dropna()
        b = pd.to_numeric(self.df.loc[self.df[group_col] == top2[1], measure_col], errors="coerce").dropna()
        if len(a) < 2 or len(b) < 2:
            return {"tool": "compare_groups()", "error": "Insufficient sample size for Welch t-test."}
        t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
        return {
            "tool": f"compare_groups('{group_col}', '{measure_col}')",
            "group_a": str(top2[0]),
            "group_a_mean": round(float(a.mean()), 3),
            "group_b": str(top2[1]),
            "group_b_mean": round(float(b.mean()), 3),
            "diff": round(float(a.mean() - b.mean()), 3),
            "welch_t": round(float(t_stat), 3),
            "p_value": float(p_val),
        }


def ask_universal_ai(
    workspace: UniversalWorkspace,
    rec: DatasetRecord,
    question: str,
    context_object: Optional[Dict[str, Any]] = None,
    conversation_history: Optional[List[Dict[str, Any]]] = None,
    api_key_override: Optional[str] = None,
) -> Dict[str, Any]:
    """Answer a question about an arbitrary dataset or specific UI object using verified Python tools."""
    t0 = time.perf_counter()
    tools = UniversalAnalyticsTools(workspace, rec)
    q_low = question.lower()
    df = rec.active_df
    roles = rec.profile["roles"] if rec.profile else classify_columns(df)

    # Gather strictly verified evidence payloads (never send full raw table to Gemini!)
    payloads: List[Dict[str, Any]] = [tools.inspect_dataset()]

    mentioned_cols = [c for c in df.columns if c.lower() in q_low]
    for mc in mentioned_cols[:3]:
        payloads.append(tools.profile_column(mc))

    # Pick relevant dimension & measure for aggregation/group comparison
    target_dim = next((c for c in mentioned_cols if c in roles["dimensions"]), roles["dimensions"][0] if roles["dimensions"] else None)
    target_meas = next((c for c in mentioned_cols if c in roles["measures"]), roles["measures"][0] if roles["measures"] else None)

    if target_dim and target_meas:
        payloads.append(tools.run_aggregation(target_dim, target_meas))
        if any(w in q_low for w in ("compare", "differ", "significant", "test", "higher", "lower", "why")):
            payloads.append(tools.compare_groups(target_dim, target_meas))

    if context_object:
        payloads.append({"tool": "selected_ui_context", **context_object})

    # Detect out-of-scope questions about columns not present in dataset
    missing_domain_terms = ["competitor", "weather", "stock market", "gdp", "inflation"]
    out_of_scope = any(w in q_low for w in missing_domain_terms) and not mentioned_cols and not context_object

    # Build deterministic verified response (always computed as truth anchor + fallback!)
    facts: List[str] = []
    interp: List[str] = []
    lims: List[str] = [
        f"Verified against active dataset `{rec.name}` (v{rec.version}, {rec.n_rows:,} rows × {rec.n_cols} cols)."
    ]

    if out_of_scope:
        facts.append(
            f"The active dataset `{rec.name}` does not contain external or missing columns needed to answer '{question}'."
        )
        interp.append("Import the relevant dataset into Data Workspace before investigating this question.")
    else:
        for p in payloads:
            tname = p.get("tool", "")
            if tname == "inspect_dataset()":
                facts.append(
                    f"Dataset `{p['dataset']}` ({p['domain']}) has **{p['rows']:,} rows**, **{p['columns']} columns**, "
                    f"and **{p['missing_cells']:,} missing cells**."
                )
            elif tname.startswith("profile_column"):
                if "mean" in p:
                    facts.append(
                        f"`{tname}`: sum = **{p['sum']:,.2f}**, mean = **{p['mean']:,.2f}**, median = **{p['median']:,.2f}**, "
                        f"range = [{p['min']:,.2f}, {p['max']:,.2f}], skew = {p['skew']:+.2f}, missing = {p['missing_pct']}%."
                    )
                elif "top_values" in p:
                    facts.append(f"`{tname}`: {p['unique']} unique values; top entries = {p['top_values']}.")
            elif tname.startswith("run_aggregation") and "rows" in p and p["rows"]:
                top = p["rows"][0]
                facts.append(f"Top group in `{tname}`: **{top}**.")
            elif tname.startswith("compare_groups") and "p_value" in p:
                sig = "statistically significant (p < 0.05)" if p["p_value"] < 0.05 else "not statistically significant"
                facts.append(
                    f"Welch's t-test comparing **{p['group_a']}** ({p['group_a_mean']:,.2f}) vs **{p['group_b']}** "
                    f"({p['group_b_mean']:,.2f}): diff = {p['diff']:+,.2f}, t = {p['welch_t']}, p = {p['p_value']:.4g} ({sig})."
                )
            elif tname == "selected_ui_context":
                facts.append(f"Contextual focus: **{p.get('label', p.get('title', 'Selected Element'))}** — {p.get('summary', p.get('finding', ''))}")

        interp.append(
            "Observed group differences and trends are descriptive associations unless backed by randomized experimentation. "
            "Use the Cleaning Approval Queue or What-If Scenario Simulator to test interventions safely."
        )

    api_key = get_gemini_api_key(api_key_override)
    engine_mode = "Verified Deterministic Engine (No Gemini API Key Set)"
    gemini_connected = False
    gemini_model = None
    gemini_error = None

    if api_key and not out_of_scope:
        try:
            from google import genai
            from google.genai import types
            from src.ai_engine import _call_gemini_with_fallback, _format_exc_short

            hist_snippet = (conversation_history or [])[-3:]
            sys_prompt = (
                "You are QuettaBIT's Universal Decision Intelligence Analyst. "
                "STRICT RULES: Use ONLY numbers present in VERIFIED_PAYLOADS. NEVER invent figures or claim causation without an experiment. "
                "BE CONCISE: use short 1-line bullets, no paragraphs, no filler. "
                'Return ONLY JSON with keys: "calculated_facts" (list of strings), "ai_interpretation" (list of strings), '
                '"recommended_next_steps" (list of strings), "limitations" (list of strings).'
            )
            user_prompt = (
                f"QUESTION: {question}\n"
                f"PRIOR CONTEXT: {json.dumps(hist_snippet, default=str)}\n"
                f"VERIFIED_PAYLOADS:\n{json.dumps(payloads, indent=2, default=str)}"
            )
            client = genai.Client(api_key=api_key)
            resp, used_model = _call_gemini_with_fallback(
                client,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=sys_prompt,
                    temperature=0.1,
                    response_mime_type="application/json",
                ),
            )
            parsed = json.loads(resp.text)
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            workspace.record_perf("Universal AI Analyst", elapsed_ms, used_model)
            return {
                "mode": f"Google {used_model} + Verified Python Tools",
                "gemini_connected": True,
                "gemini_model": used_model,
                "gemini_error": None,
                "calculated_facts": parsed.get("calculated_facts", facts),
                "ai_interpretation": parsed.get("ai_interpretation", interp),
                "recommended_next_steps": parsed.get("recommended_next_steps", []),
                "limitations": parsed.get("limitations", lims),
                "payloads": payloads,
                "duration_ms": elapsed_ms,
            }
        except Exception as exc:
            from src.ai_engine import _format_exc_short
            gemini_error = _format_exc_short(exc, api_key)
            engine_mode = f"Verified Deterministic Fallback (Gemini error: {gemini_error})"

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    workspace.record_perf("Universal AI Analyst", elapsed_ms, "Deterministic Fallback")
    return {
        "mode": engine_mode,
        "gemini_connected": gemini_connected,
        "gemini_model": gemini_model,
        "gemini_error": gemini_error,
        "calculated_facts": facts,
        "ai_interpretation": interp,
        "recommended_next_steps": [
            "Inspect distributions in Data Studio or test levers in Insights & Decisions."
        ],
        "limitations": lims,
        "payloads": payloads,
        "duration_ms": elapsed_ms,
    }
