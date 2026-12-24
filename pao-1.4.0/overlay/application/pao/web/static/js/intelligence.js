/* PAO 1.4.0 — Project Intelligence UI */
(() => {
  const nav = document.querySelector('.sidebar');
  if (nav && !document.querySelector('[data-view="intelligence"]')) {
    const button = document.createElement('button');
    button.className = 'nav-btn';
    button.dataset.view = 'intelligence';
    button.innerHTML = '<span>🧠</span> Анализ версий';
    const foot = nav.querySelector('.sidebar-foot');
    nav.insertBefore(button, foot || null);
    button.addEventListener('click', () => showView('intelligence'));
  }
  if (window.PAO && PAO.titles) {
    PAO.titles.intelligence = ['Project Intelligence', 'Сравнение версий, структура изменений и идентификаторы проектов'];
  }

  window.PAO_RENDERERS = window.PAO_RENDERERS || {};
  window.PAO_RENDERERS.intelligence = function (root) {
    const scan = PAO.state.scan;
    if (!scan) {
      root.innerHTML = '<div class="panel"><div class="empty">Сначала выполните сканирование SOURCE.</div></div>';
      return;
    }
    const zips = (scan.files || []).filter(f => f.kind === 'archive' && String(f.rel_path || '').toLowerCase().endsWith('.zip'));
    const options = zips.map(f => '<option value="' + esc(f.rel_path) + '">' + esc(f.rel_path) + '</option>').join('');
    root.innerHTML = `
      <div class="panel">
        <div class="row-between"><h2>Project Intelligence 1.4.0</h2><span class="tag blue">локальный анализ</span></div>
        <div class="small muted" style="margin-bottom:12px">Сравнение двух ZIP из текущего SOURCE. Архивы читаются в памяти, не распаковываются на диск, а код не запускается.</div>
        <div class="field"><label for="pi-old">Исходная версия</label><select id="pi-old" class="input">${options}</select></div>
        <div class="field"><label for="pi-new">Сравниваемая версия</label><select id="pi-new" class="input">${options}</select></div>
        <div class="row" style="margin-top:10px"><button class="btn primary" id="pi-compare" ${zips.length < 2 ? 'disabled' : ''}>Сравнить версии</button><span class="small muted">${zips.length} ZIP-архивов в скане</span></div>
        ${zips.length < 2 ? '<div class="small" style="color:var(--warn);margin-top:8px">Для сравнения нужны минимум два ZIP-архива в SOURCE.</div>' : ''}
      </div>
      <div class="panel">
        <div class="row-between"><h2>Идентичность проектов</h2><button class="btn small" id="pi-identities">Обновить</button></div>
        <div id="pi-projects" class="small muted">Загрузка идентификаторов…</div>
      </div>
      <div id="pi-result"></div>
    `;
    const identitiesBox = root.querySelector('#pi-projects');
    const loadIdentities = async () => {
      identitiesBox.textContent = 'Загрузка…';
      try {
        const data = await api('/api/intelligence/projects?scan_id=' + encodeURIComponent(scan.scan_id));
        identitiesBox.innerHTML = (data.projects || []).map(p => `
          <div class="compare-card">
            <div class="row-between"><b>${esc(p.name)}</b><span class="tag">${Number(p.file_count || 0)} файлов</span></div>
            <div class="small muted">Project ID: <code>${esc(p.identity.project_id)}</code></div>
            <div class="small muted">Source ID: <code>${esc(p.identity.source_id)}</code></div>
          </div>`).join('') || '<div class="empty">Проектов нет.</div>';
      } catch (err) { identitiesBox.textContent = err.message; }
    };
    root.querySelector('#pi-identities').addEventListener('click', loadIdentities);
    loadIdentities();

    const compareButton = root.querySelector('#pi-compare');
    if (compareButton) compareButton.addEventListener('click', async () => {
      const oldPath = root.querySelector('#pi-old').value;
      const newPath = root.querySelector('#pi-new').value;
      const resultBox = root.querySelector('#pi-result');
      if (!oldPath || !newPath || oldPath === newPath) { toast('Выберите две разные версии.', 'bad'); return; }
      compareButton.disabled = true;
      compareButton.textContent = 'Сравнение…';
      resultBox.innerHTML = '<div class="panel"><div class="empty">Сравниваю содержимое архивов…</div></div>';
      try {
        const data = await api('/api/intelligence/compare', {method:'POST', body:{
          scan_id: scan.scan_id, old_path: oldPath, new_path: newPath
        }});
        const d = data.diff, c = d.counts || {};
        resultBox.innerHTML = `
          <div class="panel">
            <h2>Результат сравнения</h2>
            <div class="small muted">${esc(data.from_file)} → ${esc(data.to_file)}</div>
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
              <details class="compare-card" open>
                <summary><b>${esc(item.path)}</b> <span class="tag">${esc(item.change_kind || 'changed')}</span></summary>
                ${item.python_symbols && item.python_symbols.available ? '<div class="small muted">Python AST: функций +' + item.python_symbols.functions.added.length + ' / −' + item.python_symbols.functions.removed.length + '; классов +' + item.python_symbols.classes.added.length + ' / −' + item.python_symbols.classes.removed.length + '</div>' : ''}
                ${item.diff_available ? '<pre style="white-space:pre-wrap;overflow:auto;max-height:360px;font-size:12px">' + esc((item.diff || []).join('\n')) + '</pre>' : '<div class="small muted">Текстовый diff недоступен: бинарный или большой файл.</div>'}
              </details>`).join('') || '<div class="empty">Изменённых файлов нет.</div>'}
            <div class="small muted" style="margin-top:12px">Структурные признаки не доказывают изменение поведения программы. Переименования требуют ручного подтверждения.</div>
          </div>`;
        toast('Сравнение завершено', 'ok');
      } catch (err) {
        resultBox.innerHTML = '<div class="panel"><div class="empty">' + esc(err.message) + '</div></div>';
      } finally {
        compareButton.disabled = false;
        compareButton.textContent = 'Сравнить версии';
      }
    });
  };
})();
