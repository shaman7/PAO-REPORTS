# PAO 1.1.0 — исправления качества анализа

**Рабочая ветка:** `work/pao-1.1.0-quality-fixes`  
**База:** исходный архив PAO v1.0.0 из `main`

## Что исправляется

1. Ложные версии из лицензий и сторонних зависимостей.
2. Подмена идентичности внешнего ZIP упоминаниями других проектов в его README/CHANGELOG.
3. Неверная маркировка агрегата «Другие проекты» как UNKNOWN в отдельном отчёте.
4. Несогласованность общих счётчиков MASTER_REPORT и фактического списка UNKNOWN.
5. Отображение `undefined` в INCOMING из-за обращения к `.length` у числовых счётчиков.

## Рабочая копия

В `application/` находятся затронутые модули, необходимые зависимости, оригинальные тесты PAO v1.0.0 и их фикстуры. В частности, обновлены:
- извлечение версий и анализ архивов;
- конвейер классификации;
- подсчёт scope и генераторы отчётов;
- файловая реализация INCOMING;
- таблица INCOMING в веб-интерфейсе.

Папка `application` — это рабочая копия для проверки изменений, но ещё не полный автономный дистрибутив PAO: некоторые ресурсы/запускатели исходного архива ещё не восстановлены. Оригинальный ZIP v1.0.0 оставлен нетронутым.

## Проверки

Последний подтверждённый GitHub Actions прогон:
- **42 исходных теста PAO v1.0.0 — пройдены**;
- **33 новых регрессионных теста — пройдены**;
- всего **75 тестов OK**;
- Python `compileall` прошёл;
- JavaScript `node --check` прошёл.

[Открыть результат CI](https://github.com/shaman7/PAO-REPORTS/actions/runs/51608147489).

Локальные команды из каталога `pao-1.1.0`:

```bash
python -m pip install -r application/requirements.txt -r application/requirements-dev.txt httpx
PYTHONPATH=application python -m compileall -q application/pao
node --check application/pao/web/static/js/views2.js
PYTHONPATH=application python -m pytest -c application/pytest.ini -q application/pao/tests
PYTHONPATH=application python -m unittest discover -s tests -v
```

## Что осталось

- Восстановить все недостающие ресурсы и запускатели полного исходного дистрибутива.
- Проверить формирование всех отчётов на реальных примерах из `REPORTS.zip`.
- Собрать полный архив PAO 1.1.0, вычислить SHA-256 и проверить запуск на macOS/Windows.

Исходная ветка `main` не изменяется. До завершения этих пунктов PAO 1.1.0 не объявляется готовым релизом.

Подтверждение на реальных данных: [REPORTS_VALIDATION.md](REPORTS_VALIDATION.md) — 418 файлов в старом BLE отчёте были другими известными проектами, а не UNKNOWN.
