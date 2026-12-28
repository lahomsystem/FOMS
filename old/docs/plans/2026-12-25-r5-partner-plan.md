# 다섯째 구역 계획 — 협력사 (2026-12-25)

기준 말씀: "최종목표 : 프로그램 전체를 완전한 클린코드로 복제(모든 기능, 동작 100% 확보) 후 운영 교체." · "가장 중요한 명제. 운영 서비스가 멈추면 안돼" · "많은 회사들이 사용 할 수 있게 설계 염두 해". 지침서 `docs/guides/AREA_MOVE_GUIDE.md`, 본보기 `docs/plans/2026-12-25-r4-board-search-plan.md`. 이 글에서 "확인"은 코드나 명령으로 본 것, "짐작"은 보지 못하고 어림한 것이다.

## 0. 한눈에

- 구역: 협력사. 파일 159개 20,176줄 가운데 14개 1,677줄은 남의 구역으로 빼고 **145개 18,499줄, 주소 79개**를 옮긴다(확인).
- 스위치 셋(폴더 이름과 같다): `partner_admin` "협력사 관리"(주소 17) · `partner_bills` "협력사 거래명세서"(주소 29) · `partner_portal` "협력사 화면"(주소 33). `partner` 는 못 쓴다. `templates/partner/` 와 `static/js/partner/` 가 이미 있어 규칙 도구가 옛 폴더를 새 구역으로 센다(확인).
- 작업 19개(준비 4 · 도구로 통째 옮기기 1 · 서버 손보기 6 · 화면 6 · 검토 2). 서버 파이썬 9,949줄은 도구가 글자 그대로 옮기고, 사람이 나누는 함수는 18개 975줄이다. 화면까지 더해 손이 가는 줄은 1,900줄쯤(어림), 열에 아홉은 도구가 옮긴다.
- 옮길 표 여섯과 전체 표의 미리 보기가 모두 종료 0 이다(확인). 층을 거꾸로 부르는 곳 0(확인).
- 가장 큰 위험: ① 남의 주문 · 남의 금액이 보이는 것 ② 명세서 · 단가표 · 입금의 돈 셈 ③ 발주방 · AS방 채널톡과 알림이 시험 중에 진짜로 나가는 것.
- 한 번도 안 쓰인 주소 32개(이 구역 30 · 출고로 넘기는 2)는 켬 · 끔 값으로 닫아 둔 기능이 아니다. 모두 그대로 옮긴다(1-3).

## 1. 구역 경계

### 1-1. 넣는 것 (주소 79개. 쓰임은 운영 접속 기록을 보고 적었다)

| 스위치 | 옛 주소 묶음(blueprint) | 주소 | 얼마나 쓰나 | 안 쓰인 것 | 하는 일 |
|---|---|---|---|---|---|
| partner_portal | `partner_portal` | 5 | 자주 | 0 | 홈 · 주문 상세 · 출고 · 새 주문 · 공지 |
| | `partner_api` | 12 | 자주 | 1 | 시공 달력 · 로고 · 파일 올리기 · 도면 받음 · 도면 확인 · 주문 넣기 · 제품 고치기 · 수정 요청 · 정보 고치기 · 담당 바꾸기 · 첨부 잇기 · 내 연락처 |
| | `partner_as` | 5 | 가끔 | 0 | AS 접수 창 · 넣기 · 고치기 · 사진 올리기 · AS방에 알리기 |
| | `partner_channel_push` | 3 | 가끔 | 1 | 발주방 글 미리 보기 · 보내기 · 도면 요청 |
| | `partner_notice` · `partner_order_delete` | 2 | 드물게 | 1 | 공지 확인 · 주문 지우기 |
| | `partner_statements_portal` · `partner_statements_api` | 6 | 드물게 | 5 | 협력사 쪽 명세서 목록 · 보기 · 인쇄 · 내려받기 · 확인 · 문의 |
| partner_bills | `erp_partner_statements_page` | 5 | 가끔 | 0 | 명세서 목록 · 고치기 · 인쇄 · 옵션 채우기 · 빼는 폭 |
| | `partner_statements_staff_api` | 16 | 가끔 | 4 | 받을 것 · 발행한 것 · 초안 열기 · 저장 · 다시 셈 · 옵션 · 발행 · 정정 · 취소 · 버리기 · 한꺼번에 발행 · 문의 답 · 빼는 폭 |
| | `partner_option_fill_api` · `partner_options_staff_api` | 4 | 가끔 | 0 | 옵션 채우기 목록 · 읽기 · 저장, 도면 작업실이 읽는 협력사 옵션 |
| | `partner_payments_staff_api` | 4 | 가끔 | 3 | 입금 목록 · 적기 · 취소 · 내려받기 |
| partner_admin | `admin_bp` 에 얹힌 11 | 11 | 드물게 | 9 | 협력사 목록 · 로고 보기 · 만들기 · 켜고 끄기 · 로고 올리기 · 계정 더하기 · 계정 켜고 끄기 · 연락처 · 비밀번호 · 단가표 화면 · 양식 정보 화면 |
| | `partner_price_list_api` | 6 | 한 번도 안 쓰임 | 6 | 단가표 목록 · 읽기 · 엑셀로 넣기 · 저장, 양식 정보 읽기 · 저장 |

서비스는 `foms/services/partners/` 의 44개 파일 가운데 42개(`request_board.py` 는 출고로 뺀다. `__init__.py` 4줄은 지우는 창에서 없앤다). 화면은 `templates/partner/`(1,783줄) · `static/js/partner/`(2,931줄) · `static/css/contexts/partner/`(1,016줄), `templates/cs/partner*`(194줄) · `static/js/cs/partner-*`(1,442줄) · CSS 175줄, `templates/admin/partner*`(241줄) · `static/js/admin/partner-*`(683줄) · CSS 81줄.

### 1-2. 빼는 것 · 가져오는 것 (모두 `docs/plans/areas/partner-boundary.tsv` 에 한 줄씩)

