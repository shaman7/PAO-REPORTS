import tempfile
import unittest
import zipfile
from pathlib import Path

from pao.classifier.engine import ProjectClassifier
from pao.core.pipeline import _classify_file


class ArchivePipelineIntegrationTests(unittest.TestCase):
    def test_outer_archive_identity_survives_unrelated_project_mentions_inside(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / "Project_Archive_Organizer_v1.0.0.zip"
            with zipfile.ZipFile(archive_path, "w") as zf:
                zf.writestr(
                    "README.md",
                    "# Project Archive Organizer\n\n"
                    "This documentation mentions BLE_AMAZFIT as an unrelated example.\n",
                )
                zf.writestr(
                    "CHANGELOG.md",
                    "## Version 1.0.0\n- Initial release\n",
                )

            record = {
                "id": "outer-archive",
                "name": archive_path.name,
                "ext": ".zip",
                "rel_path": archive_path.name,
                "kind": "archive",
                "size": archive_path.stat().st_size,
                "error": None,
            }
            errors = []
            warnings = []
            _classify_file(record, archive_path, ProjectClassifier(), {}, errors, warnings)

            self.assertEqual(record["project"], "PROJECT_ARCHIVE_ORGANIZER")
            self.assertNotEqual(record["project"], "BLE_AMAZFIT")
            self.assertEqual(
                record["archive"]["projects_detected"],
                ["PROJECT_ARCHIVE_ORGANIZER"],
            )
            self.assertIn("1.0.0", [v["version"] for v in record["versions"]])
            self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
