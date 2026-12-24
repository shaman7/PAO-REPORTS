"""Тесты безопасности: Zip Slip, архивные бомбы, лимиты, отсутствие распаковки."""

from __future__ import annotations

import zipfile
from pathlib import Path

from pao.archive_analyzer.analyzer import analyze_archive, analyze_zip, suspicious_member_name
from pao.core.config import Limits


def _write_zip(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in members.items():
            zf.writestr(name, content)
    return path


def test_suspicious_member_names() -> None:
    assert suspicious_member_name("../evil.txt")
    assert suspicious_member_name("a/../../evil.txt")
    assert suspicious_member_name("/abs/path.txt")
    assert suspicious_member_name("C:\\windows\\evil.txt")
    assert not suspicious_member_name("src/main.cpp")
    assert not suspicious_member_name("docs/readme.md")


def test_zip_slip_is_detected_without_extraction(tmp_path: Path) -> None:
    archive = _write_zip(tmp_path / "slip.zip", {"../../escape.txt": b"evil", "ok.txt": b"ok"})
    info = analyze_zip(archive)
    assert info["zip_slip_risk"] is True
    assert "../../escape.txt" in info["suspicious_paths"]
    assert any("Zip Slip" in w for w in info["warnings"])
    # распаковки нет: файл не появился ни в tmp_path, ни выше
    assert not (tmp_path / "escape.txt").exists()
    assert not (tmp_path.parent / "escape.txt").exists()
    assert list(tmp_path.iterdir()) == [archive]


def test_bomb_limits_prevent_reading(tmp_path: Path) -> None:
    archive = _write_zip(tmp_path / "bomb.zip", {"big.txt": b"0" * 200_000})
    limits = Limits(archive_max_members=10, archive_max_uncompressed=1000, archive_max_ratio=2.0, archive_read_limit=100)
    info = analyze_zip(archive, limits)
    assert info["bomb_risk"] is True
    assert info["texts"] == []
    assert any("бомб" in w.lower() for w in info["warnings"])
    assert info["integrity"] == "skipped_large"


def test_too_many_members_is_limited(tmp_path: Path) -> None:
    archive = _write_zip(tmp_path / "many.zip", {f"f{i}.txt": b"x" for i in range(30)})
    limits = Limits(archive_max_members=5)
    info = analyze_zip(archive, limits)
    assert info["too_many_files"] is True
    assert info["members_count"] == 30
    assert len(info["members"]) <= Limits().archive_compare_limit
    assert info["truncated_members"] is True or info["files_count"] <= 5
    assert info["files_count"] == 5


def test_corrupt_zip_returns_error_not_exception(tmp_path: Path) -> None:
    broken = tmp_path / "broken.zip"
    broken.write_bytes(b"PK\x03\x04broken")
    info = analyze_zip(broken)
    assert info["valid"] is False
    assert info["integrity"] == "bad"
    assert info["error"]


def test_unsupported_format_not_extracted(tmp_path: Path) -> None:
    rar = tmp_path / "old.rar"
    rar.write_bytes(b"Rar!\x1a\x07\x00payload")
    info = analyze_archive(rar, ".rar")
    assert info["unsupported"] is True
    assert info["error"]
    assert "texts" not in info
    assert list(tmp_path.iterdir()) == [rar]


def test_archive_texts_are_size_limited(tmp_path: Path) -> None:
    archive = _write_zip(tmp_path / "readme.zip", {"README.md": bytes(65 + (i * 7) % 26 for i in range(5000))})
    limits = Limits(archive_read_limit=100)
    info = analyze_zip(archive, limits)
    texts = info.get("texts", [])
    assert texts and len(texts[0]["text"]) <= 100
