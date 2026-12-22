"""Reusable data inspection and data quality audit module for Zippto Night Owl.

Reads raw dataset files in ``data/raw/`` in read-only mode (never modifying
or overwriting source files) and produces structured audit findings plus a
markdown report at ``reports/data_quality_report.md``.

Usage:
    python -m src.data_audit
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

RAW_DATA_DIR = Path("data/raw")
REPORT_OUTPUT_PATH = Path("reports/data_quality_report.md")

IST = timezone(timedelta(hours=5, minutes=30))
EXPECTED_START_IST = datetime(2026, 8, 3, 0, 0, 0, tzinfo=IST)
EXPECTED_LAUNCH_IST = datetime(2026, 9, 28, 0, 0, 0, tzinfo=IST)
EXPECTED_END_EXCLUSIVE_IST = EXPECTED_START_IST + timedelta(weeks=16)

EXPECTED_RAW_FILES = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_sheet.json",
    "cost_rider_by_hour.csv",
    "questions.md",
    "README.md",
]

CANONICAL_CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "mum": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

ISO_Z_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
SPACE_DT_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
DATE_ONLY_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def canonicalize_city(raw_city: str) -> str:
    """Normalize known city spelling/whitespace/casing variants."""
    cleaned = raw_city.strip().lower()
    return CANONICAL_CITY_MAP.get(cleaned, raw_city.strip())


def infer_value_type(value: str) -> str:
    """Infer a coarse scalar type label from a CSV cell string."""
    v = value.strip()
    if v == "":
        return "empty"
    if v.lower() in {"true", "false"}:
        return "boolean"
    if re.fullmatch(r"-?\d+", v):
        return "integer"
    if re.fullmatch(r"-?\d+\.\d+", v):
        return "float"
    if ISO_Z_PATTERN.match(v):
        return "datetime_iso_utc"
    if SPACE_DT_PATTERN.match(v):
        return "datetime_naive"
    if DATE_ONLY_PATTERN.match(v):
        return "date"
    return "string"


def parse_timestamp_to_ist(raw_ts: str, source_system: str) -> tuple[datetime | None, str]:
    """Parse an order timestamp string and convert to IST.

    Returns ``(ist_datetime, format_tag)``.
    """
    ts = raw_ts.strip()
    if ISO_Z_PATTERN.match(ts):
        dt_utc = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return dt_utc.astimezone(IST), "iso_utc_z"
    if SPACE_DT_PATTERN.match(ts):
        dt_naive = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
        if source_system.strip().lower() == "legacy_pos":
            return dt_naive.replace(tzinfo=timezone.utc).astimezone(IST), "naive_legacy_pos"
        return dt_naive.replace(tzinfo=IST), "naive_ist"
    return None, "unparsed"


def profile_csv_file(
    path: Path,
    primary_key: str | None = None,
    sample_size: int = 3,
    low_cardinality_limit: int = 25,
) -> dict[str, Any]:
    """Read and profile a CSV file in read-only mode."""
    row_count = 0
    exact_row_counts: Counter[tuple[str, ...]] = Counter()
    columns: list[str] = []
    missing_counts: Counter[str] = Counter()
    whitespace_counts: Counter[str] = Counter()
    type_counts: dict[str, Counter[str]] = defaultdict(Counter)
    unique_values: dict[str, set[str]] = defaultdict(set)
    value_counts: dict[str, Counter[str]] = defaultdict(Counter)
    samples: list[dict[str, str]] = []
    pk_counts: Counter[str] = Counter()
    bad_column_length_rows = 0

    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        columns = next(reader, [])
        n_cols = len(columns)
        for raw_row in reader:
            row_count += 1
            if len(raw_row) != n_cols:
                bad_column_length_rows += 1
                continue
            exact_row_counts[tuple(raw_row)] += 1
            row_dict = dict(zip(columns, raw_row))
            if len(samples) < sample_size:
                samples.append(row_dict)
            for col, val in row_dict.items():
                if val == "":
                    missing_counts[col] += 1
                elif val.strip() == "":
                    missing_counts[col] += 1
                    whitespace_counts[col] += 1
                else:
                    if val != val.strip():
                        whitespace_counts[col] += 1
                    unique_values[col].add(val)
                    if len(value_counts[col]) <= low_cardinality_limit:
                        value_counts[col][val] += 1
                type_counts[col][infer_value_type(val)] += 1
            if primary_key and primary_key in row_dict:
                pk_counts[row_dict[primary_key]] += 1

    exact_duplicate_rows = sum(c - 1 for c in exact_row_counts.values() if c > 1)
    unique_exact_rows = len(exact_row_counts)

    pk_summary: dict[str, Any] | None = None
    if primary_key and primary_key in columns:
        dup_keys = {k: c for k, c in pk_counts.items() if c > 1}
        pk_summary = {
            "column": primary_key,
            "unique_keys": len(pk_counts),
            "duplicate_key_values": len(dup_keys),
            "duplicate_key_excess_rows": sum(c - 1 for c in dup_keys.values()),
            "missing_key_rows": missing_counts[primary_key],
            "sample_duplicate_keys": sorted(dup_keys.items(), key=lambda x: (-x[1], x[0]))[:10],
        }

    col_profiles: list[dict[str, Any]] = []
    for col in columns:
        non_empty_types = {t: c for t, c in type_counts[col].items() if t != "empty"}
        if len(non_empty_types) == 1:
            inferred_type = next(iter(non_empty_types))
        elif not non_empty_types:
            inferred_type = "all_empty"
        else:
            inferred_type = "mixed(" + ", ".join(f"{t}:{c}" for t, c in sorted(non_empty_types.items())) + ")"

        dist = None
        if len(unique_values[col]) <= low_cardinality_limit:
            dist = dict(sorted(value_counts[col].items(), key=lambda x: (-x[1], x[0])))

        col_profiles.append(
            {
                "name": col,
                "inferred_type": inferred_type,
                "missing_count": missing_counts[col],
                "missing_pct": round(100.0 * missing_counts[col] / row_count, 4) if row_count else 0.0,
                "whitespace_issue_count": whitespace_counts[col],
                "unique_non_empty": len(unique_values[col]),
                "value_distribution": dist,
            }
        )

    return {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "row_count": row_count,
        "unique_exact_rows": unique_exact_rows,
        "exact_duplicate_rows": exact_duplicate_rows,
        "bad_column_length_rows": bad_column_length_rows,
        "columns": columns,
        "column_profiles": col_profiles,
        "primary_key": pk_summary,
        "samples": samples,
    }


def inspect_cost_sheet(path: Path) -> dict[str, Any]:
    """Read and inspect ``cost_sheet.json``."""
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "top_level_type": type(data).__name__,
        "keys": {k: {"type": type(v).__name__, "value": v} for k, v in data.items()}
        if isinstance(data, dict)
        else {},
        "raw": data,
    }


def inspect_text_file(path: Path) -> dict[str, Any]:
    """Inspect a markdown or plain-text documentation file."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    return {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "line_count": len(lines),
        "content": text,
    }


