"""Stable, local-only identity primitives for PAO Project Intelligence 1.4.0."""
from __future__ import annotations

import hashlib
import os
import unicodedata
from pathlib import PurePosixPath


def _digest(namespace: str, *parts: str) -> str:
    payload = "\0".join((namespace, *parts)).encode("utf-8", "surrogatepass")
    return hashlib.sha256(payload).hexdigest()


def normalize_source_path(path: str) -> str:
    """Canonicalize a SOURCE path without resolving or modifying its contents."""
    expanded = os.path.abspath(os.path.expanduser(path))
    return unicodedata.normalize("NFC", os.path.normcase(os.path.normpath(expanded)))


def source_id(source_path: str) -> str:
    return "src_" + _digest("pao-source-v1", normalize_source_path(source_path))[:24]


def project_id(source_path: str, project_name: str) -> str:
    name = unicodedata.normalize("NFC", project_name.strip()).casefold()
    return "prj_" + _digest("pao-project-v1", source_id(source_path), name)[:24]


def file_id(source_path: str, project_name: str, relative_path: str) -> str:
    rel = PurePosixPath(relative_path.replace("\\", "/")).as_posix()
    return "fil_" + _digest("pao-file-v1", project_id(source_path, project_name), rel)[:24]


def version_id(source_path: str, project_name: str, relative_path: str, sha256: str | None) -> str:
    return "ver_" + _digest(
        "pao-version-v1", file_id(source_path, project_name, relative_path), (sha256 or "").lower()
    )[:24]


def identity_record(source_path: str, project_name: str, relative_path: str,
                    sha256: str | None = None) -> dict[str, str]:
    """Return stable scoped IDs; path-based IDs intentionally do not claim rename detection."""
    return {
        "source_id": source_id(source_path),
        "project_id": project_id(source_path, project_name),
        "file_id": file_id(source_path, project_name, relative_path),
        "version_id": version_id(source_path, project_name, relative_path, sha256),
        "identity_scope": "source-path/project-name/relative-path",
        "rename_detection": "content-hash-candidate; manual confirmation required",
    }
