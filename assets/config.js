// 저장 서버 설정. review가 true이면 서버에 연결하지 않고 이 기기에만 저장함(검토용)
window.WZ_CONFIG = {
  url: 'https://tutxcagkhybttkrzvoso.supabase.co',
  key: 'sb_publishable_DaKIBL4qkkjOmg26rEYrxQ_LkYnXkQY',
  // 브이월드(vworld.kr) 오픈API 인증키. 넣으면 지도에 V-WORLD 경계가 실시간으로 겹쳐짐. 화면에 드러나는 값이므로 이 사이트 주소로만 쓰도록 등록한 키를 넣음
  vworldKey: '',
  vworldLayer: 'lt_c_um221',
  // data 폴더에 넣어 둔 경계 파일(tools/build_zones.py로 만듦). 예: ['kdpa', 'vworld']
  zones: ['kdpa', 'vworld'],
  review: false
};
