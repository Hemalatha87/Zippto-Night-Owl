"""Read-only data loader and filter engine for the Zippto Night Owl dashboard.

Reads exclusively from verified Phase 2/Phase 3 artifacts in ``data/processed/``
(DuckDB database, JSON summaries, and CSV extracts). Zero synthetic or dummy data.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

PROCESSED_DIR = Path("data/processed")
DUCKDB_PATH = PROCESSED_DIR / "zippto_night_owl.duckdb"
NIGHT_STORE_COST_INR = 2300.0


def load_json_artifacts(processed_dir: Path = PROCESSED_DIR) -> dict[str, Any]:
    """Load verified Phase 2 & Phase 3 JSON summary artifacts."""
    return {
        "dq": json.loads((processed_dir / "data_quality_summary.json").read_text(encoding="utf-8")),
        "bq": json.loads((processed_dir / "business_questions_results.json").read_text(encoding="utf-8")),
        "ue": json.loads((processed_dir / "unit_economics_summary.json").read_text(encoding="utf-8")),
        "exp": json.loads((processed_dir / "experiment_results.json").read_text(encoding="utf-8")),
    }


def load_orders_enriched(db_path: Path = DUCKDB_PATH) -> pd.DataFrame:
    """Load order-level unit economics joined with experiment group (read-only)."""
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        df = con.execute(
            """
            SELECT
                o.order_id,
                o.customer_id,
                o.store_id,
                o.night_enabled,
                o.city,
                o.order_date,
                o.hour,
                o.week_number,
                o.day_night,
                o.is_night,
                o.is_post_launch,
                o.gmv,
                o.discount,
                o.delivery_fee,
                o.refund_amount,
                o.net_gmv,
                o.net_revenue,
                o.rider_cost,
                o.packaging_cost,
                o.allocated_night_store_cost,
                o.contribution_margin,
                (o.net_revenue - o.rider_cost - o.packaging_cost) AS variable_contribution,
                o.is_on_time,
                ea.experiment_group
            FROM order_unit_economics o
            INNER JOIN experiment_assignment ea ON o.customer_id = ea.customer_id
            """
        ).fetchdf()
        df["order_date"] = pd.to_datetime(df["order_date"]).dt.date
        return df
    finally:
        con.close()


def load_store_night_spine(db_path: Path = DUCKDB_PATH) -> pd.DataFrame:
    """Load full post-launch night-enabled store-night spine (896 rows)."""
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        df = con.execute("SELECT store_id, city, order_date FROM post_launch_night_store_spine").fetchdf()
        df["order_date"] = pd.to_datetime(df["order_date"]).dt.date
        return df
    finally:
        con.close()


def filter_orders(
    df: pd.DataFrame,
    cities: list[str],
    week_range: tuple[int, int],
    day_night_options: list[str],
    exp_groups: list[str],
    post_launch_only: bool = True,
    date_range: tuple[date, date] | None = None,
) -> pd.DataFrame:
    """Apply interactive sidebar filters to the enriched orders DataFrame."""
    mask = (
        df["city"].isin(cities)
        & (df["week_number"] >= week_range[0])
        & (df["week_number"] <= week_range[1])
        & df["day_night"].isin(day_night_options)
        & df["experiment_group"].isin(exp_groups)
    )
    if date_range is not None:
        mask &= df["order_date"].between(date_range[0], date_range[1])
    if post_launch_only:
        mask &= df["is_post_launch"]
    return df.loc[mask].copy()


def compute_fixed_cost_for_filter(
    spine_df: pd.DataFrame,
    cities: list[str],
    week_range: tuple[int, int],
    day_night_options: list[str],
) -> tuple[float, int]:
    """Compute exact fixed night-store cost matching active city & week filters.

    Week 9 starts 2026-09-28; Week 16 ends 2026-11-22 (inclusive).
    """
    if "night" not in day_night_options:
        return 0.0, 0
    start_week = max(9, week_range[0])
    end_week = min(16, week_range[1])
    if start_week > end_week:
        return 0.0, 0

    from datetime import date, timedelta

    w1_start = date(2026, 8, 3)
    d_start = w1_start + timedelta(weeks=start_week - 1)
    d_end = w1_start + timedelta(weeks=end_week) - timedelta(days=1)

    sub = spine_df[
        spine_df["city"].isin(cities)
        & (spine_df["order_date"] >= d_start)
        & (spine_df["order_date"] <= d_end)
    ]
    store_nights = len(sub)
    return store_nights * NIGHT_STORE_COST_INR, store_nights


def calculate_executive_kpis(
    df: pd.DataFrame,
    fixed_cost_filtered: float,
    is_full_exp_group: bool,
) -> dict[str, float]:
    """Calculate the six executive overview KPIs from the already-filtered order frame."""
    total_orders = len(df)
    if total_orders == 0:
        return {
            "delivered_orders": 0,
            "gmv": 0.0,
            "aov": 0.0,
            "cm_per_order": 0.0,
            "repeat_rate": 0.0,
            "on_time_pct": 0.0,
        }

    night_df = df[df["is_night"]]
    day_df = df[~df["is_night"]]
    night_fixed = (
        fixed_cost_filtered
        if is_full_exp_group
        else float(night_df["allocated_night_store_cost"].sum())
    )
    night_variable_cm = float(night_df["variable_contribution"].sum())
    day_variable_cm = float(day_df["variable_contribution"].sum())
    total_cm = night_variable_cm - night_fixed + day_variable_cm

    customer_order_counts = df.groupby("customer_id").size()
    repeat_customers = int(customer_order_counts.ge(2).sum())
    customers_with_orders = int(customer_order_counts.ge(1).sum())

    return {
        "delivered_orders": total_orders,
        "gmv": float(df["gmv"].sum()),
        "aov": float(df["gmv"].mean()),
        "cm_per_order": total_cm / total_orders,
        "repeat_rate": (
            100.0 * repeat_customers / customers_with_orders
            if customers_with_orders
            else 0.0
        ),
        "on_time_pct": 100.0 * float(df["is_on_time"].mean()),
    }


def kpi_card_html(label: str, value: str, delta: str = "", tone: str = "violet") -> str:
    """Render a restrained KPI card."""
    badge = f'<span class="kpi-delta delta-{tone}">{delta}</span>' if delta else ""
    return (
        f'<div class="kpi-card">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'{badge}'
        f'</div>'
    )
