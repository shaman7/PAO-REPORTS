"""Извлечение версий из имён и текстов, сравнение состава ZIP-архивов.

1.1.0: строки лицензий, зависимостей и copyright не являются свидетельством
версии проекта. Версия из имени файла и из явного version-контекста учитывается
отдельно от случайных чисел в документации.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Any

SEMVER_RE = re.compile(
    r"(?<![A-Za-zА-Яа-я0-9])[vV]?(\d{1,3}(?:\.\d{1,3}){1,3})(?:[-_ ]?(HA|home[\s_-]?assistant|beta|alpha|rc\d*|stable))?(?![A-Za-zА-Яа-я0-9.])",
    re.IGNORECASE,
)
CHANGELOG_HEADING_RE = re.compile(
    r"^\s*#{1,3}\s*(?:\[?\s*)?(?:version\s+|release\s+|версия\s+)?[vV]?(\d{1,3}(?:\.\d{1,3}){1,3})",
    re.MULTILINE | re.IGNORECASE,
)
VERSION_CONTEXT_RE = re.compile(
    r"\b(?:version|версия|ver\.?|__version__|release|релиз|fw_version|firmware)\b",
    re.IGNORECASE,
)
EXCLUDED_EVIDENCE_RE = re.compile(
    r"\b(?:apache\s+license|spdx|copyright|license|licensed|dependency|"
    r"dependencies|third[\s_-]?party|library|libraries|лицензи[яи]|"
    r"зависимост[ьи])\b",
    re.IGNORECASE,
)
SUFFIX_MAP = {
    "ha": "HA", "homeassistant": "HA", "home assistant": "HA",
    "home-assistant": "HA", "home_assistant": "HA",
}


def normalize_version(raw: str, suffix: str | None = None) -> str:
    base = raw.strip().lstrip("vV")
    if suffix:
        cleaned = re.sub(r"[\s_-]+", " ", suffix.strip()).lower()
        label = SUFFIX_MAP.get(cleaned, cleaned.upper())
        base = f"{base} {label}"
    return base


def version_sort_key(version: str) -> tuple:
    """Условная сортировка: числовая часть, затем суффикс. Не означает 'лучшая версия'."""
    match = re.match(r"(\d+(?:\.\d+){0,3})(?:\s+(.*))?$", version.strip())
    if not match:
        return (1, (), version.lower())
    nums = tuple(int(part) for part in match.group(1).split("."))
    return (0, nums, (match.group(2) or "").lower())


def _excluded_line(line: str) -> bool:
    return bool(EXCLUDED_EVIDENCE_RE.search(line))


def extract_versions(
    filename: str, text: str = "", text_source: str = "", mode: str = "auto"
) -> list[dict[str, str]]:
    """Ищет версии в имени файла и только в достоверных текстовых контекстах."""
    found: dict[tuple[str, str], dict[str, str]] = {}
    stem = PurePosixPath(filename).stem
    for match in SEMVER_RE.finditer(stem):
        version = normalize_version(match.group(1), match.group(2))
        found[(version, "filename")] = {
            "version": version, "source": "filename", "evidence": match.group(0).strip(),
        }

    if not text:
        return list(found.values())

    lower_name = PurePosixPath(filename).name.lower()
    lines = text.splitlines()

    if lower_name in {"version", "version.txt", "version.json"} or lower_name.startswith("version."):
        for line in lines[:80]:
            if _excluded_line(line):
                continue
            for match in SEMVER_RE.finditer(line[:1000]):
                version = normalize_version(match.group(1), match.group(2))
                found[(version, "VERSION")] = {
                    "version": version, "source": "VERSION", "evidence": line.strip()[:160],
                }

    if lower_name.startswith("changelog") or lower_name in {"changes.md", "history.md"}:
        for match in CHANGELOG_HEADING_RE.finditer(text):
            line = match.group(0).strip()
            if _excluded_line(line):
                continue
            version = normalize_version(match.group(1))
            found[(version, "CHANGELOG")] = {
                "version": version, "source": "CHANGELOG", "evidence": line[:160],
            }

    for line in lines:
        # Canonical VERSION/CHANGELOG evidence was already recorded above.
        # Do not emit the same heading a second time under a generic text source.
        if lower_name.startswith("changelog") and CHANGELOG_HEADING_RE.match(line):
            continue
        if (lower_name.startswith("version") and SEMVER_RE.search(line)
                and not _excluded_line(line)):
            continue
        if _excluded_line(line) or not VERSION_CONTEXT_RE.search(line):
            continue
        for match in SEMVER_RE.finditer(line):
            version = normalize_version(match.group(1), match.group(2))
            if version in {"0.0.0", "0.0.0.0"}:
                continue
            source = text_source or "text"
            found[(version, source)] = {
                "version": version, "source": source, "evidence": line.strip()[:160],
            }
            if len(found) >= 40:
                break
        if len(found) >= 40:
            break
    return list(found.values())


def dedupe_versions(entries: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str]] = set()
    result: list[dict[str, str]] = []
    for entry in entries:
        key = (entry.get("version", ""), entry.get("source", ""))
        if key[0] and key not in seen:
            seen.add(key)
            result.append(entry)
    return result


def compare_archives(
    old_name: str, old_archive: dict[str, Any],
    new_name: str, new_archive: dict[str, Any],
) -> dict[str, Any]:
    """Сравнивает ZIP по именам, размерам и CRC32; это не побайтовая проверка."""
    def index(archive: dict[str, Any]) -> dict[str, tuple[int, int]]:
        result: dict[str, tuple[int, int]] = {}
        for member in archive.get("members", []):
            if member.get("is_dir"):
                continue
            result[member["name"]] = (
                int(member.get("size", 0)), int(member.get("crc", 0))
            )
        return result

    old, new = index(old_archive), index(new_archive)
    old_names, new_names = set(old), set(new)
    added = sorted(new_names - old_names)
    removed = sorted(old_names - new_names)
    changed = sorted(name for name in old_names & new_names if old[name] != new[name])
    same = sorted(name for name in old_names & new_names if old[name] == new[name])
    old_top = {n.split("/", 1)[0] for n in old_names if "/" in n}
    new_top = {n.split("/", 1)[0] for n in new_names if "/" in n}
    limit = 100

    def cap(items: list[str]) -> list[str]:
        return items[:limit]

    return {
        "from_file": old_name, "to_file": new_name,
        "added_count": len(added), "removed_count": len(removed),
        "changed_count": len(changed), "same_count": len(same),
        "added": cap(added), "removed": cap(removed),
        "changed": cap(changed), "same": cap(same),
        "lists_truncated": any(len(x) > limit for x in (added, removed, changed, same)),
        "structure_added": sorted(new_top - old_top),
        "structure_removed": sorted(old_top - new_top),
        "method": (
            "Сравнение по именам, размерам и CRC32 из ZIP-заголовков "
            "(не побайтовое сравнение распакованного кода)."
        ),
    }
