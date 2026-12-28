# 네이버 구역 진행 (R18)

전체 총괄이 이 글만 보고 어디까지 됐는지 안다. 작업이 끝날 때마다 한 줄 적고, 한 시간에 한 번은 커밋하고 올린다.

## 지금 하는 것 · 다음에 할 것

- **끝났다.** 덩이 넷(naver_act · naver_desk · naver_dock · naver) 모두 끝 확인을 마쳤다. `area_gate.py <스위치> --skip smoke` 가 저마다 '통과 12 · 실패 0 · 도구 없음 0 · 건너뜀 2'이고 종료 0 이다. 기능 목록도 531줄 모두 찼다.
- 마지막 시험: `tests/areas/naver` 1616개 통과. 옛 목록 넷을 새 코드로 돌려 naver 747 · naver_desk 992 · naver_act 838 · naver_dock 181개 모두 통과(옛 함수가 돈 시험 0).
- `smoke_select.py --since-ref 123bc64b0 --run`: 29958개 통과, 35개 실패. 셋은 이 구역 탓이라 고쳤다(스크립트 둘을 문서마다 한 번만 도는 묶음으로 옮김 · HTML 허용 표 · 정산 쓰기 허용 목록). 나머지 32개는 이 구역과 상관없다. 가드 시험 29개는 클라우드에서만 물음 대신 거절이라 걸리고(`CLAUDE_CODE_REMOTE` 를 끄면 모두 통과), 셋(`test_settlement_channel_export_scope` · `test_outbound_watch` · `test_cs_case_memory_pg`)은 바탕 `123bc64b0` 에서도 똑같이 걸린다.
- 듣기를 고친 뒤(`f2adb71a5`) naver_desk · naver_dock 의 끝 확인도 다시 '통과 12 · 실패 0'이다.
- 스위치를 바꾸는 순간(`switch_moment.py`): naver_desk · naver_act · naver 는 네 가지 모두 같다. naver_dock 은 세 번 돌려 다름 3 · 2 · 3 이 나왔는데, 네이버 창 탓이 아니다. 주문 화면의 규격 계산기(`static/js/orders/erp-spec-calc.js`, 옛 코드)가 열리는 순간 품목 줄이 이미 그려져 있을 때만 `/api/wdcalculator/*` 셋을 부른다. 그래서 옛 코드만 켠 기준도 613 · 616 · 613줄, 새 코드만 켠 기준도 616 · 616 · 613줄로 흔들리고, 네 가지 가운데 '그 자리에 있음 · 옛 → 새'만 우연히 세 번 다 어긋났다. 그 셋과 파비콘, 창 높이 19픽셀(계산기 단추가 붙었는지에 따라 바뀜) 말고 다른 것은 없다.
- 나란히 찍기(`side_by_side.py`): 네 스위치 모두 '다른 장면 0'이다.
- 옛것과 견준 결과: naver_act 는 화면 · 주소 · 누르기 모두 같다. naver_dock 은 화면이 같고, 누르기에서 하나만 다르다(저장 실패를 콘솔에 남기는 것. 일부러 뒀다). naver 는 누르기가 같고, 쓰는 주소는 답이 같고 SQL 횟수만 늘었다. naver_desk 는 화면과 누르기가 모두 같다(`lists` · `send` 는 하나씩 다시 돌려 같아졌다). 듣기를 고친 뒤 다시 견줘도 naver_desk 는 아홉 갈래 모두 같고, naver_dock 은 그 콘솔 줄만 다르다.
- 기능 목록 `naver.md` 는 '새 위치'와 '확인'이 531줄 모두 찼다. `feature_match.py naver naver_desk naver_act naver_dock --list naver --seen <폴더>` 종료 0. 화면을 돌려 본 것이 399줄, 드물게 나오는 단추 · 정산 · 일꾼 작업은 그 자리를 지나는 시험 이름을 적었다. 시험이 없던 것 넷(재결제 '받음 처리' · '되돌리기', 지난 주문 모으기와 정산 받아 오기 작업)은 시험을 더했다.
- 갈림 줄은 다섯 자리에 넣었다(아래 표). `operator_required` 로 바꿀 자리는 없다: 관리자 실행 화면은 모두 그 회사의 네이버 가게 자료를 받고 고치는 일이라 회사 관리자가 봐야 한다.
- 서버 다듬기는 모두 끝났다(d5a · a4 포함). 작업대 주소가 새 템플릿을 그린다. 옛 시험 992개가 도는 동안 그려진 화면 472장을 옛 템플릿과 나란히 그려 글자까지 같은 것을 봤다. 남는 시험은 `tests/areas/naver/test_twin_u1.py`.
- 네이버 창(v1) 끝: 견줌 시험 79개, `moved_same naver_dock` ts · css · html 모자람 0. 실측 화면의 발송 띠(v2) 끝: 견줌 시험 74개.
- 옛 시험 가운데 준비 줄을 더한 것 하나: `tests/services/integrations/test_naver_triage_count_singleflight.py`(이미 센 수를 새 배지에도 남긴다). 확인하는 줄은 그대로다.
- 작업대 스크립트(`frontend/naver_desk`)는 끝났다. 옛 스크립트와 나란히 눌러 견주는 시험 139개(`tests/frontend/naver_desk`), `moved_same --kind ts` 모자람 0, build · check 종료 0.
- a3(붙이고 떼기 · 남은 주문 버리기 · 다시 결제 주소) 끝: 견줌 시험 92개, 옛 시험 838개가 새 코드로 초록이다.
- a12(만들기 · 담당 · 다시 읽기 · 발송 주소) 끝: 견줌 시험 35개, 옛 시험 838개가 새 코드로 초록이다. `test_rev_99.py` 의 수는 옮긴 사본 다섯 자리만큼 39 → 44 로 올렸다.
- **다음에 할 것**: 이 구역이 할 일은 없다. 전체 총괄이 할 일은 아래에 적힌 대로다(미리 데우는 템플릿 셋, 옛 파일에 이름만 남기기, 스위치 켜기). 일부러 틀리게 고쳐 시험이 빨개지는지 본 것 가운데 c4 48곳 · j1 · j3 · s1 · j2 일부 · d1 · d3 · d4a · d6 · k1a 일부는 돌리지 않았다.
- 검토만 하는 일꾼(r1a~r3b)은 부르지 않는다. 지침서가 바뀌어 넓은 검토는 전체 총괄이 한다.
- 일꾼 지시 글은 `docs/plans/areas/naver-briefs/` 에 있다. 컴퓨터가 바뀌면 `/tmp/naver-briefs/` 로 옮겨 쓴다.

