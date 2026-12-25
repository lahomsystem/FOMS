# 열넷째 구역 "실측"을 새 자리로 옮기는 계획

바탕 문서: `docs/plans/2026-12-22-clean-code-plan.md`(큰 계획) · `docs/guides/AREA_MOVE_GUIDE.md`(지침서) · `docs/specs/2026-12-23-multi-company_SPEC.md`(여러 회사) · `docs/plans/2026-12-25-r4-board-search-plan.md`(넷째 구역. 이 글의 꼴을 여기서 땄다). 기능 목록은 `docs/plans/areas/measurement.md`(저장소에는 `docs/plans/areas/measure.md` 로), 옮길 표는 `tools/qa/moves/measurement/R14-*.json`(저장소에는 `tools/qa/moves/` 로)이다.
"확인"은 코드를 읽거나 명령을 돌려 본 것이고 "짐작"은 그렇지 않은 것이다.

## 0. 한눈에

1. 이 구역은 화면 넷이다. 실측 현황(`/erp/measurement`, 아주 많이 쓴다) · 주문판 셋(지방 · 자가실측 · 수도권) · 지도(`/map_view`) · 태블릿 실측 양식. 스위치도 넷이다: `measure` · `regional` · `site_map` · `measure_form`. 어림으로 둔 이름 `measurement` 는 못 쓴다. 옛 `templates/measurement/` 폴더가 이미 있어 도구가 옛 파일 18개를 새 구역 것으로 읽는다(확인).
2. 주소를 좌표로 바꾸는 코드(변환기 · 좌표 도우미 · SIDEFX 워커의 처리기)는 이 구역 것이 아니다. 여섯 구역이 함께 쓰고 워커에서 돌아 스위치로 되돌릴 수 없다. 공용 틀 차례로 넘긴다. 실측 당일 알림 · 지방 주문 빠짐 알림은 알림 구역으로, 지방 도면 자동 공유는 옛 자리에 둔다(1절 · `docs/plans/areas/measurement-boundary.tsv`).
3. 그래서 이 구역의 새 코드는 **워커와 밤 작업에 한 줄도 닿지 않는다.** 되돌리기가 모두 스위치 하나로 끝난다.
4. 파이썬은 도구가 전부 옮긴다. 이름 226개 5,850줄이 새 파일 38개로 가고, 표 셋의 미리 보기가 모두 종료 0 이었다(확인). 층을 거꾸로 부르는 곳은 0 이고 옛 자리를 부르는 것은 `logger` 뿐이다. 옮긴 뒤 사람이 나눌 함수는 35개 3,198줄이다(3절).
5. 스크립트 파일 21개 8,552줄도 도구가 옮긴다. 표 여섯을 임시 폴더에서 돌려 "다름 0" 을 받았다(확인). 한도를 넘어 나눌 함수는 66개 4,172줄이다.
6. 남는 것이 이 구역의 진짜 일이다. **템플릿 1만 줄 가운데 3,450줄이 안쪽 스크립트, 2,609줄이 안쪽 스타일**이고 `style=` 이 215곳, `on…=` 이 42곳이다. 도구는 템플릿 안 스크립트를 읽지 못한다. 떼어 내는 법은 2-1 에 적었다.
7. 작업은 모두 18개다. 준비 넷 → 서버 다섯 → 화면 여덟 → 전체 견주기.
8. 가장 큰 위험 셋: 실측 현황의 387줄 함수 나누기 · 템플릿 안 스크립트(주문판의 저장이 거기 있다) · 모든 화면에 실리고 주문을 저장하는 태블릿 실측 양식(7절).

## 1. 구역 경계

### 넣는 것 (주소 17개. 괄호는 30일 동안 얼마나 쓰나 — 확인)

| 스위치 | 주소 | 옛 자리 |
|---|---|---|
| `measure` | `GET /erp/measurement`(아주 많이. 실패도 자주) | `foms/web/measurement/dashboard.py` |
| | `GET /api/erp/measurement/summary`(아주 많이) · `POST …/update/<id>`(가끔) · `GET …/undated`(한 번도 안 쓰임. 화면 스크립트가 부른다) | `foms/api/measurement/routes.py` |
| | `POST /api/orders/<id>/measurement-visit`(가끔) — endpoint `orders.api_order_measurement_visit` | `foms/api/orders/measurement_visit.py` |
| `regional` | `GET /regional_dashboard`(자주) · `/self_measurement_dashboard`(자주) · `/metropolitan_dashboard`(한 번도 안 쓰임) | `foms/web/measurement/dashboard.py` |
| | `POST /api/update_regional_status`(가끔) · `/api/update_regional_memo`(드물게) — endpoint `orders.update_regional_status` · `orders.update_regional_memo` | `foms/api/orders/regional.py` |
| | `POST /api/regional-share/<id>/send`(드물게) · `…/dismiss`(한 번도 안 쓰임) | `foms/api/regional_share.py` |
| `site_map` | `GET /map_view`(가끔) · `/api/map_data`(가끔) · `/api/generate_map`(한 번도 안 쓰임) · `/api/calculate_route`(드물게) · `POST /api/orders/<id>/update_address`(한 번도 안 쓰임) | `foms/api/erp_map.py` · `foms/api/measurement/map.py` |
| `measure_form` | 주소 없음. 태블릿에서 실측 현황을 열면 뜨는 왼쪽 목록과 오른쪽 양식 | `static/js/foms/tablet-measure-form.js` · `tablet-measurement.js` |

- 주문 blueprint 에 걸린 세 주소는 가져온다. 구역 스위치는 endpoint 이름으로 갈아 끼우므로 어느 blueprint 것이든 넣을 수 있다(확인: `area_switch.install`). endpoint 이름과 주소는 한 글자도 안 바꾼다. 기능 목록의 "주소 16" 에는 이 셋이 빠져 있고 남의 것 둘이 들어 있다. R14-a1 이 바로잡는다.
- 30일 동안 한 번도 안 쓰인 주소 넷 가운데 셋은 화면이 부른다. `undated` 는 실측 현황의 날짜 없는 주문 단추, `generate_map` 은 카카오 지도가 안 뜰 때 도는 길, `update_address` 는 지도의 주소 고치기다. 그대로 옮긴다. 하나 남은 `/metropolitan_dashboard` 만 10절에서 여쭌다.

