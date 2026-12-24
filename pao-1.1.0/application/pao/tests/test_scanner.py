"""Тесты сканера и SHA-256."""

from __future__ import annotations

import hashlib
from pathlib import Path

from pao.core.pipeline import run_analysis
from pao.core.utils import sha256_file
from pao.scanner.scanner import FolderScanner
from pao.tests.conftest import snapshot_tree


def test_scan_lists_all_files_with_metadata(source_copy: Path) -> None:
    files, errors, total_size = FolderScanner(source_copy).scan()
    by_rel = {f["rel_path"]: f for f in files}
    assert errors == []
    assert len(files) == 18
    assert total_size == sum(f["size"] for f in files)
    # вложенные каталоги и Unicode-имена
    assert "nested/deep/файл с юникодом.txt" in by_rel
    assert "nested/deep/копия_notes.txt" in by_rel
    # пустой файл
    assert by_rel["empty.txt"]["size"] == 0
    assert by_rel["empty.txt"]["sha256"] == hashlib.sha256(b"").hexdigest()
    # типы
    assert by_rel["BMS_v5.9.zip"]["kind"] == "archive"
    assert by_rel["smart_mirror/index.html"]["kind"] == "html"
    assert by_rel["images/logo_bms.png"]["kind"] == "image"


def test_sha256_matches_reference_implementation(source_copy: Path) -> None:
    files, _, _ = FolderScanner(source_copy).scan()
    for record in files:
        path = source_copy / record["rel_path"]
        expected = hashlib.sha256(path.read_bytes()).hexdigest()
        assert record["sha256"] == expected
        assert record["sha256"] == sha256_file(path)
        assert len(record["sha256"]) == 64


def test_rescan_is_deterministic(source_copy: Path) -> None:
    first, _, _ = FolderScanner(source_copy).scan()
    second, _, _ = FolderScanner(source_copy).scan()
    assert [(f["rel_path"], f["sha256"]) for f in first] == [(f["rel_path"], f["sha256"]) for f in second]


def test_analysis_does_not_modify_originals(source_copy: Path, tmp_path: Path) -> None:
    before = snapshot_tree(source_copy)
    result = run_analysis(source_copy, tmp_path / "out", "scan_readonly")
    assert result["status"] == "completed"
    assert snapshot_tree(source_copy) == before
    # OUTPUT не содержит скопированных оригиналов до подтверждения INCOMING
    out = tmp_path / "out"
    assert not (out / "INCOMING").exists()
    assert not any(p.is_file() for p in out.rglob("*") if "REPORTS" not in p.parts and "DATABASE" not in p.parts and "LOGS" not in p.parts)
