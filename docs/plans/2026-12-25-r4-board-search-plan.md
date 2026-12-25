# 넷째 구역 "현황판 · 검색"을 새 자리로 옮기는 계획

바탕 문서: `docs/plans/2026-12-22-clean-code-plan.md`(큰 계획) · `docs/guides/AREA_MOVE_GUIDE.md`(구역을 옮기는 지침서. 아래에서는 "지침서") · `docs/specs/2026-12-23-multi-company_SPEC.md`(여러 회사) · `docs/plans/2026-12-24-r3-admin-records-plan.md`(셋째 구역. 이 글의 꼴을 여기서 땄다). 기능 목록은 `docs/plans/areas/board-search.md`, 옮길 표는 작업마다 하나씩 `tools/qa/moves/board-search/R4-*.json` 이다.
"확인"은 코드를 읽거나 명령을 돌려 본 것이고 "짐작"은 그렇지 않은 것이다.

## 0. 한눈에

1. 큰 계획은 이 구역을 "16,768줄 · 주소 14 · 저장이 거의 없다"고 봤다. 저장이 하나뿐인 것은 맞다(달력 금액 색). 그러나 파일 61개 16,956줄 가운데 절반쯤은 이 구역 것이 아니다(확인). 캐시 도구는 다른 구역 열네 곳이 137군데에서 부르고, 작업 대기열과 영업일 달력도 공용이다. 주문 상세 스크립트 묶음과 주소 둘은 주문 구역 것이다.
2. 그래서 이번에 옮기는 것은 세 덩이다. 과거 이력 `history`(주소 2) · 통합 검색 `search`(주소 2) · 현황판 `board`(주소 8). 스위치도 셋이고 이 차례로 켠다.
3. 이번 구역부터는 받아쓰지 않고 도구가 옮긴다. 파이썬은 이름 207개 4,864줄이 새 파일 30개로 간다. `move_code.py` 로 표 넷을 파일에는 쓰지 않고 미리 보니 종료 0 이었다(확인. 도구 일꾼의 사본에서 돌렸다). 사람이 손댈 함수는 길거나 갈래가 많은 것 17개와 DB 를 직접 만지는 것 10개뿐이다(3절. 이력의 긴 함수 둘은 이미 나눴다).
4. 과거 이력은 두 도구 일꾼이 시험 삼아 이미 옮겼다. 그래서 첫 화면 작업(R4-h1)은 바탕이 있다. 남은 것은 폴더 이름 바꾸기와 템플릿 · CSS 다.
5. 작업은 모두 12개다. 준비 넷이 먼저고, 서버 옮기기 넷은 함께 돌고, 화면 셋이 뒤따르고, 마지막에 전체를 견준다.
6. 가장 큰 위험은 셋이다. 모든 직원이 날마다 처음 여는 화면의 391줄짜리 함수를 나누는 일, 옛 코드와 새 코드가 같은 캐시를 함께 쓰는 일, 모든 화면에 실리는 스크립트와 CSS 는 지금 틀로는 스위치로 가를 수 없다는 것(7절).
7. 끝났다는 기준에 속도 견주기를 넣었다(6절 [속도]). 옛것보다 느려지면 끝난 것이 아니다.

## 1. 구역 경계

### 넣는 것 (주소 12개)

"얼마나 쓰나"는 운영 접속 기록을 보고 적은 것이다. 화면 안에서만 도는 기능과 `?view=fragment` · `?q=` · `?team=` 처럼 물음표 뒤로 갈리는 기능은 이 기록으로 보이지 않는다.

| 스위치 | 주소 | 얼마나 쓰나 |
|---|---|---|
| `history` | `GET /erp/history/` | 아주 많이 |
| | `GET /erp/history/tablet-sheet/<id>` | **한 번도 안 쓰임.** 새 코드로 옮기지 않는다(9절 7번) |
| `search` | `GET /api/foms/search/fragment` | 자주 |
| | `GET /api/foms/search` | 드물게 |
| `board` | `GET /erp/dashboard` | 아주 많이 |
| | `GET /erp/dashboard/`(끝에 빗금) | **한 번도 안 쓰임** |
| | `GET /erp/dashboard/tablet-sheet/<id>` | 가끔 |
| | `GET /erp/dashboard/field-ops` · `field-calendar` · `construction-day-counts` | 가끔 · 가끔 · 자주 |
| | `GET /erp/dashboard/calendar-colors` | 드물게 |
| | `POST /erp/dashboard/calendar-colors`(하나뿐인 저장) | **한 번도 안 쓰임** |

한 번도 안 쓰인 주소 셋도 그대로 옮긴다. 뺄지는 사장님이 정하신다(10절). 구역 목록에는 없지만 이 화면 것이라 들여오는 파일은 넷이다(확인): `static/js/foms/mobile-tower.js`(287줄) · `mobile-tower-colors.js`(178줄) · `templates/partials/shared/foms_search_overlay.html`(56줄) · `foms_search_results_partial.html`(61줄).

주소는 없지만 이 구역이 옮기는 것(파일 주인 표 `docs/plans/areas/owners.md`): 서울 날씨 셋(`foms/services/integrations/kma/`), 달력 사진 고르기, 전화 기록 CSS, 첫 화면 CSS, 태블릿에서 주문 여럿 고르기(`tablet-bulk-select.js`).

### 빼는 것

