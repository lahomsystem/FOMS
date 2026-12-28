# 구역 경계 결정

구역 총괄은 시작할 때 6절에서 제 구역에 전할 말을 읽는다. 계획서와 다르면 이 글이 먼저다.

표는 `tools/qa/area_owners.tsv` 가 정본이다. 옛 제품 파일 2,640개(그 가운데 바깥 코드 10개)에 모두 주인이 있고 빠진 파일은 없다.
한 파일을 두 구역 이상이 나누는 것은 16개이고, 어느 몫이 누구 것인지 메모 칸에 적었다. 이 글은 겹쳤거나 서로 미룬 파일만 적는다.
"쓰는 곳을 셌다"는 코드에서 부르거나 싣는 곳을 직접 찾아 세었다는 뜻이다.

## 1. 두 구역이 함께 제 것이라 한 파일

| 파일 | 주인 | 까닭 |
|---|---|---|
| AI 도면팀원 파일 넷(`foms/api/drawing_agent.py` · `foms/services/drawing_agent_{account,digest,notes}.py`)과 그 화면 | 도면(19) `drawing_agent` | 11번과 19번이 폴더 이름뿐 아니라 같은 파일을 함께 적었다. 화면과 밤 작업이 도면에 있다. 11번이 빼면 어느 쪽도 이름을 바꿀 일이 없다 |
| `foms/api/share_sms_fallback.py` | 파일 · 공유(12) `share` | 이미 정해 주신 것. 8번 표에서 뺐다 |
| `foms/api/notifications/__init__.py` 의 `resolve_notification_recipient_user_ids` | 공용 틀(21) | `foms/core/notify_people.py` 에 이미 옮겨 놓았다. 8번 표에서 뺐다 |
| `foms/services/notifications/realtime_notifications.py` | 알림(8), 방 손잡이와 방 이름은 공용 틀(21) | 8번 표가 파일을 통째로 적어 21번 몫까지 들어 있었다. 이름 여섯 개로 풀었다 |
| `foms/api/erp_orders_blueprint.py` · `foms/services/orders/blueprint_projection.py` | 도면(19) `drawing_detail` | 이미 정해 주신 것. 밤에 채우는 함수도 함께 보낸다. 한 파일을 둘로 가르면 같은 칸을 두 구역이 쓰게 된다 |
| `foms/services/construction/as_visit_drawings.py` · `my_drawings.py` | 공용 틀(21) | 이미 정해 주신 것. 7번 표 둘에서 뺐다 |
| `static/css/contexts/shipment/remake-board.css` | 생산(17) `remake` | 15 · 17번이 함께 적었다. 다시 만들기 판이 생산 것이다 |
| `templates/construction/partials/remake_report_sheet.html` | 생산(17) `remake` | 7 · 17번이 함께 적었다. 다시 만들기 신고 창이다 |
| `templates/orders/partials/erp_order_js.html` | 주문(20) `order_edit` | 주문 고치기 화면의 스크립트 묶음이다. 12번은 공유 스크립트 한 줄만 걸려 있다 |
| `foms/services/orders/order_mutation_policy.py` | 주문(20) `order_rules` | 17번 작업(R17-z1)은 글자 한 줄만 고친다 |
| `foms/api/orders/__init__.py` | 주문(20), 지방 실측 주소 둘과 방문 주소 하나는 실측(14) | 20번 표가 이미 셋을 뺐다 |
| `foms/web/orders/dashboard.py` | 현황판(4), 주문 상세와 라벨 주소 둘은 주문(20) | 두 표가 이름으로 갈려 있고 겹치는 이름이 없다 |
| `templates/cs/partials/settlement_dashboard_body.html` | 정산(1) | 6번은 수당 탭을 끼우는 줄만 고친다 |
| `foms/services/jobs/tasks.py` · `foms/services/sidefx_worker.py` · `foms/platform/new_areas.py` · `area_switch.py` · 틀 템플릿 셋(`layout_scripts` · `foms_app_shell` · `foms-tablet-bundle`) | 공용 틀(21) | 여러 구역이 한 줄씩 보태는 파일이다. 구역은 `needs.tsv` 에 적고 고치지 않는다 |
| `foms/services/erp_shipment_settings.py` | 공용 틀(21) | 이미 정해 주신 것. 15번 작업 R15-x1 에 남아 있다 |

## 2. 서로 남의 것이라 미룬 파일

