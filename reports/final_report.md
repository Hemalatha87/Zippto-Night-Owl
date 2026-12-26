# Final Report — Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

> **Project:** India AI Open, Round 2 — Data Analyst (Build)  
> **Dataset:** Zippto Night Owl v1.1 (`340,249` raw rows, 16 weeks: `3 Aug – 22 Nov 2026 IST`)  
> **Primary Stack:** Python, DuckDB SQL, Pandas, NumPy, SciPy, Plotly, Streamlit  
> **Verification:** `17/17` data validation checks `PASS` · Automated test suite green · Raw files verified unchanged (SHA-256)

---

## 1. Executive Summary

**Zippto Night Owl is currently losing money: −₹631,513.43 (−₹6.32 lakh) in fully loaded contribution margin over its first 8 post-launch weeks, or −₹21.52 per night order.**

At the same time, the underlying unit economics before fixed store costs are **strongly positive (+₹48.71 per night order, or +₹14.29 lakh total)**. The loss is driven by two clearly separated levers:
1. **Under-absorbed fixed night-store costs (`₹2,300/store/night × 16 stores × 56 nights = ₹2,060,800.00`, or `₹70.23/order`):** **Hyderabad (`−₹52.14/order`)** and **Gurugram (`−₹50.65/order`)** account for **83.8%** (`−₹529,276.12`) of total losses, whereas **Bengaluru (`−₹1.77/order`)** and **Mumbai (`−₹9.41/order`)** are close to the **~47.2 orders/store-night** break-even mark.
2. **Value-destructive blanket free delivery:** The 42,000-customer randomized experiment lifted night orders/user by **`+14.86%`** (`p = 1.66×10⁻¹⁰`) and GMV/user by **`+15.10%`** (`p = 3.47×10⁻¹⁰`), but failed to move conversion (`+0.35 pp, p = 0.377`), reduced net revenue/user by **`−7.51%`** (`p = 4.61×10⁻⁴`), and reduced **variable contribution per user (before fixed costs) by `−₹12.48` (`−30.96%, p = 5.50×10⁻⁴⁸`)**.

---

## 2. Business Problem & Dataset Overview

Management launched late-night delivery (`00:00–04:00 IST`) on **28 September 2026 (Week 9)** across 16 of 28 dark stores (4 per city) alongside a 50/50 randomized free-delivery experiment. This analysis answers whether late-night operations are profitable, identifies the weakest cities, evaluates the experiment's true incremental economics, and provides CFO-level recommendations.

| Source File | Records | Role |
| --- | ---: | --- |
| `orders.csv` | 340,249 raw rows | Orders, refunds (`-R`), cancellations, mixed UTC/IST timestamps |
| `customers.csv` | 42,000 | Customer city & signup date |
| `stores.csv` | 28 | 16 `night_enabled=True`, 12 day-only |
| `riders.csv` | 240 | Rider city dimension |
| `experiment_assignment.csv` | 42,000 | `free_delivery` / `control`, assigned `2026-09-28` |
| `cost_sheet.json` | 4 keys | `22%` goods margin, `₹7` packaging, `₹2,300` store-night fixed cost |
| `cost_rider_by_hour.csv` | 24 hours | `₹34` day, `₹42` shoulder, `₹58` night (`00:00–04:00 IST`) |

---

## 3. Data Cleaning & Validation Methodology

All raw files in `data/raw/` remain untouched (SHA-256 checksums stored in `data/processed/data_quality_summary.json`). Deterministic cleaning (`src/data_cleaning.py`) produced exact row reconciliation:

`316,981 delivered + 10,005 refunds + 8,661 cancelled + 3,702 duplicates removed + 900 test orders = 340,249 raw rows`

- **Deduplication (`3,702` rows removed):** Every duplicate `order_id` group was a pair of size 2 (`1,133` exact duplicates + `2,569` canonical duplicates differing only in city spelling and/or UTC vs IST source format; **`0` unresolved conflicts**).
- **Test orders (`900` unique removed from `917` raw rows):** 100% of orphan customer rows belonged to `customer_id = C_TEST_QA` (`is_test = True`). Zero non-test orphan customers remain. All `171` raw `discount > gmv` rows were test orders (`0` in cleaned delivered orders).
- **Timestamps (`102,224` raw UTC rows):** Converted `legacy_pos` ISO-`Z` timestamps from UTC to IST (`+05:30`); interpreted `app` timestamps as IST. All `316,981` delivered orders fall inside `2026-08-03` to `2026-11-22 IST`. The `36` rows spilling into Week 17 are all late-arriving non-test `REFUNDED` rows linked to orders from Weeks 1–16.
- **City standardization:** `102,359` raw rows normalized across 13 spelling/casing/whitespace variants into `Bengaluru`, `Mumbai`, `Gurugram`, and `Hyderabad` (`0` mismatches vs dimension tables).
- **Refunds:** `10,005` unique refunds (`66` full, `9,939` partial, `0` orphans) linked 1:1 via `base_order_id`.

