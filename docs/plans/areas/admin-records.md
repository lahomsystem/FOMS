# 기능 목록: 관리자 · 기록

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (23)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /admin | foms/web/admin/routes.py:20 | 권한 login_required, role_required(['ADMIN']) / 저장 · 표 security_logs, users | foms/areas/company_admin/routes/home.py | 답 company_admin_read, 화면 company_admin_home |
| POST /admin/update_menu | foms/web/admin/routes.py:28 | 권한 login_required, role_required(['ADMIN']), 정책 ADMIN_OPS, 안에서 log_access / 저장 · 표 security_logs, users | 뺌: 관리자 홈의 '메뉴 관리' 탭 | 빼기로 하심(2026-12-25) |
| GET /admin/notifications | foms/web/admin/routes.py:58 | 권한 login_required, role_required(['ADMIN', 'MANAGER']) / 저장 · 표 security_logs, users | 뺌: 이 구역의 몫이 아님(알림 구역으로 넘긴다) | 옛 자리 그대로 |
| GET /admin/api/users | foms/web/admin/routes.py:66 | 권한 login_required, role_required(['ADMIN', 'MANAGER']) / 저장 · 표 security_logs, users | 뺌: 이 구역의 몫이 아님(알림 구역으로 넘긴다) | 옛 자리 그대로 |
| GET /admin/area-switches | foms/web/admin/area_switches.py:16 | 권한 login_required, role_required(['ADMIN']) / 저장 · 표 security_logs, system_settings, users | 뺌: 이 구역의 몫이 아님(스위치 화면은 어느 구역에도 넣지 않는다) | 옛 자리 그대로 |
| POST /admin/area-switches | foms/web/admin/area_switches.py:24 | 권한 login_required, role_required(['ADMIN']), 정책 ADMIN_OPS, 안에서 log_access / 저장 · 표 security_logs, system_settings, users | 뺌: 이 구역의 몫이 아님(스위치 화면은 어느 구역에도 넣지 않는다) | 옛 자리 그대로 |
| GET /change-logs | foms/web/admin/audit.py:436 | 권한 login_required / | foms/areas/records/routes/changes.py | 답 records_read, 답 records_write |
| GET /admin/change-reasons | foms/web/admin/audit.py:443 | 권한 login_required, role_required(['ADMIN']) / 저장 · 표 security_logs, users | 뺌: 변경 사유 집계 화면 | 빼기로 하심(2026-12-25) |
| GET /security_logs | foms/web/admin/audit.py:454 | 권한 login_required, role_required(['ADMIN']) / 저장 · 표 order_field_changes, orders, security_logs, users | foms/areas/records/routes/security.py | 답 records_read, 답 records_write |
| GET /admin/file-access-logs | foms/web/admin/audit.py:522 | 권한 login_required, role_required(['ADMIN']) / 저장 · 표 access_logs, security_logs, users | foms/areas/records/routes/file_access.py | 답 records_read, 누르기 records_changes |
| GET /admin/backup-status | foms/web/admin/backup_status.py:29 | 권한 login_required, role_required(['ADMIN']) / 저장 · 표 security_logs, system_settings, users | foms/areas/operations/routes/backup.py | 답 operations_read, 누르기 operations_all |
| GET/POST /admin/ops/approvals/<approval_id> | foms/web/admin/ops_approvals.py:58 | 권한 login_required, role_required(['ADMIN']), 정책 ADMIN_OPS, 안에서 log_access / 저장 · 표 ops_approval_requests, security_logs, security_principal_versions, users | foms/areas/operations/routes/approvals.py | 답 operations_read, 답 operations_write |
| GET /admin/sales-freelancers | foms/web/admin/sales_freelancers.py:16 | 권한 login_required, 안에서 is_accounting_or_admin / | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| GET /admin/sent-unregistered-drafts | foms/web/admin/sent_unregistered_drafts.py:56 | 권한 login_required, role_required(['ADMIN']) / 저장 · 표 order_drafts, security_logs, users | foms/areas/company_admin/routes/drafts.py | 답 company_admin_read, 답 company_admin_write |
| POST /admin/sent-unregistered-drafts/<int:draft_id>/discard | foms/web/admin/sent_unregistered_drafts.py:87 | 권한 login_required, role_required(['ADMIN']), 정책 ADMIN_OPS, 안에서 log_access / 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_drafts, security_logs, users | foms/areas/company_admin/routes/drafts.py | 답 company_admin_write, 누르기 company_admin_tools-pc |
| POST /api/ops/backup-heartbeat | foms/web/admin/backup_status.py:45 | 권한 정책 __EXEMPT__ / 저장 · 표 security_logs, system_settings | foms/areas/operations/routes/backup.py | 답 operations_write |
| POST /api/foms/rum | foms/api/foms_rum.py:247 | 권한 정책 __EXEMPT__ / | foms/areas/operations/routes/rum.py | 답 operations_write, 누르기 operations_all |
| GET /api/foms/rum/report | foms/api/foms_rum.py:273 | 권한 함수 안에서 로그인 · 관리자 확인 / | foms/areas/operations/routes/rum.py | 답 operations_read |
| GET /api/foms/ops/drift-audit | foms/api/ops_drift.py:133 | 권한 함수 안에서 로그인 · 관리자 확인 / 표 orders | foms/areas/operations/routes/checks.py | 답 operations_read |
| GET /api/foms/ops/worker-heartbeats | foms/api/ops_worker_heartbeat.py:174 | 권한 함수 안에서 로그인 · 관리자 확인 / 표 domain_side_effect_outbox, side_effect_worker_heartbeats | foms/areas/operations/routes/checks.py | 답 operations_read |
| GET /api/admin/sales-freelancers | foms/api/admin/sales_freelancers.py:112 | 권한 함수 안에서 로그인 · 관리자 · 경리 확인 / 표 system_settings, users | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| POST /api/admin/sales-freelancers | foms/api/admin/sales_freelancers.py:124 | 권한 정책 ADMIN_OPS, 안에서 _admin / 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_freelancer_links, orders, sales_commission_closings, security_logs, system_settings, users | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| POST /api/admin/sales-freelancers/<int:user_id>/rates | foms/api/admin/sales_freelancers.py:163 | 권한 정책 ADMIN_OPS, 안에서 _admin / 저장 · 표 sales_commission_closings, security_logs, system_settings, users | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |

## 뒤에서 도는 일 (8)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/audit_message_display.py, foms/services/audit_writer.py, foms/services/error_logging.py, foms/services/orders/audit_order_context.py, foms/services/security_log_writer.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| purge_cs_edit_photos.main | tools/cron/purge_cs_edit_photos.py:74 | 닿는 파일 foms/services/error_logging.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| erp_actions_expire.main | tools/cron/erp_actions_expire.py:71 | 닿는 파일 foms/services/audit_writer.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.create_thumbnail_for_attachment | foms/services/jobs/tasks.py:118 | 닿는 파일 foms/services/error_logging.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.create_list_thumb_for_key | foms/services/jobs/tasks.py:152 | 닿는 파일 foms/services/error_logging.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.create_part_thumb_for_key | foms/services/jobs/tasks.py:164 | 닿는 파일 foms/services/error_logging.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.convert_heic_attachment | foms/services/jobs/tasks.py:184 | 닿는 파일 foms/services/error_logging.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/error_logging.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |

## 빌려 쓰는 곳 (278)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/channel/channel_integration.py → audit_message_display.describe_order_action | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → audit_order_context.order_audit_context | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/dayoff.py → security_log_writer.record_security_log | foms/api/construction/dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → admin_override.record_admin_override_event | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → error_logging.log_handled_exception | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → admin_override.admin_override_error | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → admin_override.log_admin_override_denied | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → admin_override.record_admin_override_event | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → admin_override.resolve_admin_override | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → order_action_audit.build_order_action_audit | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/undo.py → error_logging.log_handled_exception | foms/api/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_construction_push.py → error_logging.log_handled_exception | foms/api/cs/as_construction_push.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → order_action_audit.build_order_action_audit | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → admin_override.admin_override_error | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → admin_override.log_admin_override_denied | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → admin_override.record_admin_override_event | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → admin_override.resolve_admin_override | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → error_logging.log_handled_exception | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement_deductions.py → error_logging.log_handled_exception | foms/api/cs/settlement_deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → audit_message_display.describe_order_action | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → audit_order_context.order_audit_context | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → audit_message_display.describe_order_action | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → error_logging.log_handled_exception | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → admin_override.admin_override_error | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → admin_override.log_admin_override_denied | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → admin_override.record_admin_override_event | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → admin_override.resolve_admin_override | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → audit_order_context.order_audit_context | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → audit_message_display.describe_order_action | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → error_logging.log_handled_exception | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → audit_order_context.order_audit_context | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → audit_message_display.describe_order_action | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → audit_order_context.order_audit_context | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → audit_message_display.describe_order_action | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → audit_order_context.order_audit_context | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → audit_message_display.describe_order_action | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → audit_order_context.order_audit_context | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → audit_message_display.describe_order_action | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → audit_order_context.order_audit_context | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → audit_message_display.describe_order_action | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → audit_order_context.order_audit_context | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/final_pen.py → error_logging.log_handled_exception | foms/api/drawing/final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/request_drawer.py → audit_message_display.describe_action | foms/api/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → audit_message_display.describe_order_action | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → audit_order_context.order_audit_context | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → audit_message_display.describe_order_action | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → audit_order_context.order_audit_context | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → audit_message_display.describe_order_action | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → audit_order_context.order_audit_context | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → audit_message_display.describe_order_action | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → audit_order_context.order_audit_context | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → audit_message_display.describe_action | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → audit_message_display.describe_order_action | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → error_logging.log_handled_exception | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → audit_order_context.order_audit_context | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → audit_message_display.describe_order_action | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → audit_message_display.summarize_changes | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → audit_writer.record_access_denied | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → audit_order_context.order_audit_context | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → audit_message_display.describe_change | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → audit_message_display.describe_order_action | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → audit_message_display.is_first_fill_row | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → audit_message_display.path_label | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → audit_message_display.resolve_mirror_rows | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → error_logging.log_handled_exception | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → audit_order_context.order_audit_context | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → error_logging.log_handled_exception | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → audit_message_display.describe_order_action | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → error_logging.log_handled_exception | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → audit_order_context.order_audit_context | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/search.py → error_logging.log_handled_exception | foms/api/files/search.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/kakao/__init__.py → audit_message_display.describe_order_action | foms/api/kakao/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/kakao/__init__.py → audit_order_context.order_audit_context | foms/api/kakao/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → audit_message_display.describe_order_action | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → audit_message_display.field_label | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → audit_order_context.order_audit_context | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → audit_message_display.describe_action | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → audit_message_display.describe_order_action | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → error_logging.log_handled_exception | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → audit_order_context.order_audit_context | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/call_log.py → audit_message_display.describe_order_action | foms/api/orders/call_log.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/call_log.py → audit_order_context.order_audit_context | foms/api/orders/call_log.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → audit_message_display.describe_field_change | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → admin_override.GATE_STEPS_INCOMPLETE | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → admin_override.admin_override_error | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → admin_override.log_admin_override_denied | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → admin_override.record_admin_override_event | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → admin_override.resolve_admin_override | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → audit_order_context.order_audit_context | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → audit_message_display.describe_order_action | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → audit_writer.normalize_security_detail | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → audit_order_context.order_audit_context | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → audit_message_display.describe_order_action | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → audit_writer.normalize_security_detail | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → audit_order_context.order_audit_context | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/mobile_delete.py → audit_message_display.describe_field_change | foms/api/orders/mobile_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/mobile_delete.py → audit_writer.normalize_security_detail | foms/api/orders/mobile_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/mobile_delete.py → audit_order_context.order_audit_context | foms/api/orders/mobile_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/open_for_customer.py → error_logging.log_handled_exception | foms/api/orders/open_for_customer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → audit_message_display.describe_field_change | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → audit_order_context.order_audit_context | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → stage_override_admin.extended_bulk_response | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → stage_override_admin.extended_single_response | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → stage_override_admin.parse_if_match | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → audit_message_display.describe_field_change | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → admin_override.admin_override_error | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → admin_override.log_admin_override_denied | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → admin_override.resolve_admin_override | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → audit_order_context.order_audit_context | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → error_logging.log_handled_exception | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → admin_override.GATE_OVERRIDE_TARGET | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → admin_override.record_admin_override_event | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → audit_message_display.describe_field_change | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → admin_override.GATE_STEPS_INCOMPLETE | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → admin_override.admin_override_error | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → admin_override.log_admin_override_denied | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → admin_override.record_admin_override_event | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → admin_override.resolve_admin_override | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → audit_order_context.order_audit_context | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → audit_writer.normalize_security_detail | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → error_logging.log_handled_exception | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → audit_writer.normalize_security_detail | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → error_logging.log_handled_exception | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/channel_push.py → error_logging.log_handled_exception | foms/api/partner/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → audit_message_display.describe_order_action | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → audit_order_context.order_audit_context | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/lang.py → audit_writer.normalize_security_detail | foms/api/production/lang.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → admin_override.admin_override_error | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → admin_override.log_admin_override_denied | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → admin_override.record_admin_override_event | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → admin_override.resolve_admin_override | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → order_action_audit.build_order_action_audit | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → audit_message_display.describe_field_change | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → error_logging.log_handled_exception | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → admin_override.admin_override_error | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → admin_override.log_admin_override_denied | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → admin_override.record_admin_override_event | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → admin_override.resolve_admin_override | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → audit_order_context.order_audit_context | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → order_action_audit.build_order_action_audit | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → security_log_writer.record_security_log | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → audit_message_display.describe_order_action | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → audit_writer.record_file_access | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → audit_order_context.order_audit_context | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → audit_message_display.describe_order_action | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → audit_order_context.order_audit_context | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/dayoff.py → security_log_writer.record_security_log | foms/api/shipment/dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → audit_message_display.describe_order_action | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → audit_order_context.order_audit_context | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → audit_message_display.describe_field_change | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → audit_order_context.order_audit_context | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → audit_message_display.describe_order_action | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → audit_order_context.order_audit_context | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → audit_message_display.describe_action | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/api.py → error_logging.log_handled_exception | foms/areas/completion/routes/api.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/ledger.py → error_logging.log_handled_exception | foms/areas/settlement/routes/ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/core/auth.py → security_log_writer.record_security_log | foms/core/auth.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → admin.cs_agent_admin_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → admin.sales_freelancers_admin_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → foms_rum.foms_rum_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → ops_drift.ops_drift_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → ops_worker_heartbeat.ops_worker_heartbeat_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → admin.admin_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → admin.ops_ingest_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → admin.storage_dashboard_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/http.py → error_logging.install_protected_logging | foms/platform/http.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/http.py → user_activity.touch_last_seen | foms/platform/http.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/logging_setup.py → error_logging.RedactionFilter | foms/platform/logging_setup.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/sentry_setup.py → error_logging._REDACTIONS | foms/platform/sentry_setup.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals.py → audit_writer.normalize_security_detail | foms/services/ai_staff/evals.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_marks.py → audit_writer.normalize_security_detail | foms/services/ai_staff/evals_marks.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/levels.py → audit_writer.normalize_security_detail | foms/services/ai_staff/levels.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → menu_config.load_menu_config | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/lifecycle.py → audit_writer.normalize_security_detail | foms/services/erp_actions/lifecycle.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → audit_message_display.describe_field_change | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → audit_message_display.describe_order_action | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → audit_writer.normalize_security_detail | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → error_logging.log_handled_exception | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → audit_order_context.order_audit_context | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → error_logging.log_handled_exception | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk_construction.py → audit_writer.normalize_security_detail | foms/services/kakao_alimtalk_construction.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → error_logging.log_handled_exception | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_thumbnail.py → error_logging.log_handled_exception | foms/services/order_attachment_thumbnail.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_storage_cleanup.py → error_logging.log_handled_exception | foms/services/order_storage_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_note.py → error_logging.log_handled_exception | foms/services/orders/construction_note.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → error_logging.log_handled_exception | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/delete_retention.py → ops_approval.consume_same_db | foms/services/orders/delete_retention.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_hotfix_factory.py → audit_message_display.describe_order_action | foms/services/orders/drawing_hotfix_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_hotfix_factory.py → audit_order_context.order_audit_context | foms/services/orders/drawing_hotfix_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → erp_flat_audit.AuditReport | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → erp_flat_audit.PACKET_ID | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → erp_flat_audit.PHASE | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → erp_flat_audit.ambiguous_csv | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → erp_flat_audit.column_schema_sha256 | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → erp_flat_audit.parse_safe_csv | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → erp_flat_audit.safe_csv | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_backfill.py → erp_flat_audit.CLEAN | foms/services/orders/erp_flat_backfill.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_backfill.py → erp_flat_audit.PACKET_ID | foms/services/orders/erp_flat_backfill.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_backfill.py → erp_flat_audit.PHASE | foms/services/orders/erp_flat_backfill.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_backfill.py → erp_flat_audit.classify_order | foms/services/orders/erp_flat_backfill.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_backfill.py → erp_flat_audit.source_sha | foms/services/orders/erp_flat_backfill.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_policy_tasks.py → error_logging.log_handled_exception | foms/services/orders/erp_policy_tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/final_pen_save.py → error_logging.log_handled_exception | foms/services/orders/final_pen_save.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_mutation_policy.py → audit_writer.record_access_denied | foms/services/orders/order_mutation_policy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → error_logging.log_handled_exception | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → audit_message_display.describe_order_action | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → audit_order_context.order_audit_context | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → security_log_writer.record_security_log | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/trash_mirror.py → audit_message_display.describe_field_change | foms/services/orders/trash_mirror.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/trash_mirror.py → audit_order_context.order_audit_context | foms/services/orders/trash_mirror.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → audit_writer.normalize_security_detail | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → audit_writer.normalize_security_detail | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/info_edit.py → audit_writer.normalize_security_detail | foms/services/partners/info_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → audit_writer.normalize_security_detail | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → audit_writer.normalize_security_detail | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notify.py → error_logging.log_handled_exception | foms/services/partners/notify.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notify_listeners.py → error_logging.log_handled_exception | foms/services/partners/notify_listeners.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → audit_writer.normalize_security_detail | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → audit_writer.normalize_security_detail | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → audit_writer.normalize_security_detail | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → admin_override.GATE_STEPS_INCOMPLETE | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → admin_override.admin_override_error | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → admin_override.log_admin_override_denied | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → admin_override.record_admin_override_event | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → admin_override.resolve_admin_override | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → audit_message_display.describe_order_action | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → audit_order_context.order_audit_context | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → audit_message_display.describe_order_action | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → audit_order_context.order_audit_context | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → audit_message_display.describe_order_action | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → audit_order_context.order_audit_context | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → audit_message_display.action_label | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → audit_message_display.describe_order_action | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → audit_order_context.order_audit_context | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/request_pen_copy.py → error_logging.log_handled_exception | foms/services/production/request_pen_copy.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/start_run.py → audit_message_display.describe_order_action | foms/services/production/start_run.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/start_run.py → audit_order_context.order_audit_context | foms/services/production/start_run.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/request_write_guard.py → audit_writer.record_access_denied | foms/services/request_write_guard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/deduction_notify.py → error_logging.log_handled_exception | foms/services/sales_commission/deduction_notify.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/backfill/artifact_root.py → ops_control_root._FORBIDDEN_PATH_MARKERS | foms/services/security/backfill/artifact_root.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/backfill/artifact_root.py → ops_control_root._is_reparse_point | foms/services/security/backfill/artifact_root.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/backfill/artifact_root.py → ops_control_root._repo_root | foms/services/security/backfill/artifact_root.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/backfill/artifact_root.py → ops_control_root._windows_acl_ok | foms/services/security/backfill/artifact_root.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/backfill/runs.py → ops_approval.consume_same_db | foms/services/security/backfill/runs.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/consume.py → ops_approval_consume.consume_packet_operation | foms/services/security/channel_order/consume.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/consume.py → ops_approval_consume.sha256_file | foms/services/security/channel_order/consume.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/cutover/cli_support.py → ops_approval.consume_same_db | foms/services/security/cutover/cli_support.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/cutover/cli_support.py → ops_approval.read_secret_from_token_file | foms/services/security/cutover/cli_support.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/cutover/cli_support.py → ops_approval_consume.sha256_file | foms/services/security/cutover/cli_support.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/signing/prepare_ops.py → ops_approval_consume.consume_packet_operation | foms/services/security/signing/prepare_ops.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/signing/prepare_ops.py → ops_approval_consume.sha256_file | foms/services/security/signing/prepare_ops.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/storage.py → error_logging.log_handled_exception | foms/services/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → routes.admin_bp | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/cs_agent.py → routes.admin_bp | foms/web/admin/cs_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → routes.admin_bp | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/partners.py → routes.admin_bp | foms/web/admin/partners.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/storage.py → audit_message_display.describe_order_action | foms/web/admin/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/storage.py → audit_order_context.order_audit_context | foms/web/admin/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → error_logging.log_handled_exception | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → security_log_writer.record_security_log | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → user_deletion.UserDeletionBlockedError | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → user_deletion.deactivate_user_preserving_audit | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → user_deletion.detach_user_references_for_deactivate | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → user_deletion.detach_user_references_for_delete | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → error_logging.log_handled_exception | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → audit_message_display.FIELD_LABELS | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → audit_message_display.describe_field_change | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → audit_order_context.order_audit_context | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_erp_flat_columns.py → erp_flat_audit.audit_orders | tools/ops/audit_erp_flat_columns.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/create_ops_approval_request.py → ops_approval.canonical_scope_bytes | tools/ops/create_ops_approval_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/create_ops_approval_request.py → ops_approval.compute_scope_sha256 | tools/ops/create_ops_approval_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/create_ops_approval_request.py → ops_approval.nonce_hash_from_secret | tools/ops/create_ops_approval_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/create_ops_approval_request.py → ops_approval_manifest.load_operations_manifest | tools/ops/create_ops_approval_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/mark_feature_cutover.py → ops_approval.nonce_hash_from_secret | tools/ops/mark_feature_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/reconcile_ops_approval_reservations.py → ops_approval.reconcile_reservations | tools/ops/reconcile_ops_approval_reservations.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/perf/rum_report.py → rum_aggregate.BASELINE_WINDOW | tools/perf/rum_report.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/perf/rum_report.py → rum_aggregate.RECENT_WINDOW | tools/perf/rum_report.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/perf/rum_report.py → rum_aggregate.build_rum_report | tools/perf/rum_report.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (31)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/web/auth/routes.py → templates/auth/user_list.html | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/alimtalk_failures.html → templates/admin/layout.html | templates/admin/alimtalk_failures.html | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/alimtalk_failures.html → static/css/contexts/admin/audit-tables.css | templates/admin/alimtalk_failures.html | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/cs_agent.html → templates/admin/layout.html | templates/admin/cs_agent.html | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/naver_workbench.html → templates/admin/layout.html | templates/admin/naver_workbench.html | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/notices/form.html → templates/admin/layout.html | templates/admin/notices/form.html | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/notices/list.html → templates/admin/layout.html | templates/admin/notices/list.html | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/notices/status.html → templates/admin/layout.html | templates/admin/notices/status.html | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/notifications_send.html → templates/admin/layout.html | templates/admin/notifications_send.html | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/partner_price_list.html → templates/admin/layout.html | templates/admin/partner_price_list.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/partner_statement_profile.html → templates/admin/layout.html | templates/admin/partner_statement_profile.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/partners.html → templates/admin/layout.html | templates/admin/partners.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/storage_dashboard.html → templates/admin/layout.html | templates/admin/storage_dashboard.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/edit_user.html → static/css/contexts/admin/user-menu-choice.css | templates/auth/edit_user.html | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/edit_user.html → static/js/admin/user-menu-choice.js | templates/auth/edit_user.html | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/team_menus.html → static/css/contexts/admin/team-menus.css | templates/auth/team_menus.html | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/team_menus.html → static/js/admin/team-menus.js | templates/auth/team_menus.html | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/brain/ask.html → templates/admin/layout.html | templates/brain/ask.html | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/brain/index.html → templates/admin/layout.html | templates/brain/index.html | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/brain/item.html → templates/admin/layout.html | templates/brain/item.html | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → static/js/foms/foms-admin-override.js | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/metropolitan_dashboard.html → static/js/foms/foms-admin-override.js | templates/measurement/metropolitan_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → static/js/foms/foms-admin-override.js | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/self_measurement_dashboard.html → static/js/foms/foms-admin-override.js | templates/measurement/self_measurement_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/js/foms/foms-admin-override.js | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/foms/foms-admin-override.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_detail_mobile_v2.html → static/js/foms/foms-admin-override.js | templates/orders/partials/order_detail_mobile_v2.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/foms-admin-override.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/rum-baseline.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/sheet.html → static/js/foms/foms-admin-override.js | templates/production/sheet.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → static/js/foms/foms-admin-override.js | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## JS 듣는 움직임 (17)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| audit-table-columns.js DOMContentLoaded | static/js/admin/audit-table-columns.js:141 |  | frontend/records/main.ts (페이지를 열 때 한 번 부름) | 화면 records_screens |
| audit-table-columns.js resize | static/js/admin/audit-table-columns.js:145 |  | frontend/records/table-columns.ts | 누르기 records_changes, 누르기 records_logs |
| sales-freelancers.js click | static/js/admin/sales-freelancers.js:97, static/js/admin/sales-freelancers.js:110, static/js/admin/sales-freelancers.js:245 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales-freelancers.js submit | static/js/admin/sales-freelancers.js:242, static/js/admin/sales-freelancers.js:243 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| team-menus.js change | static/js/admin/team-menus.js:41 |  | frontend/company_admin/team-menus.ts, frontend/company_admin/users/menu-choice.ts | 누르기 company_admin_list-phone, 누르기 company_admin_look |
| team-menus.js click | static/js/admin/team-menus.js:50 |  | frontend/company_admin/team-menus.ts, frontend/company_admin/home.ts 등 6곳 | 누르기 records_changes, 누르기 company_admin_list-pc |
| team-menus.js DOMContentLoaded | static/js/admin/team-menus.js:82 |  | frontend/company_admin/main.ts (페이지를 열 때 한 번 부름) | 누르기 company_admin_tools-pc |
| user-menu-choice.js change | static/js/admin/user-menu-choice.js:91 |  | frontend/company_admin/users/menu-choice.ts, frontend/company_admin/team-menus.ts | 누르기 company_admin_list-phone, 누르기 company_admin_look |
| user-menu-choice.js click | static/js/admin/user-menu-choice.js:102 |  | frontend/company_admin/users/menu-choice.ts, frontend/company_admin/home.ts 등 6곳 | 누르기 records_changes, 누르기 company_admin_list-pc |
| user-menu-choice.js submit | static/js/admin/user-menu-choice.js:120 |  | frontend/company_admin/users/menu-choice.ts | 누르기 company_admin_list-phone, 누르기 company_admin_look |
| user-menu-choice.js DOMContentLoaded | static/js/admin/user-menu-choice.js:145 |  | frontend/company_admin/main.ts (페이지를 열 때 한 번 부름) | 누르기 company_admin_save-pc |
| rum-baseline.js visibilitychange | static/js/foms/rum-baseline.js:83 |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| rum-baseline.js pagehide | static/js/foms/rum-baseline.js:86 |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| rum-baseline.js foms:erp-shell-fragment-swapped | static/js/foms/rum-baseline.js:88, static/js/foms/rum-baseline.js:173 |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| rum-baseline.js load | static/js/foms/rum-baseline.js:155 |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| rum-baseline.js pointerdown | static/js/foms/rum-baseline.js:165 |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| rum-baseline.js popstate | static/js/foms/rum-baseline.js:170 |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |

