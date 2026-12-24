/* PAO views: Dashboard, Все файлы, Проекты */
window.PAO_RENDERERS = window.PAO_RENDERERS || {};

function projectNames(scan) { return (scan.projects || []).map(p => p.name); }

function statCard(num, label, cls = '') {
  return `<div class="stat-card ${cls}"><div class="num">${esc(num)}</div><div class="lbl">${esc(label)}</div></div>`;
}

window.PAO_RENDERERS.dashboard = function (root) {
  const scan = PAO.state.scan;
  if (!scan) {
    root.innerHTML = `<div class="panel"><div class="empty"><div style="font-size:34px;margin-bottom:8px">📦</div><b>Скан ещё не выполнялся</b><br>Укажите папку Telegram Export в поле SOURCE, папку результата в OUTPUT и нажмите <b>SCAN</b>.<br><span class="small">Оригиналы останутся неизменными. Распаковка архивов не выполняется.</span></div></div>`;
    return;
  }
  const c = scan.counts || {};
  const projects = scan.projects || [];
  const errors = scan.errors || [];
  const warnings = scan.warnings || [];
  const statusText = { completed: 'завершено', cancelled: 'остановлено пользователем', failed: 'ошибка', running: 'выполняется' }[scan.status] || scan.status;
  const statusCls = scan.status === 'completed' ? 'ok' : (scan.status === 'failed' ? 'bad' : 'warn');
  root.innerHTML = `
    <div class="stats-grid" style="margin-bottom:16px">
      ${statCard(c.files ?? scan.total_files ?? 0, 'Файлов найдено')}
      ${statCard(projects.length, 'Проектов', 'blue')}
      ${statCard(c.versions ?? (scan.versions || []).length, 'Версий', 'purple')}
      ${statCard(c.duplicates ?? (scan.duplicates || []).length, 'Групп дубликатов', 'green')}
      ${statCard(c.unknown ?? 0, 'Неизвестных файлов', 'red')}
      ${statCard(c.needs_review ?? 0, 'Требуют проверки')}
      ${statCard(fmtSize(scan.total_size || 0), 'Общий размер')}
      ${statCard(fmtDate(scan.finished_at || scan.started_at), 'Дата скана')}
    </div>
    <div class="panel">
      <div class="row-between"><h2>Последний скан</h2><span class="tag ${statusCls}">${esc(statusText)}</span></div>
      <div class="small muted" style="margin-bottom:10px">ID: <code>${esc(scan.scan_id)}</code> · длительность: ${esc((scan.duration_seconds ?? 0).toFixed ? scan.duration_seconds.toFixed(1) : scan.duration_seconds)} с · ошибок: ${errors.length}</div>
      <div class="small" style="margin-bottom:4px"><span class="muted">SOURCE:</span> <code>${esc(scan.source)}</code></div>
      <div class="small"><span class="muted">OUTPUT:</span> <code>${esc(scan.output)}</code></div>
      ${(scan.notes || []).map(n => `<div class="small" style="margin-top:8px;color:var(--warn)">ℹ ${esc(n)}</div>`).join('')}
      ${warnings.length ? `<div class="small" style="margin-top:8px;color:var(--warn)">Предупреждений: ${warnings.length}. Подробности — в MASTER_REPORT.html.</div>` : ''}
    </div>
    <div class="panel">
      <h2>Проекты в скане</h2>
      ${projects.length ? `<div class="table-wrap"><table><thead><tr><th>Проект</th><th>Файлов</th><th>ZIP</th><th>HTML</th><th>Изображений</th><th>Версии</th><th>Уверенность</th></tr></thead><tbody>
        ${projects.map(p => `<tr><td><b>${esc(p.name)}</b><div class="small muted">${esc(p.title || '')}</div></td><td>${p.files_count ?? 0}</td><td>${p.zips ?? 0}</td><td>${p.html ?? 0}</td><td>${p.images ?? 0}</td><td>${(p.version_names || []).map(v => `<span class="tag accent">${esc(v)}</span>`).join('') || '—'}</td><td>${p.name === 'UNKNOWN' ? '—' : `<span class="tag ${(p.confidence || 0) >= 0.75 ? 'ok' : 'warn'}">${fmtPercent(p.confidence)}</span>`}</td></tr>`).join('')}
      </tbody></table></div>` : '<div class="empty">Проекты не обнаружены.</div>'}
    </div>
    <div class="panel">
      <h2>История сканирований</h2>
      <div id="scan-history" class="scan-history"><div class="muted small">Загрузка…</div></div>
    </div>
    ${errors.length ? `<div class="panel"><h2>Ошибки сканирования (${errors.length})</h2><div class="table-wrap"><table><thead><tr><th>Этап</th><th>Путь</th><th>Сообщение</th></tr></thead><tbody>${errors.slice(0, 100).map(e => `<tr><td><span class="tag bad">${esc(e.stage || '—')}</span></td><td><code>${esc(e.path || '')}</code></td><td>${esc(e.message || '')}</td></tr>`).join('')}</tbody></table></div>${errors.length > 100 ? `<div class="small muted" style="margin-top:8px">Показаны первые 100 из ${errors.length}. Полный список — в MASTER_REPORT.json.</div>` : ''}</div>` : ''}
  `;
  api('/api/scans').then(data => {
    const box = document.getElementById('scan-history');
    if (!box) return;
    const list = data.scans || [];
    if (!list.length) { box.innerHTML = '<div class="muted small">История пуста.</div>'; return; }
    box.innerHTML = list.slice(0, 12).map(s => `<div class="history-item" data-scan="${esc(s.scan_id)}">
      <span class="tag ${s.status === 'completed' ? 'ok' : (s.status === 'failed' ? 'bad' : 'warn')}">${esc(s.status)}</span>
      <span class="muted">${esc(fmtDate(s.started_at))}</span>
      <span class="grow" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><code>${esc(s.source || s.scan_id)}</code></span>
      <span>${s.files ?? s.total_files ?? 0} файлов</span>${s.scan_id === scan.scan_id ? '<span class="tag accent">текущий</span>' : ''}
    </div>`).join('');
    box.querySelectorAll('[data-scan]').forEach(el => el.addEventListener('click', () => loadScanById(el.dataset.scan)));
  }).catch(() => { const box = document.getElementById('scan-history'); if (box) box.innerHTML = '<div class="muted small">Не удалось загрузить историю.</div>'; });
};

