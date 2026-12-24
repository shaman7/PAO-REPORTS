import hashlib
import tempfile
import unittest
from pathlib import Path

from pao.core.config import PaoError
from pao.duplicate_detector.actions import perform_duplicate_action, restore_duplicate


class DuplicateActionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / "SOURCE"
        self.output = self.root / "OUTPUT"
        self.source.mkdir()
        self.output.mkdir()
        (self.source / "one").mkdir()
        (self.source / "two").mkdir()
        payload = b"identical project archive bytes\n" * 4
        (self.source / "one" / "original.zip").write_bytes(payload)
        (self.source / "two" / "copy.zip").write_bytes(payload)
        self.sha = hashlib.sha256(payload).hexdigest()
        self.data = {
            "scan_id": "scan_test", "source": str(self.source), "output": str(self.output),
            "duplicates": [{
                "id": "dup-1", "kind": "exact_zip", "sha256": self.sha,
                "files": [
                    {"id": "f1", "name": "original.zip", "rel_path": "one/original.zip", "size": len(payload), "sha256": self.sha},
                    {"id": "f2", "name": "copy.zip", "rel_path": "two/copy.zip", "size": len(payload), "sha256": self.sha},
                ],
            }],
        }

    def tearDown(self):
        self.tmp.cleanup()

    def test_move_duplicate_and_restore(self):
        result = perform_duplicate_action(self.data, "dup-1", "f1", ["f2"], "move", True)
        self.assertEqual(result["processed"], 1)
        self.assertTrue((self.source / "one" / "original.zip").exists())
        self.assertFalse((self.source / "two" / "copy.zip").exists())
        moved = self.output / "Дубли" / "scan_test" / "files" / "two" / "copy.zip"
        self.assertEqual(hashlib.sha256(moved.read_bytes()).hexdigest(), self.sha)
        restored = restore_duplicate(self.data, "f2", True)
        self.assertTrue(restored["restored"])
        self.assertEqual(hashlib.sha256((self.source / "two" / "copy.zip").read_bytes()).hexdigest(), self.sha)

    def test_delete_requires_confirmation(self):
        with self.assertRaises(PaoError):
            perform_duplicate_action(self.data, "dup-1", "f1", ["f2"], "delete", False)
        self.assertTrue((self.source / "two" / "copy.zip").exists())

    def test_delete_only_removes_selected_copy(self):
        result = perform_duplicate_action(self.data, "dup-1", "f1", ["f2"], "delete", True)
        self.assertEqual(result["processed"], 1)
        self.assertTrue((self.source / "one" / "original.zip").exists())
        self.assertFalse((self.source / "two" / "copy.zip").exists())

    def test_similar_group_is_never_actionable(self):
        self.data["duplicates"][0]["kind"] = "similar_archive"
        with self.assertRaises(PaoError):
            perform_duplicate_action(self.data, "dup-1", "f1", ["f2"], "move", True)

    def test_modified_file_is_not_moved(self):
        (self.source / "two" / "copy.zip").write_bytes(b"changed after scan")
        with self.assertRaises(PaoError):
            perform_duplicate_action(self.data, "dup-1", "f1", ["f2"], "move", True)
        self.assertTrue((self.source / "two" / "copy.zip").exists())

    def test_modified_original_blocks_removal(self):
        (self.source / "one" / "original.zip").write_bytes(b"changed original")
        with self.assertRaises(PaoError):
            perform_duplicate_action(self.data, "dup-1", "f1", ["f2"], "move", True)
        self.assertTrue((self.source / "two" / "copy.zip").exists())

    def test_original_cannot_be_selected_for_removal(self):
        with self.assertRaises(PaoError):
            perform_duplicate_action(self.data, "dup-1", "f1", ["f1"], "move", True)
        self.assertTrue((self.source / "one" / "original.zip").exists())

    def test_restore_refuses_to_overwrite_existing_original(self):
        perform_duplicate_action(self.data, "dup-1", "f1", ["f2"], "move", True)
        (self.source / "two" / "copy.zip").write_bytes(b"new file")
        with self.assertRaises(PaoError):
            restore_duplicate(self.data, "f2", True)
        self.assertEqual((self.source / "two" / "copy.zip").read_bytes(), b"new file")


if __name__ == "__main__":
    unittest.main()
