# 시범 구역 두 곳(정산 · 완료)을 새로 쓰는 계획

- 쓴 날 2026-12-24. 큰 계획은 `docs/plans/2026-12-22-clean-code-plan.md`, 기능 목록은 `docs/plans/areas/settlement.md` · `completion.md` 다.
- 코드를 읽고 세운 계획이다. "확인"은 그 줄을 직접 읽은 것이고, "짐작"은 돌려 보지 못한 것이다.
- 줄 수는 2026-12-24 에 잰 값이고, 새 파일의 줄 수는 모두 어림이다.

## 0. 한눈에

1. 구역과 스위치를 둘로 나눈다: `settlement`(정산 화면과 정산 장부에 쓰는 일) · `completion`(완료 화면).
2. 구역 경계를 네 군데 다시 정했다(1절). 두 구역의 주소는 정산 10개, 완료 5개로 모두 15개다.
3. `foms/core/` 에는 옛 함수를 감싸는 얇은 파일 아홉 개만 만든다(4절).
4. 작업은 모두 42개다: P-1a 1 · P-1b 7 · P-1c 24 · P-1d 6 · P-1e 2 · P-1f 2 (6절).
5. 운영에서는 정산을 먼저 바꾸고, 정산이 자리 잡은 뒤에 완료를 바꾼다.

## 1. 구역 경계

처음에는 파일 이름에 든 낱말로만 나눴다. 읽어 보니 네 군데가 실제 하는 일과 달라 `tools/qa/areas.py` 를 고쳤다.

| 무엇 | 지금 분류 | 옮길 곳 | 까닭(확인한 것) |
|---|---|---|---|
| `foms/api/cs/dashboard.py`(486줄) | AS | 완료 구역으로 옮긴다 | 통째로 완료 화면 코드다. `GET /api/orders/completion`(:350)과 `POST /api/orders/<id>/cash-receipt/issue`(:417)가 여기 있다. 그래서 주소가 15개다. |
| `static/js/construction/foms-complete-gate.js`(611) · `static/css/foms-complete-gate.css`(618) | 정산 · 완료 | 시공 구역으로 넘긴다 | 시공 화면의 완료 준비 창이다. `templates/construction/` 에서만 불러온다(git grep). |
| `foms/services/order_payment_sync.py`(443) · `order_payment_history.py`(51) · `orders/balance_payment_method.py`(66) | 정산 · 완료 | 주문 구역으로 넘긴다 | 주문을 저장할 때 도는 리스너와 입금 수단 이름이다. 정산 · 완료 파일은 이 셋을 하나도 부르지 않는다. |
| 수수료 탭: `static/js/settlement/commission*.js` 8개(1,573줄) · `settlement-commission.css`(211) · `settlement_commission_body.html`(168) | 정산 · 완료 | 수당 · 시공비 구역과 함께 옮긴다 | 이 탭이 부르는 주소가 모두 `/api/sales-commission/*` 이다. 바로 옆 시공비 탭(`installer-pay-*`)은 이미 수당 구역으로 분류돼 있다. |

- 다른 구역으로 넘긴다고 해서 할 일이 줄지는 않는다. 그 코드를 새로 쓰는 차례가 주인 구역으로 옮겨질 뿐이고, 그때까지 옛 파일은 한 글자도 건드리지 않는다.
- 수수료 탭은 수당 · 시공비 구역과 함께 옮긴다. 새 정산 화면은 그때까지 옛 `settlement_commission_body.html` · `settlement_installer_pay_body.html` 을 그대로 끼워 넣고 옛 스크립트를 그대로 쓴다. `clean_area.py` 도 이 쓰임은 막지 않는다(확인).

### 어느 화면도 쓰지 않는 조각

- `templates/cs/partials/tablet_completion_grid_body.html`(178)을 끼워 넣는 템플릿이 없다. `foms/services/common/template_warm.py:62` 가 서버를 켤 때 미리 읽어 두기만 한다(확인).
- `static/js/foms/tablet-completion-sheet.js`(316)를 불러오는 템플릿도 없다(확인).
- `GET /erp/completion/export.csv`(완료 내역 CSV) · `GET /erp/completion/tablet-sheet/<id>`(정산 시트) · `POST /api/orders/<id>/cash-receipt/issue`(현금영수증 발행)는 이 두 파일에서만 부른다. 그래서 지금은 어느 화면에도 누를 단추가 없다(이름을 모두 찾아 확인).
- `static/css/foundation/foms-tablet-completion-grid.css`(781)는 태블릿 CSS 묶음에 아직 들어 있다. 지금 쓰이는 규칙이 얼마나 되는지는 P-1b-5 에서 확인한다.
- 이 세 기능(주소 셋과 그 조각 · JS)은 새 코드에 옮기지 않는다(9절 6번). 옛 코드는 P-1f 에서 다른 옛 코드와 함께 지운다.

## 2. 한 구역이냐 둘이냐 — 둘로 나눈다

| 비교할 점 | 완료 화면 | 정산 화면 |
|---|---|---|
| 쓰는 사람 | 시공팀 · 영업 · 프리랜서 · 관리자 | 관리자 · 회계팀 |
| 기기 | 폰 · 태블릿 · PC | PC |
| 볼 수 있는 사람 | 로그인한 누구나. 보는 사람에 따라 갈래가 셋(boss · sales · field) | ADMIN 또는 회계팀 MANAGER · STAFF 뿐(`settlement_channel_access.py:36`) |
| 바깥과 닿는 곳 | 사진 올리기 | 네이버 정산 동기화 대기열, CSV 내려받기 |

까닭 넷.
1. 문제가 났을 때 되돌리는 범위가 절반이 된다. 사장님 말씀 "운영 서비스가 멈추면 안돼"에 가장 잘 맞는다.
2. 스위치의 "관리자만 먼저" 단계가 정산에서는 실제 쓰는 사람을 거의 덮지만, 완료에서는 현장 갈래(field · sales)를 하나도 못 본다. 둘을 한 스위치에 묶으면 완료 화면을 제대로 보지 못한 채 전 직원에게 열게 된다.
3. 둘이 함께 쓰는 코드가 작다. `sd["settlement"]` 묶음 읽기(유효 공제 73줄 · 현금영수증 상태 · 완료일의 달 키)와 귀속 부서 목록을 더해 150줄 안팎이다.
4. 부르는 방향이 한쪽이다. 완료 → 정산만 있고 정산 → 완료는 없다. 지금은 거꾸로 `settlement_aggregation.py` · `settlement_rows.py` 가 `foms.web.cs.completion_dashboard` 의 밑줄 함수를 가져다 쓰는데(확인), 그 함수들을 정산 구역으로 옮기면 풀린다.

정한 것.
- 폴더: `foms/areas/settlement/` · `foms/areas/completion/`, `frontend/settlement/` · `frontend/completion/`, `templates/settlement/` · `templates/completion/`.
- 스위치 이름: `settlement` · `completion`.
- 공제 발행 · 공제 취소(저장하는 주소 둘)는 정산 구역에 둔다. 정산 장부(`sd["settlement"]`)에 쓰는 일이기 때문이다. 완료 화면은 같은 주소를 그대로 부른다.
- 함께 쓰는 것은 정산 구역 `service` 가 갖고, 완료 구역은 그것만 부른다(구역끼리는 `service` 만).
- 버린 길(한 구역): 폴더가 하나라 단순하지만 위 1 · 2번을 잃는다. 파일도 Python 만 7,000줄 가까이 한 폴더에 모인다.

## 3. 옛 파일 → 새 파일

구분의 뜻. "그대로" = 본문은 그대로 두고 import 길과 설명글(날짜 · 이력 빼기)만 고친다. "새로" = 나누거나 합쳐서 다시 쓴다(동작은 같다).
"그대로"로 적은 파일도 설명글에 날짜가 있거나 `db` 를 직접 가져오는지는 하나하나 확인하지 못했다(짐작). 일꾼이 `clean_area.py` 로 확인한다.

### 3-1. 정산 구역 Python (옛 6,750줄쯤 → 새 5,200줄쯤)

| 옛 파일(줄) | 새 파일 | 맡는 일 | 어림 | 구분 |
|---|---|---|---|---|
| `foms/web/cs/settlement_dashboard.py`(124) | `routes/page.py` | 정산 화면 한 장을 그린다 | 70 | 새로 |
| `foms/api/cs/settlement.py`(225) | `routes/summary.py` · `routes/products.py` | 요약 · 실무 API 둘, 제품별 API 하나 | 110 · 50 | 새로 |
| `foms/api/cs/settlement_channel.py`(566) | `routes/channel.py` | 네이버 정산 읽기와 CSV 내려받기 | 260 | 새로 |
| 〃 | `routes/sync.py` | 동기화를 대기열에 넣기, 진행 읽기 | 150 | 새로 |
| `foms/api/cs/settlement_deductions.py`(123) | `routes/ledger.py` | 공제 발행 · 취소 | 110 | 새로 |
| `settlement_channel_access.py`(75) | `foms/core/auth.py`(판정) + `service/access.py` | 누가 무엇을 보는지(담당자별 매출 칸, 네이버 탭) | 60 | 새로 |
| `settlement_deductions.py`(73) + `settlement_deduction_service.py`(313) | `service/deductions.py` | 유효 공제 읽기, 공제 발행 · 취소 | 330 | 그대로(56 · 52줄 함수 둘만 나눈다) |
| `completion_dashboard.py` 의 `_cash_receipt_issued` · `_cash_receipt_state`(:89~125) | `service/cash_receipt.py` | 현금영수증을 요청했는지 · 발행했는지 읽기(c-4 에서 만든다) | 40 | 새로 |
| `settlement_source.py`(194) | `queries/orders.py` | 정산에 쓸 주문을 필요한 칸만 골라 읽기, 모집단 거르기 | 260 | 그대로 + 거르기 합침 |
| `settlement_aggregation.py`(1,320) | `service/order_money.py` | 주문 한 건의 돈 읽기(출고가 · 예약금 · 잔금 · 과입금 · 공제 · 달 키). 요약과 실무 탭이 따로 갖던 것을 한 번만 | 220 | 새로 |
| 〃 | `service/summary.py` | 요약 · 분석 탭 집계(달 · 주 · 부서 · 채널 · 밀린 기간) | 430 | 새로 |
| 〃 | `service/forecast.py` | 예상 매출 | 260 | 새로 |
| 〃 | `service/period.py` | 기간 셈(달 · 날짜 범위 읽기, 바로 앞 기간, 달 키 · 주 키). 요약 · 실무 · 제품별 · 예상 매출이 함께 쓴다 | 170 | 그대로(제품별과 API 에 따로 있던 달 세기를 합침) |
| `settlement_rows.py`(622) | `service/rows.py` | 실무 탭의 줄 목록과 거르기 · 쪽 나누기 | 330 | 새로 |
| `settlement_products.py`(279) | `service/products.py` | 제품별 집계와 금액 나눠 싣기 | 240 | 새로(98줄 함수 나눔) |
| `settlement_product_rules.py`(240) | `service/product_rules.py` | 제품을 가족으로 묶는 규칙 | 230 | 그대로(54줄 함수만 나눔) |
| `settlement_channel.py`(1,803) | `service/channel/dashboard.py` · `strip.py` · `ledger.py` · `recon.py` · `columns.py` | 네이버 정산 탭: 틀 · 요약 띠 · 장부 · 맞춰 보기 · 칸 형식 | 1,250 | 새로(안쪽 나눔은 짐작) |
| 〃 | `queries/channel.py` | 네이버 정산 표 읽기, 주문과 짝 맞추기(`settlement_rows._naver_settle_map` 도 여기로) | 420 | 새로 |
| `settlement_channel_export.py`(788) | `service/channel_export.py` | 내려받기 칸 · 글자 형식 · 파일 이름 · 줄 흘려보내기 | 380 | 새로(칸 형식 상수는 `columns.py` 와 한 번만) |
| 〃 | `queries/channel_export.py` | 내려받을 줄을 읽고 거르기 | 180 | 새로 |
| (없음) | `service/__init__.py` | 다른 구역에 내놓는 이름만 모아 둔다 | 40 | 새로 |
| (없음) | `schemas.py` | 응답과 줄 한 건의 모양 | 180 | 새로 |

