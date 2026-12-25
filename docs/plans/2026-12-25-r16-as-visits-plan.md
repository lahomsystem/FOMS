# 열여섯째 구역 계획서 — AS

바탕 문서: `docs/guides/AREA_MOVE_GUIDE.md`(지침서) · `docs/plans/2026-12-25-r4-board-search-plan.md`(넷째 구역, 절 이름을 그대로 따랐다).
이 글에서 "확인"은 저장소를 읽거나 도구를 돌려 본 것이고, "짐작"은 아직 돌려 보지 못한 것이다. '얼마나 쓰나'는 지난 30일 기록이다.
결과물: `docs/plans/areas/as-visits-boundary.tsv`(빼는 것 31줄) · `docs/plans/areas/as-visits-needs.tsv`(바탕 12줄) · `docs/plans/areas/as-visits-tasks.json`(작업 21개) · `tools/qa/moves/as-visits/R16-*.json`(표 여덟) · `docs/plans/areas/as-visits.md`(기능 목록 1,039줄).

## 0. 한눈에

1. 스위치는 둘이다. `as_board`(AS 화면을 읽는 주소 셋)와 `as_visits`(AS 를 저장하는 주소 열일곱). 폴더도 둘이다.
2. 구역 표에 잡힌 85개 파일 25,655줄 가운데 22,762줄을 옮긴다. 2,893줄(31줄의 파일)은 다른 구역 것이라 뺀다.
3. 파이썬 27개 파일 9,148줄은 표 하나로 한 번에 옮긴다. 미리 보기는 종료 0 이다(확인: 새 파일 55개, 층을 거꾸로 부르는 곳 0, 서로 물고 도는 곳 0).
4. 사람이 손볼 것은 50줄 넘는 함수 22개 2,065줄과 DB 읽기를 아래 층으로 내릴 함수 19개다. 가장 큰 것은 접수 함수 346줄과 AS 화면 함수 260줄이다.
5. 화면 스크립트 `as-dashboard.js` 는 4,037줄짜리 함수 하나가 함수 300개를 감싼 꼴이다. 288개 3,516줄은 그대로 옮기고, 닫힌 변수 16개만 손으로 푼다.
6. 저장 뒤에 돌려주는 HTML 조각 셋과 기록 창은 주문 · 시공 · 출고 · 협력사 · 실측 지도의 옛 화면이 받아 끼운다. 새 코드가 내는 HTML 은 글자 그대로 같아야 한다.
7. 작업은 21개다. 표로 옮기는 작업(m1)이 끝나면 손보는 작업 여덟이 서로 기다리지 않고 함께 돈다. 켜는 차례는 `as_board` → `as_visits`.

## 1. 구역 경계

### 넣는 것 (주소 20개)

| 스위치 | 주소 | 얼마나 쓰나 | 옛 자리 |
|---|---|---|---|
| `as_board` | `GET /erp/as` | 아주 많이 | `foms/web/cs/as_dashboard.py` |
| `as_board` | `GET /erp/as/timeline/<id>` | 자주 | 같은 파일 |
| `as_board` | `GET /erp/as/card-detail/<id>` | 드물게 | 같은 파일 |
| `as_visits` | `POST /api/orders/<id>/as/register` · `GET …/as/finish-ask` | `docs/plans/areas/as-visits.md` 에 | `foms/api/cs/as_orders.py` |
| `as_visits` | `POST …/as/schedule` · `start` · `complete` · `reopen` · `cancel` | 앞의 넷은 한 번도 안 쓰임(아래 글) | 같은 파일 |
| `as_visits` | `POST …/as/billing` · `upload-anchor` · `log` · `verdict` · `PATCH …/as/log/<줄>` · `POST …/as/log/<줄>/delete` | `verdict` 는 한 번도 안 쓰임 | 같은 파일 |
| `as_visits` | `POST …/as/schedule-link` · `POST …/sales-delivery` | `docs/plans/areas/as-visits.md` 에 | 같은 파일 |
| `as_visits` | `POST …/as/fault` · `POST …/as/close-no-visit` | `docs/plans/areas/as-visits.md` 에 | `as_fault_routes.py` · `as_close_no_visit_route.py` |

사람이 한 번도 안 부른 주소 다섯(`schedule` · `start` · `complete` · `reopen` · `verdict`)도 그대로 옮긴다. 화면 스크립트가 부르는 줄이 남아 있고(확인: `as-dashboard.js` 가 `verdict` 를, 도면 작업실 스크립트가 `start` 를 부른다) 그 몸인 전이 함수는 시공 · 출고가 빌려 쓴다.

두 주소 묶음은 옛 blueprint 가 다르다(`erp_as_page` · `erp_orders_as`). 스위치는 주소 하나하나에 달리므로, 같은 blueprint 에 붙은 기사 폰 주소 넷(시공 것)은 건드리지 않는다.

### 빼는 것

전체는 `docs/plans/areas/as-visits-boundary.tsv` 31줄에 있다. 굵은 것만 적는다.

| 무엇 | 줄 | 어디로 | 까닭 |
|---|---|---|---|
| `templates/cs/layout.html` · `cs` 폴더의 묶음 파일 셋 · `order_as_owner_view.py` | 99 | 공용 틀(21번) | 완료 · 정산 · 협력사 · 기사 화면 아홉이 함께 물려받는 틀이고, 모든 화면에 값을 실어 주는 자리가 부른다 |
| `complete.py` · `cs_complete_service.py` | 470 | 주문(20번) | 주문 단계를 완료로 넘기는 주소다. 누르는 곳은 실측 화면 단추 하나이고 AS 기록을 쓰지 않는다 |
| `as_round_images.py` · `erp-order-as-rounds.js` · `as-receive-draft.js` · `as-drift-banner.js` · 그 CSS 와 템플릿 | 850 | 주문(20번) | 주문 고치기 화면만 싣는다. AS 구역 파일은 하나도 부르지 않는다 |
| `as_map.py` | 125 | 실측 | 지도 화면만 부른다 |
| `as_warranty.py` · `audit_as_axis_drift.py` | 154 | 주문 · 관리자 | 주문 화면의 보증 표시 · 운영 점검용 손 도구 |
| `cs-wam.css` · `foms-v2-cs-hero.css` | 304 | 채널톡 · 현황판 | 이름에 cs 가 들어 잘못 잡혔다 |
| `as-kind-toggle.js` · `foms-as-camera.css` · `foms-tablet-as-compare.css` | 877 | 공용 틀(옛 자리에 둔다) | 모든 화면에 실리는 묶음에 들어 있어 스위치로 가를 수 없다 |
| `as-photo-input.js` | 14 | 시공 | 기사 화면 셋과 생산의 재제작 보고가 쓴다 |

