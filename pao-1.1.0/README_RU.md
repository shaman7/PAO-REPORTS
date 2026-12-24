# PAO 1.1.0 — исправления качества анализа

**Рабочая ветка:** `work/pao-1.1.0-quality-fixes`  
**База:** исходный архив PAO v1.0.0 из `main`

## Что исправляется

1. Ложные версии из лицензий и сторонних зависимостей.
2. Подмена идентичности внешнего ZIP упоминаниями других проектов в его README/CHANGELOG.
3. Неверная маркировка агрегата «другие проекты» как UNKNOWN в отдельном отчёте.
4. Несогласованность общих счётчиков MASTER_REPORT и фактического списка UNKNOWN.
5. Отображение `undefined` в INCOMING из-за обращения к `.length` у числовых счётчиков.

## Что уже внесено в рабочую копию

- `application/pao/version_analyzer/analyzer.py`
- `application/pao/archive_analyzer/analyzer.py`
- `application/pao/core/pipeline.py`
- `application/pao/core/report_scope.py`
- `application/pao/reports/generator.py`
- `application/pao/reports/project_report.py`
- `application/pao/classifier/engine.py` и `rules.py`
- `application/pao/web/static/js/views2.js`
- `application/pao/quality_guards.py`

Папка `application` — это **частичная рабочая копия затронутых модулей и необходимых зависимостей**, а не полный автономный дистрибутив PAO. Оригинальный ZIP v1.0.0 оставлен нетронутым.

## Проверки

Локально в каталоге `pao-1.1.0`:

```bash
PYTHONPATH=application python -m compileall -q application/pao
node --check application/pao/web/static/js/views2.js
PYTHONPATH=application python -m unittest discover -s tests -v
```

Те же проверки выполняет GitHub Actions в этой ветке. Смотри вкладку Actions репозитория.

## Что осталось

- Полностью восстановить исходное дерево приложения в рабочей копии.
- Прогнать исходный набор тестов PAO v1.0.0 и дополнительные регрессии вместе.
- Добавить интеграционный тест копирования INCOMING на временной файловой системе.
- Проверить формирование всех отчётов на реальных примерах из `REPORTS.zip`.
- Собрать полный архив PAO 1.1.0, вычислить SHA-256 и проверить запуск на macOS/Windows.

Исходная ветка `main` не изменяется. До завершения этих пунктов PAO 1.1.0 не объявляется готовым релизом.
