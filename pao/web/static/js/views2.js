/* PAO views: Версии, Дубликаты, Неизвестные, Отчёты, Настройки */
window.PAO_RENDERERS = window.PAO_RENDERERS || {};

window.PAO_RENDERERS.versions = function (root) {
  const scan = PAO.state.scan;
  if (!scan) { root.innerHTML = '<div class="panel"><div class="empty">Нет данных. Выполните сканирование.</div></div>'; return; }
  const versions = scan.versions || [];
  const comparisons = scan.comparisons || [];
  const byProject = {};
  versions.forEach(v => { (byProject[v.project || 'UNKNOWN'] = byProject[v.project || 'UNKNOWN'] || []).push(v); });
  const projectBlocks = Object.keys(byProject).sort().map(p => `<div class="panel" style="margin-bottom:12px;background:var(--panel2)">
      <div class="row-between"><h3 style="margin:0">${esc(p)}</h3><span class="tag accent">${byProject[p].length} записей</span></div>
      <div class="table-wrap" style="margin-top:8px"><table><thead><tr><th>Версия</th><th>Файл</th><th>Источник</th><th>Признак</th></tr></thead><tbody>
      ${byProject[p].map(v => `<tr><td><span class="tag accent">${esc(v.version)}</span></td><td style="word-break:break-all">${esc(v.name || v.rel_path || '')}<div class="small muted">${esc(v.rel_path || '')}</div></td><td>${esc(v.source || '—')}</td><td class="small muted">${esc(v.evidence || '')}</td></tr>`).join('')}
      </tbody></table></div></div>`).join('');
  root.innerHTML = `
    <div class="panel"><h2>История версий (${versions.length})</h2>
      <div class="small muted" style="margin-bottom:10px">Номер версии извлекается из имён ZIP, VERSION, CHANGELOG, README, конфигураций и явных указаний в коде. Наибольшая версия не считается автоматически лучшей — сравните состав ниже.</div>
      ${projectBlocks || '<div class="empty">Версии не найдены.</div>'}
    </div>
    <div class="panel"><h2>Сравнение составов архивов (${comparisons.length})</h2>
      ${comparisons.length ? comparisons.map((c, i) => `<div class="compare-card">
        <div class="row-between"><h4>${esc(c.project || 'UNKNOWN')}: ${esc(c.a_name || c.a || 'архив A')} ↔ ${esc(c.b_name || c.b || 'архив B')}</h4><span class="tag">${esc(c.method || c.mode || 'сравнение по составу')}</span></div>
        ${c.a_version || c.b_version ? `<div class="small muted">Версии: ${esc(c.a_version || '—')} → ${esc(c.b_version || '—')}</div>` : ''}
        <div class="row" style="margin:8px 0"><span class="tag ok">совпадают: ${(c.same || []).length}</span><span class="tag blue">новые: ${(c.added || c.only_b || []).length}</span><span class="tag bad">удалены: ${(c.removed || c.only_a || []).length}</span><span class="tag warn">изменены: ${(c.changed || []).length}</span></div>
        ${c.note ? `<div class="small muted">${esc(c.note)}</div>` : ''}
        <details style="margin-top:6px"><summary class="small" style="cursor:pointer">Показать различия</summary>
          <div class="small" style="margin-top:6px">
            ${(c.added || c.only_b || []).length ? `<div><b style="color:var(--blue)">Новые (${(c.added || c.only_b).length}):</b> ${esc((c.added || c.only_b).slice(0, 80).join(', '))}</div>` : ''}
            ${(c.removed || c.only_a || []).length ? `<div><b style="color:var(--bad)">Удалённые (${(c.removed || c.only_a).length}):</b> ${esc((c.removed || c.only_a).slice(0, 80).join(', '))}</div>` : ''}
            ${(c.changed || []).length ? `<div><b style="color:var(--warn)">Изменённые (${(c.changed || []).length}):</b> ${esc(c.changed.slice(0, 80).map(x => typeof x === 'string' ? x : (x.name || x.rel_path || JSON.stringify(x))).join(', '))}</div>` : ''}
            ${(c.same || []).length ? `<div><b style="color:var(--ok)">Совпадающие:</b> ${esc((c.same || []).slice(0, 80).map(x => typeof x === 'string' ? x : (x.name || x.rel_path || JSON.stringify(x))).join(', '))}</div>` : ''}
          </div>
        </details>
      </div>`).join('') : '<div class="empty">Пар для сравнения не найдено (нужно минимум два ZIP одного проекта).</div>'}
    </div>`;
};

