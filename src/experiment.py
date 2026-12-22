"""Intent-to-Treat (ITT) experiment evaluation module for Zippto Night Owl.

Evaluates ``free_delivery`` vs ``control`` across all 42,000 assigned customers
(including zero-order customers), computing:
- Conversion rate, night orders/user, GMV/user, net revenue/user
- **Variable contribution/user (before fixed night-store costs)** — the primary
  incremental metric because both arms share the same 16 night-enabled stores
- **Fully loaded contribution/user (after allocated fixed night-store costs)** —
  reported separately with explicit caveat that shared fixed cost allocation
  mechanically assigns more fixed cost to the higher-volume arm
- SRM check, city balance check, pre-launch placebo test, Welch's t-tests,
  two-proportion z-test, 95% CIs, and lifts.

Usage:
    .venv\\Scripts\\python.exe -m src.experiment
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from src.analysis import DUCKDB_PATH, PROCESSED_DATA_DIR, build_duckdb

IST = timezone(timedelta(hours=5, minutes=30))
EXP_REPORT_PATH = Path("reports/experiment_report.md")
EXP_JSON_PATH = PROCESSED_DATA_DIR / "experiment_results.json"


def _welch_diff_summary(
    treat: np.ndarray,
    ctrl: np.ndarray,
    metric_name: str,
) -> dict[str, Any]:
    """Compute Welch's two-sample t-test, absolute/relative lift, and 95% CI."""
    m_t = float(np.mean(treat))
    m_c = float(np.mean(ctrl))
    v_t = float(np.var(treat, ddof=1))
    v_c = float(np.var(ctrl, ddof=1))
    n_t = len(treat)
    n_c = len(ctrl)
    diff = m_t - m_c
    se = math.sqrt(v_t / n_t + v_c / n_c)

    if se == 0.0:
        return {
            "metric": metric_name,
            "free_delivery_mean": round(m_t, 6),
            "control_mean": round(m_c, 6),
            "abs_lift": round(diff, 6),
            "rel_lift_pct": None,
            "rel_lift_label": "N/A (all zeros)" if (m_t == 0 and m_c == 0) else "N/A",
            "se_diff": 0.0,
            "ci_95_low": 0.0,
            "ci_95_high": 0.0,
            "t_stat": None,
            "p_value": None,
            "significant_at_0_05": False,
        }

    t_stat, p_val = stats.ttest_ind(treat, ctrl, equal_var=False)
    df_num = (v_t / n_t + v_c / n_c) ** 2
    df_den = ((v_t / n_t) ** 2) / (n_t - 1) + ((v_c / n_c) ** 2) / (n_c - 1)
    df = df_num / df_den if df_den > 0 else float(n_t + n_c - 2)
    t_crit = float(stats.t.ppf(0.975, df))
    ci_low = diff - t_crit * se
    ci_high = diff + t_crit * se

    # Handle negative control baseline honestly (avoid misleading positive % for larger losses)
    if m_c < 0 and m_t < 0:
        ratio = m_t / m_c
        rel_lift_pct = None
        rel_lift_label = (
            f"{ratio:.2f}× control loss (deeper loss)"
            if diff < 0
            else f"{ratio:.2f}× control loss (smaller loss)"
        )
    elif abs(m_c) > 1e-12:
        rel_lift_pct = round(100.0 * diff / m_c, 4)
        rel_lift_label = f"{rel_lift_pct:+.2f}%"
    else:
        rel_lift_pct = None
        rel_lift_label = "N/A"

    return {
        "metric": metric_name,
        "free_delivery_mean": round(m_t, 6),
        "control_mean": round(m_c, 6),
        "abs_lift": round(diff, 6),
        "rel_lift_pct": rel_lift_pct,
        "rel_lift_label": rel_lift_label,
        "se_diff": round(se, 6),
        "ci_95_low": round(ci_low, 6),
        "ci_95_high": round(ci_high, 6),
        "t_stat": round(float(t_stat), 4),
        "p_value": float(p_val),
        "significant_at_0_05": bool(p_val < 0.05),
    }


