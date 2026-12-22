# Data Quality Report — Zippto Night Owl

> **Audit Generated:** `2026-12-22T10:03:14.945570+05:30`  
> **Source Directory:** `data\raw` (read-only audit; original files untouched)  
> **Method:** Automated inspection via `src/data_audit.py`.

## 1. Dataset Inventory (9 Raw Files)

| File | Exists | Size (Bytes) | Records / Structure |
| --- | --- | --- | --- |
| `orders.csv` | Yes | 37,262,366 | 340,249 |
| `customers.csv` | Yes | 1,214,580 | 42,000 |
| `stores.csv` | Yes | 657 | 28 |
| `riders.csv` | Yes | 4,335 | 240 |
| `experiment_assignment.csv` | Yes | 1,302,630 | 42,000 |
| `cost_sheet.json` | Yes | 341 | JSON object |
| `cost_rider_by_hour.csv` | Yes | 233 | 24 |
| `questions.md` | Yes | 1,833 | 22 lines |
| `README.md` | Yes | 821 | 11 lines |

## 2. Executive Summary of Audit Findings

- **Total raw order rows:** `340,249` across `336,547` unique `order_id` values.
- **Exact duplicate rows in `orders.csv`:** `1,133` rows (`3,702` excess rows by `order_id`, `2,569` conflicting non-identical `order_id` groups).
- **Timestamp systems:** `{'app': 238025, 'legacy_pos': 102224}` with IST-converted range `2026-08-03T06:00:31+05:30` to `2026-11-23T05:03:47+05:30` (`0` unparsed timestamps).
- **16-week window check:** Expected `2026-08-03T00:00:00+05:30` to `2026-11-23T00:00:00+05:30` (exclusive). Rows before start: `0`; rows at/after end: `36`.
- **City spelling variants:** `13` distinct raw `city` strings normalizing to `4` canonical cities.
- **Test orders:** `{'False': 339332, 'True': 917}` (must be excluded during cleaning).
- **Refund rows:** `10,005` unique refund `order_id`s (`0` orphan refund bases, `9,939` GMV mismatches vs original order).
- **Referential integrity:** `0` customers missing assignment; `917` orphan customer rows, `0` orphan store rows, `0` orphan rider rows in `orders.csv`.
- **Store-night coverage (post-launch):** `16` night-enabled stores × `56` nights = `896` store-nights (`896` with delivered non-test orders; `0` store-nights with zero orders).

## 3. CSV Schema, Completeness & Duplicate Profiling

### 3.1 `orders.csv`

- **Rows:** `340,249` | **Exact unique rows:** `339,116` | **Exact duplicate rows:** `1,133` | **Malformed column-length rows:** `0`
- Primary Key `order_id`: `336,547` unique, `3,702` duplicate key values (`3,702` excess rows), `0` missing.

| Column | Inferred Type | Missing (Count / %) | Leading/Trailing WS | Unique Non-Empty |
| --- | --- | --- | --- | --- |
| `order_id` | `string` | 0 (0.00%) | 0 | 336,547 |
| `customer_id` | `string` | 0 (0.00%) | 0 | 40,403 |
| `store_id` | `string` | 0 (0.00%) | 0 | 28 |
| `rider_id` | `string` | 0 (0.00%) | 0 | 240 |
| `city` | `string` | 0 (0.00%) | 20,665 | 13 |
| `created_at` | `mixed(datetime_iso_utc:102224, datetime_naive:238025)` | 0 (0.00%) | 0 | 333,070 |
| `source_system` | `string` | 0 (0.00%) | 0 | 2 |
| `status` | `string` | 0 (0.00%) | 0 | 3 |
| `gmv` | `float` | 0 (0.00%) | 0 | 105,242 |
| `discount` | `float` | 0 (0.00%) | 0 | 5,120 |
| `delivery_fee` | `float` | 0 (0.00%) | 0 | 3 |
| `promo_code` | `string` | 280,899 (82.56%) | 0 | 2 |
| `promised_minutes` | `integer` | 0 (0.00%) | 0 | 2 |
| `delivered_minutes` | `float` | 18,921 (5.56%) | 0 | 24 |
| `is_test` | `boolean` | 0 (0.00%) | 0 | 2 |

