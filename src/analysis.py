"""DuckDB database builder and business-question runner for Zippto Night Owl.

Loads cleaned datasets from ``data/processed/`` plus cost reference tables from
``data/raw/``, executes all 12 SQL business questions defined in
``sql/business_questions.sql``, saves reproducible CSV/JSON query outputs in
``data/processed/``, and renders ``reports/business_analysis_report.md``.

Usage:
    .venv\\Scripts\\python.exe -m src.analysis
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

RAW_DATA_DIR = Path("data/raw")
PROCESSED_DATA_DIR = Path("data/processed")
SQL_SCHEMA_PATH = Path("sql/schema.sql")
SQL_BQ_PATH = Path("sql/business_questions.sql")
SQL_EXP_PATH = Path("sql/experiment.sql")
DUCKDB_PATH = PROCESSED_DATA_DIR / "zippto_night_owl.duckdb"
QUERY_RESULTS_JSON = PROCESSED_DATA_DIR / "business_questions_results.json"
BQ_REPORT_PATH = Path("reports/business_analysis_report.md")

IST = timezone(timedelta(hours=5, minutes=30))


def parse_named_queries(sql_path: Path) -> list[tuple[str, str]]:
    """Split a SQL file into ``(query_id, sql_text)`` pairs using ``-- QUERY_ID:`` markers."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"--\s*QUERY_ID:\s*([a-zA-Z0-9_]+)\s*\n")
    matches = list(pattern.finditer(text))
    queries: list[tuple[str, str]] = []
    for i, m in enumerate(matches):
        qid = m.group(1)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chunk = text[start:end].strip()
        # Trim trailing comment lines belonging to next query block
        lines = chunk.splitlines()
        while lines and (lines[-1].strip() == "" or lines[-1].strip().startswith("--")):
            lines.pop()
        sql_stmt = "\n".join(lines).strip().rstrip(";")
        if sql_stmt:
            queries.append((qid, sql_stmt))
    return queries


