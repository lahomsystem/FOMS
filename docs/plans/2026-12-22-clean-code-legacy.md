# 코드 정리 2차 — 옛 코드와 기술 부채 목록 (2026-12-22)

계획서 `2026-12-22-clean-code-plan.md` 의 부록이다. 옛 코드를 지우는 일을 맡은 세션이 여기서 자기 몫을 찾아 쓴다.
줄 번호와 줄 수는 커밋 `a6a15e79d` 것이다. ✔ 는 총괄이 코드를 직접 열어 확인한 것이고, 나머지는 조사한 일꾼의 보고다. **✔ 가 없는 것은 지우기 전에 반드시 한 번 더 연다.**

**'지워도 됨' 은 12-24 에 지웠다(D-2).** 무엇을 지우고 무엇을 남겼는지는 6절에 적었다. '조건' 가운데 스위치 여덟 개의 옛 쪽도 12-24 에 지웠고(D-4) 8절에 적었다. 1~5절은 12-22 에 조사한 내용 그대로다.

표시의 뜻

- **지워도 됨**: 부르는 곳이 없거나, 어느 설정에서도 닿지 않는다.
- **조건**: 운영 설정이나 데이터를 먼저 확인해야 한다. 확인 방법을 함께 적었다.
- **시험 먼저**: 겉보기에는 옛 코드지만 지금 값이 거기서 나온다. 동작을 시험으로 고정한 뒤에 옮긴다.
- **그대로 둠**: 옛 코드처럼 보여도 살아 있다. 지우면 안 된다.

## 한눈에 보기

겹치는 것을 빼고 어림하면 바로 지울 수 있는 것이 1만 1,000줄(12-24 에 지웠다), 조건을 확인하면 지울 수 있는 것이 1만 4,000~1만 5,000줄, 시험을 먼저 만들어야 하는 것이 1,482줄이다. 아무 화면에서도 쓰지 않던 CSS 약 3,200줄은 D-1 에서 지웠다.
제품 코드 전체가 약 64만 5,000줄이므로 모두 합쳐도 4~5%다. **FOMS 가 큰 까닭은 죽은 코드가 아니라 살아 있는 코드가 엉켜 있어서다.** 지우는 일은 먼저 하되, 그것만으로 깨끗해지지는 않는다.

## 1. 켜고 끄는 스위치 (57개)

운영의 실제 값은 보지 않았다. 문서에 "운영에서 켰다"고 적힌 것만 근거로 삼았으므로, 지우기 전에 사장님께 운영 값을 확인받는다.