가져오지 않고 주인에게 그대로 두는 것: 기사 폰 AS(`as_installer_*` · `as_construction_push.py`, 시공) · 도면 부탁 창 스크립트(도면) · 완료 화면의 AS 방문 줄(완료) · `as_production_done.py`(생산) · `installer_pay/as_cases.py` · `as_duty.py`(수당).

### 완료 · 생산 · 수당과의 경계

- **완료 구역**(`foms/areas/completion`)은 AS 기록을 읽기만 한다. 빌려 쓰는 이름은 다섯 가지다(확인): 내용 글 뽑기 · 나간 사람 읽기 · 상태 이름 · 방문 없이 끝남 표시 · 방문일 읽기. 지금은 옛 자리를 부르고, 옛 AS 를 지우는 창에서 `foms.areas.as_visits.service` 로 한 번에 돌린다. 완료 구역은 AS 를 쓰지 않으므로 스위치를 따로 켜도 서로 걸리지 않는다.
- **생산(17번)** 은 [AS 생산 완료]를 누르면 기록에 한 줄을 쓴다. 쓰는 함수(`append_production_log`)와 공장에 보일 글을 만드는 함수(`as_content_text`)의 주인은 AS, 부르는 자리(`as_production_done.py`)의 주인은 생산이다. 불량 표시(`/as/fault` · `as_fault`)는 AS 것이다.
- **수당 · 정산**: AS 구역은 돈을 세지 않는다. 본 시공자 칸은 AS 가 손대지 않고, AS 를 나간 사람은 AS 한 건마다 따로 적힌다(`as_assignees`). 수당 구역은 이것과 불량 표시를 읽어 센다. 그러니 "나간 사람"을 적는 모양이 바뀌면 수당 셈이 틀어진다. R16-p2 가 이 모양을 시험으로 붙들고, R16-z2 가 수당 화면에서 같은 사람 · 같은 건수인지 본다.

### 한 파일에 섞인 곳

- `as_orders.py`(2,404줄)에 주소 15개와 도우미 60개가 섞여 있다. 주소 묶음마다 파일을 나눠 `routes/` 열세 파일로 간다(3절).
- `as_dashboard_display.py`(972줄)에 목록 줄 만들기와 "유상 · 무상 글"이 함께 있다. 뒤의 것은 저장 주소도 쓰므로 `as_visits/service/billing_text.py` 로 뗀다. 이렇게 해야 `as_visits` 가 `as_board` 를 거꾸로 부르지 않는다(확인: 떼고 나면 거꾸로 부르는 곳 0).
- 기록 창 주소 둘(`timeline` · `card-detail`)은 목록의 줄 만들기를 그대로 쓴다. 그래서 `as_board` 에 둔다.

### 속도와 캐시 — 새 코드가 지켜야 할 것

- `/erp/as` 는 아주 많이 불리는 화면이다. `tools/perf/perf_budgets.json` 에 `/erp/as?view=fragment` 가 두 줄 있다(확인). 옛 코드는 줄마다 DB 를 다시 읽지 않게 사진 · 이어 둔 주문 · 실측 값을 한 번에 읽는다. 나누다가 이것을 줄마다 읽게 만들면 느려진다.
- AS 화면 자체에는 캐시가 없다(확인). 저장할 때 남의 캐시 둘(도면 작업실 목록 · 출고 추천 목록)을 비운다. 넷째 구역 4-1 과 같은 약속으로 옛 도구를 그대로 부른다.
- 큰 템플릿 다섯이 서버가 켜질 때 미리 읽힌다(`template_warm.py`). 새 템플릿 이름을 이 목록에 더한다(R16-s1).

## 2. 한 덩이냐 여럿이냐

**고른 길: 스위치 둘.** 읽는 화면(`as_board`)과 저장하는 주소(`as_visits`)를 가른다. 주소와 답의 모양을 바꾸지 않으므로 한쪽만 켜도 돈다. 저장 주소는 AS 화면 말고도 주문 고치기 · 시공 · 출고 · 협력사 · 실측 지도 화면이 부르기 때문에, 화면에 문제가 났을 때 저장까지 함께 되돌리지 않아도 되어야 한다. 거꾸로도 같다.

버린 길:
- 한 덩이 — 되돌릴 때 아주 많이 불리는 화면과 돈 · 알림이 걸린 접수가 함께 움직인다.
- 셋으로(접수만 따로) — 접수가 쓰는 도우미를 방문 · 기록 주소가 함께 쓴다. 가르면 같은 파일을 두 스위치가 나눠 갖게 된다.
- 기록 창 주소를 `as_visits` 에 — 목록의 줄 만들기를 쓰므로 `as_visits` 가 `as_board` 를 거꾸로 부르게 된다.

이름: `as_board` · `as_visits`. 이미 있는 구역 이름과 겹치지 않고, 옛 `templates/` · `static/js/` 에 `as` 로 시작하는 폴더가 없다(확인: `ls`). `clean_area.py` 는 폴더가 생기기 전에는 "없는 구역"(종료 2)이라 미리 돌려 볼 수 없었다. 보는 자리가 세 폴더(`foms/areas/` · `frontend/` · `templates/` 의 그 이름)뿐임은 도구 글을 읽어 확인했다.

## 3. 옛 파일 → 새 파일

