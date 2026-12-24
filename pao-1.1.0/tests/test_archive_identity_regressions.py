import unittest

from pao.classifier.engine import ProjectClassifier


class ArchiveIdentityRegressionTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