| 판정 | 스위치와 옛 쪽 | 줄 | 지킬 것 |
|---|---|---|---|
| 지워도 됨 ✔ | 옛 채널톡 작은 창: `foms/api/channel/channel_wam.py`(모든 주소가 410 을 돌려준다), `foms/services/channel_wam_{service,attachments,read_model,telemetry,view_models}.py`, `channel_quick_actions.py:181-232`, `templates/channel/`, `static/js/channel/`, `static/css/contexts/channel/` | 약 4,750 | `/w/<token>`(`channel_wam.py:368-374`), `wam_error.html`, `cs_draft_wam.py`, `/channel/wam/cs-draft*`, `WamEntryNonce` 는 살아 있다. 함께 고칠 곳: `foms/services/channel/__init__.py:12-32`, `realtime.py:156-181`, `request_limits.py:123`, `foms/platform/blueprints.py:105-107,181-187`, 시험 약 600줄 |
| 조건 | `FOMS_NAVER_WORKBENCH_ENABLED` 꺼진 쪽: `templates/admin/naver_triage.html` 627, `naver_ingest.html` 377, `foms/web/admin/naver_ingest.py:1482-1516,2107-2134` | 약 1,150 | 스위치 자체는 둔다(스테이징은 일부 사람만 켜져 있다). `_triage_pane`, `_group_queue`, `_link_rows` 는 새 화면도 쓴다. 시험 파일 15개 |
| 조건 | `FOMS_SHIP_PHONE_V2_ENABLED` 꺼진 쪽: `shipment_mobile_{controls,dates,queue}.html` 304, `shipment_dashboard_display.py:347-461`, `template_warm.py:58` | 약 440 | 폰의 [저장]이 `ship_pc_table=1` 을 붙여 새 화면을 끄는 경로가 있다(`web/shipment/dashboard.py:149`). `shipment_mobile_edit_sheet.html` 은 쓴다. 시험 파일 8개 |
| 조건 | `FOMS_INLINE_EDIT_ENABLED` 켠 쪽: `inline-edit.js` 270, `foms-inline-edit.css` 58 | 약 330 | 운영에서 꺼져 있을 때만. 저장 API 는 `drawing-customer-send.js:157` 이 쓴다 |
| 조건 | `ERP_MOBILE_V2_ENABLED` · `FOMS_V3_SHELL_COHORT` 꺼진 쪽 | 약 210 | 갈림길 130곳, 시험 파일 159개. 맨 나중에 한다 |
| 조건 | `FOMS_OFFLINE_SW_ENABLED` 켠 쪽: `sync.js` 90, `foms/api/foms_offline.py` 49 | 약 180 | `static/sw.js` 는 절대 지우지 않는다(웹 알림이 쓴다) |
| 조건 | `FOMS_BOTTOM_NAV_HTMX_ENABLED`(`bottom-nav-shell.js`) | 약 95 | - |
| 조건 | `FOMS_V3_{AS,CONSTRUCTION,DRAWING}_THUMB_ENABLED`, `FOMS_TABLET_SPLIT_VIEW_ENABLED`, `FOMS_WIZARD_NEW_ORDER_ENABLED` | 약 70 | `wizard_new_order_enabled()` 는 둔다 |
| 조건 | `ERP_ORDER_ENABLED` 꺼진 쪽 | 약 50 | - |
| 지워도 됨 | 이름만 남은 것: `SOCKETIO_CLIENT_ENABLED`(`realtime.py:250-252`), `FOMS_DESIGN_TOKENS_V2_ENABLED`(`context_processors.py:372`), `flag_wizard`(:374), `flag_split_view`(:385) | 몇 줄 | - |
| 조건 | `CHANNEL_{PUSH,COMMAND,WEBHOOK,WRITE_ACTION}_ENABLED`(점검표 `channel_integration.py:1337-1410` 만 읽는다), `FOMS_ERP_SPEC_CALC_ENABLED` | 몇 줄 | - |

그대로 두는 스위치: `FOMS_DRAWING_BOARD_B4_ENABLED`(옛 PC 목록 311줄을 지금도 연다, `workbench_board.py:66-86`), `FOMS_ITEM_CONSTRUCTION_DONE_ENABLED`, `FOMS_PRODUCTION_DATE_SPLIT_ENABLED`, `FOMS_REMAKE_ENABLED`, `FOMS_CONSTRUCTION_GATE_ENABLED`(현장 비상 스위치), `FOMS_ERP_SPEC_PICKER_ENABLED`, `FOMS_SHIPMENT_AS_REC_CACHE_ENABLED`, `FOMS_RUM_BASELINE_ENABLED`, 되돌릴 수 없는 네이버 스위치 넷, 워커 반복 작업 스위치, `WEB_PUSH`, `ALIMTALK_AUTO`, `CHANNEL_{FUNCTION,INBOUND,INBOUND_CREATE}`, `WORKER_WATCHDOG`.
값을 확인할 것: `NAVER_PARTIAL_CLAIM`, `CS_IMAGE_READ`. 사장님이 정하실 것: `FOMS_DRAWING_DEADLINE_ALERT_ENABLED`.

스위치가 아닌 옛 코드: `foms/services/orders/offline_recovery.py` 371줄은 제품에서 부르는 곳이 없다 ✔ (지워도 됨).

## 2. 옛 화면과 옛 주소

**지워도 됨**