| 파일 | 주인 | 까닭 |
|---|---|---|
| 프리랜서 설정 다섯(`foms/api/admin/sales_freelancers.py` · `foms/web/admin/sales_freelancers.py` · 템플릿 · js · css) | 수당(6) `commission` | 3번은 수당으로, 6번은 관리자로 미뤘다. 하는 일이 통째로 영업 수수료 설정이다 |
| `foms/api/cs/as_construction_push.py` | 시공(7) `construction_work` | 7번은 AS 로, 9 · 16번은 시공으로 미뤘다. 시공팀이 AS 를 접수하거나 되돌릴 때만 보낸다 |
| `foms/services/orders/as_installer_done.py` | 시공(7) `as_installer` | 쓰는 곳 여섯 가운데 넷이 시공이고, AS 시공자 화면이 시공 것이다 |
| `foms/services/orders/as_open_label.py` | 시공(7) `construction_home` | 시공 화면 둘만 부른다 |
| 협력사 요청 판 여덟(`foms/api/shipment/partner_request.py` · `foms/services/partners/request_board.py` · `partner-request-board.{js,css}` · `tablet-prb-drop.js` · 템플릿 셋) | 출고(15) `ship_board` | 5번은 출고로, 15번은 협력사로 미뤘다. 주소와 화면이 모두 출고 일정판에 있다 |
| `foms/services/notifications/partner_push.py` | 알림(8) `notify` | 5번은 알림으로, 8번은 협력사로 미뤘다. 폰 알림에 담을 글을 만들고 보내기 줄에 넣는다 |
| `foms/services/notifications/measure_same_day.py` · `measure_same_day_payload.py` | 알림(8) `notify` | 8번은 실측으로, 14번은 알림으로 미뤘다. 형제인 `measure_same_day_delivery.py` 가 이미 8번 표에 있다 |
| `foms/services/notifications/drawing_handoff_due.py` · `drawing_factory_request_push.py` | 알림(8) `notify` | 19번은 알림으로 보냈는데 8번이 안 적었다. 도면 마감 알림 셋과 같은 묶음이다 |
| `foms/services/measurement/drawing_transfer_cta.py` · `drawing-transfer-btn.js` | 실측(14) `measure` | 14번은 도면으로, 19번은 실측으로 미뤘다. 실측 화면 셋이 가장 많이 쓴다 |
| `static/js/cs/as-dashboard-drawing-request.js` | AS(16) `as_board` | AS 화면만 싣는다 |
| `foms/api/cs/as_map.py` · `foms/api/shipment/ship_map.py` · `map_snapshot.py` 의 AS 함수 | 실측(14) `site_map` | 셋 다 지도 주소 하나(`foms/api/erp_map.py`)만 부른다. AS · 출고와 14번이 서로 미뤘다 |
| `complete-order-btn.{js,css}` | 실측(14) `measure` | 14번은 공용 틀로 보냈으나 싣는 곳 넷 가운데 셋이 실측이다. 주문은 하나다 |
| `regional-shipping-export.js` | 실측(14) `regional` | 지방 실측 화면만 싣는다. 15번이 넘겼는데 14번이 안 적었다 |
| `foms/services/files/drawing_upload_guard.py` | 파일(12) `attachments` | 올리기 주소 둘만 부른다 |
| `foms/services/orders/regional_auto_share.py` · `regional_auto_share_worker.py` | 파일 · 공유(12) `share` | 14번이 12번으로 넘겼는데 12번이 안 적었다. 공유 링크를 만들어 보내는 일이다 |
| 공유 화면 조각 넷(`share_estimate_view` · `share_estimate_body` · `share_drawing_body` · `drawing_mobile_v2_gallery`) | 파일 · 공유(12) `share` | 손님이 여는 화면이다. 협력사 도면 화면은 빌려 쓴다 |
| `static/js/drawing/partner-option-review.js` | 도면(19) `drawing_detail` | 도면 상세만 싣는다. 5번이 넘겼는데 19번이 안 적었다 |
| `foms/services/image_margin_trim.py` | 도면(19) `drawing_wizard` | 도면 만들기 주소만 부른다. 12번이 넘겼는데 19번이 안 적었다 |
| 생산 폴더의 펜 · 도면 요청 23개(파이썬 11 · 스크립트 11 · CSS 1)와 `foms-production-pen.js` | 생산(17) `production_marks` · `production_screen` | 이미 정해 주신 것. 17번 표에 없어서 새로 넣었다 |
| `tablet-domain-sheets.js` · `foms-floor-alarm.js` | 생산(17) `production_screen` | 싣는 곳이 거의 생산이다. 15번은 공용 틀로 보았다 |
| `erp_actions/` 전부와 `foms/api/erp_actions.py` | 주문(20) `order_inbox` | 20번 표가 이름을 거의 다 적었고 주문을 저장하는 곳이다. `notify.py` · `notice_retry.py` 둘은 8 · 20번이 AI 직원으로 미뤘으나 11번이 안 받았다. 한 묶음이라 함께 둔다 |
| `user-notif-choice.{js,css}` | 관리자(3) `company_admin` | 사용자 고치기 화면만 싣는다 |
| 채널톡 통로 넷(`channel_client` · `channel_send` · `channel_memo` · `channel_token_cache`) · `wam_error.html` · 작은 창 CSS 다섯 | 공용 틀(21), 옛 자리 | 9번이 21번으로 넘겼는데 21번이 안 적었다. 여덟 구역이 통로를 쓴다. `foms/core/channeltalk.py` 문이 이미 이 파일을 부른다 |
| `channel_mark.html` · `foms-channel-mark.css` | 공용 틀(21) `frame` | 실측 · 주문 · 현황판이 함께 쓴다 |
| `foms/services/graft_flags.py` · `foms/persistence/graft/*` · `graft-cells.{js,css}` | 공용 틀(21) | 10번은 21번으로, 21번은 11번으로 미뤘다. 켜고 끄는 값은 여섯 구역이 부르고 스크립트와 CSS 는 모든 화면에 실린다 |
| 첨부 미리 보기 다섯 · `inspect-photo-{open,viewer}.js` · 사진 크게 보기 · 찍기 · 올리기 막대 | 공용 틀(21) `frame` | 12번과 21번이 서로 미뤘다. 셋 이상 구역이 싣는다. `attachment-preview-modal-bridge.js` 는 시공만 싣지만 한 벌이라 함께 둔다 |
| `erp_mobile_queue_card_v2.html` · `mobile_queue_pager.html` · `foms_master_list.html` | 공용 틀(21) `frame` | 21번은 "현황판만 쓴다"고 적었지만 세어 보니 시공 · 실측 · AS · 도면도 쓴다. 카드 CSS 도 이미 21번 것이다 |
| 주소와 좌표 열둘(`foms/api/address.py` · `foms/services/common/{address_*,geocode_config}.py` · `foms/services/geocode_*.py` · `order_geocode*.py`) | 공용 틀(21) `core` | 14번이 넘겼는데 21번이 안 적었다 |
| `foms/services/sales_commission/{settings,links,link_hook,names}.py` | 공용 틀(21) `core` | 알림 · 주문 · 도면 · 생산이 함께 읽는다 |
| `foms/services/installer_pay/workbook_writer.py` | 수당(6) `crew_pay` | 6번은 공용 틀로 보냈으나 쓰는 구역이 수당과 출고 둘뿐이다 |
| `storage.py` · `storage_paths.py` · `cpu_offload.py` · `attachment_visibility.py` | 공용 틀(21) `core` | 거의 모든 구역이 쓴다 |
| `wdcalculator_db.py` · `wdcalculator_models.py` | 공용 틀(21), 옛 자리 | 13번과 21번이 서로 미뤘다. DB 연결과 표 정의는 옮기지 않는다 |
| 견적과 주문 연결 도구 셋 · `audit_wdc_link_cleanup.py` | 공용 틀(21), 옮기지 않음 | 정리 스크립트와 시험만 부른다. 마지막 하나는 지울 후보다 |
| `as_installer.py`(services/construction) · `as_tab_access.py` · `order_as_owner_view.py` · `partner_scope.py` · `partner_order_filter.py` · 프리랜서 주문 권한 둘 | 공용 틀(21) | 여러 구역이 부르는 판정이다 |
| 모든 화면에 실리는 도면 · 시공 · AS CSS 와 `foms-drawing-alert.js` | 공용 틀(21) `frame` | 전역 묶음에 들어 있어 스위치로 가를 수 없다 |
| `kma` 셋 · `calendar_month_photos.py` · `foms-call-log.css` · `foms-v2-cs-hero.css` · `tablet-bulk-select.js` | 현황판(4) `board` | 현황판만 쓴다(사진 고르기 함수 하나는 협력사 달력도 빌린다) |
| AI 직원 화면(`templates/brain/ds/agents.html` · `agents_*` · `ds-agents*`) | 회사 지식(10) `knowledge` | 10번과 11번 계획이 같은 말을 했다. 회사 지식 화면 안의 탭이다. 셈은 11번 `ai_staff` 가 한다 |