| 무엇 | 줄 | 어디로 | 까닭(모두 확인) |
|---|---|---|---|
| `foms/services/common/dashboard_cache.py` | 1,086 | 공용 틀(21번) | 열네 구역이 137군데에서 부른다. 거의가 "주문이 바뀌었으니 캐시를 비워라"다. 스위치로 가를 수 없다 |
| `foms/services/jobs/queue.py` | 723 | 공용 틀 | 여덟 구역 45군데, 워커가 돈다 |
| `foms/services/business_calendar.py` | 197 | 공용 틀 | 28군데 |
| `static/js/offline-queue.js` | 298 | 공용 틀 | 모든 화면에 실린다 |
| `foms-queue-card-v2.css` · `11-queue-family-mobile.css` | 1,187 | 공용 틀 | 전역 CSS 묶음에 들어 있고 여러 구역의 카드가 쓴다 |
| `phone_search.py` · `erp_dashboard_search.py` · `erp_search_text_column.py` | 550쯤 | 공용 틀 | 검색 조건을 짜는 도구다. 여섯 구역 19군데와 밤 작업이 부른다. 새 코드도 옛 자리에서 그대로 부른다 |
| `foms/api/orders/calendar.py` | 255 | 주문(20번) | 주소가 없다. 주문 구역의 `/api/orders` 가 부른다 |
| `/erp/orders/<id>/mobile` · `/erp/orders/<id>/label` 과 그 함수 둘 | 86 | 주문 | 주문 상세 주소다. 라벨은 드물게 쓰인다 |
| 주문 상세 스크립트 묶음 넷(`erp-dashboard-core` · `-gateway` · `-detail-dom` · `-entry`) | 1,460 | 주문 | 이름만 현황판이다. `/erp/` 로 시작하는 모든 화면에 실리고 다섯 구역의 스크립트가 전역 이름으로 서로 부른다 |
| `static/js/orders/order-change-history.js` | 264 | 주문 | 주문 고치기 화면이 싣는다. 시험 삼아 옮긴 TS 는 주문 구역 창에 넘긴다 |
| `foms/services/auth/freelancer_screens/history.py` | 32 | 공용 틀 · 로그인 | endpoint 이름 목록이다. 이름을 안 바꾸니 손대지 않는다 |

### 한 파일에 섞인 곳

- `foms/web/orders/dashboard.py`(1,011줄): 현황판 주소 8개와 주문 주소 2개가 한 blueprint 에 있다. 현황판 것만 옮기고 blueprint 와 주문 것은 남긴다(표에 적어 뒀다).
- `templates/partials/shared/layout_scripts.html` 1684~1688줄: 주문 상세 묶음을 `/erp/` 모든 화면에 싣는다. 새 현황판 템플릿은 이 묶음이 읽는 표시(id · class · `data-*`)를 글자 그대로 두고 옛 묶음을 그대로 쓴다.
- `templates/partials/shared/foms_app_shell.html`: 검색 창 틀과 `search.js` · `mobile-queue-scroll.js` · `mobile-queue-focus.js` 를 모든 휴대폰 화면에 싣는다. CSS 묶음 `foms-mobile-surfaces.html` 도 검색 창과 휴대폰 홈 CSS 넷을 전역으로 싣는다(7절 위험 3).
- `foms/services/foms_unified_search.py`: 새 완료 구역과 상담 쪽이 이름 다섯을 빌려 쓴다(4-2).

### 속도와 캐시 — 새 코드가 지켜야 할 것

- 캐시 이름 넷(`summary_counts` · `attachment_assignee_maps` · `mobile_control_tower` · `mobile_month_calendar`)과 그 지문 · 담는 값의 모양을 글자 그대로 둔다. 캐시에는 그린 화면이 아니라 셈한 자료가 들어 있어서, 관리자만 켠 동안과 배포가 겹치는 70초 동안 옛 코드와 새 코드가 서로의 값을 읽는다.
- 누가 어떤 주문을 보는지를 가르는 세 가지(내 것만 · 협력사 · 프리랜서 화면)는 옛 도구를 그대로 부른다. 새로 짓지 않는다.
- 조각 응답(`?view=fragment`)의 머리글과 버전 값은 옛 도구(`erp_shell_http` · `ept_b7_profile`)를 그대로 부른다. 본보기는 `foms/areas/completion/routes/page.py`.
- SQL 횟수가 늘지 않는다. 응답 시간은 [속도] 기준 안이다.
- 새 템플릿을 `template_warm.py` 의 미리 데우는 목록에 넣는다. 안 넣으면 배포 뒤 첫 요청이 느려진다(지금 현황판 템플릿 여섯이 들어 있다. 확인).
- 달력 색 저장은 권한 확인과 보안 로그 한 줄을 그대로 남긴다.

## 2. 한 덩이냐 여럿이냐 — 셋으로 나눈다

- 셋은 코드가 거의 안 겹친다. 서로 닿는 곳은 "현황판에서 검색하면 과거 이력으로 넘긴다"와 "이력에서 더 보기" 둘뿐이고, 주소와 endpoint 이름을 안 바꾸니 한쪽만 켜도 이어진다(확인: `url_for` 로 잇는다).
- 작은 것부터 운영에서 겪는다. 과거 이력 → 통합 검색 → 현황판. 앞의 둘이 조각 갈아 끼우기 · 카드 템플릿 · 시험 표 같은 공통 길을 먼저 밟아 준다.
- 문제가 나면 그 덩이만 3초 안에 옛 코드로 돌린다.
- 버린 길 1 — 한 덩이 `board`: 가장 위험한 화면이 준비될 때까지 다 된 이력과 검색이 기다리고, 되돌릴 때도 셋이 함께 돌아간다.
- 버린 길 2 — 주문 상세 묶음까지 이번에 옮기기: 다섯 구역 스크립트가 얽혀 있어 한 구역 스위치로 가를 수 없다. 주문 구역 차례에 한다.
- 걸리는 일 하나: 시험 삼아 옮긴 이력 코드가 지금 `foms/areas/board/` 에 스위치 `board`("주문 게시판")로 달려 있다(확인: 도구 일꾼 사본). `history` 로 폴더와 스위치 이름을 바꾼다. 견주기 표의 파일 이름 · 스위치 이름 · `foms/areas/` 폴더 이름이 같아야 하기 때문이다. 표에서는 새 자리만 바꾸면 되고 손으로 나눈 새 함수 16개(212줄)는 파일째 옮긴다.

## 3. 옛 파일 → 새 파일

옮기는 법: `python -X utf8 tools/qa/move_code.py tools/qa/moves/board-search/R4-<번호>.json --write` 로 옮기고 `same_code.py` 로 같은지 본다. 화면 스크립트는 `same_script.mjs`. 표의 `drop_decorators` 는 옛 blueprint 의 주소 줄을 뗀다(스위치가 옛 주소에 새 함수를 단다). 아래 "손볼 것"만 사람이 고친다. 나누는 자리는 함수를 읽은 일꾼이 굳힌다(아래 한 줄은 이름과 크기, 읽어 본 갈래로 적은 것이라 금 긋는 자리는 짐작이다).

