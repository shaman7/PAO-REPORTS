"""Категоризация изображений по имени и сигнатуре. Файлы не изменяются."""

from __future__ import annotations

import re
import struct
from pathlib import Path, PurePosixPath
from typing import Any

CATEGORY_RU = {
    "scheme": "схема", "screenshot": "скриншот интерфейса", "photo": "фотография устройства",
    "drawing": "чертёж", "logo": "логотип", "other": "прочее изображение",
}
KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("logo", ("logo", "логотип", "favicon", "icon", "эмблем", "emblem", "brand")),
    ("drawing", ("drawing", "blueprint", "чертеж", "чертёж", "dimension", "габарит", "cad", "layout_plan", "plan_")),
    ("scheme", ("scheme", "schematic", "схема", "wiring", "pinout", "circuit", "подключ", "распинов", "diagram", "diagr", "block")),
    ("screenshot", ("screenshot", "screen_shot", "скрин", "screen", "ui_", "_ui", "interface", "интерфейс", "preview", "dashboard")),
    ("photo", ("photo", "фото", "dsc_", "img_", "image_", "camera", "устройств", "device", "board", "pcb")),
]


def _dimensions(data: bytes, ext: str) -> tuple[int | None, int | None, str]:
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
        width, height = struct.unpack(">II", data[16:24])
        return int(width), int(height), "png"
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        width, height = struct.unpack("<HH", data[6:10])
        return width, height, "gif"
    if data[:2] == b"\xff\xd8":
        index = 2
        while index + 9 < len(data):
            if data[index] != 0xFF:
                break
            marker = data[index + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                height, width = struct.unpack(">HH", data[index + 5:index + 9])
                return width, height, "jpeg"
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                index += 2
                continue
            length = struct.unpack(">H", data[index + 2:index + 4])[0]
            if length < 2:
                break
            index += 2 + length
    if ext in {".bmp"} and len(data) >= 26 and data[:2] == b"BM":
        width, height = struct.unpack("<ii", data[18:26])
        return abs(width), abs(height), "bmp"
    if ext == ".svg" or b"<svg" in data[:512].lower():
        return None, None, "svg"
    return None, None, "unknown"


def analyze_image(path: Path, max_bytes: int = 1024 * 1024) -> dict[str, Any]:
    name = PurePosixPath(path.name).stem.lower()
    ext = PurePosixPath(path.name).suffix.lower()
    category_key, reason = "other", "Явных ключевых слов категории в имени не найдено."
    for key, words in KEYWORDS:
        matched = next((word for word in words if word in name), None)
        if matched:
            category_key, reason = key, f"Ключевое слово в имени: «{matched}»."
            break
    width = height = None
    fmt = ext.lstrip(".")
    valid = True
    error = None
    try:
        with path.open("rb") as fh:
            head = fh.read(max_bytes)
        width, height, detected = _dimensions(head, ext)
        if detected != "unknown":
            fmt = detected
        if ext in {".png", ".jpg", ".jpeg", ".gif", ".bmp"} and detected == "unknown":
            valid, error = False, "Сигнатура изображения не распознана (возможно, файл повреждён)."
    except OSError as exc:
        valid, error = False, f"Не удалось прочитать изображение: {exc}"
    return {
        "category": CATEGORY_RU[category_key], "category_key": category_key, "reason": reason,
        "width": width, "height": height, "format": fmt, "valid": valid, "error": error,
        "original_name": path.name, "note": "Оригинальное имя и файл сохранены без изменений.",
    }
