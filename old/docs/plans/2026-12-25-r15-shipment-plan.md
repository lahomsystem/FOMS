# 열다섯째 구역 "출고"를 새 자리로 옮기는 계획

바탕 문서: `docs/plans/2026-12-22-clean-code-plan.md`(큰 계획) · `docs/guides/AREA_MOVE_GUIDE.md`(지침서) · `docs/specs/2026-12-23-multi-company_SPEC.md`(여러 회사) · `docs/plans/2026-12-25-r4-board-search-plan.md`(넷째 구역. 이 글의 꼴을 여기서 땄다). 기능 목록은 `docs/plans/areas/shipment.md`(저장소에 넣을 때는 `docs/plans/areas/shipment.md`), 작업 목록은 `docs/plans/areas/shipment-tasks.json`, 옮길 표는 `tools/qa/moves/shipment/R15-*.json` 이다.
"확인"은 코드를 읽거나 명령을 돌려 본 것이고 "짐작"은 그렇지 않은 것이다.

## 0. 한눈에

1. 출고는 파일 121개 29,827줄, 주소 22개다(확인). 운영에서 일정판은 아주 많이 열린다. 저장은 한 주소에 몰려 있다(시공자 · 상차 · 시간 · AS 메모가 모두 `POST /api/erp/shipment/update/<id>`).
2. 스위치는 다섯이다. 쉬는 날 `dayoff` · 출고 설정 `ship_setup` · 일정 추천 `ship_recommend` · 배정과 저장 `ship_assign` · 일정판 `ship_board`. 이 차례로 켠다. `shipment` 라는 이름은 옛 `templates/shipment/` 가 있어 쓸 수 없다(확인).
3. 12-25 에 사장님이 정하신 대로 한다. 이미 깨끗한 코드는 도구가 글자 그대로 옮기고, 엉킨 곳만 새로 쓴다. 다른 창의 새 기능은 멈추지 않는다. 옛 코드가 바뀌면 새 코드도 함께 고쳐야 통과하는 자동 검사를 붙인다(7절).
4. 파이썬은 표 아홉으로 9,675줄이 새 파일 52개로 간다. `move_code.py` 로 쓰지 않고 미리 보니 아홉 모두 종료 0 이었다(확인). 그 가운데 사람이 나눌 함수는 4,200줄쯤이다. 가장 큰 것은 일정판 화면 주소 570줄 · 저장 주소 206줄 · 가까운 일정 셈 235줄이다.
5. 화면은 스크립트 6,000줄 · CSS 5,500줄 · 템플릿 2,700줄쯤이다. PC · 태블릿 · 휴대폰 화면이 한 템플릿(942줄)과 한 묶음(`shipment-entry.js` 가 열여덟 파일을 차례로 싣는다)에 들어 있다. 화면 하나에 일꾼 하나씩 나눴다.
6. 작업은 모두 28개다. 준비 넷 → 서버 열 → 화면 열 → 전체 견주기 둘 → 스위치 없이 배포로 넘기는 것 둘. 서버와 화면은 앞선 작업이 끝나는 대로 함께 돈다.
7. 가장 큰 위험은 셋이다. 아주 많이 열리는 화면의 570줄 함수를 나누는 일, 사본이 둘이 되면 안 되는 모듈 셋(설정 기억 · 추천 캐시 · 바뀜 알림), 하루 일곱 번꼴로 바뀌는 옛 파일을 옮기는 동안 따라가는 일.
8. 옛 코드는 지우는 창이 열릴 때까지 한 줄도 고치지 않는다. 시공 · 협력사 · 수당 · 완료 · AS 가 옛 자리를 그대로 읽는다.

## 1. 구역 경계

### 넣는 것 (주소 22개)

| 스위치 | 주소 | 얼마나 쓰나(실패) |
|---|---|---|
| `ship_board` | `GET /erp/shipment` | 아주 많이 (자주) |
| `ship_board` | `GET /erp/shipment/tablet-sheet/<id>` | 자주 (드물게) |
| `ship_setup` | `GET /api/erp/shipment-settings` · `GET /erp/shipment-settings` · `POST /api/erp/shipment-settings` | 아주 많이 (드물게) · 가끔 · 드물게 |
| `ship_setup` | 발주사 로고 `GET /api/erp/orderer-logos` · `GET …/<id>/image` · `POST` · `POST …/<id>` · `DELETE …/<id>` | 드물게 · 가끔 · 한 번도 안 쓰임 · 한 번도 안 쓰임 · 한 번도 안 쓰임 |
| `ship_recommend` | `POST /api/erp/shipment/as-recommendations/prewarm` · `POST …/as-recommendations` · `…/apply` · `…/cancel` | 자주 (가끔) · 드물게 · 한 번도 안 쓰임 · 한 번도 안 쓰임 |
| `ship_assign` | `POST /api/erp/shipment/update/<id>` · `POST /api/orders/<id>/shipment/change-ack` | 자주 (가끔) · 가끔 (드물게) |
| `dayoff` | 시공자 `GET /api/construction/dayoff` · `POST` · `POST …/<id>/cancel` | 자주 (가끔) · 드물게 · 한 번도 안 쓰임 |
| `dayoff` | 출고팀 `GET /api/shipment/dayoff` · `POST …/<id>/approve` · `POST …/<id>/reject` | 자주 (자주) · 드물게 · 한 번도 안 쓰임 |

