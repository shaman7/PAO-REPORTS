# Инструкции для ИИ-агентов

## Версионирование и релизы

Перед выпуском новой версии (изменение `VERSION`, `pyproject.toml`, `CHANGELOG.md`, `releases/`, тега, GitHub Release) прочитай навык [`.agents/skills/versioning/SKILL.md`](.agents/skills/versioning/SKILL.md) — там паспорт версий, состояние линий разработки и чеклист выпуска.

Кратко: `main` — это `1.2.0-dev`; более новые линии (1.3+/1.4+/1.5+) живут в ветках `work/pao-*` и PR, не переноси их в `main` и не поднимай версию в `main` без явного распоряжения. `VERSION`, `pyproject.toml`, `README.md`/`README_RU.md`, `CHANGELOG.md` и `releases/README.md` должны совпадать. Отсутствующие версии/архивы не выдумывать; загруженные ZIP, `.sha256` и `BUILD_MANIFEST.json` не перезаписывать. Без запроса пользователя теги и релизы не создавать.
