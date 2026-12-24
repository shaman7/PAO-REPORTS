"""Общие безопасные утилиты: SHA-256, имена, JSON, время."""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pao.core.config import LIMITS

SAFE_NAME_RE = re.compile(r"[^\w.\-А-Яа-яЁё ]+", re.UNICODE)
PROJECT_NAME_RE = re.compile(r"^[A-Za-z0-9_\-А-Яа-яЁё ]{1,48}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path, chunk_size: int | None = None) -> str:
    """Потоковый SHA-256: файл никогда не читается целиком в память."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size or LIMITS.hash_chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_filename(name: str, fallback: str = "file") -> str:
    """Убирает разделители пути и управляющие символы из одного сегмента имени."""
    name = name.replace("\\", "/").split("/")[-1].strip()
    name = SAFE_NAME_RE.sub("_", name).strip(" .")
    if name in ("", ".", ".."):
        return fallback
    return name[:180]


def safe_project_dir(name: str) -> str:
    cleaned = SAFE_NAME_RE.sub("_", name.strip()).strip(" .")
    cleaned = cleaned.replace("..", "_")
    return (cleaned or "UNKNOWN")[:64]


def valid_project_name(name: str) -> bool:
    return bool(PROJECT_NAME_RE.fullmatch(name.strip())) and name.strip() != "UNKNOWN"


def ensure_within(base: Path, candidate: Path) -> Path:
    """Защита от path traversal: итоговый путь обязан остаться внутри base."""
    base_r = base.resolve()
    target = (base_r / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
    target.relative_to(base_r)
    return target


def unique_path(directory: Path, filename: str) -> Path:
    """Возвращает свободное имя, не перезаписывая существующие файлы."""
    directory.mkdir(parents=True, exist_ok=True)
    candidate = directory / safe_filename(filename)
    if not candidate.exists():
        return candidate
    stem, suffix = candidate.stem, candidate.suffix
    for number in range(2, 100000):
        candidate = directory / f"{stem}__{number}{suffix}"
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"Не удалось подобрать уникальное имя в {directory}")


def copy_file_no_overwrite(source: Path, directory: Path, filename: str) -> tuple[Path, str]:
    """Копирует файл без перезаписи. Возвращает (путь, статус copied/existing/renamed)."""
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / safe_filename(filename)
    if target.exists():
        try:
            if target.is_file() and target.stat().st_size == source.stat().st_size:
                if sha256_file(target) == sha256_file(source):
                    return target, "existing"
        except OSError:
            pass
        target = unique_path(directory, filename)
        status = "renamed"
    else:
        status = "copied"
    with source.open("rb") as src, target.open("xb") as dst:
        while True:
            chunk = src.read(LIMITS.hash_chunk_size)
            if not chunk:
                break
            dst.write(chunk)
    try:
        os.utime(target, (source.stat().st_atime, source.stat().st_mtime))
    except OSError:
        pass
    return target, status


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def fmt_size(size: int) -> str:
    value = float(size)
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if value < 1024 or unit == "ТБ":
            return f"{value:.0f} {unit}" if unit == "Б" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} Б"