## 3. 옮길 표에서 고친 것 (4~18번, 이미 고쳤다)

줄 번호는 고치기 전 것이다.

| 표 | 뺀 것 | 어디로 |
|---|---|---|
| `assistant/R11-m0.json` | 새 파일 넷 `foms/areas/drawing_agent/*`(1096~1125줄쯤)과 `drawing_agent_bp.route` | 19번 `R19-m0.json` 에 이미 있다 |
| `assistant/R11-m0-split.json` | 새 파일 여섯 `foms/areas/drawing_agent/*`(2177~2276줄쯤)과 `drawing_agent_bp.route` | 위와 같다 |
| `notices/R8-k1.json` | 새 파일 둘 `alimtalk/{queries,service}/link_sms.py` | 12번 `R12-s1.json` 에 이미 있다 |
| `notices/R8-n2.json` | 새 파일 `notify/service/recipient_ids.py`. 부르는 곳은 `foms.core.notify_people` 로 돌렸다 | `core/notify-people.json` 에 이미 있다 |
| `notices/R8-n2.json` | `realtime_notifications.py:*` 를 이름 여섯 개로 풀고 방 손잡이와 방 이름을 뺐다 | 21번이 실시간 문을 만들 때 넣는다 |
| `construction/R7-h2.json` · `R7-home.json` | 새 파일 둘 `construction_home/service/{as_visit_drawings,my_drawings}.py` | 21번 표에 새로 넣는다(4절) |

새로 맡은 파이썬 파일은 구역마다 표 한 장에 모았다. 옛 파일 하나를 새 파일 하나로 옮기는 표라서 층을 나누는 일은 구역 총괄이 한다.

| 새 표 | 새 파일 |
|---|---|
| `board-search/R4-added.json` | 1 |
| `crew-pay/R6-added.json` | 3 |
| `construction/R7-added.json` | 3 |
| `notices/R8-added.json` | 12 (관리자 알림 보내기 화면 주소 둘도 여기 있다) |
| `files/R12-added.json` | 3 |
| `measurement/R14-added.json` | 5 |
| `shipment/R15-added.json` | 2 |
| `production/R17-added.json` | 11 |

고친 표와 새 표 모두 `move_code.py` 미리 보기가 종료 0 이다. 두 구역이 같은 새 파일을 만들거나 같은 옛 이름을 두 구역으로 보내는 곳은 0 이다(현황판과 알림의 나눠 갖는 파일은 이름으로 갈려 있다).

## 4. 구역 총괄이 고칠 표 (19 · 20 · 21번)

### 20번 표에서 뺄 것 → 19번 표에 넣을 것
| 표 | 줄 | 새 파일 | 19번의 새 자리 |
|---|---|---|---|
| `R20-k1.json` · `area-order_lookup.json` | 65~81 | `order_lookup/routes/blueprint.py`(이름 12) | `drawing_detail/routes/blueprint.py` |
| 같은 두 표 | 82~102 | `order_lookup/service/blueprint.py`(이름 16) | `drawing_detail/service/blueprint.py` |
| 같은 두 표 | 103~109 | `order_lookup/queries/blueprint.py`(이름 2) | `drawing_detail/queries/blueprint.py` |
| `R20-u1.json` · `area-order_upkeep.json` | 109~118 | `order_upkeep/queries/blueprint_backfill.py`(이름 5) | `drawing_detail/queries/blueprint_backfill.py` |
| 같은 두 표 | 119~125 | `order_upkeep/service/blueprint_backfill.py`(이름 2) | `drawing_detail/service/blueprint_backfill.py` |
| `R20-k2.json` | 65~94 | `keep_calling` 서른 줄이 `foms.areas.order_lookup.*.blueprint` 를 가리킨다 | 서른 줄을 지운다(옛 자리에서 부른다) |

다른 20번 표들의 `drop_decorators` 에 `erp_orders_blueprint_bp.route` 가 남아 있지만 떼어 낼 것이 없으면 아무 일도 안 하니 그대로 두어도 된다. 작업 R20-k1 · R20-u1 · R20-w1 의 `old_files` 에서도 두 파일을 뺀다.

### 19번 표에 더 넣을 것
- `foms/services/image_margin_trim.py:*` → `foms/areas/drawing_wizard/service/image_margin_trim.py`

### 21번 표에 새로 넣을 것
- 두 도면 파일: `foms/services/construction/as_visit_drawings.py:*` · `my_drawings.py:*`
- 주소와 좌표 열둘, 저장소 넷, 수수료 이름과 요율 넷, 판정 도구 일곱(`partner_scope` · `partner_order_filter` · `as_installer` · `as_tab_access` · `order_as_owner_view` · 프리랜서 주문 권한 둘), 출고 설정 하나
- 나눠 갖는 파일의 21번 몫: `list_thumb.py` 의 주소 짓기, `files/routes.py` 의 주소 짓기 셋(둘은 `foms/core/files.py` 에 이미 있다), `estimate_service.py` 의 돈 읽기와 담당 전화, `estimate_defaults.py` 의 회사 정보, `erp_map.py:api_erp_users_list`, `realtime_notifications.py` 의 손잡이와 방 이름
- 옛 자리에 두는 것(표가 필요 없다): 채널톡 통로 넷, `graft_flags.py`, `wdcalculator_db.py`, DB 표 정의, 견적과 주문 연결 도구

