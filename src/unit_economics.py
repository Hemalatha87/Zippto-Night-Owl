"""Unit economics computation and reconciliation module for Zippto Night Owl.

Computes order-level, city-level, hourly, and day/night contribution margins
grounded in ``data/raw/cost_sheet.json`` and ``data/raw/cost_rider_by_hour.csv``
via DuckDB, saving reproducible tables to ``data/processed/``.

Usage:
    .venv\\Scripts\\python.exe -m src.unit_economics
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb

from src.analysis import DUCKDB_PATH, PROCESSED_DATA_DIR, build_duckdb


def compute_and_save_unit_economics(
    db_path: Path = DUCKDB_PATH,
    out_dir: Path = PROCESSED_DATA_DIR,
) -> dict[str, Any]:
    """Generate unit economics summary CSVs and JSON reconciliation."""
    con = build_duckdb(db_path=db_path) if not db_path.exists() else duckdb.connect(str(db_path))
    try:
        # 1. City x Day/Night summary (post-launch) with proper fixed cost spine
        city_dn = con.execute(
            """
            WITH ord AS (
                SELECT
                    city,
                    day_night,
                    COUNT(*) AS delivered_orders,
                    SUM(gmv) AS gross_gmv,
                    SUM(discount) AS total_discount,
                    SUM(delivery_fee) AS total_delivery_fee,
                    SUM(refund_amount) AS total_refund_amount,
                    SUM(net_gmv) AS net_gmv,
                    SUM(net_revenue) AS net_revenue,
                    SUM(rider_cost) AS rider_cost,
                    SUM(packaging_cost) AS packaging_cost
                FROM order_unit_economics
                WHERE is_post_launch = TRUE
                GROUP BY city, day_night
            ),
            fc AS (
                SELECT
                    city,
                    'night' AS day_night,
                    COUNT(*) AS store_nights,
                    COUNT(*) * (SELECT night_store_cost_per_store_per_night_inr FROM cost_params LIMIT 1) AS fixed_night_store_cost
                FROM post_launch_night_store_spine
                GROUP BY city
            )
            SELECT
                ord.city,
                ord.day_night,
                ord.delivered_orders,
                ROUND(ord.gross_gmv, 2) AS gross_gmv,
                ROUND(ord.total_discount, 2) AS total_discount,
                ROUND(ord.total_delivery_fee, 2) AS total_delivery_fee,
                ROUND(ord.total_refund_amount, 2) AS total_refund_amount,
                ROUND(ord.net_gmv, 2) AS net_gmv,
                ROUND(ord.net_revenue, 2) AS net_revenue,
                ROUND(ord.rider_cost, 2) AS rider_cost,
                ROUND(ord.packaging_cost, 2) AS packaging_cost,
                ROUND(COALESCE(fc.fixed_night_store_cost, 0.0), 2) AS fixed_night_store_cost,
                COALESCE(fc.store_nights, 0) AS store_nights,
                ROUND(
                    ord.net_revenue - ord.rider_cost - ord.packaging_cost - COALESCE(fc.fixed_night_store_cost, 0.0),
                    2
                ) AS contribution_margin,
                ROUND(ord.net_revenue / ord.delivered_orders, 2) AS net_revenue_per_order,
                ROUND(ord.rider_cost / ord.delivered_orders, 2) AS rider_cost_per_order,
                ROUND(ord.packaging_cost / ord.delivered_orders, 2) AS packaging_cost_per_order,
                ROUND(COALESCE(fc.fixed_night_store_cost, 0.0) / ord.delivered_orders, 2) AS fixed_cost_per_order,
                ROUND(
                    (ord.net_revenue - ord.rider_cost - ord.packaging_cost - COALESCE(fc.fixed_night_store_cost, 0.0))
                    / ord.delivered_orders,
                    2
                ) AS contribution_margin_per_order
            FROM ord
            LEFT JOIN fc ON ord.city = fc.city AND ord.day_night = fc.day_night
            ORDER BY ord.city, ord.day_night DESC
            """
        ).fetchdf()
        city_dn.to_csv(out_dir / "unit_economics_city_day_night.csv", index=False)

        # 2. Hourly unit economics (post-launch)
        hourly = con.execute(
            """
            SELECT
                hour,
                day_night,
                COUNT(*) AS delivered_orders,
                ROUND(AVG(gmv), 2) AS avg_gmv,
                ROUND(AVG(net_revenue), 2) AS avg_net_revenue,
                ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
                ROUND(AVG(packaging_cost), 2) AS avg_packaging_cost,
                ROUND(AVG(allocated_night_store_cost), 2) AS avg_fixed_night_cost,
                ROUND(AVG(contribution_margin), 2) AS avg_contribution_margin,
                ROUND(SUM(contribution_margin), 2) AS total_contribution_margin
            FROM order_unit_economics
            WHERE is_post_launch = TRUE
            GROUP BY hour, day_night
            ORDER BY hour
            """
        ).fetchdf()
        hourly.to_csv(out_dir / "unit_economics_hourly.csv", index=False)

        # 3. Night-enabled vs day-only breakdown for post-launch night orders
        store_type_night = con.execute(
            """
            SELECT
                night_enabled,
                COUNT(*) AS night_orders,
                ROUND(SUM(gmv), 2) AS gross_gmv,
                ROUND(SUM(net_revenue), 2) AS net_revenue,
                ROUND(SUM(rider_cost), 2) AS rider_cost,
                ROUND(SUM(packaging_cost), 2) AS packaging_cost,
                ROUND(SUM(allocated_night_store_cost), 2) AS allocated_night_store_cost,
                ROUND(SUM(contribution_margin), 2) AS contribution_margin,
                ROUND(AVG(contribution_margin), 2) AS contribution_margin_per_order
            FROM order_unit_economics
            WHERE is_post_launch = TRUE AND is_night = TRUE
            GROUP BY night_enabled
            ORDER BY night_enabled DESC
            """
        ).fetchdf()
        store_type_night.to_csv(out_dir / "unit_economics_night_by_store_type.csv", index=False)

        # 4. Weekly margin trend (all 16 weeks)
        weekly = con.execute(
            """
            SELECT
                week_number,
                CASE WHEN is_post_launch THEN 'post_launch' ELSE 'pre_launch' END AS period,
                day_night,
                COUNT(*) AS delivered_orders,
                ROUND(SUM(gmv), 2) AS gross_gmv,
                ROUND(SUM(net_revenue), 2) AS net_revenue,
                ROUND(SUM(contribution_margin), 2) AS contribution_margin,
                ROUND(AVG(contribution_margin), 2) AS contribution_margin_per_order
            FROM order_unit_economics
            GROUP BY week_number, CASE WHEN is_post_launch THEN 'post_launch' ELSE 'pre_launch' END, day_night
            ORDER BY week_number, day_night DESC
            """
        ).fetchdf()
        weekly.to_csv(out_dir / "unit_economics_weekly.csv", index=False)

        # 5. Export post-launch night sensitivity (break-even AOV & orders/store-night)
        totals = con.execute(
            """
            SELECT
                COUNT(*) AS night_orders,
                SUM(net_revenue) AS total_net_revenue,
                SUM(rider_cost) AS total_rider_cost,
                SUM(packaging_cost) AS total_packaging_cost,
                SUM(gmv) AS total_gmv,
                SUM(discount) AS total_discount,
                SUM(delivery_fee) AS total_delivery_fee
            FROM order_unit_economics
            WHERE is_post_launch = TRUE AND is_night = TRUE
            """
        ).fetchone()
        total_fixed = float(
            con.execute(
                "SELECT COUNT(*) * (SELECT night_store_cost_per_store_per_night_inr FROM cost_params LIMIT 1) "
                "FROM post_launch_night_store_spine"
            ).fetchone()[0]
        )

        cm_total = float(totals[1]) - float(totals[2]) - float(totals[3]) - total_fixed
        cm_before_fixed = float(totals[1]) - float(totals[2]) - float(totals[3])
        summary = {
            "post_launch_night_orders": int(totals[0]),
            "total_gmv": round(float(totals[4]), 2),
            "total_discount": round(float(totals[5]), 2),
            "total_delivery_fee": round(float(totals[6]), 2),
            "total_net_revenue": round(float(totals[1]), 2),
            "total_rider_cost": round(float(totals[2]), 2),
            "total_packaging_cost": round(float(totals[3]), 2),
            "total_fixed_night_store_cost": round(total_fixed, 2),
            "contribution_margin_before_fixed_cost": round(cm_before_fixed, 2),
            "contribution_margin_after_fixed_cost": round(cm_total, 2),
            "cm_per_order_before_fixed": round(cm_before_fixed / totals[0], 2),
            "cm_per_order_after_fixed": round(cm_total / totals[0], 2),
            "city_day_night_rows": len(city_dn),
            "hourly_rows": len(hourly),
        }
        (out_dir / "unit_economics_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return {
            "summary": summary,
            "city_day_night": city_dn,
            "hourly": hourly,
            "store_type_night": store_type_night,
            "weekly": weekly,
        }
    finally:
        con.close()


def main() -> None:
    out = compute_and_save_unit_economics()
    print("Unit economics complete:")
    print(json.dumps(out["summary"], indent=2))
    print("\n--- Post-Launch Night Orders by Store Type ---")
    print(out["store_type_night"].to_string(index=False))


if __name__ == "__main__":
    main()
