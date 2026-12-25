# 현황판 · 검색 구역 진행 (R4)

전체 총괄이 이 글만 보고 어디까지 됐는지 안다. 작업이 끝날 때마다 한 줄, 한 시간에 한 번은 커밋하고 올린다.

## 덩이마다 끝 (12-25)

세 덩이 모두 옮기기를 마쳤다. 확인 명령은 `python -X utf8 tools/qa/area_gate.py <스위치> --tables tools/qa/moves/board-search --skip smoke` 이고, 커밋 `959caf2c12` 에서 돌렸다.

- **덩이 history 끝**: `통과 11 · 실패 1 · 도구 없음 0 · 건너뜀 2`. 실패 하나는 `test_warm_list_covers_erp_tab_bodies`(미리 데우는 목록에 `history/body.html` 이 없음)이고, 전체 총괄이 바탕에서 고치기로 했다. 시험은 옛 코드 `1857 passed`, 새 코드 `1 failed, 1854 passed, 2 skipped`.
- **덩이 search 끝**: `통과 12 · 실패 0 · 도구 없음 0 · 건너뜀 2`. 시험은 옛 코드와 새 코드 모두 `1433 passed`. 스위치를 바꾸는 순간은 휴대폰 네 장면이 모두 같다. PC 와 태블릿에는 검색 창이 없어 견줄 것이 없다.
- **덩이 board 끝**: `통과 11 · 실패 1 · 도구 없음 0 · 건너뜀 2`. 새 코드 `5 failed, 3159 passed`, 옛 코드 `1 failed, 3163 passed`. 다섯 가운데
  - 셋(보류 배지 하나, 도면 수정 요청 사진 둘)은 시험이 옛 화면의 글자를 바란 것이라 `24cd4628b7` 에서 고쳤고, 옛 코드와 새 코드에서 모두 통과했다. 고친 뒤 `area_gate` 를 처음부터 다시 돌리지는 않았고, 현황판 시험 표(`test_lists/board.txt`)만 새 코드로 다시 돌렸다: `1 failed, 2417 passed`. 남은 하나는 아래의 데우기 목록이다.
  - 하나는 위와 같은 데우기 목록(`board/grid.html`)이다.
  - 하나는 `test_production_defect_list_tag.py` 의 SQL 횟수로, 돌릴 때마다 하나쯤 달라진다. 옛 코드에서도 빨갛다.
- **smoke**(커밋 `0ff6784a56`): `5 failed, 12866 passed, 194 skipped`. 하나는 그때 남아 있던 `!important` 때문이고 지금은 풀렸다. `test_settlement_channel_export_scope.py::test_stopping_partway_closes_the_database_cursor` 는 바탕에서도 빨갛다. 생산 화면의 SQL 횟수 셋은 따로 여섯 번씩 돌리니 우리 가지와 바탕에서 모두 통과했다. 그때 왜 빨갰는지는 확정하지 못했다.

현황판의 옛 화면과 새 화면 견주기(`compare_area.py board . all`, 갈래 21)는 같음 3, 다름 18이다. 까닭을 본 것은 아래와 같다.

- '요소'가 다른 것은 모두 달력 사진 하나다. 같은 그림의 주소가 `/static/img/calendar/` 에서 `/static/dist/` 로 바뀌었다.
- '화면 HTML' 과 'CSS 규칙만'은 틀을 새로 짜서 글자가 다른 것이다.
- 달력 색을 저장할 때 SQL 이 한 번에서 세 번 늘었다. 바탕의 `write_setting` 이 줄을 한 번 더 잠그고 읽는다.
- 눌러 보기는 기록을 줄이지 않고 다시 돌려 모두 봤다. 돌아가는 표시의 각도와 로고 주소의 판 번호를 빼면 남는 것은 둘이다. 동시에 나간 요청 둘이 막힌 기록의 차례가 바뀐 것, 공통 머리글이 보내는 요청(`triage/pending-count`) 하나가 나간 때가 다른 것. 현황판 코드가 다르게 움직인 곳은 없다.

현황판의 나머지 확인(커밋 `959caf2c12`):