### 3-1. 과거 이력 `history` (옛 550쯤 + 템플릿 · CSS 900쯤. 바탕이 이미 있다)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `foms/services/history_read_model.py`(전부) | `foms/areas/history/queries/history.py` | 없음 |
| `foms/web/orders/history.py` 의 줄 만들기 셋 | `service/history.py` | 함수 안 import 는 도구가 위로 올린다 |
| 같은 파일의 주소 하나와 도우미 | `routes/history.py` · `schemas/history.py` | `history_dashboard`(218줄)는 시험 삼아 이미 나눴다(읽기 → 줄 만들기 → 그리기) |
| `history_dashboard_body.html`(403줄) 등 템플릿 넷 · `history-tablet.css` · `history-mobile.js` 둘 | `templates/history/` · `frontend/history/` | 템플릿 속 스크립트 한 덩이(52줄) · style 하나 · `style=` 셋을 TS 와 CSS 로. 403줄은 둘로 나눈다. TS 는 시험 삼아 옮긴 `history-phone.ts` 를 쓴다 |

### 3-2. 통합 검색 `search` (옛 760쯤 + 화면 680쯤)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `foms/api/foms_search.py` | `foms/areas/search/routes/api.py` | 없음 |
| `foms/services/foms_unified_search.py`(703줄) | `schemas/terms.py`(검색어 다루기) · `queries/orders.py` · `service/candidates.py` · `service/match.py` · `service/hits.py` | `_active_orders`: DB 줄만 queries 에 남긴다. `_classify_order_hit`(50줄 · 갈래 많음): 이름 · 전화 · 주소 · 그 밖을 가리는 작은 함수로. `_append_order_hits`(55줄): 한 건을 결과 줄로 만드는 함수를 뗀다. `_collect_search_hits`(71줄): 보통 검색 · 초성 검색 · 지난 주문 찾기를 따로 |
| `foms_search_results_partial.html` | `templates/search/results.html` | 표시(class · `data-*`)를 글자 그대로 둔다. 옛 `search.js` 가 새 조각을 읽을 수 있어야 한다 |
| `foms_search_overlay.html` · `search.js`(406줄) · `foms-search-overlay.css` | `templates/search/overlay.html` · `frontend/search/overlay.ts` 외 · `overlay.css` | `navigateToResult`(41줄)와 이름 없는 긴 함수 둘(66 · 31줄)을 나눈다. 300줄 한도라 파일 둘로 |

### 3-3. 현황판 `board` (옛 파이썬 3,550쯤 + 화면 4,500쯤)

| 옛 파일 | 새 파일(`foms/areas/board/`) | 손볼 것 |
|---|---|---|
| `dashboard_control_tower.py`(1,141줄) | `queries/tower.py` · `schemas/months.py` · `service/tower_rules.py` · `tower_amounts.py` · `tower_calendar.py` · `field_ops.py` · `risk.py` · `tower.py` | `_month_calendar`(130줄): 날짜 칸 만들기 · 칸마다 건수와 금액 · 날씨와 남은 자리 붙이기로. `_field_ops_for_date`(115줄): 그날 주문 읽기 · 한 건을 한 줄로 · 종류별 묶기로. `_tower_base_query` · `_construction_dates_of` · `_company_load`: DB 줄을 queries 로 |
| `calendar_amount_colors.py` · `calendar_company_load.py` · `calendar_weather_timeline.py` | `schemas/calendar_colors.py` · `service/calendar_colors.py` · `company_load.py` · `weather_band.py` | `save_colors`(40줄): 다듬기는 service, 읽고 쓰기는 바탕의 설정 함수로. `remaining_units_by_day`: DB 줄을 queries 로. `week_band_svg`(138줄): 하늘 바탕 · 비와 눈 · 해와 구름 · 바람을 그리는 함수 넷으로 |
| `dashboard_read_model.py`(489줄) | `queries/orders.py` · `service/summary.py` | `build_orders_dashboard_queries`(174줄): 바탕 조회 · 거르기 · 줄 세우기 · 쪽 나누기로. `compute_orders_summary_slice`(118줄): 단계별 · 알림별 · 날짜별 셈으로. `compute_orders_attachment_assignee_maps`(70줄) · `compute_unassigned_intake_order_ids`(51줄): 읽기와 묶기를 뗀다 |
| `dashboard_dto.py` · `dashboard_filters.py` | `service/rows.py` · `schemas/filters.py` | `build_orders_row_dtos`(105줄): 한 줄 만들기를 떼고 돌리기만 남긴다. `parse_orders_dashboard_filters`(70줄): 값 종류마다(팀 · 날짜 · 정렬 · 쪽) 읽는 함수로 |
| `foms/web/orders/dashboard.py` 의 현황판 것 | `routes/page.py` · `sheet.py` · `phone_home.py` · `calendar_colors.py` | **`erp_dashboard`(391줄)**: 주소 값 읽기 → 검색이면 이력으로 넘기기 → 휴대폰 홈 갈래 → 목록 읽기(캐시) → 줄 만들기 · 거르기 · 줄 세우기 → 태블릿 나눠 보기 → 그리기와 머리글. 갈래마다 `service/` 함수 하나, 주소 함수에는 차례만 남긴다. `_filter_dashboard_orders` · `_sort_dashboard_rows`: 갈래를 표로. `_channel_desk_url`: 환경 변수를 바탕의 설정으로. `erp_dashboard_tablet_sheet`(53줄): AI 제안 붙이기를 뗀다. `_history_more_link` · 색 저장: DB 줄을 queries 로 |
| `dashboard.html` · `dashboard_main.html` · `dashboard_grid.html`(555줄) · 거르는 칸 · 모달 · 태블릿 판과 옆 창 | `templates/board/`(PC · 태블릿) | `style=` 69개 · `on…=` 7개를 CSS 와 TS 로. 300줄 한도라 판 템플릿은 셋으로 |
| `dashboard_mobile_v2_body.html` · `dashboard_mobile_tower.html` 과 달력 · 거르는 시트 · 챙길 일 · 줄 묶음 | `templates/board/phone/` | 걸리는 것 없음(확인) |
| `dashboard-grid.css`(1,517줄) | `frontend/board/css/` 넷 | 500줄 한도 |
| `dashboard-control-tower.css` · `dashboard-tower-weather.css` · `mobile-tower.js` · `mobile-tower-colors.js` · `mobile-queue-scroll.js` · `mobile-queue-focus.js` | `frontend/board/css/phone*.css` · `frontend/board/phone/*.ts` | `mobile-queue-scroll.js` 의 함수 하나(39줄 · 갈래 많음). 휴대폰 홈 스크립트 둘은 판정표에 없다. R4-a1 에서 판정한다 |

