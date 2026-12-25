# 7번 구역 '시공' 옮기기 계획 (2026-12-25)

기준은 사장님 말씀이다: "프로그램 전체를 완전한 클린코드로 복제(모든 기능, 동작 100% 확보) 후 운영 교체", "운영 서비스가 멈추면 안돼". 방금 정하신 것 둘도 그대로 따른다: 이미 깨끗한 코드는 그대로 옮기고 엉킨 곳만 새로 쓴다. 다른 창의 새 기능은 멈추지 않고, 옛 코드가 바뀌면 새 코드도 함께 고쳐야 통과하는 자동 검사를 붙인다.
"확인"은 저장소에서 직접 본 것이고 "짐작"은 보지 못하고 미루어 적은 것이다. 함께 볼 파일: `docs/plans/areas/construction.md`(기능 목록) · `docs/plans/areas/construction-boundary.tsv` · `docs/plans/areas/construction-needs.tsv` · `docs/plans/areas/construction-tasks.json` · `tools/qa/moves/construction/`.

## 0. 한눈에

- **덩이 셋, 스위치 셋.** `construction_home`(시공 화면 — 읽기, 주소 1) · `construction_work`(시공 처리 — 저장, 주소 7) · `as_installer`(AS 기사 방문, 주소 6). 어림으로 받은 이름 `construction` 은 옛 폴더 `templates/construction/` · `static/js/construction/` 과 겹쳐 쓰지 못한다(확인).
- **옮길 양.** 파이썬 옛 파일 28개 6,445줄 + 화면 파일 10,589줄(템플릿 22개 2,387 · 스크립트 12개 4,100 · CSS 6개 4,102) = 17,034줄. 손볼 것은 3,759줄쯤(22%)이고 나머지 78%는 도구가 옮긴 그대로 둔다. 파이썬 손볼 것 2,146줄은 함수 줄 수를 더한 것이고(어림), 화면 손볼 것 1,613줄은 짐작이다.
- **옮길 표.** 작업 표 일곱(`tools/qa/moves/construction/R7-h1 · h2 · h3 · w1 · w2 · w3 · s1.json`)과 덩이 표 둘(`R7-home.json` = h1+h2+h3, `R7-work.json` = w1+w2+w3)의 미리 보기가 모두 종료 0 이다(확인). 새 파이썬 파일 42개, 가장 큰 것이 447줄, 층을 거꾸로 부르는 곳 0.
- **작업 20개.** 준비 5(a1 · p1 · p2 · p3 · c0) · 서버 7(h1~h3 · w1~w3 · s1) · 화면 5(f1~f5, 한 화면에 한 일꾼) · 전체 견주기 3(z1~z3).
- **총괄이 짚어 준 세 가지.**
  - 완료 전 확인 창 · 사진 올리기는 R7-f5 한 일꾼이 통째로 맡는다. 화면 글은 옛 글 그대로 옮긴다.
  - **끊김 안내 글이 받은 글과 다르다(확인).** "연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요."는 생산 화면 스크립트와 `static/js/foms/tablet-domain-sheets.js` 에만 있고 시공 스크립트에는 없다. 시공 화면의 지금 글은 완료 확인 창 "네트워크 오류가 발생했습니다." · AS 끝내기와 취소와 AS 기사 화면 "인터넷 연결을 확인해 주세요." 이다. 옮길 때는 지금 글 그대로 둔다. 한 가지로 맞출지는 10절에서 여쭌다.
  - 시공자 배정은 출고(15) 것이고 시공은 읽기만 한다. 돈과 알림으로 이어지는 자리는 7절 위험 1 · 2 · 6 이다.

## 1. 구역 경계

줄마다의 까닭은 `docs/plans/areas/construction-boundary.tsv`(38줄)에 있다. `areas.py --list 시공` 은 지금 91파일을 준다(확인).

### 넣는 것

| 덩이 | 옛 자리 | 주소(얼마나 쓰나) |
|---|---|---|
| construction_home | `foms/web/construction/dashboard.py` · `foms/services/construction_read_model.py` · `construction_dashboard_display.py` · `construction_dashboard_filters.py` · `construction_workmode_fields.py` · `foms/services/construction/` 의 화면 도우미 13개 · `templates/construction/` 19개 · `static/js/construction/` 8개 · `tablet-construction-workmode.js` · CSS 5개 | `GET /erp/construction/dashboard` 아주 많이(가끔 실패) |
| construction_work | `foms/api/construction/orders.py` · `item_done.py` · `visit_fail.py` · `undo.py` · `foms/services/construction/undo.py` | 사진 올림 자주 · 시작 가끔 · 완료 가끔(실패가 잦음) · 방문 제품 드물게 · 사진 뺌 드물게 · 시공 불가 드물게 · 취소 드물게 |
| as_installer | `foms/api/cs/as_installer_done.py` · `as_installer_verdict.py` · `foms/web/cs/as_installer_page.py` · `foms/services/construction/as_board.py` · `as_installer_detail.py` · `templates/cs/` 3개 · `static/js/cs/as-installer-*.js` 3개 · `foms-as-installer.css` | 상세 가끔 · 목록 가끔 · 방문 결과 드물게 · 끝내기 드물게 · 고치기 한 번도 안 쓰임 · 끝낸 것 취소 한 번도 안 쓰임 |

