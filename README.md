# PAO — организатор архивов проектов

PAO — локальная программа для анализа экспортов Telegram и других наборов архивов проектов. Она сканирует папки и архивы, определяет проекты и версии, ищет дубликаты по SHA-256, анализирует HTML, изображения и вложенные архивы и формирует сводные отчёты JSON, CSV и HTML.

Текущая версия исходников: **1.2.0-dev**.

## Возможности

- рекурсивное сканирование папок и архивов;
- определение проектов и версий;
- группировка проектов экспорта Telegram;
- поиск точных дубликатов SHA-256;
- безопасный перенос, восстановление и подтверждённое удаление дубликатов;
- анализ HTML, изображений, архивов и исходных файлов;
- отчёты `MASTER_REPORT`, `PROJECTS`, `DUPLICATES`, `FILE_INVENTORY` и `VERSION_HISTORY`;
- локальный веб-интерфейс FastAPI.

## Системные требования

- Python 3.11 или новее;
- Windows, macOS или Linux.

## Запуск

Создайте виртуальное окружение:

```bash
python -m venv .venv
```

Запуск в Windows:

```bat
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pao.main
```

Запуск в macOS или Linux:

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pao.main
```

Локальный интерфейс открывается по адресу `http://127.0.0.1:8765`.

Для запуска доступны сценарии:

- Windows: `START_win.bat`;
- macOS: `START_mac.command`.

## Проверка

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m compileall -q pao tests
python -m pytest
python tests/runtime_smoke.py
```

## Релизы

| Версия | Статус | Исходники | Архив |
|---|---|---|---|
| 1.2.0-dev | Разработка | Репозиторий | [Скачать](releases/PAO-1.2.0/PAO-1.2.0-dev.zip) |
| 1.1.0-dev | Разработка | Исторический архив исходников | [Скачать](releases/PAO-1.1.0/PAO-1.1.0-dev.zip) |

Рядом с каждым ZIP-файлом находится файл контрольной суммы `.sha256`. Устаревшие исходные дистрибутивы сохранены в папке [archive/](archive/).

## Структура репозитория

```text
pao/                 пакет приложения
tests/               тесты и фикстуры
examples/            примеры сформированных отчётов
releases/            версионные архивы для скачивания
archive/             прежние и исходные дистрибутивы
REPORTS_VALIDATION.md проверка отчётов
CHANGELOG.md         история изменений
README_RU.md         подробное описание на русском языке
```

## Рабочие данные

По умолчанию рабочая база хранится в папке `pao_data/`. Она создаётся автоматически и исключена из Git.

## Документация

- Подробное русское описание: [README_RU.md](README_RU.md);
- История изменений: [CHANGELOG.md](CHANGELOG.md);
- Проверка отчётов: [REPORTS_VALIDATION.md](REPORTS_VALIDATION.md).
