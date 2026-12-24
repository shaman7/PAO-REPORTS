# PAO 1.4.1-dev — SOURCE-scoped Export Workspace и INCOMING

Версия 1.4.1 связывает решения Project Intelligence с подготовкой экспорта и созданием INCOMING. Она продолжает 1.4.0 и сохраняет SOURCE-scoped изоляцию решений.

## Реализовано

- Идентификаторы проектов и файлов используются в Export Workspace и INCOMING с привязкой к текущему SOURCE.
- Статусы `found / review / ready` сохраняются в отдельной `export_workspace.db`.
- Решения Export Workspace привязываются к SOURCE-scoped IDs.
- `workspace.js` передаёт `scan_id` и `project_name`.
- Неоднозначные запросы для одинаковых путей без project identity отклоняются с HTTP 409.
- План INCOMING пересчитывается по текущим решениям; устаревший кэш не считается авторитетным.
- Создание INCOMING требует явного `confirmed=true`.
- Исходные SOURCE-файлы копируются; они не перемещаются и не изменяются.
- Legacy-решения без SOURCE identity не мигрируются автоматически; UI сообщает о необходимости ручной проверки.

## Где находится код

Для сохранения совместимости сборочного процесса исходные файлы 1.4.1 находятся в историческом интеграционном каталоге:

- `pao-1.4.0/overlay/application/pao/web/workspace.py`
- `pao-1.4.0/overlay/application/pao/web/static/js/workspace.js`
- `pao-1.4.0/overlay/application/tests/`

Логическая версия, статус и changelog 1.4.1 документируются в этом каталоге `pao-1.4.1/`.

## Проверка и Git

Отдельная интеграционная ветка: `work/pao-1.4.1-source-scoped-incoming`. PR [#6](https://github.com/shaman7/PAO-REPORTS/pull/6) открыт как Draft. Полная цепочка 1.1.0–1.5.0 прошла интеграционный CI [run #38](https://github.com/shaman7/PAO-REPORTS/actions/runs/51660882176).
