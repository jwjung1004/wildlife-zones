"""주소에서 읍·면·동을 찾아 대략의 위치를 돌려줌. 경계 자료가 없는 보호구역을 지도에 놓을 때 씀

places.json: 행정동 안쪽의 한 점(위도, 경도). 자료 github.com/vuski/admdongkor(MIT), 2026-10-01 기준
"""
import json, re
from pathlib import Path

PLACES = json.loads((Path(__file__).parent / 'places.json').read_text('utf-8'))
MERGED = {'전라남도': '전남광주통합특별시', '광주광역시': '전남광주통합특별시'}


def mean(pts):
    return [round(sum(p[i] for p in pts) / len(pts), 4) for i in (0, 1)]


def locate(sido, gu, addr):
    """[위도, 경도, 1이면 읍·면·동 0이면 시·군·구 기준], 못 찾으면 None"""
    region = PLACES.get(MERGED.get(sido, sido), {})
    gu, addr = str(gu).replace(' ', ''), str(addr)
    near = [v for k, v in region.items() if k.startswith(gu) or len(region) == 1]
    ward = re.search(r'([가-힣]+구)\s', addr.split(gu, 1)[-1][:12]) if gu.endswith('시') else None
    if ward:
        near = [v for k, v in region.items() if k == gu + ward[1]] or near
    if not near:  # 이름이 바뀐 시·군·구
        near = list(region.values())
    for word in re.findall(r'([가-힣]+?\d?(?:읍|면|동))(?=[\s\d(,]|$)', addr):
        hit = [v[word] for v in near if word in v]
        if not hit and word.endswith('동'):  # 법정동은 이름이 같은 행정동(1동, 2동)의 가운데
            stem = re.escape(re.sub(r'\d*동$', '', word))
            hit = [p for v in near for k, p in v.items() if re.fullmatch(rf'{stem}(제?[\d·]+|본)?동', k)]
        if hit:
            return mean(hit) + [1]
    pts = [p for v in near for p in v.values()]
    return mean(pts) + [0] if pts and len(near) < len(region) or len(region) == 1 else None
