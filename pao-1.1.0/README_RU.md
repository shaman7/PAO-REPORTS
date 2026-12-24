# PAO 1.1.0 — исправления качества анализа

**Рабочая ветка:** `work/pao-1.1.0-quality-fixes`  
**База:** исходный архив PAO v1.0.0 из `main`

## Что исправляется

1. Ложные версии из лицензий и сторонних зависимостей.
2. Подмена идентичности внешнего ZIP упоминаниями других проектов в его README/CHANGELOG.
3. Неверная маркировка агрегата «Другие проекты» как UNKNOWN в отдельном отчёте.
4. Несогласованность общих счётчиков MASTER_REPORT и фактического списка UNKNOWN.
5. Отображение `undefined` в INCOMING из-за обращения к `.length` у числовых счётчиков.

## Что уже внесено в рабочую копию

- `application/pao/version_analyzer/analyzer.py`
- `application/pao/archive_analyzer/analyzer.py`
- `application/pao/core/pipeline.py`
- `application/pao/core/report_scope.py`
- `application/pao/core/incoming.py`
- `application/pao/core/utils.py`
- `application/pao/reports/generator.py`
- `application/pao/reports/project_report.py`
- `application/pao/classifier/engine.py` и `rules.py`
- `application/pao/scanner/`, `duplicate_detector/`, `html_analyzer/`, `image_analyzer/`
- `application/pao/web/static/js/views2.js`
- `application/pao/quality_guards.py`

Папка `application` — это **рабочая копия затронутых модулей и необходимых зависимостей**, но ещё не полный автономный дистрибутив PAO. Оригинальный ZIP v1.0.0 оставлен нетронутым.

## Проверки

Последний подтверждённый GitHub Actions прогон:
- **32 теста пройдены**;
- Python `compileall` прошёл;
- JavaScript `node --check` прошёл;
- есть end-to-end тест классификации ZIP через конвейер и файловые тесты INCOMING.

Локально в каталоге `pao-1.1.0`:

```bash
PYTHONPATH=application python -m compileall -q application/pao
node --check application/pao/web/static/js/views2.js
PYTHONPATH=application python -m unittest discover -s tests -v
```

## Что осталось

- Восстановить полный исходный набор модулей и ресурсов приложения в рабочей копии.
- Прогнать исходный набор тестов PAO v1.0.0 вместе с новыми регрессиями.
- Проверить формирование всех отчётов на реальных примерах из `REPORTS.zip`.
- Собрать полный архив PAO 1.1.0, вычислить SHA-256 и проверить запуск на macOS/Windows.

Исходная ветка `main` не изменяется. До завершения этих пунктов PAO 1.1.0 не объявляется готовым релизом.
