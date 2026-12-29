#!/usr/bin/env python3
"""2차년도(2026) 보고서(hwpx)와 등재현황 엑셀에서 '자료 입력 양식' 엑셀과 사진을 뽑아냄

사용: python tools/extract_2026.py 보고서.hwpx 등재현황.xlsx 작업폴더
결과: 작업폴더/보호구역_자료.xlsx, 작업폴더/사진/*.jpg
"""
import io, re, sys, zipfile
from pathlib import Path
import openpyxl
from lxml import etree
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
from form import new_workbook, save_workbook

H = '{http://www.hancom.co.kr/hwpml/2011/paragraph}'
C = '{http://www.hancom.co.kr/hwpml/2011/core}'
SIDO = {'강원': '강원특별자치도', '충북': '충청북도', '충남': '충청남도', '전북': '전북특별자치도', '전남': '전라남도',
        '경북': '경상북도', '경남': '경상남도', '경기': '경기도', '서울': '서울특별시', '부산': '부산광역시',
        '대구': '대구광역시', '인천': '인천광역시', '광주': '광주광역시', '대전': '대전광역시', '울산': '울산광역시',
        '세종': '세종특별자치시', '제주': '제주특별자치도'}
SHORT = {v: k for k, v in SIDO.items()}
SHORT['전남광주통합특별시'] = None  # 원본 표기에 따라 시·도 열을 우선함

# 소재지 표기가 두 자료에서 달라 자동으로 이어지지 않는 곳: 조사번호 -> 엑셀 소재지에 들어 있는 글자
MANUAL = {'2-10': '용담동 산 18-1', '2-11': '용담동 산 18-1', '2-13': '신봉동 산 12-28', '2-14': '신봉동 산 12-28',
          '3-23': '방우리 415', '6-5': '죽곡리 산 34', '7-3': '태화동 969-3', '8-1': '화암동 산 189',
          '8-2': '청풍동 4수원지', '8-3': '금곡동 산111', '8-4': '용연동 산 354-4'}


def para(p):
    out = []
    for r in p.findall(H + 'run'):
        for e in r:
            if e.tag == H + 't':
                out.append(''.join(e.itertext()))
            elif e.tag == H + 'tbl':
                out.append('\n' + table(e) + '\n')
            elif e.tag == H + 'pic':
                i = e.find('.//' + C + 'img')
                out.append('[IMG %s]' % (i.get('binaryItemIDRef') if i is not None else '?'))
            elif e.tag not in (H + 'secPr', H + 'ctrl'):
                for s in e.iter(H + 'subList'):
                    out.append(' '.join(para(q) for q in s.findall(H + 'p')))
    return ''.join(out)


def table(t):
    rows = []
    for tr in t.findall(H + 'tr'):
        rows.append(' | '.join(' / '.join(x for x in (para(p).strip() for p in tc.find(H + 'subList').findall(H + 'p')) if x)
                               for tc in tr.findall(H + 'tc')))
    return '\n'.join(rows)


def section_text(z, n):
    parser = etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True)
    root = etree.fromstring(z.read(f'Contents/section{n}.xml'), parser)
    return '\n'.join(para(p) for p in root.findall(H + 'p'))


def grab(text, label):
    m = re.search(rf'(?:^|\| ){re.escape(label)} \| (.*?)(?: \| \[IMG.*)?$', text, re.M)
    v = m.group(1).strip() if m else ''
    return '' if v == '-' else v


def lines(text):
    out = []
    for x in text.split('\n'):
        x = x.strip()
        if x and not x.startswith(('[IMG', '그림 ', '표 ')) and ' | ' not in x:
            out.append(x)
    return out


