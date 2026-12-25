# 기능 목록: 정산

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (10)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| POST /api/orders/<int:order_id>/settlement/issue | foms/api/cs/settlement_deductions.py:67 | 권한 정책 FINANCE_MUTATION / 대기열 push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/settlement/routes/ledger.py (issue) | 답 settlement_write, 누르기 settlement_ops |
| POST /api/orders/<int:order_id>/settlement/deductions/<ded_id>/void | foms/api/cs/settlement_deductions.py:97 | 권한 정책 SALES_COMMISSION_WRITE, 안에서 is_accounting_or_admin / 대기열 push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/settlement/routes/ledger.py (void) | 답 settlement_write |
| GET /erp/settlement | foms/web/cs/settlement_dashboard.py:90 | 권한 login_required, 안에서 can_view_settlement_dashboard, 안에서 can_view_channel_settlement / | foms/areas/settlement/routes/page.py (settlement_page) | 답 settlement_read, 누르기 settlement_channel |
| GET /api/settlement/aggregates | foms/api/cs/settlement.py:93 | 권한 login_required, 안에서 can_view_settlement_dashboard, 안에서 can_view_manager_breakdown / 표 external_order_links, orders | foms/areas/settlement/routes/summary.py (summary) | 답 settlement_read, 누르기 settlement_channel |
| GET /api/settlement/rows | foms/api/cs/settlement.py:142 | 권한 login_required, 안에서 can_view_channel_settlement, 안에서 can_view_settlement_dashboard / 표 external_order_links, naver_settle_case, orders | foms/areas/settlement/routes/summary.py (rows) | 답 settlement_read, 누르기 settlement_ops |
| GET /api/settlement/products | foms/api/cs/settlement.py:195 | 권한 login_required, 안에서 can_view_settlement_dashboard / 표 external_order_links, orders | foms/areas/settlement/routes/products.py (products) | 답 settlement_read, 누르기 settlement_products |
| GET /api/settlement/channel | foms/api/cs/settlement_channel.py:216 | 권한 login_required, 안에서 can_view_channel_settlement / 표 naver_settle_case, naver_settle_commission, naver_settle_daily, naver_settle_sync_runs, naver_vat_daily, orders, system_settings | foms/areas/settlement/routes/channel.py (settlement_channel) | 답 settlement_channel, 누르기 settlement_channel |
| POST /api/settlement/channel/sync | foms/api/cs/settlement_channel.py:355 | 권한 login_required, 정책 SETTLEMENT_CHANNEL_SYNC, 안에서 log_access, 안에서 can_view_channel_settlement / 대기열 naver_settle_sync · 저장 · 표 security_logs | foms/areas/settlement/routes/sync.py (sync_now) | 답 settlement_write, 누르기 settlement_channel |
| GET /api/settlement/channel/sync/progress | foms/api/cs/settlement_channel.py:406 | 권한 login_required, 안에서 can_view_channel_settlement / 표 naver_settle_sync_runs | foms/areas/settlement/routes/sync.py (sync_progress) | 답 settlement_channel, 누르기 settlement_channel |
| GET /api/settlement/channel/export.csv | foms/api/cs/settlement_channel.py:510 | 권한 login_required, 안에서 can_view_channel_settlement / 저장 · 표 security_logs | foms/areas/settlement/routes/channel.py (settlement_channel_export) | 답 settlement_channel, 답 settlement_write |

