"""Поиск точных дубликатов (SHA-256) и вероятных похожих версий."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from pao.core.config import LIMITS
from pao.scanner.kinds import TEXT_EXTS

VERSION_NOISE_RE = re.compile(r"(?i)(?:^|[\s_\-.])v?\d+(?:[._]\d+)*(?:[\s_\-]*(?:ha|final|new|old|copy|backup|beta|alpha|rc\d*))?(?=$|[\s_\-.])")
GENERIC_STEMS = {"index", "main", "style", "styles", "script", "app", "readme", "package", "config", "settings", "license", "changelog", "version", "dockerfile", "makefile", "manifest", "robots", "favicon", "server", "client", "utils", "helpers", "test", "tests"}
TEXT_SIMILARITY_KINDS = {"html", "style", "script", "document", "code", "config"}


class _UnionFind:
    def __init__(self, items: list[int]) -> None:
        self.parent = {item: item for item in items}

    def find(self, item: int) -> int:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra

    def groups(self) -> list[list[int]]:
        result: dict[int, list[int]] = defaultdict(list)
        for item in self.parent:
            result[self.find(item)].append(item)
        return [sorted(group) for group in result.values() if len(group) > 1]


def _ref(record: dict[str, Any]) -> dict[str, Any]:
    return {key: record.get(key) for key in ("id", "name", "rel_path", "project", "size", "sha256", "kind")}


def _norm_stem(name: str) -> str:
    stem = Path(name).stem.lower()
    stem = VERSION_NOISE_RE.sub(" ", stem)
    return re.sub(r"[^a-zа-яё0-9]+", "", stem)


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-zа-яё0-9_]{2,}", text.lower()))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    union = len(a | b)
    return len(a & b) / union if union else 0.0


class DuplicateDetector:
    def __init__(self, source: Path) -> None:
        self.source = source

    def detect(self, files: list[dict[str, Any]]) -> list[dict[str, Any]]:
        groups: list[dict[str, Any]] = []
        by_sha: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for record in files:
            if record.get("sha256"):
                by_sha[record["sha256"]].append(record)
        for sha, records in sorted(by_sha.items(), key=lambda item: (-len(item[1]), item[0])):
            if len(records) < 2:
                continue
            zips = all(r.get("ext") == ".zip" for r in records)
            groups.append({
                "kind": "exact_zip" if zips else "exact",
                "title": "Одинаковые ZIP с разными именами" if zips else "Точные дубликаты (SHA-256)",
                "reason": f"SHA-256 полностью совпадает у {len(records)} файлов. Это точные копии, а не разные версии.",
                "confidence": 1.0, "sha256": sha, "files": [_ref(r) for r in records],
            })
        groups.extend(self._similar_archives(files))
        groups.extend(self._similar_texts(files))
        groups.extend(self._similar_names(files))
        for index, group in enumerate(groups, start=1):
            group["id"] = f"dup-{index}"
        return groups

    def _similar_archives(self, files: list[dict[str, Any]]) -> list[dict[str, Any]]:
        candidates = [f for f in files if f.get("ext") == ".zip" and f.get("archive", {}).get("valid")]
        if len(candidates) < 2:
            return []
        signatures = []
        for record in candidates:
            names = {m["name"] for m in record["archive"].get("members", []) if not m.get("is_dir")}
            signatures.append(names)
        uf = _UnionFind(list(range(len(candidates))))
        best_pairs: dict[tuple[int, int], float] = {}
        for i in range(len(candidates)):
            if not signatures[i]:
                continue
            for j in range(i + 1, len(candidates)):
                if candidates[i].get("sha256") == candidates[j].get("sha256") or not signatures[j]:
                    continue
                size_i, size_j = signatures[i], signatures[j]
                if max(len(size_i), len(size_j)) > 20 * max(1, min(len(size_i), len(size_j))):
                    continue
                score = _jaccard(size_i, size_j)
                if score >= 0.7:
                    uf.union(i, j)
                    # Для группы сохраняем минимальную связь как консервативную оценку.
                    best_pairs[(i, j)] = score
        result: list[dict[str, Any]] = []
        for group in uf.groups():
            scores = [score for (i, j), score in best_pairs.items() if i in group and j in group]
            similarity = min(scores) if scores else 0.7
            result.append({
                "kind": "similar_archive",
                "title": "Похожие ZIP-архивы (вероятно, разные версии)",
                "reason": f"Состав файлов внутри архивов совпадает примерно на {similarity:.0%}; SHA-256 различается. Требуется проверка версий.",
                "confidence": round(min(0.9, 0.55 + similarity / 3), 2),
                "sha256": None, "files": [_ref(candidates[i]) for i in group],
            })
        return result

    def _read_text(self, record: dict[str, Any]) -> str | None:
        size = int(record.get("size") or 0)
        if size > LIMITS.similarity_max_bytes or size < 80:
            return None
        path = self.source / record["rel_path"]
        try:
            with path.open("rb") as fh:
                raw = fh.read(LIMITS.similarity_max_bytes + 1)
            return raw[: LIMITS.similarity_max_bytes].decode("utf-8", errors="ignore")
        except OSError:
            return None

    def _similar_texts(self, files: list[dict[str, Any]]) -> list[dict[str, Any]]:
        buckets: dict[str, list[tuple[int, dict[str, Any], set[str]]]] = defaultdict(list)
        candidates = [
            f for f in files
            if f.get("ext") in TEXT_EXTS and f.get("kind") in TEXT_SIMILARITY_KINDS
            and (f.get("size") or 0) <= LIMITS.similarity_max_bytes and (f.get("size") or 0) >= 80
        ][: LIMITS.similarity_max_files]
        for index, record in enumerate(candidates):
            text = self._read_text(record)
            if text is None:
                continue
            tokens = _tokens(text)
            if len(tokens) >= 12:
                buckets[record.get("ext", "")].append((index, record, tokens))
        result: list[dict[str, Any]] = []
        for ext, bucket in buckets.items():
            if len(bucket) < 2:
                continue
            uf = _UnionFind([idx for idx, _, _ in bucket])
            pair_scores: dict[tuple[int, int], float] = {}
            bucket.sort(key=lambda item: len(item[2]))
            for a_pos in range(len(bucket)):
                ia, ra, ta = bucket[a_pos]
                for b_pos in range(a_pos + 1, len(bucket)):
                    ib, rb, tb = bucket[b_pos]
                    # Размер множеств токенов ограничивает максимально возможный Jaccard.
                    if len(ta) / max(len(tb), 1) < 0.78:
                        continue
                    if len(ta) <= 40 and len(tb) <= 40 and (ra.get("size", 0) > 2.5 * max(1, rb.get("size", 0)) or rb.get("size", 0) > 2.5 * max(1, ra.get("size", 0))):
                        continue
                    if ra.get("sha256") == rb.get("sha256"):
                        continue
                    score = _jaccard(ta, tb)
                    if score >= 0.82:
                        uf.union(ia, ib)
                        pair_scores[(ia, ib)] = score
                        pair_scores[(ib, ia)] = score
            for group in uf.groups():
                group_set = set(group)
                scores = [score for (ia, ib), score in pair_scores.items() if ia in group_set and ib in group_set]
                similarity = min(scores) if scores else 0.82
                records = [next(r for i, r, _ in bucket if i == idx) for idx in group]
                result.append({
                    "kind": "similar_text",
                    "title": "Похожие текстовые файлы / вероятные копии с изменениями",
                    "reason": f"Совпадение набора слов примерно {similarity:.0%} при разных SHA-256. Это не точный дубликат; проверьте вручную.",
                    "confidence": round(min(0.85, 0.45 + similarity / 3), 2),
                    "sha256": None, "files": [_ref(r) for r in records],
                })
        return result

    def _similar_names(self, files: list[dict[str, Any]]) -> list[dict[str, Any]]:
        groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for record in files:
            if record.get("ext") == ".zip" or record.get("kind") in {"image", "archive"}:
                continue
            stem = _norm_stem(record["name"])
            if len(stem) < 4 or stem in GENERIC_STEMS:
                continue
            groups[(stem, record.get("ext", ""))].append(record)
        result: list[dict[str, Any]] = []
        for (stem, ext), records in groups.items():
            if len(records) < 2 or len({r.get("sha256") for r in records}) < 2:
                continue
            sizes = [int(r.get("size") or 0) for r in records]
            if max(sizes) > max(1024, 2 * max(1, min(sizes))):
                continue
            result.append({
                "kind": "similar_name",
                "title": "Одинаковое имя без версии, разное содержимое",
                "reason": "Нормализованные имена совпадают, размеры близки, SHA-256 различается. Возможны копии с изменениями; это не точный дубликат.",
                "confidence": 0.55, "sha256": None, "files": [_ref(r) for r in records],
            })
        return result


def remove_duplicate_groups(groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Убирает группы с тем же набором файлов, оставляя более сильное совпадение."""
    priority = {"exact": 5, "exact_zip": 5, "similar_archive": 4, "similar_text": 3, "similar_name": 2}
    best: dict[tuple[str, ...], dict[str, Any]] = {}
    for group in groups:
        key = tuple(sorted(f["id"] for f in group["files"]))
        if key not in best or priority.get(group["kind"], 0) > priority.get(best[key]["kind"], 0):
            best[key] = group
    ordered = list(best.values())
    for index, group in enumerate(ordered, start=1):
        group["id"] = f"dup-{index}"
    return ordered