- `settlement_rows.py` 와 `settlement_aggregation.py` 에 이름이 같은 함수가 넷 있다(`_channel_map` · `_population_filters` · `_settlement_row` · `_load_rows`). 비교해 보니 **넷 다 본문이 다르다.** 합치지 않고 따로 옮기며, 글자까지 같은 셈만 한 번으로 모은다(P-1c-4).
- `can_view_channel_settlement` 는 `is_accounting_or_admin` 을 그대로 부르는 함수다(확인 `settlement_channel_access.py:75`). 하나로 둔다.

### 3-2. 완료 구역 Python (옛 2,050줄쯤 → 새 1,700줄쯤)

| 옛 파일(줄) | 새 파일 | 맡는 일 | 어림 | 구분 |
|---|---|---|---|---|
| `foms/web/cs/completion_dashboard.py`(525) | `routes/page.py` | 완료 화면 | 100 | 새로 |
| `foms/api/cs/dashboard.py`(486, 현금영수증 발행 뺀 나머지) | `routes/api.py` | `GET /api/orders/completion` | 90 | 새로 |
| `completion_dashboard.py` 의 `_completion_row`(75줄) | `service/rows.py` | 완료 줄 한 건 만들기 | 150 | 새로 |
| `dashboard.py` 의 `_load_completion_orders`(:122) · `_week_scope_query`(:342) | `queries.py` | 완료 주문 훑기 · 검색 · 기간 · 내 것만 | 260 | 새로 |
| `cs/completion_chosung_scan.py`(71) + 검색 갈래 | `service/search.py` | 이름 · 초성 검색 | 150 | 그대로 + 합침 |
| `cs/completion_feed.py`(296) | `service/feed.py` | 보는 사람의 갈래 정하기, 목록 묶기 | 290 | 그대로 |
| `cs/completion_as_visits.py`(334) | `service/as_visits.py` | AS 방문 줄 | 320 | 그대로 |
| `cs/completion_work_days.py`(237) | `service/work_days.py` | 여러 날 시공 줄 | 240 | 그대로(69줄 함수만 나눔) |
| `cs/completion_remake_days.py`(95) | `service/remake_days.py` | 재제작 줄 | 95 | 그대로 |
| `completion_dashboard.py` 의 시트 조각(`_completion_sheet_context`)과 CSV(:487~525), `dashboard.py:417~486`(현금영수증 발행) | 옮기지 않는다 | 단추가 없는 기능 셋(9절 6번) | — | 뺌 |
| (없음) | `service/__init__.py` · `schemas.py` | 내놓는 이름, 줄 모양 | 110 | 새로 |
| `auth/freelancer_screens/completion.py`(58) | 옮기지 않는다 | 프리랜서가 볼 수 있는 화면 목록 조각. 권한 구역의 것이다. endpoint 이름이 그대로라 손댈 일이 없다 | — | 그대로 둠 |

### 3-3. 화면 (정산)

옛: JS 7,563줄(수수료 뺌) · CSS 1,791줄 · 템플릿 1,083줄.

| 옛 파일(줄) | 새 파일 | 맡는 일 | 어림 |
|---|---|---|---|
| `dashboard.js`(2,348) · `settlement-url-state.js`(64) | `frontend/settlement/main.ts`(엔트리) · `shell/` 5개 · `summary/` 6개 | 탭 · 기간 · 글자 크기 · 집중 모드 · 주소 상태, 요약과 분석 그리기 | TS 11개 2,200 |
| `operations.js`(1,071) | `frontend/settlement/ops/` 5개 | 실무 탭 | 1,000 |
| `products*.js` 5개(1,173) | `frontend/settlement/products/` 5개 | 제품별 탭. 이미 다섯으로 나뉘어 있어 거의 1:1 | 1,100 |
| `channel.js`(2,907) | `frontend/settlement/channel.ts`(엔트리) · `channel/` 11개 | 네이버 정산 탭(권한이 있을 때만 싣는다) | 2,600 |
| (겹치던 것) | `frontend/settlement/lib/` `api.ts` · `money.ts` · `dom.ts` | fetch 와 `success` 확인, 원 표시, DOM 찾기를 한 번만 | 250 |
| `settlement-dashboard.css`(555) · `-operations`(229) · `-products`(302) · `-channel`(705) | `frontend/settlement/css/` 6개 | 틀 · 요약 · 실무 · 제품별 · 네이버 둘 | 1,750 |
| `settlement_dashboard_body.html`(574) · `_operations_`(215) · `_products_`(159) · `_channel_`(124) · `settlement_dashboard.html`(11) | `templates/settlement/` `page.html` · `body.html` · `summary.html` · `analytics.html` · `ops.html` · `products.html` · `channel.html` | 탭마다 한 장 | 1,050 |

### 3-4. 화면 (완료)

| 옛 파일(줄) | 새 파일 | 어림 |
|---|---|---|
| `static/js/cs/completion-*.js` 8개(1,538). 모두 300줄 아래다 | `frontend/completion/main.ts`(엔트리) + 8개 | 1,500 |
| `foms-completion-desk.css`(926) · `-field`(671) · `-mobile`(57) | `frontend/completion/css/` 5개(500줄 아래로) | 1,600 |
| `completion_dashboard_body.html`(131) · `completion_scripts.html`(9) · `completion_styles.html`(4) · `completion_dashboard.html`(3) · `_fragment.html`(1) | `templates/completion/` `page.html` · `fragment.html` · `body.html` | 150 |

- 화면 글은 한 글자도 바꾸지 않는다. 옛 화면이 곧 시안이다(`same_styles.py` 가 글과 모양을 글자 그대로 비교한다).

## 4. 빌려 쓰는 이름, 이 구역이 부르는 옛 코드, `foms/core/`

### 4-1. 다른 구역이 빌려 쓰는 34개 이름

원칙: 옛 자리의 옛 함수는 P-1f 까지 그대로 둔다. 다른 구역과 워커는 import 로 바로 부르기 때문에 스위치가 그 길을 가르지 못한다. 그래서 P-1e 에서 스위치를 "전 직원"으로 바꾸고 탈이 없는 것을 본 다음, P-1f 에서 옛 자리를 "새 구역의 `service` 를 가리키는 한 줄"로 바꾼다(옛 주소 14일 규칙과 같은 생각이다).

| 이름(개수) | 빌려 쓰는 곳 | 처리 |
|---|---|---|
| `is_accounting_or_admin` · `ACCOUNTING_TEAM`(11) | 관리자 프리랜서 화면, AS 귀책, 시공비, 재제작, 영업 수수료 | 여러 구역이 쓰는 권한 판정이다. 본체를 `foms/core/auth.py` 로 옮기고, 옛 `settlement_channel_access.py` 는 P-1c-1 에서 바로 한 줄로 바꾼다(판정이 속성만 읽는 순수 함수라 안전하다. 확인 `:36~62`) |
| `fetch_settlement_rows` · `ARRAY_ITEMS`(5) | 관제탑, 영업 수수료(links · read_model · statement_detail) | 새 본체는 `settlement/queries/orders.py`, 내놓는 곳은 `settlement/service`. 옛 자리는 P-1f 에서 한 줄로 |
| `valid_deductions`(2) | 영업 수수료(calc · read_model) | 위와 같다 |
| `SETTLEMENT_DEPARTMENTS`(1) · 초성 검색 넷(4) | `foms/api/cs/dashboard.py` | 빌려 쓰는 쪽이 완료 구역으로 들어오므로 구역 안 일이 된다 |
| `normalize_balance_method`(2) · `balance_confirmed_suffix`(1) · `register_payment_sync_listener`(1) · `last_deposit_changes`(2) | 주문 구역, `app_init` | 주문 구역으로 넘긴 파일의 것이다. 손대지 않는다 |
| blueprint 넷: `settlement_api_bp` · `settlement_channel_api_bp` · `erp_completion_page_bp` · `erp_settlement_page_bp`(4) + `erp_orders_completion_bp` | `foms/api/cs/__init__.py` · `foms/web/cs/__init__.py` | blueprint 와 endpoint 이름은 그대로 둔다. `area_switch.install` 이 이미 등록된 endpoint 의 view 만 감싼다(확인 `foms/platform/area_switch.py`). 프리랜서 허용 목록이 endpoint 이름을 쓰는데 그대로 통한다 |

### 4-2. 빌려 쓰는 화면 파일 6개

| 파일 | 처리 |
|---|---|
| `foms-complete-gate.js` · `.css`(네 군데에서 실음) | 시공 구역으로 넘겼다. 손대지 않는다 |
| `tablet_completion_grid_body.html`(`foms/services/common/template_warm.py:62`) | 끼워 넣는 템플릿이 없다. P-1f 에서 `template_warm.py` 의 한 줄과 함께 지운다(승인 뒤) |
| `foms-tablet-completion-grid.css`(태블릿 묶음) | 살아 있는 규칙이 있는지 P-1b-5 에서 확인한 뒤 정한다. 그때까지 그대로 둔다 |

### 4-3. 이 구역이 부르는 다른 구역의 옛 코드

`clean_area.py` 는 다른 구역의 옛 `foms.services.*` 와 `models` 의 표 클래스를 막지 않는다(막는 것은 `db` · `redis` · `rq` · `foms.services.storage` · `foms.services.jobs` · `models.SystemSetting` · `foms.api` · `foms.web` 등이다. 확인 `tools/qa/clean_area.py`).

| 부르는 것 | 처리 |
|---|---|
| `erp_display` 의 금액 읽기, `estimate_service` 의 잔금 · 과입금 | `foms/core/money.py` · `order_doc.py` 를 거친다. 본체는 옛 함수 그대로다 |
| `orders.revision`(`execute_order_mutation` · `lock_order_row`) | `foms/core/order_doc.py` 를 거친다 |
| `foms.services.jobs.queue`(`enqueue_naver_settle_sync` 등) | `foms/core/jobs.py` 를 거친다(직접 부르면 걸린다) |
| `foms.web.auth`(`login_required` · `log_access` · `get_user_by_id`) | `foms/core/auth.py` 를 거친다(`foms.web` 은 걸린다) |
| `foms.api.files.build_file_view_url` | `foms/core/files.py` 를 거친다(`foms.api` 는 걸린다) |
| `datetime_kst` | `foms/core/clock.py` |
| `common.erp_shell_http` · `ept_b7_profile` · `request_utils` · `partner_order_filter`(셸 조각 응답과 머리글, 발주사 거르기 값 읽기) | `routes` 에서 옛 함수를 그대로 부른다. 화면 셸 구역이 옮겨질 때 끊는다 |
| AS · 시공 · 재제작 · 출고 · 검색 · 권한 · 파일 · 네이버 쪽 service 스무 개쯤(`as_cycle_status`, `as_board`, `remake_state`, `main_installers`, `erp_permissions`, `list_thumb`, `settle_enums`, `sales_commission.calc.COMPLETED_STAGES` 등) | `service` 에서 옛 함수를 그대로 부른다(쓰는 파일 맨 위의 import 한 줄). 그 구역이 옮겨질 때 그 줄만 바꾼다 |