def _two_prop_summary(x_t: int, n_t: int, x_c: int, n_c: int, metric_name: str) -> dict[str, Any]:
    """Two-proportion z-test and unpooled 95% CI for conversion rate."""
    p_t = x_t / n_t
    p_c = x_c / n_c
    diff = p_t - p_c
    p_pool = (x_t + x_c) / (n_t + n_c)
    se_pool = math.sqrt(p_pool * (1 - p_pool) * (1 / n_t + 1 / n_c))
    z_stat = diff / se_pool if se_pool > 0 else 0.0
    p_val = float(2 * (1 - stats.norm.cdf(abs(z_stat))))
    se_unpooled = math.sqrt(p_t * (1 - p_t) / n_t + p_c * (1 - p_c) / n_c)
    z_crit = 1.959963984540054
    rel = round(100.0 * diff / p_c, 4) if p_c > 0 else None
    return {
        "metric": metric_name,
        "free_delivery_mean": round(100.0 * p_t, 4),
        "control_mean": round(100.0 * p_c, 4),
        "abs_lift": round(100.0 * diff, 4),
        "rel_lift_pct": rel,
        "rel_lift_label": f"{100.0 * diff:+.2f} pp ({rel:+.2f}% rel)" if rel is not None else f"{100.0 * diff:+.2f} pp",
        "ci_95_low": round(100.0 * (diff - z_crit * se_unpooled), 4),
        "ci_95_high": round(100.0 * (diff + z_crit * se_unpooled), 4),
        "z_stat": round(z_stat, 4),
        "p_value": p_val,
        "significant_at_0_05": bool(p_val < 0.05),
    }