---

## 4. SQL & Python Analytical Architecture

- **DuckDB Schema & Views (`sql/schema.sql`):** Typed tables loaded from `data/processed/`, full post-launch store-night spine (`16 × 56 = 896`), and `order_unit_economics` view.
- **Business Questions (`sql/business_questions.sql`):** All 12 queries executed reproducibly via `src/analysis.py`.
- **Unit Economics (`src/unit_economics.py`):** Order, city, hourly, weekly, and store-type margin tables saved to `data/processed/`.
- **Experiment Evaluation (`sql/experiment.sql`, `src/experiment.py`):** Customer-level ITT (`n = 42,000`), SRM & balance checks, Welch's t-tests, two-proportion z-test, and separate variable vs fully loaded contribution accounting.

---

## 5. Answers to All 12 Business Questions

| # | Question | Result |
| ---: | --- | --- |
| **1** | Delivered orders after cleaning (all 16 weeks) | **`316,981`** |
| **2** | Net GMV by city since launch (ranked) | **1.** Bengaluru **`₹32,123,771.74`** · **2.** Mumbai **`₹29,164,027.49`** · **3.** Gurugram **`₹17,017,372.66`** · **4.** Hyderabad **`₹16,815,852.52`** |
| **3** | Night order share since launch | **`16.8904%`** (`29,343` night / `144,383` day / `173,726` total) |
| **4** | Average order value (GMV), night vs day | **Night:** **`₹475.08`** · **Day:** **`₹575.30`** |
| **5** | On-time % (`delivered <= promised`), night vs day | **Night:** **`80.3122%`** · **Day:** **`66.5840%`** |
| **6** | Contribution margin / order, night vs day | **Night:** **`−₹21.52`** (`−₹631,513.43` total) · **Day:** **`+₹97.17`** (`+₹14,030,313.76` total) |
| **7** | Worst city by night CM / order | **Hyderabad:** **`−₹52.14`/order** (Gurugram `−₹50.65`, Mumbai `−₹9.41`, Bengaluru `−₹1.77`) |
| **8** | Night repeat customer rate | **`85.7159%`** (`7,687 / 8,968` night customers) |
| **9** | Refund rate (refunded GMV % of GMV), night vs day | **Night:** **`2.7188%`** (`₹378,998.28`) · **Day:** **`1.8104%`** (`₹1,503,782.75`) |
| **10** | Duplicate order rows removed | **`3,702`** (`1,133` exact + `2,569` canonical) |
| **11** | Raw rows with UTC timestamps | **`102,224`** (`legacy_pos` ISO-`Z` rows) |
| **12** | Free-delivery experiment lift (night orders/user) | **`0.746706`** vs **`0.650129`** → **`+14.86%` lift** (`p = 1.66×10⁻¹⁰`) |

---

## 6. Night vs Day & City Performance

- **Operational trade-off:** Night orders achieve much higher on-time delivery (**`80.31%`** vs **`66.58%`** day) due to lighter traffic, but carry a **₹100 lower AOV** (`₹475.08` vs `₹575.30`), **higher rider cost** (`₹58` vs `₹34.81` avg), and **higher refund rate** (`2.72%` vs `1.81%`).
- **City breakdown (224 store-nights per city):**
  - **Hyderabad:** `5,061` orders (`22.6`/store-night) → **`−₹263,896.17`** (`−₹52.14`/order)
  - **Gurugram:** `5,239` orders (`23.4`/store-night) → **`−₹265,379.95`** (`−₹50.65`/order)
  - **Mumbai:** `8,973` orders (`40.1`/store-night) → **`−₹84,421.58`** (`−₹9.41`/order)
  - **Bengaluru:** `10,070` orders (`45.0`/store-night) → **`−₹17,815.72`** (`−₹1.77`/order)

---

## 7. Unit Economics & Break-Even Analysis

Post-launch night orders (`29,343`, all fulfilled by the `16` night-enabled stores — `0` delivered night orders at day-only stores and `0` pre-launch delivered night orders):