- 여러 회사 설계서의 "옛 코드를 하나도 부르지 않는다"는 바깥 회사에 구역을 열 때의 조건이다. 시범 구역은 아직 여기에 닿지 않는다. 사장님 말씀 "완전한 클린코드로 복제"와 어긋나 보일 수 있어 적어 둔다: 이번에 끊지 못하는 줄은 위 표가 전부이고, 주인 구역이 옮겨질 때 끊는다.

### 4-4. `foms/core/` 에 처음 만든 것 — 얇은 파일 열 개(합쳐 300줄 남짓)

미리 만들지 않는다는 M-0 을 따라, 이 두 구역이 실제로 쓰는 것만 만든다. 모두 옛 함수를 부르기만 하고, 본체는 주인 구역이 옮겨질 때 들어온다.

| 파일 | 내놓는 것 | 까닭 |
|---|---|---|
| `db.py` | 지금 요청의 DB 세션. 등록되지 않은 회사 번호면 오류(지금은 늘 1번) | `db` 직접 import 금지. DB 문장은 늘지 않는다 |
| `auth.py` | 지금 로그인한 사람, 로그인 요구, `is_accounting_or_admin` · `ACCOUNTING_TEAM`, 기록 남기기 | `foms.web` 금지. 권한 판정을 여러 구역이 쓴다 |
| `clock.py` | KST 오늘 · KST 지금 · UTC 지금, KST 글자로 바꾸기, UTC 로 맞추기, 그리고 서버 시각 그대로(옛 동작을 지키려고. 8절) | 시각이 세 가지로 섞여 있다 |
| `company.py` | 지금 회사, 회사 설정 읽기(매출 비중을 나누는 브랜드 낱말과 표시 이름) | 구역 코드에 회사 이름 글자 금지. 1번 회사의 기본값은 이 파일의 표에 둔다(DB 에서 읽으면 SQL 횟수가 늘어 비교가 실패한다) |
| `money.py` | 잔금 · 과입금 · 원 표시 | 돈 셈은 한 곳에서 |
| `order_doc.py` | 주문 문서 읽기(금액 칸), 쓰기(잠그고 버전을 올리는 길 · 복사 → 고침 → 다시 넣기 → 바뀜 표시) | 주문 문서 쓰는 길을 하나로 |
| `jobs.py` | 대기열에 넣기(네이버 정산 동기화). 공제 알림은 영업 수수료 쪽이 직접 보낸다 | `foms.services.jobs` 직접 import 금지 |
| `files.py` | 파일 보기 · 내려받기 주소 | `foms.api` 금지 |
| `settings.py` | 저장된 설정 한 줄 읽기(네이버 동기화 상태) | `SystemSetting` 직접 읽기 금지 |
| `answers.py` | 표준 대답 두 가지: `done(data)` · `refused(message, status)` | 새 API 가 모두 같은 모양(`success` · `data` · `error`)으로 답한다. 옛 응답 모양이 다른 주소는 옛 모양을 지킨다 |

- 응답의 키 이름 `lahom` · `LAHOM`(`settlement_aggregation.py:95`, `settlement_products.py:241`)은 화면 JS 가 그대로 읽는다. 바꾸면 응답이 달라지므로 옛 이름을 두고 그 줄에 `# noqa: FOMS1 — 까닭` 을 단다(글자로 찾는 규칙의 예외는 규칙 이름이 `FOMS1` 이다). 이름을 바꾸는 일은 옛 코드를 지운 뒤에 화면과 함께 한다.
- 업무 규칙(발주사 이름에 낱말이 들었거나 네이버 주문이면 그 브랜드)은 코드에 둔다. 여러 회사 설계서 8절이 업무 규칙을 설정으로 빼지 말라고 한다.

## 5. 옛 동작을 고정하는 준비물과 시험 (P-1b)

### 5-1. 준비물 파일

`tools/qa/fixtures/` 에 정산 자료 준비물은 없다(확인). 셋을 만든다. 모두 가짜 이름 · 가짜 번호만 쓴다(저장소가 공개다).

- `tools/qa/fixtures/settlement.py` — 주문 · 공제 · 현금영수증 · 계정
- `tools/qa/fixtures/settlement_channel.py` — 네이버 정산 표(위 파일이 불러 함께 넣는다)
- `tools/qa/fixtures/completion.py` — 완료 화면용 주문 · AS · 재제작 · 사진

시각은 멈춰 둔다(`before_after.py --clock`). 두 시각으로 한 번씩 돌린다: 달 한가운데 낮(`2026-12-16T14:00:00+09:00`)과 달 첫날 새벽(`2026-12-01T00:30:00+09:00`. KST 로는 12월 1일, UTC 로는 11월 30일이라 시각이 섞인 곳이 드러난다).

### 5-2. 있어야 하는 자료(갈래마다 한 건 이상)

주문.
- 단계: 완료 전(생산 중 · 시공 중) · 완료 · AS 접수 · AS 끝 · 취소 · 지움 · 숨은 초안(걸러져야 한다)
- 돈: 잔금이 남은 것 · 잔금 0 · 예약금이 출고가보다 많은 것(과입금) · 출고가가 0 이거나 없는 것(과입금이 아니어야 한다) · 금액이 글자로 적힌 것 · 잔금 확인을 마친 것(수단마다) · 할인이 있는 것
- 공제: 없음 · 유효 한 건 · 부서가 다른 유효 여러 건 · 취소된 건 · 같은 번호 두 건 가운데 하나만 취소 · 영업 귀속(사람이 정해진 것)
- 현금영수증: 요청 없음 · 요청만 됨 · 발행됨 · 대상 단계가 아닌 것
- 완료일: 이번 달 한가운데 · 지난달 말일 · 이번 달 첫날 · 12월 31일과 1월 1일 · 주가 바뀌는 날 · 비어 있음 · 형식이 깨진 글자
- AS: 방문 예정 · 방문 끝 · 방문 없이 처리 · 전달과 방문이 섞인 것 · 두 번째 AS · 유상과 무상 · 완료 뒤에 올린 AS 사진
- 재제작: 열려 있음 · 끝남
- 시공: 일부만 끝남 · 여러 날 방문 · 실패한 방문 · 본 시공자와 AS 기사가 다른 것
- 사람과 채널: 담당 영업이 여럿 · 프리랜서 담당 · 담당 없음 · 협력사 주문 · 발주사 이름에 브랜드 낱말이 있는 것과 없는 것 · 네이버 주문과 일반 주문
- 제품: 가족 규칙의 갈래마다 한 건 · 품목이 여럿이라 나눠 실을 때 나머지 원이 생기는 것 · 품목 금액이 없는 것
- 검색: 이름 일치 · 초성 일치 · 주문 하나 짚기(focus) · 최근과 예전 · 내 것만
- 사진: 완료 사진이 있는 것과 없는 것

네이버 정산.
- 건별: 정산 끝 · 정산 예정 · 짝이 되는 주문이 없는 것 · 금액이 다른 것 · 지난달 건이 이번 달에 정산된 것 · 환불(음수) · 수수료 종류마다 · 부가세
- 일별: 여러 날 · 보류금 · 건별 합과 맞는 날과 안 맞는 날
- 동기화 이력: 없음 · 도는 중 · 끝남 · 실패 · 한도에 걸려 멈춤 · 너무 오래 도는 중
- 내려받기: 501줄(500줄 묶음 경계) · 계좌 번호(가려져 나와야 한다. 가짜 번호) · 종류와 기준 날짜의 조합마다

계정(`LOGINS`).
- 관리자 · 회계팀 MANAGER · 회계팀 STAFF · CS 팀 MANAGER(정책 엔진은 통과하지만 정산은 403 이어야 한다) · 영업 · 생산 · 시공 · AS 기사 · 프리랜서 · 보기만 하는 계정 · 협력사 · 꺼진 계정

### 5-3. 주소 목록(장면)

- 읽기: 주소 15개 가운데 읽기 11개를 계정마다, 기간 · 탭 · 거르기 값마다.
- 저장: 공제 발행(되는 것 · 시공팀 403 · 없는 주문 404 · 단계 아님 400 · 버전 안 맞음 409) · 공제 취소(되는 것 · 사유 없음 400 · 없는 번호 404 · 이미 취소 409) · 동기화 넣기(넣음 · 이미 있음 · 대기열 없음 503 · 지난 기간 다시 받기).
- 내려받기: 네이버 정산 CSV(종류마다). 완료 내역 CSV · 시트 조각 · 현금영수증 발행은 옮기지 않으므로 견주지 않는다(9절 6번).
- 화면: 정산은 PC 에서 탭마다, 완료는 PC · 태블릿 · 폰에서 갈래(boss · sales · field)마다.

고정이 됐다는 기준: 스위치 없이 자기 자신과 비교해 다른 것이 0 이고, `--must-run` 에 옛 파일을 넣었을 때 돌지 않은 줄이 "일부러 안 도는 줄"만 남는다.

```
python -X utf8 tools/qa/before_after.py --old . --new . --data settlement --as admin \
  --must-run foms/services/settlement_aggregation.py --must-run foms/services/settlement_rows.py \
  --urls <주소 목록 파일>
```

### 5-4. 지금 있는 시험(이름에 settle · completion · cash_receipt · deduction 이 든 50개 파일)

P-1b-6 에서 파일마다 읽어 확정했다. 파일별 갈래 · 지울 함수 이름 · 남길 까닭은 `docs/plans/areas/settlement-completion-tests.md` 에 있다.

| 갈래 | 파일 | 시험 함수 | 처리 |
|---|---|---|---|
| 동작을 보는 시험 | 35 | 526 | 그대로 쓴다. 이 가운데 4개(`test_naver_settle_sync*.py`)는 네이버 구역 것이라 건드리지 않는다 |
| 섞인 시험 | 15 | 406 | 옛 코드의 글자만 보는 함수가 217개, 동작을 보는 함수가 189개다. 글자만 보는 것 가운데 192개는 새 화면이 `same_styles.py` · `clean_area.py` 를 통과한 뒤 P-1f 에서 지우고, 25개는 남긴다(수수료 탭 16 · 시공과 생산 4 · 네이버 4 · 저장소 전체 규칙 1) |
| 통째로 글자만 보는 파일 | 0 | 0 | 없다 |

