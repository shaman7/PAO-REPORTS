---
name: versioning
description: Версионирование и релизы PAO-REPORTS. Читать перед изменением версии, VERSION, CHANGELOG, releases/, созданием тега или GitHub Release.
---

# Версионирование и релизы — PAO-REPORTS

## Паспорт версий

PAO — локальный анализатор архивов проектов (Python 3.11+, FastAPI, pytest).

| Что | Где | Текущее значение на `main` |
|---|---|---|
| Версия исходников (канон) | `VERSION` | `1.2.0-dev` |
| Версия Python-пакета | `pyproject.toml` → `[project] version` | `1.2.0` (без суффикса `-dev`) |
| README | `README.md`, `README_RU.md` → «Текущая версия исходников» | `1.2.0-dev` |
| История изменений | `CHANGELOG.md` (сверху — свежая версия) | `1.2.0-dev — управление дубликатами` |
| Каталог версий и загрузок | `releases/README.md` + `releases/PAO-<версия>/` | см. таблицу ниже |
| Версия на GitHub | git-тег `vX.Y.Z[-dev]` + GitHub Release (prerelease для dev) | `v1.1.0-dev`, `v1.2.0-dev`, `v1.3.0-dev`, `v1.4.0-dev` |

Линии разработки в `releases/README.md`:

| Версия | Статус | Артефакты в `releases/` |
|---|---|---|
| `1.1.0-dev` | архив доступен | `PAO-1.1.0-dev.zip` + `.sha256` |
| `1.2.0-dev` | текущая версия исходников в `main` | `PAO-1.2.0-dev.zip` + `.sha256` |
| `1.3.0-dev` | отдельный ZIP не найден | только `README.md` |
| `1.4.0-dev` | ветка `work/pao-1.4.0-project-intelligence`, PR #4 закрыт без merge | только `README.md` |
| `1.4.1-dev` | ветка `work/pao-1.4.1-source-scoped-incoming`, PR #6 открыт | только `README.md` |
| `1.5.0-dev` | ветка `work/pao-1.5.0-version-adaptation`, PR #7 Draft; сборка есть | `PAO-1.5.0.zip` + `.sha256` + `BUILD_MANIFEST.json` |

Схема: `MAJOR.MINOR.PATCH-dev` для тестовых сборок; финальный релиз — без `-dev` (тогда же снимается `-dev` в `VERSION` и README).

## Правила версионирования

- **`main` — это `1.2.0-dev`.** Не поднимай версию в `main` и не переноси туда более новые линии без явного распоряжения пользователя: разработка 1.3+/1.4+/1.5+ идёт в ветках `work/pao-*` и PR.
- `VERSION`, `pyproject.toml`, `README.md`/`README_RU.md`, `CHANGELOG.md` и `releases/README.md` должны быть согласованы между собой.
- Отсутствующие версии и ZIP не реконструируются и не выдумываются: если архива нет — в каталоге так и указано.
- Уже загруженные ZIP, `.sha256` и `BUILD_MANIFEST.json` не перезаписываются и не переименовываются.
- Секреты, токены и локальные `.env` в репозиторий не попадают.

## Чеклист выпуска новой версии (dev или финальной)

1. Определи линию: правки в `main` допустимы только для текущей версии `1.2.0-dev`; новая линия — отдельная ветка `work/pao-<версия>-<тема>` и PR.
2. Обнови версию: `VERSION`, `pyproject.toml` (`version`), `README.md` и `README_RU.md` («Текущая версия исходников»), `CHANGELOG.md` (новая секция сверху), при необходимости `releases/README.md`.
3. Прогони тесты как в CI (`.github/workflows/pao-tests.yml`): `python -m compileall -q pao tests`, `python -m pytest -q`.
4. Собери дистрибутив: ZIP + `.sha256` (`sha256sum PAO-<версия>.zip > PAO-<версия>.zip.sha256` или `shasum -a 256`), при наличии сборки — `BUILD_MANIFEST.json`.
5. Положи файлы в `releases/PAO-<версия>/` (имя ZIP — как у существующих: `PAO-1.2.0-dev.zip` или `PAO-1.5.0.zip`), опиши статус, состав и проверку в `releases/PAO-<версия>/README.md`, обнови таблицу в `releases/README.md`.
6. Закоммить и запушь ветку/`main`.
7. Поставь аннотированный тег и создай GitHub Release (для dev — с флагом `--prerelease`), вложив ZIP и `.sha256` (и `BUILD_MANIFEST.json`, если есть):
   ```powershell
   git tag -a v1.2.0-dev -m "PAO 1.2.0-dev"
   git push origin v1.2.0-dev
   gh release create v1.2.0-dev --prerelease --title "PAO 1.2.0-dev — <название>" --notes-file release-notes.md PAO-1.2.0-dev.zip PAO-1.2.0-dev.zip.sha256
   ```
   Примеры уже созданных релизов: `v1.1.0-dev`, `v1.2.0-dev` (с ассетами), `v1.3.0-dev`, `v1.4.0-dev` (без ассетов, `prerelease=true`).
8. Проверь https://github.com/shaman7/PAO-REPORTS/releases и `releases/README.md`.

## Ограничения

- Не создавай теги и релизы без запроса пользователя.
- Не переписывай опубликованные теги/релизы; исправления — новой версией или новым ассетом с явной пометкой.
- Не заявляй о пройденных тестах/сборках, которых не было; фиксируй только реальные результаты.