/* ---------- Таблица файлов ---------- */
function fileKindOptions(selected) {
  return ['', 'archive', 'html', 'image', 'text', 'document', 'other'].map(k => `<option value="${k}" ${k === selected ? 'selected' : ''}>${k ? kindLabel(k) : 'Все типы'}</option>`).join('');
}
function renderFileRows(files) {
  if (!files.length) return '<tr><td colspan="8"><div class="empty">Файлы не найдены.</div></td></tr>';
  return files.map(f => {
    const versions = (f.versions || []).map(v => `<span class="tag accent">${esc(v.version || v)}</span>`).join('');
    const confCls = f.classification_source === 'manual' ? 'blue' : (f.confidence >= 0.75 ? 'ok' : (f.confidence > 0 ? 'warn' : ''));
    const status = f.error ? `<span class="tag bad" title="${esc(f.error)}">ошибка</span>` : (f.needs_review ? '<span class="tag warn">проверить</span>' : '<span class="tag ok">ок</span>');
    return `<tr>
      <td style="max-width:380px"><div style="word-break:break-all">${esc(f.name)}</div><div class="small muted" style="word-break:break-all">${esc(f.rel_path)}</div>${f.error ? `<div class="small" style="color:var(--bad)">${esc(f.error)}</div>` : ''}</td>
      <td><span class="tag">${esc(kindLabel(f.kind))}</span></td>
      <td style="white-space:nowrap">${esc(fmtSize(f.size))}</td>
      <td><span class="tag ${f.project === 'UNKNOWN' ? 'bad' : 'purple'}">${esc(f.project)}</span><div class="small muted">${f.classification_source === 'manual' ? 'вручную' : fmtPercent(f.confidence)}</div></td>
      <td>${versions || '—'}</td>
      <td><code title="${esc(f.sha256)}">${esc(shortSha(f.sha256))}</code></td>
      <td>${status}</td>
      <td><button class="btn small" data-override="${esc(f.id)}" data-file="${esc(f.name)}">Изменить</button></td>
    </tr>`;
  }).join('');
}
function bindOverrideButtons(root) {
  root.querySelectorAll('[data-override]').forEach(btn => btn.addEventListener('click', () => openOverrideModal(btn.dataset.override, btn.dataset.file)));
}