- `/api/orders/<id>/tasks` 주소 넷 = `foms/api/tasks.py` 445줄 ✔ (`OrderTask` 모델은 둔다)
- 올리기 초안: `foms/api/files/upload_intent.py` 152, `foms/services/orders/upload_intent.py` 241. 함께 고칠 곳 `foms/api/attachments.py:35-55`, `freelancer_order_rights.py:35`. `UploadDraft` 표는 둔다
- 도면 창구의 옛 그림 보기 약 299줄: `erp-dashboard-gateway.js:37-48,85-218,239-338`, `erp-dashboard-detail-dom.js:812-862,876-877`. 같은 파일의 `openDrawingGatewayImageViewer`(220-237)와 `renderGatewayFiles` 는 살아 있다
- 글 붙여넣기로 주문 읽기 276줄: `erp_orders_structured.py:1941-1960`, `order_text_parser.py` 256. 함께 고칠 곳 `freelancer_scope.py:164`
- 아무도 부르지 않는 템플릿 넷 204줄: `dashboard_mobile_filters`, `order_detail_mobile_products`, `macros/foms_product_item`, `erp_mobile_v2_tab_notice`
- 아무도 부르지 않는 JS 함수 13개 약 171줄: `erp-order-shared.js:1582,4986,4992,5116`, `image-export.js:155`, `mobile-enhance.js:552,723,1004`, `multi-add-picker.js:31`, `tablet-skin.js:558`, `partner-price-list.js:68`, `construction/dashboard.js:25`, `drawing/wizard.js:1677`
- 쓰지 않는 주소: upload-tickets 159줄(`foms/api/files/upload_ticket_routes.py`, 서비스 `upload_ticket.py` 는 둔다) · wdc-estimate-sync 77(`foms/api/wdcalculator/blueprint.py:1331-1407`) · version-snapshot 74(`foms/api/drawing/wizard.py:1818-1891`) · as/classification 70 · wdcalculator/calculate 46 · presigned-urls 41(`foms/api/files/routes.py:345-385`, `request_limits.py:165`) · notifications/delete-all 33 · as/unschedule 26
- 옛 스페이드 그림 `foms-spade-master-512.png`. 하트 그림 `foms-heart-master-1024.png` 는 지금 앱 아이콘의 원본이라 남긴다(12-24 바로잡음)

**조건**

- 회사 지식의 옛 화면 2,791줄: `templates/brain/{index,item,ask}.html` 과 조각 11개, `static/js/brain/brain-*.js` 13개. `brain_ui` 스위치를 새 화면으로 고정한 뒤에(`foms/web/brain.py:207`). `card_neighbours`, `card_brain3d`, `tab_map` 은 새 화면도 쓴다
- `/w/<token>` 약 150줄: 운영 접속 기록에 최근 요청이 없어야 한다
- `foms/api/cs_agent_fix_proposals.py` 89줄: 사장님께 여쭙는다
- `installer-pay` 의 closings/preview 31줄: 화면 파일 하나에 주소 이름이 남아 있다. 열어 보고 정한다
- `/admin/change-reasons` 42 · 채널 delivery-status 40 · push/health 35 · brain/metrics 25 · 관리자 cs-agent/state 6
- 옛 주소를 새 주소로 넘겨 주는 것: `/erp/orders/<id>`(`web/orders/edit.py:213`), `/orders`, `/orders/`, `/erp/dashboard/`, `?open=erp-beta`. 즐겨찾기가 남아 있을 수 있어 접속 기록으로 확인한다

**시험 먼저** ✔

- `static/js/runtime/` 의 여섯 파일 1,482줄은 어느 화면도 불러오지 않는다: `blueprint-viewer-global` 273, `layout-scripts-chat` 302, `foms-shell-mode-boot` 19, `foms-theme-boot` 27, `layout-head-init` 159, `layout-scripts-core` 702. 실제로 도는 코드는 `layout_head.html` 과 `layout_scripts.html` 안에 붙여 넣은 쪽이다. 그런데 시험 12개쯤과 `tools/perf/perf_scan.py:194` 가 쓰지 않는 쪽을 읽는다. **돌지 않는 코드를 지키는 시험**이라는 뜻이고, `chat` 은 이미 두 쪽 내용이 갈라졌다. 화면에 붙여 넣은 쪽을 파일로 빼고, 시험이 그 파일을 보게 바꾼 다음 옛 파일을 지운다.