- 그대로 쓸 큰 것: `test_settlement_aggregation.py`(58) · `test_settlement_rows_api.py`(34) · `test_settlement_channel_export_api.py`(29) · `test_settlement_dashboard_api.py`(22) · `test_settlement_forecast.py`(21) · `test_settlement_channel_strip.py`(23) · `test_settlement_deductions.py`(19) · `test_completion_as_visits.py`(12) · `test_completion_tab_feed.py`(9) · `test_cash_receipt_issue_api.py`(7) · `tests/postgres/` 셋 · `tests/security/` 둘.
- 글자를 읽는 큰 것: `test_settlement_dashboard_render.py`(1,872줄. `in js` 방식 64번) · `test_settlement_channel_render.py`(1,572줄. 116번) · `test_settlement_operations_render.py`(1,011줄. 52번). 옛 파일 길을 읽으므로 옛 파일이 있는 동안은 그대로 통과한다.
- 걸림돌: 동작 시험 가운데 여럿이 옛 모듈을 바로 import 하거나 옛 모듈 이름으로 바꿔치기(monkeypatch)한다. 그대로 두면 새 코드를 한 번도 지나가지 않는다. P-1b-7 에서 시험이 부르는 길을 `tests/support/settlement_paths.py` 한 곳으로 모아, 환경변수 `FOMS_NEW_AREAS` 에 따라 옛 · 새를 고르게 한다. 옛 모듈을 바로 부르는 파일은 27개(65줄), 바꿔치기는 12개 파일 40곳이고 그 가운데 옛 정산 · 완료 모듈을 겨누는 것은 7개 파일 15곳이다. 크롬으로 옛 JS 파일을 바로 싣는 시험이 18개 있어, 파일 길도 같은 한 곳에서 받게 한다.
- 지우기 전에 할 일: 돈 규칙을 글자로만 보는 시험은 동작을 보는 시험으로 바꾼 뒤에 지운다(표 6절). 그려진 화면과 옛 소스를 한 함수에서 함께 보는 10개는 함수를 남기고 글자 줄만 뗀다(표 4절).

## 6. 작업 목록 (모두 42개)

### 6-0. 읽는 법

- 누구: fixer(만들고 고친다) · reviewer(읽고 판정한다) · Explore(찾는다). 괄호 안은 모델, 그 뒤는 effort 다. max 는 쓰지 않는다.
- 한 화면은 한 일꾼이 맡는다. 정산 화면은 탭마다 템플릿 · CSS · JS 가 따로이고 탭끼리 전역을 나눠 쓰지 않으므로(확인 `operations.js:21`) 탭 하나를 한 화면으로 본다. 큰 탭은 작업을 둘로 나눴지만 "앞 작업 → 뒤 작업"으로 이어서 하고, 같은 탭을 두 일꾼이 한꺼번에 만지지 않는다.
- 돈 · 저장 · `foms/core` 작업은 끝날 때마다 reviewer(opus) high 가 한 번 본다.
- 비교 도구는 서버를 둘 띄운다. 이 PC 에서는 한 번에 하나만 돌린다. 그래서 일꾼은 여럿이 함께 만들되, 비교는 줄을 세워 차례로 돌린다.
- 일꾼에게 글을 맡길 때는 한글 규칙 한 줄(한글 마스터의 말로 쓴다 …)을 그대로 넘긴다. 설명글에는 날짜 · 이력을 적지 않는다.

끝났다는 기준에 쓰는 명령.

```
[앱]   python -c "import app; print(\"APP_OK\")"
[깨끗] python -X utf8 tools/qa/clean_area.py settlement        (또는 completion)
[시험] python -m pytest <시험 파일> -q                          (새 코드로 돌릴 때는 FOMS_NEW_AREAS=<구역> 을 앞에)
[비교] python -X utf8 tools/qa/before_after.py --old . --new . --data <준비물> --as admin \
         --new-env FOMS_NEW_AREAS=<구역> --must-run foms/areas/<구역>/<새 파일> --urls <주소 목록>
[화면] python -X utf8 tools/qa/same_styles.py --old . --new . --data <준비물> --as admin \
         --new-env FOMS_NEW_AREAS=<구역> --must-run frontend/<구역> --urls <장면 목록> --sizes pc
[빌드] npm run build
```

- 같은 폴더를 `--old` 와 `--new` 에 함께 주고 스위치만 달리하는 쓰임은 돌려 보지 못했다(짐작. P-1c-2 에서 먼저 확인한다).
- 주소 목록 파일을 두는 자리는 정해진 관례를 찾지 못했다. `tools/qa/urls/` 로 적었다(짐작).

### 6-1. P-1a — 경계 정하기

| 번호 | 할 일 | 만드는 · 고치는 파일 | 끝났다는 기준 | 앞선 작업 | 함께 | 누구 |
|---|---|---|---|---|---|---|
| P-1a-1 | 구역 경계를 1절대로 고치고 기능 목록을 다시 뽑는다 | `tools/qa/areas.py`, 다시 뽑은 기능 목록 둘, 계획서 P-1 표 | `python -m pytest tests/harness/test_feature_list.py -q` 통과, 두 목록의 주소를 더하면 15개 | 없음 | P-1b-6 | fixer(sonnet) medium |

### 6-2. P-1b — 옛 동작을 고정한다

| 번호 | 할 일 | 만드는 · 고치는 파일 | 끝났다는 기준 | 앞선 작업 | 함께 | 누구 |
|---|---|---|---|---|---|---|
| P-1b-1 | 정산 준비물: 5-2 의 주문 · 공제 · 현금영수증 · 계정을 넣고 읽기 주소 목록을 쓴다 | `tools/qa/fixtures/settlement.py`, `tools/qa/urls/settlement_read.txt` | [비교]를 스위치 없이 돌려 다른 것 0, 바깥 요청 장부가 비어 있음 | 없음 | b-2 · b-3 · b-6 | fixer(opus) high |
| P-1b-2 | 네이버 정산 준비물: 건별 · 일별 · 동기화 이력 · 501줄 | `tools/qa/fixtures/settlement_channel.py`, `tools/qa/urls/settlement_channel.txt` | 위와 같음. `--must-run foms/services/settlement_channel.py` 에서 돌지 않은 줄이 오류 갈래뿐 | 없음(자료를 넣는 함수 이름만 b-1 과 먼저 맞춘다) | b-1 · b-3 · b-6 | fixer(opus) high |
| P-1b-3 | 완료 준비물: 완료 · AS · 재제작 · 여러 날 시공 · 사진 · 계정, 읽기 주소 목록(PC · 폰) | `tools/qa/fixtures/completion.py`, `tools/qa/urls/completion_read.txt` | [비교]를 스위치 없이 `--phone` 까지 돌려 다른 것 0 | 없음 | b-1 · b-2 · b-6 | fixer(opus) high |
| P-1b-4 | 저장 · 내려받기 장면: 5-3 의 되는 것과 거절되는 것을 번호(`=> 403`)까지 적는다 | `tools/qa/urls/settlement_write.txt`, `tools/qa/urls/completion_write.txt` | [비교]를 스위치 없이 SQLite · PostgreSQL(`--db pg`) 둘 다 돌려 다른 것 0 | b-1 · b-2 · b-3 | b-5 | fixer(sonnet) high |
| P-1b-5 | 화면 장면 목록을 쓰고 기능 목록과 맞춰 본다. 쓰이지 않는 조각(1절)과 태블릿 CSS 의 살아 있는 규칙을 확인해 보고한다 | `tools/qa/urls/settlement_screens.txt`, `tools/qa/urls/completion_screens.txt` | `python -X utf8 -W ignore tools/qa/screen_features.py 정산 --data settlement --as admin --urls tools/qa/urls/settlement_screens.txt` 가 0 으로 끝남(완료도 같다) | b-1 · b-2 · b-3 · a-1 | b-4 | fixer(sonnet) high |
| P-1b-6 | 시험 50개 파일을 "그대로 쓴다 · 글자만 본다 · 섞였다"로 확정하고, 옛 모듈을 바로 import 하거나 바꿔치기하는 곳을 센다. 파일은 고치지 않고 표만 돌려준다 | 없음(표) | 표에 50개가 모두 있고 파일마다 까닭 한 줄 | 없음 | 모두 | reviewer(opus) high |
| P-1b-7 | 시험이 부르는 길을 한 곳으로 모은다. 준비물이 지나가지 않는 갈래(돈 셈의 나머지 원 · 달 경계 · 계정마다 빠지는 칸)를 시험으로 채운다 | `tests/support/settlement_paths.py`, 고치는 시험 파일들(한 번에 다섯 개 안팎씩), 새 시험 `tests/domains/test_settlement_fixed_behavior.py` · `test_completion_fixed_behavior.py` | [시험]으로 구역 시험이 스위치 없이 모두 통과. 시험 수가 줄지 않음 | b-6, b-1~b-4 | 없음 | fixer(opus) high |

### 6-3. P-1c — 새 코드 (기반 3 · 정산 서버 10 · 정산 화면 6 · 완료 5)

기반. 셋 다 "먼저 해 볼 작은 시험"을 겸한다.

| 번호 | 할 일 | 만드는 · 고치는 파일 | 끝났다는 기준 | 앞선 작업 | 함께 | 누구 |
|---|---|---|---|---|---|---|
| P-1c-1 | `foms/core/` 의 파일 아홉 개를 만든다(4-4). `is_accounting_or_admin` 본체를 옮기고 옛 자리는 한 줄로 바꾼다 | `foms/core/` 9개, `foms/services/settlement_channel_access.py`, `tests/domains/test_core_base.py` | [앱], `python -X utf8 tools/qa/clean_area.py core`(이름은 도구의 CORE 상수를 따른다. 확인 못 함) 0, `python -m pytest tests/domains/test_core_base.py tests/domains/test_settlement_channel_access.py -q` | 없음 | c-3 | fixer(opus) high |
| P-1c-2 | 두 구역의 빈 틀을 만들고 스위치를 단다. 가장 작은 읽기 주소 하나(`GET /api/settlement/channel/sync/progress`)만 새 view 로 이어 스위치 끈 채 · 켠 채 비교한다. routes 파일마다 `NEW_VIEWS` 표를 내놓고 구역의 `__init__.py` 가 정해진 파일 목록에서 모으게 한다(여러 일꾼이 한 파일을 고치지 않게) | `foms/areas/settlement/__init__.py`, `foms/areas/completion/__init__.py`, `foms/areas/settlement/routes/sync.py`(진행 읽기만), `foms/platform/blueprints.py` | [앱], [비교]를 그 주소 하나로 돌려 다른 것 0 이고 `--must-run foms/areas/settlement/routes/sync.py` 가 돎. 스위치를 끄면 옛 코드가 돎 | c-1, b-2 | c-3 | fixer(opus) high |
| P-1c-3 | CSS 를 `frontend/<구역>/` 에서 `static/dist` 로 내는 길을 만든다(지금은 TS 엔트리 하나만 옮겨 봤다). 엔트리 넷(`settlement` · `settlement-channel` · `completion` · 각 CSS)을 미리 등록한다. 셸이 탭 조각을 갈아 끼울 때 `type="module"` 스크립트가 다시 도는지, 옛 `defer` 스크립트(수수료 · 시공비)와 차례가 맞는지 작은 화면으로 확인한다. Vite 설정은 문서를 먼저 확인한다 | `vite.config.mjs`, `frontend/settlement/main.ts` · `channel.ts` · `frontend/completion/main.ts`(빈 엔트리), 엔트리 CSS 셋 | [빌드], 빌드한 CSS 가 `asset_url` 로 실리고 조각을 두 번 갈아 끼워도 엔트리가 한 번씩 붙음(Playwright 로 찍어 확인) | 없음 | c-1 · c-2 | fixer(opus) high |