## 5. 구역별 크기

옛 제품 코드만 셌다. 이미 만든 새 코드(`foms/areas` · `foms/core` · `frontend`)는 뺐다. 나눠 갖는 파일은 먼저 적힌 구역에 넣었다.

| 번호 | 구역 | 파일 | 줄 | 계획서가 적은 줄 | 다른 까닭 |
|---|---|---|---|---|---|
| 1 | 정산 | 32 | 17,151 | — | 새 코드는 뺐다. 계획서에 옛 줄 수가 없다 |
| 2 | 완료 | 27 | 6,784 | — | 위와 같다 |
| 3 | 관리자 · 기록 | 37 | 6,050 | 6,400 | 계획서는 '새로 지을 옛 코드' 어림이다. `auth/routes.py` 의 사용자 관리 710줄쯤이 21번 줄에 들어가 있다 |
| 4 | 현황판 · 검색 | 56 | 12,721 | — | 계획서에 합계가 없다. 처음 센 16,956줄에서 공용 틀 · 주문으로 간 것을 뺐다 |
| 5 | 협력사 | 146 | 18,549 | 18,499 | 요청 판이 출고로 가고 제품 옵션 CSS 가 들어와 거의 같다 |
| 6 | 수당 · 시공비 | 135 | 23,715 | — | 계획서에 합계가 없다(작업표로는 24,735줄). 정산 화면 하나와 수수료 이름 · 요율 넷이 나가고 프리랜서 설정 다섯이 들어왔다 |
| 7 | 시공 | 73 | 17,047 | 17,034 | 도면 고르기 둘이 나가고 AS 보내기 등 넷이 들어왔다. 차이 13줄 |
| 8 | 알림 | 99 | 22,562 | — | 계획서는 2만 줄쯤이라고 했다. 서로 미룬 알림 열다섯 남짓(2,681줄)이 들어왔다 |
| 9 | 채널톡 | 29 | 6,456 | 6,456 | 직원방 글로 주문을 만드는 기능까지 넣은 수와 같다 |
| 10 | 회사 지식 | 271 | 41,535 | 41,406 | 패키지 머리글과 벡터 파일 129줄이 더 들어왔다 |
| 11 | 상담 AI · AI 직원 | 188 | 37,967 | 38,689 | AI 도면팀원 넷(675줄)이 도면으로 갔다 |
| 12 | 파일 · 공유 링크 | 50 | 11,541 | 8,987 | 계획서는 옮길 이름의 줄만 셌고 여기서는 파일을 통째로 셌다. 지방 공유 자동 보내기와 공유 화면 조각 1,106줄도 들어왔다 |
| 13 | 견적 계산기 | 42 | 22,422 | 22,200쯤 | 계획서는 어림이다. 템플릿 조각을 빠짐없이 넣었다 |
| 14 | 실측 | 80 | 31,462 | 31,300쯤 | 작업표로는 31,375줄인데 그 가운데 틀 템플릿 · 주문 파일 1,973줄은 남의 것이다. 단추 둘과 출고 · AS 지도, 지방 출고 내보내기가 들어왔다 |
| 15 | 출고 | 121 | 28,402 | 29,827 | 계획서는 처음 목록 그대로 센 수다. 포장 · 다시 만들기 · 알림 넷 · 출고 설정이 나가고 요청 판 등이 들어왔다 |
| 16 | AS | 67 | 23,268 | 22,762 | 도면과 서로 미룬 스크립트 하나(296줄)와 아무도 안 적은 CSS 둘(185줄)이 들어왔다 |
| 17 | 생산 | 305 | 52,509 | 46,700쯤 | 펜 · 도면 요청 파일이 들어왔다(작업표보다 5,929줄 많다) |
| 18 | 네이버 | 44 | 41,674 | 42,000쯤 | 거의 같다 |
| 19 | 도면 | 232 | 63,031 | 56,254 | 계획서의 파이썬 19,066줄은 옮길 이름만 센 것이고 여기서는 파일을 통째로 셌다(25,626줄). 도면 파일 칸 등 1,121줄이 들어왔다 |
| 20 | 주문 | 255 | 78,213 | 69,465쯤 | 계획서의 파이썬 30,578줄은 옮길 이름만 센 것이고 여기서는 파일을 통째로 셌다(38,918줄). 화면 줄은 거의 같다 |
| 21 | 공용 틀 · 로그인 | 341 | 75,251 | 55,700쯤 | 계획서 목록에 없던 파일 가운데 여러 구역이 21번으로 넘긴 것이 들어왔다. 6절 21번에게 전할 말에 적었다 |
| | 합계 | 2,630 | 638,310 | | 바깥 코드 10개는 따로 |

## 6. 구역 총괄에게 전할 말

### 정산(1번)에게

- `templates/cs/partials/settlement_dashboard_body.html` 은 정산 것으로 두었다. 6번은 수당 탭을 끼우는 줄만 고친다.
- 옛 파일은 지우는 창까지 그대로 둔다. 새로 할 일은 없다.

### 완료(2번)에게

- `cs_complete_service.py` 의 뒷일 함수는 주문(20번)이 갖는다. 완료는 지금처럼 빌려 쓴다.

### 관리자 · 기록(3번)에게

- 프리랜서 설정 다섯은 수당(6번)이 가져갔다. `admin_notifications` 와 `/admin/api/users` 는 알림(8번)이 가져갔다. `foms/web/admin/routes.py` 에서는 관리자 첫 화면과 메뉴 저장 둘만 옮긴다.
- 사용자 고치기 화면의 `user-notif-choice.{js,css}` 는 3번 것이다. 8번이 3번으로 넘겼다.
- `audit_as_axis_drift.py` · `legacy_attachment_audit.py` 는 운영 점검 주소가 읽는 도구라 3번 `operations` 에 두었다.
- 스위치 화면과 옛 틀은 공용 틀 줄에 적어 두었을 뿐, 계획대로 아무도 옮기지 않는다.