**살아 있는데 옛것처럼 보이는 것(지우지 않는다)**: `part-memory/match`, 협력사 단가표 · 거래명세서 · 결제, `rates`, `sales-commission`, 그 밖의 `installer-pay`, `ai-staff/evals/{grow,marks}`, `edit-photos` 지우기, `drawing-agent/digest`, 운영 점검 주소, `healthz`, `home_mine`, `home_crew`, `tablet-measure-form.js`, `erp-order-shared.js`.

## 3. 옛 데이터 모양과 호환 코드

- **견적–주문 연결 V2 네 파일 2,186줄 ✔**: `foms/services/orders/` 의 `estimate_order_link_runtime`, `backfill_estimate_order_links`, `audit_estimate_order_links`, `audit_wdc_link_cleanup`. 자기들끼리만 부르고, 읽기와 쓰기는 모두 V1 이 한다. V2 를 버리는 쪽을 권하며 사장님이 정하신다.
- **옛 모양 주문이 지금도 새로 생길 수 있다 ✔**: `/add` 를 열면 '기존 주문' 탭이 먼저 뜬다(`templates/orders/add_order.html:14-16,29,365`). 옛 모양을 읽는 코드 약 1,070줄은 이 입구를 닫기 전에는 지울 수 없다. 확인할 값: `SELECT count(*), max(created_at) FROM orders WHERE is_erp_order IS NOT TRUE`
- **`foms/services/security/` 7,133줄** 가운데 서비스가 실제로 쓰는 것은 3,057줄이고, 4,076줄은 손으로 돌리는 도구와 시험만 쓴다: `channel_order` 1,455(채널톡 글을 자동으로 주문으로 만드는 기능, 켠 적이 없다), `cutover` 838, `signing` 632, `backfill` 563, `auth_rate/state_ops` 295, 승인 도우미 293. 버릴지 사장님이 정하신다.
  - **조심 ✔**: `models.py:3089` 가 `foms/services/security/cutover/families.py` 를 부른다. 이 파일을 먼저 지우면 네 서비스가 모두 켜지지 않는다. `foms/build_compatibility.json` 만 지우면 도커 빌드가 실패한다. 쓰지 않는 모델을 지우면 `foms/services/user_deletion.py` 가 깨지고, 마이그레이션 여섯 개가 모델의 상수를 부른다.
- **지워도 됨**: 다시 내보내기만 하는 모듈 148줄(`foms/api/{auth/__init__,debug,orders/mutations}.py`, `foms/persistence/wdcalculator/`, `foms/services/{admin,channel}/__init__.py`, `foms/services/files/file_utils.py`, `foms/web/wdcalculator/__init__.py`, `foms/services/order_date_sync_event.py`. 함께 고칠 곳 `foms/services/orders/__init__.py:17,27`) · `foms/services/brain/copy_check.py` 103 · 쓰지 않는 관계 다섯(`OrderTask.owner_user`, `PasswordResetRequest.handled_by`, `Notification.read_by`, `ChannelInboundEventLog.created_order` · `created_task`)
- **시험 먼저**
  - `order.status` 한 칸에 AS · 물류 · 보류 · 삭제가 함께 들어 있다(`state_axes.py` 393줄)
  - `read_construction`(`state_axes.py:268`)이 이제 아무도 쓰지 않는 JSON 을 읽는다
  - 생산 보류가 두 곳에 있다: `workflow.hold` 와 `production.hold`(`foms/api/production/orders.py:1374`)
  - 같은 값을 칸과 `structured_data` 에 두 번 쓴다: `erp_sync_columns.py` 151, `order_date_sync.py` 786
  - 출고 설정의 옛 모양 약 80줄
