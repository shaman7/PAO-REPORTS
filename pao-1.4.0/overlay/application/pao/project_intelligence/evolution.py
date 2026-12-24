"""Explainable evolution summaries built from deterministic diff evidence."""
from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any


def summarize_diff(diff: dict[str, Any]) -> dict[str, Any]:
    added = list(diff.get("added", []))
    removed = list(diff.get("removed", []))
    changed = list(diff.get("changed", []))
    evidence = []
    for path in added:
        evidence.append({"kind": "file_added", "path": path, "confidence": "high"})
    for path in removed:
        evidence.append({"kind": "file_removed", "path": path, "confidence": "high"})
    for item in changed:
        path = str(item.get("path", ""))
        suffix = PurePosixPath(path).suffix.lower()
        category = "source" if suffix in {".py", ".js", ".ts", ".c", ".cpp", ".h", ".hpp", ".ino", ".rs", ".go"} else (
            "configuration" if suffix in {".toml", ".ini", ".yaml", ".yml", ".json", ".env"} else
            "documentation" if suffix in {".md", ".rst", ".txt"} else "other")
        symbols = item.get("python_symbols", {})
        evidence.append({"kind": "file_changed", "path": path, "category": category,
                         "python_structure": symbols if symbols else None,
                         "confidence": "high" if item.get("old_sha256") and item.get("new_sha256") else "low"})
    return {
        "summary": {"added_files": len(added), "removed_files": len(removed),
                    "changed_files": len(changed)},
        "evidence": evidence,
        "limitations": [
            "Изменение файла не равно доказанному изменению пользовательской функции.",
            "Кандидаты переименования требуют подтверждения человеком.",
            "Анализ не запускает код и не использует внешние AI-сервисы.",
        ],
    }
