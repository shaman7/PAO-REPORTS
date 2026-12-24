"""Bounded local file comparison primitives for PAO 1.4.0."""
from __future__ import annotations

import difflib
import hashlib
import ast
from pathlib import Path
from typing import Any

TEXT_LIMIT = 2 * 1024 * 1024
DIFF_LINE_LIMIT = 12000


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_text(path: Path) -> str | None:
    path = Path(path)
    try:
        if path.stat().st_size > TEXT_LIMIT:
            return None
        raw = path.read_bytes()
        if b"\0" in raw:
            return None
        return raw.decode("utf-8-sig")
    except (OSError, UnicodeError):
        return None


def compare_file_sets(old_root: Path, new_root: Path) -> dict[str, Any]:
    """Compare two extracted directory trees; never executes project code."""
    old_root, new_root = Path(old_root), Path(new_root)
    old_files = {p.relative_to(old_root).as_posix(): p for p in old_root.rglob("*") if p.is_file()}
    new_files = {p.relative_to(new_root).as_posix(): p for p in new_root.rglob("*") if p.is_file()}
    old_names, new_names = set(old_files), set(new_files)
    removed, added = set(old_names - new_names), set(new_names - old_names)
    old_hashes = {name: sha256_file(path) for name, path in old_files.items()}
    new_hashes = {name: sha256_file(path) for name, path in new_files.items()}

    # Identical content at a different path is a rename candidate, not a proven rename.
    by_hash_old: dict[str, list[str]] = {}
    by_hash_new: dict[str, list[str]] = {}
    for name in removed:
        by_hash_old.setdefault(old_hashes[name], []).append(name)
    for name in added:
        by_hash_new.setdefault(new_hashes[name], []).append(name)
    rename_candidates = []
    for digest in sorted(set(by_hash_old) & set(by_hash_new)):
        for old_name, new_name in zip(sorted(by_hash_old[digest]), sorted(by_hash_new[digest])):
            rename_candidates.append({"from": old_name, "to": new_name, "sha256": digest,
                                      "confidence": "content-identical; manual confirmation required"})

    changed = []
    for name in sorted(old_names & new_names):
        if old_hashes[name] == new_hashes[name]:
            continue
        item: dict[str, Any] = {"path": name, "old_sha256": old_hashes[name],
                                "new_sha256": new_hashes[name], "diff_available": False}
        old_text, new_text = _safe_text(old_files[name]), _safe_text(new_files[name])
        if old_text is not None and new_text is not None:
            lines = list(difflib.unified_diff(old_text.splitlines(), new_text.splitlines(),
                                              fromfile=f"old/{name}", tofile=f"new/{name}",
                                              lineterm="", n=3))
            item["diff_available"] = True
            item["diff"] = lines[:DIFF_LINE_LIMIT]
            item["diff_truncated"] = len(lines) > DIFF_LINE_LIMIT
            item["change_kind"] = "text"
            if name.lower().endswith(".py"):
                item["python_symbols"] = compare_python_symbols(old_text, new_text)
        else:
            item["change_kind"] = "binary_or_large"
        changed.append(item)

    return {
        "added": sorted(added), "removed": sorted(removed), "changed": changed,
        "unchanged_count": sum(old_hashes[n] == new_hashes[n] for n in old_names & new_names),
        "rename_candidates": rename_candidates,
        "counts": {"added": len(added), "removed": len(removed), "changed": len(changed),
                   "unchanged": sum(old_hashes[n] == new_hashes[n] for n in old_names & new_names),
                   "rename_candidates": len(rename_candidates)},
        "method": "SHA-256 for file identity; bounded UTF-8 unified diff for text; no code execution.",
    }


def _python_symbols(source: str) -> dict[str, list[str]]:
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, TypeError) as exc:
        return {"parse_error": [str(exc)]}
    functions, classes, imports = [], [], []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)
        elif isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append("." * (node.level or 0) + (node.module or ""))
    return {"functions": sorted(set(functions)), "classes": sorted(set(classes)),
            "imports": sorted(set(imports))}


