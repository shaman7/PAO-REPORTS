"""Настройки и ограничения PAO. Значения не требуют сети или платных сервисов."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pao import __version__


@dataclass(frozen=True)
class Limits:
    """Предохранители анализа: защищают от бомб, гигантских файлов и зависаний."""

    archive_max_members: int = 5000
    archive_max_uncompressed: int = 2 * 1024 * 1024 * 1024
    archive_max_ratio: float = 200.0
    archive_read_limit: int = 256 * 1024
    archive_compare_limit: int = 5000
    text_analyze_limit: int = 512 * 1024
    html_analyze_limit: int = 2 * 1024 * 1024
    similarity_max_files: int = 2000
    similarity_max_bytes: int = 384 * 1024
    hash_chunk_size: int = 1024 * 1024
    progress_every: int = 25


LIMITS = Limits()
OUTPUT_SUBDIRS = ("REPORTS", "DATABASE", "LOGS")


class PaoError(Exception):
    """Базовая ошибка приложения с понятным пользователю текстом."""


class ScanCancelled(PaoError):
    """Сканирование остановлено пользователем."""


class UnsafeOutputError(PaoError):
    """Выходная папка конфликтует с источником или системным расположением."""


def ensure_output_dirs(output: Path) -> None:
    """Создаёт служебные каталоги OUTPUT, не затрагивая SOURCE."""
    for name in OUTPUT_SUBDIRS:
        (output / name).mkdir(parents=True, exist_ok=True)


def is_relative_to(path: Path, parent: Path) -> bool:
    """Портативная проверка вложенности (Python 3.11+)."""
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except (ValueError, OSError):
        return False


def validate_paths(source: Path, output: Path) -> tuple[Path, Path]:
    """Проверяет папки до начала любых изменений."""
    source = source.expanduser()
    output = output.expanduser()
    if not source.exists() or not source.is_dir():
        raise PaoError(f"Папка источника не найдена: {source}")
    if output.exists() and not output.is_dir():
        raise PaoError(f"Путь результата не является папкой: {output}")
    if source.resolve() == output.resolve():
        raise PaoError("Папка результата не должна совпадать с папкой источника.")
    if is_relative_to(output, source):
        raise PaoError("Папка результата не должна находиться внутри папки источника.")
    if is_relative_to(source, output):
        raise PaoError("Папка источника не должна находиться внутри папки результата.")
    return source.resolve(), output.resolve()


def app_version() -> str:
    return __version__
