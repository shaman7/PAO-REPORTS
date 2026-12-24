"""Классификация файлов по расширению (без анализа содержимого)."""

from __future__ import annotations

from pathlib import PurePosixPath

EXT_KINDS: dict[str, str] = {}

def _add(kind: str, *exts: str) -> None:
    for ext in exts:
        EXT_KINDS[ext] = kind

_add("archive", ".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz")
_add("html", ".html", ".htm", ".xhtml")
_add("style", ".css", ".scss", ".sass", ".less")
_add("script", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx")
_add("image", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".tif", ".tiff", ".heic", ".ico")
_add("document", ".md", ".txt", ".pdf", ".doc", ".docx", ".rtf", ".odt", ".xls", ".xlsx", ".ppt", ".pptx", ".epub")
_add("code", ".py", ".ino", ".pde", ".c", ".h", ".cpp", ".hpp", ".cs", ".java", ".kt", ".go", ".rs", ".rb", ".php", ".sh", ".bash", ".ps1", ".lua", ".sql")
_add("config", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".properties", ".env", ".xml")
_add("data", ".csv", ".tsv", ".db", ".sqlite", ".sqlite3", ".bin", ".dat")

TEXT_KINDS = {"html", "style", "script", "document", "code", "config", "data"}
TEXT_EXTS = {".md", ".txt", ".rst", ".html", ".htm", ".css", ".js", ".json", ".ini", ".cfg", ".conf", ".yaml", ".yml", ".toml", ".py", ".c", ".cpp", ".h", ".ino", ".sh", ".xml", ".properties"}
ZIP_EXTS = {".zip"}
UNSUPPORTED_ARCHIVE_EXTS = {".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz"}


def file_kind(name: str) -> tuple[str, str]:
    """Возвращает (расширение, категория)."""
    ext = PurePosixPath(name).suffix.lower()
    return ext, EXT_KINDS.get(ext, "other")


def is_text_candidate(ext: str) -> bool:
    return ext in TEXT_EXTS
