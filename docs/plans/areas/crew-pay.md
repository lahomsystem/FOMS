# 기능 목록: 수당 · 시공비

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (37)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /api/sales-commission/freelancers | foms/api/sales_commission.py:92 | 표 system_settings |  |  |
| GET /api/sales-commission/rows | foms/api/sales_commission.py:106 | 표 external_order_links, order_field_changes, order_freelancer_links, orders, sales_commission_closings, sales_commission_inputs, system_settings |  |  |
| PUT /api/sales-commission/inputs/<int:order_id> | foms/api/sales_commission.py:203 | 저장 · 표 external_order_links, order_field_changes, orders, sales_commission_inputs, security_logs, system_settings |  |  |
| GET /api/sales-commission/closings | foms/api/sales_commission.py:262 | 표 sales_commission_closings |  |  |
| GET /api/sales-commission/closings/preview | foms/api/sales_commission.py:277 | 표 external_order_links, order_field_changes, orders, sales_commission_closings, sales_commission_inputs, system_settings |  |  |
| POST /api/sales-commission/closings | foms/api/sales_commission.py:313 | 저장 · 표 external_order_links, order_field_changes, orders, sales_commission_closings, sales_commission_inputs, security_logs, system_settings |  |  |
| POST /api/sales-commission/closings/<int:closing_id>/paid | foms/api/sales_commission.py:332 | 저장 · 표 sales_commission_closings, security_logs |  |  |
| DELETE /api/sales-commission/closings/<int:closing_id> | foms/api/sales_commission.py:347 | 저장 · 표 sales_commission_closings, security_logs, system_settings |  |  |
| GET /api/sales-commission/export.csv | foms/api/sales_commission.py:370 | 저장 · 표 sales_commission_closings, security_logs |  |  |
| GET /api/installer-pay/month | foms/api/installer_pay/read.py:29 | 저장 · 표 installation_workers, installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, system_settings, users |  |  |
| GET /api/installer-pay/issues | foms/api/installer_pay/read.py:59 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, system_settings, users |  |  |
| GET /api/installer-pay/year | foms/api/installer_pay/year_api.py:24 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, system_settings, users |  |  |
| GET /api/installer-pay/settings | foms/api/installer_pay/settings_api.py:75 | 표 system_settings, users |  |  |
| PUT /api/installer-pay/settings | foms/api/installer_pay/settings_api.py:88 | 바깥 common/address_converter.py · 저장 · 표 security_logs, system_settings, users |  |  |
| POST /api/installer-pay/settings/freight-preview | foms/api/installer_pay/settings_api.py:125 |  |  |  |
| POST /api/installer-pay/distances/refresh | foms/api/installer_pay/settings_api.py:159 | 바깥 common/address_converter.py · 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/installer-pay/entries | foms/api/installer_pay/entries_api.py:60 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/installer-pay/entries/<int:entry_id>/void | foms/api/installer_pay/entries_api.py:93 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/installer-pay/distances/manual | foms/api/installer_pay/entries_api.py:120 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| PUT /api/installer-pay/checks | foms/api/installer_pay/closing_api.py:76 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| GET /api/installer-pay/closings/preview | foms/api/installer_pay/closing_api.py:88 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, system_settings, users |  |  |
| POST /api/installer-pay/closings | foms/api/installer_pay/closing_api.py:108 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/installer-pay/closings/<month>/reopen | foms/api/installer_pay/closing_api.py:120 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/installer-pay/statements/<int:statement_id>/paid | foms/api/installer_pay/closing_api.py:134 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/installer-pay/statements/<int:statement_id>/paid/undo | foms/api/installer_pay/closing_api.py:145 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| GET /api/installer-pay/export | foms/api/installer_pay/export_api.py:33 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, system_settings, users |  |  |
| POST /api/installer-pay/my/inquiries | foms/api/installer_pay/inquiries_api.py:83 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_inquiry, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| GET /api/installer-pay/my/inquiries | foms/api/installer_pay/inquiries_api.py:112 | 표 installer_pay_inquiry, system_settings |  |  |
| GET /api/installer-pay/inquiries | foms/api/installer_pay/inquiries_api.py:134 | 표 installer_pay_inquiry, system_settings, users |  |  |
| PUT /api/installer-pay/inquiries/<int:inquiry_id> | foms/api/installer_pay/inquiries_api.py:155 | 저장 · 표 installer_pay_inquiry, security_logs |  |  |
| POST /api/installer-pay/ticks | foms/api/installer_pay/ticks_api.py:35 | 저장 · 표 installer_pay_entries, installer_pay_statements, orders, security_logs, system_settings |  |  |
| POST /api/installer-pay/ticks/<int:tick_id>/void | foms/api/installer_pay/ticks_api.py:58 | 저장 · 표 installer_pay_entries, installer_pay_statements, security_logs, system_settings |  |  |
| GET /api/installer-pay/manual-lines/order/<int:order_id> | foms/api/installer_pay/manual_api.py:39 | 표 orders |  |  |
| POST /api/installer-pay/manual-lines | foms/api/installer_pay/manual_api.py:51 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/installer-pay/manual-lines/<int:entry_id>/void | foms/api/installer_pay/manual_api.py:75 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| GET /erp/my-commission | foms/web/sales_commission.py:275 | 표 external_order_links, order_field_changes, order_freelancer_links, orders, sales_commission_closings, sales_commission_inputs, system_settings |  |  |
| GET /erp/my-installer-pay | foms/web/installer_pay.py:317 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_inquiry, installer_pay_statements, order_schedule_dates, orders, system_settings, users |  |  |

## 뒤에서 도는 일 (12)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| drawing_agent_note.main | tools/cron/drawing_agent_note.py:74 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| brain_chat_gaps.main | tools/cron/brain_chat_gaps.py:56 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ai_staff_sweep.main | tools/cron/ai_staff_sweep.py:78 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| installer_pay_distances.main | tools/cron/installer_pay_distances.py:79 | 닿는 파일 foms/services/installer_pay/distance.py, foms/services/installer_pay/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.run_naver_refresh_task | foms/services/jobs/tasks.py:524 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.run_naver_backfill_task | foms/services/jobs/tasks.py:566 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.run_naver_order_sync_task | foms/services/jobs/tasks.py:607 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.run_brain_change_request_task | foms/services/jobs/tasks.py:696 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/services/sales_commission/links.py, foms/services/sales_commission/names.py, foms/services/sales_commission/settings.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |

## 빌려 쓰는 곳 (38)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/admin/sales_freelancers.py → links.resync_freelancer_links | foms/api/admin/sales_freelancers.py | 관리자 · 기록 |  |  |
| foms/api/admin/sales_freelancers.py → settings.FREELANCER_ROLES | foms/api/admin/sales_freelancers.py | 관리자 · 기록 |  |  |
| foms/api/admin/sales_freelancers.py → settings.FreelancerSettingsError | foms/api/admin/sales_freelancers.py | 관리자 · 기록 |  |  |
| foms/api/admin/sales_freelancers.py → settings.TAX_TYPES | foms/api/admin/sales_freelancers.py | 관리자 · 기록 |  |  |
| foms/api/admin/sales_freelancers.py → settings.add_rate | foms/api/admin/sales_freelancers.py | 관리자 · 기록 |  |  |
| foms/api/admin/sales_freelancers.py → settings.load_settings | foms/api/admin/sales_freelancers.py | 관리자 · 기록 |  |  |
| foms/api/admin/sales_freelancers.py → settings.save_freelancer | foms/api/admin/sales_freelancers.py | 관리자 · 기록 |  |  |
| foms/api/cs/settlement_deductions.py → deduction_notify.notify_freelancer_deduction | foms/api/cs/settlement_deductions.py | 정산 |  |  |
| foms/api/remake.py → installer_pay.live_cache | foms/api/remake.py | 생산 |  |  |
| foms/areas/settlement/routes/ledger.py → deduction_notify.notify_freelancer_deduction | foms/areas/settlement/routes/ledger.py | 정산 |  |  |
| foms/areas/settlement/service/deductions.py → calc.COMPLETED_STAGES | foms/areas/settlement/service/deductions.py | 정산 |  |  |
| foms/platform/blueprints.py → installer_pay.installer_pay_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → sales_commission.sales_commission_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → installer_pay.installer_pay_web_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → sales_commission.sales_commission_web_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/services/app_init.py → link_hook.register_freelancer_link_listener | foms/services/app_init.py | 공용 틀 · 로그인 |  |  |
| foms/services/auth/freelancer_lists.py → settings.is_freelancer | foms/services/auth/freelancer_lists.py | 공용 틀 · 로그인 |  |  |
| foms/services/auth/freelancer_scope.py → settings.FREELANCER_ROLES | foms/services/auth/freelancer_scope.py | 공용 틀 · 로그인 |  |  |
| foms/services/auth/freelancer_scope.py → settings.is_freelancer | foms/services/auth/freelancer_scope.py | 공용 틀 · 로그인 |  |  |
| foms/services/construction/undo.py → statements.is_month_closed | foms/services/construction/undo.py | 시공 |  |  |
| foms/services/notifications/drawing_notice_target.py → links.REL_CREATOR | foms/services/notifications/drawing_notice_target.py | 도면 |  |  |
| foms/services/notifications/drawing_notice_target.py → links.REL_ORDERER | foms/services/notifications/drawing_notice_target.py | 도면 |  |  |
| foms/services/notifications/production_defect_notice.py → links.REL_CREATOR | foms/services/notifications/production_defect_notice.py | 생산 |  |  |
| foms/services/notifications/production_defect_notice.py → links.REL_ORDERER | foms/services/notifications/production_defect_notice.py | 생산 |  |  |
| foms/services/notifications/recipients.py → links.cached_snapshot | foms/services/notifications/recipients.py | 알림 |  |  |
| foms/services/notifications/recipients.py → names.normalize_name | foms/services/notifications/recipients.py | 알림 |  |  |
| foms/services/orders/sales_delivery_staff.py → names.normalize_name | foms/services/orders/sales_delivery_staff.py | 주문 |  |  |
| foms/services/orders/sales_delivery_staff.py → settings.match_name_map | foms/services/orders/sales_delivery_staff.py | 주문 |  |  |
| foms/services/settlement_deduction_service.py → calc.COMPLETED_STAGES | foms/services/settlement_deduction_service.py | 정산 |  |  |
| foms/services/shipment/ship_list_download.py → workbook_writer.Cell | foms/services/shipment/ship_list_download.py | 출고 |  |  |
| foms/services/shipment/ship_list_download.py → workbook_writer.Sheet | foms/services/shipment/ship_list_download.py | 출고 |  |  |
| foms/services/shipment/ship_list_download.py → workbook_writer.build_workbook | foms/services/shipment/ship_list_download.py | 출고 |  |  |
| foms/web/construction/dashboard.py → home_card.home_pay_card | foms/web/construction/dashboard.py | 시공 |  |  |
| tools/cron/installer_pay_distances.py → installer_pay.distance | tools/cron/installer_pay_distances.py | 수당 · 시공비 |  |  |
| tools/cron/installer_pay_distances.py → settings.load_settings | tools/cron/installer_pay_distances.py | 수당 · 시공비 |  |  |
| tools/qa/fixtures/installer_pay.py → installer_pay.month_view | tools/qa/fixtures/installer_pay.py | 수당 · 시공비 |  |  |
| tools/qa/fixtures/installer_pay.py → settings.save_settings | tools/qa/fixtures/installer_pay.py | 수당 · 시공비 |  |  |
| tools/qa/fixtures/people.py → settings.save_freelancer | tools/qa/fixtures/people.py | 공용 틀 · 로그인 |  |  |