미리 보기에서 도구가 눈으로 보라고 짚은 것(확인): 막 옮긴 `routes/page.py` 가 505줄이다(`erp_dashboard` 를 나누면 풀린다) · `compute_orders_attachment_assignee_maps` 는 `__name__` 을 써서 파일 자리에 따라 값이 달라진다(로그 이름이면 그대로, 캐시 이름이면 옛 글자를 박는다) · 모듈에 담아 둔 값 15개(모두 상수인지 본다) · 옛 자리를 글자로 적은 시험 셋.

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

### 4-1. 캐시 도구는 이번에 옮기지 않는다

새 코드도 옛 `dashboard_cache` 의 같은 함수로 같은 이름의 캐시를 읽고 쓴다. 새 이름을 쓰면 다른 구역 137군데의 "비워라"가 새 캐시에 닿지 않아, 주문을 고쳐도 현황판이 옛 값을 보여 준다. 새 구역이 옛 공용 도구를 부르는 것은 완료 구역에 전례가 있다(확인: `foms.services.common.*` 을 부른다). `clean_area.py` 가 이 부름을 통과시키는지는 확인하지 못했다(작은 시험 1). 막으면 R4-c0 에서 `foms/core/cache.py` 에 얇은 함수 하나를 둔다.

### 4-2. 다른 구역이 빌려 쓰는 것과 처리

만드는 동안에는 옛 파일을 고치지 않으니 빌려 쓰는 쪽은 그대로 돈다. 옛 코드를 지우는 창(지침서의 셋째 창)에서 아래처럼 한다.

| 빌려주는 이름 | 빌려 쓰는 곳 | 지울 때 |
|---|---|---|
| `foms_unified_search` 의 `is_chosung_query` · `matches_query` · `_matches_phone` · `_order_customer_name` · `_order_phone` | 새 완료 구역 · 상담 쪽 초성 찾기 · 상담 현황 | `foms.areas.search.service` 가 밑줄 없는 이름으로 내주고 빌리는 쪽을 돌린다 |
| `dashboard_control_tower` 의 밑줄 이름 일곱(달 셈 · 금액 · 날씨) | 협력사 시공 달력 | 위와 같다. 협력사 구역이 먼저 옮겨지면 그쪽 창과 맞춘다 |
| `calendar_company_load.remaining_units_by_day` | 상담 AI 의 일정 막기 | 위와 같다 |
| `foms/web/orders/__init__.py` 가 다시 내보내는 `erp_dashboard` · `history_dashboard` 등 열 개 | 시험과 다른 주문 화면 | 쓰는 곳을 세어 돌리고 줄을 지운다 |
| `template_warm.py` 의 현황판 템플릿 이름 여섯 | 서버가 뜰 때 | 새 이름을 더하고(R4-b3 · b4) 옛 이름은 지울 때 뺀다 |

### 4-3. 바탕에 더할 것 (R4-c0)

- 빈 틀 셋(`history` · `search` · `board`): 폴더, `routes/__init__.py` 의 `NEW_VIEWS = MappingProxyType({})`, `foms/platform/new_areas.py` 세 줄, `vite.config.mjs` 엔트리, `tools/qa/areas.py` 의 `AREAS` 맨 앞 한 줄(지금은 새 폴더가 "공용 틀"로 잡힌다. 확인).
- 템플릿에서 "이 요청은 새 코드인가"를 묻는 도우미 하나(지금은 없다. 확인). 셸이 옛 `search.js` 와 새 검색 스크립트 가운데 하나만 싣고, 견줄 때 전역 묶음의 옛 CSS 를 빼고 보려면 있어야 한다. 자리는 `foms/platform/area_switch.py`.
- `foms/core/auth.py` 의 `roles_required` 와 `foms/core/settings.py` 의 설정 쓰기는 셋째 구역의 R3-c0 가 만든다. 이쪽은 쓰기만 한다(달력 색 저장). `CHANNEL_DESK_URL` 을 읽는 값 하나만 `settings.py` 에 더한다.

## 5. 준비물과 장면 (가장 먼저 만든다)

지금 있는 준비물(`tools/qa/fixtures/` 의 `people.py` · `phone_sheets.py` 등)이 현황판에 쓸 만한지는 확인하지 못했다. R4-p1 이 먼저 보고, 모자란 것만 `tools/qa/fixtures/board.py` 에 더한다. 실제 고객 · 직원 이름은 쓰지 않는다. 갈래마다 장면이 하나는 있어야 한다.

- 사람: 관리자 · 팀마다 직원 한 명 · 프리랜서 · 협력사 계정 · 시공 기사. 기기: PC · 태블릿 · 휴대폰(휴대폰은 홈과 줄 목록 두 갈래. 확인).
- 주문: 단계마다 하나씩, 일정이 있는 것과 없는 것, 담당이 빈 것, AS 방문, 잔금이 남은 것, 도면이 멈춘 것, 쓰다 만 주문, 협력사 주문, 시공이 이틀에 걸친 것.
- 주소 갈래: `?view=fragment`, 팀 · 단계 · 날짜 · 내 것만 거르기, 줄 세우기마다, 쪽 넘기기, 검색어가 있을 때(이력으로 넘어감)와 넘기지 않는 예외.
- 달력: 달 앞뒤로 넘기기, 날씨가 있는 주와 없는 주, 남은 자리가 0 인 날, 금액 색의 경계 값, 색 저장(권한이 있는 사람 · 없는 사람 · 동시에 고쳤을 때).
- 검색: 한 글자 · 두 글자 · 초성 · 전화 뒤 네 자리 · 주문 번호 · 주소 · 없는 말 · 지난 주문만 걸리는 말, 자료로 받는 답과 조각 답.
- 캐시가 빈 때와 찬 때, 자정 앞뒤 두 시각(한국 시각).

