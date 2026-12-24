"""Безопасный анализ архивов без распаковки на диск и без запуска кода."""

from __future__ import annotations

import json
import re
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from pao.core.config import LIMITS, Limits
from pao.version_analyzer.analyzer import dedupe_versions, extract_versions

README_RE = re.compile(r"^readme(\.|$)", re.IGNORECASE)
VERSION_FILE_RE = re.compile(r"^(version|version\.txt|changelog|changelog\.md|changes\.md|history\.md)$", re.IGNORECASE)
DEP_FILES = {"package.json", "requirements.txt", "pyproject.toml", "platformio.ini", "pipfile", "composer.json", "gemfile", "go.mod", "cargo.toml", "package-lock.json", "yarn.lock", "pnpm-lock.yaml"}
SOURCE_EXTS = {".py", ".ino", ".pde", ".c", ".cpp", ".h", ".hpp", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".java", ".kt", ".go", ".rs", ".php", ".rb", ".sh", ".lua"}
CONFIG_EXTS = {".ini", ".cfg", ".conf", ".json", ".yaml", ".yml", ".toml", ".xml", ".properties", ".env"}
GENERIC_HINTS = {"app", "web", "client", "server", "project", "firmware", "html", "site", "main", "src", "code", "test", "demo", "esp32", "esp8266", "arduino", "platformio", "readme", "documentation", "docs", "документация", "проект", "инструкция"}
LIBRARY_PATTERNS = {
    "mqtt": r"\bmqtt\b|paho-mqtt|pubsubclient", "homeassistant": r"home[\s_-]?assistant|hass",
    "tuya": r"\btuya\b|tuyapi|localtuya", "platformio": r"platformio", "arduino": r"\barduino\b",
    "esp32": r"esp32", "esp8266": r"esp8266", "esphome": r"esphome", "fastapi": r"fastapi",
    "flask": r"\bflask\b", "django": r"django", "react": r"\breact\b", "vue": r"\bvue\b",
    "angular": r"@angular/", "bootstrap": r"bootstrap", "tailwind": r"tailwind", "jquery": r"jquery",
    "ble": r"\bbluetooth\b|\bble\b|bleak|nimble", "websocket": r"websocket", "lvgl": r"\blvgl\b",
    "chartjs": r"chart\.js|chartjs", "threejs": r"three\.js|threejs",
}
GENERIC_ZIP_NAMES = {"package.json", "package-lock.json", "readme.md", "license", ".gitignore", ".ds_store"}


def suspicious_member_name(name: str) -> bool:
    """Признаки Zip Slip: абсолютный путь, .., буква диска, обратные слэши, NUL."""
    if not name or "\x00" in name or "\\" in name:
        return True
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        return True
    parts = normalized.split("/")
    return any(part == ".." for part in parts)


def _clean_hint(value: str) -> str | None:
    value = re.sub(r"\s+", " ", value).strip(" .:-—–")
    if not value or value.lower() in GENERIC_HINTS or len(value) > 48:
        return None
    if not re.search(r"[A-Za-zА-Яа-яЁё]{2,}", value):
        return None
    return value


def _read_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> bytes:
    with zf.open(info, "r") as fh:
        return fh.read(limit + 1)[:limit]


def _extract_archive_texts(zf: zipfile.ZipFile, candidates: list[zipfile.ZipInfo], encrypted: bool, limit: int) -> list[dict[str, str]]:
    texts: list[dict[str, str]] = []
    budget = 0
    for info in candidates[:24]:
        if budget >= 256 * 1024:
            break
        try:
            raw = _read_member(zf, info, min(limit, 64 * 1024))
        except (OSError, RuntimeError, zipfile.BadZipFile, NotImplementedError):
            continue
        budget += len(raw)
        text = raw.decode("utf-8-sig", errors="replace")
        texts.append({"name": info.filename, "text": text[:16000]})
    return texts