| 파일 | 가야 할 구역 | 까닭 |
|---|---|---|
| `foms/services/auth/partner_scope.py` · `foms/services/common/partner_order_filter.py` · `static/js/foms/partner-order-filter.js` | 공용 틀 · 로그인(21번) | 모든 요청 앞에서 도는 문지기와 직원 화면 공용 거르기. 서른 곳이 빌려 쓴다 |
| `foms/api/shipment/partner_request.py`(주소 셋) · `foms/services/partners/request_board.py` · `templates/shipment/partials/partner_request_*.html` 셋 · `static/js/shipment/partner-request-board.js` · CSS | 출고 | 출고 화면 blueprint 에 실려 있고 권한도 출고팀 것이다. 따로 켤 수 없다 |
| `foms/services/orders/partner_push_marks.py` · `templates/orders/partials/erp_partner_requested_construction.html` | 주문(20번) | 주문 화면의 템플릿 필터와 조각 |
| `foms/services/notifications/partner_push.py` | 알림 | 웹 푸시를 보내는 쪽 |
| `static/js/drawing/partner-option-review.js` | 도면 | 도면 작업실이 싣는다 |

가져오는 것은 없다. 남의 것을 빌려 쓰는 것은 옛 자리에서 그대로 부른다(4-1).

### 1-3. 한 번도 안 쓰인 주소 32개 — 닫아 둔 기능인가

구역 코드에 환경 값으로 켜고 끄는 자리는 하나뿐이고(`as_intake` 의 제품별 시공 완료 값) 주소를 닫는 데 쓰이지 않는다(확인). 그래서 **32개 모두 열려 있는데 부른 사람이 없었던 것**이다. 자료로 갈리는 곳이 둘 있다. 단가표가 없는 협력사는 옛 방식으로 셈하고(`active_price_list` 가 없을 때), 협력사 쪽 명세서 메뉴는 발행된 명세서가 있을 때만 보인다. 어느 협력사에 단가표가 있는지는 DB 를 봐야 해서 확인하지 못했다.

| 갈래 | 주소 | 안 쓰인 까닭(짐작) | 계획 |
|---|---|---|---|
| 가끔만 하는 관리 일 | `admin.partners_create` · `partners_toggle` · `partners_upload_logo` · `partners_add_user` · `partners_toggle_user` · `partners_set_user_phone` · `partners_reset_password` (7) | 협력사가 새로 생기거나 사람이 바뀔 때만 쓴다 | 그대로 |
| 한 번 넣어 두는 것 | `admin.partner_price_list` · `admin.partner_statement_profile` · `partner_price_list_api` 의 여섯 · `save_width_presets` (9) | 단가표 · 양식 정보 · 빼는 폭은 한 번 넣으면 오래 쓴다 | 그대로 |
| 만들어 놓고 아직 안 쓰는 흐름(협력사 쪽) | `partner_statements_portal.export` · `view` · `print_form` · `partner_statements_api.ack` · `ask` (5) | 협력사가 명세서를 화면에서 보는 흐름이 아직 자리 잡지 않았다(목록도 드물게 열린다) | 그대로 |
| 만들어 놓고 아직 안 쓰는 흐름(직원 쪽) | `partner_payments_staff_api.record` · `void` · `export` · `partner_statements_staff_api.discard` · `issue_complete` · `answer` (6) | 입금 적기 · 문의 답 · 한꺼번에 발행을 아직 안 쓴다 | 그대로 |
| 화면 안에서만 불리거나 드문 일 | `partner_api.update_my_phone` · `partner_channel_push.preview_channel_push` · `partner_notice.ack_notice` (3) | 연락처는 처음 한 번, 미리 보기와 공지 확인은 그럴 일이 있을 때만 | 그대로 |
| 출고로 넘기는 것 | `erp_shipment.api_set_construction_schedule` · `api_revert_partner_request` (2) | 드문 되돌리기 | 출고 구역 계획이 받는다 |

뺄지는 사장님이 정하신다. 이 계획은 서른둘을 모두 옮기고, R5-z1 이 하나씩 불러 본다.

### 1-4. 한 파일에 섞인 곳

- `foms/web/partner/__init__.py` 의 `_partner_nav`(88줄) · `_pending_notice_queue`: blueprint 에 건 context_processor 다. 스위치가 새 함수로 보내도 주소 이름이 같아 그대로 돈다(코드로 읽음. 돌려 보지는 않았다). 옛 자리에 남기고 새 템플릿이 그 값을 쓴다.
- `foms/web/admin/partners.py`: 관리자 구역의 `admin_bp` 에 주소 11개를 얹었다. 주소 이름은 그대로 두고 이 11개만 `partner_admin` 에 단다.
- `partner_api.order_logo`: 직원 화면이 부르는 주소인데 협력사 주소 파일에 있다. 허용 목록 밖이라 협력사 계정은 문지기가 막는다. 그대로 옮기고 허용 목록은 손대지 않는다.

### 1-5. 새 코드가 지켜야 할 것

- 주소 · 주소 이름(endpoint) · 답의 모양 · 화면 글 · 오류 글을 한 글자도 안 바꾼다. 문지기의 허용 목록이 주소 이름으로 되어 있다.
- 협력사용 주소의 권한 문과 주인 확인은 지금 것을 그대로 옮긴다. 부르는 차례를 바꾸지 않는다.
- 구역끼리는 `foms.areas.<남>.service` 로만 부른다. 셋이 서로 부르지만 파일끼리 고리는 없다(확인): portal → admin(단가표 · 로고) · bills(명세서 보기), bills → portal(주문 보기 · 도면 확인 · 옵션) · admin(단가표 · 양식 정보), admin → portal(담당 · 알림).
- 회사 값 글자: `logo.py` 의 주석은 고쳐 쓰고, `manager.py` 의 전화번호 꼴 오류 글과 템플릿 셋의 입력 칸 보기 글(010-0000-0000)은 그대로 두고 줄 끝에 까닭을 적는다.

## 2. 한 덩이냐 여럿이냐

**셋으로 나눈다.** 쓰는 사람이 다르다(관리자 / 돈 일을 하는 직원 / 바깥 사람). 켜는 차례는 작은 것부터 `partner_admin`(2,300줄쯤) → `partner_bills`(4,400줄쯤) → `partner_portal`(11,800줄쯤).