도면(19)으로 잡혀 있던 `as_visit_drawings.py` · `drawing_glance.py` · `my_drawings.py` 는 가져온다. 다만 앞의 것과 뒤의 것은 생산 · 출고도 부른다(확인). 옛 파일을 그대로 두므로 남은 옛 자리에서 계속 부른다. 공용 틀로 보낼지는 총괄이 정한다.

### 빼는 것

| 가는 곳 | 파일 | 까닭 |
|---|---|---|
| 주문(20) | `foms/services/orders/` 의 construction_dates · construction_schedule · construction_note · construction_type · construction_time_mirror · construction_visit · item_construction_done · item_construction_view · items_construction_gate · construction_finish_service, `foms/api/orders/item_construction_done.py`, `static/{js,css}/orders/erp-construction-only.*` · `erp-item-construction-done.js`, `erp_actions/construction_notice.py` | 주문 · 생산 · 수당 · 협력사 · 완료 · 내 할 일이 함께 부르고 밤 작업 · 푸시 워커 · SIDEFX 에서도 돈다. 화면 스위치로 가를 수 없다 |
| 알림(8) | `notifications/installer_notices.py` · `installer_notice_text.py` · `kakao_alimtalk_construction.py` | 푸시 워커가 부르고 바깥(Solapi · 웹 푸시)으로 나간다 |
| 공용 틀(21) | `services/construction/as_installer.py` · `as_tab_access.py` · `static/css/foundation/foms-tablet-construction.css` | 요청마다 · 메뉴를 그릴 때마다 부른다. `as_tab_access` 는 모듈에 담아 둔 캐시가 있어 두 벌이 되면 안 된다 |
| AS(16) | `foms/api/cs/as_construction_push.py` · `foms/services/orders/as_installer_done.py` | AS 접수 · 표시가 부른다 |
| 이미 남의 것 | 휴무(`dayoff.py` · `dayoff-*.js`) = 출고(15), 재시공 신고(`foms-remake-*.js` · `remake_report_sheet.html`) = 생산(17) | 새 시공 화면은 옛 자리 것을 그대로 싣는다 |

### 다른 구역과 함께 쓰는 자리 (옛 파일을 그대로 두어 풀리는 것)

| 상대 | 함께 쓰는 것 | 어떻게 하나 |
|---|---|---|
| 출고(15) | 시공자 배정 · 싣는 차례(`shipment/main_installers` · `item_workers` · `phone_rows` · `load_line` · `tablet_day_sheet` · `packing_factory` · `current_separate_map`) | 주인은 출고. 시공 화면은 읽기만 하고 옛 자리에서 부른다. 값 모양이 바뀌면 시공 화면 견주기가 빨개진다 |
| 협력사(5) | 완료 · 취소 뒤 협력사 웹 푸시(`partners/notify.py`) · 협력사가 바란 날 | 시공 처리가 옛 자리에서 부른다. 부르는 횟수와 차례를 견준다 |
| 완료(2) | `mobile_site_card.html`(완료 목록이 그림) · `foms-complete-gate.js`(이름을 앎) · `as_board` 의 '누가 끝낼 수 있나' | 옛 조각 · 옛 스크립트 · 옛 함수를 그 자리에 둔다. 새 시공 화면은 새 폴더의 사본을 쓴다 |
| 수당(6) | 휴대폰 홈의 수당 카드(`home_pay_card`) · 취소 때 달 마감 판정(`is_month_closed`) · 수당 셈이 읽는 `item_construction_done` | 시공은 부르기만 한다. 저장 값은 옛것과 글자 그대로 같게 적는다 |
| AS(16) | AS 기사 덩이 전체 · `/erp/as` 가 부르는 `installer_phone_response` · AS 접수가 부르는 `undo.capture · record` | 시공이 맡는다. AS 창이 자기 표에 넣었으면 총괄이 한쪽으로 정한다 |
| 생산(17) · 파일(12) · 공용(21) | `CONSTRUCTION_ALL_STAGE_CODES` · `done_photos.mark_signatures` · `complete_gate_sheet.html`(공용 까닭 창이 include) | 옛 자리에서 그대로 부르게 둔다 |

### 한 파일에 섞인 곳

- `foms/api/construction/orders.py`(785줄): 시작 · 완료 · 사진(w1)과 시공 불가(w2)가 함께 있고 `item_done.py` · `visit_fail.py` 를 함수 안에서 import 해 서로 부른다.
- `foms/api/cs/as_installer_verdict.py`: 방문 결과 주소(`erp_orders_as` 묶음)와 목록 주소(따로 만든 `as_installer_board` 묶음)가 한 파일에 있다.
- `static/css/components/foms-field-construction.css`(1,587줄): 휴대폰 홈과 현장 상세의 모양이 함께 있다. f3 이 통째로 옮긴다.

### 속도와 캐시

- 화면 조각 캐시 둘: `construction/summary_counts`(숫자판) · `construction/attachment_counts`(첨부 수). 옛 화면과 새 화면이 같은 이름 · 같은 지문 · 같은 시간으로 나눠 쓴다.
- 속도 예산: `tools/perf/perf_budgets.json` 에 `/erp/construction/dashboard?view=fragment` 가 있다(확인). 미리 데우는 목록은 `foms/services/common/template_warm.py`.

## 2. 한 덩이냐 여럿이냐

