"""Формирование отчётов PAO: JSON, CSV, SHA256SUMS и человеко-читаемый HTML."""

from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any

from pao import APP_NAME, __version__
from pao.core.utils import fmt_size, now_iso
from pao.core.report_scope import reconcile_file_counts

REPORT_FILES = (
    "MASTER_REPORT.html", "MASTER_REPORT.json", "FILE_INVENTORY.csv", "DUPLICATES.csv",
    "PROJECTS.csv", "VERSION_HISTORY.csv", "SHA256SUMS.txt",
)


def _e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _file_view(record: dict[str, Any]) -> dict[str, Any]:
    view = dict(record)
    archive = record.get("archive")
    if isinstance(archive, dict):
        archive_view = {k: v for k, v in archive.items() if k not in {"texts", "members"}}
        members = archive.get("members", [])
        archive_view["members_total"] = len(members)
        archive_view["members_preview"] = members[:150]
        archive_view["members_truncated"] = len(members) > 150
        view["archive"] = archive_view
    html_info = record.get("html")
    if isinstance(html_info, dict):
        view["html"] = {k: v for k, v in html_info.items() if k != "text_preview"}
    return view


def _recommendations(result: dict[str, Any]) -> list[str]:
    counts = result.get("counts", {})
    recs: list[str] = []
    if counts.get("needs_review"):
        recs.append(f"Проверить вручную {counts['needs_review']} файл(ов) со статусом NEEDS_REVIEW: карточка проекта → содержимое → изменить принадлежность.")
    if counts.get("unknown"):
        recs.append(f"Разобрать {counts['unknown']} неизвестных файлов в разделе «Неизвестные файлы» и при необходимости назначить проект.")
    if counts.get("exact_duplicate_groups"):
        recs.append("Точные дубликаты не удалять автоматически: они оставлены в ORIGINALS и были бы скопированы в INCOMING повторно только при вашем подтверждении.")
    if counts.get("similar_groups"):
        recs.append("Похожие архивы и тексты — вероятно разные версии. Сравните отчёт по версиям и выберите нужную версию вручную; самая большая версия не считается автоматически лучшей.")
    files = result.get("files", [])
    slip = [f["rel_path"] for f in files if (f.get("archive") or {}).get("zip_slip_risk")]
    if slip:
        recs.append("Архивы с подозрительными путями (Zip Slip) не распаковывать: " + ", ".join(slip[:5]) + ("…" if len(slip) > 5 else ""))
    bombs = [f["rel_path"] for f in files if (f.get("archive") or {}).get("bomb_risk")]
    if bombs:
        recs.append("Архивы с превышением лимитов (возможная бомба) не распаковывать и проверить вручную: " + ", ".join(bombs[:5]))
    bad = [f["rel_path"] for f in files if f.get("error")]
    if bad:
        recs.append(f"Проверить {len(bad)} файл(ов) с ошибками чтения/анализа: " + ", ".join(bad[:5]) + ("…" if len(bad) > 5 else ""))
    if any(f.get("ext") in {".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz"} for f in files):
        recs.append("RAR/7z/TAR не поддерживаются в v1.0: они помечены как неподдерживаемые и не распаковывались. При необходимости конвертируйте их в ZIP вручную.")
    recs.append("Перед подготовкой репозитория GitHub выберите проект и конкретную версию в GitHub Export Planner; автоматическая отправка в GitHub в v1.0 запрещена.")
    return recs


def build_report_data(result: dict[str, Any]) -> dict[str, Any]:
    from pao.github_export.planner import plan_for_project

    files = result.get("files", [])
    projects = result.get("projects", [])
    unknown_records = [f for f in files if f.get("project") == "UNKNOWN"]
    counts = reconcile_file_counts(result.get("counts", {}), files)
    unknown = [
        {k: f.get(k) for k in ("id", "name", "rel_path", "size", "sha256", "kind", "ext", "mtime", "evidence")}
        for f in unknown_records
    ]
    plans = [plan_for_project(result, project["name"]) for project in projects]
    data = {
        "application": APP_NAME, "version": __version__, "generated_at": now_iso(),
        "summary": {
            "scan_id": result.get("scan_id"), "status": result.get("status"),
            "started_at": result.get("started_at"), "finished_at": result.get("finished_at"),
            "duration_seconds": result.get("duration_seconds"), "source": result.get("source"), "output": result.get("output"),
            "total_files": len(files), "total_size": result.get("total_size"),
            "total_size_human": fmt_size(int(result.get("total_size") or 0)), "counts": counts,
        },
        "projects": projects, "files": [_file_view(f) for f in files], "versions": result.get("versions", []),
        "comparisons": result.get("comparisons", []), "duplicates": result.get("duplicates", []),
        "unknown": unknown, "errors": result.get("errors", []), "warnings": result.get("warnings", []),
        "notes": result.get("notes", []), "recommendations": _recommendations(result),
        "github_export_plans": plans,
        "incoming": {
            "copied": bool((result.get("incoming") or {}).get("created")),
            "notice": "Копии в INCOMING создаются только после отдельного подтверждения пользователя. В отчёте — только предварительный план распределения.",
            "plan": [
                {"project": p["name"], "files": p["files_count"], "archives": p["zips"],
                 "versions": p.get("version_names", []), "review_required": p.get("review_required")}
                for p in projects
            ] + ([{"project": "UNKNOWN", "files": counts.get("unknown", 0)}] if counts.get("unknown") else []),
        },
    }
    return data


