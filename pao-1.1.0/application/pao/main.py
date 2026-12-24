"""Точка входа PAO: запуск локального веб-сервера.

Использование:
    python -m pao.main [--host 127.0.0.1] [--port 8765] [--no-browser] [--data-dir PATH]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _configure_console_encoding() -> None:
    """Keep Russian CLI messages safe when Windows stdout is redirected."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def main(argv: list[str] | None = None) -> int:
    _configure_console_encoding()
    parser = argparse.ArgumentParser(prog="pao", description="Project Archive Organizer — локальный аудит архива проектов.")
    parser.add_argument("--host", default="127.0.0.1", help="Адрес сервера (по умолчанию только локальный 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8765, help="Порт (по умолчанию 8765).")
    parser.add_argument("--no-browser", action="store_true", help="Не открывать браузер автоматически.")
    parser.add_argument("--data-dir", default=None, help="Папка для рабочей БД PAO (по умолчанию pao_data рядом с программой).")
    args = parser.parse_args(argv)

    try:
        import fastapi  # noqa: F401
        import uvicorn  # noqa: F401
    except ImportError as exc:
        print("Не установлены обязательные библиотеки: " + str(exc))
        print("Установите зависимости командой:  python -m pip install -r requirements.txt")
        return 2

    from pao.web.app import serve

    data_dir = Path(args.data_dir).expanduser() if args.data_dir else None
    serve(host=args.host, port=args.port, data_dir=data_dir, open_browser=not args.no_browser)
    return 0


if __name__ == "__main__":
    sys.exit(main())