<details><summary>Sample records (first 3 rows)</summary>

```json
[
  {
    "order_id": "O0070731",
    "customer_id": "C035633",
    "store_id": "SGUR06",
    "rider_id": "RGUR039",
    "city": "Gurugram",
    "created_at": "2026-08-24T13:17:47Z",
    "source_system": "legacy_pos",
    "status": "DELIVERED",
    "gmv": "675.72",
    "discount": "0.0",
    "delivery_fee": "15.0",
    "promo_code": "",
    "promised_minutes": "10",
    "delivered_minutes": "13.0",
    "is_test": "False"
  },
  {
    "order_id": "O0281663",
    "customer_id": "C000552",
    "store_id": "SMUM04",
    "rider_id": "RMUM037",
    "city": "mumbai",
    "created_at": "2026-11-10 18:02:19",
    "source_system": "app",
    "status": "DELIVERED",
    "gmv": "491.49",
    "discount": "0.0",
    "delivery_fee": "15.0",
    "promo_code": "",
    "promised_minutes": "10",
    "delivered_minutes": "9.0",
    "is_test": "False"
  },
  {
    "order_id": "O0129039",
    "customer_id": "C001505",
    "store_id": "SBEN04",
    "rider_id": "RBEN045",
    "city": "Bengaluru",
    "created_at": "2026-09-22 07:25:16",
    "source_system": "app",
    "status": "DELIVERED",
    "gmv": "953.03",
    "discount": "0.0",
    "delivery_fee": "15.0",
    "promo_code": "",
    "promised_minutes": "10",
    "delivered_minutes": "10.0",
    "is_test": "False"
  }
]
```

</details>

### 3.2 `customers.csv`

- **Rows:** `42,000` | **Exact unique rows:** `42,000` | **Exact duplicate rows:** `0` | **Malformed column-length rows:** `0`
- Primary Key `customer_id`: `42,000` unique, `0` duplicate key values (`0` excess rows), `0` missing.

| Column | Inferred Type | Missing (Count / %) | Leading/Trailing WS | Unique Non-Empty |
| --- | --- | --- | --- | --- |
| `customer_id` | `string` | 0 (0.00%) | 0 | 42,000 |
| `city` | `string` | 0 (0.00%) | 0 | 4 |
| `signup_date` | `date` | 0 (0.00%) | 0 | 400 |

<details><summary>Sample records (first 3 rows)</summary>

```json
[
  {
    "customer_id": "C000000",
    "city": "Bengaluru",
    "signup_date": "2026-04-28"
  },
  {
    "customer_id": "C000001",
    "city": "Mumbai",
    "signup_date": "2026-02-14"
  },
  {
    "customer_id": "C000002",
    "city": "Mumbai",
    "signup_date": "2026-07-30"
  }
]
```

</details>

### 3.3 `stores.csv`

- **Rows:** `28` | **Exact unique rows:** `28` | **Exact duplicate rows:** `0` | **Malformed column-length rows:** `0`
- Primary Key `store_id`: `28` unique, `0` duplicate key values (`0` excess rows), `0` missing.

| Column | Inferred Type | Missing (Count / %) | Leading/Trailing WS | Unique Non-Empty |
| --- | --- | --- | --- | --- |
| `store_id` | `string` | 0 (0.00%) | 0 | 28 |
| `city` | `string` | 0 (0.00%) | 0 | 4 |
| `night_enabled` | `boolean` | 0 (0.00%) | 0 | 2 |

<details><summary>Sample records (first 3 rows)</summary>

```json
[
  {
    "store_id": "SBEN00",
    "city": "Bengaluru",
    "night_enabled": "True"
  },
  {
    "store_id": "SBEN01",
    "city": "Bengaluru",
    "night_enabled": "True"
  },
  {
    "store_id": "SBEN02",
    "city": "Bengaluru",
    "night_enabled": "True"
  }
]
```

</details>

### 3.4 `riders.csv`

- **Rows:** `240` | **Exact unique rows:** `240` | **Exact duplicate rows:** `0` | **Malformed column-length rows:** `0`
- Primary Key `rider_id`: `240` unique, `0` duplicate key values (`0` excess rows), `0` missing.

