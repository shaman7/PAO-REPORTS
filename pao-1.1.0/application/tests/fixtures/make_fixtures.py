"""Генератор тестовых данных PAO: создаёт tests/fixtures/Telegram_Export.

Запуск:  python tests/fixtures/make_fixtures.py
Данные детерминированы и не содержат ничего, кроме синтетических примеров.
"""

from __future__ import annotations

import shutil
import struct
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "Telegram_Export"


def _png(width: int = 3, height: int = 2) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + b"\xff\x80\x20" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _zip(path: Path, members: dict[str, str | bytes]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in members.items():
            zf.writestr(name, content)


def build(target: Path = ROOT) -> Path:
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)

    # --- BMS: две версии одного проекта (PlatformIO / ESP32) ---
    common_ini = "[env:esp32dev]\nplatform = espressif32\nboard = esp32dev\nlib_deps = bms\n"
    _zip(target / "BMS_v4.4.5.zip", {
        "platformio.ini": common_ini,
        "README.md": "# BMS\nBattery Management System for LiFePO4 pack, version 4.4.5\n",
        "VERSION": "4.4.5\n",
        "src/main.cpp": "// BMS 4.4.5\nint main() { return 0; }\n",
    })
    _zip(target / "BMS_v5.9.zip", {
        "platformio.ini": common_ini,
        "README.md": "# BMS\nBattery Management System for LiFePO4 pack, version 5.9\n",
        "VERSION": "5.9\n",
        "src/main.cpp": "// BMS 5.9\nint main() { return 1; }\n",
        "src/balancer.cpp": "// new in 5.9\n",
    })

    # --- Известный проект из HTML-приложения со связями CSS/JS ---
    mirror = target / "smart_mirror"
    mirror.mkdir()
    (mirror / "index.html").write_text(
        "<!doctype html><html lang='ru'><head><meta charset='utf-8'><title>Smart Mirror</title>"
        "<link rel='stylesheet' href='style.css'></head><body><h1>Smart Mirror Dashboard</h1>"
        "<div id='clock'></div><script src='app.js'></script></body></html>", encoding="utf-8")
    (mirror / "style.css").write_text("body{margin:0;background:#000;color:#fff}\n", encoding="utf-8")
    (mirror / "app.js").write_text("// Smart Mirror clock module\nsetInterval(() => {}, 1000);\n", encoding="utf-8")

    # --- Изображения ---
    images = target / "images"
    images.mkdir()
    (images / "bms_scheme_diagram.png").write_bytes(_png())
    (images / "screenshot_dashboard.png").write_bytes(_png(4, 3))
    (images / "photo_device_board.png").write_bytes(_png(2, 2))
    (images / "logo_bms.png").write_bytes(_png(1, 1))

    # --- Неизвестный проект ---
    _zip(target / "notes_backup.zip", {"readme.txt": "Заметки по дому", "data/list.txt": "a\nb\n"})

    # --- Дубликаты и вложенные каталоги ---
    (target / "notes.txt").write_text("Одинаковый текст для проверки дубликатов\n", encoding="utf-8")
    nested = target / "nested" / "deep"
    nested.mkdir(parents=True)
    (nested / "копия_notes.txt").write_text("Одинаковый текст для проверки дубликатов\n", encoding="utf-8")
    (nested / "файл с юникодом.txt").write_text("Привет, мир\n", encoding="utf-8")
    (target / "empty.txt").write_bytes(b"")

    # --- Повреждённый ZIP ---
    (target / "corrupt.zip").write_bytes(b"this is not a valid zip archive")

    # --- ZIP с подозрительными путями (Zip Slip) ---
    _zip(target / "suspicious_paths.zip", {"../../evil.txt": "bad", "ok/readme.txt": "ok"})

    # --- Термостат (ещё один известный проект) ---
    _zip(target / "Thermostat_Ferroli_v1.2.zip", {
        "README.md": "# Thermostat Ferroli\nУправление котлом Ferroli по MQTT\n",
        "version.txt": "1.2\n",
        "thermostat.ino": "// ferroli thermostat\n",
    })

    # --- Неподдерживаемый формат ---
    (target / "old_project.rar").write_bytes(b"Rar!\x1a\x07\x00synthetic")
    return target


if __name__ == "__main__":
    print("Созданы тестовые данные:", build())