window.PAO_RENDERERS.duplicates = function (root) {
  const scan = PAO.state.scan;
  if (!scan) { root.innerHTML = '<div class="panel"><div class="empty">Нет данных. Выполните сканирование.</div></div>'; return; }
  const groups = scan.duplicates || [];
  const exactGroups = groups.filter(g => ['exact', 'exact_zip'].includes(g.kind));
  const similarGroups = groups.filter(g => !['exact', 'exact_zip'].includes(g.kind));
  const exactFiles = exactGroups.reduce((n, g) => n + (g.files || []).length, 0);
  const moved = exactGroups.reduce((n, g) => n + (g.files || []).filter(f => f.action_status === 'moved').length, 0);
  const bytesMoved = exactGroups.reduce((n, g) => n + (g.files || []).filter(f => f.action_status === 'moved').reduce((s, f) => s + Number(f.size || 0), 0), 0);
  root.innerHTML = `<div class="panel">
    <h2>Управление дубликатами</h2>
    <div class="small muted" style="margin-bottom:12px">Действия доступны только для точных совпадений SHA-256. Сначала выберите оригинал, затем отметьте копии для перемещения или удаления. Похожие файлы и архивы можно только просматривать — их содержимое отличается.</div>
    <div class="stats-grid" style="margin-bottom:14px">
      <div class="stat-card"><div class="num">${exactGroups.length}</div><div class="lbl">Групп точных дублей</div></div>
      <div class="stat-card"><div class="num">${Math.max(0, exactFiles - exactGroups.length)}</div><div class="lbl">Лишних экземпляров</div></div>
      <div class="stat-card"><div class="num">${moved}</div><div class="lbl">В папке «Дубли»</div></div>
      <div class="stat-card"><div class="num">${fmtSize(bytesMoved)}</div><div class="lbl">Перемещено</div></div>
    </div>
    ${exactGroups.length ? exactGroups.map((g, i) => {
      const files = g.files || [];
      const active = files.filter(f => !['moved', 'deleted'].includes(f.action_status));
      const defaultKeep = active[0] || files[0];
      const canAct = active.length > 1;
      return `<section class="dup-card" data-dup-group="${esc(g.id)}" style="margin-bottom:12px">
        <div class="row-between"><h4>Группа ${esc(g.id || 'dup-' + (i + 1))} <span class="tag ok">${g.kind === 'exact_zip' ? 'одинаковые ZIP' : 'точные копии'}</span></h4><span class="small muted">${files.length} файла · SHA-256 ${esc(String(g.sha256 || '').slice(0, 16))}…</span></div>
        <div class="small muted" style="margin:6px 0 10px">${esc(g.reason || 'Контрольные суммы совпадают полностью.')}</div>
        <div class="table-wrap"><table><thead><tr><th>Оставить</th><th>Файл</th><th>Размер</th><th>Статус</th><th>Действие</th></tr></thead><tbody>
          ${files.map((f, j) => {
            const status = f.action_status;
            const isAvailable = !['moved', 'deleted'].includes(status);
            const keep = f.id === (defaultKeep && defaultKeep.id);
            const statusHtml = status === 'moved' ? '<span class="tag warn">в папке «Дубли»</span>' : status === 'deleted' ? '<span class="tag bad">удалён</span>' : status === 'restored' ? '<span class="tag">восстановлен</span>' : '<span class="tag">на месте</span>';
            return `<tr>
              <td>${isAvailable ? `<input type="radio" name="keep-${esc(g.id)}" value="${esc(f.id)}" ${keep ? 'checked' : ''} aria-label="Оставить оригиналом">` : '—'}</td>
              <td style="min-width:220px"><b>${esc(f.name || f.rel_path)}</b><div class="small muted" style="word-break:break-all">${esc(f.rel_path || '')}</div><div class="small muted">${esc(f.project || '')}</div></td>
              <td>${fmtSize(f.size)}</td><td>${statusHtml}</td>
              <td>${status === 'moved' ? `<button class="btn small" data-restore-duplicate="${esc(f.id)}">Восстановить</button>` : status === 'deleted' ? '<span class="small muted">Безвозвратно</span>' : (isAvailable ? `<label class="small"><input type="checkbox" data-duplicate-select="${esc(f.id)}" ${keep ? '' : 'checked'} ${keep ? 'disabled' : ''} data-was-keep="${keep ? 'true' : 'false'}"> Дубликат</label>` : '—')}</td>
            </tr>`;
          }).join('')}
        </tbody></table></div>
        <div class="row" style="margin-top:10px;gap:8px;flex-wrap:wrap">
          <button class="btn primary" data-duplicate-action="move" ${canAct ? '' : 'disabled'}>Переместить выбранные в «Дубли»</button>
          <button class="btn danger" data-duplicate-action="delete" ${canAct ? '' : 'disabled'}>Удалить выбранные…</button>
        </div>
        <div class="small muted" style="margin-top:7px">Оригинал остаётся в SOURCE. Перемещённые файлы хранятся в OUTPUT/Дубли/${esc(scan.scan_id || '')}/ и доступны для восстановления.</div>
      </section>`;
    }).join('') : '<div class="empty">Точных дубликатов с подтверждённым SHA-256 не обнаружено.</div>'}
    ${similarGroups.length ? `<h3 style="margin-top:18px">Похожие файлы — без удаления (${similarGroups.length})</h3>${similarGroups.map((g, i) => {
      const kindLbl = { similar_archive: 'похожие архивы', similar_text: 'похожий текст', similar_name: 'похожие имена' }[g.kind] || g.kind || 'сходство';
      return `<div class="dup-card" style="margin-bottom:8px"><div class="row-between"><h4>${esc(kindLbl)}</h4><span class="tag warn">требуется проверка</span></div><div class="small muted">${esc(g.reason || '')}</div><ul>${(g.files || []).map(f => `<li>${esc(f.name || f.rel_path)} <span class="small muted">· ${esc(f.rel_path || '')} · ${fmtSize(f.size)}</span></li>`).join('')}</ul></div>`;
    }).join('')}` : ''}
    ${!groups.length ? '<div class="empty">Дубликатов не обнаружено.</div>' : ''}
  </div>`;

  root.querySelectorAll('[data-dup-group]').forEach(card => {
    card.querySelectorAll(`input[name="keep-${CSS.escape(card.dataset.dupGroup)}"]`).forEach(radio => radio.addEventListener('change', () => {
      card.querySelectorAll('[data-duplicate-select]').forEach(check => {
        const isKeep = check.dataset.duplicateSelect === radio.value;
        check.disabled = isKeep;
        if (isKeep) check.checked = false;
        else if (check.dataset.wasKeep === 'true') check.checked = true;
        check.dataset.wasKeep = isKeep ? 'true' : 'false';
      });
    }));
  });
  root.querySelectorAll('[data-duplicate-action]').forEach(button => button.addEventListener('click', () => {
    const card = button.closest('[data-dup-group]');
    const groupId = card.dataset.dupGroup;
    const keep = card.querySelector(`input[name="keep-${CSS.escape(groupId)}"]:checked`);
    const selected = Array.from(card.querySelectorAll('[data-duplicate-select]:checked')).map(el => el.dataset.duplicateSelect);
    const action = button.dataset.duplicateAction;
    if (!keep) { toast('Выберите файл, который нужно оставить оригиналом.', 'bad'); return; }
    if (!selected.length) { toast('Отметьте хотя бы один дубликат.', 'bad'); return; }
    const title = action === 'move' ? 'Переместить дубликаты?' : 'Безвозвратно удалить дубликаты?';
    const warning = action === 'move'
      ? 'Выбранные файлы будут перенесены в OUTPUT/Дубли. Контрольная сумма будет проверена до удаления исходной копии. Их можно будет восстановить.'
      : '<b>Это действие нельзя отменить.</b> Выбранные файлы будут удалены из SOURCE после повторной проверки SHA-256. Сначала убедитесь, что выбран правильный оригинал.';
    openModal(title, `<p>${warning}</p><p class="small muted">Оставляемый оригинал: ${esc(keep.value)}<br>Выбрано копий: ${selected.length}</p>`, '<button class="btn" data-close-modal>Отмена</button><button class="btn ' + (action === 'delete' ? 'danger' : 'primary') + '" id="confirm-duplicate-action">' + (action === 'delete' ? 'Удалить безвозвратно' : 'Переместить') + '</button>');
    qs('#confirm-duplicate-action').addEventListener('click', async () => {
      const confirmButton = qs('#confirm-duplicate-action'); confirmButton.disabled = true;
      try {
        const result = await api('/api/duplicates/action', { method: 'POST', body: { scan_id: scan.scan_id, group_id: groupId, keep_file_id: keep.value, file_ids: selected, action, confirmed: true } });
        closeModal();
        await loadScanById(scan.scan_id);
        toast(`${action === 'move' ? 'Перемещено' : 'Удалено'} файлов: ${result.processed}; объём: ${fmtSize(result.bytes)}`, 'ok');
      } catch (e) { confirmButton.disabled = false; toast(e.message, 'bad'); }
    });
  }));
  root.querySelectorAll('[data-restore-duplicate]').forEach(button => button.addEventListener('click', () => {
    const fileId = button.dataset.restoreDuplicate;
    openModal('Восстановить файл?', '<p>Файл будет возвращён в исходную папку SOURCE. Если исходный путь уже занят или контрольная сумма не совпадает, восстановление будет остановлено без перезаписи.</p>', '<button class="btn" data-close-modal>Отмена</button><button class="btn primary" id="confirm-restore-duplicate">Восстановить</button>');
    qs('#confirm-restore-duplicate').addEventListener('click', async () => {
      try {
        await api('/api/duplicates/restore', { method: 'POST', body: { scan_id: scan.scan_id, file_id: fileId, confirmed: true } });
        closeModal(); await loadScanById(scan.scan_id); toast('Файл восстановлен', 'ok');
      } catch (e) { toast(e.message, 'bad'); }
    });
  }));
};