| Column | Inferred Type | Missing (Count / %) | Leading/Trailing WS | Unique Non-Empty |
| --- | --- | --- | --- | --- |
| `rider_id` | `string` | 0 (0.00%) | 0 | 240 |
| `city` | `string` | 0 (0.00%) | 0 | 4 |

<details><summary>Sample records (first 3 rows)</summary>

```json
[
  {
    "rider_id": "RBEN000",
    "city": "Bengaluru"
  },
  {
    "rider_id": "RBEN001",
    "city": "Bengaluru"
  },
  {
    "rider_id": "RBEN002",
    "city": "Bengaluru"
  }
]
```

</details>

### 3.5 `experiment_assignment.csv`

- **Rows:** `42,000` | **Exact unique rows:** `42,000` | **Exact duplicate rows:** `0` | **Malformed column-length rows:** `0`
- Primary Key `customer_id`: `42,000` unique, `0` duplicate key values (`0` excess rows), `0` missing.

| Column | Inferred Type | Missing (Count / %) | Leading/Trailing WS | Unique Non-Empty |
| --- | --- | --- | --- | --- |
| `customer_id` | `string` | 0 (0.00%) | 0 | 42,000 |
| `experiment_group` | `string` | 0 (0.00%) | 0 | 2 |
| `assigned_at` | `date` | 0 (0.00%) | 0 | 1 |

<details><summary>Sample records (first 3 rows)</summary>

```json
[
  {
    "customer_id": "C000000",
    "experiment_group": "control",
    "assigned_at": "2026-09-28"
  },
  {
    "customer_id": "C000001",
    "experiment_group": "free_delivery",
    "assigned_at": "2026-09-28"
  },
  {
    "customer_id": "C000002",
    "experiment_group": "free_delivery",
    "assigned_at": "2026-09-28"
  }
]
```

</details>

### 3.6 `cost_rider_by_hour.csv`

- **Rows:** `24` | **Exact unique rows:** `24` | **Exact duplicate rows:** `0` | **Malformed column-length rows:** `0`
- Primary Key `hour`: `24` unique, `0` duplicate key values (`0` excess rows), `0` missing.

| Column | Inferred Type | Missing (Count / %) | Leading/Trailing WS | Unique Non-Empty |
| --- | --- | --- | --- | --- |
| `hour` | `integer` | 0 (0.00%) | 0 | 24 |
| `rider_cost_per_order` | `float` | 0 (0.00%) | 0 | 3 |

<details><summary>Sample records (first 3 rows)</summary>

```json
[
  {
    "hour": "0",
    "rider_cost_per_order": "58.0"
  },
  {
    "hour": "1",
    "rider_cost_per_order": "58.0"
  },
  {
    "hour": "2",
    "rider_cost_per_order": "58.0"
  }
]
```

</details>

## 4. `cost_sheet.json` Inspection

| Key | Type | Value |
| --- | --- | --- |
| `gross_margin_on_goods` | `float` | `0.22` |
| `packaging_cost_per_order` | `float` | `7.0` |
| `night_store_cost_per_store_per_night_inr` | `float` | `2300.0` |
| `notes` | `str` | `Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders.` |

## 5. Key Distributions in `orders.csv` (Raw)

### 5.1 Order Status & Test Flag
| status | Raw Row Count |
| --- | --- |
| `DELIVERED` | 321,328 |
| `REFUNDED` | 10,128 |
| `CANCELLED` | 8,793 |

| status | is_test | Raw Row Count |
| --- | --- |
| `DELIVERED | is_test=False` | 320,442 |
| `REFUNDED | is_test=False` | 10,128 |
| `CANCELLED | is_test=False` | 8,762 |
| `DELIVERED | is_test=True` | 886 |
| `CANCELLED | is_test=True` | 31 |

### 5.2 Source System & Timestamp Format
| source_system | Raw Row Count |
| --- | --- |
| `app` | 238,025 |
| `legacy_pos` | 102,224 |

| source_system | format | Raw Row Count |
| --- | --- |
| `app | naive_ist` | 238,025 |
| `legacy_pos | iso_utc_z` | 102,224 |