## 빌려 쓰는 화면 파일 (104)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| templates/cs/partials/settlement_dashboard_body.html → templates/cs/partials/settlement_commission_body.html | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → templates/cs/partials/settlement_installer_pay_body.html | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/css/settlement/settlement-commission.css | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/css/settlement/settlement-installer-pay-charts.css | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/css/settlement/settlement-installer-pay-dialogs.css | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/css/settlement/settlement-installer-pay-issues.css | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/css/settlement/settlement-installer-pay-panel.css | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/css/settlement/settlement-installer-pay-remake.css | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/css/settlement/settlement-installer-pay-settings.css | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/css/settlement/settlement-installer-pay.css | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/commission-close.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/commission-closing-detail.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/commission-core.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/commission-deduct.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/commission-edit.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/commission-peek.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/commission-table.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/commission.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-adjust.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-advance.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-charts.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-close.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-core.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-detail-as.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-detail-cells.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-detail-check.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-detail-edited.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-detail-manual.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-detail-pending.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-detail-picks.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-detail-remake.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-detail.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-extra.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-filters.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-footbar.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-inquiry.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-issues-fix.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-issues-fix2.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-issues-region.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-issues.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-kpis.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-num.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-override.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-rows.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-settings-extra.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-settings-phone.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-settings-regions.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-settings-rules.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-settings.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-statement-img.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-table.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/cs/partials/settlement_dashboard_body.html → static/js/settlement/installer-pay-url.js | templates/cs/partials/settlement_dashboard_body.html | 정산 |  |  |
| templates/settlement/body.html → templates/cs/partials/settlement_commission_body.html | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → templates/cs/partials/settlement_installer_pay_body.html | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/css/settlement/settlement-commission.css | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/css/settlement/settlement-installer-pay-charts.css | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/css/settlement/settlement-installer-pay-dialogs.css | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/css/settlement/settlement-installer-pay-issues.css | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/css/settlement/settlement-installer-pay-panel.css | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/css/settlement/settlement-installer-pay-remake.css | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/css/settlement/settlement-installer-pay-settings.css | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/css/settlement/settlement-installer-pay.css | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/commission-close.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/commission-closing-detail.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/commission-core.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/commission-deduct.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/commission-edit.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/commission-peek.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/commission-table.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/commission.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-adjust.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-advance.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-charts.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-close.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-core.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-detail-as.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-detail-cells.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-detail-check.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-detail-edited.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-detail-manual.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-detail-pending.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-detail-picks.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-detail-remake.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-detail.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-extra.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-filters.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-footbar.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-inquiry.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-issues-fix.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-issues-fix2.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-issues-region.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-issues.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-kpis.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-num.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-override.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-rows.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-settings-extra.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-settings-phone.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-settings-regions.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-settings-rules.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-settings.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-statement-img.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-table.js | templates/settlement/body.html | 정산 |  |  |
| templates/settlement/body.html → static/js/settlement/installer-pay-url.js | templates/settlement/body.html | 정산 |  |  |