- **조건(운영 DB 의 개수를 봐야 한다)**: `as_info` 약 35 · `payments` 약 60(돈 표시) · 한글 단계 이름이 20개 넘는 파일에 · `construction_worker` 약 5 · `legacy_attachment_audit` 288 · `erp_flat_backfill`/`erp_flat_artifact` 487 · `check_legacy_only_success_after_cutover`
- **그대로 둠**: `erp_policy.py`(부르는 곳 30), `persistence/main`(35), `load_text.py`, `as_cycle_service.py:232-300`, `as_content`, `blueprint_image_url`(`blueprint_projection.py` 437), `manager_names.py` 186, `wdcalculator_db.py` · `wdcalculator_models.py`, 옛 알림을 함께 읽는 부분, `DomainSideEffectOutbox.upload_ticket_id` · `upload_draft_id`, `backfill/crypto`
- **쓰지 않는 표와 칸(DB 는 이번에 건드리지 않는다. 적어만 둔다)**: 표 `OrderASCycle`, `DrawingRevision`, `DrawingRevisionRequest`, `OrderImportArtifact`, `AddressLearningRequest`, 시험만 쓰는 `EstimateOrderLinkV2`, 도구만 쓰는 `ChannelInboundWorkerHeartbeat`, `ChannelCreateFlag`, `ChannelInboundKeyState`, `MaintenanceBackfill*`, `FeatureCutover*`, `WDCLinkRuntimeState`. 칸 `Order.channel_source_seq`, `OrderConstructionAttempt.legacy_seq`, `PartnerOrg.customer_messaging`, `ChannelManagerLink` 2, `ChannelDeliveryLog` 9, `ChannelInboundEventLog` 12

## 4. 스크립트와 패키지

- **지워도 됨 1,229줄**: `scripts/ops/` 의 `incident_smoke.ps1`, `clone_prod_to_deploy.ps1`, `check_admin.py`, `mobile_v2_railway_env.example`, `verify_mobile_v2_rollout.ps1`, `staging_mobile_v2_smoke.ps1` · `scripts/maintenance/start_foms_utf8.bat`(`foms_namespace_surface_tests.py` 를 함께 고친다) · `scripts/migrations/` 의 `run_alembic.ps1`, `backfill_erp_flat_columns.py` · `tools/perf/` 의 `real_chrome_stress_checkpoint`, `browser_primary_9x10_stress`, `fragment_tail_ttfb_diagnostic`, `measurement_osd_gap_check` · `tools/ops/list_active_users.py`
- **`SCheduler/` 여섯 파일 약 1,965줄**도 지워도 된다. 함께 고칠 곳: `test_ptc_physical_exactness.py:33`, `.dockerignore`, `foms/README.md:27`. 그 밖에 `.gcloudignore` 와 nixpacks 줄
- **조건 약 5,360줄**: 한 번 돌리고 끝난 옮기기 스크립트(`link_claim_mirror`, `freelancer_links`, `main_installers`, `notification_user_states`, `naver_group_key`, `link_match_keys`, `as_axis_status`, `as_schedule_links`, `deleted_at_{utc,core}`), 데이터 고치기 스크립트, `naver_claim_drill`, `naver_return_watch`, `count_heic_files`, 회사 지식 일회용 1,444, 탭 전환 측정 339. 운영에 이미 돌렸는지 먼저 확인한다
- **그대로 둠**: 안내서에 이름이 있는 손 도구(`sync_local_to_railway.ps1`, `db_admin.py`, `rq_failed_jobs`, `feature_map`, `code_health` 등), `run.py`, `data/` 전부, 바깥에서 가져온 라이브러리 파일
- **패키지**: 쓰지 않는 것이 많았다. D-3 에서 정리했고 결과는 7절에 있다
- **지우면 안 되는 문서**: `docs/harness/` 의 매니페스트 넷과 `*allowlist.json`, 오류 노출 목록, DOM 목록, `policy/` 의 `order_gate` · `ui_words` · `order-detail-2phase-contract`, `guides/` 의 `MIGRATION_*` · `RAILWAY_ENV_VARS` · `TEST_GUIDE` · `LONG_TASK_PROMPTS`, `context/analysis/*`, `context/wdcalculator-static-js-chunk-map.md`, `design/mockups/`, `AI_STATUS.md`. 서비스나 시험이 읽는다

