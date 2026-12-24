import unittest

from pao.core.report_scope import reconcile_file_counts


class ReportScopeReconciliationTests(unittest.TestCase):
    def test_unknown_count_matches_report_records_not_stale_global_total(self):
        records = [
            {"project": "BLE_AMAZFIT"},
            {"project": "UNKNOWN"},
            {"project": "UNKNOWN"},
        ]
        result = reconcile_file_counts({"files": 999, "unknown": 418}, records)
        self.assertEqual(result["files"], 3)
        self.assertEqual(result["unknown"], 2)

    def test_known_project_only_scope_has_zero_unknown(self):
        records = [{"project": "PAO"}, {"project": "PAO"}]
        result = reconcile_file_counts({"unknown": 418}, records)
        self.assertEqual(result["files"], 2)
        self.assertEqual(result["unknown"], 0)


if __name__ == "__main__":
    unittest.main()