## 화면 요소 (100)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| sales-freelancers.js <button> class=btn btn-link btn-sm p-0 | static/js/admin/sales-freelancers.js:94 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales-freelancers.js <button> class=btn btn-outline-secondary btn-sm 고치기 | static/js/admin/sales-freelancers.js:108 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| admin.html <a> href={{ url_for('auth.user_list') }} 사용자 관리 | templates/admin/admin.html:18 |  | templates/company_admin/home.html (user_list) | 화면 company_admin_home |
| admin.html <a> href={{ url_for('admin.partners') }} | templates/admin/admin.html:19 |  | templates/company_admin/home.html (partners) | 화면 company_admin_home |
| admin.html <a> href={{ url_for('admin.sales_freelancers') }} | templates/admin/admin.html:20 |  | templates/company_admin/home.html (sales_freelancers) | 화면 company_admin_home |
| admin.html <a> href={{ url_for('admin.security_logs') }} 보안 로그 조회 | templates/admin/admin.html:21 |  | templates/company_admin/home.html (security_logs) | 화면 company_admin_home |
| admin.html <a> href={{ url_for('admin.file_access_logs') }} 파일 열람 기록 조회 | templates/admin/admin.html:22 |  | templates/company_admin/home.html (file_access_logs) | 화면 company_admin_home |
| admin.html <a> href={{ url_for('admin.alimtalk_failures') }} | templates/admin/admin.html:23 |  | templates/company_admin/home.html (alimtalk_failures) | 화면 company_admin_home |
| admin.html <a> href={{ url_for('admin.sent_unregistered_drafts') }} | templates/admin/admin.html:24 |  | templates/company_admin/home.html (sent_unregistered_drafts) | 화면 company_admin_home |
| admin.html <a> href={{ url_for('admin.admin_notifications') }} | templates/admin/admin.html:25 |  | templates/company_admin/home.html (admin_notifications) | 화면 company_admin_home |
| admin.html <a> data-notice-admin-entry | templates/admin/admin.html:26 |  | templates/company_admin/home.html | 화면 company_admin_home |
| admin.html <a> href={{ url_for('admin.backup_status') }} | templates/admin/admin.html:27 |  | templates/company_admin/home.html (backup_status) | 화면 company_admin_home |
| admin.html <a> href={{ url_for('admin.cs_agent_panel') }} | templates/admin/admin.html:28 |  | templates/company_admin/home.html (cs_agent_panel) | 화면 company_admin_home |
| admin.html <button> id=refreshChannelStats 새로고침 | templates/admin/admin.html:34 |  | templates/company_admin/home.html | 화면 company_admin_home |
| admin.html <button> id=menu-tab 메뉴 관리 | templates/admin/admin.html:62 | type=button | 뺌: 관리자 홈의 '메뉴 관리' 탭 | 빼기로 하심(2026-12-25) |
| admin.html <form> action={{ url_for('admin.update_menu') }} | templates/admin/admin.html:71 |  | 뺌: 관리자 홈의 '메뉴 관리' 탭 | 빼기로 하심(2026-12-25) |
| admin.html <textarea> id=menu_config {{ menu ¦ tojson(indent=2) }} | templates/admin/admin.html:74 |  | 뺌: 관리자 홈의 '메뉴 관리' 탭 | 빼기로 하심(2026-12-25) |
| admin.html <button> class=btn btn-primary 메뉴 설정 저장 | templates/admin/admin.html:95 | type=submit | 뺌: 관리자 홈의 '메뉴 관리' 탭 | 빼기로 하심(2026-12-25) |
| area_switches.html <form> class=d-flex flex-wrap align-items-center gap-2 mb-3 | templates/admin/area_switches.html:11 |  | 뺌: 이 구역의 몫이 아님(스위치 화면은 어느 구역에도 넣지 않는다) | 옛 자리 그대로 |
| area_switches.html <input> name=area | templates/admin/area_switches.html:12 | type=hidden | 뺌: 이 구역의 몫이 아님(스위치 화면은 어느 구역에도 넣지 않는다) | 옛 자리 그대로 |
| area_switches.html <button> name=mode {{ label }} | templates/admin/area_switches.html:15 |  | 뺌: 이 구역의 몫이 아님(스위치 화면은 어느 구역에도 넣지 않는다) | 옛 자리 그대로 |
| change_logs.html <button> id=btn-refresh-events | templates/admin/change_logs.html:12 | type=button | templates/records/changes.html | 화면 records_screens, 누르기 records_changes |
| change_logs.html <button> data-bs-dismiss=modal Close | templates/admin/change_logs.html:50 | type=button | templates/records/changes.html | 화면 records_screens, 화면 operations_screens_backup |
| change_logs.html <textarea> id=revert-reason | templates/admin/change_logs.html:61 |  | templates/records/changes.html | 화면 records_screens, 누르기 records_changes |
| change_logs.html <button> data-bs-dismiss=modal 취소 | templates/admin/change_logs.html:66 | type=button | templates/records/changes.html | 화면 records_screens, 화면 operations_screens_backup |
| change_logs.html <button> id=btn-confirm-revert | templates/admin/change_logs.html:67 | type=button | templates/records/changes.html | 화면 records_screens, 누르기 records_changes |
| change_reasons.html <select> data-role=days | templates/admin/change_reasons.html:13 |  | 뺌: 변경 사유 집계 화면 | 빼기로 하심(2026-12-25) |
| file_access_logs.html <form> action={{ url_for('admin.file_access_logs') }} | templates/admin/file_access_logs.html:20 |  | templates/records/file_access.html (file_access_logs) | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <select> id=user_id | templates/admin/file_access_logs.html:23 |  | templates/records/parts.html | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <select> id=action | templates/admin/file_access_logs.html:34 |  | templates/records/file_access.html, templates/records/security.html | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <input> id=date_from | templates/admin/file_access_logs.html:43 | type=date | templates/records/parts.html (date_from) | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <input> id=date_to | templates/admin/file_access_logs.html:48 | type=date | templates/records/parts.html (date_to) | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <input> id=order_id | templates/admin/file_access_logs.html:53 | type=number | templates/records/file_access.html | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <input> id=storage_key | templates/admin/file_access_logs.html:58 | type=text | templates/records/file_access.html | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <input> id=include_legacy | templates/admin/file_access_logs.html:65 | type=checkbox | templates/records/file_access.html (include_legacy) | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <button> class=btn btn-primary 필터 적용 | templates/admin/file_access_logs.html:73 | type=submit | templates/records/parts.html, templates/company_admin/home.html 등 6곳 | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <a> href={{ url_for('admin.file_access_logs') }} 초기화 | templates/admin/file_access_logs.html:74 |  | templates/records/parts.html (endpoint) | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <a> href={{ url_for('order_edit.edit_order', order_id=row.order_id) }} #{{ row.order_id }} | templates/admin/file_access_logs.html:124 |  | templates/records/file_access.html (edit_order) | 화면 records_screens, 누르기 records_changes |
| file_access_logs.html <a> href={{ url_for('admin.file_access_logs', page=page-1, user_id=filters.user_id, action=filters.action or None, date_from=filters.date_from or None, date_to=filters.date_to or None, order_id=filters.order_id, storage_key=filters.storage_key or None, include_legacy=1 if filters.include_legacy else None) }} 이전 | templates/admin/file_access_logs.html:148 |  | templates/records/file_access.html, templates/records/security.html | 화면 records_screens, 누르기 records_logs |
| file_access_logs.html <a> href={{ url_for('admin.file_access_logs', page=page+1, user_id=filters.user_id, action=filters.action or None, date_from=filters.date_from or None, date_to=filters.date_to or None, order_id=filters.order_id, storage_key=filters.storage_key or None, include_legacy=1 if filters.include_legacy else None) }} 다음 | templates/admin/file_access_logs.html:156 |  | templates/records/file_access.html, templates/records/security.html | 화면 records_screens, 누르기 records_changes |
| ops_approval_review.html <form> action={{ url_for('admin.ops_approval_review', approval_id=detail.approval_id) }} | templates/admin/ops_approval_review.html:27 |  | templates/operations/approval.html (ops_approval_review) | 화면 operations_screens, 누르기 operations_all |
| ops_approval_review.html <input> name=csrf_token | templates/admin/ops_approval_review.html:28 | type=hidden | templates/operations/approval.html, templates/company_admin/drafts.html | 화면 records_screens, 화면 operations_screens_backup |
| ops_approval_review.html <input> id=current_password | templates/admin/ops_approval_review.html:31 | type=password | templates/operations/approval.html | 화면 operations_screens, 누르기 operations_all |
| ops_approval_review.html <button> class=btn btn-danger 승인 | templates/admin/ops_approval_review.html:34 | type=submit | templates/operations/approval.html | 화면 operations_screens, 누르기 operations_all |
| sales_freelancers.html <form> data-sf-form | templates/admin/sales_freelancers.html:30 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <select> data-sf-pick | templates/admin/sales_freelancers.html:32 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <input> name=match_name | templates/admin/sales_freelancers.html:34 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <input> name=start_month | templates/admin/sales_freelancers.html:36 | type=month | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <select> data-sf-tax | templates/admin/sales_freelancers.html:38 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <input> name=active 켜기 | templates/admin/sales_freelancers.html:39 | type=checkbox | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <input> name=lahom | templates/admin/sales_freelancers.html:42, templates/admin/sales_freelancers.html:65 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <input> name=haud | templates/admin/sales_freelancers.html:43, templates/admin/sales_freelancers.html:66 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <input> name=personal | templates/admin/sales_freelancers.html:44, templates/admin/sales_freelancers.html:67 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <button> class=btn btn-primary btn-sm 저장 | templates/admin/sales_freelancers.html:47 | type=submit | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <button> data-sf-cancel 새로 추가로 | templates/admin/sales_freelancers.html:48 | type=button | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <form> data-sf-rate-form | templates/admin/sales_freelancers.html:63 |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <input> name=effective_month | templates/admin/sales_freelancers.html:64 | type=month | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| sales_freelancers.html <button> class=btn btn-primary btn-sm 요율 바꾸기 | templates/admin/sales_freelancers.html:68 | type=submit | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| security_logs.html <form> action={{ url_for('admin.security_logs') }} | templates/admin/security_logs.html:19 |  | templates/records/security.html (security_logs) | 화면 records_screens, 누르기 records_changes |
| security_logs.html <input> id=action | templates/admin/security_logs.html:23 | type=text | templates/records/security.html, templates/records/file_access.html | 화면 records_screens, 누르기 records_changes |
| security_logs.html <input> id=target_type | templates/admin/security_logs.html:34 | type=text | templates/records/security.html | 화면 records_screens, 누르기 records_changes |
| security_logs.html <input> id=target_id | templates/admin/security_logs.html:39 | type=number | templates/records/security.html | 화면 records_screens, 누르기 records_changes |
| security_logs.html <select> id=user_id | templates/admin/security_logs.html:44 |  | templates/records/parts.html | 화면 records_screens, 누르기 records_changes |
| security_logs.html <input> id=search | templates/admin/security_logs.html:55 | type=text | templates/records/security.html | 화면 records_screens, 누르기 records_changes |
| security_logs.html <input> id=changed_field | templates/admin/security_logs.html:61 | type=text | templates/records/security.html | 화면 records_screens, 누르기 records_changes |
| security_logs.html <input> id=changed_value | templates/admin/security_logs.html:72 | type=text | templates/records/security.html | 화면 records_screens, 누르기 records_changes |
| security_logs.html <input> id=date_from | templates/admin/security_logs.html:78 | type=date | templates/records/parts.html (date_from) | 화면 records_screens, 누르기 records_changes |
| security_logs.html <input> id=date_to | templates/admin/security_logs.html:83 | type=date | templates/records/parts.html (date_to) | 화면 records_screens, 누르기 records_changes |
| security_logs.html <input> id=include_denied | templates/admin/security_logs.html:89 | type=checkbox | templates/records/security.html (include_denied) | 화면 records_screens, 누르기 records_changes |
| security_logs.html <button> class=btn btn-primary 필터 적용 | templates/admin/security_logs.html:97 | type=submit | templates/records/parts.html, templates/company_admin/home.html 등 6곳 | 화면 records_screens, 누르기 records_changes |
| security_logs.html <a> href={{ url_for('admin.security_logs') }} 초기화 | templates/admin/security_logs.html:98 |  | templates/records/parts.html (endpoint) | 화면 records_screens, 누르기 records_changes |
| security_logs.html <summary> class=small text-muted 변경 {{ row.change_total }}건 | templates/admin/security_logs.html:136 |  | templates/records/security.html, templates/company_admin/home.html 등 6곳 | 화면 records_screens, 누르기 records_changes |
| security_logs.html <summary> class= 기록 원문 | templates/admin/security_logs.html:150 |  | templates/records/security.html (summary) | 화면 records_screens, 누르기 records_changes |
| security_logs.html <summary> class=small text-muted 부가정보 {{ row.detail_keys }}개 | templates/admin/security_logs.html:162 |  | templates/records/security.html, templates/company_admin/home.html 등 6곳 | 화면 records_screens, 누르기 records_changes |
| security_logs.html <a> href={{ url_for('admin.security_logs', page=page-1, search=filters.search or None, action=filters.action or None, target_type=filters.target_type or None, target_id=filters.target_id, user_id=filters.user_id, date_from=filters.date_from or None, date_to=filters.date_to or None, include_denied=1 if filters.include_denied else None) }} 이전 | templates/admin/security_logs.html:191 |  | templates/records/security.html, templates/records/file_access.html | 화면 records_screens, 누르기 records_logs |
| security_logs.html <a> href={{ url_for('admin.security_logs', page=page+1, search=filters.search or None, action=filters.action or None, target_type=filters.target_type or None, target_id=filters.target_id, user_id=filters.user_id, date_from=filters.date_from or None, date_to=filters.date_to or None, include_denied=1 if filters.include_denied else None) }} 다음 | templates/admin/security_logs.html:200 |  | templates/records/security.html, templates/records/file_access.html | 화면 records_screens, 누르기 records_changes |
| sent_unregistered_drafts.html <form> data-discard-draft | templates/admin/sent_unregistered_drafts.html:51 |  | templates/company_admin/drafts.html (discard_sent_unregistered_draft) | 누르기 company_admin_tools-pc, 누르기 company_admin_tools-phone |
| sent_unregistered_drafts.html <input> name=csrf_token | templates/admin/sent_unregistered_drafts.html:53 | type=hidden | templates/company_admin/drafts.html, templates/operations/approval.html | 화면 records_screens, 화면 operations_screens_backup |
| sent_unregistered_drafts.html <button> class=btn btn-sm btn-outline-danger 버리기 | templates/admin/sent_unregistered_drafts.html:54 | type=submit | templates/company_admin/drafts.html, templates/company_admin/home.html 등 3곳 | 화면 records_screens, 화면 company_admin_home |
| user_list.html <a> href={{ url_for('team_menus.team_menus_page') }} 팀 기본 메뉴 | templates/auth/user_list.html:34 |  | templates/company_admin/users.html (team_menus_page) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <a> href={{ url_for('auth.add_user') }} | templates/auth/user_list.html:35 |  | templates/company_admin/users.html (add_user) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <a> href={{ url_for('auth.user_list') }} 전체 | templates/auth/user_list.html:56 |  | templates/company_admin/users.html (user_list) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <a> href={{ url_for('auth.user_list', policy='legacy') }} LEGACY만 | templates/auth/user_list.html:58 |  | templates/company_admin/users.html (legacy) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <form> action={{ url_for('auth.approve_user', user_id=p.id) }} | templates/auth/user_list.html:91 |  | templates/company_admin/users.html (approve_user) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <select> name=role | templates/auth/user_list.html:93 |  | templates/company_admin/user_add.html, templates/company_admin/user_edit.html 등 3곳 | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <select> name=team | templates/auth/user_list.html:98 |  | templates/company_admin/user_add.html, templates/company_admin/user_edit.html 등 4곳 | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <input> name=production_parts {{ part_name }} | templates/auth/user_list.html:107 | type=checkbox | templates/company_admin/user_work_fields.html, templates/company_admin/users.html | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <input> name=production_lead 반장 | templates/auth/user_list.html:109 | type=checkbox | templates/company_admin/user_work_fields.html, templates/company_admin/users.html | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <button> class=btn btn-sm btn-success 승인 | templates/auth/user_list.html:111 | type=submit | templates/company_admin/users.html | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <form> action={{ url_for('auth.reject_user', user_id=p.id) }} | templates/auth/user_list.html:113 |  | templates/company_admin/users.html (reject_user) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <button> class=btn btn-sm btn-outline-danger 거절 | templates/auth/user_list.html:114 | type=submit onclick=return confirm('이 가입 신청을 거절(삭제)하시겠습니까?'); | templates/company_admin/users.html, templates/company_admin/drafts.html 등 3곳 | 화면 records_screens, 화면 company_admin_home |
| user_list.html <a> href={{ url_for('auth.edit_user', user_id=r.user.id) }} 비밀번호 재설정 | templates/auth/user_list.html:159 |  | templates/company_admin/users.html (edit_user) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <form> action={{ url_for('auth.handle_reset_request', request_id=r.id) }} | templates/auth/user_list.html:162, templates/auth/user_list.html:166 |  | templates/company_admin/users.html (handle_reset_request) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <input> name=action | templates/auth/user_list.html:163, templates/auth/user_list.html:167 | type=hidden | templates/company_admin/users.html, templates/records/file_access.html 등 3곳 | 화면 records_screens, 누르기 records_changes |
| user_list.html <button> class=btn btn-sm btn-success 처리 완료 | templates/auth/user_list.html:164 | type=submit | templates/company_admin/users.html | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <button> class=btn btn-sm btn-outline-secondary 기각 | templates/auth/user_list.html:168 | type=submit | templates/company_admin/users.html, templates/company_admin/user_edit.html 등 3곳 | 화면 records_screens, 화면 operations_screens_backup |
| user_list.html <a> href={{ url_for('team_menus.team_menus_page') }}#team-{{ team_key or '_NONE' }} 메뉴 고르기 | templates/auth/user_list.html:206 |  | templates/company_admin/users.html (team_menus_page) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <a> href={{ url_for('auth.edit_user', user_id=user.id) }} | templates/auth/user_list.html:241 |  | templates/company_admin/users.html (edit_user) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <form> action={{ url_for('auth.delete_user', user_id=user.id) }} | templates/auth/user_list.html:246 |  | templates/company_admin/users.html (delete_user) | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user_list.html <button> class=btn btn-sm btn-outline-danger 주문 배정 이력이 있는 계정은 삭제 대신 사용 중지를 이용하세요. | templates/auth/user_list.html:247 | type=submit onclick=return confirm('이 사용자를 삭제하시겠습니까?'); | templates/company_admin/users.html, templates/company_admin/drafts.html 등 3곳 | 화면 records_screens, 화면 company_admin_home |