- 주소는 한 번도 안 쓰인 일곱 개까지 모두 옮긴다. 화면 안에서만 도는 기능(고르기 창 · 열 고르기 · 그림으로 내보내기)은 이 표에 안 보인다. `docs/plans/areas/shipment.md` 의 화면 요소 239 · 누르는 자리 104 · 듣는 움직임 76 이 그 목록이다.
- blueprint 넷(`erp_shipment` · `erp_shipment_page` · `shipment_dayoff` · `installer_dayoff`)은 옛 자리에 둔다. `erp_shipment` 에는 생산의 포장 주소와 협력사의 희망일 주소도 달려 있다(확인).
- 남에게서 가져오는 것: 시공 길에 있는 쉬는 날 신청(`foms/api/construction/dayoff.py` · `static/js/construction/dayoff-*.js`), 시공 조 `foms/services/crew/`, 가까운 일정 셈 `foms/services/schedule_recommendations.py`.

### 빼는 것 (자세한 것은 `docs/plans/areas/shipment-boundary.tsv` 29줄)

| 무엇 | 가는 곳 | 까닭 |
|---|---|---|
| `static/js/measurement/regional-shipping-export.js`(584줄) | 실측 | 실측 지방 화면만 싣는다(확인) |
| 포장 · 재시공 묶음(`packing*` · `remake_board*` · `foms-packing*.js`) | 생산 | 주소만 출고 blueprint 에 달려 있다 |
| 협력사 희망일(`partner_request*` · `partner-request-board.js` · `tablet-prb-drop.js`) | 협력사 | 서랍 스크립트는 협력사가 받지 않으면 일정판 묶음에 둔다 |
| `foms/api/shipment/ship_map.py` | 실측 · 지도 | 주소가 없고 지도 주소가 부른다 |
| 알림 묶음 넷(`notifications/shipment_change*.py` · `shipment_load_change.py` · `link_target_shipment.py`, 1,073줄) | 알림 | 세션 리스너와 푸시다. 사본이 둘이면 알림이 두 번 나간다 |
| `foms/auth/freelancer_screens/shipment.py` | 공용 틀 · 로그인 | 볼 수 있는 화면을 정하는 표다 |

### 한 파일에 섞인 곳

- `foms/api/shipment/settings.py`: 설정 주소 셋(`ship_setup`)과 저장 주소(`ship_assign`)와 blueprint 가 한 파일이다. 표 둘(R15-s1 · R15-a3)이 나눠 가져간다.
- `templates/shipment/partials/dashboard_main.html`(942줄): 77줄에서 휴대폰, 174~899줄이 PC 표, 415줄이 태블릿이다. 269 · 272줄은 생산과 협력사의 판을 include 한다. 22줄과 끝에서 쉬는 날 처리 창을 싣는다.
- `static/js/shipment/shipment-dashboard.js`(1,463줄): 앞 880줄이 일정판 틀이고 뒤 583줄이 AS 일정 추천 창 하나다(`shipmentAsRecommendUi` 574줄).
- 묶음 `shipment-entry.js`: 열여덟 파일 가운데 넷이 남의 것이다(그림 저장 · 태블릿 옆 창 틀 · 협력사 판 · 생산 포장).

### 속도와 캐시 — 새 코드가 지켜야 할 것

- 일정판은 집계 조각 둘을 현황판 캐시에 넣는다(`shipment` · `panel_aggregates`, derived 는 300초). 이름과 지문에 들어가는 값의 차례를 바꾸지 않는다. 바뀜 알림 띠는 캐시 밖에서 읽는다.
- 휴대폰은 PC 표를 만들지 않는다(`ship_omit_pc_table`). 14일 패널은 가볍게 읽고 문서는 뒤에 채운다. 이 지름길을 잃지 않는다.
- 설정 읽기는 요청마다 한 번만 한다(`flask.g`). 설정 주소는 아주 많이 불린다.
- 추천 미리 데우기는 화면을 열 때마다 간다(자주). 길 찾기를 부르기 바로 앞에서 DB 연결을 돌려준다.
- 일정판 템플릿 둘은 배포 뒤 미리 데운다(`foms/platform/template_warm.py`). 새 템플릿도 데운다.

## 2. 한 덩이냐 여럿이냐 — 다섯으로 나눈다

| 스위치 = 새 폴더 | 든 것 | 화면 | 부르는 새 구역 |
|---|---|---|---|
| `ship_setup` | 출고 설정 화면 · 설정 API 셋 · 발주사 로고 다섯 | `frontend/ship_setup` | 없음 |
| `ship_assign` | 저장 주소 둘 + 남이 빌려 쓰는 배정 규칙(품목별 시공자 · 본 시공자 · 상차 나누기 · 별도 시공 · 시공 조) | 없음(서버만) | `ship_setup` · `ship_recommend` |
| `ship_recommend` | AS 일정 추천 주소 넷 + 가까운 일정 셈 | 없음(서버만) | `ship_assign` |
| `dayoff` | 쉬는 날 주소 여섯 + 신청 창 · 처리 창 | `frontend/dayoff` | `ship_setup` · `ship_assign` |
| `ship_board` | 일정판 화면 둘 + PC · 태블릿 · 휴대폰 화면 전부 + 고르기 창 + 추천 창 | `frontend/ship_board` | 넷 모두 |

- 상차 나누기와 시공자 배정은 따로 켤 수 없다. 저장이 한 주소이고 한 트랜잭션이다(확인). 그래서 `ship_assign` 하나로 묶었다.
- 추천 창은 주소가 `ship_recommend` 것이지만 화면은 `ship_board` 에 둔다. 화면 묶음은 공용 셸과 자기 구역만 부를 수 있다(`clean_area.py` 규칙, 확인).
- 다섯 이름 모두 옛 `templates/` · `static/js/` 에 같은 이름의 폴더가 없다(확인). 다른 구역 계획(시공 · 생산 · AI)의 이름과 겹치지 않는다. 나머지 구역의 이름은 아직 보지 못했다.
- 다섯 폴더끼리는 새 자리의 `service` 를 부른다. 옛 사본만 돌면 새 사본이 검증되지 않기 때문이다. `ship_assign` 과 `ship_recommend` 는 서로 부르지만 모듈로는 돌지 않는다(미리 보기 종료 0 으로 확인).

