# PAO 1.1.0-dev — статус интеграции и сборки

## Интегрировано

| Модуль | Изменение |
|---|---|
| `version_analyzer/analyzer.py` | Исключены версии из лицензий/SPDX/copyright/зависимостей; VERSION/CHANGELOG канонические; убраны дубли |
| `archive_analyzer/analyzer.py` | Признаки библиотек берутся из dependency/metadata-файлов |
| `core/pipeline.py` | Идентичность внешнего ZIP отделена от упоминаний проектов во вложенных текстах |
| `reports/project_report.py` | «Другие проекты» отделены от настоящих UNKNOWN; обе группы показываются отдельно |
| `core/report_scope.py`, `reports/generator.py` | Счётчики файлов и UNKNOWN пересчитываются по фактическому набору записей отчёта |
| `core/incoming.py`, `web/static/js/views2.js` | Исправлены числовые счётчики и статусы копирования INCOMING |
| `pao/main.py` | UTF-8 для stdout/stderr; исправлена ошибка запуска на Windows с русским сообщением |
| `duplicate_detector/detector.py` | Точный дубликат подтверждается SHA-256 |

## Проверки CI

GitHub Actions [run #139](https://github.com/shaman7/PAO-REPORTS/actions/runs/51611542999).

- 42 исходных теста PAO v1.0.0 — OK.
- 33 регрессионных теста PAO 1.1.0-dev — OK.
- Всего: **75 тестов OK**.
- Python compileall — OK.
- JavaScript node --check — OK.
- bash -n macOS launcher — OK.
- Runtime smoke Linux — OK.
- Runtime smoke Windows — OK.
- macOS runtime job `macos-15` пока ожидает запуска; его результат не подтверждён.
- ZIP build и upload artifact — OK.

## Проверка исходных отчётов

См. [REPORTS_VALIDATION.md](REPORTS_VALIDATION.md).

- Исходный скан: 3571 файл.
- Настоящий UNKNOWN: 3146.
- BLE_AMAZFIT: 7 файлов, включая 5 ZIP.
- 418 файлов, показанных как UNKNOWN в старом BLE project report, на самом деле относятся к другим известным проектам.
- Исправленная логика разделяет выбранный проект, другие известные проекты и глобальные UNKNOWN.

## Собранный дистрибутив — актуальный CI artifact

- Файл: `PAO-1.1.0-dev.zip`.
- Размер: **149631 байт**.
- Содержимое: **112 файлов**.
- Кэши `__pycache__`, `.pyc`, `.pytest_cache` исключены.
- ZIP integrity — OK.
- SHA-256: `3540499cd288c79aad33a875400b98d34b6fc93450532e2799e54d09f50f4ead`.
- Artifact ID: `17778352639`; доступен в [GitHub Actions run #139](https://github.com/shaman7/PAO-REPORTS/actions/runs/51611542999), срок хранения — до 23 января 2027.
- Внутренний `SHA256SUMS.txt`: 86 файловых записей, все контрольные суммы совпали.
- ZIP скачан из Actions, распакован и проверен; runtime smoke Linux/Windows и unit/regression jobs завершились успешно.

## Отдельная загрузка архива в main

В `main` присутствует отдельно загруженный `PAO-1.1.0-dev.zip`; его sidecar указывает SHA-256 `b873283e752decdff50c5e89c1bce52a7347bb0992ac16e803911c1ca90a15b8`.

Он **не является побайтно идентичным** актуальному CI artifact выше. При сравнении ZIP central directory совпали размеры и CRC основных файлов приложения; различаются сгенерированный `SHA256SUMS.txt` и пять вложенных ZIP-файлов тестовых fixtures. Содержимое этих пяти архивов отдельно не сравнивалось, поэтому два дистрибутива пока нельзя считать полностью взаимозаменяемыми. Для воспроизводимой проверки этой ветки каноническим считается CI artifact run #139.

Рабочая ветка отстаёт от `main` на один коммит: пользователь отдельно загрузил в `main` этот ZIP и checksum. Слияние пока не выполнялось.

## Что ещё не подтверждено

- Полноценный runtime smoke на macOS: runner job ожидает запуска.
- Повторное сканирование исходной пользовательской папки SOURCE: исходного набора файлов в репозитории нет.
- Поэтому это **тестовый дистрибутив 1.1.0-dev**, а не окончательный production-релиз.

Я не изменял `main`. Исходный архив `Project_Archive_Organizer_v1.0.0.zip` оставлен без изменений.
