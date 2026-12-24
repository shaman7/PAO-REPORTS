"""PAO 1.3.0: локальное рабочее пространство экспорта.

Все решения хранятся в отдельной SQLite-БД рядом с пользовательскими данными.
Исходные файлы не перемещаются и не удаляются. Сборка ZIP выполняется только
по allow-list и после явного подтверждения.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import posixpath
import sqlite3
import time
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pao.core.incoming import build_incoming
from pao.core import pipeline
from pao.project_intelligence.decisions import connect as _pi_connect, get_decision as _pi_get_decision, set_decision as _pi_set_decision
from pao.project_intelligence.identity import identity_record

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




def _project_identity(source: str, project: str) -> dict[str, str]:
    return identity_record(source, project, ".")


def _file_identity(source: str, project: str, record: dict[str, Any]) -> dict[str, str]:
    return identity_record(source, project, str(record.get("rel_path") or ""),
                           record.get("sha256"))


def _pi_exclusion(conn, source: str, project: str, record: dict[str, Any] | None = None):
    project_identity = _project_identity(source, project)
    project_decision = _pi_get_decision(conn, "project", project_identity["project_id"])
    file_decision = {"excluded": 0, "reason": ""}
    if record is not None:
        file_identity = _file_identity(source, project, record)
        file_decision = _pi_get_decision(conn, "file", file_identity["file_id"])
    return project_decision, file_decision


def filter_scan_for_incoming(request: Request, data: dict[str, Any]) -> dict[str, Any]:
    """Применяет только source-scoped исключения Project Intelligence."""
    source = str(data.get("source") or "")
    conn = _pi_connect(Path(request.app.state.service.data_dir))
    try:
        files = []
        for record in data.get("files", []):
            project = str(record.get("project") or "UNKNOWN")
            project_decision, file_decision = _pi_exclusion(conn, source, project, record)
            if project_decision.get("excluded") or file_decision.get("excluded"):
                continue
            files.append(record)
        filtered = dict(data)
        filtered["files"] = files
        filtered["projects"] = pipeline._project_stats(files)
        counts = dict(data.get("counts", {}))
        counts.update({"files": len(files), "projects": len(filtered["projects"]),
                       "unknown": sum(1 for f in files if f.get("project") == "UNKNOWN")})
        filtered["counts"] = counts
        return filtered
    finally:
        conn.close()


def incoming_with_exclusions(service, request: Request, scan_id: str | None, confirmed: bool):
    if not confirmed:
        raise HTTPException(400,"Создание INCOMING требует отдельного подтверждения (confirmed=true).")
    data=service.get_scan(scan_id)
    filtered=filter_scan_for_incoming(request,data)
    output=Path(data.get("output",""))
    if not output.exists():
        raise HTTPException(400,"Папка OUTPUT недоступна.")
    summary=build_incoming(filtered,output,confirmed=True)
    data["incoming"]=summary
    try:
        data["reports"]=service.regenerate_reports(data.get("scan_id"))
    except OSError:
        pass
    service.db.save_scan(data)
    service._snapshot_database(output)
    service._log("INCOMING сформирован с учётом постоянных исключений проекта/файлов",output)
    return summary


@router.get("")
def workspace_state(request: Request, scan_id: str | None = None):
    data = _scan(request, scan_id)
    source = str(data.get("source") or "")
    conn = _connect(_db(request))
    pi_conn = _pi_connect(Path(request.app.state.service.data_dir))
    try:
        projects = []
        files = []
        for project in data.get("projects", []):
            name = str(project.get("name") or "UNKNOWN")
            project_identity = _project_identity(source, name)
            legacy = _decision(conn, "project", project_identity["project_id"])
            project_decision, _ = _pi_exclusion(pi_conn, source, name)
            excluded = bool(project_decision.get("excluded"))
            status = "excluded" if excluded else (legacy.get("status") if legacy.get("status") != "excluded" else "review")
            projects.append({**project, **legacy, "excluded": excluded, "status": status,
                             "reason": project_decision.get("reason") or legacy.get("reason", ""),
                             "project_id": project_identity["project_id"]})
        for record in data.get("files", []):
            project = str(record.get("project") or "UNKNOWN")
            rel = str(record.get("rel_path") or record.get("id") or "")
            file_identity = _file_identity(source, project, record)
            legacy = _decision(conn, "file", file_identity["file_id"])
            project_decision, file_decision = _pi_exclusion(pi_conn, source, project, record)
            project_excluded = bool(project_decision.get("excluded"))
            file_excluded = bool(file_decision.get("excluded"))
            excluded = project_excluded or file_excluded
            status = "excluded" if excluded else (legacy.get("status") if legacy.get("status") != "excluded" else "review")
            files.append({**record, "excluded": excluded, "file_excluded": file_excluded,
                          "status": status,
                          "reason": file_decision.get("reason") or project_decision.get("reason") or legacy.get("reason", ""),
                          "project_id": _project_identity(source, project)["project_id"],
                          "file_id": file_identity["file_id"]})
        eligible = [f for f in files if not f["excluded"] and f["status"] == "ready"]
        legacy_count = conn.execute(
            "SELECT COUNT(*) FROM decisions WHERE item_key NOT LIKE 'prj_%' AND item_key NOT LIKE 'fil_%'"
        ).fetchone()[0]
        notice = "Исключения и новые статусы привязаны к текущему SOURCE. Статусы хранятся отдельно от Project Intelligence."
        if legacy_count:
            notice += f" Найдено старых решений без SOURCE-привязки: {legacy_count}; они не переносятся автоматически и требуют ручной проверки."
        return {"scan_id": data.get("scan_id"), "source_id": identity_record(source, "SOURCE", ".")["source_id"],
                "projects": projects, "files": files,
                "counts": {"projects": len(projects), "files": len(files),
                           "excluded_projects": sum(bool(p["excluded"]) for p in projects),
                           "excluded_files": sum(bool(f["file_excluded"]) for f in files),
                           "ready_files": len(eligible),
                           "ready_bytes": sum(int(f.get("size") or 0) for f in eligible)},
                "legacy_decisions_pending_review": legacy_count, "notice": notice}
    finally:
        pi_conn.close()
        conn.close()


@router.put("/decision")
def update_decision(request: Request, payload: dict[str, Any] = Body(...)):
    scope = str(payload.get("scope") or "")
    key = str(payload.get("key") or "").strip()
    if scope not in {"project", "file"} or not key:
        raise HTTPException(400, "Укажите scope=project/file и key.")
    status = str(payload.get("status", "excluded" if payload.get("excluded") else "review"))
    if status not in {"found", "review", "ready", "excluded"}:
        raise HTTPException(400, "Недопустимый статус.")
    data = _scan(request, payload.get("scan_id") or None)
    source = str(data.get("source") or "")
    project_name = str(payload.get("project_name") or (key if scope == "project" else ""))
    item_path = key if scope == "file" else ""
    record = None
    if scope == "project":
        if not any(str(p.get("name") or "UNKNOWN") == project_name for p in data.get("projects", [])):
            raise HTTPException(404, "Проект не найден в текущем скане.")
        identity = _project_identity(source, project_name)
        identity_id = identity["project_id"]
        label = project_name
    else:
        matches = [f for f in data.get("files", [])
                   if str(f.get("rel_path") or "") == item_path
                   and (not project_name or str(f.get("project") or "UNKNOWN") == project_name)]
        if len(matches) != 1:
            if not matches:
                raise HTTPException(404, "Файл не найден в текущем скане.")
            raise HTTPException(409, "Путь файла неоднозначен; передайте project_name.")
        record = matches[0]
        project_name = str(record.get("project") or "UNKNOWN")
        identity = _file_identity(source, project_name, record)
        identity_id = identity["file_id"]
        label = item_path
    excluded = payload.get("excluded") is True or status == "excluded"
    pi_conn = _pi_connect(Path(request.app.state.service.data_dir))
    try:
        result = _pi_set_decision(pi_conn, scope=scope, identity_id=identity_id,
                                  source_id=identity_record(source, "SOURCE", ".")["source_id"],
                                  project_name=project_name, item_path=item_path,
                                  label=label, excluded=excluded,
                                  reason=str(payload.get("reason") or "")[:2000])
    finally:
        pi_conn.close()
    # Keep review/ready state in the legacy workspace DB, but never use its old
    # source-less exclusion bit to filter INCOMING or exports.
    if not excluded:
        legacy_key = identity_id
        legacy_conn = _connect(_db(request))
        try:
            _set_decision(legacy_conn, scope, legacy_key, False, status, str(payload.get("reason") or "")[:2000])
            legacy_conn.commit()
        finally:
            legacy_conn.close()
    return {"saved": True, "scope": scope, "key": key, "identity_id": identity_id,
            "excluded": excluded, "status": "excluded" if excluded else status,
            "decision": result}


@router.get("/version-recommendations")
def version_recommendations(request: Request, scan_id: str | None = None, mode: str = "smart", last_n: int = 2):
    """Локальная эвристика отбора версий; ничего не исключает и не удаляет."""
    from pao.version_analyzer.analyzer import version_sort_key
    import re
    data=_scan(request,scan_id)
    groups={}
    for item in data.get("versions",[]):
        project=str(item.get("project","UNKNOWN"))
        version=str(item.get("version","")).strip()
        if not version: continue
        groups.setdefault(project,[]).append(item)
    feature=re.compile(r"(ble|bluetooth|mqtt|gps|bms|canbus|can[-_ ]?bus|ota|display|protocol|sensor|security|firmware|hardware)",re.I)
    result=[]
    for project,items in sorted(groups.items()):
        unique={}
        for item in items:
            key=(str(item.get("version","")),str(item.get("rel_path") or item.get("name") or ""))
            unique[key]=item
        versions=sorted(unique.values(),key=lambda x:version_sort_key(str(x.get("version",""))))
        keep_n=max(1,min(int(last_n or 2),20))
        default_keep={id(x) for x in (versions[-keep_n:] if mode in {"smart","last_n"} else [])}
        project_comps=[x for x in data.get("comparisons",[]) if x.get("project")==project]
        diff_paths=[]
        for comp in project_comps:
            for field in ("added","removed","changed","structure_added","structure_removed"):
                for value in comp.get(field,[]) or []:
                    diff_paths.append(str(value.get("name") or value.get("rel_path") or value) if isinstance(value,dict) else str(value))
        significant=sorted({p for p in diff_paths if feature.search(p)})
        rows=[]
        for item in versions:
            is_default=id(item) in default_keep
            path=str(item.get("rel_path") or item.get("name") or "")
            path_signals=[p for p in significant if Path(p).name.lower() in path.lower() or Path(path).name.lower() in p.lower()]
            if is_default:
                recommendation="keep"
                reason="Одна из последних версий по числовой сортировке."
            elif path_signals or (significant and len(versions)>keep_n):
                recommendation="manual_review"
                reason="В сравнении обнаружены потенциально важные изменения: "+", ".join((path_signals or significant)[:8])
            else:
                recommendation="not_selected_by_default"
                reason="Старая версия без выявленных эвристикой уникальных признаков; не удаляется."
            rows.append({"version":item.get("version"),"rel_path":item.get("rel_path"),"name":item.get("name"),
                         "recommendation":recommendation,"reason":reason})
        result.append({"project":project,"versions":rows,"significant_paths":significant[:50],
                       "method":"Локальная эвристика по номерам версий и путям изменений. Это не семантический анализ кода; сомнительные случаи требуют ручной проверки."})
    return {"scan_id":data.get("scan_id"),"mode":mode,"last_n":last_n,"projects":result,
            "notice":"Рекомендации не изменяют статусы, не удаляют и не исключают версии автоматически."}


@router.get("/history")
def decision_history(request: Request, scope: str = "", key: str = ""):
    conn=_connect(_db(request))
    try:
        sql="SELECT * FROM decision_history WHERE 1=1"; args=[]
        if scope: sql+=" AND scope=?"; args.append(scope)
        if key: sql+=" AND item_key=?"; args.append(key)
        rows=conn.execute(sql+" ORDER BY id DESC LIMIT 500",args).fetchall()
        return {"history":[dict(r) for r in rows]}
    finally:
        conn.close()


def _safe_file(root: Path, rel: str) -> Path:
    candidate=(root / rel).resolve()
    base=root.resolve()
    if candidate != base and base not in candidate.parents:
        raise HTTPException(403,"Путь выходит за пределы SOURCE.")
    if not candidate.is_file():
        raise HTTPException(404,"Файл не найден.")
    return candidate


class _PreviewSanitizer(HTMLParser):
    """Удаляет активное содержимое и переписывает локальные ресурсы на защищённый endpoint."""
    DROP = {"script", "form", "iframe", "frame", "frameset", "object", "embed", "applet", "base"}
    VOID = {"area","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self, current_path: str, scan_id: str):
        super().__init__(convert_charrefs=False)
        self.current_path=current_path
        self.scan_id=scan_id
        self.dropping=0
        self.parts=[]
    def _resource(self, value: str) -> str:
        parsed=urlsplit(value)
        if parsed.scheme or parsed.netloc or value.startswith("//"):
            return ""
        if value.startswith("#") or value.startswith("data:"):
            return value if value.startswith("#") or value.lower().startswith("data:image/") else ""
        base=posixpath.dirname(self.current_path)
        resolved=posixpath.normpath(posixpath.join(base,unquote(parsed.path)))
        if resolved==".." or resolved.startswith("../") or resolved.startswith("/"):
            return ""
        return "/api/workspace/resource?scan_id="+quote(self.scan_id)+"&path="+quote(resolved)
    def handle_starttag(self, tag, attrs):
        tag=tag.lower()
        if self.dropping: 
            if tag in self.DROP: self.dropping+=1
            return
        if tag in self.DROP:
            self.dropping=1
            return
        clean=[]
        for key,value in attrs:
            key=key.lower()
            if key.startswith("on") or key in {"action","formaction","srcdoc","target","integrity","nonce"}: continue
            if value is not None and key in {"src","poster"}:
                value=self._resource(value)
                if not value: continue
            if value is not None and key=="href":
                if tag=="link":
                    value=self._resource(value)
                    if not value: continue
                elif value.startswith("#"):
                    pass
                else:
                    continue
            if value is not None and key=="srcset":
                continue
            clean.append((key,value))
        attrs_text="".join(" "+k if v is None else " "+k+'="'+str(v).replace("&","&amp;").replace('"',"&quot;")+'"' for k,v in clean)
        self.parts.append("<"+tag+attrs_text+">")
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if not self.dropping and tag.lower() not in self.VOID: self.parts.append("</"+tag.lower()+">")
    def handle_endtag(self,tag):
        tag=tag.lower()
        if self.dropping:
            if tag in self.DROP: self.dropping-=1
            return
        if tag not in self.VOID and tag not in self.DROP: self.parts.append("</"+tag+">")
    def handle_data(self,data):
        if not self.dropping: self.parts.append(data)
    def handle_entityref(self,name):
        if not self.dropping: self.parts.append("&"+name+";")
    def handle_charref(self,name):
        if not self.dropping: self.parts.append("&#"+name+";")
    def handle_comment(self,data):
        if not self.dropping: self.parts.append("<!--"+data+"-->")
    def result(self):
        return "".join(self.parts)


@router.get("/resource")
def preview_resource(request: Request, scan_id: str, path: str):
    data=_scan(request,scan_id)
    source=Path(data.get("source","")).resolve()
    target=_safe_file(source,path)
    media=mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    if media in {"text/html","application/xhtml+xml","image/svg+xml","application/javascript","text/javascript"}:
        raise HTTPException(403,"Активный ресурс запрещён в HTML-предпросмотре.")
    return FileResponse(target,media_type=media,headers={"X-Content-Type-Options":"nosniff"})


@router.get("/preview")
def preview(request: Request, scan_id: str, path: str):
    data=_scan(request,scan_id)
    source=Path(data.get("source","")).resolve()
    target=_safe_file(source,path)
    ext=target.suffix.lower()
    if ext in {".html",".htm",".xhtml"}:
        raw=target.read_text(encoding="utf-8",errors="replace")[:2_000_000]
        parser=_PreviewSanitizer(path,scan_id)
        parser.feed(raw)
        response=HTMLResponse(parser.result())
        response.headers["Content-Security-Policy"]="default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; media-src 'self'; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Referrer-Policy"]="no-referrer"
        return response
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
        return FileResponse(target,media_type="application/pdf",headers={"Content-Disposition":"inline","X-Content-Type-Options":"nosniff"})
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
    pi_conn=_pi_connect(Path(request.app.state.service.data_dir))
    try:
        allowed=[]
        for f in data.get("files",[]):
            rel=str(f.get("rel_path") or "")
            if not rel: continue
            project_name = str(f.get("project") or "UNKNOWN")
            project_decision, file_decision = _pi_exclusion(pi_conn, str(data.get("source") or ""), project_name, f)
            file_identity = _file_identity(str(data.get("source") or ""), project_name, f)
            legacy_file = _decision(conn, "file", file_identity["file_id"])
            if project_decision.get("excluded") or file_decision.get("excluded") or legacy_file.get("status") != "ready": continue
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
    finally:
        pi_conn.close()
        conn.close()
