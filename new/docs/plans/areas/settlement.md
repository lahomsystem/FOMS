# 기능 목록: 정산

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (10)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| POST /api/orders/<int:order_id>/settlement/issue | foms/api/cs/settlement_deductions.py:67 | 권한 정책 FINANCE_MUTATION / 대기열 push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/settlement/deductions/<ded_id>/void | foms/api/cs/settlement_deductions.py:97 | 권한 정책 SALES_COMMISSION_WRITE, 안에서 is_accounting_or_admin / 대기열 push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| GET /erp/settlement | foms/web/cs/settlement_dashboard.py:90 | 권한 login_required, 안에서 can_view_settlement_dashboard, 안에서 can_view_channel_settlement / |  |  |
| GET /api/settlement/aggregates | foms/api/cs/settlement.py:93 | 권한 login_required, 안에서 can_view_settlement_dashboard, 안에서 can_view_manager_breakdown / 표 external_order_links, orders |  |  |
| GET /api/settlement/rows | foms/api/cs/settlement.py:142 | 권한 login_required, 안에서 can_view_channel_settlement, 안에서 can_view_settlement_dashboard / 표 external_order_links, naver_settle_case, orders |  |  |
| GET /api/settlement/products | foms/api/cs/settlement.py:195 | 권한 login_required, 안에서 can_view_settlement_dashboard / 표 external_order_links, orders |  |  |
| GET /api/settlement/channel | foms/api/cs/settlement_channel.py:216 | 권한 login_required, 안에서 can_view_channel_settlement / 표 naver_settle_case, naver_settle_commission, naver_settle_daily, naver_settle_sync_runs, naver_vat_daily, orders, system_settings |  |  |
| POST /api/settlement/channel/sync | foms/api/cs/settlement_channel.py:355 | 권한 login_required, 정책 SETTLEMENT_CHANNEL_SYNC, 안에서 log_access, 안에서 can_view_channel_settlement / 대기열 naver_settle_sync · 저장 · 표 security_logs |  |  |
| GET /api/settlement/channel/sync/progress | foms/api/cs/settlement_channel.py:406 | 권한 login_required, 안에서 can_view_channel_settlement / 표 naver_settle_sync_runs |  |  |
| GET /api/settlement/channel/export.csv | foms/api/cs/settlement_channel.py:510 | 권한 login_required, 안에서 can_view_channel_settlement / 저장 · 표 security_logs |  |  |

## 빌려 쓰는 곳 (25)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/admin/sales_freelancers.py → settlement_channel_access.is_accounting_or_admin | foms/api/admin/sales_freelancers.py | 관리자 · 기록 |  |  |
| foms/api/cs/__init__.py → settlement.settlement_api_bp | foms/api/cs/__init__.py | AS |  |  |
| foms/api/cs/__init__.py → settlement_channel.settlement_channel_api_bp | foms/api/cs/__init__.py | AS |  |  |
| foms/api/cs/as_fault_routes.py → settlement_channel_access.is_accounting_or_admin | foms/api/cs/as_fault_routes.py | AS |  |  |
| foms/api/cs/dashboard.py → settlement_deduction_service.SETTLEMENT_DEPARTMENTS | foms/api/cs/dashboard.py | 완료 |  |  |
| foms/api/installer_pay/__init__.py → settlement_channel_access.is_accounting_or_admin | foms/api/installer_pay/__init__.py | 수당 · 시공비 |  |  |
| foms/api/remake.py → settlement_channel_access.is_accounting_or_admin | foms/api/remake.py | 생산 |  |  |
| foms/api/sales_commission.py → settlement_channel_access.is_accounting_or_admin | foms/api/sales_commission.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/line_tick_view.py → settlement_channel_access.ACCOUNTING_TEAM | foms/services/installer_pay/line_tick_view.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/line_tick_view.py → settlement_channel_access.is_accounting_or_admin | foms/services/installer_pay/line_tick_view.py | 수당 · 시공비 |  |  |
| foms/services/notifications/installer_pay_inquiry_notice.py → settlement_channel_access.is_accounting_or_admin | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 |  |  |
| foms/services/orders/dashboard_control_tower.py → settlement_source.ARRAY_ITEMS | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_control_tower.py → settlement_source.fetch_settlement_rows | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/sales_commission/calc.py → settlement_deductions.valid_deductions | foms/services/sales_commission/calc.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/links.py → settlement_source.fetch_settlement_rows | foms/services/sales_commission/links.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/read_model.py → settlement_deductions.valid_deductions | foms/services/sales_commission/read_model.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/read_model.py → settlement_source.ARRAY_ITEMS | foms/services/sales_commission/read_model.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/read_model.py → settlement_source.fetch_settlement_rows | foms/services/sales_commission/read_model.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/statement_detail.py → settlement_source.ARRAY_ITEMS | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/statement_detail.py → settlement_source.fetch_settlement_rows | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 |  |  |
| foms/web/admin/sales_freelancers.py → settlement_channel_access.is_accounting_or_admin | foms/web/admin/sales_freelancers.py | 관리자 · 기록 |  |  |
| foms/web/cs/__init__.py → settlement_dashboard.erp_settlement_page_bp | foms/web/cs/__init__.py | AS |  |  |
| foms/web/cs/completion_dashboard.py → settlement_deductions.has_valid_deduction | foms/web/cs/completion_dashboard.py | 완료 |  |  |
| foms/web/cs/completion_dashboard.py → settlement_deductions.settlement_valid_deductions | foms/web/cs/completion_dashboard.py | 완료 |  |  |
| foms/web/sales_commission.py → settlement_channel_access.is_accounting_or_admin | foms/web/sales_commission.py | 수당 · 시공비 |  |  |

