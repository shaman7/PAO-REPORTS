# PAO 1.5.0-dev

**Статус:** сборка доступна; PR #7 остаётся Draft.  
**Тип:** development-сборка версии 1.5.0.

Архив собран GitHub Actions из ветки [work/pao-1.5.0-version-adaptation](https://github.com/shaman7/PAO-REPORTS/tree/work/pao-1.5.0-version-adaptation). Эта версия не является текущим содержимым main.

## Файлы

- [PAO-1.5.0.zip](PAO-1.5.0.zip)
- [SHA-256](PAO-1.5.0.zip.sha256)
- [BUILD_MANIFEST.json](BUILD_MANIFEST.json)

SHA-256: `32df2d35bb34236688f4252d5f9433c86d7a16c11757778c0aabd6559985807f`.

Проверка: `shasum -a 256 -c PAO-1.5.0.zip.sha256` (macOS) или `sha256sum -c PAO-1.5.0.zip.sha256` (Linux).

Committed ZIP в этой папке собран в run [#37](https://github.com/shaman7/PAO-REPORTS/actions/runs/51659868504); его SHA-256 указан выше. Полная предыдущая проверка сборочной цепочки, включая macOS, прошла в [run #38](https://github.com/shaman7/PAO-REPORTS/actions/runs/51660882176). Текущая документационная унификация проверяется в [run #41](https://github.com/shaman7/PAO-REPORTS/actions/runs/51663477596): сборка, pytest, Linux и Windows прошли; macOS job ожидает runner. PR #7 остаётся Draft, main по-прежнему содержит исходники 1.2.0-dev.