### 현황판 · 검색(4번)에게

- `erp_mobile_queue_card_v2.html` · `mobile_queue_pager.html` · `foms_master_list.html` 은 공용 틀(21번)로 갔다. 시공 · 실측 · AS · 도면도 쓴다. 새 현황판은 이 셋을 빌려 쓰고 베끼지 않는다.
- 날씨 셋(`kma`), 달력 사진 고르기, 전화 기록 CSS, 첫 화면 CSS, 태블릿 여럿 고르기는 4번 것이다. 계획서의 '넣는 것' 넷에 이것도 더해 달라.
- 새 표 `board-search/R4-added.json`(새 파일 하나)이 생겼다.

### 협력사(5번)에게

- 출고 일정판의 협력사 요청 판은 출고(15번)가 만든다. 희망일을 받아들이거나 되돌리면 협력사에 알리는 일은 지금처럼 5번 코드를 부른다.
- `partner_push.py` 는 알림(8번)이 옮긴다. 옛 이름은 그대로 남으니 `partners/notify.py` 는 옛 자리에서 부른다.
- `partner-option-review.js` 는 도면(19번)이 옮긴다.
- 작업 R5-z2 의 `partner_scope.py` 와 R5-c0 의 `area_switch.py` · `new_areas.py` 는 공용 틀 것이다. 고칠 것이 있으면 `needs.tsv` 에 적는다.
- 옮길 표에도 작업표에도 없던 파일이 1개 50줄이다. 맞는 작업에 넣어 달라:
  `static/css/components/foms-item-options.css`

### 수당 · 시공비(6번)에게

- 프리랜서 설정 다섯(주소 넷)을 6번 `commission` 이 맡는다. 새 표 `crew-pay/R6-added.json` 에 넣었다. 화면(템플릿 · js · css)은 작업을 하나 더 만들어야 한다.
- `workbook_writer.py` 는 6번이 옮긴다. 출고 목록 내려받기도 부르니 옛 이름을 남긴다.
- 수수료 이름과 요율 네 파일(`settings` · `links` · `link_hook` · `names`)은 공용 틀(21번)이 옮긴다.
- 작업 R6-x1 의 `settlement_dashboard_body.html` 은 정산 파일이다. 탭을 끼우는 줄은 정산 새 화면(`templates/settlement/body.html`)에 부탁한다.
- 옮길 표에도 작업표에도 없던 파일이 5개 556줄이다. 파이썬은 새 표에 넣었으니 작업표에도 적어 달라:
  `foms/api/admin/sales_freelancers.py` · `foms/web/admin/sales_freelancers.py` · `static/css/contexts/admin/sales-freelancers.css` · `static/js/admin/sales-freelancers.js` · `templates/admin/sales_freelancers.html`

### 시공(7번)에게

- 도면 고르기 둘(`as_visit_drawings.py` · `my_drawings.py`)은 공용 틀(21번)이 옮긴다. 표 `R7-h2` · `R7-home` 에서 뺐으니 새 코드는 옛 자리에서 부른다. `drawing_glance.py` 는 7번에 그대로 있다.
- 새로 맡는 것: `as_construction_push.py`(construction_work) · `as_installer_done.py`(as_installer) · `as_open_label.py`(construction_home). 새 표 `construction/R7-added.json` 에 넣었다.
- `as_installer_done.py` 는 AS 회차 표와 AS 화면도 부른다. 옛 이름을 남긴다.
- `remake_report_sheet.html` 은 생산(17번)이 옮긴다. R7-h3 에서는 끼우는 줄만 본다.
- 옮길 표에도 작업표에도 없던 파일이 4개 160줄이다. 파이썬은 새 표에 넣었으니 작업표에도 적어 달라:
  `foms/api/cs/as_construction_push.py` · `foms/services/orders/as_installer_done.py` · `foms/services/orders/as_open_label.py` · `static/js/foms/as-photo-input.js`

### 알림(8번)에게

- 새로 맡는 알림 파일 열한 개와 관리자 알림 보내기 화면의 주소 둘을 새 표 `notices/R8-added.json` 에 넣었다. 출고 바뀜 알림 묶음은 세션에 거는 손잡이가 있으니 사본이 둘 돌아 두 번 보내지 않게 스위치 없이 한 번에 바꾼다.
- `share_sms_fallback.py` 는 파일 · 공유(12번)가 옮긴다. 표 `R8-k1` 에서 뺐다. 작업 R8-k1 의 `old_files` 에서도 빼 달라.
- 받을 사람 고르기(`resolve_notification_recipient_user_ids`)는 `foms/core/notify_people.py` 에 이미 있다. 표 `R8-n2` 에서 뺐다.
- 실시간 보내기는 이름 여섯 개만 옮긴다. 방에 붙이는 손잡이와 방 이름은 공용 틀(21번) 몫이다.
- `cs_draft_link.py` · `open_path.py` · 도면 마감 셋은 8번 표에 있는 그대로 8번 것이다.
- 긴급 호출 넷은 `alerts` 화면 작업에 넣어 달라.
- 옮길 표에도 작업표에도 없던 파일이 15개 2,666줄이다. 파이썬은 새 표에 넣었으니 작업표에도 적어 달라:
  `foms/services/notifications/brain_ask_push.py` · `foms/services/notifications/brain_change_notice.py` · `foms/services/notifications/drawing_factory_request_push.py` · `foms/services/notifications/drawing_handoff_due.py` · `foms/services/notifications/link_target_shipment.py` · `foms/services/notifications/measure_same_day.py` · `foms/services/notifications/measure_same_day_payload.py` · `foms/services/notifications/partner_push.py` · `foms/services/notifications/shipment_change.py` · `foms/services/notifications/shipment_change_items.py` · `foms/services/notifications/shipment_load_change.py` · `static/js/foms/foms-urgent-keytrap.js` · `static/js/foms/urgent-call.js` · `static/js/foms/urgent-sound.js` · `templates/partials/shared/urgent_call.html`

### 채널톡(9번)에게

