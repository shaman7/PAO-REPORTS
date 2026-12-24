"""PAO 1.3.0: локальное рабочее пространство экспорта.

Все решения хранятся в отдельной SQLite-БД рядом с пользовательскими данными.
Исходные файлы не перемещаются и не удаляются. Сборка ZIP выполняется только
по allow-list и после явного подтверждения.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import sqlite3
import time
import zipfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

router = APIRouter(prefix="/api/workspace", tags=["export-workspace"])


def _connect(db_path: Path):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS decisions (
        scope TEXT NOT NULL, item_key TEXT NOT NULL, excluded INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'review', reason TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL, PRIMARY KEY(scope,item_key))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS decision_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, scope TEXT NOT NULL, item_key TEXT NOT NULL,
        excluded INTEGER NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL, changed_at TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS exports (
        id INTEGER PRIMARY KEY AUTOINCREMENT, scan_id TEXT NOT NULL, manifest_json TEXT NOT NULL,
        created_at TEXT NOT NULL, archive_path TEXT NOT NULL)""")
    return conn


def _db(request) -> Path:
    return Path(request.app.state.service.data_dir) / "export_workspace.db"


def _scan(request: Request, scan_id: str | None):
    data = request.app.state.service.db.load_scan(scan_id)
    if not data:
        raise HTTPException(404, "Скан не найден. Сначала выполните сканирование.")
    return data


def _decision(conn, scope: str, key: str):
    row = conn.execute("SELECT * FROM decisions WHERE scope=? AND item_key=?", (scope,key)).fetchone()
    return dict(row) if row else {"scope":scope,"item_key":key,"excluded":0,"status":"review","reason":""}


def _set_decision(conn, scope: str, key: str, excluded: bool, status: str, reason: str):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    conn.execute("INSERT OR REPLACE INTO decisions VALUES (?,?,?,?,?,?)",
                 (scope,key,int(excluded),status,reason,now))
    conn.execute("INSERT INTO decision_history(scope,item_key,excluded,status,reason,changed_at) VALUES(?,?,?,?,?,?)",
                 (scope,key,int(excluded),status,reason,now))


@router.get("")
def workspace_state(request: Request, scan_id: str | None = None):
    data = _scan(request, scan_id)
    conn = _connect(_db(request))
    try:
        projects=[]; files=[]
        for p in data.get("projects",[]):
            name=str(p.get("name","UNKNOWN"))
            d=_decision(conn,"project",name)
            projects.append({**p,**d,"status":"excluded" if d["excluded"] else d["status"]})
        for f in data.get("files",[]):
            key=str(f.get("rel_path") or f.get("id") or "")
            d=_decision(conn,"file",key)
            project_dec=_decision(conn,"project",str(f.get("project","UNKNOWN")))
            files.append({**f,"excluded":bool(d["excluded"] or project_dec["excluded"]),
                          "file_excluded":bool(d["excluded"]),"status":"excluded" if d["excluded"] or project_dec["excluded"] else d["status"],
                          "reason":d["reason"]})
        eligible=[f for f in files if not f["excluded"] and f["status"]=="ready"]
        return {"scan_id":data.get("scan_id"),"projects":projects,"files":files,
                "counts":{"projects":len(projects),"files":len(files),
                          "excluded_projects":sum(bool(p["excluded"]) for p in projects),
                          "excluded_files":sum(bool(f["file_excluded"]) for f in files),
                          "ready_files":len(eligible),"ready_bytes":sum(int(f.get("size") or 0) for f in eligible)},
                "notice":"Найденные элементы не попадают в экспорт автоматически. Сначала отметьте файлы как «Готово к экспорту»."}
    finally: conn.close()


@router.put("/decision")
def update_decision(request: Request, payload: dict[str,Any] = Body(...)):
    scope=str(payload.get("scope","")); key=str(payload.get("key","")).strip()
    if scope not in {"project","file"} or not key:
        raise HTTPException(400,"Укажите scope=project/file и key.")
    status=str(payload.get("status","excluded" if payload.get("excluded") else "review"))
    if status not in {"found","review","ready","excluded"}:
        raise HTTPException(400,"Недопустимый статус.")
    excluded=bool(payload.get("excluded",status=="excluded")) or status=="excluded"
    if excluded: status="excluded"
    conn=_connect(_db(request))
    try:
        _set_decision(conn,scope,key,excluded,status,str(payload.get("reason",""))[:2000])
        conn.commit()
        return {"saved":True,"scope":scope,"key":key,"excluded":excluded,"status":status}
    finally: conn.close()


