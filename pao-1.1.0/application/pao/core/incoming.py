"""Безопасное формирование INCOMING только по явному подтверждению пользователя."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

from pao.core.utils import now_iso, sha256_file

WINDOWS_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
UNSAFE_SEGMENT_RE = re.compile(r"[^\w.\-А-Яа-яЁё ]+", re.UNICODE)


def _safe_segment(value: str, fallback: str = "file") -> str:
    cleaned = UNSAFE_SEGMENT_RE.sub("_", value).strip(" .")
    if not cleaned or cleaned in {".", ".."}:
        cleaned = fallback
    if cleaned.split(".")[0].lower() in WINDOWS_RESERVED:
        cleaned = "_" + cleaned
    return cleaned[:180]


def _safe_rel_parts(rel_path: str) -> list[str]:
    parts = []
    for raw in rel_path.replace("\\", "/").split("/"):
        if raw in ("", ".", ".."):
            continue
        if ":" in raw:
            raw = raw.replace(":", "_")
        parts.append(_safe_segment(raw))
    return parts or ["file"]


def _unique_destination(path: Path) -> Path:
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    for index in range(2, 100000):
        candidate = path.with_name(f"{stem} ({index}){suffix}")
        if not candidate.exists():
            return candidate
    raise OSError(f"Не удалось подобрать уникальное имя для {path}")


def _copy_new_file(source: Path, destination: Path) -> Path:
    """Копирует потоково в новый файл, никогда не перезаписывая существующий."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(100000):
        destination = _unique_destination(destination)
        try:
            with source.open("rb") as src, destination.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
                dst.flush()
                os.fsync(dst.fileno())
            try:
                stat = source.stat()
                os.utime(destination, (stat.st_atime, stat.st_mtime))
            except OSError:
                pass
            return destination
        except FileExistsError:
            continue
    raise OSError(f"Не удалось создать уникальный файл для {source}")


def _project_dir_name(name: str) -> str:
    if name == "UNKNOWN":
        return "UNKNOWN"
    return _safe_segment(name, "PROJECT").upper()


def _manifest_backup(project_dir: Path, manifest_path: Path) -> None:
    if not manifest_path.exists():
        return
    for index in range(1, 1000):
        suffix = "" if index == 1 else f"_{index}"
        backup = project_dir / f"manifest_previous{suffix}.json"
        if not backup.exists():
            try:
                shutil.copy2(manifest_path, backup)
            except OSError:
                pass
            return