표는 작업마다 하나씩 여덟 개이고, 여덟 개를 합친 합본을 하나 더 만든다(합본은 저장소에 두지 않았다). 여덟 개 모두, 합본도 미리 보기 종료 0 이다(확인). **옮길 때는 합본 하나를 쓴다.** 까닭은 미리 보기에서 드러났다: 한 옛 파일을 여러 표로 나눠 옮기면 뒤 표가 앞 표의 새 자리를 부르지 못하고 옛 `as_orders.py` 를 부른다(같은 파일 안에서 부르던 이름은 `keep_calling` 이 돌려 주지 않는다). 합본으로 옮기면 남는 옛 부름이 셋뿐이다(아래).

### 3-1. `as_visits` — 규칙과 저장(`service/` 27개 · `schemas/` 1개)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `as_axis_read` · `as_cycle_status` · `as_assignees` · `as_schedule_link` · `as_availability` · `as_fault` · `as_late_day` · `as_round_visit` · `as_cancel_policy` · `as_no_visit_policy` · `as_content_text` · `as_cycle_view` · `as_cycle_cancel` · `as_close_no_visit` · `as_upload_anchor` | 같은 이름에서 `as_` 를 뗀 `service/*.py` | `cancel_as_cycle` 77줄 · `promote_parked_as_attachments` 54줄 |
| `as_content_safety.py` | `service/content.py` | 기억 도구(`lru_cache`) 하나는 옛 자리에 둔다(4-3) |
| `as_log.py` 479줄 | `service/log.py`(쓰기) · `service/log_view.py`(보이기) | `build_as_timeline_view` 56줄 |
| `as_cycle_service.py` 1,049줄 | `service/cycle_rules.py` · `cycle_run.py` · `cycle_register.py` · `cycle_steps.py` | `register_as_cycle` 88줄. 예외 클래스는 옮기지 않는다 |
| `as_dashboard_display.py` 의 유상 · 무상 글 다섯 | `service/billing_text.py` | 없음 |
| `as_orders.py` 의 정책 이름 8 · 요청 지문 2 · 저장 뒤 일 4 · 비용 9 · 기록 글 5 | `schemas/policies.py` · `service/receipts.py` · `save.py` · `billing.py` · `log_edit.py` | 없음 |

### 3-2. `as_visits` — 주소(`routes/` 13개)

| 옛 것 | 새 파일 | 손볼 것 |
|---|---|---|
| 주문 찾기 · 오류 답 · 요청 열쇠 · 주문 문서 고치기 · 사진 묶기 | `routes/answers.py` | 요청 머리글을 읽는 함수가 섞여 있어 `routes/` 에 둔다 |
| 접수(`register_as_from_payload` 와 도우미 셋) | `routes/register_run.py` | **346줄**을 값 읽기 · 권한 · 앞 건 닫기 · 주문 문서 적기 · 도면 차수 · 알릴 사람 · 답 만들기로 나눈다 |
| 접수 주소 둘과 시공방 알림 붙이기 | `routes/register.py` | `api_as_register` 52줄 |
| 방문일 · 출발 · 완료 · 다시 열기 · 취소 | `routes/visit.py` | `api_as_cancel` 54줄 |
| 비용 주소 · 조각 그리기 넷 | `routes/billing.py` · `routes/pieces.py` | `api_as_billing` 55줄 |
| 기록 쓰기 · 고치기 · 지우기 · 해결 여부 · 사진 묶을 자리 | `routes/log.py` | `api_as_verdict` 66 · `api_as_log_patch` 55 · `api_as_log_delete` 73줄 |
| `as_fault_routes.py` · `as_close_no_visit_route.py` | `routes/fault.py` · `routes/close_no_visit.py` | `api_as_fault` 53줄 |
| 일정 연결(도우미 14 · 주소 1) | `routes/schedule_link_plan.py` · `schedule_link.py` | `api_as_schedule_link` 59줄 |
| 영업 택배(도우미 13 · 주소 1) | `routes/sales_delivery_plan.py` · `sales_delivery.py` | `_apply_sales_delivery` 68 · `api_as_sales_delivery` 64줄 |

주소 함수 가운데 DB 를 바로 읽는 것이 열 개쯤 있다(판정표의 "DB 층으로"). 손보는 작업이 읽는 부분을 `queries/` 로 내린다. 도우미 여럿이 오류 답(`jsonify`)을 돌려주는 꼴이라 지금은 `routes/` 에 두었다. 값과 오류를 갈라 `service/` 로 내리는 것은 손보는 작업의 몫이다.

### 3-3. `as_board` — 서버(`queries/` 5 · `schemas/` 1 · `service/` 6 · `routes/` 2)

| 옛 파일 | 새 파일 | 손볼 것 |
|---|---|---|
| `as_dashboard_helpers.py` · `as_dashboard_read_model.py` · `as_dashboard_filters.py` | `queries/expr.py` · `queries/tabs.py` · `schemas/filters.py` | `build_as_tab_count_context` 65줄 |
| `as_dashboard_display.py` 900줄 | `queries/photos.py` · `queries/linked_orders.py` · `service/link_drift.py` · `sales_delivery_view.py` · `dates.py` · `rows.py` | `apply_as_dashboard_row_display_fields` **139줄** 과 50줄 남짓 셋 |
| `as_round_chart.py` 659줄 | `service/round_parts.py` · `service/round_chart.py` | `build_as_round_chart_view` **170줄** · `_build_rounds` 54줄 |
| `as_dashboard.py` 498줄 | `queries/attachments.py` · `routes/panels.py` · `routes/page.py` | `erp_as_dashboard` **260줄** 을 주소 값 읽기 · 기사 폰 갈래 · 지도 넘김 · 바탕 조회 · 검색 갈래 셋 · 비용 거르기 · 탭 건수 · 줄 세우기 · 쪽 나누기 · 줄 만들기 · 그리기로 나눈다 |

서버를 먼저 옮기고 화면은 나중에 옮긴다(넷째 구역과 같은 길). 새 서버가 **옛 템플릿을 그대로** 그리므로 HTML 을 글자 그대로 견줄 수 있다.

