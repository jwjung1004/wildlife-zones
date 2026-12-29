#!/usr/bin/env python3
"""자료 양식 엑셀을 사이트용 자료로 바꿈

공개용:   python tools/build_data.py 보호구역_자료.xlsx --photos 사진 --out data
담당자용: python tools/build_data.py 보호구역_자료.xlsx --photos 사진 --out 폴더 --internal
검사만:   python tools/build_data.py 보호구역_자료.xlsx --check

공개용에는 멸종위기종 기록·사진, 지도, 고찰, 지자체 의견이 아예 들어가지 않음
"""
import argparse, json, re
from datetime import date
from pathlib import Path
from form import read_workbook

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


def build(book, internal=False, kind=None):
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
        if internal:
            s.update(signState=r['표지판 상태'], signNeed=r['표지판 개선 구분'], signHow=r['표지판 개선 내용'],
                     advice=split_lines(r['고찰 및 제안']))
        sites.append(s); by[key] = s
    for r in book['등재현황']:
        if str(r['번호']) in by:
            by[str(r['번호'])]['reg'] = {
                'systems': [[k, str(r[k]), '' if hide(r[k + ' 비고']) else r[k + ' 비고']]
                            for k in ('KDPA', 'K-GeoP', 'SEE:REAL', 'V-WORLD', '토지이음', '생태자연도')],
                'name': r['명칭 일치'], 'law': r['법령 일치']}
    for r in book['관찰종']:
        if str(r['번호']) in by and (internal or not (r['멸종위기 등급'] or hide(r['종명']))):
            by[str(r['번호'])]['species'].append([r['분류'], str(r['종명']).strip(), r['멸종위기 등급'] if internal else ''])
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
    for sheet in ('등재현황', '관찰종', '사진', '현장관리지수', '관리효과성', '전문가평가'):
        bad += [f'{sheet}: 보호구역 시트에 없는 번호 {i}' for i in sorted({str(r['번호']) for r in book[sheet]} - set(ids))]
    for r in book['현장관리지수']:
        if num(r['합계']) != num(sum(num(r[k]) or 0 for k in ('표지·인지', '현장관리', '이용압력', '위협요인'))):
            bad.append(f"현장관리지수: {r['번호']} 합계가 영역 점수의 합과 다름")
    for r in book['관리효과성']:
        if num(r['합계']) != sum(num(v) or 0 for k, v in list(r.items())[2:12]):
            bad.append(f"관리효과성: {r['번호']} 합계가 항목 점수의 합과 다름")
    if photos:
        bad += [f"사진 파일 없음: {r['파일명']}" for r in book['사진'] if not (Path(photos) / r['파일명']).exists()]
    return bad


def write(data, out, photos=None):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    (out / 'site-data.js').write_text('window.WZ_DATA=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';\n', 'utf-8')
    if photos:
        from PIL import Image
        (out / 'photos').mkdir(exist_ok=True)
        for s in data['sites']:
            for f, *_ in s['photos']:
                im = Image.open(Path(photos) / f).convert('RGB'); im.thumbnail((1000, 1000))
                im.save(out / 'photos' / f, quality=78)  # EXIF(촬영 위치 등)는 옮기지 않음


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('book'); p.add_argument('--photos'); p.add_argument('--out', default='data')
    p.add_argument('--internal', action='store_true'); p.add_argument('--check', action='store_true')
    a = p.parse_args()
    book = read_workbook(a.book)
    problems = check(book, a.photos)
    print('\n'.join(problems) or '점검: 이상 없음')
    if not a.check:
        d = build(book, a.internal)
        write(d, a.out, a.photos)
        print(f"{d['kind']}: 보호구역 {len(d['sites'])}, 관찰종 {sum(len(s['species']) for s in d['sites'])}, 사진 {sum(len(s['photos']) for s in d['sites'])}")
