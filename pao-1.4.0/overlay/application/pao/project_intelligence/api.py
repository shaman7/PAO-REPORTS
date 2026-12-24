"""Read-only comparison and source-scoped decision API for Project Intelligence."""
from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Request

from pao.project_intelligence.decisions import connect, get_decision, list_excluded, set_decision
from pao.project_intelligence.evolution import summarize_diff
from pao.project_intelligence.identity import identity_record
from pao.version_analyzer.file_diff import compare_zip_archives

router = APIRouter(prefix="/api/intelligence", tags=["project-intelligence"])


def _scan(request: Request, scan_id: str | None) -> dict[str, Any]:
    data = request.app.state.service.db.load_scan(scan_id)
    if not data:
        raise HTTPException(404, "Скан не найден.")
    return data


def _source_file(source: Path, relative: str) -> Path:
    if not relative or "\\x00" in relative:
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
    source_identity = identity_record(source, "SOURCE", ".")["source_id"]
    conn = connect(Path(request.app.state.service.data_dir))
    projects = []
    try:
        for project in data.get("projects", []):
            name = str(project.get("name") or "UNKNOWN")
            project_identity = identity_record(source, name, ".")
            project_decision = get_decision(conn, "project", project_identity["project_id"])
            files = []
            for record in data.get("files", []):
                if record.get("project") != name:
                    continue
                rel = str(record.get("rel_path") or "")
                identity = identity_record(source, name, rel, record.get("sha256"))
                file_decision = get_decision(conn, "file", identity["file_id"])
                files.append({
                    "name": record.get("name"), "rel_path": rel, "kind": record.get("kind"),
                    "size": record.get("size"), "sha256": record.get("sha256"),
                    **identity, "file_excluded": bool(file_decision.get("excluded")),
                    "excluded": bool(project_decision.get("excluded") or file_decision.get("excluded")),
                    "reason": file_decision.get("reason") or project_decision.get("reason", ""),
                })
            projects.append({
                **project, **project_identity,
                "excluded": bool(project_decision.get("excluded")),
                "reason": project_decision.get("reason", ""),
                "file_count": len(files), "files": files,
            })
        return {"scan_id": data.get("scan_id"), "source_id": source_identity,
                "projects": projects,
                "identity_method": "Local deterministic IDs scoped to canonical SOURCE path and project name."}
    finally:
        conn.close()


@router.get("/excluded")
def intelligence_excluded(request: Request, scan_id: str | None = None) -> dict[str, Any]:
    data = _scan(request, scan_id)
    source = str(data.get("source") or "")
    source_id = identity_record(source, "SOURCE", ".")["source_id"]
    conn = connect(Path(request.app.state.service.data_dir))
    try:
        return {"scan_id": data.get("scan_id"), "source_id": source_id,
                "items": list_excluded(conn, source_id)}
    finally:
        conn.close()


@router.put("/decision")
def intelligence_set_decision(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    data = _scan(request, payload.get("scan_id") or None)
    scope = str(payload.get("scope") or "")
    if scope not in {"project", "file"}:
        raise HTTPException(400, "scope должен быть project или file.")
    source = str(data.get("source") or "")
    source_id = identity_record(source, "SOURCE", ".")["source_id"]
    identity_id = str(payload.get("identity_id") or "")
    project_name = str(payload.get("project_name") or "")
    item_path = str(payload.get("item_path") or "")
    label = str(payload.get("label") or "")
    if scope == "project":
        project = next((p for p in data.get("projects", []) if p.get("name") == project_name), None)
        if not project:
            raise HTTPException(404, "Проект не найден в текущем скане.")
        expected = identity_record(source, project_name, ".")["project_id"]
    else:
        record = next((f for f in data.get("files", [])
                       if f.get("project") == project_name and f.get("rel_path") == item_path), None)
        if not record:
            raise HTTPException(404, "Файл не найден в текущем скане.")
        expected = identity_record(source, project_name, item_path, record.get("sha256"))["file_id"]
    if identity_id != expected:
        raise HTTPException(400, "Идентификатор не соответствует выбранному SOURCE и объекту.")
    excluded = payload.get("excluded") is True
    conn = connect(Path(request.app.state.service.data_dir))
    try:
        result = set_decision(conn, scope=scope, identity_id=identity_id, source_id=source_id,
                              project_name=project_name, item_path=item_path, label=label,
                              excluded=excluded, reason=str(payload.get("reason") or ""))
        return {"saved": True, **result}
    finally:
        conn.close()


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
        "from_file": old_path.relative_to(source).as_posix(),
        "to_file": new_path.relative_to(source).as_posix(),
        "diff": diff,
        "evolution": summarize_diff(diff),
    }