### 5.3 Raw City Spellings vs Canonical Cities
| raw city | Raw Row Count |
| --- | --- |
| `Bengaluru` | 80,300 |
| `Mumbai` | 72,839 |
| `Gurugram` | 42,640 |
| `Hyderabad` | 42,111 |
| `Bombay` | 15,687 |
| `mumbai` | 15,577 |
| `bengaluru ` | 11,624 |
| `Bangalore` | 11,578 |
| `BLR` | 11,501 |
| `Gurgaon` | 9,228 |
| `gurugram` | 9,088 |
| `hyderabad ` | 9,041 |
| `Hyd` | 9,035 |

| canonical city | Raw Row Count |
| --- | --- |
| `Bengaluru` | 115,003 |
| `Mumbai` | 104,103 |
| `Gurugram` | 60,956 |
| `Hyderabad` | 60,187 |

### 5.4 Promo Code, Promised Minutes & Delivery Fee
| promo_code | Raw Row Count |
| --- | --- |
| `` | 280,899 |
| `SAVE15` | 53,726 |
| `NIGHT15` | 5,624 |

| promised_minutes | Raw Row Count |
| --- | --- |
| `10` | 307,854 |
| `15` | 32,395 |

| delivery_fee (top 15) | Raw Row Count |
| --- | --- |
| `15.0` | 299,102 |
| `0.0` | 26,806 |
| `25.0` | 14,341 |

## 6. Date Ranges & 16-Week Period Validation

- **Expected 16-week window (IST):** `2026-08-03T00:00:00+05:30` to `2026-11-23T00:00:00+05:30` (exclusive)
- **Actual `orders.csv` range (IST):** `2026-08-03T06:00:31+05:30` to `2026-11-23T05:03:47+05:30`
- **Rows before expected start / at-or-after expected end:** `0` / `36`
- **Unparsed timestamps:** `0`
- **Pre-launch rows (< 2026-09-28 00:00 IST):** `153,354` (night 00:00–04:00 IST rows: `1,473`)
- **Post-launch rows (≥ 2026-09-28 00:00 IST):** `186,895` (night 00:00–04:00 IST rows: `32,527`)
- **Post-launch night rows at non-night-enabled stores:** `640`
- **Night orders by period & store type:** `{'post_launch | day_only': 640, 'post_launch | night_enabled': 31887, 'pre_launch | day_only': 627, 'pre_launch | night_enabled': 846}`
- **Dimension date ranges:** `customers.signup_date` = `2025-06-30` to `2026-08-03`; `experiment_assignment.assigned_at` = `2026-09-28` to `2026-09-28`
- **Store-nights (post-launch):** `896` active / `896` expected (`0` zero-order store-nights)

| Week (from 2026-08-03 IST) | Raw Row Count |
| --- | --- |
| Week 1 | 19,226 |
| Week 2 | 19,127 |
| Week 3 | 19,152 |
| Week 4 | 19,241 |
| Week 5 | 19,163 |
| Week 6 | 19,106 |
| Week 7 | 18,964 |
| Week 8 | 19,375 |
| Week 9 | 23,635 |
| Week 10 | 23,538 |
| Week 11 | 23,638 |
| Week 12 | 23,332 |
| Week 13 | 23,040 |
| Week 14 | 23,446 |
| Week 15 | 23,178 |
| Week 16 | 23,052 |
| Week 17 | 36 |

## 7. Numeric Validity & Refund Linkage Checks

### 7.1 Numeric & Range Checks (Raw Rows)
| Check | Result |
| --- | --- |
| non_numeric_gmv | `0` |
| non_numeric_discount | `0` |
| non_numeric_delivery_fee | `0` |
| non_numeric_promised | `0` |
| non_numeric_delivered | `0` |
| negative_gmv_non_refund | `0` |
| positive_or_zero_gmv_refund | `0` |
| negative_discount | `0` |
| discount_gt_gmv | `171` |
| discount_gt_0_no_promo | `0` |
| promo_present_zero_discount | `0` |
| negative_delivery_fee | `0` |
| zero_delivery_fee_count | `26806` |
| delivered_lt_or_eq_0 | `0` |
| delivered_gt_60 | `0` |
| delivered_missing_on_delivered_status | `0` |
| delivered_present_on_refund | `0` |
| min_gmv_delivered | `1.0` |
| max_gmv_delivered | `4088.4` |
| min_discount | `0.0` |
| max_discount | `75.0` |
| min_delivery_fee | `0.0` |
| max_delivery_fee | `25.0` |
| min_delivered_minutes | `4.0` |
| max_delivered_minutes | `27.0` |