def _write_csv(path: Path, headers: list[str], rows: list[list[Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)


def _write_csv_reports(output: Path, result: dict[str, Any]) -> None:
    reports = output / "REPORTS"
    files = result.get("files", [])
    _write_csv(
        reports / "FILE_INVENTORY.csv",
        ["ID", "Относительный путь", "Имя", "Папка", "Расширение", "Тип", "Размер (байт)", "Изменён",
         "SHA-256", "Проект", "Уверенность", "Нужна проверка", "Источник классификации", "Версии", "Ошибка"],
        [[
            f.get("id"), f.get("rel_path"), f.get("name"), f.get("parent"), f.get("ext"), f.get("kind"), f.get("size"),
            f.get("mtime"), f.get("sha256") or "", f.get("project"), f.get("confidence"), "да" if f.get("needs_review") else "нет",
            f.get("classification_source"), " | ".join(v.get("version", "") for v in f.get("versions", [])), f.get("error") or "",
        ] for f in files],
    )
    _write_csv(
        reports / "PROJECTS.csv",
        ["Проект", "Название", "Файлов", "Размер (байт)", "ZIP", "HTML", "Изображений", "Версии",
         "Требуется проверка", "Уверенность", "Файлов на проверке", "Вручную", "Описание"],
        [[
            p.get("name"), p.get("title"), p.get("files_count"), p.get("size"), p.get("zips"), p.get("html"),
            p.get("images"), " | ".join(p.get("version_names", [])), "да" if p.get("review_required") else "нет",
            p.get("confidence"), p.get("review_count"), p.get("manual_count"), p.get("description"),
        ] for p in result.get("projects", [])],
    )
    _write_csv(
        reports / "VERSION_HISTORY.csv",
        ["Проект", "Версия", "Источник", "Файл", "Относительный путь", "Подтверждение"],
        [[v.get("project"), v.get("version"), v.get("source"), v.get("file"), v.get("rel_path"), v.get("evidence")]
         for v in result.get("versions", [])],
    )
    dup_rows: list[list[Any]] = []
    for group in result.get("duplicates", []):
        for member in group.get("files", []):
            dup_rows.append([
                group.get("id"), group.get("kind"), group.get("title"), group.get("confidence"), group.get("sha256") or "",
                member.get("name"), member.get("rel_path"), member.get("project"), member.get("size"),
                member.get("sha256") or "", group.get("reason"),
            ])
    _write_csv(
        reports / "DUPLICATES.csv",
        ["ID группы", "Тип", "Название", "Уверенность", "Общий SHA-256", "Файл", "Относительный путь", "Проект",
         "Размер (байт)", "SHA-256 файла", "Причина"],
        dup_rows,
    )


def _master_html(data: dict[str, Any]) -> str:
    summary = data["summary"]
    counts = summary.get("counts", {})
    cards = "".join(
        f"<div class='stat'><div class='num'>{_e(value)}</div><div class='lbl'>{_e(label)}</div></div>"
        for value, label in [
            (counts.get("files", 0), "файлов"), (counts.get("projects", 0), "проектов"),
            (counts.get("versions", 0), "версий"), (counts.get("duplicate_files", 0), "файлов в группах дубликатов"),
            (counts.get("unknown", 0), "неизвестных"), (counts.get("needs_review", 0), "требуют проверки"),
            (counts.get("errors", 0), "ошибок"),
        ]
    )
    project_rows = "".join(
        "<tr>"
        f"<td><b>{_e(p['name'])}</b><br><small>{_e(p.get('title', ''))}</small></td>"
        f"<td>{p['files_count']}</td><td>{p['zips']}</td><td>{p['html']}</td><td>{p['images']}</td>"
        f"<td>{_e(', '.join(p.get('version_names', [])) or '—')}</td>"
        f"<td>{p['confidence']:.0%}</td><td>{'да' if p.get('review_required') else 'нет'}</td>"
        f"<td><small>{_e(p.get('description', ''))}</small></td></tr>"
        for p in data.get("projects", [])
    ) or "<tr><td colspan='9'>Проекты не обнаружены.</td></tr>"
    version_rows = "".join(
        f"<tr><td>{_e(v.get('project'))}</td><td><b>{_e(v.get('version'))}</b></td><td>{_e(v.get('source'))}</td>"
        f"<td>{_e(v.get('file'))}</td><td><small>{_e(v.get('evidence'))}</small></td></tr>"
        for v in data.get("versions", [])[:3000]
    ) or "<tr><td colspan='5'>Версии не найдены.</td></tr>"
    dup_blocks = "".join(
        f"<div class='block'><h3>{_e(g.get('id'))}. {_e(g.get('title'))} <span class='badge'>{_e(g.get('kind'))} · {g.get('confidence', 0):.0%}</span></h3>"
        f"<p>{_e(g.get('reason'))}</p><ul>" + "".join(
            f"<li><code>{_e(m.get('rel_path'))}</code> — {_e(m.get('project'))}, {_e(fmt_size(int(m.get('size') or 0)))}"
            f" <small>SHA-256: {_e((m.get('sha256') or '')[:16])}…</small></li>" for m in g.get("files", [])
        ) + "</ul></div>"
        for g in data.get("duplicates", [])
    ) or "<p>Дубликаты и похожие версии не найдены.</p>"
    compare_blocks = "".join(
        f"<div class='block'><h3>{_e(c.get('project'))}: {_e(c.get('from_version'))} → {_e(c.get('to_version'))}</h3>"
        f"<p>{_e(c.get('from_file'))} → {_e(c.get('to_file'))}</p>"
        f"<p>Новых: <b>{c.get('added_count')}</b> · удалено: <b>{c.get('removed_count')}</b> · изменено: <b>{c.get('changed_count')}</b> · совпадает: <b>{c.get('same_count')}</b></p>"
        f"<p><small>{_e(c.get('method'))}</small></p></div>"
        for c in data.get("comparisons", [])[:200]
    ) or "<p>Сравнение версий не выполнялось (нет подходящих пар архивов).</p>"
    unknown_rows = "".join(
        f"<tr><td>{_e(u.get('name'))}</td><td><code>{_e(u.get('rel_path'))}</code></td><td>{_e(u.get('kind'))}</td>"
        f"<td>{_e(fmt_size(int(u.get('size') or 0)))}</td><td><small>{_e((u.get('sha256') or '')[:16])}…</small></td></tr>"
        for u in data.get("unknown", [])[:1000]
    ) or "<tr><td colspan='5'>Неизвестных файлов нет.</td></tr>"
    error_rows = "".join(
        f"<tr><td>{_e(e.get('stage'))}</td><td><code>{_e(e.get('path'))}</code></td><td>{_e(e.get('message'))}</td></tr>"
        for e in data.get("errors", [])
    ) or "<tr><td colspan='3'>Ошибок сканирования нет.</td></tr>"
    recs = "".join(f"<li>{_e(r)}</li>" for r in data.get("recommendations", []))
    notes = "".join(f"<li>{_e(n)}</li>" for n in data.get("notes", []))
    warnings = "".join(f"<li>{_e(w)}</li>" for w in data.get("warnings", [])[:300])
    plans = "".join(
        f"<li><b>{_e(p.get('project'))}</b>: к добавлению {len(p.get('files_to_add', []))}, исключено {len(p.get('excluded', []))}; "
        f"версия: {_e(p.get('version') or 'не выбрана (требуется ручной выбор)')}</li>"
        for p in data.get("github_export_plans", [])
    ) or "<li>Нет проектов для планирования.</li>"
    return f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(data.get("report_title") or (APP_NAME + " — MASTER_REPORT"))}</title>
<style>
:root{{--bg:#0e1117;--panel:#171c26;--line:#2a3242;--text:#e7ecf3;--muted:#98a3b3;--accent:#ffd166;--ok:#4ade80;--warn:#fbbf24;--bad:#f87171}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif}}
main{{max-width:1280px;margin:0 auto;padding:28px 20px 60px}}h1{{margin:0 0 4px;font-size:26px}}h2{{margin:34px 0 12px;font-size:19px;border-bottom:1px solid var(--line);padding-bottom:8px}}
.sub{{color:var(--muted);margin:0 0 18px}}.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:10px;margin:16px 0 6px}}
.stat{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px}}.num{{font-size:24px;font-weight:700;color:var(--accent)}}.lbl{{color:var(--muted);font-size:12px}}
table{{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:8px;overflow:hidden;margin:8px 0 14px}}
th,td{{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}th{{background:#1f2633;color:#cbd5e1;font-size:12px;text-transform:uppercase;letter-spacing:.03em}}
tr:last-child td{{border-bottom:0}}code{{background:#0b0f15;padding:1px 5px;border-radius:4px;font-size:12px;word-break:break-all}}
.block{{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 16px;margin:10px 0}}.block h3{{margin:0 0 6px;font-size:15px}}
.badge{{display:inline-block;background:#263041;color:#cbd5e1;border-radius:12px;padding:1px 8px;font-size:11px;font-weight:500;margin-left:6px}}
ul{{margin:8px 0 0 18px;padding:0}}li{{margin:3px 0}}small{{color:var(--muted)}}a{{color:var(--accent)}}.muted{{color:var(--muted)}}
details summary{{cursor:pointer;color:var(--accent);margin:6px 0}}
@media print{{:root{{--bg:#fff;--panel:#fff;--text:#111;--muted:#555;--line:#ccc}}}}
</style></head><body><main>
<h1>{_e(data.get("report_title") or (APP_NAME + " — MASTER_REPORT"))}</h1>
<p class="sub">Версия {_e(data.get('version'))} · скан {_e(summary.get('scan_id'))} · {_e(summary.get('started_at'))} · длительность {_e(summary.get('duration_seconds'))} с · статус <b>{_e(summary.get('status'))}</b></p>
<div class="stats">{cards}</div>
<p class="muted">Источник: <code>{_e(summary.get('source'))}</code><br>Результат: <code>{_e(summary.get('output'))}</code><br>Общий объём: {_e(summary.get('total_size_human'))}</p>
<h2>1. Проекты</h2><table><thead><tr><th>Проект</th><th>Файлов</th><th>ZIP</th><th>HTML</th><th>Изобр.</th><th>Версии</th><th>Уверенность</th><th>Проверка</th><th>Описание</th></tr></thead><tbody>{project_rows}</tbody></table>
<h2>2. История версий</h2><table><thead><tr><th>Проект</th><th>Версия</th><th>Источник</th><th>Файл</th><th>Подтверждение</th></tr></thead><tbody>{version_rows}</tbody></table>
<p class="muted">Самый большой номер версии не считается автоматически лучшей версией.</p>
<h2>3. Сравнение состава архивов</h2>{compare_blocks}
<h2>4. Дубликаты и похожие версии</h2>{dup_blocks}
<h2>5. Неизвестные файлы</h2><table><thead><tr><th>Имя</th><th>Путь</th><th>Тип</th><th>Размер</th><th>SHA-256</th></tr></thead><tbody>{unknown_rows}</tbody></table>
<h2>6. Ошибки сканирования</h2><table><thead><tr><th>Этап</th><th>Путь</th><th>Сообщение</th></tr></thead><tbody>{error_rows}</tbody></table>
<h2>7. Предупреждения</h2><ul>{warnings or '<li>Предупреждений нет.</li>'}</ul>
<h2>8. Рекомендации по дальнейшей обработке</h2><ul>{recs}</ul>
<h2>9. Подготовка к GitHub (только план, без отправки)</h2><ul>{plans}</ul>
<p class="muted">Автоматическая отправка в GitHub в версии 1.0 запрещена. План носит рекомендательный характер.</p>
<h2>10. Примечания о безопасности</h2><ul>{notes}</ul>
</main></body></html>"""


def generate_reports(result: dict[str, Any], output: Path) -> dict[str, str]:
    output = Path(output)
    reports = output / "REPORTS"
    reports.mkdir(parents=True, exist_ok=True)
    data = build_report_data(result)
    (reports / "MASTER_REPORT.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    (reports / "MASTER_REPORT.html").write_text(_master_html(data), encoding="utf-8")
    _write_csv_reports(output, result)
    lines = [f"{f['sha256']}  {f['rel_path']}" for f in result.get("files", []) if f.get("sha256")]
    (reports / "SHA256SUMS.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return {name: str(reports / name) for name in REPORT_FILES}
