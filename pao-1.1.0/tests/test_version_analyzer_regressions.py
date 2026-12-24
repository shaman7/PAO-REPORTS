import unittest

from pao.version_analyzer.analyzer import extract_versions


class VersionAnalyzerRegressionTests(unittest.TestCase):
    def test_apache_license_version_is_excluded(self):
        text = "Licensed under the Apache License, Version 2.0"
        self.assertEqual(extract_versions("notes.txt", text, "notes.txt"), [])

    def test_spdx_and_copyright_versions_are_excluded(self):
        text = "SPDX-License-Identifier: Apache-2.0\nCopyright 2024-2026"
        self.assertEqual(extract_versions("notes.txt", text, "notes.txt"), [])

    def test_changelog_version_heading_is_kept(self):
        text = "## Version 2.5.0 - fixes\n- corrected scanner"
        result = extract_versions("CHANGELOG.md", text, "CHANGELOG.md")
        self.assertIn(("2.5.0", "CHANGELOG"), {
            (item["version"], item["source"]) for item in result
        })
        self.assertEqual(len(result), 1, "One heading must produce one version record")

    def test_explicit_firmware_version_is_kept(self):
        result = extract_versions(
            "release-notes.txt", "Firmware version: v1.4.2", "release-notes.txt"
        )
        self.assertIn(("1.4.2", "release-notes.txt"), {
            (item["version"], item["source"]) for item in result
        })

    def test_unrelated_semver_in_prose_is_not_kept(self):
        self.assertEqual(
            extract_versions("readme.txt", "Python 3.11 is required", "readme.txt"),
            [],
        )

    def test_version_in_filename_is_kept(self):
        result = extract_versions("firmware_v1.4.2.zip")
        self.assertIn(("1.4.2", "filename"), {
            (item["version"], item["source"]) for item in result
        })


if __name__ == "__main__":
    unittest.main()