## 빌려 쓰는 곳 (25)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/admin/sales_freelancers.py → settlement_channel_access.is_accounting_or_admin | foms/api/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/__init__.py → settlement.settlement_api_bp | foms/api/cs/__init__.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/__init__.py → settlement_channel.settlement_channel_api_bp | foms/api/cs/__init__.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_fault_routes.py → settlement_channel_access.is_accounting_or_admin | foms/api/cs/as_fault_routes.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → settlement_deduction_service.SETTLEMENT_DEPARTMENTS | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/__init__.py → settlement_channel_access.is_accounting_or_admin | foms/api/installer_pay/__init__.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → settlement_channel_access.is_accounting_or_admin | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/sales_commission.py → settlement_channel_access.is_accounting_or_admin | foms/api/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/line_tick_view.py → settlement_channel_access.ACCOUNTING_TEAM | foms/services/installer_pay/line_tick_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/line_tick_view.py → settlement_channel_access.is_accounting_or_admin | foms/services/installer_pay/line_tick_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → settlement_channel_access.is_accounting_or_admin | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → settlement_source.ARRAY_ITEMS | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → settlement_source.fetch_settlement_rows | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/calc.py → settlement_deductions.valid_deductions | foms/services/sales_commission/calc.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/links.py → settlement_source.fetch_settlement_rows | foms/services/sales_commission/links.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → settlement_deductions.valid_deductions | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → settlement_source.ARRAY_ITEMS | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → settlement_source.fetch_settlement_rows | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → settlement_source.ARRAY_ITEMS | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → settlement_source.fetch_settlement_rows | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sales_freelancers.py → settlement_channel_access.is_accounting_or_admin | foms/web/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/__init__.py → settlement_dashboard.erp_settlement_page_bp | foms/web/cs/__init__.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → settlement_deductions.has_valid_deduction | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → settlement_deductions.settlement_valid_deductions | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/sales_commission.py → settlement_channel_access.is_accounting_or_admin | foms/web/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 화면 요소 (97)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js <div> class=s-ch-share | static/js/settlement/channel.js:801 |  | frontend/settlement/channel/commission.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js <div> class=s-ch-meter | static/js/settlement/channel.js:847 |  | frontend/settlement/channel/commission.ts | 누르기 settlement_shapes |
| channel.js <a> data-settlement-ch-export-kind | static/js/settlement/channel.js:1167 |  | frontend/settlement/channel/export-menu.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js <div> data-settlement-ch-export-menu | static/js/settlement/channel.js:1194 |  | frontend/settlement/channel/export-menu.ts (s-ch-export-menu) | 누르기 settlement_channel, 화면 settlement_screens |
| channel.js <div> data-settlement-ch-kpi | static/js/settlement/channel.js:1241 |  | frontend/settlement/channel/kpi.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js <div> class=s-ch-kpi-sub | static/js/settlement/channel.js:1260 |  | frontend/settlement/channel/kpi.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js <div> id | static/js/settlement/channel.js:1383 |  | frontend/settlement/channel/holdback.ts (HOLDBACK_PANEL_ID, foms-settle-ch-holdback-detail) | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js <span> data-settlement-ch-slot=exc-count | static/js/settlement/channel.js:1685 |  | frontend/settlement/channel/ledger.ts (data-settlement-ch-exception-count) | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js <div> data-settlement-ch-slot=tools | static/js/settlement/channel.js:1709 |  | frontend/settlement/channel/ledger.ts (LedgerTools, s-ch-tools) | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js <div> data-settlement-ch-slot=ledger-body | static/js/settlement/channel.js:1715 |  | frontend/settlement/channel/ledger.ts (s-ch-ledger-body) | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js <select> data-settlement-ch-type 유형 필터 | static/js/settlement/channel.js:1742 |  | frontend/settlement/channel/ledger.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js <input> data-settlement-ch-q 예외 큐는 조회 조건 전체를 대상으로 계산됩니다. | static/js/settlement/channel.js:1749 |  | frontend/settlement/channel/ledger.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js <summary> class= | static/js/settlement/channel.js:1860 |  | frontend/settlement/channel/table.ts (summary, s-ch-raw) | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js <summary> class=s-ch-group-sum | static/js/settlement/channel.js:1958 |  | frontend/settlement/channel/case-ledger.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js <button> data-settlement-ch-page | static/js/settlement/channel.js:2003 |  | frontend/settlement/channel/controls.ts, frontend/settlement/channel/ledger-foot.ts | 화면 settlement_screens_products_channel, 누르기 settlement_channel |
| channel.js <div> data-foms-no-autodismiss | static/js/settlement/channel.js:2082 |  | frontend/settlement/channel/vat.ts, templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js <a> class=s-ch-link 열기 | static/js/settlement/channel.js:2219 |  | frontend/settlement/channel/exceptions.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js <div> data-settlement-ch-progress | static/js/settlement/channel.js:2375 |  | frontend/settlement/channel/sync-head.ts (progressBar, s-ch-prog-head) | 누르기 settlement_channel, 누르기 settlement_sync |
| channel.js <button> data-settlement-ch-backfill-btn 이 구간 받아오기 | static/js/settlement/channel.js:2448 |  | frontend/settlement/channel/backfill.ts | 화면 settlement_screens_products_channel, 누르기 settlement_channel |
| channel.js <input> class= | static/js/settlement/channel.js:2571 |  | frontend/settlement/channel/ledger.ts (data-settlement-ch-q, s-ch-input) | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js <button> data-settlement-ch-strip-open 네이버 정산 열기 → | static/js/settlement/channel.js:2657 |  | frontend/settlement/channel/strip.ts (s-ch-strip-open) | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js <div> data-settlement-kpi | static/js/settlement/dashboard.js:691 |  | frontend/settlement/summary/kpi.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| dashboard.js <div> aria-label=청구완료 청구완료 | static/js/settlement/dashboard.js:1115 |  | frontend/settlement/summary/cards.ts (meter, 청구완료) | 화면 settlement_screens_summary_ops |
| dashboard.js <div> data-settlement-stage | static/js/settlement/dashboard.js:1160 |  | frontend/settlement/summary/cards.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| dashboard.js <div> data-settlement-channel | static/js/settlement/dashboard.js:1228, static/js/settlement/dashboard.js:1578 |  | frontend/settlement/summary/channels.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| dashboard.js <div> class=s-meter | static/js/settlement/dashboard.js:1489 |  | frontend/settlement/summary/kpi.ts, frontend/settlement/summary/widgets.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js <div> data-settlement-ops-kpi | static/js/settlement/operations.js:304 |  | frontend/settlement/ops/summary.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js <button> data-settlement-ops-bucket | static/js/settlement/operations.js:364 |  | frontend/settlement/ops/summary.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js <button> data-settlement-ops-confirm 입금 확인 | static/js/settlement/operations.js:545 |  | frontend/settlement/ops/table.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js <button> data-settlement-ops-issue 정산 청구 | static/js/settlement/operations.js:551 |  | frontend/settlement/ops/table.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js <tr> data-settlement-ops-row | static/js/settlement/operations.js:571 |  | frontend/settlement/ops/table.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js <button> data-settlement-ops-page | static/js/settlement/operations.js:616 |  | frontend/settlement/ops/summary.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js <button> data-settlement-ops-bucket-clear=1 경과 | static/js/settlement/operations.js:660 |  | frontend/settlement/ops/summary.ts | 화면 settlement_screens, 화면 settlement_screens_summary_ops |
| operations.js <a> class= | static/js/settlement/operations.js:864 |  | frontend/settlement/ops/csv.ts (link, download) | 시험 tests/frontend/settlement/ops-csv.test.ts |
| products-cards.js <div> data-l | static/js/settlement/products-cards.js:105 |  | frontend/settlement/products/families.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| products-cards.js <button> data-products-fam | static/js/settlement/products-cards.js:137 |  | frontend/settlement/products/families.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <button> data-settlement-ch-sync-btn 지금 동기화 | templates/cs/partials/settlement_channel_body.html:36 | type=button | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <button> data-settlement-ch-export-btn CSV 내보내기 ▾ | templates/cs/partials/settlement_channel_body.html:44 | type=button | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <input> data-settlement-ch-from 조회 시작일 | templates/cs/partials/settlement_channel_body.html:61 | type=date | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <input> data-settlement-ch-to 조회 종료일 | templates/cs/partials/settlement_channel_body.html:65 | type=date | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <select> data-settlement-ch-granularity 집계 단위 | templates/cs/partials/settlement_channel_body.html:69 |  | templates/settlement/channel.html, frontend/settlement/channel.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <button> data-settlement-ch-ledger=case 건별 정산 | templates/cs/partials/settlement_channel_body.html:102 | type=button | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <button> data-settlement-ch-ledger=commission 수수료 | templates/cs/partials/settlement_channel_body.html:103 | type=button | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <button> data-settlement-ch-ledger=vat 부가세 | templates/cs/partials/settlement_channel_body.html:104 | type=button | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <button> data-settlement-ch-ledger=exceptions 예외 | templates/cs/partials/settlement_channel_body.html:105 | type=button | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html <select> data-settlement-ch-basis 원장 표 날짜 축 | templates/cs/partials/settlement_channel_body.html:113 |  | templates/settlement/channel.html, frontend/settlement/channel.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <a> href={{ url_for('erp_completion_page.erp_completion_dashboard') }} | templates/cs/partials/settlement_dashboard_body.html:44 |  | templates/settlement/body.html (erp_completion_dashboard) | 화면 settlement_screens_summary_ops |
| settlement_dashboard_body.html <a> href={{ url_for('order_pages.index') }} | templates/cs/partials/settlement_dashboard_body.html:49 |  | templates/settlement/body.html (order_pages.index) | 화면 settlement_screens_summary_ops |
| settlement_dashboard_body.html <button> data-settlement-focus-exit 메뉴 펼치기 (Esc) | templates/cs/partials/settlement_dashboard_body.html:81 | type=button | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> id=foms-settle-tab-summary | templates/cs/partials/settlement_dashboard_body.html:89 | type=button | templates/settlement/body.html (tabs, summary, ops, analytics, products, channel, commission, installer-pay) | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> id=foms-settle-tab-ops | templates/cs/partials/settlement_dashboard_body.html:95 | type=button | templates/settlement/body.html (tabs, summary, ops, analytics, products, channel, commission, installer-pay) | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> id=foms-settle-tab-analytics | templates/cs/partials/settlement_dashboard_body.html:101 | type=button | templates/settlement/body.html (tabs, summary, ops, analytics, products, channel, commission, installer-pay) | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> id=foms-settle-tab-products | templates/cs/partials/settlement_dashboard_body.html:108 | type=button | templates/settlement/body.html (tabs, summary, ops, analytics, products, channel, commission, installer-pay) | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> id=foms-settle-tab-channel | templates/cs/partials/settlement_dashboard_body.html:117 | type=button | templates/settlement/body.html (tabs, summary, ops, analytics, products, channel, commission, installer-pay) | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> id=foms-settle-tab-commission | templates/cs/partials/settlement_dashboard_body.html:125 | type=button | templates/settlement/body.html (tabs, summary, ops, analytics, products, channel, commission, installer-pay) | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> id=foms-settle-tab-installer-pay | templates/cs/partials/settlement_dashboard_body.html:131 | type=button | templates/settlement/body.html (tabs, summary, ops, analytics, products, channel, commission, installer-pay) | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-focus 상단 메뉴를 접고 화면 전체를 씁니다 (Esc 로 복귀) | templates/cs/partials/settlement_dashboard_body.html:139 | type=button | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-fs-step=-1 − | templates/cs/partials/settlement_dashboard_body.html:149 | type=button | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-fs-step=1 + | templates/cs/partials/settlement_dashboard_body.html:151 | type=button | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-preset=this_month 이번 달 | templates/cs/partials/settlement_dashboard_body.html:177 | type=button | frontend/settlement/shell/period.ts, templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-preset=last_month 지난 달 | templates/cs/partials/settlement_dashboard_body.html:178 | type=button | templates/settlement/body.html, frontend/settlement/shell/period.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-preset=last_3_months 최근 3개월 | templates/cs/partials/settlement_dashboard_body.html:179 | type=button | templates/settlement/body.html, frontend/settlement/shell/period.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-preset=this_year 올해 | templates/cs/partials/settlement_dashboard_body.html:180 | type=button | frontend/settlement/shell/period.ts, templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <input> data-settlement-date-from 조회 시작일 | templates/cs/partials/settlement_dashboard_body.html:183 | type=date | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <input> data-settlement-date-to 조회 종료일 | templates/cs/partials/settlement_dashboard_body.html:185 | type=date | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-granularity=day 일별 | templates/cs/partials/settlement_dashboard_body.html:189 | type=button | templates/settlement/body.html, frontend/settlement/shell/period.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-granularity=week 주별 | templates/cs/partials/settlement_dashboard_body.html:190 | type=button | templates/settlement/body.html, frontend/settlement/shell/period.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-granularity=month 월별 | templates/cs/partials/settlement_dashboard_body.html:191 | type=button | templates/settlement/body.html, frontend/settlement/shell/period.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-compare 이전 기간 비교 | templates/cs/partials/settlement_dashboard_body.html:193 | type=button | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-cumulative 누적 보기 | templates/cs/partials/settlement_dashboard_body.html:194 | type=button | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <button> data-settlement-retry 다시 시도 | templates/cs/partials/settlement_dashboard_body.html:219 | type=button | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html <summary> class= 표로 보기 | templates/cs/partials/settlement_dashboard_body.html:252, templates/cs/partials/settlement_dashboard_body.html:381 |  | templates/settlement/summary.html (summary), templates/settlement/analytics.html (summary) | 화면 settlement_screens_summary_ops |
| settlement_operations_body.html <button> data-settlement-ops-csv 현재 페이지 CSV 내려받기 | templates/cs/partials/settlement_operations_body.html:66 | type=button | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <button> data-settlement-ops-value=all 전체 | templates/cs/partials/settlement_operations_body.html:84, templates/cs/partials/settlement_operations_body.html:91 | type=button | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <button> data-settlement-ops-value=pending 대기 | templates/cs/partials/settlement_operations_body.html:85 | type=button | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <button> data-settlement-ops-value=issued 청구완료 | templates/cs/partials/settlement_operations_body.html:86 | type=button | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <button> data-settlement-ops-value=일반 일반 | templates/cs/partials/settlement_operations_body.html:92 | type=button | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <button> data-settlement-ops-value=NAVER 네이버 | templates/cs/partials/settlement_operations_body.html:93 | type=button | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <button> data-settlement-ops-retry 다시 시도 | templates/cs/partials/settlement_operations_body.html:116 | type=button | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <form> data-settlement-ops-issue-form | templates/cs/partials/settlement_operations_body.html:129 |  | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <button> data-settlement-ops-issue-cancel 닫기 | templates/cs/partials/settlement_operations_body.html:135 | type=button | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <select> data-settlement-ops-issue-department | templates/cs/partials/settlement_operations_body.html:140 |  | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <input> data-settlement-ops-issue-amount | templates/cs/partials/settlement_operations_body.html:149 | type=number | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <input> data-settlement-ops-issue-reason | templates/cs/partials/settlement_operations_body.html:154 | type=text | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html <button> data-settlement-ops-issue-submit 청구 등록 | templates/cs/partials/settlement_operations_body.html:158 | type=submit | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-retry 다시 시도 | templates/cs/partials/settlement_products_body.html:23 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-sort=expected 예상순 | templates/cs/partials/settlement_products_body.html:48 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-sort=actual 실제순 | templates/cs/partials/settlement_products_body.html:49 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-sort=orders 건수순 | templates/cs/partials/settlement_products_body.html:50 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-ch=actual 실제 | templates/cs/partials/settlement_products_body.html:64 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-ch=expected 예상 | templates/cs/partials/settlement_products_body.html:65 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-se=actual 실제 | templates/cs/partials/settlement_products_body.html:84 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-se=expected 예상 | templates/cs/partials/settlement_products_body.html:85 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-tr=both 둘 다 | templates/cs/partials/settlement_products_body.html:105 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-tr=expected 예상 | templates/cs/partials/settlement_products_body.html:106 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-tr=actual 실제 | templates/cs/partials/settlement_products_body.html:107 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html <button> data-products-trscale 칸마다 눈금 따로 | templates/cs/partials/settlement_products_body.html:109 | type=button | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |

## JS 듣는 움직임 (40)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js pointermove | static/js/settlement/channel.js:666 |  | frontend/settlement/lib/pointer.ts, frontend/settlement/products/channels.ts 등 6곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js pointerleave | static/js/settlement/channel.js:667 |  | frontend/settlement/lib/pointer.ts, frontend/settlement/products/tooltip.ts 등 4곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js focus | static/js/settlement/channel.js:668 |  | frontend/settlement/lib/pointer.ts, frontend/settlement/products/tooltip.ts 등 3곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js blur | static/js/settlement/channel.js:672 |  | frontend/settlement/lib/pointer.ts, frontend/settlement/products/tooltip.ts 등 3곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js click | static/js/settlement/channel.js:1277, static/js/settlement/channel.js:2530, static/js/settlement/channel.js:2660 |  | frontend/settlement/channel/controls.ts, frontend/settlement/channel/kpi.ts 등 10곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js keydown | static/js/settlement/channel.js:1278, static/js/settlement/channel.js:2583 |  | frontend/settlement/channel/controls.ts, frontend/settlement/channel/kpi.ts 등 5곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js change | static/js/settlement/channel.js:2560 |  | frontend/settlement/channel/controls.ts, frontend/settlement/shell/period.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js input | static/js/settlement/channel.js:2571 |  | frontend/settlement/channel/controls.ts, frontend/settlement/channel/ledger.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js focusout | static/js/settlement/channel.js:2870 |  | frontend/settlement/channel/export-menu.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js foms:main-content-swapped | static/js/settlement/channel.js:2900 |  | frontend/settlement/lib/watch.ts, frontend/settlement/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js foms:erp-shell-fragment-swapped | static/js/settlement/channel.js:2901 |  | frontend/settlement/lib/watch.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js DOMContentLoaded | static/js/settlement/channel.js:2902 |  | 없앰: 새 스크립트는 화면 조각과 함께 실려 바로 시작한다(frontend/shell/start.ts) | 시험 tests/frontend/shell/start.test.ts |
| dashboard.js pointermove | static/js/settlement/dashboard.js:496, static/js/settlement/dashboard.js:645, static/js/settlement/dashboard.js:1184, static/js/settlement/dashboard.js:1254, static/js/settlement/dashboard.js:1268, static/js/settlement/dashboard.js:1439 |  | frontend/settlement/lib/pointer.ts, frontend/settlement/products/channels.ts 등 6곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js pointerleave | static/js/settlement/dashboard.js:502, static/js/settlement/dashboard.js:646, static/js/settlement/dashboard.js:1192, static/js/settlement/dashboard.js:1276, static/js/settlement/dashboard.js:1442 |  | frontend/settlement/lib/pointer.ts, frontend/settlement/products/tooltip.ts 등 4곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js focus | static/js/settlement/dashboard.js:504, static/js/settlement/dashboard.js:647 |  | frontend/settlement/lib/pointer.ts, frontend/settlement/products/tooltip.ts 등 3곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js blur | static/js/settlement/dashboard.js:508, static/js/settlement/dashboard.js:651 |  | frontend/settlement/lib/pointer.ts, frontend/settlement/products/tooltip.ts 등 3곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js keydown | static/js/settlement/dashboard.js:509, static/js/settlement/dashboard.js:2175, static/js/settlement/dashboard.js:2340 |  | frontend/settlement/channel/controls.ts, frontend/settlement/channel/kpi.ts 등 5곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js click | static/js/settlement/dashboard.js:2121 |  | frontend/settlement/channel/controls.ts, frontend/settlement/channel/kpi.ts 등 10곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js change | static/js/settlement/dashboard.js:2178 |  | frontend/settlement/channel/controls.ts, frontend/settlement/shell/period.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js foms:main-content-swapped | static/js/settlement/dashboard.js:2335 |  | frontend/settlement/lib/watch.ts, frontend/settlement/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js foms:erp-shell-fragment-swapped | static/js/settlement/dashboard.js:2336 |  | frontend/settlement/lib/watch.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js DOMContentLoaded | static/js/settlement/dashboard.js:2337 |  | 없앰: 새 스크립트는 화면 조각과 함께 실려 바로 시작한다(frontend/shell/start.ts) | 시험 tests/frontend/shell/start.test.ts |
| dashboard.js resize | static/js/settlement/dashboard.js:2338 |  | frontend/settlement/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js click | static/js/settlement/operations.js:900 |  | frontend/settlement/channel/controls.ts, frontend/settlement/channel/kpi.ts 등 10곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js submit | static/js/settlement/operations.js:953 |  | frontend/settlement/ops/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js foms:main-content-swapped | static/js/settlement/operations.js:1064 |  | frontend/settlement/lib/watch.ts, frontend/settlement/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js foms:erp-shell-fragment-swapped | static/js/settlement/operations.js:1065 |  | frontend/settlement/lib/watch.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js DOMContentLoaded | static/js/settlement/operations.js:1066 |  | 없앰: 새 스크립트는 화면 조각과 함께 실려 바로 시작한다(frontend/shell/start.ts) | 시험 tests/frontend/shell/start.test.ts |
| products-cards.js pointermove | static/js/settlement/products-cards.js:240 |  | frontend/settlement/products/channels.ts, frontend/settlement/products/tooltip.ts 등 6곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| products-core.js pointermove | static/js/settlement/products-core.js:128 |  | frontend/settlement/products/channels.ts, frontend/settlement/products/tooltip.ts 등 6곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| products-core.js pointerleave | static/js/settlement/products-core.js:132 |  | frontend/settlement/products/tooltip.ts, frontend/settlement/lib/pointer.ts 등 4곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| products-core.js focus | static/js/settlement/products-core.js:133 |  | frontend/settlement/products/tooltip.ts, frontend/settlement/lib/pointer.ts 등 3곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| products-core.js blur | static/js/settlement/products-core.js:137 |  | frontend/settlement/products/tooltip.ts, frontend/settlement/lib/pointer.ts 등 3곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| products.js click | static/js/settlement/products.js:136 |  | frontend/settlement/products/tab.ts, frontend/settlement/channel/controls.ts 등 10곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| products.js foms:main-content-swapped | static/js/settlement/products.js:286 |  | frontend/settlement/lib/watch.ts, frontend/settlement/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| products.js foms:erp-shell-fragment-swapped | static/js/settlement/products.js:287 |  | frontend/settlement/lib/watch.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| products.js DOMContentLoaded | static/js/settlement/products.js:288 |  | 없앰: 새 스크립트는 화면 조각과 함께 실려 바로 시작한다(frontend/shell/start.ts) | 시험 tests/frontend/shell/start.test.ts |
| settlement-url-state.js foms:main-content-swapped | static/js/settlement/settlement-url-state.js:59 |  | frontend/settlement/lib/watch.ts, frontend/settlement/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| settlement-url-state.js foms:erp-shell-fragment-swapped | static/js/settlement/settlement-url-state.js:60 |  | frontend/settlement/lib/watch.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| settlement-url-state.js DOMContentLoaded | static/js/settlement/settlement-url-state.js:61 |  | 없앰: 새 스크립트는 화면 조각과 함께 실려 바로 시작한다(frontend/shell/start.ts) | 시험 tests/frontend/shell/start.test.ts |

