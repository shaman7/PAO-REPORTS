# PAO 1.4.1-dev — статус реализации

## Реализовано

- [x] SOURCE-scoped решения применяются к INCOMING и ZIP export.
- [x] Статусы Export Workspace хранятся в отдельной базе и привязаны к SOURCE.
- [x] UI передаёт scan/project identity.
- [x] Неоднозначные запросы отклоняются.
- [x] План INCOMING пересчитывается по актуальным решениям.
- [x] Создание INCOMING требует явного подтверждения.
- [x] Исходные SOURCE-файлы не перемещаются и не изменяются.
- [x] Добавлены integration/regression tests.

## Ограничение

Legacy-решения без SOURCE identity не переносятся автоматически. Их ручная проверка необходима, чтобы не применить старые глобальные решения к другому SOURCE.

## Git и проверка

- Ветка: `work/pao-1.4.1-source-scoped-incoming`.
- PR #6: Open, Draft.
- Интеграционная проверка: [GitHub Actions run #38](https://github.com/shaman7/PAO-REPORTS/actions/runs/51660882176).