버린 길:
- 한 덩이 `partner`: 이름을 못 쓰고, 바깥 사람 화면에 탈이 나면 돈 일까지 함께 되돌아간다.
- 둘(바깥 사람 / 직원): 관리자 화면은 관리자만 쓰는 가장 작은 덩이라 먼저 겪어 보기 좋은데 그 이점이 없어진다.
- 작업마다 표를 따로 옮기기: 표 여섯이 서로의 새 파일을 부른다. 하나만 옮기면 import 가 깨져 앱이 안 뜬다. 그래서 **옮기기는 한 작업(R5-m0)이 여섯을 한꺼번에** 하고, 그 뒤 손보기 여섯이 서로 다른 파일을 나눠 맡는다.

## 3. 옛 파일 → 새 파일

표는 `tools/qa/moves/partner/R5-*.json`(작업마다). 새 파일 86개(routes 18 · service 43 · queries 20 · schemas 5), 이름 715개. 판정표가 DB 층이라고 한 함수 가운데 **구역의 다른 함수를 부르지 않는 36개만** queries 로 보냈다. 나머지 DB 를 만지는 함수 50개는 service 에 둔다(규칙 도구는 service 의 조회를 막지 않는다. 확인. 본보기 구역도 그렇게 했다). 도구가 "눈으로 볼 것"으로 짚은 것은 뗀 주소 79 · 모듈에 담아 둔 값 21 · global 1 · 글자로 적힌 옛 길 1 이다.

### 3-1. partner_admin (R5-a1 · R5-a2)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `foms/web/admin/partners.py`(235) | `routes/pages.py` | `role_required` → 바탕의 `roles_required`, 로고 올리기 → 바탕의 파일 올리기 |
| `foms/api/partner_price_list.py`(236) | `routes/price_list.py` | 안에서 하는 관리자 확인은 그대로 |
| `foms/services/partners/orgs.py` · `logo.py` · `statement_profile.py` | `service/` 같은 이름 · `queries/orgs.py` · `logo.py` | 양식 정보의 설정 한 줄 → 바탕의 잠그고 쓰기. `logo.py` 주석 고쳐 쓰기 |
| `foms/services/partners/price_list.py`(468) | `service/price_list.py`(433) · `queries/price_list.py` | `sheet_from_source`(35줄, 깊이): 줄 하나를 읽는 함수를 떼어 낸다. `clean_sheet`(49줄, 갈래 · 깊이): 칸마다 다듬는 함수와 줄을 거르는 함수로 나눈다 |
| `templates/admin/partner*.html` 셋 · `static/js/admin/partner-*.js` 넷 · CSS | `templates/partner_admin/` · `frontend/partner_admin/` | `requestJson` 나누기 · `!important` 2 · 전역 이름 |

### 3-2. partner_bills (R5-b1 · R5-b2 · R5-b3)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `foms/api/partner_statements_staff.py`(388) · `partner_staff_gate.py` | `routes/statements.py`(336) · `routes/gate.py` · `service/drawing_card.py` | `drawing_card` 를 service 로 내려 portal 주소가 bills 의 routes 를 안 부르게 했다(표에 들어 있다) |
| `foms/api/partner_payments_staff.py` · `foms/web/cs/partner_statements.py` | `routes/payments.py` · `routes/pages.py` | 없음(이력 주석만) |
| `statements.py`(411) · `statement_calc.py` · `statement_view.py` · `statement_partner.py` · `payments.py` | `service/` 같은 이름 · `queries/statements.py` · `payments.py` · `schemas/statements.py` | 없음. 돈 셈이라 한 줄도 안 고친다 |
| `statement_edits.py` | `service/statement_edits.py` | `_carry_width`(45줄, 갈래): 폭을 고르는 갈래를 작은 함수로 뗀다 |
| `statement_reminder.py` | `service/statement_reminder.py` | 설정 한 줄 → 바탕. 밤 작업은 옛 함수를 계속 부른다(4-2) |
| `partner_option_fill_staff.py` · `partner_options_staff.py` · `option_correct.py` · `option_fill.py` · `width_presets.py` | `routes/option_fill.py` · `options.py` · `service/` 같은 이름 · `queries/` 둘 | `correct_options`(63줄): 확인 · 고침 · 다시 셈으로 나눈다. `fill_options`(46줄, 갈래): 줄 하나를 채우는 함수를 뗀다 |
| `templates/cs/partner*` 다섯 · `static/js/cs/partner-*.js` 일곱 · CSS | `templates/partner_bills/` · `frontend/partner_bills/` | `drawHead` 나누기 · `!important` 2 · 전역 이름 |

### 3-3. partner_portal (R5-p1 ~ R5-p7)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `foms/api/partner/__init__.py`(451) | `routes/orders.py`(p1) · `routes/calendar.py`(p2) · `routes/drawing.py`(p3) | `upload_file`(66줄, 갈래 · 넓은 except): 확인 · 저장 · 신호로 나누고 바탕의 파일 올리기를 쓴다. `routes/drawing.py` 가 `routes/orders.py` 의 `_fail` · `_own_order` 를 부른다(같은 층. 고리 없음) |
| `orders.py` · `items_edit.py` · `info_edit.py` · `item_options.py` · `manager.py` · `order_delete.py` · `schedule_request.py` · `measure_ready.py` · `uploads.py` | `service/` 같은 이름 · `queries/` 다섯 · `schemas/` 둘 (p1) | `create_partner_order`(107줄): 확인 · 주문 만들기 · 제품 붙이기 · 알림으로 나눈다. `update_partner_info`(65줄): 칸마다 고치는 함수를 뗀다. `pick_lists` · `product_tree`(깊이): 안쪽 반복을 함수로. `_sheet_for`: 함수 안 import 를 위로. `confirm_partner_options`(깊이) |
| `foms/web/partner/__init__.py`(361) · `web/partner/statements.py` · `api/partner/notices.py` · `statements.py` | `routes/pages.py`(318) · `statement_pages.py` · `notices.py` · `statement_api.py` (p2) | `order_detail`(54줄): 화면에 넘길 값을 모으는 함수를 service 로 뗀다. `_partner_nav` 는 안 옮긴다 |
| `order_list.py` · `list_view.py` · `view.py` · `turn_board.py` · `history.py` · `drawing_tab.py` · `drawing_list_thumbs.py` · `completion.py` · `as_history.py` · `calendar_day_orders.py` · `construction_calendar.py` · `shipment_board.py` · `notices.py` | `service/` 같은 이름 · `queries/` 일곱 · `schemas/` 둘 (p2) | `partner_construction_calendar`(64줄): 주를 만드는 부분과 날마다 채우는 부분으로 나눈다 |
| `api/partner/channel_push.py` · `as_intake.py`(367) · `drawing_confirm.py` · `drawing_request.py` · `revision.py` · `channel_push.py` · `as_intake.py` · `notify.py` · `notify_listeners.py` | `routes/channel_push.py` · `as_intake.py`(335) · `service/` 같은 이름 · `queries/notify.py` (p3) | `approve_partner_drawing`(100줄): 확인 · 단계 바꾸기 · 이력 · 알림으로. `request_partner_revision`(81줄) · `request_partner_drawing`(70줄)도 같은 꼴. `register_…_listener`: global 을 없앤다. `foms.api.*` 를 부르는 줄은 바탕의 창구로 |
| `templates/partner/` 39개 · `static/js/partner/` 19개 · CSS 여섯 | `templates/partner_portal/` · `frontend/partner_portal/` (p4 ~ p7) | `partner-portal.css` 618줄 나누기 · `!important` 24 · 전역 이름 · 손볼 함수 일곱(`fill` · `submit` · `open` · 이름 없는 넷) |