## 6. 작업 목록 (모두 12개)

끝났다는 기준의 줄임말: [앱] `python -c "import app; print(\"APP_OK\")"` · [깨끗] `python -X utf8 tools/qa/clean_area.py <구역>` 종료 0 · [옮김] `same_code.py`(스크립트는 `same_script.mjs`)에서 "다름"이 3절의 손볼 것뿐 · [시험] `FOMS_NEW_AREAS=<구역> python -m pytest <파일> -q` · [틀림] 코드를 일부러 틀리게 고쳐 시험이 빨개지는 것을 본 뒤 되돌림(보이는 주문 범위 · 캐시 이름 · 날짜 · 줄 세우기 차례로) · [빌드] `npm run build` 와 `npm test` · [비교] `before_after.py` 에서 다른 것 0(SQL 횟수가 늘어도 다름) · [화면] `side_by_side.py` 에서 다른 것 0.
**[속도]** 같은 준비물 DB 에서 옛 코드와 새 코드를 번갈아 서른 번씩 부른다(처음 다섯 번은 버린다). 캐시가 빈 때와 찬 때를 따로 잰다. 새 코드의 가운데 값이 옛 코드보다 10% 넘게, 스무 번에 한 번꼴로 나오는 느린 값(p95)이 15% 넘게 느리면 "다름"이다(문턱 숫자는 제안이다. 작은 시험 3 으로 굳힌다). 스테이징에서는 `tools/perf/perf_budgets.json` 에 이미 있는 `/erp/dashboard?view=fragment` · `/erp/history/?view=fragment` 예산 안이어야 한다. 예산은 올리지 않는다.
새 코드 작업은 모두 [앱] · [깨끗] · [틀림] 을 함께 채운다. 옛 코드를 보고 다시 치는 작업은 없다. 옛 결함은 고치지 않고 8절에 더한다. 일꾼마다 `git clone --shared` 사본을 따로 쓴다.

| 번호 | 할 일 | 만드는 · 고치는 파일 | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| R4-a1 | 경계를 도구에 옮긴다. 1절대로 넣고 빼고, 새 폴더 줄을 `AREAS` 맨 앞에 더하고, 기능 목록을 다시 뽑아 주소 12줄의 "새 위치" 칸을 채운다. 옮길 표를 저장소에 두고 휴대폰 홈 스크립트 둘을 판정한다 | `tools/qa/areas.py` · `docs/plans/areas/board-search.md` · `tools/qa/moves/board-search/R4-*.json` | `areas.py --list` 가 1절과 같다. 표 넷의 미리 보기가 종료 0 | - | fixer(Sonnet) medium |
| R4-p1 | 준비물 · 주소 목록 · 견주기 표 셋 · 눌러 보는 묶음 · 속도 재는 도구(5절) | `tools/qa/fixtures/board.py` · `tools/qa/urls/` · `tools/qa/profiles/history.py` · `search.py` · `board.py` · `tools/qa/behave/` · `tools/qa/speed_pair.py` | 옛 대 옛 [비교] · [화면] 0. 5절 갈래마다 장면이 있다. 옛 대 옛 [속도] 가 "같음" | a1 | fixer(Opus) high |
| R4-p2 | 시험 표 셋과 시험 목록 셋. 지금 시험을 표로 돌린다(현황판 주소를 부르는 시험 파일이 121개, 템플릿 글자를 읽는 것이 76개쯤이다. 어림). 캐시 이름 넷의 이름 · 지문 · 값 모양을 옛 코드에 대고 시험으로 고정한다 | `tests/support/history_paths.py` · `search_paths.py` · `board_paths.py` · `tools/qa/test_lists/` 셋 | 옛 코드로 모두 초록. 목록에서 빠진 시험 0. 글자 읽는 시험은 동작 시험으로 바꿀 것과 지울 것으로 갈라 적는다 | a1 | fixer(Opus) high |
| R4-c0 | 바탕(4-3)과 빈 틀 셋 | `foms/areas/` 셋 · `foms/platform/new_areas.py` · `area_switch.py` · `vite.config.mjs` · `foms/core/settings.py` | [앱] · 빈 엔트리로 [빌드] · 스위치 시험 초록 · 도우미가 요청마다 맞게 답하는 시험 | a1 · 셋째 구역의 R3-c0 | fixer(Opus) high |
| R4-h1 | 과거 이력 화면 전부(서버 · 템플릿 · CSS · TS). 시험 삼아 옮긴 것을 `history` 폴더로 바꿔 받는다 | 3-1 | [옮김] · [시험] · [빌드] · [비교] · [화면] 0(PC · 태블릿 · 휴대폰) · [속도] | p1 · p2 · c0 | fixer(Sonnet) high |
| R4-s1 | 통합 검색 서버와 결과 조각 | 3-2 의 첫째 ~ 셋째 줄 | [옮김] · [시험] · [비교] 0(5절 검색어 여덟 가지). 조회의 실행 계획이 옛것과 같다 · [속도] | p1 · p2 · c0 | fixer(Opus) high |
| R4-s2 | 검색 창(틀 · 스크립트 · CSS)과 셸에서 하나만 싣기 | 3-2 의 넷째 줄 · `foms_app_shell.html` 한 곳 | [옮김] · [빌드] · [화면] 0. 옛 스크립트와 새 조각, 새 스크립트와 옛 조각을 섞어도 된다 | s1 | fixer(Sonnet) high |
| R4-b1 | 휴대폰 홈 서버(달력 · 그날 현장 · 챙길 일 · 금액 색 · 날씨 띠) | 3-3 의 첫째 · 둘째 줄 | [옮김] · [시험]. 같은 준비물로 옛 함수와 새 함수의 결과(홈 한 벌 · 한 달 달력 · 그날 현장)가 글자 그대로 같다 | p1 · p2 · c0 | fixer(Opus) high |
| R4-b2 | 목록 서버와 주소 8개. 새 주소는 먼저 **옛 템플릿을 그대로** 그린다 | 3-3 의 셋째 ~ 다섯째 줄 · 감사 범위 표 한 줄 | [옮김] · [시험] · 새 대 옛 HTML 이 글자 그대로 같다(PC · 태블릿 · 휴대폰 · 조각) · [비교] · [속도] · `--must-run` 으로 돌지 않은 갈래 0 | b1 | fixer(Opus) high(모자라면 Fable 로 올린다) |
| R4-b3 | PC · 태블릿 현황판 화면 | 3-3 의 여섯째 · 여덟째 줄 | [빌드] · [화면] 0 · [속도]. 주문 상세 묶음이 새 판에서 그대로 돈다(줄 누르기 · 옆 창 · 여러 건 고르기) | b2 | fixer(Opus) high |
| R4-b4 | 휴대폰 홈 화면. 끝에 두 화면의 새 템플릿을 미리 데우는 목록에 더한다 | 3-3 의 일곱째 · 아홉째 줄 · `template_warm.py` | [옮김] · [빌드] · [화면] 0 · [속도]. 달 넘기기 · 날 고르기 · 색 저장이 된다 | b2(데우는 목록은 b3 뒤) | fixer(Opus) high |
| R4-z1 | 덩이마다 전체 견주기: 지침서 3절 6번의 여섯 가지 · `feature_match.py` 종료 0 · [속도] 표 · 스위치를 넘기는 순간과 열린 탭 | 고치지 않는다(보고만) | 다른 것 0. 보고에 본 장면 수와 속도 표를 적는다 | 그 덩이의 작업 | reviewer(Opus) high |