- 채널톡 통로 넷과 작은 창 바탕(오류 화면 · CSS 다섯)은 공용 틀(21번)이 옛 자리에 그대로 둔다. 9번은 `foms/core/channeltalk.py` 문으로 부른다.
- 보내기 확인 창 넷은 주문(20번)이 옮긴다. 시공팀 AS 접수 보내기(`as_construction_push.py`)는 시공(7번)이 옮긴다.
- 작업 R9-w1 이 고치는 `foms/services/jobs/tasks.py` 는 공용 틀 파일이다. 부르는 한 줄은 21번에 부탁한다.

### 회사 지식(10번)에게

- AI 직원 화면(`agents.html` 과 그 조각 · 스크립트 · CSS)은 10번이 옮긴다. 화면에 보일 값은 11번이 `ai_staff` 의 service 로 내준다.
- 회사 지식의 알림 둘(`brain_ask_push.py` · `brain_change_notice.py`)은 알림(8번)이 옮긴다.
- 켜고 끄는 값(`graft_flags.py`)과 AI 칸 스크립트 · CSS 는 공용 틀 것이다. `foms/web/brain.py` 에서는 화면 주소 넷만 옮긴다.
- 옮길 표에도 작업표에도 없던 파일이 1개 86줄이다. 파이썬은 새 표에 넣었으니 작업표에도 적어 달라:
  `foms/persistence/brain/vectors.py`

### 상담 AI · AI 직원(11번)에게

- AI 도면팀원은 도면(19번)이 옮긴다. 표 `R11-m0` 과 `R11-m0-split` 에서 뺐다. 폴더 `drawing_agent` 와 스위치, 작업 R11-d1 을 빼고 R11-c0 · R11-m0 · R11-w1 · R11-t1 에서 그 몫을 덜어 달라. 새 파일은 177개가 아니라 173개다.
- `erp_actions/` 는 모두 주문(20번)이 옮긴다. 등록부(`registry.py`)를 11번이 가장 많이 부르니, 20번이 이름을 남기는지 함께 확인한다.
- AI 칸의 표(`persistence/graft`)와 켜고 끄는 값은 공용 틀 것이다.
- 상담 작은 창의 스크립트 셋 · 템플릿 · CSS 는 11번 것이고 옛 자리에 그대로 둔다. 작업표에 '옮기지 않음'으로 적어 달라.
- 옮길 표에도 작업표에도 없던 파일이 5개 908줄이다. 맞는 작업에 넣어 달라:
  `static/css/contexts/cs/cs-wam.css` · `static/js/cs-agent/wam-draft.js` · `static/js/cs-agent/wam-graft.js` · `static/js/cs-agent/wam-handoff.js` · `templates/cs/cs_agent_wam.html`

### 파일 · 공유 링크(12번)에게

- 새로 맡는 것: 지방 공유 자동 보내기 둘(`share`) · 도면 칸 올리기 확인(`attachments`). 새 표 `files/R12-added.json` 에 넣었다. 공유 화면 조각 넷은 화면 작업 R12-s3 에 함께 넣는다.
- 지방 공유 자동 보내기의 워커 함수는 `tools/ops/run_domain_side_effect_outbox.py` 가 부른다. 옛 이름을 남긴다.
- 문자 보내기 워커(`share_sms_fallback.py`)는 12번 표에만 남았다.
- 크게 보기 · 사진 찍기 · 올리기 막대 · 첨부 미리 보기와 저장소 넷은 공용 틀(21번)이다. `list_thumb.py` 는 그림 만들기만 옮기고 주소 짓기는 21번이 옮긴다.
- 작업 R12-w1 의 `sidefx_worker.py` · `jobs/tasks.py`, R12-s4 의 `erp_order_js.html` 은 남의 파일이다. 부탁할 줄을 `needs.tsv` 에 적는다.
- 옮길 표에도 작업표에도 없던 파일이 8개 1,082줄이다. 파이썬은 새 표에 넣었으니 작업표에도 적어 달라:
  `foms/api/attachments.py` · `foms/api/files/blueprint.py` · `foms/services/files/drawing_upload_guard.py` · `foms/services/orders/regional_auto_share.py` · `foms/services/orders/regional_auto_share_worker.py` · `templates/drawing/partials/drawing_mobile_v2_gallery.html` · `templates/orders/partials/share_drawing_body.html` · `templates/orders/partials/share_estimate_body.html`

### 견적 계산기(13번)에게

- `wdcalculator_db.py` · `wdcalculator_models.py` 는 공용 틀이 옛 자리에 둔다. 작업 R13-c0 에서 고칠 것이 있으면 부탁한다.
- `estimate_service.py` 의 돈 읽기와 실측 담당 전화, `estimate_defaults.py` 의 회사 정보는 공용 틀, 빈 칸 글자 셋은 주문 것이다. 표에는 이미 빠져 있다.
- 작업 R13-j5 · R13-e1 이 적은 템플릿 넷의 길은 `templates/wdcalculator/partials/` 아래다.

### 실측(14번)에게

- 새로 맡는 것: 도면으로 넘기는 단추(`drawing_transfer_cta.py` 와 js) · 완료 단추(js · css) · 출고 지도 · AS 지도 · `map_snapshot.py` 의 AS 함수. 파이썬은 새 표 `measurement/R14-added.json` 에 넣었다. 지도 파일 전부가 `site_map` 하나로 모였다.
- `drawing_transfer_cta.py` 는 주문 고치기 화면과 완료 규칙도 부른다. 옛 이름을 남긴다.
- 지방 출고 내보내기 스크립트(584줄)를 `regional` 화면 작업에 넣어 달라.
- 주소와 좌표 열둘은 공용 틀이 옮긴다. 그 전에는 옛 자리에서 부른다.
- `/erp/api/users` 는 공용 틀 몫이다. 작업 R14-f1 · R14-m2 · R14-c0 의 틀 템플릿과 `foms/api/orders/__init__.py` 는 남의 파일이니 고칠 줄만 부탁한다.
- 옮길 표에도 작업표에도 없던 파일이 12개 1,398줄이다. 파이썬은 새 표에 넣었으니 작업표에도 적어 달라:
  `foms/api/cs/as_map.py` · `foms/api/shipment/ship_map.py` · `foms/services/measurement/drawing_transfer_cta.py` · `static/css/measurement/complete-order-btn.css` · `static/js/measurement/complete-order-btn.js` · `static/js/measurement/drawing-transfer-btn.js` · `static/js/measurement/regional-shipping-export.js` · `static/js/runtime/common_utils.js` · `templates/measurement/dashboard.html` · `templates/measurement/layout.html` · `templates/measurement/partials/scheduler_count_badges.html` · `templates/partials/shared/js_chains/measurement-entry.html`

