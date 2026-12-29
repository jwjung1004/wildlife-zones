// 입력 화면 공통: 항목 그리기, 작성 중 내용 자동 보관, 저장
'use strict';
function wzForm({ table, fields, title, collect, extraDraft, restoreExtra, onChange }) {
  const { esc } = WZ, main = document.querySelector('main'), key = 'draft-' + table + (WZ.demo ? '-demo' : '');
  // 선택지는 [저장 값, 화면 글자, 점수]. 저장 값은 기존 서버 자료와 같게 둠
  const opt = o => Array.isArray(o) ? o : [o, o];
  const draw = f => {
    if (f.head) return `<h2 style="margin-top:32px">${f.head}</h2>`;
    if (f.html) return f.html;
    if (f.radio || f.check) {
      const type = f.radio ? 'radio' : 'checkbox';
      return `<fieldset data-field="${f.id}"><legend>${f.label}</legend><div class="opts${f.col ? ' col' : ''}">${(f.radio || f.check).map(opt).map(([v, t, n]) => `<label><input type="${type}" name="${f.id}" value="${esc(v)}"${n != null ? ` data-score="${n}"` : ''}>${esc(t)}${n != null ? `<em>${n}점</em>` : ''}</label>`).join('')}</div></fieldset>`;
    }
    const attr = `id="${f.id}" data-field="${f.id}"`;
    return `<div><label for="${f.id}">${f.label}</label>${f.area ? `<textarea ${attr}></textarea>` : `<input type="${f.type || 'text'}" ${attr}${f.type === 'number' ? ' min="0" inputmode="numeric"' : ''}${f.hint ? ` placeholder="${esc(f.hint)}"` : ''}${f.list ? ` list="${f.list}"` : ''} autocomplete="off">`}</div>`;
  };
  main.insertAdjacentHTML('beforeend', `<h1>${title}</h1><div id="msg" role="status"></div><form class="card form" novalidate>
    <label for="siteWord">보호구역</label><input type="search" id="siteWord" placeholder="이름이나 지역으로 찾기" autocomplete="off">
    <select id="site" style="margin-top:8px" aria-label="보호구역 고르기"><option value="">보호구역을 고르세요</option></select>
    ${fields.map(draw).join('')}
    <div class="send"><span id="state" class="note"></span><button class="btn main" type="submit">저장하기</button></div></form>`);
  const form = main.querySelector('form'), $ = id => document.getElementById(id), msg = $('msg');
  const say = (t, err) => { msg.className = 'msg' + (err ? ' err' : ''); msg.innerHTML = t; msg.scrollIntoView({ block: 'center' }); };
  const read = () => {
    const r = {};
    for (const f of fields) {
      if (!f.id) continue;
      if (f.radio) r[f.id] = form.querySelector(`[name="${f.id}"]:checked`)?.value || null;
      else if (f.check) r[f.id] = [...form.querySelectorAll(`[name="${f.id}"]:checked`)].map(x => x.value).join(', ') || null;
      else { const v = $(f.id).value.trim(); r[f.id] = v === '' ? null : f.type === 'number' ? parseInt(v, 10) : v; }
    }
    return r;
  };
  const fill = r => {
    for (const f of fields) {
      if (!f.id) continue;
      const v = r[f.id];
      if (f.radio) form.querySelectorAll(`[name="${f.id}"]`).forEach(x => { x.checked = x.value === v; });
      else if (f.check) form.querySelectorAll(`[name="${f.id}"]`).forEach(x => { x.checked = (v || '').split(', ').includes(x.value); });
      else $(f.id).value = v ?? '';
    }
  };
  let sites = [];
  const options = () => {
    const w = $('siteWord').value.replace(/\s/g, ''), now = $('site').value;
    const hit = sites.filter(s => !w || (s.sido + s.sigungu + s.name + s.addr).replace(/\s/g, '').includes(w) || s.id === now);
    $('site').innerHTML = `<option value="">보호구역을 고르세요(${hit.length}곳)</option>` + hit.map(s => `<option value="${esc(s.id)}">${esc(s.sido)} ${esc(s.name)}</option>`).join('');
    $('site').value = now;
    if (w && !now && hit.length === 1) $('site').value = hit[0].id;
  };
  const keep = () => {
    $('state').textContent = WZ.store.set(key, { site: $('site').value, r: read(), x: extraDraft?.() }) ? '작성 중 내용을 이 기기에 보관했습니다' : '';
    onChange?.(form);
  };
  const reset = () => { fill({}); restoreExtra?.(null); WZ.store.del(key); $('state').textContent = ''; const d = $('survey_date'); if (d) d.value = WZ.today(); onChange?.(form); };
  form.addEventListener('input', e => { if (e.target.id === 'siteWord') options(); keep(); });
  form.addEventListener('click', e => { // 고른 항목을 다시 누르면 선택을 지움
    if (e.target.type !== 'radio') return;
    if (e.target.dataset.on === '1') { e.target.checked = false; keep(); }
    form.querySelectorAll(`[name="${e.target.name}"]`).forEach(x => { x.dataset.on = x.checked ? '1' : ''; });
  });
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const site = $('site').value, button = form.querySelector('[type=submit]');
    if (!site) { say('보호구역을 먼저 골라 주세요.', true); $('site').focus(); return; }
    if (!WZ.local && !/^\d+$/.test(site)) { say('이 보호구역은 목록 번호가 없어 서버에 저장할 수 없습니다. 작성한 내용은 이 기기에 남아 있습니다.', true); return; }
    const base = { site_number: WZ.local ? site : parseInt(site, 10) };
    const rows = collect(read(), base, form);
    if (typeof rows === 'string') { say(rows, true); return; }
    button.disabled = true;
    try {
      const how = await WZ.save(table, rows);
      reset();
      say(({ server: '저장했습니다.', local: '이 기기에 저장했습니다.', queued: '인터넷 연결이 없어 이 기기에 보관했습니다. 연결된 뒤 화면 위의 "지금 보내기"를 눌러 주세요.' })[how] + ` <a href="${WZ.link('site.html', site)}#field">이 보호구역의 기록 보기</a>`);
    } catch (x) { say('저장하지 못했습니다. 작성한 내용은 그대로 있습니다. ' + esc(x.message), true); }
    button.disabled = false;
  });
  const d = $('survey_date'); if (d) d.value = WZ.today();
  WZ.sites().then(list => {
    sites = list; options();
    const old = WZ.store.get(key, null);
    if (old) { fill(old.r); restoreExtra?.(old.x); $('site').value = old.site; $('state').textContent = '작성하던 내용을 다시 불러왔습니다'; }
    if (WZ.q.get('id')) $('site').value = WZ.q.get('id');
    form.querySelectorAll('[type=radio]:checked').forEach(x => { x.dataset.on = '1'; });
    onChange?.(form);
    document.dispatchEvent(new CustomEvent('wz-sites', { detail: list }));
  }).catch(x => say('보호구역 목록을 불러오지 못했습니다. ' + esc(x.message), true));
}
