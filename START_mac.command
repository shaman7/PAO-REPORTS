#!/bin/bash
# PAO 1.2.0-dev — запуск на macOS (Apple Silicon и Intel).
cd "$(dirname "$0")" || exit 1

pause_exit() {
  echo ""
  read -r -p "Нажмите Enter, чтобы закрыть окно..." _
  exit "${1:-1}"
}

PY=""
for cand in python3.15 python3.14 python3.13 python3.12 python3.11 python3; do
  if command -v "$cand" >/dev/null 2>&1; then
    if "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
      PY="$cand"
      break
    fi
  fi
done

if [ -z "$PY" ]; then
  echo "ОШИБКА: не найден Python 3.11 или новее."
  echo "Установите Python: https://www.python.org/downloads/ (или 'brew install python@3.12')."
  pause_exit 1
fi

echo "Используется Python: $PY ($("$PY" --version 2>&1))"
if [ ! -x ".venv/bin/python" ]; then
  echo "Создание виртуального окружения .venv ..."
  "$PY" -m venv .venv || { echo "ОШИБКА: не удалось создать .venv"; pause_exit 1; }
fi

if ! .venv/bin/python -c "import fastapi, uvicorn" >/dev/null 2>&1; then
  echo "Установка зависимостей из requirements.txt ..."
  .venv/bin/python -m pip install --upgrade pip >/dev/null 2>&1 || true
  if ! .venv/bin/python -m pip install -r requirements.txt; then
    echo "ОШИБКА: не удалось установить зависимости."
    pause_exit 1
  fi
fi

echo "Запуск PAO: http://127.0.0.1:8765/"
echo "Для остановки нажмите Ctrl+C в этом окне."
.venv/bin/python -m pao.main "$@"
status=$?
if [ $status -ne 0 ]; then
  echo "Сервер завершился с кодом $status."
  pause_exit $status
fi