window.PAO_RENDERERS.unknown = function (root) {
  const scan = PAO.state.scan;
  if (!scan) { root.innerHTML = '<div class="panel"><div class="empty">Нет данных. Выполните сканирование.</div></div>'; return; }
  const files = (scan.files || []).filter(f => f.project === 'UNKNOWN');
  const known = (scan.projects || []).map(p => p.name).filter(n => n !== 'UNKNOWN');
  root.innerHTML = `<div class="panel">
    <div class="section-title"><b>Неизвестные файлы: ${files.length}</b><button class="btn small" id="unknown-report">Сформировать отчёт по UNKNOWN</button></div>
    <div class="small muted" style="margin-bottom:10px">Эти файлы не отнесены к известным проектам. Нажмите «Назначить», чтобы вручную указать проект — исправление сохраняется в БД и учитывается при повторных сканированиях и в отчётах.</div>
    <div class="table-wrap"><table><thead><tr><th>Файл</th><th>Тип</th><th>Размер</th><th>SHA-256</th><th>Подсказка классификатора</th><th></th></tr></thead><tbody>
    ${files.length ? files.map(f => `<tr>
      <td style="max-width:380px"><div style="word-break:break-all">${esc(f.name)}</div><div class="small muted" style="word-break:break-all">${esc(f.rel_path)}</div></td>
      <td><span class="tag">${esc(kindLabel(f.kind))}</span></td><td>${esc(fmtSize(f.size))}</td>
      <td><code>${esc(shortSha(f.sha256))}</code></td>
      <td class="small muted">${esc((f.evidence || []).slice(0, 2).join('; ') || f.error || '—')}</td>
      <td><button class="btn small" data-override="${esc(f.id)}" data-file="${esc(f.name)}">Назначить</button></td></tr>`).join('') : '<tr><td colspan="6"><div class="empty">Неизвестных файлов нет.</div></td></tr>'}
    </tbody></table></div>
  </div>`;
  bindOverrideButtons(root);
  qs('#unknown-report', root).addEventListener('click', () => makeProjectReport('UNKNOWN'));
};

