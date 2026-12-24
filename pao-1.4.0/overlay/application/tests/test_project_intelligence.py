from __future__ import annotations

from pathlib import Path

from pao.project_intelligence.identity import identity_record, project_id, source_id
from pao.version_analyzer.file_diff import compare_file_sets, compare_python_symbols
from pao.project_intelligence.evolution import summarize_diff


def test_identity_is_stable_and_source_scoped(tmp_path: Path) -> None:
    src = str(tmp_path / "source")
    assert source_id(src) == source_id(src)
    assert project_id(src, "Demo") == project_id(src, " demo ")
    assert project_id(src, "Demo") != project_id(str(tmp_path / "other"), "Demo")
    record = identity_record(src, "Demo", "src/main.py", "a" * 64)
    assert record["source_id"].startswith("src_")
    assert record["file_id"].startswith("fil_")
    assert record["version_id"].startswith("ver_")


def test_file_diff_reports_added_removed_changed_and_rename_candidate(tmp_path: Path) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir(); new.mkdir()
    (old / "same.txt").write_text("same", encoding="utf-8")
    (new / "same.txt").write_text("same", encoding="utf-8")
    (old / "gone.txt").write_text("gone", encoding="utf-8")
    (new / "fresh.txt").write_text("fresh", encoding="utf-8")
    (old / "old_name.bin").write_bytes(b"identical payload")
    (new / "new_name.bin").write_bytes(b"identical payload")
    (old / "edit.py").write_text("def before():\n    return 1\n", encoding="utf-8")
    (new / "edit.py").write_text("def after():\n    return 2\n", encoding="utf-8")
    result = compare_file_sets(old, new)
    assert "fresh.txt" in result["added"]
    assert "gone.txt" in result["removed"]
    changed = next(x for x in result["changed"] if x["path"] == "edit.py")
    assert changed["diff_available"] is True
    assert changed["python_symbols"]["functions"]["added"] == ["after"]
    assert changed["python_symbols"]["functions"]["removed"] == ["before"]
    assert result["rename_candidates"][0]["from"] == "old_name.bin"
    assert summarize_diff(result)["summary"]["changed_files"] == 1


def test_python_symbol_parser_handles_invalid_source() -> None:
    result = compare_python_symbols("def good(): pass", "def broken(:")
    assert result["available"] is False
    assert "parse_error" in result["new"]


def test_binary_and_large_files_do_not_get_text_diff(tmp_path: Path) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir(); new.mkdir()
    (old / "blob.bin").write_bytes(b"\x00old")
    (new / "blob.bin").write_bytes(b"\x00new")
    result = compare_file_sets(old, new)
    assert result["changed"][0]["change_kind"] == "binary_or_large"
    assert result["changed"][0]["diff_available"] is False


def test_zip_diff_rejects_zip_slip_paths(tmp_path: Path) -> None:
    import zipfile
    from pao.version_analyzer.file_diff import compare_zip_archives
    old, new = tmp_path / "old.zip", tmp_path / "new.zip"
    with zipfile.ZipFile(old, "w") as z:
        z.writestr("../escape.txt", "unsafe")
    with zipfile.ZipFile(new, "w") as z:
        z.writestr("safe.txt", "safe")
    import pytest
    with pytest.raises(ValueError, match="Подозрительный путь"):
        compare_zip_archives(old, new)


def test_zip_diff_rejects_duplicate_member_names(tmp_path: Path) -> None:
    import zipfile
    import pytest
    from pao.version_analyzer.file_diff import compare_zip_archives
    old, new = tmp_path / "old.zip", tmp_path / "new.zip"
    with zipfile.ZipFile(old, "w") as z:
        z.writestr("same.txt", "one")
        z.writestr("same.txt", "two")
    with zipfile.ZipFile(new, "w") as z:
        z.writestr("same.txt", "safe")
    with pytest.raises(ValueError, match="Повторяющееся имя"):
        compare_zip_archives(old, new)