## 화면 요소 (173)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| my-statement.js <div> data-inq-id | static/js/installer_pay/my-statement.js:116 |  |  |  |
| my-statement.js <div> data-ip-month-wait | static/js/installer_pay/my-statement.js:124 |  |  |  |
| my-commission-drawings.js <a> class= 라서 모달이 없거나 이 파일이 늦게 와도 새 탭으로 열린다. * 문서에 | static/js/sales_commission/my-commission-drawings.js:6 |  | frontend/commission/my.ts (DRAWING) |  |
| commission-close.js <button> class=s-ops-btn s-ops-btn--xs | static/js/settlement/commission-close.js:154 |  |  |  |
| commission-close.js <a> class=s-ops-btn s-ops-btn--xs 내려받기 | static/js/settlement/commission-close.js:172 |  |  |  |
| commission-closing-detail.js <a> class=s-cm-cust | static/js/settlement/commission-closing-detail.js:27 |  |  |  |
| commission-closing-detail.js <button> data-settlement-cm-closing-detail 세부 | static/js/settlement/commission-closing-detail.js:86 |  |  |  |
| commission-closing-detail.js <tr> data-settlement-cm-closing-detail-row 접기 | static/js/settlement/commission-closing-detail.js:107 |  |  |  |
| commission-deduct.js <button> data-settlement-cm-ded-void 취소 | static/js/settlement/commission-deduct.js:61 |  |  |  |
| commission-peek.js <button> data-settlement-cm-peek-open | static/js/settlement/commission-peek.js:38 |  |  |  |
| commission-peek.js <button> data-settlement-cm-peek-sheet 도면 | static/js/settlement/commission-peek.js:115 |  |  |  |
| commission-peek.js <a> class=s-ops-btn | static/js/settlement/commission-peek.js:135 |  |  |  |
| commission-peek.js <input> data-settlement-cm-peek-rate-input 요율(%) | static/js/settlement/commission-peek.js:166 |  |  |  |
| commission-table.js <a> class=s-cm-cust | static/js/settlement/commission-table.js:19 |  |  |  |
| commission-table.js <input> data-settlement-cm-input | static/js/settlement/commission-table.js:25 |  |  |  |
| commission-table.js <summary> class= 본인 수정 | static/js/settlement/commission-table.js:83 |  | frontend/commission/tab/row.ts (summary) |  |
| commission-table.js <tr> data-settlement-cm-row | static/js/settlement/commission-table.js:97 |  |  |  |
| commission-table.js <span> data-settlement-cm-cell=install_cost | static/js/settlement/commission-table.js:106 |  |  |  |
| commission-table.js <button> data-settlement-cm-ded 차감 보기 · 넣기 | static/js/settlement/commission-table.js:124 |  |  |  |
| installer-pay-adjust.js <input> data-settlement-ip-check | static/js/settlement/installer-pay-adjust.js:37 |  |  |  |
| installer-pay-adjust.js <summary> class= | static/js/settlement/installer-pay-adjust.js:84 |  | frontend/crew_pay/tab/panel/adjust.ts (summary) |  |
| installer-pay-advance.js <input> class=s-ipa-in | static/js/settlement/installer-pay-advance.js:74 |  |  |  |
| installer-pay-advance.js <input> aria-label=드린 날 드린 날 | static/js/settlement/installer-pay-advance.js:101 |  |  |  |
| installer-pay-advance.js <input> class= | static/js/settlement/installer-pay-advance.js:111 |  | frontend/crew_pay/tab/panel/advance.ts (input) |  |
| installer-pay-advance.js <button> class=s-ipa-btn s-ipa-btn--p 가불 저장 | static/js/settlement/installer-pay-advance.js:113 |  |  |  |
| installer-pay-advance.js <button> class=s-ipa-btn 닫기 | static/js/settlement/installer-pay-advance.js:113 |  |  |  |
| installer-pay-advance.js <div> data-advance-box=1 | static/js/settlement/installer-pay-advance.js:119 |  |  |  |
| installer-pay-advance.js <button> class=s-ipa-btn s-ipa-btn--sm 지우기 | static/js/settlement/installer-pay-advance.js:145 |  |  |  |
| installer-pay-advance.js <button> class=s-ipp-btn s-ipa-open | static/js/settlement/installer-pay-advance.js:194 |  |  |  |
| installer-pay-charts.js <div> class=s-ipc-tip | static/js/settlement/installer-pay-charts.js:129 |  |  |  |
| installer-pay-close.js <button> data-settlement-ip-act | static/js/settlement/installer-pay-close.js:206 |  |  |  |
| installer-pay-close.js <input> data-settlement-ip-check | static/js/settlement/installer-pay-close.js:217 |  |  |  |
| installer-pay-core.js <a> class= | static/js/settlement/installer-pay-core.js:94 |  | frontend/crew_pay/tab/dom.ts (orderLink) |  |
| installer-pay-core.js <input> class=s-ip-in s-ip-in-- | static/js/settlement/installer-pay-core.js:167 |  |  |  |
| installer-pay-core.js <textarea> id=foms-settle-ip-f | static/js/settlement/installer-pay-core.js:177 |  |  |  |
| installer-pay-detail-as.js <button> class=s-ipp-addbtn s-ipp-undo | static/js/settlement/installer-pay-detail-as.js:49 |  |  |  |
| installer-pay-detail-cells.js <button> class=s-ipp-addbtn s-ipp-undo 자동으로 되돌리기 | static/js/settlement/installer-pay-detail-cells.js:48 |  |  |  |
| installer-pay-detail-cells.js <button> aria-label=AS 줄 확인 AS 줄 확인 | static/js/settlement/installer-pay-detail-cells.js:175 |  |  |  |
| installer-pay-detail-cells.js <button> class=s-ipp-addbtn s-ipp-undo 빼기 | static/js/settlement/installer-pay-detail-cells.js:185 |  |  |  |
| installer-pay-detail-cells.js <button> class=s-ipp-addbtn + 추가 | static/js/settlement/installer-pay-detail-cells.js:204 |  |  |  |
| installer-pay-detail-check.js <input> class=s-ipt-box | static/js/settlement/installer-pay-detail-check.js:67 |  |  |  |
| installer-pay-detail-check.js <span> data-ipt=1 | static/js/settlement/installer-pay-detail-check.js:89 |  |  |  |
| installer-pay-detail-manual.js <select> class=s-ip-in | static/js/settlement/installer-pay-detail-manual.js:154 |  |  |  |
| installer-pay-detail-manual.js <button> class= | static/js/settlement/installer-pay-detail-manual.js:169 |  | frontend/crew_pay/tab/panel/manual.ts (s-ipm-btns) |  |
| installer-pay-detail-manual.js <div> class= | static/js/settlement/installer-pay-detail-manual.js:183 |  | frontend/crew_pay/tab/panel/manual-form.ts (s-ipm-who) |  |
| installer-pay-detail-manual.js <input> class= | static/js/settlement/installer-pay-detail-manual.js:206 |  | frontend/crew_pay/tab/panel/manual-form.ts (addEventListener) |  |
| installer-pay-detail-pending.js <button> class=s-ipp-addbtn s-ipp-pend-go 자수 넣기 | static/js/settlement/installer-pay-detail-pending.js:36 |  |  |  |
| installer-pay-detail-picks.js <button> class=s-ipp-addbtn s-ipp-undo 되돌리기 | static/js/settlement/installer-pay-detail-picks.js:45 |  |  |  |
| installer-pay-detail-picks.js <input> class=s-ipi-who-box | static/js/settlement/installer-pay-detail-picks.js:87 |  |  |  |
| installer-pay-detail-picks.js <div> aria-label=시공자 고르기 시공자 고르기 | static/js/settlement/installer-pay-detail-picks.js:105 |  |  |  |
| installer-pay-detail-picks.js <button> class=s-ipp-addbtn s-ipp-undo | static/js/settlement/installer-pay-detail-picks.js:132 |  |  |  |
| installer-pay-detail-remake.js <div> data-remake-open=1 | static/js/settlement/installer-pay-detail-remake.js:60 |  | frontend/crew_pay/tab/panel/remake.ts (UNDECIDED) |  |
| installer-pay-detail-remake.js <input> aria-label=재시공 방문 시공비 재시공 방문 시공비 | static/js/settlement/installer-pay-detail-remake.js:95 |  |  |  |
| installer-pay-detail-remake.js <button> class=s-ipp-rmk-btn 정하기 | static/js/settlement/installer-pay-detail-remake.js:103 |  |  |  |
| installer-pay-detail.js <button> data-settlement-ip-step | static/js/settlement/installer-pay-detail.js:52 |  |  |  |
| installer-pay-detail.js <button> data-settlement-ip-pclose=1 × | static/js/settlement/installer-pay-detail.js:66 |  |  |  |
| installer-pay-extra.js <input> class= | static/js/settlement/installer-pay-extra.js:55 |  | frontend/crew_pay/tab/fields.ts (input) |  |
| installer-pay-extra.js <button> class=s-ip-step-btn − | static/js/settlement/installer-pay-extra.js:57 |  |  |  |
| installer-pay-extra.js <button> aria-label=하나 줄이기 + | static/js/settlement/installer-pay-extra.js:57 |  | frontend/crew_pay/tab/entries/extra-form.ts (stepButton) |  |
| installer-pay-extra.js <select> class=s-ip-in s-ip-in--text | static/js/settlement/installer-pay-extra.js:99 |  |  |  |
| installer-pay-filters.js <input> data-settlement-ip-worker-cb | static/js/settlement/installer-pay-filters.js:84 |  |  |  |
| installer-pay-filters.js <input> class= | static/js/settlement/installer-pay-filters.js:181 |  | frontend/crew_pay/tab/filters/workers.ts (WORKER) |  |
| installer-pay-footbar.js <button> data-settlement-ip-act | static/js/settlement/installer-pay-footbar.js:17 |  |  |  |
| installer-pay-footbar.js <a> class= | static/js/settlement/installer-pay-footbar.js:60 |  | frontend/crew_pay/tab/download.ts (link) |  |
| installer-pay-inquiry.js <button> class=s-ipq-btn 자수 고치기 | static/js/settlement/installer-pay-inquiry.js:120 |  |  |  |
| installer-pay-inquiry.js <div> data-inquiry | static/js/settlement/installer-pay-inquiry.js:136 |  |  |  |
| installer-pay-inquiry.js <textarea> class=s-ipq-ta | static/js/settlement/installer-pay-inquiry.js:147 |  |  |  |
| installer-pay-inquiry.js <input> class= | static/js/settlement/installer-pay-inquiry.js:151 |  | frontend/crew_pay/tab/panel/inquiry-box.ts (answerBox) |  |
| installer-pay-inquiry.js <button> class=s-ipq-btn s-ipq-btn--p 답 보내기 | static/js/settlement/installer-pay-inquiry.js:153 |  |  |  |
| installer-pay-inquiry.js <a> class=s-ipq-btn | static/js/settlement/installer-pay-inquiry.js:158 |  |  |  |
| installer-pay-issues-fix.js <button> class=s-ops-btn s-ipi-btn | static/js/settlement/installer-pay-issues-fix.js:20 |  |  |  |
| installer-pay-issues-fix.js <select> class=s-ipi-in | static/js/settlement/installer-pay-issues-fix.js:26 |  |  |  |
| installer-pay-issues-fix.js <input> class=s-ipi-in | static/js/settlement/installer-pay-issues-fix.js:32 |  |  |  |
| installer-pay-issues-fix.js <div> class=s-ipi-fix | static/js/settlement/installer-pay-issues-fix.js:38 |  |  |  |
| installer-pay-issues-fix2.js <div> aria-label=시공자 고르기 시공자 고르기 | static/js/settlement/installer-pay-issues-fix2.js:41 |  |  |  |
| installer-pay-issues-fix2.js <input> class=s-ipi-who-box | static/js/settlement/installer-pay-issues-fix2.js:46 |  |  |  |
| installer-pay-issues-fix2.js <input> class= | static/js/settlement/installer-pay-issues-fix2.js:81 |  | frontend/crew_pay/tab/issues/fix-kit.ts (input) |  |
| installer-pay-issues.js <select> class=s-ip-in s-ip-in--text | static/js/settlement/installer-pay-issues.js:50 |  |  |  |
| installer-pay-issues.js <button> class=s-ops-btn s-ipi-btn s-ipi-more | static/js/settlement/installer-pay-issues.js:132 |  |  |  |
| installer-pay-issues.js <button> class=s-ops-btn s-ipi-btn ← 설치 시공비 탭으로 돌아가기 | static/js/settlement/installer-pay-issues.js:145 |  |  |  |
| installer-pay-num.js <input> class= | static/js/settlement/installer-pay-num.js:43 |  | frontend/crew_pay/tab/fields.ts (input) |  |
| installer-pay-override.js <input> class= | static/js/settlement/installer-pay-override.js:21 |  | frontend/crew_pay/tab/entries/fix-form.ts (input) |  |
| installer-pay-override.js <button> class=s-ops-btn s-ops-btn--xs | static/js/settlement/installer-pay-override.js:215 |  |  |  |
| installer-pay-rows.js <tr> data-settlement-ip-row | static/js/settlement/installer-pay-rows.js:141 |  |  |  |
| installer-pay-rows.js <button> data-settlement-ip-open | static/js/settlement/installer-pay-rows.js:143 |  |  |  |
| installer-pay-rows.js <button> data-settlement-ip-issues-for 확인 | static/js/settlement/installer-pay-rows.js:149 |  |  |  |
| installer-pay-settings-extra.js <tr> data-ip-fr | static/js/settlement/installer-pay-settings-extra.js:41 |  |  |  |
| installer-pay-settings-extra.js <div> data-ip-calc=1 | static/js/settlement/installer-pay-settings-extra.js:49 |  |  |  |
| installer-pay-settings-extra.js <input> id=foms-settle-ip-ckm | static/js/settlement/installer-pay-settings-extra.js:50 |  |  |  |
| installer-pay-settings-extra.js <div> data-ip-km-pick | static/js/settlement/installer-pay-settings-extra.js:53 |  |  |  |
| installer-pay-settings-extra.js <div> data-ip-calc-out=1 | static/js/settlement/installer-pay-settings-extra.js:55 |  |  |  |
| installer-pay-settings-extra.js <input> class= | static/js/settlement/installer-pay-settings-extra.js:60 |  | frontend/crew_pay/tab/settings/freight-box.ts (input) |  |
| installer-pay-settings-extra.js <tr> data-ip-as-row=1 | static/js/settlement/installer-pay-settings-extra.js:125 |  | frontend/crew_pay/tab/settings/as-box.ts (data-ip-as-row) |  |
| installer-pay-settings-extra.js <tr> data-ip-as-empty=1 | static/js/settlement/installer-pay-settings-extra.js:134 |  | frontend/crew_pay/tab/settings/as-box.ts (data-ip-as-empty) |  |
| installer-pay-settings-extra.js <select> data-ip-uid-pick=1 | static/js/settlement/installer-pay-settings-extra.js:160 |  |  |  |
| installer-pay-settings-extra.js <tr> data-ip-worker | static/js/settlement/installer-pay-settings-extra.js:173 |  |  |  |
| installer-pay-settings-extra.js <input> data-ip-pay-note=1 | static/js/settlement/installer-pay-settings-extra.js:178 |  |  |  |
| installer-pay-settings-phone.js <input> data-ip-phone-vis=1 | static/js/settlement/installer-pay-settings-phone.js:33 |  |  |  |
| installer-pay-settings-phone.js <label> data-ip-phone-box=1 | static/js/settlement/installer-pay-settings-phone.js:42 |  |  |  |
| installer-pay-settings-regions.js <tr> data-ip-region-line=1 | static/js/settlement/installer-pay-settings-regions.js:17 |  |  |  |
| installer-pay-settings-regions.js <summary> class= 지역 운임표 | static/js/settlement/installer-pay-settings-regions.js:28 |  | frontend/crew_pay/tab/settings/regions.ts (summary) |  |
| installer-pay-settings-regions.js <tr> data-ip-region-row=1 | static/js/settlement/installer-pay-settings-regions.js:39 |  |  |  |
| installer-pay-settings-rules.js <button> data-ip-edit=1 | static/js/settlement/installer-pay-settings-rules.js:31 |  |  |  |
| installer-pay-settings-rules.js <tr> data-ip-rate-row=1 | static/js/settlement/installer-pay-settings-rules.js:83 |  |  |  |
| installer-pay-settings-rules.js <div> data-ip-original | static/js/settlement/installer-pay-settings-rules.js:93 |  |  |  |
| installer-pay-settings-rules.js <div> data-ip-history-box=1 | static/js/settlement/installer-pay-settings-rules.js:104 |  |  |  |
| installer-pay-settings-rules.js <tr> data-ip-extra-row=1 | static/js/settlement/installer-pay-settings-rules.js:114 |  |  |  |
| installer-pay-settings-rules.js <span> data-ip-from=1 부터 | static/js/settlement/installer-pay-settings-rules.js:117 |  |  |  |
| installer-pay-settings-rules.js <input> data-ip-free=1 | static/js/settlement/installer-pay-settings-rules.js:118 |  |  |  |
| installer-pay-settings-rules.js <tr> data-ip-rule-row=1 | static/js/settlement/installer-pay-settings-rules.js:154 |  |  |  |
| installer-pay-settings-rules.js <select> data-ip-rcat=1 분류 | static/js/settlement/installer-pay-settings-rules.js:155 |  |  |  |
| installer-pay-settings.js <input> class= | static/js/settlement/installer-pay-settings.js:132 |  | frontend/crew_pay/tab/settings/extras.ts (input) |  |
| installer-pay-statement-img.js <a> class= | static/js/settlement/installer-pay-statement-img.js:236 |  | frontend/crew_pay/tab/download.ts (link) |  |
| settlement_commission_body.html <select> data-settlement-cm-user | templates/cs/partials/settlement_commission_body.html:30 |  |  |  |
| settlement_commission_body.html <input> data-settlement-cm-month | templates/cs/partials/settlement_commission_body.html:34 | type=month |  |  |
| settlement_commission_body.html <button> data-settlement-cm-basis=completion 시공 완료 | templates/cs/partials/settlement_commission_body.html:37 | type=button |  |  |
| settlement_commission_body.html <button> data-settlement-cm-basis=measurement 실측일 | templates/cs/partials/settlement_commission_body.html:38 | type=button |  |  |
| settlement_commission_body.html <button> data-settlement-cm-close-open 마감 | templates/cs/partials/settlement_commission_body.html:42 | type=button |  |  |
| settlement_commission_body.html <a> href=/admin/sales-freelancers 요율 · 시작 달 설정 | templates/cs/partials/settlement_commission_body.html:43 |  |  |  |
| settlement_commission_body.html <summary> data-settlement-cm-near-text | templates/cs/partials/settlement_commission_body.html:50 |  |  |  |
| settlement_commission_body.html <button> data-settlement-cm-peek-big 크게 | templates/cs/partials/settlement_commission_body.html:90 | type=button |  |  |
| settlement_commission_body.html <button> data-settlement-cm-peek-close 닫기 | templates/cs/partials/settlement_commission_body.html:91 | type=button |  |  |
| settlement_commission_body.html <button> data-settlement-cm-peek-prev 이전 | templates/cs/partials/settlement_commission_body.html:101 | type=button |  |  |
| settlement_commission_body.html <button> data-settlement-cm-peek-next 다음 요율 정할 주문 | templates/cs/partials/settlement_commission_body.html:102 | type=button |  |  |
| settlement_commission_body.html <dialog> id=foms-settle-cm-dialog | templates/cs/partials/settlement_commission_body.html:130 |  |  |  |
| settlement_commission_body.html <input> data-settlement-cm-ded-amount | templates/cs/partials/settlement_commission_body.html:139 | type=text |  |  |
| settlement_commission_body.html <input> data-settlement-cm-ded-reason | templates/cs/partials/settlement_commission_body.html:143 | type=text |  |  |
| settlement_commission_body.html <button> data-settlement-cm-ded-close 닫기 | templates/cs/partials/settlement_commission_body.html:148 | type=button |  |  |
| settlement_commission_body.html <button> data-settlement-cm-ded-add 차감 넣기 | templates/cs/partials/settlement_commission_body.html:149 | type=button |  |  |
| settlement_commission_body.html <dialog> id=foms-settle-cm-close-dialog | templates/cs/partials/settlement_commission_body.html:155 |  |  |  |
| settlement_commission_body.html <button> data-settlement-cm-close-cancel 닫기 | templates/cs/partials/settlement_commission_body.html:163 | type=button |  |  |
| settlement_commission_body.html <button> data-settlement-cm-close-confirm 마감하기 | templates/cs/partials/settlement_commission_body.html:164 | type=button |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-mode=year 연 | templates/cs/partials/settlement_installer_pay_body.html:35 | type=button |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-mode=month 월 | templates/cs/partials/settlement_installer_pay_body.html:36 | type=button |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-mode=day 일 | templates/cs/partials/settlement_installer_pay_body.html:37 | type=button |  |  |
| settlement_installer_pay_body.html <select> data-settlement-ip-year 연도 고르기 | templates/cs/partials/settlement_installer_pay_body.html:39 |  |  |  |
| settlement_installer_pay_body.html <select> data-settlement-ip-month 월 고르기 | templates/cs/partials/settlement_installer_pay_body.html:40 |  |  |  |
| settlement_installer_pay_body.html <select> data-settlement-ip-day 날짜 고르기 | templates/cs/partials/settlement_installer_pay_body.html:41 |  |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-quick=this 이번 달 | templates/cs/partials/settlement_installer_pay_body.html:42 | type=button |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-quick=prev 지난달 | templates/cs/partials/settlement_installer_pay_body.html:43 | type=button |  |  |
| settlement_installer_pay_body.html <summary> class= | templates/cs/partials/settlement_installer_pay_body.html:46 |  | templates/crew_pay/tab.html (summary) |  |
| settlement_installer_pay_body.html <select> data-settlement-ip-status 시공 끝 여부 | templates/cs/partials/settlement_installer_pay_body.html:50 |  |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-settings-open 설치 시공비 설정 열기 | templates/cs/partials/settlement_installer_pay_body.html:55 | type=button |  |  |
| settlement_installer_pay_body.html <input> data-settlement-ip-q | templates/cs/partials/settlement_installer_pay_body.html:86 | type=search |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-view=all 전체 | templates/cs/partials/settlement_installer_pay_body.html:89 | type=button |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-view=unchecked 확인 안 한 사람만 | templates/cs/partials/settlement_installer_pay_body.html:90 | type=button |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-act=excel 엑셀 내려받기(사람마다 한 장) | templates/cs/partials/settlement_installer_pay_body.html:92 | type=button |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-act=close 마감 | templates/cs/partials/settlement_installer_pay_body.html:121 | type=button |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-act=statements 기사별 명세서 내려받기 | templates/cs/partials/settlement_installer_pay_body.html:122 | type=button |  |  |
| settlement_installer_pay_body.html <button> data-settlement-ip-charts-toggle 그래프 보기 ▾ | templates/cs/partials/settlement_installer_pay_body.html:130 | type=button |  |  |
| settlement_installer_pay_dialogs.html <button> data-settlement-ip-dclose × | templates/cs/partials/settlement_installer_pay_dialogs.html:8 | type=button |  |  |
| settlement_installer_pay_dialogs.html <button> data-settlement-ip-dcancel 취소 | templates/cs/partials/settlement_installer_pay_dialogs.html:16 | type=button |  |  |
| settlement_installer_pay_dialogs.html <button> data-settlement-ip-dalt | templates/cs/partials/settlement_installer_pay_dialogs.html:17 | type=button |  |  |
| settlement_installer_pay_dialogs.html <button> data-settlement-ip-dok 저장 | templates/cs/partials/settlement_installer_pay_dialogs.html:18 | type=button |  |  |
| settlement_installer_pay_settings.html <button> data-settlement-ip-settings-back ← 설치 시공비 탭으로 돌아가기 | templates/cs/partials/settlement_installer_pay_settings.html:11 | type=button |  |  |
| my_statement.html <a> href={{ view.prev_url }} aria-label=지난 달 지난 달 | templates/installer_pay/my_statement.html:38 |  |  |  |
| my_statement.html <a> href={{ view.next_url }} aria-label=다음 달 다음 달 | templates/installer_pay/my_statement.html:40 |  |  |  |
| my_statement.html <a> href={{ p.url }} | templates/installer_pay/my_statement.html:52 |  | templates/crew_pay/my.html (href) |  |
| my_days.html <summary> class= | templates/installer_pay/partials/my_days.html:12 |  | templates/crew_pay/partials/my_days.html (summary) |  |
| my_days.html <button> data-ip-ask | templates/installer_pay/partials/my_days.html:47 | type=button |  |  |
| my_month_asks.html <button> data-ip-ask | templates/installer_pay/partials/my_month_asks.html:23 | type=button |  |  |
| my_sheet.html <button> data-ip-reason={{ r.code }} {{ polite.get(r.code, r.label) }} | templates/installer_pay/partials/my_sheet.html:11 | type=button |  |  |
| my_sheet.html <textarea> id=foms-ip-message | templates/installer_pay/partials/my_sheet.html:15 |  |  |  |
| my_sheet.html <button> data-ip-send | templates/installer_pay/partials/my_sheet.html:17 | type=button |  |  |
| my_sheet.html <a> href=tel:{{ view.office_phone¦replace('-', '')¦replace(' ', '') }} | templates/installer_pay/partials/my_sheet.html:19 |  |  |  |
| my_commission.html <a> href={{ prev_url }} aria-label=이전 달 이전 달 | templates/sales_commission/my_commission.html:38 |  |  |  |
| my_commission.html <a> href={{ next_url }} aria-label=다음 달 다음 달 | templates/sales_commission/my_commission.html:40 |  |  |  |
| my_commission.html <a> href={{ b.url }} {{ b.label }} | templates/sales_commission/my_commission.html:44 |  | templates/commission/my.html (href) |  |
| my_commission.html <summary> class=foms-mc__sum | templates/sales_commission/my_commission.html:53 |  |  |  |
| my_commission.html <a> data-foms-mc-drawing 도면 {{ loop.index }} 크게 보기 | templates/sales_commission/my_commission.html:88 |  |  |  |
| my_commission.html <a> href={{ f.view_url }} aria-label=도면 {{ loop.index }} 파일 열기 도면 {{ loop.index }} 파일 열기 | templates/sales_commission/my_commission.html:92 |  |  |  |
| my_commission.html <a> href={{ dt.order_url }} 주문 열기 › | templates/sales_commission/my_commission.html:97 |  | templates/commission/my.html (href) |  |
| my_commission.html <a> href={{ c.url }} {{ c.label }} | templates/sales_commission/my_commission.html:113 |  | templates/commission/my.html (href) |  |

