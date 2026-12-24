# PAO 1.1.0-dev — статус интеграции и сборки

## Интегрировано

| Модуль | Изменение |
|---|---|
| `version_analyzer/analyzer.py` | Исключены версии из лицензий/SPDX/copyright/зависимостей; добавлены канонические источники VERSION/CHANGELOG; убраны дубли |
| `archive_analyzer/analyzer.py` | Признаки библиотек берутся из dependency/metadata-файлов, а не из произвольной прозы |
| `core/pipeline.py` | Идентичность внешнего ZIP отделена от упоминаний проектов во вложенных текстах |
| `reports/project_report.py` | «Другие проекты» отделены от настоящих UNKNOWN |
| `core/report_scope.py`, `reports/generator.py` | Счётчики файлов и UNKNOWN пересчитываются по фактическому набору записей отчёта |
| `core/incoming.py`, `web/static/js/views2.js` | Исправлены числовые счётчики и статусы копирования INCOMING |
| `duplicate_detector/detector.py` | Точный дубликат подтверждается SHA-256; сходство не выдаётся за точное совпадение |

## Проверки CI

GitHub Actions [run #126](https://github.com/shaman7/PAO-REPORTS/actions/runs/51610479753) — **success**.

- 42 исходных теста PAO v1.0.0 — пройдены.
- 33 регрессионных теста PAO 1.1.0-dev — пройдены.
- Всего: **75 тестов OK**.
- Python compileall — OK.
- JavaScript node --check — OK.
- Синтаксис macOS launcher (bash -n) — OK.
- Сборка ZIP и загрузка артефакта GitHub Actions — OK.

Есть предупреждения окружения (Starlette/httpx и Node.js Actions), но ошибок и падений тестов нет.

## Проверка исходных отчётов

См. [REPORTS_VALIDATION.md](application/REPORTS_VALIDATION.md).

- Исходный скан: 3571 файл.
- Настоящий UNKNOWN: 3146.
- BLE_AMAZFIT: 7 файлов, включая 5 ZIP.
- 418 файлов, ошибочно показанных как UNKNOWN в старом BLE project report, на самом деле относятся к другим известным проектам.
- Исправленная логика проектного отчёта разделяет выбранный проект, другие известные проекты и глобальные UNKNOWN.

## Собранный дистрибутив

- Файл: `PAO-1.1.0-dev.zip`.
- Размер: 148072 байта.
- Содержимое: 86 файлов, включая оба запускателя, README, CHANGELOG, отчёты-примеры и SHA256SUMS.
- ZIP integrity: проверка архива прошла.
- Runtime smoke test в GitHub Actions: Linux и Windows — success; `/`, `/api/health`, `/api/state`, `/api/progress` вернули HTTP 200. macOS runner пока ожидает запуска; bash-синтаксис launcher проверен.
- End-to-end скан синтетической папки из 18 файлов завершён; созданы 7 отчётов, классификация и UNKNOWN totals согласованы.
- Служебные `__pycache__`, `.pyc`, `.pytest_cache` в повторной сборке отсутствуют.
- SHA-256: `47ee5b528e7dc2d6498335bfe2bf91ba23cc0c27eb0539f7e4bedaf2a4230faa`.
- Артефакт доступен в [GitHub Actions run #126](https://github.com/shaman7/PAO-REPORTS/actions/runs/51610479753), хранение артефакта — 30 дней.

## Что ещё не подтверждено

- Запуск программы на реальном macOS и Windows пользователем не проверен; CI проверил синтаксис macOS launcher, но не полноценный запуск обеих ОС.
- Полный повторный скан исходной папки SOURCE не выполнялся: в репозитории есть отчёты, но нет исходного набора пользовательских файлов.
- Поэтому это **тестовый дистрибутив 1.1.0-dev**, а не окончательно подтверждённый production-релиз.

`main` и исходный `Project_Archive_Organizer_v1.0.0.zip` не изменялись.
