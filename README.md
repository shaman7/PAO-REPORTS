# Project Archive Organizer (PAO)

PAO is a local desktop-oriented tool for auditing Telegram project exports and other archive collections. It scans projects, detects versions and duplicates, analyzes HTML, images, and nested archives, and builds consolidated JSON, CSV, and HTML reports.

Current source version: **1.2.0-dev**.

## Features

- Recursive scanning of directories and archives
- Project and version identification
- Telegram export project grouping
- Exact SHA-256 duplicate detection
- Safe duplicate move, restore, and confirmed deletion operations
- HTML, image, archive, and source report analysis
- MASTER_REPORT, PROJECTS, DUPLICATES, inventory, and version history reports
- Local FastAPI web interface

## Requirements

- Python 3.11 or newer
- Windows, macOS, or Linux

## Start

```bash
python -m venv .venv
```

Windows:

```bat
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pao.main
```

macOS/Linux:

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pao.main
```

The local interface normally opens at `http://127.0.0.1:8765`.

Launcher scripts are also provided:

- Windows: `START_win.bat`
- macOS: `START_mac.command`

## Tests

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
python tests/runtime_smoke.py
```

## Releases

| Version | Status | Source | Archive |
|---|---|---|---|
| 1.2.0-dev | Development | Repository root | [Download](releases/PAO-1.2.0/PAO-1.2.0-dev.zip) |
| 1.1.0-dev | Development | Historical source archive | [Download](releases/PAO-1.1.0/PAO-1.1.0-dev.zip) |

Each release archive has a neighboring `.sha256` sidecar. Legacy bundles are retained in [archive/](archive/).

## Repository layout

```text
pao/                 Application package
tests/               Test suite and fixtures
examples/            Example generated reports
releases/            Versioned downloadable archives
archive/             Legacy and original distribution archives
REPORTS_VALIDATION.md
CHANGELOG.md
README_RU.md
```

## Project data

Default runtime data is stored in `pao_data/`. It is generated locally and excluded from Git.

## Documentation

- Russian documentation: [README_RU.md](README_RU.md)
- Change history: [CHANGELOG.md](CHANGELOG.md)
- Report validation: [REPORTS_VALIDATION.md](REPORTS_VALIDATION.md)
