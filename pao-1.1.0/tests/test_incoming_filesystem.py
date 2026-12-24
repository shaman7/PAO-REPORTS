import hashlib
import tempfile
import unittest
from pathlib import Path

from pao.core.incoming import build_incoming


def file_record(source: Path, rel_path: str, project: str = "PAO", sha_override: str | None = None):
    path = source / rel_path
    digest = sha_override or hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "id": "file-1",
        "rel_path": rel_path,
        "name": path.name,
        "size": path.stat().st_size,
        "sha256": digest,
        "kind": "document",
        "ext": path.suffix,
        "project": project,
        "classification_source": "automatic",
        "needs_review": False,
        "versions": [],
    }


class IncomingFilesystemTests(unittest.TestCase):
    def test_copy_and_second_run_are_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "SOURCE"
            output = root / "OUTPUT"
            (source / "docs").mkdir(parents=True)
            (source / "docs" / "readme.txt").write_text("PAO incoming test", encoding="utf-8")
            result = {
                "source": str(source),
                "scan_id": "test-scan",
                "files": [file_record(source, "docs/readme.txt")],
            }

            first = build_incoming(result, output, confirmed=True)
            self.assertEqual(first["total_copied"], 1)
            self.assertEqual(first["total_already_present"], 0)
            self.assertEqual(first["total_errors"], 0)
            target = output / "INCOMING" / "PAO" / "docs" / "readme.txt"
            self.assertEqual(target.read_text(encoding="utf-8"), "PAO incoming test")

            second = build_incoming(result, output, confirmed=True)
            self.assertEqual(second["total_copied"], 0)
            self.assertEqual(second["total_already_present"], 1)
            self.assertEqual(second["total_errors"], 0)
            self.assertEqual(target.read_text(encoding="utf-8"), "PAO incoming test")

    def test_conflicting_destination_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "SOURCE"
            output = root / "OUTPUT"
            (source / "docs").mkdir(parents=True)
            (source / "docs" / "readme.txt").write_text("original source", encoding="utf-8")
            existing = output / "INCOMING" / "PAO" / "docs" / "readme.txt"
            existing.parent.mkdir(parents=True)
            existing.write_text("keep existing", encoding="utf-8")
            result = {
                "source": str(source),
                "files": [file_record(source, "docs/readme.txt")],
            }

            summary = build_incoming(result, output, confirmed=True)
            renamed = existing.with_name("readme (2).txt")
            self.assertEqual(summary["total_copied"], 1)
            self.assertEqual(summary["total_errors"], 0)
            self.assertEqual(existing.read_text(encoding="utf-8"), "keep existing")
            self.assertEqual(renamed.read_text(encoding="utf-8"), "original source")

    def test_path_outside_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "SOURCE"
            output = root / "OUTPUT"
            source.mkdir()
            outside = root / "outside.txt"
            outside.write_text("must not copy", encoding="utf-8")
            result = {
                "source": str(source),
                "files": [{
                    "rel_path": "../outside.txt", "name": "outside.txt",
                    "project": "PAO", "sha256": hashlib.sha256(outside.read_bytes()).hexdigest(),
                }],
            }

            summary = build_incoming(result, output, confirmed=True)
            self.assertEqual(summary["total_copied"], 0)
            self.assertEqual(summary["total_errors"], 1)
            self.assertFalse((output / "INCOMING" / "PAO" / "outside.txt").exists())

    def test_sha_mismatch_removes_bad_copy_and_reports_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "SOURCE"
            output = root / "OUTPUT"
            source.mkdir()
            (source / "file.txt").write_text("real bytes", encoding="utf-8")
            record = file_record(source, "file.txt", sha_override="0" * 64)
            summary = build_incoming(
                {"source": str(source), "files": [record]}, output, confirmed=True
            )
            self.assertEqual(summary["total_copied"], 0)
            self.assertEqual(summary["total_errors"], 1)
            self.assertFalse((output / "INCOMING" / "PAO" / "file.txt").exists())

    def test_copy_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "SOURCE"
            source.mkdir()
            with self.assertRaises(PermissionError):
                build_incoming({"source": str(source), "files": []}, root / "OUTPUT", confirmed=False)


if __name__ == "__main__":
    unittest.main()