### 스위치로 가를 수 없는 것

| 무엇 | 왜 | 어떻게 |
|---|---|---|
| `foms/services/erp_shipment_settings.py`(419줄) | 열세 구역쯤 · 공용 `context_processors.py` · 뒤에서 도는 일 둘이 부른다. 요청마다 기억하고 SQLAlchemy 리스너로 지운다 | 옛 자리에 둔다. 새 코드도 옛 자리를 부른다. 맨 끝에 R15-x1 이 배포로 넘기고 옛 모듈은 이름만 남긴다 |
| `foms/services/shipment_as_recommendation_cache.py`(710줄) | Redis 이름 `foms:asrec:*` · 잠금 · 프로세스 안 기억. AS · 주문 · 현황판 캐시가 "비워라"를 부른다 | 위와 같다(R15-x2) |
| 알림 묶음 넷 | 주문 날짜 맞추기가 등록하는 세션 리스너다 | 옛 자리에 둔다. 알림 구역이 정한다 |
| 밤 작업 `tools/cron/installer_pay_distances.py` | 출고의 날짜 도우미를 읽는다 | 옛 파일을 고치지 않으니 그대로 돈다 |
| 시공팀 셸에 실리는 신청 창 스크립트 · CSS | 공용 셸(`foms_app_shell.html` 28~32줄)이 시공팀 계정의 모든 화면에 싣는다 | 셸이 "지금 `dayoff` 가 새 코드인가"를 물어 하나만 싣는다(R15-d2) |
| 처리 창 스크립트 | 일정판 · 설정 · 현황판 휴대폰 홈 세 화면이 싣는다 | 싣는 줄을 조각 하나로 모으고 그 조각이 스위치를 본다. 옛 스크립트와 새 주소, 새 스크립트와 옛 주소가 함께 돌게 한다 |
| `foms-shipment-mobile.css` · `foms-load-split.css` | 전역 묶음과 시공 화면이 싣는다 | 옛 파일은 그대로 두고 새 화면은 자기 묶음에서 싣는다 |
| 남이 빌려 쓰는 이름(116줄) | 시공 · 협력사 · 수당 · 완료 · AS · 주문 · 도면이 옛 자리를 읽는다 | 옛 파일을 지우는 날까지 그대로 둔다. 부르는 자리는 나중에 도구가 한 번에 돌린다 |

## 3. 옛 파일 → 새 파일

표는 `tools/qa/moves/shipment/` 에 있다. 줄 수는 옮기는 이름의 줄 합이다. 손볼 함수를 어떻게 나눌지는 `docs/plans/areas/shipment-tasks.json` 의 `watch` 맨 앞 줄들에 작업마다 한 줄씩 적었다.

### 3-1. `ship_setup` (파이썬 952줄 + 화면 870줄)

| 새 파일 | 옛 것 | 손볼 것 |
|---|---|---|
| `schemas/reference.py` · `service/reference_rules.py` · `reference_save.py` | `foms/services/shipment_reference.py` | `update_shipment_reference_lists` 103줄 → 영수증 찾기 · 검사 · 쓰기 · 답. `validate_reference_payload` 57줄 → 목록마다 하나 |
| `service/logos.py` · `routes/logos.py` | `services/shipment/orderer_logos.py` · `api/shipment/orderer_logos.py` | `_STATIC_IMAGES` 가 `__file__` 로 길을 셈한다. 손으로 고친다 |
| `routes/settings.py` | `api/shipment/settings.py` 의 설정 쪽 | `api_erp_shipment_settings_save` 52줄 |
| `templates/ship_setup/` · `frontend/ship_setup/` | `settings_body.html`(508줄, script 셋) · `orderer_logos_tab.html` · `orderer-logos.js` · `foms-shipment-worker-calendar.css` | 화면 안 script 넷을 TS 로 |

### 3-2. `ship_assign` (파이썬 2,903줄, 화면 없음)

| 새 파일 | 옛 것 | 손볼 것 |
|---|---|---|
| `service/item_workers.py` · `main_installers.py` · `item_load.py` · `load_view.py` · `writer.py` (R15-a1) | `foms/services/shipment/` 의 같은 이름 · `load_line.py` · `day_load.py` | 43줄 · 52줄 함수 둘뿐이다 |
| `service/separate_install.py` · `separate_days.py` · `order_days.py` · `crew_workers.py` · `crew_assignments.py` (R15-a2) | `separate_*` · `shipment_dashboard_helpers.py` · `foms/services/crew/` | DB 읽기 332줄을 `queries/` 로 |
| `service/change_alerts.py` · `routes/update.py` · `routes/change_ack.py` (R15-a3) | `shipment_change_alerts.py` · `api/shipment/settings.py` 의 저장 쪽 · `change_ack.py` | `api_erp_shipment_update` 206줄 → 요청 읽기 · 검사 · 바꿀 값 셈 · 쓰기 · 기록 · 알림 · 캐시 비우기 |

### 3-3. `ship_recommend` (파이썬 2,184줄, 화면 없음)

| 새 파일 | 옛 것 | 손볼 것 |
|---|---|---|
| `service/nearby_items.py` · `nearby.py` · `nearby_targets.py` (R15-r1) | `foms/services/schedule_recommendations.py` | 235줄 → 다섯, 153줄 → 넷, 64 · 69줄은 읽기와 거르기로 |
| `service/as_link.py` · `as_link_parts.py` · `as_link_sync.py` · `as_link_commit.py` · `targets.py` · `linked.py` · `queries/orders.py` · `routes/recommend.py` (R15-r2) | `services/shipment/as_recommendation*.py` · `api/shipment/recommendations.py` | 164줄 → 넷, 넣기 91줄 · 빼기 113줄 → 검사 · 바꿀 값 · 쓰기 · 기록 |