window.PAO_RENDERERS.reports = function (root) {
  const scan = PAO.state.scan;
  if (!scan) { root.innerHTML = '<div class="panel"><div class="empty">Нет данных. Выполните сканирование.</div></div>'; return; }
  const tab = PAO.state.reportsTab || 'reports';
  const reports = scan.reports || {};
  const output = scan.output || '';
  let body = '';
  if (tab === 'reports') {
    const names = ['MASTER_REPORT.html', 'MASTER_REPORT.json', 'FILE_INVENTORY.csv', 'DUPLICATES.csv', 'PROJECTS.csv', 'VERSION_HISTORY.csv', 'SHA256SUMS.txt'];
    body = `<div class="panel"><div class="row-between" style="margin-bottom:10px"><h2 style="margin:0">Обязательные отчёты</h2><button class="btn small" id="regen-reports">Сформировать заново</button></div>
      <div class="table-wrap"><table><thead><tr><th>Файл</th><th>Назначение</th><th>Статус</th><th></th></tr></thead><tbody>
      ${names.map(n => {
        const desc = { 'MASTER_REPORT.html': 'Человеко-читаемый мастер-отчёт', 'MASTER_REPORT.json': 'Полные структурированные данные', 'FILE_INVENTORY.csv': 'Полный перечень файлов', 'DUPLICATES.csv': 'Группы дубликатов', 'PROJECTS.csv': 'Список проектов и состав', 'VERSION_HISTORY.csv': 'История версий', 'SHA256SUMS.txt': 'Контрольные суммы файлов' }[n];
        const exists = !!reports[n] || reports[n] === '';
        const sid = encodeURIComponent(scan.scan_id || '');
        return `<tr><td><b>${esc(n)}</b></td><td>${esc(desc)}</td><td>${exists ? '<span class="tag ok">готов</span>' : '<span class="tag warn">будет создан</span>'}</td><td>${n.endsWith('.html') || n.endsWith('.json') || n.endsWith('.csv') ? `<a class="btn small" target="_blank" rel="noopener" href="/api/reports/file/${encodeURIComponent(n)}?scan_id=${sid}">Открыть</a>` : `<a class="btn small" target="_blank" rel="noopener" href="/api/reports/file/${encodeURIComponent(n)}?scan_id=${sid}">Скачать</a>`}</td></tr>`;
      }).join('')}
      </tbody></table></div>
      <div class="small muted" style="margin-top:10px">Папка отчётов: <code>${esc(output)}/REPORTS</code></div>
      <div class="small muted" style="margin-top:4px">Отчёты по отдельным проектам сохраняются в <code>REPORTS/projects/PROJECT_&lt;ИМЯ&gt;_REPORT.html</code>.</div>
    </div>`;
  } else if (tab === 'incoming') {
    const inc = scan.incoming || {};
    const plan = inc.plan || inc.projects || [];
    body = `<div class="panel"><h2>Система INCOMING</h2>
      <div class="small muted" style="margin-bottom:10px">После подтверждения PAO создаёт <b>копии</b> файлов в <code>OUTPUT/INCOMING/&lt;ПРОЕКТ&gt;/</code> и <code>manifest.json</code>. Оригиналы не изменяются и не переименовываются, существующие файлы не перезаписываются (при конфликте — уникальное имя). Без подтверждения копирование не выполняется.</div>
      <div class="row" style="margin-bottom:10px"><span class="tag ${inc.created ? 'ok' : 'warn'}">${inc.created ? 'INCOMING создан' : 'предварительный план — копии ещё не созданы'}</span>${inc.confirmed ? '<span class="tag ok">подтверждено</span>' : ''}${inc.total_copied !== undefined ? `<span class="tag">скопировано: ${inc.total_copied}</span><span class="tag">уже было: ${inc.total_already_present ?? 0}</span><span class="tag bad">ошибок: ${inc.total_errors ?? 0}</span>` : ''}</div>
      ${(inc.notice) ? `<div class="small" style="color:var(--warn);margin-bottom:10px">${esc(inc.notice)}</div>` : ''}
      ${plan.length ? `<div class="table-wrap"><table><thead><tr><th>Проект</th><th>Файлов в плане</th><th>Архивов</th><th>Версии</th><th>Копии</th></tr></thead><tbody>${plan.map(p => `<tr><td><b>${esc(p.project || p.name)}</b></td><td>${Number(p.files ?? p.files_count ?? 0)}</td><td>${Number(p.archives ?? p.zips ?? 0)}</td><td>${(p.versions || []).map(v => `<span class="tag accent">${esc(v)}</span>`).join('') || '—'}</td><td>${inc.created ? '<span class="tag ok">скопировано: ' + Number(p.copied ?? 0) + ' · уже было: ' + Number(p.already_present ?? 0) + ' · ошибок: ' + Number(p.errors ?? 0) + '</span>' : '<span class="tag warn">ожидает подтверждения</span>'}</td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">План INCOMING пуст.</div>'}
      <div class="checkbox-row" style="margin-top:14px"><input type="checkbox" id="incoming-confirm"><div><b>Подтверждаю создание копий в INCOMING</b><div class="small muted">Будут скопированы файлы проектов в OUTPUT/INCOMING с manifest.json. Оригиналы в SOURCE и в OUTPUT не изменяются. Существующие файлы не перезаписываются. Повторный запуск безопасен: уже скопированные файлы не дублируются.</div></div></div>
      <div class="row" style="margin-top:10px"><button class="btn primary" id="incoming-btn" disabled>${inc.created ? 'Дополнить INCOMING' : 'Создать копии в INCOMING'}</button></div>
    </div>`;
  } else if (tab === 'github') {
    const names = (scan.projects || []).map(p => p.name).filter(n => n !== 'UNKNOWN');
    body = `<div class="panel"><h2>GitHub Export Planner <span class="tag warn">только план</span></h2>
      <div class="small muted" style="margin-bottom:10px">В v1.0 файлы <b>не отправляются</b> в GitHub. Планёр показывает, какие файлы будут добавлены, какие временные/служебные исключены, и формирует manifest и рекомендации для будущего GitHub Builder.</div>
      <div class="row" style="margin-bottom:12px"><select id="gh-project" style="max-width:260px"><option value="">Все проекты</option>${names.map(n => `<option value="${esc(n)}" ${n === PAO.state.selectedProject ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select><button class="btn" id="gh-build">Построить план</button><span class="small muted">Оставьте «Все проекты», чтобы увидеть планы по каждому.</span></div>
      <div id="gh-result"><div class="empty">Нажмите «Построить план».</div></div>
    </div>`;
  } else {
    body = `<div class="panel"><h2>Безопасность и рекомендации</h2>
      <ul class="small" style="margin:0 0 0 18px;line-height:1.8">
        <li>Передача файлов сторонним ИИ и облачная загрузка не выполняются.</li>
        <li>Автоматическое удаление и изменение оригиналов не выполняются.</li>
        <li>Код из ZIP-архивов не извлекается на диск и не запускается.</li>
        <li>Автоматическая отправка в GitHub отсутствует.</li>
        <li>Копирование в INCOMING — только после явного подтверждения, без перезаписи.</li>
        <li>Защита от Zip Slip, архивных бомб и чрезмерного количества файлов; ZIP анализируется потоково.</li>
        <li>Все операции записываются в <code>OUTPUT/LOGS/pao.log</code>.</li>
      </ul>
      ${(scan.recommendations && scan.recommendations.length) ? `<h3>Рекомендации по скану</h3><ul class="small" style="margin:0 0 0 18px;line-height:1.8">${scan.recommendations.map(r => `<li>${esc(r)}</li>`).join('')}</ul>` : ''}
      ${(scan.warnings || []).length ? `<h3>Предупреждения (${scan.warnings.length})</h3><div class="small muted">${scan.warnings.slice(0, 50).map(w => `<div>${esc(typeof w === 'string' ? w : JSON.stringify(w))}</div>`).join('')}</div>` : ''}
    </div>`;
  }
  root.innerHTML = `<div class="panel" style="padding:10px 12px"><div class="row">
    <button class="btn small ${tab === 'reports' ? 'primary' : ''}" data-rtab="reports">Отчёты</button>
    <button class="btn small ${tab === 'incoming' ? 'primary' : ''}" data-rtab="incoming">INCOMING</button>
    <button class="btn small ${tab === 'github' ? 'primary' : ''}" data-rtab="github">GitHub Export Planner</button>
    <button class="btn small ${tab === 'safety' ? 'primary' : ''}" data-rtab="safety">Безопасность</button>
  </div></div>` + body;
  root.querySelectorAll('[data-rtab]').forEach(b => b.addEventListener('click', () => { PAO.state.reportsTab = b.dataset.rtab; renderCurrent(); }));
  const regen = qs('#regen-reports', root);
  if (regen) regen.addEventListener('click', async () => { try { toast('Формирую отчёты…'); await api('/api/reports/regenerate', { method: 'POST', body: { scan_id: scan.scan_id } }); await loadLatestScan(); toast('Отчёты сформированы заново', 'ok'); } catch (e) { toast(e.message, 'bad'); } });
  const cb = qs('#incoming-confirm', root), ib = qs('#incoming-btn', root);
  if (cb && ib) {
    cb.addEventListener('change', () => { ib.disabled = !cb.checked; });
    ib.addEventListener('click', async () => {
      if (!cb.checked) return;
      ib.disabled = true; ib.textContent = 'Копирование…';
      try {
        const summary = await api('/api/incoming', { method: 'POST', body: { scan_id: scan.scan_id, confirmed: true } });
        toast(`INCOMING готов: скопировано ${summary.total_copied ?? 0}, уже было ${summary.total_already_present ?? 0}, ошибок ${summary.total_errors ?? 0}`, summary.total_errors ? 'bad' : 'ok');
        await loadLatestScan();
      } catch (e) { toast(e.message, 'bad'); ib.disabled = false; ib.textContent = 'Создать копии в INCOMING'; }
    });
  }
  const ghb = qs('#gh-build', root);
  if (ghb) ghb.addEventListener('click', async () => {
    const project = qs('#gh-project', root).value; PAO.state.selectedProject = project;
    const box = qs('#gh-result', root); box.innerHTML = '<div class="empty">Строю план…</div>';
    try {
      const data = await api('/api/github/plan?scan_id=' + encodeURIComponent(scan.scan_id) + (project ? '&project=' + encodeURIComponent(project) : ''));
      const plans = data.plans || [];
      box.innerHTML = `<div class="small" style="color:var(--warn);margin-bottom:8px">⚠ ${esc(data.notice || '')}</div>` + (plans.length ? plans.map(p => `<div class="compare-card">
        <div class="row-between"><h4>${esc(p.project)} <span class="tag">${(p.files_to_add || []).length} к добавлению</span><span class="tag warn">${(p.excluded || []).length} исключено</span><span class="tag blue">${(p.files_to_replace || []).length} замен</span></h4></div>
        ${(p.warnings || []).length ? `<div class="small" style="color:var(--warn)">${p.warnings.map(w => esc(w)).join('<br>')}</div>` : ''}
        <details open style="margin-top:6px"><summary class="small" style="cursor:pointer">Файлы к добавлению</summary><div class="small" style="margin-top:4px;max-height:180px;overflow:auto">${(p.files_to_add || []).slice(0, 100).map(f => `<div><code>${esc(f.path || f.rel_path || f)}</code>${f.reason ? ' <span class="muted">— ' + esc(f.reason) + '</span>' : ''}</div>`).join('') || '<span class="muted">нет</span>'}</div></details>
        <details style="margin-top:6px"><summary class="small" style="cursor:pointer">Исключённые служебные/временные файлы</summary><div class="small" style="margin-top:4px;max-height:150px;overflow:auto">${(p.excluded || []).slice(0, 100).map(f => `<div><code>${esc(f.path || f.rel_path || f)}</code> — ${esc(f.reason || '')}</div>`).join('') || '<span class="muted">нет</span>'}</div></details>
        <details style="margin-top:6px"><summary class="small" style="cursor:pointer">Manifest плана</summary><pre class="code">${esc(JSON.stringify(p.manifest || {}, null, 2))}</pre></details>
        <div class="small muted" style="margin-top:6px">${esc(p.note || '')}</div>
      </div>`).join('') : '<div class="empty">Проектов для плана нет.</div>');
    } catch (e) { box.innerHTML = `<div class="empty">Ошибка: ${esc(e.message)}</div>`; }
  });
};

window.PAO_RENDERERS.settings = function (root) {
  const st = PAO.state.settings || {};
  root.innerHTML = `
    <div class="panel"><h2>Пути по умолчанию</h2>
      <div class="scan-box" style="grid-template-columns:1fr 1fr auto">
        <div class="field"><label>SOURCE по умолчанию</label><input id="set-source" class="input" value="${esc(st.default_source || '')}" placeholder="/путь/к/Telegram_Export"></div>
        <div class="field"><label>OUTPUT по умолчанию</label><input id="set-output" class="input" value="${esc(st.default_output || '')}" placeholder="/путь/к/PROJECT_ARCHIVE"></div>
        <button class="btn primary" id="save-settings">Сохранить</button>
      </div>
      <div class="small muted" style="margin-top:8px">Пути подставляются в поля сканирования при запуске. OUTPUT не должен совпадать с SOURCE, находиться внутри него или содержать его.</div>
    </div>
    <div class="panel"><h2>Хранилище и ограничения</h2>
      <div class="table-wrap"><table><tbody>
        <tr><th>Папка данных приложения</th><td><code>${esc(st.data_dir || '—')}</code></td></tr>
        <tr><th>Рабочая БД истории</th><td><code>${esc(st.database || '—')}</code></td></tr>
        <tr><th>Известные проекты</th><td>${(st.known_projects || []).map(n => `<span class="tag purple">${esc(n)}</span>`).join('')}</td></tr>
        <tr><th>Максимум файлов в ZIP</th><td>${esc(String((st.limits || {}).archive_max_members ?? '—'))}</td></tr>
        <tr><th>Максимум распакованного объёма ZIP</th><td>${esc(fmtSize((st.limits || {}).archive_max_uncompressed || 0))}</td></tr>
        <tr><th>Максимальный коэффициент сжатия</th><td>${esc(String((st.limits || {}).archive_max_ratio ?? '—'))}</td></tr>
        <tr><th>Размер блока SHA-256</th><td>${esc(fmtSize((st.limits || {}).hash_chunk_size || 0))}</td></tr>
      </tbody></table></div>
      <div class="small muted" style="margin-top:8px">В каждом OUTPUT рабочая БД сохраняется в <code>OUTPUT/DATABASE/pao.db</code>, журнал — в <code>OUTPUT/LOGS/pao.log</code>.</div>
    </div>
    <div class="panel"><h2>Опасная зона</h2>
      <div class="row-between"><div><b>Очистить историю сканирований</b><div class="small muted">Удаляет записи истории из рабочей БД PAO. Файлы SOURCE и OUTPUT (отчёты, INCOMING) не затрагиваются.</div></div><button class="btn danger" id="clear-history">Очистить историю…</button></div>
    </div>
    <div class="panel"><h2>О программе</h2>
      <div class="small">Project Archive Organizer (PAO) v1.2.0-dev · локальное приложение для аудита архивов проектов.<br>Вся обработка выполняется локально; интернет не требуется. Автоматическая отправка в GitHub в v1.0 отсутствует.</div>
    </div>`;
  qs('#save-settings', root).addEventListener('click', async () => {
    try {
      const res = await api('/api/settings', { method: 'PUT', body: { default_source: qs('#set-source', root).value, default_output: qs('#set-output', root).value } });
      PAO.state.settings = res;
      if (res.default_source) document.getElementById('source-path').value = res.default_source;
      if (res.default_output) document.getElementById('output-path').value = res.default_output;
      toast('Настройки сохранены', 'ok');
    } catch (e) { toast(e.message, 'bad'); }
  });
  qs('#clear-history', root).addEventListener('click', () => {
    openModal('Очистить историю?', '<div>Будут удалены все записи истории сканирований и результаты последнего скана из рабочей БД PAO. <b>Файлы SOURCE и OUTPUT не будут удалены или изменены.</b></div>', '<button class="btn" data-close-modal>Отмена</button><button class="btn danger" id="confirm-clear">Да, очистить</button>');
    qsa('[data-close-modal]').forEach(b => b.addEventListener('click', closeModal));
    qs('#confirm-clear').addEventListener('click', async () => {
      try { const r = await api('/api/history/clear', { method: 'POST', body: { confirmed: true } }); closeModal(); PAO.state.scan = null; closeModal(); toast(r.message || 'История очищена', 'ok'); await loadLatestScan(); renderSidebarBadges(); renderCurrent(); } catch (e) { toast(e.message, 'bad'); }
    });
  });
};

/* ---------- Ручное исправление принадлежности файла ---------- */
function openOverrideModal(fileId, fileName) {
  const scan = PAO.state.scan; if (!scan) return;
  const file = (scan.files || []).find(f => f.id === fileId); if (!file) return;
  const known = (scan.projects || []).map(p => p.name).filter(n => n !== 'UNKNOWN');
  openModal('Изменить принадлежность файла', `
    <div class="small" style="margin-bottom:8px"><b>${esc(fileName || file.name)}</b></div>
    <div class="small muted" style="word-break:break-all;margin-bottom:10px">${esc(file.rel_path)} · ${esc(fmtSize(file.size))} · текущий проект: <span class="tag purple">${esc(file.project)}</span></div>
    <div class="field" style="margin-bottom:10px"><label>Новый проект</label>
      <select id="ov-select">${known.map(n => `<option value="${esc(n)}" ${n === file.project ? 'selected' : ''}>${esc(n)}</option>`).join('')}<option value="__new__">Другой проект (ввести имя)…</option><option value="UNKNOWN" ${file.project === 'UNKNOWN' ? 'selected' : ''}>UNKNOWN — неизвестный</option></select>
      <input id="ov-custom" class="input" style="display:none;margin-top:6px" placeholder="Имя проекта, например MY_PROJECT">
    </div>
    <div class="field"><label>Комментарий (необязательно)</label><textarea id="ov-note" rows="2" placeholder="Почему файл относится к этому проекту"></textarea></div>
    <div class="small muted" style="margin-top:8px">Исправление сохраняется в БД PAO как правило классификатора и применяется при повторных сканированиях. SHA-256 и сам файл не изменяются.</div>
  `, '<button class="btn" data-close-modal>Отмена</button><button class="btn primary" id="ov-save">Сохранить</button>');
  const sel = qs('#ov-select'), custom = qs('#ov-custom');
  sel.addEventListener('change', () => { custom.style.display = sel.value === '__new__' ? '' : 'none'; if (sel.value === '__new__') custom.focus(); });
  qs('#ov-save').addEventListener('click', async () => {
    let project = sel.value === '__new__' ? custom.value.trim() : sel.value;
    if (!project) { toast('Введите имя проекта', 'bad'); return; }
    if (project !== 'UNKNOWN' && project.toUpperCase() !== project) {
      // поддерживаем ввод в любом регистре для известных проектов
      const match = known.find(n => n.toLowerCase() === project.toLowerCase());
      if (match) project = match;
    }
    try {
      await api('/api/files/' + encodeURIComponent(fileId) + '/override', { method: 'POST', body: { scan_id: scan.scan_id, project, note: qs('#ov-note').value } });
      closeModal(); toast('Проект файла обновлён: ' + project, 'ok');
      await loadLatestScan();
      if (PAO.state.view === 'unknown' && !(PAO.state.scan.files || []).some(f => f.id === fileId && f.project === 'UNKNOWN')) { /* файл ушёл из UNKNOWN */ }
    } catch (e) { toast(e.message, 'bad'); }
  });
}
