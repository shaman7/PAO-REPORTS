# PAO 1.1.0-dev — исправления и тестовая сборка

**Рабочая ветка:** `work/pao-1.1.0-quality-fixes`  
**База:** неизменённый архив PAO v1.0.0 из `main`

## Исправления

1. Ложные версии из лицензий, SPDX, copyright и зависимостей.
2. Подмена идентичности внешнего ZIP упоминаниями других проектов внутри README/CHANGELOG.
3. Неверная маркировка агрегата других известных проектов как UNKNOWN.
4. Несогласованность общих счётчиков MASTER_REPORT и фактического списка UNKNOWN.
5. Отображение `undefined` в INCOMING из-за обращения к `.length` у числовых счётчиков.
6. Ошибка кодировки консоли Windows при старте с русскими сообщениями.

## Рабочая сборка

В `application/` включены основные модули PAO, веб-интерфейс, сканер, анализаторы, классификатор, SQLite-хранилище, INCOMING, оригинальные тесты v1.0.0, регрессионные тесты, примеры отчётов и запускатели:
- macOS: `START_mac.command`;
- Windows: `START_win.bat`.

Версия: `1.1.0-dev`. Это тестовая сборка, не финальный production-релиз.

## Результаты CI

[GitHub Actions run #126](https://github.com/shaman7/PAO-REPORTS/actions/runs/51610479753):
- 42 исходных теста PAO v1.0.0 — пройдены;
- 33 новых регрессионных теста — пройдены;
- всего **75 тестов OK**;
- Python compileall, JavaScript syntax check и bash -n — OK;
- runtime smoke на Linux и Windows — OK;
- macOS runner пока ожидает запуска.

## Архив

`PAO-1.1.0-dev.zip`: 112 файлов, 149323 байта, без кэшей.

SHA-256: `47ee5b528e7dc2d6498335bfe2bf91ba23cc0c27eb0539f7e4bedaf2a4230faa`.

Артефакт: [GitHub Actions run #126](https://github.com/shaman7/PAO-REPORTS/actions/runs/51610479753).

## Проверка исходных отчётов

См. [REPORTS_VALIDATION.md](REPORTS_VALIDATION.md): 418 файлов в старом BLE отчёте были другими известными проектами, а не UNKNOWN; реальные UNKNOWN — 3146.

## Что ещё не подтверждено

- Runtime smoke на macOS: GitHub runner пока ожидает запуска.
- Повторное сканирование исходной пользовательской папки SOURCE: исходных файлов в репозитории нет.

Исходная ветка `main` и ZIP v1.0.0 не изменялись.