## JS 누르는 자리 (7)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| team-menus.js [data-team-menu-item] | static/js/admin/team-menus.js:43 |  | frontend/company_admin/team-menus.ts | 누르기 company_admin_tools-pc, 누르기 company_admin_tools-phone |
| team-menus.js [data-team-menu-box] | static/js/admin/team-menus.js:44, static/js/admin/team-menus.js:53 |  | frontend/company_admin/team-menus.ts | 누르기 company_admin_tools-pc, 누르기 company_admin_tools-phone |
| team-menus.js [data-team-menu-first] | static/js/admin/team-menus.js:51 |  | frontend/company_admin/team-menus.ts | 누르기 company_admin_tools-pc, 누르기 company_admin_tools-phone |
| user-menu-choice.js form | static/js/admin/user-menu-choice.js:39 |  | frontend/company_admin/users/menu-choice.ts (form) | 누르기 company_admin_save-pc |
| user-menu-choice.js .foms-menu-choice__row | static/js/admin/user-menu-choice.js:80 |  | frontend/company_admin/users/menu-choice.ts | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user-menu-choice.js [data-menu-reset] | static/js/admin/user-menu-choice.js:105 |  | frontend/company_admin/users/menu-choice.ts | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| user-menu-choice.js [data-menu-zero-close] | static/js/admin/user-menu-choice.js:113 |  | frontend/company_admin/users/menu-choice.ts | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |

## JS 부르는 주소 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| rum-baseline.js /api/foms/rum | static/js/foms/rum-baseline.js:7 |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |

## 화면이 넘기는 주소 (2)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| change_reasons.html data-endpoint | templates/admin/change_reasons.html | {{ url_for('events.api_change_reason_stats') }} | 뺌: 변경 사유 집계 화면 | 빼기로 하심(2026-12-25) |
| sales_freelancers.html data-api-url | templates/admin/sales_freelancers.html | {{ api_url }} | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |

## 설정 (5)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| FOMS_BACKUP_HEARTBEAT_SECRET | foms/services/backup_status.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| USERNAME | foms/services/security/ops_control_root.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| USER | foms/services/security/ops_control_root.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| FOMS_OPS_CONTROL_ROOT | foms/services/security/ops_control_root.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| FOMS_LAST_SEEN_TOUCH_SECONDS | foms/services/user_activity.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |

## DB 칸 (105)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| security_logs.id | foms/api/admin/sales_freelancers.py, foms/services/user_deletion.py, foms/web/admin/audit.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| security_logs.user_id | foms/api/admin/sales_freelancers.py, foms/services/audit_writer.py, foms/services/orders/admin_override.py, foms/services/security_log_writer.py, foms/services/user_deletion.py, foms/web/admin/audit.py, foms/web/admin/backup_status.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| security_logs.message | foms/api/admin/sales_freelancers.py, foms/services/audit_writer.py, foms/services/orders/admin_override.py, foms/services/security_log_writer.py, foms/web/admin/audit.py, foms/web/admin/backup_status.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| security_logs.action | foms/api/admin/sales_freelancers.py, foms/services/audit_writer.py, foms/services/orders/admin_override.py, foms/services/security_log_writer.py, foms/web/admin/audit.py, foms/web/admin/backup_status.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| security_logs.target_type | foms/api/admin/sales_freelancers.py, foms/services/audit_writer.py, foms/services/orders/admin_override.py, foms/services/security_log_writer.py, foms/web/admin/audit.py, foms/web/admin/backup_status.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| security_logs.target_id | foms/api/admin/sales_freelancers.py, foms/services/audit_writer.py, foms/services/orders/admin_override.py, foms/services/security_log_writer.py, foms/web/admin/audit.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| security_logs.detail | foms/api/admin/sales_freelancers.py, foms/services/audit_writer.py, foms/services/orders/admin_override.py, foms/services/security_log_writer.py, foms/web/admin/audit.py, foms/web/admin/backup_status.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| users.id | foms/api/admin/sales_freelancers.py, foms/services/security/ops_approval.py, foms/services/user_activity.py, foms/web/admin/audit.py, foms/web/admin/routes.py, foms/web/admin/sent_unregistered_drafts.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| users.username | foms/api/admin/sales_freelancers.py, foms/web/admin/audit.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| users.name | foms/api/admin/sales_freelancers.py, foms/web/admin/audit.py, foms/web/admin/routes.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| users.role | foms/api/admin/sales_freelancers.py, foms/services/security/ops_approval.py, foms/web/admin/routes.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| users.team | foms/api/admin/sales_freelancers.py, foms/web/admin/routes.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| users.is_active | foms/api/admin/sales_freelancers.py, foms/services/security/ops_approval.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| users.partner_org_id | foms/api/admin/sales_freelancers.py |  | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| access_logs.user_id | foms/services/audit_writer.py, foms/services/user_deletion.py, foms/web/admin/audit.py |  | foms/areas/company_admin/service/user_removal.py, foms/areas/records/queries/logs.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| access_logs.action | foms/services/audit_writer.py, foms/web/admin/audit.py |  | foms/areas/records/queries/logs.py | 누르기 records_changes, 누르기 records_logs |
| access_logs.ip_address | foms/services/audit_writer.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| access_logs.user_agent | foms/services/audit_writer.py, foms/web/admin/audit.py |  | foms/areas/records/service/file_access.py | 누르기 records_changes, 누르기 records_logs |
| access_logs.additional_data | foms/services/audit_writer.py, foms/web/admin/audit.py |  | foms/areas/records/queries/logs.py | 누르기 records_logs, 누르기 records_new-year |
| access_logs.detail | foms/services/audit_writer.py, foms/web/admin/audit.py |  | foms/areas/records/queries/logs.py | 누르기 records_logs, 누르기 records_new-year |
| access_logs.timestamp | foms/services/audit_writer.py, foms/web/admin/audit.py |  | foms/areas/records/queries/logs.py | 누르기 records_changes, 누르기 records_logs |
| security_logs.timestamp | foms/services/audit_writer.py, foms/web/admin/audit.py |  | foms/areas/records/queries/logs.py | 누르기 records_changes, 누르기 records_logs |
| system_settings.setting_key | foms/services/backup_status.py |  | foms/services/backup_status.py, foms/services/common/menu_choice.py 등 3곳 | 답 operations_read, 답 company_admin_read |
| system_settings.setting_value | foms/services/backup_status.py |  | foms/services/backup_status.py, foms/services/common/menu_choice.py | 답 company_admin_read, 누르기 company_admin_list-pc |
| system_settings.description | foms/services/backup_status.py |  | foms/services/backup_status.py, foms/services/common/menu_choice.py | 누르기 company_admin_tools-pc, 누르기 company_admin_tools-phone |
| order_events.order_id | foms/services/orders/admin_override.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| order_events.event_type | foms/services/orders/admin_override.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| order_events.payload | foms/services/orders/admin_override.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| order_events.created_by_user_id | foms/services/orders/admin_override.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| orders.id | foms/services/orders/erp_flat_audit.py, foms/web/admin/audit.py |  | foms/areas/records/queries/logs.py | 누르기 records_changes, 누르기 records_logs |
| orders.phone | foms/services/orders/erp_flat_audit.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| orders.is_erp_order | foms/services/orders/erp_flat_audit.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_requests.id | foms/services/security/ops_approval.py, foms/services/user_deletion.py, foms/web/admin/ops_approvals.py |  | foms/areas/operations/queries/approvals.py | 답 operations_read, 답 operations_write |
| ops_approval_requests.operation_type | foms/services/security/ops_approval.py, foms/web/admin/ops_approvals.py |  | foms/areas/operations/routes/approvals.py, foms/areas/operations/service/approvals.py | 답 operations_read, 답 operations_write |
| ops_approval_requests.scope_sha256 | foms/services/security/ops_approval.py, foms/web/admin/ops_approvals.py |  | foms/areas/operations/service/approvals.py | 답 operations_read, 답 operations_write |
| ops_approval_requests.artifact_sha256 | foms/services/security/ops_approval.py, foms/services/security/ops_approval_consume.py, foms/web/admin/ops_approvals.py |  | foms/areas/operations/service/approvals.py | 답 operations_read, 답 operations_write |
| ops_approval_requests.expected_version | foms/services/security/ops_approval.py, foms/services/security/ops_approval_consume.py, foms/web/admin/ops_approvals.py |  | foms/areas/operations/service/approvals.py | 답 operations_read, 답 operations_write |
| ops_approval_requests.expected_generation | foms/services/security/ops_approval.py, foms/services/security/ops_approval_consume.py, foms/web/admin/ops_approvals.py |  | foms/areas/operations/service/approvals.py | 답 operations_read, 답 operations_write |
| ops_approval_requests.nonce_hash | foms/services/security/ops_approval.py, foms/services/security/ops_approval_consume.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_requests.expires_at | foms/services/security/ops_approval.py, foms/web/admin/ops_approvals.py |  | foms/areas/operations/service/approvals.py | 답 operations_read, 답 operations_write |
| ops_approval_requests.state | foms/services/security/ops_approval.py, foms/web/admin/ops_approvals.py |  | foms/areas/operations/service/approvals.py | 답 operations_read, 답 operations_write |
| ops_approval_requests.approved_by_user_id | foms/services/security/ops_approval.py, foms/services/security/ops_approval_consume.py |  | foms/services/security/ops_approval.py | 답 operations_write, 누르기 operations_all |
| ops_approval_requests.approved_principal_version | foms/services/security/ops_approval.py |  | foms/services/security/ops_approval.py | 답 operations_write, 누르기 operations_all |
| ops_approval_requests.approved_at | foms/services/security/ops_approval.py, foms/web/admin/ops_approvals.py |  | foms/areas/operations/service/approvals.py | 답 operations_read, 답 operations_write |
| ops_approval_requests.reservation_id | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_requests.reserved_at | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_requests.reservation_expires_at | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_requests.consumed_at | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_requests.result_sha256 | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_requests.row_version | foms/services/security/ops_approval.py |  | foms/services/security/ops_approval.py | 답 operations_write, 누르기 operations_all |
| ops_approval_target_audits.id | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_target_audits.approval_id | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_target_audits.reservation_id | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_target_audits.operation_scope_sha256 | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_target_audits.operation_id | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_target_audits.result_sha256 | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| ops_approval_target_audits.committed_at | foms/services/security/ops_approval.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| security_principal_versions.user_id | foms/services/security/ops_approval.py, foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| security_principal_versions.version | foms/services/security/ops_approval.py |  | foms/services/security/ops_approval.py | 답 operations_write, 누르기 operations_all |
| users.last_login | foms/services/user_activity.py |  | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| access_logs.id | foms/services/user_deletion.py, foms/web/admin/audit.py |  | foms/areas/records/queries/logs.py | 누르기 records_changes, 누르기 records_logs |
| address_learning_requests.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| auth_rate_key_state.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| channel_create_flag.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| channel_inbound_key_state.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| channel_manager_links.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| channel_manager_links.user_id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| channel_manager_links.is_active | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| installation_workers.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| installation_workers.is_active | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| installation_workers.user_id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| notifications.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| notification_events.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| notification_events.user_state_id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 시험 tests/postgres/test_user_deletion_fk.py |
| notification_push_subscriptions.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| notification_push_subscriptions.user_id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| notification_user_states.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| notification_user_states.user_id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| order_assignments.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| order_assignments.user_id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| order_attachments.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| order_attachments.user_id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| order_estimates.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| order_events.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| order_installation_assignments.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| order_mutation_receipts.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| order_tasks.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| security_signing_state.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| system_setting_receipts.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| upload_drafts.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| wdc_link_runtime_state.id | foms/services/user_deletion.py |  | foms/areas/company_admin/service/user_removal.py | 누르기 company_admin_list-pc, 누르기 company_admin_list-phone |
| orders.customer_name | foms/web/admin/audit.py |  | foms/areas/records/queries/logs.py | 누르기 records_changes, 누르기 records_logs |
| order_field_changes.id | foms/web/admin/audit.py |  | foms/areas/records/queries/changes.py | 누르기 records_changes, 누르기 records_logs |
| order_field_changes.change_set_id | foms/web/admin/audit.py |  | foms/areas/records/queries/changes.py | 누르기 records_logs, 누르기 records_new-year |
| order_field_changes.order_id | foms/web/admin/audit.py |  | foms/areas/records/queries/logs.py (order_id) | 옛 감사 화면도 이 칸은 읽지 않음 |
| order_field_changes.path_template | foms/web/admin/audit.py |  | foms/areas/records/queries/changes.py | 누르기 records_changes, 누르기 records_logs |
| order_field_changes.before_value | foms/web/admin/audit.py |  | foms/areas/records/queries/changes.py | 누르기 records_logs, 누르기 records_new-year |
| order_field_changes.after_value | foms/web/admin/audit.py |  | foms/areas/records/queries/changes.py | 누르기 records_logs, 누르기 records_new-year |
| order_drafts.id | foms/web/admin/sent_unregistered_drafts.py |  | foms/areas/company_admin/queries/drafts.py | 답 company_admin_read, 누르기 company_admin_tools-pc |
| order_drafts.user_id | foms/web/admin/sent_unregistered_drafts.py |  | foms/areas/company_admin/service/drafts.py | 답 company_admin_read, 누르기 company_admin_tools-pc |
| order_drafts.order_id | foms/web/admin/sent_unregistered_drafts.py |  | foms/areas/company_admin/queries/drafts.py | 답 company_admin_read, 누르기 company_admin_tools-pc |
| order_drafts.draft_key | foms/web/admin/sent_unregistered_drafts.py |  | foms/areas/company_admin/service/drafts.py | 누르기 company_admin_tools-pc, 누르기 company_admin_tools-phone |
| order_drafts.payload | foms/web/admin/sent_unregistered_drafts.py |  | foms/areas/company_admin/service/drafts.py | 답 company_admin_read, 누르기 company_admin_tools-pc |
| order_drafts.updated_at | foms/web/admin/sent_unregistered_drafts.py |  | foms/areas/company_admin/service/drafts.py | 답 company_admin_read, 누르기 company_admin_tools-pc |
| order_drafts.send_history | foms/web/admin/sent_unregistered_drafts.py |  | foms/areas/company_admin/service/drafts.py | 답 company_admin_read, 누르기 company_admin_tools-pc |