### 3-4. `as_board` — 화면

| 옛 것 | 새 것 | 손볼 것 |
|---|---|---|
| `as-dashboard.js` 4,052줄 | `frontend/as_board/*.ts` 열일곱(상태 · 설정 · 목록 싣기 · 날짜 칸 · 시공자 고르기 · 기록 창 · 카드 뒤늦게 싣기 · 사진 · 주변 일정 · 빠른 추가 · 비용 · 일정 연결 · PC 표 · 영업 택배 배정 · 검색 · 응답 반영 · 비용 결정) | 감싼 함수 풀기와 닫힌 변수 16개. 큰 함수 다섯(영업 택배 배정 345줄 등). `window.` 83군데 |
| 작은 스크립트 아홉 1,589줄 | `frontend/as_board/` 아홉 | 손볼 함수 열둘(가장 큰 것 65줄) |
| `as_dashboard_body.html` 802줄 · `as-dashboard-body.css` 2,362줄 | `templates/as_board/` 다섯 · `frontend/as_board/css/` 다섯 | `style=` 아홉 군데 · `!important` 22개 |
| 휴대폰 카드 템플릿 다섯 707줄 · `foms-as-mobile-card.css` 1,507줄 | `templates/as_board/phone_*.html` 여섯 · CSS 넷 | `!important` 12개 |
| 기록 창 · 조각 · 매크로 · 태블릿 견주기 템플릿 아홉 1,168줄 · CSS 넷 1,361줄 | `templates/as_visits/` 다섯(조각 셋 · 매크로 둘) · `templates/as_board/` 여섯 · CSS 다섯 | 458줄 매크로 파일과 370줄 기록 창을 둘씩으로 |

조각 템플릿 셋과 매크로는 저장 주소가 그려 돌려주는 것이라 `templates/as_visits/` 에 둔다. 화면 스크립트는 모두 `frontend/as_board/` 에 둔다(`as_visits` 에는 화면이 없다).

### 미리 보기에서 도구가 짚은 것 (확인)

- 함수 안의 import 23군데를 도구가 위로 올린다. 올린 뒤에도 서로 물고 도는 곳은 없다.
- 옮긴 뒤에도 옛 자리를 부르는 것 셋: 예외 클래스 `ASCycleError`(일부러 둔다, 7절) · 기억 도구 하나(4-3) · `as_orders.py` 의 `logger`(여섯 파일 — 새 파일마다 한 줄씩 손으로 적는다).
- 새 구역이 부를 수 없는 옛 위 층을 부르는 줄이 남는다: `get_user_by_id`(일곱 파일) · 시공방 알림 둘 · 주문의 초안 마무리 하나 · 기사 폰 갈래 하나. 바탕이 길을 내야 한다(4-3).
- 옛 자리를 글자로 적은 시험이 15군데(다섯 파일)다. R16-p2 가 표를 거치게 바꾼다.
- 모듈에 담아 둔 값 27개는 모두 고치지 않는 상수다(이름표 · 낱말 표). 두 벌이 되어도 어긋나지 않는다(짐작: 이름만 보고 판단했다. R16-m1 이 하나씩 본다).
- `logger` 이름이 자리 따라 바뀌는 파일 셋. 기록을 이름으로 거르는 곳이 있는지는 확인하지 못했다.

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

### 4-1. 옮기지 않고 옛 자리에서 부르는 것

- **남의 구역 것**(확인): 주문의 문서 고치기 · 단계 넘기기 · 영업 택배 연결, 출고의 추천 일정 넣기 · 빼기와 시공자 표, 도면의 AS 도면 차수와 알림, 시공의 시공방 알림 · 되돌리기 · 기사 배정 알림, 현황판 캐시 비우기, 생산의 재제작 상태, 파일의 작은 그림 주소. 모두 옛 자리에서 그대로 부른다. 주인 구역이 새 코드를 내면 부르는 자리는 도구가 한 번에 돌린다.
- **공용 도구**: 권한 · 날짜 · 조각 답 머리글 · 잠금 기다림 한도 · 협력사 거르기. 새 구역이 옛 `foms.services.*` 를 부르는 것은 전례가 많다.
- **파일 주소**: `build_file_view_url` 은 `foms.core.files:file_view_url` 과 몸이 같다(확인). 표의 `keep_calling` 이 이미 돌린다.
- **예외 클래스 `ASCycleError`**: 옮기지 않는다. 두 벌이 되면, 새 주소가 부른 출고 · 시공의 옛 코드가 던진 옛 예외를 새 코드가 잡지 못해 "저장할 수 없습니다" 대신 서버 오류가 난다.

### 4-2. 다른 구역이 빌려 쓰는 것과 처리

| 빌려주는 이름 | 빌려 쓰는 곳 | 지울 때 |
|---|---|---|
| 내용 글 뽑기(`as_content_html_to_text`) | 아홉 구역 | `foms.areas.as_visits.service` 로 한 번에 돌린다 |
| AS 한 건의 상수 · 읽기 · 전이 함수 | 도면 · 시공 · 주문 · 채널톡 · 출고 · 협력사 | 위와 같다. 예외 클래스도 이때 함께 옮긴다 |
| 기록에 한 줄 쓰기(`append_*` 다섯) | 도면 · 생산 · 시공 · 주문 · 출고 | 위와 같다. 쓰는 자리 목록 시험을 함께 고친다 |
| 일정 연결 읽기 · 쓰기 · 지우기 | 출고 · 완료 | 위와 같다 |
| 목록용 DB 식 · 유상 무상 글 · 일정 어긋남 띠 | 시공 · 실측 · 주문 · 정산 · 현황판 | `foms.areas.as_board.service` · `as_visits.service` 로 |
| 템플릿 거름 이름 셋 · 모든 화면에 싣는 주인 표시 | 공용 틀 | 공용 틀이 부르는 자리만 돌린다 |
| 전역 화면 이름(접수 전 확인 창 · AS방 보내기 확인 · 접수 임시 저장 · 사진 고르기) | 주문 · 시공 · 생산의 옛 화면 | 옛 스크립트를 지우지 않는다. 그 구역이 새 화면을 낼 때 바탕의 길로 바꾼다 |

