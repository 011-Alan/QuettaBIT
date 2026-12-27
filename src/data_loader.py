"""Reliable, cloud-safe dataset acquisition and loading service for Zippto Night Owl."""

from __future__ import annotations

import json
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, Tuple

import pandas as pd
import requests

from src.config import DATASET_URL, EXTRACTED_DIR, RAW_DIR, REQUIRED_RAW_FILES


def _validate_extracted_files(target_dir: Path) -> bool:
    """Confirm all required dataset files exist and are non-empty."""
    for fname in REQUIRED_RAW_FILES:
        fpath = target_dir / fname
        if not fpath.exists() or fpath.stat().st_size == 0:
            return False
    return True


def ensure_dataset_present(
    data_dir: Path | None = None,
) -> Tuple[Path, Dict[str, float]]:
    """Ensure required Zippto files exist locally; selectively extract only required files.

    Returns (target_dir, timings_ms_dict).
    """
    target_dir = Path(data_dir) if data_dir is not None else EXTRACTED_DIR
    timings = {"download_ms": 0.0, "extract_ms": 0.0}

    if _validate_extracted_files(target_dir):
        return target_dir, timings

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_DIR / "zippto_night_owl_v1.1.zip"

    # Download only if ZIP is absent or empty
    if not zip_path.exists() or zip_path.stat().st_size == 0:
        t0 = time.perf_counter()
        tmp_zip = zip_path.with_suffix(".zip.part")
        try:
            response = requests.get(DATASET_URL, timeout=120, stream=True)
            response.raise_for_status()
            with open(tmp_zip, "wb") as f:
                for chunk in response.iter_content(chunk_size=1024 * 256):
                    if chunk:
                        f.write(chunk)
            tmp_zip.replace(zip_path)
        except Exception as exc:
            if tmp_zip.exists():
                tmp_zip.unlink(missing_ok=True)
            raise RuntimeError(
                f"Failed to download Zippto dataset archive from {DATASET_URL}: {exc}"
            ) from exc
        timings["download_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

    # Selectively extract ONLY required dataset files (avoids unnecessary extraction & traversal)
    t_ex = time.perf_counter()
    required_set = set(REQUIRED_RAW_FILES)
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            member_name = Path(info.filename).name
            if member_name not in required_set or ".." in Path(info.filename).parts:
                continue
            dest = target_dir / member_name
            with zf.open(info, "r") as src_f, open(dest, "wb") as dst_f:
                dst_f.write(src_f.read())
    timings["extract_ms"] = round((time.perf_counter() - t_ex) * 1000.0, 2)

    if not _validate_extracted_files(target_dir):
        missing = [f for f in REQUIRED_RAW_FILES if not (target_dir / f).exists()]
        raise FileNotFoundError(
            f"Dataset archive extracted to {target_dir}, but missing or empty files: {missing}"
        )
    return target_dir, timings


def load_raw_dataset(data_dir: Path | None = None) -> Dict[str, Any]:
    """Load all raw dataset files with timing telemetry without mutating source files."""
    base, io_timings = ensure_dataset_present(data_dir)
    t_parse = time.perf_counter()

    orders_raw = pd.read_csv(base / "orders.csv", low_memory=False)
    customers = pd.read_csv(base / "customers.csv", low_memory=False)
    stores = pd.read_csv(base / "stores.csv", low_memory=False)
    riders = pd.read_csv(base / "riders.csv", low_memory=False)
    experiment_assignment = pd.read_csv(
        base / "experiment_assignment.csv", low_memory=False
    )
    cost_rider_by_hour = pd.read_csv(base / "cost_rider_by_hour.csv")
    with open(base / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    # Validate minimum expected schema integrity before returning
    required_order_cols = {"order_id", "customer_id", "store_id", "city", "created_at", "status", "gmv", "is_test"}
    if not required_order_cols.issubset(orders_raw.columns) or len(orders_raw) == 0:
        raise ValueError("Corrupted or incomplete orders.csv detected.")

    parse_ms = round((time.perf_counter() - t_parse) * 1000.0, 2)

    return {
        "orders_raw": orders_raw,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment_assignment": experiment_assignment,
        "cost_rider_by_hour": cost_rider_by_hour,
        "cost_sheet": cost_sheet,
        "data_dir": base,
        "io_timings": {**io_timings, "parse_ms": parse_ms},
    }