## JS 듣는 움직임 (71)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| my-statement.js click | static/js/installer_pay/my-statement.js:183, static/js/installer_pay/my-statement.js:188, static/js/installer_pay/my-statement.js:190, static/js/installer_pay/my-statement.js:191 |  |  |  |
| my-statement.js keydown | static/js/installer_pay/my-statement.js:192 |  |  |  |
| my-statement.js DOMContentLoaded | static/js/installer_pay/my-statement.js:218 |  | frontend/crew_pay/my.ts (페이지를 열 때 한 번 부름) |  |
| my-commission-drawings.js click | static/js/sales_commission/my-commission-drawings.js:24 |  |  |  |
| commission-close.js click | static/js/settlement/commission-close.js:246 |  |  |  |
| commission-deduct.js click | static/js/settlement/commission-deduct.js:125 |  |  |  |
| commission-deduct.js keydown | static/js/settlement/commission-deduct.js:135 |  |  |  |
| commission-edit.js change | static/js/settlement/commission-edit.js:143 |  |  |  |
| commission-edit.js keydown | static/js/settlement/commission-edit.js:147 |  |  |  |
| commission-peek.js click | static/js/settlement/commission-peek.js:245 |  |  |  |
| commission-peek.js change | static/js/settlement/commission-peek.js:265 |  |  |  |
| commission-peek.js keydown | static/js/settlement/commission-peek.js:268 |  |  |  |
| commission.js change | static/js/settlement/commission.js:152, static/js/settlement/commission.js:157 |  |  |  |
| commission.js click | static/js/settlement/commission.js:162 |  |  |  |
| commission.js foms:main-content-swapped | static/js/settlement/commission.js:234 |  | frontend/commission/main.ts (startScreen) |  |
| commission.js foms:erp-shell-fragment-swapped | static/js/settlement/commission.js:235 |  | frontend/commission/main.ts (startScreen) |  |
| commission.js DOMContentLoaded | static/js/settlement/commission.js:236 |  | frontend/commission/main.ts (startScreen) |  |
| installer-pay-advance.js input | static/js/settlement/installer-pay-advance.js:111 |  |  |  |
| installer-pay-advance.js click | static/js/settlement/installer-pay-advance.js:116, static/js/settlement/installer-pay-advance.js:117, static/js/settlement/installer-pay-advance.js:147, static/js/settlement/installer-pay-advance.js:198 |  |  |  |
| installer-pay-charts.js click | static/js/settlement/installer-pay-charts.js:257 |  |  |  |
| installer-pay-charts.js mousemove | static/js/settlement/installer-pay-charts.js:263 |  |  |  |
| installer-pay-charts.js mouseleave | static/js/settlement/installer-pay-charts.js:264 |  |  |  |
| installer-pay-charts.js focusin | static/js/settlement/installer-pay-charts.js:265 |  |  |  |
| installer-pay-charts.js focusout | static/js/settlement/installer-pay-charts.js:266 |  |  |  |
| installer-pay-charts.js resize | static/js/settlement/installer-pay-charts.js:270 |  |  |  |
| installer-pay-close.js change | static/js/settlement/installer-pay-close.js:259 |  |  |  |
| installer-pay-close.js click | static/js/settlement/installer-pay-close.js:263 |  |  |  |
| installer-pay-core.js keydown | static/js/settlement/installer-pay-core.js:268 |  |  |  |
| installer-pay-detail-as.js click | static/js/settlement/installer-pay-detail-as.js:53 |  |  |  |
| installer-pay-detail-cells.js click | static/js/settlement/installer-pay-detail-cells.js:50, static/js/settlement/installer-pay-detail-cells.js:178, static/js/settlement/installer-pay-detail-cells.js:187, static/js/settlement/installer-pay-detail-cells.js:206 |  |  |  |
| installer-pay-detail-check.js change | static/js/settlement/installer-pay-detail-check.js:72 |  |  |  |
| installer-pay-detail-manual.js click | static/js/settlement/installer-pay-detail-manual.js:171 |  |  |  |
| installer-pay-detail-manual.js input | static/js/settlement/installer-pay-detail-manual.js:206 |  |  |  |
| installer-pay-detail-manual.js keydown | static/js/settlement/installer-pay-detail-manual.js:214 |  |  |  |
| installer-pay-detail-pending.js click | static/js/settlement/installer-pay-detail-pending.js:38 |  |  |  |
| installer-pay-detail-picks.js click | static/js/settlement/installer-pay-detail-picks.js:48, static/js/settlement/installer-pay-detail-picks.js:135 |  |  |  |
| installer-pay-detail-remake.js click | static/js/settlement/installer-pay-detail-remake.js:105, static/js/settlement/installer-pay-detail-remake.js:170 |  |  |  |
| installer-pay-detail-remake.js keydown | static/js/settlement/installer-pay-detail-remake.js:106, static/js/settlement/installer-pay-detail-remake.js:171 |  |  |  |
| installer-pay-detail.js click | static/js/settlement/installer-pay-detail.js:171, static/js/settlement/installer-pay-detail.js:194 |  |  |  |
| installer-pay-detail.js keydown | static/js/settlement/installer-pay-detail.js:195 |  |  |  |
| installer-pay-detail.js scroll | static/js/settlement/installer-pay-detail.js:196 |  |  |  |
| installer-pay-detail.js resize | static/js/settlement/installer-pay-detail.js:197 |  |  |  |
| installer-pay-extra.js click | static/js/settlement/installer-pay-extra.js:60, static/js/settlement/installer-pay-extra.js:61 |  |  |  |
| installer-pay-filters.js click | static/js/settlement/installer-pay-filters.js:163 |  |  |  |
| installer-pay-filters.js change | static/js/settlement/installer-pay-filters.js:174, static/js/settlement/installer-pay-filters.js:175, static/js/settlement/installer-pay-filters.js:176, static/js/settlement/installer-pay-filters.js:177, static/js/settlement/installer-pay-filters.js:178 |  |  |  |
| installer-pay-filters.js input | static/js/settlement/installer-pay-filters.js:181 |  |  |  |
| installer-pay-inquiry.js click | static/js/settlement/installer-pay-inquiry.js:127, static/js/settlement/installer-pay-inquiry.js:155 |  |  |  |
| installer-pay-inquiry.js input | static/js/settlement/installer-pay-inquiry.js:151 |  |  |  |
| installer-pay-issues-fix.js click | static/js/settlement/installer-pay-issues-fix.js:22 |  |  |  |
| installer-pay-issues-fix.js change | static/js/settlement/installer-pay-issues-fix.js:216 |  |  |  |
| installer-pay-issues-fix2.js change | static/js/settlement/installer-pay-issues-fix2.js:54 |  |  |  |
| installer-pay-issues.js change | static/js/settlement/installer-pay-issues.js:56 |  |  |  |
| installer-pay-issues.js click | static/js/settlement/installer-pay-issues.js:135, static/js/settlement/installer-pay-issues.js:147 |  |  |  |
| installer-pay-num.js input | static/js/settlement/installer-pay-num.js:43 |  |  |  |
| installer-pay-override.js click | static/js/settlement/installer-pay-override.js:217 |  |  |  |
| installer-pay-settings-extra.js input | static/js/settlement/installer-pay-settings-extra.js:60 |  |  |  |
| installer-pay-settings-extra.js click | static/js/settlement/installer-pay-settings-extra.js:63, static/js/settlement/installer-pay-settings-extra.js:238 |  |  |  |
| installer-pay-settings-extra.js change | static/js/settlement/installer-pay-settings-extra.js:239 |  |  |  |
| installer-pay-settings-phone.js change | static/js/settlement/installer-pay-settings-phone.js:57 |  |  |  |
| installer-pay-settings-regions.js click | static/js/settlement/installer-pay-settings-regions.js:32 |  |  |  |
| installer-pay-settings-rules.js click | static/js/settlement/installer-pay-settings-rules.js:188 |  |  |  |
| installer-pay-settings-rules.js focusin | static/js/settlement/installer-pay-settings-rules.js:189 |  |  |  |
| installer-pay-settings-rules.js change | static/js/settlement/installer-pay-settings-rules.js:193 |  |  |  |
| installer-pay-settings.js click | static/js/settlement/installer-pay-settings.js:125, static/js/settlement/installer-pay-settings.js:126, static/js/settlement/installer-pay-settings.js:127 |  |  |  |
| installer-pay-settings.js input | static/js/settlement/installer-pay-settings.js:132 |  |  |  |
| installer-pay-settings.js change | static/js/settlement/installer-pay-settings.js:133 |  |  |  |
| installer-pay-settings.js beforeunload | static/js/settlement/installer-pay-settings.js:134 |  |  |  |
| installer-pay-table.js click | static/js/settlement/installer-pay-table.js:169 |  |  |  |
| installer-pay-table.js foms:main-content-swapped | static/js/settlement/installer-pay-table.js:245 |  | frontend/crew_pay/main.ts (startScreen) |  |
| installer-pay-table.js foms:erp-shell-fragment-swapped | static/js/settlement/installer-pay-table.js:246 |  | frontend/crew_pay/main.ts (startScreen) |  |
| installer-pay-table.js DOMContentLoaded | static/js/settlement/installer-pay-table.js:247 |  | frontend/crew_pay/main.ts (startScreen) |  |