**셋으로 나눈다.** 고른 까닭: 읽기 화면은 되돌리기 쉬우니 먼저 켜 보고, 돈과 알림이 걸린 저장 주소는 따로 마지막에 켠다. AS 기사 덩이는 주소가 AS 묶음에 달려 있고 쓰임이 작아 따로 켠다.

버린 길: (가) 한 덩이로 한 번에 켜기 — 화면 한 곳이 틀려도 저장 주소까지 함께 되돌려야 한다. (나) 기기마다(PC · 태블릿 · 휴대폰) 스위치 — 주소가 하나라 주소 단위 스위치로는 가를 수 없다. (다) 주문 규칙 도구(시공일 · 제품별 시공 끝)까지 가져오기 — 밤 작업과 워커에서 돌아 스위치가 닿지 않는다.

## 3. 옛 파일 → 새 파일

옮기기는 덩이 표로 한 번에 한다(`move_code.py <덩이 표> --write`). 그래야 같은 덩이 안의 새 파일끼리 새 자리를 부른다(확인: 덩이 표 미리 보기에서 `foms.areas.construction_home.queries…` 를 가져온다). 다른 덩이 · 다른 구역 것은 옛 자리에서 부른다. 작업 표는 덩이 표를 작업 몫으로 가른 것이다.

### 3-1. construction_home 서버 (새 파일 24개)

| 작업 | 새 파일(`foms/areas/construction_home/`) | 옛 자리 | 손볼 것 |
|---|---|---|---|
| h1 | `schemas/filters.py` · `stages.py` · `preview_items.py` · `queries/orders.py` · `previews.py` · `service/rows.py` · `workmode_fields.py` · `address_region.py` · `pc_list_wait.py` | 거르는 값 · 읽기 모델 · 표시 도우미(옛 파일 6개 1,066줄) | `_collect_preview_items` 73줄 · `build_construction_row_dtos` 81줄 · 넓은 except 둘 |
| h2 | `schemas/days.py` · `queries/tablet_days.py` · `phone_days.py` · `service/tablet_first.py` · `tablet_cells.py` · `tablet_view.py` · `day_absent.py` · `phone_home.py` · `done_photos.py` · `undo_screen.py` · `as_visit_done.py` · `as_visit_drawings.py` · `drawing_glance.py` · `my_drawings.py` | `foms/services/construction/` 의 11개 1,707줄 | `build_phone_home` 78줄 · `build_tablet_first` 54줄 · service 에 남은 DB 읽기 넷(110줄)을 queries 로 |
| h3 | `routes/page.py` | `foms/web/construction/dashboard.py` 440줄 | `erp_construction_dashboard` 294줄(거르는 값 → 바탕 조회 → 기기 갈래 → 숫자판 → 목록 → 기기별 짓기 → 첨부 수 → 그리기로 나눈다) · `_phone_site` |

### 3-2. construction_home 화면

| 작업 | 화면 | 옛 파일 | 줄 | 손볼 것 |
|---|---|---|---|---|
| f1 | PC 목록과 틀 | 템플릿 11개 · `dashboard.js` · `contexts/construction/dashboard.css` | 3,737 | **`dashboard.css` 의 `!important` 218개**(엉킨 곳, 새로 쓴다) · `loadOrderDetail` 231줄(바탕의 다리로) · `submitConstructionComplete` 88줄 · `submitAsAccept` 71줄 · 템플릿 안 인라인 47곳 |
| f2 | 태블릿 | `tablet_first_body.html` · `tablet_workmode_body.html` · `tablet-construction-workmode.js` · `tablet-first.css` | 1,155 | `applyRangeFilter` 52줄 · 파일 전체를 감싼 함수 풀기 |
| f3 | 휴대폰 홈과 현장 카드 | `mobile_home.html` · `mobile_site_card.html` · `foms-field-home.js` · `foms-field-construction.css` · `foms-construction-mobile-card.css` | 2,183 | CSS 1,587줄을 500줄 아래 넷으로 나누기(글은 그대로) |
| f4 | 현장 상세 · AS 끝내기 · 취소 | `mobile_site_detail.html` · `mobile_done_photos.html` · `mobile_as_done.html` · `foms-as-done.js` · `foms-as-left.js` · `foms-cons-undo.js` | 914 | 전역 이름(`window.fomsAsDone`)을 import 로 |
| f5 | 완료 전 확인 창 | `complete_gate_sheet.html` · `foms-complete-gate.js` · `foms-cgate-thumbs.js` · `foms-visit-items.js` · `foms-complete-gate.css` | 1,802 | 파일 전체를 감싼 함수 598줄 풀기 · `handlePhotoUpload` 67줄 · visit-items 의 263줄 함수 |

나머지 CSS 4개(2,616줄)는 `!important` 가 0 이라 그대로 옮긴다(확인). 스크립트를 `move_script.mjs` 로 옮길 때 '파일 전체를 감싼 함수'를 도구가 풀어 주는지는 **확인 못 했다**. 못 풀면 f5 의 손볼 줄이 늘어난다.

### 3-3. construction_work (새 파일 12개)

