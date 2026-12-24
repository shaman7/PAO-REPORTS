/* PAO core: состояние, API, форматирование, навигация, опрос прогресса */
const PAO = {
  state: {
    view: 'dashboard', scan: null, job: null, running: false, settings: null,
    filters: { q: '', project: '', kind: '', needs_review: '', page: 1 },
    projectView: null, reportsTab: 'reports', selectedProject: '', selectedVersion: '',
    lastJobStatus: null, loadedView: null,
  },
  titles: {
    dashboard: ['Dashboard', 'Обзор последнего сканирования и быстрые действия'],
    files: ['Все файлы', 'Полный перечень файлов с SHA-256, проектом и версиями'],
    projects: ['Проекты', 'Карточки обнаруженных проектов и их состав'],
    versions: ['Версии', 'История версий и сравнение состава архивов'],
    duplicates: ['Дубликаты', 'Точные дубликаты и вероятно похожие версии (ничего не удаляется)'],
    unknown: ['Неизвестные файлы', 'Файлы категории UNKNOWN — назначьте проект вручную'],
    reports: ['Отчёты', 'MASTER_REPORT, CSV, INCOMING и GitHub Export Planner'],
    settings: ['Настройки', 'Параметры, история сканирований и сведения о хранилище'],
  },
};

async function api(path, options = {}) {
  const opts = { headers: { 'Content-Type': 'application/json' }, ...options };
  if (opts.body && typeof opts.body !== 'string') opts.body = JSON.stringify(opts.body);
  let response;
  try {
    response = await fetch(path, opts);
  } catch (err) {
    throw new Error('Сервер PAO недоступен. Проверьте, что окно запуска открыто.');
  }
  const contentType = response.headers.get('content-type') || '';
  const data = contentType.includes('application/json') ? await response.json() : await response.text();
  if (!response.ok) {
    const detail = data && data.detail ? data.detail : (typeof data === 'string' ? data : 'Ошибка запроса');
    throw new Error(Array.isArray(detail) ? detail.map(d => d.msg || JSON.stringify(d)).join('; ') : String(detail));
  }
  return data;
}