### 차례

1. R4-a1 → R4-p1 · R4-p2 · R4-c0 을 함께. R4-c0 은 셋째 구역의 바탕이 deploy 에 오른 뒤에 시작한다.
2. R4-h1 · R4-s1 · R4-b1 을 함께(일꾼 셋). R4-b1 이 끝나면 R4-b2.
3. R4-s2(s1 뒤), R4-b3 · R4-b4(b2 뒤)를 함께.
4. R4-z1 은 덩이가 끝날 때마다 돌린다. 이력이 먼저 끝나면 이력만 견줘 먼저 올린다.

### 운영을 새 코드로 바꾸는 차례와 되돌리는 법

- 덩이마다 스테이징 "모두" → 운영 "관리자만" → 운영 "모두". 차례는 `history` → `search` → `board`. 단계마다 사장님 승인을 받는다(지침서). `feature_match.py` 가 종료 0 이 되기 전에는 운영에서 켜지 않는다.
- `board` 를 운영에서 "모두"로 넘기는 때는 직원이 처음 여는 아침과 01:30~02:30 · 05:31 · 07:30 을 피한다. 평일 낮, 지켜볼 사람이 있을 때 넘기고 한 시간 동안 느린 요청과 오류를 본다.
- 되돌리기: 스위치를 `old` 로(3초 안, 배포 없음) → 그래도 안 되면 Railway Rollback → 커밋 되돌리기. 캐시 이름과 값 모양이 같아서 되돌릴 때 비울 것이 없다. 옛 코드는 지우는 창이 열릴 때까지 한 줄도 안 고친다.

## 7. 위험한 곳과 막는 방법

| 위험 | 막는 방법 |
|---|---|
| **391줄 함수를 나누다 갈래를 빠뜨린다.** 모든 직원이 날마다 처음 여는 화면이다 | 서버를 먼저 옮기고 옛 템플릿을 그대로 그려 HTML 을 글자 그대로 견준다(R4-b2). 그 뒤에 화면을 바꾼다. `--must-run` · 5절 갈래 장면 · [틀림] |
| **옛 코드와 새 코드가 같은 캐시를 함께 쓴다.** 모양이 어긋나면 서로 틀린 값을 읽는다 | 4-1 대로 같은 도구 · 같은 이름. R4-p2 가 이름 · 지문 · 값 모양을 시험으로 고정한다. 캐시가 찬 채로 스위치를 오가며 견준다 |
| **모든 화면에 실리는 스크립트와 CSS 는 스위치로 가를 수 없다.** 옛 CSS 가 전역으로 실려 새 CSS 가 모자라도 "같음"이 나올 수 있다 | 새 템플릿의 표시를 글자 그대로 둔다. 도우미(4-3)로 셸이 하나만 싣는다. 견줄 때는 새 코드 쪽에서 옛 CSS 를 빼고 본다. 섞인 두 조합을 시험한다(R4-s2) |
| 느려진다 | [속도] · SQL 횟수 · 미리 데우는 목록 · 스테이징 예산 |
| 시험 200개 가까이가 옛 자리와 옛 템플릿 글자를 안다 | R4-p2 를 서버 작업보다 먼저. 표 한 곳만 바꾸면 새 코드로 도는 꼴로 |
| 옮기는 동안 다른 창이 같은 옛 파일을 고친다. 12-10 뒤 보름 동안 이 구역 파일에 닿은 커밋이 39개다(확인). 옮길 것 가운데는 `dashboard_modals.html` 8번 · `dashboard_main.html` 4번 · `dashboard-grid.css` 3번 · `dashboard_control_tower.py` 3번 | 급하지 않은 수정은 이 구역만 잠시 미룬다(사장님이 고르신 길). 급한 수정이 들어오면 스테이징에 올리기 직전에 `same_code.py` 를 다시 돌려 옛 쪽이 달라진 함수를 찾아 다시 옮긴다(도구가 이렇게 잡아 주는지는 짐작이다) |
| 스위치를 넘긴 뒤에도 브라우저가 옛 조각을 쥐고 있다(짐작: 조각 버전 값이 옛것과 같으면 "안 바뀜"으로 답한다) | `switch_moment.py` · `open_tabs.py` 로 본다. 어긋나면 버전 값에 새 코드 표시를 넣는다 |
| 한두 글자 · 초성 검색은 원래 느린 조회다. 조건이 조금만 달라져도 인덱스를 못 탄다 | 조회를 짜는 함수는 손대지 않고 옮긴다(판정 "그대로"). 실행 계획을 견주고 `tests/performance/test_search_trgm_index_contract.py` 를 돌린다 |

### 셋째 구역 창과 부딪힐 파일