| 작업 | 새 파일(`foms/areas/construction_work/`) | 옛 자리 | 손볼 것 |
|---|---|---|---|
| w1 | `schemas/policy.py` · `queries/attempts.py` · `service/requests.py` · `routes/start_complete.py` · `routes/evidence.py` | `orders.py` 의 시작 · 완료 · 사진 | 시작 107줄 · 완료 99줄 · 사진 올림 96줄 · 사진 뺌 50줄 |
| w2 | `service/item_visit.py` · `visit_fail.py` · `fail.py` · `routes/visit_items.py` · `routes/fail.py` | `item_done.py` 440줄 · `visit_fail.py` 152줄 · `orders.py` 의 시공 불가 | `_partial_visit` 80줄 · `api_construction_fail` 81줄 · `_apply_fail_side_effects` 73줄 · `split_complete_response` 64줄 · `visit_fail_response` 60줄 · `_full_complete` 59줄 |
| w3 | `service/undo.py` · `routes/undo.py` | `services/construction/undo.py` · `api/construction/undo.py` 554줄 | `undo_last` 84줄 · `api_construction_undo` 40줄 · 작은 DB 읽기 65줄 |

### 3-4. as_installer (s1 한 일꾼이 서버와 화면을 모두)

새 파일: `foms/areas/as_installer/service/board.py` · `detail.py` · `routes/done.py` · `verdict.py` · `board.py` · `page.py`, `templates/as_installer/` 3개, `frontend/as_installer/` 4개. 옛 2,099줄(서버 1,301 · 화면 798). 손볼 것: 방문 결과 99줄 · 끝내기 54줄 · 고치기 49줄 · 끝낸 것 취소 44줄 · `build_installer_board` 55줄 · `build_installer_detail` 56줄.

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

### 4-1. 옛 자리에서 그대로 부르는 것 (옮기지 않는다)

- 주문 규칙: `construction_finish_service`(완료 문지기 · `CONSTRUCTION_COMPLETE` 등록) · `construction_visit` · `item_construction_done` · `construction_schedule.reschedule_text_after_fail` · `cs_complete_service.apply_cs_complete_side_effects` · `remake_service` · `order_transition_service`.
- 알림과 바깥: `installer_notices` · `partners/notify` · `as_construction_push` · 출고 캐시 비우기.
- 남의 화면 조각: 생산의 재시공 신고 창, 출고의 싣기 조각과 CSS 묶음, 주문의 줄 세우기 머리, 공용 까닭 창.
- **파일을 읽을 때 도는 줄 둘**: `orders.py` 98줄 `COMMAND_REGISTRY.setdefault("CONSTRUCTION_REWORK", …)` · `services/construction/undo.py` 68줄 `…("CONSTRUCTION_UNDO", …)`. 도구가 옮기지 않는다. 옛 등록을 그대로 쓰고, 옛 파일을 지우는 날에는 c0 가 만드는 등록 창구로 넘긴다.

### 4-2. 표에 적어 바꿔 부르는 것

`db:get_db` → `foms.core.db:get_db`, `foms.web.auth:login_required` → `foms.core.auth:login_required`. 뗄 데코레이터: 옛 주소 묶음 다섯의 `.route`.

### 4-3. 바탕에 더할 것

`docs/plans/areas/construction-needs.tsv` 17줄. 큰 것만: 시공 권한 데코레이터(`foms.core.auth`) · 환경 스위치 읽기(`foms.core.settings`) · 단계 넘기는 문과 명령 등록 창구 · 되풀이 요청 영수증(`foms.core.order_doc`) · 화면 조각 캐시 · 기기 갈래와 조각 머리글 · 첨부의 작은 그림 주소(`foms.core.files`) · 화면 쪽 저장 요청 한 가지 창구(`frontend/shell/send.ts`) · 사진 올리기(`frontend/shell/photos.ts` — 완료 구역의 `lib/photo-upload.ts` 를 올릴 후보) · 주문 상세 옆 창 다리 · 까닭 창 다리. 화면 조각 캐시 · 옆 창 다리 · 템플릿 도우미는 넷째 구역이 청한 것과 같다.

## 5. 준비물과 장면

- **기기 여덟**: PC 목록 · PC 조각 · 태블릿 first · detail · undated · 휴대폰 홈 · 현장 · 옛 목록.
- **계정 다섯**: 관리자 · 시공팀 · AS 담당 기사 · 협력사 · '내 것만' 켠 직원.
- **주문 상태 아홉**: 시공 전 · 시작함 · 사진이나 서명이 모자람 · 완료 · 시공 불가 · 제품별로 나눠 시공 · 재시공 · 열린 AS · 생산 중에 먼저 방문.
- **누르는 장면**: 사진 여러 장 올리기와 빼기 · 서명 · 완료 · 두 번 누르기 · 끊긴 채로 누르기 · 시공 불가(다시 잡을 날 넣기) · 취소 · AS 방문 결과 · AS 끝내기와 고치기 · 날짜 띠 넘기기 · 거르기.
- **바깥 막기**: 협력사 웹 푸시 · 담당 알림 · 채널톡 방 · 시공자 알림 대기열을 가짜로 바꾸고 불린 횟수와 차례를 적는다. 스테이징 채널톡 방은 진짜 방이라 바깥 단추는 누르지 않는다.
- 시각은 멈춰 둔다. 실제 고객 · 직원 이름은 쓰지 않는다. 본보기: `tools/qa/fixtures/completion.py` · `tools/qa/behave/completion.py` · `tests/support/completion_paths.py`.

## 6. 작업 목록 (모두 20개)

