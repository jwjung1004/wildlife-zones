// 보호구역 지도: 오픈스트리트맵 위에 KDPA, V-WORLD 경계와 보호구역 위치를 겹쳐 보여 줌
'use strict';
WZ.map = (() => {
  const cfg = window.WZ_CONFIG, { esc } = WZ, KOREA = [[33.9, 125.9], [38.65, 129.65]];
  const once = {}, script = src => once[src] ??= new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = () => { delete once[src]; no(new Error(src)); }; document.head.append(s); });
  // 경계 파일(tools/build_zones.py로 만듦)이 있으면 그 파일을, V-WORLD는 인증키가 있으면 실시간 지도를 씀
  const LAYERS = [['kdpa', 'KDPA 경계', '#c2185b'], ['vworld', 'V-WORLD 경계', '#1f5fbf']];
  const zones = key => window.WZ_ZONES?.[key] ? Promise.resolve(window.WZ_ZONES[key]) : script(`data/zones-${key}.js`).then(() => window.WZ_ZONES[key]);

  return async function map(el, sites, opt = {}) {
    if (!window.L) { document.head.insertAdjacentHTML('afterbegin', '<link rel="stylesheet" href="assets/leaflet/leaflet.css">'); await script('assets/leaflet/leaflet.js'); }
    await script('assets/korea-sido.js');
    el.classList.add('map');
    const m = L.map(el, { minZoom: 6, maxZoom: 18, zoomSnap: .5, maxBounds: [[31, 121], [41, 134]], attributionControl: false });
    L.control.attribution({ prefix: false }).addTo(m);
    m.zoomControl.remove(); L.control.zoom({ zoomInTitle: '확대', zoomOutTitle: '축소' }).addTo(m);
    m.fitBounds(opt.bounds || KOREA);
    const web = /^http/.test(location.protocol);
    // 배경지도를 받지 못해도 위치를 알아볼 수 있게 시·도, 시·군·구 경계를 밑에 깔아 둠
    m.createPane('base').style.zIndex = 150;
    const line = { pane: 'base', interactive: false };
    const rough = L.geoJSON(WZ_SIDO, { ...line, style: { color: '#7f978c', weight: 1.4, fillColor: '#f4f8f6', fillOpacity: 1 } }).addTo(m);
    const fine = () => { // 시·군·구 경계는 확대할 때 받음
      if (m.getZoom() < 8) return;
      m.off('zoomend', fine);
      script('assets/korea-sgg.js').then(() => { L.geoJSON(WZ_SGG, { ...line, style: { color: '#9fb5ab', weight: .8, fillColor: '#f4f8f6', fillOpacity: 1 } }).addTo(m); rough.remove(); }).catch(() => m.on('zoomend', fine));
    };
    m.on('zoomend', fine); fine();
    if (web) L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, referrerPolicy: 'strict-origin-when-cross-origin', attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>' }).addTo(m);

    // ---- 보호구역 위치 ----
    const dots = L.layerGroup().addTo(m);
    let rows = sites;
    const place = new Map(), used = {};
    sites.forEach(s => { // 같은 읍·면·동에 여러 곳이면 조금씩 벌려 놓음
      if (!s.at) return;
      if (s.at[2] === 2) { place.set(s, L.latLng(s.at[0], s.at[1])); return; } // 경계가 있어 제자리를 아는 곳
      const k = s.at.slice(0, 2).join(), n = used[k] = (used[k] ?? -1) + 1, r = .0055 * Math.sqrt(n), a = n * 2.4;
      place.set(s, L.latLng(s.at[0] + r * Math.sin(a), s.at[1] + r * Math.cos(a) * 1.25));
    });
    const popup = s => `<strong>${esc(s.name)}</strong><span>${esc(s.addr)}</span><span>${s.area == null ? '면적 미상' : s.area + '㎢'}${s.surveyed ? `, ${esc(s.surveyed)}년 조사` : ''}</span><a class="btn main" href="${WZ.link('site.html', s.id)}">상세정보 보기</a>`;
    const near = s => ['시·군·구 기준의 대략적인 위치입니다.', '읍·면·동 기준의 대략적인 위치입니다.', '경계 안쪽의 한 점입니다.'][s.at[2]];
    function draw() {
      dots.clearLayers();
      const z = m.getZoom(), key = z < 8.5 && new Set(rows.map(s => s.sido)).size > 1 ? 'sido' : z < 10 ? 'sigungu' : null, view = m.getBounds().pad(.3);
      if (key && !opt.focus) {
        const g = new Map();
        rows.forEach(s => { const p = place.get(s); if (p) { const k = s.sido + '|' + (key === 'sido' ? '' : s.sigungu); g.has(k) ? g.get(k).push(p) : g.set(k, [p]); } });
        const all = [...g].map(([k, ps]) => {
          const n = ps.length, at = m.latLngToLayerPoint([ps.reduce((t, p) => t + p.lat, 0) / n, ps.reduce((t, p) => t + p.lng, 0) / n]);
          return { k, ps, n, r: Math.round(15 + Math.min(10, Math.sqrt(n) * 1.3)), x: at.x, y: at.y };
        });
        for (let t = 0; t < 40; t++) all.forEach((p, i) => all.slice(i + 1).forEach(q => { // 겹친 원을 서로 밀어냄
          const dx = q.x - p.x || .1, dy = q.y - p.y || .1, d = Math.hypot(dx, dy), over = p.r + q.r + 2 - d;
          if (over > 0) { const u = over / d / 2; p.x -= dx * u; p.y -= dy * u; q.x += dx * u; q.y += dy * u; }
        }));
        all.forEach(({ k, ps, n, r, x, y }) => {
          const [sido, gu] = k.split('|'), name = [sido, gu !== sido && gu].filter(Boolean).join(' ');
          L.marker(m.layerPointToLatLng([x, y]), { title: `${name} ${n}곳`, alt: `${name} ${n}곳, 누르면 확대`, icon: L.divIcon({ className: 'bubble', iconSize: [r * 2, r * 2], html: `<b>${n}</b>` }) })
            .on('click', () => m.flyToBounds(L.latLngBounds(ps).pad(.25), { maxZoom: key === 'sido' ? 9 : 11.5, duration: .6 })).addTo(dots);
        });
        return;
      }
      rows.forEach(s => {
        const p = place.get(s); if (!p || (!view.contains(p) && s !== opt.focus)) return;
        const on = s === opt.focus, shape = s.at[2] === 2 && z >= 12; // 경계가 보이는 배율에서는 점을 작게 하여 가리지 않음
        const d = L.circleMarker(p, { radius: shape ? 4 : on ? 11 : 7, color: '#fff', weight: shape ? 1 : 2, fillColor: on ? '#e9b949' : '#256b54', fillOpacity: 1 }).addTo(dots);
        d.bindPopup(popup(s) + `<small>${near(s)}</small>`);
        d.bindTooltip(esc(s.name), { permanent: on || z >= 12, direction: 'right', offset: [8, 0], className: 'name' });
      });
    }
    m.on('zoomend moveend', draw);

    // ---- 경계 겹치기 ----
    const panel = L.control({ position: 'topright' }), state = {};
    panel.onAdd = () => {
      const d = L.DomUtil.create('details', 'layers'); d.open = el.clientWidth > 640;
      d.innerHTML = '<summary>지도에 겹치기</summary>' + LAYERS.map(([k, t, c]) => `<label style="--c:${c}"><input type="checkbox" data-k="${k}" disabled><i></i>${t}<small data-n="${k}">확인 중</small></label>`).join('')
        + '<label><input type="checkbox" data-k="signs" disabled><i class="signkey"></i>표지판·표주<small data-n="signs">확인 중</small></label>'
        + '<label style="--c:#256b54"><input type="checkbox" data-k="dots" checked><i class="dot"></i>보호구역 위치</label>';
      L.DomEvent.disableClickPropagation(d); L.DomEvent.disableScrollPropagation(d);
      d.addEventListener('change', e => { const k = e.target.dataset.k, l = k === 'dots' ? dots : state[k]; if (l) e.target.checked ? l.addTo(m) : l.remove(); });
      return d;
    };
    panel.addTo(m);
    const byId = new Map(sites.map(s => [s.id, s]));
    const near8 = async note => { // 전국이 보일 때는 경계와 표지판이 점보다 작으므로 확대할 때 받음
      if (m.getZoom() >= 8) return;
      note.textContent = '확대하면 표시';
      await new Promise(ok => { const go = () => { if (m.getZoom() >= 8) { m.off('zoomend', go); ok(); } }; m.on('zoomend', go); });
      note.textContent = '불러오는 중';
    };
    LAYERS.forEach(async ([k, t, c], i) => {
      m.createPane(k).style.zIndex = 390 + i;
      const box = el.querySelector(`[data-k=${k}]`), note = el.querySelector(`[data-n=${k}]`);
      try {
        if (k === 'vworld' && cfg.vworldKey && web) {
          state[k] = L.tileLayer.wms('https://api.vworld.kr/req/wms', { layers: cfg.vworldLayer, styles: cfg.vworldLayer, format: 'image/png', transparent: true, version: '1.3.0', key: cfg.vworldKey, domain: location.hostname, opacity: .75, minZoom: 8, attribution: '© 국토교통부 브이월드' });
        } else {
          if (!cfg.zones.includes(k)) throw 0;
          await near8(note);
          const data = await zones(k);
          state[k] = L.geoJSON(data, {
            pane: k,
            style: { color: c, weight: 2, fillColor: c, fillOpacity: .12, dashArray: k === 'vworld' ? '7 5' : null }, attribution: esc(data.source || ''),
            onEachFeature: (f, l) => { const s = byId.get(f.properties.id); l.bindPopup(`<small>${esc(t)}</small>` + (s ? popup(s) : `<strong>${esc(f.properties.name || '보호구역 확인 필요')}</strong>` + (f.properties.name ? '' : `<span>${esc(t.split(' ')[0])} 자료에 이름이 없어 어느 보호구역인지 잇지 못한 경계입니다.</span>`))); }
          });
        }
        state[k].addTo(m); box.disabled = false; box.checked = true; note.remove();
      } catch { note.textContent = '자료 준비 중'; }
    });

    // ---- 표지판 위치 ----
    (async () => {
      const box = el.querySelector('[data-k=signs]'), note = el.querySelector('[data-n=signs]'), g = L.layerGroup();
      try {
        if (WZ.demo) throw 0;
        await near8(note);
        await script('data/signs.js');
        if (!window.WZ_SIGNS?.length) throw 0;
        const put = () => { // 멀리서 볼 때는 작은 점, 가까이서는 표지판 모양
          g.clearLayers();
          const big = m.getZoom() >= 11;
          WZ_SIGNS.forEach(([id, type, n, lat, lng, err]) => {
            const s = byId.get(id); if (!s) return;
            const post = type === '표주', size = big ? [post ? 12 : 22, 24] : [8, 8];
            L.marker([lat, lng], { title: `${s.name} ${type}`, alt: `${s.name} ${type} ${n}개`, zIndexOffset: 500, icon: L.divIcon({ className: 'signpin' + (big ? post ? ' post' : '' : ' small'), iconSize: size, iconAnchor: big ? [size[0] / 2, 24] : [4, 4], html: big && n > 1 ? `<b>${n}</b>` : '' }) })
              .bindPopup(`<strong>${type} ${n}개</strong><span>${esc(s.name)}</span><small>${err ? `현장조사 약도에서 옮긴 대략적인 위치입니다(오차 약 ${err}m).` : '현장에서 잰 위치입니다.'}</small><a class="btn main" href="${WZ.link('site.html', s.id)}">상세정보 보기</a>`).addTo(g);
          });
        };
        put(); let was = m.getZoom() >= 11;
        m.on('zoomend', () => { const now = m.getZoom() >= 11; if (now !== was) { was = now; put(); } });
        state.signs = g.addTo(m); box.disabled = false; box.checked = true; note.remove();
      } catch { note.textContent = '자료 준비 중'; }
    })();

    draw();
    return {
      leaflet: m,
      show(list, zoom) { rows = list; draw(); const p = list.map(s => place.get(s)).filter(Boolean); if (zoom && p.length) m.fitBounds(L.latLngBounds(p).pad(.2), { maxZoom: 11.5 }); else if (zoom) m.fitBounds(KOREA); }
    };
  };
})();