## 5. 찾은 버그 (복제할 때 그대로 옮기고, 고치는 일은 따로 한다)

1. `foms/web/drawing/tablet_sheet.py:79,122` 가 도면 상태를 옛 자리(`drawing.status`)부터 읽는다. 기준 함수 `effective_drawing_status`(`confirm_drawing_gate.py`)와 순서가 반대라, 옛 주문에서 태블릿 도면의 상태가 다르게 보일 수 있다 ✔ (화면에서 재현하지는 않았다)
2. 관리자 화면에서 저장한 메뉴가 배포할 때마다 저장소에 있던 값으로 돌아간다. `foms/web/admin/routes.py:36-37` 이 서버 자기 디스크의 `data/admin/menu_config.json` 에 쓰는데, 이 파일은 git 이 관리한다(`foms/services/menu_config.py:19`). 운영 web 은 이미 서버가 두 대라, 저장한 메뉴는 그 가운데 한 대에만 들어간다 ✔ (이 화면을 실제로 쓰는지는 확인하지 않았다)
3. 시험 12개쯤이 어느 화면도 불러오지 않는 JS 를 지키고 있다(2절 '시험 먼저') ✔

## 6. D-2 에서 지운 것과 남긴 것 (2026-12-24)

파일 81개를 없앴다. 지운 줄은 제품 코드가 1만 1,180줄이고, 시험과 문서까지 더하면 1만 4,430줄이다. 화면과 동작은 그대로다.

| 지운 것 | 지운 줄(시험 포함) |
|---|---|
| 채널톡의 옛 주문 화면: `channel_wam*` 파일들, `templates/channel/`, `static/js/channel/`, `static/css/contexts/channel/` | 5,496 |
| 주문 쪽 주소 열 개: 할 일 넷, 올리기 초안 셋, 올리기 표 둘, 글에서 주문 읽기 하나. 시험만 부르던 `offline_recovery.py` | 2,888 |
| 아무도 돌리지 않는 스크립트, `SCheduler/`, 옛 스페이드 그림과 그 그림을 만들던 도구 | 2,128 |
| 부르는 곳이 없는 화면 스크립트 함수, 템플릿 넷, 그 때문에 쓸 곳이 없어진 CSS 규칙 63개 | 1,392 |
| 그 밖의 주소 일곱 개: `wdc-estimate-sync`, `wdcalculator/calculate`, `version-snapshot`, `as/classification`, `as/unschedule`, `presigned-urls`, `notifications/delete-all` | 1,181 |
| 다시 내보내기만 하던 모듈, 쓰는 곳이 없던 파일, `models.py` 의 쓰지 않는 관계 다섯 | 713 |
| ERP 대시보드의 '도면 전달' 창. 2월 13일에 여는 단추가 없어져 아무도 열 수 없던 창이다(사장님 12-23 「지우기 (추천)」) | 630 |
| 이름만 남은 스위치 넷 | 9 |

**목록에 있었지만 남긴 것**

- `foms-heart-master-1024.png`: 지금 앱 아이콘의 원본 그림이다.
- `tools/perf/fragment_tail_ttfb_diagnostic.py`: 안내서 `docs/guides/NETWORK_EDGE_TAIL_FIX.md` 가 쓰라고 적어 둔 도구다.
- DB 의 표와 칸은 하나도 건드리지 않았다. `UploadDraft` 표에 옛 줄이 있을 수 있어 치우는 코드 `upload_cleanup.py` 도 남겼다.
- 옛 기록을 화면에 보여 줄 때 쓰는 이름표(`FILE_PRESIGNED`, `DRAWING_WIZARD_SNAPSHOT_SAVED`, `NOTIFICATIONS_DELETED`)도 남겼다. 기록은 그대로 있으므로 이름표를 지우면 화면에 코드 이름이 그대로 보인다.

**지우다가 새로 찾은 것(아직 그대로 있다)**