### 빼는 것 (`docs/plans/areas/measurement-boundary.tsv` 37줄에 까닭까지)

| 무엇 | 어디로 | 까닭 |
|---|---|---|
| 주소 변환기 · 좌표 도우미 · 좌표 대기열 처리기(파일 11개 1,726줄) · `/api/address/search` · `/erp/api/users` | 공용 틀(21) | 수당 · 주문 · 출고 · 도면 · 시공 · 네이버가 함께 쓴다. 바깥(카카오)으로 나가고 SIDEFX 워커에서 돈다 |
| 실측 당일 알림 셋 · 지방 주문 빠짐 알림 | 알림(8) | 주문 날짜 저장과 밤 작업에 걸려 있고 채널톡 · 푸시로 나간다 |
| 지방 도면 자동 공유(`regional_auto_share.py` 와 워커) | 파일 · 공유(12). 공용으로 볼지는 총괄이 정한다 | 도면 · 파일 · 주문 저장이 부르고 워커에서 돈다. 주문판은 읽는 이름만 옛 자리에서 부른다 |
| `measure_progress.py` · `measure_notice.py` · `erp-measure-done.js` · `erp-order-measurement-panel.css` | 주문(20) | 주문 상세 묶음과 네이버만 쓴다. 실측 화면은 안 쓴다(확인) |
| `map_snapshot.py` 의 AS 이름 여덟 | AS | AS 지도만 쓴다. 옛 파일에 남긴다 |
| `drawing_transfer_cta.py` · `naver_dispatch_strip.html` | 도면 · 네이버 | 새 템플릿은 옛 조각을 그대로 끼워 넣는다 |

### 빌려 주는 것 (옛 파일을 지우지 않는다)

- `measurement_time.measurement_glance_time_key`(템플릿 필터 · 넷째 구역 현황판) · `measurement_undated`(새 구역 `my_tasks` 둘) · `measurement_read_model`(네이버 일괄 발송 · AI 직원) · `regional_checklist.mark_checklist_flag` · `regional_missing_orders` 의 상수(주문) · `visit_check.normalize_visit_date`(시공) · `map.py:_enqueue_missing_measurement_geocodes` 와 `FOMSMapGenerator`(AS 지도).
- 화면 파일: `image-export.js`(파일 · 공유의 `share-contract.js`) · `map-urgent-bridge.js`(회사 지식 화면 틀) · `complete-order-btn.js/css`(공용 조각 `status_select_options.html`).
- 빌려 쓰는 쪽은 옛 자리에서 계속 부른다. 옛 파일을 지우는 창이 열릴 때 그쪽 구역이 새 자리로 바꾼다.

### 속도와 캐시 — 새 코드가 지켜야 할 것

- 실측 현황은 캐시 조각 셋을 쓴다. 가족 `measurement`, 조각 `measurement_panel_assembly` · `main_rows` · `measurement_product_items_build`(확인). 고른 날짜는 캐시 이름에 넣지 않고 캐시 밖에서 입힌다. 날짜 칸 세기는 늘 60일 창이고 목록만 기간을 넓힌다. 휴대폰이면 제품 줄과 태블릿 카드를 만들지 않는다. 이 넷은 속도 때문에 있는 갈래라 나누면서 없애면 안 된다.
- "다녀옴" 표시를 저장하면 가족 `measurement` 를 비운다. 새 코드도 같은 도구로 같은 이름을 비운다.
- 탭 안에서 열 때는 `?view=fragment` 조각 답을 낸다. 조각 답과 온 쪽 답을 따로 견준다.

## 2. 한 덩이냐 여럿이냐 — 넷으로 나눈다

| 스위치 | 무엇 | 옛 줄(파이썬 / 화면) | 나눈 까닭 |
|---|---|---|---|
| `measure` | 실측 현황 | 2,628 / 템플릿 1,960쯤 · 스크립트 3,485 · CSS 1,835 | 가장 많이 쓰고 캐시가 있다. 따로 지켜보며 켠다 |
| `regional` | 주문판 셋 | 1,006 / 템플릿 5,187 · 스크립트 346 · CSS 417 | 저장이 있고(체크 칸 · 메모 · 공유) 안쪽 스크립트가 가장 많다 |
| `site_map` | 지도 | 2,216 / 템플릿 3,110 · 스크립트 1,451 · CSS 590 | 카카오에 기대어 로컬에서 견주기가 약하다. 덜 쓰는 화면이라 먼저 켠다 |
| `measure_form` | 태블릿 실측 양식 | 0 / 스크립트 3,363 · CSS 1,146 | 서버 코드가 없고 모든 화면에 실린다. 주문을 저장한다. 실측 현황과 따로 끄고 켤 수 있어야 한다 |

스위치가 다른 덩이끼리는 서로 새 코드를 부르지 않는다(구역 사이는 `service` 만 부를 수 있고, 따로 켜고 끄기 때문이다). 예를 들어 지도가 쓰는 실측 날짜 읽기는 옛 `foms.services.measurement_dates` 를 그대로 부른다.

### 2-1. 템플릿 안 스크립트와 스타일을 떼어 내는 법

| 템플릿 | 줄 | 안쪽 스크립트 | 안쪽 스타일 | `style=` | `on…=` |
|---|---|---|---|---|---|
| `map_view.html` | 3,110 | 3덩이 1,620 | 1,199 | 10 | 10 |
| `regional_dashboard.html` | 2,231 | 2덩이 908 | 357 | 83 | 17 |
| `metropolitan_dashboard.html` | 1,455 | 2덩이 252 | 345 | 24 | 9 |
| `self_measurement_dashboard.html` | 1,411 | 1덩이 577 | 121 | 69 | 5 |
| `partials/dashboard_main.html` | 1,222 | 없음 | 587 | 27 | 1 |
| `partials/dashboard_scripts.html` | 98 | 1덩이 95 | 없음 | 0 | 0 |