스위치를 켜도 옛 파일은 지우지 않는다. 빌려 쓰는 구역이 모두 옮겨 간 뒤 지우는 창에서 지운다.

### 4-3. 바탕에 더할 것 (`docs/plans/areas/as-visits-needs.tsv` 12줄)

1. `foms.core.auth:get_user_by_id` — 일곱 파일이 쓴다.
2. **옛 위 층에 사는 남의 함수를 빌려 부르는 길.** 새 구역은 `foms.api` · `foms.web` 을 부르면 걸린다. AS 는 넷이 걸린다: 시공방 알림 둘 · 주문의 초안 마무리 · 기사 폰 갈래. 주인 구역이 `service` 로 내려 주거나, 규칙에 "아직 옛 자리에 있는 남의 것" 예외 표가 있어야 한다. 이것이 없으면 접수 작업(w1)과 화면 주소 작업(b3)은 `clean_area.py` 종료 0 을 못 낸다.
3. 크기 한도가 있는 기억 도구(`lru_cache` 를 대신할 것). 생길 때까지 옛 자리에서 부른다.
4. 구역 사이에 화면 조각을 내놓는 길. AS 가 만든 창 넷을 주문 · 시공 화면이 띄우고, 도면이 만든 창을 AS 화면이 띄우며, 출고의 태블릿 창이 AS 기록 창이 이미 묶였는지 읽는다. 지금은 모두 `window.` 전역인데 새 규칙은 전역도, 남의 구역 import 도 막는다.
5. 알림 띠 · 사유 묻는 창 · 사진 크게 보기 · 올리기 진행 · 화면 배율 · 지도에서 일정 고르기를 `frontend/shell` 에서 import 하는 길(지금 있는 `shared-scripts.ts` 가 해 주는지는 확인하지 못했다).
6. 잠금 기다림 한도 · 조각 답 머리글 · 캐시 비우기 · 미리 데우는 목록은 옛 자리 그대로 부르면 된다(넷째 구역과 같은 약속인지만 총괄이 확인).

## 5. 준비물과 장면

지금 있는 준비물 셋이 쓸 만하다(확인: 머리말만 읽었다). `as_finish.py`(접수 전 확인 창), `as_owners.py`(AS 를 두 번 받은 주문), `completion_as.py`(완료 화면의 AS). 셋 다 저장 주소를 거쳐 자료를 만들고 `--egress-log` 로 바깥에 나갈 것을 파일에만 적는다. R16-p1 은 모자란 것만 `tools/qa/fixtures/as_board.py` · `as_visits.py` 에 더한다. 실제 고객 · 직원 이름은 쓰지 않는다.

갈래마다 장면이 하나는 있어야 한다.

- **목록**: 탭마다 · 미완료 묶음마다 · 거르는 값(담당 · 날짜 · 유상 무상 · 영업 택배) · 검색 갈래 셋 · 쪽 넘기기 · PC 표 / 휴대폰 카드 / 조각 / 뒤늦게 싣는 표 · 기사가 열었을 때 · 협력사 · 프리랜서가 열었을 때 · 읽기만 하는 사람.
- **기록 창**: AS 를 한 번 · 두 번 받은 주문 · 방문 없이 끝난 건 · 취소한 건 · 옛 꼴 기록만 있는 주문 · 사진이 붙은 줄 · `readonly=1`.
- **접수**: 시공이 끝난 주문 · 안 끝난 주문("시공 완료로 처리할까요") · 두 번째 접수 · 협력사가 접수 · 사진을 먼저 올린 접수 · 도면 부탁을 함께 · 유상으로 · 같은 요청 두 번 · 남이 저장 중일 때.
- **방문 흐름**: 방문일 잡기 → 출발 → 완료 → 다시 열기 · 접수 취소(일정을 이어 둔 것 포함) · 방문 없이 종료 · 불량 표시 켜고 끄기.
- **기록**: 쓰기 · 남의 글 고치기(권한 있음 · 없음) · 지우기(사진 포함) · 해결 · 미해결 · 너무 긴 글.
- **일정 연결 · 영업 택배**: 잇기 · 바꿔 잇기 · 연결만 풀기 · 다 풀기 · 볼 권한이 없는 주문에 잇기 · 영업 택배 갈래마다.

## 6. 작업 목록 (모두 21개)

줄임말: **[앱]** `python -c "import app; print(\"APP_OK\")"` · **[깨끗]** `python -X utf8 tools/qa/clean_area.py <구역>` 종료 0 · **[옮김]** `same_code.py` / `same_script.mjs` 에서 "다름"이 손본 것뿐 · **[시험]** `FOMS_NEW_AREAS=<구역> python -X utf8 tools/qa/area_tests.py <구역>` 초록 · **[틀림]** 갈래 하나를 일부러 빼면 잡힌다 · **[빌드]** `npm run build` 종료 0 · **[비교]** `compare_area.py` 다른 것 0 · **[화면]** `side_by_side.py` 다른 점 0 · **[속도]** 옛 · 새를 번갈아 서른 번, 가운데 값 10% · 느린 쪽 15% 안. 자세한 기준과 조심할 것은 `docs/plans/areas/as-visits-tasks.json` 에 있다.