정산 서버.

| 번호 | 할 일 | 만드는 파일(`foms/areas/settlement/` 아래) | 끝났다는 기준 | 앞선 작업 | 함께 | 누구 |
|---|---|---|---|---|---|---|
| P-1c-4 | 주문 한 건의 돈 읽기를 한 번만 쓴다. 이름이 같은 옛 함수 넷은 본문이 달라 합치지 않는다(3-1). 글자까지 같은 셈만 모은다 | `queries/orders.py`, `service/order_money.py`, `schemas.py` | [깨끗] 0, `FOMS_NEW_AREAS=settlement python -m pytest tests/postgres/test_settlement_source_pg.py tests/domains/test_settlement_fixed_behavior.py -q` | c-1, b-7 | 완료 쪽 c-20 · c-21 | fixer(opus) high |
| P-1c-5 | 요약 · 분석 집계와 예상 매출, `GET /api/settlement/aggregates` | `service/summary.py`, `service/forecast.py`, `routes/summary.py` | [깨끗] 0, [시험] `test_settlement_aggregation.py` · `test_settlement_forecast.py` · `test_settlement_dashboard_api.py` 를 새 코드로, [비교] 다른 것 0 | c-4, c-2 | c-6 · c-7 · c-8 | fixer(opus) high |
| P-1c-6 | 실무 탭 줄 목록, `GET /api/settlement/rows` | `service/rows.py`, `routes/summary.py` 에 덧붙임(c-5 뒤에) | [시험] `test_settlement_rows_api.py` 를 새 코드로, [비교] 다른 것 0 | c-4, c-5(같은 파일) | c-7 · c-8 | fixer(opus) high |
| P-1c-7 | 제품별 집계, `GET /api/settlement/products` | `service/products.py`, `service/product_rules.py`, `routes/products.py`(파일이 겹치지 않게 따로 둔다) | [시험] `test_settlement_products*.py` 를 새 코드로, [비교] 다른 것 0 | c-4 | c-5 · c-6 · c-8 | fixer(sonnet) high |
| P-1c-8 | 공제 발행 · 취소(저장 주소 둘). 현금영수증 발행은 옮기지 않는다(9절 6번). 발행 여부 읽기는 정산 화면이 쓰므로 c-4 에서 옮긴다 | `service/deductions.py`, `routes/ledger.py` | [시험] `test_settlement_deductions.py` 를 새 코드로, [비교]를 `settlement_write.txt` 로 돌려 응답 · DB 의 모든 줄 · 대기열이 같음(주문 문서의 칸 차례까지) | c-1, c-2, b-4 | c-5 · c-6 · c-7 | fixer(opus) high |
| P-1c-9 | 네이버 정산 읽기 앞쪽: 표 읽기 · 요약 띠 · 탭 틀 | `queries/channel.py`, `service/channel/columns.py` · `strip.py` · `dashboard.py` | [깨끗] 0, [시험] `test_settlement_channel_strip.py` 를 새 코드로 | c-1, b-2 | c-4~c-8 | fixer(opus) high |
| P-1c-10 | 네이버 정산 읽기 뒤쪽: 장부 · 맞춰 보기, `GET /api/settlement/channel` | `service/channel/ledger.py` · `recon.py`, `routes/channel.py` | [시험] `test_settlement_channel_api.py` 의 동작 부분을 새 코드로, [비교]를 `settlement_channel.txt` 로 다른 것 0 | c-9 | c-12 | fixer(opus) high |
| P-1c-11 | 네이버 정산 CSV 내려받기(묶음 500줄 · 줄 끝 · 머리 글자 · 계좌 가리기 · 파일 이름 · 내려받은 기록) | `service/channel_export.py`, `queries/channel_export.py`, `routes/channel.py` 에 덧붙임(c-10 뒤에) | [시험] `test_settlement_channel_export_api.py` · `test_settlement_channel_export.py` 의 동작 부분, [비교]에서 내려받은 글이 바이트까지 같고 기록 줄이 같음 | c-9, c-10(같은 파일) | c-12 | fixer(opus) high |
| P-1c-12 | 동기화 넣기(같은 작업 이름 · 같은 넣는 함수 · 기록 일곱 칸 그대로) | `routes/sync.py` 에 덧붙임, `service/sync.py` | [비교]에서 대기열에 넣은 일과 기록 줄이 같음. 넣음 · 이미 있음 · 503 세 갈래 | c-2 | c-10 · c-11 | fixer(sonnet) high |
| P-1c-13 | 정산 화면 주소와 권한(담당자별 매출 칸은 서버에서 뺀다), 다른 구역에 내놓는 이름 | `routes/page.py`, `service/access.py`, `service/__init__.py` | [깨끗] 0, [비교]를 계정마다 돌려 403 과 빠지는 칸이 같음 | c-5~c-12 | 없음 | fixer(sonnet) medium |

정산 화면. 서버 응답의 모양이 옛것과 같으므로 서버 작업을 기다리지 않고 c-3 뒤에 바로 시작할 수 있다.

| 번호 | 할 일 | 만드는 파일 | 끝났다는 기준 | 앞선 작업 | 함께 | 누구 |
|---|---|---|---|---|---|---|
| P-1c-14 | 틀 · 요약 · 분석의 템플릿과 CSS. 수수료 · 시공비 탭은 옛 조각과 옛 스크립트를 그대로 싣는다 | `templates/settlement/page.html` · `body.html` · `summary.html` · `analytics.html`, `frontend/settlement/css/shell.css` · `summary.css` | [빌드], [깨끗] 0 | c-3 | c-16 · c-17 · c-18 | fixer(opus) high |
| P-1c-15 | 틀 · 요약 · 분석의 TS(탭 · 기간 · 글자 크기 · 집중 모드 · 주소 상태. `localStorage` 키 이름과 DOM 표지는 그대로) | `frontend/settlement/main.ts`, `shell/` 5개, `summary/` 6개, `lib/` 3개 | [빌드], [화면]을 요약 · 분석 장면으로 돌려 다른 것 0. 수수료 · 시공비 탭이 그대로 열림 | c-14 | c-16 · c-17 · c-19 | 같은 일꾼 fixer(opus) high |
| P-1c-16 | 실무 탭(템플릿 · CSS · TS). 잔금 확인은 주문 구역의 옛 API 를 그대로 부른다 | `templates/settlement/ops.html`, `frontend/settlement/css/ops.css`, `frontend/settlement/ops/` 5개 | [빌드], [깨끗] 0, [화면]을 실무 장면으로 다른 것 0 | c-3, c-15 의 `lib/` | c-17 · c-18 | fixer(sonnet) high |
| P-1c-17 | 제품별 탭(템플릿 · CSS · TS) | `templates/settlement/products.html`, `frontend/settlement/css/products.css`, `frontend/settlement/products/` 5개 | 위와 같음(제품별 장면) | c-3, c-15 의 `lib/` | c-16 · c-18 | fixer(sonnet) high |
| P-1c-18 | 네이버 정산 탭의 템플릿 · CSS 와 읽기(요약 띠 · 장부 · 거르기 · 쪽 나누기) | `templates/settlement/channel.html`, `frontend/settlement/css/channel-ledger.css` · `channel-panels.css`, `frontend/settlement/channel.ts`, `channel/` 앞쪽 6개 | [빌드], [깨끗] 0 | c-3, c-15 의 `lib/` | c-16 · c-17 | fixer(opus) high |
| P-1c-19 | 네이버 정산 탭의 움직임(동기화 넣기 · 2초마다 진행 읽기 · 내려받기 · 지난 기간 다시 받기) | `frontend/settlement/channel/` 뒤쪽 5개 | [화면]을 네이버 장면으로 다른 것 0. 권한 없는 계정에는 탭도 스크립트도 나가지 않음 | c-18 | c-16 · c-17 | 같은 일꾼 fixer(opus) high |

완료.

| 번호 | 할 일 | 만드는 파일 | 끝났다는 기준 | 앞선 작업 | 함께 | 누구 |
|---|---|---|---|---|---|---|
| P-1c-20 | 완료 주문 읽기 · 검색 · 줄 만들기, `GET /api/orders/completion`(응답 형식은 옛 그대로) | `foms/areas/completion/queries.py`, `service/search.py` · `rows.py`, `routes/api.py`, `schemas.py` | [깨끗] 0, [시험] `test_completion_tab_feed.py` · `test_completion_search_api.py` 의 동작 부분 · `tests/postgres/test_completion_chosung_scan_pg.py` 를 새 코드로, [비교]를 PC · 폰으로 다른 것 0, SQL 횟수가 늘지 않음 | c-1, c-2, b-3, c-4(유효 공제 · 현금영수증 상태를 정산 `service` 에서 받는다) | 정산 쪽 모두 | fixer(opus) high |
| P-1c-21 | AS 방문 · 여러 날 시공 · 재제작 · 갈래 정하기를 옮긴다(본문 그대로, import 와 설명글만) | `service/as_visits.py` · `work_days.py` · `remake_days.py` · `feed.py` | [깨끗] 0, [시험] `test_completion_as_visits.py` · `tests/postgres/test_completion_as_visits_pg.py` 를 새 코드로 | c-1 | 모두 | fixer(sonnet) medium |
| P-1c-22 | 완료 화면 주소와 프리랜서 · 협력사 권한. 시트 조각과 CSV 는 옮기지 않는다(9절 6번) | `routes/page.py`, `service/__init__.py` | [시험] `tests/security/test_freelancer_screen_completion.py` · `test_partner_completion.py` 를 새 코드로, [비교]에서 금액을 못 보는 계정에는 금액 칸이 없음 | c-20, c-21 | c-23 | fixer(sonnet) high |
| P-1c-23 | 완료 화면의 템플릿과 CSS(boss · sales · field 갈래, 비용 청구 창) | `templates/completion/page.html` · `fragment.html` · `body.html`, `frontend/completion/css/` 5개 | [빌드], [깨끗] 0 | c-3 | 정산 화면 모두 | fixer(opus) high |
| P-1c-24 | 완료 화면의 TS 9개(싣는 차례 cards → as-visit → day-rows → desk → viewer → settle → remake → feed 를 import 차례로 지킨다) | `frontend/completion/main.ts` + 8개 | [빌드], [화면]을 `--sizes pc,tablet,phone` 으로 갈래마다 다른 것 0 | c-23, c-22 | 정산 화면 모두 | 같은 일꾼 fixer(opus) high |

### 6-4. P-1d — 비교

