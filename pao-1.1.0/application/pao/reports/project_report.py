"""Отчёт по одному проекту (HTML) в OUTPUT/REPORTS/projects."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pao.core.utils import fmt_size, now_iso, safe_filename
from pao.github_export.planner import plan_for_project
from pao.reports.generator import _file_view, _master_html, _recommendations


def generate_project_report(result: dict[str, Any], project: str, output: Path) -> Path:
    output = Path(output)
    directory = output / "REPORTS" / "projects"
    directory.mkdir(parents=True, exist_ok=True)
    files = [f for f in result.get("files", []) if f.get("project") == project]
    if not files:
        raise ValueError(f"В проекте {project} нет файлов.")
    info = next((p for p in result.get("projects", []) if p.get("name") == project), None)
    if info is None:
        info = {
            "name": project, "title": project, "description": "Файлы, не отнесённые к известным проектам.",
            "files_count": len(files), "size": sum(int(f.get("size") or 0) for f in files),
            "zips": sum(1 for f in files if f.get("kind") == "archive"),
            "html": sum(1 for f in files if f.get("kind") == "html"),
            "images": sum(1 for f in files if f.get("kind") == "image"),
            "version_names": [], "confidence": 0.0, "review_required": True, "review_count": len(files),
        }
    versions = [v for v in result.get("versions", []) if v.get("project") == project]
    comparisons = [c for c in result.get("comparisons", []) if c.get("project") == project]
    rel_paths = {f.get("rel_path") for f in files}
    duplicates = []
    for group in result.get("duplicates", []):
        members = [m for m in group.get("files", []) if m.get("rel_path") in rel_paths]
        if members:
            duplicates.append({**group, "files": members})

    project_list = [info]
    if project != "UNKNOWN":
        others = [p for p in result.get("projects", []) if p.get("name") != project]
        project_list.append({
            "name": "Другие проекты",
            "title": "Другие классифицированные проекты скана (для контекста)",
            "description": "Сводная группа остальных проектов; это не категория UNKNOWN. Подробности — в MASTER_REPORT.html.",
            "files_count": sum(int(p.get("files_count") or 0) for p in others),
            "zips": sum(int(p.get("zips") or 0) for p in others),
            "html": sum(int(p.get("html") or 0) for p in others),
            "images": sum(int(p.get("images") or 0) for p in others),
            "version_names": [], "confidence": 0.0, "review_required": False,
        })
    counts = {
        "files": len(files), "projects": 1, "versions": len({v.get("version") for v in versions}),
        "duplicate_files": sum(len(g["files"]) for g in duplicates),
        "unknown": len(files) if project == "UNKNOWN" else 0,
        "needs_review": sum(1 for f in files if f.get("needs_review")),
        "errors": sum(1 for f in files if f.get("error")),
    }
    view_result = {
        **result, "files": files, "projects": [info], "versions": versions,
        "comparisons": comparisons, "duplicates": duplicates, "counts": counts,
    }
    recommendations = _recommendations(view_result)
    plan = plan_for_project(result, project)
    data = {
        "application": result.get("application", "Project Archive Organizer"),
        "version": result.get("version", ""),
        "report_title": f"PAO — отчёт по проекту {project}",
        "generated_at": now_iso(),
        "summary": {
            "scan_id": result.get("scan_id"), "status": result.get("status"),
            "started_at": result.get("started_at"), "finished_at": result.get("finished_at"),
            "duration_seconds": result.get("duration_seconds"), "source": result.get("source"),
            "output": result.get("output"), "total_files": len(files),
            "total_size": sum(int(f.get("size") or 0) for f in files),
            "total_size_human": fmt_size(sum(int(f.get("size") or 0) for f in files)),
            "counts": counts,
        },
        "projects": project_list,
        "files": [_file_view(f) for f in files],
        "versions": versions, "comparisons": comparisons, "duplicates": duplicates,
        "unknown": [
            {k: f.get(k) for k in ("id", "name", "rel_path", "size", "sha256", "kind", "ext")}
            for f in files if project == "UNKNOWN"
        ],
        "errors": [e for e in result.get("errors", []) if any(str(e.get("path", "")).startswith(p) for p in rel_paths)],
        "warnings": result.get("warnings", []),
        "notes": result.get("notes", []) + [
            f"Отчёт сформирован по проекту {project}. Полный перечень файлов проекта — в MASTER_REPORT.json и FILE_INVENTORY.csv.",
        ],
        "recommendations": recommendations,
        "github_export_plans": [plan],
    }
    filename = f"PROJECT_{safe_filename(project)}_REPORT.html"
    path = directory / filename
    path.write_text(_master_html(data), encoding="utf-8")
    return path
