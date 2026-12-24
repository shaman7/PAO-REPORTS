# PAO — карта реализаций и версий

Документ описывает фактическую цепочку реализаций в Git. Версии 1.1.0–1.4.1 — последовательные изменения одной программы, а не независимые продукты. Сборка 1.5.0 собирает эти слои в одно приложение.

## Единая карта версий

| Версия | Назначение | Где находится реализация | Статус |
|---|---|---|---|
| 1.1.0-dev | Исправления классификации, отчётов, версий, INCOMING и Windows UTF-8 | `pao-1.1.0/application/`, регрессионные тесты в `pao-1.1.0/tests/` | Историческая базовая реализация; CI artifact run #139 |
| 1.2.0-dev | Управление точными SHA-256 дубликатами: выбор оригинала, перемещение, восстановление, подтверждённое удаление | `pao-1.2.0/patches/0001-duplicate-management.patch.gz.b64` | Последовательный overlay к 1.1.0 |
| 1.3.0-dev | Export Workspace, исключения проектов/файлов, статусы проверки, allow-list и ZIP manifest | `pao-1.3.0/overlay/application/` | Последовательный overlay к 1.2.0 |
| 1.4.0-dev | Project Intelligence, SOURCE-scoped identity, SHA-256/text/AST/ZIP comparison, решения и UI | `pao-1.4.0/overlay/application/` | Реализация проверена; PR #4 закрыт без merge |
| 1.4.1-dev | SOURCE-scoped Export Workspace/INCOMING, актуальный пересчёт плана, защита от неоднозначных путей, отдельное хранилище статусов | `pao-1.4.0/overlay/application/pao/web/workspace.py`, `workspace.js` и integration tests | Реализация входит в цепочку 1.5.0; PR #6 Draft |
| 1.5.0-dev | Согласование версии, интеграция всех слоёв, единая сборка, ZIP, SHA-256 и BUILD_MANIFEST | `.github/workflows/pao-1.4.0.yml`, `pao-1.5.0/`, `releases/PAO-1.5.0-dev/` | Текущая интеграционная ветка; PR #7 Draft |

## Как собирается приложение

1. CI копирует базовое приложение из `pao-1.1.0/application/`.
2. Распаковывает и применяет patch 1.2.0.
3. Применяет overlay 1.3.0.
4. Применяет overlay Project Intelligence 1.4.0.
5. Подключает SOURCE-scoped Workspace/INCOMING 1.4.1.
6. Устанавливает версию приложения 1.5.0, запускает проверки и формирует ZIP, SHA-256 и BUILD_MANIFEST.

Каталог `pao-1.4.0/` и имя workflow `.github/workflows/pao-1.4.0.yml` сохранены как исторические пути интеграции, чтобы не нарушать существующие ссылки и регистрацию CI. Отображаемое имя workflow, версия приложения и артефакт сборки — 1.5.0. Это не означает, что текущая версия приложения равна 1.4.0. Документация 1.4.1 и 1.5.0 вынесена в отдельные каталоги.

## Проверки интеграции

[GitHub Actions run #38](https://github.com/shaman7/PAO-REPORTS/actions/runs/51660882176) завершился успешно:

- сборка интегрированного приложения;
- Python compileall;
- JavaScript syntax checks;
- проверка macOS launcher;
- полный pytest regression suite;
- runtime smoke на Ubuntu, Windows и macOS;
- сборка ZIP, SHA-256 и BUILD_MANIFEST;
- проверка содержимого архива по манифесту и SHA-256.

Это подтверждает сборочную цепочку 1.5.0 на CI. Это не означает, что PR #7 уже объединён или что 1.5.0 стал версией исходников ветки `main`.

## Ветки и PR

| Изменение | Ветка | PR | Состояние |
|---|---|---|---|
| Project Intelligence 1.4.0 | `work/pao-1.4.0-project-intelligence` | [#4](https://github.com/shaman7/PAO-REPORTS/pull/4) | Closed, not merged |
| SOURCE-scoped Workspace/INCOMING 1.4.1 | `work/pao-1.4.1-source-scoped-incoming` | [#6](https://github.com/shaman7/PAO-REPORTS/pull/6) | Open, Draft |
| Интеграция и версия 1.5.0 | `work/pao-1.5.0-version-adaptation` | [#7](https://github.com/shaman7/PAO-REPORTS/pull/7) | Open, Draft |

## Что находится в main

Ветка `main` по-прежнему содержит исходники приложения версии 1.2.0-dev. Каталог `main/releases/` — общий индекс архивов и статусов версий, а не доказательство того, что все эти версии уже влиты в исходники main. 1.5.0-dev остаётся интеграционной веткой и не считается объединённым релизом.

## Правила ведения версий

- Исторические слои не переписывать задним числом: исправления делать в следующем слое.
- Для каждой версии поддерживать README, CHANGELOG и статус реализации.
- Для собранного приложения поддерживать отдельные VERSION, SHA-256 и BUILD_MANIFEST.
- В changelog различать реализованное, запланированное и ещё не проверенное.
- Не объявлять релиз готовым только по наличию ZIP; учитывать CI, статус PR и пользовательскую проверку.
