#!/usr/bin/env python3
"""Read-only consistency audit for the user's original REPORTS.zip.

This does not rescan SOURCE data. It validates report bundles already stored
inside REPORTS.zip and prints a concise inventory for CI review.
"""
from __future__ import annotations

import csv
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import PurePosixPath
from typing import Any

ARCHIVE = PurePosixPath(__file__).resolve().parents[3] / "REPORTS.zip"


def _read_json(zf: zipfile.ZipFile, name: str) -> dict[str, Any] | None:
    try:
        value = json.loads(zf.read(name).decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError):
        return None
    return value if isinstance(value, dict) else None


def audit() -> int:
    archive_path = str(ARCHIVE)
    print(f"REPORTS_ARCHIVE={archive_path}")
    if not zipfile.is_zipfile(archive_path):
        print("ERROR: REPORTS.zip is missing or is not a valid ZIP archive.")
        return 2

    failures = 0
    with zipfile.ZipFile(archive_path) as zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        print(f"ARCHIVE_FILES={len(infos)}")
        print(f"ARCHIVE_UNCOMPRESSED_BYTES={sum(i.file_size for i in infos)}")
        names = [i.filename for i in infos]
        master_names = [n for n in names if PurePosixPath(n).name.lower() == "master_report.json"]
        inventory_names = [n for n in names if PurePosixPath(n).name.lower() == "file_inventory.csv"]
        print(f"MASTER_REPORT_JSON_COUNT={len(master_names)}")
        print(f"FILE_INVENTORY_CSV_COUNT={len(inventory_names)}")

        if not master_names:
            print("NOTE: No MASTER_REPORT.json found; archive inventory only.")
            return 0

        for name in master_names:
            data = _read_json(zf, name)
            if data is None:
                print(f"FAIL {name}: invalid JSON")
                failures += 1
                continue
            summary = data.get("summary") or {}
            counts = summary.get("counts") or {}
            files = data.get("files") or []
            unknown = data.get("unknown") or []
            actual_unknown = sum(1 for item in files if item.get("project") == "UNKNOWN")
            project_files = sum(int(p.get("files_count") or 0) for p in data.get("projects") or [])
            expected = {
                "files": len(files),
                "unknown": actual_unknown,
            }
            checks = {
                "summary.files": (counts.get("files"), expected["files"]),
                "summary.unknown": (counts.get("unknown"), expected["unknown"]),
                "unknown_array": (len(unknown), expected["unknown"]),
                "projects_plus_unknown": (project_files + expected["unknown"], expected["files"]),
            }
            ok = True
            for label, (reported, actual) in checks.items():
                passed = reported == actual
                print(f"  {'OK' if passed else 'FAIL'} {label}: report={reported!r}; recomputed={actual!r}")
                ok = ok and passed
            print(
                f"REPORT {name}: version={data.get('version')!r}; "
                f"files={len(files)}; unknown={actual_unknown}; projects={len(data.get('projects') or [])}"
            )
            if not ok:
                failures += 1

            parent = str(PurePosixPath(name).parent)
            candidates = [n for n in inventory_names if str(PurePosixPath(n).parent) == parent]
            if candidates:
                try:
                    rows = list(csv.reader(io.StringIO(zf.read(candidates[0]).decode("utf-8-sig"))))
                    csv_count = max(0, len(rows) - 1)
                    passed = csv_count == len(files)
                    print(f"  {'OK' if passed else 'FAIL'} FILE_INVENTORY.csv: rows={csv_count}; JSON files={len(files)}")
                    if not passed:
                        failures += 1
                except (UnicodeDecodeError, csv.Error):
                    print(f"  FAIL {candidates[0]}: invalid CSV")
                    failures += 1
            else:
                print("  NOTE no matching FILE_INVENTORY.csv beside this report")

    print(f"AUDIT_RESULT={'FAIL' if failures else 'OK'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(audit())
