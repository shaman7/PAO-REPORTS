from pathlib import Path
import unittest

class ProjectReportScopeRegressionTests(unittest.TestCase):
    def test_other_projects_are_not_mislabeled_as_unknown(self):
        source = Path("application/pao/reports/project_report.py").read_text(encoding="utf-8")
        self.assertIn('"name": "Другие проекты"', source)
        self.assertIn("это не категория UNKNOWN", source)
        self.assertNotIn('"name": "UNKNOWN" if not any(p.get("name") == "UNKNOWN" for p in others)', source)

if __name__ == "__main__":
    unittest.main()