## JS 누르는 자리 (42)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js [data-settlement-ch-export] | static/js/settlement/channel.js:2535 |  | frontend/settlement/channel.ts, frontend/settlement/channel/controls.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js [data-settlement-ch-export-btn] | static/js/settlement/channel.js:2536 |  | frontend/settlement/channel/controls.ts, frontend/settlement/channel/export-menu.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js [data-settlement-ch-export-kind] | static/js/settlement/channel.js:2540 |  | frontend/settlement/channel/controls.ts | 누르기 settlement_channel, 화면 settlement_screens |
| channel.js [data-settlement-ch-sync-btn] | static/js/settlement/channel.js:2541 |  | frontend/settlement/channel.ts, frontend/settlement/channel/controls.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js [data-settlement-ch-backfill-btn] | static/js/settlement/channel.js:2542 |  | frontend/settlement/channel/controls.ts | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js [data-settlement-ch-retry] | static/js/settlement/channel.js:2544 |  | 없앰: 옛 코드에도 이 표지를 단 단추가 없어 아무도 누를 수 없던 자리 | 옛 템플릿과 스크립트 어디에도 이 표지를 단 단추가 없음을 찾아봄 |
| channel.js [data-settlement-ch-ledger] | static/js/settlement/channel.js:2545 |  | frontend/settlement/channel/ledger.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js [data-settlement-ch-page] | static/js/settlement/channel.js:2550 |  | frontend/settlement/channel/controls.ts (valueOf, data-settlement-ch-page) | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js [data-settlement-ch-basis] | static/js/settlement/channel.js:2563 |  | frontend/settlement/channel/board.ts, frontend/settlement/channel/controls.ts 등 3곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js [data-settlement-ch-granularity] | static/js/settlement/channel.js:2564 |  | frontend/settlement/channel/board.ts, frontend/settlement/channel/controls.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js [data-settlement-ch-from] | static/js/settlement/channel.js:2565 |  | 없앰: 시작 · 종료 칸은 옛 화면에서도 늘 감춰져 있어 바꿀 수 없던 칸. 기간은 위쪽 기간 바에서 고르고 frontend/settlement/channel/shell-watch.ts 가 따른다 | 브라우저로 재 봄: 옛 화면과 새 화면 모두 PC · 휴대폰 크기에서 두 칸의 폭이 0 |
| channel.js [data-settlement-ch-to] | static/js/settlement/channel.js:2566 |  | 없앰: 시작 · 종료 칸은 옛 화면에서도 늘 감춰져 있어 바꿀 수 없던 칸. 기간은 위쪽 기간 바에서 고르고 frontend/settlement/channel/shell-watch.ts 가 따른다 | 브라우저로 재 봄: 옛 화면과 새 화면 모두 PC · 휴대폰 크기에서 두 칸의 폭이 0 |
| channel.js [data-settlement-ch-type] | static/js/settlement/channel.js:2567 |  | frontend/settlement/channel/controls.ts | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js [data-settlement-ch-q] | static/js/settlement/channel.js:2573, static/js/settlement/channel.js:2591 |  | frontend/settlement/channel/controls.ts | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js [data-settlement-active-tab] | static/js/settlement/channel.js:2627, static/js/settlement/channel.js:2750, static/js/settlement/channel.js:2786 |  | frontend/settlement/channel.ts, frontend/settlement/ops/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-tab] | static/js/settlement/dashboard.js:2099, static/js/settlement/dashboard.js:2122 |  | frontend/settlement/channel/strip.ts, frontend/settlement/shell/tabs.ts 등 3곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-preset] | static/js/settlement/dashboard.js:2127 |  | frontend/settlement/shell/period.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-granularity] | static/js/settlement/dashboard.js:2134 |  | frontend/settlement/shell/period.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-compare] | static/js/settlement/dashboard.js:2144 |  | frontend/settlement/shell/period.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-cumulative] | static/js/settlement/dashboard.js:2151 |  | frontend/settlement/shell/period.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-retry] | static/js/settlement/dashboard.js:2158 |  | frontend/settlement/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-focus] | static/js/settlement/dashboard.js:2162 |  | frontend/settlement/shell/focus-mode.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-fs-step] | static/js/settlement/dashboard.js:2166 |  | frontend/settlement/shell/font-scale.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-focus-exit] | static/js/settlement/dashboard.js:2171 |  | frontend/settlement/shell/focus-mode.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| dashboard.js [data-settlement-date-from], [data-settlement-date-to] | static/js/settlement/dashboard.js:2180 |  | frontend/settlement/shell/period.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js [data-settlement-date-range] | static/js/settlement/operations.js:247 |  | frontend/settlement/lib/period-range.ts, frontend/settlement/ops/api.ts 등 3곳 | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js [data-settlement-ops-value] | static/js/settlement/operations.js:904 |  | frontend/settlement/ops/main.ts, frontend/settlement/ops/view.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js [data-settlement-ops-filter] | static/js/settlement/operations.js:906 |  | frontend/settlement/ops/main.ts, frontend/settlement/ops/view.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js [data-settlement-ops-bucket] | static/js/settlement/operations.js:911 |  | frontend/settlement/ops/main.ts | 누르기 settlement_ops, 누르기 settlement_summary |
| operations.js [data-settlement-ops-bucket-clear] | static/js/settlement/operations.js:916 |  | frontend/settlement/ops/main.ts | 누르기 settlement_ops, 화면 settlement_screens |
| operations.js [data-settlement-ops-page] | static/js/settlement/operations.js:920 |  | frontend/settlement/ops/main.ts | 누르기 settlement_ops, 누르기 settlement_summary |
| operations.js [data-settlement-ops-confirm] | static/js/settlement/operations.js:930 |  | frontend/settlement/ops/main.ts | 누르기 settlement_ops, 누르기 settlement_summary |
| operations.js [data-settlement-ops-issue] | static/js/settlement/operations.js:935 |  | frontend/settlement/ops/main.ts | 누르기 settlement_ops, 누르기 settlement_summary |
| operations.js [data-settlement-ops-issue-cancel] | static/js/settlement/operations.js:940 |  | frontend/settlement/ops/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js [data-settlement-ops-csv] | static/js/settlement/operations.js:944 |  | frontend/settlement/ops/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js [data-settlement-ops-retry] | static/js/settlement/operations.js:948 |  | frontend/settlement/ops/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js [data-settlement-active-tab] | static/js/settlement/operations.js:1008 |  | frontend/settlement/channel.ts, frontend/settlement/ops/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| products.js [data-settlement-active-tab] | static/js/settlement/products.js:47 |  | frontend/settlement/channel.ts, frontend/settlement/ops/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| products.js [data-products-retry] | static/js/settlement/products.js:139 |  | frontend/settlement/products/tab.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| products.js [data-products-fam] | static/js/settlement/products.js:143 |  | frontend/settlement/products/controls.ts | 누르기 settlement_products, 누르기 settlement_summary |
| products.js [data-products-trscale] | static/js/settlement/products.js:150 |  | frontend/settlement/products/controls.ts, frontend/settlement/products/render.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| products.js [ | static/js/settlement/products.js:156 |  | frontend/settlement/products/controls.ts (SEGMENT_KEYS) | 시험 tests/frontend/settlement/products-cards.test.ts |

## JS 부르는 주소 (9)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js /api/settlement/channel | static/js/settlement/channel.js:47 |  | templates/settlement/channel.html | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js /api/settlement/channel/sync | static/js/settlement/channel.js:48 |  | templates/settlement/channel.html | 누르기 settlement_channel, 누르기 settlement_sync |
| channel.js /api/settlement/channel/export.csv | static/js/settlement/channel.js:54 |  | templates/settlement/channel.html | 누르기 settlement_channel, 답 settlement_channel |
| channel.js /api/settlement/channel/sync/progress | static/js/settlement/channel.js:79 |  | templates/settlement/channel.html | 누르기 settlement_channel, 누르기 settlement_sync |
| dashboard.js /api/settlement/aggregates | static/js/settlement/dashboard.js:38 |  | frontend/settlement/main.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js /api/settlement/rows | static/js/settlement/operations.js:47 |  | frontend/settlement/ops/api.ts, frontend/settlement/ops/model.ts 등 3곳 | 누르기 settlement_ops, 누르기 settlement_summary |
| operations.js /api/orders/ | static/js/settlement/operations.js:53, static/js/settlement/operations.js:56 |  | frontend/settlement/ops/api.ts | 누르기 settlement_channel, 누르기 settlement_ops |
| operations.js /payment-confirm | static/js/settlement/operations.js:53 |  | frontend/settlement/ops/api.ts (payment-confirm) | 시험 tests/frontend/settlement/ops-actions.test.ts |
| products.js /api/settlement/products | static/js/settlement/products.js:26 |  | frontend/settlement/products/request.ts | 누르기 settlement_products, 누르기 settlement_summary |

## JS 붙이는 표지 (36)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js data-settlement-ch-slot | static/js/settlement/channel.js:1045, static/js/settlement/channel.js:1686, static/js/settlement/channel.js:1710, static/js/settlement/channel.js:1716 |  | 없앰: 이미 만든 자리를 다시 찾던 표지. 이제 frontend/settlement/channel/ledger.ts 가 만든 자리를 변수로 쥐고 있다 | 시험 tests/frontend/settlement/channel-ledger.test.ts |
| channel.js data-settlement-ch-export-kind | static/js/settlement/channel.js:1170 |  | frontend/settlement/channel/export-menu.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js data-settlement-ch-export-menu | static/js/settlement/channel.js:1195 |  | frontend/settlement/channel/export-menu.ts (s-ch-export-menu) | 누르기 settlement_channel, 화면 settlement_screens |
| channel.js data-settlement-ch-kpi | static/js/settlement/channel.js:1242 |  | frontend/settlement/channel/kpi.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js data-settlement-ch-holdback-detail | static/js/settlement/channel.js:1385 |  | frontend/settlement/channel/holdback.ts (HOLDBACK_PANEL_ID, foms-settle-ch-holdback-detail) | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js data-settlement-ch-type | static/js/settlement/channel.js:1743 |  | frontend/settlement/channel/ledger.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js data-settlement-ch-q | static/js/settlement/channel.js:1751 |  | frontend/settlement/channel/ledger.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js data-settlement-ch-typesig | static/js/settlement/channel.js:1776 |  | 없앰: 유형 후보가 바뀌었는지 견주던 표지. 이제 frontend/settlement/channel/ledger.ts 가 지금 보이는 후보와 바로 견준다 | 시험 tests/frontend/settlement/channel-ask.test.ts |
| channel.js data-label | static/js/settlement/channel.js:1823 |  | frontend/settlement/channel/table.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js data-settlement-ch-page | static/js/settlement/channel.js:2005 |  | frontend/settlement/channel/controls.ts, frontend/settlement/channel/ledger-foot.ts | 화면 settlement_screens_products_channel, 누르기 settlement_channel |
| channel.js data-foms-no-autodismiss | static/js/settlement/channel.js:2083 |  | frontend/settlement/channel/vat.ts, templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| channel.js data-settlement-ch-progress | static/js/settlement/channel.js:2376 |  | frontend/settlement/channel/sync-head.ts (progressBar, s-ch-prog-head) | 누르기 settlement_channel, 누르기 settlement_sync |
| channel.js data-settlement-ch-backfill | static/js/settlement/channel.js:2430 |  | frontend/settlement/channel/backfill.ts (s-ch-backfill) | 누르기 settlement_channel, 누르기 settlement_shapes |
| channel.js data-settlement-ch-backfill-btn | static/js/settlement/channel.js:2450 |  | frontend/settlement/channel/backfill.ts | 화면 settlement_screens_products_channel, 누르기 settlement_channel |
| channel.js data-from | static/js/settlement/channel.js:2451 |  | frontend/settlement/channel/backfill.ts | 화면 settlement_screens_products_channel, 누르기 settlement_channel |
| channel.js data-settlement-ch-strip-open | static/js/settlement/channel.js:2659 |  | frontend/settlement/channel/strip.ts (s-ch-strip-open) | 누르기 settlement_channel, 누르기 settlement_ops |
| channel.js data-settlement-ch-strip-mounted | static/js/settlement/channel.js:2679 |  | 없앰: 두 번 켜지지 않게 막던 표지. 이제 frontend/shell/start.ts 가 막는다 | 시험 tests/frontend/shell/start.test.ts |
| channel.js data-settlement-ch-mounted | static/js/settlement/channel.js:2820 |  | frontend/settlement/channel.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| dashboard.js data-settlement-kpi | static/js/settlement/dashboard.js:693 |  | frontend/settlement/summary/kpi.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| dashboard.js data-settlement-stage | static/js/settlement/dashboard.js:1162 |  | frontend/settlement/summary/cards.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| dashboard.js data-settlement-channel | static/js/settlement/dashboard.js:1230, static/js/settlement/dashboard.js:1580 |  | frontend/settlement/summary/channels.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| dashboard.js data-settlement-date-range | static/js/settlement/dashboard.js:2012 |  | frontend/settlement/channel/shell-watch.ts, frontend/settlement/ops/main.ts 등 4곳 | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| dashboard.js data-settlement-active-tab | static/js/settlement/dashboard.js:2084 |  | frontend/settlement/channel/shell-watch.ts, frontend/settlement/ops/main.ts 등 6곳 | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| dashboard.js data-settlement-mounted | static/js/settlement/dashboard.js:2287 |  | 없앰: 두 번 켜지지 않게 막던 표지. 이제 frontend/shell/start.ts 가 막는다 | 시험 tests/frontend/shell/start.test.ts |
| operations.js data-settlement-ops-kpi | static/js/settlement/operations.js:305 |  | frontend/settlement/ops/summary.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js data-settlement-ops-bucket | static/js/settlement/operations.js:366 |  | frontend/settlement/ops/summary.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js data-settlement-ops-confirm | static/js/settlement/operations.js:547 |  | frontend/settlement/ops/table.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js data-settlement-ops-issue | static/js/settlement/operations.js:553 |  | frontend/settlement/ops/table.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js data-settlement-ops-row | static/js/settlement/operations.js:572 |  | frontend/settlement/ops/table.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js data-settlement-ops-page | static/js/settlement/operations.js:620 |  | frontend/settlement/ops/summary.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| operations.js data-settlement-ops-bucket-clear | static/js/settlement/operations.js:662 |  | frontend/settlement/ops/summary.ts | 화면 settlement_screens, 화면 settlement_screens_summary_ops |
| operations.js data-settlement-ops-mounted | static/js/settlement/operations.js:1030 |  | 없앰: 두 번 켜지지 않게 막던 표지. 이제 frontend/shell/start.ts 가 막는다 | 시험 tests/frontend/shell/start.test.ts |
| products-cards.js data-l | static/js/settlement/products-cards.js:106 |  | frontend/settlement/products/families.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| products-cards.js data-products-fam | static/js/settlement/products-cards.js:139 |  | frontend/settlement/products/families.ts | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| products.js data-settlement-products-mounted | static/js/settlement/products.js:247 |  | 없앰: 두 번 켜지지 않게 막던 표지. 이제 frontend/shell/start.ts 가 막는다 | 시험 tests/frontend/shell/start.test.ts |
| settlement-url-state.js data-settlement-url-bound | static/js/settlement/settlement-url-state.js:44 |  | 없앰: 두 번 켜지지 않게 막던 표지. 이제 frontend/shell/start.ts 가 막는다 | 시험 tests/frontend/shell/start.test.ts |

## 화면이 넘기는 주소 (7)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| settlement_channel_body.html data-settlement-ch-api | templates/cs/partials/settlement_channel_body.html | /api/settlement/channel | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html data-settlement-ch-sync-api | templates/cs/partials/settlement_channel_body.html | /api/settlement/channel/sync | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html data-settlement-ch-progress-api | templates/cs/partials/settlement_channel_body.html | /api/settlement/channel/sync/progress | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_channel_body.html data-settlement-ch-export-api | templates/cs/partials/settlement_channel_body.html | /api/settlement/channel/export.csv | templates/settlement/channel.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_dashboard_body.html data-aggregates-url | templates/cs/partials/settlement_dashboard_body.html | {{ url_for('settlement_api.api_settlement_aggregates') }} | templates/settlement/body.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_operations_body.html data-rows-url | templates/cs/partials/settlement_operations_body.html | {{ url_for('settlement_api.api_settlement_rows') }} | templates/settlement/ops.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |
| settlement_products_body.html data-products-url | templates/cs/partials/settlement_products_body.html | {{ url_for('settlement_api.api_settlement_products') }} | templates/settlement/products.html | 화면 settlement_screens, 화면 settlement_screens_products_channel |

## DB 칸 (85)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| naver_settle_sync_runs.id | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/sync.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_sync_runs.channel | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/sync.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_sync_runs.started_at | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_sync_runs.finished_at | foms/api/cs/settlement_channel.py |  | foms/areas/settlement/service/sync.py | 시험 tests/domains/test_settlement_channel_api.py |
| naver_settle_sync_runs.status | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/recon.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_sync_runs.trigger | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/recon.py | 누르기 settlement_channel, 누르기 settlement_ops |
| naver_settle_sync_runs.actor_user_id | foms/api/cs/settlement_channel.py |  | foms/areas/settlement/service/sync.py | 시험 tests/domains/test_settlement_channel_api.py |
| naver_settle_sync_runs.stats | foms/api/cs/settlement_channel.py |  | foms/areas/settlement/service/channel/recon.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_sync_runs.error | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/recon.py | 누르기 settlement_channel, 누르기 settlement_ops |
| external_order_links.id | foms/services/settlement_aggregation.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/orders.py | 답 settlement_read, 누르기 settlement_channel |
| external_order_links.channel | foms/services/settlement_aggregation.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/orders.py | 답 settlement_read, 누르기 settlement_channel |
| external_order_links.order_id | foms/services/settlement_aggregation.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/orders.py | 답 settlement_read, 누르기 settlement_channel |
| orders.id | foms/services/settlement_aggregation.py, foms/services/settlement_channel.py, foms/services/settlement_deduction_service.py, foms/services/settlement_products.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/deductions.py 등 6곳 | 답 settlement_channel, 답 settlement_read |
| orders.status | foms/services/settlement_aggregation.py, foms/services/settlement_channel.py, foms/services/settlement_deduction_service.py, foms/services/settlement_products.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/orders.py, foms/areas/settlement/queries/products.py 등 4곳 | 답 settlement_read, 누르기 settlement_channel |
| orders.manager_name | foms/services/settlement_aggregation.py |  | foms/areas/settlement/queries/summary.py | 답 settlement_read, 누르기 settlement_channel |
| orders.is_erp_order | foms/services/settlement_aggregation.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/orders.py | 답 settlement_read, 누르기 settlement_channel |
| orders.structured_data | foms/services/settlement_aggregation.py, foms/services/settlement_channel.py, foms/services/settlement_deduction_service.py, foms/services/settlement_products.py, foms/services/settlement_rows.py, foms/services/settlement_source.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/orders.py | 답 settlement_channel, 답 settlement_read |
| orders.erp_stage_code | foms/services/settlement_aggregation.py |  | foms/areas/settlement/queries/summary.py | 답 settlement_read, 누르기 settlement_channel |
| orders.as_axis_status | foms/services/settlement_aggregation.py |  | foms/areas/settlement/queries/summary.py | 답 settlement_read, 누르기 settlement_channel |
| naver_settle_case.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.search_date | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.settle_basis_date | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.settle_expect_date | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.settle_complete_date | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.order_id | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  | foms/areas/settlement/service/channel/recon.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.product_order_id | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/recon.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.settle_type | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.product_name | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/recon.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.pay_settle_amount | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.selling_interlock_commission_amount | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.settle_expect_amount | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.foms_order_id | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/service/channel/ledger.py | 답 settlement_channel, 답 settlement_read |
| naver_settle_case.link_id | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_case.match_status | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_commission.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/channel_export.py 등 3곳 | 답 settlement_channel, 답 settlement_write |
| naver_settle_commission.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/channel_export.py 등 3곳 | 답 settlement_channel, 답 settlement_read |
| naver_settle_commission.search_date | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/channel_ledger.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_commission.product_order_id | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/columns.py | 시험 tests/domains/test_settlement_channel_export_columns.py |
| naver_settle_commission.product_name | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/columns.py | 시험 tests/domains/test_settlement_channel_export_columns.py |
| naver_settle_commission.settle_type | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_commission.settle_basis_date | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_commission.settle_expect_date | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/channel_ledger.py | 답 settlement_channel, 답 settlement_read |
| naver_settle_commission.settle_complete_date | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 답 settlement_read |
| naver_settle_commission.commission_type | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_commission.commission_amount | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_commission.maximum_selling_interlock_commission_amount | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_daily.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/channel_export.py 등 3곳 | 답 settlement_channel, 답 settlement_write |
| naver_settle_daily.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_daily.settle_expect_date | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_daily.settle_complete_date | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/service/channel/dashboard.py 등 3곳 | 답 settlement_channel, 답 settlement_read |
| naver_settle_daily.settle_amount | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/dashboard.py, foms/areas/settlement/service/channel/recon.py 등 3곳 | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_daily.pay_settle_amount | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 답 settlement_read |
| naver_settle_daily.pay_holdback_amount | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_daily.settlement_limit_amount | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_daily.settle_method_type | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/dashboard.py, foms/areas/settlement/service/channel/recon.py 등 3곳 | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_daily.bank_type | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/dashboard.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_daily.depositor_name | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/dashboard.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_settle_daily.account_no | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/dashboard.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_vat_case.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  | foms/areas/settlement/queries/channel_export.py, foms/areas/settlement/queries/channel_ledger.py | 답 settlement_channel, 답 settlement_write |
| naver_vat_case.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  | foms/areas/settlement/queries/channel_export.py, foms/areas/settlement/queries/channel_ledger.py | 답 settlement_channel, 답 settlement_write |
| naver_vat_case.settle_basis_date | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/columns.py | 시험 tests/domains/test_settlement_channel_export_columns.py |
| naver_vat_case.order_id | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/columns.py | 시험 tests/domains/test_settlement_channel_export_columns.py |
| naver_vat_case.product_order_id | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/columns.py | 시험 tests/domains/test_settlement_channel_export_columns.py |
| naver_vat_case.status | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/columns.py | 시험 tests/domains/test_settlement_channel_export_columns.py |
| naver_vat_case.product_name | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/columns.py | 시험 tests/domains/test_settlement_channel_export_columns.py |
| naver_vat_daily.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/channel_export.py | 답 settlement_channel, 답 settlement_write |
| naver_vat_daily.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  | foms/areas/settlement/queries/channel.py, foms/areas/settlement/queries/channel_export.py | 답 settlement_channel, 답 settlement_read |
| naver_vat_daily.settle_basis_date | foms/services/settlement_channel.py |  | foms/areas/settlement/queries/channel.py | 답 settlement_channel, 누르기 settlement_channel |
| naver_vat_daily.is_final | foms/services/settlement_channel.py |  | foms/areas/settlement/service/channel/export_columns.py | 시험 tests/domains/test_settlement_channel_export_columns.py |
| system_settings.setting_value | foms/services/settlement_channel.py |  | foms/core/settings.py, foms/services/sales_commission/settings.py | 답 settlement_channel, 답 settlement_read |
| order_events.id | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| order_events.order_id | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| order_events.event_type | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| order_events.payload | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| order_events.created_by_user_id | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| security_logs.id | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| security_logs.timestamp | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py (SecurityLog) | 시험 tests/domains/test_settlement_deductions_routes.py |
| security_logs.user_id | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| security_logs.message | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| users.id | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| users.name | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/service/deductions.py | 답 settlement_channel, 답 settlement_read |
| users.team | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/service/deductions.py | 답 settlement_channel, 답 settlement_read |
| users.is_active | foms/services/settlement_deduction_service.py |  | foms/areas/settlement/queries/deductions.py | 답 settlement_channel, 답 settlement_read |
| orders.customer_name | foms/services/settlement_rows.py |  | foms/areas/settlement/queries/rows.py | 답 settlement_read, 누르기 settlement_ops |