줄임말은 넷째 구역 계획과 같다: [앱] · [깨끗] · [옮김] · [시험] · [틀림] · [빌드] · [비교] · [화면] · [속도]. 명령 글자와 조심할 것은 `docs/plans/areas/construction-tasks.json` 에 있다. 일꾼마다 `git clone --shared` 사본을 따로 쓴다.

| 번호 | 할 일 | 옛 줄 / 손볼 줄 | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| R7-a1 | 경계를 `areas.py` 에, 옮길 표를 `tools/qa/moves/` 에, 기능 목록 다시 뽑기 | - | `--list` 가 1절과 같다 · 덩이 표 미리 보기 0 | - | fixer(Sonnet) medium |
| R7-p1 | 준비물 · 주소 목록 · 견주기 표 셋 · 장면 · 바깥 막기(5절) | - | 옛 대 옛 [비교] · [화면] 0 · 갈래마다 장면 | a1 | fixer(Opus) high |
| R7-p2 | 시험 표 셋 · 시험 목록 셋 · 바뀌면 안 되는 이름을 시험으로 굳히기 | - | 옛 코드로 초록 · 빠진 시험 0 | a1 | fixer(Opus) high |
| R7-p3 | 옛 코드가 바뀌면 빨개지는 자동 검사 | - | 옛 함수를 일부러 고치면 빨개진다 · 10초 안쪽 | a1 | fixer(Opus) high |
| R7-c0 | 바탕 · 빈 틀 셋 · 스위치 세 줄 · 화면 엔트리 | - | [앱] · [빌드] · 스위치 시험 · 빈 폴더 [깨끗] 0 · 명령 등록 한 번 | a1 | fixer(Opus) high |
| R7-h1 | 시공 화면 서버 1(목록 · 미리 보기 · 줄) | 1,066 / 199 | [옮김] · [시험] · [틀림] · 옛 함수와 결과가 같다 | c0 · p2 | fixer(Sonnet) high |
| R7-h2 | 시공 화면 서버 2(태블릿 · 휴대폰 홈) | 1,707 / 261 | 위와 같다 | h1 | fixer(Opus) high |
| R7-h3 | 화면 주소. 먼저 옛 템플릿을 베낀 것을 그린다 | 440 / 314 | 새 대 옛 HTML 이 글자 그대로 같다 · [비교] · [속도] | h2 · p1 | fixer(Opus) high(모자라면 Fable) |
| R7-w1 | 시작 · 완료 · 사진 | 785 / 352 | [옮김] · [시험] · 답 · DB 줄 · 바깥 호출이 같다 · 두 번 불러도 알림 한 번 | c0 · p1 · p2 | fixer(Opus) high |
| R7-w2 | 제품별 방문 · 시공 불가 | 592 / 444 | 위와 같다 · 수당이 읽는 값이 글자 그대로 같다 | w1 | fixer(Opus) high |
| R7-w3 | 취소 | 554 / 189 | 옛것이 적은 것을 새것이, 새것이 적은 것을 옛것이 되돌린다 | w1 | fixer(Opus) high |
| R7-s1 | AS 기사 화면 전부(서버 · 화면) | 2,099 / 450 | [옮김] · [깨끗] · [시험] · [빌드] · [비교] · [화면] 0 | c0 · p1 · p2 | fixer(Opus) high |
| R7-f1 | PC 목록 화면과 틀 | 3,737 / 910 | [깨끗] · [빌드] · [화면] 0 · `same_styles.py` 같음 | h3 | fixer(Opus) high |
| R7-f2 | 태블릿 화면 | 1,155 / 100 | [깨끗] · [빌드] · [화면] 0 | h3 | fixer(Sonnet) high |
| R7-f3 | 휴대폰 홈과 현장 카드 | 2,183 / 60 | [깨끗] · [빌드] · [화면] 0 · CSS 나누기 앞뒤가 같다 | h3 | fixer(Sonnet) high |
| R7-f4 | 현장 상세 · AS 끝내기 · 취소 | 914 / 80 | [깨끗] · [빌드] · [화면] 0 · 끊긴 채로 누르기 | f3 | fixer(Sonnet) high |
| R7-f5 | 완료 전 확인 창 | 1,802 / 400 | [깨끗] · [빌드] · [화면] 0 · 옛 탭과 새 화면을 섞어도 완료된다 · 글 넷이 그대로 | h3 | fixer(Opus) high |
| R7-z1 · z2 · z3 | 덩이마다 전체 견주기 | - | `feature_match.py` 0 · 다른 곳 0 · 스위치를 오가도 이어진다 | 그 덩이의 작업 · p3 | reviewer(Opus) high(z2 는 모자라면 Fable 한 번 더) |

### 차례

1. a1 → (p1 · p2 · p3 · c0 를 함께).
2. 세 줄기를 함께: **h1 → h2 → h3 → (f1 · f2 · f3 · f5 를 함께) → f4** / **w1 → (w2 · w3 를 함께)** / **s1**.
3. 줄기가 끝나는 대로 z1 · z2 · z3.

같은 새 파일을 두 작업이 고치지 않게 한 것: 덩이 표를 쓰는 일은 줄기의 첫 작업(h1 · w1)만 한다. h3 이 옛 템플릿을 새 폴더에 글자 그대로 베끼면서 스크립트를 싣는 줄을 화면마다 한 조각(`scripts_pc` · `scripts_tablet` · `scripts_phone` · `scripts_site` · `scripts_gate`)으로 나눠 두고, 화면 작업은 자기 조각과 자기 템플릿만 고친다. 휴대폰 CSS 는 f3 만 옮긴다.