def build_incoming(result: dict[str, Any], output: Path, *, confirmed: bool) -> dict[str, Any]:
    """Создаёт копии в OUTPUT/INCOMING. Требует confirmed=True; оригиналы не изменяются."""
    if not confirmed:
        raise PermissionError("Создание INCOMING требует явного подтверждения пользователя (confirmed=true).")
    output = Path(output)
    source = Path(result.get("source", ""))
    incoming = output / "INCOMING"
    if not source.exists():
        raise FileNotFoundError(f"Исходная папка недоступна: {source}")
    incoming_resolved = incoming.resolve()
    if source.resolve() == incoming_resolved or incoming_resolved in source.resolve().parents:
        raise PermissionError("Исходная папка находится внутри OUTPUT/INCOMING — копирование отменено для безопасности.")

    started = now_iso()
    by_project: dict[str, list[dict[str, Any]]] = {}
    for record in result.get("files", []):
        by_project.setdefault(record.get("project") or "UNKNOWN", []).append(record)

    project_summaries: list[dict[str, Any]] = []
    total_copied = total_present = total_errors = 0
    for project in sorted(by_project):
        records = by_project[project]
        project_dir = incoming / _project_dir_name(project)
        project_dir.mkdir(parents=True, exist_ok=True)
        files_manifest: list[dict[str, Any]] = []
        archives_manifest: list[dict[str, Any]] = []
        versions_manifest: list[dict[str, Any]] = []
        sha_list: list[dict[str, str]] = []
        copied = present = errors = 0
        project_errors: list[dict[str, str]] = []

        for record in records:
            rel_path = record.get("rel_path", "")
            original = source / rel_path
            original_resolved = original.resolve() if original.exists() else None
            source_resolved = source.resolve()
            if original.is_symlink() or (original_resolved and source_resolved not in original_resolved.parents):
                errors += 1
                project_errors.append({"rel_path": rel_path, "message": "Пропущено: символическая ссылка или путь вне SOURCE."})
                continue
            if not original.is_file():
                errors += 1
                project_errors.append({"rel_path": rel_path, "message": "Пропущено: оригинальный файл недоступен."})
                continue
            expected_sha = record.get("sha256")
            if not expected_sha:
                try:
                    expected_sha = sha256_file(original)
                except OSError as exc:
                    errors += 1
                    project_errors.append({"rel_path": rel_path, "message": f"Ошибка чтения оригинала: {exc}"})
                    continue
            parts = _safe_rel_parts(rel_path)
            base_target = project_dir.joinpath(*parts)
            if project_dir.resolve() not in base_target.resolve().parents:
                errors += 1
                project_errors.append({"rel_path": rel_path, "message": "Недопустимый путь назначения (path traversal)."})
                continue
            try:
                status = "copied"
                if base_target.exists() and base_target.is_file() and sha256_file(base_target) == expected_sha:
                    destination = base_target
                    status = "already_present"
                    present += 1
                else:
                    destination = _copy_new_file(original, base_target)
                    actual_sha = sha256_file(destination)
                    if actual_sha != expected_sha:
                        destination.unlink(missing_ok=True)
                        errors += 1
                        project_errors.append({"rel_path": rel_path, "message": "SHA-256 копии не совпал с оригиналом; копия удалена."})
                        continue
                    copied += 1
            except OSError as exc:
                errors += 1
                project_errors.append({"rel_path": rel_path, "message": f"Ошибка копирования: {exc}"})
                continue

            entry = {
                "original_rel_path": rel_path,
                "original_abs_path": str(original),
                "original_name": record.get("name") or Path(rel_path).name,
                "incoming_rel_path": str(destination.relative_to(output).as_posix()),
                "copied_name": destination.name,
                "renamed": destination.name != (record.get("name") or Path(rel_path).name),
                "status": status,
                "size": record.get("size"),
                "sha256": expected_sha,
                "kind": record.get("kind"),
                "project": project,
                "classification_source": record.get("classification_source"),
                "needs_review": bool(record.get("needs_review")),
                "versions": sorted({v.get("version") for v in record.get("versions", []) if v.get("version")}),
            }
            files_manifest.append(entry)
            sha_list.append({"path": entry["incoming_rel_path"], "sha256": expected_sha})
            if record.get("kind") == "archive" or (record.get("ext") in {".zip", ".rar", ".7z", ".tar", ".gz", ".tgz"}):
                archives_manifest.append({
                    "original_rel_path": rel_path, "incoming_rel_path": entry["incoming_rel_path"],
                    "sha256": expected_sha, "archive": record.get("archive") or {},
                })
            for version in record.get("versions", []):
                versions_manifest.append({**version, "source_file": rel_path})

        manifest = {
            "project": project,
            "classification": "manual" if any(r.get("classification_source") == "manual" for r in records) else "automatic",
            "review_required": any(bool(r.get("needs_review")) for r in records),
            "scan_id": result.get("scan_id"),
            "generated_at": now_iso(),
            "source_root": str(source),
            "project_dir": str(project_dir),
            "files": files_manifest,
            "archives": archives_manifest,
            "versions": versions_manifest,
            "sha256": sha_list,
            "errors": project_errors,
            "notice": "Файлы скопированы без изменения оригиналов. Существующие файлы не перезаписывались.",
        }
        manifest_path = project_dir / "manifest.json"
        _manifest_backup(project_dir, manifest_path)
        temp_path = project_dir / "manifest.json.tmp"
        temp_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp_path, manifest_path)
        total_copied += copied
        total_present += present
        total_errors += errors
        project_summaries.append({
            "project": project, "dir": str(project_dir), "manifest": str(manifest_path),
            "copied": copied, "already_present": present, "errors": errors,
            "files": len(files_manifest), "archives": len(archives_manifest),
        })

    return {
        "created": True, "confirmed": True, "started_at": started, "finished_at": now_iso(),
        "incoming_dir": str(incoming), "total_copied": total_copied, "total_already_present": total_present,
        "total_errors": total_errors, "projects": project_summaries,
        "notice": "Копии созданы в OUTPUT/INCOMING. Оригиналы не изменялись и не перемещались. Повторный запуск не перезаписывает файлы.",
    }


def incoming_plan(result: dict[str, Any]) -> dict[str, Any]:
    """Предварительный план без копирования (используется до подтверждения)."""
    plan: dict[str, dict[str, Any]] = {}
    for project in result.get("projects", []):
        plan[project["name"]] = {
            "project": project["name"], "files": project.get("files_count", 0), "zips": project.get("zips", 0),
            "html": project.get("html", 0), "images": project.get("images", 0),
            "versions": project.get("version_names", []), "review_required": project.get("review_required", True),
        }
    if (result.get("counts") or {}).get("unknown") and "UNKNOWN" not in plan:
        plan["UNKNOWN"] = {"project": "UNKNOWN", "files": result["counts"]["unknown"], "versions": [], "review_required": True}
    return {
        "created": False,
        "incoming_dir": str(Path(result.get("output", "")) / "INCOMING"),
        "projects": list(plan.values()),
        "notice": "Предварительный план. Копии в INCOMING создаются только после отдельного подтверждения пользователя (POST /api/incoming с confirmed=true).",
    }
