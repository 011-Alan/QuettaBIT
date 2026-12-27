"""Thread-safe in-memory DuckDB analytical engine over the cleaned Zippto tables."""

from __future__ import annotations

import re
import threading
import time
from typing import Any, Dict

import duckdb
import pandas as pd


class QuettaDB:
    """Concurrency-safe analytical DuckDB wrapper exposing read-only SQL for Streamlit Cloud."""

    def __init__(self, bundle: Dict[str, Any]):
        t0 = time.perf_counter()
        self._lock = threading.Lock()
        self.con = duckdb.connect(database=":memory:")
        self._register_tables(bundle)
        self.init_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    def _register_tables(self, bundle: Dict[str, Any]) -> None:
        table_keys = [
            "orders_raw",
            "orders_delivered",
            "orders_refunded",
            "orders_cancelled",
            "orders_clean_all",
            "customers",
            "stores",
            "riders",
            "experiment_assignment",
            "cost_rider_by_hour",
            "store_night_grid",
        ]
        for key in table_keys:
            if key in bundle and isinstance(bundle[key], pd.DataFrame):
                self.con.register(key, bundle[key])

        # Expose raw orders.csv lazily via DuckDB CSV scanner (keeps created_at VARCHAR for Q11 UTC 'Z' check!)
        if "orders_raw" not in bundle and "data_dir" in bundle:
            raw_csv = str((bundle["data_dir"] / "orders.csv").resolve()).replace("\\", "/")
            self.con.execute(
                f"CREATE OR REPLACE VIEW orders_raw AS "
                f"SELECT * FROM read_csv_auto('{raw_csv}', types={{'created_at': 'VARCHAR'}})"
            )

        cs = bundle["cost_sheet"]
        cs_df = pd.DataFrame(
            [
                {
                    "gross_margin_on_goods": float(cs["gross_margin_on_goods"]),
                    "packaging_cost_per_order": float(cs["packaging_cost_per_order"]),
                    "night_store_cost_per_store_per_night_inr": float(
                        cs["night_store_cost_per_store_per_night_inr"]
                    ),
                }
            ]
        )
        self.con.register("cost_sheet", cs_df)

    def query(self, sql: str) -> pd.DataFrame:
        """Execute a validated read-only SELECT/WITH query safely across concurrent user sessions."""
        cleaned = sql.strip().lstrip("(")
        upper = cleaned.upper()
        if not (upper.startswith("SELECT") or upper.startswith("WITH")):
            raise ValueError("Only read-only SELECT / WITH queries are permitted.")
        forbidden = re.search(
            r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|ATTACH|COPY|PRAGMA|EXPORT|LOAD|INSTALL)\b",
            upper,
        )
        if forbidden:
            raise ValueError(f"Disallowed SQL keyword detected: {forbidden.group(0)}")

        with self._lock:
            return self.con.execute(sql).df()