def _detect_hints(texts: list[dict[str, str]], names: list[str]) -> tuple[list[dict[str, Any]], list[str], list[dict[str, str]]]:
    hints: list[dict[str, Any]] = []
    libraries: set[str] = set()
    versions: list[dict[str, str]] = []
    for item in texts:
        name, text = item["name"], item["text"]
        base = PurePosixPath(name).name.lower()
        versions.extend(extract_versions(PurePosixPath(name).name, text, PurePosixPath(name).name))
        # Library signals are accepted from dependency/metadata files only.
        # Arbitrary README/CHANGELOG prose can mention unrelated projects.
        if base in DEP_FILES:
            for lib, pattern in LIBRARY_PATTERNS.items():
                if re.search(pattern, text, re.IGNORECASE):
                    libraries.add(lib)
        if base == "package.json":
            try:
                data = json.loads(text)
            except ValueError:
                data = {}
            if isinstance(data, dict):
                for key in ("dependencies", "devDependencies", "peerDependencies"):
                    deps = data.get(key)
                    if isinstance(deps, dict):
                        for dep in deps:
                            libraries.add(str(dep).lower())
                hint = _clean_hint(str(data.get("name", "")))
                if hint:
                    hints.append({"name": hint, "source": "package.json", "confidence": 0.6})
                if isinstance(data.get("version"), str):
                    versions.extend(extract_versions("package.json", f'"version": "{data["version"]}"', "package.json"))
        elif base == "platformio.ini":
            libraries.add("platformio")
            for env in re.findall(r"^\s*\[env:([^\]]+)\]", text, re.MULTILINE):
                hint = _clean_hint(env)
                if hint:
                    hints.append({"name": hint, "source": "platformio.ini", "confidence": 0.5})
            if "lib_deps" in text:
                libraries.add("platformio-lib_deps")
        elif base.startswith("readme"):
            md = re.search(r"^\s*#\s+(.+)$", text, re.MULTILINE)
            html = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.IGNORECASE | re.DOTALL)
            raw = (md.group(1) if md else html.group(1) if html else "")
            hint = _clean_hint(re.sub(r"<[^>]+>", "", raw))
            if hint:
                hints.append({"name": hint, "source": "README", "confidence": 0.5})
    # Уникальные подсказки с приоритетом более уверенных источников.
    unique: dict[str, dict[str, Any]] = {}
    for hint in sorted(hints, key=lambda h: -h["confidence"]):
        key = hint["name"].lower()
        unique.setdefault(key, hint)
    return list(unique.values())[:12], sorted(libraries)[:80], dedupe_versions(versions)