1. **스크립트.** `move_script.mjs` 는 `.js` 만 읽고 미리 보기 없이 늘 파일을 쓴다(도구가 못 하는 것). 그래서 덩이를 **줄 번호를 맞춰** `.js` 로 뽑아 임시 폴더에서 도구에 준다. 이렇게 뽑은 `map_view.html` 셋째 덩이 1,541줄은 도구가 그대로 읽어 함수 76개를 옮겼다(확인).
2. **Jinja 가 든 덩이는 도구가 못 읽는다**(확인: 주문판 셋과 `dashboard_scripts.html` 은 "Unexpected token"). Jinja 는 덩이마다 한두 곳뿐이다(권한 · 주소 · 처음 자료). 차례는 이렇다. ① 템플릿에서 Jinja 가 든 줄만 `data-*` 로 옮기고 스크립트는 `safeJsonParse` 로 읽게 한 사본을 만든다(이 줄만 손으로 쓴다) → ② 사본을 뽑아 도구로 옮긴다 → ③ `same_script.mjs` 로 견주면 손댄 줄만 "다름"으로 나온다.
3. **함수가 없는 덩이**(`map_view.html` 첫째 5줄 · 둘째 77줄, 주문판의 한 줄짜리)는 읽자마자 도는 줄이다. 도구가 "옛 파일을 읽자마자 돌던 줄"로 알려 주므로 새 엔트리에 직접 적는다. 둘째 덩이가 카카오 SDK 를 싣고 `window.__FOMS_KAKAO_SDK` 약속을 만든다. 이것은 바탕의 `frontend/shell/kakao-sdk` 로 간다(4-3).
4. **스타일.** 안쪽 `<style>` 2,609줄은 CSS 파일로 글자 그대로 옮기고 `same_styles.py` 로 견준다. 파일 한도가 500줄이라 지도는 셋, 실측 현황은 둘로 나눈다. 옛 CSS 에 `!important` 가 있으면 한도에 걸린다. 풀 수 있는 것만 풀고 나머지는 8절에 적는다.
5. **`style=` 215곳 · `on…=` 42곳**은 CSS 클래스와 TS 의 듣는 함수로 옮긴다. 보이는 모양과 동작은 그대로다. Jinja 로 값을 넣던 `style=`(너비 · 색)은 `data-*` 와 CSS 변수로 바꾼다.
6. **템플릿 한도 300줄.** 큰 템플릿은 뜻이 갈리는 곳에서 조각으로 쪼갠다(머리 · 거르기 · 표 · 창). `id` · `class` · `data-*` 는 글자 그대로 둔다. 다른 구역의 스크립트와 시험이 이 표시를 읽는다.
7. **`templates/measurement/layout.html` 30줄**은 실측 현황과 주문판 셋이 함께 쓰는 틀이다. 스위치마다 한 벌씩 베끼면 겹침 검사에 걸린다. 바탕 틀로 올릴지 구역마다 다르게 줄일지는 R14-c0 이 `clean_area.py` 를 돌려 보고 정한다.

## 3. 옛 파일 → 새 파일

파이썬은 표 셋이 전부다. 표의 새 파일 · 이름 목록은 `tools/qa/moves/measurement/R14-m1.json` · `R14-r1.json` · `R14-g1.json`, 미리 보기 전문은 `dry_m1.txt` · `dry_r1.txt` · `dry_g1.txt` 에 있다. 표마다 `logger` 는 새 파일에서 새로 만든다(도구가 옛 자리 것을 부르게 둔다).

### 3-1. 실측 현황 `measure` (`foms/areas/measure/`, 새 파일 17 · 2,628줄)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `measurement_dashboard_filters.py` · `measurement_time.py` · `measurement_dates.py` · `routes.py` 의 지역 묶기 11개 · `visit_check.py` 의 표시 읽기 · `manager_color.py` | `schemas/filters.py`(93) · `visit_time.py`(200) · `dates.py`(62) · `region.py`(188) · `visit_marks.py`(96) · `color_slots.py`(54) | `parse_measurement_dashboard_filters` 61줄 · `extract_all_measurement_dates` 갈래 · `parse_measurement_time_minutes` 52줄 — **뜻은 한 글자도 안 바꾸고 도우미만 뺀다**(방문 시간은 전날 17시의 예정값일 뿐이다). `region.py` 는 옛 파일을 읽을 때 돌던 `MEASUREMENT_SIGUNGU_TO_SIDO.update` 두 줄을 직접 적는다 |
| `manager_color.py:load_manager_color_slots` · `same_day_mark.py` · `measurement_read_model.py` 의 조회 · `measurement_undated.py` 의 조회 | `queries/people.py`(68) · `scope.py`(97) · `undated.py`(141) | 조회를 짜는 함수는 손대지 않는다 |
| `measurement_manager_colors.py` · `visit_check.py` 의 묶기 · `site_memo.py` · `measurement_read_model.py` · `measurement_undated.py` | `service/manager_colors.py`(150) · `glance.py`(113) · `panel.py`(207) · `main_rows.py`(242) · `undated.py`(246) | `compute_measurement_panel_assembly` 127 · `build_measurement_main_rows` 104 · `collect_measurement_undated_orders` 64 · `build_measurement_glance_groups` 58 을 나눈다. `undated.py` 는 `flask.url_for` 를 쓴다 — 주소는 routes 가 만들어 넘긴다 |
| `foms/web/measurement/dashboard.py`(실측 현황 몫) | `routes/page.py`(624 — 한도 넘음) | **`erp_measurement_dashboard` 387줄.** 단계 함수로 나눠 `service/` 로 내린다: 거르는 값 → 지도로 넘기기 → 60일 창 바탕 → 내 것만 → 날짜 칸(캐시) → 목록(캐시) → 살 붙이기 → 담당 거르기 → 제품 줄(캐시) → 동행 전달 → 휴대폰 줄 → 다녀옴 표시 → 한눈 묶음과 색 → 태블릿 카드 → 네이버 띠 → 그리기. 캐시 이름 · 지문 · 값 모양과 `phase(…)` 구간 재기는 그대로 |
| `foms/api/measurement/routes.py` · `foms/api/orders/measurement_visit.py` | `routes/api.py`(339) · `routes/visit.py`(223) | `api_erp_measurement_summary` 140 · `api_erp_measurement_update` 121 · `measurement_visit_response` 120. 권한 문 셋(`login_required` · `erp_edit_required` · 역할)을 옛 차례대로 단다. 주문 blueprint 의 얇은 view 하나를 새로 적는다 |
| 화면 | `templates/measure/`(조각 열둘쯤) · `frontend/measure/`(표 `R14-m3` 8파일 · `R14-m4` 5파일 · `R14-m5` 5파일) · CSS 넷쯤 | `dashboard.js` 는 680줄짜리 한 덩이 함수다. 도구가 옮긴 뒤 뜻대로 나눈다(m3 에서 나눌 함수 13개 1,296줄 · m4 5개 125줄 · m5 3개 297줄). 스크립트 15개를 차례로 싣던 `measurement-entry` 사슬은 엔트리 하나가 된다 |

