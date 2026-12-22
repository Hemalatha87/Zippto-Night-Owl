"""Reusable data cleaning pipeline for Zippto Night Owl (Phase 2).

Reads raw dataset files from ``data/raw/`` strictly in read-only mode, applies
deterministic, audited cleaning rules, and writes analysis-ready datasets plus
a record-level cleaning log to ``data/processed/``.

Usage:
    python -m src.data_cleaning
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from src.data_audit import (
    EXPECTED_END_EXCLUSIVE_IST,
    EXPECTED_LAUNCH_IST,
    EXPECTED_START_IST,
    RAW_DATA_DIR,
    canonicalize_city,
    parse_timestamp_to_ist,
)

PROCESSED_DATA_DIR = Path("data/processed")
CANONICAL_CITIES = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}

CLEANED_ORDERS_FIELDS = [
    "order_id",
    "customer_id",
    "store_id",
    "rider_id",
    "city",
    "raw_city",
    "created_at_raw",
    "source_system",
    "was_utc",
    "created_at_ist",
    "order_date",
    "hour",
    "week_number",
    "day_night",
    "is_night",
    "is_post_launch",
    "period",
    "in_16_week_window",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "promo_code",
    "promised_minutes",
    "delivered_minutes",
    "is_on_time",
    "is_test",
]

CLEANED_REFUNDS_FIELDS = [
    "refund_order_id",
    "base_order_id",
    "customer_id",
    "store_id",
    "rider_id",
    "city",
    "raw_city",
    "created_at_raw",
    "source_system",
    "was_utc",
    "created_at_ist",
    "refund_date",
    "hour",
    "week_number",
    "day_night",
    "is_night",
    "is_post_launch",
    "in_16_week_window",
    "status",
    "gmv",
    "refund_amount",
    "original_order_gmv",
    "original_order_date",
    "original_day_night",
    "original_is_post_launch",
    "is_partial_refund",
    "discount",
    "delivery_fee",
    "promo_code",
    "promised_minutes",
    "is_test",
]

CLEANING_LOG_FIELDS = [
    "row_index",
    "order_id",
    "action",
    "reason",
    "status",
    "is_test",
    "source_system",
    "raw_city",
    "canonical_city",
    "created_at_raw",
    "created_at_ist",
]


def file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest for immutability verification."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _dedup_priority(record: dict[str, Any]) -> tuple[int, int, int]:
    """Deterministic tie-breaker for identical/canonical duplicate order rows.

    Lower tuple wins:
      1. Prefer ``app`` (native IST) over ``legacy_pos`` (UTC).
      2. Prefer raw city string that already equals canonical city.
      3. Prefer earliest raw row index.
    """
    src_rank = 0 if record["source_system"] == "app" else 1
    city_rank = 0 if record["raw_city"] == record["city"] else 1
    return (src_rank, city_rank, int(record["_row_index"]))


def _canonical_business_signature(record: dict[str, Any]) -> tuple[Any, ...]:
    """Business signature after city & IST timestamp standardization."""
    return (
        record["order_id"],
        record["customer_id"],
        record["store_id"],
        record["rider_id"],
        record["city"],
        record["created_at_ist"],
        record["status"],
        record["gmv"],
        record["discount"],
        record["delivery_fee"],
        record["promo_code"],
        record["promised_minutes"],
        record["delivered_minutes"],
        record["is_test"],
    )


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _copy_and_clean_dimensions(raw_dir: Path, out_dir: Path) -> dict[str, int]:
    """Read, normalize, validate, and write dimension tables to processed dir."""
    counts: dict[str, int] = {}

    # Customers
    customers: list[dict[str, str]] = []
    with (raw_dir / "customers.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            customers.append(
                {
                    "customer_id": row["customer_id"].strip(),
                    "city": canonicalize_city(row["city"]),
                    "signup_date": row["signup_date"].strip(),
                }
            )
    customers.sort(key=lambda r: r["customer_id"])
    _write_csv(out_dir / "cleaned_customers.csv", ["customer_id", "city", "signup_date"], customers)
    counts["customers"] = len(customers)

    # Stores
    stores: list[dict[str, str]] = []
    with (raw_dir / "stores.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            stores.append(
                {
                    "store_id": row["store_id"].strip(),
                    "city": canonicalize_city(row["city"]),
                    "night_enabled": "True" if row["night_enabled"].strip().lower() == "true" else "False",
                }
            )
    stores.sort(key=lambda r: r["store_id"])
    _write_csv(out_dir / "cleaned_stores.csv", ["store_id", "city", "night_enabled"], stores)
    counts["stores"] = len(stores)

    # Riders
    riders: list[dict[str, str]] = []
    with (raw_dir / "riders.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            riders.append(
                {
                    "rider_id": row["rider_id"].strip(),
                    "city": canonicalize_city(row["city"]),
                }
            )
    riders.sort(key=lambda r: r["rider_id"])
    _write_csv(out_dir / "cleaned_riders.csv", ["rider_id", "city"], riders)
    counts["riders"] = len(riders)

    # Experiment assignment
    assignments: list[dict[str, str]] = []
    with (raw_dir / "experiment_assignment.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            assignments.append(
                {
                    "customer_id": row["customer_id"].strip(),
                    "experiment_group": row["experiment_group"].strip().lower(),
                    "assigned_at": row["assigned_at"].strip(),
                }
            )
    assignments.sort(key=lambda r: r["customer_id"])
    _write_csv(
        out_dir / "cleaned_experiment_assignment.csv",
        ["customer_id", "experiment_group", "assigned_at"],
        assignments,
    )
    counts["experiment_assignment"] = len(assignments)
    return counts


def run_cleaning_pipeline(
    raw_dir: Path = RAW_DATA_DIR,
    out_dir: Path = PROCESSED_DATA_DIR,
) -> dict[str, Any]:
    """Execute the full Phase 2 cleaning pipeline and write processed outputs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    dim_counts = _copy_and_clean_dimensions(raw_dir, out_dir)

    with (raw_dir / "customers.csv").open("r", encoding="utf-8", newline="") as f:
        valid_customer_ids = {r["customer_id"].strip() for r in csv.DictReader(f)}

    raw_row_count = 0
    raw_utc_rows = 0
    raw_app_rows = 0
    city_variant_corrections = 0
    exact_dup_log_count = 0
    canon_dup_log_count = 0
    unresolved_conflict_count = 0
    unresolved_conflict_order_ids: list[str] = []

    raw_tuples_by_oid: dict[str, set[tuple[str, ...]]] = defaultdict(set)
    grouped_by_oid: dict[str, list[dict[str, Any]]] = defaultdict(list)

    with (raw_dir / "orders.csv").open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        raw_headers = list(reader.fieldnames or [])
        for row_index, raw in enumerate(reader, start=1):
            raw_row_count += 1
            raw_city = raw["city"]
            canonical_city = canonicalize_city(raw_city)
            if raw_city != canonical_city:
                city_variant_corrections += 1

            src = raw["source_system"].strip()
            dt_ist, fmt_tag = parse_timestamp_to_ist(raw["created_at"], src)
            was_utc = fmt_tag == "iso_utc_z"
            if was_utc:
                raw_utc_rows += 1
            elif src == "app":
                raw_app_rows += 1

            if dt_ist is None:
                raise ValueError(f"Unparseable timestamp at row {row_index}: {raw['created_at']!r}")

            hour = dt_ist.hour
            is_night = 0 <= hour < 4
            is_post_launch = dt_ist >= EXPECTED_LAUNCH_IST
            in_16_week_window = EXPECTED_START_IST <= dt_ist < EXPECTED_END_EXCLUSIVE_IST
            week_number = int((dt_ist - EXPECTED_START_IST).total_seconds() // (7 * 86400)) + 1

            gmv_val = float(raw["gmv"])
            discount_val = float(raw["discount"])
            fee_val = float(raw["delivery_fee"])
            promised_val = int(float(raw["promised_minutes"]))
            delivered_raw = raw["delivered_minutes"].strip()
            delivered_val = float(delivered_raw) if delivered_raw != "" else ""
            is_test_bool = raw["is_test"].strip().lower() == "true"

            rec: dict[str, Any] = {
                "_row_index": row_index,
                "_raw_tuple": tuple(raw[h] for h in raw_headers),
                "order_id": raw["order_id"].strip(),
                "customer_id": raw["customer_id"].strip(),
                "store_id": raw["store_id"].strip(),
                "rider_id": raw["rider_id"].strip(),
                "city": canonical_city,
                "raw_city": raw_city,
                "created_at_raw": raw["created_at"].strip(),
                "source_system": src,
                "was_utc": was_utc,
                "created_at_ist": dt_ist.isoformat(),
                "order_date": dt_ist.strftime("%Y-%m-%d"),
                "hour": hour,
                "week_number": week_number,
                "day_night": "night" if is_night else "day",
                "is_night": is_night,
                "is_post_launch": is_post_launch,
                "period": "post_launch" if is_post_launch else "pre_launch",
                "in_16_week_window": in_16_week_window,
                "status": raw["status"].strip().upper(),
                "gmv": f"{gmv_val:.2f}",
                "discount": f"{discount_val:.2f}",
                "delivery_fee": f"{fee_val:.2f}",
                "promo_code": raw["promo_code"].strip(),
                "promised_minutes": promised_val,
                "delivered_minutes": f"{delivered_val:.1f}" if delivered_val != "" else "",
                "is_on_time": (
                    (delivered_val <= promised_val)
                    if (raw["status"].strip().upper() == "DELIVERED" and delivered_val != "")
                    else ""
                ),
                "is_test": is_test_bool,
            }
            oid = rec["order_id"]
            grouped_by_oid[oid].append(rec)
            raw_tuples_by_oid[oid].add(rec["_raw_tuple"])

    cleaning_log: list[dict[str, Any]] = []
    deduped_records: list[dict[str, Any]] = []
    dup_diff_breakdown: Counter[str] = Counter()

    for oid in sorted(grouped_by_oid.keys()):
        group = grouped_by_oid[oid]
        if len(group) == 1:
            kept = group[0]
            deduped_records.append(kept)
            continue

        # Sort deterministically so best canonical record is kept
        group_sorted = sorted(group, key=_dedup_priority)
        kept = group_sorted[0]
        kept_sig = _canonical_business_signature(kept)
        deduped_records.append(kept)

        is_exact_group = len(raw_tuples_by_oid[oid]) == 1
        for dropped in group_sorted[1:]:
            dropped_sig = _canonical_business_signature(dropped)
            if dropped["_raw_tuple"] == kept["_raw_tuple"]:
                exact_dup_log_count += 1
                action = "dropped_exact_duplicate"
                reason = "Exact duplicate across all raw columns; kept preferred record."
                dup_diff_breakdown["exact_duplicate"] += 1
            elif dropped_sig == kept_sig:
                canon_dup_log_count += 1
                action = "dropped_canonical_duplicate"
                diffs = sorted(
                    h
                    for i, h in enumerate(raw_headers)
                    if dropped["_raw_tuple"][i] != kept["_raw_tuple"][i]
                )
                diff_key = "+".join(diffs)
                dup_diff_breakdown[f"canonical_dup({diff_key})"] += 1
                reason = (
                    f"Identical business record after city & IST timestamp standardization "
                    f"(raw differences: {diff_key}); kept preferred source_system/city."
                )
            else:
                unresolved_conflict_count += 1
                unresolved_conflict_order_ids.append(oid)
                action = "flagged_unresolved_conflict"
                reason = "Conflicting values remained even after canonicalization."
                dup_diff_breakdown["unresolved_conflict"] += 1

            cleaning_log.append(
                {
                    "row_index": dropped["_row_index"],
                    "order_id": oid,
                    "action": action,
                    "reason": reason,
                    "status": dropped["status"],
                    "is_test": dropped["is_test"],
                    "source_system": dropped["source_system"],
                    "raw_city": dropped["raw_city"],
                    "canonical_city": dropped["city"],
                    "created_at_raw": dropped["created_at_raw"],
                    "created_at_ist": dropped["created_at_ist"],
                }
            )

    # Separate test orders, delivered orders, refunds, cancelled orders
    cleaned_orders: list[dict[str, Any]] = []
    cleaned_refunds_raw: list[dict[str, Any]] = []
    cleaned_cancelled: list[dict[str, Any]] = []
    week17_outside_rows: list[dict[str, Any]] = []

    test_orders_removed = 0
    test_orders_by_status: Counter[str] = Counter()
    test_orphan_customer_ids: Counter[str] = Counter()
    non_test_orphan_customer_ids: Counter[str] = Counter()

    for rec in deduped_records:
        if rec["customer_id"] not in valid_customer_ids:
            if rec["is_test"]:
                test_orphan_customer_ids[rec["customer_id"]] += 1
            else:
                non_test_orphan_customer_ids[rec["customer_id"]] += 1

        if rec["is_test"]:
            test_orders_removed += 1
            test_orders_by_status[rec["status"]] += 1
            cleaning_log.append(
                {
                    "row_index": rec["_row_index"],
                    "order_id": rec["order_id"],
                    "action": "excluded_test_order",
                    "reason": f"Test record (is_test=True, customer_id={rec['customer_id']}).",
                    "status": rec["status"],
                    "is_test": True,
                    "source_system": rec["source_system"],
                    "raw_city": rec["raw_city"],
                    "canonical_city": rec["city"],
                    "created_at_raw": rec["created_at_raw"],
                    "created_at_ist": rec["created_at_ist"],
                }
            )
            continue

        if not rec["in_16_week_window"]:
            week17_outside_rows.append(rec)

        if rec["status"] == "DELIVERED":
            cleaned_orders.append(rec)
        elif rec["status"] == "REFUNDED":
            cleaned_refunds_raw.append(rec)
        elif rec["status"] == "CANCELLED":
            cleaned_cancelled.append(rec)
        else:
            raise ValueError(f"Unexpected status {rec['status']!r} for order {rec['order_id']}")

    # Link refunds to base delivered orders (preserving partial refund amounts)
    delivered_lookup = {r["order_id"]: r for r in cleaned_orders}
    cleaned_refunds: list[dict[str, Any]] = []
    partial_refund_count = 0
    full_refund_count = 0
    orphan_refund_count = 0

    for ref in cleaned_refunds_raw:
        rid = ref["order_id"]
        base_id = rid[:-2] if rid.endswith("-R") else rid
        orig = delivered_lookup.get(base_id)
        ref_gmv = float(ref["gmv"])
        ref_amount = abs(ref_gmv)
        if orig is not None:
            orig_gmv = float(orig["gmv"])
            is_partial = abs(ref_amount - orig_gmv) > 0.02
            if is_partial:
                partial_refund_count += 1
            else:
                full_refund_count += 1
            orig_date = orig["order_date"]
            orig_dn = orig["day_night"]
            orig_post = orig["is_post_launch"]
            orig_gmv_str = orig["gmv"]
        else:
            orphan_refund_count += 1
            is_partial = False
            orig_date = ""
            orig_dn = ""
            orig_post = ""
            orig_gmv_str = ""

        cleaned_refunds.append(
            {
                "refund_order_id": rid,
                "base_order_id": base_id,
                "customer_id": ref["customer_id"],
                "store_id": ref["store_id"],
                "rider_id": ref["rider_id"],
                "city": ref["city"],
                "raw_city": ref["raw_city"],
                "created_at_raw": ref["created_at_raw"],
                "source_system": ref["source_system"],
                "was_utc": ref["was_utc"],
                "created_at_ist": ref["created_at_ist"],
                "refund_date": ref["order_date"],
                "hour": ref["hour"],
                "week_number": ref["week_number"],
                "day_night": ref["day_night"],
                "is_night": ref["is_night"],
                "is_post_launch": ref["is_post_launch"],
                "in_16_week_window": ref["in_16_week_window"],
                "status": ref["status"],
                "gmv": ref["gmv"],
                "refund_amount": f"{ref_amount:.2f}",
                "original_order_gmv": orig_gmv_str,
                "original_order_date": orig_date,
                "original_day_night": orig_dn,
                "original_is_post_launch": orig_post,
                "is_partial_refund": is_partial,
                "discount": ref["discount"],
                "delivery_fee": ref["delivery_fee"],
                "promo_code": ref["promo_code"],
                "promised_minutes": ref["promised_minutes"],
                "is_test": ref["is_test"],
            }
        )

    # Sort deterministically
    cleaned_orders.sort(key=lambda r: r["order_id"])
    cleaned_refunds.sort(key=lambda r: r["refund_order_id"])
    cleaned_cancelled.sort(key=lambda r: r["order_id"])
    week17_outside_rows.sort(key=lambda r: r["order_id"])
    cleaning_log.sort(key=lambda r: (r["action"], int(r["row_index"])))

    # Write processed CSV outputs
    _write_csv(out_dir / "cleaned_orders.csv", CLEANED_ORDERS_FIELDS, cleaned_orders)
    _write_csv(out_dir / "cleaned_refunds.csv", CLEANED_REFUNDS_FIELDS, cleaned_refunds)
    _write_csv(out_dir / "cleaned_cancelled_orders.csv", CLEANED_ORDERS_FIELDS, cleaned_cancelled)
    _write_csv(out_dir / "week17_outside_window_rows.csv", CLEANED_ORDERS_FIELDS, week17_outside_rows)
    _write_csv(out_dir / "cleaning_log.csv", CLEANING_LOG_FIELDS, cleaning_log)

    # Compute summary stats
    delivered_min_ist = min(r["created_at_ist"] for r in cleaned_orders)
    delivered_max_ist = max(r["created_at_ist"] for r in cleaned_orders)
    refund_min_ist = min(r["created_at_ist"] for r in cleaned_refunds)
    refund_max_ist = max(r["created_at_ist"] for r in cleaned_refunds)
    total_duplicates_removed = exact_dup_log_count + canon_dup_log_count

    summary: dict[str, Any] = {
        "generated_at": datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(),
        "raw_orders_rows": raw_row_count,
        "raw_source_system_counts": {
            "app_ist": raw_app_rows,
            "legacy_pos_utc": raw_utc_rows,
        },
        "deduplication": {
            "exact_duplicate_rows_removed": exact_dup_log_count,
            "canonical_duplicate_rows_removed": canon_dup_log_count,
            "total_duplicate_rows_removed": total_duplicates_removed,
            "unresolved_conflict_order_ids_count": unresolved_conflict_count,
            "unresolved_conflict_order_ids": unresolved_conflict_order_ids[:20],
            "difference_breakdown": dict(sorted(dup_diff_breakdown.items())),
        },
        "test_orders": {
            "test_orders_removed": test_orders_removed,
            "by_status": dict(sorted(test_orders_by_status.items())),
            "test_orphan_customer_ids": dict(test_orphan_customer_ids),
            "non_test_orphan_customer_ids": dict(non_test_orphan_customer_ids),
        },
        "city_standardization": {
            "raw_city_values_modified": city_variant_corrections,
            "canonical_cities": sorted(CANONICAL_CITIES),
        },
        "final_counts": {
            "cleaned_orders_delivered": len(cleaned_orders),
            "cleaned_refunds": len(cleaned_refunds),
            "cleaned_cancelled_orders": len(cleaned_cancelled),
            "week17_outside_window_rows": len(week17_outside_rows),
            "cleaning_log_rows": len(cleaning_log),
            **dim_counts,
        },
        "reconciliation": {
            "expected_raw_rows": raw_row_count,
            "accounted_rows": (
                len(cleaned_orders)
                + len(cleaned_refunds)
                + len(cleaned_cancelled)
                + total_duplicates_removed
                + test_orders_removed
            ),
            "is_exact_match": raw_row_count
            == (
                len(cleaned_orders)
                + len(cleaned_refunds)
                + len(cleaned_cancelled)
                + total_duplicates_removed
                + test_orders_removed
            ),
        },
        "refund_summary": {
            "unique_refund_rows": len(cleaned_refunds),
            "unique_base_order_ids": len({r["base_order_id"] for r in cleaned_refunds}),
            "full_refund_count": full_refund_count,
            "partial_refund_count": partial_refund_count,
            "orphan_refund_count": orphan_refund_count,
        },
        "date_ranges_ist": {
            "delivered_orders_min": delivered_min_ist,
            "delivered_orders_max": delivered_max_ist,
            "refunds_min": refund_min_ist,
            "refunds_max": refund_max_ist,
        },
        "post_launch_delivered_summary": {
            "total": sum(1 for r in cleaned_orders if r["is_post_launch"]),
            "night": sum(1 for r in cleaned_orders if r["is_post_launch"] and r["is_night"]),
            "day": sum(1 for r in cleaned_orders if r["is_post_launch"] and not r["is_night"]),
        },
        "discount_gt_gmv_in_cleaned_orders": sum(
            1 for r in cleaned_orders if float(r["discount"]) > float(r["gmv"])
        ),
        "raw_file_checksums_sha256": {
            p.name: file_sha256(p)
            for p in sorted(raw_dir.iterdir())
            if p.is_file()
        },
    }

    (out_dir / "data_quality_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )
    return summary


def main() -> None:
    """Run cleaning pipeline and print concise reconciliation summary."""
    summary = run_cleaning_pipeline(RAW_DATA_DIR, PROCESSED_DATA_DIR)
    dedup = summary["deduplication"]
    fc = summary["final_counts"]
    rec = summary["reconciliation"]
    print(f"Cleaning complete. Outputs saved to {PROCESSED_DATA_DIR}")
    print(f"Raw orders rows: {summary['raw_orders_rows']:,}")
    print(
        f"Duplicates removed: {dedup['total_duplicate_rows_removed']:,} "
        f"(exact={dedup['exact_duplicate_rows_removed']:,}, canonical={dedup['canonical_duplicate_rows_removed']:,})"
    )
    print(f"Test orders removed: {summary['test_orders']['test_orders_removed']:,}")
    print(f"Cleaned delivered orders: {fc['cleaned_orders_delivered']:,}")
    print(f"Cleaned refunds: {fc['cleaned_refunds']:,}")
    print(f"Cleaned cancelled orders: {fc['cleaned_cancelled_orders']:,}")
    print(f"Week 17 outside-window rows: {fc['week17_outside_window_rows']:,}")
    print(f"Row reconciliation exact match: {rec['is_exact_match']}")


if __name__ == "__main__":
    main()