### 3-4. `dayoff` (파이썬 511줄 + 화면 1,093줄)

| 새 파일 | 옛 것 | 손볼 것 |
|---|---|---|
| `service/requests.py` · `schedule.py` · `routes/mine.py` · `routes/admin.py` (R15-d1) | `installer_dayoff.py` · `installer_dayoff_schedule.py` · `api/construction/dayoff.py` · `api/shipment/dayoff.py` | 긴 함수는 없다. DB 읽기 · 쓰기 213줄을 `queries/` 로 |
| `frontend/dayoff/` · `templates/dayoff/` (R15-d2) | `dayoff-sheet.js` · `dayoff-mine.js` · `dayoff-admin.js` · `dayoff-admin-views.js` · `foms-dayoff.css` · `dayoff_admin_home_bar.html` | `paint` 45줄 하나 |

### 3-5. `ship_board` (파이썬 3,125줄 + 화면 12,300줄쯤)

| 새 파일 | 옛 것 | 손볼 것 |
|---|---|---|
| `service/read_model.py` · `rows.py` · `schemas/filters.py` · `service/day_sheet.py` · `phone_rows.py` 와 작은 여섯 (R15-b1) | `shipment_read_model.py` · `shipment_dashboard_display.py` · `shipment_dashboard_filters.py` · `services/shipment/` 의 읽기 쪽 | `build_tablet_day_sheet` 190줄 → 넷, 집계 둘(99 · 83줄), 55 · 51줄 |
| `queries/panel.py` · `service/page_parts.py` · `team_groups.py` · `phone_sheet.py` · `phone_view.py` · `routes/sheet.py` · `routes/page.py` (R15-b2) | `foms/web/shipment/dashboard.py` · `phone_sheet.py` · `phone_view.py` | 옆 창 138줄 → 넷, 팀 묶음 67 · 58줄, 휴대폰 56 · 55줄 |
| `routes/page.py` + `service/page_scope.py` · `page_panel.py` · `page_rows.py` · `page_tablet.py` · `page_phone.py` · `page_context.py` (R15-b3) | `erp_shipment_dashboard` 570줄 | 아래 열세 갈래 |
| `frontend/ship_board/{pc,row,tablet,sheet,phone,export,recommend,styles}/` · `templates/ship_board/` (R15-b4 ~ b11) | `static/js/shipment/` 열여덟 파일 · CSS 열하나 · `templates/shipment/` | 6절 표 |

570줄 함수의 갈래(확인. 이 차례 그대로 함수 하나씩):
① 주소 값 읽기 ② 볼 범위(프리랜서 · 휴대폰 "내 주문|전체") ③ 14일 패널 가볍게 읽기와 문서 채우기 ④ 내 것 거르기 · 별도 시공 지도 ⑤ 패널 집계(캐시) ⑥ 협력사 희망일 더하기 ⑦ 검색에서 볼 날짜 고르기 ⑧ derived(캐시 300초) ⑨ 줄 뽑기(또는 검색 전용 읽기)와 줄 꾸미기 ⑩ 준비 칸 · 바뀜 알림(캐시 밖) ⑪ 태블릿 하루치 출고표 · PC 카드 · 팀 묶음 머리 ⑫ 휴대폰(추천 열쇠 · 새 화면) ⑬ 엑셀 · 협력사 희망일 판 · 그리기(조각 · 온 화면)와 응답 머리글.
①② → `page_scope`, ③~⑧ → `page_panel`, ⑨⑩ → `page_rows`, ⑪ → `page_tablet`, ⑫ → `page_phone`, ⑬ → `page_context` 와 주소 함수.

### 도구가 못 한 것 (손으로 고친다. 도구를 고치면 없어진다)

1. 한 옛 파일을 두 표가 나눠 옮기면, 다른 표가 가져간 같은 파일의 이름은 옛 자리를 그대로 부른다(`_if_match_from_request` · `logger`).
2. 모듈째 불러온 것(`from foms.services.shipment import orderer_logos as svc`)은 새 자리로 못 돌린다.
3. 옛 파일이 다시 내놓기만 하는 이름(`shipment_as_content_text`)은 옛 자리로 남는다.
4. `move_script.mjs` 에는 쓰지 않고 보는 길이 없다. 그래서 스크립트 표는 만들지 못했고 화면 작업의 첫 걸음으로 넘겼다.

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

### 4-1. 옛 자리에 통째로 두는 것

`erp_shipment_settings.py` · `shipment_as_recommendation_cache.py` · 알림 묶음 넷 · `ship_map.py` · `freelancer_screens/shipment.py` · `load_text.py`(여섯 줄, 이름을 다시 내놓기만 한다) · blueprint 를 만드는 줄. 새 코드는 이것들을 옛 자리에서 부른다.

### 4-2. 다른 구역이 빌려 쓰는 것과 처리

| 이름 | 빌리는 곳 | 처리 |
|---|---|---|
| `item_workers` · `main_installers` · `item_load` · `load_line` | 시공 · 수당 · 완료(새 `foms/areas/completion/service/feed.py` 포함) · 협력사 | 옛 파일 그대로. 새 자리는 `foms.areas.ship_assign.service.…` 로 내놓는다 |
| `separate_install` · `separate_day_counts` · `shipment_dashboard_helpers` | 시공 · 생산 · 수당 밤 작업 | 위와 같다 |
| `tablet_day_sheet.build_tablet_day_sheet` · `phone_rows` · `shipment_read_model` · `shipment_dashboard_display` | 시공 · 협력사 | `foms.areas.ship_board.service.…` 로 내놓는다 |
| `as_recommendation` · `as_recommendation_commit` | AS | `foms.areas.ship_recommend.service.…` |
| `schedule_recommendations` | 주문의 가까운 일정 주소 · 영업 배송 지도 | 위와 같다 |
| `orderer_logos` | 도면 | `foms.areas.ship_setup.service.logos` |
| `erp_shipment_settings` 의 이름들 | 열세 구역쯤 | 옮기지 않는다(R15-x1 뒤에도 옛 이름은 남는다) |