## 지금

- 12-25 클라우드 총괄이 시작했다. 컴퓨터 준비를 마쳤다(`cloud_ready.sh` 종료 0, `APP_OK`, 선반에서 못 찾은 파일 0).
- R18-p1 끝: 합친 표대로 새 파일 109개를 만들었다. `same_code.py` 종료 0(함수 · 클래스 565개, 상수 278개 모두 같음), `APP_OK`, 새 view 40개(7 · 9 · 23 · 1), `test_new_areas.py` 49개 통과. 옛 파일은 고치지 않았고 스위치는 꺼져 있다.
- R18-p2 끝: 옛 함수와 새 함수를 같은 자료로 불러 답 · 저장한 것 · 네이버로 나간 요청을 견주는 틀 `tests/support/naver_twin.py`(시험 27개).
- R18-p3 끝: 옛 네이버 시험 184개 파일을 한 줄도 고치지 않고 새 코드로 돌린다(`tests/support/naver_old_names.py`). 그래서 시험의 바꿔치기 줄을 고치는 p4 는 할 일이 없어졌다.
- R18-c1 끝: 주문 값 계산. 견줌 시험 14개, 틀린 사본 303곳 가운데 하나만 살아남았고 뜻이 같은 사본이다(`round()` 가 이미 정수라 `int()` 를 빼도 같다).
- R18-j1 끝: 붙일 주문 찾기 · 다시 결제한 옛 주문. 견줌 시험 34개, 옛 시험 299개 통과.

| 덩이(스위치) | 주소 | 상태 |
|---|---|---|
| `naver_dock` | 1 | 끝 확인 통과(스위치는 꺼져 있음) |
| `naver_desk` | 9 | 끝 확인 통과(스위치는 꺼져 있음) |
| `naver` | 7 | 끝 확인 통과(스위치는 꺼져 있음) |
| `naver_act` | 23 | 끝 확인 통과(스위치는 꺼져 있음) |

## 정한 것과 까닭

- 작업대 화면의 '목록에 없는 집' 표시: 옛 스크립트는 시작할 때 서버가 그린 표시를 읽지만, `defer` 로 실려 바로 뒤의 선언이 그 값을 지운다. 그래서 새 코드도 거짓으로 시작한다.
- `/admin/naver-ingest` 는 셸이 갈아 끼우는 주소가 아니라서 켤 때 붙인 듣기를 떼지 않는다.
- 계획서의 p1 은 `areas.py` · `new_areas.py` 에 줄을 더하라고 하지만, 안내서를 따라 고치지 않는다. 폴더를 만들면 저절로 달린다.
- 이름 표는 안내서대로 스위치마다 `tests/support/<스위치>_paths.py` 에 둔다. 계획서는 `naver_paths.py` 하나로 적었다.
- z1~z5(옛 파일을 이름만 남기는 파일로 바꾸기)는 켜는 단계라 만들지 않고 남겨 둔다.