### 출고(15번)에게

- 협력사 요청 판 여덟 개를 15번 `ship_board` 가 맡는다. 파이썬 둘은 새 표 `shipment/R15-added.json` 에 넣었다.
- `remake-board.css` 는 생산(17번) 것이다. 작업 R15-b4 에서 뺀다. 포장과 알림 묶음 넷, `erp_shipment_settings.py`(R15-x1)도 15번 것이 아니다.
- `ship_map.py` 는 실측(14번)이 옮긴다. `load_text.py` 는 이름만 다시 내보내는 파일이라 옛 자리에 둔다.
- 옮길 표에도 작업표에도 없던 파일이 15개 831줄이다. 파이썬은 새 표에 넣었으니 작업표에도 적어 달라:
  `foms/api/shipment/partner_request.py` · `foms/services/partners/request_board.py` · `foms/services/shipment/load_text.py` · `static/js/shipment/partner-request-board.js` · `static/js/shipment/tablet-prb-drop.js` · `templates/partials/shared/css_bundles/foms-load-split.html` · `templates/shipment/partials/dashboard_scripts.html` · `templates/shipment/partials/partner_request_board.html` · `templates/shipment/partials/partner_request_chip.html` · `templates/shipment/partials/partner_request_drop_button.html` · `templates/shipment/partials/shipment_phone_drawings.html` · `templates/shipment/partials/shipment_phone_head.html` · `templates/shipment/partials/shipment_phone_mine.html` · `templates/shipment/partials/shipment_phone_rows.html` · `templates/shipment/partials/shipment_phone_search.html`

### AS(16번)에게

- AS 시공자 화면과 `as_construction_push.py` · `as_installer_done.py` 는 시공(7번)이 옮긴다. `as_map.py` 와 AS 지도 함수는 실측(14번)이 옮긴다.
- `as-dashboard-drawing-request.js`(296줄)는 16번 것이다. AS 화면만 싣는다. 스크립트 작업에 넣어 달라.
- 작업 R16-s2 · R16-s3 이 적은 CSS 여섯 개의 길이 틀렸다. `static/css/foms-as-*.css` 가 아니라 `static/css/components/foms-as-*.css` 다.
- 옮길 표에도 작업표에도 없던 파일이 3개 481줄이다. 맞는 작업에 넣어 달라:
  `static/css/components/foms-as-drift-banner.css` · `static/css/components/foms-as-round-images.css` · `static/js/cs/as-dashboard-drawing-request.js`

### 생산(17번)에게

- 생산 폴더의 펜 · 도면 요청 파일은 17번이 옮긴다. 계획서 36줄의 "도면으로 보낸다"를 고쳐 달라. 파이썬 열하나는 새 표 `production/R17-added.json` 에 넣었다. 스크립트 열둘과 `pen-record.css` 는 화면 작업을 하나 더 만들어야 한다.
- 펜 스크립트는 도면 최종 펜 화면도 싣는다. 19번이 옛 자리에서 부르니 옮긴 뒤에도 옛 파일을 남긴다.
- `remake-board.css` · `remake_report_sheet.html` · `tablet-domain-sheets.js` · `foms-floor-alarm.js` 도 17번이다. `tablet-domain-sheets.js` 는 출고 화면도 싣는다.
- 작업 R17-z1 의 `order_mutation_policy.py` 는 주문 파일이다. 고칠 줄만 부탁한다.
- 옮길 표에도 작업표에도 없던 파일이 26개 5,748줄이다. 파이썬은 새 표에 넣었으니 작업표에도 적어 달라:
  `foms/api/production/drawing_notes.py` · `foms/api/production/drawing_request.py` · `foms/api/production/pen_log.py` · `foms/api/production/pen_rec.py` · `foms/services/production/drawing_arrival.py` · `foms/services/production/drawing_item_link.py` · `foms/services/production/drawing_note_write.py` · `foms/services/production/drawing_notes_read.py` · `foms/services/production/pen_record.py` · `foms/services/production/request_pen_copy.py` · `foms/services/production_drawing_gate_display.py` · `static/css/contexts/production/pen-record.css` · `static/js/foms/foms-floor-alarm.js` · `static/js/foms/tablet-domain-sheets.js` · `static/js/production/foms-production-drawing-request.js` · `static/js/production/foms-production-pen-erase.js` · `static/js/production/foms-production-pen-ink.js` · `static/js/production/foms-production-pen-live.js` · `static/js/production/foms-production-pen-mag-fwd.js` · `static/js/production/foms-production-pen-mag.js` · `static/js/production/foms-production-pen-native.js` · `static/js/production/foms-production-pen-owners.js` · `static/js/production/foms-production-pen-rec.js` · `static/js/production/foms-production-pen-touch.js` · `static/js/production/foms-production-pen-white.js` · `static/js/production/foms-production-pen.js`

### 네이버(18번)에게

- 바뀐 것이 없다. 네이버 창 스크립트 둘(`erp-naver-coupon.js` · `erp-naver-dock.js`)과 발송 띠는 계획대로 18번 것이다. 20번의 넓은 묶음 작업(R20-m1)이 이 둘을 건드리지 않는지 확인한다.

### 도면(19번)에게

