#!/usr/bin/env python3
"""보호구역 경계(SHP)를 지도에 겹칠 파일로 바꿈

  python tools/build_zones.py kdpa 경계.zip --source "한국보호지역 통합DB(KDPA)"
  python tools/build_zones.py vworld 경계.shp --source "국토교통부 브이월드"

결과는 data/zones-kdpa.js, data/zones-vworld.js. 좌표계는 .prj에서 읽고, 없으면 --epsg로 적음(예: 5186)
보호구역별 폴더(1-01_춘천 동면/…_KDPA.shp, …_VWORLD.shp)로 정리된 자료는 한 번에 바꿈
  python tools/build_zones.py folder 보호구역별_정리 --book 보호구역별_자료목록.xlsx
    --kdpa  다른 지역의 KDPA 파일(이름·주소·면적으로 이음), --vworld 시·도별 UM221 압축 파일이 든 폴더(이름이 없어 읍·면·동과 면적으로 이음)
  이때 경계 가운데 위치와 대조 결과를 data/zones.json에 함께 적음. 이어서 build_data.py를 다시 실행할 것
전체 보호지역 파일이면 --only로 고름(기본값: 야생생물·야생동식물·조수 보호구역만 남김)
필요한 것: pip install pyshp pyproj shapely
"""
import argparse, json, re
from pathlib import Path
import pyproj, shapefile
from shapely.geometry import MultiPolygon, Point, mapping, shape
import shapely
from shapely.validation import make_valid
from build_data import matcher, names_file

HERE = Path(__file__).parent


def polygons(g):
    parts = [p for p in getattr(g, 'geoms', [g]) if p.geom_type in ('Polygon', 'MultiPolygon')]
    return MultiPolygon([q for p in parts for q in getattr(p, 'geoms', [p])])


BACK = pyproj.Transformer.from_crs(5179, 4326, always_xy=True).transform


def outline(g, tolerance=None):
    """지도에 그릴 만큼만 점을 줄인 위경도 도형"""
    small = polygons(make_valid(g.simplify(tolerance or min(9, max(2, g.area ** .5 / 900)))))  # 단위 m. 넓은 곳일수록 더 줄임
    ll = shapely.transform(g if small.is_empty else small, BACK, interleaved=False)
    return ll, json.loads(json.dumps(mapping(ll)), parse_float=lambda x: round(float(x), 5))


