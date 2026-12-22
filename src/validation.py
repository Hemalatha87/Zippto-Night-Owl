"""Validation suite for Zippto Night Owl cleaned datasets (Phase 2).

Verifies primary keys, foreign keys, city standardization, timestamp conversion,
numeric/business constraints, and exact row-count reconciliation across all
processed outputs in ``data/processed/``.

Usage:
    python -m src.validation
"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from src.data_cleaning import CANONICAL_CITIES, PROCESSED_DATA_DIR


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def validate_processed_datasets(processed_dir: Path = PROCESSED_DATA_DIR) -> dict[str, Any]:
    """Run all validation checks and return structured pass/fail results."""
    checks: list[dict[str, Any]] = []

    def record(name: str, passed: bool, detail: Any) -> None:
        checks.append({"check": name, "passed": bool(passed), "detail": detail})

    required_files = [
        "cleaned_orders.csv",
        "cleaned_refunds.csv",
        "cleaned_cancelled_orders.csv",
        "cleaned_customers.csv",
        "cleaned_stores.csv",
        "cleaned_riders.csv",
        "cleaned_experiment_assignment.csv",
        "cleaning_log.csv",
        "week17_outside_window_rows.csv",
        "data_quality_summary.json",
    ]
    missing = [f for f in required_files if not (processed_dir / f).exists()]
    record("required_processed_files_exist", len(missing) == 0, {"missing": missing})
    if missing:
        return {"all_passed": False, "checks": checks}

    customers = _load_csv(processed_dir / "cleaned_customers.csv")
    stores = _load_csv(processed_dir / "cleaned_stores.csv")
    riders = _load_csv(processed_dir / "cleaned_riders.csv")
    assignments = _load_csv(processed_dir / "cleaned_experiment_assignment.csv")
    orders = _load_csv(processed_dir / "cleaned_orders.csv")
    refunds = _load_csv(processed_dir / "cleaned_refunds.csv")
    cancelled = _load_csv(processed_dir / "cleaned_cancelled_orders.csv")
    summary = json.loads((processed_dir / "data_quality_summary.json").read_text(encoding="utf-8"))

    # 1. Primary keys unique & non-empty
    for label, rows, pk in [
        ("customers", customers, "customer_id"),
        ("stores", stores, "store_id"),
        ("riders", riders, "rider_id"),
        ("assignments", assignments, "customer_id"),
        ("orders", orders, "order_id"),
        ("refunds_pk", refunds, "refund_order_id"),
        ("refunds_base_order_id", refunds, "base_order_id"),
        ("cancelled", cancelled, "order_id"),
    ]:
        keys = [r[pk] for r in rows]
        blank = sum(1 for k in keys if not k)
        dups = len(keys) - len(set(keys))
        record(f"pk_unique_{label}", blank == 0 and dups == 0, {"rows": len(keys), "blank": blank, "dups": dups})

    # 2. Foreign key integrity
    cust_map = {r["customer_id"]: r for r in customers}
    store_map = {r["store_id"]: r for r in stores}
    rider_map = {r["rider_id"]: r for r in riders}
    assign_ids = {r["customer_id"] for r in assignments}
    order_ids = {r["order_id"] for r in orders}

    record(
        "customers_1to1_experiment_assignment",
        set(cust_map.keys()) == assign_ids,
        {"customers": len(cust_map), "assignments": len(assign_ids)},
    )

    orphan_cust = sum(1 for r in orders if r["customer_id"] not in cust_map)
    orphan_store = sum(1 for r in orders if r["store_id"] not in store_map)
    orphan_rider = sum(1 for r in orders if r["rider_id"] not in rider_map)
    orphan_ref = sum(1 for r in refunds if r["base_order_id"] not in order_ids)
    record(
        "fk_integrity_orders",
        orphan_cust == 0 and orphan_store == 0 and orphan_rider == 0,
        {"orphan_customers": orphan_cust, "orphan_stores": orphan_store, "orphan_riders": orphan_rider},
    )
    record("fk_integrity_refunds_to_orders", orphan_ref == 0, {"orphan_refunds": orphan_ref})

    # 3. City standardization & cross-table consistency
    bad_cities = {r["city"] for r in orders if r["city"] not in CANONICAL_CITIES}
    city_mismatch_store = sum(1 for r in orders if r["city"] != store_map[r["store_id"]]["city"])
    city_mismatch_rider = sum(1 for r in orders if r["city"] != rider_map[r["rider_id"]]["city"])
    city_mismatch_cust = sum(1 for r in orders if r["city"] != cust_map[r["customer_id"]]["city"])
    record(
        "city_standardization_and_match",
        len(bad_cities) == 0 and city_mismatch_store == 0 and city_mismatch_rider == 0 and city_mismatch_cust == 0,
        {
            "bad_cities": sorted(bad_cities),
            "mismatch_store": city_mismatch_store,
            "mismatch_rider": city_mismatch_rider,
            "mismatch_customer": city_mismatch_cust,
        },
    )

    # 4. Status & test-order isolation
    bad_status_orders = sum(1 for r in orders if r["status"] != "DELIVERED")
    test_in_orders = sum(1 for r in orders if r["is_test"] != "False")
    test_in_refunds = sum(1 for r in refunds if r["is_test"] != "False")
    test_in_cancelled = sum(1 for r in cancelled if r["is_test"] != "False")
    record(
        "orders_delivered_only_no_tests",
        bad_status_orders == 0 and test_in_orders == 0 and test_in_refunds == 0 and test_in_cancelled == 0,
        {
            "non_delivered_in_orders": bad_status_orders,
            "test_in_orders": test_in_orders,
            "test_in_refunds": test_in_refunds,
            "test_in_cancelled": test_in_cancelled,
        },
    )

    # 5. Timestamp & derived flag consistency
    bad_tz = 0
    bad_hour = 0
    bad_night_flag = 0
    for r in orders:
        dt = datetime.fromisoformat(r["created_at_ist"])
        if dt.utcoffset() is None or int(dt.utcoffset().total_seconds()) != 19800:
            bad_tz += 1
        h = int(r["hour"])
        if h != dt.hour or not (0 <= h <= 23):
            bad_hour += 1
        expected_night = "True" if 0 <= h < 4 else "False"
        if r["is_night"] != expected_night:
            bad_night_flag += 1
    record(
        "timestamps_ist_and_flags_valid",
        bad_tz == 0 and bad_hour == 0 and bad_night_flag == 0,
        {"bad_tz": bad_tz, "bad_hour": bad_hour, "bad_night_flag": bad_night_flag},
    )

    # 6. Numeric constraints
    neg_gmv = sum(1 for r in orders if float(r["gmv"]) <= 0)
    neg_disc = sum(1 for r in orders if float(r["discount"]) < 0)
    disc_gt_gmv = sum(1 for r in orders if float(r["discount"]) > float(r["gmv"]))
    neg_fee = sum(1 for r in orders if float(r["delivery_fee"]) < 0)
    bad_deliv_min = sum(1 for r in orders if not r["delivered_minutes"] or float(r["delivered_minutes"]) <= 0)
    bad_ref_gmv = sum(1 for r in refunds if float(r["gmv"]) >= 0)
    record(
        "numeric_constraints_valid",
        neg_gmv == 0 and neg_disc == 0 and disc_gt_gmv == 0 and neg_fee == 0 and bad_deliv_min == 0 and bad_ref_gmv == 0,
        {
            "non_positive_order_gmv": neg_gmv,
            "negative_discount": neg_disc,
            "discount_gt_gmv": disc_gt_gmv,
            "negative_delivery_fee": neg_fee,
            "bad_delivered_minutes": bad_deliv_min,
            "non_negative_refund_gmv": bad_ref_gmv,
        },
    )

    # 7. Exact row reconciliation
    rec = summary["reconciliation"]
    record("exact_row_reconciliation", rec["is_exact_match"], rec)

    all_passed = all(c["passed"] for c in checks)
    return {"all_passed": all_passed, "checks": checks}


def main() -> None:
    result = validate_processed_datasets(PROCESSED_DATA_DIR)
    for c in result["checks"]:
        status = "PASS" if c["passed"] else "FAIL"
        print(f"[{status}] {c['check']}: {c['detail']}")
    print(f"Overall validation passed: {result['all_passed']}")
    if not result["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