### 3-2. 주문판 `regional` (`foms/areas/regional/`, 새 파일 8 · 1,006줄)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `regional_missing_orders.py` · `regional_checklist.py` · `dashboard.py:_fetch_legacy_dashboard_orders` | `queries/missing.py`(67) · `queries/orders.py`(32) · `service/missing.py`(92) · `service/checklist.py`(67) | 없음(판정 "그대로") |
| `dashboard.py`(주문판 몫) | `routes/page.py`(278) · `routes/metro.py`(214) | `regional_dashboard` 153 · `self_measurement_dashboard` 61 · `metropolitan_dashboard` 196. 주문을 고르고 묶는 일을 `service/` 로 내린다 |
| `foms/api/orders/regional.py` · `foms/api/regional_share.py` | `routes/status.py`(341) · `routes/share.py`(112) | `update_regional_memo_response` 127 · `update_regional_status_response` 98(DB 를 바로 만진다). 주문 blueprint 의 얇은 view 둘을 새로 적는다. 공유 주소의 권한 정책(관리 업무)은 그대로 |
| 화면 | `templates/regional/` · `frontend/regional/`(표 `R14-r2` 3파일 + 안쪽 스크립트) · CSS | 안쪽 스크립트 1,737줄(지방 908 · 자가실측 577 · 수도권 252)은 2-1 의 차례로. 체크 칸 · 메모 저장이 여기에 있다. `complete-order-btn.js/css` 는 공용 조각도 싣는 것이라 옮기지 않고 옛 파일을 그대로 싣는다 |

### 3-3. 지도 `site_map` (`foms/areas/site_map/`, 새 파일 13 · 2,216줄)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `erp_map.py` 의 값 읽기 | `schemas/map_filters.py`(55) | `_MAP_SCAN_MAX_LIMIT` 가 환경 변수를 읽는다 — 바탕의 설정으로 |
| `erp_map.py:_query_map_orders` · `map_snapshot.py` 의 조회 | `queries/map_orders.py`(56) · `measure_orders.py`(146) | `build_measurement_map_query` 55. 넓은 `except` 하나 |
| `erp_map.py` · `map_snapshot.py` · `measurement/map.py` | `service/payload.py`(205) · `snapshot.py`(323) · `geocode_queue.py`(166) | `build_measurement_snapshot` 147 · `_build_map_payload` 87 · `_extract_map_order_display` 74 · `_resolve_pending_geocodes` 66 · `_extract_order_display_fields` 62. 변환기 하나를 잠금과 `global` 로 돌려쓰는 것은 바탕으로(4-3) |
| `erp_map.py` 의 주소 | `routes/page.py`(18) · `data.py`(172) · `address.py`(112) | `api_map_data` 95 · `api_update_order_address` 88. `dashboard=as` · `shipment` 갈래는 `foms.api` 를 부르지 않고 바탕의 등록부로 넘긴다(4-3) |
| `map_generator.py` · `erp_map.py:api_generate_map` · `map.py:measurement_generate_map_response` | `schemas/map_page_style.py`(24) · `map_page_script.py`(478) · `service/map_page.py`(488) · `routes/fallback.py`(188) | `create_map` 234 · `api_generate_map` 111 · `measurement_generate_map_response` 52. `_MAP_ROUTE_JS` 는 파이썬 글 안에 든 476줄 스크립트다. 그대로 옮기고 8절에 적는다 |
| 화면 | `templates/site_map/` · `frontend/site_map/`(표 `R14-g3` 15파일) · CSS 다섯쯤 | 나눌 함수 20개 1,255줄(`loadOrderDetail` 125 · `updateOrderList` 99 · `openMapManagerEdit` 99 · `applyAddressEdit` 89 등) |

### 3-4. 태블릿 실측 양식 `measure_form` (`frontend/measure_form/`, 표 `R14-f1` 14파일)

`tablet-measure-form.js` 3,003줄(옮길 것 176개) · `tablet-measurement.js` 360줄(39개) · CSS 1,146줄. 나눌 함수 22개 1,029줄(`applyFieldEdit` 119 · `buildConversionText` 107 · `saveNow` 82 · `openPopup` 80 · `uploadFiles` 75 등). 주문을 읽고 쓰는 주소는 주문 구역 것을 그대로 부른다(새 서버 코드 없음).

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

### 4-1. 옛 자리에서 그대로 부르는 것

`foms.services.*` 는 구역 코드가 부를 수 있다(확인: `clean_area.py`). 캐시 도구(`dashboard_cache`) · 화면 표시 도우미(`erp_display`) · 권한(`erp_permissions`) · 주문 고치기(`revision.execute_order_mutation` · `order_mutation_policy`) · 셸 조각 답(`erp_shell_http`) · 구간 재기 · 기능 스위치 · 주소 변환기 · 지방 도면 공유의 읽는 이름은 옛 자리에서 부른다. 캐시 도구를 구역에서 바로 불러도 되는지는 넷째 구역의 작은 시험 1 의 답을 따른다.

### 4-2. 구역 코드가 바로 못 부르는 것

