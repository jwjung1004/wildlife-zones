#!/usr/bin/env python3
"""자료 양식 엑셀을 사이트용 자료로 바꿈

공개용:   python tools/build_data.py 보호구역_자료.xlsx --photos 사진 --out data
담당자용: python tools/build_data.py 보호구역_자료.xlsx --photos 사진 --out 폴더 --internal
검사만:   python tools/build_data.py 보호구역_자료.xlsx --check

공개용에는 멸종위기종의 사진·문장(관찰종 목록에는 이름과 등급만 넣음), 약도, 지자체 의견이 아예 들어가지 않음
"""
import argparse, json, re
from datetime import date
from pathlib import Path
from form import read_workbook
from places import locate

ORDER = '서울특별시 부산광역시 대구광역시 인천광역시 광주광역시 대전광역시 울산광역시 세종특별자치시 경기도 강원특별자치도 충청북도 충청남도 전북특별자치도 전라남도 경상북도 경상남도 제주특별자치도'.split()
HERE = Path(__file__).parent
PARTICLE = '(?:외|이|가|은|는|을|를|와|과|의|도|류|등)?'


def names_file():
    return [n for line in (HERE / 'protected_species.txt').read_text('utf-8').splitlines()
            if not line.startswith('#') for n in line.split()]


def matcher(names):
    short = [n for n in names if len(n) == 1]
    long = sorted((n for n in names if len(n) > 1), key=len, reverse=True)
    pat = '|'.join(('(?<!황)' if n == '조롱이' else '') + re.escape(n) for n in long) or r'(?!)'
    if short:  # '매', '삵'은 다른 낱말 속 글자와 겹치므로 따로 떨어져 있을 때만 봄
        pat += rf'|(?<![가-힣])(?:{"|".join(short)}){PARTICLE}(?![가-힣])'
    return re.compile(pat + r'|멸종\s*위기')


def split_lines(v):
    return [x.strip() for x in str(v).split('\n') if x.strip()]


def office(v):
    """사무실 전화번호만 남김. 휴대전화 번호와 전자우편은 공개 자료에 넣지 않음"""
    m = re.search(r'(?<!\d)\(?(0(?!1)\d{1,2})\)?[-.\s]*(\d{3,4})[-.\s]*(\d{4})(?!\d)', str(v))
    return '-'.join(m.groups()) if m else ''


def num(v):
    try:
        f = float(v)
        return int(f) if f == int(f) else f
    except (TypeError, ValueError):
        return None


def registry_advice(reg):
    miss = [k for k, v, _ in reg['systems'] if v == 'X']
    shut = [k for k, v, _ in reg['systems'] if v and v != 'X' and not v.startswith('O')]
    out = [f'{", ".join(miss)} 미등재, 등재 필요'] * bool(miss) + [f'{", ".join(shut)} 등재 여부 확인 필요'] * bool(shut)
    wrong = [n for n, k in (('명칭', 'name'), ('근거 법령', 'law')) if reg[k] == '불일치']
    if wrong:
        out.append(f'토지이음 {"·".join(wrong)} 수정 필요')
    return {'등재': out} if out else {}