## 화면 요소 (97)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js <div> class=s-ch-share | static/js/settlement/channel.js:801 |  |  |  |
| channel.js <div> class=s-ch-meter | static/js/settlement/channel.js:847 |  |  |  |
| channel.js <a> data-settlement-ch-export-kind | static/js/settlement/channel.js:1167 |  |  |  |
| channel.js <div> data-settlement-ch-export-menu | static/js/settlement/channel.js:1194 |  |  |  |
| channel.js <div> data-settlement-ch-kpi | static/js/settlement/channel.js:1241 |  |  |  |
| channel.js <div> class=s-ch-kpi-sub | static/js/settlement/channel.js:1260 |  |  |  |
| channel.js <div> id | static/js/settlement/channel.js:1383 |  |  |  |
| channel.js <span> data-settlement-ch-slot=exc-count | static/js/settlement/channel.js:1685 |  |  |  |
| channel.js <div> data-settlement-ch-slot=tools | static/js/settlement/channel.js:1709 |  |  |  |
| channel.js <div> data-settlement-ch-slot=ledger-body | static/js/settlement/channel.js:1715 |  |  |  |
| channel.js <select> data-settlement-ch-type 유형 필터 | static/js/settlement/channel.js:1742 |  |  |  |
| channel.js <input> data-settlement-ch-q 예외 큐는 조회 조건 전체를 대상으로 계산됩니다. | static/js/settlement/channel.js:1749 |  |  |  |
| channel.js <summary> class= | static/js/settlement/channel.js:1860 |  |  |  |
| channel.js <summary> class=s-ch-group-sum | static/js/settlement/channel.js:1958 |  |  |  |
| channel.js <button> data-settlement-ch-page | static/js/settlement/channel.js:2003 |  |  |  |
| channel.js <div> data-foms-no-autodismiss | static/js/settlement/channel.js:2082 |  |  |  |
| channel.js <a> class=s-ch-link 열기 | static/js/settlement/channel.js:2219 |  |  |  |
| channel.js <div> data-settlement-ch-progress | static/js/settlement/channel.js:2375 |  |  |  |
| channel.js <button> data-settlement-ch-backfill-btn 이 구간 받아오기 | static/js/settlement/channel.js:2448 |  |  |  |
| channel.js <input> class= | static/js/settlement/channel.js:2571 |  |  |  |
| channel.js <button> data-settlement-ch-strip-open 네이버 정산 열기 → | static/js/settlement/channel.js:2657 |  |  |  |
| dashboard.js <div> data-settlement-kpi | static/js/settlement/dashboard.js:691 |  |  |  |
| dashboard.js <div> aria-label=청구완료 청구완료 | static/js/settlement/dashboard.js:1115 |  |  |  |
| dashboard.js <div> data-settlement-stage | static/js/settlement/dashboard.js:1160 |  |  |  |
| dashboard.js <div> data-settlement-channel | static/js/settlement/dashboard.js:1228, static/js/settlement/dashboard.js:1578 |  |  |  |
| dashboard.js <div> class=s-meter | static/js/settlement/dashboard.js:1489 |  |  |  |
| operations.js <div> data-settlement-ops-kpi | static/js/settlement/operations.js:304 |  |  |  |
| operations.js <button> data-settlement-ops-bucket | static/js/settlement/operations.js:364 |  |  |  |
| operations.js <button> data-settlement-ops-confirm 입금 확인 | static/js/settlement/operations.js:545 |  |  |  |
| operations.js <button> data-settlement-ops-issue 정산 청구 | static/js/settlement/operations.js:551 |  |  |  |
| operations.js <tr> data-settlement-ops-row | static/js/settlement/operations.js:571 |  |  |  |
| operations.js <button> data-settlement-ops-page | static/js/settlement/operations.js:616 |  |  |  |
| operations.js <button> data-settlement-ops-bucket-clear=1 경과 | static/js/settlement/operations.js:660 |  |  |  |
| operations.js <a> class= | static/js/settlement/operations.js:864 |  |  |  |
| products-cards.js <div> data-l | static/js/settlement/products-cards.js:105 |  |  |  |
| products-cards.js <button> data-products-fam | static/js/settlement/products-cards.js:137 |  |  |  |
| settlement_channel_body.html <button> data-settlement-ch-sync-btn 지금 동기화 | templates/cs/partials/settlement_channel_body.html:36 | type=button |  |  |
| settlement_channel_body.html <button> data-settlement-ch-export-btn CSV 내보내기 ▾ | templates/cs/partials/settlement_channel_body.html:44 | type=button |  |  |
| settlement_channel_body.html <input> data-settlement-ch-from 조회 시작일 | templates/cs/partials/settlement_channel_body.html:61 | type=date |  |  |
| settlement_channel_body.html <input> data-settlement-ch-to 조회 종료일 | templates/cs/partials/settlement_channel_body.html:65 | type=date |  |  |
| settlement_channel_body.html <select> data-settlement-ch-granularity 집계 단위 | templates/cs/partials/settlement_channel_body.html:69 |  |  |  |
| settlement_channel_body.html <button> data-settlement-ch-ledger=case 건별 정산 | templates/cs/partials/settlement_channel_body.html:102 | type=button |  |  |
| settlement_channel_body.html <button> data-settlement-ch-ledger=commission 수수료 | templates/cs/partials/settlement_channel_body.html:103 | type=button |  |  |
| settlement_channel_body.html <button> data-settlement-ch-ledger=vat 부가세 | templates/cs/partials/settlement_channel_body.html:104 | type=button |  |  |
| settlement_channel_body.html <button> data-settlement-ch-ledger=exceptions 예외 | templates/cs/partials/settlement_channel_body.html:105 | type=button |  |  |
| settlement_channel_body.html <select> data-settlement-ch-basis 원장 표 날짜 축 | templates/cs/partials/settlement_channel_body.html:113 |  |  |  |
| settlement_dashboard_body.html <a> href={{ url_for('erp_completion_page.erp_completion_dashboard') }} | templates/cs/partials/settlement_dashboard_body.html:44 |  |  |  |
| settlement_dashboard_body.html <a> href={{ url_for('order_pages.index') }} | templates/cs/partials/settlement_dashboard_body.html:49 |  |  |  |
| settlement_dashboard_body.html <button> data-settlement-focus-exit 메뉴 펼치기 (Esc) | templates/cs/partials/settlement_dashboard_body.html:81 | type=button |  |  |
| settlement_dashboard_body.html <button> id=foms-settle-tab-summary | templates/cs/partials/settlement_dashboard_body.html:89 | type=button |  |  |
| settlement_dashboard_body.html <button> id=foms-settle-tab-ops | templates/cs/partials/settlement_dashboard_body.html:95 | type=button |  |  |
| settlement_dashboard_body.html <button> id=foms-settle-tab-analytics | templates/cs/partials/settlement_dashboard_body.html:101 | type=button |  |  |
| settlement_dashboard_body.html <button> id=foms-settle-tab-products | templates/cs/partials/settlement_dashboard_body.html:108 | type=button |  |  |
| settlement_dashboard_body.html <button> id=foms-settle-tab-channel | templates/cs/partials/settlement_dashboard_body.html:117 | type=button |  |  |
| settlement_dashboard_body.html <button> id=foms-settle-tab-commission | templates/cs/partials/settlement_dashboard_body.html:125 | type=button |  |  |
| settlement_dashboard_body.html <button> id=foms-settle-tab-installer-pay | templates/cs/partials/settlement_dashboard_body.html:131 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-focus 상단 메뉴를 접고 화면 전체를 씁니다 (Esc 로 복귀) | templates/cs/partials/settlement_dashboard_body.html:139 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-fs-step=-1 − | templates/cs/partials/settlement_dashboard_body.html:149 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-fs-step=1 + | templates/cs/partials/settlement_dashboard_body.html:151 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-preset=this_month 이번 달 | templates/cs/partials/settlement_dashboard_body.html:177 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-preset=last_month 지난 달 | templates/cs/partials/settlement_dashboard_body.html:178 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-preset=last_3_months 최근 3개월 | templates/cs/partials/settlement_dashboard_body.html:179 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-preset=this_year 올해 | templates/cs/partials/settlement_dashboard_body.html:180 | type=button |  |  |
| settlement_dashboard_body.html <input> data-settlement-date-from 조회 시작일 | templates/cs/partials/settlement_dashboard_body.html:183 | type=date |  |  |
| settlement_dashboard_body.html <input> data-settlement-date-to 조회 종료일 | templates/cs/partials/settlement_dashboard_body.html:185 | type=date |  |  |
| settlement_dashboard_body.html <button> data-settlement-granularity=day 일별 | templates/cs/partials/settlement_dashboard_body.html:189 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-granularity=week 주별 | templates/cs/partials/settlement_dashboard_body.html:190 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-granularity=month 월별 | templates/cs/partials/settlement_dashboard_body.html:191 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-compare 이전 기간 비교 | templates/cs/partials/settlement_dashboard_body.html:193 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-cumulative 누적 보기 | templates/cs/partials/settlement_dashboard_body.html:194 | type=button |  |  |
| settlement_dashboard_body.html <button> data-settlement-retry 다시 시도 | templates/cs/partials/settlement_dashboard_body.html:219 | type=button |  |  |
| settlement_dashboard_body.html <summary> class= 표로 보기 | templates/cs/partials/settlement_dashboard_body.html:252, templates/cs/partials/settlement_dashboard_body.html:381 |  |  |  |
| settlement_operations_body.html <button> data-settlement-ops-csv 현재 페이지 CSV 내려받기 | templates/cs/partials/settlement_operations_body.html:66 | type=button |  |  |
| settlement_operations_body.html <button> data-settlement-ops-value=all 전체 | templates/cs/partials/settlement_operations_body.html:84, templates/cs/partials/settlement_operations_body.html:91 | type=button |  |  |
| settlement_operations_body.html <button> data-settlement-ops-value=pending 대기 | templates/cs/partials/settlement_operations_body.html:85 | type=button |  |  |
| settlement_operations_body.html <button> data-settlement-ops-value=issued 청구완료 | templates/cs/partials/settlement_operations_body.html:86 | type=button |  |  |
| settlement_operations_body.html <button> data-settlement-ops-value=일반 일반 | templates/cs/partials/settlement_operations_body.html:92 | type=button |  |  |
| settlement_operations_body.html <button> data-settlement-ops-value=NAVER 네이버 | templates/cs/partials/settlement_operations_body.html:93 | type=button |  |  |
| settlement_operations_body.html <button> data-settlement-ops-retry 다시 시도 | templates/cs/partials/settlement_operations_body.html:116 | type=button |  |  |
| settlement_operations_body.html <form> data-settlement-ops-issue-form | templates/cs/partials/settlement_operations_body.html:129 |  |  |  |
| settlement_operations_body.html <button> data-settlement-ops-issue-cancel 닫기 | templates/cs/partials/settlement_operations_body.html:135 | type=button |  |  |
| settlement_operations_body.html <select> data-settlement-ops-issue-department | templates/cs/partials/settlement_operations_body.html:140 |  |  |  |
| settlement_operations_body.html <input> data-settlement-ops-issue-amount | templates/cs/partials/settlement_operations_body.html:149 | type=number |  |  |
| settlement_operations_body.html <input> data-settlement-ops-issue-reason | templates/cs/partials/settlement_operations_body.html:154 | type=text |  |  |
| settlement_operations_body.html <button> data-settlement-ops-issue-submit 청구 등록 | templates/cs/partials/settlement_operations_body.html:158 | type=submit |  |  |
| settlement_products_body.html <button> data-products-retry 다시 시도 | templates/cs/partials/settlement_products_body.html:23 | type=button |  |  |
| settlement_products_body.html <button> data-products-sort=expected 예상순 | templates/cs/partials/settlement_products_body.html:48 | type=button |  |  |
| settlement_products_body.html <button> data-products-sort=actual 실제순 | templates/cs/partials/settlement_products_body.html:49 | type=button |  |  |
| settlement_products_body.html <button> data-products-sort=orders 건수순 | templates/cs/partials/settlement_products_body.html:50 | type=button |  |  |
| settlement_products_body.html <button> data-products-ch=actual 실제 | templates/cs/partials/settlement_products_body.html:64 | type=button |  |  |
| settlement_products_body.html <button> data-products-ch=expected 예상 | templates/cs/partials/settlement_products_body.html:65 | type=button |  |  |
| settlement_products_body.html <button> data-products-se=actual 실제 | templates/cs/partials/settlement_products_body.html:84 | type=button |  |  |
| settlement_products_body.html <button> data-products-se=expected 예상 | templates/cs/partials/settlement_products_body.html:85 | type=button |  |  |
| settlement_products_body.html <button> data-products-tr=both 둘 다 | templates/cs/partials/settlement_products_body.html:105 | type=button |  |  |
| settlement_products_body.html <button> data-products-tr=expected 예상 | templates/cs/partials/settlement_products_body.html:106 | type=button |  |  |
| settlement_products_body.html <button> data-products-tr=actual 실제 | templates/cs/partials/settlement_products_body.html:107 | type=button |  |  |
| settlement_products_body.html <button> data-products-trscale 칸마다 눈금 따로 | templates/cs/partials/settlement_products_body.html:109 | type=button |  |  |