| 지금 부르는 것 | 바꿀 길 |
|---|---|
| `foms.web.auth` 의 `login_required` · `log_access` | `foms.core.auth`(있다. 표의 `keep_calling` 이 바꿔 준다) |
| `foms.web.auth` 의 `role_required` · `get_user_by_id`, `erp_edit_required` | 바탕에 더한다(4-3. 역할 문은 셋째 구역이 만든다) |
| `foms.api.drawing.erp_orders_drawing.log_access`(공유 주소가 돌아서 부른다) | `foms.core.auth.log_access` |
| `foms.api.cs.as_map` · `foms.api.shipment.ship_map` | 바탕의 지도 자료 등록부 |
| `foms.services.jobs.queue` · `jobs.tasks` 의 좌표 찾기 | `foms/core/jobs.py` 에 넣는 함수 하나. 작업 이름 글자는 그대로 |
| `threading` · `global` · `os.environ` | 바탕의 변환기 돌려쓰기와 설정 읽기 |

### 4-3. 바탕에 더할 것 (R14-c0. `docs/plans/areas/measurement-needs.tsv` 17줄)

1. `foms/core/auth.py`: 주문을 고칠 수 있는 사람만 들이는 문 · 사람 번호로 읽기. 역할 문은 R3-c0 것을 쓴다.
2. `foms/core/jobs.py`: 좌표 찾기를 대기열에 넣는 함수.
3. `foms/core/` 에 **지도 자료를 내는 쪽 등록부**: 이름(`as` · `shipment`)으로 함수를 찾는다. 옛 AS · 출고 코드는 `foms/platform/` 에서 등록한다. 지도 구역은 `foms.api` 를 모른 채 넘긴다.
4. `foms/core/` 에 주소 변환기 하나를 만들어 돌려쓰는 함수. 시험과 준비물 서버가 가짜로 갈아 끼우는 자리도 여기다(7절의 바깥 막기).
5. 회사 설정에서 카카오 열쇠 둘 · 지도 기본 중심 · 한 번에 훑을 주문 수를 읽는 함수. 구역 코드는 열쇠 글자와 환경 변수를 모른다(여러 회사 규칙).
6. `frontend/shell/`: 카카오 SDK 불러오기 · 표 열 너비 · 그림으로 저장. 뒤의 둘은 다른 구역도 쓰게 될 것이라 여기 둔다(짐작. 쓰는 곳이 실측뿐이면 구역에 둔다).
7. "이 요청이 새 코드로 가는가"를 템플릿에서 묻는 도우미는 R4-c0 것을 쓴다. 주소가 없는 스위치(`measure_form`)를 `area_switch.install` 이 받아 주는지는 확인하지 못했다. 안 되면 `uses_new("measure_form")` 만 쓰는 줄을 더한다.
8. 도구(도구 일꾼 몫): `move_script.mjs` 가 템플릿 안 스크립트를 읽고 미리 보기를 하는 것 · `move_code.py` 가 앞 표가 옮긴 같은 파일의 이름을 새 자리로 부르게 하는 것. 없어도 일은 된다(2-1 과 표 합치기로 돌아갔다). 있으면 화면 작업이 빨라진다.

## 5. 준비물과 장면 (가장 먼저 만든다)

`tools/qa/fixtures` · `profiles` · `urls` · `test_lists` · `behave` 에 실측 것은 하나도 없다(확인). 실제 고객 · 직원 이름과 주소는 쓰지 않는다.

- 사람과 기기: 관리자 · 실측 담당 둘 · 영업 · 프리랜서 · 권한 없는 사람. PC · 태블릿(가로 나눠 보기) · 휴대폰(한눈 목록).
- 실측 현황: 오늘 · 내일 · 지난 날 · 날짜 없는 주문, 방문 시간 글의 여러 꼴(오전 · 오후 · 몇 시 · 빈 값 · 읽을 수 없는 글 — 옛 코드가 내는 답 그대로가 정답이다), 담당이 빈 것, 다녀옴 표시가 있는 것, 동행 전달, 당일 알림이 간 것, 손으로 더한 줄, 네이버 주문, 60일 창 밖의 주문.
- 주소 갈래: 날짜 하나 · 기간 · 담당 · 찾는 말 · 내 것만 · `open_map` · `?view=fragment`, 캐시가 빈 때와 찬 때, 자정 앞뒤(한국 시각).
- 주문판: 지역마다 한 건, 체크 칸 네 가지 상태, 메모 있는 것, 공유를 보낸 것 · 안 보내기로 한 것, 주문판에서 빠진 지방 주문, 자가실측 네 칸이 다 찬 것, 동시에 고쳤을 때(If-Match).
- 지도: 좌표가 있는 것 · 없는 것 · 찾기에 실패한 것, 같은 자리에 겹친 것, `dashboard` 값 넷(없음 · `measurement` · `as` · `shipment`), 길 찾기, 주소 고치기.
- 태블릿 양식: 칸마다 고치기 · 사진 올리기 · 저장 · 실측 완료. 바깥으로 나가는 단추(채널톡 · 알림톡 · 공유 문자)는 누르는 곳까지만 보고 요청은 준비물 서버가 막는다.

## 6. 작업 목록 (모두 18개. `docs/plans/areas/measurement-tasks.json`)

끝났다는 기준의 줄임말은 넷째 구역과 같다: [앱] · [깨끗] · [옮김] · [시험] · [틀림] · [빌드] · [비교] · [화면] · [속도].
**[옮김] 에 더하는 것(12-25 사장님 결정).** 표를 `tools/qa/moves/` 에 두고 `same_code.py` · `same_script.mjs` 를 CI 에 건다. 다른 창이 옛 함수를 고쳤는데 새 짝이 그대로면 빨개진다. 손본 함수는 "표대로만 다름 · 손봄" 목록에 옛 함수의 지문을 적어 두어, 옛 쪽이 바뀌면 그 함수도 다시 보게 한다(도구가 지문을 받아 주는지는 짐작이다. 안 되면 도구 일꾼에 청한다). 다른 창의 새 기능은 멈추지 않는다.
이미 깨끗한 코드는 그대로 옮기고 엉킨 곳(3절의 손볼 것)만 새로 쓴다. 옛 결함은 고치지 않고 8절에 더한다. 일꾼마다 `git clone --shared` 사본을 따로 쓴다.