| 번호 | 할 일 | 만드는 · 고치는 파일 | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| R16-a1 | 경계를 도구에, 표와 기능 목록을 저장소에 | `tools/qa/areas.py` · `tools/qa/moves/as-visits/R16-*` · `docs/plans/areas/as.md` | `areas.py --list` 가 1절과 같다 · 합본 표 미리 보기 종료 0 | — | fixer(Sonnet) medium |
| R16-p1 | 준비물 · 주소 목록 · 견주기 표 둘 | `tools/qa/fixtures/as_board.py` · `as_visits.py` · `tools/qa/urls/` 넷 · `tools/qa/profiles/` 둘 | 옛 대 옛 [비교] 0 · 5절 갈래마다 장면 | a1 | fixer(Opus) high |
| R16-p2 | 시험 표 둘 · 시험 목록 둘 · 저장 값 모양 고정 | `tests/support/as_*_paths.py` · `tools/qa/test_lists/` 둘 · `tests/areas/as_visits/test_saved_shape.py` | 옛 코드에서 [시험] 초록 · 값 하나를 바꾸면 빨개진다 | a1 | fixer(Opus) high |
| R16-c0 | 빈 틀 둘 · 스위치 두 줄 | `foms/areas/as_*/` · `new_areas.py` · `vite.config.mjs` | [앱] · [빌드] · 스위치 시험 초록 | a1 · 바탕 | fixer(Sonnet) medium |
| R16-m1 | 파이썬 9,148줄을 합본 표로 옮긴다 | 새 파일 55개 · 허용 목록 · 쓰는 자리 목록 시험 | [옮김] 다름 0 · [앱] · 두 목록 시험 초록 · 옛 대 새 [비교] 0 | c0 · p2 | fixer(Sonnet) medium |
| R16-v1 | 규칙과 기록 글 손보기 | `as_visits/service/` 14개 | [깨끗] · [옮김] · [시험] | m1 · p1 | fixer(Sonnet) medium |
| R16-v2 | 전이와 저장 손보기 | `as_visits/service/` 11개 · `schemas/` 1 · `routes/answers.py` | 위 + 옛 · 새가 서로 적은 주문을 읽는다 | m1 · p1 | fixer(Opus) high |
| R16-w1 | 접수(346줄 나누기) | `routes/register_run.py` · `register.py` | 위 + [틀림] · 바깥 발송 기록이 옛 것과 같다 | m1 · p1 | fixer(Opus) xhigh |
| R16-w2 | 방문 · 취소 · 비용 · 기록 · 불량 · 방문 없이 종료 | `routes/` 여섯 · `service/billing.py` · `log_edit.py` | 위 + 조각 HTML 글자 그대로 | m1 · p1 | fixer(Opus) high |
| R16-w3 | 일정 연결 · 영업 택배 | `routes/` 넷 | [깨끗] · [옮김] · [시험] · 갈래마다 장면 | m1 · p1 | fixer(Opus) high |
| R16-b1 | 목록 조회와 한 줄 만들기 | `as_board/queries/` 넷 · `schemas/` 1 · `service/` 넷 | 위 + `/erp/as` HTML 글자 그대로 · [속도] | m1 · p1 | fixer(Opus) high |
| R16-b2 | 기록 창 셈(170줄 나누기) | `as_board/service/round_*.py` | 위 + `/erp/as/timeline` HTML 글자 그대로 | m1 · p1 | fixer(Opus) high |
| R16-b3 | AS 화면 주소(260줄 나누기) | `as_board/routes/` 둘 · `queries/attachments.py` | 위 + [틀림] · [속도] | m1 · p1 | fixer(Opus) xhigh |
| R16-f1 | `as-dashboard.js` 를 도구로 옮긴다 | `frontend/as_board/` 열셋 | [옮김] · [빌드] · [화면] | c0 · p2 | fixer(Opus) xhigh |
| R16-f3 | 큰 함수 다섯 나누기 | `frontend/as_board/` 넷 | [깨끗] · 눌러 보는 장면에서 같은 주소 · 같은 값 | f1 | fixer(Opus) high |
| R16-f2 | 작은 스크립트 아홉 | `frontend/as_board/` 아홉 | [옮김] · [빌드] · [깨끗] | c0 · p2 | fixer(Sonnet) high |
| R16-s1 | PC 표와 공통 틀 화면 | `templates/as_board/` 다섯 · CSS 다섯 | [깨끗] · [화면] · `!important` 0 | b3 · f1 · f2 · f3 | fixer(Opus) high |
| R16-s2 | 휴대폰 카드 화면 | `templates/as_board/phone_*` 여섯 · CSS 넷 | [깨끗] · [화면](진짜 휴대폰 크기와 UA) | b3 · f1 · f2 | fixer(Opus) high |
| R16-s3 | 기록 창 · 조각 · 태블릿 견주기 화면 | `templates/as_visits/` 다섯 · `templates/as_board/` 여섯 · CSS 다섯 | [깨끗] · [화면] · 조각 HTML 글자 그대로 | b2 · b3 · w2 · f1 · f2 | fixer(Opus) high |
| R16-z1 | `as_board` 전체 견주기 | 고치지 않는다(보고만) | 여섯 가지 다른 것 0 · `feature_match.py` 종료 0 · [속도] 표 | b · f · s 전부 | reviewer(Opus) high |
| R16-z2 | `as_visits` 전체 견주기 | 고치지 않는다(보고만) | 저장 17개의 답 · 문서 · 대기열 · 발송 기록이 같다 · 스위치를 오가며 이어 쓰기 | v · w 전부 · s3 | reviewer(Opus) high |

한 화면은 한 일꾼이 맡는다: PC 화면은 s1, 휴대폰 화면은 s2, 기록 창은 s3. 스크립트(f1 · f2)는 도구가 글자 그대로 옮기는 일이라 화면 일꾼과 따로 두었다.

### 차례

1. R16-a1 → R16-p1 · R16-p2 · R16-c0 을 함께. c0 은 바탕이 deploy 에 오른 뒤에.
2. R16-m1(표로 옮기기)과 R16-f1 · R16-f2 를 함께.
3. 손보는 작업 여덟(v1 · v2 · w1 · w2 · w3 · b1 · b2 · b3)을 함께. 서로 다른 파일이라 기다리지 않는다. 다만 함께 쓰는 도우미(`routes/answers.py` · `service/save.py` · `receipts.py`)의 이름과 인자는 바꾸지 않는다.
4. R16-f3 → 화면 작업 셋(s1 · s2 · s3)을 함께.
5. R16-z1 → `as_board` 를 올리고 켠다. R16-z2 → `as_visits` 를 올리고 켠다.

