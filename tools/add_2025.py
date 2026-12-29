#!/usr/bin/env python3
"""1차년도(2025) 보고서(hwp)의 서울·경기·인천 조사 결과를 extract_2026.py가 만든 자료 엑셀에 더함

사용: python tools/add_2025.py 보고서.hwp 작업폴더/보호구역_자료.xlsx   (olefile 필요)
"""
import io, re, struct, sys, zlib
from pathlib import Path
import olefile, openpyxl
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
from extract_2026 import kind, squash
from form import SHEETS, save_workbook

SIDO = {'1': '서울특별시', '2': '경기도', '3': '인천광역시'}
# 지번 표기가 달라 자동으로 이어지지 않는 곳: 보고서 번호 -> 자료 엑셀의 번호
MANUAL = {'1-1': '291', '1-11': '미부여-408', '1-12': '미부여-409'}


def records(d):
    p = 0
    while p + 4 <= len(d):
        h, = struct.unpack_from('<I', d, p); p += 4
        size = h >> 20
        if size == 0xfff:
            size, = struct.unpack_from('<I', d, p); p += 4
        yield h & 0x3ff, (h >> 10) & 0x3ff, d[p:p + size]
        p += size


def text(b):
    out, i = [], 0
    while i + 1 < len(b):
        c = b[i] | b[i + 1] << 8
        if c >= 32:
            out.append(chr(c)); i += 2
        else:
            i += 2 if c in (0, 10, 13, 24, 25, 26, 27, 28, 29, 30, 31) else 16
    return ''.join(out).replace('\xa0', ' ').strip()


class Hwp:
    def __init__(self, path):
        self.o = olefile.OleFileIO(path)
        flags, = struct.unpack('<I', self.o.openstream('FileHeader').read()[36:40])
        self.packed = flags & 1
        self.bins = []
        for t, _, b in records(self.stream('DocInfo')):
            if t == 18:
                kind_, = struct.unpack_from('<H', b)
                if kind_ & 15 == 1:
                    n, l = struct.unpack_from('<HH', b, 2)
                    self.bins.append((f"BinData/BIN{n:04X}.{b[6:6 + l * 2].decode('utf-16le')}", kind_ >> 4 & 3))
                else:
                    self.bins.append(None)

    def stream(self, name, packed=None):
        d = self.o.openstream(name).read()
        return zlib.decompress(d, -15) if (self.packed if packed is None else packed) else d

    def image(self, n):
        name, mode = self.bins[n - 1]
        return Image.open(io.BytesIO(self.stream(name, self.packed if mode == 0 else mode == 1)))

    def blocks(self, name):
        """본문 문단은 글, 표는 {(행, 열): [줄 또는 사진 번호]}로 돌려줌"""
        out, cells, cur = [], None, None
        for t, lv, b in records(self.stream(name)):
            if t == 77:  # 표
                cells = {}; out.append(cells); cur = None
            elif t == 72 and lv == 2 and cells is not None and len(b) >= 20:
                c, r = struct.unpack_from('<HH', b, 8)
                cur = cells.setdefault((r, c), [])
            elif t == 67:
                s = text(b)
                if lv == 1:
                    cells = cur = None
                    out.append(s)
                elif cur is not None and s:
                    cur.append(s)
            elif t == 85 and cur is not None and len(b) > 73:
                cur.append(struct.unpack_from('<H', b, 71)[0])
        return out


def value(cells, label):
    for (r, c), v in cells.items():
        if v and v[0] == label:
            x = cells.get((r, c + 1), [])
            return ' '.join(str(y) for y in x if isinstance(y, str))
    return ''


