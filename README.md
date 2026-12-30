# 야생생물 보호구역 정보 관리 사이트

전국 야생생물 보호구역의 기본정보, 등재현황, 사진, 관찰종목록을 보여 주고 현장조사와 관리효과성 평가를 입력하는 사이트

- 공개 주소: https://jwjung1004.github.io/wildlife-zones/
- 예시 화면: 주소 뒤에 `?demo=1`을 붙임(지어낸 자료만 나오고 서버에 저장하지 않음)

## 내 컴퓨터에서 보기

설치할 것 없이 `index.html`을 두 번 누르면 열림. 예시 화면은 `index.html?demo=1`

## 자료가 나오는 곳

1. `data/list.js`(목록에 필요한 요약)와 `data/site/번호.js`(한 곳의 상세)를 씀. 필요한 것만 받으므로 첫 화면이 빨리 뜸
2. 없으면 지금처럼 Supabase의 `sites`, `site_registration`을 읽음
3. 현장에서 입력한 기록은 언제나 Supabase에 저장하고 읽음. 연결이 끊기면 기기에 보관했다가 다시 보냄

## 자료 넣기

`data/form/자료입력양식.xlsx`를 채우고 변환함. 2행에 적는 방법이 있고 `예시_자료.xlsx`는 채운 보기임

```
pip install openpyxl pillow
python tools/build_data.py 보호구역_자료.xlsx --photos 사진 --check      # 빠진 번호, 합계 오류, 없는 사진 검사
python tools/build_data.py 보호구역_자료.xlsx --photos 사진 --out data   # 공개용
```

1·2차년도 보고서와 등재현황 엑셀에서 양식을 채우는 도구: `tools/extract_2026.py`, `tools/add_2025.py`(추가로 `lxml`, `olefile` 필요)

자료를 새로 만들면 글꼴도 다시 줄임(쓰인 글자만 남김): `pip install fonttools brotli` 뒤 `python tools/subset_fonts.py`

## 지도와 경계

배경은 오픈스트리트맵, 그 위에 KDPA와 V-WORLD 경계를 겹침. 배경지도를 받지 못하면 시·도, 시·군·구 경계만 보임

```
pip install pyshp pyproj shapely
python tools/build_zones.py folder 보호구역별_정리 --book 보호구역별_자료목록.xlsx --kdpa KDPA.shp --vworld UM221_압축파일_폴더
```

- `data/zones-kdpa.js`, `data/zones-vworld.js`(경계)와 `data/zones.json`(위치, 면적, 대조 결과)이 나옴. 이어서 `build_data.py`를 다시 실행함
- V-WORLD 자료에는 이름이 없어 읍·면·동과 면적이 한 곳만 맞을 때 이음. 잇지 못한 경계도 지도에는 나옴
- 표지판과 표주의 위치는 양식의 `표지판위치` 시트에서 읽어 `data/signs.js`로 나옴. 지금 값은 2차년도 보고서 약도의 표지판 그림을 경계선에 맞춰 옮긴 것으로 대략적인 위치임. GPS로 잰 값이 있으면 바꿔 적고 오차 칸을 비움
- 경계 자료가 없는 곳은 주소의 읍·면·동으로 대략의 위치만 표시함. 경계는 참고용이며 법적 효력이 없음

## 공개하지 않는 내용

공개용으로 변환할 때 아래 내용은 파일에서 아예 빠짐

- 멸종위기종의 확인 위치, 멸종위기종 이름이 든 문장·사진 설명과 그 사진, 지정 사유 속 멸종위기종 이름. 관찰종 목록에는 이름과 등급을 공개함
- 위치도와 약도(멸종위기종 확인 지점이 표시되어 있음), 번식지·둥지 사진, 사진의 촬영 위치 정보
- 지자체 의견(개선 권고사항, 고찰 및 제안, 표지판 개선 내용은 공개함. 멸종위기종 이름이 든 문장은 빠짐)
- 담당자·조사자 이름, 휴대전화 번호, 전자우편. 담당 부서와 사무실 전화번호는 공개함
- 사람이나 차량 번호가 알아볼 만하게 나온 사진, 군사시설이 나온 사진

숨길 종은 `tools/protected_species.txt`(시행규칙 별표 1)와 양식의 `비공개종` 시트로 정함. 목록을 고치면 `python tools/protected_js.py`를 실행함.
사진은 설명 글로 판단하므로, 공개 전에 사람이 사진을 한 번 훑어보고 뺄 사진은 양식의 `공개` 칸에 X를 적음.

`--internal`을 붙이면 모두 들어간 담당자용이 나옴. 이 파일은 저장소에 올리지 않음(저장소와 사이트가 공개 상태임)

commit changes
