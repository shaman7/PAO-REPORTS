"""Общие фикстуры тестов PAO."""

from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "Telegram_Export"


def _ensure_fixtures() -> Path:
    if not FIXTURE_DIR.exists():
        spec = importlib.util.spec_from_file_location("make_fixtures", ROOT / "tests" / "fixtures" / "make_fixtures.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.build(FIXTURE_DIR)
    return FIXTURE_DIR


def snapshot_tree(root: Path) -> dict[str, tuple[str, int, int]]:
    """Снимок файлов: относительный путь -> (SHA-256, размер, mtime_ns)."""
    snap: dict[str, tuple[str, int, int]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            stat = path.stat()
            snap[rel] = (hashlib.sha256(path.read_bytes()).hexdigest(), stat.st_size, stat.st_mtime_ns)
    return snap


@pytest.fixture(scope="session")
def fixture_source() -> Path:
    return _ensure_fixtures()


@pytest.fixture()
def source_copy(tmp_path: Path, fixture_source: Path) -> Path:
    """Копия тестовых данных, чтобы каждый тест работал со своим экземпляром."""
    import shutil

    target = tmp_path / "Telegram_Export"
    shutil.copytree(fixture_source, target)
    return target