## 남은 것

- 마무리 때 한 번에 할 것(전체 총괄이 보낸 것, 바탕 `51f9058ae`):
  1. 새 코드 설명글의 옛 작업 번호를 지우고, 영어 설명글과 만든 사람만 아는 말을 쉬운 우리말로 고친다. `clean_area` 가 번호를 잡는다.
  2. 새 코드 · 시험 · 준비물 · 설명글의 사람 이름을 지어낸 이름(홍길동 · 김철수 · 이영희)으로 바꾼다.
  3. 프로그램 자체를 돌보는 화면이 있으면 `operator_required` 로 막는다. `role_required(["ADMIN"])` 이 붙은 파일 다섯(`naver` 의 admin · run · backfill, `naver_act` 의 refresh_all, `naver_desk` 의 page)을 보고 가린다.
- f3 끝: 반품 접수 · 거부 · 취소 승인을 나눴다. 견줌 시험 64개와 옛 시험(naver · naver_act)이 새 코드로 초록이다.
- j2 · j3 끝: 주문 만들기 · 붙이기 · 되돌리기 · 결제 기록을 나눴다. 견줌 시험과 옛 시험이 새 코드로도 초록이다.
- c2 첫 몫 끝: 989줄짜리 `NaverCommerceClient` 를 주문 읽기 · 발송 · 취소와 반품 · 정산으로 나눴다. `client_base` · `client_settle` · `app_expiry` 는 남았다. `client.py` 의 환경변수 두 줄은 일부러 남긴다. `env_text` 는 앞뒤 빈칸을 떼어 토큰 보관 이름과 서명이 달라질 수 있다.
- f1 첫 몫 끝: 막는 규칙 · 네이버 답 가르기 · 한 집 묶기. `claim_reasons` · `claim_state` · `dispatch` 는 남았다.
- s1 끝: 정산 동기화. 잠금은 바탕의 `hold_lock` 으로 쥔다(옛 서버와 서로 막는다). 상태 줄을 처음 만들 때 적던 설명 칸은 읽는 곳이 없어 새 코드에서는 비워 둔다.
- f1 끝: 발송(`dispatch.py`)까지 나눴다. 견줌 시험이 새 코드와 옛 코드를 같은 네이버 답으로 견준다.
- p6 첫 몫 끝: 네 스위치의 준비물 · 주소 목록 · 장면. 옛 대 새 주소 견주기는 네 갈래 모두 같다. 화면 누르기와 표의 빈칸은 남았다.
- 새 바탕을 받아 맞췄다: 정산 상태 줄과 반품 거부 글 틀은 바뀐 설정 문을 쓰고, 발맞춤 장부(`seen.json`)를 만들었고, 끝난 표마다 옛것과 달라진 까닭과 시험을 적었다. 글 틀 줄을 처음 만들 때는 옛것보다 저장점이 하나 더 남지만 저장되는 줄은 같다.
- c2 나머지 · c3 · f2 끝: 네이버 연결 기본 틀, 수집 진행 상태, 취소와 발주 확인.
- 전체 총괄의 답을 반영했다: 대기열은 `foms.core.jobs`, 토큰 보관은 `get_dashboard_redis()`, 발주사와 회사 이름은 회사 표, 로거는 옛 모듈 이름. 새 코드가 옛 네이버 모듈을 부르는 자리는 이제 없다. 표마다 앞 표(`after`)를 적어 '부르는 것이 다름'이 모두 풀렸다.
- `client.py` 의 `import requests` 는 앱이 켜질 때 이미 불러오는 꾸러미라 파일 맨 위에 둬도 순서가 달라지지 않는다. 그대로 둔다.
- 토큰 보관: 옛 코드는 Redis 를 못 쓰면 부를 때마다 새로 받았고, 새 코드는 네이버 클라이언트 하나가 일하는 동안만 들고 있는다.
- 자동 발송 시각 설정에 빈칸만 적으면 옛 화면은 빈칸을, 새 화면은 기본 시각(16:50)을 보여 준다. 실제로 그렇게 적을 일은 없다.
- 합친 표의 이름을 `R18-whole.json` 으로 바꿨다. 이름 차례가 맨 뒤여야 도구가 합본으로 보고 건너뛴다.
- c4 끝: 클레임 살피기와 모두 다시 읽기. j4 첫 몫 끝: 발송 대상 고르기와 미리 보기. d1 끝: 워크벤치의 세는 SQL · 이름표 · 전체 내역.
- j4 · w1 · d2 끝: 저절로 발송과 짝 찾기, 관리자 실행 주소, 워크벤치의 처리 상태와 배지 숫자. 견줌 시험 68 · 37 · 43개, 옛 시험 네 목록이 새 코드로 모두 초록이다.
- 저장할 때 SQL 이 1~3번 는다: 반품 거부 글 틀과 수집 만료일은 바탕의 설정 문으로 저장한다. 번호를 확인하고 잠근 뒤 쓰느라 조회가 는 것이고, 답과 저장된 값은 옛것과 같다.
- d3 · k1 첫 몫 끝: 워크벤치의 전체 내역 줄과 주문 고치기의 네이버 창(머리 · 상태 · 쿠폰). 옛 시험 네 목록 가운데 desk 992개, dock 181개가 새 코드로 초록이다.
- d4 첫 몫 · k1 나머지 · d5 가운데 전체 내역(d5b) · d6 끝: 처리할 묶음 모으기, 네이버 창의 줄 값, 전체 내역 화면 값, 집마다 한 줄로 묶기. 견줌 시험과 옛 시험 목록이 새 코드로 초록이다.
- d4 나머지(d4b)는 코드까지 끝났고 시험이 덜 됐다. 옆 창 값과 한 집 찾기를 나눴고 옛 시험 네 목록과 주소 견주기 240곳은 다름이 없다. 틀린 사본 103곳 가운데 8곳을 놓쳤다. 셋은 뜻이 같은 사본이고, 다섯은 시험을 더해야 한다.
  1. `routes/workbench.py` 의 `_ghost_discard_view(…, role=_request_role())` 에서 역할을 늘 관리자로 바꿔도 견줌 시험이 초록이다. 이것부터 한다. `_pane_context` 를 견주는 시험을 만들고, 그 까닭을 `R18-d5.by_hand.json` 에 적는다(`moved_same.py naver_desk` 에 남은 모자람 한 줄이 이것이다).
  2. `service/pane_views.py` 의 `_origin_view`: 옆 창에 연 집을 옛 주문에서 빼는 규칙.
  3. `service/pane_views.py` 의 `_ghost_discard_view`: 연 집(`group_key`)에 따라 달라지는 막는 글.
  4. `service/household_counts.py` 의 `_index_of_groups`: 주문번호가 없을 때 빈 답.