스크립트 표는 이번에 만들지 못했다. 스크립트 도구에는 파일 통째가 없어 함수와 함수 밖 변수를 하나하나 적어야 하는데, 미리 뽑은 자료에 함수 밖 변수가 없다. R5-a0 이 만든다.

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

### 4-1. 남의 것을 빌려 쓰는 곳 (옛 자리에서 그대로 부른다)

| 빌리는 것 | 누구 것 | 새 코드에서 |
|---|---|---|
| `partner_required` · `partner_can_read_order` · 허용 목록 | 공용 틀 | 옛 자리에서 그대로. 규칙에 안 걸린다(확인) |
| `dashboard_control_tower` 의 밑줄 이름 일곱 | 넷째 구역(board) | 옛 자리에서 그대로. 넷째 구역이 지울 때 밑줄 없는 이름으로 내주면 옛 · 새 달력을 함께 돌린다. 먼저 지우는 창이 상대에 알린다 |
| `foms.api.channel…run_manual_push` · `foms.api.cs.as_orders.register_as_from_payload` · `foms.api.notifications` 의 둘 · `foms.api.files.*` 의 여섯 · `foms.api.wdcalculator…load_products` | 채널톡 · AS · 알림 · 파일 · 견적 계산기 | 구역 코드는 `foms.api` 를 못 부른다(확인). 바탕에 창구가 있어야 한다(4-3) |
| `foms.web.auth` 의 `role_required` · `log_access` | 공용 틀 | 셋째 구역 R3-c0 이 만드는 `foms.core.auth.roles_required` 로. 부르는 꼴이 같은지는 확인 못 함 |
| `get_storage` · `enqueue_geocode_order_address` · `models.SystemSetting` | 공용 틀 | 바탕으로만(4-3) |

### 4-2. 남에게 빌려주는 이름 · 스위치로 가를 수 없는 것

| 빌려주는 이름 | 빌려 쓰는 곳 | 어떻게 · 지울 때 |
|---|---|---|
| `schedule_request` 의 함수들 | 주문 · 출고 · 알림의 열세 곳 | 옛 파일을 그대로 둔다. 지우는 창에서 `foms.areas.partner_portal.service` 로 돌린다 |
| `notify.*` · `payments.unpaid_order_ids` · `item_options.prepare_review_options` · `ItemOptionsError` · `logo.partner_logo_mode` | 주문 · 정산 · 도면 | 위와 같다 |
| `statements:can_manage_statements`(글자로 적힌 길) | `order_mutation_policy.py` 186줄 | 옛 파일을 남긴다. 지우는 창에서 글자를 새 길로 |
| `notify_listeners.register_partner_construction_date_listener`(전역 훅) | `order_date_sync.py` 786줄 | **옛 것 하나만 건다.** 둘 다 걸면 알림이 두 번 나간다. 새 사본은 global 없이 두고 등록하지 않는다 |
| `statement_reminder.remind_unissued_partner_statements`(밤 작업) | `scripts/maintenance/run_notification_escalation.py` | 옛 함수를 그대로 부른다. 옛 · 새가 같은 설정 한 줄을 같은 모양으로 쓴다. 요청 밖에서 스위치를 묻는 함수가 바탕에 생기면 `all` 일 때만 새 함수로 |
| `_partner_nav`(틀에 값 넣기) | `partner_portal` blueprint 의 모든 화면 | 옛 자리에 남긴다. blueprint 를 지우는 창에서 옮긴다 |
| `/api/orders/<id>/partner-options` | 도면 작업실의 `partner-option-review.js` | 주소와 답의 모양을 그대로 둔다 |

### 4-3. 바탕에 더할 것 (`docs/plans/areas/partner-needs.tsv` 15줄)

지금 바탕의 파일 · 설정 · 로그인 쪽에는 `file_view_url` · `file_download_url` · `read_setting` · `login_required` · `current_user` · `is_accounting_or_admin` 만 있다(확인). 모자란 것: ① 스위치가 대신 들어간 세션을 관리자로 보기 ② 요청 밖에서 스위치 묻기 ③ 파일 올리기와 첨부 신호 ④ 주소 좌표 일감 넣기 ⑤ 설정 한 줄 잠그고 쓰기 ⑥ `roles_required` · 드나든 기록 ⑦ 알림 · 채널톡 · AS 접수 · 제품 목록의 창구 ⑧ 시험 때 바깥으로 나가는 것을 한데 막는 자리 ⑨ 전역 이름 없이 화면끼리 부르는 자리. ⑤ ⑥ 은 셋째 구역, 템플릿 도우미는 넷째 구역이 만드는 것을 쓴다. ⑦ 은 다른 구역도 똑같이 필요할 것이다(짐작) — 총괄이 한 곳에서 만들지 정해 주면 좋다.