@router.get("/history")
def decision_history(request: Request, scope: str = "", key: str = ""):
    conn=_connect(_db(request))
    try:
        sql="SELECT * FROM decision_history WHERE 1=1"; args=[]
        if scope: sql+=" AND scope=?"; args.append(scope)
        if key: sql+=" AND item_key=?"; args.append(key)
        rows=conn.execute(sql+" ORDER BY id DESC LIMIT 500",args).fetchall()
        return {"history":[dict(r) for r in rows]}
    finally: conn.close()


def _safe_file(root: Path, rel: str) -> Path:
    candidate=(root / rel).resolve()
    base=root.resolve()
    if candidate != base and base not in candidate.parents:
        raise HTTPException(403,"Путь выходит за пределы SOURCE.")
    if not candidate.is_file():
        raise HTTPException(404,"Файл не найден.")
    return candidate


@router.get("/preview")
def preview(request: Request, scan_id: str, path: str):
    data=_scan(request,scan_id)
    source=Path(data.get("source","")).resolve()
    target=_safe_file(source,path)
    ext=target.suffix.lower()
    if ext in {".html",".htm",".svg",".xhtml"}:
        # Не отдаём HTML как активную страницу на origin PAO.
        return JSONResponse({"kind":"html","path":path,"message":"HTML-предпросмотр изолирован: используйте скачивание исходника; активное выполнение HTML в текущей сборке отключено."})
    if ext in {".png",".jpg",".jpeg",".webp",".gif"}:
        return FileResponse(target,media_type=mimetypes.guess_type(target.name)[0] or "application/octet-stream")
    if ext in {".zip"}:
        rows=[]
        try:
            with zipfile.ZipFile(target) as zf:
                for i in zf.infolist()[:2000]:
                    rows.append({"name":i.filename,"size":i.file_size,"directory":i.is_dir()})
        except zipfile.BadZipFile: raise HTTPException(400,"Повреждённый ZIP.")
        return {"kind":"archive","items":rows,"truncated":len(rows)>=2000}
    if ext==".pdf":
        return FileResponse(target,media_type="application/pdf",headers={"Content-Disposition":"attachment"})
    if ext in {".txt",".md",".json",".py",".js",".css",".html",".htm",".yaml",".yml",".toml",".ini",".xml",".csv",".log"}:
        raw=target.read_bytes()[:2_000_000]
        return {"kind":"text" if ext in {".txt",".md",".json",".csv",".log"} else "source",
                "content":raw.decode("utf-8",errors="replace"),"truncated":target.stat().st_size>len(raw)}
    return {"kind":"unsupported","message":"Предпросмотр этого типа файла не поддерживается."}


@router.post("/export")
def create_export(request: Request, payload: dict[str,Any] = Body(...)):
    if payload.get("confirmed") is not True:
        raise HTTPException(400,"Экспорт требует явного подтверждения (confirmed=true).")
    data=_scan(request,str(payload.get("scan_id") or "") or None)
    source=Path(data.get("source","")).resolve()
    output=Path(data.get("output","")).resolve()
    conn=_connect(_db(request))
    try:
        allowed=[]
        for f in data.get("files",[]):
            rel=str(f.get("rel_path") or "")
            if not rel: continue
            pd=_decision(conn,"project",str(f.get("project","UNKNOWN")))
            fd=_decision(conn,"file",rel)
            if pd["excluded"] or fd["excluded"] or fd["status"]!="ready": continue
            try: path=_safe_file(source,rel)
            except HTTPException: continue
            digest=hashlib.sha256()
            size=0
            with path.open("rb") as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b""):
                    digest.update(chunk); size+=len(chunk)
            allowed.append({"source":str(path),"path":rel,"size":size,"sha256":digest.hexdigest()})
        if not allowed:
            raise HTTPException(400,"Нет файлов со статусом «Готово к экспорту».")
        stamp=time.strftime("%Y%m%d-%H%M%S",time.gmtime())
        dest=output/"EXPORTS"/f"PAO-EXPORT-{stamp}.zip"
        dest.parent.mkdir(parents=True,exist_ok=True)
        manifest={"format":"PAO-EXPORT-MANIFEST-1","scan_id":data.get("scan_id"),"created_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
                  "files":[{"path":x["path"],"size":x["size"],"sha256":x["sha256"]} for x in allowed]}
        with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED) as zf:
            for item in allowed: zf.write(item["source"],item["path"])
            zf.writestr("PAO-MANIFEST.json",json.dumps(manifest,ensure_ascii=False,indent=2))
        conn.execute("INSERT INTO exports(scan_id,manifest_json,created_at,archive_path) VALUES(?,?,?,?)",
                     (str(data.get("scan_id")),json.dumps(manifest,ensure_ascii=False),manifest["created_at"],str(dest)))
        conn.commit()
        return {"created":True,"archive":str(dest),"files":len(allowed),"bytes":sum(x["size"] for x in allowed),"manifest":manifest,
                "github_write_allowed":False}
    finally: conn.close()