- 틀린 사본을 견줌 시험으로 돌릴 때 `--tests` 에는 견줌 시험만 넣는다. 옛 시험과 섞으면 새것끼리 견주게 된다.
- 반품 접수와 취소의 호출 간격(`CLAIM_CALL_SPACER`)은 옛 코드와 새 코드에 하나씩 있다. 한 프로세스에서 둘이 함께 돌 때는 간격을 서로 나누지 않으니, 켤 때 옛 쪽 부름이 남아 있지 않은지 본다.
- 켤 때 할 일: 옛 `constants.DEFAULT_ORDERER_NAME` 은 `tools/ops/split_orderer_buyer_axis.py` 가 아직 읽는다(새 코드는 회사 표에서 읽는다). `foms/services/orders/order_mutation_policy.py` 는 `run_now_access:can_run_ingest_now` 의 옛 자리를 글자로 적어 뒀다.
- 누르는 장면(behave)은 덜 끝났다. **여기까지 했다**: 네 스위치의 장면(`tools/qa/behave/naver*.py`)과 표(`tools/qa/profiles/naver*.py`)를 다 썼고, 하나씩 눌러 못 누르는 단추가 없다. 아직 갈림 줄이 없어 새 쪽도 옛 화면으로 돈다. 그러니 아래의 '같음'은 장면이 흔들리지 않는다는 뜻일 뿐, 새 코드가 맞다는 증거가 아니다.
  - `naver_desk`: 화면 셋 · 누르기 셋 모두 같음. `naver_act`: 누르기 셋 같음, 화면 셋은 '새 코드가 안 돎'만 걸림.
  - `naver_dock`: 누르기 `dock` 은 12개 가운데 4개가 다르다(관리자 PC `fill_all` · `marks`, CS PC `marks`, 관리자 휴대폰 `phone_marks`). 까닭은 아직 모른다. `strip` 은 '새 코드가 안 돎'만 걸림. 화면 견주기는 도는 도중에 멈췄다.
  - `naver`: 견주기를 돌리지 않았다.
  - **다음은 이것**: `naver_dock` 의 다른 네 자리 까닭 찾기 → `naver_dock` 화면과 `naver` 견주기 → 갈림 줄을 넣은 뒤 네 스위치 모두 다시.
