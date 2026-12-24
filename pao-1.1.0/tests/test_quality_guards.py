import unittest

from pao.quality_guards import (
    archive_evidence,
    duplicate_relation,
    scoped_unknown_counts,
    version_candidates,
)


class VersionEvidenceTests(unittest.TestCase):
    def test_apache_license_version_is_not_project_release(self):
        text = "Licensed under the Apache License, Version 2.0"
        self.assertEqual(version_candidates(text, "LICENSE"), [])

    def test_changelog_heading_is_accepted(self):
        result = version_candidates("## Version 2.5.0 - fixes", "CHANGELOG.md")
        self.assertEqual([x["version"] for x in result], ["2.5.0"])

    def test_unrelated_number_is_not_accepted(self):
        self.assertEqual(version_candidates("Python 3.11 is required", "README.md"), [])

    def test_contextual_firmware_version_is_accepted(self):
        result = version_candidates("Firmware version: v1.4.2", "notes.txt")
        self.assertEqual([x["version"] for x in result], ["v1.4.2"])


class ArchiveScopeTests(unittest.TestCase):
    def test_embedded_project_does_not_replace_outer_archive_identity(self):
        result = archive_evidence(
            "exports/Project_Archive_Organizer_v1.0.0.zip",
            ["BLE_AMAZFIT/firmware.zip", "BLE_AMAZFIT/CHANGELOG.md"],
        )
        self.assertEqual(result["archive"], "Project_Archive_Organizer_v1.0.0.zip")
        self.assertEqual(result["embedded_project_candidates"], ["BLE_AMAZFIT"])
        self.assertEqual(result["classification_scope"], "outer_archive_name")


class DuplicateTests(unittest.TestCase):
    def test_same_hash_is_proven_duplicate(self):
        self.assertEqual(duplicate_relation("abc", "ABC"), "exact_duplicate")

    def test_same_size_is_not_called_duplicate(self):
        self.assertEqual(duplicate_relation(None, None, 100, 100), "same_size_unverified")

    def test_different_hash_is_different_content(self):
        self.assertEqual(duplicate_relation("abc", "def"), "different_content")


class ReportScopeTests(unittest.TestCase):
    def test_unknown_counts_are_per_scope(self):
        rows = [
            {"project": "BLE", "classification": "UNKNOWN"},
            {"project": "BLE", "classification": "ZIP"},
            {"project": "PAO", "classification": "UNKNOWN"},
        ]
        result = scoped_unknown_counts(rows)
        self.assertEqual(result["BLE"], {"total": 2, "unknown": 1})
        self.assertEqual(result["PAO"], {"total": 1, "unknown": 1})


if __name__ == "__main__":
    unittest.main()
