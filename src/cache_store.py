"""Persistent Parquet + JSON cache for cleaned Zippto analytical tables.

Eliminates redundant CSV parsing, timestamp conversion, deduplication, and validation
across server restarts while automatically invalidating if raw source files change.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd

from src.config import PROCESSED_DIR
from src.data_cleaning import DataQualityAudit, run_cleaning_pipeline
from src.data_loader import ensure_dataset_present, load_raw_dataset
from src.validation import validate_cleaned_dataset

CACHE_VERSION = "v1.2-cloud-opt"

PARQUET_TABLES = [
    "orders_delivered",
    "orders_refunded",
    "orders_cancelled",
    "customers",
    "stores",
    "riders",
    "experiment_assignment",
    "cost_rider_by_hour",
    "store_night_grid",
]


def _source_fingerprint(raw_dir: Path) -> Dict[str, Any]:
    orders_path = raw_dir / "orders.csv"
    st = orders_path.stat()
    return {
        "cache_version": CACHE_VERSION,
        "orders_size": st.st_size,
        "orders_mtime_ns": st.st_mtime_ns,
    }


def _cache_is_valid(cache_dir: Path, expected_fp: Dict[str, Any]) -> bool:
    meta_path = cache_dir / "metadata.json"
    if not meta_path.exists():
        return False
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        if meta.get("fingerprint") != expected_fp:
            return False
        for tbl in PARQUET_TABLES:
            if not (cache_dir / f"{tbl}.parquet").exists():
                return False
        return (cache_dir / "audit.json").exists() and (cache_dir / "validation.json").exists()
    except Exception:
        return False


def _save_cache(
    cache_dir: Path,
    bundle: Dict[str, Any],
    validation: List[Dict[str, Any]],
    fingerprint: Dict[str, Any],
) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    for tbl in PARQUET_TABLES:
        bundle[tbl].to_parquet(cache_dir / f"{tbl}.parquet", index=False)

    audit: DataQualityAudit = bundle["audit"]
    audit_dict = asdict(audit)
    # Convert embedded DataFrames to records for clean JSON serialization
    audit_dict["city_variant_breakdown"] = audit.city_variant_breakdown.to_dict(orient="records")
    audit_dict["missing_values_raw"] = audit.missing_values_raw.to_dict(orient="records")
    audit_dict["missing_values_cleaned_delivered"] = audit.missing_values_cleaned_delivered.to_dict(
        orient="records"
    )
    with open(cache_dir / "audit.json", "w", encoding="utf-8") as f:
        json.dump(audit_dict, f)

    with open(cache_dir / "validation.json", "w", encoding="utf-8") as f:
        json.dump(validation, f)

    with open(cache_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "fingerprint": fingerprint,
                "cost_sheet": bundle["cost_sheet"],
                "raw_stats": {
                    "raw_rows": audit.raw_row_count,
                    "utc_raw_rows": audit.utc_rows_converted_raw,
                    "dup_total": audit.duplicate_rows_removed_total,
                    "dup_non_test": audit.duplicate_rows_removed_non_test,
                },
            },
            f,
        )


def _load_cache(cache_dir: Path, raw_dir: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    bundle: Dict[str, Any] = {}
    for tbl in PARQUET_TABLES:
        bundle[tbl] = pd.read_parquet(cache_dir / f"{tbl}.parquet")

    with open(cache_dir / "metadata.json", "r", encoding="utf-8") as f:
        meta = json.load(f)
    bundle["cost_sheet"] = meta["cost_sheet"]
    bundle["data_dir"] = raw_dir

    with open(cache_dir / "audit.json", "r", encoding="utf-8") as f:
        audit_dict = json.load(f)
    audit_dict["city_variant_breakdown"] = pd.DataFrame(audit_dict["city_variant_breakdown"])
    audit_dict["missing_values_raw"] = pd.DataFrame(audit_dict["missing_values_raw"])
    audit_dict["missing_values_cleaned_delivered"] = pd.DataFrame(
        audit_dict["missing_values_cleaned_delivered"]
    )
    bundle["audit"] = DataQualityAudit(**audit_dict)

    with open(cache_dir / "validation.json", "r", encoding="utf-8") as f:
        validation = json.load(f)

    return bundle, validation


def load_or_build_cleaned_state(
    cache_dir: Path | None = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], bool]:
    """Load pre-cleaned Parquet tables if valid; otherwise run full pipeline and persist cache.

    Returns (bundle, validation_checks, loaded_from_parquet_cache) with granular `load_timings` in bundle.
    """
    import time

    t_total = time.perf_counter()
    raw_dir, io_timings = ensure_dataset_present()
    target_cache = Path(cache_dir) if cache_dir is not None else PROCESSED_DIR
    fp = _source_fingerprint(raw_dir)

    if _cache_is_valid(target_cache, fp):
        t_pq = time.perf_counter()
        bundle, validation = _load_cache(target_cache, raw_dir)
        pq_ms = round((time.perf_counter() - t_pq) * 1000.0, 2)
        bundle["load_timings"] = {
            "mode": "warm_parquet_cache",
            "download_ms": io_timings["download_ms"],
            "extract_ms": io_timings["extract_ms"],
            "parse_ms": 0.0,
            "clean_ms": 0.0,
            "validate_ms": 0.0,
            "parquet_load_ms": pq_ms,
            "total_load_ms": round((time.perf_counter() - t_total) * 1000.0, 2),
        }
        return bundle, validation, True

    raw = load_raw_dataset(raw_dir)
    t_clean = time.perf_counter()
    bundle = run_cleaning_pipeline(raw)
    clean_ms = round((time.perf_counter() - t_clean) * 1000.0, 2)

    t_val = time.perf_counter()
    validation = validate_cleaned_dataset(bundle)
    val_ms = round((time.perf_counter() - t_val) * 1000.0, 2)

    try:
        _save_cache(target_cache, bundle, validation, fp)
    except Exception:
        # Read-only filesystem fallback
        pass

    # Release raw 340k DataFrame from memory once Parquet cache is written (DuckDB uses lazy CSV view!)
    bundle.pop("orders_raw", None)
    bundle.pop("orders_clean_all", None)

    bundle["load_timings"] = {
        "mode": "cold_csv_pipeline",
        **raw.get("io_timings", io_timings),
        "clean_ms": clean_ms,
        "validate_ms": val_ms,
        "parquet_load_ms": 0.0,
        "total_load_ms": round((time.perf_counter() - t_total) * 1000.0, 2),
    }
    return bundle, validation, False