def save(out, kind, source, features):
    f = Path(out) / f'zones-{kind}.js'
    d = dict(type='FeatureCollection', source=source, features=features)
    f.write_text(f'(window.WZ_ZONES??={{}}).{kind}=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';\n', 'utf-8')
    print(f"{f}: 경계 {len(features)}개, 보호구역과 이어진 것 {sum('id' in x['properties'] for x in features)}개, {f.stat().st_size // 1024}KB")


def same_area(told, km2, slack=.05):
    """고시면적과 도형면적이 같다고 볼 수 있는지. 고시면적이 반올림된 값이면 그 자릿수까지만 봄"""
    digits = len(str(told).split('.')[-1]) if '.' in str(told) else 0
    return bool(told) and (abs(km2 - told) <= told * slack or (digits >= 3 and round(km2, digits) == told))


def folder(a, sites):
    """조사번호별 폴더의 SHP를 읽음. 위치를 고친 KDPA 도형이 있으면 그것을 씀"""
    import openpyxl
    codes = {tidy(s['code']): s['id'] for s in sites if s.get('code')}
    meter = pyproj.Transformer.from_crs(a.epsg or 5186, 5179, always_xy=True).transform
    rows = list(openpyxl.load_workbook(a.book, read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True))
    info = {codes[tidy(r[0])]: dict(zip(rows[0], r)) for r in rows[1:] if r[0] and tidy(r[0]) in codes}
    shapes, loose, guessed = {'kdpa': {}, 'vworld': {}}, [], set()
    clean = lambda g, fn: polygons(make_valid(shapely.transform(g, fn, interleaved=False)))
    for f in sorted(Path(a.path).rglob('*.shp')):
        if '위치오류' in f.stem:
            continue
        code, kind = tidy(f.parent.name.split('_')[0]), 'vworld' if '_VWORLD' in f.stem else 'kdpa'
        if code not in codes:
            print('조사번호가 맞는 보호구역이 없음:', f.name); continue
        with open(f, 'rb') as h:
            g = polygons(shapely.union_all([clean(shape(s.__geo_interface__), meter) for s in shapefile.Reader(shp=h).iterShapes() if s.shapeType]))
        assert not g.is_empty and codes[code] not in shapes[kind], f
        shapes[kind][codes[code]] = g

    words = lambda s: set(re.findall(r'[가-힣\d]+?(?:읍|면|동|리|가)(?=[\s\d(,]|$)', s))
    lots = lambda s: set(re.findall(r'산?\s?\d+(?:-\d+)?', re.sub(r'\d+필지', '', s)))
    if a.kdpa:
        r = shapefile.Reader(a.kdpa, encoding='utf-8', encodingErrors='replace')
        fn = pyproj.Transformer.from_crs(pyproj.CRS.from_wkt(Path(a.kdpa).with_suffix('.prj').read_text()), 5179, always_xy=True).transform
        for sr in r.iterShapeRecords():
            x, g = sr.record.as_dict(), clean(shape(sr.shape.__geo_interface__), fn)
            text, best = x['ORIG_NAME'], []
            for s in sites:
                gu = str(s['sigungu'])
                named = s['name'].replace(' ', '') in text.replace(' ', '')  # 행정구역 이름이 바뀐 곳은 보호구역 이름으로 찾음
                here = gu[:-1] in text and bool(words(s['addr']) & words(text))
                if not named and not here:
                    continue
                score = 2 * same_area(s['area'], x['REP_AREA']) + 2 * bool(lots(s['addr'].split()[-1] if s['addr'] else '') & lots(text)) + 2 * named + here
                best.append((score, s['id']))
            best.sort(reverse=True)
            if best and best[0][0] >= 2 and (len(best) == 1 or best[1][0] < best[0][0]) and best[0][1] not in shapes['kdpa']:
                shapes['kdpa'][best[0][1]] = g
            else:
                print('KDPA 이름을 잇지 못함:', text, best[:3]); loose.append(('kdpa', re.sub(r'\(.*', '', text), g))
    if a.vworld:
        known = shapely.union_all(list(shapes['vworld'].values()))
        whole = {}
        for f in sorted(Path(a.vworld).glob('*.zip')):
            r = shapefile.Reader(str(f), encoding='cp949', encodingErrors='replace')
            for sr in r.iterShapeRecords():
                if sr.shape.shapeType:
                    whole.setdefault(sr.record['MNUM'] or id(sr), []).append(clean(shape(sr.shape.__geo_interface__), meter))
        rest = [g for g in (polygons(shapely.union_all(v)) for v in whole.values()) if g.difference(known).area > .1 * g.area]
        near, spot = {}, pyproj.Transformer.from_crs(4326, 5179, always_xy=True).transform
        for s in sites:
            if s['id'] in shapes['vworld'] or s['id'] in info or not s['at']:
                continue
            k = shapes['kdpa'].get(s['id'])
            for i, g in enumerate(rest):
                hit = k.intersection(g).area > .3 * min(k.area, g.area) if k else s['at'][2] == 1 and g.distance(Point(spot(s['at'][1], s['at'][0]))) < 4000 and same_area(s['area'], g.area / 1e6)
                if hit:
                    near.setdefault(s['id'], []).append(i)
        used = [i for v in near.values() for i in v]
        for key, v in near.items():
            if len(v) == 1 and used.count(v[0]) == 1:
                shapes['vworld'][key] = rest[v[0]]; guessed.add(key)
        done = {near[k][0] for k in guessed}
        loose += [('vworld', '', g) for i, g in enumerate(rest) if i not in done]

    zones, number, by = {}, lambda v: v if isinstance(v, (int, float)) else None, {s['id']: s for s in sites}
    for key in {**shapes['kdpa'], **shapes['vworld']}:
        both = {k: v[key] for k, v in shapes.items() if key in v}
        told, r = by[key]['area'] or 0, info.get(key)
        g = min(both.values(), key=lambda x: abs(x.area / 1e6 - told))  # 고시면적에 가까운 도형의 안쪽 점을 위치로 씀
        p = shapely.transform(g.representative_point(), BACK, interleaved=False)
        box = shapely.transform(shapely.union_all(list(both.values())), BACK, interleaved=False).bounds
        z = dict(at=[round(p.y, 5), round(p.x, 5), 2], box=[round(box[i], 4) for i in (1, 0, 3, 2)], area={k: round(v.area / 1e6, 4) for k, v in both.items()})
        if r:
            z.update(match=number(r['KDPA·V-WORLD 일치율(%)']), result=re.sub(r'\s*\(.*', '', r['경계 대조 결과']),
                     moved='위치 수정' in r['경계 대조 결과'], old='조수보호구' in str(r['V-WORLD 주제도']))
        elif len(both) == 2:
            m = both['kdpa'].intersection(both['vworld']).area / both['kdpa'].union(both['vworld']).area * 100
            z.update(match=m, result='거의 일치' if m >= 95 else '일부 다름' if m >= 85 else '크게 다름')
        if z.get('match') is not None:
            z['match'] = round(z['match'], 1)
        z['guess'] = key in guessed and 'kdpa' not in both
        zones[key] = {k: v for k, v in z.items() if v not in (None, False)}
    for kind, source in (('kdpa', '한국보호지역 통합DB(KDPA) 2025'), ('vworld', '국토교통부 브이월드(V-WORLD) 2026')):
        todo = [(g, dict(id=k)) for k, g in shapes[kind].items()] + [(g, dict(name=n) if n else {}) for k, n, g in loose if k == kind]
        todo.sort(key=lambda x: -x[0].area)  # 작은 곳이 위에 오게 하여 누를 수 있게 함
        save(a.out, kind, source, [dict(type='Feature', properties=p, geometry=outline(g)[1]) for g, p in todo])
    (Path(a.out) / 'zones.json').write_text(json.dumps(zones, ensure_ascii=False, separators=(',', ':')), 'utf-8')
    print('위치와 대조 결과', len(zones), '곳. V-WORLD를 면적으로 이은 곳', len(guessed))


tidy = lambda c: re.sub(r'-0*(?=\d)', '-', str(c).strip())


def convert(path, epsg=None, only='야생|조수', source='', sites=(), encoding='cp949', tolerance=None):
    r = shapefile.Reader(str(path), encoding=encoding, encodingErrors='replace')
    wkt = None
    if not epsg:
        import zipfile
        if str(path).endswith('.zip'):
            z = zipfile.ZipFile(path); prj = [n for n in z.namelist() if n.lower().endswith('.prj')]
            wkt = z.read(prj[0]).decode('utf-8', 'replace') if prj else None
        elif Path(path).with_suffix('.prj').exists():
            wkt = Path(path).with_suffix('.prj').read_text('utf-8', 'replace')
        if not wkt:
            raise SystemExit('좌표계(.prj)가 없음. --epsg로 적어 주세요')
    src = pyproj.CRS.from_epsg(epsg) if epsg else pyproj.CRS.from_wkt(wkt)
    meter = pyproj.Transformer.from_crs(src, 5179, always_xy=True).transform
    secret, features = matcher(names_file()), []
    for sr in r.iterShapeRecords():
        row = {k: str(v).strip() for k, v in sr.record.as_dict().items() if v not in (None, '')}
        if sr.shape.shapeType == 0 or (only and not re.search(only, ' '.join(row.values()))):
            continue
        g = polygons(make_valid(shapely.transform(shape(sr.shape.__geo_interface__), meter, interleaved=False)))
        if g.is_empty:
            continue
        name = next((v for k, v in row.items() if re.search('명칭|구역명|지구명|NAME|NM$|ALIAS|REMARK', k, re.I) and re.search('[가-힣]', v)), '')
        ll, geo = outline(g, tolerance)
        features.append(dict(type='Feature', properties=dict(name='' if secret.search(name) else name), geometry=geo, _g=ll, _t=' '.join(row.values())))
    # 이름·주소 글자가 맞는 곳이 하나뿐이면 보호구역과 이어 줌. 확실하지 않으면 잇지 않음
    for f in features:
        dong = lambda s: re.findall(r'[가-힣]+(?:읍|면|동|리|가)(?=\s)', s['addr'] + ' ')
        hit = [s for s in sites if str(s['sigungu']) in f['_t'] and any(d in f['_t'] for d in dong(s))
               and s.get('at') and f['_g'].distance(Point(s['at'][1], s['at'][0])) < .2]
        if len(hit) == 1:
            f['properties']['id'] = hit[0]['id']
        del f['_g'], f['_t']
    return features


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('kind', choices=['kdpa', 'vworld', 'folder']); p.add_argument('path'); p.add_argument('--epsg', type=int)
    p.add_argument('--book', help='folder일 때 보호구역별_자료목록.xlsx')
    p.add_argument('--kdpa', help='이름이 들어 있는 KDPA .shp'); p.add_argument('--vworld', help='시·도별 UM221 압축 파일이 든 폴더')
    p.add_argument('--only', default='야생|조수'); p.add_argument('--source', default=''); p.add_argument('--encoding', default='cp949')
    p.add_argument('--out', default=str(HERE.parent / 'data'))
    a = p.parse_args()
    read = lambda f: json.loads(f.read_text('utf-8').split('=', 1)[1].rstrip().rstrip(';'))
    if a.kind == 'folder':
        from places import locate  # 경계를 반영하기 전의 읍·면·동 위치로 이음
        found = [read(f) for f in sorted((Path(a.out) / 'site').glob('*.js'))]
        for s in found:
            s['at'] = locate(s['sido'], s['sigungu'], s['addr'])
        folder(a, found)
    else:
        data = Path(a.out) / 'list.js'
        features = convert(a.path, a.epsg, a.only, a.source, read(data)['sites'] if data.exists() else [], a.encoding)
        if not features:
            raise SystemExit('야생생물 보호구역에 해당하는 경계가 없음. --only를 확인해 주세요')
        save(a.out, a.kind, a.source, features)
