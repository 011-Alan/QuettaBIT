"""Multi-dataset Universal Workspace manager with safe ingestion, versioning, undo, and telemetry."""

from __future__ import annotations

import hashlib
import io
import json
import os
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import duckdb
import numpy as np
import pandas as pd

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".json", ".parquet", ".zip"}
MAX_ZIP_MEMBERS = 25
MAX_ZIP_UNCOMPRESSED_BYTES = 250 * 1024 * 1024  # 250 MB zip-bomb guard


@dataclass
class AuditEntry:
    """Single logged transformation or edit action on a workspace dataset."""

    timestamp: str
    dataset_name: str
    action: str
    category: str  # "safe_auto" | "recommended" | "high_risk" | "manual_edit" | "ai_formula" | "join"
    columns_affected: List[str]
    rows_before: int
    rows_after: int
    details: str
    rationale: str = ""
    is_ai_generated: bool = False


@dataclass
class DatasetRecord:
    """Versioned dataset container preserving original, processed, and user-modified frames."""

    name: str
    source_filename: str
    file_format: str
    original_df: pd.DataFrame
    processed_df: pd.DataFrame
    active_df: pd.DataFrame
    import_status: str = "Imported"
    processing_status: str = "Profiled (Lightweight)"
    version: int = 1
    undo_stack: List[pd.DataFrame] = field(default_factory=list)
    redo_stack: List[pd.DataFrame] = field(default_factory=list)
    audit_trail: List[AuditEntry] = field(default_factory=list)
    ai_columns: List[str] = field(default_factory=list)
    profile: Optional[Dict[str, Any]] = None
    processing_stages: List[Dict[str, Any]] = field(default_factory=list)
    cleaning_recommendations: List[Dict[str, Any]] = field(default_factory=list)
    load_time_ms: float = 0.0
    sheet_name: Optional[str] = None
    selected_for_analysis: bool = True

    @property
    def n_rows(self) -> int:
        return int(len(self.active_df))

    @property
    def n_cols(self) -> int:
        return int(len(self.active_df.columns))

    @property
    def memory_mb(self) -> float:
        return float(self.active_df.memory_usage(deep=True).sum() / (1024 * 1024))

    @property
    def cache_key(self) -> str:
        raw = f"{self.name}:{self.version}:{self.n_rows}:{self.n_cols}:{list(self.active_df.columns)}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def push_change(
        self,
        new_df: pd.DataFrame,
        *,
        action: str,
        category: str,
        columns_affected: List[str],
        details: str,
        rationale: str = "",
        is_ai_generated: bool = False,
        update_processed: bool = False,
    ) -> None:
        """Apply a change while preserving undo history, audit trail, and dependency version bump."""
        rows_before = len(self.active_df)
        self.undo_stack.append(self.active_df.copy())
        if len(self.undo_stack) > 20:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

        self.active_df = new_df.copy()
        if update_processed:
            self.processed_df = new_df.copy()
            self.processing_status = "Cleaned & Processed"
        else:
            self.processing_status = "User Modified"

        self.version += 1
        self.audit_trail.append(
            AuditEntry(
                timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
                dataset_name=self.name,
                action=action,
                category=category,
                columns_affected=columns_affected,
                rows_before=rows_before,
                rows_after=len(self.active_df),
                details=details,
                rationale=rationale,
                is_ai_generated=is_ai_generated,
            )
        )

    def undo(self) -> bool:
        if not self.undo_stack:
            return False
        self.redo_stack.append(self.active_df.copy())
        self.active_df = self.undo_stack.pop()
        self.version += 1
        self.audit_trail.append(
            AuditEntry(
                timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
                dataset_name=self.name,
                action="Undo last transformation",
                category="manual_edit",
                columns_affected=[],
                rows_before=len(self.redo_stack[-1]),
                rows_after=len(self.active_df),
                details="Restored previous state from undo stack.",
            )
        )
        return True

    def redo(self) -> bool:
        if not self.redo_stack:
            return False
        self.undo_stack.append(self.active_df.copy())
        self.active_df = self.redo_stack.pop()
        self.version += 1
        return True

    def restore_original(self) -> None:
        self.push_change(
            self.original_df.copy(),
            action="Restore Original Dataset",
            category="manual_edit",
            columns_affected=list(self.original_df.columns),
            details="Reset active dataset back to untouched original import.",
        )
        self.ai_columns.clear()


