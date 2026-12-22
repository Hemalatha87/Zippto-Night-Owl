# Experiment Report — Zippto Night Owl (`free_delivery` vs `control`)

> **Generated:** `2026-12-22T10:40:35.059772+05:30`  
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

## 4. Corrected Interpretation & Financial Audit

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

## 5. Limitations & Causal Scope

- Results reflect an 8-week post-launch window (`2026-09-28` to `2026-11-22 IST`) and customer-level ITT estimates across `42,000` assigned users.
- Rider cost (`₹58/order` during `00:00–04:00 IST`) and fixed night-store cost (`₹2,300/store/night`) come from `cost_sheet.json` and `cost_rider_by_hour.csv` rather than real-time marginal dispatch payouts.
- Cannot directly extrapolate long-term retention, competitive responses, or city-expansion economics beyond the observed 4 cities and 8-week window.
- Potential cannibalization of daytime orders should be monitored before testing targeted fee-waiver thresholds.