### 옛 코드가 바뀌면 함께 고치게 하는 검사 (R7-p3)

- 도구가 옮긴 이름: 푸시 전 검사와 CI 에서 `same_code.py` · `same_script.mjs` 를 덩이 표로 돌린다. 옛 함수가 바뀌면 "다름"이 늘어 빨개진다. 고치는 법은 도구로 다시 옮기기.
- 손본 함수: 손볼 때 본 옛 함수 글의 지문을 `tools/qa/moves/construction/R7-by-hand.json` 에 적어 둔다. 옛 글이 바뀌면 빨개지고, 새 코드를 맞춘 사람이 지문을 다시 적는다.
- 화면 파일: 옛 템플릿 · CSS 의 지문을 같은 표에 적는다.
- 이 구역은 12월 10일 뒤로 틀 파일이 스무 번 넘게 바뀌었다(7절). 총괄이 모든 구역이 함께 쓰는 검사를 만들면 이 작업은 표를 올리는 일만 남는다(짐작).

### 운영을 새 코드로 바꾸는 차례와 되돌리는 법

- 차례: `construction_home` → `as_installer` → `construction_work`. 덩이마다 스테이징 모두 → 운영 관리자만 → 운영 모두. 단계마다 사장님 승인을 받고, 그 덩이의 z 작업이 다른 곳 0 을 낸 뒤에만 넘긴다.
- **'관리자만' 단계로는 휴대폰 화면이 확인되지 않는다.** 기사 화면은 시공팀 계정에만 보인다. 그래서 스테이징에서 시공팀 준비물 계정으로 `stage_same.py` 와 장면을 모두 돌린 뒤에 운영 모두로 넘긴다.
- 넘기는 때: 기사들이 현장에서 쓰는 낮, 밤 자동 넘김(01:30~02:30), 05:31, 07:30 을 피한다. 운영 모두로 넘기기 전에 30일 시간대별 쓰임을 재서 가장 한가한 때를 고른다(아직 재지 않았다).
- 되돌리기: ① 스위치를 `old` 로(3초 안에 옛 화면) → ② Railway Rollback → ③ 커밋 되돌리기. 옛 파일은 지우는 창이 열릴 때까지 한 줄도 고치지 않으므로 ①만으로 옛 동작이 돌아온다.

## 7. 위험한 곳과 막는 방법

| # | 위험 | 갈래 | 막는 방법 |
|---|---|---|---|
| 1 | 시공 완료 · 취소가 두 번 처리되거나 알림(협력사 웹 푸시 · 담당 알림 · 채널톡 방)이 두 번 나가거나 안 나간다 | 저장 · 바깥 · 고객 | 영수증 확인 → 저장 → commit → 알림의 차례를 그대로 둔다. 바깥을 막은 서버에서 옛 주소와 새 주소를 같은 자료로 불러 답 · DB 줄 · 불린 횟수와 차례를 견준다(w1 · w3 · z2) |
| 2 | 돈: 취소가 수당 달 마감을 본다. 수당 셈이 `item_construction_done` 의 값을 읽는다 | 돈 | 저장 값 모양을 시험으로 굳힌다(p2). 옛것과 새것이 적은 값이 글자 그대로 같은지 본다(w2). 달 마감된 주문의 취소가 같은 답으로 막히는지 본다(w3) |
| 3 | 명령 등록이 파일을 읽을 때 돈다. 옛 파일과 새 파일이 서로 다른 값으로 등록하거나, 함수 안 import 고리를 풀다가 읽는 차례가 바뀐다 | 저장 | 등록은 옛 자리에 둔다. 어느 쪽부터 읽어도 한 번 · 같은 값인지 시험한다(c0) |
| 4 | 294줄 화면 함수를 나누다가 기기 · 권한 갈래 하나가 달라진다. 캐시 지문이 달라져 옛 화면과 새 화면이 다른 숫자를 보인다 | 고객 화면 · 속도 | 새 주소가 먼저 옛 템플릿을 그려 HTML 이 글자 그대로 같은지 본다(h3). 캐시 이름과 지문을 시험으로 굳힌다(p2). [속도] |
| 5 | 열려 있던 탭의 옛 완료 확인 스크립트가 새 HTML 을 만난다. 완료 구역과 공용 까닭 창이 옛 조각을 빌려 쓴다 | 고객 화면 | id · `data-*` · 전역 이름을 바꾸지 않는다. 옛 조각과 옛 스크립트는 그 자리에 둔다. 섞어서 눌러 본다(f5) |
| 6 | 다른 창이 날마다 이 구역을 고친다. 옮긴 뒤 옛 코드에 들어간 새 기능이 새 코드에 빠진다 | 모두 | R7-p3 검사. 작업을 시작하기 직전에 도구로 다시 옮긴다. 켜기 직전에 `same_code.py` 를 다시 돌린다 |
| 7 | `dashboard.css` 의 `!important` 218개를 걷어 내다가 모양이 달라진다. 전역 `.btn !important` 와 부딪힌다 | 고객 화면 | `same_styles.py` 로 계산된 모양을 견준다. 사용자가 PC 를 80% 배율로 쓰니 글자 · 단추 크기는 그대로 |
| 8 | 휴대폰 셸에 새 CSS 가 실리지 않는다(문이 둘) | 고객 화면 | 휴대폰 크기로 화면을 찍어 견준다(f3). 서비스 워커는 막고 찍는다 |

