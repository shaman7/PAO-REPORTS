/* PAO 1.3.0 — Export Workspace UI. All decisions remain local. */
(() => {
  const $ = (s, r=document) => r.querySelector(s);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let state=null;
  async function api(path, options={}) {
    const res=await fetch(path,{headers:{'Content-Type':'application/json'},...options});
    const data=await res.json();
    if(!res.ok) throw new Error(data.detail || 'Ошибка API');
    return data;
  }
  async function openWorkspace() {
    const scan=(typeof PAO !== 'undefined' && PAO.state) ? PAO.state.scan : null;
    if(!scan) { alert('Сначала выполните сканирование.'); return; }
    if (typeof PAO !== 'undefined') PAO.state.view='workspace';
    state=await api('/api/workspace?scan_id='+encodeURIComponent(scan.scan_id));
    document.querySelectorAll('.nav-btn').forEach(b=>b.classList.toggle('active',b.dataset.view==='workspace'));
    $('#view-title').textContent='Export Workspace';
    $('#view-sub').textContent='Отдельная база решений и явный отбор содержимого экспорта';
    const root=$('#view-root');
    const projects=state.projects||[], files=state.files||[];
    root.innerHTML=`
      <div class="panel">
        <div class="row-between"><h2>Рабочее пространство экспорта</h2><span class="tag accent">${state.counts.ready_files} готово</span></div>
        <p class="small muted">${esc(state.notice)}</p>
        <div class="row" style="flex-wrap:wrap">
          <span class="tag">Проектов: ${projects.length}</span><span class="tag">Файлов: ${files.length}</span>
          <span class="tag warn">Исключено проектов: ${state.counts.excluded_projects}</span>
          <span class="tag warn">Исключено файлов: ${state.counts.excluded_files}</span>
          <span class="tag accent">Размер: ${(state.counts.ready_bytes/1048576).toFixed(2)} MiB</span>
        </div>
      </div>
      <div class="panel"><h2>Проекты</h2><div class="table-wrap"><table><thead><tr><th>Проект</th><th>Статус</th><th>Решение</th></tr></thead><tbody>
      ${projects.map(p=>`<tr><td>${esc(p.name)}</td><td>${esc(p.status)}</td><td><button class="btn small" data-project="${esc(p.name)}" data-excluded="${p.excluded?'1':'0'}">${p.excluded?'Вернуть':'Исключить'}</button></td></tr>`).join('')}
      </tbody></table></div></div>
      <div class="panel"><div class="row-between"><h2>Файлы</h2><div class="row"><button class="btn" id="ws-versions">Рекомендации по версиям</button><button class="btn primary" id="ws-export">Сформировать ZIP…</button></div></div>
      <div class="table-wrap"><table><thead><tr><th>Файл</th><th>Проект</th><th>Размер</th><th>Статус</th><th>Действие</th></tr></thead><tbody>
      ${files.map(f=>`<tr><td style="max-width:390px;word-break:break-all">${esc(f.rel_path)}</td><td>${esc(f.project)}</td><td>${Number(f.size||0).toLocaleString('ru-RU')}</td><td>${esc(f.status)}</td><td><select data-file="${esc(f.rel_path)}" data-project="${esc(f.project)}" class="input" style="min-width:145px">
        <option value="review" ${f.status==='review'?'selected':''}>На проверке</option>
        <option value="ready" ${f.status==='ready'?'selected':''} ${f.excluded?'disabled':''}>Готово к экспорту</option>
        <option value="excluded" ${f.file_excluded?'selected':''}>Исключено</option>
      </select> <button class="btn small" data-preview="${esc(f.rel_path)}">Просмотр</button></td></tr>`).join('')}
      </tbody></table></div><p class="small muted">Найденные файлы не экспортируются автоматически. Решения хранятся отдельно от результатов сканирования.</p></div>`;
    root.querySelectorAll('[data-preview]').forEach(b=>b.addEventListener('click',async()=>{
      const url='/api/workspace/preview?scan_id='+encodeURIComponent(scan.scan_id)+'&path='+encodeURIComponent(b.dataset.preview);
      const overlay=document.createElement('div');
      overlay.style.cssText='position:fixed;inset:0;background:rgba(0,0,0,.86);z-index:10000;padding:3vh 3vw;display:flex;flex-direction:column;gap:10px';
      const bar=document.createElement('div'); bar.style.cssText='display:flex;justify-content:space-between;color:white;align-items:center';
      const label=document.createElement('b'); label.textContent=b.dataset.preview;
      const close=document.createElement('button'); close.className='btn'; close.textContent='Закрыть'; close.onclick=()=>overlay.remove();
      const body=document.createElement('div'); body.style.cssText='flex:1;min-height:0;background:white;border-radius:8px;overflow:auto;color:#111';
      bar.append(label,close); overlay.append(bar,body); document.body.append(overlay);
      try {
        const response=await fetch(url);
        if(!response.ok) throw new Error('HTTP '+response.status);
        const type=response.headers.get('content-type')||'';
        if(type.includes('text/html')) {
          const frame=document.createElement('iframe'); frame.setAttribute('sandbox',''); frame.referrerPolicy='no-referrer';
          frame.style.cssText='width:100%;height:100%;border:0'; frame.src=url; body.append(frame);
        } else if(type.startsWith('image/')) {
          const img=document.createElement('img'); img.src=url; img.style.cssText='max-width:100%;max-height:100%;object-fit:contain;display:block;margin:auto'; body.append(img);
        } else if(type.includes('application/pdf')) {
          const frame=document.createElement('iframe'); frame.style.cssText='width:100%;height:100%;border:0'; frame.src=url; body.append(frame);
        } else {
          const data=await response.json();
          if(data.kind==='text'||data.kind==='source') {
            const pre=document.createElement('pre'); pre.textContent=data.content||''; pre.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;padding:16px;margin:0;font:13px/1.5 ui-monospace,monospace'; body.append(pre);
          } else if(data.kind==='archive') {
            const pre=document.createElement('pre'); pre.textContent=(data.items||[]).map(x=>(x.directory?'📁 ':'📄 ')+x.name+'  ('+x.size+' bytes)').join('\n')+(data.truncated?'\n…список ограничен':''); pre.style.cssText='white-space:pre-wrap;padding:16px;margin:0'; body.append(pre);
          } else { body.textContent=data.message||'Предпросмотр недоступен.'; body.style.padding='16px'; }
        }
      } catch(e) { body.textContent=e.message; body.style.padding='16px'; }
    }));
    root.querySelectorAll('button[data-project]').forEach(b=>b.addEventListener('click',async()=>{
      await api('/api/workspace/decision',{method:'PUT',body:JSON.stringify({scan_id:scan.scan_id,scope:'project',key:b.dataset.project,project_name:b.dataset.project,excluded:b.dataset.excluded!=='1',status:b.dataset.excluded==='1'?'review':'excluded',reason:'Решение пользователя'})}); await openWorkspace();
    }));
    root.querySelectorAll('[data-file]').forEach(s=>s.addEventListener('change',async()=>{
      await api('/api/workspace/decision',{method:'PUT',body:JSON.stringify({scan_id:scan.scan_id,scope:'file',key:s.dataset.file,project_name:s.dataset.project,status:s.value,excluded:s.value==='excluded',reason:'Решение пользователя'})}); await openWorkspace();
    }));
    $('#ws-versions').addEventListener('click',async()=>{
      try { const rec=await api('/api/workspace/version-recommendations?scan_id='+encodeURIComponent(scan.scan_id));
        const lines=[]; (rec.projects||[]).forEach(p=>{lines.push(p.project); (p.versions||[]).forEach(v=>lines.push('  '+v.version+' — '+v.recommendation+': '+v.reason));});
        alert((lines.join('\n')||'Версии не найдены')+'\n\nРекомендации не меняют состав автоматически.');
      } catch(e) { alert(e.message); }
    });
    $('#ws-export').addEventListener('click',async()=>{
      const count=state.counts.ready_files;
      if(!count) { alert('Нет файлов со статусом «Готово к экспорту».'); return; }
      if(!confirm('Создать ZIP из '+count+' утверждённых файлов? Исходники не изменяются.')) return;
      try { const result=await api('/api/workspace/export',{method:'POST',body:JSON.stringify({scan_id:scan.scan_id,confirmed:true})}); alert('Экспорт создан: '+result.archive+'\nФайлов: '+result.files+'\nРазмер: '+result.bytes+' байт'); }
      catch(e) { alert(e.message); }
    });
  }
  window.PAO_RENDERERS = window.PAO_RENDERERS || {};
  window.PAO_RENDERERS.workspace = () => { openWorkspace().catch(e=>alert(e.message)); };
  if (typeof PAO !== 'undefined') PAO.titles.workspace=['Export Workspace','Подготовка проверенного набора файлов к экспорту'];
  document.addEventListener('DOMContentLoaded',()=>{
    const sidebar=$('.sidebar');
    if(!sidebar) return;
    const btn=document.createElement('button'); btn.className='nav-btn'; btn.dataset.view='workspace'; btn.textContent='⇧ Export Workspace';
    btn.addEventListener('click',()=>openWorkspace().catch(e=>alert(e.message)));
    const anchor=$('[data-view="projects"]',sidebar);
    if(anchor) anchor.after(btn); else sidebar.append(btn);
  });
})();