### 운영을 새 코드로 바꾸는 차례와 되돌리는 법

- **켜는 차례**: `as_board` 먼저(저장이 없다). 스테이징에서 `all` → 운영에서 `admin`(관리자만) 하루 → `all`. 그다음 `as_visits` 를 같은 차례로. 01:30~02:30 · 05:31 · 07:30 은 피한다.
- `feature_match.py` 가 종료 0 이 되기 전에는 운영에서 켜지 않는다.
- **되돌리는 법**: 스위치를 `old` 로(3초 안에 옛 코드가 답한다) → 안 되면 Railway Rollback → 그래도 안 되면 커밋 되돌리기. 스위치가 둘이라 문제가 난 쪽만 되돌린다.
- 워커와 밤 작업에서 도는 AS 코드는 없다(확인: 워커 폴더가 AS 모듈을 import 하지 않는다). 손 도구 셋(`tools/ops/` 의 일정 연결 채우기 등)은 옛 자리를 부르므로 그대로 돈다.

## 7. 위험한 곳과 막는 방법

| 위험 | 막는 방법 |
|---|---|
| **다른 창이 옛 AS 파일을 자주 고친다.** 12월 10일 뒤로 54번, 20일 뒤로 32번이다(`as_orders.py` 19번 · `as_dashboard_body.html` 10번 · `as_cycle_service.py` 10번). 새 코드가 뒤처지면 두 벌이 서로 다른 모양으로 저장한다 | 올리기 직전과 켜기 직전에 `same_code.py` 를 다시 돌린다. 그대로 옮긴 함수는 표를 다시 돌려 덮어쓰고, 손으로 나눈 함수는 바뀐 줄만 다시 맞춘다. 옮기는 이틀쯤은 급하지 않은 AS 수정을 미룬다(10절) |
| **346줄 접수 함수와 260줄 화면 함수를 나누다 갈래를 빠뜨린다** | 서버 먼저 · 옛 템플릿 그대로 · HTML 글자 그대로 견준다. 5절 갈래마다 장면을 두고 [틀림]으로 견주기가 잡는지 본다. 이 둘만 xhigh 로 맡긴다 |
| **옛 코드와 새 코드가 같은 주문 문서를 번갈아 쓴다**(저장) | 8절 목록을 R16-p2 가 시험으로 붙든다. R16-z2 가 스위치를 오가며 접수 → 방문 → 완료 → 취소를 이어 한다. 예외 클래스는 한 벌만 둔다 |
| **접수하면 바깥으로 나간다**(시공방 채널톡 · 기사 배정 알림 · AS 도면 알림) | 로컬 준비물 서버에서만 돌리고 `--egress-log` 파일로 건수와 차례를 견준다. 스테이징 채널톡 방은 진짜 방이라 [AS방 보내기]를 누르지 않는다. 운영에서 `admin` 으로 켠 날은 가상 주문으로만 접수해 본다 |
| **돈**: 유상 · 무상과 금액을 주문 문서에 적고, 수당이 "AS 나간 사람"과 불량 표시를 읽는다 | 비용 주소의 장면(무상 → 유상 · 금액 고치기 · 앞 건이 닫힌 뒤)을 두고, R16-z2 가 수당 화면에서 같은 사람 · 같은 건수인지 본다 |
| **조각 HTML 을 다섯 구역의 옛 화면이 받아 끼운다** | 조각의 HTML 과 CSS 이름을 한 글자도 바꾸지 않는다. CSS 파일만 새 자리로 옮기고 옛 CSS 는 지우지 않는다 |
| **속도**: 아주 많이 불리는 화면 | [속도]를 b1 · b3 · z1 에서 잰다. 줄마다 DB 를 읽게 만들지 않는다 |
| **권한**: 협력사 · 프리랜서 · 기사는 제 주문만 본다. 이어 둔 주문의 값이 권한 없는 사람에게 새면 안 된다 | 사람 종류마다 장면을 두고 HTML 에 남의 주문 값이 없는지 견준다 |
| 4,037줄 함수 하나를 푸는 일 | 도구로 글자 그대로 옮기고 닫힌 변수 16개만 손으로. 눌러 보는 장면에서 옛 · 새가 같은 주소를 같은 값으로 부르는지 본다 |
| 시험 113개 39,159줄이 옛 자리를 안다 | R16-p2 를 먼저. 표 한 곳만 바꾸면 새 코드로 도는 꼴로 만든다. 시험을 지우지 않는다 |

### 다른 창과 부딪힐 파일

| 파일 | 누가 고치나 | 어떻게 |
|---|---|---|
| `tools/qa/areas.py` · `foms/platform/new_areas.py` · `vite.config.mjs` | 모든 구역의 a1 · c0 | 총괄이 모아 한 번에 넣는다 |
| `docs/harness/foms_order_mutation_writer_allowlist.json` · `tests/domains/test_rev_99.py` | 주문 문서를 쓰는 구역 전부 | 줄을 더하기만 한다. 올리는 차례는 총괄이 정한다 |
| `tests/domains/test_as_timeline_contract.py`(기록 쓰는 자리 목록) | AS(m1) · 생산 · 시공 · 출고 · 도면 | 새 파일이 `append_*` 를 부르면 이 시험이 빨개진다. 옮기는 커밋에서 목록에 더한다 |
| `foms/services/common/template_warm.py` | 화면을 옮기는 구역 전부 | 줄을 더하기만 한다 |
| 옛 AS 파일 27개 | 급한 수정을 하는 다른 창 | 위 첫 줄대로 |

### 먼저 해 볼 작은 시험 셋

1. **합본 표를 진짜로 옮겨 보고 `clean_area.py` 를 돌린다**(R16-m1 의 첫 한 시간). 걸리는 것이 3절의 손볼 것과 4-3 의 바탕 넷뿐인지 본다. 더 걸리면 작업 크기를 다시 잡는다.
2. **조각 하나를 옛 · 새로 그려 글자를 견준다.** `/erp/as/timeline/<id>` 한 장면으로 견주기 표가 서는지 본다.
3. **옛 코드로 접수한 주문을 새 코드로 취소해 본다.** 예외 클래스 한 벌 · 요청 지문 · 저장 모양이 맞는지 가장 빨리 드러난다.