- 도면을 보낼 때 바꿀 도면을 한 장만 적는 `replace_target_key`: 이제 이 값을 보내는 화면이 없다. 받는 쪽(`foms/api/drawing/erp_orders_drawing.py` 의 `replace_target_key`)만 지울 수 있다. 저장된 옛 기록은 `workbench.py` 와 `link_target.py` 가 아직 읽는다.
- 완료 화면의 태블릿 격자: `tablet_completion_grid_body.html` 을 넣는 화면이 없고, `tablet-completion-sheet.js` 는 이 파일만 부른다. 정산 · 완료 구역(P-1)에서 한 번 더 확인하고 지운다.
- `foms/services/security/signing/signing_keys.py` 의 `wam_not_before()`: 부르는 곳이 없다.
- `foms/api/drawing/wizard.py` 의 `_append_sheet_version` 에서 `stale_keys` 를 주지 않을 때의 갈래: 부르는 곳이 하나뿐이고 언제나 값을 준다.
- `foms/api/channel/channel_integration.py:72` 의 `_FILENAME_FORBIDDEN`: 글자 `\/` 때문에 파이썬이 경고를 낸다. 지금은 문제가 없지만 앞으로 나올 파이썬에서는 오류가 된다.
- 도면 시트의 버전 파일(`versions/` 아래 JSON)은 시트마다 서른 개까지만 두고 더 오래된 것을 지운다. 이때 도면을 보내는 두 곳(`foms/api/drawing/wizard.py`, `foms/api/drawing/erp_orders_drawing.py`)은 다른 기록이 그 파일을 아직 쓰는지 확인하지 않고 지운다. 확인하는 함수 `_deletable_after` 는 시트를 저장할 때만 부른다. 예전부터 그랬고 문제가 난 적은 없다. 도면 구역을 옮길 때 두 곳도 확인하고 지우게 한다.
- 쓰기 장부 `docs/harness/foms_write_guard_manifest.json` 의 `guard_count`: 이 숫자를 보는 코드가 없고, 적힌 숫자가 실제 항목 수와 오래전부터 달랐다. 이번에는 지운 만큼만 줄였다.

## 7. D-3 에서 뺀 패키지와 남긴 패키지 (2026-12-24)

서버에 깔리는 패키지가 178개에서 99개로 줄었다. 남은 패키지의 버전은 하나도 바뀌지 않았다.

- `pyproject.toml` 의 서버 목록에는 우리 코드가 직접 부르는 39개만 적는다. 나머지는 이 39개에 딸려 오고, 버전은 `uv.lock` 이 고정한다.
- 시험 도구(`pytest`, `pytest-xdist`, `pytest-playwright`)는 서버 목록에서 개발 목록으로 옮겼다. 이제 서버에는 깔리지 않는다.
- 부르는 코드가 없어도 남긴 것이 둘 있다. `gunicorn` 은 서버를 켜는 명령이고, `tzdata` 는 파이썬이 서울 시간대를 읽는 자료다.
- 주소를 고칠 때 맨 먼저 찾아보던 '주소 학습' 코드도 지웠다(약 230줄). 배운 내용을 담는 파일이 비어 있고 채우는 코드도 없어서, 언제나 찾은 것 없이 다음 단계로 넘어갔다. `Levenshtein` 을 쓰던 곳은 여기뿐이었다. DB 의 표 `AddressLearningRequest` 는 남겼다.
- 시험 `tests/domains/test_requirements_pinned.py` 가 서버 목록을 지킨다. 우리 코드가 부르지 않는 패키지를 서버 목록에 적으면 실패한다.

**확인한 것**

- 새 목록만 깐 환경에서 네 서비스의 배포 직전 검사가 모두 통과했다(web 8개, 워커 16개, SIDEFX 1개, 밤 작업 19개를 켜 봄).
- 주소 목록은 앞뒤가 같고, 우리 모듈은 두 환경에서 모두 불러와진다.
- 켜진 서버가 실제로 읽던 패키지 가운데 없어진 것은 `Levenshtein`, 거기에 딸린 `rapidfuzz`, `setuptools` 가 심어 두던 `_distutils_hack` 뿐이다.