def compare_python_symbols(old_source: str, new_source: str) -> dict[str, Any]:
    old, new = _python_symbols(old_source), _python_symbols(new_source)
    if "parse_error" in old or "parse_error" in new:
        return {"available": False, "old": old, "new": new}
    result = {}
    for key in ("functions", "classes", "imports"):
        result[key] = {"added": sorted(set(new[key]) - set(old[key])),
                       "removed": sorted(set(old[key]) - set(new[key]))}
    return {"available": True, **result,
            "note": "Структурное сравнение объявлений Python; не доказывает изменение поведения."}


# ZIP member comparison is performed in memory; archive contents are never extracted.
import zipfile
from pathlib import PurePosixPath

ZIP_MAX_ARCHIVE = 100 * 1024 * 1024
ZIP_MAX_MEMBER = 10 * 1024 * 1024
ZIP_MAX_TOTAL = 50 * 1024 * 1024


def _zip_members(path: Path) -> dict[str, bytes]:
    path = Path(path)
    if path.stat().st_size > ZIP_MAX_ARCHIVE:
        raise ValueError("Архив превышает лимит 100 MiB.")
    result: dict[str, bytes] = {}
    total = 0
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\\\", "/")
            pure = PurePosixPath(name)
            if pure.is_absolute() or ".." in pure.parts or "\\x00" in name:
                raise ValueError(f"Подозрительный путь в ZIP: {name[:160]}")
            if name in result:
                raise ValueError(f"Повторяющееся имя файла в ZIP: {name[:160]}")
            if info.file_size > ZIP_MAX_MEMBER:
                raise ValueError(f"Файл в ZIP превышает лимит 10 MiB: {name[:160]}")
            total += info.file_size
            if total > ZIP_MAX_TOTAL:
                raise ValueError("Суммарный распакованный размер превышает лимит 50 MiB.")
            result[name] = archive.read(info)
    return result


def compare_zip_archives(old_path: Path, new_path: Path) -> dict[str, Any]:
    """Compare ZIP members without extracting files to disk."""
    old, new = _zip_members(Path(old_path)), _zip_members(Path(new_path))
    old_names, new_names = set(old), set(new)
    added, removed = sorted(new_names - old_names), sorted(old_names - new_names)
    changed, unchanged = [], 0
    for name in sorted(old_names & new_names):
        old_hash = hashlib.sha256(old[name]).hexdigest()
        new_hash = hashlib.sha256(new[name]).hexdigest()
        if old_hash == new_hash:
            unchanged += 1
            continue
        item: dict[str, Any] = {"path": name, "old_sha256": old_hash, "new_sha256": new_hash}
        try:
            if len(old[name]) <= TEXT_LIMIT and len(new[name]) <= TEXT_LIMIT and b"\\0" not in old[name] + new[name]:
                old_text, new_text = old[name].decode("utf-8-sig"), new[name].decode("utf-8-sig")
                lines = list(difflib.unified_diff(old_text.splitlines(), new_text.splitlines(),
                                                  fromfile=f"old/{name}", tofile=f"new/{name}",
                                                  lineterm="", n=3))
                item.update({"change_kind": "text", "diff_available": True,
                             "diff": lines[:DIFF_LINE_LIMIT], "diff_truncated": len(lines) > DIFF_LINE_LIMIT})
                if name.lower().endswith(".py"):
                    item["python_symbols"] = compare_python_symbols(old_text, new_text)
            else:
                item.update({"change_kind": "binary_or_large", "diff_available": False})
        except UnicodeError:
            item.update({"change_kind": "binary_or_large", "diff_available": False})
        changed.append(item)
    return {
        "added": added, "removed": removed, "changed": changed, "unchanged_count": unchanged,
        "counts": {"added": len(added), "removed": len(removed), "changed": len(changed), "unchanged": unchanged},
        "method": "ZIP members read in memory without extraction; SHA-256 plus bounded UTF-8 unified diff.",
        "limits": {"archive_bytes": ZIP_MAX_ARCHIVE, "member_bytes": ZIP_MAX_MEMBER, "total_uncompressed_bytes": ZIP_MAX_TOTAL},
    }
