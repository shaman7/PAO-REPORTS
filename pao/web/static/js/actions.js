/* PAO actions: выбор папок, запуск и остановка сканирования */

function openFolderPicker(targetId) {
  const target = document.getElementById(targetId);
  const initial = target && target.value && target.value.trim() ? target.value.trim() : '';
  openModal('Выбор папки', `
    <div class="row" style="margin-bottom:8px"><input id="fs-path" class="input grow" value="" placeholder="/путь/к/папке"><button class="btn small" id="fs-go">Перейти</button><button class="btn small" id="fs-up">↑ Наверх</button></div>
    <div id="fs-drives" class="row" style="margin-bottom:6px"></div>
    <div id="fs-list" style="max-height:46vh;overflow:auto"><div class="empty">Загрузка…</div></div>
    <div class="small muted" style="margin-top:8px">Отображаются только папки. Скрытые папки (начинающиеся с точки) скрыты.</div>
  `, '<button class="btn" data-close-modal>Отмена</button><button class="btn primary" id="fs-choose">Выбрать эту папку</button>');
  let currentPath = '', parentPath = '';
  const pathInput = qs('#fs-path'), list = qs('#fs-list'), drivesBox = qs('#fs-drives');

  async function load(path) {
    list.innerHTML = '<div class="empty">Загрузка…</div>';
    try {
      const data = await api('/api/fs/list?path=' + encodeURIComponent(path || ''));
      currentPath = data.path; parentPath = data.parent || '';
      pathInput.value = currentPath;
      drivesBox.innerHTML = (data.drives || []).length ? `<span class="small muted">Диски:</span>` + data.drives.map(d => `<button class="btn small" data-drive="${esc(d)}">${esc(d)}</button>`).join('') + `<button class="btn small" data-drive="${esc(data.home)}">Домой</button>` : '';
      drivesBox.querySelectorAll('[data-drive]').forEach(b => b.addEventListener('click', () => load(b.dataset.drive)));
      const items = data.directories || [];
      list.innerHTML = items.length ? items.map(d => `<div class="fs-item" data-dir="${esc(d.path)}"><span>📁 ${esc(d.name)}</span><span class="muted">›</span></div>`).join('') : '<div class="empty">Вложенных папок нет. Можно выбрать текущую папку.</div>';
      list.querySelectorAll('[data-dir]').forEach(el => el.addEventListener('click', () => load(el.dataset.dir)));
    } catch (err) {
      list.innerHTML = `<div class="empty">${esc(err.message)}</div>`;
    }
  }
  qs('#fs-go').addEventListener('click', () => load(pathInput.value.trim()));
  pathInput.addEventListener('keydown', e => { if (e.key === 'Enter') load(pathInput.value.trim()); });
  qs('#fs-up').addEventListener('click', () => { if (parentPath) load(parentPath); else toast('Выше нет папки'); });
  qs('#fs-choose').addEventListener('click', () => {
    if (!currentPath) { toast('Папка не выбрана', 'bad'); return; }
    if (target) target.value = currentPath;
    closeModal();
  });
  load(initial);
}

function bindScanControls() {
  const source = document.getElementById('source-path'), output = document.getElementById('output-path');
  const browseSource = document.getElementById('browse-source'), browseOutput = document.getElementById('browse-output');
  const scanBtn = document.getElementById('scan-btn'), cancelBtn = document.getElementById('cancel-btn');
  if (browseSource) browseSource.addEventListener('click', () => openFolderPicker('source-path'));
  if (browseOutput) browseOutput.addEventListener('click', () => openFolderPicker('output-path'));
  [source, output].forEach(el => el && el.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.isComposing) scanBtn && scanBtn.click(); }));
  if (scanBtn) scanBtn.addEventListener('click', async () => {
    const src = (source.value || '').trim(), out = (output.value || '').trim();
    if (!src || !out) { toast('Укажите папки SOURCE и OUTPUT.', 'bad'); return; }
    scanBtn.disabled = true;
    try {
      const res = await api('/api/scan', { method: 'POST', body: { source: src, output: out, remember: document.getElementById('remember-paths').checked } });
      PAO.state.lastJobStatus = 'running';
      toast(res.message || 'Сканирование запущено');
      await pollState();
    } catch (err) {
      scanBtn.disabled = false;
      toast(err.message, 'bad');
      const wrap = document.getElementById('progress-wrap');
      if (wrap) { wrap.style.display = ''; document.getElementById('progress-phase').textContent = 'Ошибка запуска'; document.getElementById('progress-detail').textContent = ''; document.getElementById('progress-current').textContent = err.message; }
    }
  });
  if (cancelBtn) cancelBtn.addEventListener('click', async () => {
    try { const res = await api('/api/scan/cancel', { method: 'POST', body: {} }); toast(res.message || 'Остановка запрошена'); await pollState(); } catch (err) { toast(err.message, 'bad'); }
  });
}

document.addEventListener('DOMContentLoaded', bindScanControls);
