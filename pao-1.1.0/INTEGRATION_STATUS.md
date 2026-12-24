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

GitHub Actions [run #126](https://github.com/shaman7/PAO-REPORTS/actions/runs/51610479753).

- 42 исходных теста PAO v1.0.0 — OK.
- 33 регрессионных теста PAO 1.1.0-dev — OK.
- Всего: **75 тестов OK**.
- Python compileall — OK.
- JavaScript node --check — OK.
- bash -n macOS launcher — OK.
- Runtime smoke Linux — OK.
- Runtime smoke Windows — OK (после исправления UTF-8 console output).
- macOS runtime job пока в очереди; его результат не подтверждён.
- ZIP build и upload artifact — OK.

## Проверка исходных отчётов

См. [REPORTS_VALIDATION.md](application/REPORTS_VALIDATION.md).

- Исходный скан: 3571 файл.
- Настоящий UNKNOWN: 3146.
- BLE_AMAZFIT: 7 файлов, включая 5 ZIP.
- 418 файлов, показанных как UNKNOWN в старом BLE project report, на самом деле относятся к другим известным проектам.
- Исправленная логика разделяет выбранный проект, другие известные проекты и глобальные UNKNOWN.

## Собранный дистрибутив

- Файл: `PAO-1.1.0-dev.zip`.
- Размер: **149323 байта**.
- Содержимое: **112 файлов**.
- Кэши `__pycache__`, `.pyc`, `.pytest_cache` исключены.
- ZIP integrity — OK.
- SHA-256: `47ee5b528e7dc2d6498335bfe2bf91ba23cc0c27eb0539f7e4bedaf2a4230faa`.
- Artifact ID: `17779095157`; доступен в [GitHub Actions run #126](https://github.com/shaman7/PAO-REPORTS/actions/runs/51610479753), срок хранения — 30 дней.
- Скачанный ZIP дополнительно распакован и проверен: compileall, bash -n, node --check и `python -m pao.main --help` — OK.

## Что ещё не подтверждено

- Полноценный запуск на macOS: runner job ожидает запуска; проверка bash-синтаксиса прошла.
- Повторное сканирование исходной пользовательской папки SOURCE: исходного набора файлов в репозитории нет.
- Поэтому это **тестовый дистрибутив 1.1.0-dev**, а не окончательный production-релиз.

`main` и исходный `Project_Archive_Organizer_v1.0.0.zip` не изменялись.