## 5. 준비물과 장면 (가장 먼저 만든다)

R5-q1 이 `tools/qa/fixtures/partner.py` 에 만든다. 실제 고객 · 직원 · 협력사 이름은 쓰지 않는다.

- 사람: 협력사 둘(가 · 나)과 저마다 계정 둘, 꺼 둔 협력사 하나, 관리자, 명세서를 다루는 직원(CS), 권한 없는 직원, 출고 담당, **관리자가 협력사 계정으로 대신 들어간 세션**. 기기는 PC · 휴대폰.
- 가르기: 가 협력사 계정으로 나 협력사의 주문 · 파일 · 명세서 · AS 주소를 번호만 바꿔 부른다(주소 32개 모두). 협력사 계정으로 직원 주소 46개를 부른다. 로그인 안 한 채로 부른다.
- 주문: 단계마다 하나씩, 도면을 기다리는 것 · 확인한 것 · 수정 요청한 것, 희망일이 있는 것과 없는 것, 제품이 여럿인 것, 사진과 도면이 붙은 것, 지울 수 있는 것과 없는 것, AS 가 열린 것, 시공이 끝난 것.
- 돈: 단가표가 있는 협력사와 없는 협력사, 옵션이 빈 주문, 명세서 초안 · 발행 · 정정 · 취소, 입금을 여러 명세서에 나눠 붙인 것, 덜 받은 것, 빼는 폭이 있는 것과 없는 것, 문의가 달린 명세서.
- 달력 · 목록: 달 넘기기, 하루에 여러 건, 내 차례인 것, 공지가 안 읽힌 것, 쪽 넘기기, 자정 앞뒤(한국 시각).
- 바깥: 발주방 글 · 도면 요청 · AS 알리기 · 웹 푸시 · 알림 · 파일 올리기 · 좌표 일감은 막은 자리에서 "무엇을 보내려 했는지"만 견준다.

## 6. 작업 목록 (모두 19개. 자세한 것은 `docs/plans/areas/partner-tasks.json`)

끝났다는 기준의 줄임말: [앱] `python -c "import app; print(\"APP_OK\")"` · [깨끗] `python -X utf8 tools/qa/clean_area.py <구역>` 종료 0 · [옮김] `same_code.py`(스크립트는 `same_script.mjs`)에서 "다름"이 3절의 손볼 것뿐 · [시험] `FOMS_NEW_AREAS=<구역> python -m pytest <목록> -q` · [틀림] 코드를 일부러 틀리게 고쳐(남의 주문이 보이게 · 금액 한 줄 빼기 · 권한 확인 빼기) 시험이 빨개지는 것을 본 뒤 되돌림 · [빌드] `npm run build` · [비교] 옛 대 새 답 견주기 다름 0 · [화면] 화면 견주기 다름 0 · [속도] 번갈아 서른 번씩, 가운데 값 10% · 느린 값 15% 안.

| 번호 | 할 일 | 만드는 · 고치는 파일 | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| R5-a0 | 경계를 도구에, 옮길 표를 저장소에, 스크립트 표 만들기 | `tools/qa/areas.py`(자기 줄) · `docs/plans/areas/partner.md` · `tools/qa/moves/partner/R5-*` | `areas.py --list` 가 1절과 같다. 미리 보기 종료 0 | - | fixer(Sonnet) medium |
| R5-q1 | 준비물 · 주소 목록 · 견주기 표 셋 · 눌러 보는 묶음 · 바깥 막기 | `tools/qa/fixtures/partner.py` · `tools/qa/profiles/partner_*.py` 셋 · `tools/qa/urls/` · `tools/qa/behave/` | 옛 대 옛 [비교] · [화면] 0. 5절 갈래마다 장면. 바깥으로 나간 것 0 | a0 | fixer(Opus) high |
| R5-q2 | 시험 표 셋 · 시험 목록 셋 · 가르기 시험 | `tests/support/partner_*_paths.py` 셋 · `tools/qa/test_lists/` 셋 · `tests/domains/test_partner_wall.py` | 옛 코드로 초록. 빠진 시험 0. 주소 79개를 저절로 읽어 가르기를 본다 | a0 | fixer(Opus) high |
| R5-c0 | 바탕(4-3)과 빈 틀 셋 | `foms/areas/partner_*` 셋 · `new_areas.py` · `area_switch.py` · `foms/core/` 셋 · `vite.config.mjs`(모두 자기 줄) | [앱] · [빌드] · 스위치 시험 · 바탕 함수마다 옛것과 같은 답 | a0 · R3-c0 · R4-c0 | fixer(Opus) high |
| R5-m0 | 도구로 서버 코드 통째 옮기기(표 여섯, 한 커밋)와 주소 이름 표 셋 | 새 파일 86개 · `routes/__init__.py` 셋 | [옮김] 여섯 다 같음 · [앱] · 주소 이름 79개가 빠짐없이 한 번씩 · 스위치 `old` 로 [시험] | a0 · c0 | fixer(Sonnet) medium |
| R5-a1 | 협력사 관리 서버 손보기 | 3-1 의 서버 9개 | [앱] · [깨끗] · [옮김] · [시험] · [틀림] · [비교]. 같은 엑셀로 단가표 결과가 같다 | m0 · q1 · q2 | fixer(Sonnet) high |
| R5-b1 | 명세서 · 입금 서버 손보기 | 3-2 의 서버 15개 | 위와 같다. 명세서 셈 · 발행 · 정정 · 취소 · 입금의 결과가 글자 그대로 같다 | m0 · q1 · q2 | fixer(Opus) high |
| R5-b2 | 옵션 채우기 · 빼는 폭 서버 손보기 | 3-2 의 서버 7개 | 위와 같다 | m0 · q1 · q2 | fixer(Sonnet) high |
| R5-p1 | 주문 넣기 · 고치기 · 지우기 · 올리기 서버 손보기 | 3-3 의 p1 18개 · 주문 쓰기 허용 목록의 자기 줄 | 위와 같다. 주문 문서가 옛것과 칸 차례까지 같다 | m0 · q1 · q2 | fixer(Opus) high |
| R5-p2 | 홈 · 목록 · 상세 · 달력 · 출고 · 공지 · 명세서 서버 손보기 | 3-3 의 p2 26개 | 위와 같다 · [속도](홈 · 상세 · 달력). 가르기 시험 초록 | m0 · q1 · q2 | fixer(Opus) high |
| R5-p3 | 도면 확인 · 발주방 글 · AS · 알림 서버 손보기 | 3-3 의 p3 11개 | 위와 같다. 보내려 한 글 · 알림 줄 수가 옛것과 같다 | m0 · q1 · q2 | fixer(Opus) high |
| R5-a2 | 협력사 관리 화면 셋 | `templates/partner_admin/` · `frontend/partner_admin/` | [옮김] · [빌드] · [깨끗] · [화면] 0 · 단추 모두 눌러 보기 | a1 | fixer(Sonnet) high |
| R5-b3 | 거래명세서 화면 | `templates/partner_bills/` · `frontend/partner_bills/` | 위와 같다. 인쇄 꼴까지 | b1 · b2 | fixer(Opus) high |
| R5-p4 | 협력사 틀 · 홈 · 출고 · 공지 화면 | `templates/partner_portal/` 의 틀 · 홈 쪽 · `frontend/partner_portal/shell` · `home` | 위와 같다(PC · 휴대폰) · [속도] | p2 | fixer(Opus) high |
| R5-p5 | 새 주문 화면 | 새 주문과 그 조각 · `frontend/partner_portal/order_entry` | 위와 같다. 주문 한 건을 끝까지 넣어 본다 | p1 | fixer(Opus) high |
| R5-p6 | 주문 상세 화면 | 주문 상세와 그 조각 · `frontend/partner_portal/order` | 위와 같다. 도면 확인 · AS 접수 · 지우기를 눌러 본다 | p1 · p3 · p4 · p5 | fixer(Opus) high |
| R5-p7 | 협력사 쪽 명세서 화면 | 명세서 셋과 조각 · `frontend/partner_portal/statement` | 위와 같다. 남의 명세서 번호로 열면 막힌다 | p2 | fixer(Sonnet) high |
| R5-z1 | 덩이마다 전체 견주기 | 고치지 않는다 | 다름 0 · `feature_match.py` 종료 0 · 속도 표 | 그 덩이 | reviewer(Opus) high |
| R5-z2 | 가르기와 돈 셈 검토 | 고치지 않는다 | 주소마다 문과 주인 확인이 있는 표 · 금액 스무 건 같음 | p1 ~ p3 · b1 · b2 | reviewer(Opus) high, 모자라면 Fable |

