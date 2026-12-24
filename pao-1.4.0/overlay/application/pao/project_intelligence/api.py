"""Read-only API for local Project Intelligence comparisons."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Request

from pao.project_intelligence.identity import identity_record
from pao.project_intelligence.evolution import summarize_diff
from pao.version_analyzer.file_diff import compare_zip_archives

router = APIRouter(prefix="/api/intelligence", tags=["project-intelligence"])


def _scan(request: Request, scan_id: str | None) -> dict[str, Any]:
    data = request.app.state.service.db.load_scan(scan_id)
    if not data:
        raise HTTPException(404, "Скан не найден.")
    return data


def _source_file(source: Path, relative: str) -> Path:
    if not relative or "\x00" in relative:
        raise HTTPException(400, "Укажите относительный путь файла.")
    candidate = (source / relative).resolve()
    try:
        candidate.relative_to(source.resolve())
    except ValueError:
        raise HTTPException(400, "Путь выходит за пределы SOURCE.") from None
    if not candidate.is_file():
        raise HTTPException(404, "Файл не найден в SOURCE.")
    return candidate


@router.get("/projects")
def intelligence_projects(request: Request, scan_id: str | None = None) -> dict[str, Any]:
    data = _scan(request, scan_id)
    source = str(data.get("source") or "")
    projects = []
    for project in data.get("projects", []):
        name = str(project.get("name") or "UNKNOWN")
        files = [f for f in data.get("files", []) if f.get("project") == name]
        identities = [identity_record(source, name, str(f.get("rel_path") or ""),
                                      f.get("sha256")) for f in files]
        projects.append({
            **project,
            "identity": identity_record(source, name, "."),
            "file_identities": identities,
            "file_count": len(files),
        })
    return {"scan_id": data.get("scan_id"), "source_id": identity_record(source, "SOURCE", ".")["source_id"],
            "projects": projects,
            "identity_method": "Local deterministic IDs scoped to canonical SOURCE path and project name."}


@router.post("/compare")
def intelligence_compare(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    data = _scan(request, payload.get("scan_id") or None)
    source = Path(str(data.get("source") or "")).resolve()
    if not source.is_dir():
        raise HTTPException(400, "Папка SOURCE недоступна.")
    old_path = _source_file(source, str(payload.get("old_path") or ""))
    new_path = _source_file(source, str(payload.get("new_path") or ""))
    if old_path.suffix.lower() != ".zip" or new_path.suffix.lower() != ".zip":
        raise HTTPException(400, "Для сравнения архивов 1.4.0 пока поддерживаются ZIP-файлы.")
    try:
        diff = compare_zip_archives(old_path, new_path)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        raise HTTPException(400, f"Не удалось безопасно сравнить ZIP: {exc}") from exc
    return {
        "scan_id": data.get("scan_id"),
        "from_file": str(old_path.relative_to(source).as_posix()),
        "to_file": str(new_path.relative_to(source).as_posix()),
        "diff": diff,
        "evolution": summarize_diff(diff),
    }


import zipfile