| 번호 | 할 일 | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|
| P-1d-1 | 정산 API 전체를 계정마다, 두 시각으로, SQLite 와 PostgreSQL 에서 비교한다 | [비교] 넷(`settlement_read` · `settlement_channel` · `settlement_write` × 두 시각, `--db pg` 한 번 더)이 모두 0. `--must-run foms/areas/settlement` 에서 돌지 않은 줄 목록을 받아 시험이나 눈으로 메운다 | c-4~c-13 | fixer(sonnet) medium(다른 것이 나오면 그 파일을 만든 일꾼에게 돌린다) |
| P-1d-2 | 정산 화면을 탭마다 비교한다 | [화면] 0. 옛 화면과 새 화면을 나란히 찍은 그림을 탭마다 남긴다 | c-14~c-19, d-1 | fixer(sonnet) medium |
| P-1d-3 | 완료 API 를 계정마다, PC · 폰, 두 시각으로 비교한다 | [비교] 0(`completion_read` · `completion_write`) | c-20~c-22 | fixer(sonnet) medium |
| P-1d-4 | 완료 화면을 PC · 태블릿 · 폰에서 갈래마다 비교한다 | [화면] 0, 나란히 찍은 그림 | c-23 · c-24, d-3 | fixer(sonnet) medium |
| P-1d-5 | 깨끗한지 검사하고, 구역 시험을 스위치 끈 채 한 번 · 켠 채 한 번 돌리고, 읽어서 검토한다 | [깨끗] 둘 다 0, [시험] 두 번 모두 통과, 검토에서 "막아야 할 것" 0 | d-1~d-4 | reviewer(opus) high. 돈 셈과 저장(c-4 · c-5 · c-8 · c-11)은 reviewer(fable) high 가 한 번 더 |
| P-1d-6 | 스테이징에서 스위치를 켜고 측정 계정으로 화면을 찍어 본다 | 정산 탭 다섯과 완료 화면 세 갈래가 옛 화면과 같음. 오류 기록 0 | d-5, 스테이징 배포 | fixer(opus) high |

- P-1d-6 에서 네이버 동기화 단추는 누르지 않는다. 스테이징 워커가 네이버를 실제로 부를 수 있기 때문이다. 대기열에 똑같이 들어가는지는 `before_after.py` 가 비교한다.

### 6-5. P-1e · P-1f

| 번호 | 할 일 | 끝났다는 기준 | 누구 |
|---|---|---|---|
| P-1e-1 | 정산 스위치: 스테이징 전 직원 → 운영 관리자만 → 운영 전 직원. 달 마감 바로 뒤에 시작한다 | 단계마다 하루 넘게 오류 기록 0. 문제가 나면 스위치를 옛 코드로 돌린다 | 총괄(운영은 사장님 승인 뒤) |
| P-1e-2 | 완료 스위치: 같은 차례. 정산이 전 직원에게 열리고 자리 잡은 뒤에 시작한다 | 위와 같음. 관리자만 단계에서는 현장 갈래를 못 보므로 스테이징에서 시공 · 영업 · 프리랜서 계정으로 먼저 본다 | 총괄 |
| P-1f-1 | 옛 코드를 지운다(승인 뒤, 정산을 한 번 마감한 뒤). 옛 자리는 새 `service` 를 가리키는 한 줄로 바꾸고, 옛 JS · CSS · 템플릿 · 글자만 보는 시험 · 쓰이지 않는 조각을 지운다. 스위치 표를 지우고 새 view 를 바로 등록한다 | [앱], [깨끗] 0, 구역 시험 통과, `git grep` 으로 옛 파일 이름이 남지 않음(넘긴 파일은 뺀다) | fixer(opus) high, 지우기 전 Explore(sonnet) low 로 남은 쓰임을 찾는다 |
| P-1f-2 | 깨끗한 구역으로 등록하고 계획서 · 작업 현황을 고친다 | 깨끗한 구역 목록에 둘이 올라가고 CI 통과 | fixer(sonnet) low |

### 6-6. 차례

1. 첫 묶음(함께): P-1a-1 · P-1b-1 · P-1b-2 · P-1b-3 · P-1b-6 · P-1c-1 · P-1c-3.
2. 둘째 묶음: P-1b-4 · P-1b-5 → P-1b-7, 그리고 P-1c-2.
3. 셋째 묶음(가장 넓다): 정산 서버 c-4 → (c-5 · c-7 · c-8 · c-9 함께) → c-6 · c-10 → c-11 · c-12 → c-13. 그 옆에서 정산 화면 c-14 → c-15 → (c-16 · c-17 · c-18 함께) → c-19, 완료 c-21 · c-20 → c-22, c-23 → c-24.
4. 넷째: P-1d-1 → d-2, d-3 → d-4(비교는 한 번에 하나씩) → d-5 → d-6.
5. 다섯째: P-1e-1 → P-1e-2 → P-1f-1 → P-1f-2.

같은 파일을 둘이 고치는 일을 피한 곳: `routes/summary.py`(c-5 → c-6) · `routes/channel.py`(c-10 → c-11) · `routes/sync.py`(c-2 → c-12) · `vite.config.mjs`(c-3 에서 엔트리를 모두 등록) · 구역 `__init__.py`(c-2 에서 모으는 틀을 만든다).

### 6-7. 끝난 작업에서 정해진 것