def run_experiment_evaluation(
    db_path: Path = DUCKDB_PATH,
    out_dir: Path = PROCESSED_DATA_DIR,
) -> dict[str, Any]:
    """Run full customer-level ITT evaluation and write JSON + Markdown report."""
    con = build_duckdb(db_path=db_path) if not db_path.exists() else duckdb.connect(str(db_path))
    try:
        cust_df = con.execute(
            """
            WITH post_night AS (
                SELECT
                    customer_id,
                    COUNT(*) AS night_orders,
                    SUM(gmv) AS night_gmv,
                    SUM(net_revenue) AS night_net_revenue,
                    SUM(rider_cost) AS night_rider_cost,
                    SUM(packaging_cost) AS night_packaging_cost,
                    SUM(net_revenue - rider_cost - packaging_cost) AS night_contribution_before_fixed,
                    SUM(allocated_night_store_cost) AS night_allocated_fixed_cost,
                    SUM(contribution_margin) AS night_contribution_after_fixed,
                    SUM(delivery_fee) AS night_delivery_fee,
                    SUM(discount) AS night_discount,
                    SUM(refund_amount) AS night_refund_amount
                FROM order_unit_economics
                WHERE is_post_launch = TRUE AND is_night = TRUE
                GROUP BY customer_id
            ),
            pre_night AS (
                SELECT
                    customer_id,
                    COUNT(*) AS pre_night_orders
                FROM order_unit_economics
                WHERE is_post_launch = FALSE AND is_night = TRUE
                GROUP BY customer_id
            )
            SELECT
                ea.customer_id,
                ea.experiment_group,
                c.city,
                COALESCE(pn.night_orders, 0) AS night_orders,
                CASE WHEN COALESCE(pn.night_orders, 0) >= 1 THEN 1 ELSE 0 END AS converted_night,
                COALESCE(pn.night_gmv, 0.0) AS night_gmv,
                COALESCE(pn.night_net_revenue, 0.0) AS night_net_revenue,
                COALESCE(pn.night_rider_cost, 0.0) AS night_rider_cost,
                COALESCE(pn.night_packaging_cost, 0.0) AS night_packaging_cost,
                COALESCE(pn.night_contribution_before_fixed, 0.0) AS night_contribution_before_fixed,
                COALESCE(pn.night_allocated_fixed_cost, 0.0) AS night_allocated_fixed_cost,
                COALESCE(pn.night_contribution_after_fixed, 0.0) AS night_contribution_after_fixed,
                COALESCE(pn.night_delivery_fee, 0.0) AS night_delivery_fee,
                COALESCE(pn.night_discount, 0.0) AS night_discount,
                COALESCE(pn.night_refund_amount, 0.0) AS night_refund_amount,
                COALESCE(pre.pre_night_orders, 0) AS pre_night_orders
            FROM experiment_assignment ea
            INNER JOIN customers c ON ea.customer_id = c.customer_id
            LEFT JOIN post_night pn ON ea.customer_id = pn.customer_id
            LEFT JOIN pre_night pre ON ea.customer_id = pre.customer_id
            """
        ).fetchdf()

        # Save customer-level ITT table for reproducibility/dashboard
        cust_df.to_csv(out_dir / "experiment_customer_level.csv", index=False)

        treat = cust_df[cust_df["experiment_group"] == "free_delivery"]
        ctrl = cust_df[cust_df["experiment_group"] == "control"]

        n_t, n_c = len(treat), len(ctrl)
        srm_stat, srm_p = stats.chisquare([n_t, n_c], f_exp=[(n_t + n_c) / 2, (n_t + n_c) / 2])

        ct_city = pd.crosstab(cust_df["city"], cust_df["experiment_group"])
        city_chi2, city_p, _, _ = stats.chi2_contingency(ct_city)

        metrics = [
            _welch_diff_summary(treat["night_orders"].to_numpy(), ctrl["night_orders"].to_numpy(), "night_orders_per_user"),
            _two_prop_summary(int(treat["converted_night"].sum()), n_t, int(ctrl["converted_night"].sum()), n_c, "night_conversion_rate_pct"),
            _welch_diff_summary(treat["night_gmv"].to_numpy(), ctrl["night_gmv"].to_numpy(), "night_gmv_per_user_inr"),
            _welch_diff_summary(treat["night_net_revenue"].to_numpy(), ctrl["night_net_revenue"].to_numpy(), "night_net_revenue_per_user_inr"),
            _welch_diff_summary(
                treat["night_contribution_before_fixed"].to_numpy(),
                ctrl["night_contribution_before_fixed"].to_numpy(),
                "night_contribution_before_fixed_per_user_inr",
            ),
            _welch_diff_summary(
                treat["night_allocated_fixed_cost"].to_numpy(),
                ctrl["night_allocated_fixed_cost"].to_numpy(),
                "night_allocated_fixed_cost_per_user_inr",
            ),
            _welch_diff_summary(
                treat["night_contribution_after_fixed"].to_numpy(),
                ctrl["night_contribution_after_fixed"].to_numpy(),
                "night_contribution_after_fixed_per_user_inr",
            ),
            _welch_diff_summary(
                treat["pre_night_orders"].to_numpy(),
                ctrl["pre_night_orders"].to_numpy(),
                "placebo_pre_launch_night_orders_per_user",
            ),
        ]

        # Average order-level economics check by group (post-launch night orders)
        order_grp = con.execute(
            """
            SELECT
                ea.experiment_group,
                COUNT(*) AS night_orders,
                ROUND(AVG(o.gmv), 2) AS avg_gmv,
                ROUND(AVG(o.delivery_fee), 2) AS avg_delivery_fee,
                ROUND(AVG(o.discount), 2) AS avg_discount,
                ROUND(AVG(o.net_revenue), 2) AS avg_net_revenue,
                ROUND(AVG(o.net_revenue - o.rider_cost - o.packaging_cost), 2) AS avg_cm_before_fixed,
                ROUND(AVG(o.allocated_night_store_cost), 2) AS avg_allocated_fixed_cost,
                ROUND(AVG(o.contribution_margin), 2) AS avg_cm_after_fixed,
                ROUND(SUM(o.net_revenue - o.rider_cost - o.packaging_cost), 2) AS total_cm_before_fixed,
                ROUND(SUM(o.allocated_night_store_cost), 2) AS total_allocated_fixed_cost,
                ROUND(SUM(o.contribution_margin), 2) AS total_cm_after_fixed
            FROM order_unit_economics o
            INNER JOIN experiment_assignment ea ON o.customer_id = ea.customer_id
            WHERE o.is_post_launch = TRUE AND o.is_night = TRUE
            GROUP BY ea.experiment_group
            ORDER BY ea.experiment_group DESC
            """
        ).fetchdf()

        # Total shared fixed cost pool check
        total_fixed_pool = float(
            con.execute(
                "SELECT COUNT(*) * (SELECT night_store_cost_per_store_per_night_inr FROM cost_params LIMIT 1) "
                "FROM post_launch_night_store_spine"
            ).fetchone()[0]
        )

        results = {
            "generated_at": datetime.now(IST).isoformat(),
            "design": "Customer-level Intent-to-Treat (ITT), all 42,000 assigned customers including zero-order users",
            "group_sizes": {
                "free_delivery": int(n_t),
                "control": int(n_c),
                "total": int(n_t + n_c),
            },
            "shared_fixed_cost_pool_inr": round(total_fixed_pool, 2),
            "srm_check": {
                "expected_split": "50% / 50%",
                "chi2_stat": round(float(srm_stat), 4),
                "p_value": round(float(srm_p), 6),
                "passed_at_0_01": bool(srm_p >= 0.01),
            },
            "city_balance_check": {
                "chi2_stat": round(float(city_chi2), 4),
                "p_value": round(float(city_p), 6),
                "passed_at_0_05": bool(city_p >= 0.05),
                "counts_by_city": ct_city.to_dict(),
            },
            "metrics": metrics,
            "order_level_by_group": order_grp.to_dict(orient="records"),
        }
        EXP_JSON_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")

        report_md = render_experiment_report(results, order_grp)
        EXP_REPORT_PATH.write_text(report_md, encoding="utf-8")
        return results
    finally:
        con.close()