값 모양은 하나도 바꾸지 않는다. 시공 계획(일곱째 구역)도 "배정의 주인은 출고, 시공은 읽기만"으로 적었다(확인).

### 4-3. 바탕에 더할 것 (`docs/plans/areas/shipment-needs.tsv` 25줄)

- 권한: 역할 검사 · 출고 고치기 권한 · 정책 표에 묻는 문 · 시공팀 막기 · 접속 기록. 지금은 같은 일을 하는 `_shipment_edit_decision` 이 두 파일에 따로 있다.
- 저장: 요청의 판 번호 읽기 · 판 번호와 영수증을 붙인 설정 쓰기 · 보안 기록 쓰기 · 현황판 캐시 문 · 파일 저장 · 연결 돌려주기.
- 바깥: 푸시와 실시간 신호 문 · 좌표 대기열 문. 시험 때는 이 문만 막으면 된다.
- 화면: 쓰기 요청 문 · 그림 저장 · 조각이 바뀌었다는 신호 · 화면 배율 · 옆 창 틀 · 템플릿이 묻는 "이 구역이 새 코드인가".
- 도구: 따라가기 검사 · 스크립트 옮기기의 미리 보기 · 한 파일을 두 표가 나눌 때의 `keep_calling`.

## 5. 준비물과 장면 (가장 먼저 만든다. R15-p1)

- 준비물 `tools/qa/fixtures/shipment.py` 는 이미 있는 `installer_dayoff.py` · `phone_sheets.py` 위에 심는다. 자료는 DB 에 바로 넣는다(서비스를 부르면 알림이 나간다). 이름은 지어낸 것만 쓴다.
- 심을 것: 14일에 걸친 주문(시공 · 배송 · AS · 재시공) · 품목별 시공자와 본 시공자 · 상차를 둘로 나눈 주문 · 별도 시공 · 입금 대기 · 준비 안 된 주문 · 협력사 희망일 · 날짜가 바뀌어 알림 띠가 뜨는 주문 · 쉬는 날 세 상태 · 발주사 로고 · AS 추천 대상(좌표 있음 · 없음).
- 계정 넷: 관리자 · 출고 담당 · 시공팀 · 프리랜서 영업. 크기 셋: PC · 태블릿 · 휴대폰.
- 일정판 장면: 온 화면 · 조각 · 날짜 옮기기 · 검색 · 내 것만 · 휴대폰 "전체" · `ship_pc_table=1` · `export=xlsx` · 옆 창 · 시공자 고르기 · 상차 고르기와 둘로 나누기 · AS 메모 · 알림 확인 · 열 고르기 · 그림으로 내보내기 · 추천 창 열기 · 넣기 · 빼기.
- 저장 장면: 판 번호가 맞을 때 · 어긋날 때 · 같은 요청 두 번 · 권한 없는 계정 · 시공팀 계정.
- 쉬는 날: 신청 · 취소 · 받아 주기 · 돌려보내기 · 이미 시공이 잡힌 날.
- 바깥 연결은 준비물 서버의 틀이 막고 기록한다(`--egress-log`). 카카오 길 찾기 · 좌표 · 푸시가 기록에 한 줄도 없어야 한다.

## 6. 작업 목록 (모두 28개. 자세한 것은 `docs/plans/areas/shipment-tasks.json`)

끝났다는 기준의 줄임말: [앱] `python -c "import app; print('APP_OK')"` · [깨끗] `clean_area.py <구역>` 종료 0 · [옮김] `same_code.py`(스크립트는 `same_script.mjs`)에서 "다름"이 손본 것뿐 · [시험] `area_tests.py <구역>` 이 옛 코드와 새 코드에서 초록 · [틀림] 일부러 틀리게 고친 사본에서 시험이 빨개짐 · [비교] `before_after.py` 다른 것 0 · [빌드] `npm run build` · [화면] `side_by_side.py` 종료 0 · [눌러 봄] `same_actions.py` 같음 · [따라감] 옛 글 지문을 적고, 옛 줄을 바꾸면 검사가 빨개지는 것을 봄.