### 되돌려도 옛 코드가 읽어야 하는 것 (바꾸지 않는다)

- 캐시 이름 둘과 지문 모양. 머리글의 `route_id="erp_construction_dashboard"`. endpoint 이름 14개.
- 정책 글자 `STATE_CONSTRUCTION_START` · `REWORK` · `COMPLETE` · `UNDO` 와 방문 · 방문 실패 정책 글자. 명령 `CONSTRUCTION_COMPLETE` · `REWORK` · `UNDO`. 이벤트 `CONSTRUCTION_STARTED` · `REWORKED` · `UNDONE` · `ITEM_CONSTRUCTION_DONE` · `CONSTRUCTION_VISIT_DONE`. 되풀이 요청 지문을 만드는 글자. 관리자 넘기기 기록의 route 글자.
- 주문 문서의 `construction.evidence{before, after, signature_att_id}` · `workflow.history` · 취소 기록(다섯 개까지) · `item_construction_done` · `installer_done_log_id` · `alimtalk_construction`. 시도 기록 줄과 영수증 줄(답을 담는 열쇠 이름까지). 감사 기록의 action 이름.
- 화면: 열린 탭의 옛 스크립트가 읽는 id · class · `data-*`, AS 끝내기의 sessionStorage 열쇠.

### 다른 창과 부딪힐 파일 (12월 10일 뒤 고친 횟수, 확인)

`dashboard_fragment.html` 23 · `dashboard.html` 22 · `dashboard_body.html` 21 · `phone_home.py` 18 · `mobile_site_card.html` 16 · `mobile_site_detail.html` 14 · `foms-field-construction.css` 14 · `dashboard.py` 14 · `dashboard.js` 13 · `scripts.html` 12 · `construction_dashboard_display.py` 10 · `foms-complete-gate.js` 9 · `orders.py` 7. 12월 21~24일에도 휴대폰 화면 · AS · 취소 기능이 날마다 들어왔다. 여러 구역이 함께 고치는 파일: `foms/platform/new_areas.py` · `vite.config.mjs` · `foms/core/` · `template_warm.py` · `tools/qa/areas.py` · 주문 쓰기 허락표.

### 먼저 해 볼 작은 시험 셋

1. **빈 폴더 셋으로 `clean_area.py` 돌리기.** 이름이 옛 폴더와 겹치지 않아 옛 파일을 세지 않는지, 종료 0 인지 본다. 지금은 폴더가 없어 "없는 구역"(종료 2)만 보았다(확인 못 함).
2. **바깥을 막은 서버에서 옛 완료 주소를 같은 열쇠로 두 번 부르기.** 영수증 · 시도 기록 · 알림 횟수가 기록으로 남는 견주기 틀이 되는지 본다. 이 틀이 w1 · w3 · z2 의 기준이 된다.
3. **`dashboard.css` 한 토막(서른 줄쯤)에서 `!important` 를 걷어 내고 `same_styles.py` 로 견주기.** 걷어 낼 수 있는 몫이 얼마인지 재서 f1 의 손볼 줄(지금 400줄쯤으로 짐작)을 굳힌다. 겸해서 `move_script.mjs` 가 '파일 전체를 감싼 함수'를 풀어 주는지 `foms-cons-undo.js`(61줄)로 본다.

## 8. 옛 동작대로 옮기고 따로 보고할 것