## 8. D-4 에서 지운 것과 남긴 것 (2026-12-24)

운영에서 어느 쪽으로 굳었는지 확인한 뒤, 스위치 여덟 개의 안 쓰는 쪽을 지웠다(사장님 12-24 「모두 지우기 (추천)」). 직원이 보는 화면은 그대로고 없어진 주소도 없다.
이제 스위치를 꺼도 옛 화면은 나오지 않는다. 되돌리려면 앞 버전을 다시 배포한다.

| 스위치 | 지운 것 | 스위치는 |
|---|---|---|
| `FOMS_NAVER_WORKBENCH_ENABLED` | 옛 네이버 화면 두 장(`naver_triage.html`, `naver_ingest.html`)과 그 화면이 쓰던 셈 | 남겼다. 취소 · 반품 · 승인을 보내는 주소의 문이 이 값을 본다 |
| `FOMS_SHIP_PHONE_V2_ENABLED` | 휴대폰 출고의 옛 카드 화면(`shipment_mobile_{controls,dates,queue}.html`), 스타일 549줄, 카드 자료를 만들던 함수 | 없앴다 |
| `FOMS_BOTTOM_NAV_HTMX_ENABLED` | 아래 탭을 조각으로 갈아 끼우던 옛 방식. 켠 적이 없다 | 없앴다 |
| `ERP_ORDER_ENABLED` | "기능이 비활성입니다" 안내와 그 갈림길 | 없앴다. 스크립트의 `window.ERP_ORDER_ENABLED` 는 이름만 같고 '이 주문이 ERP 주문인가'라는 뜻이라 그대로 둔다 |
| `FOMS_V3_CONSTRUCTION_THUMB_ENABLED`, `FOMS_V3_DRAWING_THUMB_ENABLED` | 시공 · 도면 폰 카드에서 사진을 빼고 그리던 갈래 | 없앴다 |
| `ASYNC_ATTACHMENT_THUMBNAIL` | 사진을 올리는 동안 작은 그림까지 만들던 갈래 | 없앴다 |
| `FOMS_ERP_SPEC_CALC_ENABLED` | 옛 이름을 되짚던 자리 | 없앴다 |

**남긴 것**

- `FOMS_INLINE_EDIT_ENABLED`(제품 바로 고치기): 꺼져 있지만 쓸지 말지를 사장님이 정하실 일이라 그대로 두었다.
- `FOMS_V3_AS_THUMB_ENABLED`, `FOMS_TABLET_SPLIT_VIEW_ENABLED`: 고칠 결함이 걸려 있어 AS 구역과 태블릿 화면을 옮길 때 함께 본다.
- 실측 화면의 `data-erp-order-active="true"`: 지금 스크립트는 읽지 않지만, 배포 전에 열어 둔 탭의 옛 스크립트가 읽는다. 이번 것이 운영에 나간 뒤 그다음 배포에서 시험 하나(`test_measurement_fragment_still_starts_the_script_of_an_open_tab`)와 함께 지운다.
- 나머지 스위치의 옛 쪽은 그 구역을 새로 쓸 때 지운다.
- 견줄 때 쓰는 자료 `tools/qa/fixtures/phone_sheets.py` 에는 `FOMS_SHIP_PHONE_V2_*` 값이 남아 있다. 옛 코드와 견줄 때 필요하다.

**확인한 것**

- 옛 코드와 새 코드를 같은 자료로 띄워 화면 470여 장면을 폰 · 태블릿 · PC 크기로 견줬다. 다른 곳이 없었다. 둘은 도는 그림이 찍힌 순간의 각도만 달랐고, 28장면은 옛 화면에도 누를 단추가 없어 누르기 전 모습만 견줬다.
- 네이버 화면의 읽기 125가지, 저장 42가지, 계정별 70가지, 메뉴 배지 6가지도 답이 같았다.
- 스테이징에서 네이버 작업대는 일부 사람에게만 켜져 있다. 나머지 사람에게도 화면은 이제 작업대로 보이지만 보내기 · 저장 단추는 듣지 않는다.