## JS 듣는 움직임 (40)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js pointermove | static/js/settlement/channel.js:666 |  |  |  |
| channel.js pointerleave | static/js/settlement/channel.js:667 |  |  |  |
| channel.js focus | static/js/settlement/channel.js:668 |  |  |  |
| channel.js blur | static/js/settlement/channel.js:672 |  |  |  |
| channel.js click | static/js/settlement/channel.js:1277, static/js/settlement/channel.js:2530, static/js/settlement/channel.js:2660 |  |  |  |
| channel.js keydown | static/js/settlement/channel.js:1278, static/js/settlement/channel.js:2583 |  |  |  |
| channel.js change | static/js/settlement/channel.js:2560 |  |  |  |
| channel.js input | static/js/settlement/channel.js:2571 |  |  |  |
| channel.js focusout | static/js/settlement/channel.js:2870 |  |  |  |
| channel.js foms:main-content-swapped | static/js/settlement/channel.js:2900 |  |  |  |
| channel.js foms:erp-shell-fragment-swapped | static/js/settlement/channel.js:2901 |  |  |  |
| channel.js DOMContentLoaded | static/js/settlement/channel.js:2902 |  |  |  |
| dashboard.js pointermove | static/js/settlement/dashboard.js:496, static/js/settlement/dashboard.js:645, static/js/settlement/dashboard.js:1184, static/js/settlement/dashboard.js:1254, static/js/settlement/dashboard.js:1268, static/js/settlement/dashboard.js:1439 |  |  |  |
| dashboard.js pointerleave | static/js/settlement/dashboard.js:502, static/js/settlement/dashboard.js:646, static/js/settlement/dashboard.js:1192, static/js/settlement/dashboard.js:1276, static/js/settlement/dashboard.js:1442 |  |  |  |
| dashboard.js focus | static/js/settlement/dashboard.js:504, static/js/settlement/dashboard.js:647 |  |  |  |
| dashboard.js blur | static/js/settlement/dashboard.js:508, static/js/settlement/dashboard.js:651 |  |  |  |
| dashboard.js keydown | static/js/settlement/dashboard.js:509, static/js/settlement/dashboard.js:2175, static/js/settlement/dashboard.js:2340 |  |  |  |
| dashboard.js click | static/js/settlement/dashboard.js:2121 |  |  |  |
| dashboard.js change | static/js/settlement/dashboard.js:2178 |  |  |  |
| dashboard.js foms:main-content-swapped | static/js/settlement/dashboard.js:2335 |  |  |  |
| dashboard.js foms:erp-shell-fragment-swapped | static/js/settlement/dashboard.js:2336 |  |  |  |
| dashboard.js DOMContentLoaded | static/js/settlement/dashboard.js:2337 |  |  |  |
| dashboard.js resize | static/js/settlement/dashboard.js:2338 |  |  |  |
| operations.js click | static/js/settlement/operations.js:900 |  |  |  |
| operations.js submit | static/js/settlement/operations.js:953 |  |  |  |
| operations.js foms:main-content-swapped | static/js/settlement/operations.js:1064 |  |  |  |
| operations.js foms:erp-shell-fragment-swapped | static/js/settlement/operations.js:1065 |  |  |  |
| operations.js DOMContentLoaded | static/js/settlement/operations.js:1066 |  |  |  |
| products-cards.js pointermove | static/js/settlement/products-cards.js:240 |  |  |  |
| products-core.js pointermove | static/js/settlement/products-core.js:128 |  |  |  |
| products-core.js pointerleave | static/js/settlement/products-core.js:132 |  |  |  |
| products-core.js focus | static/js/settlement/products-core.js:133 |  |  |  |
| products-core.js blur | static/js/settlement/products-core.js:137 |  |  |  |
| products.js click | static/js/settlement/products.js:136 |  |  |  |
| products.js foms:main-content-swapped | static/js/settlement/products.js:286 |  |  |  |
| products.js foms:erp-shell-fragment-swapped | static/js/settlement/products.js:287 |  |  |  |
| products.js DOMContentLoaded | static/js/settlement/products.js:288 |  |  |  |
| settlement-url-state.js foms:main-content-swapped | static/js/settlement/settlement-url-state.js:59 |  |  |  |
| settlement-url-state.js foms:erp-shell-fragment-swapped | static/js/settlement/settlement-url-state.js:60 |  |  |  |
| settlement-url-state.js DOMContentLoaded | static/js/settlement/settlement-url-state.js:61 |  |  |  |

