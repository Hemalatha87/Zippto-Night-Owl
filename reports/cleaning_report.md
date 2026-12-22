# Data Cleaning & Validation Report — Zippto Night Owl (Phase 2)

> **Generated:** `2026-12-22T10:10:47.363038+05:30`  
> **Pipeline:** `python -m src.data_cleaning`  
> **Validation:** `python -m src.validation` (`Overall validation passed: True`)  
> **Source Protection:** All 9 original files in `data/raw/` remain strictly untouched (SHA-256 checksums recorded in `data/processed/data_quality_summary.json`).

---

## 1. Before / After Row Reconciliation

| Stage / Output Dataset | Row Count | Notes |
| --- | ---: | --- |
| **Raw `orders.csv` (input)** | **340,249** | `238,025` `app` (IST) + `102,224` `legacy_pos` (UTC) |
| − Exact full-row duplicates removed | −1,133 | Identical across all 15 raw columns |
| − Canonical duplicate rows removed | −2,569 | Identical business record after city & IST timestamp standardization |
| **= Total duplicate rows removed (Q10)** | **−3,702** | `0` unresolved conflicts remaining |
| = Unique `order_id` records | 336,547 | Exact 1:1 key uniqueness |
| − Test orders removed (`is_test=True`) | −900 | `870` `DELIVERED`, `30` `CANCELLED` (all `customer_id = C_TEST_QA`) |
| = Non-test unique order/refund/cancel rows | 335,647 | Partitioned by status below |
| → `cleaned_orders.csv` (`DELIVERED` only) | **316,981** | Analytical fact table (`173,726` post-launch: `29,343` night / `144,383` day) |
| → `cleaned_refunds.csv` (`REFUNDED` only) | **10,005** | Linked 1:1 via `base_order_id` (`66` full, `9,939` partial, `0` orphans) |
| → `cleaned_cancelled_orders.csv` (`CANCELLED`) | **8,661** | Preserved separately for auditability |
| **Reconciliation Check** | **340,249** | `316,981 + 10,005 + 8,661 + 3,702 + 900 = 340,249` (**Exact Match = True**) |

### Dimension Tables Written to `data/processed/`

| File | Rows | Key Integrity |
| --- | ---: | --- |
| `cleaned_customers.csv` | 42,000 | Unique `customer_id`, 1:1 with assignments |
| `cleaned_stores.csv` | 28 | Unique `store_id` (`16` night-enabled, `12` day-only) |
| `cleaned_riders.csv` | 240 | Unique `rider_id` |
| `cleaned_experiment_assignment.csv` | 42,000 | Unique `customer_id`, `assigned_at = 2026-09-28` |

### Audit & Exception Files

| File | Rows | Purpose |
| --- | ---: | --- |
| `cleaning_log.csv` | 4,602 | Record-level log (`3,702` duplicates + `900` test orders) |
| `week17_outside_window_rows.csv` | 36 | All 36 post-Week-16 rows (all `REFUNDED`, non-test) |
| `data_quality_summary.json` | JSON | Machine-readable counts, reconciliation & SHA-256 raw checksums |

---

## 2. Deduplication Strategy & Findings (Question 10)

Every duplicate `order_id` group (`3,702` groups total) was a **pair of size 2**. After standardizing `city` spellings and converting `legacy_pos` UTC timestamps to IST:

| Duplicate Category | Pairs / Excess Rows | Description |
| --- | ---: | --- |
| `exact_duplicate` | 1,133 | Identical across all 15 raw columns |
| `canonical_dup(city)` | 1,022 | Differed only in raw `city` spelling/casing/whitespace |
| `canonical_dup(created_at+source_system)` | 775 | Same instant represented once in `app` IST and once in `legacy_pos` UTC |
| `canonical_dup(city+created_at+source_system)` | 772 | Differed in both `city` spelling and timestamp/source representation |
| **Unresolved conflicts** | **0** | Zero conflicting business fields remained after canonicalization |
| **Total duplicate rows removed** | **3,702** | Deterministic tie-breaker: prefer `app` → canonical city spelling → earliest row index |