function esc(value) {
  return String(value === null || value === undefined ? '' : value)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
function fmtSize(bytes) {
  const n = Number(bytes || 0);
  if (n < 1024) return n + ' Б';
  const units = ['КБ', 'МБ', 'ГБ', 'ТБ'];
  let v = n / 1024, i = 0;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
  return v.toFixed(v >= 100 ? 0 : 1) + ' ' + units[i];
}
function fmtDate(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return String(iso);
  return d.toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}
function fmtPercent(x) { return Math.round(Number(x || 0) * 100) + '%'; }
function shortSha(sha) { return sha ? String(sha).slice(0, 16) + '…' : '—'; }
function kindLabel(kind) {
  return ({ archive: 'архив', html: 'HTML', image: 'изображение', text: 'текст', document: 'документ', other: 'другой', code: 'код', config: 'конфигурация', data: 'данные' })[kind] || kind || '—';
}
function toast(message, type = '') {
  const el = document.createElement('div');
  el.className = 'toast ' + type;
  el.textContent = message;
  document.getElementById('toast-root').appendChild(el);
  setTimeout(() => el.remove(), type === 'bad' ? 7000 : 4200);
}
function qs(sel, root = document) { return root.querySelector(sel); }
function qsa(sel, root = document) { return Array.from(root.querySelectorAll(sel)); }

function openModal(title, bodyHtml, footHtml = '') {
  const root = document.getElementById('modal-root');
  root.innerHTML = `<div class="modal-back"><div class="modal"><div class="modal-head"><b>${esc(title)}</b><button class="btn small ghost" data-close-modal>✕</button></div>`
    + `<div class="modal-body">${bodyHtml}</div><div class="modal-foot">${footHtml}</div></div></div>`;
  qsa('[data-close-modal]', root).forEach(b => b.addEventListener('click', closeModal));
  root.querySelector('.modal-back').addEventListener('click', (e) => { if (e.target.classList.contains('modal-back')) closeModal(); });
}
function closeModal() { document.getElementById('modal-root').innerHTML = ''; }

function renderSidebarBadges() {
  const counts = (PAO.state.scan && PAO.state.scan.counts) || {};
  const set = (id, v) => { const el = document.getElementById(id); if (el) { el.textContent = v; el.style.display = Number(v) ? '' : 'none'; } };
  set('badge-files', counts.files || 0); set('badge-projects', counts.projects || 0);
  set('badge-versions', counts.versions || 0); set('badge-duplicates', counts.duplicates || 0);
  set('badge-unknown', counts.unknown || 0);
}

function showView(view, opts = {}) {
  PAO.state.view = view;
  const [title, sub] = PAO.titles[view] || ['PAO', ''];
  document.getElementById('view-title').textContent = title;
  document.getElementById('view-sub').textContent = sub;
  qsa('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.view === view));
  renderCurrent();
  if (opts.scroll !== false) window.scrollTo({ top: 0, behavior: 'smooth' });
}

function renderCurrent() {
  const root = document.getElementById('view-root');
  if (!root) return;
  const renderers = window.PAO_RENDERERS || {};
  const renderer = renderers[PAO.state.view];
  if (!renderer) { root.innerHTML = '<div class="empty">Раздел недоступен.</div>'; return; }
  try { renderer(root); } catch (err) { root.innerHTML = `<div class="empty">Ошибка отображения: ${esc(err.message)}</div>`; console.error(err); }
}

async function loadLatestScan() {
  try {
    PAO.state.scan = await api('/api/scan/latest');
    PAO.state.projectView = null;
    renderSidebarBadges();
    renderCurrent();
    return true;
  } catch (err) {
    if (!String(err.message).includes('Сначала выполните сканирование')) console.warn(err);
    PAO.state.scan = null;
    renderSidebarBadges();
    renderCurrent();
    return false;
  }
}
async function loadScanById(scanId) {
  try {
    PAO.state.scan = await api('/api/scan/' + encodeURIComponent(scanId));
    renderSidebarBadges(); renderCurrent(); toast('Загружен скан ' + scanId, 'ok');
  } catch (err) { toast(err.message, 'bad'); }
}

function updateConnection(ok, text) {
  const dot = document.getElementById('conn-dot'), label = document.getElementById('conn-text');
  if (dot) dot.className = 'dot' + (ok ? '' : ' off');
  if (label) label.textContent = text || (ok ? 'Сервер PAO работает' : 'Нет связи');
}

function setJobUI(job, running) {
  const wrap = document.getElementById('progress-wrap');
  const bar = document.getElementById('progress-bar');
  const fill = bar ? bar.querySelector('i') : null;
  const scanBtn = document.getElementById('scan-btn'), cancelBtn = document.getElementById('cancel-btn');
  if (scanBtn) scanBtn.disabled = !!running;
  if (cancelBtn) {
    cancelBtn.style.display = running ? '' : 'none';
    cancelBtn.disabled = !!(job && job.cancel_requested);
    cancelBtn.textContent = job && job.cancel_requested ? 'Останавливается…' : 'Остановить';
  }
  if (!wrap) return;
  if (running && job) {
    wrap.style.display = '';
    const phaseNames = { prepare: 'Подготовка', scan: 'Сканирование и SHA-256', analyze: 'Анализ файлов', versions: 'Версии и сравнение', duplicates: 'Поиск дубликатов', done: 'Готово' };
    document.getElementById('progress-phase').textContent = phaseNames[job.phase] || job.phase || 'Обработка';
    document.getElementById('progress-detail').textContent = (job.total ? `${job.processed} / ${job.total} (${job.percent || 0}%)` : (job.message || ''));
    document.getElementById('progress-current').textContent = job.current ? 'Текущий элемент: ' + job.current : (job.message || '');
    if (job.phase === 'prepare' && !job.total) { bar.classList.add('busy'); if (fill) { fill.style.width = ''; fill.classList.add('indeterminate'); } }
    else { bar.classList.remove('busy'); if (fill) { fill.classList.remove('indeterminate'); fill.style.width = (job.percent || 0) + '%'; } }
  } else if (job && job.status === 'failed') {
    wrap.style.display = '';
    bar.classList.remove('busy'); if (fill) { fill.classList.remove('indeterminate'); fill.style.width = '0'; }
    document.getElementById('progress-phase').textContent = 'Ошибка сканирования';
    document.getElementById('progress-detail').textContent = '';
    document.getElementById('progress-current').textContent = job.error || job.message || '';
  } else {
    wrap.style.display = 'none';
  }
}

async function pollState() {
  try {
    const st = await api('/api/progress');
    updateConnection(true, st.running ? 'Идёт сканирование…' : 'Сервер PAO работает');
    const dot = document.getElementById('conn-dot'); if (dot) dot.className = 'dot' + (st.running ? ' busy' : '');
    PAO.state.running = !!st.running; PAO.state.job = st.job;
    setJobUI(st.job, st.running);
    if (st.job && st.job.status !== PAO.state.lastJobStatus) {
      const prev = PAO.state.lastJobStatus;
      PAO.state.lastJobStatus = st.job.status;
      if (prev === 'running' && !st.running) {
        if (st.job.status === 'completed') { toast('Сканирование завершено', 'ok'); await loadLatestScan(); showView('dashboard', { scroll: false }); }
        else if (st.job.status === 'cancelled') { toast('Сканирование остановлено. Частичный результат сохранён.', 'ok'); await loadLatestScan(); showView('dashboard', { scroll: false }); }
        else if (st.job.status === 'failed') { toast('Ошибка сканирования: ' + (st.job.error || ''), 'bad'); await loadLatestScan(); }
      }
    }
  } catch (err) {
    updateConnection(false, 'Сервер PAO не отвечает');
  }
}

async function initApp() {
  try {
    const st = await api('/api/state');
    PAO.state.settings = st.settings;
    PAO.state.job = st.job; PAO.state.running = !!st.running; PAO.state.lastJobStatus = st.job ? st.job.status : null;
    if (st.latest_scan) {
      try { PAO.state.scan = await api('/api/scan/latest'); } catch (e) { /* нет результата */ }
    }
    const defaults = st.settings || {};
    if (defaults.default_source) document.getElementById('source-path').value = defaults.default_source;
    if (defaults.default_output) document.getElementById('output-path').value = defaults.default_output;
    const foot = document.getElementById('foot-data');
    if (foot && defaults.data_dir) foot.textContent = 'Данные: ' + defaults.data_dir;
    setJobUI(st.job, !!st.running);
    updateConnection(true, st.running ? 'Идёт сканирование…' : 'Сервер PAO работает');
  } catch (err) {
    updateConnection(false, 'Сервер PAO не отвечает');
  }
  qsa('.nav-btn').forEach(btn => btn.addEventListener('click', () => showView(btn.dataset.view)));
  renderSidebarBadges();
  renderCurrent();
  pollState();
  setInterval(pollState, 800);
}

document.addEventListener('DOMContentLoaded', initApp);
