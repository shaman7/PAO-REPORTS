"""Локальный веб-сервер PAO (FastAPI): API и тёмная панель управления."""

from __future__ import annotations

import html
import os
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from pao import APP_NAME, __version__
from pao.core.config import PaoError
from pao.core.service import PaoService
from pao.github_export.planner import plan_for_project
from pao.reports.generator import REPORT_FILES

ROOT = Path(__file__).resolve().parents[2]
STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(data_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title=f"{APP_NAME} {__version__}", docs_url="/api/docs", redoc_url=None)
    service = PaoService(data_dir=data_dir)
    app.state.service = service

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    def error(message: str, status: int = 400) -> JSONResponse:
        return JSONResponse({"detail": message}, status_code=status)

    @app.exception_handler(PaoError)
    async def _pao_error(_: Request, exc: PaoError) -> JSONResponse:
        return error(str(exc), 400)

    @app.exception_handler(PermissionError)
    async def _perm_error(_: Request, exc: PermissionError) -> JSONResponse:
        return error(str(exc) or "Операция запрещена.", 403)

    @app.exception_handler(FileNotFoundError)
    async def _missing_error(_: Request, exc: FileNotFoundError) -> JSONResponse:
        return error(str(exc) or "Файл или папка не найдены.", 404)

    @app.exception_handler(ValueError)
    async def _value_error(_: Request, exc: ValueError) -> JSONResponse:
        return error(str(exc), 400)

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        index_file = STATIC_DIR / "index.html"
        if not index_file.exists():
            return HTMLResponse("<h1>PAO</h1><p>Файл интерфейса не найден.</p>", status_code=500)
        return HTMLResponse(index_file.read_text(encoding="utf-8"))

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "application": APP_NAME, "version": __version__}

    @app.get("/api/state")
    def state() -> dict[str, Any]:
        job = service.public_job()
        job["settings"] = service.get_settings()
        job["version"] = __version__
        job["application"] = APP_NAME
        return job

    @app.get("/api/progress")
    def progress() -> dict[str, Any]:
        return service.public_job()

    @app.post("/api/scan")
    def start_scan(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        result = service.start_scan(str(payload.get("source", "")), str(payload.get("output", "")))
        if payload.get("remember"):
            service.save_settings({"default_source": payload.get("source", ""), "default_output": payload.get("output", "")})
        return result

    @app.post("/api/scan/cancel")
    def cancel_scan() -> dict[str, Any]:
        return service.cancel_scan()

    @app.get("/api/scans")
    def scans() -> dict[str, Any]:
        return {"scans": service.list_scans()}

    def scan_or_404(scan_id: str | None) -> dict[str, Any]:
        data = service.db.load_scan(scan_id)
        if data is None:
            raise PaoError("Скан не найден. Сначала выполните сканирование.")
        summary = service.db.scan_summary(scan_id)
        if summary:
            data["summary"] = summary
        return data

    @app.get("/api/scan/latest")
    def latest() -> dict[str, Any]:
        return scan_or_404(None)

    @app.get("/api/scan/{scan_id}")
    def get_scan(scan_id: str) -> dict[str, Any]:
        return scan_or_404(scan_id)

    @app.get("/api/projects")
    def projects(scan_id: str | None = None) -> dict[str, Any]:
        data = scan_or_404(scan_id)
        return {"projects": data.get("projects", []), "counts": data.get("counts", {}), "scan_id": data.get("scan_id")}

    @app.get("/api/files")
    def files(
        scan_id: str | None = None, q: str = "", project: str = "", kind: str = "",
        needs_review: bool | None = None, unknown: bool = False,
    ) -> dict[str, Any]:
        data = scan_or_404(scan_id)
        items = data.get("files", [])
        if project:
            items = [f for f in items if f.get("project") == project]
        if unknown:
            items = [f for f in items if f.get("project") == "UNKNOWN"]
        if kind:
            items = [f for f in items if f.get("kind") == kind]
        if needs_review is not None:
            items = [f for f in items if bool(f.get("needs_review")) == needs_review]
        needle = q.strip().lower()
        if needle:
            items = [
                f for f in items
                if needle in str(f.get("rel_path", "")).lower() or needle in str(f.get("sha256", "")).lower()
                or needle in str(f.get("project", "")).lower() or any(needle in str(v.get("version", "")).lower() for v in f.get("versions", []))
            ]
        return {"files": items, "total": len(items), "scan_id": data.get("scan_id")}

    @app.get("/api/versions")
    def versions(scan_id: str | None = None, project: str = "") -> dict[str, Any]:
        data = scan_or_404(scan_id)
        items = data.get("versions", [])
        if project:
            items = [v for v in items if v.get("project") == project]
        return {"versions": items, "comparisons": [c for c in data.get("comparisons", []) if not project or c.get("project") == project], "scan_id": data.get("scan_id")}

    @app.get("/api/duplicates")
    def duplicates(scan_id: str | None = None) -> dict[str, Any]:
        data = scan_or_404(scan_id)
        return {"duplicates": data.get("duplicates", []), "scan_id": data.get("scan_id")}

    @app.post("/api/duplicates/action")
    def duplicate_action(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        selected = payload.get("file_ids") or []
        if not isinstance(selected, list):
            raise PaoError("Список выбранных дублей должен быть массивом.")
        return service.duplicate_action(
            payload.get("scan_id"), str(payload.get("group_id") or ""),
            str(payload.get("keep_file_id") or ""), [str(x) for x in selected],
            str(payload.get("action") or ""), payload.get("confirmed") is True,
        )

    @app.post("/api/duplicates/restore")
    def duplicate_restore(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return service.duplicate_restore(
            payload.get("scan_id"), str(payload.get("file_id") or ""),
            payload.get("confirmed") is True,
        )

    @app.post("/api/files/{file_id}/override")
    def override(file_id: str, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return service.override_file(str(payload.get("scan_id") or ""), file_id, str(payload.get("project", "")), str(payload.get("note", "")))

    @app.post("/api/reports/regenerate")
    def reports_regenerate(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        return {"reports": service.regenerate_reports(payload.get("scan_id") or None)}

    @app.get("/api/reports")
    def reports_list(scan_id: str | None = None) -> dict[str, Any]:
        data = scan_or_404(scan_id)
        return {"reports": data.get("reports", {}), "output": data.get("output"), "scan_id": data.get("scan_id")}

    @app.get("/api/reports/file/{name}")
    def report_file(name: str, scan_id: str | None = None) -> FileResponse:
        if name not in REPORT_FILES:
            raise PermissionError("Доступ к этому файлу отчёта запрещён.")
        data = scan_or_404(scan_id)
        output = Path(data.get("output", ""))
        path = output / "REPORTS" / name
        if not path.is_file():
            raise FileNotFoundError(f"Отчёт {name} ещё не сформирован.")
        return FileResponse(str(path), filename=name)

    @app.post("/api/projects/{project}/report")
    def project_report(project: str, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        return service.project_report(payload.get("scan_id") or None, project)

    @app.get("/api/incoming/plan")
    def incoming_plan_view(scan_id: str | None = None) -> dict[str, Any]:
        data = scan_or_404(scan_id)
        incoming = data.get("incoming") or {}
        if not incoming or "projects" not in incoming:
            from pao.core.incoming import incoming_plan
            incoming = incoming_plan(data)
        return incoming

    @app.post("/api/incoming")
    def incoming_create(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        confirmed = payload.get("confirmed") is True
        return service.incoming(payload.get("scan_id") or None, confirmed)

    @app.get("/api/github/plan")
    def github_plan(scan_id: str | None = None, project: str = "", version: str = "") -> dict[str, Any]:
        data = scan_or_404(scan_id)
        names = [project] if project else [p["name"] for p in data.get("projects", [])]
        plans = [plan_for_project(data, name, version or None) for name in names if name]
        return {
            "mode": "plan_only", "github_write_allowed": False,
            "notice": "Версия 1.0 не отправляет файлы в GitHub. Это предварительный план импорта.",
            "plans": plans,
        }

    @app.get("/api/settings")
    def get_settings() -> dict[str, Any]:
        return service.get_settings()

    @app.put("/api/settings")
    def put_settings(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return service.save_settings(payload)

    @app.post("/api/history/clear")
    def clear_history(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        if payload.get("confirmed") is not True:
            raise PaoError("Очистка истории требует подтверждения (confirmed=true).")
        return service.clear_history()

    @app.get("/api/fs/list")
    def fs_list(path: str = "") -> dict[str, Any]:
        target = Path(path).expanduser() if path else Path.home()
        if not target.exists():
            raise FileNotFoundError(f"Папка не найдена: {target}")
        if not target.is_dir():
            target = target.parent
        target = target.resolve()
        entries: list[dict[str, Any]] = []
        errors: list[str] = []
        try:
            children = sorted(target.iterdir(), key=lambda p: p.name.lower())
        except PermissionError:
            raise PermissionError(f"Нет доступа к папке: {target}")
        for child in children:
            try:
                if child.name.startswith("."):
                    continue
                if child.is_dir() and not child.is_symlink():
                    entries.append({"name": child.name, "path": str(child)})
            except OSError:
                continue
        parent = str(target.parent) if target.parent != target else ""
        drives: list[str] = []
        if os.name == "nt":
            import string
            drives = [f"{letter}:\\" for letter in string.ascii_uppercase if Path(f"{letter}:\\").exists()]
        return {"path": str(target), "parent": parent, "directories": entries, "drives": drives, "home": str(Path.home()), "errors": errors}

    return app


def serve(host: str = "127.0.0.1", port: int = 8765, data_dir: Path | None = None, open_browser: bool = True) -> None:
    import threading
    import time
    import webbrowser

    import uvicorn

    app = create_app(data_dir)
    url = f"http://{host}:{port}/"
    if open_browser:
        def _open() -> None:
            time.sleep(1.0)
            try:
                webbrowser.open(url)
            except Exception:
                pass
        threading.Thread(target=_open, daemon=True).start()
    print(f"{APP_NAME} {__version__}: {url}")
    print("Для остановки сервера нажмите Ctrl+C в этом окне.")
    uvicorn.run(app, host=host, port=port, log_level="warning")
