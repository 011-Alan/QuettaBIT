"""Data acquisition and raw file loading with automatic cloud-safe download."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Dict, Any

import pandas as pd
import requests

from src.config import DATASET_URL, EXTRACTED_DIR, RAW_DIR, REQUIRED_RAW_FILES


def ensure_dataset_present(data_dir: Path | None = None) -> Path:
    """Ensure the raw Zippto dataset files exist locally; download and extract if missing."""
    target_dir = Path(data_dir) if data_dir is not None else EXTRACTED_DIR
    if all((target_dir / fname).exists() for fname in REQUIRED_RAW_FILES):
        return target_dir

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_DIR / "zippto_night_owl_v1.1.zip"

    if not zip_path.exists():
        response = requests.get(DATASET_URL, timeout=120, stream=True)
        response.raise_for_status()
        with open(zip_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(target_dir)

    missing = [f for f in REQUIRED_RAW_FILES if not (target_dir / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"Dataset archive extracted to {target_dir}, but missing files: {missing}"
        )
    return target_dir


def load_raw_dataset(data_dir: Path | None = None) -> Dict[str, Any]:
    """Load all raw dataset files without mutating original source files."""
    base = ensure_dataset_present(data_dir)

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

    return {
        "orders_raw": orders_raw,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment_assignment": experiment_assignment,
        "cost_rider_by_hour": cost_rider_by_hour,
        "cost_sheet": cost_sheet,
        "data_dir": base,
    }