| 번호 | 할 일 | 옛 줄 / 손 | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| R14-a1 | 경계를 도구에 옮긴다. `AREAS` 에 새 폴더 줄 넷, 기능 목록의 주소를 17줄로 바로잡고, 표 아홉을 저장소에 둔다 | - | `areas.py --list` 가 1절과 같다. 파이썬 표 셋 미리 보기 종료 0 | - | fixer(Sonnet) medium |
| R14-p1 | 준비물 · 주소 목록 · 견주기 표 넷 · 눌러 보는 묶음 · 바깥 막기(5절 · 7절) | - | 옛 대 옛 [비교] · [화면] 0. 갈래마다 장면이 있다. `effects.jsonl` 에 바깥으로 나간 요청 0 | a1 | fixer(Opus) high |
| R14-p2 | 시험 표와 시험 목록. 캐시 조각 셋의 이름 · 지문 · 값 모양, 방문 시간 읽기의 답을 옛 코드에 대고 시험으로 고정한다. 옛 자리를 글자로 적은 시험 일곱 곳을 표로 돌린다 | - | 옛 코드로 모두 초록. 목록에서 빠진 시험 0 | a1 | fixer(Opus) high |
| R14-c0 | 바탕(4-3)과 빈 틀 넷 | - | [앱] · 빈 엔트리로 [빌드] · 스위치 시험 초록 · 등록부와 변환기 갈아 끼우기 시험 | a1 · R3-c0 · R4-c0 | fixer(Opus) high |
| R14-m1 | `measure` 를 표대로 옮기고 `schemas` · `queries` · `service` 를 손본다. 도구가 만든 `routes/` 세 파일은 건드리지 않는다 | 1,599 / 534 | [옮김] · [시험] · 같은 준비물로 옛 함수와 새 함수의 답이 글자 그대로 같다(날짜 칸 · 목록 · 날짜 없는 주문 · 방문 시간) | p1 · p2 · c0 | fixer(Opus) high |
| R14-m2 | `measure` 의 `routes/` 를 손본다(387줄 함수). 새 주소는 **옛 템플릿을 그대로** 그린다 | 1,029 / 837 | [옮김] · [시험] · 새 대 옛 HTML 이 글자 그대로 같다(PC · 태블릿 · 휴대폰 · 조각) · [비교] · [속도] · 돌지 않은 갈래 0 | m1 | fixer(Opus) high. 모자라면 Fable |
| R14-r1 | `regional` 을 표대로 옮기고 손본다(지방 · 자가실측 · 체크 칸 · 메모 · 공유). `routes/metro.py` 는 건드리지 않는다 | 810 / 439 | [옮김] · [시험] · 옛 템플릿으로 HTML 이 같다 · 저장 뒤 주문 자료와 기록이 같다 · [비교] | p1 · p2 · c0 | fixer(Opus) high |
| R14-g1 | `site_map` 을 표대로 옮기고 지도 자료 · 주소 고치기를 손본다. 서버가 만드는 지도 네 파일은 건드리지 않는다 | 1,082 / 795 | [옮김] · [시험] · `/api/map_data` 답이 `dashboard` 값 넷에서 같다 · [비교] · 대기열에 들어간 작업이 같다 | p1 · p2 · c0 | fixer(Opus) high |
| R14-g2 | 서버가 만드는 지도(`service/map_page.py` · `schemas/map_page_*` · `routes/fallback.py`)를 손본다 | 1,134 / 397 | [옮김] · [시험] · `/api/generate_map` 이 낸 HTML 이 글자 그대로 같다 | g1 | fixer(Sonnet) high |
| R14-m3 | 실측 현황 PC · 태블릿 화면(템플릿 · 표 스크립트 · CSS) | 3,700쯤 / 1,296 + 템플릿 | [옮김] · [빌드] · [화면] 0 · [속도]. 줄 고치기 · 열 너비 · 손으로 더한 줄 · 동행 전달이 된다 | m2 | fixer(Opus) high |
| R14-m4 | 실측 현황 휴대폰 한눈 목록 | 2,730쯤 / 125 + 템플릿 | [옮김] · [빌드] · [화면] 0(휴대폰). 탭 · 아래 창 · 다녀옴 표시가 된다 | m2 | fixer(Sonnet) high |
| R14-m5 | 그림으로 저장(저장 창 포함). 옛 파일은 빌려 쓰는 곳이 있어 그대로 둔다 | 823 / 297 | [옮김] · [빌드] · 같은 표에서 뽑은 그림이 옛것과 같다 | c0 | fixer(Sonnet) medium |
| R14-r2 | 지방 주문판 화면 | 3,050쯤 / 안쪽 스크립트 908 | [옮김] · [빌드] · [화면] 0. 체크 칸 · 메모 · 공유 · 빠진 주문 띠가 된다 | r1 | fixer(Opus) high |
| R14-r3 | 자가실측 주문판 화면 | 1,450쯤 / 안쪽 스크립트 577 | [옮김] · [빌드] · [화면] 0 | r1 | fixer(Sonnet) high |
| R14-r4 | 수도권 주문판(서버 손보기 + 화면). 10절의 답에 따라 뺀다 | 1,650쯤 / 196 + 252 | [옮김] · [시험] · [빌드] · [화면] 0 | r1 | fixer(Sonnet) high |
| R14-g3 | 지도 화면(템플릿 3,110 · 스크립트 셋 · CSS). 한 화면이라 나누지 않는다 | 5,150쯤 / 1,255 + 스타일 | [옮김] · [빌드] · [화면] 0(카카오를 막은 채) · 스테이징에서 진짜 지도를 눌러 본 기록 | g1 · g2 | fixer(Opus) high. 모자라면 Fable |
| R14-f1 | 태블릿 실측 양식과 셸에서 하나만 싣기 | 4,510쯤 / 1,029 | [옮김] · [빌드] · [화면] 0(태블릿) · 저장한 주문 자료가 옛것과 같다 · 옛 양식과 새 실측 현황, 새 양식과 옛 실측 현황을 섞어도 된다 | m2 | fixer(Opus) high |
| R14-z1 | 덩이마다 전체 견주기와 켜기 준비 | - | 다른 것 0 · `feature_match.py` 종료 0 · 속도 표 | 그 덩이의 작업 | reviewer(Opus) high |

"옛 줄 / 손"의 손은 한도를 넘어 사람이 나눌 함수의 줄 수다. 화면 작업의 옛 줄은 템플릿 · 스크립트 · CSS 를 더한 어림이다.