| 파일 | 약속 |
|---|---|
| `foms/platform/new_areas.py` · `vite.config.mjs` · `tools/qa/areas.py` · `tests/domains/test_new_areas.py` | 두 창 모두 자기 구역 줄만 더하고 남의 줄은 건드리지 않는다. 이 파일들만 담은 커밋으로 따로 올리고, 올리기 직전에 deploy 를 당겨 받는다. 부딪히면 두 쪽 줄을 다 살린다 |
| `foms/core/auth.py` · `settings.py` · `cache.py` | 셋째 창의 R3-c0 이 만든다. 넷째 창은 그것이 deploy 에 오른 뒤에 파일 끝에 함수 하나씩만 더한다. 늦어지면 달력 색 저장 주소만 뒤로 미루고 나머지를 먼저 한다 |
| `tools/harness/audit_coverage_scan.py` 와 그 시험 | 셋째 창이 먼저. 넷째 창은 색 저장 한 줄만 더한다(R4-b2) |
| `tools/qa/move_code.py` · `same_code.py` · `same_script.mjs` 와 딸린 파일 | 구역 일꾼은 고치지 않는다. 걸리는 것은 총괄에 알리고 도구 일꾼이 고친다 |
| `foms/platform/area_switch.py` | 넷째 창만 고친다(도우미). 고치기 전에 셋째 창에 알린다 |
| `foms/platform/blueprints.py` | 두 창 모두 고치지 않는다(endpoint 이름을 안 바꾼다) |

`tools/qa/` 의 `profiles` · `fixtures` · `urls` · `test_lists` 와 `tests/support/` 는 구역마다 파일이 달라 부딪히지 않는다.

### 먼저 해 볼 작은 시험 셋

1. 빈 구역 파일에 옛 캐시 도구를 불러오는 한 줄을 적고 `clean_area.py` 를 돌린다. 통과하면 4-1 대로, 막으면 `foms/core/cache.py` 에 얇은 함수를 둔다(10분).
2. 사본에서 `tools/qa/moves/board-search/R4-b2.json` 을 `--write` 로 옮기고 아무것도 나누지 않은 채 스위치를 켜 `/erp/dashboard` 의 HTML 이 글자 그대로 같은지 본다. 같으면 R4-b2 의 안전 그물이 선 것이다.
3. 옛 코드끼리 속도를 두 번 재서 같은 코드가 얼마나 흔들리는지 본다. 흔들림이 10% 를 넘으면 [속도] 의 횟수를 늘리거나 문턱을 고친다.

## 8. 옛 동작대로 옮기고 따로 보고할 것

- 한 번도 안 쓰인 주소 둘(`/erp/dashboard/` · 달력 색 저장)과 드물게 쓰인 둘(달력 색 읽기 · 자료로 받는 검색)은 10절의 답이 나올 때까지 그대로 옮기는 것으로 본다.
- `/erp/dashboard` 와 과거 이력에도 실패 답(400번대 · 500번대)이 있었고, **현황판의 태블릿 옆 창은 실패 답이 아주 잦았다**(확인). 까닭은 모른다. 화면을 급히 떠나 끊긴 요청도 여기에 들어간다. 옆 창은 준비물 서버에서 먼저 눌러 보고, 정말 고장이면 고치지 말고 알린다. 새 코드도 같은 때 같은 답을 내는지만 맞춘다.
- 템플릿에 박힌 `style=` 과 `on…=` 은 CSS 와 TS 로 옮기되 보이는 모양과 동작은 그대로 둔다.
- 일하다 옛 결함을 찾으면 고치지 않고 여기에 더한다.