def build_duckdb(
    db_path: Path = DUCKDB_PATH,
    raw_dir: Path = RAW_DATA_DIR,
    processed_dir: Path = PROCESSED_DATA_DIR,
) -> duckdb.DuckDBPyConnection:
    """Create/refresh DuckDB database from cleaned Phase 2 CSVs and raw cost config."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))

    schema_sql = SQL_SCHEMA_PATH.read_text(encoding="utf-8")
    con.execute(schema_sql)

    cost_sheet = json.loads((raw_dir / "cost_sheet.json").read_text(encoding="utf-8"))
    con.execute("DELETE FROM cost_params")
    con.execute(
        "INSERT INTO cost_params VALUES (?, ?, ?)",
        [
            float(cost_sheet["gross_margin_on_goods"]),
            float(cost_sheet["packaging_cost_per_order"]),
            float(cost_sheet["night_store_cost_per_store_per_night_inr"]),
        ],
    )

    dq_summary = json.loads((processed_dir / "data_quality_summary.json").read_text(encoding="utf-8"))
    con.execute("DELETE FROM audit_metrics")
    con.executemany(
        "INSERT INTO audit_metrics VALUES (?, ?, ?)",
        [
            (
                "total_duplicate_rows_removed",
                int(dq_summary["deduplication"]["total_duplicate_rows_removed"]),
                f"exact={dq_summary['deduplication']['exact_duplicate_rows_removed']}, "
                f"canonical={dq_summary['deduplication']['canonical_duplicate_rows_removed']}",
            ),
            (
                "raw_utc_timestamp_rows",
                int(dq_summary["raw_source_system_counts"]["legacy_pos_utc"]),
                "Raw legacy_pos ISO-8601 UTC rows ending in 'Z' converted to IST (+05:30)",
            ),
            (
                "test_orders_removed",
                int(dq_summary["test_orders"]["test_orders_removed"]),
                "Unique is_test=True orders (C_TEST_QA) excluded after deduplication",
            ),
        ],
    )
    return con


def execute_business_questions(con: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    """Execute all 12 queries in ``sql/business_questions.sql`` and return DataFrames."""
    results: dict[str, pd.DataFrame] = {}
    for qid, sql_stmt in parse_named_queries(SQL_BQ_PATH):
        results[qid] = con.execute(sql_stmt).fetchdf()
    return results


def _df_to_md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in df.iterrows():
        vals = []
        for c in cols:
            v = row[c]
            if pd.isna(v):
                vals.append("")
            elif isinstance(v, float):
                vals.append(f"{v:,.4f}" if abs(v) < 10 else f"{v:,.2f}")
            elif isinstance(v, int):
                vals.append(f"{v:,}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def save_query_outputs(results: dict[str, pd.DataFrame], out_dir: Path = PROCESSED_DATA_DIR) -> None:
    """Persist each query result as JSON for reproducible downstream checks."""
    payload = {
        "generated_at": datetime.now(IST).isoformat(),
        "queries": {qid: df.to_dict(orient="records") for qid, df in results.items()},
    }
    (out_dir / QUERY_RESULTS_JSON.name).write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def render_business_analysis_report(
    results: dict[str, pd.DataFrame],
    exception_stats: dict[str, Any],
) -> str:
    """Render all 12 business questions and metric definitions to Markdown."""
    sections = [
        "# Business Analysis Report — Zippto Night Owl (Phase 3)",
        f"> **Generated:** `{datetime.now(IST).isoformat()}`  \n"
        "> **Database:** `data/processed/zippto_night_owl.duckdb`  \n"
        "> **SQL Source:** `sql/business_questions.sql`  \n"
        "> **Definitions (`data/raw/questions.md`):** Night = `00:00–04:00 IST`; Since launch = `>= 2026-09-28 00:00 IST`; Cleaned delivered orders only; Refunds linked via `base_order_id`.",
        "## 1. Summary of All 12 Business Questions",
    ]

    titles = {
        "q01_delivered_orders": "Q1. Delivered Orders After Cleaning (All 16 Weeks)",
        "q02_net_gmv_by_city": "Q2. Net GMV by City Since Launch (Ranked)",
        "q03_night_order_share": "Q3. Night Order Share Since Launch (%)",
        "q04_aov_night_vs_day": "Q4. Average Order Value (GMV) — Night vs Day Since Launch",
        "q05_on_time_pct_night_vs_day": "Q5. On-Time Delivery % — Night vs Day Since Launch",
        "q06_contribution_margin_night_vs_day": "Q6. Contribution Margin per Order — Night vs Day Since Launch",
        "q07_worst_city_night_margin": "Q7. City Contribution Margin per Night Order (Worst First)",
        "q08_night_repeat_rate": "Q8. Night Repeat Customer Rate Since Launch (%)",
        "q09_refund_rate_night_vs_day": "Q9. Refund Rate (Refunded GMV % of GMV) — Night vs Day Since Launch",
        "q10_duplicates_removed": "Q10. Duplicate Order Rows Removed",
        "q11_raw_utc_rows": "Q11. Raw Rows with UTC Timestamps",
        "q12_experiment_night_orders_per_user": "Q12. Experiment: Night Orders per Assigned User & % Lift",
    }

    for qid, title in titles.items():
        if qid in results:
            sections.append(f"### {title}\n\n" + _df_to_md(results[qid]))

    sections.append(
        "## 2. Exceptional Cases Investigated\n\n"
        f"- **Pre-launch night orders (`< 2026-09-28`, `00:00–04:00 IST`):** `{exception_stats['pre_launch_night_orders']:,}` delivered orders. "
        "Excluded from 'since launch' KPIs and do **not** incur post-launch fixed night-store cost.\n"
        f"- **Post-launch night orders at day-only stores (`night_enabled=False`):** `{exception_stats['post_launch_night_day_only_orders']:,}` delivered orders "
        f"(`{exception_stats['post_launch_night_day_only_pct']:.2f}%` of post-launch night orders). "
        "Included in 'since launch' night order counts per `questions.md` hour definition, but **fixed ₹2,300/store-night cost is NOT allocated to day-only stores**.\n"
        f"- **Post-launch night-enabled store-night spine:** `{exception_stats['spine_store_nights']:,}` store-nights "
        f"(`16` stores × `56` nights = `₹{exception_stats['total_fixed_night_cost']:,.2f}` total fixed cost; "
        f"`{exception_stats['zero_order_store_nights']}` zero-order store-nights)."
    )

    sections.append(
        "## 3. Formulas & Denominators\n\n"
        "- **Net GMV:** `SUM(gmv) - SUM(refund_amount)` (refunds joined via `base_order_id`, attributing late Week 17 refunds back to original order).\n"
        "- **Net Revenue:** `0.22 × (gmv - discount) + delivery_fee` (`cost_sheet.json`).\n"
        "- **Contribution Margin:** `net_revenue - rider_cost_by_ist_hour - 7.0 - allocated_night_store_cost`.\n"
        "- **On-Time %:** `COUNT(delivered_minutes <= promised_minutes) / COUNT(delivered_orders) × 100`.\n"
        "- **Night Repeat Rate:** `COUNT(customers with >= 2 post-launch night orders) / COUNT(customers with >= 1 post-launch night order) × 100`.\n"
        "- **Refund Rate (GMV %):** `SUM(refund_amount) / SUM(gmv) × 100`."
    )

    return "\n\n".join(sections) + "\n"


def run_business_analysis() -> dict[str, Any]:
    """Build DuckDB, execute all 12 queries, save JSON/MD outputs."""
    con = build_duckdb()
    try:
        results = execute_business_questions(con)
        save_query_outputs(results)

        exc = con.execute(
            """
            SELECT
                SUM(CASE WHEN is_post_launch = FALSE AND is_night = TRUE THEN 1 ELSE 0 END) AS pre_launch_night_orders,
                SUM(CASE WHEN is_post_launch = TRUE AND is_night = TRUE AND night_enabled = FALSE THEN 1 ELSE 0 END) AS post_launch_night_day_only_orders,
                SUM(CASE WHEN is_post_launch = TRUE AND is_night = TRUE THEN 1 ELSE 0 END) AS total_post_launch_night_orders
            FROM order_unit_economics
            """
        ).fetchone()
        spine = con.execute(
            """
            SELECT
                COUNT(*) AS spine_store_nights,
                COUNT(*) * (SELECT night_store_cost_per_store_per_night_inr FROM cost_params LIMIT 1) AS total_fixed_night_cost
            FROM post_launch_night_store_spine
            """
        ).fetchone()
        zero_sn = con.execute(
            """
            SELECT COUNT(*) FROM post_launch_night_store_spine sp
            LEFT JOIN (
                SELECT store_id, order_date, COUNT(*) AS cnt
                FROM order_unit_economics
                WHERE is_post_launch = TRUE AND is_night = TRUE AND night_enabled = TRUE
                GROUP BY 1, 2
            ) o ON sp.store_id = o.store_id AND sp.order_date = o.order_date
            WHERE COALESCE(o.cnt, 0) = 0
            """
        ).fetchone()[0]

        exception_stats = {
            "pre_launch_night_orders": int(exc[0]),
            "post_launch_night_day_only_orders": int(exc[1]),
            "total_post_launch_night_orders": int(exc[2]),
            "post_launch_night_day_only_pct": round(100.0 * exc[1] / exc[2], 4) if exc[2] else 0.0,
            "spine_store_nights": int(spine[0]),
            "total_fixed_night_cost": float(spine[1]),
            "zero_order_store_nights": int(zero_sn),
        }

        report_md = render_business_analysis_report(results, exception_stats)
        BQ_REPORT_PATH.write_text(report_md, encoding="utf-8")
        return {"results": results, "exception_stats": exception_stats}
    finally:
        con.close()


def main() -> None:
    out = run_business_analysis()
    print(f"Business analysis complete. DuckDB: {DUCKDB_PATH}")
    print(f"Report written to {BQ_REPORT_PATH}")
    for qid, df in out["results"].items():
        print(f"\n--- {qid} ({len(df)} rows) ---")
        print(df.to_string(index=False))


if __name__ == "__main__":
    main()