- AI 도면팀원 넷과 화면은 19번이 옮긴다. 11번이 폴더째 뺐으니 이름을 바꾸지 않아도 된다.
- 도면 파일 칸(`erp_orders_blueprint.py` · `blueprint_projection.py`)을 19번이 맡는다. 20번 표의 다섯 새 파일을 `drawing_detail` 로 옮겨 적는다(4절).
- `image_margin_trim.py` 와 `partner-option-review.js` 를 새로 맡는다.
- 생산 폴더의 펜 · 도면 요청은 계획대로 17번 것이다.
- 전역 묶음에 든 도면 CSS 와 알림 스크립트는 공용 틀 것이다. 새 화면은 그것을 그대로 쓴다.
- `drawing_handoff_due.py` · `drawing_factory_request_push.py` 는 알림(8번)이 옮긴다.
- 옮길 표에도 작업표에도 없던 파일이 4개 1,086줄이다. 맞는 작업에 넣어 달라:
  `foms/api/erp_orders_blueprint.py` · `foms/services/image_margin_trim.py` · `foms/services/orders/blueprint_projection.py` · `static/js/drawing/partner-option-review.js`

### 주문(20번)에게

- 도면 파일 칸 두 파일을 표 다섯 장에서 뺀다(4절에 줄 번호가 있다). 작업 R20-k1 · R20-u1 · R20-w1 도 함께 고친다.
- `erp_actions/notify.py` · `notice_retry.py` 를 20번이 맡는다. 표에 `order_inbox/service/` 로 두 줄을 더한다. 11번이 `notify.py` 를 부르니 옛 이름을 남긴다.
- 주문 저장 규칙 폴더를 통째로 적은 작업(R20-m0 · R20-m1 · R20-y1)의 `foms/services/orders/*` · `static/js/orders/*` 에는 AS · 도면 · 생산 · 공유 · 네이버 파일이 섞여 있다. `python -X utf8 tools/qa/areas.py --list "주문"` 에 나온 파일만 다룬다.
- `cs_complete_service.py` 는 뒷일 함수까지 20번 것이다.
- 옮길 표에도 작업표에도 없던 파일이 4개 361줄이다. 맞는 작업에 넣어 달라:
  `foms/services/erp_actions/notice_retry.py` · `foms/services/erp_actions/notify.py` · `foms/services/erp_policy.py` · `static/css/orders/erp-construction-only.css`

### 공용 틀 · 로그인(21번)에게

- 아무도 안 적었거나 구역들이 21번으로 넘겼는데 표에 없던 파일이 많다. 옮길 것은 4절 '21번 표에 새로 넣을 것'에 모았다. 나머지는 모든 화면에 실리는 CSS · 스크립트와 틀 조각이라 `frame` 작업에 나눠 넣는다.
- 보안 운영 도구 · DB 표 · 견적과 주문 연결 도구 · 채널톡 통로는 옮기지 않는다.
- `graft_flags.py` 를 상담 AI 로 보낸다고 적은 것과, 휴대폰 목록 카드를 현황판 것이라 적은 것을 고쳐 달라. 쓰는 곳을 세어 보니 둘 다 여러 구역이 쓴다.
- 실시간 문을 만들 때 `realtime_notifications.py` 의 손잡이와 방 이름을 가져간다.
- 옮길 표에도 작업표에도 없던 파일이 66개 13,602줄이다. 맞는 작업에 넣어 달라:
  `foms/api/address.py` · `foms/services/attachment_visibility.py` · `foms/services/auth/freelancer_order_rights.py` · `foms/services/auth/freelancer_orders.py` · `foms/services/auth/partner_scope.py` · `foms/services/common/address_ai_ops_loader.py` · `foms/services/common/address_converter.py` · `foms/services/common/address_query.py` · `foms/services/common/address_region.py` · `foms/services/common/geocode_config.py` · `foms/services/common/partner_order_filter.py` · `foms/services/construction/as_installer.py` · `foms/services/construction/as_tab_access.py` · `foms/services/construction/as_visit_drawings.py` · `foms/services/construction/my_drawings.py` · `foms/services/erp_shipment_settings.py` · `foms/services/files/cpu_offload.py` · `foms/services/files/storage_paths.py` · `foms/services/geocode_candidates.py` · `foms/services/geocode_delivery_handler.py` · `foms/services/geocode_helpers.py` · `foms/services/geocode_retry.py` · `foms/services/order_geocode.py` · `foms/services/order_geocode_outbox.py` · `foms/services/orders/order_as_owner_view.py` · `foms/services/sales_commission/link_hook.py` · `foms/services/sales_commission/links.py` · `foms/services/sales_commission/names.py` · `foms/services/sales_commission/settings.py` · `foms/services/storage.py` · `static/css/components/foms-as-camera.css` · `static/css/components/foms-channel-mark.css` · `static/css/components/foms-drawing-alert.css` · `static/css/components/foms-drawing-mobile-card.css` · `static/css/components/foms-drawing-mobile.css` · `static/css/components/foms-graft-cells.css` · `static/css/components/foms-lightbox.css` · `static/css/foms/photo-capture.css` · `static/css/foundation/erp-pro/14-drawing-ok-scope.css` · `static/css/foundation/foms-tablet-as-compare.css` · `static/css/foundation/foms-tablet-construction.css` · `static/css/foundation/foms-tablet-drawing-detail.css` · `static/css/foundation/foms-tablet-drawing-gallery.css` · `static/js/common/inspect-photo-open.js` · `static/js/common/inspect-photo-viewer.js` · `static/js/foms/as-kind-toggle.js` · `static/js/foms/attachment-preview-modal-bridge.js` · `static/js/foms/attachment-preview-zoom.js` · `static/js/foms/erp-attachment-preview-open.js` · `static/js/foms/foms-drawing-alert.js` · `static/js/foms/graft-cells.js` · `static/js/foms/lightbox.js` · `static/js/foms/partner-order-filter.js` · `static/js/foms/photo-capture.js` · `static/js/runtime/save-image.js` · `static/js/runtime/upload-progress.js` · `templates/admin/layout.html` · `templates/cs/layout.html` · `templates/orders/gnav_swap_shell.html` · `templates/orders/layout.html` · `templates/partials/shared/channel_mark.html` · `templates/partials/shared/erp_mobile_queue_card_v2.html` · `templates/partials/shared/foms_attachment_preview_modal.html` · `templates/partials/shared/foms_master_list.html` · `templates/partials/shared/foms_mobile_queue_attachment_preview_bundle.html` · `templates/partials/shared/mobile_queue_pager.html`