옮기다 찾은 옛 결함(12-25). 새 코드도 똑같이 움직인다.
1. 주문의 자료 칸이 뜻밖의 꼴이면(목록이어야 할 곳에 글자가 든 것 따위) 현황판 · 태블릿 옆 창 · 그날 현장 목록이 500 이 된다.
2. 휴대폰에서 달력 칸 색을 저장하면 화면이 통째로 다시 열리고, 주소에 `?yellow_from=…` 이 남는다. 셸이 입력 폼까지 화면 이동으로 다루기 때문이다. 저장에 실패해도 오류 글이 0.3초 안에 창과 함께 사라지고, 보던 달이 이번 달로 돌아간다. 폼에 `data-foms-erp-no-shell` 을 달면 풀릴 것으로 보이나 해 보지는 않았다.
3. 휴대폰 목록을 끝까지 내려 다음 쪽을 받다가 서버가 오류를 내면, 카드는 안 붙고 쪽 번호만 넘어가 그 쪽 주문이 빠진다.
4. 과거 이력: 날짜를 잘못 적은 주소로 들어가면 PostgreSQL 에서 500 이 된다.
5. 검색에서 `# 301` 처럼 `#` 뒤를 띄우면 하나도 안 나온다.
6. 검색 창: 스크립트가 다 오기 전에 창을 열고 글을 치면 글은 남지만 찾지 않는다. 더 쳐야 찾는다.
7. 통화 기록 창을 여는 단추가 템플릿에 없다. 창만 있다.
8. 현황판의 설정 칸 `data-team-labels` 는 값 안의 큰따옴표가 그대로 나와 속성이 중간에서 끊긴다. 팀 이름을 스크립트가 다 읽지 못할 수 있다(화면에서 나는 탈은 확인하지 않았다).
9. 과거 이력에서 다시 찾으면 현황판으로 돌아간다. 현황판의 '전체 이력에 N건 더 있어요'로 들어온 화면에서 검색 · 휴대폰의 '전체' · 쪽 번호 1을 누르면 `from_dashboard=1` 이 빠지기 때문이다(코드로 봤다).
10. 과거 이력의 기간 찾기는 9시간 어긋날 수 있다. 화면의 생성일은 한국 시간으로 바꿔 보이는데 찾을 때는 저장된 값을 그대로 견준다. 한국 시간 0~9시에 만든 주문은 하루 앞 날짜로 찾아야 나온다(코드로 봤다. 운영 값은 확인하지 않았다).
11. 과거 이력의 목록은 만든 시각 하나로만 줄을 세워, 시각이 똑같은 주문은 쪽 사이에서 겹치거나 빠질 수 있다.
12. 검색 창에서 말을 찾은 뒤 고객 · 주문 · 도면 탭을 눌러도 다시 찾지 않는다. 탭 색만 바뀌고 전체 결과가 그대로 남는다. `hx-trigger` 의 `changed` 가 글자가 그대로인 신호를 막기 때문이다(크롬으로 확인).
13. 검색 창에서 지우기를 누른 뒤 같은 말을 한 번에 붙여 넣으면 결과가 비어 있다. 까닭은 12번과 같다(크롬으로 확인).
14. 첫소리로 찾을 때 `ㄱㅁ ㅇ` 처럼 띄어 치면 나와야 할 주문이 빠진다. 주문 칸의 이름과 주문 문서의 고객 이름이 다를 때도 빠질 수 있다.
15. 현황판 쪽 번호 링크에 오늘 · 날짜 · 위험 · 상태 조건이 빠져 있다. '챙길 일'이나 '오늘'로 거른 목록이 50건을 넘을 때 2쪽을 누르면 거르기가 풀린다. 태블릿은 차례(sort · dir)도 풀린다.
16. 현황판에서 '내 담당'을 켜 둔 채 찾았는데 내 주문이 없으면, 동료의 주문이 현황판에 있어도 "결과가 없다"며 과거 이력으로 보낸다.
17. `has_alert=1` 은 읽은 뒤에만 거른다. 건수와 쪽 수가 전체로 나오고 쪽이 비거나 듬성듬성할 수 있다. `stage=MEASURE` 처럼 영어로 적은 단계는 거르지 않는다(화면의 링크는 한글이라 괜찮다).
18. 휴대폰에서 `focus_order` 로 들어와 목록을 이어 보면 그 주문 카드가 쪽마다 한 번씩 또 붙는다.
19. 첨부 수를 세다 오류가 나면 0 으로 보이고, 그 값을 120초 동안 기억한다.
20. 생산 임박: 단계 칸이 빈 주문을 숫자판은 세고 목록은 빠뜨린다. 실측 임박과 '오늘' 숫자는 실측일이 여럿이면 첫날만 본다.
21. 실측 · 시공 단계 목록은 날짜 차례로 쪽을 나누고 쪽 안에서는 번호 차례로 다시 세운다. '일정' · '금액' 차례도 한 쪽 안에서만 맞다.
22. 하루 일이 100건을 넘으면 그날 목록의 합계가 모자란다. 목록은 100줄에서 끊기는데 건수는 모두 센다.
23. 품목 합계가 `inf` 나 `1e999` 같은 글자인 주문이 한 건이라도 있으면 그 달 달력이 멈춘다. 함께 쓰는 금액 함수의 문제이고 실제로 들어올 가능성은 낮다.
24. 달력 색 저장에 목록이나 이상한 숫자를 보내면 400 이 아니라 500 이 나온다. 저장은 되지 않는다.
25. 그날 목록 주소에 `date=20261225` 처럼 붙여 쓰면 제목은 맞게 나오는데 목록이 0건이다.
26. 태블릿을 가로로 들고 주문을 길게 눌러 여럿 고르는 기능이 실제 태블릿에서는 돌지 않는다. 스크립트는 PC 목록만 보는데 가로 태블릿에는 다른 목록이 나온다. 체크 칸은 보이지만 눌러도 '몇 건 선택됨' 띠가 뜨지 않는다. 고치려면 '상태 일괄 변경' 칸도 띠 안에 두어야 한다(지금은 숨은 자리에 있다). 살릴지 없앨지는 사장님께 여쭌다.
27. 코드로만 본 것(화면으로 확인하지 않았다): 과거 이력에서 쪽을 넘기면 `search=` · 내 주문 · 협력사 조건이 이어지지 않는다. 휴대폰 달력에서 그날 현장이나 다음 달을 받지 못하면 제목의 날짜만 바뀐 채 남고 알림이 없다. 달을 빨리 넘기면 먼저 누른 달의 답이 늦게 와서 나중 것을 덮을 수 있다.

## 9. 정한 것 (까닭과 함께. 총괄이 뒤집을 수 있다)

1. 스위치는 `history` · `search` · `board` 셋이다(2절). 한 덩이로 가려면 폴더를 `board` 하나로 두고 표의 새 자리만 바꾸면 된다.
2. 캐시 도구 · 작업 대기열 · 영업일 달력 · 검색 조건 도구는 옮기지 않고 옛 자리에서 부른다. 여러 구역이 함께 쓰는 것은 공용 틀 차례에 한 번에 옮겨야 스위치로 되돌릴 수 있다.
3. 주문 상세 스크립트 묶음은 주문 구역에 넘긴다. 새 현황판은 그 묶음이 읽는 표시를 그대로 둔다.
4. 현황판은 서버 먼저, 화면 나중이다. 서버만 바꾼 때에는 HTML 을 글자 그대로 견줄 수 있어서 가장 센 확인을 가장 위험한 함수에 쓸 수 있다.
5. 속도 문턱은 가운데 값 10% · p95 15% 다(제안). 성능 예산은 올리지 않는다.
6. 켜는 차례는 작은 것부터다. 현황판을 가장 나중에, 아침을 피해 넘긴다.
7. 과거 이력의 태블릿 옆 창(`/erp/history/tablet-sheet/<id>`)은 새 코드로 옮기지 않는다(2026-12-25 결정). 새 화면에는 여는 단추도 두지 않는다. 옛 화면은 이 구역을 새 코드로 바꾸는 날까지 그대로 열린다. 현황판의 태블릿 옆 창은 쓰고 있으니 옮긴다.

## 10. 사장님께 여쭐 것

1. 안 쓰인 기능을 뺄지: 달력 금액 색 바꾸기. 이력의 태블릿 옆 창은 빼기로 하셨다(2026-12-25, 9절 7번). 앞 창이 질문 창으로 여쭌다(답은 넘겨받은 글에 있다). `/erp/dashboard/` 는 끝에 빗금이 붙은 주소를 앞 주소로 돌려보내는 한 줄이라 그대로 둔다.
2. 운영에 올리기와 운영 스위치 넘기기는 지침서대로 그때마다 여쭌다. 지금 고르실 것은 없다.
