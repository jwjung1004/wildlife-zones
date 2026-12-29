-- 이름·연락처와 멸종위기종 기록을 서버에서 막는 설정(제안). Supabase SQL Editor에서 실행함
-- 화면에서 숨기는 것만으로는 부족함: 공개 키가 있으면 누구나 서버에 직접 요청할 수 있음
-- 실행 전 백업하고, 실행 뒤 상세 화면과 세 입력 화면을 확인할 것
begin;

-- 1. 관리효과성 평가: 이름·연락처를 뺀 열만 공개
revoke select on public.management_effectiveness from anon;
grant select (id, site_number, survey_date, local_dept, other_author_type, other_org, c1_ordinance, c2_plan, c2_1_plan_name,
  c3_monitoring, c4_budget, c5_staff, c6_land, c7_cooperation, c8_resident_support, c9_awareness, c10_core_goal,
  total_score, major_complaints, mgmt_note, other_opinion) on public.management_effectiveness to anon;

-- 2. 생물상: 조사자 이름을 빼고, 멸종위기종 행은 공개하지 않음
revoke select on public.biota_survey from anon;
grant select (id, site_number, survey_date, species_name, individual_count, note) on public.biota_survey to anon;

create table if not exists public.protected_species (name text primary key);
alter table public.protected_species enable row level security;
revoke all on public.protected_species from anon;
insert into public.protected_species (name) values
  ('늑대'), ('대륙사슴'), ('무산쇠족제비'), ('물범'), ('반달가슴곰'), ('붉은박쥐'), ('사향노루'), ('산양'),
  ('수달'), ('스라소니'), ('여우'), ('작은관코박쥐'), ('표범'), ('호랑이'), ('담비'), ('물개'),
  ('삵'), ('큰바다사자'), ('토끼박쥐'), ('하늘다람쥐'), ('검독수리'), ('고니'), ('넓적부리도요'), ('노랑부리백로'),
  ('느시'), ('두루미'), ('먹황새'), ('뿔제비갈매기'), ('저어새'), ('참수리'), ('청다리도요사촌'), ('크낙새'),
  ('호사비오리'), ('혹고니'), ('황새'), ('흰꼬리수리'), ('개리'), ('검은머리갈매기'), ('검은머리물떼새'), ('검은머리촉새'),
  ('검은목두루미'), ('고대갈매기'), ('긴꼬리딱새'), ('긴점박이올빼미'), ('까막딱다구리'), ('노랑부리저어새'), ('독수리'), ('따오기'),
  ('뜸부기'), ('매'), ('무당새'), ('물수리'), ('벌매'), ('붉은가슴흰죽지'), ('붉은배새매'), ('붉은어깨도요'),
  ('붉은해오라기'), ('뿔쇠오리'), ('뿔종다리'), ('새매'), ('새호리기'), ('섬개개비'), ('솔개'), ('쇠검은머리쑥새'),
  ('쇠제비갈매기'), ('수리부엉이'), ('시베리아흰두루미'), ('알락개구리매'), ('알락꼬리마도요'), ('양비둘기'), ('올빼미'), ('재두루미'),
  ('잿빛개구리매'), ('조롱이'), ('참매'), ('청호반새'), ('큰고니'), ('큰기러기'), ('큰덤불해오라기'), ('큰뒷부리도요'),
  ('큰말똥가리'), ('팔색조'), ('항라머리검독수리'), ('흑기러기'), ('흑두루미'), ('흑비둘기'), ('흰목물떼새'), ('흰이마기러기'),
  ('흰죽지수리'), ('비바리뱀'), ('수원청개구리'), ('고리도롱뇽'), ('구렁이'), ('금개구리'), ('남생이'), ('맹꽁이'),
  ('표범장지뱀'), ('감돌고기'), ('꼬치동자개'), ('남방동사리'), ('모래주사'), ('미호종개'), ('얼룩새코미꾸리'), ('여울마자'),
  ('임실납자루'), ('좀수수치'), ('퉁사리'), ('흰수마자'), ('가는돌고기'), ('가시고기'), ('꺽저기'), ('꾸구리'),
  ('다묵장어'), ('돌상어'), ('둑중개'), ('묵납자루'), ('버들가지'), ('부안종개'), ('새미'), ('어름치'),
  ('연준모치'), ('열목어'), ('칠성장어'), ('큰줄납자루'), ('한강납줄개'), ('한둑중개'), ('닻무늬길앞잡이'), ('붉은점모시나비'),
  ('비단벌레'), ('산굴뚝나비'), ('상제나비'), ('수염풍뎅이'), ('장수하늘소'), ('큰홍띠점박이푸른부전나비'), ('깊은산부전나비'), ('노란잔산잠자리'),
  ('대모잠자리'), ('두점박이사슴벌레'), ('뚱보주름메뚜기'), ('멋조롱박딱정벌레'), ('물방개'), ('물장군'), ('불나방'), ('소똥구리'),
  ('쌍꼬리부전나비'), ('애기뿔소똥구리'), ('여름어리표범나비'), ('왕은점표범나비'), ('윤조롱박딱정벌레'), ('은줄팔랑나비'), ('참호박뒤영벌'), ('창언조롱박딱정벌레'),
  ('큰자색호랑꽃무지'), ('한국꼬마잠자리'), ('홍줄나비'), ('귀이빨대칭이'), ('두드럭조개'), ('거제외줄달팽이'), ('기수갈고둥'), ('대추귀고둥'),
  ('물거미'), ('붉은발말똥게'), ('염주알다슬기'), ('울릉도달팽이'), ('참달팽이'), ('칼세오리옆새우'), ('흰발농게'), ('광릉요강꽃'),
  ('금자란'), ('나도풍란'), ('만년콩'), ('비자란'), ('암매'), ('제주고사리삼'), ('죽백란'), ('탐라란'),
  ('털복주머니란'), ('풍란'), ('한라솜다리'), ('한란'), ('가는동자꽃'), ('가시연'), ('가시오갈피나무'), ('각시수련'),
  ('개가시나무'), ('갯봄맞이꽃'), ('검은별고사리'), ('구름병아리난초'), ('기생꽃'), ('끈끈이귀개'), ('나도범의귀'), ('나도승마'),
  ('나도여로'), ('날개하늘나리'), ('넓은잎제비꽃'), ('노랑만병초'), ('노랑붓꽃'), ('눈썹고사리'), ('단양쑥부쟁이'), ('대성쓴풀'),
  ('대청부채'), ('대흥란'), ('독미나리'), ('두잎약난초'), ('매화마름'), ('무주나무'), ('물고사리'), ('물석송'),
  ('방울난초'), ('백부자'), ('백양더부살이'), ('백운란'), ('복주머니란'), ('분홍장구채'), ('산분꽃나무'), ('산작약'),
  ('삼백초'), ('새깃아재비'), ('서울개발나물'), ('석곡'), ('선모시대'), ('선제비꽃'), ('섬개야광나무'), ('섬시호'),
  ('섬현삼'), ('세뿔투구꽃'), ('손바닥난초'), ('솔잎난'), ('순채'), ('신안새우난초'), ('애기송이풀'), ('연잎꿩의다리'),
  ('왕제비꽃'), ('으름난초'), ('자주땅귀개'), ('장백제비꽃'), ('전주물꼬리풀'), ('정향풀'), ('제비동자꽃'), ('제비붓꽃'),
  ('조름나물'), ('죽절초'), ('지네발란'), ('진노랑상사화'), ('차걸이란'), ('참닻꽃'), ('참물부추'), ('초령목'),
  ('칠보치마'), ('콩짜개란'), ('큰바늘꽃'), ('파초일엽'), ('피뿌리풀'), ('한라송이풀'), ('한라옥잠난초'), ('한라장구채'),
  ('해오라비난초'), ('혹난초'), ('홍월귤'), ('화경솔밭버섯'), ('새흘리기'), ('새홀리기')
on conflict do nothing;

create or replace function public.is_protected(species text, memo text) returns boolean
language sql stable security definer set search_path = public as $$
  select coalesce(memo, '') ~ '멸종\s*위기' or exists (
    select 1 from protected_species p
    where trim(species) = p.name
       or (length(p.name) > 1 and not (p.name = '조롱이' and species like '%황조롱이%')
           and coalesce(species, '') || ' ' || coalesce(memo, '') like '%' || p.name || '%'));
$$;

alter table public.biota_survey enable row level security;
drop policy if exists hide_protected_species on public.biota_survey;
create policy hide_protected_species on public.biota_survey as restrictive for select to anon
  using (not public.is_protected(species_name, note));

commit;

-- 되돌리기
-- grant select on public.management_effectiveness, public.biota_survey to anon;
-- drop policy hide_protected_species on public.biota_survey;
