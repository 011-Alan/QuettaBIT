"""Interactive Data Studio: Safe Transformations, NL Editing & Spreadsheet =AI() Formula Engine."""

from __future__ import annotations

import ast
import hashlib
import json
import operator
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from src.universal.workspace import DatasetRecord, UniversalWorkspace

# Strictly whitelisted arithmetic operators for safe calculated columns (ZERO eval/exec!)
_ALLOWED_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_ALLOWED_UNARYOPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def evaluate_safe_column_formula(df: pd.DataFrame, expression: str) -> pd.Series:
    """Safely evaluate an arithmetic column formula like `(revenue - discount - cost)` via Python AST."""
    expr = expression.strip()
    if not expr:
        raise ValueError("Formula expression cannot be empty.")

    # Map valid Python-identifier aliases for columns containing spaces/hyphens
    col_lookup: Dict[str, pd.Series] = {}
    safe_expr = expr
    for col in sorted(df.columns, key=len, reverse=True):
        alias = re.sub(r"[^0-9a-zA-Z_]", "_", col)
        if alias and alias[0].isdigit():
            alias = f"c_{alias}"
        col_lookup[col] = pd.to_numeric(df[col], errors="coerce")
        col_lookup[alias] = col_lookup[col]
        if col != alias and col in safe_expr:
            safe_expr = safe_expr.replace(col, alias)

    tree = ast.parse(safe_expr, mode="eval")

    def _eval_node(node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return _eval_node(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id not in col_lookup:
                raise ValueError(
                    f"Unknown column '{node.id}'. Available numeric columns: "
                    f"{[c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]}"
                )
            return col_lookup[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
            left = _eval_node(node.left)
            right = _eval_node(node.right)
            if isinstance(node.op, ast.Div):
                right = right.replace(0, np.nan) if isinstance(right, pd.Series) else (np.nan if right == 0 else right)
            return _ALLOWED_BINOPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARYOPS:
            return _ALLOWED_UNARYOPS[type(node.op)](_eval_node(node.operand))
        raise ValueError(f"Unsupported syntax in formula: {ast.dump(node)}")

    result = _eval_node(tree)
    if isinstance(result, (int, float)):
        return pd.Series(float(result), index=df.index)
    return pd.Series(result, index=df.index)


def _get_gemini_key(override: Optional[str] = None) -> Optional[str]:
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


def propose_nl_transformation(
    rec: DatasetRecord,
    instruction: str,
    selected_column: Optional[str] = None,
    api_key_override: Optional[str] = None,
) -> Dict[str, Any]:
    """Interpret a natural-language Data Studio edit request into a structured, reviewable proposal.

    Never executes mutations automatically—returns impact preview, affected rows/columns, and risks
    for explicit user approval.
    """
    df = rec.active_df
    low = instruction.strip().lower()

    # Helper to find mentioned column in instruction
    def _find_mentioned_col() -> Optional[str]:
        if selected_column and selected_column in df.columns:
            # Prefer explicitly named column in prompt if different
            for c in sorted(df.columns, key=len, reverse=True):
                if c.lower() in low:
                    return c
            return selected_column
        for c in sorted(df.columns, key=len, reverse=True):
            if c.lower() in low:
                return c
        return None

    # 1. Remove duplicates
    if "duplicate" in low and any(w in low for w in ("remove", "drop", "dedup", "delete")):
        col = _find_mentioned_col()
        subset = [col] if (col and col.lower() in low) else None
        n_dups = int(df.duplicated(subset=subset, keep="first").sum())
        return {
            "status": "proposal",
            "op_type": "drop_duplicates",
            "title": f"Remove Duplicate Records ({f'by {col}' if subset else 'All Columns'})",
            "columns_affected": subset or list(df.columns),
            "records_affected": n_dups,
            "expected_outcome": f"Row count changes from {len(df):,} to {len(df) - n_dups:,} ({n_dups:,} duplicate rows removed).",
            "potential_risks": "If repeated identical entries represent distinct valid transactions without a unique key, deduplication could drop real records.",
            "params": {"subset": subset},
        }

    # 2. Fill / replace missing values
    if any(w in low for w in ("missing", "null", "na", "nan", "impute")) and any(w in low for w in ("replace", "fill", "impute", "fix")):
        col = _find_mentioned_col()
        if not col:
            return {"status": "error", "message": "Please specify which column to impute (or select a target column)."}
        n_miss = int(df[col].isna().sum())
        if "median" in low and pd.api.types.is_numeric_dtype(df[col]):
            method = "median"
            val = float(df[col].median())
        elif "mean" in low and pd.api.types.is_numeric_dtype(df[col]):
            method = "mean"
            val = float(df[col].mean())
        elif "zero" in low or " 0" in low:
            method = "constant"
            val = 0.0
        else:
            if pd.api.types.is_numeric_dtype(df[col]):
                skew = float(df[col].dropna().skew()) if df[col].notna().sum() >= 5 else 0.0
                method = "median" if abs(skew) >= 0.75 else "mean"
                val = float(df[col].median() if method == "median" else df[col].mean())
            else:
                method = "mode"
                m = df[col].dropna().mode()
                val = str(m.iloc[0]) if len(m) else "Unknown"
        return {
            "status": "proposal",
            "op_type": "fill_missing",
            "title": f"Impute Missing Values in `{col}` via {method.title()} ({val})",
            "columns_affected": [col],
            "records_affected": n_miss,
            "expected_outcome": f"Fills {n_miss:,} missing cells in `{col}` with {val}; leaves all non-null cells untouched.",
            "potential_risks": "Imputation reduces variance slightly and assumes missing values follow the observed distribution.",
            "params": {"column": col, "method": method, "fill_value": val},
        }

    # 3. Create calculated column ("create a profit column using revenue minus cost")
    calc_match = re.search(
        r"(?:create|add|compute|calculate)\s+(?:a\s+)?([a-zA-Z0-9_ ]+?)\s+column\s+(?:using|as|=|from)\s+(.+)$",
        instruction.strip(),
        flags=re.IGNORECASE,
    )
    if calc_match:
        new_col = re.sub(r"\s+", "_", calc_match.group(1).strip().lower())
        raw_expr = calc_match.group(2).strip()
        expr = (
            raw_expr.replace(" minus ", " - ")
            .replace(" plus ", " + ")
            .replace(" divided by ", " / ")
            .replace(" times ", " * ")
            .replace(" multiplied by ", " * ")
        )
        try:
            preview_s = evaluate_safe_column_formula(df, expr)
            return {
                "status": "proposal",
                "op_type": "add_calculated_column",
                "title": f"Create Calculated Column `{new_col}` = `{expr}`",
                "columns_affected": [new_col],
                "records_affected": len(df),
                "expected_outcome": (
                    f"Adds numeric column `{new_col}` across {len(df):,} rows "
                    f"(mean = {preview_s.mean():,.2f}, median = {preview_s.median():,.2f})."
                ),
                "potential_risks": "Division by zero produces NaN; verify units match across source columns.",
                "params": {"new_column": new_col, "expression": expr},
            }
        except Exception as exc:
            return {"status": "error", "message": f"Could not validate formula `{expr}`: {exc}"}

    # 4. Date conversion
    if any(w in low for w in ("date", "datetime", "timestamp")) and any(w in low for w in ("convert", "standard", "parse", "format")):
        col = _find_mentioned_col()
        if not col:
            return {"status": "error", "message": "Please select or name the date column to standardize."}
        parsed = pd.to_datetime(df[col], errors="coerce", format="mixed")
        valid_n = int(parsed.notna().sum())
        invalid_n = int(df[col].notna().sum()) - valid_n
        return {
            "status": "proposal",
            "op_type": "parse_date",
            "title": f"Convert `{col}` to Standard ISO Datetime",
            "columns_affected": [col],
            "records_affected": valid_n,
            "expected_outcome": f"Standardizes {valid_n:,} valid timestamps in `{col}` ({invalid_n:,} unparseable values become NaT).",
            "potential_risks": f"{invalid_n:,} malformed date strings would coerce to null." if invalid_n else "Zero parsing loss detected.",
            "params": {"column": col},
        }

    # 5. Categorise / tier numeric column ("categorise customers based on spending")
    if any(w in low for w in ("categoris", "categoriz", "bucket", "tier", "segment")):
        col = _find_mentioned_col()
        if not col or not pd.api.types.is_numeric_dtype(df[col]):
            num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
            col = num_cols[0] if num_cols else None
        if not col:
            return {"status": "error", "message": "No numeric column found to categorize into tiers."}
        new_col = f"{col}_tier"
        return {
            "status": "proposal",
            "op_type": "tier_column",
            "title": f"Categorise `{col}` into Quartile Tiers (`{new_col}`)",
            "columns_affected": [col, new_col],
            "records_affected": int(df[col].notna().sum()),
            "expected_outcome": f"Creates `{new_col}` classifying rows into Low / Medium / High / Top based on empirical quartiles of `{col}`.",
            "potential_risks": "Quartile cutoffs are relative to the active dataset distribution rather than fixed business thresholds.",
            "params": {"column": col, "new_column": new_col},
        }

    # 6. Filter / show rows exceeding threshold ("show customers whose purchases exceed 10000")
    thresh_match = re.search(r"(?:exceed|greater than|above|over|>|>=)\s*[₹$€,]?\s*([0-9][0-9,\.]*)", low)
    if thresh_match and any(w in low for w in ("show", "filter", "find", "keep", "rows", "customers", "orders")):
        val = float(thresh_match.group(1).replace(",", ""))
        col = _find_mentioned_col()
        if not col or not pd.api.types.is_numeric_dtype(df[col]):
            num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
            col = num_cols[0] if num_cols else None
        if col:
            matched = int((pd.to_numeric(df[col], errors="coerce") > val).sum())
            return {
                "status": "proposal",
                "op_type": "filter_gt",
                "title": f"Filter Rows Where `{col}` > {val:,.2f}",
                "columns_affected": [col],
                "records_affected": len(df) - matched,
                "expected_outcome": f"Retains {matched:,} matching rows and filters out {len(df) - matched:,} rows.",
                "potential_risks": "Filtering mutates the active dataset view (reversible anytime via Undo or Restore Original).",
                "params": {"column": col, "threshold": val},
            }

    # 7. Find unusual transactions / anomalies (read-only diagnostic or flag column)
    if any(w in low for w in ("unusual", "anomal", "outlier", "suspicious")):
        col = _find_mentioned_col()
        if not col or not pd.api.types.is_numeric_dtype(df[col]):
            num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
            col = num_cols[0] if num_cols else None
        if col:
            s = pd.to_numeric(df[col], errors="coerce")
            q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
            iqr = q3 - q1
            n_flag = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum()) if iqr > 0 else 0
            return {
                "status": "proposal",
                "op_type": "flag_anomalies",
                "title": f"Flag IQR Anomalies on `{col}` (`{col}_is_anomaly`)",
                "columns_affected": [col, f"{col}_is_anomaly"],
                "records_affected": n_flag,
                "expected_outcome": f"Adds boolean flag `{col}_is_anomaly` marking {n_flag:,} unusual rows beyond 1.5×IQR [{q1 - 1.5*iqr:,.2f}, {q3 + 1.5*iqr:,.2f}].",
                "potential_risks": "Non-destructive: adds a diagnostic column without deleting any records.",
                "params": {"column": col, "new_column": f"{col}_is_anomaly", "low": q1 - 1.5 * iqr, "high": q3 + 1.5 * iqr},
            }

    # 8. Explain column (non-mutating inspection!)
    if "explain" in low or "what does" in low or "represent" in low:
        col = _find_mentioned_col()
        if col:
            s = df[col]
            info = {
                "column": col,
                "dtype": str(s.dtype),
                "non_null": int(s.notna().sum()),
                "missing": int(s.isna().sum()),
                "unique": int(s.nunique(dropna=True)),
                "sample_values": [str(v) for v in s.dropna().head(5).tolist()],
            }
            if pd.api.types.is_numeric_dtype(s):
                info.update({"min": float(s.min()), "median": float(s.median()), "mean": float(s.mean()), "max": float(s.max())})
            return {
                "status": "explanation",
                "title": f"Column Profile & Explanation: `{col}`",
                "explanation": (
                    f"`{col}` is a `{s.dtype}` column with {info['non_null']:,} populated values, "
                    f"{info['missing']:,} missing entries, and {info['unique']:,} distinct values. "
                    + (
                        f"Numeric range spans {info['min']:,.2f} to {info['max']:,.2f} (mean {info['mean']:,.2f}, median {info['median']:,.2f})."
                        if "mean" in info
                        else f"Sample entries include {', '.join(info['sample_values'][:4])}."
                    )
                ),
                "details": info,
            }

    # Fallback: try Gemini structured transformation proposal if API key is present
    api_key = _get_gemini_key(api_key_override)
    if api_key:
        try:
            from google import genai
            from google.genai import types
            from src.ai_engine import _call_gemini_with_fallback

            schema_info = {c: str(df[c].dtype) for c in df.columns}
            prompt = (
                f"Dataset columns & types: {json.dumps(schema_info)}\n"
                f"Selected column: {selected_column}\n"
                f"User instruction: {instruction}\n\n"
                "Return JSON with keys: op_type (one of: fill_missing, drop_duplicates, add_calculated_column, "
                "parse_date, tier_column, filter_gt, flag_anomalies, unsupported), title, columns_affected (list), "
                "expected_outcome, potential_risks, params (dict). Never invent columns not in schema."
            )
            client = genai.Client(api_key=api_key)
            resp, _ = _call_gemini_with_fallback(
                client,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.0, response_mime_type="application/json"),
            )
            parsed = json.loads(resp.text)
            if parsed.get("op_type") in {
                "fill_missing", "drop_duplicates", "add_calculated_column",
                "parse_date", "tier_column", "filter_gt", "flag_anomalies",
            }:
                parsed["status"] = "proposal"
                parsed.setdefault("records_affected", len(df))
                return parsed
        except Exception:
            pass

    return {
        "status": "error",
        "message": (
            "Instruction could not be mapped to a validated deterministic transformation. Try requests like: "
            "'Replace missing values in <col> using the median', 'Remove duplicate records', "
            "'Create a margin column using revenue minus cost', 'Categorise <col> into tiers', "
            "'Find unusual transactions in <col>', or 'Show rows where <col> exceeds 1000'."
        ),
    }


def apply_approved_proposal(rec: DatasetRecord, proposal: Dict[str, Any]) -> str:
    """Execute a user-approved transformation proposal deterministically in Python."""
    df = rec.active_df.copy()
    op = proposal["op_type"]
    p = proposal.get("params", {})

    if op == "drop_duplicates":
        before = len(df)
        df = df.drop_duplicates(subset=p.get("subset"), keep="first").reset_index(drop=True)
        detail = f"Removed {before - len(df):,} duplicate rows ({before:,} → {len(df):,})."
    elif op == "fill_missing":
        col = p["column"]
        n_before = int(df[col].isna().sum())
        df[col] = df[col].fillna(p["fill_value"])
        detail = f"Filled {n_before:,} missing values in `{col}` with {p['fill_value']} ({p['method']})."
    elif op == "add_calculated_column":
        new_col = p["new_column"]
        df[new_col] = evaluate_safe_column_formula(df, p["expression"])
        detail = f"Added calculated column `{new_col}` = `{p['expression']}`."
    elif op == "parse_date":
        col = p["column"]
        df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")
        detail = f"Standardized `{col}` to datetime64[ns]."
    elif op == "tier_column":
        col, new_col = p["column"], p["new_column"]
        s = pd.to_numeric(df[col], errors="coerce")
        try:
            df[new_col] = pd.qcut(s, q=4, labels=["Low", "Medium", "High", "Top"], duplicates="drop").astype(str)
        except Exception:
            df[new_col] = pd.cut(s, bins=4, labels=["Low", "Medium", "High", "Top"]).astype(str)
        detail = f"Created quartile tier column `{new_col}` from `{col}`."
    elif op == "filter_gt":
        col, thresh = p["column"], float(p["threshold"])
        before = len(df)
        df = df[pd.to_numeric(df[col], errors="coerce") > thresh].reset_index(drop=True)
        detail = f"Filtered `{col}` > {thresh:,.2f} ({before:,} → {len(df):,} rows)."
    elif op == "flag_anomalies":
        col, new_col = p["column"], p["new_column"]
        s = pd.to_numeric(df[col], errors="coerce")
        df[new_col] = (s < p["low"]) | (s > p["high"])
        detail = f"Flagged {int(df[new_col].sum()):,} anomalies in `{new_col}`."
    else:
        raise ValueError(f"Unsupported proposal operation: {op}")

    rec.push_change(
        df,
        action=proposal["title"],
        category="recommended",
        columns_affected=proposal.get("columns_affected", []),
        details=detail,
        rationale=proposal.get("expected_outcome", ""),
    )
    return detail


# =============================================================================
# SPREADSHEET-STYLE =AI("instruction", range) FORMULA PARSER & BATCH EXECUTOR
# =============================================================================

_FORMULA_CACHE: Dict[str, List[str]] = {}


def _col_letters_to_index(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def parse_ai_formula(formula: str, columns: List[str], n_rows: int) -> Dict[str, Any]:
    """Parse spreadsheet-style `=AI("instruction", A2:E2)` or `=AI("instruction", col1, col2)`."""
    text = formula.strip()
    m = re.match(r'^=\s*AI\s*\(\s*["\'](.+?)["\']\s*,\s*(.+?)\s*\)$', text, flags=re.IGNORECASE)
    if not m:
        raise ValueError(
            'Invalid syntax. Expected format: =AI("Your instruction", A2:E2) or =AI("Your instruction", C2)'
        )
    instruction = m.group(1).strip()
    ref_arg = m.group(2).strip()

    # Check A1:E2 or C2 style Excel range
    range_match = re.match(r"^([A-Za-z]+)(\d+)(?:\s*:\s*([A-Za-z]+)(\d+))?$", ref_arg)
    if range_match:
        c1 = _col_letters_to_index(range_match.group(1))
        r1 = max(int(range_match.group(2)) - 2, 0)  # Row 2 in spreadsheet = DataFrame index 0
        if range_match.group(3):
            c2 = _col_letters_to_index(range_match.group(3))
            r2 = max(int(range_match.group(4)) - 2, r1)
        else:
            c2, r2 = c1, r1

        if c1 < 0 or c2 >= len(columns) or c1 > c2:
            raise ValueError(f"Column reference '{ref_arg}' out of bounds (table has {len(columns)} columns: A..{chr(64 + min(len(columns), 26))}).")
        selected_cols = columns[c1 : c2 + 1]
        return {
            "instruction": instruction,
            "columns": selected_cols,
            "row_start": min(r1, max(n_rows - 1, 0)),
            "row_end": min(r2, max(n_rows - 1, 0)),
            "reference_raw": ref_arg,
        }

    # Otherwise accept comma-separated column names!
    col_names = [c.strip() for c in ref_arg.split(",") if c.strip()]
    missing = [c for c in col_names if c not in columns]
    if missing:
        raise ValueError(f"Unknown column(s) in formula: {missing}. Available: {columns}")
    return {
        "instruction": instruction,
        "columns": col_names,
        "row_start": 0,
        "row_end": min(n_rows - 1, 24),
        "reference_raw": ref_arg,
    }


def _deterministic_ai_formula_fallback(instruction: str, row_dicts: List[Dict[str, Any]]) -> List[str]:
    """Transparent deterministic fallback when Gemini API key is absent (never fabricates external facts)."""
    low = instruction.lower()
    outputs: List[str] = []

    # Precompute numeric distribution across batch for risk/tier classification
    num_totals = []
    for rd in row_dicts:
        vals = [float(v) for v in rd.values() if isinstance(v, (int, float, np.number)) and not pd.isna(v)]
        num_totals.append(sum(vals) if vals else 0.0)
    p33 = float(np.percentile(num_totals, 33)) if num_totals else 0.0
    p66 = float(np.percentile(num_totals, 66)) if num_totals else 0.0

    for rd, tot in zip(row_dicts, num_totals):
        if any(w in low for w in ("risk", "classify", "tier", "categoris", "categoriz")):
            if tot >= p66:
                outputs.append("High")
            elif tot >= p33:
                outputs.append("Medium")
            else:
                outputs.append("Low")
        elif "extract" in low:
            # Extract first non-empty string token matching comma/space pattern
            s_vals = [str(v) for v in rd.values() if v is not None and not pd.isna(v)]
            joined = " ".join(s_vals)
            parts = [p.strip() for p in joined.split(",") if p.strip()]
            outputs.append(parts[-1] if parts else joined[:40])
        elif any(w in low for w in ("summaris", "summariz", "explain")):
            compact = ", ".join(f"{k}={v}" for k, v in list(rd.items())[:4] if not pd.isna(v))
            outputs.append(f"Profile: {compact}")
        else:
            compact = " | ".join(f"{k}: {v}" for k, v in list(rd.items())[:3] if not pd.isna(v))
            outputs.append(f"[Fallback] {compact}")
    return outputs


def execute_ai_formula(
    workspace: UniversalWorkspace,
    rec: DatasetRecord,
    formula: str,
    target_column_name: str,
    apply_row_count: int = 25,
    api_key_override: Optional[str] = None,
) -> Dict[str, Any]:
    """Parse and execute a batched spreadsheet `=AI(...)` formula into a NEW `[AI]`-labeled column.

    Never overwrites existing raw/original columns.
    """
    t0 = time.perf_counter()
    df = rec.active_df
    parsed = parse_ai_formula(formula, list(df.columns), len(df))

    start_idx = parsed["row_start"]
    # If user wrote a single-row template like A2:E2, extend across `apply_row_count` rows
    if parsed["row_end"] == start_idx and apply_row_count > 1:
        end_idx = min(start_idx + apply_row_count - 1, len(df) - 1)
    else:
        end_idx = min(parsed["row_end"], start_idx + max(apply_row_count, 50) - 1, len(df) - 1)

    row_slice = df.iloc[start_idx : end_idx + 1][parsed["columns"]]
    row_records = row_slice.to_dict(orient="records")

    cache_payload = json.dumps(
        {"instruction": parsed["instruction"], "rows": row_records}, default=str, sort_keys=True
    )
    cache_hash = hashlib.sha256(cache_payload.encode("utf-8")).hexdigest()[:20]

    api_key = _get_gemini_key(api_key_override)
    engine_used = "Deterministic Fallback (Set GEMINI_API_KEY for live Gemini synthesis)"

    if cache_hash in _FORMULA_CACHE:
        results = _FORMULA_CACHE[cache_hash]
        engine_used = "Cached Formula Result"
    elif api_key:
        try:
            from google import genai
            from google.genai import types
            from src.ai_engine import _call_gemini_with_fallback, _format_exc_short

            client = genai.Client(api_key=api_key)
            batch_size = 25
            results = []
            used_model = "gemini"
            for b_start in range(0, len(row_records), batch_size):
                batch = row_records[b_start : b_start + batch_size]
                prompt = (
                    f"Instruction: {parsed['instruction']}\n"
                    f"Process EVERY row in the JSON array below and return ONLY a JSON object "
                    f'{{"results": [<one concise string per row, exact length {len(batch)}>]}}.\n'
                    f"Rows:\n{json.dumps(batch, default=str)}"
                )
                resp, used_model = _call_gemini_with_fallback(
                    client,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.1, response_mime_type="application/json"),
                )
                data = json.loads(resp.text)
                batch_out = data.get("results", [])
                if len(batch_out) != len(batch):
                    batch_out = (batch_out + ["N/A"] * len(batch))[: len(batch)]
                results.extend([str(x) for x in batch_out])
            _FORMULA_CACHE[cache_hash] = results
            engine_used = f"Google {used_model} (Batched Execution)"
        except Exception as exc:
            from src.ai_engine import _format_exc_short
            results = _deterministic_ai_formula_fallback(parsed["instruction"], row_records)
            engine_used = f"Deterministic Fallback (Gemini unavailable: {_format_exc_short(exc, api_key)})"
    else:
        results = _deterministic_ai_formula_fallback(parsed["instruction"], row_records)

    # Guarantee AI output column is clearly labeled and NEVER overwrites an original column
    clean_col = target_column_name.strip() or "AI_output"
    if not clean_col.startswith("[AI] "):
        clean_col = f"[AI] {clean_col}"
    if clean_col in rec.original_df.columns:
        clean_col = f"[AI] {clean_col}_generated"

    new_df = df.copy()
    if clean_col not in new_df.columns:
        new_df[clean_col] = pd.NA
    new_df.iloc[start_idx : end_idx + 1, new_df.columns.get_loc(clean_col)] = results

    if clean_col not in rec.ai_columns:
        rec.ai_columns.append(clean_col)

    rec.push_change(
        new_df,
        action=f"AI Formula: {formula}",
        category="ai_formula",
        columns_affected=[clean_col] + parsed["columns"],
        details=f"Populated rows {start_idx + 1}–{end_idx + 1} ({len(results)} cells) in `{clean_col}` via {engine_used}.",
        rationale=parsed["instruction"],
        is_ai_generated=True,
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    workspace.record_perf("AI Formula Batch", elapsed_ms, f"{len(results)} rows -> {clean_col}")

    return {
        "column_created": clean_col,
        "rows_processed": len(results),
        "row_range": f"{start_idx + 1}–{end_idx + 1}",
        "engine_used": engine_used,
        "duration_ms": elapsed_ms,
        "preview": new_df.iloc[start_idx : min(start_idx + 10, end_idx + 1)][parsed["columns"] + [clean_col]],
    }