새 코드 작업은 모두 [앱] · [깨끗] · [틀림] 을 함께 채운다. 옛 코드를 보고 다시 치는 작업은 없다. 옛 결함은 고치지 않고 8절에 더한다. 일꾼마다 `git clone --shared` 사본을 따로 쓴다. 한 화면은 한 일꾼이 끝까지 맡는다. 여러 화면이 함께 쓰는 조각은 맡는 작업을 하나로 정했다(`docs/plans/areas/partner-tasks.json` 의 watch).

### 차례

1. R5-a0 → R5-q1 · R5-q2 · R5-c0 을 함께(c0 은 셋째 · 넷째 구역의 바탕이 deploy 에 오른 뒤).
2. R5-m0(한 시간 안쪽 일이다. 짐작).
3. R5-a1 · b1 · b2 · p1 · p2 · p3 을 함께(일꾼 여섯. 서로 다른 파일).
4. 화면: a2(a1 뒤) · b3(b1 · b2 뒤) · p4 · p7(p2 뒤) · p5(p1 뒤) → p6(p4 · p5 뒤).
5. R5-z1 은 덩이가 끝날 때마다, R5-z2 는 서버 여섯이 끝나면 바로.

### 운영을 새 코드로 바꾸는 차례와 되돌리는 법

- 덩이마다 스테이징 "모두" → 운영 "관리자만" → 운영 "모두". 차례는 `partner_admin` → `partner_bills` → `partner_portal`. 단계마다 사장님 승인을 받는다. `feature_match.py` 가 종료 0 이 되기 전에는 운영에서 켜지 않는다.
- `partner_portal` 의 "관리자만" 단계는 관리자가 협력사 계정으로 대신 들어가서 본다(바탕 ① 이 있어야 한다. 10절).
- `partner_bills` 를 "모두"로 넘기는 날은 월말 · 월초 명세서 발행이 몰리는 날과 01:30~02:30 · 05:31 · 07:30 을 피한다. `partner_portal` 은 협력사가 주문을 넣는 평일 낮을 피해 저녁에 넘기고 다음 날 아침 한 시간을 지켜본다(언제 몰리는지는 짐작이다. 넘기기 전에 기록으로 확인한다).
- 되돌리기: 스위치를 `old` 로(3초 안, 배포 없음) → Railway Rollback → 커밋 되돌리기. 표 · 설정 · 주문 문서의 모양이 같아서 되돌릴 때 고칠 자료가 없다(7-4). 옛 코드는 지우는 창이 열릴 때까지 한 줄도 안 고친다.

## 7. 위험한 곳과 막는 방법

### 7-1. 남의 주문 · 남의 금액 (가장 조심)

- 문지기(`partner_gate`)는 모든 요청 앞에서 주소 이름으로 걸러서 스위치와 상관없이 그대로 돈다(확인). 주소 이름을 바꾸지 않는 한 새 코드도 같은 문을 지난다.
- 주문 번호 · 명세서 번호를 받는 주소의 주인 확인은 함수 안에 있다. 도구가 글자 그대로 옮기므로 빠질 일은 손볼 함수 18개에서만 생긴다. R5-q2 의 `test_partner_wall.py` 가 주소 목록을 저절로 읽어 하나도 빠짐없이 부르고, [틀림] 으로 그 시험이 정말 잡는지 본다. R5-z2 가 따로 검토한다.

### 7-2. 돈