### 7.2 Refund Linkage Checks
| Check | Result |
| --- | --- |
| refund_unique_order_ids | `10005` |
| refund_unique_base_order_ids | `10005` |
| refund_without_dash_r | `0` |
| dash_r_non_refund | `0` |
| orphan_refund_base_ids | `0` |
| sample_orphan_refund_bases | `[]` |
| multi_refund_base_ids | `81` |
| refund_gmv_mismatch_vs_delivered_count | `9939` |

## 8. Primary Keys & Referential Integrity

| Relationship Check | Result |
| --- | --- |
| customers_count | `42000` |
| assignments_count | `42000` |
| customers_not_in_assignments | `0` |
| assignments_not_in_customers | `0` |
| orphan_customer_ids_in_orders | `1` |
| orphan_customer_rows_in_orders | `917` |
| orphan_assign_ids_in_orders | `1` |
| orphan_assign_rows_in_orders | `917` |
| orphan_store_ids_in_orders | `0` |
| orphan_store_rows_in_orders | `0` |
| orphan_rider_ids_in_orders | `0` |
| orphan_rider_rows_in_orders | `0` |
| city_mismatch_with_customer | `0` |
| city_mismatch_with_store | `0` |
| city_mismatch_with_rider | `0` |

### 8.1 `cost_rider_by_hour.csv` Coverage
| Check | Result |
| --- | --- |
| hours_present_count | `24` |
| missing_hours | `[]` |
| duplicate_hours | `0` |
| min_cost | `34.0` |
| max_cost | `58.0` |

## 9. Business Requirements Summary (`README.md` & `questions.md`)

- **Dataset version:** Zippto Night Owl v1.1 (India AI Open, Round 2, Data Analyst — Build).
- **Night definition:** Orders placed between `00:00` and `04:00` **IST**. All other hours are **day**.
- **Launch cutoff:** `2026-09-28 00:00 IST` (Week 9 of the 16-week period starting `2026-08-03`).
- **Cleaning rules required by `questions.md`:** Delivered orders only for core metrics (refunds linked as separate negative rows via `order_id`), duplicates removed, test orders excluded, city spellings standardized, all timestamps converted to IST.
- **Cost model:** Net revenue = `22% * (GMV - discount) + delivery_fee`; packaging = `₹7.0/order`; rider cost by hour from `cost_rider_by_hour.csv`; night store fixed cost = `₹2,300/night-enabled store/night` since launch (including zero-order store-nights).
- **12 questions covered:** Delivered count, net GMV by city, night order share, AOV (night/day), on-time % (night/day), contribution margin per order (night/day), worst city margin per night order, night repeat rate, refund rate (night/day), duplicate rows removed, raw UTC timestamp rows, and experiment lift (`free_delivery` vs `control`).

## 10. Identified Data Quality Issues & Recommended Cleaning Actions

1. **Exact duplicate rows in `orders.csv`:** Deduplicate exact duplicate records and track exact removed counts for Question 10.
2. **Mixed UTC / IST timestamps:** Convert `legacy_pos` ISO-`Z` timestamps from UTC to IST (`UTC+05:30`) before assigning hour-of-day, date, week, or pre/post-launch flags; keep raw UTC row count for Question 11.
3. **Inconsistent city spellings & whitespace:** Trim whitespace, normalize case, and map variants (e.g., `Bangalore` → `Bengaluru`, `bengaluru ` → `Bengaluru`, `mumbai` → `Mumbai`, etc.) to canonical names matching dimension tables.
4. **Test orders (`is_test == True`):** Filter out test orders prior to analytical aggregations.
5. **Separate refund rows (`status == 'REFUNDED'`, `-R` suffix):** Keep separate from delivered orders when counting orders, and join back via stripped base `order_id` when computing net GMV and refund rate.
6. **Zero-order store-nights in cost allocation:** Generate the full spine of `(night_enabled_store_id × post_launch_night_date)` so the `₹2,300` fixed nightly store cost is included even on nights with zero orders.
7. **Raw-file immutability:** Write all cleaned outputs exclusively to `data/processed/`; never edit `data/raw/`.