def parse_report(z):
    names = {}
    for m in re.finditer(r'^(\d-\d+) \| (\S+) \| (.+?) \| (.+?) \| (\S+) \| (\S+) \| (.+)$', section_text(z, 1), re.M):
        names[m[1]] = dict(sido=m[2], name=m[3], addr=m[4], area=m[5], year=m[6], reg=m[7])
    text = section_text(z, 2)
    summary = {}
    for m in re.finditer(r'^(\d-\d+) \| ([^|\n]+) \| ([^|\n]+) \| ([^|\n]+) \| (있음|없음[^|\n]*|[^|\n]*) \| ([^|\n]*) \| ([^|\n]*) \| ([^|\n]*) \| ([^|\n]*) \| ([^|\n]*) \| ([^|\n]*)$', text, re.M):
        summary.setdefault(m[1], dict(date=m[3], park=m[6], access=m[7]))
    text = text[:text.index('\nⅡ. 관리현황조사 결과 분석')]
    heads = list(re.finditer(r'^(\d-\d+)\. (.+)$', text, re.M))
    sites = []
    for i, h in enumerate(heads):
        body = text[h.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        body = re.split(r'\n\d\. \S+(?:특별자치도|광역시|특별자치시|도)\n', body)[0]
        marks = [(m.start(), m[1]) for m in re.finditer(r'^([가나다라마바사아])\) .*$', body, re.M)]
        sec = dict.fromkeys('가나다라마바사아', '')
        for j, (s, k) in enumerate(marks):
            part = body[s:marks[j + 1][0] if j + 1 < len(marks) else len(body)]
            sec[k] = part.split('\n', 1)[1] if '\n' in part else ''
        sites.append(dict(code=h[1], sec=sec, **names[h[1]], **summary.get(h[1], dict(date='', park='', access=''))))
    return sites


def photos_of(sec):
    """(사진 id, 설명, 구분) 목록"""
    out = []
    m = re.search(r'\[IMG (\w+)\] \| 소재지', sec['가'])
    if m:
        out.append((m[1], '위치도', '지도'))
    rows = sec['아'].split('\n')
    for a, b in zip(rows, rows[1:]):
        ids = re.findall(r'\[IMG (\w+)\]', a)
        if ids and b.startswith('그림 '):
            out.append((ids[0], '대상지 약도', '지도'))
        elif ids and '[IMG' not in b:
            caps = [x.strip() for x in b.split(' | ')]
            out += [(i, c, kind(c)) for i, c in zip(ids, caps) if c]
    seen, uniq = set(), []
    for x in out:
        if x[0] not in seen:
            seen.add(x[0]); uniq.append(x)
    return uniq


def kind(c):
    if re.search(r'표지판|표주|안내판|안내문|현수막', c):
        return '표지판'
    if re.search(r'흔적|분변|배설물|족적|발자국|식흔|굴$|개체|서식|둥지|번식|로드킬|교란종|군락|군체', c):
        return '생물·흔적'
    return '전경'


def squash(a):
    return re.sub(r'\s|번지|임(?=\d)', '', a)


def main(report, registry, out):
    out = Path(out); (out / '사진').mkdir(parents=True, exist_ok=True)
    z = zipfile.ZipFile(report)
    bins = {Path(n).stem: n for n in z.namelist() if n.startswith('BinData/')}
    sites = parse_report(z)

    ws = openpyxl.load_workbook(registry, data_only=True).worksheets[0]
    regs = [r for r in ws.iter_rows(min_row=5, values_only=True)
            if isinstance(r[6], str) and ('(' in r[6] or '->' in r[6])]
    link = {}
    for s in sites:
        if s['code'] in MANUAL:
            hit = [i for i, r in enumerate(regs) if squash(MANUAL[s['code']]) in squash(r[6].split('->')[0])
                   and SIDO.get(str(r[3]).strip()) == s['sido']]
        else:
            k = squash(s['addr'])
            hit = [i for i, r in enumerate(regs) if any(
                squash(a).startswith(k) and not re.match(r'[\d-]', squash(a)[len(k):]) for a in r[6].split('->'))]
        if len(hit) == 1:
            link[s['code']] = hit[0]
        else:
            print('등재현황과 잇지 못함:', s['code'], s['name'], len(hit))

    wb = new_workbook()
    t = lambda v: '' if v is None else str(v).replace('\xa0', ' ').strip()
    linked = {}
    for c, i in link.items():
        linked.setdefault(i, []).append(c)
    by = {s['code']: s for s in sites}
    count = 0

    def add_reg(key, r):
        def note(*cs):
            return ' / '.join(x for x in (re.sub(r'\s+', ' ', t(r[c])) for c in cs) if x and x != '-')
        wb['등재현황'].append([key, t(r[19]), note(20), t(r[22]), note(23), t(r[26]), note(27), t(r[30]), note(31, 32),
                           t(r[34]), note(35), t(r[41]), note(42), {'0': '일치', 'X': '불일치'}.get(t(r[38]), ''),
                           {'0': '일치', 'X': '불일치'}.get(t(r[39]), '')])

    def add_site(key, s, r):
        r = r or [None] * 60
        sido = s['sido'] if s else SIDO.get(t(r[3]), t(r[3]))
        if s:
            name, addr, area, year = s['name'], s['addr'], s['area'], s['year']
        else:
            raw = t(r[6]).split('->')
            head = re.sub(r'\s+', ' ', raw[0]).strip()
            name = re.sub(r'\s*\(.*$', '', head) if '(' in head else ' '.join(re.sub(r'[\d,].*$', '', head).replace(' 산', '').split())
            name = re.sub(r'^(강원|충북|충남|전북|전남|경북|경남|경기|서울|부산|대구|인천|광주|대전|울산|세종)(특별자치도|특별시|광역시)?\s+(?=\S)', '', name)
            addr = re.sub(r'\s+', ' ', raw[-1]).strip()
            area, year = t(r[8]), t(r[5])
        try:
            area = round(float(area), 3)
        except ValueError:
            area = ''
        sec = s['sec'] if s else dict.fromkeys('가나다라마바사아', '')
        state = '해제' if '해제' in t(r[2]) else '확인 필요' if not t(r[2]) or '확인' in t(r[2]) else '지정'
        overview = [x for x in lines(sec['가']) if not x.startswith(('(등재 오류)', '(현장 비고)', '면적·'))]
        manage = [x for x in lines(sec['다']) if not x.startswith('(현장 관리지수)')]
        sign = grab(sec['나'], '설치 현황')
        day = lambda c: str(r[c].date()) if hasattr(r[c], 'date') else t(r[c])
        gu = {'달성': '달성군', '군위': '군위군'}
        sigungu = '세종특별자치시' if sido.startswith('세종') else addr.split()[1] if len(addr.split()) > 1 else gu.get(t(r[4]), t(r[4]))
        wb['보호구역'].append([key, s['code'] if s else '', name, sido, sigungu, addr, area,
                           year if re.fullmatch(r'\d{4}', str(year)) else '', t(r[9]), t(r[10]), day(11),
                           grab(sec['가'], '지정 사유') or re.sub(r'\s+', ' ', t(r[12])), re.sub(r'\s+', ' ', t(r[13])), state,
                           '2026' if s else '', re.sub(r' / ', ', ', s['date']) if s else '',
                           grab(sec['가'], '대표 환경'), s['park'] if s else '', s['access'] if s else '',
                           '\n'.join(overview), '\n'.join(manage), '\n'.join(lines(sec['라'])),
                           sign, grab(sec['나'], '표지판 상태'), grab(sec['나'], '개선 구분'), grab(sec['나'], '개선 내용'),
                           '\n'.join(lines(sec['사']))])

    def add_survey(key, s):
        nonlocal count
        for label, cls in (('포유류', '포유류'), ('조류', '조류'), ('양서·파충류', '양서·파충류')):
            m = re.search(rf'^\({label}\) \d+종 (?:확인|관찰): (.+)$', s['sec']['마'], re.M)
            for x in re.split(r', (?![^(]*\))', m[1]) if m else []:
                g = re.search(r'\(멸종위기 ?([ⅠⅡ])급\)', x)
                wb['관찰종'].append([key, '2026', cls, re.sub(r'\(.*?\)', '', x).strip(), f'{g[1]}급' if g else ''])
        m = re.search(r'\(현장 관리지수\) ([\d.]+)점/65점\((.+?)\): 표지·인지 ([\d.]+)/20, 현장관리 ([\d.]+)/10, 이용압력 ([\d.]+)/20, 위협요인 ([\d.]+)/15', s['sec']['다'])
        if m:
            wb['현장관리지수'].append([key, '2026', *(float(m[i]) for i in (3, 4, 5, 6, 1)), m[2]])
        m = re.search(r'^조례 \| .*\n(.+) \| (\d+)/50$', s['sec']['바'], re.M)
        if m:
            score = [int(x) if x.isdigit() else '' for x in m[1].split(' | ')]
            op = ' '.join(x for x in lines(s['sec']['바']) if x.startswith('지자체 의견'))
            wb['관리효과성'].append([key, '2026', *score, int(m[2]), op.replace('지자체 의견:', '').strip()])
        for n, (img, cap, k) in enumerate(photos_of(s['sec']), 1):
            if img not in bins:
                continue
            f = f"{s['code']}_{n:02d}.jpg"
            im = Image.open(io.BytesIO(z.read(bins[img]))).convert('RGB')
            im.thumbnail((1280, 1280))
            im.save(out / '사진' / f, quality=82)  # 새로 저장하므로 촬영 위치(EXIF)는 남지 않음
            wb['사진'].append([key, f, cap, k, ''])
            count += 1

    done = set()
    for i, r in enumerate(regs):
        codes = linked.get(i, [])
        num = t(r[0])
        if len(codes) <= 1:
            key = num or (codes[0] if codes else f'미부여-{i + 1}')
            s = by[codes[0]] if codes else None
            add_site(key, s, r); add_reg(key, r)
            if s:
                add_survey(key, s); done.add(s['code'])
        else:
            for c in codes:
                add_site(c, by[c], r); add_reg(c, r); add_survey(c, by[c]); done.add(c)
    for s in sites:
        if s['code'] not in done:
            add_site(s['code'], s, None); add_survey(s['code'], s)
    grades = {(m[1], m[2] + '급') for m in re.finditer(r'([가-힣]+)\(멸종위기 ?([ⅠⅡ])급', section_text(z, 2))}
    for n, g in sorted(grades):
        wb['비공개종'].append([n, g, '2차년도 보고서'])
    save_workbook(wb, out / '보호구역_자료.xlsx')
    print({w.title: w.max_row - 2 for w in wb}, '사진', count)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