- 남은 차례(맨 위 절이 먼저다):
  1. d4b 의 시험 네 자리(위에 적은 것, 역할 시험 먼저)
  2. d5a · a12 · a3 · a4
  3. 화면 글 시험 가르기 q1
  4. 화면 u1~u7 · v1 · v2, 갈림 줄, 누르는 장면 나머지
  5. 마무리 셋(이 절 맨 위), 스위치마다 끝 확인

## 안내서에서 막히거나 모호했던 것 (12-25)

막힌 것
1. (풀림) `leave_names.py` · `in_step.py` · `moved_in_place.py` 는 이제 바탕에 있다. 발맞춤 장부도 만들어 커밋마다 맞춘다.
2. (풀림) `uses_new` 도 바탕에 있다. 갈림 줄은 아직 하나도 넣지 않았다.

모호한 것
3. 바탕 파일을 고쳐도 되는지, 이름 표를 몇 개 둘지, 견주는 도구가 무엇인지(`before_after.py` 와 `compare_area.py`)를 계획서와 안내서가 다르게 적었다. 모두 안내서를 따른다.
4. `<구역>` 이 두 뜻으로 쓰인다. 진행 글과 옮김 표는 구역 묶음(`naver`)으로, `borrowed.json` 은 스위치(`naver_desk` 들)로 찾는다. 도구가 읽는 자리에 둔다.

## 옛 코드의 결함 (고치지 않고 그대로 옮긴 것)

검토에서 나왔다. 옛 화면에서도 똑같이 일어난다. 고치려면 사장님께 먼저 여쭙고, 옛 코드와 새 코드를 함께 고친다.

- 상품이 여럿인 주문의 취소를 승인할 때, 그사이 일부 상품의 상태만 바뀌었으면 나머지는 네이버에서 환불되는데 우리 쪽은 오류로 멈춰 기록이 모두 되돌아간다(`foms/areas/naver/service/claim_approve.py`).
- 취소 거부 · 승인은 보낼 줄에 먼저 넣고 주문 이력을 나중에 저장한다. 저장이 실패하면 화면에는 오류가 뜨지만 네이버로는 나간다(`foms/areas/naver_act/service/claim_send.py`).
- '붙이면 발송' 띠는, 같은 날 실측할 주문 둘의 전화번호가 같으면 그때그때 다른 주문을 짝으로 고른다(`queries/unlinked_matches.py`).
- 발주확인 답이 오기 전에 다른 집으로 옮기면, 옮긴 집의 옆 창에 '발주확인 완료'가 적힌다.
- 자동 발송 시각을 비워 두면 화면에는 16:50 으로 보인다.
- 만료일이나 거부 까닭 자리에 목록을 보내면 400 이 아니라 500 으로 답한다.

## 갈림 줄을 넣은 자리

| 파일 | 스위치 | 새것 |
|---|---|---|
| `foms/services/integrations/naver_commerce/dock.py` 의 `build_dock_payload` 맨 위 | `naver_dock` | `foms/areas/naver_dock/service/dock.py` |
| `foms/services/integrations/naver_commerce/triage_count.py` 의 `get_triage_pending_count` 맨 위(메뉴의 남은 일 수) | `naver_desk` | `foms/areas/naver_desk/service/badge_count.py` |
| `templates/orders/partials/edit_order_body.html` 의 네이버 창 | `naver_dock` | `naver_dock/origin.html` |
| `templates/orders/partials/erp_order_js.html` 의 네이버 창과 쿠폰 스크립트 · 스타일 네 줄 | `naver_dock` | `naver_dock/assets.html` |
| `templates/measurement/partials/dashboard_main.html` 의 발송 띠 | `naver_act` | `naver_act/dispatch_strip.html` |

메뉴 링크와 작업대 주소는 주소가 그대로라 갈림 줄이 없다. 실측 화면이 부르는 `build_preview`, 주문 저장이 부르는 `auto_assign`, 정산이 읽는 `settle_enums` 는 워커도 쓰는 코드라 스위치가 없고, 전체 총괄이 옛 파일에 이름만 남기면 새 코드로 간다.

미리 데워 두는 템플릿 목록(`foms/services/common/template_warm.py`)에는 새 템플릿 셋(`naver_desk/workbench.html` · `naver_desk/pane/pane.html` · `naver_act/dispatch_strip.html`)을 더해야 켠 뒤 첫 화면이 느려지지 않는다. 옛 코드라 전체 총괄에게 맡긴다.
