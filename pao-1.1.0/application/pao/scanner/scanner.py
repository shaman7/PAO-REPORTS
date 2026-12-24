"""Рекурсивный сканер: метаданные, потоковый SHA-256, ошибки доступа."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from pao.core.config import LIMITS, ScanCancelled
from pao.core.models import FileRecord, make_file_id
from pao.core.utils import now_iso, sha256_file
from pao.scanner.kinds import file_kind

ProgressCallback = Callable[[dict[str, Any]], None]


class FolderScanner:
    """Обходит папку без перехода по символическим ссылкам и без изменения файлов."""

    def __init__(self, source: Path) -> None:
        self.source = source.resolve()

    def _collect(self) -> tuple[list[tuple[Path, os.stat_result]], list[dict[str, str]]]:
        entries: list[tuple[Path, os.stat_result]] = []
        errors: list[dict[str, str]] = []
        for root, dirs, files in os.walk(self.source, topdown=True, followlinks=False):
            root_path = Path(root)
            kept_dirs: list[str] = []
            for dirname in sorted(dirs):
                child = root_path / dirname
                if child.is_symlink():
                    errors.append({"path": self._rel(child), "stage": "scan", "message": "Символическая ссылка на папку пропущена."})
                else:
                    kept_dirs.append(dirname)
            dirs[:] = kept_dirs
            for filename in sorted(files):
                path = root_path / filename
                try:
                    if path.is_symlink():
                        errors.append({"path": self._rel(path), "stage": "scan", "message": "Символическая ссылка пропущена."})
                        continue
                    stat = path.lstat()
                    if not path.is_file():
                        errors.append({"path": self._rel(path), "stage": "scan", "message": "Не является обычным файлом."})
                        continue
                    entries.append((path, stat))
                except OSError as exc:
                    errors.append({"path": self._rel(path), "stage": "scan", "message": f"Нет доступа к файлу: {exc}"})
        return entries, errors

    def _rel(self, path: Path) -> str:
        return path.relative_to(self.source).as_posix()

    def scan(self, cancel_event: Any | None = None, progress: ProgressCallback | None = None) -> tuple[list[dict[str, Any]], list[dict[str, str]], int]:
        entries, errors = self._collect()
        total = len(entries)
        results: list[dict[str, Any]] = []
        total_size = 0
        for index, (path, stat) in enumerate(entries, start=1):
            if cancel_event is not None and cancel_event.is_set():
                exc = ScanCancelled("Сканирование остановлено пользователем.")
                exc.partial = results  # type: ignore[attr-defined]
                exc.partial_errors = errors  # type: ignore[attr-defined]
                exc.total_planned = total  # type: ignore[attr-defined]
                raise exc
            rel = self._rel(path)
            ext, kind = file_kind(path.name)
            digest: str | None = None
            error: str | None = None
            try:
                digest = sha256_file(path)
            except OSError as exc:
                error = f"Не удалось прочитать файл: {exc}"
                errors.append({"path": rel, "stage": "hash", "message": error})
            mtime = datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(timespec="seconds")
            record = FileRecord(
                id=make_file_id(rel), rel_path=rel, name=path.name, parent=Path(rel).parent.as_posix(),
                ext=ext, size=stat.st_size, mtime=mtime, mtime_ts=stat.st_mtime, sha256=digest,
                kind=kind, error=error,
            ).to_dict()
            results.append(record)
            total_size += stat.st_size
            if progress and (index % LIMITS.progress_every == 0 or index == total):
                progress({"phase": "scan", "processed": index, "total": total, "current": rel})
        return results, errors, total_size


def current_timestamp() -> str:
    return now_iso()
