# Executive CFO Memo — Zippto Night Owl

**To:** Chief Financial Officer, Zippto  
**From:** Data Analytics Team  
**Date:** December 22, 2026  
**Subject:** Are Late-Night Orders Making or Losing Money? — Financial Findings & Recommendation

---

## 1. Executive Decision Summary

**Bottom line: Night Owl is currently *losing money*, generating −₹6.32 lakh (−₹631,513.43) in contribution margin over its first 8 weeks (28 Sep – 22 Nov 2026), or −₹21.52 per night order.**

However, **variable unit economics are strongly positive (+₹48.71 per order before fixed night-store costs)**. The overall Night Owl loss and the experiment's value destruction have two distinct causes:
1. **Under-absorbed fixed night-store cost** (`₹2,300/store/night × 16 stores × 56 nights = ₹20.61 lakh`, or **`₹70.23/order`**), especially in **Hyderabad** (`−₹52.14/order`) and **Gurugram** (`−₹50.65/order`).
2. **The `free_delivery` experiment destroys incremental contribution:** waiving delivery fees lifted orders/user by **`+14.86%`** (`p = 1.66×10⁻¹⁰`) and GMV/user by **`+15.10%`** (`p = 3.47×10⁻¹⁰`), but **net revenue/user dropped `−7.51%`** (`p = 4.61×10⁻⁴`) and **variable contribution per assigned user (before fixed costs) fell `−₹12.48/user` (`−30.96%`, `₹27.82` vs `₹40.30`, `p = 5.50×10⁻⁴⁸`)**. On a fully loaded basis (after allocating the shared `₹20.61L` fixed cost pool), the gap appears even wider (**`−₹19.17/user`**, `−₹24.58` vs `−₹5.41`, **`4.55×` deeper loss**, `p = 4.88×10⁻¹⁷⁴`), but `₹6.69/user` of that gap is mechanical redistribution of shared fixed costs to the higher-volume arm rather than incremental cash expense.

**Recommendation:** **Discontinue blanket free night delivery immediately**, keep night operations focused on **Bengaluru & Mumbai** while restructuring store footprints or minimum order values in **Hyderabad & Gurugram**, and target ≥47 orders/store-night to break even on fixed costs (at current average variable margin of `₹48.71/order`, `₹2,300 / ₹48.71 ≈ 47.2` orders/store-night).

---

## 2. Night vs Day Unit Economics (Post-Launch: Weeks 9–16)

| Metric | Night (`00:00–04:00 IST`) | Day (All Other Hours) |
| --- | ---: | ---: |
| Delivered Orders | **29,343** (`16.89%`) | **144,383** (`83.11%`) |
| Average Order Value (GMV) | **₹475.08** | **₹575.30** |
| On-Time Delivery % | **80.31%** | **66.58%** |
| Refund Rate (GMV %) | **2.72%** | **1.81%** |
| Net Revenue / Order | ₹113.71 | ₹138.99 |
| Rider Cost / Order | −₹58.00 | −₹34.81 |
| Packaging Cost / Order | −₹7.00 | −₹7.00 |
| **Contribution Margin / Order (Before Fixed)** | **+₹48.71** | **+₹97.17** |
| Fixed Night Store Cost / Order (`896` store-nights) | −₹70.23 | ₹0.00 |
| **Contribution Margin / Order (After Fixed)** | **−₹21.52** | **+₹97.17** |
| **Total Contribution Margin (8 Weeks)** | **−₹631,513.43** | **+₹14,030,313.76** |

*Formula: Net Revenue = `22% × (GMV − discount) + delivery_fee` (`cost_sheet.json`); Rider cost by IST hour (`cost_rider_by_hour.csv`); Fixed cost = `₹2,300 × 16 night-enabled stores × 56 post-launch nights = ₹2,060,800.00` (all 896 store-nights active; 0 zero-order store-nights).*

---

## 3. City Performance Breakdown (Post-Launch Night Orders)