### 차례

1. R14-a1 → R14-p1 · R14-p2 · R14-c0 을 함께. R14-c0 은 셋째 · 넷째 구역의 바탕이 deploy 에 오른 뒤에 시작한다.
2. R14-m1 · R14-r1 · R14-g1 · R14-m5 를 함께(일꾼 넷). m1 뒤에 m2, g1 뒤에 g2.
3. 화면: R14-r2 · R14-r3 · R14-r4(r1 뒤), R14-g3(g2 뒤), R14-m3 · R14-m4 · R14-f1(m2 뒤)을 함께.
4. R14-z1 은 덩이가 끝날 때마다 돌린다. 지도가 먼저 끝나면 지도만 견줘 먼저 올린다.

### 운영을 새 코드로 바꾸는 차례와 되돌리는 법

- 차례는 작은 것부터: `site_map` → `regional` → `measure` → `measure_form`. 덩이마다 스테이징 "모두" → 운영 "관리자만" → 운영 "모두", 단계마다 사장님 승인을 받는다.
- `measure` 를 운영에서 "모두"로 넘기는 때는 실측 담당이 하루를 여는 아침과 전날 일정을 정하는 17시 앞뒤, 01:30~02:30 · 05:31 · 07:30 을 피한다. 넘긴 뒤 한 시간 동안 느린 요청과 오류를 본다.
- 되돌리기: 스위치를 `old` 로(3초 안, 배포 없음). 이 구역의 새 코드는 워커 · 밤 작업에 닿지 않아 배포를 되돌릴 일이 없다. 캐시 이름과 값 모양, 주문에 적는 칸이 같아 되돌릴 때 비우거나 고칠 것이 없다.

## 7. 위험한 곳과 막는 방법

| 위험 | 막는 방법 |
|---|---|
| **387줄 함수를 나누다 갈래를 빠뜨린다.** 아주 많이 열리고 캐시 조각 셋 · 기기 갈래 셋 · 조각 답이 얽혀 있다 | 서버를 먼저 옮기고 옛 템플릿을 그대로 그려 HTML 을 글자로 견준다(R14-m2). 화면은 그 뒤다. 캐시가 찬 채로 스위치를 오가며 견준다. [틀림] 은 캐시 이름 · 60일 창 · 내 것만 · 기기 갈래로 |
| **템플릿 안 스크립트 3,450줄을 도구가 못 읽는다.** 주문판의 체크 칸 · 메모 저장이 여기 있다 | 2-1 의 차례(Jinja 줄만 손으로 → 뽑아서 도구로 → 견주기). 받아쓰지 않는다. 저장은 누른 뒤 주문 자료와 기록을 옛것과 견준다 |
| **태블릿 실측 양식은 모든 화면에 실리고 주문을 저장한다.** 돈 셈과 바깥 발송 단추가 들어 있다 | 스위치를 따로 두고 맨 나중에 켠다. 셸은 도우미로 하나만 싣는다. 돈 셈 글은 판정 "그대로"만 받는다(나눠야 하면 같은 값을 넣어 답을 견주는 시험부터). 옛 · 새를 섞은 두 조합을 본다 |
| **바깥으로 나간다(카카오 · 채널톡 · 알림톡 · 문자).** | 아래 "바깥을 막는 자리" |
| 지도는 로컬에서 카카오가 도메인 때문에 막힌다. 로컬 견주기는 서버가 만든 지도 길만 본다 | 그 길(R14-g2)의 HTML 을 글자로 견준다. 카카오 지도는 스테이징에서 사람이 눌러 본다(핀 · 겹친 자리 · 길 찾기 · 주소 고치기 · 휴대폰 아래 창). `site_map` 을 가장 먼저 켜서 오래 지켜본다 |
| 방문 시간에 새 뜻이 붙는다 | `visit_time.py` 는 글자 그대로 옮긴다. "다음 방문" · 시간순 강조 · 바뀜 표시 같은 것을 만들지 않는다. 옛 답을 R14-p2 가 시험으로 고정한다 |
| 옮기는 동안 다른 창이 옛 파일을 고친다. 12-10 뒤 이 구역 파일에 닿은 커밋이 37개다(`regional_dashboard.html` 10 · `dashboard_scripts.html` 7 · `measurement-entry.js` 6 · `map_view.html` 5) | 6절의 [옮김] 자동 검사. 템플릿은 도구가 지문을 못 뜨므로 화면 작업을 시작할 때와 올리기 직전에 옛 템플릿의 `git log` 를 본다 |
| 주문판 셋의 안쪽 스크립트에 이름이 같은 함수가 있다(지방 16개 · 자가 14개 가운데 다섯, 셋 모두에 둘). 몸이 글자까지 같은지는 견줘 보지 않았다 | 같으면 먼저 만드는 쪽(R14-r2)의 파일을 뒤 작업이 가져다 쓰고, 다르면 이름을 달리 붙여 그대로 옮긴다. 어느 쪽이든 하나로 합쳐 고쳐 쓰지 않는다(동작이 달라진다). 겹침 검사는 화면 작업마다 `clean_area.py regional` 로 본다 |
| 옛 CSS 가 전역으로 실려 새 CSS 가 모자라도 "같음"이 나온다(태블릿 묶음) | 견줄 때 새 코드 쪽에서 옛 CSS 를 빼고 본다 |
| 권한 문을 빠뜨린다(새 view 는 옛 데코레이터를 스스로 달아야 한다) | R14-p1 장면에 권한 없는 사람을 넣는다. 주소 17개마다 "못 들어온다"를 견준다 |

### 바깥을 막는 자리