## JS 누르는 자리 (62)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| my-statement.js [data-ip-ask] | static/js/installer_pay/my-statement.js:184 |  |  |  |
| my-statement.js details | static/js/installer_pay/my-statement.js:204 |  | frontend/crew_pay/my.ts (details) |  |
| my-commission-drawings.js [data-foms-mc-drawing] | static/js/sales_commission/my-commission-drawings.js:26 |  |  |  |
| my-commission-drawings.js [data-foms-mc-drawings] | static/js/sales_commission/my-commission-drawings.js:30 |  |  |  |
| commission-close.js [data-settlement-cm-close-open] | static/js/settlement/commission-close.js:249 |  |  |  |
| commission-close.js [data-settlement-cm-close-cancel] | static/js/settlement/commission-close.js:250 |  |  |  |
| commission-close.js [data-settlement-cm-close-confirm] | static/js/settlement/commission-close.js:251 |  |  |  |
| commission-close.js [data-settlement-cm-closing-detail] | static/js/settlement/commission-close.js:252 |  |  |  |
| commission-close.js [data-settlement-cm-closing-paid] | static/js/settlement/commission-close.js:254 |  |  |  |
| commission-close.js [data-settlement-cm-closing-cancel] | static/js/settlement/commission-close.js:256 |  |  |  |
| commission-closing-detail.js tr | static/js/settlement/commission-closing-detail.js:95 |  | frontend/commission/tab/closing-detail.ts (closest) |  |
| commission-deduct.js [data-settlement-cm-ded] | static/js/settlement/commission-deduct.js:128 |  |  |  |
| commission-deduct.js [data-settlement-cm-ded-close] | static/js/settlement/commission-deduct.js:130 |  |  |  |
| commission-deduct.js [data-settlement-cm-ded-add] | static/js/settlement/commission-deduct.js:131 |  |  |  |
| commission-deduct.js [data-settlement-cm-ded-void] | static/js/settlement/commission-deduct.js:132 |  |  |  |
| commission-edit.js [data-settlement-cm-row] | static/js/settlement/commission-edit.js:105 |  |  |  |
| commission-edit.js [data-settlement-cm-input] | static/js/settlement/commission-edit.js:144, static/js/settlement/commission-edit.js:149 |  |  |  |
| commission-peek.js [data-settlement-cm- | static/js/settlement/commission-peek.js:246 |  | frontend/commission/tab/peek.ts (closest) |  |
| commission.js [data-settlement-cm-basis] | static/js/settlement/commission.js:163 |  |  |  |
| commission.js [data-settlement-active-tab] | static/js/settlement/commission.js:177 |  | frontend/commission/main.ts (ACTIVE_TAB) |  |
| installer-pay-charts.js .s-ipc-hit | static/js/settlement/installer-pay-charts.js:262, static/js/settlement/installer-pay-charts.js:265 |  |  |  |
| installer-pay-close.js [data-settlement-ip-check] | static/js/settlement/installer-pay-close.js:260 |  | frontend/crew_pay/tab/closing/actions.ts (CHECK) |  |
| installer-pay-close.js [data-settlement-ip-act] | static/js/settlement/installer-pay-close.js:264 |  |  |  |
| installer-pay-detail-remake.js tr | static/js/settlement/installer-pay-detail-remake.js:158 |  | frontend/crew_pay/tab/panel/remake.ts (UNDECIDED) |  |
| installer-pay-detail.js [data-settlement-ip-pclose] | static/js/settlement/installer-pay-detail.js:172 |  | frontend/crew_pay/tab/panel/part.ts (CLOSE) |  |
| installer-pay-detail.js [data-settlement-ip-step] | static/js/settlement/installer-pay-detail.js:173 |  | frontend/crew_pay/tab/panel/part.ts (STEP) |  |
| installer-pay-filters.js [data-settlement-ip-mode] | static/js/settlement/installer-pay-filters.js:164 |  | frontend/crew_pay/tab/filters/part.ts (closest) |  |
| installer-pay-filters.js [data-settlement-ip-quick] | static/js/settlement/installer-pay-filters.js:166 |  | frontend/crew_pay/tab/filters/part.ts (closest) |  |
| installer-pay-filters.js [data-settlement-ip-view] | static/js/settlement/installer-pay-filters.js:168 |  | frontend/crew_pay/tab/filters/part.ts (closest) |  |
| installer-pay-filters.js [data-settlement-ip-settings-open] | static/js/settlement/installer-pay-filters.js:170 |  | frontend/crew_pay/tab/filters/part.ts (closest) |  |
| installer-pay-filters.js [data-settlement-ip-worker-cb] | static/js/settlement/installer-pay-filters.js:179 |  | frontend/crew_pay/tab/filters/workers.ts (WORKER) |  |
| installer-pay-settings-extra.js [data-ip-calc] | static/js/settlement/installer-pay-settings-extra.js:61 |  |  |  |
| installer-pay-settings-extra.js [data-ip-frin] | static/js/settlement/installer-pay-settings-extra.js:61 |  |  |  |
| installer-pay-settings-extra.js [data-ip-km-pick] | static/js/settlement/installer-pay-settings-extra.js:64 |  |  |  |
| installer-pay-settings-extra.js [data-ip-add-as] | static/js/settlement/installer-pay-settings-extra.js:219 |  |  |  |
| installer-pay-settings-extra.js [data-ip-as-del] | static/js/settlement/installer-pay-settings-extra.js:222 |  |  |  |
| installer-pay-settings-extra.js tbody | static/js/settlement/installer-pay-settings-extra.js:223 |  | frontend/crew_pay/tab/settings/as-box.ts (tbody) |  |
| installer-pay-settings-extra.js tr | static/js/settlement/installer-pay-settings-extra.js:223, static/js/settlement/installer-pay-settings-extra.js:233 |  | frontend/crew_pay/tab/settings/as-box.ts (closest) |  |
| installer-pay-settings-extra.js [data-ip-history] | static/js/settlement/installer-pay-settings-extra.js:224, static/js/settlement/installer-pay-settings-extra.js:225 |  |  |  |
| installer-pay-settings-extra.js [data-ip-workers] input[type=radio] | static/js/settlement/installer-pay-settings-extra.js:232 |  | frontend/crew_pay/tab/settings/workers-box.ts (data-ip-workers) |  |
| installer-pay-settings-regions.js [data-ip-region-add] | static/js/settlement/installer-pay-settings-regions.js:33 |  |  |  |
| installer-pay-settings-regions.js [data-ip-region-del] | static/js/settlement/installer-pay-settings-regions.js:35 |  |  |  |
| installer-pay-settings-regions.js tr | static/js/settlement/installer-pay-settings-regions.js:36 |  | frontend/crew_pay/tab/settings/regions.ts (closest) |  |
| installer-pay-settings-rules.js [data-ip-rcat] | static/js/settlement/installer-pay-settings-rules.js:190 |  |  |  |
| installer-pay-settings-rules.js [data-ip-free] | static/js/settlement/installer-pay-settings-rules.js:194 |  |  |  |
| installer-pay-settings-rules.js tr | static/js/settlement/installer-pay-settings-rules.js:195, static/js/settlement/installer-pay-settings-rules.js:209, static/js/settlement/installer-pay-settings-rules.js:215 |  | frontend/crew_pay/tab/settings/rules.ts (closest) |  |
| installer-pay-settings-rules.js [data-ip-del] | static/js/settlement/installer-pay-settings-rules.js:209 |  | frontend/crew_pay/tab/settings/form.ts (data-ip-del) |  |
| installer-pay-settings-rules.js [data-ip-add-rate] | static/js/settlement/installer-pay-settings-rules.js:210 |  | frontend/crew_pay/tab/settings/form.ts (data-ip-add-rate) |  |
| installer-pay-settings-rules.js [data-ip-add-extra] | static/js/settlement/installer-pay-settings-rules.js:211 |  | frontend/crew_pay/tab/settings/form.ts (data-ip-add-extra) |  |
| installer-pay-settings-rules.js [data-ip-add-rule] | static/js/settlement/installer-pay-settings-rules.js:212 |  | frontend/crew_pay/tab/settings/form.ts (data-ip-add-rule) |  |
| installer-pay-settings-rules.js [data-ip-up], [data-ip-down] | static/js/settlement/installer-pay-settings-rules.js:213 |  |  |  |
| installer-pay-settings.js [data-ip-save] | static/js/settlement/installer-pay-settings.js:128 |  |  |  |
| installer-pay-settings.js [data-ip-edit] | static/js/settlement/installer-pay-settings.js:129 |  |  |  |
| installer-pay-settings.js [data-ip-calc] | static/js/settlement/installer-pay-settings.js:131 |  |  |  |
| installer-pay-table.js .s-ip-seg | static/js/settlement/installer-pay-table.js:77 |  |  |  |
| installer-pay-table.js [data-settlement-ip-issues-for] | static/js/settlement/installer-pay-table.js:170 |  | frontend/crew_pay/tab/screen.ts (ISSUES_OF) |  |
| installer-pay-table.js [data-settlement-ip-checks] | static/js/settlement/installer-pay-table.js:172 |  | frontend/crew_pay/tab/screen.ts (checks) |  |
| installer-pay-table.js td.s-ip-ckcell | static/js/settlement/installer-pay-table.js:174 |  |  |  |
| installer-pay-table.js [data-settlement-ip-open] | static/js/settlement/installer-pay-table.js:175 |  | frontend/crew_pay/tab/screen.ts (OPEN) |  |
| installer-pay-table.js tr[data-settlement-ip-row] | static/js/settlement/installer-pay-table.js:177 |  |  |  |
| installer-pay-table.js button, a, input, label, select | static/js/settlement/installer-pay-table.js:178 |  | frontend/crew_pay/tab/screen.ts (OWN_CLICK) |  |
| installer-pay-table.js [data-settlement-active-tab] | static/js/settlement/installer-pay-table.js:186 |  | frontend/crew_pay/tab/screen.ts (ACTIVE) |  |

## JS 붙이는 표지 (71)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| my-statement.js data-inq-id | static/js/installer_pay/my-statement.js:117 |  |  |  |
| my-statement.js data-ip-month-wait | static/js/installer_pay/my-statement.js:125 |  |  |  |
| commission-closing-detail.js data-settlement-cm-closing-detail | static/js/settlement/commission-closing-detail.js:88 |  |  |  |
| commission-closing-detail.js data-settlement-cm-closing-detail-row | static/js/settlement/commission-closing-detail.js:108 |  |  |  |
| commission-deduct.js data-settlement-cm-ded-void | static/js/settlement/commission-deduct.js:63 |  |  |  |
| commission-peek.js data-settlement-cm-peek-open | static/js/settlement/commission-peek.js:40 |  |  |  |
| commission-peek.js data-settlement-cm-peek-sheet | static/js/settlement/commission-peek.js:119 |  |  |  |
| commission-peek.js data-settlement-cm-peek-big | static/js/settlement/commission-peek.js:132 |  |  |  |
| commission-peek.js data-settlement-cm-peek-rate-input | static/js/settlement/commission-peek.js:172 |  |  |  |
| commission-table.js data-settlement-cm-input | static/js/settlement/commission-table.js:29 |  |  |  |
| commission-table.js data-settlement-cm-row | static/js/settlement/commission-table.js:98 |  |  |  |
| commission-table.js data-settlement-cm-cell | static/js/settlement/commission-table.js:117, static/js/settlement/commission-table.js:135 |  |  |  |
| commission-table.js data-settlement-cm-ded | static/js/settlement/commission-table.js:126 |  |  |  |
| commission.js data-settlement-cm-mounted | static/js/settlement/commission.js:191 |  | frontend/commission/main.ts (startScreen) |  |
| installer-pay-adjust.js data-settlement-ip-check | static/js/settlement/installer-pay-adjust.js:41 |  |  |  |
| installer-pay-adjust.js data-settlement-ip-for | static/js/settlement/installer-pay-adjust.js:71 |  |  |  |
| installer-pay-advance.js data-advance-box | static/js/settlement/installer-pay-advance.js:120 |  |  |  |
| installer-pay-close.js data-settlement-ip-act | static/js/settlement/installer-pay-close.js:208 |  |  |  |
| installer-pay-close.js data-settlement-ip-key | static/js/settlement/installer-pay-close.js:209 |  |  |  |
| installer-pay-close.js data-settlement-ip-check | static/js/settlement/installer-pay-close.js:222 |  |  |  |
| installer-pay-detail-check.js data-ipt | static/js/settlement/installer-pay-detail-check.js:96 |  |  |  |
| installer-pay-detail-manual.js data-ipm | static/js/settlement/installer-pay-detail-manual.js:205 |  |  |  |
| installer-pay-detail-remake.js data-remake-open | static/js/settlement/installer-pay-detail-remake.js:64 |  |  |  |
| installer-pay-detail.js data-settlement-ip-step | static/js/settlement/installer-pay-detail.js:54 |  |  |  |
| installer-pay-detail.js data-settlement-ip-pclose | static/js/settlement/installer-pay-detail.js:67 |  |  |  |
| installer-pay-detail.js data-who | static/js/settlement/installer-pay-detail.js:119 |  |  |  |
| installer-pay-filters.js data-settlement-ip-worker-cb | static/js/settlement/installer-pay-filters.js:86 |  |  |  |
| installer-pay-footbar.js data-settlement-ip-act | static/js/settlement/installer-pay-footbar.js:19 |  |  |  |
| installer-pay-inquiry.js data-inquiry | static/js/settlement/installer-pay-inquiry.js:137 |  |  |  |
| installer-pay-issues-fix.js data-busy | static/js/settlement/installer-pay-issues-fix.js:48 |  |  |  |
| installer-pay-issues.js data-worker | static/js/settlement/installer-pay-issues.js:105 |  |  |  |
| installer-pay-issues.js data-order | static/js/settlement/installer-pay-issues.js:106 |  |  |  |
| installer-pay-issues.js data-item | static/js/settlement/installer-pay-issues.js:106 |  |  |  |
| installer-pay-issues.js data-code | static/js/settlement/installer-pay-issues.js:106 |  |  |  |
| installer-pay-kpis.js data-settlement-ip-checks | static/js/settlement/installer-pay-kpis.js:44 |  |  |  |
| installer-pay-rows.js data-settlement-ip-row | static/js/settlement/installer-pay-rows.js:142 |  |  |  |
| installer-pay-rows.js data-settlement-ip-open | static/js/settlement/installer-pay-rows.js:145 |  |  |  |
| installer-pay-rows.js data-settlement-ip-issues-for | static/js/settlement/installer-pay-rows.js:152 |  |  |  |
| installer-pay-settings-extra.js data-ip-origin-prev | static/js/settlement/installer-pay-settings-extra.js:36 |  |  |  |
| installer-pay-settings-extra.js data-ip-fr | static/js/settlement/installer-pay-settings-extra.js:41 |  |  |  |
| installer-pay-settings-extra.js data-ip-calc | static/js/settlement/installer-pay-settings-extra.js:49 |  |  |  |
| installer-pay-settings-extra.js data-ip-km | static/js/settlement/installer-pay-settings-extra.js:51 |  |  |  |
| installer-pay-settings-extra.js data-ip-km-pick | static/js/settlement/installer-pay-settings-extra.js:54 |  |  |  |
| installer-pay-settings-extra.js data-ip-calc-out | static/js/settlement/installer-pay-settings-extra.js:55 |  |  |  |
| installer-pay-settings-extra.js data-ip-as-row | static/js/settlement/installer-pay-settings-extra.js:125 |  |  |  |
| installer-pay-settings-extra.js data-ip-key | static/js/settlement/installer-pay-settings-extra.js:125 |  |  |  |
| installer-pay-settings-extra.js data-ip-as-empty | static/js/settlement/installer-pay-settings-extra.js:134 |  |  |  |
| installer-pay-settings-extra.js data-ip-uid-pick | static/js/settlement/installer-pay-settings-extra.js:161 |  |  |  |
| installer-pay-settings-extra.js data-ip-worker | static/js/settlement/installer-pay-settings-extra.js:173 |  |  |  |
| installer-pay-settings-extra.js data-ip-known | static/js/settlement/installer-pay-settings-extra.js:174 |  |  |  |
| installer-pay-settings-extra.js data-ip-pay-note | static/js/settlement/installer-pay-settings-extra.js:182 |  |  |  |
| installer-pay-settings-extra.js data-ip-fr-bound | static/js/settlement/installer-pay-settings-extra.js:59 |  | frontend/crew_pay/tab/settings/extra-boxes.ts (listen) |  |
| installer-pay-settings-extra.js data-ip-ex-bound | static/js/settlement/installer-pay-settings-extra.js:237 |  | frontend/crew_pay/tab/settings/extra-boxes.ts (listen) |  |
| installer-pay-settings-phone.js data-ip-phone-vis | static/js/settlement/installer-pay-settings-phone.js:35 |  |  |  |
| installer-pay-settings-phone.js data-ip-phone-box | static/js/settlement/installer-pay-settings-phone.js:53 |  |  |  |
| installer-pay-settings-regions.js data-ip-region-line | static/js/settlement/installer-pay-settings-regions.js:17 |  |  |  |
| installer-pay-settings-regions.js data-ip-region-row | static/js/settlement/installer-pay-settings-regions.js:40 |  |  |  |
| installer-pay-settings-rules.js data-ip-edit | static/js/settlement/installer-pay-settings-rules.js:34 |  |  |  |
| installer-pay-settings-rules.js data-ip-rate-row | static/js/settlement/installer-pay-settings-rules.js:83 |  |  |  |
| installer-pay-settings-rules.js data-ip-cat-name | static/js/settlement/installer-pay-settings-rules.js:84 |  |  |  |
| installer-pay-settings-rules.js data-ip-original | static/js/settlement/installer-pay-settings-rules.js:95 |  |  |  |
| installer-pay-settings-rules.js data-ip-history-box | static/js/settlement/installer-pay-settings-rules.js:104 |  |  |  |
| installer-pay-settings-rules.js data-ip-extra-row | static/js/settlement/installer-pay-settings-rules.js:114 |  |  |  |
| installer-pay-settings-rules.js data-ip-key | static/js/settlement/installer-pay-settings-rules.js:114 |  |  |  |
| installer-pay-settings-rules.js data-ip-label-name | static/js/settlement/installer-pay-settings-rules.js:115 |  |  |  |
| installer-pay-settings-rules.js data-ip-from | static/js/settlement/installer-pay-settings-rules.js:117 |  |  |  |
| installer-pay-settings-rules.js data-ip-free | static/js/settlement/installer-pay-settings-rules.js:119 |  |  |  |
| installer-pay-settings-rules.js data-ip-rule-row | static/js/settlement/installer-pay-settings-rules.js:154 |  |  |  |
| installer-pay-settings-rules.js data-ip-rcat | static/js/settlement/installer-pay-settings-rules.js:155 |  |  |  |
| installer-pay-settings-rules.js data-ip-bound | static/js/settlement/installer-pay-settings-rules.js:187 |  | frontend/crew_pay/tab/settings/form.ts (listenToForm) |  |
| installer-pay-table.js data-settlement-ip-mounted | static/js/settlement/installer-pay-table.js:217 |  | frontend/crew_pay/main.ts (startScreen) |  |

## JS 부르는 주소 (15)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| commission-close.js /preview? | static/js/settlement/commission-close.js:118 |  |  |  |
| commission-close.js /paid | static/js/settlement/commission-close.js:218 |  |  |  |
| commission-closing-detail.js /erp/orders/ | static/js/settlement/commission-closing-detail.js:14 |  |  |  |
| commission-table.js /erp/orders/ | static/js/settlement/commission-table.js:14 |  |  |  |
| installer-pay-close.js /paid | static/js/settlement/installer-pay-close.js:156, static/js/settlement/installer-pay-close.js:180 |  |  |  |
| installer-pay-close.js /paid/undo | static/js/settlement/installer-pay-close.js:196 |  |  |  |
| installer-pay-core.js /edit/ | static/js/settlement/installer-pay-core.js:95 |  |  |  |
| installer-pay-detail-as.js /api/orders/ | static/js/settlement/installer-pay-detail-as.js:56 |  |  |  |
| installer-pay-detail-check.js /api/installer-pay/ticks | static/js/settlement/installer-pay-detail-check.js:22 |  |  |  |
| installer-pay-detail-manual.js /api/installer-pay/manual-lines | static/js/settlement/installer-pay-detail-manual.js:18 |  |  |  |
| installer-pay-detail-manual.js /order/ | static/js/settlement/installer-pay-detail-manual.js:69 |  |  |  |
| installer-pay-detail-remake.js /api/installer-pay/remake-line | static/js/settlement/installer-pay-detail-remake.js:19 |  |  |  |
| installer-pay-inquiry.js /api/installer-pay/inquiries | static/js/settlement/installer-pay-inquiry.js:19 |  |  |  |
| installer-pay-inquiry.js /edit/ | static/js/settlement/installer-pay-inquiry.js:65 |  |  |  |
| installer-pay-table.js /api/installer-pay/year | static/js/settlement/installer-pay-table.js:203 |  |  |  |

## 화면이 넘기는 주소 (21)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| settlement_commission_body.html data-settlement-cm-freelancers-api | templates/cs/partials/settlement_commission_body.html | /api/sales-commission/freelancers |  |  |
| settlement_commission_body.html data-settlement-cm-rows-api | templates/cs/partials/settlement_commission_body.html | /api/sales-commission/rows |  |  |
| settlement_commission_body.html data-settlement-cm-input-api | templates/cs/partials/settlement_commission_body.html | /api/sales-commission/inputs/ |  |  |
| settlement_commission_body.html data-settlement-cm-order-api | templates/cs/partials/settlement_commission_body.html | /api/orders/ |  |  |
| settlement_commission_body.html data-settlement-cm-closings-api | templates/cs/partials/settlement_commission_body.html | /api/sales-commission/closings |  |  |
| settlement_commission_body.html data-settlement-cm-export-api | templates/cs/partials/settlement_commission_body.html | /api/sales-commission/export.csv |  |  |
| settlement_installer_pay_body.html data-settlement-ip-month-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/month |  |  |
| settlement_installer_pay_body.html data-settlement-ip-year-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/year |  |  |
| settlement_installer_pay_body.html data-settlement-ip-settings-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/settings |  |  |
| settlement_installer_pay_body.html data-settlement-ip-freight-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/settings/freight-preview |  |  |
| settlement_installer_pay_body.html data-settlement-ip-entries-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/entries |  |  |
| settlement_installer_pay_body.html data-settlement-ip-ticks-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/ticks |  |  |
| settlement_installer_pay_body.html data-settlement-ip-issues-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/issues |  |  |
| settlement_installer_pay_body.html data-settlement-ip-distances-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/distances |  |  |
| settlement_installer_pay_body.html data-settlement-ip-checks-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/checks |  |  |
| settlement_installer_pay_body.html data-settlement-ip-closings-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/closings |  |  |
| settlement_installer_pay_body.html data-settlement-ip-statements-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/statements |  |  |
| settlement_installer_pay_body.html data-settlement-ip-export-api | templates/cs/partials/settlement_installer_pay_body.html | /api/installer-pay/export |  |  |
| my_statement.html data-api | templates/installer_pay/my_statement.html | {{ view.inquiry_api }} |  |  |
| my_commission.html data-view-url | templates/sales_commission/my_commission.html | {{ f.view_url }} |  |  |
| my_commission.html data-download-url | templates/sales_commission/my_commission.html | {{ f.download_url }} |  |  |

## DB 칸 (171)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| security_logs.id | foms/api/installer_pay/closing_api.py, foms/api/installer_pay/entries_api.py, foms/api/installer_pay/inquiries_api.py, foms/api/installer_pay/manual_api.py, foms/api/installer_pay/settings_api.py, foms/api/installer_pay/ticks_api.py, foms/api/sales_commission.py, foms/services/sales_commission/closing.py |  |  |  |
| security_logs.user_id | foms/api/installer_pay/closing_api.py, foms/api/installer_pay/entries_api.py, foms/api/installer_pay/inquiries_api.py, foms/api/installer_pay/manual_api.py, foms/api/installer_pay/settings_api.py, foms/api/installer_pay/ticks_api.py, foms/api/sales_commission.py, foms/services/sales_commission/closing.py |  |  |  |
| security_logs.message | foms/api/installer_pay/closing_api.py, foms/api/installer_pay/entries_api.py, foms/api/installer_pay/inquiries_api.py, foms/api/installer_pay/manual_api.py, foms/api/installer_pay/settings_api.py, foms/api/installer_pay/ticks_api.py, foms/api/sales_commission.py, foms/services/sales_commission/closing.py |  |  |  |
| security_logs.action | foms/api/installer_pay/closing_api.py, foms/api/installer_pay/entries_api.py, foms/api/installer_pay/inquiries_api.py, foms/api/installer_pay/manual_api.py, foms/api/installer_pay/settings_api.py, foms/api/installer_pay/ticks_api.py, foms/api/sales_commission.py, foms/services/sales_commission/closing.py |  |  |  |
| security_logs.target_type | foms/api/installer_pay/closing_api.py, foms/api/installer_pay/entries_api.py, foms/api/installer_pay/inquiries_api.py, foms/api/installer_pay/manual_api.py, foms/api/installer_pay/settings_api.py, foms/api/installer_pay/ticks_api.py, foms/api/sales_commission.py, foms/services/sales_commission/closing.py |  |  |  |
| security_logs.target_id | foms/api/installer_pay/closing_api.py, foms/api/installer_pay/entries_api.py, foms/api/installer_pay/inquiries_api.py, foms/api/installer_pay/manual_api.py, foms/api/installer_pay/settings_api.py, foms/api/installer_pay/ticks_api.py, foms/api/sales_commission.py, foms/services/sales_commission/closing.py |  |  |  |
| security_logs.detail | foms/api/installer_pay/closing_api.py, foms/api/installer_pay/entries_api.py, foms/api/installer_pay/inquiries_api.py, foms/api/installer_pay/manual_api.py, foms/api/installer_pay/settings_api.py, foms/api/installer_pay/ticks_api.py, foms/api/sales_commission.py, foms/services/sales_commission/closing.py |  |  |  |
| installer_pay_inquiry.id | foms/api/installer_pay/inquiries_api.py, foms/services/installer_pay/inquiries.py |  |  |  |
| installer_pay_inquiry.month | foms/api/installer_pay/inquiries_api.py, foms/services/installer_pay/inquiries.py, foms/services/installer_pay/inquiry_lines.py |  |  |  |
| installer_pay_inquiry.user_id | foms/api/installer_pay/inquiries_api.py, foms/services/installer_pay/inquiries.py, foms/services/installer_pay/inquiry_lines.py |  |  |  |
| installer_pay_inquiry.line_ref | foms/api/installer_pay/inquiries_api.py, foms/services/installer_pay/inquiries.py, foms/services/installer_pay/inquiry_lines.py |  |  |  |
| installer_pay_inquiry.reason | foms/api/installer_pay/inquiries_api.py, foms/services/installer_pay/inquiries.py |  |  |  |
| installer_pay_inquiry.message | foms/api/installer_pay/inquiries_api.py, foms/services/installer_pay/inquiries.py |  |  |  |
| installer_pay_inquiry.answer | foms/api/installer_pay/inquiries_api.py, foms/services/installer_pay/inquiries.py |  |  |  |
| installer_pay_distances.id | foms/api/installer_pay/settings_api.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_distances.origin_key | foms/api/installer_pay/settings_api.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_distances.address_hash | foms/api/installer_pay/settings_api.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_distances.distance_m | foms/api/installer_pay/settings_api.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_distances.status | foms/api/installer_pay/settings_api.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_distances.prev_distance_m | foms/api/installer_pay/settings_api.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_distances.attempts | foms/api/installer_pay/settings_api.py, foms/services/installer_pay/distance.py |  |  |  |
| installer_pay_distances.last_error | foms/api/installer_pay/settings_api.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py |  |  |  |
| orders.id | foms/api/installer_pay/settings_api.py, foms/api/sales_commission.py, foms/services/installer_pay/co_install.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/manual_lines.py, foms/services/installer_pay/month_extras.py, foms/services/installer_pay/month_view.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py, foms/services/sales_commission/links.py, foms/services/sales_commission/read_model.py, foms/services/sales_commission/statement_detail.py, foms/web/sales_commission.py |  |  |  |
| orders.status | foms/api/installer_pay/settings_api.py, foms/api/sales_commission.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/month_view.py, foms/services/sales_commission/links.py, foms/web/sales_commission.py |  |  |  |
| orders.address_hash | foms/api/installer_pay/settings_api.py, foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py |  |  |  |
| orders.partner_org_id | foms/api/sales_commission.py, foms/services/sales_commission/read_model.py, foms/services/sales_commission/statement_detail.py |  |  |  |
| orders.is_erp_order | foms/api/sales_commission.py, foms/services/sales_commission/links.py, foms/services/sales_commission/read_model.py |  |  |  |
| sales_commission_inputs.order_id | foms/api/sales_commission.py, foms/services/sales_commission/read_model.py |  |  |  |
| sales_commission_inputs.version | foms/api/sales_commission.py, foms/services/sales_commission/read_model.py |  |  |  |
| sales_commission_inputs.updated_by_user_id | foms/api/sales_commission.py |  |  |  |
| installer_pay_statements.id | foms/services/installer_pay/advance_guards.py, foms/services/installer_pay/closing.py, foms/services/installer_pay/month_view.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.month | foms/services/installer_pay/advance_guards.py, foms/services/installer_pay/closing.py, foms/services/installer_pay/month_view.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py, foms/services/installer_pay/year_view.py |  |  |  |
| installer_pay_statements.status | foms/services/installer_pay/advance_guards.py, foms/services/installer_pay/closing.py, foms/services/installer_pay/month_view.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py, foms/services/installer_pay/year_view.py |  |  |  |
| installer_pay_entries.id | foms/services/installer_pay/advances.py, foms/services/installer_pay/co_install.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_extras.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.kind | foms/services/installer_pay/advances.py, foms/services/installer_pay/co_install.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.work_date | foms/services/installer_pay/advances.py, foms/services/installer_pay/co_install.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_extras.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.worker_key | foms/services/installer_pay/advances.py, foms/services/installer_pay/co_install.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.worker_name | foms/services/installer_pay/advances.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py |  |  |  |
| installer_pay_entries.amount | foms/services/installer_pay/advances.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.reason | foms/services/installer_pay/advances.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/month_extras.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.voided_at | foms/services/installer_pay/advances.py, foms/services/installer_pay/co_install.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_view.py |  |  |  |
| users.id | foms/services/installer_pay/as_duty.py, foms/services/installer_pay/inquiries.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/month_extras.py, foms/services/installer_pay/settings_phone.py, foms/services/notifications/installer_pay_inquiry_notice.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py, foms/services/sales_commission/settings.py |  |  |  |
| users.name | foms/services/installer_pay/as_duty.py, foms/services/installer_pay/inquiries.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/month_extras.py, foms/services/installer_pay/settings_phone.py, foms/services/sales_commission/settings.py |  |  |  |
| users.team | foms/services/installer_pay/as_duty.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/settings_phone.py, foms/services/sales_commission/settings.py |  |  |  |
| users.is_active | foms/services/installer_pay/as_duty.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/settings_phone.py, foms/services/notifications/installer_pay_inquiry_notice.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/settings.py |  |  |  |
| users.as_installer | foms/services/installer_pay/as_duty.py |  |  |  |
| installer_pay_statements.worker_key | foms/services/installer_pay/closing.py, foms/services/installer_pay/month_view.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.worker_name | foms/services/installer_pay/closing.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.checked_at | foms/services/installer_pay/closing.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.checked_by_user_id | foms/services/installer_pay/closing.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.checked_fingerprint | foms/services/installer_pay/closing.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.user_id | foms/services/installer_pay/closing.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.closed_at | foms/services/installer_pay/closing.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.closed_by_user_id | foms/services/installer_pay/closing.py |  |  |  |
| installer_pay_statements.paid_at | foms/services/installer_pay/closing.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.paid_by_user_id | foms/services/installer_pay/closing.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.paid_log | foms/services/installer_pay/closing.py |  |  |  |
| installer_pay_statements.reopen_log | foms/services/installer_pay/closing.py |  |  |  |
| installer_pay_statements.gross | foms/services/installer_pay/closing.py, foms/services/installer_pay/month_view.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.tax_income | foms/services/installer_pay/closing.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.tax_local | foms/services/installer_pay/closing.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.vat | foms/services/installer_pay/closing.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.net | foms/services/installer_pay/closing.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.tax_type | foms/services/installer_pay/closing.py, foms/services/installer_pay/month_view.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.lines | foms/services/installer_pay/closing.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_statements.settings_version | foms/services/installer_pay/closing.py, foms/services/installer_pay/month_view.py, foms/services/installer_pay/statements.py |  |  |  |
| installer_pay_entries.override_target | foms/services/installer_pay/co_install.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/line_tick_view.py |  |  |  |
| installer_pay_entries.order_id | foms/services/installer_pay/co_install.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_extras.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.item_ref | foms/services/installer_pay/co_install.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/month_extras.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.auto_amount | foms/services/installer_pay/co_install.py, foms/services/installer_pay/entries.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_distances.manual_km | foms/services/installer_pay/distance.py, foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_distances.priority | foms/services/installer_pay/distance.py |  |  |  |
| installer_pay_distances.measured_at | foms/services/installer_pay/distance.py |  |  |  |
| orders.lat | foms/services/installer_pay/distance.py |  |  |  |
| orders.lng | foms/services/installer_pay/distance.py |  |  |  |
| orders.geocode_status | foms/services/installer_pay/distance.py |  |  |  |
| order_schedule_dates.id | foms/services/installer_pay/distance.py, foms/services/installer_pay/month_view.py |  |  |  |
| order_schedule_dates.order_id | foms/services/installer_pay/distance.py, foms/services/installer_pay/month_view.py |  |  |  |
| order_schedule_dates.kind | foms/services/installer_pay/distance.py, foms/services/installer_pay/month_view.py |  |  |  |
| order_schedule_dates.date | foms/services/installer_pay/distance.py, foms/services/installer_pay/month_view.py |  |  |  |
| order_schedule_dates.source | foms/services/installer_pay/distance.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_distances.manual_by_user_id | foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_distances.manual_reason | foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_entries.as_item_key | foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_entries.issue_kind | foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_entries.snapshot | foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/manual_entries.py |  |  |  |
| installer_pay_entries.extra_key | foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/month_extras.py |  |  |  |
| installer_pay_entries.qty | foms/services/installer_pay/entries.py, foms/services/installer_pay/month_extras.py |  |  |  |
| installer_pay_entries.unit_price | foms/services/installer_pay/entries.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.override_mode | foms/services/installer_pay/entries.py, foms/services/installer_pay/month_view.py |  |  |  |
| installer_pay_entries.override_rate | foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_entries.override_units | foms/services/installer_pay/entries.py |  |  |  |
| installer_pay_entries.created_by_user_id | foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_extras.py |  |  |  |
| installer_pay_entries.created_at | foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_extras.py |  |  |  |
| installer_pay_entries.voided_by_user_id | foms/services/installer_pay/entries.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/line_ticks.py, foms/services/installer_pay/manual_entries.py |  |  |  |
| orders.created_at | foms/services/installer_pay/entries.py, foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/manual_entries.py, foms/services/installer_pay/month_extras.py, foms/services/sales_commission/links.py, foms/services/sales_commission/read_model.py, foms/web/sales_commission.py |  |  |  |
| orders.structured_data | foms/services/installer_pay/entry_guards.py, foms/services/installer_pay/month_view.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py, foms/services/sales_commission/links.py, foms/services/sales_commission/read_model.py, foms/services/sales_commission/statement_detail.py, foms/web/sales_commission.py |  |  |  |
| installer_pay_inquiry.worker_key | foms/services/installer_pay/inquiries.py |  |  |  |
| installer_pay_inquiry.status | foms/services/installer_pay/inquiries.py, foms/services/installer_pay/inquiry_lines.py |  |  |  |
| installer_pay_inquiry.answered_by | foms/services/installer_pay/inquiries.py |  |  |  |
| installer_pay_inquiry.answered_at | foms/services/installer_pay/inquiries.py |  |  |  |
| installer_pay_inquiry.created_at | foms/services/installer_pay/inquiries.py |  |  |  |
| system_settings.setting_key | foms/services/installer_pay/inquiries.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/settings.py, foms/services/sales_commission/settings.py |  |  |  |
| system_settings.setting_value | foms/services/installer_pay/inquiries.py, foms/services/installer_pay/phone_view.py, foms/services/installer_pay/settings.py, foms/services/sales_commission/settings.py |  |  |  |
| users.created_at | foms/services/installer_pay/inquiries.py, foms/services/installer_pay/line_tick_view.py, foms/services/installer_pay/month_extras.py |  |  |  |
| orders.customer_name | foms/services/installer_pay/month_extras.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py, foms/services/sales_commission/read_model.py |  |  |  |
| orders.scheduled_date | foms/services/installer_pay/month_view.py |  |  |  |
| orders.is_regional | foms/services/installer_pay/month_view.py |  | foms/areas/crew_pay/service/month_view.py (is_regional) |  |
| orders.shipping_scheduled_date | foms/services/installer_pay/month_view.py |  | foms/areas/crew_pay/service/month_view.py (shipping_scheduled_date) |  |
| system_settings.description | foms/services/installer_pay/settings.py, foms/services/sales_commission/settings.py |  |  |  |
| system_settings.version | foms/services/installer_pay/settings.py, foms/services/sales_commission/settings.py |  |  |  |
| users.username | foms/services/installer_pay/settings_phone.py |  |  |  |
| installation_workers.id | foms/services/installer_pay/worker_phones.py |  |  |  |
| installation_workers.display_name | foms/services/installer_pay/worker_phones.py |  |  |  |
| installation_workers.phone | foms/services/installer_pay/worker_phones.py |  |  |  |
| installation_workers.is_active | foms/services/installer_pay/worker_phones.py |  |  |  |
| installation_workers.user_id | foms/services/installer_pay/worker_phones.py |  |  |  |
| notifications.id | foms/services/notifications/installer_pay_inquiry_notice.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py |  |  |  |
| notifications.notification_type | foms/services/notifications/installer_pay_inquiry_notice.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py |  |  |  |
| notifications.target_type | foms/services/notifications/installer_pay_inquiry_notice.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py |  |  |  |
| notifications.target_user_id | foms/services/notifications/installer_pay_inquiry_notice.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py |  |  |  |
| notifications.title | foms/services/notifications/installer_pay_inquiry_notice.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py |  |  |  |
| notifications.message | foms/services/notifications/installer_pay_inquiry_notice.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py |  |  |  |
| notifications.facts | foms/services/notifications/installer_pay_inquiry_notice.py |  |  |  |
| notifications.created_by_user_id | foms/services/notifications/installer_pay_inquiry_notice.py, foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py |  |  |  |
| notifications.is_read | foms/services/notifications/installer_pay_inquiry_notice.py |  |  |  |
| sales_commission_closings.id | foms/services/sales_commission/adjust.py, foms/services/sales_commission/closing.py, foms/services/sales_commission/read_model.py, foms/services/sales_commission/settings.py, foms/web/sales_commission.py |  |  |  |
| sales_commission_closings.user_id | foms/services/sales_commission/adjust.py, foms/services/sales_commission/closing.py, foms/services/sales_commission/read_model.py, foms/services/sales_commission/settings.py, foms/web/sales_commission.py |  |  |  |
| sales_commission_closings.month | foms/services/sales_commission/adjust.py, foms/services/sales_commission/closing.py, foms/services/sales_commission/settings.py, foms/web/sales_commission.py |  |  |  |
| sales_commission_closings.lines | foms/services/sales_commission/adjust.py, foms/services/sales_commission/closing.py, foms/services/sales_commission/read_model.py |  |  |  |
| sales_commission_closings.status | foms/services/sales_commission/closing.py, foms/services/sales_commission/settings.py, foms/web/sales_commission.py |  |  |  |
| sales_commission_closings.gross | foms/services/sales_commission/closing.py |  |  |  |
| sales_commission_closings.tax_income | foms/services/sales_commission/closing.py |  |  |  |
| sales_commission_closings.tax_local | foms/services/sales_commission/closing.py |  |  |  |
| sales_commission_closings.vat | foms/services/sales_commission/closing.py |  |  |  |
| sales_commission_closings.net | foms/services/sales_commission/closing.py, foms/web/sales_commission.py |  |  |  |
| sales_commission_closings.tax_type | foms/services/sales_commission/closing.py, foms/services/sales_commission/read_model.py, foms/services/sales_commission/settings.py |  |  |  |
| sales_commission_closings.closed_by_user_id | foms/services/sales_commission/closing.py |  |  |  |
| sales_commission_closings.closed_at | foms/services/sales_commission/closing.py |  |  |  |
| sales_commission_closings.paid_by_user_id | foms/services/sales_commission/closing.py |  |  |  |
| sales_commission_closings.paid_at | foms/services/sales_commission/closing.py |  |  |  |
| notifications.order_id | foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py |  |  |  |
| notifications.created_by_name | foms/services/sales_commission/deduction_notify.py, foms/services/sales_commission/link_hook.py |  |  |  |
| order_freelancer_links.id | foms/services/sales_commission/link_hook.py, foms/services/sales_commission/links.py |  |  |  |
| order_freelancer_links.order_id | foms/services/sales_commission/link_hook.py, foms/services/sales_commission/links.py |  |  |  |
| order_freelancer_links.user_id | foms/services/sales_commission/link_hook.py, foms/services/sales_commission/links.py |  |  |  |
| order_freelancer_links.relation | foms/services/sales_commission/link_hook.py, foms/services/sales_commission/links.py |  |  |  |
| orders.deleted_at | foms/services/sales_commission/links.py |  |  |  |
| order_events.id | foms/services/sales_commission/links.py |  | foms/services/sales_commission/links.py (바탕의 공용 자리에서 부른다) |  |
| order_events.order_id | foms/services/sales_commission/links.py |  |  |  |
| order_events.event_type | foms/services/sales_commission/links.py |  |  |  |
| order_events.created_by_user_id | foms/services/sales_commission/links.py |  |  |  |
| order_events.created_at | foms/services/sales_commission/links.py |  |  |  |
| order_freelancer_links.created_at | foms/services/sales_commission/links.py |  | foms/services/sales_commission/links.py (바탕의 공용 자리에서 부른다) |  |
| external_order_links.id | foms/services/sales_commission/read_model.py |  |  |  |
| external_order_links.channel | foms/services/sales_commission/read_model.py |  |  |  |
| external_order_links.order_id | foms/services/sales_commission/read_model.py |  |  |  |
| external_order_links.created_at | foms/services/sales_commission/read_model.py |  |  |  |
| orders.received_date | foms/services/sales_commission/read_model.py, foms/web/sales_commission.py |  |  |  |
| orders.erp_measurement_date | foms/services/sales_commission/read_model.py |  |  |  |
| orders.erp_construction_date | foms/services/sales_commission/read_model.py |  |  |  |
| orders.erp_stage_code | foms/services/sales_commission/read_model.py, foms/web/sales_commission.py |  |  |  |
| order_field_changes.id | foms/services/sales_commission/read_model.py |  |  |  |
| order_field_changes.order_id | foms/services/sales_commission/read_model.py |  |  |  |
| order_field_changes.path_template | foms/services/sales_commission/read_model.py |  |  |  |
| order_field_changes.actor_user_id | foms/services/sales_commission/read_model.py |  |  |  |
| order_field_changes.created_at | foms/services/sales_commission/read_model.py |  |  |  |
| sales_commission_inputs.install_cost | foms/services/sales_commission/read_model.py |  |  |  |
| sales_commission_inputs.rate_override_bp | foms/services/sales_commission/read_model.py |  |  |  |
| sales_commission_inputs.note | foms/services/sales_commission/read_model.py |  |  |  |
| users.role | foms/services/sales_commission/settings.py |  |  |  |
