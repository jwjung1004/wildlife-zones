// 모든 화면이 함께 쓰는 기능: 자료 읽기, 저장, 임시 보관, 비공개 처리
'use strict';
const WZ = (() => {
  const cfg = window.WZ_CONFIG, q = new URLSearchParams(location.search);
  const demo = q.get('demo') === '1', local = demo || cfg.review;
  const internal = () => window.WZ_LIST?.kind === 'internal';
  const SYSTEMS = ['KDPA', 'K-GeoP', 'SEE:REAL', 'V-WORLD', '토지이음', '생태자연도'];

  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const link = (page, id) => { const p = new URLSearchParams(); if (id != null) p.set('id', id); if (demo) p.set('demo', '1'); const s = p.toString(); return page + (s ? '?' + s : ''); };
  const today = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };

  // 멸종위기종은 관찰종목록에만 이름과 등급이 나옴. 이름이 든 글(현장 기록의 비고 등)은 위치가 드러날 수 있어 내보내지 않음. 한 글자 이름은 따로 떨어져 있을 때만 봄
  const names = window.WZ_PROTECTED || [];
  const long = names.filter(n => n.length > 1).sort((a, b) => b.length - a.length).map(n => (n === '조롱이' ? '(?<!황)' : '') + n);
  const short = names.filter(n => n.length === 1);
  const secret = new RegExp(`${long.join('|')}|(?<![가-힣])(?:${short.join('|')})(?:외|이|가|은|는|을|를|와|과|의|도|류|등)?(?![가-힣])|멸종\\s*위기`);
  const hidden = s => !internal() && secret.test(String(s ?? ''));

  // ---- 서버 ----
  async function rest(path, opt = {}) {
    const r = await fetch(`${cfg.url}/rest/v1/${path}`, { ...opt, headers: { apikey: cfg.key, Authorization: 'Bearer ' + cfg.key, 'Content-Type': 'application/json', ...opt.headers } });
    if (!r.ok) { const e = new Error((await r.json().catch(() => ({}))).message || '서버 응답 ' + r.status); e.status = r.status; throw e; }
    return opt.method === 'POST' ? null : r.json();
  }
  async function all(table, cols, order) {
    const out = [];
    for (let from = 0; ; from += 1000) {
      const part = await rest(`${table}?select=${cols}&order=${order}&limit=1000&offset=${from}`);
      out.push(...part); if (part.length < 1000) return out;
    }
  }

  // ---- 이 기기에 보관 ----
  const store = {
    get(k, d) { try { return JSON.parse(localStorage.getItem('wz-' + k)) ?? d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem('wz-' + k, JSON.stringify(v)); return true; } catch { return false; } },
    del(k) { try { localStorage.removeItem('wz-' + k); } catch { /* 저장소를 쓸 수 없음 */ } }
  };
  const box = local ? (demo ? 'demo' : 'review') : 'queue';

  async function save(table, rows) {
    const keep = () => store.set(box, [...store.get(box, []), { table, rows, at: Date.now() }]);
    if (local) { if (!keep()) throw new Error('이 브라우저에 저장할 수 없습니다'); return 'local'; }
    try { await rest(table, { method: 'POST', headers: { Prefer: 'return=minimal' }, body: JSON.stringify(rows) }); return 'server'; }
    catch (e) { if (e.status) throw e; if (!keep()) throw new Error('연결이 끊겼고 이 기기에도 보관하지 못했습니다'); return 'queued'; }
  }
  async function flush() {
    if (local) return 0;
    let n = 0;
    while (store.get('queue', []).length) {
      const [first, ...rest_] = store.get('queue', []);
      await rest(first.table, { method: 'POST', headers: { Prefer: 'return=minimal' }, body: JSON.stringify(first.rows) });
      store.set('queue', rest_); n++;
    }
    return n;
  }

  // ---- 자료 ----
  const script = src => new Promise(r => { const s = document.createElement('script'); s.src = src; s.onload = () => r(true); s.onerror = () => r(false); document.head.append(s); });
  const dir = demo ? 'data/example/' : 'data/';
  let loading;
  const sites = () => loading ??= load().catch(e => { loading = null; throw e; });
  async function load() {
    if (window.WZ_LIST && !demo || await script(dir + 'list.js') && window.WZ_LIST) {
      return window.WZ_LIST.sites.map(s => ({ ...s, reg: s.r && { systems: s.r.map((v, i) => [SYSTEMS[i], v, '']) }, species: s.sp ? s.sp.split('|') : [], need: s.need || [] }));
    }
    if (local) throw new Error('자료 파일(data/list.js)이 없습니다');
    const rows = await all('sites', 'number,province,district,location_kdpa,area_km2,designated_year,designating_authority,notice_number,notice_date,designation_reason,restrictions,note', 'number');
    return rows.map(r => {
      const place = String(r.location_kdpa ?? '');
      return { id: String(r.number), name: place.split('(')[0].split('->')[0].trim().replace(/^(강원|충북|충남|전북|전남|경북|경남|경기|서울|부산|대구|인천|광주|대전|울산|세종)\s+(?=\S)/, '') || `${r.district ?? ''}`, sido: r.province || '', sigungu: r.district || '',
        addr: place.split('->').pop().trim(), area: Math.round(parseFloat(r.area_km2) * 1000) / 1000 || null, year: r.designated_year, by: r.designating_authority, notice: r.notice_number,
        noticeDate: r.notice_date, reason: hidden(r.designation_reason) ? '' : r.designation_reason, limits: hidden(r.restrictions) ? '' : r.restrictions,
        state: '', surveyed: '', species: [], need: [], photos: [], overview: [], manage: [], threat: [] };
    });
  }
  // 한 곳의 상세 자료. 파일이 없으면 목록의 내용으로 보여 줌
  async function site(id) {
    if (/^[\w-]+$/.test(String(id).replace('미부여', 'n')) && await script(`${dir}site/${String(id).replace('미부여', 'n')}.js`) && window.WZ_SITE?.id === id) return window.WZ_SITE;
    return (await sites()).find(s => s.id === id);
  }
  async function registration(id) {
    if (local || !/^\d+$/.test(id)) return null;
    const [r] = await rest(`site_registration?select=*&site_number=eq.${id}&limit=1`);
    if (!r) return null;
    const note = (...k) => k.map(x => r[x]).filter(x => x && !hidden(x)).join(' / ');
    return { systems: [['kdpa_registered', note('kdpa_issue')], ['kgeop_registered', note('kgeop_name_issue')], ['seereal_registered', note('seereal_name_issue')],
      ['vworld_registered', note('vworld_theme_map', 'vworld_issue')], ['toojieum_registered', note('toojieum_name_issue')], ['ecobank_registered', note('ecobank_issue')]]
      .map(([k, n], i) => [SYSTEMS[i], r[k] || '', n]) };
  }
  // 현장에서 올린 기록. 담당자 이름·연락처와 조사자 이름은 요청하지 않음
  const COLS = {
    management_status: 'survey_date,surveyor_type,rep_env,signage_present,signage_condition,env_mgmt,park_level,internal_land_use_intensity,external_land_use_change,invasive_species_status,invasive_species_names,human_access_level,disaster_type,illegal_activity_type,overall_note',
    management_effectiveness: 'survey_date,total_score,c1_ordinance,c2_plan,c3_monitoring,c4_budget,c5_staff,c6_land,c7_cooperation,c8_resident_support,c9_awareness,c10_core_goal',
    biota_survey: 'survey_date,species_name,individual_count,note'
  };
  async function records(table, id) {
    if (local) return store.get(box, []).filter(x => x.table === table).flatMap(x => x.rows).filter(r => String(r.site_number) === id).reverse();
    if (!/^\d+$/.test(id)) return [];
    return rest(`${table}?select=${COLS[table]}&site_number=eq.${id}&order=survey_date.desc.nullslast&limit=500`);
  }

  // ---- 화면 공통 ----
  const list = (sido, gu) => { const p = new URLSearchParams(); if (sido) p.set('sido', sido); if (gu) p.set('gu', gu); if (demo) p.set('demo', '1'); return 'index.html?' + p; };
  const count = (rows, key) => { const m = new Map(); rows.forEach(s => s[key] && m.set(s[key], (m.get(s[key]) || 0) + 1)); return m; };
  const byName = m => [...m].sort((a, b) => a[0].localeCompare(b[0], 'ko'));

  function frame(here) {
    const a = ([h, t]) => `<a href="${link(h)}"${h === here ? ' aria-current="page"' : ''}>${t}</a>`;
    const input = [['management-status-form.html', '현장조사 입력'], ['biota-form.html', '생물상 입력'], ['mee-form.html', '관리효과성 평가']];
    document.body.insertAdjacentHTML('afterbegin', `<header class="top"><div class="wrap"><a class="brand" href="${link('index.html')}">야생생물 보호구역 정보 관리 사이트</a>
      <button type="button" id="regionBtn" class="caret" aria-expanded="false" aria-controls="region">시·도 선택</button>
      <button type="button" id="menuBtn" aria-expanded="false" aria-controls="menu">메뉴</button>
      <nav id="menu" aria-label="주요 메뉴">${a(['index.html', '목록'])}${a(['map.html', '지도'])}<div class="sub"><button type="button" class="caret" aria-expanded="false"${input.some(x => x[0] === here) ? ' aria-current="true"' : ''}>조사 입력</button><div hidden>${input.map(a).join('')}</div></div>${[['stats.html', '통계'], ['law.html', '관련 법령'], ['download.html', '내려받기']].map(a).join('')}</nav></div>
      <div class="region" id="region" hidden><div class="wrap"><div class="sidos" role="group" aria-label="시·도"></div><div id="gus" aria-live="polite"></div></div></div></header>`
      + (demo ? '<div class="banner"><div class="wrap">예시 화면입니다. 보호구역, 관찰종, 점수는 모두 지어낸 값이며 입력한 내용은 이 기기에만 저장됩니다.</div></div>'
        : cfg.review ? '<div class="banner"><div class="wrap">검토용 화면입니다. 입력한 내용은 서버로 보내지 않고 이 기기에만 저장합니다.</div></div>' : ''));
    document.body.insertAdjacentHTML('beforeend', '<footer class="foot"><div class="wrap"><p>보호구역 정보는 최신이 아니거나 오류가 있을 수 있습니다. 정확한 내용은 해당 지방자치단체에 확인해 주세요. 멸종위기종의 확인 위치는 이 사이트에 표시하지 않습니다.</p><p class="ask">사이트 관련 문의: 국립생태원 서식지복원팀(<a href="mailto:jwjung@nie.re.kr">jwjung@nie.re.kr</a>, <a href="tel:054-680-7343">054-680-7343</a>)</p></div></footer>');
    const $ = id => document.getElementById(id), sub = document.querySelector('.sub'), subBtn = sub.querySelector('button');
    const set = (btn, open, show) => { btn.setAttribute('aria-expanded', open); show(open); };
    const region = o => set($('regionBtn'), o, v => { $('region').hidden = !v; }), menu = o => set($('menuBtn'), o, v => $('menu').classList.toggle('open', v)), subm = o => set(subBtn, o, v => { sub.lastElementChild.hidden = !v; });
    const isOpen = b => b.getAttribute('aria-expanded') === 'true', closeAll = () => { region(false); menu(false); subm(false); };
    let rows = null;
    const pick = name => {
      const gus = byName(count(rows.filter(s => s.sido === name), 'sigungu')), n = rows.filter(s => s.sido === name).length;
      document.querySelectorAll('.sidos button').forEach(b => b.setAttribute('aria-pressed', b.dataset.s === name));
      $('gus').innerHTML = `<h2>${esc(name)}</h2><div class="gus">${gus.map(([g, c]) => `<a href="${esc(list(name, g))}">${esc(g)}<span>${c}</span></a>`).join('')}</div><a class="goall" href="${esc(list(name))}">${esc(name)} ${n}곳 모두 보기</a>`;
    };
    $('regionBtn').onclick = async () => {
      const o = !isOpen($('regionBtn')); closeAll(); region(o);
      if (!o || rows) return;
      $('gus').innerHTML = '<p>불러오는 중</p>';
      try {
        rows = await sites();
        document.querySelector('.sidos').innerHTML = [...count(rows, 'sido')].map(([n, c]) => `<button type="button" data-s="${esc(n)}" aria-pressed="false">${esc(n)}<span>${c}</span></button>`).join('');
        const now = q.get('sido'); pick(rows.some(s => s.sido === now) ? now : rows[0].sido);
      } catch (e) { rows = null; $('gus').innerHTML = `<p>지역 목록을 불러오지 못했습니다. 연결을 확인하고 다시 눌러 주세요. ${esc(e.message)}</p>`; }
    };
    document.querySelector('.sidos').onclick = e => { const b = e.target.closest('button'); if (b) { pick(b.dataset.s); if (matchMedia('(max-width:720px)').matches) $('gus').scrollIntoView({ block: 'nearest' }); } };
    $('menuBtn').onclick = () => { const o = !isOpen($('menuBtn')); closeAll(); menu(o); };
    subBtn.onclick = () => { const o = !isOpen(subBtn); closeAll(); subm(o); };
    document.addEventListener('click', e => { if (!e.target.closest('.top')) closeAll(); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') { const b = isOpen($('regionBtn')) ? $('regionBtn') : isOpen(subBtn) ? subBtn : isOpen($('menuBtn')) ? $('menuBtn') : null; closeAll(); b?.focus(); } });
    const m = document.querySelector('main');
    if (!local && store.get('queue', []).length) {
      m.insertAdjacentHTML('afterbegin', `<div class="msg" id="pending">보내지 못한 기록이 ${store.get('queue', []).length}건 있습니다. <button class="btn" type="button">지금 보내기</button></div>`);
      const p = $('pending');
      p.querySelector('button').onclick = async e => {
        e.target.disabled = true;
        try { const n = await flush(); p.textContent = `${n}건을 보냈습니다.`; }
        catch (x) { p.className = 'msg err'; p.textContent = '보내지 못했습니다. 기록은 이 기기에 남아 있습니다. ' + x.message; }
      };
    }
  }
  const photo = f => dir + 'photos/' + encodeURIComponent(f), thumb = f => dir + 'thumbs/' + encodeURIComponent(f);
  const cover = s => (s.photos.find(p => p[2] === '전경') || s.photos[0])?.[0];
  return { esc, link, list, count, byName, photo, thumb, cover, today, hidden, internal, sites, site, all, registration, records, save, store, frame, demo, local, q, SYSTEMS };
})();
