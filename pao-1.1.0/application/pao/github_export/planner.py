"""GitHub Export Planner v1.0: только план и рекомендации, без отправки в GitHub."""

from __future__ import annotations

import fnmatch
import re
from pathlib import PurePosixPath
from typing import Any

from pao.core.utils import now_iso
from pao.version_analyzer.analyzer import version_sort_key

EXCLUDED_DIRS = {".git", ".github", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".idea", ".vscode", ".cache", "coverage", ".pytest_cache", "tmp", "temp"}
EXCLUDED_NAMES = {".ds_store", "thumbs.db", "desktop.ini", ".env", ".env.local", ".env.production", "id_rsa", "id_rsa.pub"}
EXCLUDED_PATTERNS = ("*.log", "*.tmp", "*.temp", "*.bak", "*.swp", "*.pyc", "*.pyo", "*.class", "*.o", "*.a", "*.dll", "*.exe", "*.so", "*.dylib", "*.pem", "*.key", "*.p12", "*.pfx", "*secret*", "*credential*", "*.zip", "*.rar", "*.7z", "*.tar", "*.gz", "*.tgz")
GENERIC_IGNORE = {".gitignore", ".editorconfig"}


def _exclusion_reason(rel_path: str) -> str | None:
    parts = [part.lower() for part in PurePosixPath(rel_path).parts]
    name = parts[-1] if parts else ""
    for part in parts[:-1]:
        if part in EXCLUDED_DIRS:
            return f"служебная папка «{part}»"
    if name in EXCLUDED_NAMES:
        return f"служебный или секретный файл «{name}»"
    for pattern in EXCLUDED_PATTERNS:
        if fnmatch.fnmatch(name, pattern):
            if name.endswith((".zip", ".rar", ".7z", ".tar", ".gz", ".tgz")):
                return "архив: требуется ручная распаковка и проверка перед добавлением в репозиторий"
            if any(word in name for word in ("secret", "credential", ".pem", ".key")):
                return "потенциально секретный файл: исключён из плана"
            return f"временный/служебный файл по шаблону «{pattern}»"
    return None


def _target_path(project: str, rel_path: str) -> str:
    parts = PurePosixPath(rel_path).parts
    # Если файл лежит в папке проекта верхнего уровня, убираем её из целевого пути.
    if len(parts) > 1 and re.sub(r"[^a-zа-яё0-9]+", "_", parts[0].lower()).strip("_") in {
        re.sub(r"[^a-zа-яё0-9]+", "_", project.lower()).strip("_"),
        project.lower(),
    }:
        parts = parts[1:]
    cleaned = [re.sub(r"[^\w.\-А-Яа-яЁё ]+", "_", part, flags=re.UNICODE).strip() or "_" for part in parts]
    return "/".join(cleaned[:12])


def _project_files(data: dict[str, Any], project: str) -> list[dict[str, Any]]:
    return [f for f in data.get("files", []) if f.get("project") == project]


def _file_versions(record: dict[str, Any]) -> set[str]:
    versions = {v.get("version") for v in record.get("versions", []) if v.get("version")}
    archive = record.get("archive") or {}
    versions |= {v.get("version") for v in archive.get("versions", []) if v.get("version")}
    return versions


def plan_for_project(result: dict[str, Any], project: str, version: str | None = None,
                     selected_files: list[str] | None = None) -> dict[str, Any]:
    """Формирует план импорта для будущего GitHub Builder. Ничего не отправляет и не меняет."""
    files = _project_files(result, project)
    project_info = next((p for p in result.get("projects", []) if p.get("name") == project), {})
    available_versions = list(project_info.get("version_names", []))
    if not available_versions:
        seen: set[str] = set()
        for record in files:
            for value in _file_versions(record):
                if value not in seen:
                    seen.add(value)
        available_versions = sorted(seen, key=version_sort_key, reverse=True)
    selected = set(selected_files) if selected_files else None
    files_to_add: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    warnings: list[str] = []
    if not version:
        warnings.append("Версия не выбрана. План показывает предварительный набор файлов проекта; перед импортом выберите конкретную версию вручную.")
    if not files:
        warnings.append("В проекте нет файлов для планирования.")
    for record in files:
        rel_path = record["rel_path"]
        reason = _exclusion_reason(rel_path)
        if reason:
            excluded.append({"rel_path": rel_path, "name": record.get("name"), "size": record.get("size"), "reason": reason})
            continue
        if selected is not None and rel_path not in selected and record.get("id") not in selected:
            excluded.append({"rel_path": rel_path, "name": record.get("name"), "size": record.get("size"), "reason": "файл не выбран пользователем"})
            continue
        file_versions = _file_versions(record)
        if version and version not in file_versions:
            excluded.append({
                "rel_path": rel_path, "name": record.get("name"), "size": record.get("size"),
                "reason": f"не относится к выбранной версии {version} (версии файла: {', '.join(sorted(file_versions)) or 'не указаны'})",
            })
            continue
        target = _target_path(project, rel_path)
        files_to_add.append({
            "rel_path": rel_path, "id": record.get("id"), "target_path": target, "name": record.get("name"),
            "size": record.get("size"), "sha256": record.get("sha256"), "versions": sorted(file_versions),
            "action": "add", "note": "Будет добавлен как новый файл; конфликты имён с целевым репозиторием проверяются на этапе GitHub Builder.",
        })
    if any(not _exclusion_reason(f["rel_path"]) for f in files) and not files_to_add and version:
        warnings.append("Для выбранной версии не найдено подходящих файлов (возможно, изменения находятся только внутри ZIP-архивов, которые исключены до ручной распаковки).")
    manifest = {
        "project": project, "version": version, "generated_at": now_iso(), "mode": "plan_only",
        "files": [{"path": f["target_path"], "source_rel_path": f["rel_path"], "sha256": f["sha256"], "size": f["size"]} for f in files_to_add],
        "excluded_count": len(excluded), "versions_available": available_versions,
    }
    return {
        "mode": "plan_only", "github_write_allowed": False, "project": project, "version": version,
        "version_selection_required": not bool(version), "available_versions": available_versions,
        "created_at": now_iso(), "files_to_add": files_to_add,
        "files_to_replace": [],  # Заполняется будущим GitHub Builder после сравнения с целевым репозиторием.
        "excluded": excluded, "warnings": warnings, "manifest": manifest,
        "note": "Версия 1.0 не отправляет файлы в GitHub. Это предварительный план: выберите проект, версию и файлы, проверьте исключения и только затем используйте GitHub Builder.",
    }


def build_plans(result: dict[str, Any]) -> list[dict[str, Any]]:
    return [plan_for_project(result, project["name"]) for project in result.get("projects", [])]