class UniversalWorkspace:
    """Central in-memory multi-dataset workspace with DuckDB SQL engine & perf telemetry."""

    def __init__(self) -> None:
        self.datasets: Dict[str, DatasetRecord] = {}
        self.active_dataset_name: Optional[str] = None
        self.relationships: List[Dict[str, Any]] = []
        self.approved_joins: List[Dict[str, Any]] = []
        self.perf_log: List[Dict[str, Any]] = []
        self.ai_chat_history: List[Dict[str, Any]] = []
        self.contextual_ai_history: Dict[str, List[Dict[str, Any]]] = {}
        self.custom_dashboard_config: Dict[str, Any] = {}

    def record_perf(self, stage: str, duration_ms: float, detail: str = "") -> None:
        self.perf_log.append(
            {
                "timestamp": time.strftime("%H:%M:%S"),
                "stage": stage,
                "duration_ms": round(float(duration_ms), 2),
                "detail": detail,
            }
        )
        if len(self.perf_log) > 200:
            self.perf_log = self.perf_log[-200:]

    def unique_name(self, base_name: str) -> str:
        clean = "".join(c if (c.isalnum() or c in "_- ") else "_" for c in base_name).strip()
        clean = clean or "dataset"
        if clean not in self.datasets:
            return clean
        idx = 2
        while f"{clean}_{idx}" in self.datasets:
            idx += 1
        return f"{clean}_{idx}"

    def add_dataset(
        self,
        name: str,
        df: pd.DataFrame,
        source_filename: str,
        file_format: str,
        load_time_ms: float = 0.0,
        sheet_name: Optional[str] = None,
        replace_if_exists: bool = False,
    ) -> DatasetRecord:
        final_name = name if replace_if_exists else self.unique_name(name)
        # Ensure clean unique string column names
        df = df.copy()
        df.columns = _deduplicate_columns([str(c).strip() or f"col_{i}" for i, c in enumerate(df.columns)])

        rec = DatasetRecord(
            name=final_name,
            source_filename=source_filename,
            file_format=file_format.upper(),
            original_df=df.copy(),
            processed_df=df.copy(),
            active_df=df,
            load_time_ms=load_time_ms,
            sheet_name=sheet_name,
        )
        self.datasets[final_name] = rec
        if self.active_dataset_name is None or replace_if_exists:
            self.active_dataset_name = final_name
        self.record_perf(
            "File Load",
            load_time_ms,
            f"{final_name} ({rec.n_rows:,} rows × {rec.n_cols} cols, {rec.file_format})",
        )
        return rec

    def rename_dataset(self, old_name: str, new_name: str) -> str:
        if old_name not in self.datasets:
            raise KeyError(old_name)
        target = self.unique_name(new_name) if new_name != old_name else old_name
        rec = self.datasets.pop(old_name)
        rec.name = target
        self.datasets[target] = rec
        if self.active_dataset_name == old_name:
            self.active_dataset_name = target
        return target

    def remove_dataset(self, name: str) -> None:
        if name in self.datasets:
            del self.datasets[name]
        if self.active_dataset_name == name:
            self.active_dataset_name = next(iter(self.datasets.keys()), None)

    def get_active(self) -> Optional[DatasetRecord]:
        if self.active_dataset_name and self.active_dataset_name in self.datasets:
            return self.datasets[self.active_dataset_name]
        if self.datasets:
            self.active_dataset_name = next(iter(self.datasets.keys()))
            return self.datasets[self.active_dataset_name]
        return None

    def metadata_table(self) -> pd.DataFrame:
        rows = []
        for rec in self.datasets.values():
            rows.append(
                {
                    "Dataset": rec.name,
                    "Source File": rec.source_filename + (f" [{rec.sheet_name}]" if rec.sheet_name else ""),
                    "Format": rec.file_format,
                    "Rows": rec.n_rows,
                    "Columns": rec.n_cols,
                    "Memory (MB)": round(rec.memory_mb, 2),
                    "Import Status": rec.import_status,
                    "Processing Status": rec.processing_status,
                    "Version": f"v{rec.version}",
                    "Load (ms)": round(rec.load_time_ms, 1),
                    "Analyze": rec.selected_for_analysis,
                }
            )
        return pd.DataFrame(rows)

    def run_duckdb_query(self, sql: str) -> pd.DataFrame:
        """Execute a strictly read-only SELECT/WITH SQL query across all active workspace tables."""
        import re

        cleaned = sql.strip().lstrip("(")
        upper = cleaned.upper()
        if not (upper.startswith("SELECT") or upper.startswith("WITH")):
            raise ValueError("Only read-only SELECT / WITH queries are permitted.")
        if re.search(
            r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|ATTACH|COPY|PRAGMA|EXPORT|LOAD|INSTALL)\b",
            upper,
        ):
            raise ValueError("Disallowed SQL keyword detected.")

        t0 = time.perf_counter()
        con = duckdb.connect(database=":memory:")
        try:
            for name, rec in self.datasets.items():
                safe_tbl = "".join(c if (c.isalnum() or c == "_") else "_" for c in name)
                con.register(safe_tbl, rec.active_df)
            res = con.execute(sql).df()
        finally:
            con.close()
        self.record_perf("DuckDB Query", (time.perf_counter() - t0) * 1000.0, sql[:80])
        return res


