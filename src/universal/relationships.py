"""Multi-dataset Relationship Discovery & Safe Join Validator."""

from __future__ import annotations

import itertools
import time
from typing import Any, Dict, List

import pandas as pd

from src.universal.workspace import DatasetRecord, UniversalWorkspace


def _normalize_col_name(c: str) -> str:
    return c.strip().lower().replace(" ", "_").replace("-", "_")


def discover_relationships(workspace: UniversalWorkspace) -> List[Dict[str, Any]]:
    """Discover candidate join keys across all workspace datasets with cardinality & fan-out checks."""
    t0 = time.perf_counter()
    names = list(workspace.datasets.keys())
    relationships: List[Dict[str, Any]] = []

    for left_name, right_name in itertools.combinations(names, 2):
        left_df = workspace.datasets[left_name].active_df
        right_df = workspace.datasets[right_name].active_df

        left_norm = {_normalize_col_name(c): c for c in left_df.columns}
        right_norm = {_normalize_col_name(c): c for c in right_df.columns}

        shared_norms = set(left_norm.keys()) & set(right_norm.keys())

        for norm_key in sorted(shared_norms):
            l_col = left_norm[norm_key]
            r_col = right_norm[norm_key]

            # Skip pure continuous float measures as join keys unless explicitly named *_id/*_code
            is_id_named = any(h in norm_key for h in ("id", "code", "key", "sku", "email", "date", "city", "region"))
            if not is_id_named and pd.api.types.is_float_dtype(left_df[l_col]):
                continue

            l_vals = left_df[l_col].dropna().astype(str)
            r_vals = right_df[r_col].dropna().astype(str)
            if l_vals.empty or r_vals.empty:
                continue

            l_set = set(l_vals.unique())
            r_set = set(r_vals.unique())
            overlap = l_set & r_set
            if not overlap:
                continue

            l_cov = 100.0 * len(overlap) / max(len(l_set), 1)
            r_cov = 100.0 * len(overlap) / max(len(r_set), 1)
            max_cov = max(l_cov, r_cov)
            if max_cov < 20.0:
                continue

            l_unique = bool(l_vals.is_unique)
            r_unique = bool(r_vals.is_unique)
            if l_unique and r_unique:
                cardinality = "1:1 (One-to-One)"
                risk = "Safe"
                warning = "Exact 1:1 key alignment; zero row multiplication risk."
            elif l_unique and not r_unique:
                cardinality = "1:N (One-to-Many)"
                risk = "Safe (Left lookup from Right)"
                warning = f"`{left_name}.{l_col}` is unique; joining onto `{right_name}` preserves `{right_name}` row count."
            elif not l_unique and r_unique:
                cardinality = "N:1 (Many-to-One)"
                risk = "Safe (Right lookup from Left)"
                warning = f"`{right_name}.{r_col}` is unique; left-joining `{right_name}` onto `{left_name}` preserves `{left_name}` row count."
            else:
                cardinality = "M:N (Many-to-Many)"
                risk = "High Fan-Out Risk"
                warning = (
                    f"Neither `{left_name}.{l_col}` nor `{right_name}.{r_col}` is unique! "
                    "Joining directly will multiply rows and inflate sums/counts unless aggregated first."
                )

            l_null_pct = round(100.0 * left_df[l_col].isna().mean(), 2)
            r_null_pct = round(100.0 * right_df[r_col].isna().mean(), 2)

            rel_type = (
                "Primary/Foreign Key"
                if (l_unique or r_unique) and ("id" in norm_key or "code" in norm_key or "key" in norm_key)
                else ("Date Alignment" if "date" in norm_key else "Shared Dimension")
            )

            relationships.append(
                {
                    "left_table": left_name,
                    "left_column": l_col,
                    "right_table": right_name,
                    "right_column": r_col,
                    "relationship_type": rel_type,
                    "cardinality": cardinality,
                    "left_unique": l_unique,
                    "right_unique": r_unique,
                    "left_null_pct": l_null_pct,
                    "right_null_pct": r_null_pct,
                    "left_coverage_pct": round(l_cov, 1),
                    "right_coverage_pct": round(r_cov, 1),
                    "matching_keys": len(overlap),
                    "risk": risk,
                    "explanation": warning,
                }
            )

    # Sort safest & highest-coverage PK/FK relationships first
    risk_order = {"Safe": 0, "Safe (Right lookup from Left)": 1, "Safe (Left lookup from Right)": 2, "High Fan-Out Risk": 3}
    relationships.sort(key=lambda r: (risk_order.get(r["risk"], 9), -r["matching_keys"]))
    workspace.record_perf(
        "Relationship Discovery",
        (time.perf_counter() - t0) * 1000.0,
        f"{len(relationships)} candidate joins across {len(names)} tables",
    )
    return relationships


def execute_validated_join(
    workspace: UniversalWorkspace,
    rel: Dict[str, Any],
    how: str = "left",
    output_name: str | None = None,
) -> DatasetRecord:
    """Materialize a user-approved join into the workspace with explicit row-expansion diagnostics."""
    t0 = time.perf_counter()
    l_name, l_col = rel["left_table"], rel["left_column"]
    r_name, r_col = rel["right_table"], rel["right_column"]
    left_df = workspace.datasets[l_name].active_df.copy()
    right_df = workspace.datasets[r_name].active_df.copy()

    # Align join key dtype safely as string if dtypes differ
    if left_df[l_col].dtype != right_df[r_col].dtype:
        left_df[l_col] = left_df[l_col].astype(str)
        right_df[r_col] = right_df[r_col].astype(str)

    merged = left_df.merge(
        right_df,
        left_on=l_col,
        right_on=r_col,
        how=how,
        suffixes=("", f"_{r_name}"),
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    target_name = output_name or f"{l_name}_x_{r_name}"
    rec = workspace.add_dataset(
        name=target_name,
        df=merged,
        source_filename=f"JOIN({l_name}.{l_col} {how.upper()} {r_name}.{r_col})",
        file_format="JOINED",
        load_time_ms=elapsed_ms,
    )
    rec.processing_status = "Joined Dataset"
    workspace.approved_joins.append(
        {
            "output_dataset": rec.name,
            "left": f"{l_name}.{l_col}",
            "right": f"{r_name}.{r_col}",
            "how": how,
            "rows_left": len(left_df),
            "rows_right": len(right_df),
            "rows_output": len(merged),
            "row_expansion_ratio": round(len(merged) / max(len(left_df), 1), 3),
        }
    )
    return rec