def build(book, internal=False, kind=None, zones=None):
    zones = {k: dict(v) for k, v in (zones or {}).items()}
    secret = matcher(names_file() + [str(r['종명']).strip() for r in book['비공개종'] if r['종명']])
    hide = (lambda s: False) if internal else (lambda s: bool(secret.search(str(s))))
    clean = lambda v: [x for x in split_lines(v) if not hide(x)]

    def reason(v):
        """지정 사유·제한사항에서는 해당 종 이름만 덜어 냄"""
        v = str(v)
        if not hide(v):
            return v
        v = re.sub(rf'[^,·.()、◦\s]*(?:{secret.pattern})[^,·.()、◦]*[,·.、]?\s*', '', v)
        v = re.sub(r'[,·、\s]*\)', ')', re.sub(r'\(\s*\)', '', v)).strip(' ,·、')
        return '' if hide(v) or v.startswith('(') else v

    sites, by = [], {}
    for r in book['보호구역']:
        key = str(r['번호'])
        s = dict(id=key, code=r['조사번호'], name=r['보호구역명'], sido=r['시·도'], sigungu=r['시·군·구'], addr=r['소재지'],
                 area=num(r['면적(㎢)']), year=str(r['최초 지정연도']), by=r['지정권자'], notice=r['최근 고시번호'],
                 noticeDate=str(r['고시일자']), reason=reason(r['지정 사유']), limits=reason(r['제한사항']), state=r['상태'],
                 surveyed=str(r['조사연도']), dates=r['현장조사일'], env=r['대표 환경'], park=r['공원화'], access=r['사람 출입'],
                 overview=clean(r['개요']), manage=clean(r['관리 현황']), threat=clean(r['위협요인']), sign=str(r['표지판 설치']).split(' | ')[0],
                 species=[], photos=[])
        s.update(signState='' if hide(r['표지판 상태']) else r['표지판 상태'], signNeed='' if hide(r['표지판 개선 구분']) else r['표지판 개선 구분'],
                 signHow=clean(r['표지판 개선 내용']), advice=clean(r['고찰 및 제안']), rec={}, recYear='')
        zone = zones.get(key) or {}  # 경계가 있으면 그 안쪽 점(2), 없으면 읍·면·동(1)이나 시·군·구(0)의 대략적인 위치
        s['at'] = zone.pop('at', None) or locate(s['sido'], s['sigungu'], s['addr'])
        s['zone'] = zone
        sites.append(s); by[key] = s
    for r in book['등재현황']:
        if str(r['번호']) in by:
            by[str(r['번호'])]['reg'] = {
                'systems': [[k, str(r[k]), '' if hide(r[k + ' 비고']) else r[k + ' 비고']]
                            for k in ('KDPA', 'K-GeoP', 'SEE:REAL', 'V-WORLD', '토지이음', '생태자연도')],
                'name': r['명칭 일치'], 'law': r['법령 일치']}
    for r in book['권고사항']:
        s = by.get(str(r['번호']))
        if s and not hide(r['내용']):
            s['rec'].setdefault(r['분류'], []).append(str(r['내용'])); s['recYear'] = str(r['조사연도'])
    for s in sites:  # 보고서 권고가 없는 곳은 등재현황에서 확인된 것만 알림
        if not s['recYear'] and s.get('reg'):
            s['rec'] = registry_advice(s['reg'])
    for r in book['관찰종']:
        if str(r['번호']) in by:  # 멸종위기종도 이름과 등급은 공개함. 확인 위치는 양식에 없음
            by[str(r['번호'])]['species'].append([r['분류'], str(r['종명']).strip(), r['멸종위기 등급']])
    for r in book['표지판위치']:
        if str(r['번호']) in by:
            by[str(r['번호'])].setdefault('signs', []).append([r['종류'], num(r['수량']) or 1, num(r['위도']), num(r['경도']), num(r['오차(m)']) or 0])
    seen = {str(r['종명']).strip() for r in book['관찰종']}
    for r in book['사진']:
        if r['구분'] == '전경' and str(r['설명']).strip() in seen:
            r['구분'] = '생물·흔적'
        private = str(r['공개']).upper() == 'X' or r['구분'] == '지도' or hide(r['설명']) or re.search('번식|둥지', str(r['설명']))
        if str(r['번호']) in by and (internal or not private):
            by[str(r['번호'])]['photos'].append([r['파일명'], r['설명'], r['구분']])
    for r in book['현장관리지수']:
        if str(r['번호']) in by:
            by[str(r['번호'])]['index'] = dict(year=str(r['조사연도']), parts=[num(r[k]) for k in ('표지·인지', '현장관리', '이용압력', '위협요인')],
                                             total=num(r['합계']), grade=r['등급'])
    for r in book['관리효과성']:
        if str(r['번호']) in by:
            by[str(r['번호'])]['mee'] = dict(year=str(r['조사연도']), scores=[num(r[k]) for k in (
                '조례', '세부계획', '모니터링', '예산', '전담인력', '사유지', '협력', '주민지원', '인식', '목표상태')], total=num(r['합계']),
                dept=str(r['담당 부서']).strip(), tel=office(r['담당 연락처']), **({'opinion': r['지자체 의견']} if internal else {}))
    for r in book['전문가평가']:
        if str(r['번호']) in by:
            by[str(r['번호'])]['expert'] = dict(year=str(r['조사연도']), parts=[num(r[k]) for k in ('조류', '포유류', '식물')], total=num(r['평균']))
    order = ORDER + [s['sido'] for s in sites]
    sites.sort(key=lambda s: order.index(s['sido']))
    return dict(kind=kind or ('internal' if internal else 'public'), built=date.today().isoformat(), sites=sites)


