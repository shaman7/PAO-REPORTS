# PAO — каталог версий и загрузок

Все версии PAO собраны в одном формате. В каждой папке версии находится README со статусом и составом поставки. Если ZIP существует, рядом лежит SHA-256; BUILD_MANIFEST включён только там, где он был сформирован сборкой. Подробная карта исходных реализаций, слоёв и CI находится в [VERSIONS.md](https://github.com/shaman7/PAO-REPORTS/blob/work/pao-1.5.0-version-adaptation/VERSIONS.md).

| Версия | Статус | ZIP | Контрольная сумма | Манифест |
|---|---|---|---|---|
| [1.1.0-dev](PAO-1.1.0-dev/README.md) | Архив доступен | [ZIP](PAO-1.1.0-dev/PAO-1.1.0-dev.zip) | [SHA-256](PAO-1.1.0-dev/PAO-1.1.0-dev.zip.sha256) | Не предоставлялся |
| [1.2.0-dev](PAO-1.2.0-dev/README.md) | Архив доступен; текущая версия исходников в `main` | [ZIP](PAO-1.2.0-dev/PAO-1.2.0-dev.zip) | [SHA-256](PAO-1.2.0-dev/PAO-1.2.0-dev.zip.sha256) | Не предоставлялся |
| [1.3.0-dev](PAO-1.3.0-dev/README.md) | Отдельный ZIP не найден | — | — | — |
| [1.4.0-dev](PAO-1.4.0-dev/README.md) | Исходная ветка; PR #4 закрыт без merge | — | — | — |
| [1.4.1-dev](PAO-1.4.1-dev/README.md) | Разработка; PR #6 открыт | — | — | — |
| [1.5.0-dev](PAO-1.5.0-dev/README.md) | Сборка доступна; PR #7 Draft | [ZIP](PAO-1.5.0-dev/PAO-1.5.0.zip) | [SHA-256](PAO-1.5.0-dev/PAO-1.5.0.zip.sha256) | [BUILD_MANIFEST](PAO-1.5.0-dev/BUILD_MANIFEST.json) |

## Единые правила

- Имя папки соответствует версии и статусу разработки.
- ZIP и файл `.sha256` хранятся рядом.
- `BUILD_MANIFEST.json` публикуется, если он сформирован соответствующей сборкой.
- Отсутствие ZIP означает, что в репозитории нет подтверждённого самостоятельного дистрибутива этой версии. Папки-заглушки не заменяют сборку.
- Текущая версия исходников в `main` остаётся `1.2.0-dev`. Более новые ветки и PR перечислены как разработки, а не как уже объединённые версии.

## Ветки разработки

- [PAO 1.1.0 — quality fixes](https://github.com/shaman7/PAO-REPORTS/tree/work/pao-1.1.0-quality-fixes)
- [PAO 1.2.0 — duplicate management](https://github.com/shaman7/PAO-REPORTS/tree/work/pao-1.2.0-duplicate-management)
- [PAO 1.3.0 — Export Workspace](https://github.com/shaman7/PAO-REPORTS/tree/work/pao-1.3.0-export-workspace)
- [PAO 1.4.0 — Project Intelligence](https://github.com/shaman7/PAO-REPORTS/tree/work/pao-1.4.0-project-intelligence)
- [PAO 1.4.1 — SOURCE-scoped INCOMING](https://github.com/shaman7/PAO-REPORTS/tree/work/pao-1.4.1-source-scoped-incoming) · [PR #6](https://github.com/shaman7/PAO-REPORTS/pull/6)
- [PAO 1.5.0 — version adaptation](https://github.com/shaman7/PAO-REPORTS/tree/work/pao-1.5.0-version-adaptation) · [PR #7](https://github.com/shaman7/PAO-REPORTS/pull/7)
