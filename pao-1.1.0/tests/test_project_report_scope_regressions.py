from pathlib import Path
import unittest

from pao.reports.project_report import _project_context_rows

class ProjectReportScopeRegressionTests(unittest.TestCase):
    def test_true_unknown_files_are_separate_from_other_known_projects(self):
        result = {
            "projects": [
                {"name": "BLE_AMAZFIT", "files_count": 7, "zips": 5},
                {"name": "BMS", "files_count": 418, "zips": 280},
            ],
            "files": [
                {"project": "UNKNOWN", "kind": "archive", "size": 100},
                {"project": "UNKNOWN", "kind": "document", "size": 50},
                {"project": "BLE_AMAZFIT", "kind": "archive", "size": 10},
            ],
        }
        rows = _project_context_rows(result, "BLE_AMAZFIT")
        other = next(row for row in rows if row["name"] == "Другие проекты")
        unknown = next(row for row in rows if row["name"] == "UNKNOWN")
        self.assertEqual(other["files_count"], 418)
        self.assertEqual(other["zips"], 280)
        self.assertEqual(unknown["files_count"], 2)
        self.assertEqual(unknown["zips"], 1)
        self.assertIn("для контекста", unknown["title"])

    def test_other_projects_are_not_mislabeled_as_unknown(self):
        source = Path("application/pao/reports/project_report.py").read_text(encoding="utf-8")
        self.assertIn('"name": "Другие проекты"', source)
        self.assertIn("это не категория UNKNOWN", source)
        self.assertNotIn('"name": "UNKNOWN" if not any(p.get("name") == "UNKNOWN" for p in others)', source)

if __name__ == "__main__":
    unittest.main()