| 작업 | 끝난 날 | 뒤 작업이 알아야 할 것 |
|---|---|---|
| P-1a-1 | 12-24 | 구역 21개, 기능 목록 정산 351 · 완료 208 |
| P-1b-1 | 12-24 | 정산 준비물은 `tools/qa/fixtures/settlement.py`(주문 247건, 네이버 자료까지 함께 심는다). 읽기 주소 154개는 `tools/qa/urls/settlement_read.txt`. 옛 코드끼리 견줘 낮 · 월말 자정 · PostgreSQL 모두 다름 0 |
| P-1b-2 | 12-24 | 네이버 준비물은 `tools/qa/fixtures/settlement_channel.py`, 주소 180개는 `tools/qa/urls/settlement_channel.txt`. 동기화 상태는 환경값 `FOMS_FIXTURE_CHANNEL_SYNC` 로 고른다(failed · first_failed · quota · none · ok · running · broken). 네이버 코드를 옮긴 뒤에는 `none` · `broken` · `ok` 세 상태로도 견준다 — 이 셋에서만 도는 줄이 있다 |
| P-1b-3 | 12-24 | 완료 준비물은 `tools/qa/fixtures/completion.py` · `completion_as.py`, 읽기 주소 182개는 `tools/qa/urls/completion_read.txt`. 옛 코드끼리 견줘 다름 0. 최근 1,000건 상한과 초성 2,000건 상한까지는 주문을 심지 않아 그 두 줄은 지나가지 않는다(200건 · 500건 상한은 지나간다) |
| P-1b-6 | 12-24 | 표는 `docs/plans/areas/settlement-completion-tests.md`. P-1f 가 끝나면 그 문서도 지운다 |
| P-1c-1 | 12-24 | `get_user_by_id` 는 두지 않았다. 부르던 두 곳(`foms/api/cs/dashboard.py:360 · 434`)은 `current_user()` 로 바꾼다. 제품 시리즈 이름(`settlement_product_rules.py` 의 `SERIES_RULES` 와 모델 이름 정규식)은 회사마다 다른 값이라 P-1c-7 에서 `foms/core/company.py` 의 `Company` 로 옮기고, '앞에서부터 첫 일치' 같은 규칙만 구역에 둔다. 큐 모듈을 못 불러와 503 을 주는 옛 갈래(`settlement_channel.py:316`)는 P-1c-12 에서 어떻게 지킬지 정한다 |
| P-1c-3 | 12-24 | 아래 다섯 가지 |
| P-1b-7(앞부분) | 12-24 | 시험은 `tests/support/settlement_paths.py` · `completion_paths.py` 의 표를 거쳐 옛 코드나 새 코드를 부른다. 옮긴 이름은 표의 새 자리를 채운다. 옮기는 중인 구역은 `FOMS_NEW_AREAS=<구역> FOMS_NEW_AREAS_PARTIAL=1` 로 돌리고(빈 자리는 옛 코드를 쓴다), 다 옮긴 구역은 `FOMS_NEW_AREAS_PARTIAL` 없이 돌려 빠뜨린 자리를 찾는다. 준비물이 지나가지 않는 갈래의 시험은 b-3 · b-4 뒤에 쓴다 |
| P-1c-2 | 12-24 | 구역을 앱에 다는 곳은 `foms/platform/new_areas.py` 한 곳이다. route 파일마다 `NEW_VIEWS = {옛 endpoint: 새 view}` 를 두고 `routes/__init__.py` 에서 모은다. 표준 대답은 `foms/core/answers.py` 를 쓴다 |
| 기간 셈 | 12-24 | c-5 · c-6 · c-7 이 함께 쓰는 셈이라 `service/period.py` 로 먼저 옮겼다. 옛 함수들과 값 · 형 · 오류 글자를 141,979가지 견줘 다름 0. 기간을 비우면 제품별은 이번 달(`month_bounds`), 요약은 지난달과 이번 달(`recent_month_keys(오늘, 2)`)이다 |
| P-1c-4 | 12-24 | `queries/orders.py`(주문 줄 읽기 · 문서 줄이기 · 채널 표), `service/order_money.py`(돈 · 날짜 · 밀린 기간 · 담당 · 브랜드), `service/cash_receipt.py`, `schemas.py`. 완료일은 요약 · 제품별이 `completion_date_of`(모양이 틀리면 오류), 실무 목록이 `completion_date_or_none`(건너뜀)을 쓴다. 옛 동작 그대로다. 요약은 `live_order_filters` 로 살아 있는 주문을 다 읽고 파이썬에서 끝난 주문을 고르고, 실무 목록은 `list_order_filters` 로 읽는다. 무작위 문서 30만 건과 두 DB 25,570줄씩을 견줘 다름 0. **돈 셈을 일부러 네 군데 틀리게 해도 기존 시험 182개가 모두 통과했다. c-5 · c-6 에서 같은 네 군데를 다시 틀리게 해 시험이 깨지는지 확인한다** |
| P-1c-12 | 12-24 | `service/sync.py` 의 `backfill_start` · `request_sync`. 대기열에 들어간 일 18건까지 SQLite · PostgreSQL 에서 옛것과 같다. 옛 코드에 있던 '대기열 모듈이 없으면 503' 갈래는 일어날 수 없어 옮기지 않았다 |
| P-1c-21 | 12-24 | `foms/areas/completion/service/` 의 `as_visits` · `work_days` · `remake_days` · `feed`. 시험 자리표의 `load_as_visits` 바꿔치기 자리는 비워 두었다. c-20 이 모듈을 거쳐 부르게 짠 다음 채운다 |
| P-1b-4 | 12-24 | 저장 · 내려받기 장면은 `tools/qa/urls/settlement_write.txt`(135개) · `completion_write.txt`(25개). 여기 없는 것은 시공팀 계정의 저장, CSRF 거절, 판 번호가 어긋난 409, 동기화 '이미 대기 중', 큐가 없을 때 503, 로그인하지 않은 401 이다. 이 여섯은 시험이 지킨다 |
| P-1b-5 | 12-24 | 누르는 장면은 `settlement_screens.txt`(PC 95) · `completion_screens_pc.txt`(PC · 태블릿 51) · `completion_screens_phone.txt`(폰 55). 없는 것은 날짜 · 고르기 · 검색 칸에 적는 일, 저장 · 올리기 · 보내기 단추, 'AS 더 보기'다. 태블릿 CSS `foms-tablet-completion-grid.css` 의 규칙 104개는 어느 화면에도 닿지 않아 P-1f 에서 옛 코드와 함께 지운다. 그 전에 `tools/qa/fixtures/completion.py` · `settlement.py` 가 현금영수증 발행 주소로 자료를 심는 부분을 바꾼다 |
| P-1c-5 | 12-24 | `service/summary.py` · `forecast.py`, `queries/summary.py`, `routes/summary.py`. 협력사 조건은 `queries/orders.py` 의 `for_partner` 한 곳에서만 붙인다. 두 DB 에서 옛것과 다름 0 |
| P-1c-7 | 12-24 | `service/products.py` · `product_rules.py`, `queries/products.py`, `routes/products.py`. 시리즈 이름과 모델 이름 규칙은 회사마다 다른 값이라 `foms/core/company.py` 의 `Company` 에 두었다 |
| P-1c-9 · 10 | 12-24 | `service/channel/`(`columns` · `strip` · `dashboard` · `ledger` · `recon`), `queries/channel.py` · `channel_ledger.py`, `routes/channel.py` · `access.py`. `queries/channel.py` 의 `read_order_settlements` 는 c-6 이 쓴다. `routes/access.py` 는 정산 주소가 모두 쓰는 문이다 |
| P-1c-14 · 15 | 12-24 | `frontend/settlement/`(TS 22개, CSS 2개), `templates/settlement/`(`page` · `body` · `summary` · `analytics`). 실무 · 제품 · 네이버 탭은 c-16 ~ c-18 에서 채운다. 새 view 는 템플릿에 `company` 를 넘겨야 한다 |
| P-1c-20 | 12-24 | `foms/areas/completion/queries.py` · `schemas.py`, `service/search.py` · `rows.py`, `routes/api.py`. 옛 파일을 지울 때 고칠 시험은 `test_list_thumb_more_slots.py` · `test_mine_filter_scoped_screens.py` · `test_erp_permissions.py` · `foms_namespace_surface_tests.py` 다 |
| P-1c-23 · 24 | 12-24 | `frontend/completion/`(TS 와 CSS 5개), `templates/completion/`(`page` · `body` · `fragment`). 사진을 올린 뒤 단추는 목록을 다시 받을 때까지 잠겨 있다(옛 화면과 같다). c-22 가 이 화면을 주소에 잇는다 |
| P-1c-13 | 12-24 | `foms/areas/settlement/routes/page.py`. 이제 `FOMS_NEW_AREAS=settlement` 하나로 새 정산 화면이 열린다. 볼 수 있는 사람을 가리는 문은 `routes/access.py` 하나로 충분해 `service/access.py` 는 만들지 않았다 |
| P-1c-22 | 12-24 | `foms/areas/completion/routes/page.py`. 이제 `FOMS_NEW_AREAS=completion` 하나로 새 완료 화면이 열린다. 모든 계정 · 세 크기 157장면에서 달라진 요소 0. 다른 구역에 내놓을 이름은 없어 `service/__init__.py` 는 비어 있다 |
| 새 구역 | 12-24 | 영업의 '내 할 일'은 다른 창이 처음부터 새 코드(`foms/areas/my_tasks/`)로 만든다. 옛 코드가 없는 새 기능이라 스위치에는 넣지 않는다 |
| P-1c-6 | 12-24 | `service/rows.py`, `queries/rows.py`. 실무 목록의 합계 칸 이름과 차례까지 옛것과 같다. 받은 돈이 다 들어온 주문의 잔금도 '미수 잔금 합'에 더하는 옛 셈을 그대로 옮겼다(8절 8번) |
| P-1c-8 | 12-24 | `service/deductions.py`, `queries/deductions.py`, `routes/ledger.py`. 공제를 넣고 취소할 때 주문 문서의 칸 차례와 발행 번호 모양까지 옛것과 같다. 현금영수증을 발행했다고 적는 주소는 옮기지 않았다(9절 6번) |
| P-1c-11 | 12-24 | `service/channel/export.py` · `export_columns.py`, `queries/channel_export.py`. 내려받은 글은 바이트까지 같다. 옛 모듈의 `EXPORT_KINDS` 를 `test_settlement_channel_render.py` 가 부르므로 P-1f 에서 함께 고친다. 옛 모듈을 부르는 코드는 `foms/api/cs/settlement_channel.py` 하나이고, `foms/services/sales_commission/export.py` 는 설명 글에 이름만 적혀 있다 |
| P-1c-16 · 17 | 12-24 | `frontend/settlement/ops/` · `products/`, `css/ops.css` · `products.css`, `templates/settlement/ops.html` · `products.html`. 세 크기에서 달라진 요소 0. 다른 화면에서 셸로 옮겨 올 때 요청이 가는 차례 하나가 달랐는데, 네이버 탭(c-18)까지 옮긴 뒤 다시 보니 같아졌다 |
| P-1c-18 · 19 | 12-24 | `frontend/settlement/channel.ts` · `channel/`, `css/channel-panels.css` · `channel-ledger.css`, `templates/settlement/channel.html`. 누를 수 있는 장면은 세 크기 모두 달라진 요소 0, 동작 545가지에서 다른 것 0. 동기화가 어디까지 왔는지 읽는 부분은 옛 화면이 서버 답을 잘못 꺼내 늘 '워커가 시작하기를 기다리는 중입니다' 로 보인다. 그대로 옮겼고, 고칠지는 따로 여쭙는다 |
| 스위치를 바꾸는 순간 | 12-24 | 옛 스크립트가 남아 있는 탭에 새 화면이 들어오면 둘이 함께 돌아 완료 화면의 사진 창이 두 겹으로 떴다. 새 화면은 `frontend/shell/start.ts` 의 `startScreen` 으로 시작한다. 옛 스크립트가 보이면 화면을 한 번 새로 연다. 옛 코드를 지울 때 이 갈래(`oldScript`)도 지운다 |
| 시험 빈 곳 | 12-24 | 검토할 때 코드를 일부러 틀리게 해 보니 시험이 못 잡는 곳이 많았다(요약 81곳 · 제품별 191곳 · 공제 44곳, 실무 목록 · 내려받기 · 네이버 · 완료도 마찬가지). 모두 시험을 더해 메웠다. 화면 코드의 시험은 `tests/frontend/` 에 424개다. 틀리게 고쳐도 답과 화면이 달라지지 않는 곳만 남겼다 |
| P-1d-1 | 12-24 | 정산 읽기 주소 154개를 낮 · 월말 자정 · PostgreSQL 에서, 저장 · 내려받기 135개를 두 DB 에서, 네이버 180개를 견줬다. 다른 것은 화면 글 속의 파일 이름 14곳(옛 JS · CSS 이름이 새 이름으로 바뀐 줄)뿐이다 |
| P-1d-2 | 12-24 | 다섯 탭을 세 크기에서 눌러 본 497장면에서 달라진 요소 0. 나란히 붙인 그림과 스위치를 바꾸는 순간도 같다. 겹친 함수를 한 벌로 모은 뒤 처음부터 다시 견줘도 같았다. 휴대폰의 네이버 탭 37장면은 화면이 옆으로 넘치면 도구가 누를 자리를 잘못 짚던 탓에 빠져 있었다. 도구를 고쳐 마저 견줬다(모두 달라진 요소 0) |
| P-1d-3 · 4 | 12-24 | 완료 읽기 182개 · 저장 25개에서 다른 것 0. 화면은 계정과 크기를 바꿔 가며 본 157장면에서 달라진 요소 0 |
| P-1d-5 | 12-24 | 검토 셋(정산 서버 · 완료 · 화면)에서 막아야 할 것 0. 돈 셈은 따로 한 번 더 검토했다: 함수 짝 18,311가지 · 주소 1,480개(두 DB) · 섞은 저장 144가지 · 앞 기간 셈 147,471가지에서 다른 것 0. 보지 못한 것은 네이버에서 새로 받아 오는 일과 자료가 아주 많을 때의 속도다 |
| P-1d-6 | 12-24 | 스테이징의 자료로 견줬다. 완료: 주소 93개 · PC 28 · 태블릿 28 · 휴대폰 15장면에서 다른 것은 화면 글 속 파일 이름 3곳뿐. 정산: 주소 174개도 같다(파일 이름 3곳). 정산 화면은 PC 13 · 태블릿 13 · 휴대폰 6장면에서 화면에 안 보이는 `data-` 표시와 기준 시각의 분 말고는 다른 것이 없다. 새 화면에서만 나는 오류도 없다 |
| 기능 목록 | 12-25 | 정산 351줄 · 완료 208줄의 '새 위치'와 '확인'을 모두 채웠다(`tools/qa/feature_match.py` 종료 0). 빼기로 하신 셋 말고 새 코드에 없는 기능은 없다. '없앰'으로 적은 줄은 두 번 켜지지 않게 막던 표지처럼 다른 코드가 대신하는 것이거나, 옛 화면에서도 누를 수 없던 것이다 |

화면 코드와 CSS 를 싣는 법(P-1c-3):

1. `frontend/<구역>/` 에 `.ts` · `.css` 를 두고 `vite.config.mjs` 의 `SCREEN_SCRIPTS` · `STYLES` 에 한 줄씩 적는다. 네 엔트리(`settlement` · `settlement-channel` · `completion` 과 CSS)는 이미 적혀 있다.
2. 템플릿에는 옛 태그가 있던 바로 그 자리에 `<script src="{{ asset_url('dist/<이름>.js') }}" defer></script>` 와 `<link rel="stylesheet" href="{{ asset_url('dist/<이름>.css') }}">` 를 둔다.
3. CSS 엔트리는 `@import` 를 옛 파일이 실리던 차례대로 적는다. TS 에서 CSS 를 부르지 않는다. 줄이기(minify)는 껐다 — 켜면 규칙 수가 달라진다.
4. 화면 스크립트는 탭을 옮겨 다시 열 때마다 처음부터 다시 돈다. `document` · `window` 에 거는 것은 두 번 걸리지 않게 한다. 엔트리끼리는 변수를 나눠 쓰지 못하므로 DOM 속성이나 이벤트로 주고받는다.
5. `npm run build` 다음에 `tests/domains/test_frontend_build.py` 를 돌린다. 빌드 설정에 적힌 파일마다 부르는 템플릿이 있는지, 태그가 그 파일에 맞는지를 본다.
6. 화면 코드의 시험은 `tests/frontend/<구역>/` 에 쓰고 `npm test` 로 돌린다(CI 도 돌린다). 진짜 템플릿을 읽어 화면을 만들고, 서버 답만 흉내 낸다. 막대 폭 · 색 · 글자 잘림 같은 겉모습은 보지 못하므로 그것은 화면 비교 도구로 본다.

## 7. 위험한 곳과 막는 방법