- 명세서 셈(`statement_calc`) · 단가표 · 입금 나눠 붙이기는 손보지 않는다(손볼 함수에 `_carry_width` · `clean_sheet` · `sheet_from_source` · `correct_options` · `fill_options` 만 걸린다). 이 다섯은 같은 준비물을 넣어 옛 함수와 새 함수의 결과를 글자 그대로 견주는 시험을 먼저 쓰고 나눈다.
- 발행된 명세서의 금액은 저장된 값을 읽는지, 열 때마다 다시 셈하는지 확인하지 못했다. R5-b1 이 먼저 보고, 다시 셈하는 것이면 옛 · 새가 번갈아 열어도 금액이 같아야 한다.

### 7-3. 바깥으로 나가는 것 · 주문 문서 쓰기 · 속도

- 발주방 · AS방 채널톡(`run_manual_push`), 웹 푸시, 알림, 파일 저장소, 좌표 일감. **스테이징의 발주방은 진짜 방이다.** 스테이징에서는 그 단추를 누르지 않고, 견주기는 막은 자리가 적어 준 "보내려 한 것"으로 한다. 막을 자리는 바탕의 창구 한 곳(4-3 ⑦ ⑧).
- 주문 문서를 쓰는 함수(주문 넣기 · 고치기 · 지우기 · 도면 확인 · 수정 요청 · AS)는 새 자리를 `docs/harness/foms_order_mutation_writer_allowlist.json` 과 `tests/domains/test_rev_99.py` 에 적는다. 칸 차례가 바뀌면 브라우저가 "바뀌었다"로 안다. 글자 그대로 옮기고 견주기는 칸 차례까지 본다.
- 전역 훅과 밤 작업이 두 번 돌지 않게 한다(4-2).
- 홈 · 상세 · 달력은 자주 열린다. 이 셋만 [속도] 를 잰다. 틀이 넣는 값을 새 주소가 또 셈하면 SQL 이 두 번 돈다.

### 7-4. 되돌렸을 때 옛 코드도 읽을 수 있어야 하는 것

설정 세 줄(양식 정보 · 재촉한 날 · 빼는 폭)의 열쇠와 값 모양, 명세서 · 단가표 · 입금 표의 칸, 주문 문서(`structured_data`) 안의 협력사 칸, 알림 종류 이름, 캐시 이름, 협력사를 고르는 쿠키 이름. 새 코드는 이 가운데 무엇도 새 이름 · 새 모양으로 쓰지 않는다. 이름 하나하나는 R5-q2 가 옛 코드에서 읽어 시험으로 고정한다(이 글에는 목록을 다 적지 못했다).

### 7-5. 다른 창과 부딪힐 파일 (12-10 뒤 이 구역에 닿은 커밋 32개. 확인)

| 파일 | 고친 횟수 | 막는 법 |
|---|---|---|
| `templates/partner/layout.html` | 10 | R5-p4 가 옮기기 바로 앞에 다시 읽는다. 그 뒤 옛 파일 고침은 지침서의 다시 맞추기로 따라간다 |
| `partner-portal.css` · `partner_scope.py` · `partner_order_filter.py` | 3씩 | CSS 는 위와 같다. 뒤의 둘은 구역 밖이라 안 옮긴다 |
| `partner-order-entry.js` · `cs/partner-statements.css` · `shipment_board.py` · `order_delete.py` · `api/partner/__init__.py` · `flatpickr_head.html` | 2씩 | 옮긴 날의 커밋을 표에 적어 두고, 켜기 전에 `same_code.py` 를 다시 돌려 옛 파일이 그 뒤 바뀌었는지 본다 |
| `areas.py` · `new_areas.py` · `area_switch.py` · `vite.config.mjs` · `foms/core/*` · 주문 쓰기 허용 목록 | 여러 창 | 자기 줄만 더한다. 바탕은 셋째 · 넷째 구역 것이 오른 뒤에 |

급한 수정이 옛 파일에 들어오면 언제나 바로 고치게 두고, 새 코드는 표를 다시 돌려 따라간다.

### 7-6. 먼저 해 볼 작은 시험 셋

1. 표 여섯을 사본에 실제로 옮겨(`--write`) 앱이 뜨는지와 `same_code.py` 가 같다고 하는지 본다. 미리 보기는 종료 0 이지만 구역 셋이 서로 부르는 import 가 실제로 고리를 안 만드는지는 돌려 봐야 안다.
2. 스위치를 켠 채 빈 새 함수로 협력사 홈을 열어, 옛 context_processor 의 값(내 차례 수 · 공지)이 새 함수의 템플릿에도 들어오는지 본다.
3. 대신 들어간 세션을 스위치가 관리자로 알아보게 고쳐 보고, 문지기 · 허용 목록과 부딪히지 않는지, 대신 들어가기를 끝낸 뒤 값이 남지 않는지 본다.

## 8. 옛 동작대로 옮기고 따로 보고할 것

- 실패가 있는 주소: 명세서 발행과 옵션 고치기는 대부분 실패였고, 협력사 홈 · 주문 상세 · 도면 확인도 가끔 실패했다. 까닭은 보지 않았다(막힌 것이 맞는 답일 수 있다). 그대로 옮기고 R5-z1 보고에 어떤 답이었는지 적는다.
- DB 를 만지는데 service 에 남는 함수 50개(옮길 표를 만든 기록에 이름이 있다). 규칙에 안 걸려 그대로 둔다. 나중에 queries 로 내릴지는 따로 정한다.
- 한 번도 안 쓰인 주소 30개(1-3).
- 주소 파일들이 `foms.api.*` 를 직접 부르던 것, 서비스가 설정 표를 직접 쓰던 것, 전역 훅을 global 로 들고 있던 것.
- 직원용 주소 `order_logo` 가 협력사 주소 파일에 있는 것, 관리자 주소 11개가 관리자 구역 blueprint 에 얹혀 있는 것.

옮기면서 본 옛 결함이다. 새 코드도 똑같이 움직이게 두었고, 고칠지는 따로 정한다.

서버

