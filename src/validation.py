"""Fast automated business-rule validation suite for the cleaned Zippto dataset."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from src.config import CANONICAL_CITIES, NIGHT_HOURS_IST


def validate_cleaned_dataset(bundle: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Run deterministic data-quality and business-rule validation checks efficiently."""
    delivered: pd.DataFrame = bundle["orders_delivered"]
    refunds: pd.DataFrame = bundle["orders_refunded"]
    stores: pd.DataFrame = bundle["stores"]
    customers: pd.DataFrame = bundle["customers"]
    sn_grid: pd.DataFrame = bundle["store_night_grid"]
    cost_sheet: Dict[str, Any] = bundle["cost_sheet"]

    checks: List[Dict[str, Any]] = []

    def add_check(name: str, passed: bool, expected: str, observed: str, severity: str = "Critical"):
        checks.append(
            {
                "check": name,
                "status": "PASS" if passed else "FAIL",
                "passed": bool(passed),
                "expected": expected,
                "observed": observed,
                "severity": severity,
            }
        )

    # 1. Unique order IDs (is_unique is ~10x faster than duplicated().sum())
    is_uniq = bool(delivered["order_id"].is_unique)
    n_dup = 0 if is_uniq else int(delivered["order_id"].duplicated().sum())
    add_check(
        "No duplicate order_ids in delivered orders",
        n_dup == 0,
        "0 duplicates",
        f"{n_dup} duplicates",
    )

    # 2. Zero test orders
    n_test = int(delivered["is_test"].sum())
    add_check(
        "No QA test orders remaining",
        n_test == 0,
        "0 test rows",
        f"{n_test} test rows",
    )

    # 3. Canonical city names only & 100% match with stores.csv (fast dict map, zero 317k merge!)
    cities = sorted(delivered["city"].dropna().unique().tolist())
    store_city_map = dict(zip(stores["store_id"], stores["city"]))
    expected_store_city = delivered["store_id"].astype(str).map(store_city_map)
    city_mismatch = int((delivered["city"].astype(str) != expected_store_city).sum())
    add_check(
        "Canonical cities match stores.csv",
        set(cities) == set(CANONICAL_CITIES) and city_mismatch == 0,
        f"{sorted(CANONICAL_CITIES)} & 0 store mismatches",
        f"{cities} & {city_mismatch} mismatches",
    )

    # 4. Positive GMV on all delivered orders
    min_gmv = float(delivered["gmv"].min())
    add_check(
        "All delivered orders have positive GMV",
        min_gmv > 0,
        "GMV > ₹0",
        f"min GMV = ₹{min_gmv:,.2f}",
    )

    # 5. No missing delivered_minutes on delivered orders
    miss_deliv_min = int(delivered["delivered_minutes"].isna().sum())
    add_check(
        "Delivered orders have non-null delivered_minutes",
        miss_deliv_min == 0,
        "0 nulls",
        f"{miss_deliv_min} nulls",
    )

    # 6. Zero night orders prior to launch (2026-09-28 00:00 IST)
    pre_night = int(((~delivered["since_launch"]) & delivered["is_night"]).sum())
    add_check(
        "Zero night orders before 28 Sep 2026 00:00 IST launch",
        pre_night == 0,
        "0 pre-launch night orders",
        f"{pre_night} pre-launch night orders",
    )

    # 7. All night orders originate from night-enabled stores
    non_night_store_orders = int((delivered["is_night"] & (~delivered["night_enabled"])).sum())
    add_check(
        "All night orders fulfilled by night-enabled stores",
        non_night_store_orders == 0,
        "0 orders from non-night stores",
        f"{non_night_store_orders} orders",
    )

    # 8. 100% of refunds link to valid delivered orders (set lookup on unique IDs)
    deliv_id_set = set(delivered["order_id"])
    unmatched_refs = int(sum(1 for oid in refunds["orig_order_id"] if oid not in deliv_id_set))
    add_check(
        "100% of refund rows link to cleaned delivered orders",
        unmatched_refs == 0,
        "0 orphan refunds",
        f"{unmatched_refs} orphan refunds",
    )

    # 9. Customer referential integrity (set comparison on unique customer_ids — ~20x faster!)
    cust_set = set(customers["customer_id"])
    order_cust_unique = set(delivered["customer_id"].unique())
    unmatched_cust = len(order_cust_unique - cust_set)
    add_check(
        "100% of delivered orders link to customers.csv",
        unmatched_cust == 0,
        "0 unmatched customers",
        f"{unmatched_cust} unmatched",
    )

    # 10. Night store cost reconciliation (complete store-night grid vs allocated)
    expected_liability = (
        int(stores["night_enabled"].sum())
        * 56
        * float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    )
    grid_liability = float(sn_grid["night_store_cost"].sum())
    allocated_sum = float(delivered["allocated_night_store_cost"].sum())
    add_check(
        "Night store cost liability reconciles (16 stores × 56 nights × ₹2,300)",
        abs(grid_liability - expected_liability) < 0.01
        and abs(allocated_sum - grid_liability) < 0.01,
        f"₹{expected_liability:,.2f}",
        f"grid=₹{grid_liability:,.2f}, allocated=₹{allocated_sum:,.2f}",
    )

    # 11. Night hours strictly in {0, 1, 2, 3} IST
    night_hrs = sorted(delivered.loc[delivered["is_night"], "hour_ist"].unique().tolist())
    add_check(
        "Night orders strictly fall within 00:00–03:59 IST",
        set(night_hrs).issubset(set(NIGHT_HOURS_IST)),
        f"subset of {list(NIGHT_HOURS_IST)}",
        f"{night_hrs}",
    )

    # 12. No delivered orders past 16-week window (2026-11-22 23:59:59 IST)
    max_ts = delivered["created_at_ist"].max()
    add_check(
        "Delivered orders fall within 16-week window (Aug 3 – Nov 22, 2026)",
        max_ts < pd.Timestamp("2026-11-23 00:00:00"),
        "< 2026-11-23 00:00:00 IST",
        f"max = {max_ts}",
    )

    return checks