def _safe_float(value: str) -> float | None:
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def audit_orders_and_relationships(raw_dir: Path) -> dict[str, Any]:
    """Run deep domain quality checks and cross-table integrity checks."""
    # Load dimension keys
    customers: dict[str, dict[str, str]] = {}
    with (raw_dir / "customers.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            customers[row["customer_id"]] = row

    stores: dict[str, dict[str, str]] = {}
    with (raw_dir / "stores.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            stores[row["store_id"]] = row

    riders: dict[str, dict[str, str]] = {}
    with (raw_dir / "riders.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            riders[row["rider_id"]] = row

    assignments: dict[str, dict[str, str]] = {}
    with (raw_dir / "experiment_assignment.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            assignments[row["customer_id"]] = row

    rider_hours: dict[int, float] = {}
    rider_hour_dups = 0
    with (raw_dir / "cost_rider_by_hour.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            h = int(row["hour"])
            if h in rider_hours:
                rider_hour_dups += 1
            rider_hours[h] = float(row["rider_cost_per_order"])

    # Date ranges for dimensions
    signup_dates = [r["signup_date"] for r in customers.values() if r.get("signup_date")]
    assigned_dates = [r["assigned_at"] for r in assignments.values() if r.get("assigned_at")]

    cust_ids = set(customers.keys())
    assign_ids = set(assignments.keys())
    store_ids = set(stores.keys())
    rider_ids = set(riders.keys())

    # Scan orders.csv
    total_rows = 0
    exact_seen: set[tuple[str, ...]] = set()
    exact_dup_rows = 0

    order_id_counts: Counter[str] = Counter()
    order_id_first_row: dict[str, dict[str, str]] = {}
    conflicting_order_ids: set[str] = set()
    conflicting_fields: Counter[str] = Counter()

    status_counts: Counter[str] = Counter()
    status_by_is_test: Counter[tuple[str, str]] = Counter()
    source_system_counts: Counter[str] = Counter()
    ts_format_by_source: Counter[tuple[str, str]] = Counter()
    city_raw_counts: Counter[str] = Counter()
    city_canonical_counts: Counter[str] = Counter()
    promo_counts: Counter[str] = Counter()
    promised_counts: Counter[str] = Counter()
    is_test_counts: Counter[str] = Counter()

    # Timestamp & window tracking
    min_ist: datetime | None = None
    max_ist: datetime | None = None
    unparsed_ts_count = 0
    before_expected_start = 0
    after_expected_end = 0
    pre_launch_rows = 0
    post_launch_rows = 0
    pre_launch_night_rows = 0
    post_launch_night_rows = 0
    post_launch_night_non_enabled_store = 0
    night_enabled_store_orders_by_period: Counter[tuple[str, str]] = Counter()
    weekly_counts: Counter[int] = Counter()

    # Refund checks
    refund_row_ids: set[str] = set()
    refund_base_ids: Counter[str] = Counter()
    delivered_order_ids: set[str] = set()
    delivered_gmv_by_id: dict[str, float] = {}
    refund_gmv_by_base_id: dict[str, float] = {}
    refund_without_dash_r = 0
    dash_r_non_refund = 0

    # Numeric anomaly counters (raw rows)
    non_numeric_gmv = 0
    non_numeric_discount = 0
    non_numeric_delivery_fee = 0
    non_numeric_promised = 0
    non_numeric_delivered = 0

    negative_gmv_non_refund = 0
    positive_or_zero_gmv_refund = 0
    negative_discount = 0
    discount_gt_gmv = 0
    discount_gt_0_no_promo = 0
    promo_present_zero_discount = 0
    negative_delivery_fee = 0
    zero_delivery_fee_count = 0
    delivered_lt_or_eq_0 = 0
    delivered_gt_60 = 0
    delivered_missing_on_delivered_status = 0
    delivered_present_on_refund = 0
    min_delivered: float | None = None
    max_delivered: float | None = None
    min_gmv_delivered: float | None = None
    max_gmv_delivered: float | None = None
    min_discount: float | None = None
    max_discount: float | None = None
    min_fee: float | None = None
    max_fee: float | None = None
    delivery_fee_values: Counter[str] = Counter()

    # Referential integrity counters (raw rows)
    orphan_customer_ids: set[str] = set()
    orphan_customer_rows = 0
    orphan_assign_ids: set[str] = set()
    orphan_assign_rows = 0
    orphan_store_ids: set[str] = set()
    orphan_store_rows = 0
    orphan_rider_ids: set[str] = set()
    orphan_rider_rows = 0

    city_mismatch_store = 0
    city_mismatch_rider = 0
    city_mismatch_customer = 0

    # Duplicate checks on unique order_id rows (for diagnostic context)
    status_counts_unique_oid: Counter[str] = Counter()

    # Store-night coverage (unique post-launch delivered night orders)
    post_launch_night_store_nights: set[tuple[str, str]] = set()
    all_post_launch_night_dates: set[str] = set()
    night_enabled_stores = {sid for sid, s in stores.items() if s.get("night_enabled", "").strip().lower() == "true"}

    with (raw_dir / "orders.csv").open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        headers = next(reader)
        for raw_row in reader:
            total_rows += 1
            row_tuple = tuple(raw_row)
            is_exact_dup = row_tuple in exact_seen
            if is_exact_dup:
                exact_dup_rows += 1
            else:
                exact_seen.add(row_tuple)

            row = dict(zip(headers, raw_row))
            oid = row["order_id"]
            order_id_counts[oid] += 1
            if oid not in order_id_first_row:
                order_id_first_row[oid] = row
                status_counts_unique_oid[row["status"]] += 1
            elif not is_exact_dup:
                first = order_id_first_row[oid]
                diffs = [k for k in headers if first.get(k) != row.get(k)]
                if diffs:
                    conflicting_order_ids.add(oid)
                    for d in diffs:
                        conflicting_fields[d] += 1

            status = row["status"]
            is_test = row["is_test"]
            src = row["source_system"]
            city_raw = row["city"]
            city_canon = canonicalize_city(city_raw)

            status_counts[status] += 1
            status_by_is_test[(status, is_test)] += 1
            source_system_counts[src] += 1
            city_raw_counts[city_raw] += 1
            city_canonical_counts[city_canon] += 1
            promo_counts[row["promo_code"]] += 1
            promised_counts[row["promised_minutes"]] += 1
            is_test_counts[is_test] += 1
            delivery_fee_values[row["delivery_fee"]] += 1

            # Timestamps
            dt_ist, fmt_tag = parse_timestamp_to_ist(row["created_at"], src)
            ts_format_by_source[(src, fmt_tag)] += 1
            if dt_ist is None:
                unparsed_ts_count += 1
            else:
                if min_ist is None or dt_ist < min_ist:
                    min_ist = dt_ist
                if max_ist is None or dt_ist > max_ist:
                    max_ist = dt_ist

                if dt_ist < EXPECTED_START_IST:
                    before_expected_start += 1
                if dt_ist >= EXPECTED_END_EXCLUSIVE_IST:
                    after_expected_end += 1

                week_num = int((dt_ist - EXPECTED_START_IST).total_seconds() // (7 * 86400)) + 1
                weekly_counts[week_num] += 1

                is_night = 0 <= dt_ist.hour < 4
                if dt_ist < EXPECTED_LAUNCH_IST:
                    pre_launch_rows += 1
                    period = "pre_launch"
                    if is_night:
                        pre_launch_night_rows += 1
                else:
                    post_launch_rows += 1
                    period = "post_launch"
                    if is_night:
                        post_launch_night_rows += 1
                        all_post_launch_night_dates.add(dt_ist.strftime("%Y-%m-%d"))
                        if row["store_id"] not in night_enabled_stores:
                            post_launch_night_non_enabled_store += 1
                        elif not is_exact_dup and status == "DELIVERED" and is_test.strip().lower() == "false":
                            post_launch_night_store_nights.add((row["store_id"], dt_ist.strftime("%Y-%m-%d")))

                if is_night:
                    is_ne = "night_enabled" if row["store_id"] in night_enabled_stores else "day_only"
                    night_enabled_store_orders_by_period[(period, is_ne)] += 1

            # Numeric fields
            gmv = _safe_float(row["gmv"])
            discount = _safe_float(row["discount"])
            fee = _safe_float(row["delivery_fee"])
            promised = _safe_float(row["promised_minutes"])
            delivered = _safe_float(row["delivered_minutes"]) if row["delivered_minutes"].strip() != "" else None

            if gmv is None:
                non_numeric_gmv += 1
            if discount is None:
                non_numeric_discount += 1
            if fee is None:
                non_numeric_delivery_fee += 1
            if promised is None:
                non_numeric_promised += 1
            if row["delivered_minutes"].strip() != "" and delivered is None:
                non_numeric_delivered += 1

            if status == "REFUNDED":
                refund_row_ids.add(oid)
                if not oid.endswith("-R"):
                    refund_without_dash_r += 1
                base_id = oid[:-2] if oid.endswith("-R") else oid
                if not is_exact_dup:
                    refund_base_ids[base_id] += 1
                if gmv is not None:
                    if gmv >= 0:
                        positive_or_zero_gmv_refund += 1
                    refund_gmv_by_base_id[base_id] = gmv
                if delivered is not None:
                    delivered_present_on_refund += 1
            else:
                if oid.endswith("-R"):
                    dash_r_non_refund += 1
                if status == "DELIVERED":
                    delivered_order_ids.add(oid)
                    if gmv is not None:
                        delivered_gmv_by_id[oid] = gmv
                        if gmv < 0:
                            negative_gmv_non_refund += 1
                        min_gmv_delivered = gmv if min_gmv_delivered is None else min(min_gmv_delivered, gmv)
                        max_gmv_delivered = gmv if max_gmv_delivered is None else max(max_gmv_delivered, gmv)
                    if delivered is None:
                        delivered_missing_on_delivered_status += 1
                    else:
                        if delivered <= 0:
                            delivered_lt_or_eq_0 += 1
                        if delivered > 60:
                            delivered_gt_60 += 1
                        min_delivered = delivered if min_delivered is None else min(min_delivered, delivered)
                        max_delivered = delivered if max_delivered is None else max(max_delivered, delivered)
                elif gmv is not None and gmv < 0:
                    negative_gmv_non_refund += 1

            if discount is not None:
                if discount < 0:
                    negative_discount += 1
                if gmv is not None and status != "REFUNDED" and discount > gmv:
                    discount_gt_gmv += 1
                if discount > 0 and row["promo_code"].strip() == "":
                    discount_gt_0_no_promo += 1
                if discount == 0 and row["promo_code"].strip() != "":
                    promo_present_zero_discount += 1
                min_discount = discount if min_discount is None else min(min_discount, discount)
                max_discount = discount if max_discount is None else max(max_discount, discount)

            if fee is not None:
                if fee < 0:
                    negative_delivery_fee += 1
                if fee == 0:
                    zero_delivery_fee_count += 1
                min_fee = fee if min_fee is None else min(min_fee, fee)
                max_fee = fee if max_fee is None else max(max_fee, fee)

            # Referential integrity
            cid = row["customer_id"]
            sid = row["store_id"]
            rid = row["rider_id"]

            if cid not in cust_ids:
                orphan_customer_ids.add(cid)
                orphan_customer_rows += 1
            elif city_canon != customers[cid]["city"]:
                city_mismatch_customer += 1

            if cid not in assign_ids:
                orphan_assign_ids.add(cid)
                orphan_assign_rows += 1

            if sid not in store_ids:
                orphan_store_ids.add(sid)
                orphan_store_rows += 1
            elif city_canon != stores[sid]["city"]:
                city_mismatch_store += 1

            if rid not in rider_ids:
                orphan_rider_ids.add(rid)
                orphan_rider_rows += 1
            elif city_canon != riders[rid]["city"]:
                city_mismatch_rider += 1

    # Refund linkage analysis
    base_refund_set = set(refund_base_ids.keys())
    orphan_refund_bases = sorted(base_refund_set - delivered_order_ids)
    multi_refund_bases = {k: v for k, v in refund_base_ids.items() if v > 1}
    refund_amount_mismatches = 0
    for base_id, ref_gmv in refund_gmv_by_base_id.items():
        orig_gmv = delivered_gmv_by_id.get(base_id)
        if orig_gmv is not None and abs(abs(ref_gmv) - orig_gmv) > 0.02:
            refund_amount_mismatches += 1

    # Order_id duplicate summary
    dup_order_id_excess_rows = sum(c - 1 for c in order_id_counts.values() if c > 1)
    dup_order_id_distinct = sum(1 for c in order_id_counts.values() if c > 1)

    # Store-nights expected post-launch (8 weeks = 56 nights * 16 night-enabled stores)
    expected_post_launch_nights = (EXPECTED_END_EXCLUSIVE_IST - EXPECTED_LAUNCH_IST).days
    expected_store_nights = len(night_enabled_stores) * expected_post_launch_nights
    store_nights_with_zero_orders = expected_store_nights - len(post_launch_night_store_nights)

    return {
        "orders_row_counts": {
            "total_raw_rows": total_rows,
            "unique_exact_rows": len(exact_seen),
            "exact_duplicate_rows": exact_dup_rows,
            "unique_order_ids": len(order_id_counts),
            "duplicate_order_id_distinct": dup_order_id_distinct,
            "duplicate_order_id_excess_rows": dup_order_id_excess_rows,
            "conflicting_order_ids": len(conflicting_order_ids),
            "conflicting_fields": dict(conflicting_fields),
        },
        "distributions": {
            "status_raw": dict(status_counts.most_common()),
            "status_unique_order_id": dict(status_counts_unique_oid.most_common()),
            "status_by_is_test": {f"{s} | is_test={t}": c for (s, t), c in status_by_is_test.most_common()},
            "source_system": dict(source_system_counts.most_common()),
            "timestamp_format_by_source": {f"{s} | {f}": c for (s, f), c in ts_format_by_source.most_common()},
            "city_raw": dict(city_raw_counts.most_common()),
            "city_canonical": dict(city_canonical_counts.most_common()),
            "promo_code": dict(promo_counts.most_common()),
            "promised_minutes": dict(promised_counts.most_common()),
            "is_test": dict(is_test_counts.most_common()),
            "delivery_fee": dict(delivery_fee_values.most_common(15)),
        },
        "timestamps_and_window": {
            "min_ist": min_ist.isoformat() if min_ist else None,
            "max_ist": max_ist.isoformat() if max_ist else None,
            "expected_start_ist": EXPECTED_START_IST.isoformat(),
            "expected_launch_ist": EXPECTED_LAUNCH_IST.isoformat(),
            "expected_end_exclusive_ist": EXPECTED_END_EXCLUSIVE_IST.isoformat(),
            "unparsed_timestamps": unparsed_ts_count,
            "before_expected_start": before_expected_start,
            "after_expected_end": after_expected_end,
            "pre_launch_rows": pre_launch_rows,
            "post_launch_rows": post_launch_rows,
            "pre_launch_night_rows": pre_launch_night_rows,
            "post_launch_night_rows": post_launch_night_rows,
            "post_launch_night_non_enabled_store_rows": post_launch_night_non_enabled_store,
            "night_orders_by_period_and_store_type": {
                f"{p} | {st}": c for (p, st), c in sorted(night_enabled_store_orders_by_period.items())
            },
            "weekly_raw_row_counts": {int(w): c for w, c in sorted(weekly_counts.items())},
            "expected_post_launch_nights": expected_post_launch_nights,
            "night_enabled_stores_count": len(night_enabled_stores),
            "expected_store_nights": expected_store_nights,
            "observed_store_nights_with_orders": len(post_launch_night_store_nights),
            "store_nights_with_zero_orders": store_nights_with_zero_orders,
            "observed_post_launch_night_dates": len(all_post_launch_night_dates),
        },
        "refund_checks": {
            "refund_unique_order_ids": len(refund_row_ids),
            "refund_unique_base_order_ids": len(base_refund_set),
            "refund_without_dash_r": refund_without_dash_r,
            "dash_r_non_refund": dash_r_non_refund,
            "orphan_refund_base_ids": len(orphan_refund_bases),
            "sample_orphan_refund_bases": orphan_refund_bases[:10],
            "multi_refund_base_ids": len(multi_refund_bases),
            "refund_gmv_mismatch_vs_delivered_count": refund_amount_mismatches,
        },
        "numeric_checks": {
            "non_numeric_gmv": non_numeric_gmv,
            "non_numeric_discount": non_numeric_discount,
            "non_numeric_delivery_fee": non_numeric_delivery_fee,
            "non_numeric_promised": non_numeric_promised,
            "non_numeric_delivered": non_numeric_delivered,
            "negative_gmv_non_refund": negative_gmv_non_refund,
            "positive_or_zero_gmv_refund": positive_or_zero_gmv_refund,
            "negative_discount": negative_discount,
            "discount_gt_gmv": discount_gt_gmv,
            "discount_gt_0_no_promo": discount_gt_0_no_promo,
            "promo_present_zero_discount": promo_present_zero_discount,
            "negative_delivery_fee": negative_delivery_fee,
            "zero_delivery_fee_count": zero_delivery_fee_count,
            "delivered_lt_or_eq_0": delivered_lt_or_eq_0,
            "delivered_gt_60": delivered_gt_60,
            "delivered_missing_on_delivered_status": delivered_missing_on_delivered_status,
            "delivered_present_on_refund": delivered_present_on_refund,
            "min_gmv_delivered": min_gmv_delivered,
            "max_gmv_delivered": max_gmv_delivered,
            "min_discount": min_discount,
            "max_discount": max_discount,
            "min_delivery_fee": min_fee,
            "max_delivery_fee": max_fee,
            "min_delivered_minutes": min_delivered,
            "max_delivered_minutes": max_delivered,
        },
        "referential_integrity": {
            "customers_count": len(cust_ids),
            "assignments_count": len(assign_ids),
            "customers_not_in_assignments": len(cust_ids - assign_ids),
            "assignments_not_in_customers": len(assign_ids - cust_ids),
            "orphan_customer_ids_in_orders": len(orphan_customer_ids),
            "orphan_customer_rows_in_orders": orphan_customer_rows,
            "orphan_assign_ids_in_orders": len(orphan_assign_ids),
            "orphan_assign_rows_in_orders": orphan_assign_rows,
            "orphan_store_ids_in_orders": len(orphan_store_ids),
            "orphan_store_rows_in_orders": orphan_store_rows,
            "orphan_rider_ids_in_orders": len(orphan_rider_ids),
            "orphan_rider_rows_in_orders": orphan_rider_rows,
            "city_mismatch_with_customer": city_mismatch_customer,
            "city_mismatch_with_store": city_mismatch_store,
            "city_mismatch_with_rider": city_mismatch_rider,
        },
        "dimension_date_ranges": {
            "customers_signup_min": min(signup_dates) if signup_dates else None,
            "customers_signup_max": max(signup_dates) if signup_dates else None,
            "experiment_assigned_min": min(assigned_dates) if assigned_dates else None,
            "experiment_assigned_max": max(assigned_dates) if assigned_dates else None,
        },
        "rider_cost_table": {
            "hours_present_count": len(rider_hours),
            "missing_hours": sorted(set(range(24)) - set(rider_hours.keys())),
            "duplicate_hours": rider_hour_dups,
            "min_cost": min(rider_hours.values()) if rider_hours else None,
            "max_cost": max(rider_hours.values()) if rider_hours else None,
        },
    }


def run_full_audit(raw_dir: Path = RAW_DATA_DIR) -> dict[str, Any]:
    """Execute the full Phase 1 audit across all 9 raw files."""
    inventory: list[dict[str, Any]] = []
    for filename in EXPECTED_RAW_FILES:
        path = raw_dir / filename
        inventory.append(
            {
                "file": filename,
                "exists": path.exists(),
                "size_bytes": path.stat().st_size if path.exists() else None,
            }
        )

    csv_specs = [
        ("orders.csv", "order_id"),
        ("customers.csv", "customer_id"),
        ("stores.csv", "store_id"),
        ("riders.csv", "rider_id"),
        ("experiment_assignment.csv", "customer_id"),
        ("cost_rider_by_hour.csv", "hour"),
    ]
    csv_profiles = {
        fname: profile_csv_file(raw_dir / fname, primary_key=pk)
        for fname, pk in csv_specs
    }

    cost_sheet = inspect_cost_sheet(raw_dir / "cost_sheet.json")
    docs = {
        "README.md": inspect_text_file(raw_dir / "README.md"),
        "questions.md": inspect_text_file(raw_dir / "questions.md"),
    }
    deep_audit = audit_orders_and_relationships(raw_dir)

    return {
        "generated_at": datetime.now(IST).isoformat(),
        "raw_dir": str(raw_dir),
        "inventory": inventory,
        "csv_profiles": csv_profiles,
        "cost_sheet": cost_sheet,
        "docs": docs,
        "deep_audit": deep_audit,
    }


def _fmt_int(val: Any) -> str:
    return f"{val:,}" if isinstance(val, int) else str(val)


def _fmt_table(rows: list[list[str]], headers: list[str]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def render_markdown_report(audit: dict[str, Any]) -> str:
    """Render the audit dictionary into a clean, detailed Markdown report."""
    da = audit["deep_audit"]
    rc = da["orders_row_counts"]
    dist = da["distributions"]
    tw = da["timestamps_and_window"]
    ref = da["refund_checks"]
    num = da["numeric_checks"]
    ri = da["referential_integrity"]
    dr = da["dimension_date_ranges"]
    rct = da["rider_cost_table"]
    cs = audit["cost_sheet"]

    sections: list[str] = []
    sections.append("# Data Quality Report — Zippto Night Owl")
    sections.append(
        f"> **Audit Generated:** `{audit['generated_at']}`  \n"
        f"> **Source Directory:** `{audit['raw_dir']}` (read-only audit; original files untouched)  \n"
        f"> **Method:** Automated inspection via `src/data_audit.py`."
    )

    # 1. File inventory
    inv_rows = [
        [
            f"`{item['file']}`",
            "Yes" if item["exists"] else "NO",
            _fmt_int(item["size_bytes"]) if item["size_bytes"] is not None else "—",
            _fmt_int(audit["csv_profiles"][item["file"]]["row_count"])
            if item["file"] in audit["csv_profiles"]
            else (f"{audit['docs'][item['file']]['line_count']} lines" if item["file"] in audit["docs"] else "JSON object"),
        ]
        for item in audit["inventory"]
    ]
    sections.append("## 1. Dataset Inventory (9 Raw Files)\n\n" + _fmt_table(inv_rows, ["File", "Exists", "Size (Bytes)", "Records / Structure"]))

    # 2. Executive summary of key findings
    sections.append(
        "## 2. Executive Summary of Audit Findings\n\n"
        f"- **Total raw order rows:** `{rc['total_raw_rows']:,}` across `{rc['unique_order_ids']:,}` unique `order_id` values.\n"
        f"- **Exact duplicate rows in `orders.csv`:** `{rc['exact_duplicate_rows']:,}` rows (`{rc['duplicate_order_id_excess_rows']:,}` excess rows by `order_id`, `{rc['conflicting_order_ids']:,}` conflicting non-identical `order_id` groups).\n"
        f"- **Timestamp systems:** `{dist['source_system']}` with IST-converted range `{tw['min_ist']}` to `{tw['max_ist']}` (`{tw['unparsed_timestamps']}` unparsed timestamps).\n"
        f"- **16-week window check:** Expected `{tw['expected_start_ist']}` to `{tw['expected_end_exclusive_ist']}` (exclusive). Rows before start: `{tw['before_expected_start']:,}`; rows at/after end: `{tw['after_expected_end']:,}`.\n"
        f"- **City spelling variants:** `{len(dist['city_raw'])}` distinct raw `city` strings normalizing to `{len(dist['city_canonical'])}` canonical cities.\n"
        f"- **Test orders:** `{dist['is_test']}` (must be excluded during cleaning).\n"
        f"- **Refund rows:** `{ref['refund_unique_order_ids']:,}` unique refund `order_id`s (`{ref['orphan_refund_base_ids']:,}` orphan refund bases, `{ref['refund_gmv_mismatch_vs_delivered_count']:,}` GMV mismatches vs original order).\n"
        f"- **Referential integrity:** `{ri['customers_not_in_assignments']}` customers missing assignment; `{ri['orphan_customer_rows_in_orders']}` orphan customer rows, `{ri['orphan_store_rows_in_orders']}` orphan store rows, `{ri['orphan_rider_rows_in_orders']}` orphan rider rows in `orders.csv`.\n"
        f"- **Store-night coverage (post-launch):** `{tw['night_enabled_stores_count']}` night-enabled stores × `{tw['expected_post_launch_nights']}` nights = `{tw['expected_store_nights']:,}` store-nights (`{tw['observed_store_nights_with_orders']:,}` with delivered non-test orders; `{tw['store_nights_with_zero_orders']:,}` store-nights with zero orders)."
    )

    # 3. Schema & Profile for each CSV
    sections.append("## 3. CSV Schema, Completeness & Duplicate Profiling")
    for fname, prof in audit["csv_profiles"].items():
        pk_info = prof["primary_key"]
        pk_line = (
            f"Primary Key `{pk_info['column']}`: `{pk_info['unique_keys']:,}` unique, "
            f"`{pk_info['duplicate_key_values']:,}` duplicate key values "
            f"(`{pk_info['duplicate_key_excess_rows']:,}` excess rows), "
            f"`{pk_info['missing_key_rows']:,}` missing."
            if pk_info
            else "No primary key specified."
        )
        col_rows = [
            [
                f"`{c['name']}`",
                f"`{c['inferred_type']}`",
                f"{c['missing_count']:,} ({c['missing_pct']:.2f}%)",
                f"{c['whitespace_issue_count']:,}",
                f"{c['unique_non_empty']:,}",
            ]
            for c in prof["column_profiles"]
        ]
        sample_json = json.dumps(prof["samples"], indent=2)
        sections.append(
            f"### 3.{list(audit['csv_profiles'].keys()).index(fname) + 1} `{fname}`\n\n"
            f"- **Rows:** `{prof['row_count']:,}` | **Exact unique rows:** `{prof['unique_exact_rows']:,}` | **Exact duplicate rows:** `{prof['exact_duplicate_rows']:,}` | **Malformed column-length rows:** `{prof['bad_column_length_rows']}`\n"
            f"- {pk_line}\n\n"
            + _fmt_table(col_rows, ["Column", "Inferred Type", "Missing (Count / %)", "Leading/Trailing WS", "Unique Non-Empty"])
            + f"\n\n<details><summary>Sample records (first {len(prof['samples'])} rows)</summary>\n\n```json\n{sample_json}\n```\n\n</details>"
        )

    # 4. cost_sheet.json
    cs_rows = [[f"`{k}`", f"`{v['type']}`", f"`{v['value']}`"] for k, v in cs["keys"].items()]
    sections.append(
        "## 4. `cost_sheet.json` Inspection\n\n"
        + _fmt_table(cs_rows, ["Key", "Type", "Value"])
    )

    # 5. Categorical distributions in orders.csv
    def dist_table(mapping: dict[str, Any], key_col: str) -> str:
        return _fmt_table([[f"`{k}`", _fmt_int(v)] for k, v in mapping.items()], [key_col, "Raw Row Count"])

    sections.append(
        "## 5. Key Distributions in `orders.csv` (Raw)\n\n"
        "### 5.1 Order Status & Test Flag\n"
        + dist_table(dist["status_raw"], "status")
        + "\n\n"
        + dist_table(dist["status_by_is_test"], "status | is_test")
        + "\n\n### 5.2 Source System & Timestamp Format\n"
        + dist_table(dist["source_system"], "source_system")
        + "\n\n"
        + dist_table(dist["timestamp_format_by_source"], "source_system | format")
        + "\n\n### 5.3 Raw City Spellings vs Canonical Cities\n"
        + dist_table(dist["city_raw"], "raw city")
        + "\n\n"
        + dist_table(dist["city_canonical"], "canonical city")
        + "\n\n### 5.4 Promo Code, Promised Minutes & Delivery Fee\n"
        + dist_table(dist["promo_code"], "promo_code")
        + "\n\n"
        + dist_table(dist["promised_minutes"], "promised_minutes")
        + "\n\n"
        + dist_table(dist["delivery_fee"], "delivery_fee (top 15)")
    )

    # 6. Date ranges & 16-week experiment validation
    week_rows = [[f"Week {w}", _fmt_int(c)] for w, c in tw["weekly_raw_row_counts"].items()]
    sections.append(
        "## 6. Date Ranges & 16-Week Period Validation\n\n"
        f"- **Expected 16-week window (IST):** `{tw['expected_start_ist']}` to `{tw['expected_end_exclusive_ist']}` (exclusive)\n"
        f"- **Actual `orders.csv` range (IST):** `{tw['min_ist']}` to `{tw['max_ist']}`\n"
        f"- **Rows before expected start / at-or-after expected end:** `{tw['before_expected_start']:,}` / `{tw['after_expected_end']:,}`\n"
        f"- **Unparsed timestamps:** `{tw['unparsed_timestamps']:,}`\n"
        f"- **Pre-launch rows (< 2026-09-28 00:00 IST):** `{tw['pre_launch_rows']:,}` (night 00:00–04:00 IST rows: `{tw['pre_launch_night_rows']:,}`)\n"
        f"- **Post-launch rows (≥ 2026-09-28 00:00 IST):** `{tw['post_launch_rows']:,}` (night 00:00–04:00 IST rows: `{tw['post_launch_night_rows']:,}`)\n"
        f"- **Post-launch night rows at non-night-enabled stores:** `{tw['post_launch_night_non_enabled_store_rows']:,}`\n"
        f"- **Night orders by period & store type:** `{tw['night_orders_by_period_and_store_type']}`\n"
        f"- **Dimension date ranges:** `customers.signup_date` = `{dr['customers_signup_min']}` to `{dr['customers_signup_max']}`; `experiment_assignment.assigned_at` = `{dr['experiment_assigned_min']}` to `{dr['experiment_assigned_max']}`\n"
        f"- **Store-nights (post-launch):** `{tw['observed_store_nights_with_orders']:,}` active / `{tw['expected_store_nights']:,}` expected (`{tw['store_nights_with_zero_orders']:,}` zero-order store-nights)\n\n"
        + _fmt_table(week_rows, ["Week (from 2026-08-03 IST)", "Raw Row Count"])
    )

    # 7. Numeric validity & refunds
    num_rows = [[k, f"`{v}`"] for k, v in num.items()]
    ref_rows = [[k, f"`{v}`"] for k, v in ref.items()]
    sections.append(
        "## 7. Numeric Validity & Refund Linkage Checks\n\n"
        "### 7.1 Numeric & Range Checks (Raw Rows)\n"
        + _fmt_table(num_rows, ["Check", "Result"])
        + "\n\n### 7.2 Refund Linkage Checks\n"
        + _fmt_table(ref_rows, ["Check", "Result"])
    )

    # 8. Referential integrity
    ri_rows = [[k, f"`{v}`"] for k, v in ri.items()]
    rct_rows = [[k, f"`{v}`"] for k, v in rct.items()]
    sections.append(
        "## 8. Primary Keys & Referential Integrity\n\n"
        + _fmt_table(ri_rows, ["Relationship Check", "Result"])
        + "\n\n### 8.1 `cost_rider_by_hour.csv` Coverage\n"
        + _fmt_table(rct_rows, ["Check", "Result"])
    )

    # 9. Business requirements from docs
    sections.append(
        "## 9. Business Requirements Summary (`README.md` & `questions.md`)\n\n"
        "- **Dataset version:** Zippto Night Owl v1.1 (India AI Open, Round 2, Data Analyst — Build).\n"
        "- **Night definition:** Orders placed between `00:00` and `04:00` **IST**. All other hours are **day**.\n"
        "- **Launch cutoff:** `2026-09-28 00:00 IST` (Week 9 of the 16-week period starting `2026-08-03`).\n"
        "- **Cleaning rules required by `questions.md`:** Delivered orders only for core metrics (refunds linked as separate negative rows via `order_id`), duplicates removed, test orders excluded, city spellings standardized, all timestamps converted to IST.\n"
        "- **Cost model:** Net revenue = `22% * (GMV - discount) + delivery_fee`; packaging = `₹7.0/order`; rider cost by hour from `cost_rider_by_hour.csv`; night store fixed cost = `₹2,300/night-enabled store/night` since launch (including zero-order store-nights).\n"
        "- **12 questions covered:** Delivered count, net GMV by city, night order share, AOV (night/day), on-time % (night/day), contribution margin per order (night/day), worst city margin per night order, night repeat rate, refund rate (night/day), duplicate rows removed, raw UTC timestamp rows, and experiment lift (`free_delivery` vs `control`)."
    )

    # 10. Actionable cleaning backlog
    sections.append(
        "## 10. Identified Data Quality Issues & Recommended Cleaning Actions\n\n"
        "1. **Exact duplicate rows in `orders.csv`:** Deduplicate exact duplicate records and track exact removed counts for Question 10.\n"
        "2. **Mixed UTC / IST timestamps:** Convert `legacy_pos` ISO-`Z` timestamps from UTC to IST (`UTC+05:30`) before assigning hour-of-day, date, week, or pre/post-launch flags; keep raw UTC row count for Question 11.\n"
        "3. **Inconsistent city spellings & whitespace:** Trim whitespace, normalize case, and map variants (e.g., `Bangalore` → `Bengaluru`, `bengaluru ` → `Bengaluru`, `mumbai` → `Mumbai`, etc.) to canonical names matching dimension tables.\n"
        "4. **Test orders (`is_test == True`):** Filter out test orders prior to analytical aggregations.\n"
        "5. **Separate refund rows (`status == 'REFUNDED'`, `-R` suffix):** Keep separate from delivered orders when counting orders, and join back via stripped base `order_id` when computing net GMV and refund rate.\n"
        "6. **Zero-order store-nights in cost allocation:** Generate the full spine of `(night_enabled_store_id × post_launch_night_date)` so the `₹2,300` fixed nightly store cost is included even on nights with zero orders.\n"
        "7. **Raw-file immutability:** Write all cleaned outputs exclusively to `data/processed/`; never edit `data/raw/`."
    )

    return "\n\n".join(sections) + "\n"


def main() -> None:
    """Run the full audit and write reports/data_quality_report.md."""
    audit = run_full_audit(RAW_DATA_DIR)
    report_md = render_markdown_report(audit)
    REPORT_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_OUTPUT_PATH.write_text(report_md, encoding="utf-8")

    rc = audit["deep_audit"]["orders_row_counts"]
    tw = audit["deep_audit"]["timestamps_and_window"]
    print(f"Audit complete. Report written to {REPORT_OUTPUT_PATH}")
    print(f"Raw orders rows: {rc['total_raw_rows']:,}")
    print(f"Exact duplicate rows: {rc['exact_duplicate_rows']:,}")
    print(f"Unique order_ids: {rc['unique_order_ids']:,}")
    print(f"IST window: {tw['min_ist']} -> {tw['max_ist']}")


if __name__ == "__main__":
    main()