| 위험 | 어디(확인한 곳) | 막는 방법 |
|---|---|---|
| 돈 셈이 화면마다 따로 있다가 하나로 합쳐지며 숫자가 달라진다 | `settlement_rows` 와 `settlement_aggregation` 의 같은 이름 함수 넷. 잔금은 0 아래로 내려가지 않고(`estimate_service.py:307`), 총액이 0 이하면 과입금이 아니다(`:314`) | 넷 다 본문이 달라 합치지 않는다. 글자까지 같은 셈만 모은다. 잔금 · 과입금은 `foms/core/money.py` 를 거쳐 옛 함수를 그대로 부른다. 준비물에 과입금 · 총액 0 · 글자 금액을 넣는다 |
| 반올림과 나눠 싣기 | 네이버 정산의 소수 셈(`settlement_channel` 의 금액 · 비율 함수), 제품별 나눠 싣기(`settlement_products`), CSV 의 금액 글자(`settlement_channel_export.py:360`) | 셈 함수는 본문을 그대로 옮기고 이름만 정리한다. 나머지 원이 생기는 품목과 음수(환불)를 준비물에 넣는다. P-1d-5 에서 fable 이 한 번 더 읽는다 |
| 시각과 달 경계 | 현금영수증 발행은 서버 시각(`cs/dashboard.py` 의 `datetime.datetime.now()`), 공제 발행도 서버 시각(`settlement_deduction_service.py` 의 발행 번호 · `created_at`), 공제 취소는 KST(`now_kst()`), 동기화 진행은 UTC, 내려받는 파일 이름은 KST | `foms/core/clock.py` 가 네 가지를 따로 내놓고 새 코드는 옛 코드와 같은 것을 고른다(바로잡지 않는다. 8절). 비교를 달 한가운데와 달 첫날 00:30 두 시각으로 돌린다. Railway 는 UTC 이고 이 PC 는 KST 라 서버 시각 갈래는 스테이징에서도 본다 |
| 권한에 따라 보이는 칸 | 담당자별 매출은 ADMIN · MANAGER 가 아니면 서버가 통째로 뺀다(`settlement_dashboard.py`). 네이버 탭은 권한이 없으면 마크업도 스크립트도 안 나간다. 완료 화면의 금액은 `_completion_amounts_visible`(`completion_dashboard.py:290`), CSV 는 금액 칸이 통째로 빠진다. CS 팀 MANAGER 는 정책 엔진을 통과하지만 정산은 403 이다 | 계정 열두 가지로 같은 주소를 부른다. 빼는 일은 서버에서만 한다(화면에서 감추지 않는다). `tests/security/` 둘을 새 코드로 돌린다 |
| 네이버 동기화가 옛 · 새 사이에서 겹친다 | 워커에는 스위치가 없다. 동기화 본체는 네이버 구역의 `settle_sync.py` 이고 이번에 옮기지 않는다. 겹침은 고정된 작업 이름(`foms/services/jobs/queue.py:638`)으로 막는다 | 새 코드는 넣기만 하고, 옛 코드와 같은 넣는 함수를 `foms/core/jobs.py` 를 거쳐 부른다. 작업 이름 · 기록 일곱 칸 · 세 가지 대답(넣음 · 이미 있음 · 503)을 [비교]로 고정한다. 관리자만 단계에서 옛 화면과 새 화면이 함께 눌러도 작업은 하나만 선다 |
| 관리자만 단계에서 옛 · 새가 같은 주문 문서를 번갈아 쓴다 | 공제 · 현금영수증이 `sd["settlement"]` 에 쓴다. 문서의 칸 차례가 바뀌면 브라우저의 지문이 깨진 적이 있다 | [비교]가 저장할 때마다 DB 의 모든 줄을 비교한다. 칸 이름 · 칸 차례 · 발행 번호 형식(`DED-<주문>-<밀리초>`)을 그대로 둔다. 공제는 지금처럼 잠그고 버전을 올리는 길로 쓴다 |
| CSV 형식 | 완료 CSV: 머리 글자(BOM) · 머리 줄 · AS 건 표시 · 파일 이름. 네이버 CSV: 머리 글자 · 줄 끝 · 500줄 묶음 · 계좌 가리기 · 파일 이름 규칙 · 내려받은 기록(`settlement_channel_export.py:335~`) | 내려받은 글을 바이트까지 비교한다. 501줄 준비물로 묶음 경계를 지난다. 엑셀에서 한 번 열어 한글이 깨지지 않는지 본다 |
| SQL 횟수 | 정산 목록은 주문 문서를 통째로 읽지 않고 칸만 골라 읽는다(`settlement_source.py`). SQLite 와 PostgreSQL 의 갈래가 다르다 | `queries/orders.py` 는 본문을 그대로 옮긴다. [비교]가 횟수가 늘면 실패한다. `--db pg` 로 한 번 더 돌린다. `foms/core/db.py` · `company.py` 는 DB 문장을 더하지 않는다 |
| 정산 틀 안에 옛 탭이 남는다 | 수수료 · 시공비 탭의 옛 스크립트가 틀의 DOM 표지(`data-settlement-tab` 등)를 읽고, `settlement-url-state.js` 가 맨 끝에 실려 탭 단추를 누른다 | 표지 이름 · id · 탭 차례를 그대로 둔다. 옛 스크립트가 읽는 표지를 c-14 일꾼에게 목록으로 넘긴다. c-3 에서 스크립트 차례를 먼저 확인한다 |
| 열어 둔 화면과 저장된 값 | 집중 모드 · 글자 크기를 `localStorage` 에 둔다(`dashboard.js`). 화면을 열어 둔 채 스위치가 바뀔 수 있다 | 키 이름과 값 형식을 그대로 둔다. 주소 · 응답 형식이 같으므로 옛 화면이 새 API 를 불러도 된다([비교]가 보증한다). 옛 정적 파일은 P-1f 까지 그대로 둔다. 옛 스크립트가 남은 탭에 새 화면이 들어오면 화면을 한 번 새로 연다(6-7) |
| 준비물이 지나가지 않는 갈래 | 비교 도구는 준비물이 지나간 길만 본다 | `--must-run` 이 알려 주는 돌지 않은 줄을 P-1b-7 · P-1d-1 에서 시험으로 메운다 |
| 금지 낱말 | 브랜드 이름 글자(`settlement_aggregation.py:95~100`), 설명글의 날짜와 이력(읽은 파일 거의 모두) | 낱말은 `foms/core/company.py` 로, 설명글은 옮기면서 뺀다. 응답의 키 이름은 옛 그대로 둔다(9절) |
| 다른 창이 그사이에 옛 코드를 고친다 | 계획서의 5단계(그사이 수정 반영) | 구역 파일을 고친 커밋을 날마다 `git log -- <옛 파일>` 로 보고 새 코드에도 넣는다. 옮기는 동안 그 구역의 새 기능 요청은 미룬다(승인받음) |

### 먼저 해 볼 작은 시험 셋

1. 스위치: 가장 작은 읽기 주소 하나를 새 view 로 이어, 권한 · 머리글 · 요청 앞뒤에 도는 것들이 그대로인지 본다(P-1c-2). **됐다(2026-12-24).**
2. CSS 를 Vite 로 내는 길과 스크립트가 탭 조각에서 다시 도는지(P-1c-3). **됐다(2026-12-24).** 다만 `type="module"` 은 같은 주소를 한 번만 돌려서, 화면 스크립트는 한 파일로 묶어(iife) `defer` 로 싣는다. 자세한 것은 6-7.
3. 옛 시험을 새 코드로 돌리는 장치가 시험 두세 개에서 되는지(P-1b-7 의 첫 일). **첫 주소에서 됐다(2026-12-24).** 넓게는 c-4 · c-9 에서 다시 본다.

셋 가운데 하나라도 안 되면 그 뒤 작업을 시작하지 않고 계획부터 고친다.

## 8. 옛 동작대로 옮기고 따로 보고할 것

고치지 않는다. 새 코드에도 똑같이 두고, 고칠지는 구역을 다 바꾼 뒤에 따로 정한다.

1. 현금영수증 발행이 주문 줄을 잠그지 않고 버전도 확인하지 않은 채 문서를 통째로 다시 넣는다(`foms/api/cs/dashboard.py:417~`). 같은 때에 다른 저장이 있으면 덮어쓸 수 있다(짐작). 공제는 잠그고 버전을 올린다.
2. 한 장부 안에서 시각 기준이 둘이다. 공제 발행과 현금영수증 발행은 서버 시각, 공제 취소는 KST 다(확인). 운영 서버는 UTC 라 발행 시각이 아홉 시간 이르게 적힌다(짐작).
3. `GET /api/orders/completion` 의 응답이 표준(`success` · `data` · `error`)과 다르다. `orders` · `as_visits` · `work_days` 가 맨 위에 있고 오류는 `message` 로 온다(확인 `:350~`).
4. 현금영수증 발행과 완료 API 가 모든 오류를 넓게 잡아 500 으로 돌린다. `clean_area.py` 의 넓은 except 금지(BLE001)에 걸리므로, 잡는 범위는 그대로 두고 그 줄에 까닭을 적은 예외를 단다.
5. `can_view_channel_settlement` 가 `is_accounting_or_admin` 과 같은 함수다. 하나로 둔다(동작은 같다).
6. 아래 계층이 위 계층을 부른다(`settlement_aggregation` → `foms.web.cs.completion_dashboard`, `foms/api/cs/settlement.py` → `foms.web.cs.settlement_dashboard`, 함수 안 import 둘). 새 구조에서 저절로 풀린다(동작은 같다).
7. 정산 화면의 '현금영수증 발행 대기 N건'과 '요청 · 미발행' 표시는 발행함을 누를 단추가 없어 줄지 않는다. 표시는 옛 그대로 옮기고, 이 칸을 둘지는 나중에 따로 정한다.
8. 정산 실무 탭의 '미수 잔금 합'이 이미 다 받은 주문의 잔금까지 더한다(`foms/services/settlement_rows.py` 의 `_totals`). 같은 화면의 밀린 기간 막대는 받은 주문을 뺀다. **고쳤다**(12-25 09:16 「지금 고쳐서 운영까지 (추천)」): 옛 코드와 새 코드가 함께 아직 못 받은 주문만 더한다.

## 9. 정한 것

1. 구역은 둘로 나누고(전체 21개), 정산을 먼저 바꾼다.
2. 수수료 탭은 수당 · 시공비 구역과 함께 옮긴다.
3. 응답의 키 이름 `lahom` · `LAHOM` 은 옛 그대로 둔다.
4. 스테이징에서 네이버 동기화 단추는 누르지 않는다.
5. 비교 도구는 서버를 둘 띄우므로 이 PC 에서 한 번에 하나만 돌린다.
6. 완료 화면에 단추가 없어 아무도 쓸 수 없는 기능 셋은 새 코드에서 뺀다(2026-12-24 답). ① 완료 내역 CSV 내려받기 ② 완료된 주문의 정산 내용을 옆에 펼쳐 보는 창 ③ '현금영수증 발행함' 표시. 이미 저장된 발행 기록을 읽어 정산 화면에 보여 주는 것은 그대로 옮긴다.
7. 정산 마감은 다음 달 10일쯤이다(2026-12-24 답). 전 직원이 새 정산 화면을 쓰는 날은 마감 바로 뒤로 잡고, 새 화면으로 마감을 한 번 치러 숫자를 확인한 다음에 옛 코드를 지운다. 빠르면 1월 마감 뒤에 바꾸고 2월 마감 뒤에 지운다.

알아 둘 것 두 가지.

- 완료 준비 창 · 입금 리스너 · 수수료 탭은 이번 시범에서 빠진다. 새로 쓰지 않는 것이 아니라 주인 구역 차례에 쓴다.
- 시범 구역은 다른 구역의 옛 함수 스무 개쯤을 그대로 부른다(4-3). 그 구역이 옮겨질 때 끊는다.

## 10. 사장님께 여쭐 것

1. 관리자만 먼저 새 화면을 보는 며칠 동안, 관리자 계정으로 정산 화면을 실제로 써 볼 사람이 있는지. 그동안 회계팀은 옛 화면을 본다.