| 나가는 곳 | 막는 자리 |
|---|---|
| 카카오 주소 · 키워드 찾기, 카카오모빌리티 길 찾기(변환기의 요청 셋) | 바탕의 변환기 자리에 가짜를 끼운다. 시험은 `tests/support/geocode_stubs.install_fake_converter`, 준비물 서버는 같은 가짜에 적어 둔 답을 준다 |
| `/api/address/search` 의 요청 둘(변환기를 안 거친다) | 준비물 서버가 이 주소를 통째로 가짜 답으로 덮는다. `compare_server.py` 의 `effects.jsonl` 에 남는지 본다 |
| SIDEFX 워커의 좌표 처리기 | 견줄 때 워커를 돌리지 않는다. 대기열 · outbox 에 **들어간 줄**만 견준다(열쇠 없이 돌리면 열 번 뒤 죽은 줄이 쌓인다) |
| 브라우저의 카카오 SDK | `fixture_browser.py` 가 바깥 주소를 막는다. 약속이 "안 됨"으로 풀려 서버가 만든 지도 길이 돈다 |
| 채널톡 · 알림톡 · 푸시 · 공유 문자(양식의 단추, 지방 도면 공유 보내기) | 준비물 서버에서는 보내는 쪽을 가짜로 둔다. 스테이징에서는 누르지 않는다(스테이징 채널톡 방은 진짜 방이다) |

### 다른 창과 부딪힐 파일

- `foms/platform/new_areas.py` · `vite.config.mjs` · `tools/qa/areas.py` · `foms/core/auth.py` · `jobs.py` · `settings.py`: 자기 줄만 더하고, 이 파일들만 담은 커밋으로 따로 올린다.
- `templates/partials/shared/layout_scripts.html` · `css_bundles/foms-tablet-bundle.html` · `foms/platform/template_warm.py`: R14-f1 과 화면 작업이 한 줄씩만 고친다. 고치기 전에 총괄에 알린다.
- `foms/api/orders/__init__.py` 는 고치지 않는다(endpoint 이름을 그대로 두고 스위치가 갈아 끼운다).

### 먼저 해 볼 작은 시험 셋

1. 사본에서 `R14-m1.json` 을 `--write` 로 옮기고 아무것도 나누지 않은 채 `FOMS_NEW_AREAS=measure` 로 `/erp/measurement` 의 HTML 이 글자 그대로 같은지 본다. 같으면 R14-m2 의 안전 그물이 선 것이다.
2. `regional_dashboard.html` 의 Jinja 두 곳을 `data-*` 로 바꾼 사본을 뽑아 도구에 넣어 본다. 읽히면 2-1 의 차례가 주문판 셋에 통한다(30분).
3. 준비물 서버에서 지도 화면을 열어 바깥 요청이 0 이고 서버가 만든 지도가 뜨는지 본다. 안 뜨면 로컬에서 지도를 견줄 길이 없으니 R14-g3 의 기준을 스테이징 쪽으로 옮긴다.

## 8. 옛 동작대로 옮기고 따로 보고할 것

- `/erp/measurement` 는 30일 동안 실패 답이 자주 있었다(확인). 까닭은 모른다. 화면을 급히 떠나 끊긴 요청도 들어간다. 새 코드는 같은 때 같은 답을 내는지만 맞춘다.
- `_MAP_ROUTE_JS`(파이썬 글 안의 476줄 스크립트)와 서버가 만드는 지도 쪽의 안쪽 스타일은 그대로 옮긴다. 깨끗이 하려면 화면을 다시 짜야 해서 이번 일이 아니다.
- `/metropolitan_dashboard` 는 메뉴 어디에도 가는 길이 없다(확인). 10절.
- 변환기를 안 거치고 바깥으로 나가는 주소 찾기(`foms/api/address.py`)는 공용 틀 차례에 변환기 뒤로 모으는 것이 좋다(제안).
- 옛 CSS 의 `!important`, 템플릿의 `style=` · `on…=` 은 옮기면서 없애되 보이는 모양은 그대로 둔다. 못 없앤 것은 여기에 더한다.
- 지도의 주소 고치기는 지운 주문도 고친다. 수도권 주문판의 조회는 다른 두 판과 달리 `active_filter` 를 쓰지 않는다. 둘 다 옛 동작 그대로 옮겼다.
- 실측 시간 읽기는 `오전: 11~/오후 2시반~` 같은 글을 120분으로 읽는다. 옛 동작 그대로 옮긴다.

## 9. 정한 것 (까닭과 함께. 총괄이 뒤집을 수 있다)

1. 스위치는 넷이다(2절). 이름은 `measure` · `regional` · `site_map` · `measure_form`. 이미 있는 이름 일곱과 겹치지 않고 `clean_area.py` 가 넷 모두 빈 구역으로 읽는다(확인).
2. 좌표 · 주소 변환 · 알림 · 자동 공유는 옮기지 않는다. 워커에서 도는 것은 스위치로 못 되돌리므로 한 번에 옮기는 공용 틀 차례가 맞다.
3. 주문 blueprint 의 세 주소는 가져온다. 주문 구역(20번)이 뒤에 옮길 때 이 셋은 이미 새 코드다.
4. 파이썬 표는 작업마다가 아니라 스위치마다 하나다. 같은 옛 파일을 두 표가 나눠 가지면 뒤 표의 새 파일이 옛 `foms.api` · `foms.web` 자리를 부르게 된다(확인). 앞 작업이 한 번에 옮기고 뒤 작업은 자기 파일만 손본다.
5. 실측 현황과 주문판은 서버 먼저, 화면 나중이다. 서버만 바꾼 때에는 HTML 을 글자 그대로 견줄 수 있다.
6. 화면 하나는 일꾼 하나가 맡는다. 지도 화면(5,150줄)과 태블릿 양식(4,510줄)은 크지만 나누지 않는다. 도구가 옮기는 몫이 커서 손이 가는 것은 넷에 하나쯤이다.
7. 켜는 차례는 덜 쓰는 것부터, 주문을 저장하는 양식을 맨 나중에.

## 10. 사장님께 여쭐 것

1. **수도권 주문판을 옮길지 뺄지.** `/metropolitan_dashboard` 는 30일 동안 한 번도 안 열렸고 메뉴에서 가는 길도 없다(확인). 템플릿 1,455줄과 함수 196줄이다. 답을 주실 때까지는 맨 뒤 작업(R14-r4)으로 떼어 둔다. 안 쓴다고 하시면 그 작업만 뺀다. 그래도 옛 주소는 옛 코드를 지우는 창이 열릴 때까지 지금처럼 열린다. 어느 쪽이든 다른 작업은 바뀌지 않는다.
2. 운영에 올리기와 운영 스위치 넘기기는 지침서대로 그때마다 여쭌다. 지금 고르실 것은 없다.
