# Experiment Report — Zippto Night Owl (`free_delivery` vs `control`)

> **Generated:** `2026-12-26T20:53:30.831299+05:30`
> **Design:** Customer-level Intent-to-Treat (ITT), all 42,000 assigned customers including zero-order users  
> **SQL Source:** `sql/experiment.sql`  
> **Analysis Module:** `src/experiment.py`

---

## 1. Randomization & Integrity Checks

| Check | Result | Detail |
| --- | --- | --- |
| Assigned Users | `42,000` | `free_delivery = 21,098`, `control = 20,902` |
| Sample Ratio Mismatch (SRM, 50/50) | `PASS` | `χ² = 0.9147`, `p = 0.338879` |
| City Balance Check | `PASS` | `χ² = 2.4062`, `p = 0.492489` |

---

## 2. Intent-to-Treat (ITT) Results Table

| Metric | free_delivery | control | Abs Lift | Change vs Control | 95% CI | p-value | Sig (α=0.05) |
| --- | ---: | ---: | ---: | --- | --- | ---: | --- |
| `night_orders_per_user` | `0.746706` | `0.650129` | `+0.096577` | `+14.86%` | `[0.06696, 0.126193]` | `1.66e-10` | Yes |
| `night_conversion_rate_pct` | `21.5281` | `21.175` | `+0.3531` | `+0.35 pp (+1.67% rel)` | `[-0.4307, 1.1369]` | `0.377279` | No |
| `night_gmv_per_user_inr` | `355.085468` | `308.514068` | `+46.5714` | `+15.10%` | `[32.030561, 61.112239]` | `3.47e-10` | Yes |
| `night_net_revenue_per_user_inr` | `76.356933` | `82.556836` | `-6.199903` | `-7.51%` | `[-9.669355, -2.73045]` | `4.61e-04` | Yes |
| `night_contribution_before_fixed_per_user_inr` | `27.821053` | `40.29844` | `-12.477387` | `-30.96%` | `[-14.155448, -10.799325]` | `5.50e-48` | Yes |
| `night_allocated_fixed_cost_per_user_inr` | `52.397883` | `45.704214` | `+6.693669` | `+14.65%` | `[4.476634, 8.910703]` | `3.29e-09` | Yes |
| `night_contribution_after_fixed_per_user_inr` | `-24.576829` | `-5.405774` | `-19.171055` | `4.55× control loss (deeper loss)` | `[-20.499974, -17.842137]` | `4.88e-174` | Yes |
| `placebo_pre_launch_night_orders_per_user` | `0.0` | `0.0` | `+0.0` | `N/A (all zeros)` | `[0.0, 0.0]` | `N/A (all 0)` | No |

*All post-launch night metrics cover `2026-09-28 00:00 IST` through `2026-11-22 23:59 IST` across all `42,000` assigned customers (including zero-order customers). Because both groups share the same 16 night-enabled stores, **`night_contribution_before_fixed_per_user_inr` is the primary incremental profitability metric**; `night_contribution_after_fixed_per_user_inr` is shown separately as a fully loaded allocation view.*

---

## 3. Order-Level Unit Economics by Experiment Group

| experiment_group | night_orders | avg_gmv | avg_delivery_fee | avg_discount | avg_net_revenue | avg_cm_before_fixed | avg_allocated_fixed_cost | avg_cm_after_fixed | total_cm_before_fixed | total_allocated_fixed_cost | total_cm_after_fixed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| free_delivery | 15754 | 475.54 | 0.0 | 10.73 | 102.26 | 37.26 | 70.17 | -32.91 | 586968.58 | 1105490.53 | -518521.94 |
| control | 13589 | 474.54 | 25.0 | 10.97 | 126.99 | 61.99 | 70.3 | -8.31 | 842317.99 | 955309.47 | -112991.48 |

---

## 4. Weekly Novelty / Sustained-Effect Analysis

### Methodology

- Each week covers the complete 7-day window shown below within the post-launch period `2026-09-28` through `2026-11-22`.
- The denominator is all assigned users in the respective experiment group in each week: `free_delivery = 21,098` and `control = 20,902`.
- Weekly frequency, conversion, and variable contribution use zeroes for assigned users with no night order that week.
- AOV is calculated from actual night orders only: total night-order GMV divided by night-order count.
- Welch 95% confidence intervals and p-values are used for continuous customer-level metrics and AOV; an unpooled two-proportion 95% CI and z-test are used for weekly conversion.
- These are descriptive trend checks plus weekly inferential tests. Multiple comparisons are not multiplicity-adjusted, so isolated significant weeks should not be interpreted as proof of a sustained or time-varying effect.
- Weeks 9–16 are complete weeks. No final partial observation week is included.
- Independent SQL/Python cross-check: `PASS` (maximum absolute difference: `4.806e-05`).

### Weekly ITT Table

