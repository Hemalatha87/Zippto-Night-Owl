"""Unit and integration tests for Zippto Night Owl Phase 1 data audit.

Uses Python's built-in ``unittest`` framework so tests run without external
dependencies. Compatible with ``pytest`` discovery as well.
"""

from __future__ import annotations

import unittest
from datetime import timedelta, timezone
from pathlib import Path

from src.data_audit import (
    EXPECTED_RAW_FILES,
    RAW_DATA_DIR,
    REPORT_OUTPUT_PATH,
    canonicalize_city,
    infer_value_type,
    inspect_cost_sheet,
    parse_timestamp_to_ist,
    profile_csv_file,
)


class TestDataAuditHelpers(unittest.TestCase):
    def test_canonicalize_city_variants(self) -> None:
        self.assertEqual(canonicalize_city("Bangalore"), "Bengaluru")
        self.assertEqual(canonicalize_city("bengaluru "), "Bengaluru")
        self.assertEqual(canonicalize_city("mumbai"), "Mumbai")
        self.assertEqual(canonicalize_city("Gurgaon"), "Gurugram")
        self.assertEqual(canonicalize_city("HYD"), "Hyderabad")

    def test_infer_value_type(self) -> None:
        self.assertEqual(infer_value_type(""), "empty")
        self.assertEqual(infer_value_type("True"), "boolean")
        self.assertEqual(infer_value_type("42"), "integer")
        self.assertEqual(infer_value_type("-369.65"), "float")
        self.assertEqual(infer_value_type("2026-08-24T13:17:47Z"), "datetime_iso_utc")
        self.assertEqual(infer_value_type("2026-11-10 18:02:19"), "datetime_naive")
        self.assertEqual(infer_value_type("2026-09-28"), "date")
        self.assertEqual(infer_value_type("SAVE15"), "string")

    def test_parse_timestamp_to_ist_utc_conversion(self) -> None:
        dt_utc, tag_utc = parse_timestamp_to_ist("2026-08-24T13:17:47Z", "legacy_pos")
        self.assertEqual(tag_utc, "iso_utc_z")
        self.assertIsNotNone(dt_utc)
        assert dt_utc is not None
        self.assertEqual(dt_utc.utcoffset(), timedelta(hours=5, minutes=30))
        self.assertEqual((dt_utc.hour, dt_utc.minute), (18, 47))

        dt_ist, tag_ist = parse_timestamp_to_ist("2026-10-16 00:02:27", "app")
        self.assertEqual(tag_ist, "naive_ist")
        self.assertIsNotNone(dt_ist)
        assert dt_ist is not None
        self.assertEqual((dt_ist.hour, dt_ist.minute), (0, 2))
        self.assertEqual(dt_ist.tzinfo, timezone(timedelta(hours=5, minutes=30)))

        dt_bad, tag_bad = parse_timestamp_to_ist("not-a-timestamp", "app")
        self.assertIsNone(dt_bad)
        self.assertEqual(tag_bad, "unparsed")


class TestRawDatasetAuditIntegration(unittest.TestCase):
    def test_all_expected_raw_files_exist_and_non_empty(self) -> None:
        for fname in EXPECTED_RAW_FILES:
            path = RAW_DATA_DIR / fname
            self.assertTrue(path.exists(), f"Missing raw file: {path}")
            self.assertGreater(path.stat().st_size, 0, f"Raw file is empty: {path}")

    def test_cost_sheet_structure(self) -> None:
        cs = inspect_cost_sheet(RAW_DATA_DIR / "cost_sheet.json")
        self.assertEqual(cs["top_level_type"], "dict")
        self.assertIn("gross_margin_on_goods", cs["keys"])
        self.assertIn("packaging_cost_per_order", cs["keys"])
        self.assertIn("night_store_cost_per_store_per_night_inr", cs["keys"])

    def test_rider_cost_table_has_24_hours(self) -> None:
        prof = profile_csv_file(RAW_DATA_DIR / "cost_rider_by_hour.csv", primary_key="hour")
        self.assertEqual(prof["row_count"], 24)
        self.assertEqual(prof["exact_duplicate_rows"], 0)
        self.assertEqual(prof["primary_key"]["duplicate_key_values"], 0)

    def test_dimension_tables_unique_keys(self) -> None:
        for fname, pk in [
            ("customers.csv", "customer_id"),
            ("stores.csv", "store_id"),
            ("riders.csv", "rider_id"),
            ("experiment_assignment.csv", "customer_id"),
        ]:
            prof = profile_csv_file(RAW_DATA_DIR / fname, primary_key=pk)
            self.assertEqual(prof["primary_key"]["duplicate_key_values"], 0, f"Duplicate keys in {fname}")
            self.assertEqual(prof["primary_key"]["missing_key_rows"], 0, f"Missing keys in {fname}")

    def test_generated_report_exists(self) -> None:
        self.assertTrue(REPORT_OUTPUT_PATH.exists(), "data_quality_report.md not found")
        text = REPORT_OUTPUT_PATH.read_text(encoding="utf-8")
        self.assertIn("## 1. Dataset Inventory (9 Raw Files)", text)
        self.assertIn("## 6. Date Ranges & 16-Week Period Validation", text)
        self.assertIn("## 8. Primary Keys & Referential Integrity", text)