## JS 누르는 자리 (42)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js [data-settlement-ch-export] | static/js/settlement/channel.js:2535 |  |  |  |
| channel.js [data-settlement-ch-export-btn] | static/js/settlement/channel.js:2536 |  |  |  |
| channel.js [data-settlement-ch-export-kind] | static/js/settlement/channel.js:2540 |  |  |  |
| channel.js [data-settlement-ch-sync-btn] | static/js/settlement/channel.js:2541 |  |  |  |
| channel.js [data-settlement-ch-backfill-btn] | static/js/settlement/channel.js:2542 |  |  |  |
| channel.js [data-settlement-ch-retry] | static/js/settlement/channel.js:2544 |  |  |  |
| channel.js [data-settlement-ch-ledger] | static/js/settlement/channel.js:2545 |  |  |  |
| channel.js [data-settlement-ch-page] | static/js/settlement/channel.js:2550 |  |  |  |
| channel.js [data-settlement-ch-basis] | static/js/settlement/channel.js:2563 |  |  |  |
| channel.js [data-settlement-ch-granularity] | static/js/settlement/channel.js:2564 |  |  |  |
| channel.js [data-settlement-ch-from] | static/js/settlement/channel.js:2565 |  |  |  |
| channel.js [data-settlement-ch-to] | static/js/settlement/channel.js:2566 |  |  |  |
| channel.js [data-settlement-ch-type] | static/js/settlement/channel.js:2567 |  |  |  |
| channel.js [data-settlement-ch-q] | static/js/settlement/channel.js:2573, static/js/settlement/channel.js:2591 |  |  |  |
| channel.js [data-settlement-active-tab] | static/js/settlement/channel.js:2627, static/js/settlement/channel.js:2750, static/js/settlement/channel.js:2786 |  |  |  |
| dashboard.js [data-settlement-tab] | static/js/settlement/dashboard.js:2099, static/js/settlement/dashboard.js:2122 |  |  |  |
| dashboard.js [data-settlement-preset] | static/js/settlement/dashboard.js:2127 |  |  |  |
| dashboard.js [data-settlement-granularity] | static/js/settlement/dashboard.js:2134 |  |  |  |
| dashboard.js [data-settlement-compare] | static/js/settlement/dashboard.js:2144 |  |  |  |
| dashboard.js [data-settlement-cumulative] | static/js/settlement/dashboard.js:2151 |  |  |  |
| dashboard.js [data-settlement-retry] | static/js/settlement/dashboard.js:2158 |  |  |  |
| dashboard.js [data-settlement-focus] | static/js/settlement/dashboard.js:2162 |  |  |  |
| dashboard.js [data-settlement-fs-step] | static/js/settlement/dashboard.js:2166 |  |  |  |
| dashboard.js [data-settlement-focus-exit] | static/js/settlement/dashboard.js:2171 |  |  |  |
| dashboard.js [data-settlement-date-from], [data-settlement-date-to] | static/js/settlement/dashboard.js:2180 |  |  |  |
| operations.js [data-settlement-date-range] | static/js/settlement/operations.js:247 |  |  |  |
| operations.js [data-settlement-ops-value] | static/js/settlement/operations.js:904 |  |  |  |
| operations.js [data-settlement-ops-filter] | static/js/settlement/operations.js:906 |  |  |  |
| operations.js [data-settlement-ops-bucket] | static/js/settlement/operations.js:911 |  |  |  |
| operations.js [data-settlement-ops-bucket-clear] | static/js/settlement/operations.js:916 |  |  |  |
| operations.js [data-settlement-ops-page] | static/js/settlement/operations.js:920 |  |  |  |
| operations.js [data-settlement-ops-confirm] | static/js/settlement/operations.js:930 |  |  |  |
| operations.js [data-settlement-ops-issue] | static/js/settlement/operations.js:935 |  |  |  |
| operations.js [data-settlement-ops-issue-cancel] | static/js/settlement/operations.js:940 |  |  |  |
| operations.js [data-settlement-ops-csv] | static/js/settlement/operations.js:944 |  |  |  |
| operations.js [data-settlement-ops-retry] | static/js/settlement/operations.js:948 |  |  |  |
| operations.js [data-settlement-active-tab] | static/js/settlement/operations.js:1008 |  |  |  |
| products.js [data-settlement-active-tab] | static/js/settlement/products.js:47 |  |  |  |
| products.js [data-products-retry] | static/js/settlement/products.js:139 |  |  |  |
| products.js [data-products-fam] | static/js/settlement/products.js:143 |  |  |  |
| products.js [data-products-trscale] | static/js/settlement/products.js:150 |  |  |  |
| products.js [ | static/js/settlement/products.js:156 |  |  |  |

## JS 부르는 주소 (9)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js /api/settlement/channel | static/js/settlement/channel.js:47 |  |  |  |
| channel.js /api/settlement/channel/sync | static/js/settlement/channel.js:48 |  |  |  |
| channel.js /api/settlement/channel/export.csv | static/js/settlement/channel.js:54 |  |  |  |
| channel.js /api/settlement/channel/sync/progress | static/js/settlement/channel.js:79 |  |  |  |
| dashboard.js /api/settlement/aggregates | static/js/settlement/dashboard.js:38 |  |  |  |
| operations.js /api/settlement/rows | static/js/settlement/operations.js:47 |  |  |  |
| operations.js /api/orders/ | static/js/settlement/operations.js:53, static/js/settlement/operations.js:56 |  |  |  |
| operations.js /payment-confirm | static/js/settlement/operations.js:53 |  |  |  |
| products.js /api/settlement/products | static/js/settlement/products.js:26 |  |  |  |

## JS 붙이는 표지 (36)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel.js data-settlement-ch-slot | static/js/settlement/channel.js:1045, static/js/settlement/channel.js:1686, static/js/settlement/channel.js:1710, static/js/settlement/channel.js:1716 |  |  |  |
| channel.js data-settlement-ch-export-kind | static/js/settlement/channel.js:1170 |  |  |  |
| channel.js data-settlement-ch-export-menu | static/js/settlement/channel.js:1195 |  |  |  |
| channel.js data-settlement-ch-kpi | static/js/settlement/channel.js:1242 |  |  |  |
| channel.js data-settlement-ch-holdback-detail | static/js/settlement/channel.js:1385 |  |  |  |
| channel.js data-settlement-ch-type | static/js/settlement/channel.js:1743 |  |  |  |
| channel.js data-settlement-ch-q | static/js/settlement/channel.js:1751 |  |  |  |
| channel.js data-settlement-ch-typesig | static/js/settlement/channel.js:1776 |  |  |  |
| channel.js data-label | static/js/settlement/channel.js:1823 |  |  |  |
| channel.js data-settlement-ch-page | static/js/settlement/channel.js:2005 |  |  |  |
| channel.js data-foms-no-autodismiss | static/js/settlement/channel.js:2083 |  |  |  |
| channel.js data-settlement-ch-progress | static/js/settlement/channel.js:2376 |  |  |  |
| channel.js data-settlement-ch-backfill | static/js/settlement/channel.js:2430 |  |  |  |
| channel.js data-settlement-ch-backfill-btn | static/js/settlement/channel.js:2450 |  |  |  |
| channel.js data-from | static/js/settlement/channel.js:2451 |  |  |  |
| channel.js data-settlement-ch-strip-open | static/js/settlement/channel.js:2659 |  |  |  |
| channel.js data-settlement-ch-strip-mounted | static/js/settlement/channel.js:2679 |  |  |  |
| channel.js data-settlement-ch-mounted | static/js/settlement/channel.js:2820 |  |  |  |
| dashboard.js data-settlement-kpi | static/js/settlement/dashboard.js:693 |  |  |  |
| dashboard.js data-settlement-stage | static/js/settlement/dashboard.js:1162 |  |  |  |
| dashboard.js data-settlement-channel | static/js/settlement/dashboard.js:1230, static/js/settlement/dashboard.js:1580 |  |  |  |
| dashboard.js data-settlement-date-range | static/js/settlement/dashboard.js:2012 |  |  |  |
| dashboard.js data-settlement-active-tab | static/js/settlement/dashboard.js:2084 |  |  |  |
| dashboard.js data-settlement-mounted | static/js/settlement/dashboard.js:2287 |  |  |  |
| operations.js data-settlement-ops-kpi | static/js/settlement/operations.js:305 |  |  |  |
| operations.js data-settlement-ops-bucket | static/js/settlement/operations.js:366 |  |  |  |
| operations.js data-settlement-ops-confirm | static/js/settlement/operations.js:547 |  |  |  |
| operations.js data-settlement-ops-issue | static/js/settlement/operations.js:553 |  |  |  |
| operations.js data-settlement-ops-row | static/js/settlement/operations.js:572 |  |  |  |
| operations.js data-settlement-ops-page | static/js/settlement/operations.js:620 |  |  |  |
| operations.js data-settlement-ops-bucket-clear | static/js/settlement/operations.js:662 |  |  |  |
| operations.js data-settlement-ops-mounted | static/js/settlement/operations.js:1030 |  |  |  |
| products-cards.js data-l | static/js/settlement/products-cards.js:106 |  |  |  |
| products-cards.js data-products-fam | static/js/settlement/products-cards.js:139 |  |  |  |
| products.js data-settlement-products-mounted | static/js/settlement/products.js:247 |  |  |  |
| settlement-url-state.js data-settlement-url-bound | static/js/settlement/settlement-url-state.js:44 |  |  |  |

## 화면이 넘기는 주소 (7)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| settlement_channel_body.html data-settlement-ch-api | templates/cs/partials/settlement_channel_body.html | /api/settlement/channel |  |  |
| settlement_channel_body.html data-settlement-ch-sync-api | templates/cs/partials/settlement_channel_body.html | /api/settlement/channel/sync |  |  |
| settlement_channel_body.html data-settlement-ch-progress-api | templates/cs/partials/settlement_channel_body.html | /api/settlement/channel/sync/progress |  |  |
| settlement_channel_body.html data-settlement-ch-export-api | templates/cs/partials/settlement_channel_body.html | /api/settlement/channel/export.csv |  |  |
| settlement_dashboard_body.html data-aggregates-url | templates/cs/partials/settlement_dashboard_body.html | {{ url_for('settlement_api.api_settlement_aggregates') }} |  |  |
| settlement_operations_body.html data-rows-url | templates/cs/partials/settlement_operations_body.html | {{ url_for('settlement_api.api_settlement_rows') }} |  |  |
| settlement_products_body.html data-products-url | templates/cs/partials/settlement_products_body.html | {{ url_for('settlement_api.api_settlement_products') }} |  |  |

## DB 칸 (85)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| naver_settle_sync_runs.id | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  |  |  |
| naver_settle_sync_runs.channel | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  |  |  |
| naver_settle_sync_runs.started_at | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  |  |  |
| naver_settle_sync_runs.finished_at | foms/api/cs/settlement_channel.py |  |  |  |
| naver_settle_sync_runs.status | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  |  |  |
| naver_settle_sync_runs.trigger | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  |  |  |
| naver_settle_sync_runs.actor_user_id | foms/api/cs/settlement_channel.py |  |  |  |
| naver_settle_sync_runs.stats | foms/api/cs/settlement_channel.py |  |  |  |
| naver_settle_sync_runs.error | foms/api/cs/settlement_channel.py, foms/services/settlement_channel.py |  |  |  |
| external_order_links.id | foms/services/settlement_aggregation.py, foms/services/settlement_rows.py |  |  |  |
| external_order_links.channel | foms/services/settlement_aggregation.py, foms/services/settlement_rows.py |  |  |  |
| external_order_links.order_id | foms/services/settlement_aggregation.py, foms/services/settlement_rows.py |  |  |  |
| orders.id | foms/services/settlement_aggregation.py, foms/services/settlement_channel.py, foms/services/settlement_deduction_service.py, foms/services/settlement_products.py, foms/services/settlement_rows.py |  |  |  |
| orders.status | foms/services/settlement_aggregation.py, foms/services/settlement_channel.py, foms/services/settlement_deduction_service.py, foms/services/settlement_products.py, foms/services/settlement_rows.py |  |  |  |
| orders.manager_name | foms/services/settlement_aggregation.py |  |  |  |
| orders.is_erp_order | foms/services/settlement_aggregation.py, foms/services/settlement_rows.py |  |  |  |
| orders.structured_data | foms/services/settlement_aggregation.py, foms/services/settlement_channel.py, foms/services/settlement_deduction_service.py, foms/services/settlement_products.py, foms/services/settlement_rows.py, foms/services/settlement_source.py |  |  |  |
| orders.erp_stage_code | foms/services/settlement_aggregation.py |  |  |  |
| orders.as_axis_status | foms/services/settlement_aggregation.py |  |  |  |
| naver_settle_case.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py, foms/services/settlement_rows.py |  |  |  |
| naver_settle_case.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py, foms/services/settlement_rows.py |  |  |  |
| naver_settle_case.search_date | foms/services/settlement_channel.py |  |  |  |
| naver_settle_case.settle_basis_date | foms/services/settlement_channel.py |  |  |  |
| naver_settle_case.settle_expect_date | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  |  |  |
| naver_settle_case.settle_complete_date | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  |  |  |
| naver_settle_case.order_id | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  |  |  |
| naver_settle_case.product_order_id | foms/services/settlement_channel.py |  |  |  |
| naver_settle_case.settle_type | foms/services/settlement_channel.py |  |  |  |
| naver_settle_case.product_name | foms/services/settlement_channel.py |  |  |  |
| naver_settle_case.pay_settle_amount | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  |  |  |
| naver_settle_case.selling_interlock_commission_amount | foms/services/settlement_channel.py |  |  |  |
| naver_settle_case.settle_expect_amount | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  |  |  |
| naver_settle_case.foms_order_id | foms/services/settlement_channel.py, foms/services/settlement_rows.py |  |  |  |
| naver_settle_case.link_id | foms/services/settlement_channel.py |  |  |  |
| naver_settle_case.match_status | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  |  |  |
| naver_settle_commission.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  |  |  |
| naver_settle_commission.search_date | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.product_order_id | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.product_name | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.settle_type | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.settle_basis_date | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.settle_expect_date | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.settle_complete_date | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.commission_type | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.commission_amount | foms/services/settlement_channel.py |  |  |  |
| naver_settle_commission.maximum_selling_interlock_commission_amount | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  |  |  |
| naver_settle_daily.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  |  |  |
| naver_settle_daily.settle_expect_date | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.settle_complete_date | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.settle_amount | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.pay_settle_amount | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.pay_holdback_amount | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.settlement_limit_amount | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.settle_method_type | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.bank_type | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.depositor_name | foms/services/settlement_channel.py |  |  |  |
| naver_settle_daily.account_no | foms/services/settlement_channel.py |  |  |  |
| naver_vat_case.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  |  |  |
| naver_vat_case.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  |  |  |
| naver_vat_case.settle_basis_date | foms/services/settlement_channel.py |  |  |  |
| naver_vat_case.order_id | foms/services/settlement_channel.py |  |  |  |
| naver_vat_case.product_order_id | foms/services/settlement_channel.py |  |  |  |
| naver_vat_case.status | foms/services/settlement_channel.py |  |  |  |
| naver_vat_case.product_name | foms/services/settlement_channel.py |  |  |  |
| naver_vat_daily.id | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  |  |  |
| naver_vat_daily.channel | foms/services/settlement_channel.py, foms/services/settlement_channel_export.py |  |  |  |
| naver_vat_daily.settle_basis_date | foms/services/settlement_channel.py |  |  |  |
| naver_vat_daily.is_final | foms/services/settlement_channel.py |  |  |  |
| system_settings.setting_value | foms/services/settlement_channel.py |  |  |  |
| order_events.id | foms/services/settlement_deduction_service.py |  |  |  |
| order_events.order_id | foms/services/settlement_deduction_service.py |  |  |  |
| order_events.event_type | foms/services/settlement_deduction_service.py |  |  |  |
| order_events.payload | foms/services/settlement_deduction_service.py |  |  |  |
| order_events.created_by_user_id | foms/services/settlement_deduction_service.py |  |  |  |
| security_logs.id | foms/services/settlement_deduction_service.py |  |  |  |
| security_logs.timestamp | foms/services/settlement_deduction_service.py |  |  |  |
| security_logs.user_id | foms/services/settlement_deduction_service.py |  |  |  |
| security_logs.message | foms/services/settlement_deduction_service.py |  |  |  |
| users.id | foms/services/settlement_deduction_service.py |  |  |  |
| users.name | foms/services/settlement_deduction_service.py |  |  |  |
| users.team | foms/services/settlement_deduction_service.py |  |  |  |
| users.is_active | foms/services/settlement_deduction_service.py |  |  |  |
| orders.customer_name | foms/services/settlement_rows.py |  |  |  |
