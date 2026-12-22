# Business Analysis Report — Zippto Night Owl (Phase 3)

> **Generated:** `2026-12-22T10:35:07.959530+05:30`  
> **Database:** `data/processed/zippto_night_owl.duckdb`  
> **SQL Source:** `sql/business_questions.sql`  
> **Definitions (`data/raw/questions.md`):** Night = `00:00–04:00 IST`; Since launch = `>= 2026-09-28 00:00 IST`; Cleaned delivered orders only; Refunds linked via `base_order_id`.

## 1. Summary of All 12 Business Questions

### Q1. Delivered Orders After Cleaning (All 16 Weeks)

| delivered_orders |
| --- |
| 316981 |

### Q2. Net GMV by City Since Launch (Ranked)

| city_rank | city | delivered_orders | gross_gmv | refunded_gmv | net_gmv |
| --- | --- | --- | --- | --- | --- |
| 1 | Bengaluru | 58,749 | 32,768,928.70 | 645,156.96 | 32,123,771.74 |
| 2 | Mumbai | 53,326 | 29,750,190.00 | 586,162.51 | 29,164,027.49 |
| 3 | Gurugram | 31,009 | 17,351,666.92 | 334,294.26 | 17,017,372.66 |
| 4 | Hyderabad | 30,642 | 17,133,019.82 | 317,167.30 | 16,815,852.52 |

### Q3. Night Order Share Since Launch (%)

| total_orders_since_launch | night_orders | day_orders | night_order_share_pct |
| --- | --- | --- | --- |
| 173,726.00 | 29,343.00 | 144,383.00 | 16.89 |

### Q4. Average Order Value (GMV) — Night vs Day Since Launch

| day_night | delivered_orders | total_gmv | avg_order_value_gmv |
| --- | --- | --- | --- |
| night | 29,343 | 13,940,154.26 | 475.08 |
| day | 144,383 | 83,063,651.18 | 575.30 |

### Q5. On-Time Delivery % — Night vs Day Since Launch

| day_night | delivered_orders | on_time_orders | on_time_pct |
| --- | --- | --- | --- |
| night | 29,343 | 23,566.00 | 80.31 |
| day | 144,383 | 96,136.00 | 66.58 |

### Q6. Contribution Margin per Order — Night vs Day Since Launch

| day_night | delivered_orders | total_net_revenue | total_rider_cost | total_packaging_cost | total_night_store_fixed_cost | total_contribution_margin | net_revenue_per_order | rider_cost_per_order | packaging_cost_per_order | night_store_cost_per_order | contribution_margin_per_order |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| night | 29,343 | 3,336,581.57 | 1,701,894.00 | 205,401.00 | 2,060,800.00 | -631,513.43 | 113.71 | 58.00 | 7.0000 | 70.23 | -21.52 |
| day | 144,383 | 20,067,264.76 | 5,026,270.00 | 1,010,681.00 | 0.0000 | 14,030,313.76 | 138.99 | 34.81 | 7.0000 | 0.0000 | 97.17 |

### Q7. City Contribution Margin per Night Order (Worst First)

| city | night_orders | store_nights | total_net_revenue | total_rider_cost | total_packaging_cost | total_night_store_fixed_cost | total_contribution_margin | contribution_margin_per_night_order |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hyderabad | 5,061 | 224 | 580,268.83 | 293,538.00 | 35,427.00 | 515,200.00 | -263,896.17 | -52.14 |
| Gurugram | 5,239 | 224 | 590,355.05 | 303,862.00 | 36,673.00 | 515,200.00 | -265,379.95 | -50.65 |
| Mumbai | 8,973 | 224 | 1,014,023.42 | 520,434.00 | 62,811.00 | 515,200.00 | -84,421.58 | -9.4100 |
| Bengaluru | 10,070 | 224 | 1,151,934.28 | 584,060.00 | 70,490.00 | 515,200.00 | -17,815.72 | -1.7700 |

### Q8. Night Repeat Customer Rate Since Launch (%)

| night_customers | repeat_night_customers | night_repeat_rate_pct |
| --- | --- | --- |
| 8,968.00 | 7,687.00 | 85.72 |

### Q9. Refund Rate (Refunded GMV % of GMV) — Night vs Day Since Launch

| day_night | delivered_orders | refunded_orders | total_gmv | refunded_gmv | refund_rate_gmv_pct |
| --- | --- | --- | --- | --- | --- |
| night | 29,343 | 1,357.00 | 13,940,154.26 | 378,998.28 | 2.7188 |
| day | 144,383 | 4,320.00 | 83,063,651.18 | 1,503,782.75 | 1.8104 |

### Q10. Duplicate Order Rows Removed

| duplicate_rows_removed | notes |
| --- | --- |
| 3,702 | exact=1133, canonical=2569 |

### Q11. Raw Rows with UTC Timestamps

| raw_utc_timestamp_rows | notes |
| --- | --- |
| 102,224 | Raw legacy_pos ISO-8601 UTC rows ending in 'Z' converted to IST (+05:30) |

### Q12. Experiment: Night Orders per Assigned User & % Lift

| experiment_group | assigned_users | total_night_orders | night_orders_per_user | lift_vs_control_pct |
| --- | --- | --- | --- | --- |
| free_delivery | 21,098 | 15,754.00 | 0.7467 | 14.86 |
| control | 20,902 | 13,589.00 | 0.6501 | 0.0000 |

## 2. Exceptional Cases Investigated

- **Pre-launch night orders (`< 2026-09-28`, `00:00–04:00 IST`):** `0` delivered orders. Excluded from 'since launch' KPIs and do **not** incur post-launch fixed night-store cost.
- **Post-launch night orders at day-only stores (`night_enabled=False`):** `0` delivered orders (`0.00%` of post-launch night orders). Included in 'since launch' night order counts per `questions.md` hour definition, but **fixed ₹2,300/store-night cost is NOT allocated to day-only stores**.
- **Post-launch night-enabled store-night spine:** `896` store-nights (`16` stores × `56` nights = `₹2,060,800.00` total fixed cost; `0` zero-order store-nights).

## 3. Formulas & Denominators

- **Net GMV:** `SUM(gmv) - SUM(refund_amount)` (refunds joined via `base_order_id`, attributing late Week 17 refunds back to original order).
- **Net Revenue:** `0.22 × (gmv - discount) + delivery_fee` (`cost_sheet.json`).
- **Contribution Margin:** `net_revenue - rider_cost_by_ist_hour - 7.0 - allocated_night_store_cost`.
- **On-Time %:** `COUNT(delivered_minutes <= promised_minutes) / COUNT(delivered_orders) × 100`.
- **Night Repeat Rate:** `COUNT(customers with >= 2 post-launch night orders) / COUNT(customers with >= 1 post-launch night order) × 100`.
- **Refund Rate (GMV %):** `SUM(refund_amount) / SUM(gmv) × 100`.