window.PAO_RENDERERS.files = function (root) {
  const scan = PAO.state.scan;
  if (!scan) { root.innerHTML = '<div class="panel"><div class="empty">Нет данных. Выполните сканирование.</div></div>'; return; }
  const f = PAO.state.filters;
  if (PAO.state.projectView) {
    const project = PAO.state.projectView;
    const pf = (scan.files || []).filter(x => x.project === project);
    const needle = (f.q || '').trim().toLowerCase();
    const filtered = needle ? pf.filter(x => String(x.rel_path).toLowerCase().includes(needle) || String(x.sha256).toLowerCase().includes(needle) || (x.versions || []).some(v => String(v.version || v).toLowerCase().includes(needle))) : pf;
    const perPage = 100, pages = Math.max(1, Math.ceil(filtered.length / perPage));
    const page = Math.min(Math.max(1, f.page || 1), pages);
    PAO.state.filters.page = page;
    const slice = filtered.slice((page - 1) * perPage, page * perPage);
    const info = (scan.projects || []).find(p => p.name === project) || {};
    root.innerHTML = `<div class="panel">
      <div class="section-title"><div><button class="btn small" id="back-projects">← К проектам</button> <b style="margin-left:8px">${esc(project)}</b> <span class="muted small">${esc(info.title || '')} · ${filtered.length} из ${pf.length} файлов</span></div>
      <button class="btn small" id="project-report-btn">Сформировать отчёт по проекту</button></div>
      <div class="filter-bar" style="grid-template-columns:1fr auto"><input id="pf-q" class="input" placeholder="Поиск по имени, пути, SHA-256 или версии…" value="${esc(f.q)}"><button class="btn" id="pf-clear">Сбросить</button></div>
      <div class="table-wrap"><table><thead><tr><th>Файл</th><th>Тип</th><th>Размер</th><th>Проект</th><th>Версии</th><th>SHA-256</th><th>Статус</th><th></th></tr></thead><tbody>${renderFileRows(slice)}</tbody></table></div>
      ${pages > 1 ? `<div class="pager"><button class="btn small" data-pf-page="${page - 1}" ${page <= 1 ? 'disabled' : ''}>← Назад</button><span class="small muted">Страница ${page} из ${pages}</span><button class="btn small" data-pf-page="${page + 1}" ${page >= pages ? 'disabled' : ''}>Вперёд →</button></div>` : ''}
    </div>`;
    bindOverrideButtons(root);
    qs('#back-projects', root).addEventListener('click', () => { PAO.state.projectView = null; PAO.state.filters = { q: '', project: '', kind: '', needs_review: '', page: 1 }; showView('projects'); });
    qs('#project-report-btn', root).addEventListener('click', () => makeProjectReport(project));
    const input = qs('#pf-q', root);
    input.addEventListener('input', () => { PAO.state.filters.q = input.value; PAO.state.filters.page = 1; clearTimeout(input._t); input._t = setTimeout(() => { renderCurrent(); const el = qs('#pf-q'); if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); } }, 250); });
    qs('#pf-clear', root).addEventListener('click', () => { PAO.state.filters.q = ''; PAO.state.filters.page = 1; renderCurrent(); });
    root.querySelectorAll('[data-pf-page]').forEach(b => b.addEventListener('click', () => { PAO.state.filters.page = Number(b.dataset.pfPage); renderCurrent(); }));
    return;
  }
  const names = projectNames(scan);
  const all = scan.files || [];
  let files = all;
  if (f.project) files = files.filter(x => x.project === f.project);
  if (f.kind) files = files.filter(x => x.kind === f.kind);
  if (f.needs_review === 'yes') files = files.filter(x => x.needs_review);
  if (f.needs_review === 'no') files = files.filter(x => !x.needs_review);
  const needle = (f.q || '').trim().toLowerCase();
  if (needle) files = files.filter(x => String(x.rel_path).toLowerCase().includes(needle) || String(x.sha256).toLowerCase().includes(needle) || String(x.project).toLowerCase().includes(needle) || (x.versions || []).some(v => String(v.version || v).toLowerCase().includes(needle)));
  const perPage = 100, pages = Math.max(1, Math.ceil(files.length / perPage));
  const page = Math.min(Math.max(1, f.page || 1), pages);
  PAO.state.filters.page = page;
  const slice = files.slice((page - 1) * perPage, page * perPage);
  root.innerHTML = `<div class="panel">
    <div class="section-title"><b>Найдено: ${files.length} из ${all.length}</b><span class="small muted">Тип, проект, версия и статус определяются автоматически; ручное исправление сохраняется в БД.</span></div>
    <div class="filter-bar">
      <input id="f-q" class="input" placeholder="Поиск: имя, путь, SHA-256, проект, версия…" value="${esc(f.q)}">
      <select id="f-project"><option value="">Все проекты</option>${names.map(n => `<option value="${esc(n)}" ${n === f.project ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select>
      <select id="f-kind">${fileKindOptions(f.kind)}</select>
      <select id="f-review"><option value="">Любой статус</option><option value="yes" ${f.needs_review === 'yes' ? 'selected' : ''}>Требуют проверки</option><option value="no" ${f.needs_review === 'no' ? 'selected' : ''}>Проверены / не требуют</option></select>
    </div>
    <div class="table-wrap"><table><thead><tr><th>Файл</th><th>Тип</th><th>Размер</th><th>Проект</th><th>Версии</th><th>SHA-256</th><th>Статус</th><th></th></tr></thead><tbody>${renderFileRows(slice)}</tbody></table></div>
    ${pages > 1 ? `<div class="pager"><button class="btn small" data-page="${page - 1}" ${page <= 1 ? 'disabled' : ''}>← Назад</button><span class="small muted">Страница ${page} из ${pages}</span><button class="btn small" data-page="${page + 1}" ${page >= pages ? 'disabled' : ''}>Вперёд →</button></div>` : ''}
  </div>`;
  bindOverrideButtons(root);
  const input = qs('#f-q', root);
  input.addEventListener('input', () => { PAO.state.filters.q = input.value; PAO.state.filters.page = 1; clearTimeout(input._t); input._t = setTimeout(() => { renderCurrent(); const el = qs('#f-q'); if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); } }, 250); });
  qs('#f-project', root).addEventListener('change', e => { PAO.state.filters.project = e.target.value; PAO.state.filters.page = 1; renderCurrent(); });
  qs('#f-kind', root).addEventListener('change', e => { PAO.state.filters.kind = e.target.value; PAO.state.filters.page = 1; renderCurrent(); });
  qs('#f-review', root).addEventListener('change', e => { PAO.state.filters.needs_review = e.target.value; PAO.state.filters.page = 1; renderCurrent(); });
  root.querySelectorAll('[data-page]').forEach(b => b.addEventListener('click', () => { PAO.state.filters.page = Number(b.dataset.page); renderCurrent(); window.scrollTo({ top: 0, behavior: 'smooth' }); }));
};

window.PAO_RENDERERS.projects = function (root) {
  const scan = PAO.state.scan;
  if (!scan) { root.innerHTML = '<div class="panel"><div class="empty">Нет данных. Выполните сканирование.</div></div>'; return; }
  const projects = (scan.projects || []).slice().sort((a, b) => (a.name === 'UNKNOWN') - (b.name === 'UNKNOWN') || String(a.name).localeCompare(String(b.name)));
  if (!projects.length) { root.innerHTML = '<div class="panel"><div class="empty">Проекты не обнаружены.</div></div>'; return; }
  root.innerHTML = `<div class="small muted" style="margin-bottom:10px">Карточка проекта показывает состав, найденные версии и уверенность классификации. Низкая уверенность и UNKNOWN требуют ручной проверки.</div>
  <div class="projects-grid">${projects.map(p => {
    const conf = Number(p.confidence || 0);
    const versions = (p.version_names || []);
    const isUnknown = p.name === 'UNKNOWN';
    return `<div class="project-card">
      <div class="pc-head"><div><div class="pc-name">${esc(p.name)}</div><div class="small muted">${esc(p.title || '')}</div></div>${isUnknown ? '<span class="tag bad">требует разбора</span>' : `<span class="tag ${conf >= 0.75 ? 'ok' : 'warn'}">${fmtPercent(conf)}</span>`}</div>
      <div class="pc-desc">${esc(p.description || '')}</div>
      <div class="pc-metrics"><div class="pc-metric"><b>${p.files_count ?? 0}</b><span>файлов</span></div><div class="pc-metric"><b>${p.zips ?? 0}</b><span>ZIP</span></div><div class="pc-metric"><b>${p.html ?? 0}</b><span>HTML</span></div><div class="pc-metric"><b>${p.images ?? 0}</b><span>изобр.</span></div></div>
      ${!isUnknown ? `<div class="small muted">Уверенность классификации</div><div class="conf ${conf < 0.75 ? 'low' : ''}"><i style="width:${Math.round(conf * 100)}%"></i></div>` : ''}
      <div class="chip-row">${versions.length ? versions.map(v => `<span class="tag accent">${esc(v)}</span>`).join('') : '<span class="small muted">Версии не найдены</span>'}</div>
      <div class="small muted">Размер: ${esc(fmtSize(p.size || 0))}${p.review_count ? ` · требуют проверки: ${p.review_count}` : ''}</div>
      <div class="pc-actions"><button class="btn small" data-project-content="${esc(p.name)}">Содержимое</button><button class="btn small" data-project-report="${esc(p.name)}">Отчёт по проекту</button></div>
    </div>`;
  }).join('')}</div>`;
  root.querySelectorAll('[data-project-content]').forEach(b => b.addEventListener('click', () => {
    PAO.state.projectView = b.dataset.projectContent;
    PAO.state.filters = { q: '', project: '', kind: '', needs_review: '', page: 1 };
    showView('files');
  }));
  root.querySelectorAll('[data-project-report]').forEach(b => b.addEventListener('click', () => makeProjectReport(b.dataset.projectReport)));
};

async function makeProjectReport(project) {
  try {
    toast('Формирую отчёт по проекту ' + project + '…');
    const res = await api('/api/projects/' + encodeURIComponent(project) + '/report', { method: 'POST', body: { scan_id: PAO.state.scan.scan_id } });
    toast('Отчёт сформирован: ' + res.path, 'ok');
  } catch (err) { toast(err.message, 'bad'); }
}