class TestPhase2CleaningAndValidation(unittest.TestCase):
    def test_dedup_priority_prefers_app_and_canonical_city(self) -> None:
        from src.data_cleaning import _dedup_priority

        app_canon = {"source_system": "app", "raw_city": "Bengaluru", "city": "Bengaluru", "_row_index": 50}
        app_variant = {"source_system": "app", "raw_city": "Bangalore", "city": "Bengaluru", "_row_index": 1}
        pos_canon = {"source_system": "legacy_pos", "raw_city": "Bengaluru", "city": "Bengaluru", "_row_index": 0}
        ordered = sorted([pos_canon, app_variant, app_canon], key=_dedup_priority)
        self.assertEqual(ordered[0], app_canon)
        self.assertEqual(ordered[1], app_variant)
        self.assertEqual(ordered[2], pos_canon)

    def test_validation_suite_passes_all_checks(self) -> None:
        from src.data_cleaning import PROCESSED_DATA_DIR
        from src.validation import validate_processed_datasets

        result = validate_processed_datasets(PROCESSED_DATA_DIR)
        failed = [c for c in result["checks"] if not c["passed"]]
        self.assertTrue(result["all_passed"], f"Validation checks failed: {failed}")

    def test_exact_reconciliation_and_no_raw_mutation(self) -> None:
        import json
        from src.data_cleaning import PROCESSED_DATA_DIR, file_sha256

        summary = json.loads((PROCESSED_DATA_DIR / "data_quality_summary.json").read_text(encoding="utf-8"))
        self.assertTrue(summary["reconciliation"]["is_exact_match"])
        self.assertEqual(summary["deduplication"]["unresolved_conflict_order_ids_count"], 0)
        self.assertEqual(summary["test_orders"]["non_test_orphan_customer_ids"], {})
        self.assertEqual(summary["refund_summary"]["orphan_refund_count"], 0)

        for fname, expected_hash in summary["raw_file_checksums_sha256"].items():
            actual_hash = file_sha256(RAW_DATA_DIR / fname)
            self.assertEqual(actual_hash, expected_hash, f"Raw file checksum changed: {fname}")


class TestPhase3AnalysisAndExperiment(unittest.TestCase):
    def test_all_12_business_queries_saved_and_reconciled(self) -> None:
        import json
        from pathlib import Path

        dq = json.loads(Path("data/processed/data_quality_summary.json").read_text(encoding="utf-8"))
        bq = json.loads(Path("data/processed/business_questions_results.json").read_text(encoding="utf-8"))
        queries = bq["queries"]
        self.assertEqual(len(queries), 12)
        self.assertEqual(queries["q01_delivered_orders"][0]["delivered_orders"], dq["final_counts"]["cleaned_orders_delivered"])
        self.assertEqual(queries["q10_duplicates_removed"][0]["duplicate_rows_removed"], dq["deduplication"]["total_duplicate_rows_removed"])
        self.assertEqual(queries["q11_raw_utc_rows"][0]["raw_utc_timestamp_rows"], dq["raw_source_system_counts"]["legacy_pos_utc"])

    def test_unit_economics_reconciliation_and_fixed_cost_spine(self) -> None:
        import json
        from pathlib import Path

        ue = json.loads(Path("data/processed/unit_economics_summary.json").read_text(encoding="utf-8"))
        expected_fixed = 16 * 56 * 2300.0
        self.assertAlmostEqual(ue["total_fixed_night_store_cost"], expected_fixed, places=2)
        recomputed_cm = (
            ue["total_net_revenue"]
            - ue["total_rider_cost"]
            - ue["total_packaging_cost"]
            - ue["total_fixed_night_store_cost"]
        )
        self.assertAlmostEqual(ue["contribution_margin_after_fixed_cost"], recomputed_cm, places=2)

    def test_experiment_itt_covers_all_assigned_users(self) -> None:
        import json
        from pathlib import Path

        exp = json.loads(Path("data/processed/experiment_results.json").read_text(encoding="utf-8"))
        self.assertEqual(exp["group_sizes"]["total"], 42000)
        self.assertTrue(exp["srm_check"]["passed_at_0_01"])
        m_map = {m["metric"]: m for m in exp["metrics"]}
        self.assertIn("night_orders_per_user", m_map)
        self.assertIn("night_contribution_before_fixed_per_user_inr", m_map)
        self.assertIn("night_allocated_fixed_cost_per_user_inr", m_map)
        self.assertIn("night_contribution_after_fixed_per_user_inr", m_map)

        # Verify exact identity: before_fixed - allocated_fixed == after_fixed
        diff_var = m_map["night_contribution_before_fixed_per_user_inr"]["abs_lift"]
        diff_fix = m_map["night_allocated_fixed_cost_per_user_inr"]["abs_lift"]
        diff_full = m_map["night_contribution_after_fixed_per_user_inr"]["abs_lift"]
        self.assertAlmostEqual(diff_var - diff_fix, diff_full, places=4)

        # Ensure misleading positive % lift is never emitted for deeper negative losses
        cm_full = m_map["night_contribution_after_fixed_per_user_inr"]
        self.assertIsNone(cm_full["rel_lift_pct"])
        self.assertIn("deeper loss", cm_full["rel_lift_label"])

        # Ensure reports reflect corrected interpretation
        exp_md = Path("reports/experiment_report.md").read_text(encoding="utf-8")
        self.assertNotIn("+354.64%", exp_md)
        self.assertNotIn("354.6404", exp_md)
        self.assertIn("night_contribution_before_fixed_per_user_inr", exp_md)


if __name__ == "__main__":
    unittest.main()