def main(report, book):
    h = Hwp(report)
    wb = openpyxl.load_workbook(book)
    ws = wb['보호구역']
    col = {c.value: c.column for c in ws[1]}
    base = [(r, str(ws.cell(r, col['번호']).value), squash(str(ws.cell(r, col['소재지']).value)), ws.cell(r, col['시·도']).value,
             str(ws.cell(r, col['보호구역명']).value)) for r in range(3, ws.max_row + 1)]
    folder = Path(book).parent / '사진'
    sites = []
    for b in h.blocks('BodyText/Section2'):
        m = isinstance(b, str) and re.match(r'(\d-\d+(?:·\d+)?)\. (.+?)\((.+)', b)
        if m:
            sites.append(dict(code=m[1], name=m[2], addr=m[3].rstrip(')'), body=[], part='')); continue
        if sites:
            if isinstance(b, str) and re.match(r'(Ⅱ\.|\d\. (경기도|인천광역시)$)', b):
                sites.append(dict(code='', body=[], part='')); continue
            sites[-1]['body'].append(b)
    sites = [s for s in sites if s['code']]
    missed = []
    for s in sites:
        info = next(b for b in s['body'] if isinstance(b, dict) and value(b, '소재지'))
        sido = SIDO[s['code'][0]]
        words = s['name'].split()
        lot = re.search(r'([가-힣0-9]+[동리가])\s*(산?\s*\d+(?:-\d+)?)', s['addr'])
        key = squash(lot[1] + lot[2]) if lot else None
        hit = [x for x in base if x[3] == sido and key and re.search(re.escape(key) + r'(?![\d-])', x[2])]
        if len(hit) != 1:
            hit = [x for x in base if x[3] == sido and x[4] == ' '.join(w for w in words if w not in ('서울', '경기', '인천'))]
        if s['code'] in MANUAL:
            hit = [x for x in base if x[1] == MANUAL[s['code']]]
        if len(hit) == 1:
            row, number = hit[0][:2]
        else:
            missed.append((s['code'], s['name'], s['addr'][:40], [x[1] for x in hit]))
            number = '25-' + s['code']
            row = ws.max_row + 1
            date, _, area = value(info, '지정일·면적').partition('/')
            for k, v in {'번호': number, '시·도': sido, '시·군·구': s['addr'].split()[1], '소재지': s['addr'], '상태': '확인 필요',
                         '최초 지정연도': (re.findall(r'\d{4}', date) or [''])[0], '지정 사유': value(info, '지정 사유'),
                         '면적(㎢)': float((re.findall(r'[\d.]+', area) or [0])[0]) or None}.items():
                ws.cell(row, col[k], v)
        part = '가'; text_by = {}
        for b in s['body']:
            if isinstance(b, str):
                m = re.match(r'[가-사]\) (.+)$', b)
                if m:
                    part = m[1]
                elif b and not b.startswith(('※', '*', '표 ', '그림 ')):
                    text_by.setdefault(part, []).append(b)
        signs = next((b for b in s['body'] if isinstance(b, dict) and value(b, '설치 여부')), {})
        installed = value(signs, '설치 여부')
        name = ' '.join(w for w in words if w not in ('서울', '경기', '인천'))
        for k, v in {'보호구역명': name, '조사번호': '2025-' + s['code'], '조사연도': '2025', '현장조사일': value(info, '현장조사').replace(' · ', ', '),
                     '대표 환경': '', '개요': '\n'.join(text_by.get('가', []) + text_by.get('대상지 개요', []) + text_by.get('식생', [])[:1]),
                     '관리 현황': value(info, '관리 현황'), '표지판 설치': {'설치됨': '있음'}.get(installed, installed),
                     '표지판 개선 구분': value(signs, '교체 필요'), '표지판 개선 내용': value(signs, '교체 사유').strip('- '),
                     '고찰 및 제안': '\n'.join(text_by.get('고찰 및 제안', []))}.items():
            ws.cell(row, col[k], v or None)
        grade = dict(re.findall(r'([가-힣]+)\(([ⅠⅡ]급)', value(info, '멸종위기종').replace('멸종위기', '')))
        photos = [(v, '위치도', '지도') for c, x in info.items() for v in x if isinstance(v, int)]
        photos += [(v, '보호구역 표지판', '표지판') for x in signs.values() for v in x if isinstance(v, int)]
        for b in s['body']:
            if not isinstance(b, dict):
                continue
            if b.get((0, 0)) == ['분류군']:
                cls = ''
                for left in (0, 4):
                    for r in range(1, 1 + max(k[0] for k in b)):
                        cls = (b.get((r, left)) or [cls])[0] if isinstance((b.get((r, left)) or [cls])[0], str) else cls
                        n = b.get((r, left + 1))
                        if n and cls and not cls.startswith('계'):
                            nm = re.sub(r'\(.*?\)|\*', '', n[0]).strip()
                            wb['관찰종'].append([number, '2025', cls, nm, grade.get(nm, '')])
            elif b is not info and b is not signs:
                for x in b.values():
                    for i, v in enumerate(x):
                        if isinstance(v, int):
                            cap = next((y for y in x[i + 1:] if isinstance(y, str)), '')
                            photos.append((v, cap or '설명 없음', kind(cap)))
        for n, (v, cap, k) in enumerate(photos, 1):
            f = f"2025-{s['code'].replace('·', '-')}_{n:02d}.jpg"
            im = h.image(v).convert('RGB'); im.thumbnail((1280, 1280))
            im.save(folder / f, quality=82)
            wb['사진'].append([number, f, cap, k, 'X' if cap == '설명 없음' else ''])
        m = re.match(r'(-?[\d.]+)점\((.*)\)', value(info, '관리효과성'))
        if m:
            p = dict(re.findall(r'(조류|포유류|식물) (-?\d+)', m[2]))
            wb['전문가평가'].append([number, '2025', *(int(p[k]) if k in p else '' for k in ('조류', '포유류', '식물')), float(m[1])])
        s['count'] = len(photos)
    print('조사지', len(sites), '사진', sum(s['count'] for s in sites))
    for x in missed:
        print('목록과 잇지 못해 새 줄로 더함:', *x)
    save_workbook(wb, book)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