- 주문 정보 고치기에서 실측일을 빼거나 틀리게 보내면 성공했다고 답하면서 있던 실측일을 지운다. 새 주문도 틀린 실측일을 말없이 비운다.
- 입금 API 는 없는 번호나 꺼 둔 협력사를 받으면 첫 협력사로 바꿔 답한다.
- 명세서 저장에서 `edits` 에 글자를 보내면 성공했다고 답하고 판 번호만 올린다.
- 문서번호 머리글이 여섯 자를 넘으면 잘린다.
- 협력사 주문 목록은 200건에서 잘리는데 화면에는 그 말이 없다.
- 틀린 달 · 날짜 · 단계를 주소에 넣으면 거절하지 않고 기본 화면을 보여 준다.
- 없는 협력사의 단가표를 저장하면 404 가 아니라 400 으로 답한다.
- 연락처가 전화번호 꼴이 아니어도 협력사가 만들어진다.

화면

- 계정 표는 머리가 여덟 칸인데 빈 줄은 일곱 칸만 차지한다.
- 명세서 양식을 불러오지 못했을 때도 "저장하지 못했습니다"라고 나온다.
- 금액 칸에 숫자가 아닌 글을 넣어도 뒤에 "원 · VAT 포함"이 붙는다.
- 단가표 오른쪽 칸에서 '보이는 곳'을 바꾸면 줄을 다시 눌러야 바뀐 것이 보인다.
- 거래명세서 화면에는 공지 창과 메뉴의 숫자 배지가 나오지 않는다.
- 사진을 올리거나 공지를 확인하는 중에 인터넷이 끊기면 영어로 "Failed to fetch"가 나온다.
- 옵션을 함께 보내는 도면 승인은 보내는 동안 "보내는 중…"이 나오지 않는다. 서버가 준 까닭이 묶음이면 `[object Object]` 로 보인다.
- 도면 탭에서 "상담 후 정함"을 다시 골라도 화면이 막지 않고 서버가 거절한다.
- 펼쳐 둔 항목보다 앞의 항목을 빼면 그다음 항목이 펼쳐진다.
- `data-pp-msheet` 로 시작하는 표시는 쓰는 템플릿이 없다.
- 휴대폰의 제품 고르기 창에서 없는 제품을 찾고 '목록에 없는 제품'을 누르면 이름 칸이 보이지 않는다(코드만 보고 안 것이다).
- '도면 확인' 카드의 '수정 요청' 단추는 마우스를 올리면 바탕도 글자도 흰색이다(코드만 보고 안 것이다).
- 휴대폰 홈의 '내 담당' 칩 줄은 아이콘 글꼴이 늦게 오면 자리가 6px 달라진다.
- 새 주문에서 옵션 창을 닫았다가 다시 열면, 고른 묶음이 펼쳐진 표시인데 높이가 0 이라 안이 보이지 않는다.
- 새 주문에서 제품 묶음이 하나도 없으면 분류가 있어도 '제품 고르기' 단추가 듣지 않는다.
- "제품명이 없는 항목에 사진이 1개 있습니다" 안내가 그 항목을 뺀 뒤에도 남는다.
- AS 접수를 서버가 묶음으로 된 까닭과 함께 거절하면 `[object Object]` 로 보인다.
- AS 접수에서 "AS 내용을 적어 주세요." 안내가 다음 접수를 할 때까지 남는다.
- 날짜 창을 닫을 때 브라우저 기록에 오류가 남는다. 쓰는 데는 지장이 없다.
- 명세서 문의와 확인도 까닭이 묶음이면 `[object Object]` 로 보였다. 새 화면은 까닭을 글로 보여 준다(옛것과 다르게 둔 곳).

## 9. 정한 것

1. 스위치는 셋, 이름은 `partner_admin` · `partner_bills` · `partner_portal`. 켜는 차례도 이 차례.
2. 14개 파일은 출고 · 주문 · 알림 · 도면 · 공용 틀로 뺀다.
3. 서버 코드는 한 작업이 여섯 표를 한꺼번에 옮기고, 손보기는 그 뒤 여섯이 나눠 한다.
4. DB 층은 남을 부르지 않는 함수만 내린다. 사람이 나누는 일을 새로 만들지 않는다.
5. 틀에 값 넣기 · 전역 훅 · 밤 작업은 옛 것 하나만 돌게 둔다.
6. 안 쓰인 주소도 모두 옮긴다.

## 10. 사장님께 여쭐 것

**정해진 것(2026-12-25).** 1번은 추천대로다. 관리자가 협력사 계정으로 대신 들어가서 새 화면을 먼저 써 보고, 이상이 없으면 모든 협력사에 켠다. 대신 들어간 사람을 '관리자만' 단계로 알아보는 것은 바탕(`foms/platform/area_switch.py`)에 들어가 있다. 켜는 날은 그때 다시 여쭙는다.

1. **협력사 화면을 운영에서 처음 켤 때 누가 먼저 겪게 할까요.** 협력사 화면은 관리자가 쓰는 화면이 아니라서 "관리자만" 단계를 그냥은 밟을 수 없었습니다. 지금은 관리자가 협력사 계정으로 대신 들어가 새 화면을 먼저 볼 수 있게 바탕이 고쳐져, 추천대로 할 수 있습니다.
   - (추천) 관리자가 협력사 계정으로 대신 들어가서 먼저 본 뒤 모두에게 켠다. 바탕에 작은 고침 하나가 든다(끝남).
   - 협력사 한 곳만 먼저 새 화면으로 바꾼다. 가장 안전하지만 스위치에 "어느 협력사"를 고르는 값을 새로 만들어야 해서 일이 는다.
   - 스테이징에서 충분히 본 뒤 운영은 바로 모두에게 켠다. 가장 빠르지만 바깥 사람이 처음 겪는다.
2. 아무도 안 쓴 주소 서른 개는 모두 그대로 옮깁니다. 뺄 것을 지금 고르실 필요는 없고, 옮긴 뒤 표(1-3)를 보고 정하시면 됩니다.

총괄에 알릴 것(사장님께 여쭐 것은 아님): 출고 구역 계획이 주소 셋과 화면 조각을 받는지 · 채널톡 · 알림 · AS · 파일의 바탕 창구를 누가 만드는지 · 넷째 구역이 밑줄 이름 일곱을 지울 때 서로 알리기.