## 8. 옛 동작대로 옮기고 따로 보고할 것

되돌렸을 때 옛 코드도 읽을 수 있어야 하는 것(바꾸지 않는다):

- 주문 문서 안의 **기록 한 줄**(종류 · 번호 · 건 번호 · 회차 · 숨긴 까닭)과 **AS 한 건**(건 목록 · 전이 기록 · 닫을 때 굳힌 비용).
- 문서 안의 칸 이름: 나간 사람 · 접수한 사람 이름 · 불량 표시 · 방문 없이 끝남 · 접수 전 값 · 영업 택배 칸 · 취소한 건 · 일정 연결 자리 · 먼저 올린 사진 표시 · 옛 꼴을 이은 건의 표시.
- **정책 이름 16개**(주소 여덟 + 전이 여덟)와 불량 정책 이름. 같은 요청을 두 번 받지 않으려고 적어 두는 영수증의 열쇠다. 요청 지문을 만드는 계산도 그대로다.
- 사건 이름(접수 취소)과 감사 기록의 글.
- 대기열에 넣는 일(AS 도면 알림 · 알림 보내기 · 뒤처리)은 모두 남의 구역 함수라 길이 바뀌지 않는다. AS 구역이 문자열로 적어 둔 함수 길은 없다(확인).
- 캐시 이름은 옛 도구를 그대로 불러 그대로다.

옛 동작 그대로 옮기되 보고만 할 것(고치지 않는다):

- 사람이 30일 동안 한 번도 안 부른 주소 다섯이 있다. 화면 스크립트에 부르는 줄은 남아 있다.
- 도우미 여럿이 값 대신 오류 답을 돌려준다. 층을 가르려면 서명을 바꿔야 해서, 서명은 그대로 두고 `routes/` 에 두었다.
- `as_content_safety` 의 기억 도구는 프로세스마다 따로 기억한다. 값이 바뀌지 않는 계산이라 문제는 없다.
- 견주기 표를 만들며 찾은 옛 결함(옛 코드와 새 코드가 똑같다. 견주기 표의 기대 번호도 지금 답 그대로다):
  - 남이 저장 중인 주문에 AS 를 접수하면 "잠시 뒤 다시"(503)가 아니라 500 이 난다. 사진 붙일 자리 만들기는 503 으로 답한다.
  - 기록 쓰기와 영업 택배 전달을 같은 요청 열쇠로 두 번 보내면 저장은 한 번이지만 두 번째 답이 500 이다. 해결 · 미해결 판정도 같은 꼴이라 같을 수 있다(돌려 보지 않았다).
  - 지운 기록을 고쳐도 200 으로 답한다.
- 화면 스크립트를 옮기며 찾은 옛 결함: 탭을 한 번 옮긴 뒤에는 방문 가능시간을 저장했다는 알림이 보이지 않았다(처음 연 화면의 띠에 적어서). 새 코드는 지금 화면의 띠에 띄운다.

## 9. 정한 것 (까닭과 함께. 총괄이 뒤집을 수 있다)

1. **스위치 둘, 폴더 둘.** 읽는 화면과 저장 주소는 부르는 화면이 다르다. 따로 되돌릴 수 있어야 한다.
2. **표는 합본 하나로 옮긴다.** 나눠 옮기면 뒤 표가 앞 표의 새 자리를 못 부른다(미리 보기로 확인). 그 대신 손보는 작업 여덟이 기다리지 않고 함께 돈다.
3. **규칙 모듈은 모두 `as_visits/service/` 에.** 다른 구역은 남의 `service` 만 부를 수 있다. 완료 · 수당 · 생산이 읽는 이름이 `schemas/` 에 있으면 못 부른다.
4. **서버 먼저, 화면 나중.** 새 서버가 옛 템플릿을 그리면 HTML 을 글자 그대로 견줄 수 있다.
5. **예외 클래스와 기억 도구는 옮기지 않는다.** 두 벌이 되면 안 되는 것이다.
6. **`cs/complete` 는 주문으로 뺀다.** AS 기록을 쓰지 않고 주문 단계만 넘긴다.
7. **기사 폰 AS 는 시공에 둔다.** 같은 blueprint 지만 스위치는 주소 단위다.
8. **조각의 CSS 이름은 바꾸지 않는다.** 다섯 구역의 옛 화면이 그 이름으로 그린다.

도구가 못 하는 것(총괄께 알림): ① 한 옛 파일을 여러 표로 나눠 옮기면 같은 파일 안에서 부르던 이름을 새 자리로 돌려 주지 않는다. ② `logger` 처럼 여러 새 파일이 한 줄씩 나눠 가져야 하는 이름은 손으로 적어야 한다. ③ `clean_area.py` 는 폴더가 생기기 전에는 돌릴 수 없다. ④ 템플릿과 CSS 가 "글자 그대로 옮겨졌는지" 증명하는 도구가 없다(그린 HTML 과 화면 사진으로 갈음한다). ⑤ 구역 사이에 화면 조각을 나누는 길이 없다(4-3 의 4번).

## 10. 사장님께 여쭐 것

**정해진 것(2026-12-25).** AS 일정 추천 창은 남긴다. 거의 안 쓰였지만 빼지 않기로 하셨으니 그대로 옮긴다.

하나뿐이다. **옮기는 이틀쯤 동안 급하지 않은 AS 수정을 잠시 미뤄도 되는지.** 요즘 AS 파일은 하루 서너 번씩 고쳐진다. 미루면 옛 코드와 새 코드가 어긋날 틈이 줄고, 안 미루면 고칠 때마다 표를 다시 돌리고 손본 함수를 다시 맞춘다(되기는 한다). 급한 수정은 어느 쪽이든 바로 한다. 권하는 쪽은 "이틀만 미룬다"다.
