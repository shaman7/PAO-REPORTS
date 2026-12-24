"""Безопасные действия с точными дубликатами PAO 1.2.0."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pao.core.config import PaoError, is_relative_to

MANIFEST_NAME = "manifest.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_source_file(source: Path, rel_path: str) -> Path:
    if not rel_path or Path(rel_path).is_absolute():
        raise PaoError("Недопустимый путь файла в группе дублей.")
    normalized = rel_path.replace("\\", "/")
    parts = Path(normalized).parts
    if ".." in parts or ":" in normalized or "\\" in rel_path:
        raise PaoError("Недопустимый относительный путь файла.")
    candidate = source / normalized
    try:
        cursor = candidate
        while cursor != source and cursor != cursor.parent:
            if cursor.is_symlink():
                raise PaoError(f"Символические ссылки не обрабатываются: {rel_path}")
            cursor = cursor.parent
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(source.resolve())
    except (OSError, ValueError):
        raise PaoError(f"Файл отсутствует или выходит за пределы SOURCE: {rel_path}")
    if candidate.is_symlink() or not resolved.is_file():
        raise PaoError(f"Операция с символическими ссылками или не-файлами запрещена: {rel_path}")
    return resolved


def _load_manifest(root: Path) -> dict[str, Any]:
    path = root / MANIFEST_NAME
    if not path.exists():
        return {"schema": 1, "items": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PaoError(f"Не удалось прочитать журнал папки «Дубли»: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise PaoError("Журнал папки «Дубли» повреждён; операции остановлены.")
    return data


def _save_manifest(root: Path, manifest: dict[str, Any]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".manifest-", suffix=".tmp", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(manifest, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, root / MANIFEST_NAME)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def _copy_verify_remove(source_file: Path, destination: Path, expected_sha: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise PaoError(f"Файл назначения уже существует, перезапись запрещена: {destination}")
    fd, temp_name = tempfile.mkstemp(prefix=".pao-duplicate-", dir=destination.parent)
    os.close(fd)
    temp = Path(temp_name)
    try:
        shutil.copy2(source_file, temp)
        if _sha256(temp) != expected_sha:
            raise PaoError(f"Контрольная сумма копии не совпала; исходник сохранён: {source_file}")
        os.replace(temp, destination)
        try:
            source_file.unlink()
        except Exception:
            # Не оставляем вторую копию в карантине, если исходник не удалось удалить.
            destination.unlink(missing_ok=True)
            raise
    except Exception:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def perform_duplicate_action(
    data: dict[str, Any], group_id: str, keep_file_id: str,
    selected_file_ids: list[str], action: str, confirmed: bool,
) -> dict[str, Any]:
    if not confirmed:
        raise PaoError("Операция требует отдельного подтверждения.")
    if action not in {"move", "delete"}:
        raise PaoError("Неизвестное действие с дублями.")
    groups = data.get("duplicates") or []
    group = next((g for g in groups if g.get("id") == group_id), None)
    if not group:
        raise PaoError("Группа дублей не найдена в выбранном скане.")
    if group.get("kind") not in {"exact", "exact_zip"} or not group.get("sha256"):
        raise PaoError("Перемещение и удаление разрешены только для точных SHA-256 дубликатов.")
    members = {str(f.get("id")): f for f in group.get("files", [])}
    if keep_file_id not in members:
        raise PaoError("Выбранный оригинал не входит в эту группу.")
    selected = list(dict.fromkeys(str(x) for x in selected_file_ids))
    if not selected or keep_file_id in selected or any(x not in members for x in selected):
        raise PaoError("Выберите один или несколько дублей, не включая оставляемый оригинал.")

    source = Path(data.get("source", "")).resolve()
    output = Path(data.get("output", "")).resolve()
    if not source.is_dir() or not output.is_dir():
        raise PaoError("SOURCE или OUTPUT недоступна. Файлы не изменены.")
    expected_sha = str(group["sha256"]).lower()
    # Сохраняемый оригинал тоже должен оставаться тем же самым файлом, который сканировали.
    keep_member = members[keep_file_id]
    keep_path = _safe_source_file(source, str(keep_member.get("rel_path") or ""))
    if _sha256(keep_path) != expected_sha:
        raise PaoError("Выбранный оригинал изменился после сканирования; действие отменено.")

    verified: list[tuple[str, dict[str, Any], Path]] = []
    for file_id in selected:
        member = members[file_id]
        path = _safe_source_file(source, str(member.get("rel_path") or ""))
        if _sha256(path) != expected_sha:
            raise PaoError(f"Файл изменился после сканирования; действие отменено: {member.get('rel_path')}")
        verified.append((file_id, member, path))

    moved_root = output / "Дубли" / str(data.get("scan_id", "scan"))
    manifest = _load_manifest(moved_root)
    completed: list[dict[str, Any]] = []
    for file_id, member, path in verified:
        rel_path = str(member["rel_path"])
        if action == "move":
            target = moved_root / "files" / Path(rel_path)
            _copy_verify_remove(path, target, expected_sha)
            record = {
                "file_id": file_id, "group_id": group_id, "name": member.get("name"),
                "original_rel_path": rel_path, "stored_rel_path": str(target.relative_to(moved_root)),
                "sha256": expected_sha, "size": int(member.get("size") or 0),
                "status": "moved", "moved_at": datetime.now(timezone.utc).isoformat(),
            }
            manifest["items"].append(record)
        else:
            # Повторно проверяем непосредственно перед unlink.
            if _sha256(path) != expected_sha:
                raise PaoError(f"Файл изменился перед удалением; он сохранён: {rel_path}")
            path.unlink()
            record = {
                "file_id": file_id, "group_id": group_id, "name": member.get("name"),
                "original_rel_path": rel_path, "sha256": expected_sha,
                "size": int(member.get("size") or 0), "status": "deleted",
                "deleted_at": datetime.now(timezone.utc).isoformat(),
            }
            manifest["items"].append(record)
        completed.append(record)
        member["action_status"] = record["status"]
        member["action_path"] = record.get("stored_rel_path")
        # Журнал фиксируется после каждого файла: частичная операция всегда восстанавливаема.
        _save_manifest(moved_root, manifest)

    return {
        "action": action, "processed": len(completed),
        "bytes": sum(x["size"] for x in completed), "items": completed,
        "duplicates": groups, "manifest": str(moved_root / MANIFEST_NAME),
    }


def restore_duplicate(data: dict[str, Any], file_id: str, confirmed: bool) -> dict[str, Any]:
    if not confirmed:
        raise PaoError("Восстановление требует отдельного подтверждения.")
    output = Path(data.get("output", "")).resolve()
    source = Path(data.get("source", "")).resolve()
    root = output / "Дубли" / str(data.get("scan_id", "scan"))
    manifest = _load_manifest(root)
    record = next((x for x in manifest["items"] if x.get("file_id") == file_id and x.get("status") == "moved"), None)
    if not record:
        raise PaoError("Перемещённая копия не найдена в журнале.")
    destination = _safe_restore_target(source, str(record["original_rel_path"]))
    if destination.exists():
        raise PaoError(f"Восстановление остановлено: исходный путь уже занят: {record['original_rel_path']}")
    stored = (root / str(record["stored_rel_path"])).resolve()
    try:
        stored.relative_to(root.resolve())
    except ValueError:
        raise PaoError("Путь хранения в журнале выходит за пределы папки «Дубли».")
    if not stored.is_file() or _sha256(stored) != record["sha256"]:
        raise PaoError("Сохранённая копия отсутствует или изменилась; восстановление остановлено.")
    _copy_verify_remove(stored, destination, record["sha256"])
    record["status"] = "restored"
    record["restored_at"] = datetime.now(timezone.utc).isoformat()
    _save_manifest(root, manifest)
    return {"restored": True, "rel_path": record["original_rel_path"], "file_id": file_id}


def _safe_restore_target(source: Path, rel_path: str) -> Path:
    if not rel_path or Path(rel_path).is_absolute():
        raise PaoError("Недопустимый исходный путь в журнале восстановления.")
    normalized = rel_path.replace("\\", "/")
    if ".." in Path(normalized).parts or ":" in normalized or "\\" in rel_path:
        raise PaoError("Недопустимый относительный путь в журнале восстановления.")
    target = source / normalized
    try:
        cursor = target.parent
        while cursor != source and cursor != cursor.parent:
            if cursor.is_symlink():
                raise PaoError("Путь восстановления содержит символическую ссылку.")
            cursor = cursor.parent
        target.parent.resolve().relative_to(source.resolve())
    except (OSError, ValueError):
        raise PaoError("Путь восстановления выходит за пределы SOURCE.")
    return target