---

## 3. Test Orders & Orphan Customer Verification

- Raw test rows (`is_test=True`): **917** (which included **17** duplicate test rows).
- Unique test orders after deduplication: **900** (`870` `DELIVERED`, `30` `CANCELLED`).
- **100% of orphan customer rows** belonged to `customer_id = C_TEST_QA` (`is_test=True`).
- **Non-test orphan customer IDs:** `0` (`{}`).
- **Note on `discount > gmv`:** All `171` raw rows where `discount > gmv` were test orders (`gmv = 1.0`). In `cleaned_orders.csv`, `discount > gmv` count is **`0`**.

---

## 4. Timestamp Standardization (Question 11)

- **Raw `legacy_pos` UTC rows (`was_utc=True`):** **`102,224`** (converted from `YYYY-MM-DDTHH:MM:SSZ` to IST `+05:30`).
- **Raw `app` IST rows:** **`238,025`** (interpreted directly as IST `+05:30`).
- Both `source_system` and `created_at_raw` are preserved alongside `created_at_ist`, `order_date`, `hour`, `week_number`, `day_night`, `is_night`, `is_post_launch`, `period`, and `in_16_week_window`.
- **Delivered orders IST range:** `2026-08-03T06:00:31+05:30` → `2026-11-22T23:59:33+05:30` (**100% inside the 16-week window**).
- **Refunds IST range:** `2026-08-03T13:11:41+05:30` → `2026-11-23T05:03:47+05:30`.
- **36 records outside the 16-week window (Week 17):** Saved separately in `data/processed/week17_outside_window_rows.csv`. **All 36 are `REFUNDED` (`is_test=False`)** — `23` `app` and `13` `legacy_pos` — representing refunds processed shortly after midnight on `2026-11-23` for orders placed inside Weeks 1–16.

---

## 5. City Standardization

- **102,359** raw `orders.csv` rows had `city` spellings, casing, or trailing whitespace modified.
- All 13 raw variants mapped cleanly to the 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) with **0** mismatches against `cleaned_customers.csv`, `cleaned_stores.csv`, and `cleaned_riders.csv`.

---

## 6. Refund Handling & Multi-Refund Investigation

- In raw data, `123` base `order_id`s had 2 `REFUNDED` rows; **100% were duplicate rows of the exact same `-R` refund order** (`0` unique refund `order_id` conflicts after deduplication).
- `cleaned_refunds.csv` contains **10,005** unique refund rows linked 1:1 to **10,005** unique delivered orders via `base_order_id`.
- **66** full refunds and **9,939** partial refunds (all partial refund amounts preserved faithfully as both negative `gmv` and positive `refund_amount`).
- **0** orphan refunds; **0** refund rows inside `cleaned_orders.csv`.

---

## 7. Validation & Open Notes

All 17 automated checks in `src/validation.py` passed (`Overall validation passed: True`).

**Documented nuances for Phase 3 analysis (no unresolved data defects):**
1. **Late-arriving Week 17 refunds (`36` rows):** Linked to orders placed within Weeks 1–16; join refunds to delivered orders via `base_order_id` so net GMV and refund rate attribute refunds to the original order's period and day/night window (columns `original_order_date`, `original_day_night`, and `original_is_post_launch` are pre-attached on `cleaned_refunds.csv`).
2. **Pre-launch night orders & post-launch day-only store night orders:** Observed in Phase 1 (`1,473` raw pre-launch night rows; `640` raw post-launch night rows at day-only stores). These remain intact in `cleaned_orders.csv` because they are valid delivered orders and `questions.md` classifies night purely by order hour (`00:00–04:00 IST`) since launch (`2026-09-28 00:00 IST`). Their treatment in cost allocation will be verified explicitly in Phase 3.