def _deduplicate_columns(cols: List[str]) -> List[str]:
    seen: Dict[str, int] = {}
    out: List[str] = []
    for c in cols:
        if c not in seen:
            seen[c] = 1
            out.append(c)
        else:
            seen[c] += 1
            out.append(f"{c}_{seen[c]}")
    return out


def _read_single_bytes(
    raw_bytes: bytes,
    filename: str,
    selected_sheets: Optional[List[str]] = None,
) -> List[Tuple[str, pd.DataFrame, str, Optional[str]]]:
    """Read supported file bytes into a list of (dataset_name, df, fmt, sheet_name)."""
    ext = Path(filename).suffix.lower()
    stem = Path(filename).stem
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file format '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}")

    bio = io.BytesIO(raw_bytes)
    if ext == ".csv":
        try:
            df = pd.read_csv(bio, low_memory=False)
        except UnicodeDecodeError:
            bio.seek(0)
            df = pd.read_csv(bio, encoding="latin-1", low_memory=False)
        return [(stem, df, "CSV", None)]

    if ext in (".xlsx", ".xls"):
        engine = "openpyxl" if ext == ".xlsx" else "xlrd"
        xl = pd.ExcelFile(bio, engine=engine)
        sheets = selected_sheets if selected_sheets else xl.sheet_names
        results: List[Tuple[str, pd.DataFrame, str, Optional[str]]] = []
        for s in sheets:
            if s in xl.sheet_names:
                df = xl.parse(s)
                ds_name = stem if len(sheets) == 1 else f"{stem}_{s}"
                results.append((ds_name, df, ext.lstrip(".").upper(), s))
        return results

    if ext == ".json":
        text = raw_bytes.decode("utf-8", errors="replace").strip()
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                df = pd.json_normalize(parsed)
            elif isinstance(parsed, dict):
                # Check if dict holds a single top-level records list
                list_vals = [v for v in parsed.values() if isinstance(v, list) and len(v) > 0]
                if len(list_vals) == 1 and isinstance(list_vals[0][0], dict):
                    df = pd.json_normalize(list_vals[0])
                else:
                    df = pd.json_normalize(parsed)
            else:
                df = pd.DataFrame({"value": [parsed]})
        except json.JSONDecodeError:
            # Try JSON Lines (NDJSON)
            bio.seek(0)
            df = pd.read_json(bio, lines=True)
        return [(stem, df, "JSON", None)]

    if ext == ".parquet":
        df = pd.read_parquet(bio)
        return [(stem, df, "PARQUET", None)]

    if ext == ".zip":
        return _read_zip_safely(raw_bytes, filename)

    raise ValueError(f"Unsupported file extension: {ext}")


def _read_zip_safely(
    raw_bytes: bytes, zip_filename: str
) -> List[Tuple[str, pd.DataFrame, str, Optional[str]]]:
    """Safely extract supported files from ZIP in memory with path-traversal & zip-bomb guards."""
    results: List[Tuple[str, pd.DataFrame, str, Optional[str]]] = []
    total_uncompressed = 0

    with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > MAX_ZIP_MEMBERS:
            raise ValueError(f"ZIP archive exceeds maximum {MAX_ZIP_MEMBERS} files ({len(infos)} found).")

        for info in infos:
            # Security: reject path traversal / absolute paths / macOS resource forks
            member_name = info.filename.replace("\\", "/")
            if (
                member_name.startswith("/")
                or ".." in Path(member_name).parts
                or member_name.startswith("__MACOSX/")
                or Path(member_name).name.startswith(".")
            ):
                continue

            sub_ext = Path(member_name).suffix.lower()
            if sub_ext not in (SUPPORTED_EXTENSIONS - {".zip"}):
                continue

            total_uncompressed += info.file_size
            if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise ValueError(
                    f"ZIP uncompressed contents exceed safety limit ({MAX_ZIP_UNCOMPRESSED_BYTES // (1024*1024)} MB)."
                )

            member_bytes = zf.read(info)
            sub_loaded = _read_single_bytes(member_bytes, Path(member_name).name)
            for ds_name, df, fmt, sheet in sub_loaded:
                results.append((ds_name, df, f"ZIP/{fmt}", sheet))

    if not results:
        raise ValueError(f"No supported data files (CSV/XLSX/XLS/JSON/Parquet) found inside '{zip_filename}'.")
    return results