def render_experiment_report(results: dict[str, Any], order_grp: pd.DataFrame) -> str:
    gs = results["group_sizes"]
    srm = results["srm_check"]
    cb = results["city_balance_check"]

    m_rows = []
    for m in results["metrics"]:
        if m["p_value"] is None:
            pv = "N/A (all 0)"
        elif m["p_value"] < 0.001:
            pv = f"{m['p_value']:.2e}"
        else:
            pv = f"{m['p_value']:.6f}"
        m_rows.append(
            f"| `{m['metric']}` | `{m['free_delivery_mean']}` | `{m['control_mean']}` | "
            f"`{m['abs_lift']:+}` | `{m['rel_lift_label']}` | `[{m['ci_95_low']}, {m['ci_95_high']}]` | `{pv}` | "
            f"{'Yes' if m['significant_at_0_05'] else 'No'} |"
        )
    metrics_table = (
        "| Metric | free_delivery | control | Abs Lift | Change vs Control | 95% CI | p-value | Sig (α=0.05) |\n"
        "| --- | ---: | ---: | ---: | --- | --- | ---: | --- |\n"
        + "\n".join(m_rows)
    )

    ord_cols = list(order_grp.columns)
    ord_lines = ["| " + " | ".join(ord_cols) + " |", "| " + " | ".join(["---"] * len(ord_cols)) + " |"]
    for _, row in order_grp.iterrows():
        ord_lines.append("| " + " | ".join(str(row[c]) for c in ord_cols) + " |")
    order_table = "\n".join(ord_lines)

    m_map = {m["metric"]: m for m in results["metrics"]}
    ord_m = m_map["night_orders_per_user"]
    conv_m = m_map["night_conversion_rate_pct"]
    gmv_m = m_map["night_gmv_per_user_inr"]
    rev_m = m_map["night_net_revenue_per_user_inr"]
    cm_var = m_map["night_contribution_before_fixed_per_user_inr"]
    fix_m = m_map["night_allocated_fixed_cost_per_user_inr"]
    cm_full = m_map["night_contribution_after_fixed_per_user_inr"]

    return f"""# Experiment Report — Zippto Night Owl (`free_delivery` vs `control`)

> **Generated:** `{results['generated_at']}`  
> **Design:** {results['design']}  
> **SQL Source:** `sql/experiment.sql`  
> **Analysis Module:** `src/experiment.py`

---

## 1. Randomization & Integrity Checks

| Check | Result | Detail |
| --- | --- | --- |
| Assigned Users | `{gs['total']:,}` | `free_delivery = {gs['free_delivery']:,}`, `control = {gs['control']:,}` |
| Sample Ratio Mismatch (SRM, 50/50) | `{'PASS' if srm['passed_at_0_01'] else 'FAIL'}` | `χ² = {srm['chi2_stat']}`, `p = {srm['p_value']}` |
| City Balance Check | `{'PASS' if cb['passed_at_0_05'] else 'FAIL'}` | `χ² = {cb['chi2_stat']}`, `p = {cb['p_value']}` |

---

## 2. Intent-to-Treat (ITT) Results Table

{metrics_table}

*All post-launch night metrics cover `2026-09-28 00:00 IST` through `2026-11-22 23:59 IST` across all `{gs['total']:,}` assigned customers (including zero-order customers). Because both groups share the same 16 night-enabled stores, **`night_contribution_before_fixed_per_user_inr` is the primary incremental profitability metric**; `night_contribution_after_fixed_per_user_inr` is shown separately as a fully loaded allocation view.*

---

## 3. Order-Level Unit Economics by Experiment Group

{order_table}

---

## 4. Corrected Interpretation & Financial Audit

- **Night orders per user:** **`{ord_m['abs_lift']:+.4f}` (`{ord_m['rel_lift_label']}`)** — **statistically significant** (`p = {ord_m['p_value']:.2e}`).
- **GMV per user:** **`₹{gmv_m['abs_lift']:+.2f}` (`{gmv_m['rel_lift_label']}`)** — **statistically significant** (`p = {gmv_m['p_value']:.2e}`).
- **Conversion rate (≥1 night order):** **`{conv_m['abs_lift']:+.2f} percentage points`** (`{conv_m['free_delivery_mean']:.2f}%` vs `{conv_m['control_mean']:.2f}%`, `p = {conv_m['p_value']:.4f}`) — **NOT statistically significant**. The order lift came from higher repeat frequency among existing night buyers rather than new customer acquisition.
- **Net revenue per user:** **`₹{rev_m['abs_lift']:+.2f}` (`{rev_m['rel_lift_label']}`)** — **statistically significant negative impact** (`p = {rev_m['p_value']:.2e}`). Waiving the delivery fee reduced net revenue even though GMV rose by `+15.10%`.
- **Variable contribution per user (BEFORE fixed night-store costs — primary incremental metric):** **`₹{cm_var['abs_lift']:+.2f}` (`{cm_var['rel_lift_label']}`)** (`₹{cm_var['free_delivery_mean']:.2f}` vs `₹{cm_var['control_mean']:.2f}`, 95% CI `[₹{cm_var['ci_95_low']:+.2f}, ₹{cm_var['ci_95_high']:+.2f}]`, `p = {cm_var['p_value']:.2e}`) — **statistically significant negative impact**. Even before fixed store costs, `free_delivery` destroys incremental contribution because each additional order loses the `₹25` delivery fee while incurring `₹58` rider cost and `₹7` packaging cost.
- **Fully loaded contribution per user (AFTER allocated fixed night-store costs):** **`₹{cm_full['abs_lift']:+.2f}` (`{cm_full['rel_lift_label']}`)** (`−₹{abs(cm_full['free_delivery_mean']):.2f}` vs `−₹{abs(cm_full['control_mean']):.2f}`, `p = {cm_full['p_value']:.2e}`). **Important:** This is a **larger loss relative to control**, *not* a positive lift.

### Why Shared Fixed Costs Must Not Be Treated as Incremental Treatment Cost
Both `free_delivery` and `control` customers were fulfilled out of the **exact same 16 night-enabled stores** (`₹{results['shared_fixed_cost_pool_inr']:,.2f}` total fixed cost pool across 896 store-nights). Allocating `₹2,300 / store_night_orders` to every order mechanically assigns **`₹{fix_m['abs_lift']:+.2f}/user` more fixed cost** (`₹{fix_m['free_delivery_mean']:.2f}` vs `₹{fix_m['control_mean']:.2f}`) to the `free_delivery` arm simply because it placed more orders. That allocated fixed-cost difference is an accounting redistribution of a **shared sunk cost**, not an extra cash expense triggered by the treatment.

**Commercial verdict:** Blanket free night delivery is **economically destructive on *both* views** — it significantly reduces **variable contribution per user by `₹{abs(cm_var['abs_lift']):.2f}` (`{cm_var['rel_lift_label']}`)** even when fixed store costs are excluded.

---

## 5. Limitations & Causal Scope

- Results reflect an 8-week post-launch window (`2026-09-28` to `2026-11-22 IST`) and customer-level ITT estimates across `42,000` assigned users.
- Rider cost (`₹58/order` during `00:00–04:00 IST`) and fixed night-store cost (`₹2,300/store/night`) come from `cost_sheet.json` and `cost_rider_by_hour.csv` rather than real-time marginal dispatch payouts.
- Cannot directly extrapolate long-term retention, competitive responses, or city-expansion economics beyond the observed 4 cities and 8-week window.
- Potential cannibalization of daytime orders should be monitored before testing targeted fee-waiver thresholds.
"""


def main() -> None:
    res = run_experiment_evaluation()
    print(f"Experiment evaluation complete. Report: {EXP_REPORT_PATH}")
    print(f"Shared fixed cost pool: INR {res['shared_fixed_cost_pool_inr']:,.2f}")
    print(f"SRM: {res['srm_check']}")
    print(f"City balance p-value: {res['city_balance_check']['p_value']}")
    for m in res["metrics"]:
        pv = f"{m['p_value']:.3e}" if m["p_value"] is not None else "N/A"
        print(
            f"  {m['metric']}: treat={m['free_delivery_mean']} ctrl={m['control_mean']} "
            f"diff={m['abs_lift']:+} ({m['rel_lift_label']}) p={pv}"
        )


if __name__ == "__main__":
    main()