def analyze_zip(path: Path, limits: Limits = LIMITS) -> dict[str, Any]:
    """Читает центральный каталог, ограничивает объёмы и ничего не извлекает."""
    result: dict[str, Any] = {
        "format": "zip", "valid": False, "error": None, "encrypted": False,
        "members_count": 0, "files_count": 0, "dirs_count": 0,
        "total_uncompressed": 0, "compressed_size": 0, "max_ratio": 0.0,
        "too_many_files": False, "bomb_risk": False, "zip_slip_risk": False,
        "suspicious_paths": [], "duplicate_names": [], "truncated_members": False,
        "integrity": "not_checked", "integrity_note": "", "warnings": [],
        "members": [], "directories": [], "readmes": [], "source_files": [],
        "config_files": [], "dependency_files": [], "top_level": [],
        "project_type": [], "project_hints": [], "libraries": [],
        "versions": [], "texts": [],
    }
    try:
        with zipfile.ZipFile(path, "r") as zf:
            infos = zf.infolist()
            result["members_count"] = len(infos)
            result["too_many_files"] = len(infos) > limits.archive_max_members
            name_counts = Counter(info.filename for info in infos)
            result["duplicate_names"] = sorted(name for name, n in name_counts.items() if n > 1)[:50]
            listed = infos[: limits.archive_max_members]
            result["truncated_members"] = len(infos) > len(listed)
            members: list[dict[str, Any]] = []
            suspicious: list[str] = []
            encrypted = False
            total_uncompressed = 0
            total_compressed = 0
            text_candidates: list[zipfile.ZipInfo] = []
            readmes: list[str] = []
            source_files: list[str] = []
            config_files: list[str] = []
            dep_files: list[str] = []
            directories: set[str] = set()
            top_level: set[str] = set()
            extensions: Counter[str] = Counter()
            for info in listed:
                name = info.filename
                is_dir = info.is_dir()
                sus = suspicious_member_name(name)
                if sus:
                    suspicious.append(name)
                if info.flag_bits & 0x1:
                    encrypted = True
                total_uncompressed += info.file_size
                total_compressed += info.compress_size
                ratio = info.file_size / max(info.compress_size, 1)
                result["max_ratio"] = max(result["max_ratio"], ratio)
                base = PurePosixPath(name.replace("\\", "/")).name
                lower_base = base.lower()
                ext = PurePosixPath(base).suffix.lower()
                if not is_dir:
                    extensions[ext] += 1
                    top_level.add(name.replace("\\", "/").split("/", 1)[0] if "/" in name.replace("\\", "/") else "(корень)")
                else:
                    directories.add(name.rstrip("/"))
                parts = name.replace("\\", "/").split("/")
                if len(parts) > 1 and not is_dir:
                    directories.add("/".join(parts[:-1]))
                if not is_dir:
                    if README_RE.match(base):
                        readmes.append(name)
                    if ext in SOURCE_EXTS:
                        source_files.append(name)
                    if ext in CONFIG_EXTS or lower_base in {"platformio.ini", "dockerfile", "makefile"}:
                        config_files.append(name)
                    if lower_base in DEP_FILES:
                        dep_files.append(name)
                    if not sus and (README_RE.match(base) or VERSION_FILE_RE.match(base) or lower_base in DEP_FILES or lower_base in {"pyproject.toml", "requirements.txt"}):
                        if len(text_candidates) < 24:
                            text_candidates.append(info)
                if len(members) < limits.archive_compare_limit:
                    members.append({
                        "name": name, "size": info.file_size, "compressed": info.compress_size,
                        "crc": info.CRC & 0xFFFFFFFF, "is_dir": is_dir, "encrypted": bool(info.flag_bits & 0x1),
                        "suspicious": sus,
                    })
            result.update({
                "files_count": sum(1 for i in listed if not i.is_dir()),
                "dirs_count": len(directories), "directories": sorted(directories)[:2000],
                "total_uncompressed": total_uncompressed, "compressed_size": total_compressed,
                "encrypted": encrypted, "suspicious_paths": suspicious[:200],
                "zip_slip_risk": bool(suspicious), "bomb_risk": bool(
                    total_uncompressed > limits.archive_max_uncompressed
                    or result["max_ratio"] > limits.archive_max_ratio
                    or result["too_many_files"]
                ),
                "members": members, "readmes": readmes[:100], "source_files": source_files[:2000],
                "config_files": config_files[:1000], "dependency_files": dep_files[:500],
                "top_level": sorted(top_level)[:200],
            })
            if result["too_many_files"]:
                result["warnings"].append(f"Архив содержит больше {limits.archive_max_members} элементов: список ограничен.")
            if result["zip_slip_risk"]:
                result["warnings"].append("Обнаружены подозрительные пути (Zip Slip). Распаковка запрещена, архив помечен для проверки.")
            if result["bomb_risk"]:
                result["warnings"].append("Превышен лимит размера/сжатия: возможна архивная бомба. Содержимое не читалось.")
            if result["duplicate_names"]:
                result["warnings"].append("В архиве есть повторяющиеся имена файлов.")
            if encrypted:
                result["warnings"].append("Архив зашифрован: содержимое не читалось, пароль не подбирался.")
            # Целостность: CRC-проверка распаковкой только для безопасных архивов разумного размера.
            if not encrypted and not result["bomb_risk"] and total_uncompressed <= 512 * 1024 * 1024 and len(listed) <= 3000:
                try:
                    bad = zf.testzip()
                    if bad:
                        result["integrity"] = "bad"
                        result["integrity_note"] = f"Повреждён элемент: {bad}"
                        result["warnings"].append(result["integrity_note"])
                    else:
                        result["integrity"] = "ok"
                        result["integrity_note"] = "CRC всех элементов проверены."
                except (zipfile.BadZipFile, RuntimeError, OSError, NotImplementedError, EOFError) as exc:
                    result["integrity"] = "bad"
                    result["integrity_note"] = f"Ошибка целостности: {exc}"
                    result["warnings"].append(result["integrity_note"])
            else:
                result["integrity"] = "skipped_large"
                result["integrity_note"] = "Полная CRC-проверка пропущена из-за размера, шифрования или риска бомбы."
            if encrypted or result["bomb_risk"]:
                texts: list[dict[str, str]] = []
            else:
                texts = _extract_archive_texts(zf, text_candidates, encrypted, limits.archive_read_limit)
            hints, libraries, versions = _detect_hints(texts, [m["name"] for m in members])
            project_types: list[str] = []
            bases = {PurePosixPath(i.filename).name.lower() for i in listed}
            if "platformio.ini" in bases:
                project_types.append("PlatformIO / ESP32")
            if "package.json" in bases:
                project_types.append("Node.js / Web")
            if any(i.filename.lower().endswith((".ino", ".pde")) for i in listed):
                project_types.append("Arduino")
            if any(i.filename.lower().endswith((".html", ".htm")) for i in listed):
                project_types.append("HTML-приложение")
            if any(i.filename.lower().endswith(".py") for i in listed):
                project_types.append("Python")
            result.update({
                "project_type": project_types, "project_hints": hints,
                "libraries": libraries, "versions": versions, "texts": texts,
            })
            result["valid"] = result["integrity"] != "bad"
            if not result["valid"]:
                result["error"] = result["integrity_note"]
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, EOFError, ValueError) as exc:
        result["error"] = f"Повреждённый или недоступный ZIP: {exc}"
        result["valid"] = False
        result["integrity"] = "bad"
    return result


ARCHIVE_ANALYZERS: dict[str, Callable[[Path, Limits], dict[str, Any]]] = {".zip": analyze_zip}


def analyze_archive(path: Path, ext: str, limits: Limits = LIMITS) -> dict[str, Any]:
    """Точка расширения: новые форматы добавляются в ARCHIVE_ANALYZERS."""
    analyzer = ARCHIVE_ANALYZERS.get(ext.lower())
    if analyzer is None:
        return {
            "format": ext.lower().lstrip("."), "valid": False, "unsupported": True,
            "error": f"Формат {ext or 'без расширения'} не поддерживается в v1.0. Архив не распаковывался.",
            "warnings": ["Поддержка RAR/7z/TAR запланирована как расширяемая и не входит в обязательные зависимости."],
        }
    return analyzer(path, limits)
