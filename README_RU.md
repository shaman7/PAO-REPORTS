# PAO — Project Archive Organizer

PAO — локальная программа для аудита экспортов Telegram, каталогов проектов и архивов. Программа сканирует проекты, определяет версии, ищет точные и похожие дубликаты, анализирует HTML, изображения и вложенные архивы, а затем создаёт сводные отчёты в форматах JSON, CSV и HTML.

Текущая версия исходников: **1.2.0-dev**. Это тестовая сборка, а не финальный production-релиз.

## Возможности

- рекурсивное сканирование папок и архивов;
- классификация проектов и определение версий;
- группировка проектов из Telegram Export;
- точный поиск дубликатов по SHA-256;
- безопасный перенос, восстановление и подтверждённое удаление копий;
- анализ HTML, изображений, ZIP/RAR и вложенных проектов;
- отчёты `MASTER_REPORT`, `PROJECTS`, `DUPLICATES`, `FILE_INVENTORY` и `VERSION_HISTORY`;
- локальный веб-интерфейс FastAPI.

## Структура репозитория

```text
pao/                 исходный код приложения
tests/               тесты и фикстуры
examples/            примеры сформированных отчётов
releases/            ZIP-релизы и контрольные суммы
archive/             прежние и архивные дистрибутивы
START_win.bat        запуск в Windows
START_mac.command    запуск в macOS
CHANGELOG.md         история изменений
REPORTS_VALIDATION.md проверка отчётов
```

## Запуск

Требуется Python 3.11 или новее.

Windows:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pao.main
```

macOS/Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pao.main
```

Локальный интерфейс открывается по адресу `http://127.0.0.1:8765`.

- macOS: двойной щелчок по `START_mac.command`;
- Windows: двойной щелчок по `START_win.bat`;
- ручной запуск: `python -m pao.main`.

## Проверка

Установите инструменты тестирования и запустите проверки:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m compileall -q pao tests
python -m pytest
python tests/runtime_smoke.py
```

При проверке исходников также проверяется JavaScript и сценарий запуска macOS.

## Управление дубликатами в 1.2.0-dev

В разделе «Дубликаты» для точных совпадений SHA-256 можно выбрать оригинал и переместить остальные экземпляры в `OUTPUT/Дубли/<scan_id>/` либо удалить их после отдельного подтверждения. Перемещённые копии можно восстановить.

Перед операцией PAO снова проверяет SHA-256, исключает символические ссылки и запрещает выход за пределы исходной папки SOURCE. Похожие файлы с разным содержимым считаются рекомендациями и не подлежат массовому удалению через интерфейс.

Для 1.2.0-dev добавлены API `/api/duplicates/action` и `/api/duplicates/restore`; журнал действий хранится в `OUTPUT/Дубли/<scan_id>/manifest.json`.

## Релизы

Готовые архивы находятся в папке [releases/](releases/). К каждому архиву рядом расположен SHA-256 sidecar. Артефакты старых версий сохранены для совместимости.

| Версия | Статус | Скачать |
|---|---|---|
| 1.2.0-dev | Тестовая сборка | [PAO-1.2.0-dev.zip](releases/PAO-1.2.0/PAO-1.2.0-dev.zip) |
| 1.1.0-dev | Историческая тестовая сборка | [PAO-1.1.0-dev.zip](releases/PAO-1.1.0/PAO-1.1.0-dev.zip) |

## Рабочие данные

Локальная база и временные данные находятся в `pao_data/`. Эта папка создаётся при запуске и исключена из Git.