- 완료 주소는 실패가 잦았고, 화면 주소도 가끔 실패했다. 까닭은 보지 못했다(사진 · 서명이 모자라 돌려보낸 것도 실패로 세는지 모른다).
- 끊김 안내 글이 화면마다 다르다(0절). 휴무 창(출고)은 또 다른 글이다.
- 한 번도 안 쓰인 주소: AS 끝내기 고치기 · 끝낸 것 취소. 드물게 쓰인 것: 시공 불가 · 취소.
- 주소 함수가 오류를 한데 잡는 곳이 많다. 새 기준은 까닭을 적은 것만 허락하므로 옮길 때 까닭을 적는다. 답 모양은 바꾸지 않는다.
- `tablet_first.py` 의 `_ONE` · `_ZERO` 는 쓰는 곳을 보지 못했다(표에 넣지 않았다).
- 완료 글 고치기 · 취소는 같은 요청 번호로 다시 와도 감사 기록이 한 번 더 남는다.
- 주문을 잠근 뒤 거절할 때 AS 끝내기는 경고 로그를 남기고 방문 결과는 남기지 않는다.
- 시공 완료를 같은 열쇠로 다시 보내면 409 가 나온다(관리자가 넘긴 완료만 200). 200 으로 답할 때는 협력사 완료 알림을 다시 부른다.
- 시공 사진 · 서명 저장은 주문을 잠그기만 하고 버전은 올리지 않는다.
- PC 와 휴대폰 옛 목록에서 '시공대기' · '시공중' 칩을 누르면 전체 수와 보이는 줄 수가 다를 수 있다. 나눠 시공하는 집이 있으면 한 쪽을 읽은 뒤에 단계로 거르기 때문이다.
- PC 에서 생산 중이거나 도면을 기다리는 집을 번호로 열면 전체 수는 1인데 줄은 비어 있다.
- 시공 불가의 다시 잡은 날을 검사하지 않는다. "언젠가" 같은 글도 그대로 시공일로 저장되고, 숫자를 보내면 500 이 나온다.
- 시공 불가에 모양이 틀린 본문(목록이나 글)을 보내면 400 이 아니라 500 이 나온다.
- 완료 확인 창에서 사진을 지우는 사이 같은 창을 다른 주문으로 열면, 앞 주문의 증빙 표시가 지금 창에 들어간다.
- AS 남은 일에서 완료 답에 `log_id` 가 없으면 다시 누를 때 완료를 한 번 더 보낼 수 있다.
- AS 완료 단추는 Ctrl 을 누른 채 눌러도 그냥 누른 것으로 본다.
- 완료 취소 · AS 끝내기 취소 · 시공 불가 저장에는 시간 제한이 없다.
- 시공 불가의 답을 기다리는 동안 까닭 창을 다시 열면 한 번 더 보낼 수 있다. 오류가 묶음으로 오면 알림에 `[object Object]` 가 뜬다.
- 휴대폰 화면의 현장 상세 탭과 '완료' 링크는 셸이 먼저 잡아 화면 전체를 바꿀 수 있다(코드로만 짐작했다).
- AS 기사 화면에는 `window.showToast` 를 거는 스크립트가 없어서 저장 알림이 실제로 뜨지 않는다.
- AS 기사 화면에서 주를 빨리 넘기면 늦게 온 앞 주의 목록이 지금 주를 덮는다.
- AS 기사 상세를 닫고 다른 건을 열면 늦게 온 답이 지금 상세를 덮거나 닫는다.
- AS 방문 결과를 저장하는 동안 화면을 나갔다 와서 다른 건의 창을 열면, 앞 저장이 끝날 때 그 창이 닫히고 목록은 새로 읽지 않는다.
- PC 시공 화면을 주소로 바로 열면 펼친 상세와 첨부 창이 주문 화면 모양이고, 다른 화면에서 옮겨 오면 시공 화면 모양이다. 늦게 실리는 주문 상세 묶음과 같은 이름을 쓰기 때문이다. 새 코드도 똑같이 했다.
- 시공 화면을 거쳐 주문 화면으로 가면 주문 상세가 시공 화면 모양으로 나올 수 있었다. 새 코드는 시공 화면을 떠날 때 이름을 돌려주므로 주문 화면 모양으로 나온다(이것만 다르다).
- PC 상세 글의 백틱과 `$` 앞에 역슬래시가 붙는다. 시공 완료가 거절됐을 때 뜨는 글도 같다.
- PC 상세의 첨부를 읽는 동안 첨부 단추를 누르면 파일이 있어도 '첨부 파일이 없습니다.' 라고 나온다.
- PC 상세가 오기 전에 줄을 접었다 다시 펼치면 같은 것을 두 번 묻는다. 시공 시작을 빠르게 두 번 눌러도 요청이 두 번 간다.
- PC 완료 창을 다시 열면 앞에 적은 코멘트가 남아 있다.
- PC 완료 창에서 사진 올리기가 도중에 멈추면 저장 단추가 눌리지 않은 채로 남는다.
- AS 기록 번호는 '1천분의 1초 + 무작위 네 글자'다. 한 번에 기록 둘을 적으면 아주 드물게 두 번호가 같아질 수 있다(`foms/services/orders/as_log.py`, 견주는 시험에서 한 번 봤다).

## 9. 정한 것

- 새 폴더이자 스위치 이름은 `construction_home` · `construction_work` · `as_installer`. `templates/` · `static/js/` · `foms/areas/` · `frontend/` 에 같은 이름이 없다(확인).
- 옛 파일은 한 줄도 고치지 않는다. 하나만 다르다: AS 탭 주소가 기사 화면으로 가르는 한 줄(`as_dashboard.py` 가 `installer_phone_response` 를 부르는 곳)은 AS 창과 맞춰 정한다.
- 주문 규칙 도구 · 알림 · 공용 판정은 가져오지 않는다(1절).
- 한 화면은 한 일꾼. PC 목록(f1)은 3,737줄로 크지만 나누지 않고 걸음을 둘로 한다.
- 화면 글은 한 글자도 바꾸지 않는다. 끊김 글을 맞추는 일은 사장님이 정하신 뒤 따로 한다.
- 옛 결함은 고치지 않고 8절에 적는다.

## 10. 사장님께 여쭐 것

1. **시공 화면의 끊김 안내 글.** 지금은 완료 확인 창이 "네트워크 오류가 발생했습니다.", AS 끝내기 · 취소 · AS 기사 화면이 "인터넷 연결을 확인해 주세요." 이다. (가) 지금 글 그대로 옮긴다 — 권하는 쪽, 옛 화면과 100% 같다. (나) 옮긴 뒤 생산 화면처럼 "연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요."로 맞춘다 — 따로 하는 작은 고침.

총괄이 정해 줄 것(사장님께 여쭐 일은 아니다): AS 기사 덩이를 시공과 AS(16) 가운데 누가 맡는지 · `as_visit_drawings.py` 와 `my_drawings.py` 를 시공이 가져갈지 공용 틀로 보낼지 · 할 일 실행기(`erp_actions`)를 어느 구역이 맡는지 · R7-p3 검사를 모든 구역이 함께 쓰는 도구로 만들지.