def inspect_excel_sheets(raw_bytes: bytes, filename: str) -> List[str]:
    """Quickly inspect worksheet names inside an uploaded Excel workbook."""
    ext = Path(filename).suffix.lower()
    if ext not in (".xlsx", ".xls"):
        return []
    engine = "openpyxl" if ext == ".xlsx" else "xlrd"
    xl = pd.ExcelFile(io.BytesIO(raw_bytes), engine=engine)
    return list(xl.sheet_names)


def ingest_bytes_into_workspace(
    workspace: UniversalWorkspace,
    raw_bytes: bytes,
    filename: str,
    custom_name: Optional[str] = None,
    selected_sheets: Optional[List[str]] = None,
    replace_if_exists: bool = False,
) -> List[DatasetRecord]:
    """Validate, read, and register one or multiple datasets from uploaded file bytes."""
    t0 = time.perf_counter()
    loaded = _read_single_bytes(raw_bytes, filename, selected_sheets=selected_sheets)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    per_ds_ms = elapsed_ms / max(len(loaded), 1)

    records: List[DatasetRecord] = []
    for idx, (ds_name, df, fmt, sheet) in enumerate(loaded):
        target_name = (
            custom_name
            if (custom_name and len(loaded) == 1)
            else (f"{custom_name}_{idx + 1}" if custom_name else ds_name)
        )
        rec = workspace.add_dataset(
            name=target_name,
            df=df,
            source_filename=filename,
            file_format=fmt,
            load_time_ms=per_ds_ms,
            sheet_name=sheet,
            replace_if_exists=replace_if_exists,
        )
        records.append(rec)
    return records