| City | Night Orders | Store-Nights | Avg Orders / Store-Night | Total Contribution Margin | Margin / Night Order |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Hyderabad** *(Worst)* | 5,061 | 224 | 22.6 | **−₹263,896.17** | **−₹52.14** |
| **Gurugram** | 5,239 | 224 | 23.4 | **−₹265,379.95** | **−₹50.65** |
| **Mumbai** | 8,973 | 224 | 40.1 | −₹84,421.58 | −₹9.41 |
| **Bengaluru** *(Nearest Break-Even)* | 10,070 | 224 | 45.0 | −₹17,815.72 | −₹1.77 |

All four cities currently lose money at night on a fully loaded basis, though **Bengaluru (`45.0` orders/store-night)** and **Mumbai (`40.1`)** are within striking distance of break-even (`~47` orders/store-night at current economics). **Hyderabad & Gurugram** account for **83.8%** (`−₹529,276.12` of `−₹631,513.43`) of total Night Owl losses.

---

## 4. Free-Delivery Experiment Verdict (`n = 42,000` ITT)

- **Randomization passed:** SRM `χ² = 0.9147` (`p = 0.339`); city balance `p = 0.492`.
- **Night orders/user:** `0.7467` (`free_delivery`) vs `0.6501` (`control`) → **`+14.86%` lift** (`p = 1.66×10⁻¹⁰`, statistically significant).
- **GMV/user:** `₹355.09` vs `₹308.51` → **`+15.10%` lift** (`p = 3.47×10⁻¹⁰`, statistically significant).
- **Conversion rate (≥1 night order):** `21.53%` vs `21.18%` → **`+0.35 percentage points`, NOT statistically significant** (`p = 0.377`). Lift came from repeat frequency, not new night customer acquisition.
- **Net revenue/user:** `₹76.36` vs `₹82.56` → **`−7.51%`** (`p = 4.61×10⁻⁴`, statistically significant negative impact).
- **Variable contribution/user (BEFORE fixed night-store costs — primary incremental metric):** `₹27.82` vs `₹40.30` → **`−₹12.48/user` (`−30.96%`, `p = 5.50×10⁻⁴⁸`)**, statistically significant negative impact.
- **Allocated shared fixed cost/user:** `₹52.40` vs `₹45.70` → **`+₹6.69/user` (`+14.65%`, `p = 3.29×10⁻⁹`)** — accounting redistribution of the shared `₹20.61L` store-night pool, *not* an incremental treatment cost.
- **Fully loaded contribution/user (AFTER allocated fixed costs):** `−₹24.58` vs `−₹5.41` → **`−₹19.17/user` (`4.55×` deeper loss relative to control, `p = 4.88×10⁻¹⁷⁴`)**, *not* a positive lift.

---

## 5. Recommended Next Steps

1. **End blanket free night delivery** (reintroduce the `₹25` delivery fee or test a higher minimum order threshold for fee waivers so each incremental order covers rider costs).
2. **Consolidate night store footprint in Hyderabad & Gurugram** from 4 stores per city to 2 high-density hubs (halving fixed cost from `₹5.15L` to `₹2.58L` per city immediately moves them toward profitability at existing demand).
3. **Lift night AOV (`₹475` vs `₹575` day)** via late-night bundles and snacks, reducing fixed cost % of basket.
4. **Investigate higher night refund rate (`2.72%` vs `1.81%` day)** to recapture margin leakage (`₹3.79 lakh` refunded GMV in 8 weeks).
5. **Re-run pricing experiment** with fee waivers tied to higher basket minimums (e.g., free delivery above `₹600`) to measure true contribution-positive lift.

---

## 6. Key Analytical Notes & Limitations

- All `29,343` post-launch delivered night orders were fulfilled by the `16` night-enabled stores (`0` delivered night orders at day-only stores and `0` pre-launch delivered night orders; raw rows flagged in Phase 1 in those slices were `REFUNDED` timestamps processed overnight).
- Analysis reflects an 8-week post-launch window; longer-term customer lifetime value (LTV) and daytime order cannibalization are outside the current dataset's observation window.
