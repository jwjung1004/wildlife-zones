"""자료 입력 양식(엑셀)의 시트와 열 정의. 1행은 열 이름, 2행은 적는 방법, 3행부터 자료"""
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

N = ('번호', '등재현황 목록의 번호, 없으면 조사번호')
Y = ('조사연도', '예: 2026')
SHEETS = {
    '보호구역': [N, ('조사번호', '예: 1-1'), ('보호구역명', '예: 춘천 동면'), ('시·도', '정식 명칭'), ('시·군·구', ''), ('소재지', '대표 지번'),
             ('면적(㎢)', '숫자'), ('최초 지정연도', '예: 1998'), ('지정권자', ''), ('최근 고시번호', ''), ('고시일자', ''), ('지정 사유', ''),
             ('제한사항', ''), ('상태', '지정/해제/확인 필요'), ('조사연도', '조사한 해, 없으면 빈칸'), ('현장조사일', '예: 8. 25., 10. 15.'),
             ('대표 환경', '산림/습지/농경지/기타'), ('공원화', '없음/일부/완전'), ('사람 출입', '미미/주기적/많음'),
             ('개요', '한 줄에 한 문장'), ('관리 현황', '한 줄에 한 문장'), ('위협요인', '한 줄에 한 문장'), ('표지판 설치', '예: 표지판 1개'),
             ('표지판 상태', ''), ('표지판 개선 구분', ''), ('표지판 개선 내용', ''), ('고찰 및 제안', '한 줄에 한 문장. 개선 권고사항에 공개됨')],
    '권고사항': [N, Y, ('분류', '등재/표지판/경계/관리'), ('내용', '짧은 구로 1건씩. 멸종위기종 이름이 든 내용은 공개용에서 빠짐')],
    '등재현황': [N, ('KDPA', 'O/X'), ('KDPA 비고', ''), ('K-GeoP', 'O/X'), ('K-GeoP 비고', ''), ('SEE:REAL', 'O/X/열람불가'), ('SEE:REAL 비고', ''),
             ('V-WORLD', 'O/X'), ('V-WORLD 비고', ''), ('토지이음', 'O/X/열람불가'), ('토지이음 비고', ''), ('생태자연도', 'O/X'), ('생태자연도 비고', ''),
             ('명칭 일치', '일치/불일치'), ('법령 일치', '일치/불일치')],
    '관찰종': [N, Y, ('분류', '포유류/조류/양서·파충류/식물/기타'), ('종명', '국명 1종씩'), ('멸종위기 등급', 'Ⅰ급/Ⅱ급, 아니면 빈칸')],
    '사진': [N, ('파일명', '사진 폴더 안의 이름'), ('설명', ''), ('구분', '전경/표지판/생물·흔적/지도'), ('공개', '비공개로 할 사진만 X')],
    '현장관리지수': [N, Y, ('표지·인지', '0~20'), ('현장관리', '0~10'), ('이용압력', '0~20'), ('위협요인', '0~15'), ('합계', '65점 만점'), ('등급', '우수/보통/미흡/매우 미흡')],
    '관리효과성': [N, Y] + [(x, '0·1·3·5') for x in ('조례', '세부계획', '모니터링', '예산', '전담인력', '사유지', '협력', '주민지원', '인식', '목표상태')]
             + [('합계', '50점 만점'), ('지자체 의견', '담당자용 화면에만 표시'),
                ('담당 부서', '공개됨. 담당자 이름은 적지 않음'), ('담당 연락처', '공개됨. 사무실 번호만 적음')],
    '전문가평가': [N, Y, ('조류', ''), ('포유류', ''), ('식물', ''), ('평균', '1차년도 평가표, 50점 만점 평가와 비교하지 않음')],
    '표지판위치': [N, ('종류', '표지판/표주'), ('수량', '숫자'), ('위도', 'WGS84, 예: 37.88123'), ('경도', 'WGS84, 예: 127.73012'), ('오차(m)', '약도에서 옮긴 값이면 대략의 오차, GPS로 잰 값이면 빈칸'), ('출처', '')],
    '비공개종': [('종명', '관찰종 목록에만 나오고 문장과 사진은 공개 화면에서 제외함'), ('등급', ''), ('근거', '')],
}


def new_workbook():
    wb = openpyxl.Workbook(); wb.remove(wb.active)
    for name, cols in SHEETS.items():
        ws = wb.create_sheet(name)
        ws.append([c for c, _ in cols]); ws.append([h for _, h in cols])
    return wb


def save_workbook(wb, path):
    for ws in wb:
        for c in ws[1]:
            c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='2F6F4F')
        for c in ws[2]:
            c.font = Font(color='666666', size=9); c.fill = PatternFill('solid', fgColor='EEF4F0')
        for i, (name, hint) in enumerate(SHEETS[ws.title], 1):
            L = get_column_letter(i)
            ws.column_dimensions[L].width = 34 if name in ('소재지', '개요', '관리 현황', '위협요인', '표지판 개선 내용', '고찰 및 제안', '지자체 의견', '설명') or '비고' in name else 14
            opts = hint.split('/')
            if 1 < len(opts) and all(len(o) < 9 for o in opts):
                dv = DataValidation(type='list', formula1='"%s"' % ','.join(opts), allow_blank=True, showErrorMessage=False)
                ws.add_data_validation(dv); dv.add(f'{L}3:{L}2000')
        for row in ws.iter_rows():
            for c in row:
                c.alignment = Alignment(vertical='top', wrap_text=c.row > 2 and ws.column_dimensions[c.column_letter].width > 20)
        ws.freeze_panes = 'D3' if ws.title == '보호구역' else 'B3'
    wb.save(path)


def read_workbook(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    out = {}
    for name, cols in SHEETS.items():
        if name == '표지판위치' and name not in wb.sheetnames:  # 이 시트가 없던 때의 파일
            out[name] = []
            continue
        ws = wb[name]
        head = [c.value for c in ws[1]]
        miss = [c for c, _ in cols if c not in head]
        if miss:
            raise SystemExit(f'{name} 시트에 열이 없음: {", ".join(miss)}')
        out[name] = []
        for r in ws.iter_rows(min_row=3, values_only=True):
            if any(v not in (None, '') for v in r):
                out[name].append({h: ('' if v is None else v) for h, v in zip(head, r) if h})
    return out


if __name__ == '__main__':
    import sys
    save_workbook(new_workbook(), sys.argv[1])
