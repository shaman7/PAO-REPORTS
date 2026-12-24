# PAO 1.4.0-dev — статус реализации

## Реализовано в слое 1.4.0

- [x] SOURCE-scoped identity для SOURCE, проектов, файлов и версий.
- [x] SHA-256 сравнение файлов.
- [x] Ограниченный текстовый diff.
- [x] Python AST structural inventory.
- [x] Безопасное сравнение ZIP в памяти.
- [x] API получения identity и сравнения.
- [x] Хранилище решений Project Intelligence с историей.
- [x] Исключение и возврат проектов/файлов.
- [x] UI «Мои проекты» и «Исключённые».
- [x] Unit/API/regression tests.
- [x] Отдельный CI workflow run #26 завершился успешно.

## Передано в следующий слой

- [x] Подключение SOURCE-scoped решений к INCOMING и Export Workspace — реализовано в 1.4.1-dev.
- [x] SOURCE-scoped статусы Export Workspace — реализованы в 1.4.1-dev.
- [x] Пересчёт INCOMING по текущим решениям и явное подтверждение создания — реализованы в 1.4.1-dev.
- [ ] Миграция legacy-решений без SOURCE identity — намеренно не выполняется автоматически; требуется ручная проверка.
- [ ] Полная карта эволюции и расширенные рекомендации — не входят в поставку 1.4.0.

## История Git

- Ветка: `work/pao-1.4.0-project-intelligence`.
- PR #4: закрыт без merge.
- Продолжение: `work/pao-1.4.1-source-scoped-incoming`.
