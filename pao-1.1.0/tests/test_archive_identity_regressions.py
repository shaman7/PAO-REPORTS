from pathlib import Path
import unittest

from pao.archive_analyzer.analyzer import _detect_hints
from pao.classifier.engine import ProjectClassifier


class ArchiveIdentityRegressionTests(unittest.TestCase):
    def test_readme_mention_is_not_library_evidence(self):
        hints, libraries, versions = _detect_hints(
            [{"name": "README.md", "text": "This document mentions BLE_AMAZFIT and MQTT."}],
            ["README.md"],
        )
        self.assertEqual(libraries, [])

    def test_dependency_file_can_provide_library_evidence(self):
        hints, libraries, versions = _detect_hints(
            [{"name": "requirements.txt", "text": "bleak\npaho-mqtt\n"}],
            ["requirements.txt"],
        )
        self.assertIn("ble", libraries)
        self.assertIn("mqtt", libraries)

    def test_archive_identity_comes_from_outer_name_and_structured_hint(self):
        classifier = ProjectClassifier()
        result = classifier.classify(
            "exports/Project_Archive_Organizer_v1.0.0.zip",
            "Project_Archive_Organizer_v1.0.0.zip",
            texts=[],
            libraries=[],
            project_hints=["Project Archive Organizer"],
        )
        self.assertEqual(result["project"], "PROJECT_ARCHIVE_ORGANIZER")
        self.assertEqual(result["source"], "auto_hint")

    def test_unrelated_embedded_prose_is_not_a_classification_signal(self):
        classifier = ProjectClassifier()
        result = classifier.classify(
            "exports/Project_Archive_Organizer_v1.0.0.zip",
            "Project_Archive_Organizer_v1.0.0.zip",
            texts=[],
            libraries=[],
            project_hints=[],
        )
        self.assertEqual(result["project"], "UNKNOWN")

    def test_pipeline_does_not_feed_embedded_prose_to_outer_archive_classifier(self):
        source = Path("application/pao/core/pipeline.py").read_text(encoding="utf-8")
        self.assertIn('archive.pop("texts", None)', source)
        self.assertIn("classifier.detect_projects(rel, name, [], libraries, hints)", source)
        self.assertNotIn("texts.extend(archive_texts)", source)


if __name__ == "__main__":
    unittest.main()