| Week | Assigned T | Assigned C | Orders/User T | Orders/User C | Diff | p | Conversion T | Conversion C | Diff | AOV T ₹ | AOV C ₹ | CM/User T ₹ | CM/User C ₹ | CM Diff ₹ | CM p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `W9 (2026-09-28–2026-10-04)` | `21,098` | `20,902` | `0.1084` | `0.0794` | `+0.0290` | `5.61e-17` | `8.57%` | `6.61%` | `+1.96 pp` | `472.90` | `463.49` | `₹+3.97` | `₹+4.74` | `₹-0.77` | `5.58e-04` |
| `W10 (2026-10-05–2026-10-11)` | `21,098` | `20,902` | `0.1003` | `0.0789` | `+0.0214` | `1.31e-10` | `8.14%` | `6.75%` | `+1.40 pp` | `479.88` | `481.89` | `₹+3.84` | `₹+5.01` | `₹-1.18` | `1.32e-07` |
| `W11 (2026-10-12–2026-10-18)` | `21,098` | `20,902` | `0.0954` | `0.0851` | `+0.0103` | `2.33e-03` | `7.67%` | `7.09%` | `+0.58 pp` | `472.81` | `475.05` | `₹+3.51` | `₹+5.26` | `₹-1.76` | `1.35e-15` |
| `W12 (2026-10-19–2026-10-25)` | `21,098` | `20,902` | `0.0904` | `0.0790` | `+0.0114` | `3.79e-04` | `7.48%` | `6.75%` | `+0.74 pp` | `475.26` | `472.08` | `₹+3.37` | `₹+4.87` | `₹-1.50` | `1.93e-12` |
| `W13 (2026-10-26–2026-11-01)` | `21,098` | `20,902` | `0.0883` | `0.0801` | `+0.0082` | `1.12e-02` | `7.31%` | `6.78%` | `+0.53 pp` | `476.59` | `474.59` | `₹+3.31` | `₹+4.96` | `₹-1.65` | `3.20e-14` |
| `W14 (2026-11-02–2026-11-08)` | `21,098` | `20,902` | `0.0917` | `0.0815` | `+0.0102` | `1.75e-03` | `7.54%` | `6.89%` | `+0.65 pp` | `478.64` | `476.86` | `₹+3.47` | `₹+5.10` | `₹-1.63` | `1.39e-13` |
| `W15 (2026-11-09–2026-11-15)` | `21,098` | `20,902` | `0.0880` | `0.0819` | `+0.0061` | `6.20e-02` | `7.19%` | `6.77%` | `+0.42 pp` | `472.20` | `473.59` | `₹+3.22` | `₹+5.05` | `₹-1.83` | `2.33e-17` |
| `W16 (2026-11-16–2026-11-22)` | `21,098` | `20,902` | `0.0842` | `0.0843` | `-0.0000` | `9.94e-01` | `6.92%` | `7.17%` | `-0.24 pp` | `476.13` | `478.51` | `₹+3.14` | `₹+5.31` | `₹-2.17` | `1.55e-23` |

### Weekly Confidence Intervals and p-values

| Week | Orders/User Difference 95% CI | p | Conversion Difference 95% CI | p | AOV Difference 95% CI | p | Variable CM/User Difference 95% CI | p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `W9` | `+0.0290 [+0.0222, +0.0358]` | `5.61e-17` | `+1.96 pp [+1.46, +2.47]` | `3.22e-14` | `₹+9.41 [₹-4.74, ₹+23.56]` | `1.92e-01` | `₹-0.77 [₹-1.20, ₹-0.33]` | `5.58e-04` |
| `W10` | `+0.0214 [+0.0149, +0.0280]` | `1.31e-10` | `+1.40 pp [+0.90, +1.90]` | `4.95e-08` | `₹-2.01 [₹-16.70, ₹+12.68]` | `7.89e-01` | `₹-1.18 [₹-1.61, ₹-0.74]` | `1.32e-07` |
| `W11` | `+0.0103 [+0.0037, +0.0169]` | `2.33e-03` | `+0.58 pp [+0.08, +1.08]` | `2.22e-02` | `₹-2.24 [₹-16.39, ₹+11.90]` | `7.56e-01` | `₹-1.76 [₹-2.19, ₹-1.33]` | `1.35e-15` |
| `W12` | `+0.0114 [+0.0051, +0.0177]` | `3.79e-04` | `+0.74 pp [+0.25, +1.23]` | `3.25e-03` | `₹+3.18 [₹-11.48, ₹+17.84]` | `6.70e-01` | `₹-1.50 [₹-1.92, ₹-1.08]` | `1.93e-12` |
| `W13` | `+0.0082 [+0.0019, +0.0145]` | `1.12e-02` | `+0.53 pp [+0.04, +1.02]` | `3.41e-02` | `₹+2.00 [₹-13.21, ₹+17.20]` | `7.97e-01` | `₹-1.65 [₹-2.08, ₹-1.22]` | `3.20e-14` |
| `W14` | `+0.0102 [+0.0038, +0.0166]` | `1.75e-03` | `+0.65 pp [+0.16, +1.15]` | `9.86e-03` | `₹+1.78 [₹-13.12, ₹+16.68]` | `8.15e-01` | `₹-1.63 [₹-2.06, ₹-1.20]` | `1.39e-13` |
| `W15` | `+0.0061 [-0.0003, +0.0125]` | `6.20e-02` | `+0.42 pp [-0.07, +0.91]` | `9.08e-02` | `₹-1.39 [₹-16.14, ₹+13.36]` | `8.53e-01` | `₹-1.83 [₹-2.25, ₹-1.41]` | `2.33e-17` |
| `W16` | `-0.0000 [-0.0063, +0.0063]` | `9.94e-01` | `-0.24 pp [-0.73, +0.25]` | `3.33e-01` | `₹-2.37 [₹-17.36, ₹+12.61]` | `7.56e-01` | `₹-2.17 [₹-2.59, ₹-1.74]` | `1.55e-23` |