def check(book, photos=None):
    bad = []
    ids = [str(r['번호']) for r in book['보호구역']]
    bad += [f'번호가 겹침: {i}' for i in sorted({i for i in ids if ids.count(i) > 1})]
    for sheet in ('등재현황', '권고사항', '관찰종', '사진', '현장관리지수', '관리효과성', '전문가평가', '표지판위치'):
        bad += [f'{sheet}: 보호구역 시트에 없는 번호 {i}' for i in sorted({str(r['번호']) for r in book[sheet]} - set(ids))]
    for r in book['현장관리지수']:
        if num(r['합계']) != num(sum(num(r[k]) or 0 for k in ('표지·인지', '현장관리', '이용압력', '위협요인'))):
            bad.append(f"현장관리지수: {r['번호']} 합계가 영역 점수의 합과 다름")
    for r in book['표지판위치']:
        if not (33 < (num(r['위도']) or 0) < 39 and 124 < (num(r['경도']) or 0) < 132):
            bad.append(f"표지판위치: {r['번호']} 좌표가 우리나라 밖이거나 비어 있음")
    for r in book['관리효과성']:
        if num(r['합계']) != sum(num(v) or 0 for k, v in list(r.items())[2:12]):
            bad.append(f"관리효과성: {r['번호']} 합계가 항목 점수의 합과 다름")
    if photos:
        bad += [f"사진 파일 없음: {r['파일명']}" for r in book['사진'] if not (Path(photos) / r['파일명']).exists()]
    return bad


def file_id(key):
    """주소에 쓰기 쉬운 파일 이름"""
    return str(key).replace('미부여', 'n')


def brief(s):
    """목록, 지도, 통계에 필요한 것만 추림"""
    out = {k: s[k] for k in ('id', 'name', 'sido', 'sigungu', 'addr', 'area', 'state', 'surveyed', 'at')}
    if s.get('reg'):
        out['r'] = [v for _, v, _ in s['reg']['systems']]
    if s.get('index'):
        out['grade'] = s['index']['grade']
    if s['rec'] or s['signHow']:
        out['need'] = [k for k in ('등재', '표지판', '경계', '관리') if k in s['rec'] or k == '표지판' and s['signHow']]
    if s.get('index') or s.get('mee') or s.get('expert'):
        out['ev'] = 1
    if s['species']:
        out['sp'] = '|'.join(dict.fromkeys(x[1] for x in s['species']))
    pic = next((p for p in s['photos'] if p[2] == '전경'), (s['photos'] or [None])[0])
    if pic:
        out['pic'] = pic[0]
    return out


def write(data, out, photos=None):
    """list.js(모든 곳의 요약)와 site/번호.js(한 곳의 상세)로 나누어 첫 화면이 빨리 뜨게 함"""
    out = Path(out); (out / 'site').mkdir(parents=True, exist_ok=True)
    js = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    keep = {file_id(s['id']) + '.js' for s in data['sites']}
    for f in (out / 'site').glob('*.js'):
        if f.name not in keep:
            f.unlink()
    (out / 'list.js').write_text('window.WZ_LIST=' + js({**data, 'sites': [brief(s) for s in data['sites']]}) + ';\n', 'utf-8')
    (out / 'signs.js').write_text('window.WZ_SIGNS=' + js([[s['id'], *x] for s in data['sites'] for x in s.get('signs', [])]) + ';\n', 'utf-8')
    for s in data['sites']:
        (out / 'site' / (file_id(s['id']) + '.js')).write_text('window.WZ_SITE=' + js(s) + ';\n', 'utf-8')
    if photos:
        from PIL import Image
        (out / 'photos').mkdir(exist_ok=True); (out / 'thumbs').mkdir(exist_ok=True)
        for s in data['sites']:
            cover = brief(s).get('pic')
            for f, *_ in s['photos']:
                im = Image.open(Path(photos) / f).convert('RGB'); im.thumbnail((1000, 1000))
                im.save(out / 'photos' / f, quality=78)  # EXIF(촬영 위치 등)는 옮기지 않음
                if f == cover:  # 목록에 쓰는 작은 사진
                    im.thumbnail((300, 300)); im.save(out / 'thumbs' / f, quality=72)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('book'); p.add_argument('--photos'); p.add_argument('--out', default='data')
    p.add_argument('--internal', action='store_true'); p.add_argument('--check', action='store_true')
    a = p.parse_args()
    book = read_workbook(a.book)
    problems = check(book, a.photos)
    print('\n'.join(problems) or '점검: 이상 없음')
    if not a.check:
        near = Path(a.out) / 'zones.json'  # build_zones.py가 만든 경계 위치와 대조 결과
        d = build(book, a.internal, zones=json.loads(near.read_text('utf-8')) if near.exists() else None)
        write(d, a.out, a.photos)
        print(f"{d['kind']}: 보호구역 {len(d['sites'])}, 관찰종 {sum(len(s['species']) for s in d['sites'])}, 사진 {sum(len(s['photos']) for s in d['sites'])}, 표지판 위치 {sum(len(s.get('signs', [])) for s in d['sites'])}")
