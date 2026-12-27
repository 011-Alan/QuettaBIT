"""In-memory DuckDB analytical database over the cleaned Zippto tables."""

from __future__ import annotations

import re
from typing import Any, Dict

import duckdb
import pandas as pd


class QuettaDB:
    """Analytical DuckDB wrapper exposing read-only SQL over verified Zippto tables."""

    def __init__(self, bundle: Dict[str, Any]):
        self.con = duckdb.connect(database=":memory:")
        self._register_tables(bundle)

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

        # If orders_raw was omitted (fast Parquet cache boot), expose it as a lazy DuckDB CSV view
        # Keep `created_at` as VARCHAR so ISO-8601 trailing 'Z' (UTC) detection in Q11 stays exact!
        if "orders_raw" not in bundle and "data_dir" in bundle:
            raw_csv = str((bundle["data_dir"] / "orders.csv").resolve()).replace("\\", "/")
            self.con.execute(
                f"CREATE OR REPLACE VIEW orders_raw AS "
                f"SELECT * FROM read_csv_auto('{raw_csv}', types={{'created_at': 'VARCHAR'}})"
            )

        # Also materialize cost_sheet as a 1-row SQL table so SQL queries are 100% self-contained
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
        """Execute a validated read-only SELECT/WITH SQL query and return a DataFrame."""
        cleaned = sql.strip().lstrip("(")
        upper = cleaned.upper()
        if not (upper.startswith("SELECT") or upper.startswith("WITH")):
            raise ValueError("Only read-only SELECT / WITH queries are permitted.")
        forbidden = re.search(
            r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|ATTACH|COPY|PRAGMA|EXPORT)\b",
            upper,
        )
        if forbidden:
            raise ValueError(
                f"Disallowed SQL keyword detected: {forbidden.group(0)}"
            )
        return self.con.execute(sql).df()
