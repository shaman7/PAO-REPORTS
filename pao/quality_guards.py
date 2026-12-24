"""Conservative quality guards for PAO 1.1.0.

These helpers keep evidence scopes separate: a container archive's own identity
is not inferred from arbitrary files stored inside it. Version candidates are
accepted only when the source provides project-version context.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Iterable

_VERSION = re.compile(
    r"(?<![A-Za-z0-9])v?(\d{1,4})\.(\d{1,4})(?:\.(\d{1,5}))?"
    r"(?:[-+.]?(?:alpha|beta|rc|pre|dev)[-.]?\d*)?(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_CONTEXT = re.compile(
    r"\b(version|release|firmware|build|верси[яи]|релиз|прошивк[аи])\b",
    re.IGNORECASE,
)
_EXCLUDED = re.compile(
    r"\b(apache\s+license|spdx|copyright|license|licensed|"
    r"dependency|dependencies|third.party|third_party|library|"
    r"зависимост[ьи]|лицензи[яи])\b",
    re.IGNORECASE,
)
_VERSION_FILES = {
    "version", "version.txt", "version.json", "changelog", "changelog.md",
    "changes.md", "pyproject.toml", "package.json", "platformio.ini",
}


def version_candidates(text: str, source_path: str = "") -> list[dict[str, object]]:
    """Return contextual version mentions; never treat a bare number as a release.

    CHANGELOG headings and canonical project metadata files are trusted
    contexts. License/copyright/dependency lines are always excluded.
    """
    path = PurePosixPath(source_path.replace("\\", "/"))
    trusted_file = path.name.lower() in _VERSION_FILES
    found: list[dict[str, object]] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if _EXCLUDED.search(line):
            continue
        contextual = trusted_file or bool(_CONTEXT.search(line))
        if not contextual:
            continue
        for match in _VERSION.finditer(line):
            raw = match.group(0).rstrip(".,;:")
            # Avoid treating protocol numbers or dates as project releases.
            if re.search(r"\b(?:https?|ipv\d)\s*[:/]", line, re.I):
                continue
            found.append({
                "version": raw,
                "line": line_no,
                "source": source_path,
                "evidence": "metadata_file" if trusted_file else "version_context",
            })
    return found


def archive_evidence(archive_path: str, embedded_paths: Iterable[str]) -> dict[str, object]:
    """Keep the outer archive identity separate from embedded project evidence."""
    outer_name = PurePosixPath(archive_path.replace("\\", "/")).name
    embedded = sorted({str(p).replace("\\", "/") for p in embedded_paths})
    return {
        "archive": outer_name,
        "archive_stem": PurePosixPath(outer_name).stem,
        "embedded_paths": embedded,
        "embedded_project_candidates": sorted({
            PurePosixPath(p).parts[0] for p in embedded
            if len(PurePosixPath(p).parts) > 1
        }),
        "classification_scope": "outer_archive_name",
        "content_scope": "embedded_inventory_only",
    }


def duplicate_relation(left_sha256: str | None, right_sha256: str | None,
                       left_size: int | None = None,
                       right_size: int | None = None) -> str:
    """Distinguish proven byte-identical files from weak similarity signals."""
    if left_sha256 and right_sha256:
        return "exact_duplicate" if left_sha256.lower() == right_sha256.lower() else "different_content"
    if left_size is not None and right_size is not None and left_size == right_size:
        return "same_size_unverified"
    return "unknown"


def scoped_unknown_counts(records: Iterable[dict[str, object]]) -> dict[str, dict[str, int]]:
    """Count UNKNOWN items inside their own report scope instead of global totals."""
    result: dict[str, dict[str, int]] = {}
    for item in records:
        scope = str(item.get("scope") or item.get("project") or "UNASSIGNED")
        bucket = result.setdefault(scope, {"total": 0, "unknown": 0})
        bucket["total"] += 1
        if str(item.get("classification", "")).upper() == "UNKNOWN":
            bucket["unknown"] += 1
    return result