### Interpretation

- Weekly order-frequency difference trend: **mixed/inconclusive** across Weeks 9–16; statistically significant order-frequency weeks: `[9, 10, 11, 12, 13, 14]`.
- Variable-contribution difference trend: **sustained negative** across Weeks 9–16; statistically significant negative contribution weeks: `[9, 10, 11, 12, 13, 14, 15, 16]`.
- Weekly conversion differences are statistically significant in weeks: `[9, 10, 11, 12, 13, 14]`; the remaining weeks are inconclusive or consistent with no conversion uplift.
- This result is a descriptive weekly novelty analysis, not proof of a separate time-varying causal effect. Sustained significance requires consistent direction, adequate intervals, and correction for repeated weekly testing.

---

## 5. Corrected Interpretation & Financial Audit

- **Night orders per user:** **`+0.0966` (`+14.86%`)** — **statistically significant** (`p = 1.66e-10`).
- **GMV per user:** **`₹+46.57` (`+15.10%`)** — **statistically significant** (`p = 3.47e-10`).
- **Conversion rate (≥1 night order):** **`+0.35 percentage points`** (`21.53%` vs `21.18%`, `p = 0.3773`) — **NOT statistically significant**. The order lift came from higher repeat frequency among existing night buyers rather than new customer acquisition.
- **Net revenue per user:** **`₹-6.20` (`-7.51%`)** — **statistically significant negative impact** (`p = 4.61e-04`). Waiving the delivery fee reduced net revenue even though GMV rose by `+15.10%`.
- **Variable contribution per user (BEFORE fixed night-store costs — primary incremental metric):** **`₹-12.48` (`-30.96%`)** (`₹27.82` vs `₹40.30`, 95% CI `[₹-14.16, ₹-10.80]`, `p = 5.50e-48`) — **statistically significant negative impact**. Even before fixed store costs, `free_delivery` destroys incremental contribution because each additional order loses the `₹25` delivery fee while incurring `₹58` rider cost and `₹7` packaging cost.
- **Fully loaded contribution per user (AFTER allocated fixed night-store costs):** **`₹-19.17` (`4.55× control loss (deeper loss)`)** (`−₹24.58` vs `−₹5.41`, `p = 4.88e-174`). **Important:** This is a **larger loss relative to control**, *not* a positive lift.

### Why Shared Fixed Costs Must Not Be Treated as Incremental Treatment Cost
Both `free_delivery` and `control` customers were fulfilled out of the **exact same 16 night-enabled stores** (`₹2,060,800.00` total fixed cost pool across 896 store-nights). Allocating `₹2,300 / store_night_orders` to every order mechanically assigns **`₹+6.69/user` more fixed cost** (`₹52.40` vs `₹45.70`) to the `free_delivery` arm simply because it placed more orders. That allocated fixed-cost difference is an accounting redistribution of a **shared sunk cost**, not an extra cash expense triggered by the treatment.

**Commercial verdict:** Blanket free night delivery is **economically destructive on *both* views** — it significantly reduces **variable contribution per user by `₹12.48` (`-30.96%`)** even when fixed store costs are excluded.

---

## 6. Limitations & Causal Scope

- Results reflect an 8-week post-launch window (`2026-09-28` to `2026-11-22 IST`) and customer-level ITT estimates across `42,000` assigned users.
- Rider cost (`₹58/order` during `00:00–04:00 IST`) and fixed night-store cost (`₹2,300/store/night`) come from `cost_sheet.json` and `cost_rider_by_hour.csv` rather than real-time marginal dispatch payouts.
- Cannot directly extrapolate long-term retention, competitive responses, or city-expansion economics beyond the observed 4 cities and 8-week window.
- Potential cannibalization of daytime orders should be monitored before testing targeted fee-waiver thresholds.