| 번호 | 할 일 | 옛 줄(손볼 줄) | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| R15-a0 | 경계 · 표 아홉 · 기능 목록을 저장소에 | - | `areas.py --list` 가 1절과 같다. 미리 보기 종료 0 | - | fixer(Sonnet) medium |
| R15-p1 | 준비물 · 주소 목록 · 장면(5절) | - | 옛 대 옛 [비교] · [화면] 0. 바깥 연결 기록 0줄 | a0 | Opus high |
| R15-p2 | 시험 목록 다섯 · 8절의 값 모양 고정 시험 | - | 옛 코드로 모두 초록. 빠진 시험 0 | a0 | fixer(Sonnet) high |
| R15-c0 | 빈 틀 다섯 · 스위치 · 화면 엔트리의 싣는 차례 | - | [앱] · [빌드] · 스위치 시험 | a0 · 바탕 | Opus high |
| R15-a1 | 배정 규칙 1 | 1,028 (95) | [옮김] · [깨끗] · [시험] · [틀림] · [따라감] | c0 | fixer(Sonnet) medium |
| R15-a2 | 배정 규칙 2(별도 시공 · 날짜 · 시공 조) | 1,141 (432) | 위와 같다 + 쿼리 수가 같다 | a1 | fixer(Sonnet) high |
| R15-s1 | 출고 설정 서버 | 952 (280) | 위와 같다 + [비교] | c0 · p1 | fixer(Sonnet) high |
| R15-r1 | 가까운 일정 셈 | 812 (572) | 위와 같다 + 추천 차례와 거리가 글자 그대로 같다 | c0 | Opus high |
| R15-d1 | 쉬는 날 서버 | 511 (213) | 위와 같다 + [비교] | a1 · s1 · p1 | fixer(Sonnet) medium |
| R15-r2 | AS 일정 추천과 주소 넷 | 1,372 (641) | 위와 같다 + [비교] + 미리 데우기 시간 | a1 · a2 · r1 · p1 | Opus high |
| R15-a3 | 저장 주소 둘 | 734 (403) | 위와 같다 + [비교](판 번호 · 두 번 보냄 · 권한) | a1 · a2 · s1 · r2 · p1 | Opus high |
| R15-b1 | 일정판 읽기 규칙 | 1,720 (514) | [옮김] · [깨끗] · [시험] · [틀림] · [따라감] | a1 · a2 · r2 | fixer(Sonnet) high |
| R15-b2 | 일정판 주소(도구로 1,405줄을 옮기고 작은 함수만 나눈다) | 710 (470) | 위와 같다 + [비교]. `page.py` 만 [깨끗] 에 남는다 | b1 · a3 · p1 | fixer(Sonnet) high |
| R15-b3 | 570줄 함수 나누기 | 695 (600) | [깨끗] · [비교](계정 넷 · 크기 셋 · 갈래 전부) · 템플릿에 넘기는 값이 같다 · 속도 | b2 | Opus xhigh |
| R15-s2 | 출고 설정 화면 | 870 (120) | [빌드] · [깨끗] · [화면] · [눌러 봄] · `switch_moment.py` | s1 · p1 | fixer(Sonnet) high |
| R15-d2 | 쉬는 날 창 둘 | 1,093 (110) | 위와 같다 + 옛 · 새 엇갈린 두 조합 + 묶음이 하나만 실린다 | d1 · p1 | fixer(Sonnet) high |
| R15-b4 | 일정판 CSS 옮기기(전부) | 5,096 (0) | [빌드] · [깨끗] · 규칙 목록이 같다 | c0 | fixer(Sonnet) medium |
| R15-b5 | PC 일정판 화면(틀 · 표 · 거르기 · 열 고르기) | 2,280 (420) | [빌드] · [깨끗] · [옮김] · 옛 HTML 과 같다 | b3 · b4 · p1 | Opus high |
| R15-b6 | 줄에 붙는 창(시공자 · 상차 · 알림 띠 · AS 메모) | 1,340 (600) | [빌드] · [옮김] · 보내는 요청이 같다 | b4 · a3 · p1 | fixer(Sonnet) high |
| R15-b7 | 태블릿 일정판과 주문 옆 창 | 1,337 (190) | [빌드] · [옮김] · 옛 HTML 과 같다 | b4 · b2 · p1 | fixer(Sonnet) high |
| R15-b8 | 휴대폰 일정판과 고치기 창 | 832 (60) | 위와 같다 | b4 · b2 · p1 | fixer(Sonnet) high |
| R15-b9 | 그림으로 내보내기 | 840 (420) | [빌드] · [옮김] · 만든 표가 글자 그대로 같다 | b4 · p1 | fixer(Sonnet) high |
| R15-b10 | AS 일정 추천 창 | 600 (574) | [빌드] · [옮김] · 보내는 요청이 같다 | b4 · r2 · p1 | Opus high |
| R15-b11 | 일정판 화면 묶기(새 템플릿을 주소에 잇는다) | - (40) | [화면] · [눌러 봄] · `same_styles.py` · `switch_moment.py` · `open_tabs.py` | b5 ~ b10 · d2 | Opus high |
| R15-z1 | 서버 넷 전체 견주기 | - | 고치지 않는다. 다른 것 0 | d2 · s2 · r2 · a3 | reviewer(Opus) high |
| R15-z2 | 일정판 전체 견주기 | - | `feature_match.py` 종료 0 · 속도 표 | b11 | reviewer(Opus) high |
| R15-x1 | 설정 기억 모듈을 새 자리로(배포) | 419 (161) | 리스너가 한 번만 등록된다 · 저장 바로 뒤 요청이 새 값을 읽는다 | z1 | Opus high |
| R15-x2 | 추천 캐시 모듈을 새 자리로(배포) | 710 (349) | Redis 이름 · 잠금 이름이 글자 그대로 같다 | z1 | Opus high |

옛 줄은 모두 25,100줄쯤이고 그 가운데 사람이 나눌 줄은 7,300줄쯤(29%)이다. 나머지 71% 는 도구가 글자 그대로 옮기고 도구가 같다고 증명한다. 파이썬만 보면 9,675줄 가운데 4,200줄쯤(44%)을 나눈다. 화면의 "손볼 줄"은 어림이다(감싼 함수 껍데기를 벗기는 것까지 셌다).

### 차례

1. R15-a0 → R15-p1 · R15-p2 · R15-c0 을 함께. R15-c0 은 바탕(4-3)이 deploy 에 오른 뒤에 시작한다.
2. R15-a1 · R15-r1 · R15-b4 를 함께 시작하고, R15-p1 이 끝나면 R15-s1 도 붙는다(일꾼 넷). 이어서 R15-a2 · R15-d1 → R15-r2 → R15-a3 · R15-b1 → R15-b2 → R15-b3.
3. 화면은 서버가 끝나는 대로 붙는다. R15-s2(s1 뒤) · R15-d2(d1 뒤) · R15-b9(b4 뒤) · R15-b10(r2 뒤) · R15-b6(a3 뒤) · R15-b7 · R15-b8(b2 뒤) · R15-b5(b3 뒤). 가장 긴 줄은 a1 → a2 → r2 → a3 → b2 → b3 → b5 → b11 → z2 다.
4. R15-z1 은 덩이가 끝날 때마다 그 덩이만 견줘 먼저 올린다. R15-x1 · R15-x2 는 다섯 스위치가 모두 "모두"가 되고 한 주 지난 뒤다.