def load_sample_workspace(workspace: UniversalWorkspace, pack: str = "retail_ecommerce") -> List[DatasetRecord]:
    """Generate realistic multi-table sample datasets with planted quality issues for instant testing."""
    rng = np.random.default_rng(42)
    t0 = time.perf_counter()

    if pack == "retail_ecommerce":
        n_cust = 320
        n_ord = 1800
        regions = ["North", "South", "East", "West"]
        segments = ["Enterprise", "Mid-Market", "Consumer"]
        cust_df = pd.DataFrame(
            {
                "customer_id": [f"CUST-{1000 + i}" for i in range(n_cust)],
                "customer_name": [f"Account {1000 + i}" for i in range(n_cust)],
                "region": rng.choice(regions, size=n_cust, p=[0.32, 0.28, 0.22, 0.18]),
                "segment": rng.choice(segments, size=n_cust, p=[0.2, 0.35, 0.45]),
                "signup_date": pd.to_datetime("2025-01-01")
                + pd.to_timedelta(rng.integers(0, 365, size=n_cust), unit="D"),
            }
        )
        dates = pd.date_range("2026-01-01", "2026-09-30", freq="D")
        ord_dates = rng.choice(dates, size=n_ord)
        categories = ["Electronics", "Home & Kitchen", "Apparel", "Beauty", "Groceries"]
        cats = rng.choice(categories, size=n_ord, p=[0.26, 0.22, 0.20, 0.17, 0.15])
        base_price = np.where(
            cats == "Electronics", 145.0,
            np.where(cats == "Home & Kitchen", 78.0,
            np.where(cats == "Apparel", 56.0,
            np.where(cats == "Beauty", 42.0, 28.0)))
        )
        qty = rng.integers(1, 5, size=n_ord)
        revenue = np.round(base_price * qty * rng.lognormal(0.0, 0.32, size=n_ord), 2)
        # Plant a few extreme outliers and missing values + duplicates for explainable cleaning!
        cost = np.round(revenue * rng.uniform(0.54, 0.78, size=n_ord), 2)
        discount = np.round(revenue * rng.choice([0.0, 0.05, 0.10, 0.18], size=n_ord, p=[0.55, 0.2, 0.15, 0.10]), 2)
        profit = np.round(revenue - discount - cost, 2)
        rating = np.round(np.clip(rng.normal(4.2, 0.65, size=n_ord), 1.0, 5.0), 1)
        ord_df = pd.DataFrame(
            {
                "order_id": [f"ORD-{10000 + i}" for i in range(n_ord)],
                "customer_id": rng.choice(cust_df["customer_id"], size=n_ord),
                "order_date": pd.to_datetime(ord_dates).strftime("%Y-%m-%d"),
                "product_category": cats,
                "channel": rng.choice(["Web", "Mobile App", "Marketplace"], size=n_ord, p=[0.42, 0.43, 0.15]),
                "quantity": qty,
                "revenue": revenue,
                "discount": discount,
                "cost": cost,
                "profit": profit,
                "delivery_days": rng.integers(1, 8, size=n_ord).astype(float),
                "customer_rating": rating,
            }
        )
        # Inject realistic mess: 4% missing skewed revenue, 5% missing symmetric rating, 3% missing channel, 24 duplicates
        ord_df.loc[rng.choice(n_ord, size=65, replace=False), "revenue"] = np.nan
        ord_df.loc[rng.choice(n_ord, size=80, replace=False), "customer_rating"] = np.nan
        ord_df.loc[rng.choice(n_ord, size=50, replace=False), "channel"] = np.nan
        ord_df.loc[rng.choice(n_ord, size=6, replace=False), "revenue"] = rng.uniform(3500, 6200, size=6).round(2)
        ord_df = pd.concat([ord_df, ord_df.iloc[:24]], ignore_index=True)

        ms = (time.perf_counter() - t0) * 1000.0
        r1 = workspace.add_dataset("retail_orders", ord_df, "sample_retail_orders.csv", "SAMPLE/CSV", ms / 2)
        r2 = workspace.add_dataset("retail_customers", cust_df, "sample_retail_customers.csv", "SAMPLE/CSV", ms / 2)
        workspace.active_dataset_name = r1.name
        return [r1, r2]

    if pack == "healthcare_ops":
        n = 1200
        depts = ["Cardiology", "Orthopedics", "Pediatrics", "Emergency", "Neurology"]
        dates = pd.date_range("2026-01-01", "2026-08-31", freq="D")
        df = pd.DataFrame(
            {
                "visit_id": [f"VIS-{20000 + i}" for i in range(n)],
                "patient_id": [f"PAT-{rng.integers(1, 450):04d}" for _ in range(n)],
                "visit_date": pd.to_datetime(rng.choice(dates, size=n)).strftime("%Y-%m-%d"),
                "department": rng.choice(depts, size=n, p=[0.22, 0.20, 0.18, 0.26, 0.14]),
                "wait_time_minutes": np.round(rng.lognormal(3.1, 0.55, size=n), 1),
                "treatment_cost": np.round(rng.lognormal(5.8, 0.65, size=n), 2),
                "satisfaction_score": np.round(np.clip(rng.normal(4.1, 0.7, size=n), 1.0, 5.0), 1),
                "readmitted_30d": rng.choice(["No", "Yes"], size=n, p=[0.88, 0.12]),
            }
        )
        df.loc[rng.choice(n, size=48, replace=False), "wait_time_minutes"] = np.nan
        df.loc[rng.choice(n, size=36, replace=False), "satisfaction_score"] = np.nan
        df = pd.concat([df, df.iloc[:15]], ignore_index=True)
        ms = (time.perf_counter() - t0) * 1000.0
        rec = workspace.add_dataset("clinic_visits", df, "sample_clinic_visits.csv", "SAMPLE/CSV", ms)
        workspace.active_dataset_name = rec.name
        return [rec]

    # SaaS Finance P&L
    months = pd.date_range("2025-01-01", periods=24, freq="MS")
    regions = ["Americas", "EMEA", "APAC"]
    rows = []
    for m_idx, dt in enumerate(months):
        for reg in regions:
            base_mrr = {"Americas": 180000, "EMEA": 125000, "APAC": 85000}[reg]
            growth = 1.0 + 0.025 * m_idx + rng.normal(0, 0.015)
            rev = round(base_mrr * growth, 2)
            cogs = round(rev * rng.uniform(0.22, 0.30), 2)
            mktg = round(rev * rng.uniform(0.18, 0.28), 2)
            opex = round(rev * rng.uniform(0.20, 0.27), 2)
            rows.append(
                {
                    "period_month": dt.strftime("%Y-%m-%d"),
                    "region": reg,
                    "active_customers": int(rev / rng.uniform(420, 480)),
                    "mrr_revenue": rev,
                    "cogs": cogs,
                    "marketing_spend": mktg,
                    "operating_expense": opex,
                    "net_profit": round(rev - cogs - mktg - opex, 2),
                    "churn_rate_pct": round(rng.uniform(1.8, 4.9), 2),
                }
            )
    df = pd.DataFrame(rows)
    ms = (time.perf_counter() - t0) * 1000.0
    rec = workspace.add_dataset("saas_financials", df, "sample_saas_financials.csv", "SAMPLE/CSV", ms)
    workspace.active_dataset_name = rec.name
    return [rec]
