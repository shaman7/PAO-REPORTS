# PAO — Project Archive Organizer

PAO — программа для анализа и организации архивов и файлов проектов: сканирование входных папок, классификация, поиск версий и дубликатов, отчёты и безопасное копирование в INCOMING.

## Основные материалы

- `Project_Archive_Organizer_v1.0.0.zip` — неизменённый исходный архив PAO v1.0.0.
- `REPORTS.zip` — исходные отчёты, использованные для проверки результатов.
- `pao-1.1.0/application/` — собранная рабочая копия приложения с исправлениями, запускателями, примерами отчётов и манифестом SHA-256.
- `pao-1.1.0/tests/` — регрессионные тесты.
- `pao-1.1.0/INTEGRATION_STATUS.md` — подробный статус, проверки и контрольная сумма дистрибутива.

## Исправления 1.1.0-dev

- Исключение ложных версий из лицензий/SPDX и устранение дублей CHANGELOG.
- Разделение идентичности внешнего ZIP и упоминаний проектов во внутренних файлах.
- Исправление маркировки «Другие проекты» и подсчёта UNKNOWN в проектных отчётах.
- Сверка счётчиков MASTER_REPORT с фактическим списком файлов.
- Исправление счётчиков и статусов копирования INCOMING.
- Разделение точных SHA-256 дубликатов и вероятного сходства.

## Проверки и сборка

- **42** исходных теста PAO v1.0.0 — OK.
- **33** регрессионных теста PAO 1.1.0-dev — OK.
- **75** тестов суммарно — OK.
- Python compileall, JavaScript node --check и bash -n macOS launcher — OK.
- Runtime smoke: Linux и Windows — OK; macOS runner пока ожидает запуска.
- ZIP собран, проверен на целостность; кэши Python/pytest исключены.
- SHA-256: `47ee5b528e7dc2d6498335bfe2bf91ba23cc0c27eb0539f7e4bedaf2a4230faa`.

**[Открыть GitHub Actions run #126 и скачать PAO-1.1.0-dev artifact](https://github.com/shaman7/PAO-REPORTS/actions/runs/51610479753)**.

## Статус

Это тестовый дистрибутив **1.1.0-dev**, не окончательный production-релиз. Запуск приложения и HTTP API проверен на Linux и Windows; macOS runner пока ожидает запуска. Повторный скан исходной папки SOURCE ещё не подтверждён.

Работа ведётся в отдельной ветке `work/pao-1.1.0-quality-fixes`. Исходная `main` и архив v1.0.0 не изменены.

**Продолжение:** [INTEGRATION_STATUS.md](pao-1.1.0/INTEGRATION_STATUS.md) · [REPORTS_VALIDATION.md](pao-1.1.0/application/REPORTS_VALIDATION.md) · [CHANGELOG.md](pao-1.1.0/application/CHANGELOG.md)
