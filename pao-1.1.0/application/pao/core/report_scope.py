"""Report-scope helpers shared by report generators."""

from __future__ import annotations

from typing import Any, Iterable


def reconcile_file_counts(counts: dict[str, Any] | None,
                          files: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Recalculate file/UNKNOWN totals from the exact records shown in a report."""
    records = list(files)
    result = dict(counts or {})
    result["files"] = len(records)
    result["unknown"] = sum(1 for record in records if record.get("project") == "UNKNOWN")
    return result