- 나란히 찍기(`side_by_side.py board`): `다른 장면 0 · 색이 한두 단계만 다른 점 6`.
- 스위치를 바꾸는 순간(`switch_moment.py board`): 종료 1. PC 는 `비교 4 · 다름 2`, 태블릿은 `다름 3`, 휴대폰은 `다름 1`이다. 까닭은 아래와 같고, 새로 못 누르게 된 것이나 겹쳐 나간 요청은 없다.
  - PC · 태블릿: 로고 주소, 새 틀의 class 이름, `favicon` · `pending-count` 요청이 나간 때. PC 에서 한 번은 열 너비 손잡이 12개가 늦게 붙었는데 두 번 더 돌렸을 때는 나오지 않았다.
  - 휴대폰: 옛 화면을 보던 탭이 새 화면으로 올 때 화면을 한 번 새로 읽는다(바탕의 설계). 도구는 이것을 '처음 연 탭'과 견준다. 그런데 휴대폰으로 처음 열면 PC 틀까지 함께 오고 두 번째부터는 휴대폰 틀만 온다. 옛 코드도 똑같아서 화면이 잘못된 것이 아니다.
- 태블릿 장면의 `#f-urgent` 와 여럿 고르기 칸은 옛 화면에서도 눌리지 않는다. 그래서 이 도구로는 태블릿에서 그 셋을 눌러 보지 못했다.

속도(`speed_pair.py`, 준비물 `board`): history · search · board 를 PC 와 휴대폰으로 쟀다. 주소 104개 가운데 102개가 기준 안이다. 남은 둘은 휴대폰의 p95 가 15%를 조금 넘었다(`/api/foms/search/fragment?q=시` 34.8 → 41.2ms, `/erp/dashboard?sort=amount` 214.0 → 252.4ms). 두 주소만 두 번 더 재니 모두 기준 안이었다. SQL 횟수는 늘지 않았다. 이력 화면은 15ms 안팎에서 12~13ms 로 빨라졌다.

하지 않은 것: 실제 사파리와 크롬 80 에서 열어 보기, 옮긴 그대로인 함수를 일부러 틀리게 고쳐 보는 일의 나머지(검색 서버 384곳과 날씨 일부), `tests/visual` 셋(고치지 않은 코드에서도 클라우드에서는 10개가 실패한다).

기능 목록: `feature_match.py history search board --list board-search` 종료 0, `모두 638줄 · 채워진 것 638`. 도구가 짝을 찾지 못한 54줄은 새 화면에 나온 요소와 주소, 돈 줄을 보고 손으로 적었다. 그 가운데 AI 제안 표시 일곱 줄은 스위치가 꺼져 있어 장면에 나오지 않으므로 시험(`test_graft_cells`, 새 코드로 통과)을 근거로 적었다.

## 지금

