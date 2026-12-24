"""Анализ HTML-приложений без выполнения скриптов и без сети."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlparse

from pao.core.config import LIMITS

JS_LIB_HINTS = {
    "react": r"react(?:-dom)?(?:\.production)?(?:\.min)?\.js|__react", "vue": r"vue(?:\.global)?(?:\.min)?\.js",
    "jquery": r"jquery", "bootstrap": r"bootstrap", "tailwind": r"tailwind", "chart.js": r"chart(?:\.umd)?(?:\.min)?\.js",
    "three.js": r"three(?:\.module)?(?:\.min)?\.js", "alpine.js": r"alpine", "htmx": r"htmx",
}
LOCAL_SCHEMES = ("http://", "https://", "//", "data:", "javascript:", "mailto:", "tel:", "#")


def _is_local_ref(value: str) -> bool:
    value = value.strip()
    return bool(value) and not value.lower().startswith(LOCAL_SCHEMES)


def _clean_url(value: str) -> str:
    parsed = urlparse(value.strip())
    return parsed.path or value.strip()


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self.headings: list[str] = []
        self._heading_buf: list[str] | None = None
        self._heading_tag = ""
        self.css_links: list[str] = []
        self.script_srcs: list[str] = []
        self.images: list[str] = []
        self.anchors: list[str] = []
        self.inline_style_attr = 0
        self.inline_styles = 0
        self.inline_scripts = 0
        self.inline_script_text: list[str] = []
        self._in_script = False
        self._script_buf: list[str] = []
        self._in_style = False
        self.imports: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        data = {key.lower(): (value or "") for key, value in attrs}
        if "style" in data and data["style"].strip():
            self.inline_style_attr += 1
        if tag == "title":
            self._in_title = True
        elif tag in {"h1", "h2"}:
            self._heading_buf = []
            self._heading_tag = tag
        elif tag == "link":
            rel = data.get("rel", "").lower()
            href = data.get("href", "").strip()
            if "stylesheet" in rel and href:
                self.css_links.append(href)
        elif tag == "script":
            src = data.get("src", "").strip()
            if src:
                self.script_srcs.append(src)
            else:
                self.inline_scripts += 1
                self._in_script = True
                self._script_buf = []
        elif tag == "style":
            self.inline_styles += 1
            self._in_style = True
        elif tag == "img" and data.get("src", "").strip():
            self.images.append(data["src"].strip())
        elif tag == "a" and data.get("href", "").strip():
            self.anchors.append(data["href"].strip())

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        elif tag == self._heading_tag and self._heading_buf is not None:
            text = re.sub(r"\s+", " ", "".join(self._heading_buf)).strip()
            if text:
                self.headings.append(text)
            self._heading_buf = None
            self._heading_tag = ""
        elif tag == "script" and self._in_script:
            self.inline_script_text.append("".join(self._script_buf))
            self._in_script = False
        elif tag == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._heading_buf is not None:
            self._heading_buf.append(data)
        if self._in_script:
            self._script_buf.append(data)


def analyze_html(path: Path, limit: int = LIMITS.html_analyze_limit) -> dict[str, Any]:
    result: dict[str, Any] = {
        "valid": False, "error": None, "title": "", "headings": [], "interface_name": "",
        "has_css": False, "has_js": False, "inline_styles": 0, "inline_style_attrs": 0,
        "inline_scripts": 0, "script_count": 0, "style_links": [], "script_srcs": [],
        "images": [], "local_refs": [], "external_deps": [], "libraries": [],
        "standalone_app": False, "standalone_reason": "", "app_score": 0,
    }
    try:
        with path.open("rb") as fh:
            raw = fh.read(limit + 1)
        result["truncated"] = len(raw) > limit
        text = raw[:limit].decode("utf-8-sig", errors="replace")
    except OSError as exc:
        result["error"] = f"Не удалось прочитать HTML: {exc}"
        return result
    parser = _Collector()
    try:
        parser.feed(text)
        parser.close()
        result["valid"] = True
    except Exception as exc:  # HTMLParser терпим, но повреждённый ввод не должен ронять скан.
        result["error"] = f"HTML разобран частично: {exc}"
    title = re.sub(r"\s+", " ", parser.title).strip()
    result["title"] = title[:160]
    result["headings"] = parser.headings[:20]
    result["interface_name"] = result["title"] or (parser.headings[0] if parser.headings else "")
    all_refs = parser.css_links + parser.script_srcs + parser.images + parser.anchors
    local = sorted({_clean_url(ref) for ref in all_refs if _is_local_ref(ref)})
    external = sorted({ref.strip() for ref in all_refs if ref.strip().lower().startswith(("http://", "https://", "//"))})
    inline_script = "\n".join(parser.inline_script_text)
    inline_css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", text, re.IGNORECASE | re.DOTALL))
    for match in re.finditer(r"@import\s+(?:url\()?['\"]?([^'\")\s;]+)", inline_css, re.IGNORECASE):
        url = match.group(1)
        if _is_local_ref(url):
            local.append(_clean_url(url))
        else:
            external.append(url)
    libs: set[str] = set()
    haystack = " ".join(parser.script_srcs + [inline_script])
    for lib, pattern in JS_LIB_HINTS.items():
        if re.search(pattern, haystack, re.IGNORECASE):
            libs.add(lib)
    has_css = bool(parser.css_links or parser.inline_styles or parser.inline_style_attr)
    has_js = bool(parser.script_srcs or parser.inline_scripts or inline_script.strip())
    app_score = 0
    if result["interface_name"]:
        app_score += 1
    if has_css:
        app_score += 2
    if has_js:
        app_score += 2
    if len(re.findall(r"<(div|section|main|canvas|button|input|form|table)\b", text, re.IGNORECASE)) >= 3:
        app_score += 2
    if len(text) >= 1500:
        app_score += 1
    standalone = app_score >= 5
    reason = "Есть интерфейс, стили и/или скрипты; похоже на самостоятельное приложение." if standalone else "Недостаточно признаков самостоятельного приложения (может быть фрагментом или документом)."
    result.update({
        "has_css": has_css, "has_js": has_js, "inline_styles": parser.inline_styles,
        "inline_style_attrs": parser.inline_style_attr, "inline_scripts": parser.inline_scripts,
        "script_count": len(parser.script_srcs) + parser.inline_scripts,
        "style_links": sorted(set(parser.css_links)), "script_srcs": sorted(set(parser.script_srcs)),
        "images": sorted(set(parser.images))[:100], "local_refs": sorted(set(local))[:200],
        "external_deps": sorted(set(external))[:200], "libraries": sorted(libs),
        "standalone_app": standalone, "standalone_reason": reason, "app_score": app_score,
        "text_preview": text[:8192],
    })
    return result


def html_link_exists(html_path: Path, ref: str) -> bool:
    """Проверяет только локальные относительные ссылки, не выходя за папку HTML."""
    cleaned = _clean_url(ref).split("?", 1)[0].split("#", 1)[0]
    if not cleaned:
        return False
    try:
        target = (html_path.parent / cleaned).resolve()
        target.relative_to(html_path.parent.resolve())
        return target.is_file()
    except (ValueError, OSError):
        return False
