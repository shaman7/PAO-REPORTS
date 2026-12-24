/* PAO 1.4.0 — Project Intelligence UI */
(() => {
  let activeTab = 'projects';
  let identityData = null;
  const nav = document.querySelector('.sidebar');
  if (nav && !document.querySelector('[data-view="intelligence"]')) {
    const button = document.createElement('button');
    button.className = 'nav-btn';
    button.dataset.view = 'intelligence';
    button.innerHTML = '<span>🧠</span> Анализ версий';
    nav.insertBefore(button, nav.querySelector('.sidebar-foot') || null);
    button.addEventListener('click', () => showView('intelligence'));
  }
  if (window.PAO && PAO.titles) {
    PAO.titles.intelligence = ['Project Intelligence', 'Версии, идентичность проектов и исключения'];
  }

  window.PAO_RENDERERS = window.PAO_RENDERERS || {};
  window.PAO_RENDERERS.intelligence = function (root) {
    const scan = PAO.state.scan;
    if (!scan) {
      root.innerHTML = '<div class="panel"><div class="empty">Сначала выполните сканирование SOURCE.</div></div>';
      return;
    }
    const tabs = [
      ['projects', 'Мои проекты'],
      ['excluded', 'Исключённые'],
      ['compare', 'Сравнение версий'],
    ];
    root.innerHTML = `
      <div class="panel">
        <div class="row-between"><h2>Project Intelligence 1.4.0</h2><span class="tag blue">локальный анализ</span></div>
        <div class="small muted" style="margin-bottom:10px">Решения об исключении привязаны к SOURCE и стабильным идентификаторам. Исходные файлы не изменяются.</div>
        <div class="row">${tabs.map(([id,label]) => '<button class="btn small ' + (activeTab === id ? 'primary' : '') + '" data-pi-tab="' + id + '">' + label + '</button>').join('')}</div>
      </div>
      <div id="pi-content"><div class="panel"><div class="empty">Загрузка…</div></div></div>
    `;
    root.querySelectorAll('[data-pi-tab]').forEach(b => b.addEventListener('click', () => {
      activeTab = b.dataset.piTab;
      window.PAO_RENDERERS.intelligence(root);
    }));
    if (activeTab === 'projects') renderProjects(root, scan);
    else if (activeTab === 'excluded') renderExcluded(root, scan);
    else renderCompare(root, scan);
  };

  async function loadIdentities(scan) {
    if (!identityData || identityData.scan_id !== scan.scan_id) {
      identityData = await api('/api/intelligence/projects?scan_id=' + encodeURIComponent(scan.scan_id));
    }
    return identityData;
  }

  async function setDecision(scan, item, scope, excluded) {
    const response = await api('/api/intelligence/decision', {method:'PUT', body:{
      scan_id: scan.scan_id, scope, identity_id: scope === 'project' ? item.project_id : item.file_id,
      project_name: item.project_name || item.name,
      item_path: scope === 'file' ? item.rel_path : '',
      label: scope === 'project' ? item.name : item.rel_path,
      excluded, reason: excluded ? 'Исключено пользователем в Project Intelligence' : 'Возвращено пользователем',
    }});
    if (!response.saved) throw new Error('Не удалось сохранить решение.');
    identityData = null;
    toast(excluded ? 'Исключение сохранено' : 'Объект возвращён', 'ok');
    renderCurrent();
  }

  async function renderProjects(root, scan) {
    const box = root.querySelector('#pi-content');
    try {
      const data = await loadIdentities(scan);
      const projects = data.projects || [];
      box.innerHTML = `
        <div class="panel">
          <div class="row-between"><h2>Мои проекты</h2><span class="tag">${projects.filter(p => !p.excluded).length} активных</span></div>
          <div class="small muted" style="margin-bottom:10px">SOURCE ID: <code>${esc(data.source_id)}</code></div>
          ${projects.filter(p => !p.excluded).map(p => `
            <div class="compare-card">
              <div class="row-between">
                <div><b>${esc(p.name)}</b> <span class="tag">${Number(p.file_count || 0)} файлов</span><div class="small muted">Project ID: <code>${esc(p.project_id)}</code></div></div>
                <button class="btn small danger" data-exclude-project="${esc(p.project_id)}">Исключить</button>
              </div>
              <details style="margin-top:8px"><summary class="small">Файлы проекта (${Number(p.file_count || 0)})</summary>
                <div class="small" style="margin-top:8px">${(p.files || []).map(f => `
                  <div class="row-between" style="padding:5px 0;border-bottom:1px solid var(--line)">
                    <div style="min-width:0;overflow-wrap:anywhere"><code>${esc(f.rel_path)}</code><div class="muted">${esc(f.kind || '')} · ${esc(fmtSize(f.size || 0))}</div></div>
                    <button class="btn small" data-toggle-file="${esc(f.file_id)}" data-excluded="${f.file_excluded ? '1' : '0'}">${f.file_excluded ? 'Вернуть файл' : 'Исключить файл'}</button>
                  </div>`).join('') || '<div class="muted">Файлов нет.</div>'}</div>
              </details>
            </div>`).join('') || '<div class="empty">Нет активных проектов.</div>'}
        </div>`;
      box.querySelectorAll('[data-exclude-project]').forEach(btn => btn.addEventListener('click', async () => {
        const p = projects.find(x => x.project_id === btn.dataset.excludeProject);
        if (!p) return;
        btn.disabled = true;
        try { await setDecision(scan, p, 'project', true); } catch(e) { toast(e.message, 'bad'); btn.disabled = false; }
      }));
      box.querySelectorAll('[data-toggle-file]').forEach(btn => btn.addEventListener('click', async () => {
        const f = projects.flatMap(p => (p.files || []).map(x => ({...x, project_name:p.name}))).find(x => x.file_id === btn.dataset.toggleFile);
        if (!f) return;
        btn.disabled = true;
        try { await setDecision(scan, f, 'file', btn.dataset.excluded !== '1'); } catch(e) { toast(e.message, 'bad'); btn.disabled = false; }
      }));
    } catch (err) { box.innerHTML = '<div class="panel"><div class="empty">' + esc(err.message) + '</div></div>'; }
  }

  async function renderExcluded(root, scan) {
    const box = root.querySelector('#pi-content');
    try {
      const data = await api('/api/intelligence/excluded?scan_id=' + encodeURIComponent(scan.scan_id));
      const items = data.items || [];
      box.innerHTML = `
        <div class="panel">
          <div class="row-between"><h2>Исключённые</h2><span class="tag warn">${items.length}</span></div>
          <div class="small muted" style="margin-bottom:10px">Список относится к текущему SOURCE. Исключения из других SOURCE не смешиваются.</div>
          ${items.map(item => `
            <div class="compare-card row-between">
              <div style="min-width:0;overflow-wrap:anywhere"><b>${esc(item.label || item.project_name || item.item_path)}</b>
                <div class="small muted">${esc(item.scope)} · ${esc(item.item_path || item.project_name || '')}</div>
                <div class="small muted">${esc(item.reason || '')}</div>
              </div>
              <button class="btn small" data-restore="${esc(item.identity_id)}" data-scope="${esc(item.scope)}">Вернуть</button>
            </div>`).join('') || '<div class="empty">Исключённых объектов нет.</div>'}
        </div>`;
      box.querySelectorAll('[data-restore]').forEach(btn => btn.addEventListener('click', async () => {
        const scope = btn.dataset.scope;
        const identity = btn.dataset.restore;
        const project = (identityData?.projects || []).find(p => p.project_id === identity);
        let payload;
        if (scope === 'project') payload = project;
        else payload = (identityData?.projects || []).flatMap(p => (p.files || []).map(f => ({...f, project_name:p.name}))).find(f => f.file_id === identity);
        if (!payload) {
          // Reconstruct the exact item from the persisted exclusion row.
          const row = items.find(x => x.identity_id === identity);
          if (!row) return;
          payload = {project_name:row.project_name, name:row.project_name, rel_path:row.item_path,
                     project_id:identity, file_id:identity};
        }
        btn.disabled = true;
        try { await setDecision(scan, payload, scope, false); } catch(e) { toast(e.message, 'bad'); btn.disabled = false; }
      }));
    } catch (err) { box.innerHTML = '<div class="panel"><div class="empty">' + esc(err.message) + '</div></div>'; }
  }

  function renderCompare(root, scan) {
    const box = root.querySelector('#pi-content');
    const zips = (scan.files || []).filter(f => f.kind === 'archive' && String(f.rel_path || '').toLowerCase().endsWith('.zip'));
    const options = zips.map(f => '<option value="' + esc(f.rel_path) + '">' + esc(f.rel_path) + '</option>').join('');
    box.innerHTML = `
      <div class="panel">
        <h2>Сравнение версий ZIP</h2>
        <div class="small muted" style="margin-bottom:12px">Архивы читаются в памяти, не распаковываются на диск, код не запускается.</div>
        <div class="field"><label for="pi-old">Исходная версия</label><select id="pi-old" class="input">${options}</select></div>
        <div class="field"><label for="pi-new">Сравниваемая версия</label><select id="pi-new" class="input">${options}</select></div>
        <div class="row" style="margin-top:10px"><button class="btn primary" id="pi-compare" ${zips.length < 2 ? 'disabled' : ''}>Сравнить версии</button><span class="small muted">${zips.length} ZIP-архивов</span></div>
        ${zips.length < 2 ? '<div class="small" style="color:var(--warn);margin-top:8px">Для сравнения нужны минимум два ZIP-архива в SOURCE.</div>' : ''}
      </div>
      <div id="pi-result"></div>`;
    const compareButton = box.querySelector('#pi-compare');
    if (!compareButton) return;
    compareButton.addEventListener('click', async () => {
      const oldPath = box.querySelector('#pi-old').value;
      const newPath = box.querySelector('#pi-new').value;
      const resultBox = box.querySelector('#pi-result');
      if (!oldPath || !newPath || oldPath === newPath) { toast('Выберите две разные версии.', 'bad'); return; }
      compareButton.disabled = true;
      compareButton.textContent = 'Сравнение…';
      resultBox.innerHTML = '<div class="panel"><div class="empty">Сравниваю архивы…</div></div>';
      try {
        const data = await api('/api/intelligence/compare', {method:'POST', body:{
          scan_id: scan.scan_id, old_path: oldPath, new_path: newPath
        }});
        const d = data.diff, c = d.counts || {};
        resultBox.innerHTML = `
          <div class="panel">
            <h2>Результат сравнения</h2><div class="small muted">${esc(data.from_file)} → ${esc(data.to_file)}</div>
            <div class="stats-grid" style="margin-top:12px">
              ${statCard(c.added || 0, 'Добавлено', 'green')}
              ${statCard(c.removed || 0, 'Удалено', 'red')}
              ${statCard(c.changed || 0, 'Изменено', 'blue')}
              ${statCard(c.unchanged || 0, 'Без изменений')}
            </div>
            <div class="small muted" style="margin:10px 0">${esc(d.method || '')}</div>
            <h3>Новые файлы</h3><div class="small">${(d.added || []).map(x => '<div><code>+ ' + esc(x) + '</code></div>').join('') || 'Нет'}</div>
            <h3>Удалённые файлы</h3><div class="small">${(d.removed || []).map(x => '<div><code>- ' + esc(x) + '</code></div>').join('') || 'Нет'}</div>
            <h3>Изменённые файлы</h3>
            ${(d.changed || []).map(item => `
              <details class="compare-card" open><summary><b>${esc(item.path)}</b> <span class="tag">${esc(item.change_kind || 'changed')}</span></summary>
                ${item.python_symbols && item.python_symbols.available ? '<div class="small muted">Python AST: функций +' + item.python_symbols.functions.added.length + ' / −' + item.python_symbols.functions.removed.length + '; классов +' + item.python_symbols.classes.added.length + ' / −' + item.python_symbols.classes.removed.length + '</div>' : ''}
                ${item.diff_available ? '<pre style="white-space:pre-wrap;overflow:auto;max-height:360px;font-size:12px">' + esc((item.diff || []).join('\n')) + '</pre>' : '<div class="small muted">Текстовый diff недоступен: бинарный или большой файл.</div>'}
              </details>`).join('') || '<div class="empty">Изменённых файлов нет.</div>'}
            <div class="small muted" style="margin-top:12px">Структурные признаки не доказывают изменение поведения. Переименования требуют ручного подтверждения.</div>
          </div>`;
        toast('Сравнение завершено', 'ok');
      } catch (err) { resultBox.innerHTML = '<div class="panel"><div class="empty">' + esc(err.message) + '</div></div>'; }
      finally { compareButton.disabled = false; compareButton.textContent = 'Сравнить версии'; }
    });
  }
})();