- 12-25 클라우드 총괄이 시작했다. 컴퓨터 준비를 마쳤고(`cloud_ready.sh` 35초, `APP_OK`), 옮길 표를 모두 미리 돌려 봤다(R4-a1 끝).
- 빈 틀(R4-c0) 끝. 바탕에 바라는 것은 `board-search-needs.tsv` 에 적었다.
- 시험 표(R4-p2) 끝. 목록 셋은 겹치는 것을 빼고 144파일이다. 일꾼이 옛 코드로 돌린 결과는 이력 1296 · 검색 870 · 현황판 2600개 통과이고, 총괄은 이번에 고친 시험 1479개를 다시 돌려 모두 통과하는 것을 봤다. 화면 파일의 새 자리는 아직 비어 있다(현황판 26 · 검색 4 · 이력 7).
- 준비물(R4-p1) 끝. 견주기에 쓰는 자료 · 주소 표 · 눌러 보기 표가 들어 있다.
- 이력 화면(R4-h1): 템플릿 · CSS · 스크립트를 옮겼고 시험이 옛것과 새것을 골라 본다. 끝.
- 휴대폰 현황판 스크립트(R4-c1 · b4) 끝. `frontend/board/{phone,queue}/`. 옛것과 달라진 함수마다 까닭과 시험을 적었다.
- 검색 창(R4-s2) 끝. `frontend/search/`. 눌러 보는 시험 26개, 옛 화면 · 새 화면 × 옛 스크립트 · 새 스크립트 네 짝이 같았다. 첫 누름 스크립트가 새 검색 창을 알아보지 못하던 것(옮기면서 생겼던 결함)을 고쳤다.
- 현황판 서버(R4-b1 · b2) 끝. 화면 값 · DB 읽기 · 캐시를 나눴고, 옛것과 견주는 시험이 `test_board_rows_same.py` · `test_board_page_same.py` · `test_board_orders_same.py` · `test_board_tower_same.py` 에 있다.
- 검색 서버(R4-s1) 끝. 견주는 시험은 `test_search_same.py`. 일부러 틀리게 고쳐 보기는 새로 쓴 함수까지만 했다.
- 검색 · 현황판의 템플릿과 CSS 를 도구로 옮겼고, 옛 화면이 싣는 줄에 갈림 줄을 넣었다. 자리는 `foms_app_shell.html` 의 셋(`search.js`, 휴대폰 현황판 스크립트 넷, 검색 창 틀)과 `css_bundles/foms-mobile-surfaces.html` 의 하나(검색 CSS)다. 스위치를 끄면 옛 줄이 그대로 나간다.
- 갈림 줄을 넣은 파일과 줄: `templates/partials/shared/foms_app_shell.html` 15줄(검색 스크립트) · 17줄부터(휴대폰 현황판 스크립트 넷) · 37줄(검색 창 틀), `templates/partials/shared/css_bundles/foms-mobile-surfaces.html` 의 검색 창 CSS 한 줄과 휴대폰 첫 화면 · 날씨 띠 CSS 두 줄, `templates/partials/shared/js_chains/erp-dashboard-entry.html` 의 마지막 주소 한 줄(태블릿에서 여럿 고르기).
- 현황판의 인라인 모양 · 화면 움직임(R4-b3a · b3b), 날씨와 달력 사진(R4-b5), 태블릿에서 여럿 고르기(R4-b6) 끝. 여럿 고르기는 옛 화면에서도 실제 태블릿에서는 돌지 않아 그대로 옮기고 계획서 8절 26번에 적었다.
- 검토: 이력 · 검색 · 현황판 목록 서버 · 휴대폰 홈 서버를 마쳤다. 현황판 화면 쪽도 마쳤고 거기서 나온 새 결함 둘은 고쳤다. 옛 결함은 계획서 8절에 모았다.
- 현황판 CSS 의 `!important` 떼기(R4-b3c) 끝. 남긴 것에는 줄마다 까닭을 적었다. 맞는 요소를 찾지 못한 65개는 떼지 않았다: `products.css` 27, `drawing.css` 10, `narrow.css` 28. 사파리와 크롬 80 에서는 재지 않았다.
- `test_board_page_same.py::test_devices_are_the_same[ADMIN-None-phone]` 이 새 스위치에서 한 번 빨갰다. 여덟 번 더 돌렸을 때는 모두 통과했고 원인은 아직 모른다. 다시 나오면 두 답의 다른 곳부터 본다.
- 전체 총괄이 마무리 때 하라고 한 것(12-25): 작업 번호 · 영어 설명 · 만든 사람만 아는 말은 세 구역 모두 고쳤다. 우리가 더한 줄에는 실제 사람 이름이 없다(예전부터 있던 시험의 이름은 그대로다). `operator_required` 로 바꿀 화면은 이 구역에 없다.
- 달력 사진의 주소는 바탕에 `base` 가 들어와 풀렸다. 회사 로고도 회사 값에서 받는다.

## 덩이 history 끝 확인 (12-25)

- 옛 화면과 새 화면 견주기(`compare_area.py history . all`, 갈래 12): 눌러 보기 셋(PC 6 · 태블릿 2 · 휴대폰 3장면)과 잘못 적은 날짜는 '같음'. 나머지 여덟은 '다름'으로 나오지만 '화면 HTML'과 'CSS 규칙만'이다. 틀을 새로 짜서 글자가 다르고, 잰 모양은 모두 같다. 'SQL 횟수' 하나둘은 머리글의 직원 목록을 60초 기억하는 것 때문에 흔들린다.
- 나란히 찍기(`side_by_side.py history`): `다른 장면 0 · 색이 한두 단계만 다른 점 0`.
- 스위치를 바꾸는 순간(`switch_moment.py history`): 못 누름과 겹친 요청은 없다. 옛 화면을 보던 탭에 새 화면이 들어오면 바탕의 `startScreen` 이 옛 스크립트를 걷어 내려고 화면을 한 번 새로 읽는다. 그래서 PC · 태블릿은 넷 가운데 둘, 휴대폰은 하나가 '다름'이다. PC 는 새로 읽는 도중에 도구가 화면을 읽다 멈춘 적이 있어 앞선 기록으로 넷을 모두 봤다. 새로 읽는 것은 한 번뿐이고 되풀이되지 않는 것까지 요청을 따라가며 확인했다.

