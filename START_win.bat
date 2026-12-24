@echo off
rem PAO 1.2.0-dev - запуск на Windows 10/11.
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

set "PY="
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
  if not errorlevel 1 set "PY=py -3"
)
if not defined PY (
  where python >nul 2>nul
  if not errorlevel 1 (
    python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=python"
  )
)
if not defined PY (
  echo ОШИБКА: не найден Python 3.11 или новее.
  echo Установите Python с https://www.python.org/downloads/ и отметьте "Add python.exe to PATH".
  pause
  exit /b 1
)

for /f "delims=" %%v in ('%PY% --version 2^>^&1') do echo Используется %%~v
if not exist ".venv\Scripts\python.exe" (
  echo Создание виртуального окружения .venv ...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo ОШИБКА: не удалось создать .venv
    pause
    exit /b 1
  )
)

".venv\Scripts\python.exe" -c "import fastapi, uvicorn" >nul 2>nul
if errorlevel 1 (
  echo Установка зависимостей из requirements.txt ...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo ОШИБКА: не удалось установить зависимости.
    pause
    exit /b 1
  )
)

echo Запуск PAO: http://127.0.0.1:8765/
echo Для остановки нажмите Ctrl+C в этом окне.
".venv\Scripts\python.exe" -m pao.main %*
set "STATUS=%ERRORLEVEL%"
if not "%STATUS%"=="0" echo Сервер завершился с кодом %STATUS%.
pause
exit /b %STATUS%