### 운영을 새 코드로 바꾸는 차례와 되돌리는 법

- 차례는 `dayoff` → `ship_setup` → `ship_recommend` → `ship_assign` → `ship_board`. 쓰는 사람이 적은 것부터, 가장 많이 쓰고 가장 큰 일정판을 맨 뒤에 둔다. 덩이마다 스테이징 "모두" → 운영 "관리자만" → 운영 "모두"이고 단계마다 사장님 승인을 받는다. `feature_match.py` 가 종료 0 이 되기 전에는 운영에서 켜지 않는다.
- `ship_assign` 과 `ship_board` 를 운영에서 "모두"로 넘기는 때는 출고 담당이 다음 날 일정을 짜는 늦은 오후와 01:30~02:30 · 05:31 · 07:30 을 피한다. 평일 낮, 지켜볼 사람이 있을 때 넘기고 한 시간 동안 느린 요청과 오류를 본다.
- 되돌리기: 스위치를 `old` 로(3초 안, 배포 없음) → 그래도 안 되면 Railway Rollback → 커밋 되돌리기. 저장 값 모양 · 캐시 이름 · 설정 열쇠가 같아서(8절 위의 목록) 되돌릴 때 비우거나 고칠 것이 없다.
- R15-x1 · R15-x2 와 알림 묶음에는 스위치가 없다. 되돌리는 길은 배포 되돌리기뿐이다. 그래서 맨 뒤에, 하나씩, 따로 올린다.

## 7. 위험한 곳과 막는 방법

| 위험 | 어디 | 막는 방법 |
|---|---|---|
| 속도 · 모두가 보는 화면 | 570줄 함수(R15-b3). 운영에서 아주 많이 쓰임 | 서버를 먼저 옮기고 옛 템플릿을 그대로 그려 HTML 을 글자 그대로 견준다. 템플릿에 넘기는 값을 열쇠 하나까지 견주는 시험. 쿼리 수와 시간을 옛것과 견준다 |
| 저장 | 저장 주소 206줄(R15-a3) | 한 트랜잭션 · commit 한 번 · 차례 그대로. 판 번호 어긋남과 두 번 보냄의 답을 [비교] 로. 옛 코드로 쓴 값을 새 코드가, 새 코드로 쓴 값을 옛 코드가 읽는지 본다. 새 쓰기 자리는 `docs/harness/foms_order_mutation_writer_allowlist.json` 과 `tests/domains/test_rev_99.py` 에 올린다 |
| 사본 둘 | 설정 기억 · 추천 캐시 · 알림 리스너 | 옮기지 않고 옛 자리를 부른다. 넘길 때는 옛 모듈이 새 모듈의 이름을 다시 내놓기만 하게 해 상태를 하나로 둔다. 리스너가 한 번만 등록되는지 시험한다 |
| 바깥으로 나가는 것 | 카카오 길 찾기 · 좌표 조회와 대기열 · 푸시 · 실시간 신호 · 시공자 알림 · 화면의 카카오 지도 열쇠 | `foms/core` 의 문 둘(알림 · 대기열)로만 부르고 시험은 그 문을 막는다. 준비물 서버의 바깥 연결 기록이 0줄인지 본다. 스테이징의 대화방은 진짜 방이라 저장 단추는 준비물 서버에서만 누른다 |
| 옛 코드가 계속 바뀐다 | 12-10 뒤 커밋 104개. `dashboard_main.html` 42 · `settings_body.html` 22 · `dashboard.py` 16 · `foms-dayoff.css` 16 · `phone_sheet.py` 14 | 따라가기 검사: 표마다 옮긴 날의 커밋과 옛 글 지문을 적는다. 옛 글이 바뀌었는데 새 글이 그대로면 CI 가 빨개진다. 손 안 댄 함수는 `same_code.py` 가 바로 잡는다. 다른 창은 멈추지 않는다 |
| 묶음이 두 번 실림 | `shipment-entry.js` 의 전역 넷 · 쉬는 날 스크립트 | 새 엔트리는 싣는 차례를 한 파일(`main.ts`)에 한 번만 적는다. 스위치를 넘긴 탭에서 듣는 것이 두 번 붙지 않는지 `switch_moment.py` 로 본다 |
| 열어 둔 탭 | 옛 스크립트가 읽는 `id` · `class` · `data-*` | 새 HTML 에서 지우지 않는다. `open_tabs.py` 종료 0 |
| 고객이 보는 것 | 출고 담당이 바깥 대화방에 붙이는 그림(R15-b9) · 엑셀 | 만든 표와 파일을 글자 그대로 견준다 |
| 돈 | 이 구역이 돈을 셈하지는 않는다. 수당이 본 시공자 · 품목별 시공자를 읽는다 | 주문 문서 칸 이름과 값 모양을 고정하는 시험(R15-p2) |

### 다른 창과 부딪힐 파일

- 모든 구역이 고치는 것: `tools/qa/areas.py` · `foms/platform/new_areas.py` · `vite.config.mjs`. 총괄이 한 번에 넣는다.
- 공용 틀 창과: `templates/partials/shared/foms_app_shell.html`(쉬는 날 한 줄) · `foms/platform/template_warm.py`(데울 템플릿 두 줄) · `foms/core/*`.
- 주문 창과: `docs/harness/foms_order_mutation_writer_allowlist.json` · `tests/domains/test_rev_99.py`.
- 옛 자리를 글자로 적은 시험 일곱 곳: `tests/contracts/runtime/foms_namespace_surface_tests.py` · `tests/domains/test_shipment_tablet_day_sheet.py` · `test_alert_entry_partner_screens.py` · `test_mobile_width_surfaces.py` · `test_phone_viewport_surfaces.py` · `test_orderer_logos.py` · `test_estimate_service.py`. 옛 파일이 남아 있는 동안은 고치지 않는다.