- 12-25 11:15(UTC)에 구역 총괄이 견주기 도구를 `--here` 없이 돌려 원격에 임시 가지 `compare/search-screens-hand-phone-25111524` 가 생겼다. 전체 총괄이 지웠다.

## 이미 들어 있는 것 (12-25 전체 총괄이 넣음)

| 무엇 | 어디 | 어디까지 |
|---|---|---|
| 과거 이력 서버 | `foms/areas/history/` · 표 `R4-h1.json` | 다 옮겼다. `history_dashboard` 는 나눠 썼고 나머지는 옛것과 같다. 태블릿 옆 창(`history_tablet_sheet`)은 빼기로 하셔서 새 코드에 없다. `tests/domains/test_history_same.py` 가 역할 8가지로 주소 290개쯤의 답 · SQL 을 옛것과 견준다. 스위치 이름은 `history` |
| 과거 이력 시험 표 | `tests/support/history_paths.py` | 이력 시험 셋이 이 표로 옛 자리와 새 자리를 고른다 |
| 과거 이력 휴대폰 스크립트 | `frontend/history/phone.ts` · 표 `R4-h2-script.json` | 옮기기만 했다. 화면에 잇지 않았다(`entries.json` 없음) |
| 통합 검색 스크립트 | `frontend/search/*.ts` · 표 `R4-s2-script.json` | 옮기기만 했다. 잇지 않았다 |
| 휴대폰 목록 스크립트 | `frontend/board/queue/*.ts` · 표 `R4-b4-queue-script.json` | 옮기기만 했다. 잇지 않았다 |

## 넘겨받을 때 알아 둘 것

- 길거나 갈래가 많아 나눠야 하는 `.ts` 함수 다섯: `search/overlay.ts` 의 `navigateToResult`, `search/start.ts` 의 `onClick` · `onKeydown`, `board/queue/more-cards.ts` 의 `watchListEnd`, `board/queue/focus-card.ts` 의 `focusQueueOrderCard`.
- 옛 `search.js` 와 휴대폰 목록 스크립트는 `templates/partials/shared/foms_app_shell.html` 이 모든 휴대폰 화면에 싣는다. 이 파일은 바탕 것이라 고치지 않는다. 새 스크립트로 가르는 줄이 필요하면 `docs/plans/areas/board-search-needs.tsv` 에 적는다. 템플릿에서는 `area_is_new("search")` 로 물을 수 있다.
- 옛 파일 이름을 글자로 찾는 시험이 열 개쯤 있다(`search.js` · `mobile-queue-scroll.js` 따위). 새 코드로 돌릴 때 빨개지면 시험 표로 자리를 고르게 한다.
- `static/js/orders/order-change-history.js` 는 주문 구역이 옮긴다.
- 속도 기준: 옛 코드와 견줘 가운데 값은 10%, 느린 쪽 5%(p95)는 15% 안. SQL 횟수는 늘지 않는다.
- 태블릿 현황판의 옆 창 주소(`/erp/dashboard/tablet-sheet/<id>`)는 옛 코드에서 실패하는 답이 섞여 있다. 어떤 때 실패하는지 찾아 옛 결함으로 적는다. 고치지는 않는다.

## 옛 코드와 달라지는 점

- 서울 날씨를 저장할 때마다 설정 줄의 판 번호가 하나씩 오른다. 옛 코드는 판 번호를 그대로 두었다. 날씨 줄의 판 번호를 견주는 곳이 없어 화면은 달라지지 않는다(전체 총괄이 정함).

## 정한 것과 까닭

- 달력 금액 색을 저장하는 일은 바탕의 설정 함수(`saved_setting` · `write_setting`)로 바꿨다. 답 · 오류 · 남는 값 · 판 번호 · 설명 칸이 모두 옛것과 같다. 앞서 적었던 다른 점 둘(설명 칸이 비던 것, 빈 값 `{}` 를 기본 색으로 읽던 것)은 없앴다.
- 과거 이력의 태블릿 옆 창은 새 코드로 옮기지 않는다(2026-12-25 결정). 여는 화살표도 새 화면에서 뺐다. 태블릿을 가로로 들면 그 화살표가 제품 정보를 펼쳐 보는 유일한 길이었으므로 새 화면에서는 볼 길이 없다. PC 처럼 줄을 펼치는 화살표를 태블릿에도 보일지는 정해 주셔야 한다.

