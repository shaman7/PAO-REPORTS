"""Модели данных сканирования. Хранятся в SQLite как JSON-снимок."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class FileRecord:
    id: str
    rel_path: str
    name: str
    parent: str
    ext: str
    size: int
    mtime: str
    mtime_ts: float
    sha256: str | None
    kind: str
    project: str = "UNKNOWN"
    confidence: float = 0.0
    needs_review: bool = True
    classification_source: str = "automatic"
    evidence: list[str] = field(default_factory=list)
    versions: list[dict[str, Any]] = field(default_factory=list)
    archive: dict[str, Any] | None = None
    html: dict[str, Any] | None = None
    image: dict[str, Any] | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScanResult:
    scan_id: str
    started_at: str
    finished_at: str = ""
    status: str = "running"
    source: str = ""
    output: str = ""
    duration_seconds: float = 0.0
    total_files: int = 0
    total_size: int = 0
    counts: dict[str, int] = field(default_factory=dict)
    files: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    projects: list[dict[str, Any]] = field(default_factory=list)
    versions: list[dict[str, Any]] = field(default_factory=list)
    comparisons: list[dict[str, Any]] = field(default_factory=list)
    duplicates: list[dict[str, Any]] = field(default_factory=list)
    reports: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    incoming: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ScanResult":
        allowed = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in allowed})


def make_file_id(rel_path: str) -> str:
    """Стабильный ID файла внутри выгрузки — по относительному пути."""
    import hashlib

    return "f_" + hashlib.sha256(rel_path.encode("utf-8", "surrogatepass")).hexdigest()[:16]