- **Gross GMV:** `₹13,940,154.26` | **Discount:** `₹318,078.94` | **Delivery Fee:** `₹339,725.00`
- **Net Revenue (`22% × (GMV−disc) + fee`):** **`₹3,336,581.57`** (`₹113.71/order`)
- **Variable Costs:** Rider **`₹1,701,894.00`** (`₹58.00/order`) + Packaging **`₹205,401.00`** (`₹7.00/order`)
- **Variable Contribution (before fixed):** **`+₹1,429,286.57`** (**`+₹48.71/order`**)
- **Fixed Night-Store Cost (`896` store-nights × `₹2,300`):** **`−₹2,060,800.00`** (`−₹70.23/order`)
- **Fully Loaded Contribution:** **`−₹631,513.43`** (**`−₹21.52/order`**)
- **Break-even density:** `₹2,300 / ₹48.71 ≈` **`47.2` orders/store-night**.

---

## 8. Free-Delivery Experiment Findings (`n = 42,000` ITT)

- **Randomization passed:** SRM `χ² = 0.9147` (`p = 0.339`), city balance `p = 0.492`, pre-launch placebo `0.0` vs `0.0`.
- **Night orders / user:** `0.7467` vs `0.6501` → **`+14.86%`** (`p = 1.66×10⁻¹⁰`, **significant**).
- **GMV / user:** `₹355.09` vs `₹308.51` → **`+15.10%`** (`p = 3.47×10⁻¹⁰`, **significant**).
- **Conversion rate:** `21.53%` vs `21.18%` → **`+0.35 pp`** (`p = 0.377`, **NOT significant**).
- **Net revenue / user:** `₹76.36` vs `₹82.56` → **`−7.51%`** (`p = 4.61×10⁻⁴`, **significant negative**).
- **Variable contribution / user (before fixed costs — primary incremental metric):** `₹27.82` vs `₹40.30` → **`−₹12.48/user` (`−30.96%`, `p = 5.50×10⁻⁴⁸`, significant negative)**.
- **Allocated shared fixed cost / user:** `₹52.40` vs `₹45.70` → **`+₹6.69/user`** (mechanical redistribution of the shared `₹20.61L` store-night pool, *not* incremental cash cost).
- **Fully loaded contribution / user (after fixed costs):** `−₹24.58` vs `−₹5.41` → **`−₹19.17/user` (`4.55×` deeper loss relative to control, `p = 4.88×10⁻¹⁷⁴`, significant negative)**.

---

## 9. CFO Recommendations

1. **Discontinue blanket free night delivery**; reintroduce the `₹25` delivery fee or test fee waivers only above higher basket thresholds (e.g., `₹600+`).
2. **Consolidate night-enabled stores in Hyderabad and Gurugram** (e.g., from 4 stores to 2 high-density hubs per city) to halve fixed costs toward immediate break-even.
3. **Focus growth on Bengaluru (`45.0`/store-night) and Mumbai (`40.1`/store-night)** where modest demand or AOV growth crosses break-even.
4. **Lift night AOV (`₹475` vs `₹575` day)** via late-night bundles and **audit the higher night refund rate (`2.72%` vs `1.81%` day)** to recover margin leakage.

---

## 10. Limitations & Conclusion

- Observation window is limited to 8 post-launch weeks (`2026-09-28` to `2026-11-22 IST`) across 4 cities; long-term retention, competitor response, and daytime cannibalization are not measured.
- Cost sheets reflect fixed average hourly rider and nightly store costs rather than real-time marginal dispatch payouts.

**Conclusion:** Late-night delivery **is currently unprofitable** at current store density and fee waivers, **but structurally viable**. With variable contribution positive at **`+₹48.71/order`**, ending blanket free delivery and right-sizing store footprints in Hyderabad and Gurugram can turn Zippto Night Owl contribution-positive without sacrificing its strong `80.31%` on-time performance or `85.72%` repeat customer rate.

---

## 11. AI Judgment & Validation Disclosure

- **AI assistance in this submission audit:** AI assisted with repository inspection, code and report consistency checks, test execution, pipeline regeneration, and documentation drafting.
- **Independently validated:** The full pipeline was rerun from the project environment; all 12 SQL outputs were reconciled to processed data; experiment customer-week calculations were cross-checked against DuckDB SQL; and the final test suite was rerun as an independent automated validation.
- **Where human judgment was necessary:** Human business judgment is required to approve operational changes such as closing/consolidating stores, reintroducing delivery fees, setting minimum-basket thresholds, and determining whether to accept causal and time-window limitations.
- **Repository provenance limit:** This report records only assistance used for the current submission audit. It does not claim or infer prior AI usage by authors, because prior-session provenance is not available in the repository.