## 남은 것

- `tests/performance/test_template_warm.py::test_warm_list_covers_erp_tab_bodies` 는 새 이력과 새 현황판으로 돌리면 빨갛다. 옛 파일 `template_warm.py` 의 목록에 새 템플릿이 없기 때문이다. 스위치가 켜진 구역의 템플릿을 저절로 데우도록 전체 총괄이 바탕을 바꾸기로 했다.

- `tests/visual` 의 셋(`test_erp_mobile_v2_shell_regression` · `test_mobile_date_chip_compact` · `test_p1_mobile_ux_smoke`)은 고치지 않은 코드에서도 클라우드에서 10개가 실패한다. 목록에 넣지 않았으니 전체 총괄이 사내 컴퓨터에서 봐야 한다.

## 안내서에서 막히거나 모호했던 것 (12-25)

막힌 것
1. '끝났다는 기준'에 든 `in_step.py` 가 아직 바탕에 없다. 올라올 때까지는 `git diff <옮길 때의 커밋> origin/clean/base -- <옛 파일>` 로 옛 코드가 바뀌었는지 보고, 진행 글에 그렇게 확인했다고 적겠다.
2. '끝났다는 기준'은 `compare_area.py … all` 이 모두 같음인데, 클라우드에서는 `FOMS_CDN_SHELF` 가 없어 화면 모양 견주기를 믿을 수 없다고도 적혀 있다. 이 값을 만드는 도구도, 읽는 도구도 바탕에 없다. 그래서 클라우드 총괄은 화면 견주기를 '돌려 보되 전체 총괄이 한 번 더 확인할 것'으로 남기겠다. 참고로 `registry.npmjs.org` 는 열려 있어서 부트스트랩 · flatpickr · Pretendard · Font Awesome 은 npm 꾸러미로 받을 수 있다.
3. 안내서는 여럿이 부르는 CSS 와 스크립트를 셸(`foms_app_shell.html`)에서 가르는 일을 누가 언제 하는지 적지 않았다. 이 구역의 통합 검색과 휴대폰 목록 스크립트는 셸이 싣기 때문에, 셸이 바뀌기 전에는 새 화면 코드를 켜서 견줄 수 없다. `board-search-needs.tsv` 에 넣을 줄을 그대로 적어 둘 테니 먼저 받아 주면 좋겠다.

위의 셋은 바탕이 새로워지면서 풀렸다(12-25 오후).
새로 막혔던 것: `move_template.py` 표에 `"assets"` 를 넣으면 현황판에서는 `풀어야 함` 이 439줄 나온다. 그래서 쓰지 않고 싣는 줄만 손으로 바꿨다.

모호한 것
4. 작업표 `<구역>-tasks.json` 과 경계 `<구역>-boundary.tsv` 를 읽으라는데 이 구역에는 없다. 계획서의 1절(경계)과 6절(작업표)로 대신했다.
5. 계획서는 바탕 파일(`new_areas.py` · `area_switch.py` · `vite.config.mjs` · `settings.py`)과 옛 파일(`template_warm.py` · `foms_app_shell.html`)을 고치라 하고, 안내서는 고치지 말라 한다. 안내서를 따랐다.
6. `<구역>` 이 두 가지로 쓰인다. 진행 글 · needs · `moves` 폴더는 구역 묶음(`board-search`)이고, `profiles` · `test_lists` · 시험 표 · `clean_area.py` · `compare_area.py` 는 스위치 이름(`history` · `search` · `board`)이다. '구역 묶음'과 '스위치'로 낱말을 나눠 적으면 덜 헷갈리겠다.
7. 3절 6번은 견줄 때 `git clone --shared` 사본을 주라 하고, 클라우드 줄은 `.` 을 주라 한다. `--here` 일 때는 `.` 이 맞는 것으로 읽었다. 견주는 동안에는 그 폴더를 고칠 수 없으므로 클라우드에서도 사본을 주는 편이 낫다.