### 먼저 해 볼 작은 시험 셋

1. 가장 작은 표(R15-a1, 1,028줄)를 저장소 사본에 `--write` 로 옮기고 `same_code.py` 와 `clean_area.py ship_assign` 을 돌린다. 표 → 옮김 → 같음 → 깨끗의 길이 끝까지 가는지, 손볼 것이 정말 두 함수뿐인지 본다.
2. 옛 대 옛으로 `/erp/shipment` 를 계정 넷 · 크기 셋으로 두 번씩 그려 견준다. 흔들리는 값(시각 · 차례 · 캐시)이 있으면 570줄 함수를 나누기 전에 준비물에서 잡는다.
3. 옛 함수 한 줄을 바꾼 사본에서 따라가기 검사가 빨개지는지, 바꾼 것을 새 자리에도 넣으면 초록이 되는지 본다. 이것이 안 되면 다른 창을 멈추지 않고는 옮길 수 없다.

## 8. 옛 동작대로 옮기고 따로 보고할 것

되돌렸을 때 옛 코드도 읽어야 하는 것(바꾸지 않는다. R15-p2 가 시험으로 고정한다):
- 현황판 캐시의 가족 `DASHBOARD_FAMILY_SHIPMENT` · `ORDERS` 와 조각 이름 둘, Redis 이름 `foms:asrec:{KEY_VERSION}` · `foms:asrec-route:v1` · 잠금 이름.
- 설정 열쇠 `ERP_SHIPMENT_SETTINGS_KEY` · `SHIPMENT_REFERENCE_SETTING_KEY` · `LOGO_KEY_PREFIX`, 표 `installer_dayoff_requests` · `system_setting_receipts` · `order_mutation_receipts`.
- 주문 문서 칸 `ITEM_WORKERS_KEY` · `MAIN_INSTALLERS_KEY` · `MAIN_ITEM_WORKERS_KEY` · `MAIN_UNTIL_KEY` · `WROTE_MAIN_KEY` · `_ITEM_LOAD_KEY`.
- 정책 이름 `SHIPMENT_REFERENCE` · `SHIPMENT_ASSIGN` · `SHIPMENT_EDIT` · `SHIPMENT_CHANGE_ACK` · `CONSTRUCTION_EDIT`, 보안 기록의 `detail.change_set`, `RULE_VERSION` · `SHREC_SOURCE` 글자.
- endpoint 이름 스물둘(특히 `erp_shipment_page.erp_shipment_dashboard`. `foms/platform/http.py` 가 글자로 안다).

고치지 않고 보고만 하는 것:
- `GET /api/shipment/dayoff` 가 자주 쓰이는데 대부분 실패한다(확인). 까닭은 읽지 못했다.
- `GET /erp/shipment` 실패(자주) · `GET /api/construction/dayoff` 실패(가끔) · 저장 실패(가끔). 까닭은 R15-p1 이 장면을 만들며 찾아 적는다.
- AS 일정 추천은 추천 보기가 드물게 쓰였고, 넣기 · 빼기는 한 번도 안 쓰였다. 미리 데우기만 자주 돌았다.
- 같은 일을 하는 `_shipment_edit_decision` 이 두 파일에 있다. 바탕의 문 하나로 모은다(답은 같다. 확인).
- 화면 안 script 가 스무 개, `style=` 이 일곱 곳 있다. TS 와 CSS 로 옮긴다.

## 9. 정한 것 (까닭과 함께. 총괄이 뒤집을 수 있다)

1. 이름은 `shipment` 하나가 아니라 다섯이다. 기능 목록은 하나(`docs/plans/areas/shipment.md`)를 다섯 폴더가 나눠 쓴다(`feature_match.py … --list shipment`).
2. 상차 나누기와 시공자 배정은 한 스위치다. 저장 주소가 하나라 가를 수 없다.
3. 쉬는 날은 시공이 아니라 출고가 갖는다. 시공자 표의 주인이 출고 설정이고, 시공 계획도 그렇게 적었다.
4. 추천 창은 일정판 묶음에 둔다. `ship_recommend` 는 서버만 있다.
5. 상태를 가진 모듈 셋은 지금 옮기지 않는다. 다섯 스위치가 자리 잡은 뒤 하나씩 배포로 넘긴다.
6. 알림 묶음 넷은 알림 구역에 넘긴다. 받지 않으면 옛 자리에 둔다.
7. 한 번도 안 쓰인 주소 일곱도 옮긴다. 목표가 "모든 기능"이기 때문이다.
8. 570줄 함수는 옮기기(R15-b2)와 나누기(R15-b3)를 다른 작업으로 가른다. 나누기는 이 구역에서 하나뿐인 xhigh 다.
9. CSS 는 화면 작업과 따로 먼저, 한 일꾼이 글자 그대로 옮긴다. 화면 일꾼들이 같은 CSS 파일을 고치지 않게 하려는 것이다.
10. 일정판의 새 템플릿을 주소에 잇는 일은 화면 여섯이 다 끝난 뒤 한 작업(R15-b11)이 한다. PC · 태블릿 · 휴대폰이 한 주소라 따로 이을 수 없다.

## 10. 사장님께 여쭐 것

1. AS 일정 추천 창은 거의 쓰이지 않았습니다(보기는 드물게, 넣기 · 빼기는 한 번도 안 쓰임). 목표대로 그대로 옮길 생각입니다. 이참에 빼기를 바라시면 작업 둘이 줄어듭니다.
2. 출고팀 쉬는 날 목록 주소가 대부분 실패합니다. 옮기는 일과 따로 지금 까닭을 찾을지 정해 주시면 됩니다.
