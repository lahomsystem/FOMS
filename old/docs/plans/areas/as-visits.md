# 기능 목록: AS

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (21)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /erp/as/card-detail/<int:order_id> | foms/web/cs/as_dashboard.py:152 | 표 order_attachments, order_schedule_dates, orders, system_settings | foms/areas/as_board/routes/panels.py (erp_as_card_detail) | 답 as_board_read, 누르기 as_board_all |
| GET /erp/as/timeline/<int:order_id> | foms/web/cs/as_dashboard.py:193 | 표 order_attachments, order_schedule_dates, orders, system_settings | foms/areas/as_board/routes/panels.py (erp_as_timeline) | 답 as_board_read, 누르기 as_board_all |
| GET /erp/as | foms/web/cs/as_dashboard.py:234 | 표 order_attachments, order_freelancer_links, order_schedule_dates, orders, system_settings | foms/areas/as_board/routes/page.py (erp_as_dashboard) | 답 as_board_read, 누르기 as_board_all |
| POST /api/orders/<int:order_id>/cs/complete | foms/api/cs/complete.py:50 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_construction_attempts, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | 뺌: 주문 단계를 완료로 넘기는 일이라 주문 구역(20번) 몫 | 계획서 1절 · 9절 · 경계 표(as-visits-boundary.tsv) |
| POST /api/orders/<int:order_id>/as/register | foms/api/cs/as_orders.py:566 | 대기열 as_drawing_push, push_for_notification, side_effect · 바깥 channel_client.py, storage.py · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_attachments, order_construction_attempts, order_events, order_field_changes, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/as_visits/routes/register.py (api_as_register) | 누르기 as_board_all |
| GET /api/orders/<int:order_id>/as/finish-ask | foms/api/cs/as_orders.py:633 | 표 orders, users | foms/areas/as_visits/routes/register.py (api_as_finish_ask) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/as/schedule | foms/api/cs/as_orders.py:1051 | 저장 · 표 order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/visit.py (api_as_schedule) | 답 as_visits_write, 시험 tests/areas/as_visits/test_visit_same.py |
| POST /api/orders/<int:order_id>/as/start | foms/api/cs/as_orders.py:1105 | 저장 · 표 order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/visit.py (api_as_start) | 답 as_visits_write, 시험 tests/areas/as_visits/test_visit_same.py |
| POST /api/orders/<int:order_id>/as/complete | foms/api/cs/as_orders.py:1132 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/visit.py (api_as_complete) | 답 as_visits_write, 시험 tests/areas/as_visits/test_visit_same.py |
| POST /api/orders/<int:order_id>/as/reopen | foms/api/cs/as_orders.py:1159 | 저장 · 표 order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/visit.py (api_as_reopen) | 답 as_visits_write, 시험 tests/areas/as_visits/test_visit_same.py |
| POST /api/orders/<int:order_id>/as/cancel | foms/api/cs/as_orders.py:1187 | 저장 · 표 order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/visit.py (api_as_cancel) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/as/billing | foms/api/cs/as_orders.py:1294 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/billing.py (api_as_billing) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/as/upload-anchor | foms/api/cs/as_orders.py:1354 | 저장 · 표 order_attachments, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/log.py (api_as_upload_anchor) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/as/log | foms/api/cs/as_orders.py:1398 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/log.py (api_as_log_append) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/as/verdict | foms/api/cs/as_orders.py:1443 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/log.py (api_as_verdict) | 누르기 as_board_all |
| PATCH /api/orders/<int:order_id>/as/log/<log_id> | foms/api/cs/as_orders.py:1514 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/log.py (api_as_log_patch) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/as/log/<log_id>/delete | foms/api/cs/as_orders.py:1574 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/log.py (api_as_log_delete) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/as/schedule-link | foms/api/cs/as_orders.py:1947 | 저장 · 표 installation_workers, order_events, order_field_changes, order_installation_assignments, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/schedule_link.py (api_as_schedule_link) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/sales-delivery | foms/api/cs/as_orders.py:2301 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/as_visits/routes/sales_delivery.py (api_as_sales_delivery) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/as/fault | foms/api/cs/as_fault_routes.py:75 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs | foms/areas/as_visits/routes/fault.py (api_as_fault) | 누르기 as_board_all |
| POST /api/orders/<int:order_id>/as/close-no-visit | foms/api/cs/as_close_no_visit_route.py:39 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_visits/routes/close_no_visit.py (api_as_close_no_visit) | 누르기 as_board_all |

## 뒤에서 도는 일 (4)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/orders/as_schedule_link.py | 뺌: 여럿이 쓰는 뒤에서 도는 일이라 옛 자리 그대로 쓴다 | 계획서 7절(워커 · 밤 작업에 AS 코드 없음) |
| auto_advance_production.main | tools/cron/auto_advance_production.py:157 | 닿는 파일 foms/services/orders/as_axis_read.py | 뺌: 여럿이 쓰는 뒤에서 도는 일이라 옛 자리 그대로 쓴다 | 계획서 7절(워커 · 밤 작업에 AS 코드 없음) |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/orders/as_schedule_link.py | 뺌: 여럿이 쓰는 뒤에서 도는 일이라 옛 자리 그대로 쓴다 | 계획서 7절(워커 · 밤 작업에 AS 코드 없음) |
| push_sender.send_push_for_notification | foms/services/notifications/push_sender.py:770 | 닿는 파일 foms/services/orders/as_schedule_link.py | 뺌: 여럿이 쓰는 뒤에서 도는 일이라 옛 자리 그대로 쓴다 | 계획서 7절(워커 · 밤 작업에 AS 코드 없음) |

## 빌려 쓰는 곳 (340)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/channel/channel_integration.py → as_log.decorate_entry | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → cs_complete_service.apply_cs_complete_side_effects | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/undo.py → as_orders._audit_as | foms/api/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/undo.py → as_orders._invalidate_shipment_asrec_caches | foms/api/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders.POLICY_AS_LOG_PATCH | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders._as_error_response | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders._audit_as | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders._clean_as_log_text | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders._idempotency_key | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders._invalidate_shipment_asrec_caches | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders._load_active_order | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders._request_hash | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders._run_sd_mutation | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders._scope_hash | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_orders.erp_orders_as_bp | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_cycle_service.AS_IN_PROGRESS | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_cycle_service.AS_RECEIVED | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_cycle_service.complete_as_cycle | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_cycle_service.current_cycle | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_cycle_service.reopen_as_cycle | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_log.append_completion_log | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → as_log.append_system_log | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders.POLICY_AS_VERDICT | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders._as_error_response | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders._audit_as | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders._guard_as_log_raw_size | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders._idempotency_key | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders._invalidate_shipment_asrec_caches | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders._load_active_order | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders._request_hash | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders._run_sd_mutation | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders._scope_hash | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders.erp_orders_as_bp | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_orders.get_user_by_id | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_content_safety.sanitize_as_content_html | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_cycle_service.AS_COMPLETED | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_cycle_service.AS_IN_PROGRESS | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_cycle_service.AS_RECEIVED | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_cycle_service.POLICY_AS_COMPLETE | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_cycle_service.complete_as_cycle | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_cycle_service.current_cycle | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_cycle_service.cycle_status | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_log.AS_LOG_TEXT_MAX | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_log.AS_VERDICT_LABELS | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_log.AS_VERDICT_RESOLVED | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_log.AS_VERDICT_UNRESOLVED | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_log.append_completion_log | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_log.append_verdict_log | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_log.current_as_round | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → as_log.sync_as_pending_with_verdict | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → as_content_safety.combined_as_content_text | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → cs.completion_as_visits | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → cs.completion_feed | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → cs.completion_work_days | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → as_orders._invalidate_shipment_asrec_caches | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → as_orders.register_as_from_payload | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → as_content_safety.as_content_html_to_text | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → as_cycle_service.current_cycle | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → as_log.append_client_log | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_action_runners.py → as_orders.register_as_from_payload | foms/api/erp_action_runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → as_map.AS_MAP_DEFAULT_TITLE | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → as_map.as_generate_map_response | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → as_map.as_map_data_response | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → as_assignees.note_assign_on_change | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → as_cycle_view.as_cycle_detail_payload | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/common.py → as_orders.ensure_as_upload_anchor_on_order | foms/api/files/common.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → as_round_images.as_round_images | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → as_upload_anchor.lock_as_upload_anchor | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → as_upload_anchor.mark_reception_photos | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_drift.py → audit_as_axis_drift.audit_session | foms/api/ops_drift.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_orders._as_error_response | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_orders._idempotency_key | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_orders._invalidate_shipment_asrec_caches | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_orders._request_hash | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_orders._scope_hash | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_content_safety.load_order_structured_data_for_update | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_assignees.note_assign_on_change | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_availability.as_availability_label | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_availability.normalize_as_availability | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_cycle_service.AS_IN_PROGRESS | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_cycle_service.AS_RECEIVED | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_cycle_service.clear_as_completed_date | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_cycle_service.complete_as_cycle | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_cycle_service.current_cycle | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_cycle_service.cycle_status | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_cycle_service.reopen_as_cycle | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_log.append_system_log | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → cs_complete_service.complete_order_as_cs | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → as_cycle_service.ASCycleError | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → as_cycle_service.AS_COMPLETED | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → as_cycle_service.AS_IN_PROGRESS | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → as_cycle_service.AS_RECEIVED | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → as_cycle_service.complete_as_cycle | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → as_cycle_service.register_as_cycle | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → as_cycle_service.reopen_as_cycle | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → as_cycle_service.start_as_cycle | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → cs_complete_service.complete_order_as_cs | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → cs_complete_service.complete_order_as_cs | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → as_orders.register_as_from_payload | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → cs_complete_service.complete_order_as_cs | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → cs_complete_service.cs_complete_replay | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → cs_complete_service.cs_gate_code | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → as_cycle_service.ASCycleError | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → as_log.build_as_timeline_view | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → as_content_safety.as_content_html_to_text | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → as_content_safety.combined_as_content_text | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → as_assignees.cycle_assignee_names | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → as_assignees.last_assigned_names | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → as_cycle_status.AS_COMPLETED | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → as_cycle_status.cycle_status | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → as_no_visit_policy.NO_VISIT_KEY | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → as_schedule_link.read_as_visit_date | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → as_content_safety.combined_as_content_text | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → as_axis_read.AS_OPEN_VALUES | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → as_axis_read.AS_VALUES | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/days.py → as_late_day.is_as_day_after_construction | foms/areas/my_tasks/service/days.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/row_text.py → as_content_text.as_reception_text | foms/areas/my_tasks/service/row_text.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/summary.py → as_dashboard_display.as_billing_badge_kind | foms/areas/settlement/service/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → cs.erp_orders_as_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → cs.erp_orders_completion_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → cs.erp_orders_cs_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → cs.settlement_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → cs.settlement_channel_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → cs.erp_as_page_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → cs.erp_completion_page_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → cs.erp_settlement_page_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_message_display.py → as_availability.AS_AVAILABILITY_DAY_LABELS | foms/services/audit_message_display.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_message_display.py → as_availability.AS_AVAILABILITY_TIME_LABELS | foms/services/audit_message_display.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_attachments.py → as_log.current_as_round | foms/services/channel_as_attachments.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_message.py → as_content_safety.as_content_html_to_text | foms/services/channel_as_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_message.py → as_log.current_as_round | foms/services/channel_as_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_message.py → as_log.current_reception_entry | foms/services/channel_as_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_message.py → as_log.decorate_entry | foms/services/channel_as_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_push_cycle.py → as_cycle_service.current_cycle | foms/services/channel_as_push_cycle.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_push_cycle.py → as_cycle_view.current_cycle_ordinal | foms/services/channel_as_push_cycle.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_push_cycle.py → as_cycle_view.cycle_ordinal | foms/services/channel_as_push_cycle.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_push_cycle.py → as_cycle_view.is_history_unknown | foms/services/channel_as_push_cycle.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_dashboard_display._normalize_construction_worker_names | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_dashboard_helpers._as_visit_date_expr | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_dashboard_helpers._erp_as_completed_condition | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_dashboard_helpers._erp_as_incomplete_condition | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_dashboard_helpers._json_text_expr | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_dashboard_helpers._sales_delivery_expr | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_dashboard_helpers._sales_delivery_true_filter | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_dashboard_helpers.erp_as_scope_condition | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_cycle_service.AS_IN_PROGRESS | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_cycle_service.AS_RECEIVED | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_cycle_service.cycle_status | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_log.AS_VERDICT_RESOLVED | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_log.AS_VERDICT_UNRESOLVED | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_log.current_as_cycle_id | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_log.current_as_round | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_round_visit.as_visit_date | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_round_visit.current_cycle | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → as_round_visit.round_visit_date | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → as_content_safety.sanitize_as_content_html | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → as_dashboard_display.build_schedule_link_drift | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → as_assignees.build_history_line | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → as_availability.as_availability_label | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → as_log.AS_VERDICT_LABELS | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → as_log.current_as_cycle_id | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → as_log.current_as_round | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → as_log.decorate_entry | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_tab_access.py → as_dashboard_helpers._erp_as_incomplete_condition | foms/services/construction/as_tab_access.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_tab_access.py → as_dashboard_helpers._json_text_expr | foms/services/construction/as_tab_access.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_tab_access.py → as_dashboard_helpers.erp_as_scope_condition | foms/services/construction/as_tab_access.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → as_content_safety.as_content_html_to_text | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → as_cycle_service.AS_COMPLETED | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → as_cycle_service.current_cycle | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → as_cycle_service.cycle_status | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → as_log.current_reception_entry | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/done_photos.py → as_cycle_service.current_cycle | foms/services/construction/done_photos.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → as_cycle_service.AS_COMPLETED | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → as_cycle_service.current_cycle | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → as_cycle_service.cycle_status | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → as_late_day.is_as_day_after_construction | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → as_late_day.split_late_as_days | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → as_cancel_policy.user_may_cancel_as | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → as_cycle_cancel.cancel_as_cycle | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → as_cycle_cancel.open_drawing_round_blocks | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → as_cycle_service.AS_RECEIVED | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → as_cycle_service.current_cycle | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → as_cycle_service.cycle_status | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → order_as_owner_view.as_worker_kept_stages | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → order_as_owner_view.order_as_owner_view | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → as_content_safety.as_content_html_to_text | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → as_content_safety.combined_as_content_text | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → cs.completion_feed | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → as_assignees.cycle_assignee_names | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → as_assignees.last_assigned_names | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → as_cycle_status.AS_COMPLETED | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → as_cycle_status.cycle_status | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → as_no_visit_policy.NO_VISIT_KEY | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → as_schedule_link.read_as_visit_date | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_remake_days.py → cs.completion_as_visits | foms/services/cs/completion_remake_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → cs.completion_as_visits | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → cs.completion_feed | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer_as.py → as_round_visit.round_visit_date | foms/services/drawing/request_drawer_as.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → as_content_safety.as_content_html_to_text | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → as_cycle_service.current_cycle | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → as_log.current_reception_entry | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → as_schedule_link.read_as_visit_date | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → as_content_safety.sanitize_as_content_html | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → as_cycle_service.current_cycle | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → as_cycle_service.ASCycleError | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → as_cycle_service.schedule_as_cycle | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → as_log.append_system_log | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → as_round_images.add_as_rounds | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → as_round_images.as_round_images | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → as_cancel_policy.as_cancel_allowed | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → as_no_visit_policy.as_close_no_visit_allowed | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → as_no_visit_policy.as_no_visit_closed | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/as_cases.py → as_content_safety.as_content_html_to_text | foms/services/installer_pay/as_cases.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/as_cases.py → as_cycle_view.cycle_symptom_text | foms/services/installer_pay/as_cases.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/as_cases.py → as_fault.is_fault | foms/services/installer_pay/as_cases.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_content_safety.as_content_html_to_text | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_dashboard_display._as_visit_dday | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_dashboard_display.as_billing_badge_kind | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_dashboard_display.as_billing_state_text | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_dashboard_helpers._as_availability_days_expr | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_dashboard_helpers._as_availability_time_expr | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_dashboard_helpers.erp_as_scope_condition | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_dashboard_read_model.build_as_incomplete_bucket_conditions | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_dashboard_read_model.build_as_tab_query_conditions | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_availability.as_availability_label | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_availability.get_as_availability | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_log.build_as_timeline_view | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → as_schedule_link.read_as_visit_date | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_notice_text.py → as_schedule_link.read_as_visit_date | foms/services/notifications/installer_notice_text.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → as_dashboard_display.build_schedule_link_drift | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_drawing.py → as_cycle_service.AS_COMPLETED | foms/services/orders/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_drawing.py → as_cycle_service.AS_NONE | foms/services/orders/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_drawing.py → as_cycle_service.current_cycle | foms/services/orders/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_drawing.py → as_cycle_service.cycle_status | foms/services/orders/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_drawing_views.py → as_cycle_service.current_cycle | foms/services/orders/as_drawing_views.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_installer_done.py → as_cycle_service.AS_COMPLETED | foms/services/orders/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_installer_done.py → as_cycle_service.current_cycle | foms/services/orders/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_installer_done.py → as_cycle_service.cycle_status | foms/services/orders/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_open_label.py → as_cycle_service.AS_COMPLETED | foms/services/orders/as_open_label.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_open_label.py → as_cycle_service.AS_IN_PROGRESS | foms/services/orders/as_open_label.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_open_label.py → as_cycle_service.AS_RECEIVED | foms/services/orders/as_open_label.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_open_label.py → as_cycle_service.current_cycle | foms/services/orders/as_open_label.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_open_label.py → as_cycle_service.cycle_status | foms/services/orders/as_open_label.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → cs_complete_service.apply_cs_complete_side_effects | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → cs_complete_service.request_hash | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → cs_complete_service.scope_hash | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/logistics_overlay.py → cs_complete_service.close_logistics_on_complete | foms/services/orders/logistics_overlay.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/sales_delivery_map.py → as_content_safety.as_content_html_to_text | foms/services/orders/sales_delivery_map.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/sales_delivery_map.py → as_dashboard_helpers._erp_as_incomplete_condition | foms/services/orders/sales_delivery_map.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/sales_delivery_map.py → as_dashboard_helpers._has_text_value | foms/services/orders/sales_delivery_map.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/sales_delivery_map.py → as_dashboard_helpers._json_text_expr | foms/services/orders/sales_delivery_map.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/sales_delivery_map.py → as_dashboard_read_model.build_as_tab_query_conditions | foms/services/orders/sales_delivery_map.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → as_axis_read.open_as_status_text | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/state_axes.py → as_axis_read.AS_VALUES | foms/services/orders/state_axes.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/state_axes.py → as_axis_read.current_cycle_status | foms/services/orders/state_axes.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/state_axes.py → as_axis_read.open_as_status_text | foms/services/orders/state_axes.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/state_axes.py → as_axis_read.read_as_status | foms/services/orders/state_axes.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/structured_put_guards.py → as_schedule_link.LINK_PATH | foms/services/orders/structured_put_guards.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/structured_put_guards.py → as_schedule_link.read_link | foms/services/orders/structured_put_guards.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → as_content_safety.as_content_html_to_text | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → as_cycle_service.AS_COMPLETED | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → as_cycle_service.AS_IN_PROGRESS | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → as_cycle_service.AS_RECEIVED | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → as_cycle_service.cycle_status | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → as_cycle_view.cycle_ordinal | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → as_log.AS_VERDICT_LABELS | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → as_content_safety.as_content_html_to_text | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → as_cycle_service.AS_IN_PROGRESS | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → as_cycle_service.AS_RECEIVED | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → as_cycle_service.current_cycle | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → as_cycle_service.cycle_status | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → as_cycle_view.current_cycle_ordinal | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → as_cycle_view.last_closed_cycle_summary | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → as_cycle_view.with_cycle_detail_extras | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → as_log.current_reception_entry | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/completion.py → as_cycle_service.AS_IN_PROGRESS | foms/services/partners/completion.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/completion.py → as_cycle_service.AS_RECEIVED | foms/services/partners/completion.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/completion.py → as_cycle_service.project_current_as_cycle | foms/services/partners/completion.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → as_axis_read.AS_OPEN_VALUES | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → as_axis_read.LEGACY_AS_STATUS_TO_AXIS | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → as_axis_read.open_as_status_text | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_production_done.py → as_log.append_production_log | foms/services/production/as_production_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_production_done.py → as_log.current_as_cycle_id | foms/services/production/as_production_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_production_done.py → as_log.current_as_round | foms/services/production/as_production_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_row.py → as_content_text.as_reception_text | foms/services/production/as_row.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_row.py → as_content_text.without_money | foms/services/production/as_row.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_sheet.py → as_content_text.as_factory_text | foms/services/production/as_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → as_content_text.as_factory_text | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → as_content_text.without_money | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → as_dashboard_display.as_billing_badge_kind | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_note.py → as_content_safety.as_content_html_to_text | foms/services/shipment/as_note.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_note.py → as_cycle_service.LEGACY_BRIDGE_ORIGIN | foms/services/shipment/as_note.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_note.py → as_cycle_service.current_cycle | foms/services/shipment/as_note.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_cycle_service.AS_COMPLETED | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_cycle_service.current_cycle | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_cycle_service.project_current_as_cycle | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_cycle_service.schedule_as_cycle | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_cycle_service.unschedule_as_cycle | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_log.append_system_log | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_schedule_link.SOURCE_SHIPMENT | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_schedule_link.clear_link | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_schedule_link.read_as_visit_date | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → as_schedule_link.read_link | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_commit.py → as_log.append_system_log | foms/services/shipment/as_recommendation_commit.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_commit.py → as_schedule_link.SOURCE_SHIPMENT | foms/services/shipment/as_recommendation_commit.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_commit.py → as_schedule_link.clear_link | foms/services/shipment/as_recommendation_commit.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_commit.py → as_schedule_link.read_link | foms/services/shipment/as_recommendation_commit.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_parts.py → as_log.append_system_log | foms/services/shipment/as_recommendation_parts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_parts.py → as_schedule_link.SOURCE_SHIPMENT | foms/services/shipment/as_recommendation_parts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_parts.py → as_schedule_link.write_link | foms/services/shipment/as_recommendation_parts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_sync.py → as_log.append_system_log | foms/services/shipment/as_recommendation_sync.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_sync.py → as_schedule_link.SOURCE_SHIPMENT | foms/services/shipment/as_recommendation_sync.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_sync.py → as_schedule_link.read_link | foms/services/shipment/as_recommendation_sync.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/writer.py → as_assignees.note_assign_on_change | foms/services/shipment/writer.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/writer.py → as_cycle_service.current_cycle | foms/services/shipment/writer.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_as_recommendation_cache.py → as_content_safety.combined_as_content_text | foms/services/shipment_as_recommendation_cache.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_as_recommendation_cache.py → as_content_safety.sanitize_as_content_html | foms/services/shipment_as_recommendation_cache.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_as_recommendation_cache.py → as_schedule_link.SOURCE_SHIPMENT | foms/services/shipment_as_recommendation_cache.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_as_recommendation_cache.py → as_schedule_link.read_link | foms/services/shipment_as_recommendation_cache.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → as_content_safety.as_content_html_to_text | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → as_content_text.current_as_content_text | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → as_log.latest_client_log_text | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → as_schedule_link.SOURCE_SHIPMENT | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → as_schedule_link.read_link | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_read_model.py → as_late_day.split_late_as_days | foms/services/shipment_read_model.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → as_dashboard_helpers.erp_as_scope_condition | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → as_dashboard.erp_as_page_bp | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → cs.completion_feed | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → as_schedule_link.read_as_visit_date | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → as_dashboard_display.build_schedule_link_drift | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → as_cycle_view.as_cycle_detail_payload | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_as_axis_drift.py → audit_as_axis_drift.AS_LEGACY_STATUSES | tools/ops/audit_as_axis_drift.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_as_axis_drift.py → audit_as_axis_drift.SAMPLE_LIMIT | tools/ops/audit_as_axis_drift.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_as_axis_drift.py → audit_as_axis_drift.audit_session | tools/ops/audit_as_axis_drift.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_schedule_links.py → as_schedule_link.SOURCE_SHIPMENT | tools/ops/backfill_as_schedule_links.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_schedule_links.py → as_schedule_link.read_link | tools/ops/backfill_as_schedule_links.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_schedule_links.py → as_schedule_link.write_link | tools/ops/backfill_as_schedule_links.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_completed_logistics.py → cs_complete_service.close_logistics_on_complete | tools/ops/close_completed_logistics.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (50)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/services/common/template_warm.py → templates/cs/partials/as_card_macros.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/cs/partials/as_dashboard_body.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/cs/partials/as_mobile_controls.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/cs/partials/as_mobile_order_card.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/cs/partials/tablet_as_compare_body.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs_draft_wam.py → static/css/contexts/cs/cs-wam.css | foms/web/cs_draft_wam.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/common/foms-schedule-map.js → static/js/cs/as-dashboard.js | static/js/common/foms-schedule-map.js | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/construction/dashboard.js → static/js/foms/as-photo-input.js | static/js/construction/dashboard.js | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/completion/page.html → templates/cs/layout.html | templates/completion/page.html | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → static/css/components/foms-as-finish-ask.css | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → static/js/cs/as-finish-ask.js | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/scripts.html → static/js/foms/as-photo-input.js | templates/construction/partials/scripts.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/as_installer.html → templates/cs/layout.html | templates/cs/as_installer.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/completion_dashboard.html → templates/cs/layout.html | templates/cs/completion_dashboard.html | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_installer_body.html → static/js/foms/as-photo-input.js | templates/cs/partials/as_installer_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_option_fill.html → templates/cs/layout.html | templates/cs/partner_option_fill.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_statement_edit.html → templates/cs/layout.html | templates/cs/partner_statement_edit.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_statements.html → templates/cs/layout.html | templates/cs/partner_statements.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_width_presets.html → templates/cs/layout.html | templates/cs/partner_width_presets.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/settlement_dashboard.html → templates/cs/layout.html | templates/cs/settlement_dashboard.html | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/map_view.html → static/css/components/foms-as-round-chart.css | templates/measurement/map_view.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/map_view.html → static/css/components/foms-as-timeline.css | templates/measurement/map_view.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/dashboard.html → static/css/components/foms-v2-cs-hero.css | templates/orders/dashboard.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/css/components/foms-v2-cs-hero.css | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/edit_order_body.html → templates/orders/partials/as_drift_banner.html | templates/orders/partials/edit_order_body.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → templates/cs/partials/as_push_confirm_modal.html | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/components/foms-as-attachment-order.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/components/foms-as-close-no-visit.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/components/foms-as-cycle-badge.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/components/foms-as-finish-ask.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/components/foms-as-round-images.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/cs/as-attachment-order.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/cs/as-finish-ask.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/cs/as-push-confirm.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/as-receive-draft.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-as-cancel.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-as-close-no-visit.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-order-as-rounds.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_detail_mobile_v2.html → static/css/components/foms-as-round-images.css | templates/orders/partials/order_detail_mobile_v2.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_detail_mobile_v2.html → templates/orders/partials/as_drift_banner.html | templates/orders/partials/order_detail_mobile_v2.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-as-camera.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/foundation/foms-tablet-as-compare.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/as-kind-toggle.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/partials/as_receive_modal.html → static/css/components/foms-as-attachment-order.css | templates/partner/partials/as_receive_modal.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/partials/as_receive_modal.html → static/js/cs/as-attachment-order.js | templates/partner/partials/as_receive_modal.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/settlement/page.html → templates/cs/layout.html | templates/settlement/page.html | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/dashboard.html → static/css/components/foms-as-timeline.css | templates/shipment/dashboard.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/asrec_timeline_partial.html → templates/cs/partials/as_card_macros.html | templates/shipment/partials/asrec_timeline_partial.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_fragment.html → static/css/components/foms-as-timeline.css | templates/shipment/partials/dashboard_fragment.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/tablet_sheet.html → static/css/components/foms-as-round-chart.css | templates/shipment/partials/tablet_sheet.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 화면 요소 (269)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-attachment-order.js <button> data-dir=-1 ▲ | static/js/cs/as-attachment-order.js:73 | type=button | frontend/as_board/attachment-order.ts, frontend/as_board/push-files.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-attachment-order.js <button> data-dir=1 ▼ | static/js/cs/as-attachment-order.js:74 | type=button | frontend/as_board/attachment-order.ts, frontend/as_board/push-files.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-attachment-order.js <button> aria-label=삭제 삭제 | static/js/cs/as-attachment-order.js:75 | type=button | frontend/as_board/attachment-order.ts, frontend/as_board/attachments.ts 등 10곳 | 누르기 as_board_all |
| as-dashboard-columns.js <input> class= (Chrome 고유 최소 폭 + 달력 아이콘), * customer 는 | static/js/cs/as-dashboard-columns.js:28 | type=date | 뺌: 주석이라 요소가 아님 | 옛 파일의 그 줄을 읽어 확인 |
| as-dashboard.js <input> data-order-id= + escapeAsConstructionWorkerHtml(orderId) + ' + ' | static/js/cs/as-dashboard.js:236 | type=text | frontend/as_board/installers.ts, frontend/as_board/marks.ts 등 11곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> class=btn btn-sm btn-outline-secondary as-btn-load-saved-worker 저장된 값 불러오기 | static/js/cs/as-dashboard.js:244 | type=button | frontend/as_board/installers.ts, templates/as_visits/macros_cells.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> class=btn btn-sm btn-outline-danger as-btn-remove-construction-worker &times; | static/js/cs/as-dashboard.js:245 | type=button | frontend/as_board/installers.ts, templates/as_visits/macros_cells.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> data-seg=${name} ${label} | static/js/cs/as-dashboard.js:597 | type=button | frontend/as_board/availability.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <input> class=erp-pro-input erp-as-avail-pop__note | static/js/cs/as-dashboard.js:642 | type=text | frontend/as_board/availability.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> data-act=clear 초기화 | static/js/cs/as-dashboard.js:645 | type=button | frontend/as_board/availability.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> data-act=save 저장 | static/js/cs/as-dashboard.js:646 | type=button | frontend/as_board/availability.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> class=btn btn-sm btn-link p-0 align-baseline as-card-lazy-retry 재시도 | static/js/cs/as-dashboard.js:1199 | type=button | frontend/as_board/card-lazy.ts | 시험 tests/frontend/as_board/lists.test.ts |
| as-dashboard.js <select> aria-label=비용 판정 ' + ' | static/js/cs/as-dashboard.js:1720 |  | frontend/as_board/billing.ts, templates/as_board/round_chart.html 등 3곳 | 누르기 as_board_all |
| as-dashboard.js <input> aria-label=유상 금액 ' + ' | static/js/cs/as-dashboard.js:1723 | type=number | frontend/as_board/billing.ts | 누르기 as_board_all |
| as-dashboard.js <input> aria-label=판정 사유 ' + ' | static/js/cs/as-dashboard.js:1724 | type=text | frontend/as_board/billing.ts | 누르기 as_board_all |
| as-dashboard.js <button> class=btn btn-sm btn-primary as-timeline__submit 저장 | static/js/cs/as-dashboard.js:1725, static/js/cs/as-dashboard.js:1752 | type=submit | frontend/as_board/billing.ts, frontend/as_board/log-edit.ts 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> class=btn btn-sm btn-link as-billing-cancel 취소 | static/js/cs/as-dashboard.js:1726 | type=button | frontend/as_board/billing.ts | 누르기 as_board_all |
| as-dashboard.js <textarea> aria-label=기록 내용 수정 기록 내용 수정 | static/js/cs/as-dashboard.js:1751 |  | frontend/as_board/log-edit.ts | 화면 as_board_screens_pc, 누르기 as_board_all |
| as-dashboard.js <button> class=btn btn-sm btn-link as-tl-item__edit-cancel 취소 | static/js/cs/as-dashboard.js:1753 | type=button | frontend/as_board/log-edit.ts | 화면 as_board_screens_pc, 누르기 as_board_all |
| as-dashboard.js <button> data-as-kind 사진 | static/js/cs/as-dashboard.js:2015 | type=button | frontend/as_board/row-stage.ts, templates/as_board/modals.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> data-as-kind=drawing 도면 | static/js/cs/as-dashboard.js:2015 | type=button | frontend/as_board/row-stage.ts, templates/as_board/modals.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> class=btn btn-sm btn-outline-secondary as-rchart-row__stage-pick ' + ' | static/js/cs/as-dashboard.js:2017 | type=button | frontend/as_board/row-stage.ts | 시험 tests/frontend/as_board/chart-photos.test.ts |
| as-dashboard.js <button> class=btn btn-sm btn-primary as-rchart-row__stage-send 올리기 | static/js/cs/as-dashboard.js:2020 | type=button | frontend/as_board/row-stage.ts | 시험 tests/frontend/as_board/chart-photos.test.ts |
| as-dashboard.js <button> class=btn btn-sm btn-link as-rchart-row__stage-cancel 취소 | static/js/cs/as-dashboard.js:2021 | type=button | frontend/as_board/row-stage.ts | 시험 tests/frontend/as_board/chart-photos.test.ts |
| as-dashboard.js <button> data-lat=${itemLat} | static/js/cs/as-dashboard.js:2538 | type=button | frontend/as_board/search-results.ts, templates/as_board/pc_table.html 등 6곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> data-ref-order-id=${esc(item.id)} | static/js/cs/as-dashboard.js:2549 | type=button | frontend/as_board/sales-delivery-list.ts, frontend/as_board/search-results.ts | 화면 as_board_screens_pc, 누르기 as_board_all |
| as-dashboard.js <a> href=/edit/... 라 stopPropagation+preventDefault가 첫 줄이어야 | static/js/cs/as-dashboard.js:2729 |  | 뺌: 주석이라 요소가 아님 | 옛 파일의 그 줄을 읽어 확인 |
| as-dashboard.js <button> class=btn btn-sm ' + activeCls + ' + ' | static/js/cs/as-dashboard.js:2871 | type=button onclick=window.selectAttachmentCategoryAs && window.selectAttachmentCategoryAs(\'' + key + '\') | frontend/as_board/attachments.ts, frontend/as_board/billing.ts 등 14곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <img> class=img-fluid rounded '; } else { mediaHtml = ' | static/js/cs/as-dashboard.js:2899 | onclick=window.openAttachmentFromCategoryAs && window.openAttachmentFromCategoryAs(\'' + cat + '\', ' + index + ') | frontend/as_board/attachments.ts | 화면 as_board_screens_pc, 누르기 as_board_all |
| as-dashboard.js <button> class=btn btn-outline-secondary ' + ' | static/js/cs/as-dashboard.js:2913 | type=button onclick=window.openAttachmentFromCategoryAs && window.openAttachmentFromCategoryAs(\'' + cat + '\', ' + index + ') | frontend/as_board/attachments.ts, frontend/as_board/drawing-request-window.ts 등 9곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <a> href= + escapeHtml(downloadUrl) + 다운로드 | static/js/cs/as-dashboard.js:2915 |  | frontend/as_board/attachments.ts | 시험 tests/frontend/as_board/photo-window.test.ts |
| as-dashboard.js <button> class=btn btn-outline-danger ' + ' | static/js/cs/as-dashboard.js:2917 | type=button onclick=window.deleteAttachmentFromCategoryAs && window.deleteAttachmentFromCategoryAs(\'' + cat + '\', ' + index + ', \'' + escapeHtml(attachmentId) + '\') | frontend/as_board/attachments.ts, frontend/as_board/installers.ts 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> data-as-clear-choice=reopen ', ' | static/js/cs/as-dashboard.js:3398 | type=button | frontend/as_board/clear-dialog.ts | 누르기 as_board_all |
| as-dashboard.js <button> data-as-clear-choice=new ', ' | static/js/cs/as-dashboard.js:3404 | type=button | frontend/as_board/clear-dialog.ts | 누르기 as_board_all |
| as-dashboard.js <button> data-as-clear-choice=cancel 취소 | static/js/cs/as-dashboard.js:3413, static/js/cs/as-dashboard.js:3425 | type=button | frontend/as_board/clear-dialog.ts | 누르기 as_board_all |
| as-dashboard.js <button> data-as-clear-choice=clear 확인 — 날짜만 지우기 | static/js/cs/as-dashboard.js:3426 | type=button | frontend/as_board/clear-dialog.ts | 시험 tests/frontend/as_board/dates.test.ts |
| as-dashboard.js <button> data-ref-order-id= + sdEscape(item.id) + ' + '이 일정에 태우기 | static/js/cs/as-dashboard.js:3847 | type=button | frontend/as_board/sales-delivery-list.ts, frontend/as_board/search-results.ts | 화면 as_board_screens_pc, 누르기 as_board_all |
| as-dashboard.js <button> class=as-construction-worker-menu__item | static/js/cs/as-dashboard.js:359 |  | frontend/as_board/installer-menu.ts | 누르기 as_board_all |
| as-dashboard.js <button> class=erp-as-mobile-card__action erp-as-mobile-card__action--pending erp-as-pending-btn as-pending-btn | static/js/cs/as-dashboard.js:765 |  | frontend/as_board/marks.ts, templates/as_board/phone_card.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <button> class=erp-as-pending-btn as-pending-btn 미결 | static/js/cs/as-dashboard.js:797 |  | frontend/as_board/marks.ts, templates/as_board/pc_table.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <form> data-foms-erp-no-shell | static/js/cs/as-dashboard.js:1717, static/js/cs/as-dashboard.js:1748 |  | frontend/as_board/billing.ts, frontend/as_board/log-edit.ts 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js <input> class= | static/js/cs/as-dashboard.js:2059 |  | frontend/as_board/row-stage.ts (picker.type) | 시험 tests/frontend/as_board/chart-photos.test.ts |
| as-dashboard.js <a> class=list-group-item list-group-item-action p-3 | static/js/cs/as-dashboard.js:2516 |  | frontend/as_board/search-results.ts | 누르기 as_board_all |
| as-dashboard.js <a> class=erp-as-move__go 미완료 탭에서 보러가기 ▸ | static/js/cs/as-dashboard.js:3558 |  | frontend/as_board/move-notice.ts | 누르기 as_board_all |
| as-dashboard.js <button> class=erp-as-move__x 닫기 | static/js/cs/as-dashboard.js:3562 |  | frontend/as_board/move-notice.ts | 누르기 as_board_all |
| as-finish-ask.js <dialog> class= 이고 부트스트랩 창 안(host)에 붙인다 — 밖에 붙이면 그 창이 초점 | static/js/cs/as-finish-ask.js:7 |  | 뺌: 주석이라 요소가 아님 | 옛 파일의 그 줄을 읽어 확인 |
| as-finish-ask.js <dialog> class=foms-as-finish | static/js/cs/as-finish-ask.js:38 |  | frontend/as_board/finish-ask.ts | 시험 tests/frontend/as_board/confirm-finish.test.ts, 시험 tests/frontend/as_board/reintake-sheet.test.ts |
| as-finish-ask.js <button> class=foms-as-finish__btn foms-as-finish__btn--yes 네, 시공 끝났어요 | static/js/cs/as-finish-ask.js:47 |  | frontend/as_board/finish-ask.ts | 시험 tests/frontend/as_board/confirm-finish.test.ts, 시험 tests/frontend/as_board/reintake-sheet.test.ts |
| as-finish-ask.js <button> class=foms-as-finish__btn 아니요, 아직이에요 | static/js/cs/as-finish-ask.js:48 |  | frontend/as_board/finish-ask.ts | 시험 tests/frontend/as_board/confirm-finish.test.ts, 시험 tests/frontend/as_board/reintake-sheet.test.ts |
| as-push-confirm.js <input> id ' + media + ' | static/js/cs/as-push-confirm.js:53 | type=checkbox | frontend/as_board/push-files.ts (as-push-confirm__file) | 누르기 as_board_all |
| as-push-confirm.js <button> data-dir=-1 ▲ | static/js/cs/as-push-confirm.js:58 | type=button | frontend/as_board/push-files.ts, frontend/as_board/attachment-order.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-push-confirm.js <button> data-dir=1 ▼ | static/js/cs/as-push-confirm.js:59 | type=button | frontend/as_board/push-files.ts, frontend/as_board/attachment-order.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-kind-toggle.js <select> id " 가 달린 묶음은 그 분류가 'as' 일 때만 보인다. */ (func | static/js/foms/as-kind-toggle.js:4 |  | 뺌: 주석이라 요소가 아님 | 옛 파일의 그 줄을 읽어 확인 |
| as-receive-draft.js <input> class= | static/js/orders/as-receive-draft.js:179 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-order-as-rounds.js <button> data-as-round-file=${idx} ${esc(f.name)} 크게 보기 | static/js/orders/erp-order-as-rounds.js:26 | type=button | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-order-as-rounds.js <button> data-as-round-file=${idx} ${kind} | static/js/orders/erp-order-as-rounds.js:30 | type=button | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-order-as-rounds.js <button> data-as-round-file=${idx} 보기 | static/js/orders/erp-order-as-rounds.js:43 | type=button | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-order-as-rounds.js <button> aria-label=${name} 크게 보기 ${name} 크게 보기 | static/js/orders/erp-order-as-rounds.js:55 | type=button | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-order-as-rounds.js <button> aria-label=${name} 보기 파일 | static/js/orders/erp-order-as-rounds.js:61 | type=button | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-order-as-rounds.js <button> class=foms-as-img__btn 보기 | static/js/orders/erp-order-as-rounds.js:71 | type=button onclick=erpOpenAttachmentPreview('${esc(a.id)}') | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-order-as-rounds.js <a> href=${esc(a.download_url ¦¦ '#')} aria-label=${esc(a.filename)} 다운로드 ${esc(a.filename)} 다운로드 | static/js/orders/erp-order-as-rounds.js:72 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-order-as-rounds.js <button> class=foms-as-img__btn 삭제 | static/js/orders/erp-order-as-rounds.js:73 | type=button onclick=erpDeleteAttachment('${esc(a.id)}') | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| as_card_macros.html <span> data-billing-filter={{ 'undecided' if kind == 'undecided' else 'paid' }} 유상유상?미정 | templates/cs/partials/as_card_macros.html:35 |  | templates/as_visits/macros_history.html | 화면 as_board_screens_pc, 누르기 as_board_all |
| as_card_macros.html <button> aria-label=기록 수정 기록 수정 | templates/cs/partials/as_card_macros.html:60 | type=button | templates/as_visits/macros_history.html, frontend/as_board/log-edit.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> aria-label=기록 삭제 기록 삭제 | templates/cs/partials/as_card_macros.html:65 | type=button | templates/as_visits/macros_history.html, templates/as_board/round_chart_round.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> class=btn btn-sm btn-outline-secondary as-billing-edit 판정 변경 | templates/cs/partials/as_card_macros.html:92 | type=button | templates/as_visits/macros_history.html, templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> data-sales-delivery-active={{ '1' if is_sales_delivery else '0' }} {{ '☑' if is_sales_delivery else '☐' }} | templates/cs/partials/as_card_macros.html:94 | type=button | templates/as_visits/macros_history.html, frontend/as_board/marks.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> data-type=call 부재중 | templates/cs/partials/as_card_macros.html:117 | type=button | templates/as_visits/macros_history.html, templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> data-type=memo 조치 완료 | templates/cs/partials/as_card_macros.html:118 | type=button | templates/as_visits/macros_history.html, templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> data-type=memo 재방문 필요 | templates/cs/partials/as_card_macros.html:119 | type=button | templates/as_visits/macros_history.html, templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> data-type=material 자재 필요 | templates/cs/partials/as_card_macros.html:120 | type=button | templates/as_visits/macros_history.html, templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <form> data-order-id={{ order_id }} | templates/cs/partials/as_card_macros.html:127 |  | templates/as_board/phone_card.html, templates/as_board/phone_card_plain.html 등 11곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <select> aria-label=유형 유형 | templates/cs/partials/as_card_macros.html:131 |  | templates/as_visits/macros_history.html, templates/as_board/round_chart.html | 시험 tests/areas/as_board/test_screens_same.py |
| as_card_macros.html <textarea> aria-label=기록 내용 기록 내용 | templates/cs/partials/as_card_macros.html:138 |  | templates/as_visits/macros_history.html, frontend/as_board/log-edit.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> class=btn btn-sm btn-primary as-timeline__submit 기록 추가 | templates/cs/partials/as_card_macros.html:139 | type=submit | templates/as_visits/macros_history.html, templates/as_board/round_chart.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> class=btn btn-sm btn-link as-timeline__more 이전 기록 더보기 ({{ v.stream_total - v.stream¦ | templates/cs/partials/as_card_macros.html:150 | type=button | templates/as_visits/macros_history.html | 시험 tests/areas/as_board/test_screens_same.py |
| as_card_macros.html <button> class=as-tl-cell__expand 타임라인 {{ v.count }} | templates/cs/partials/as_card_macros.html:202 | type=button | templates/as_visits/macros_history.html, frontend/as_board/timeline-cell.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> class=as-tl-cell__empty text-muted small 기록 없음 · 클릭해 첫 기록 | templates/cs/partials/as_card_macros.html:205 | type=button | templates/as_visits/macros_history.html | 시험 tests/areas/as_board/test_screens_same.py |
| as_card_macros.html <button> data-as-order-id={{ order_id }} {{ label }} | templates/cs/partials/as_card_macros.html:234 | type=button | templates/as_visits/macros_cells.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <input> data-field={{ field }} AS {{ label }}일 | templates/cs/partials/as_card_macros.html:277 | type=date | templates/as_board/phone_card_plain.html, templates/as_visits/macros_cells.html 등 5곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <a> href=#{{ anchor_prefix }}{{ chip.order_id }} 목록에서 이 AS 건으로 이동 | templates/cs/partials/as_card_macros.html:296 |  | templates/as_board/card_detail.html, templates/as_board/phone_card.html 등 34곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <input> data-field=construction_workers | templates/cs/partials/as_card_macros.html:326 | type=text | templates/as_board/phone_card_plain.html, templates/as_visits/macros_cells.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> class=btn btn-sm btn-outline-secondary as-btn-load-saved-worker 저장된 값 불러오기 | templates/cs/partials/as_card_macros.html:334 | type=button | templates/as_visits/macros_cells.html, frontend/as_board/installers.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> class=btn btn-sm btn-outline-danger as-btn-remove-construction-worker &times; | templates/cs/partials/as_card_macros.html:337 | type=button | templates/as_visits/macros_cells.html, frontend/as_board/installers.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> class=btn btn-sm btn-outline-success as-btn-add-construction-worker + | templates/cs/partials/as_card_macros.html:343 | type=button | templates/as_visits/macros_cells.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> data-address={{ r.address or '' }} 근처 실측 일정에 이 전달 건을 태웁니다 | templates/cs/partials/as_card_macros.html:377 | type=button | templates/as_board/phone_card.html, templates/as_board/phone_card_plain.html 등 6곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> aria-label=택배 전환 취소 택배 전환 취소 | templates/cs/partials/as_card_macros.html:390 | type=button | templates/as_visits/macros_cells.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> aria-label=전달 완료 되돌리기 전달 완료 되돌리기 | templates/cs/partials/as_card_macros.html:400 | type=button | templates/as_visits/macros_cells.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> data-address={{ r.address or '' }} 배정 변경 | templates/cs/partials/as_card_macros.html:425 | type=button | templates/as_board/phone_card.html, templates/as_board/phone_card_plain.html 등 6곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> aria-label=배정 해제 배정 해제 | templates/cs/partials/as_card_macros.html:431 | type=button | templates/as_visits/macros_cells.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> aria-label=전달 완료 전달 완료 | templates/cs/partials/as_card_macros.html:435 | type=button | templates/as_visits/macros_cells.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> class=erp-as-sd-mini js-as-sd-ack 그대로 유지 | templates/cs/partials/as_card_macros.html:447 | type=button | templates/as_visits/macros_cells.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_card_macros.html <button> data-address={{ r.address or '' }} 다른 일정으로 | templates/cs/partials/as_card_macros.html:449 | type=button | templates/as_board/phone_card.html, templates/as_board/phone_card_plain.html 등 6곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', tab=as_tab, status=status_filter or '', billing=billing_filter or '', q=search_q or '', sort_key=key, sort_dir=_next_dir, mine='1' if erp_mine_only else '') }} {{ label }} | templates/cs/partials/as_dashboard_body.html:6 |  | templates/as_board/body.html (sort_key=key) | 시험 tests/areas/as_board/test_screens_same.py |
| as_dashboard_body.html <a> href={{ url_for('order_pages.add_order', open='erp-order', wizard=1) }} aria-label=주문 생성 주문 생성 | templates/cs/partials/as_dashboard_body.html:36 |  | templates/as_board/body.html, templates/as_board/tablet_compare.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> href={{ url_for('erp_dashboard.erp_dashboard') }} | templates/cs/partials/as_dashboard_body.html:49 |  | templates/as_board/body.html (erp_dashboard.erp_dashboard) | 시험 tests/areas/as_board/test_screens_same.py |
| as_dashboard_body.html <button> aria-label=안내 닫기 &times; | templates/cs/partials/as_dashboard_body.html:64 | type=button | templates/as_board/body.html (as-timeline-hint__dismiss) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_dashboard_body.html <a> data-as-tab-key=sales_delivery 영업/택배 | templates/cs/partials/as_dashboard_body.html:99 |  | templates/as_board/filters.html, templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> data-as-tab-key=incomplete 완료 안된 건 | templates/cs/partials/as_dashboard_body.html:110 |  | templates/as_board/filters.html, templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> data-as-tab-key=completed 완료 된 건 | templates/cs/partials/as_dashboard_body.html:121 |  | templates/as_board/filters.html, templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <form> class=erp-pro-filter-form erp-pro-filter-form--inline-mobile | templates/cs/partials/as_dashboard_body.html:134 |  | templates/as_board/filters.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <input> name=tab | templates/cs/partials/as_dashboard_body.html:135 | type=hidden | templates/as_board/filters.html, templates/as_board/phone_controls.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <input> name=sort_dir | templates/cs/partials/as_dashboard_body.html:136 | type=hidden | templates/as_board/filters.html, templates/as_board/phone_controls.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <input> name=mine | templates/cs/partials/as_dashboard_body.html:138 | type=hidden | templates/as_board/filters.html, templates/as_board/phone_controls.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <select> name=status | templates/cs/partials/as_dashboard_body.html:142 |  | templates/as_board/filters.html, templates/as_board/phone_controls.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <select> name=billing | templates/cs/partials/as_dashboard_body.html:150 |  | templates/as_board/filters.html, templates/as_board/phone_controls.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <input> name=q | templates/cs/partials/as_dashboard_body.html:159 | type=text | templates/as_board/filters.html, templates/as_board/phone_controls.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> class=erp-pro-btn erp-pro-btn--primary | templates/cs/partials/as_dashboard_body.html:162 | type=submit | frontend/as_board/availability.ts, frontend/as_board/drawing-request-window.ts 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', tab=as_tab, bucket=as_bucket or none, status=status_filter or '', billing=billing_filter or '', q=search_q or '', sort_dir=sort_dir, mine='1' if erp_mine_only else '', open_map='1') }} | templates/cs/partials/as_dashboard_body.html:167 |  | templates/as_board/filters.html (open_map) | 시험 tests/areas/as_board/test_screens_same.py |
| as_dashboard_body.html <button> id=as-btn-reset-column-widths 컬럼 너비를 기본값으로 되돌립니다 | templates/cs/partials/as_dashboard_body.html:174 | type=button | templates/as_board/filters.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> data-as-incomplete-summary={{ b.key }} | templates/cs/partials/as_dashboard_body.html:194 |  | templates/as_board/body.html, templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=주문 열 너비 조절 주문 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:277 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=AS 접수일 열 너비 조절 AS 접수일 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:281 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=AS 방문일 열 너비 조절 AS 방문일 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:284 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=AS 완료일 열 너비 조절 AS 완료일 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:287 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=담당자 열 너비 조절 담당자 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:289 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=AS 기사 열 너비 조절 AS 기사 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:290 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=고객 열 너비 조절 고객 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:291 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=주소 열 너비 조절 주소 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:292 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=첨부 열 너비 조절 첨부 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:298 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=AS도면 열 너비 조절 AS도면 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:300 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> aria-label=AS 내용 열 너비 조절 AS 내용 열 너비 조절 | templates/cs/partials/as_dashboard_body.html:302 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id) }}?open=erp-order #{{ r.id }} | templates/cs/partials/as_dashboard_body.html:314 |  | templates/as_board/pc_table.html (erp-pro-link) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_dashboard_body.html <input> data-field=as_visit_date | templates/cs/partials/as_dashboard_body.html:339 | type=date | templates/as_board/pc_table.html, templates/as_board/phone_card_plain.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-avail-days={{ r.as_availability.days if r.as_availability else '' }} 방문 가능시간 {{ '수정' if r.as_availability els | templates/cs/partials/as_dashboard_body.html:345 | type=button | frontend/as_board/availability.ts, templates/as_board/pc_table.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-as-pending=10 미결 해제미결 | templates/cs/partials/as_dashboard_body.html:353 | type=button | templates/as_board/pc_table.html (as-pending-btn) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_dashboard_body.html <input> data-field=as_completed_date | templates/cs/partials/as_dashboard_body.html:364 | type=date | templates/as_board/pc_table.html, templates/as_board/phone_card_plain.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-erp-as-close-no-visit 방문 없이 종료 | templates/cs/partials/as_dashboard_body.html:375 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-address={{ r.address }} 주변 일정 찾기 | templates/cs/partials/as_dashboard_body.html:398 | type=button | frontend/as_board/search-results.ts, templates/as_board/pc_table.html 등 6곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> class=btn btn-sm p-1 as-photos-btn {{ 'btn-outline-primary' if r.has_as_photos else 'as-photos-btn--no-photos' }} AS 사진 보기 | templates/cs/partials/as_dashboard_body.html:412 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <input> aria-label=주문 #{{ r.id }} AS도면 여부 주문 #{{ r.id }} AS도면 여부 | templates/cs/partials/as_dashboard_body.html:422 | type=checkbox | frontend/as_board/clear-dialog.ts, frontend/as_board/reintake-sheet.ts 등 5곳 | 시험 tests/areas/as_board/test_screens_same.py |
| as_dashboard_body.html <a> href=/edit/{{ r.id }} {{ r.as_drawing_state.title }} | templates/cs/partials/as_dashboard_body.html:424 |  | frontend/as_board/drawing-request-send.ts, frontend/as_board/search-results.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-as-drawing-request 도면팀에 정확한 도면 부탁 | templates/cs/partials/as_dashboard_body.html:427 | type=button | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id) }}?open=erp-order&amp;as_reintake=1 ↺ 재접수 | templates/cs/partials/as_dashboard_body.html:451 |  | templates/as_board/pc_table.html (erp-as-reintake-btn) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_dashboard_body.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', page=page-1, tab=as_tab, status=status_filter or '', billing=billing_filter or '', q=search_q or '', sort_key=sort_key¦default('received'), sort_dir=sort_dir, mine='1' if erp_mine_only else '') }} aria-label=Previous Previous | templates/cs/partials/as_dashboard_body.html:526 |  | templates/as_board/body.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', page=p, tab=as_tab, status=status_filter or '', billing=billing_filter or '', q=search_q or '', sort_key=sort_key¦default('received'), sort_dir=sort_dir, mine='1' if erp_mine_only else '') }} {{ p }} | templates/cs/partials/as_dashboard_body.html:545 |  | templates/as_board/body.html (page=p) | 시험 tests/areas/as_board/test_screens_same.py |
| as_dashboard_body.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', page=page+1, tab=as_tab, status=status_filter or '', billing=billing_filter or '', q=search_q or '', sort_key=sort_key¦default('received'), sort_dir=sort_dir, mine='1' if erp_mine_only else '') }} aria-label=Next Next | templates/cs/partials/as_dashboard_body.html:550 |  | templates/as_board/body.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-bs-dismiss=toast Close | templates/cs/partials/as_dashboard_body.html:574 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-bs-dismiss=modal Close | templates/cs/partials/as_dashboard_body.html:586, templates/cs/partials/as_dashboard_body.html:628, templates/cs/partials/as_dashboard_body.html:689 | type=button | templates/as_board/modals.html, templates/as_board/push_confirm.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-as-kind 사진 | templates/cs/partials/as_dashboard_body.html:594 | type=button | frontend/as_board/row-stage.ts, templates/as_board/modals.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-as-kind=drawing 도면 | templates/cs/partials/as_dashboard_body.html:594 | type=button | frontend/as_board/row-stage.ts, templates/as_board/modals.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <input> id=as-modal-upload-input | templates/cs/partials/as_dashboard_body.html:595 | type=file | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> id=as-modal-upload-btn AS 사진/파일 추가 (R2 업로드) | templates/cs/partials/as_dashboard_body.html:597 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> id=as-modal-channel-push-btn AS 접수 내용 + AS 첨부만 AS방으로 전송 | templates/cs/partials/as_dashboard_body.html:608 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-bs-dismiss=modal | templates/cs/partials/as_dashboard_body.html:612, templates/cs/partials/as_dashboard_body.html:753 | type=button | templates/as_board/modals.html, templates/as_board/push_confirm.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <a> id=scheduleMapLink | templates/cs/partials/as_dashboard_body.html:634 |  | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <input> id=scheduleSearchAddr | templates/cs/partials/as_dashboard_body.html:640 | type=text | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> id=scheduleSearchRetryBtn | templates/cs/partials/as_dashboard_body.html:641 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-sort=distance | templates/cs/partials/as_dashboard_body.html:655 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-sort=date | templates/cs/partials/as_dashboard_body.html:660 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-sort=combined | templates/cs/partials/as_dashboard_body.html:665 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-bs-dismiss=modal 닫기 | templates/cs/partials/as_dashboard_body.html:717, templates/cs/partials/as_dashboard_body.html:764 | type=button | templates/as_board/modals.html, templates/as_board/push_confirm.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-sd-sort=distance 가까운 순 | templates/cs/partials/as_dashboard_body.html:727 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-sd-sort=date 빠른 날짜순 | templates/cs/partials/as_dashboard_body.html:728 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> data-sd-sort=combined 복합 추천 | templates/cs/partials/as_dashboard_body.html:729 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> class=erp-as-sd-empty__primary js-as-sd-parcel | templates/cs/partials/as_dashboard_body.html:741 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <input> id=salesDeliveryCarrier | templates/cs/partials/as_dashboard_body.html:747 | type=text | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <input> id=salesDeliveryTracking | templates/cs/partials/as_dashboard_body.html:749 | type=text | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_dashboard_body.html <button> class=erp-as-sd-modal__parcel js-as-sd-parcel | templates/cs/partials/as_dashboard_body.html:760 | type=button | templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <a> data-as-incomplete-summary={{ b.key }} | templates/cs/partials/as_mobile_controls.html:15 |  | templates/as_board/phone_controls.html, templates/as_board/body.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <a> data-as-tab-key=sales_delivery | templates/cs/partials/as_mobile_controls.html:29 |  | templates/as_board/phone_controls.html, templates/as_board/filters.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <a> data-as-tab-key=incomplete | templates/cs/partials/as_mobile_controls.html:38 |  | templates/as_board/phone_controls.html, templates/as_board/filters.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <a> data-as-tab-key=completed | templates/cs/partials/as_mobile_controls.html:47 |  | templates/as_board/phone_controls.html, templates/as_board/filters.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <form> action={{ url_for('erp_as_page.erp_as_dashboard') }} | templates/cs/partials/as_mobile_controls.html:58, templates/cs/partials/as_mobile_controls.html:123 |  | templates/as_board/phone_controls.html (erp-as-mobile-controls__form) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_mobile_controls.html <input> name=tab | templates/cs/partials/as_mobile_controls.html:59, templates/cs/partials/as_mobile_controls.html:124 | type=hidden | templates/as_board/phone_controls.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <input> name=sort_dir | templates/cs/partials/as_mobile_controls.html:60, templates/cs/partials/as_mobile_controls.html:125 | type=hidden | templates/as_board/phone_controls.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <input> name=mine | templates/cs/partials/as_mobile_controls.html:62 | type=hidden | templates/as_board/phone_controls.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <input> name=status | templates/cs/partials/as_mobile_controls.html:65 | type=hidden | templates/as_board/phone_controls.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <input> name=bucket | templates/cs/partials/as_mobile_controls.html:68 | type=hidden | templates/as_board/phone_controls.html, templates/as_board/tablet_compare.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <input> name=billing | templates/cs/partials/as_mobile_controls.html:71 | type=hidden | templates/as_board/phone_controls.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <input> id=erp-as-mobile-search | templates/cs/partials/as_mobile_controls.html:74 | type=text | templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <button> aria-label=검색 검색 | templates/cs/partials/as_mobile_controls.html:81 | type=submit | templates/as_board/phone_controls.html, frontend/as_board/search.ts 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <button> data-bs-toggle=offcanvas | templates/cs/partials/as_mobile_controls.html:84 | type=button | templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', tab=as_tab, bucket=as_bucket or none, status=status_filter or '', billing=billing_filter or '', q=search_q or '', sort_dir=sort_dir, mine='1' if erp_mine_only else '', open_map='1') }} | templates/cs/partials/as_mobile_controls.html:99 |  | templates/as_board/phone_controls.html (erp-as-mobile-controls__quick-link) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_mobile_controls.html <button> data-bs-dismiss=offcanvas 닫기 | templates/cs/partials/as_mobile_controls.html:120 | type=button | templates/as_board/phone_controls.html, templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <select> id=erp-as-mobile-status | templates/cs/partials/as_mobile_controls.html:129 |  | templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <select> id=erp-as-mobile-billing | templates/cs/partials/as_mobile_controls.html:138 |  | templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <input> id=erp-as-mobile-search-drawer | templates/cs/partials/as_mobile_controls.html:148 | type=text | templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_controls.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', tab=as_tab or 'incomplete', sort_dir=sort_dir or 'desc') }} 초기화 | templates/cs/partials/as_mobile_controls.html:158 |  | templates/as_board/phone_controls.html (초기화) | 시험 tests/areas/as_board/test_screens_same.py |
| as_mobile_controls.html <button> class=erp-pro-btn erp-pro-btn--primary 적용 | templates/cs/partials/as_mobile_controls.html:159 | type=submit | templates/as_board/phone_controls.html, frontend/as_board/availability.ts 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_order_card.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id) }}?open=erp-order #{{ r.id }} | templates/cs/partials/as_mobile_order_card.html:63, templates/cs/partials/as_mobile_order_card.html:264 |  | templates/as_board/phone_card.html (erp-as-mobile-card__id), templates/as_board/phone_card_plain.html (erp-pro-order-card__id) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_mobile_order_card.html <a> href=tel:{{ safe_phone }} {{ r.phone¦format_phone }} | templates/cs/partials/as_mobile_order_card.html:75 |  | templates/as_board/phone_card.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_order_card.html <button> data-avail-days={{ r.as_availability.days if r.as_availability else '' }} 방문 가능시간 | templates/cs/partials/as_mobile_order_card.html:122 | type=button | templates/as_board/phone_card.html, frontend/as_board/availability.ts 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_order_card.html <button> data-address={{ r.address }} 주변 일정 찾기 | templates/cs/partials/as_mobile_order_card.html:159, templates/cs/partials/as_mobile_order_card.html:329 | type=button | templates/as_board/phone_card.html, templates/as_board/phone_card_plain.html 등 6곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_order_card.html <button> class=erp-as-mobile-card__action as-photos-btn as-photos-btn--no-photos AS 사진 보기 | templates/cs/partials/as_mobile_order_card.html:182 | type=button | templates/as_board/phone_card.html | 시험 tests/areas/as_board/test_screens_same.py |
| as_mobile_order_card.html <button> data-as-pending=10 미결 표시 해제미결 표시 | templates/cs/partials/as_mobile_order_card.html:190 | type=button | templates/as_board/phone_card.html (erp-as-mobile-card__action--pending) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_mobile_order_card.html <a> href=tel:{{ safe_phone }} | templates/cs/partials/as_mobile_order_card.html:199 |  | templates/as_board/phone_card.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_order_card.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id) }}?open=erp-order | templates/cs/partials/as_mobile_order_card.html:205 |  | templates/as_board/phone_card.html (erp-as-mobile-card__action--primary) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_mobile_order_card.html <button> data-as-reintake-open 이 주문에 AS를 새로 접수합니다(새 건이 열리고 미완료 탭으로 옮겨집니 | templates/cs/partials/as_mobile_order_card.html:219 | type=button | templates/as_board/phone_card.html | 화면 as_board_screens_phone, 누르기 as_board_all |
| as_mobile_order_card.html <summary> class=erp-as-mobile-card__detail-toggle 시공·AS 내용 | templates/cs/partials/as_mobile_order_card.html:252 |  | templates/as_board/phone_card.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_order_card.html <input> data-field=as_visit_date | templates/cs/partials/as_mobile_order_card.html:309 | type=date | templates/as_board/phone_card_plain.html, templates/as_board/pc_table.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_order_card.html <button> data-as-pending=10 미결 해제미결 | templates/cs/partials/as_mobile_order_card.html:314 | type=button | templates/as_board/phone_card_plain.html (as-pending-btn) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_mobile_order_card.html <input> data-field=as_completed_date | templates/cs/partials/as_mobile_order_card.html:321 | type=date | templates/as_board/phone_card_plain.html, templates/as_board/pc_table.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_order_card.html <button> class=btn btn-sm as-photos-btn {{ 'btn-outline-primary' if r.has_as_photos else 'as-photos-btn--no-photos' }} AS 사진 보기 | templates/cs/partials/as_mobile_order_card.html:343 | type=button | templates/as_board/phone_card_plain.html, templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_order_card.html <input> aria-label=주문 #{{ r.id }} AS도면 여부 주문 #{{ r.id }} AS도면 여부 | templates/cs/partials/as_mobile_order_card.html:358 | type=checkbox | templates/as_board/phone_card_plain.html, frontend/as_board/clear-dialog.ts 등 5곳 | 시험 tests/areas/as_board/test_screens_same.py |
| as_mobile_v2_camera_bar.html <button> data-foms-as-camera-open | templates/cs/partials/as_mobile_v2_camera_bar.html:8 | type=button | templates/as_board/phone_camera_bar.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_v2_camera_bar.html <button> data-foms-as-camera-close ✕ | templates/cs/partials/as_mobile_v2_camera_bar.html:22 | type=button | templates/as_board/phone_camera_bar.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_v2_camera_bar.html <button> data-action=camera 📷 카메라로 촬영 | templates/cs/partials/as_mobile_v2_camera_bar.html:26 | type=button | templates/as_board/phone_camera_bar.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_v2_camera_bar.html <button> data-action=gallery 🖼 갤러리에서 선택 | templates/cs/partials/as_mobile_v2_camera_bar.html:27 | type=button | templates/as_board/phone_camera_bar.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_v2_camera_bar.html <input> class=visually-hidden | templates/cs/partials/as_mobile_v2_camera_bar.html:29 | type=file | templates/as_board/phone_camera_bar.html, templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_mobile_v2_camera_bar.html <input> class=visually-hidden foms-photo-capture__gallery-input | templates/cs/partials/as_mobile_v2_camera_bar.html:30 | type=file | templates/as_board/phone_camera_bar.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_push_confirm_modal.html <button> data-bs-dismiss=modal 닫기 | templates/cs/partials/as_push_confirm_modal.html:8 | type=button | templates/as_board/push_confirm.html, templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_push_confirm_modal.html <button> id=as-push-confirm-send | templates/cs/partials/as_push_confirm_modal.html:22 | type=button | templates/as_board/push_confirm.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_push_confirm_modal.html <button> data-bs-dismiss=modal 취소 | templates/cs/partials/as_push_confirm_modal.html:25 | type=button | templates/as_board/push_confirm.html, templates/as_board/modals.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <button> data-bs-dismiss=offcanvas 닫기 | templates/cs/partials/as_reintake_sheet.html:19 | type=button | templates/as_board/reintake_sheet.html, templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <summary> class=erp-as-reintake-sheet__prev-summary 지난 AS 보기 | templates/cs/partials/as_reintake_sheet.html:25 |  | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <textarea> id=erp-as-reintake-content | templates/cs/partials/as_reintake_sheet.html:33 |  | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <input> id=erp-as-reintake-recurrence | templates/cs/partials/as_reintake_sheet.html:43 | type=checkbox | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <input> id=erp-as-reintake-worker | templates/cs/partials/as_reintake_sheet.html:53 | type=text | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <input> id=erp-as-reintake-fault | templates/cs/partials/as_reintake_sheet.html:58 | type=checkbox | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <button> data-as-reintake-billing=free 무상 | templates/cs/partials/as_reintake_sheet.html:81 | type=button | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <button> data-as-reintake-billing=paid 유상 | templates/cs/partials/as_reintake_sheet.html:82 | type=button | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <input> id=erp-as-reintake-amount | templates/cs/partials/as_reintake_sheet.html:86 | type=number | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <button> data-as-reintake-photo | templates/cs/partials/as_reintake_sheet.html:104 | type=button | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <input> data-as-reintake-files | templates/cs/partials/as_reintake_sheet.html:109 | type=file | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_reintake_sheet.html <button> data-as-reintake-submit AS 접수하기 | templates/cs/partials/as_reintake_sheet.html:117 | type=button | templates/as_board/reintake_sheet.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-file-url={{ f.view_url }} {{ f.filename }} | templates/cs/partials/as_round_chart.html:33 | type=button | templates/as_board/round_chart_round.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> class=as-kind-flip as-kind-flip--on 도면 | templates/cs/partials/as_round_chart.html:44 | type=button | templates/as_board/round_chart_round.html | 누르기 as_board_all |
| as_round_chart.html <button> data-dir=-1 ▲ | templates/cs/partials/as_round_chart.html:47 | type=button | templates/as_board/round_chart_round.html, frontend/as_board/attachment-order.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-dir=1 ▼ | templates/cs/partials/as_round_chart.html:48 | type=button | templates/as_board/round_chart_round.html, frontend/as_board/attachment-order.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> aria-label=이 기록에 파일 추가 이 기록에 파일 추가 | templates/cs/partials/as_round_chart.html:61 | type=button | templates/as_board/round_chart_round.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> aria-label=기록 수정 기록 수정 | templates/cs/partials/as_round_chart.html:62 | type=button | templates/as_board/round_chart_round.html, frontend/as_board/log-edit.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> aria-label=기록 삭제 기록 삭제 | templates/cs/partials/as_round_chart.html:63 | type=button | templates/as_board/round_chart_round.html, templates/as_visits/macros_history.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <summary> class=as-rchart-round__head | templates/cs/partials/as_round_chart.html:98 |  | templates/as_board/round_chart_round.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <summary> class=as-rchart-cycle-divider as-rchart-cycle-divider--{{ kind }} | templates/cs/partials/as_round_chart.html:115 |  | templates/as_board/round_chart_round.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> class=btn btn-sm btn-outline-secondary as-billing-edit 판정 변경 | templates/cs/partials/as_round_chart.html:160 | type=button | templates/as_board/round_chart.html, templates/as_visits/macros_history.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-order-id={{ order_id }} {{ '시공 잘못 풀기' if cyc.installer_fault els | templates/cs/partials/as_round_chart.html:162 | type=button | templates/as_board/round_chart.html, frontend/as_board/installers.ts 등 11곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-sales-delivery-active={{ '1' if is_sales_delivery else '0' }} {{ '☑' if is_sales_delivery else '☐' }} | templates/cs/partials/as_round_chart.html:166 | type=button | templates/as_board/round_chart.html, frontend/as_board/marks.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-erp-as-cancel AS 접수 취소 | templates/cs/partials/as_round_chart.html:173 | type=button | templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <summary> class= | templates/cs/partials/as_round_chart.html:182, templates/cs/partials/as_round_chart.html:191, templates/cs/partials/as_round_chart.html:212, templates/cs/partials/as_round_chart.html:224, templates/cs/partials/as_round_chart.html:236 |  | templates/as_board/round_chart.html (as-rchart-field__k) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as_round_chart.html <button> data-avail-days={{ sc.availability.days if sc.availability else '' }} 방문 가능시간 {{ '수정' if sc.availability and s | templates/cs/partials/as_round_chart.html:197 | type=button | templates/as_board/round_chart.html, frontend/as_board/availability.ts 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <form> data-order-id={{ order_id }} | templates/cs/partials/as_round_chart.html:325 |  | templates/as_board/round_chart.html, frontend/as_board/installers.ts 등 11곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-type=plan 방안 | templates/cs/partials/as_round_chart.html:327 | type=button | templates/as_board/round_chart.html, templates/as_visits/macros_history.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-type=call 통화 | templates/cs/partials/as_round_chart.html:328 | type=button | templates/as_board/round_chart.html, templates/as_visits/macros_history.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-type=material 자재 | templates/cs/partials/as_round_chart.html:329 | type=button | templates/as_board/round_chart.html, templates/as_visits/macros_history.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-type=memo 메모 | templates/cs/partials/as_round_chart.html:330 | type=button | templates/as_board/round_chart.html, templates/as_visits/macros_history.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <select> class=as-timeline__type as-rchart-type-hidden | templates/cs/partials/as_round_chart.html:332 |  | templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <textarea> aria-label=기록 내용 기록 내용 | templates/cs/partials/as_round_chart.html:338 |  | templates/as_board/round_chart.html, frontend/as_board/log-edit.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <input> class=as-rchart-dock__file | templates/cs/partials/as_round_chart.html:341 | type=file | templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-as-kind 사진 | templates/cs/partials/as_round_chart.html:342 | type=button | templates/as_board/round_chart.html, frontend/as_board/row-stage.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-as-kind=drawing 도면 | templates/cs/partials/as_round_chart.html:342 | type=button | templates/as_board/round_chart.html, frontend/as_board/row-stage.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> class=btn btn-sm btn-outline-secondary as-rchart-dock__pick 파일 첨부 | templates/cs/partials/as_round_chart.html:346 | type=button | templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> class=btn btn-sm btn-primary as-timeline__submit 기록 추가 | templates/cs/partials/as_round_chart.html:350 | type=submit | templates/as_board/round_chart.html, templates/as_visits/macros_history.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-verdict=resolved 완결 | templates/cs/partials/as_round_chart.html:354 | type=button | templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html <button> data-verdict=unresolved 미결 · 다음 회차 | templates/cs/partials/as_round_chart.html:355 | type=button | templates/as_board/round_chart.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <form> action={{ url_for('erp_as_page.erp_as_dashboard') }} | templates/cs/partials/tablet_as_compare_body.html:50 |  | templates/as_board/tablet_compare.html (foms-as-compare-search) | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet_as_compare_body.html <input> name=tab | templates/cs/partials/tablet_as_compare_body.html:51 | type=hidden | templates/as_board/tablet_compare.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <input> name=sort_dir | templates/cs/partials/tablet_as_compare_body.html:52 | type=hidden | templates/as_board/tablet_compare.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <input> name=bucket | templates/cs/partials/tablet_as_compare_body.html:53 | type=hidden | templates/as_board/tablet_compare.html, templates/as_board/phone_controls.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <input> name=status | templates/cs/partials/tablet_as_compare_body.html:54 | type=hidden | templates/as_board/tablet_compare.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <input> name=billing | templates/cs/partials/tablet_as_compare_body.html:55 | type=hidden | templates/as_board/tablet_compare.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <input> name=mine | templates/cs/partials/tablet_as_compare_body.html:56 | type=hidden | templates/as_board/tablet_compare.html, templates/as_board/filters.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <input> name=q aria-label=AS 검색 AS 검색 | templates/cs/partials/tablet_as_compare_body.html:58 | type=search | templates/as_board/tablet_compare.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', tab=as_tab or 'incomplete', bucket=as_bucket or none, status=status_filter or '', billing=billing_filter or '', sort_dir=sort_dir, mine='1' if erp_mine_only else '') }} aria-label=검색어 지우기 검색어 지우기 | templates/cs/partials/tablet_as_compare_body.html:61 |  | templates/as_board/tablet_compare.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <a> href={{ url_for('order_pages.add_order', open='erp-order', wizard=1) }} | templates/cs/partials/tablet_as_compare_body.html:71 |  | templates/as_board/tablet_compare.html (foms-as-compare-pcbar__cta) | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet_as_compare_body.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', tab='sales_delivery', status=status_filter or '', billing=billing_filter or '', q=search_q or '', sort_dir=sort_dir, mine='1' if erp_mine_only else '') }} | templates/cs/partials/tablet_as_compare_body.html:79 |  | templates/as_board/tablet_compare.html (foms-as-compare-subtab) | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet_as_compare_body.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', tab='incomplete', status=status_filter or '', billing=billing_filter or '', q=search_q or '', sort_dir=sort_dir, mine='1' if erp_mine_only else '') }} | templates/cs/partials/tablet_as_compare_body.html:85 |  | templates/as_board/tablet_compare.html (foms-as-compare-subtab) | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet_as_compare_body.html <a> href={{ url_for('erp_as_page.erp_as_dashboard', tab='completed', status=status_filter or '', billing=billing_filter or '', q=search_q or '', sort_dir=sort_dir, mine='1' if erp_mine_only else '') }} | templates/cs/partials/tablet_as_compare_body.html:91 |  | templates/as_board/tablet_compare.html (foms-as-compare-subtab) | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet_as_compare_body.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id) }}?open=erp-order #{{ r.id }} | templates/cs/partials/tablet_as_compare_body.html:109 |  | templates/as_board/tablet_compare.html (foms-as-compare-card__id) | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet_as_compare_body.html <input> data-order-id={{ r.id }} 주문 #{{ r.id }} AS 방문일 | templates/cs/partials/tablet_as_compare_body.html:140 | type=date | templates/as_board/tablet_compare.html, frontend/as_board/installers.ts 등 11곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id) }}?open=erp-order 원 주문 보기 &rarr; | templates/cs/partials/tablet_as_compare_body.html:159 |  | templates/as_board/tablet_compare.html (foms-as-compare-visit__link) | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet_as_compare_body.html <button> data-address={{ r.address }} 주변 일정 찾기 | templates/cs/partials/tablet_as_compare_body.html:213 | type=button | templates/as_board/tablet_compare.html, frontend/as_board/search-results.ts 등 6곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <button> data-order-id={{ r.id }} AS 사진 관리 | templates/cs/partials/tablet_as_compare_body.html:222 | type=button | templates/as_board/tablet_compare.html, frontend/as_board/installers.ts 등 11곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id) }}?open=erp-order | templates/cs/partials/tablet_as_compare_body.html:229 |  | templates/as_board/tablet_compare.html (foms-as-compare-btn) | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet_as_compare_body.html <button> data-order-id={{ r.id }} AS 방문 일정 변경 | templates/cs/partials/tablet_as_compare_body.html:239 | type=button | templates/as_board/tablet_compare.html, frontend/as_board/installers.ts 등 11곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| tablet_as_compare_body.html <button> data-order-id={{ r.id }} AS 완료 처리 (완료일=오늘) | templates/cs/partials/tablet_as_compare_body.html:248 | type=button | templates/as_board/tablet_compare.html, frontend/as_board/installers.ts 등 11곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_drift_banner.html <button> class=foms-as-drift-banner__action foms-as-drift-banner__action--relink js-as-banner-drift-relink 재적용 | templates/orders/partials/as_drift_banner.html:63 | type=button | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| as_drift_banner.html <button> class=foms-as-drift-banner__action js-as-banner-drift-ack 무시 | templates/orders/partials/as_drift_banner.html:65 | type=button | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| as_drift_banner.html <button> class=foms-as-drift-banner__action foms-as-drift-banner__action--unlink js-as-banner-drift-unlink 연결 해제 | templates/orders/partials/as_drift_banner.html:68 | type=button | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |

## JS 듣는 움직임 (55)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-attachment-order.js click | static/js/cs/as-attachment-order.js:80 |  | frontend/as_board/attachment-order.ts, frontend/as_board/as-end.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-attachment-order.js dragstart | static/js/cs/as-attachment-order.js:100 |  | frontend/as_board/attachment-order.ts, frontend/as_board/events.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-attachment-order.js dragover | static/js/cs/as-attachment-order.js:106 |  | frontend/as_board/attachment-order.ts, frontend/as_board/drawing-request.ts 등 4곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-attachment-order.js drop | static/js/cs/as-attachment-order.js:110 |  | frontend/as_board/attachment-order.ts, frontend/as_board/drawing-request.ts 등 4곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-attachment-order.js dragend | static/js/cs/as-attachment-order.js:120 |  | frontend/as_board/attachment-order.ts, frontend/as_board/events.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard-columns.js pointermove | static/js/cs/as-dashboard-columns.js:139 |  | frontend/as_board/columns.ts | 누르기 as_board_all |
| as-dashboard-columns.js pointerup | static/js/cs/as-dashboard-columns.js:140 |  | frontend/as_board/columns.ts | 누르기 as_board_all |
| as-dashboard-columns.js pointercancel | static/js/cs/as-dashboard-columns.js:141 |  | frontend/as_board/columns.ts | 누르기 as_board_all |
| as-dashboard-columns.js pointerdown | static/js/cs/as-dashboard-columns.js:149 |  | frontend/as_board/columns.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard-columns.js DOMContentLoaded | static/js/cs/as-dashboard-columns.js:163 |  | frontend/as_board/columns.ts (listenColumns) | 시험 tests/frontend/as_board/columns.test.ts |
| as-dashboard-columns.js foms:erp-shell-fragment-swapped | static/js/cs/as-dashboard-columns.js:172 |  | frontend/as_board/columns.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard-columns.js foms:as-pc-table-loaded | static/js/cs/as-dashboard-columns.js:173 |  | frontend/as_board/columns.ts, frontend/as_board/pc-table.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard-columns.js click | static/js/cs/as-dashboard-columns.js:175 |  | frontend/as_board/columns.ts, frontend/as_board/as-end.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js click | static/js/cs/as-dashboard.js:55, static/js/cs/as-dashboard.js:363, static/js/cs/as-dashboard.js:658, static/js/cs/as-dashboard.js:692, static/js/cs/as-dashboard.js:1215, static/js/cs/as-dashboard.js:1245, static/js/cs/as-dashboard.js:1264, static/js/cs/as-dashboard.js:1438, static/js/cs/as-dashboard.js:1453, static/js/cs/as-dashboard.js:1482, static/js/cs/as-dashboard.js:1682, static/js/cs/as-dashboard.js:1709, static/js/cs/as-dashboard.js:1736, static/js/cs/as-dashboard.js:1742, static/js/cs/as-dashboard.js:1769, static/js/cs/as-dashboard.js:1863, static/js/cs/as-dashboard.js:2070, static/js/cs/as-dashboard.js:2081, static/js/cs/as-dashboard.js:2088, static/js/cs/as-dashboard.js:2145, static/js/cs/as-dashboard.js:2184, static/js/cs/as-dashboard.js:2232, static/js/cs/as-dashboard.js:2276, static/js/cs/as-dashboard.js:2297, static/js/cs/as-dashboard.js:3491 |  | frontend/as_board/as-end.ts, frontend/as_board/attachment-order.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js keydown | static/js/cs/as-dashboard.js:705, static/js/cs/as-dashboard.js:1251, static/js/cs/as-dashboard.js:2262, static/js/cs/as-dashboard.js:3496 |  | frontend/as_board/availability.ts, frontend/as_board/clear-dialog.ts 등 5곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js change | static/js/cs/as-dashboard.js:1162, static/js/cs/as-dashboard.js:1731, static/js/cs/as-dashboard.js:1996, static/js/cs/as-dashboard.js:2063 |  | frontend/as_board/billing.ts, frontend/as_board/date-inputs.ts 등 9곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js toggle | static/js/cs/as-dashboard.js:1207 |  | frontend/as_board/events.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js paste | static/js/cs/as-dashboard.js:1935 |  | frontend/as_board/drawing-request.ts, frontend/as_board/events.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js dragover | static/js/cs/as-dashboard.js:1963, static/js/cs/as-dashboard.js:2206 |  | frontend/as_board/attachment-order.ts, frontend/as_board/drawing-request.ts 등 4곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js dragleave | static/js/cs/as-dashboard.js:1972 |  | frontend/as_board/drawing-request.ts, frontend/as_board/events.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js drop | static/js/cs/as-dashboard.js:1977, static/js/cs/as-dashboard.js:2212 |  | frontend/as_board/attachment-order.ts, frontend/as_board/drawing-request.ts 등 4곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js dragstart | static/js/cs/as-dashboard.js:2200 |  | frontend/as_board/attachment-order.ts, frontend/as_board/events.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js dragend | static/js/cs/as-dashboard.js:2229 |  | frontend/as_board/attachment-order.ts, frontend/as_board/events.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js submit | static/js/cs/as-dashboard.js:2252 |  | frontend/as_board/billing.ts, frontend/as_board/events.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js DOMContentLoaded | static/js/cs/as-dashboard.js:4050 |  | frontend/as_board/main.ts (startScreen) | 시험 tests/frontend/as_board/start.test.ts |
| as-finish-ask.js click | static/js/cs/as-finish-ask.js:58, static/js/cs/as-finish-ask.js:59 |  | frontend/as_board/finish-ask.ts, frontend/as_board/as-end.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-finish-ask.js keydown | static/js/cs/as-finish-ask.js:61 |  | frontend/as_board/finish-ask.ts, frontend/as_board/availability.ts 등 5곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-finish-ask.js close | static/js/cs/as-finish-ask.js:62 |  | frontend/as_board/finish-ask.ts, frontend/as_board/drawing-request-window.ts 등 3곳 | 시험 tests/frontend/as_board/confirm-finish.test.ts, 시험 tests/frontend/as_board/reintake-sheet.test.ts |
| as-push-confirm.js change | static/js/cs/as-push-confirm.js:139 |  | frontend/as_board/push-confirm.ts, frontend/as_board/billing.ts 등 9곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js dragstart | static/js/cs/as-push-confirm.js:164 |  | frontend/as_board/push-confirm.ts, frontend/as_board/attachment-order.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js dragover | static/js/cs/as-push-confirm.js:170 |  | frontend/as_board/push-confirm.ts, frontend/as_board/attachment-order.ts 등 4곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js drop | static/js/cs/as-push-confirm.js:173 |  | frontend/as_board/push-confirm.ts, frontend/as_board/attachment-order.ts 등 4곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js click | static/js/cs/as-push-confirm.js:182, static/js/cs/as-push-confirm.js:195 |  | frontend/as_board/push-confirm.ts, frontend/as_board/as-end.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js hidden.bs.modal | static/js/cs/as-push-confirm.js:236 |  | frontend/as_board/push-confirm.ts, frontend/as_board/as-end.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-reintake-sheet.js click | static/js/cs/as-reintake-sheet.js:296 |  | frontend/as_board/reintake-sheet.ts, frontend/as_board/as-end.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-reintake-sheet.js change | static/js/cs/as-reintake-sheet.js:335 |  | frontend/as_board/reintake-sheet.ts, frontend/as_board/billing.ts 등 9곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-camera-bar.js click | static/js/foms/as-camera-bar.js:16, static/js/foms/as-camera-bar.js:22 |  | frontend/as_board/camera-bar.ts, frontend/as_board/as-end.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-camera-bar.js DOMContentLoaded | static/js/foms/as-camera-bar.js:34 |  | frontend/as_board/camera-bar.ts (wireCameraBar) | 시험 tests/frontend/as_board/camera-bar.test.ts |
| as-kind-toggle.js click | static/js/foms/as-kind-toggle.js:36 |  | frontend/as_board/as-end.ts, frontend/as_board/attachment-order.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-kind-toggle.js change | static/js/foms/as-kind-toggle.js:44 |  | frontend/as_board/billing.ts, frontend/as_board/date-inputs.ts 등 9곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-kind-toggle.js focusin | static/js/foms/as-kind-toggle.js:47 |  | 뺌: 모든 화면에 실리는 스크립트라 공용 틀(21번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| as-kind-toggle.js DOMContentLoaded | static/js/foms/as-kind-toggle.js:48 |  | 뺌: 모든 화면에 실리는 스크립트라 공용 틀(21번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| tablet-as-compare.js click | static/js/foms/tablet-as-compare.js:138 |  | frontend/as_board/tablet-compare.ts, frontend/as_board/as-end.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet-as-compare.js change | static/js/foms/tablet-as-compare.js:154 |  | frontend/as_board/tablet-compare.ts, frontend/as_board/billing.ts 등 9곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-drift-banner.js click | static/js/orders/as-drift-banner.js:93 |  | frontend/as_board/as-end.ts, frontend/as_board/attachment-order.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-receive-draft.js input | static/js/orders/as-receive-draft.js:179 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| as-receive-draft.js change | static/js/orders/as-receive-draft.js:180 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| as-receive-draft.js hidden.bs.modal | static/js/orders/as-receive-draft.js:181 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| as-receive-draft.js pagehide | static/js/orders/as-receive-draft.js:185 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| as-receive-draft.js DOMContentLoaded | static/js/orders/as-receive-draft.js:196 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-as-cancel.js hidden.bs.modal | static/js/orders/erp-as-cancel.js:48 |  | frontend/as_board/as-end.ts, frontend/as_board/push-confirm.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| erp-as-cancel.js click | static/js/orders/erp-as-cancel.js:147 |  | frontend/as_board/as-end.ts, frontend/as_board/attachment-order.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| erp-as-close-no-visit.js hidden.bs.modal | static/js/orders/erp-as-close-no-visit.js:65 |  | frontend/as_board/as-end.ts, frontend/as_board/push-confirm.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| erp-as-close-no-visit.js click | static/js/orders/erp-as-close-no-visit.js:166 |  | frontend/as_board/as-end.ts, frontend/as_board/attachment-order.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| erp-order-as-rounds.js click | static/js/orders/erp-order-as-rounds.js:128 |  | frontend/as_board/attachment-order.ts, frontend/as_board/as-end.ts 등 14곳 | 누르기 as_board_all, 화면 as_board_screens_pc |

## JS 누르는 자리 (114)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-attachment-order.js .as-attach-order__item | static/js/cs/as-attachment-order.js:81, static/js/cs/as-attachment-order.js:101, static/js/cs/as-attachment-order.js:111 |  | frontend/as_board/attachment-order.ts | 누르기 as_board_all |
| as-attachment-order.js .as-attach-order__remove | static/js/cs/as-attachment-order.js:84 |  | frontend/as_board/attachment-order.ts | 누르기 as_board_all |
| as-attachment-order.js .as-attach-order__nudge | static/js/cs/as-attachment-order.js:92 |  | frontend/as_board/attachment-order.ts | 누르기 as_board_all |
| as-dashboard-columns.js th[data-col-key] | static/js/cs/as-dashboard-columns.js:108 |  | frontend/as_board/columns.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard-columns.js # | static/js/cs/as-dashboard-columns.js:176 |  | frontend/as_board/columns.ts (RESET_BTN_ID) | 시험 tests/frontend/as_board/columns.test.ts |
| as-dashboard.js [data-order-id] | static/js/cs/as-dashboard.js:144 |  | frontend/as_board/apply-response.ts, frontend/as_board/cancel.ts 등 10곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-construction-worker-list | static/js/cs/as-dashboard.js:191, static/js/cs/as-dashboard.js:3275, static/js/cs/as-dashboard.js:3284 |  | frontend/as_board/date-inputs.ts, frontend/as_board/installer-menu.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-construction-worker-row | static/js/cs/as-dashboard.js:366, static/js/cs/as-dashboard.js:3202, static/js/cs/as-dashboard.js:3209, static/js/cs/as-dashboard.js:3230, static/js/cs/as-dashboard.js:3268 |  | frontend/as_board/installer-menu.ts, frontend/as_board/installers.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-construction-worker-edit | static/js/cs/as-dashboard.js:373, static/js/cs/as-dashboard.js:3257 |  | frontend/as_board/installer-menu.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js [data-seg] | static/js/cs/as-dashboard.js:659 |  | frontend/as_board/availability.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js [data-act] | static/js/cs/as-dashboard.js:666 |  | frontend/as_board/availability.ts, frontend/as_board/drawing-request.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .erp-as-avail-chip | static/js/cs/as-dashboard.js:693 |  | frontend/as_board/availability.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .erp-as-date-tile | static/js/cs/as-dashboard.js:884, static/js/cs/as-dashboard.js:906 |  | frontend/as_board/date-tiles.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .erp-as-mobile-card | static/js/cs/as-dashboard.js:908 |  | frontend/as_board/date-tiles.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js td | static/js/cs/as-dashboard.js:912 |  | frontend/as_board/date-tiles.ts (erp-as-visit-cell--set) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .erp-pro-order-card__row | static/js/cs/as-dashboard.js:913 |  | frontend/as_board/apply-response.ts, frontend/as_board/date-tiles.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js details.erp-as-mobile-card__detail | static/js/cs/as-dashboard.js:1209 |  | frontend/as_board/card-lazy.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-card-lazy-retry | static/js/cs/as-dashboard.js:1216 |  | frontend/as_board/card-lazy.ts | 시험 tests/frontend/as_board/lists.test.ts |
| as-dashboard.js [data-as-card-lazy] | static/js/cs/as-dashboard.js:1218 |  | frontend/as_board/card-lazy.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .erp-as-billing-badge[data-billing-filter] | static/js/cs/as-dashboard.js:1246, static/js/cs/as-dashboard.js:1253 |  | frontend/as_board/billing.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-tl-cell | static/js/cs/as-dashboard.js:1266 |  | frontend/as_board/timeline-cell.ts, frontend/as_board/timeline.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js a, input, select, textarea | static/js/cs/as-dashboard.js:1268 |  | frontend/as_board/timeline.ts (a, input, select, textarea) | 시험 tests/frontend/as_board/timeline.test.ts |
| as-dashboard.js button | static/js/cs/as-dashboard.js:1269 |  | frontend/as_board/timeline.ts (.as-tl-cell__expand, .as-tl-cell__empty) | 시험 tests/frontend/as_board/timeline.test.ts |
| as-dashboard.js .as-tl-cell__expand, .as-tl-cell__empty | static/js/cs/as-dashboard.js:1270 |  | frontend/as_board/timeline-cell.ts, frontend/as_board/timeline.ts | 시험 tests/frontend/as_board/timeline.test.ts |
| as-dashboard.js tr[data-order-id] | static/js/cs/as-dashboard.js:1272 |  | frontend/as_board/apply-response.ts, frontend/as_board/cancel.ts 등 10곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .erp-pro-table-wrapper | static/js/cs/as-dashboard.js:1287 |  | frontend/as_board/timeline.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart-seg__btn | static/js/cs/as-dashboard.js:1439 |  | frontend/as_board/round-chart.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart | static/js/cs/as-dashboard.js:1442, static/js/cs/as-dashboard.js:1522, static/js/cs/as-dashboard.js:2043, static/js/cs/as-dashboard.js:2074, static/js/cs/as-dashboard.js:2093, static/js/cs/as-dashboard.js:2116, static/js/cs/as-dashboard.js:2150 |  | frontend/as_board/billing-decision.ts, frontend/as_board/billing.ts 등 9곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart-verdict-btn | static/js/cs/as-dashboard.js:1454 |  | frontend/as_board/round-chart.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-tl-item__delete | static/js/cs/as-dashboard.js:1483 |  | frontend/as_board/log-edit.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-tl-item | static/js/cs/as-dashboard.js:1485, static/js/cs/as-dashboard.js:1574, static/js/cs/as-dashboard.js:1745, static/js/cs/as-dashboard.js:1772, static/js/cs/as-dashboard.js:1915, static/js/cs/as-dashboard.js:1957, static/js/cs/as-dashboard.js:2073, static/js/cs/as-dashboard.js:2084, static/js/cs/as-dashboard.js:2092, static/js/cs/as-dashboard.js:2115 |  | frontend/as_board/chart-dock.ts, frontend/as_board/chart-files.ts 등 4곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-timeline, .as-rchart | static/js/cs/as-dashboard.js:1486, static/js/cs/as-dashboard.js:1575, static/js/cs/as-dashboard.js:1631, static/js/cs/as-dashboard.js:1712 |  | frontend/as_board/billing-decision.ts, frontend/as_board/billing.ts 등 5곳 | 시험 tests/frontend/as_board/billing.test.ts |
| as-dashboard.js .as-timeline__stream | static/js/cs/as-dashboard.js:1600 |  | frontend/as_board/billing-decision.ts, frontend/as_board/log-edit.ts 등 3곳 | 시험 tests/frontend/as_board/timeline.test.ts |
| as-dashboard.js .as-timeline__anchor | static/js/cs/as-dashboard.js:1601 |  | frontend/as_board/log-edit.ts | 시험 tests/frontend/as_board/timeline.test.ts |
| as-dashboard.js .as-fault-toggle | static/js/cs/as-dashboard.js:1683 |  | frontend/as_board/round-chart.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-billing-edit | static/js/cs/as-dashboard.js:1710 |  | frontend/as_board/billing.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-timeline__header, .as-rchart-head | static/js/cs/as-dashboard.js:1713 |  | frontend/as_board/billing.ts | 시험 tests/frontend/as_board/billing.test.ts |
| as-dashboard.js .as-billing-cancel | static/js/cs/as-dashboard.js:1737 |  | frontend/as_board/billing.ts | 누르기 as_board_all |
| as-dashboard.js .as-billing-form | static/js/cs/as-dashboard.js:1738, static/js/cs/as-dashboard.js:2257 |  | frontend/as_board/billing.ts, frontend/as_board/quick-add.ts | 누르기 as_board_all |
| as-dashboard.js .as-tl-item__edit | static/js/cs/as-dashboard.js:1743 |  | frontend/as_board/log-edit.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-tl-item__edit-cancel | static/js/cs/as-dashboard.js:1770 |  | frontend/as_board/log-edit.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart-dock__pick | static/js/cs/as-dashboard.js:1864 |  | frontend/as_board/chart-dock.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-timeline__quick-add | static/js/cs/as-dashboard.js:1866, static/js/cs/as-dashboard.js:1999, static/js/cs/as-dashboard.js:2253, static/js/cs/as-dashboard.js:2267 |  | frontend/as_board/chart-dock.ts, frontend/as_board/quick-add.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart-dock | static/js/cs/as-dashboard.js:1912 |  | frontend/as_board/chart-dock.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart-row__stage | static/js/cs/as-dashboard.js:1914 |  | frontend/as_board/chart-dock.ts, frontend/as_board/row-stage.ts | 시험 tests/frontend/as_board/chart-photos.test.ts |
| as-dashboard.js .as-rchart-dock__file | static/js/cs/as-dashboard.js:1997 |  | frontend/as_board/chart-dock.ts, frontend/as_board/quick-add.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-tl-item__attach | static/js/cs/as-dashboard.js:2071 |  | frontend/as_board/row-stage.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart-row__stage-pick | static/js/cs/as-dashboard.js:2082 |  | frontend/as_board/row-stage.ts | 시험 tests/frontend/as_board/chart-photos.test.ts |
| as-dashboard.js .as-rchart-row__stage-send | static/js/cs/as-dashboard.js:2089 |  | frontend/as_board/row-stage.ts | 시험 tests/frontend/as_board/chart-photos.test.ts |
| as-dashboard.js .as-rchart-row__stage-cancel | static/js/cs/as-dashboard.js:2090 |  | frontend/as_board/row-stage.ts | 시험 tests/frontend/as_board/chart-photos.test.ts |
| as-dashboard.js .as-kind-flip | static/js/cs/as-dashboard.js:2146 |  | frontend/as_board/chart-files.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart-file-wrap | static/js/cs/as-dashboard.js:2149, static/js/cs/as-dashboard.js:2188, static/js/cs/as-dashboard.js:2213 |  | frontend/as_board/chart-files.ts, frontend/as_board/row-stage.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-attach-nudge | static/js/cs/as-dashboard.js:2185 |  | frontend/as_board/chart-files.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart-row__files | static/js/cs/as-dashboard.js:2189, static/js/cs/as-dashboard.js:2208, static/js/cs/as-dashboard.js:2214, static/js/cs/as-dashboard.js:2235 |  | frontend/as_board/chart-files.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-rchart-file-wrap[draggable="true"] | static/js/cs/as-dashboard.js:2201 |  | frontend/as_board/chart-files.ts ([draggable="true"]) | 시험 tests/frontend/as_board/chart-files.test.ts |
| as-dashboard.js .as-rchart-file | static/js/cs/as-dashboard.js:2233 |  | frontend/as_board/chart-files.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-tl-item__edit-form | static/js/cs/as-dashboard.js:2255, static/js/cs/as-dashboard.js:2269 |  | frontend/as_board/log-edit.ts, frontend/as_board/quick-add.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-timeline__text | static/js/cs/as-dashboard.js:2263 |  | frontend/as_board/log-edit.ts, frontend/as_board/quick-add.ts 등 4곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-tl-preset | static/js/cs/as-dashboard.js:2277 |  | frontend/as_board/quick-add.ts | 시험 tests/frontend/as_board/timeline.test.ts |
| as-dashboard.js .as-timeline | static/js/cs/as-dashboard.js:2279, static/js/cs/as-dashboard.js:2301 |  | frontend/as_board/billing-decision.ts, frontend/as_board/billing.ts 등 5곳 | 시험 tests/frontend/as_board/timeline.test.ts |
| as-dashboard.js .as-timeline__more | static/js/cs/as-dashboard.js:2298 |  | frontend/as_board/timeline.ts | 시험 tests/frontend/as_board/timeline.test.ts |
| as-dashboard.js .as-tl-expand-body | static/js/cs/as-dashboard.js:2302 |  | frontend/as_board/timeline.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .erp-as-mobile-card__content | static/js/cs/as-dashboard.js:2303 |  | frontend/as_board/timeline.ts | 누르기 as_board_all, 화면 as_board_screens_phone |
| as-dashboard.js .as-sales-delivery-btn | static/js/cs/as-dashboard.js:2330 |  | frontend/as_board/marks.ts, frontend/as_board/sales-delivery.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .js-as-drift-relink, .js-as-drift-ack, .js-as-drift-unlink | static/js/cs/as-dashboard.js:2430 |  | frontend/as_board/schedule-link.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js [data-sort] | static/js/cs/as-dashboard.js:2667 |  | frontend/as_board/search.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .find-schedule-btn | static/js/cs/as-dashboard.js:2675 |  | frontend/as_board/nearby.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .js-as-schedule-link | static/js/cs/as-dashboard.js:2736 |  | frontend/as_board/nearby.ts, frontend/as_board/search-results.ts | 누르기 as_board_all |
| as-dashboard.js .list-group-item | static/js/cs/as-dashboard.js:2742 |  | frontend/as_board/nearby.ts | 누르기 as_board_all |
| as-dashboard.js .schedule-map-btn | static/js/cs/as-dashboard.js:2797 |  | frontend/as_board/nearby.ts | 누르기 as_board_all |
| as-dashboard.js .as-photos-btn | static/js/cs/as-dashboard.js:3008 |  | frontend/as_board/attachment-modal.ts, frontend/as_board/marks.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .col-12 | static/js/cs/as-dashboard.js:3085 |  | frontend/as_board/upload-cards.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-btn-remove-construction-worker, .as-btn-load-saved-worker | static/js/cs/as-dashboard.js:3201 |  | frontend/as_board/installer-menu.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-construction-worker-input | static/js/cs/as-dashboard.js:3207, static/js/cs/as-dashboard.js:3221 |  | frontend/as_board/installer-menu.ts, frontend/as_board/installers.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-construction-worker-view | static/js/cs/as-dashboard.js:3228 |  | frontend/as_board/installer-menu.ts, frontend/as_board/installers.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-btn-add-construction-worker | static/js/cs/as-dashboard.js:3240 |  | frontend/as_board/installer-menu.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-construction-worker-actions-row | static/js/cs/as-dashboard.js:3247 |  | frontend/as_board/installer-menu.ts, frontend/as_board/installers.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-btn-load-saved-worker | static/js/cs/as-dashboard.js:3254 |  | frontend/as_board/installer-menu.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-btn-remove-construction-worker | static/js/cs/as-dashboard.js:3263 |  | frontend/as_board/installer-menu.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js button, input | static/js/cs/as-dashboard.js:3276 |  | frontend/as_board/installer-menu.ts (.as-construction-worker-list) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-pending-btn | static/js/cs/as-dashboard.js:3292 |  | frontend/as_board/mark-clicks.ts, frontend/as_board/marks.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .as-blueprint-checkbox | static/js/cs/as-dashboard.js:3324 |  | frontend/as_board/mark-clicks.ts, frontend/as_board/marks.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js [data-as-clear-choice] | static/js/cs/as-dashboard.js:3492 |  | frontend/as_board/clear-dialog.ts | 누르기 as_board_all |
| as-dashboard.js .erp-as-date-tile__input | static/js/cs/as-dashboard.js:3649 |  | frontend/as_board/date-inputs.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js [data-as-move-close] | static/js/cs/as-dashboard.js:3661 |  | frontend/as_board/move-notice.ts | 누르기 as_board_all |
| as-dashboard.js .erp-as-sd-cell | static/js/cs/as-dashboard.js:3718 |  | frontend/as_board/sales-delivery-assign.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .js-as-sd-open | static/js/cs/as-dashboard.js:3913 |  | frontend/as_board/sales-delivery-window.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js [data-sd-sort] | static/js/cs/as-dashboard.js:3948 |  | frontend/as_board/sales-delivery-window.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .js-as-sd-pick | static/js/cs/as-dashboard.js:3957 |  | frontend/as_board/sales-delivery-assign.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js .js-as-sd-parcel | static/js/cs/as-dashboard.js:3990 |  | frontend/as_board/sales-delivery-assign.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js #as-push-confirm-selected input[type="checkbox"] | static/js/cs/as-push-confirm.js:140 |  | frontend/as_board/push-files.ts (#as-push-confirm-selected input[type="checkbox"]) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js .as-push-confirm__file | static/js/cs/as-push-confirm.js:143, static/js/cs/as-push-confirm.js:156, static/js/cs/as-push-confirm.js:187 |  | frontend/as_board/push-files.ts | 누르기 as_board_all |
| as-push-confirm.js #as-push-confirm-files input[type="checkbox"] | static/js/cs/as-push-confirm.js:153 |  | frontend/as_board/push-files.ts (#as-push-confirm-files input[type="checkbox"]) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js #as-push-confirm-selected .as-push-confirm__file | static/js/cs/as-push-confirm.js:165, static/js/cs/as-push-confirm.js:174 |  | frontend/as_board/push-files.ts (#as-push-confirm-selected .as-push-confirm__file) | 누르기 as_board_all |
| as-push-confirm.js #as-push-confirm-selected | static/js/cs/as-push-confirm.js:171 |  | frontend/as_board/push-files.ts (#as-push-confirm-selected) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js .as-push-confirm__nudge | static/js/cs/as-push-confirm.js:183 |  | frontend/as_board/push-files.ts | 누르기 as_board_all |
| as-push-confirm.js #as-push-confirm-send | static/js/cs/as-push-confirm.js:196 |  | frontend/as_board/push-confirm.ts (#as-push-confirm-send) | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-reintake-sheet.js [data-as-reintake-open] | static/js/cs/as-reintake-sheet.js:300 |  | frontend/as_board/reintake-sheet.ts | 누르기 as_board_all, 화면 as_board_screens_phone |
| as-reintake-sheet.js # | static/js/cs/as-reintake-sheet.js:306 |  | frontend/as_board/reintake-sheet.ts (SHEET_ID) | 시험 tests/frontend/as_board/reintake-sheet.test.ts |
| as-reintake-sheet.js [data-as-reintake-billing] | static/js/cs/as-reintake-sheet.js:308 |  | frontend/as_board/reintake-sheet.ts, frontend/as_board/reintake-submit.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-reintake-sheet.js [data-as-reintake-photo] | static/js/cs/as-reintake-sheet.js:322 |  | frontend/as_board/reintake-sheet.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-reintake-sheet.js [data-as-reintake-submit] | static/js/cs/as-reintake-sheet.js:329 |  | frontend/as_board/reintake-sheet.ts, frontend/as_board/reintake-submit.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-reintake-sheet.js [data-as-reintake-files] | static/js/cs/as-reintake-sheet.js:336 |  | frontend/as_board/reintake-sheet.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-kind-toggle.js .foms-as-kind button[data-as-kind] | static/js/foms/as-kind-toggle.js:37 |  | 뺌: 모든 화면에 실리는 스크립트라 공용 틀(21번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| as-kind-toggle.js .foms-as-kind | static/js/foms/as-kind-toggle.js:39 |  | 뺌: 모든 화면에 실리는 스크립트라 공용 틀(21번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| tablet-as-compare.js .foms-as-compare-card | static/js/foms/tablet-as-compare.js:53 |  | frontend/as_board/tablet-compare.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet-as-compare.js .foms-as-compare-visit__datewrap | static/js/foms/tablet-as-compare.js:131 |  | frontend/as_board/tablet-compare.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet-as-compare.js .foms-as-compare-reschedule | static/js/foms/tablet-as-compare.js:141 |  | frontend/as_board/tablet-compare.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet-as-compare.js .foms-as-compare-complete | static/js/foms/tablet-as-compare.js:147 |  | frontend/as_board/tablet-compare.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-drift-banner.js .foms-as-drift-banner | static/js/orders/as-drift-banner.js:98 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-as-cancel.js .modal | static/js/orders/erp-as-cancel.js:41 |  | frontend/as_board/as-end.ts (closeHostModal) | 누르기 as_board_all, 화면 as_board_screens_pc |
| erp-as-close-no-visit.js [data-order-id] | static/js/orders/erp-as-close-no-visit.js:31 |  | frontend/as_board/close-no-visit.ts, frontend/as_board/apply-response.ts 등 10곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| erp-as-close-no-visit.js .modal | static/js/orders/erp-as-close-no-visit.js:58 |  | frontend/as_board/as-end.ts (closeHostModal) | 누르기 as_board_all, 화면 as_board_screens_pc |
| erp-order-as-rounds.js [data-as-round-file] | static/js/orders/erp-order-as-rounds.js:129 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |

## JS 붙이는 표지 (25)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-dashboard-columns.js data-as-resize-bound | static/js/cs/as-dashboard-columns.js:147 |  | frontend/as_board/columns.ts | 화면 as_board_screens_pc, 누르기 as_board_all |
| as-dashboard.js data-foms-erp-no-shell | static/js/cs/as-dashboard.js:1719, static/js/cs/as-dashboard.js:1750 |  | frontend/as_board/billing.ts, frontend/as_board/log-edit.ts 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-saved-value | static/js/cs/as-dashboard.js:259, static/js/cs/as-dashboard.js:3680 |  | frontend/as_board/date-inputs.ts, frontend/as_board/installers.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-highlight-applied | static/js/cs/as-dashboard.js:544 |  | frontend/as_board/highlight.ts | 시험 tests/frontend/as_board/timeline.test.ts |
| as-dashboard.js data-avail-days | static/js/cs/as-dashboard.js:603 |  | frontend/as_board/availability.ts, templates/as_board/pc_table.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-avail-time | static/js/cs/as-dashboard.js:604 |  | frontend/as_board/availability.ts, templates/as_board/pc_table.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-avail-note | static/js/cs/as-dashboard.js:605 |  | frontend/as_board/availability.ts, templates/as_board/pc_table.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-for-order | static/js/cs/as-dashboard.js:700 |  | frontend/as_board/availability.ts, frontend/as_board/drawing-request-window.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-sales-delivery-active | static/js/cs/as-dashboard.js:730 |  | frontend/as_board/marks.ts, templates/as_board/round_chart.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-as-pending | static/js/cs/as-dashboard.js:745, static/js/cs/as-dashboard.js:768, static/js/cs/as-dashboard.js:801 |  | frontend/as_board/marks.ts, templates/as_board/pc_table.html 등 4곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-order-id | static/js/cs/as-dashboard.js:800, static/js/cs/as-dashboard.js:1278 |  | frontend/as_board/installers.ts, frontend/as_board/marks.ts 등 11곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-loading | static/js/cs/as-dashboard.js:1137, static/js/cs/as-dashboard.js:1152, static/js/cs/as-dashboard.js:1170, static/js/cs/as-dashboard.js:1183, static/js/cs/as-dashboard.js:1195, static/js/cs/as-dashboard.js:1298 |  | frontend/as_board/card-lazy.ts, frontend/as_board/pc-table.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-loaded | static/js/cs/as-dashboard.js:1182, static/js/cs/as-dashboard.js:1220 |  | frontend/as_board/card-lazy.ts | 화면 as_board_screens_phone, 누르기 as_board_all |
| as-dashboard.js data-busy | static/js/cs/as-dashboard.js:1462, static/js/cs/as-dashboard.js:1476, static/js/cs/as-dashboard.js:1491, static/js/cs/as-dashboard.js:1507, static/js/cs/as-dashboard.js:1525, static/js/cs/as-dashboard.js:1566, static/js/cs/as-dashboard.js:1582, static/js/cs/as-dashboard.js:1610, static/js/cs/as-dashboard.js:1643, static/js/cs/as-dashboard.js:1676, static/js/cs/as-dashboard.js:1688, static/js/cs/as-dashboard.js:1703 |  | frontend/as_board/as-end.ts, frontend/as_board/billing-decision.ts 등 3곳 | 누르기 as_board_all |
| as-dashboard.js data-billing-type | static/js/cs/as-dashboard.js:1655 |  | frontend/as_board/billing-decision.ts, templates/as_board/round_chart.html 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-skip-blur-save | static/js/cs/as-dashboard.js:3203, static/js/cs/as-dashboard.js:3213 |  | frontend/as_board/installer-menu.ts | 누르기 as_board_all |
| as-dashboard.js data-foms-no-autodismiss | static/js/cs/as-dashboard.js:3458, static/js/cs/as-dashboard.js:3542 |  | frontend/as_board/clear-dialog.ts, frontend/as_board/move-notice.ts 등 3곳 | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-as-moverow | static/js/cs/as-dashboard.js:3540 |  | frontend/as_board/move-notice.ts | 누르기 as_board_all |
| as-dashboard.js data-as-move-close | static/js/cs/as-dashboard.js:3565 |  | frontend/as_board/move-notice.ts | 누르기 as_board_all |
| as-dashboard.js data-as-date-bound | static/js/cs/as-dashboard.js:3671 |  | frontend/as_board/date-inputs.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-dashboard.js data-as-worker-init | static/js/cs/as-dashboard.js:3679 |  | frontend/as_board/date-inputs.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-camera-bar.js data-foms-as-camera-bound | static/js/foms/as-camera-bar.js:14 |  | frontend/as_board/camera-bar.ts | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as-receive-draft.js data-as-draft-bound | static/js/orders/as-receive-draft.js:178 |  | 뺌: 주문 고치기 화면의 것이라 주문 구역(20번) 몫 | 계획서 1절 · 경계 표(as-visits-boundary.tsv) |
| erp-as-cancel.js data-busy | static/js/orders/erp-as-cancel.js:120 |  | frontend/as_board/as-end.ts, frontend/as_board/billing-decision.ts 등 3곳 | 누르기 as_board_all |
| erp-as-close-no-visit.js data-busy | static/js/orders/erp-as-close-no-visit.js:139 |  | frontend/as_board/as-end.ts, frontend/as_board/billing-decision.ts 등 3곳 | 누르기 as_board_all |

## JS 부르는 주소 (22)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-dashboard.js /api/erp/shipment-settings | static/js/cs/as-dashboard.js:277 |  | frontend/as_board/installers.ts, frontend/as_board/reintake-sheet.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js /erp/as?${queryString} | static/js/cs/as-dashboard.js:426 |  | frontend/as_board/config.ts, frontend/as_board/reintake-submit.ts | 누르기 as_board_all, 답 as_board_read |
| as-dashboard.js /erp/as | static/js/cs/as-dashboard.js:426 |  | frontend/as_board/card-lazy.ts, frontend/as_board/config.ts 등 7곳 | 누르기 as_board_all, 답 as_board_read |
| as-dashboard.js /api/update_order_field | static/js/cs/as-dashboard.js:556, static/js/cs/as-dashboard.js:617, static/js/cs/as-dashboard.js:1049, static/js/cs/as-dashboard.js:3300 |  | frontend/as_board/availability.ts, frontend/as_board/date-fields.ts 등 5곳 | 누르기 as_board_all |
| as-dashboard.js /erp/as/card-detail/ | static/js/cs/as-dashboard.js:1172 |  | frontend/as_board/card-lazy.ts, templates/as_board/card_detail.html | 누르기 as_board_all, 답 as_board_read |
| as-dashboard.js /erp/as/timeline/ | static/js/cs/as-dashboard.js:1292, static/js/cs/as-dashboard.js:1422, static/js/cs/as-dashboard.js:2316 |  | frontend/as_board/timeline.ts | 누르기 as_board_all, 답 as_board_read |
| as-dashboard.js /api/orders/ | static/js/cs/as-dashboard.js:1465, static/js/cs/as-dashboard.js:1495, static/js/cs/as-dashboard.js:1528, static/js/cs/as-dashboard.js:1585, static/js/cs/as-dashboard.js:1646, static/js/cs/as-dashboard.js:1691, static/js/cs/as-dashboard.js:2125, static/js/cs/as-dashboard.js:2157, static/js/cs/as-dashboard.js:2393, static/js/cs/as-dashboard.js:2959, static/js/cs/as-dashboard.js:2984, static/js/cs/as-dashboard.js:3696 |  | frontend/as_board/as-end.ts, frontend/as_board/attachments.ts 등 16곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js /edit/${esc | static/js/cs/as-dashboard.js:2518 |  | frontend/as_board/drawing-request-send.ts, frontend/as_board/search-results.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js /api/orders/nearby?${params.toString | static/js/cs/as-dashboard.js:2611 |  | frontend/as_board/sales-delivery-window.ts, frontend/as_board/search.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-dashboard.js /edit/... | static/js/cs/as-dashboard.js:2729 |  | 뺌: 주석이라 요소가 아님 | 옛 파일의 그 줄을 읽어 확인 |
| as-dashboard.js /api/orders/nearby? | static/js/cs/as-dashboard.js:3882 |  | frontend/as_board/sales-delivery-window.ts, frontend/as_board/search.ts 등 3곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-finish-ask.js /api/orders/ | static/js/cs/as-finish-ask.js:26 |  | frontend/as_board/finish-ask.ts, frontend/as_board/as-end.ts 등 16곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-push-confirm.js /api/channel/push-manual | static/js/cs/as-push-confirm.js:130 |  | frontend/as_board/push-confirm.ts | 시험 tests/frontend/as_board/confirm-push.test.ts |
| as-push-confirm.js /api/channel/push-preview?order_id= | static/js/cs/as-push-confirm.js:254 |  | frontend/as_board/push-confirm.ts | 누르기 as_board_all |
| as-reintake-sheet.js /api/erp/shipment-settings | static/js/cs/as-reintake-sheet.js:131 |  | frontend/as_board/reintake-sheet.ts, frontend/as_board/installers.ts | 누르기 as_board_all, 화면 as_board_screens_pc |
| as-reintake-sheet.js /erp/as? | static/js/cs/as-reintake-sheet.js:199 |  | frontend/as_board/reintake-submit.ts, frontend/as_board/config.ts | 누르기 as_board_all, 답 as_board_read |
| as-reintake-sheet.js /api/orders/ | static/js/cs/as-reintake-sheet.js:268 |  | templates/as_board/reintake_sheet.html, frontend/as_board/reintake-submit.ts 등 16곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| tablet-as-compare.js /api/update_order_field | static/js/foms/tablet-as-compare.js:100 |  | frontend/as_board/tablet-compare.ts, frontend/as_board/availability.ts 등 5곳 | 누르기 as_board_all |
| as-drift-banner.js /api/update_order_field | static/js/orders/as-drift-banner.js:69 |  | frontend/as_board/availability.ts, frontend/as_board/date-fields.ts 등 5곳 | 누르기 as_board_all |
| as-drift-banner.js /api/orders/ | static/js/orders/as-drift-banner.js:83 |  | frontend/as_board/as-end.ts, frontend/as_board/attachments.ts 등 16곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| erp-as-cancel.js /api/orders/ | static/js/orders/erp-as-cancel.js:123 |  | frontend/as_board/as-end.ts, frontend/as_board/attachments.ts 등 16곳 | 누르기 as_board_all, 화면 as_board_screens_pc |
| erp-as-close-no-visit.js /api/orders/ | static/js/orders/erp-as-close-no-visit.js:142 |  | frontend/as_board/as-end.ts, frontend/as_board/attachments.ts 등 16곳 | 누르기 as_board_all, 화면 as_board_screens_pc |

## JS 내보내는 신호 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-dashboard.js foms:as-pc-table-loaded | static/js/cs/as-dashboard.js:1148 |  | frontend/as_board/pc-table.ts (foms:as-pc-table-loaded) | 시험 tests/frontend/as_board/lists.test.ts |

## JS 기억해 두는 값 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-dashboard.js fomsAsRchartType | static/js/cs/as-dashboard.js:1402, static/js/cs/as-dashboard.js:1447 |  | frontend/as_board/round-chart.ts (fomsAsRchartType) | 시험 tests/frontend/as_board/round-chart.test.ts |

## 화면이 넘기는 주소 (2)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as_dashboard_body.html data-as-reintake-url | templates/cs/partials/as_dashboard_body.html | {{ url_for('order_edit.edit_order', order_id=r.id) }}?open=erp-order&amp;as_reintake=1 | templates/as_board/pc_table.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |
| as_round_chart.html data-file-url | templates/cs/partials/as_round_chart.html | {{ f.view_url }} | templates/as_board/round_chart_round.html | 화면 as_board_screens_pc, 화면 as_board_screens_phone |

## 설정 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| FOMS_V3_AS_THUMB_ENABLED | foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/photos.py (FOMS_V3_AS_THUMB_ENABLED) | 시험 tests/areas/as_board/test_list_queries_same.py |

## DB 칸 (61)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/cs/as_orders.py, foms/services/as_dashboard_display.py, foms/services/orders/as_cycle_service.py, foms/services/orders/audit_as_axis_drift.py, foms/services/orders/cs_complete_service.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/linked_orders.py, foms/areas/as_board/queries/page_orders.py 등 4곳 | 답 as_board_read, 누르기 as_board_all |
| orders.received_date | foms/api/cs/as_orders.py, foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/routes/register_run.py, foms/areas/as_visits/service/cycle_register.py 등 3곳 | 시험 tests/areas/as_visits/test_cycle_same.py, 시험 tests/areas/as_visits/test_register_same.py |
| orders.status | foms/api/cs/as_orders.py, foms/api/cs/complete.py, foms/services/as_dashboard_display.py, foms/services/orders/as_cycle_service.py, foms/services/orders/audit_as_axis_drift.py, foms/services/orders/cs_complete_service.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| orders.deleted_at | foms/api/cs/as_orders.py, foms/api/cs/complete.py, foms/services/as_dashboard_display.py, foms/services/orders/audit_as_axis_drift.py, foms/services/orders/cs_complete_service.py |  | foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| orders.scheduled_date | foms/api/cs/as_orders.py, foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| orders.as_received_date | foms/api/cs/as_orders.py, foms/services/orders/as_cycle_cancel.py, foms/services/orders/as_cycle_service.py, foms/services/orders/audit_as_axis_drift.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/page_orders.py | 답 as_board_read, 누르기 as_board_all |
| orders.as_completed_date | foms/api/cs/as_orders.py, foms/services/as_dashboard_helpers.py, foms/services/orders/as_cycle_cancel.py, foms/services/orders/as_cycle_service.py, foms/services/orders/audit_as_axis_drift.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/expr.py, foms/areas/as_board/queries/page_orders.py | 답 as_board_read, 누르기 as_board_all |
| orders.shipping_scheduled_date | foms/api/cs/as_orders.py, foms/services/orders/as_cycle_cancel.py, foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/routes/register_run.py, foms/areas/as_visits/service/cycle_cancel.py 등 4곳 | 시험 tests/areas/as_visits/test_cycle_same.py, 시험 tests/areas/as_visits/test_register_same.py |
| orders.structured_data | foms/api/cs/as_orders.py, foms/services/as_dashboard_display.py, foms/services/as_dashboard_helpers.py, foms/services/orders/as_cycle_service.py, foms/services/orders/cs_complete_service.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/expr.py, foms/areas/as_board/queries/page_orders.py | 답 as_board_read, 누르기 as_board_all |
| orders.mutation_version | foms/api/cs/as_orders.py |  | foms/areas/as_visits/routes/register.py | 답 as_visits_write |
| orders.erp_construction_date | foms/api/cs/as_orders.py, foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| orders.customer_name | foms/services/as_dashboard_display.py, foms/services/as_dashboard_helpers.py |  | foms/areas/as_board/queries/expr.py, foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| orders.created_at | foms/services/as_dashboard_display.py, foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/service/cycle_run.py | 답 as_visits_write |
| orders.partner_org_id | foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| order_attachments.id | foms/services/as_dashboard_display.py, foms/services/orders/as_upload_anchor.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_visits/service/upload_anchor.py | 시험 tests/areas/as_visits/test_upload_anchor_same.py |
| order_attachments.order_id | foms/services/as_dashboard_display.py, foms/services/orders/as_upload_anchor.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/attachments.py, foms/areas/as_board/queries/photos.py 등 3곳 | 답 as_board_read, 누르기 as_board_all |
| order_attachments.filename | foms/services/as_dashboard_display.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/attachments.py, foms/areas/as_board/queries/photos.py | 답 as_board_read, 누르기 as_board_all |
| order_attachments.file_type | foms/services/as_dashboard_display.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/attachments.py, foms/areas/as_board/queries/photos.py | 답 as_board_read, 누르기 as_board_all |
| order_attachments.category | foms/services/as_dashboard_display.py, foms/services/orders/as_upload_anchor.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/attachments.py, foms/areas/as_board/queries/photos.py 등 3곳 | 답 as_board_read, 누르기 as_board_all |
| order_attachments.storage_key | foms/services/as_dashboard_display.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/attachments.py, foms/areas/as_board/queries/photos.py | 답 as_board_read, 누르기 as_board_all |
| order_attachments.thumbnail_key | foms/services/as_dashboard_display.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/attachments.py, foms/areas/as_board/queries/photos.py | 답 as_board_read, 누르기 as_board_all |
| order_attachments.created_at | foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/photos.py | 답 as_board_read, 누르기 as_board_all |
| order_attachments.deleted_at | foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/photos.py (OrderAttachment) | 시험 tests/areas/as_board/test_list_queries_same.py |
| order_schedule_dates.id | foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| order_schedule_dates.order_id | foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| order_schedule_dates.kind | foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| order_schedule_dates.date | foms/services/as_dashboard_display.py |  | foms/areas/as_board/queries/linked_orders.py | 답 as_board_read, 누르기 as_board_all |
| orders.phone | foms/services/as_dashboard_helpers.py |  | foms/areas/as_board/queries/expr.py | 답 as_board_read, 누르기 as_board_all |
| orders.address | foms/services/as_dashboard_helpers.py |  | foms/areas/as_board/queries/expr.py | 답 as_board_read, 누르기 as_board_all |
| orders.manager_name | foms/services/as_dashboard_helpers.py |  | foms/areas/as_board/queries/expr.py | 답 as_board_read, 누르기 as_board_all |
| orders.as_axis_status | foms/services/as_dashboard_helpers.py, foms/services/orders/as_cycle_service.py, foms/services/orders/audit_as_axis_drift.py |  | foms/areas/as_board/queries/expr.py | 답 as_board_read, 누르기 as_board_all |
| order_events.id | foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/service/cycle_run.py | 답 as_visits_write |
| order_events.order_id | foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/service/cycle_run.py | 답 as_visits_write |
| order_events.event_type | foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/service/cycle_run.py | 답 as_visits_write |
| order_events.payload | foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/service/cycle_run.py | 답 as_visits_write |
| order_events.created_by_user_id | foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/service/cycle_run.py | 답 as_visits_write |
| order_events.created_at | foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/service/cycle_run.py | 답 as_visits_write |
| users.id | foms/services/orders/as_cycle_service.py |  | foms/core/access.py, foms/services/erp_display.py 등 7곳 | 답 as_board_read, 누르기 as_board_all |
| users.created_at | foms/services/orders/as_cycle_service.py |  | foms/areas/as_visits/service/cycle_steps.py (User) | 답 as_visits_write |
| order_attachments.as_log_id | foms/services/orders/as_upload_anchor.py, foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/attachments.py, foms/areas/as_visits/service/upload_anchor.py | 답 as_board_read, 누르기 as_board_all |
| order_attachments.sort_order | foms/services/orders/as_upload_anchor.py |  | foms/areas/as_visits/service/upload_anchor.py | 시험 tests/areas/as_visits/test_upload_anchor_same.py |
| order_attachments.user_id | foms/services/orders/as_upload_anchor.py |  | foms/areas/as_visits/service/upload_anchor.py | 시험 tests/areas/as_visits/test_upload_anchor_same.py |
| order_construction_attempts.id | foms/services/orders/cs_complete_service.py |  | 뺌: 주문 단계를 완료로 넘기는 일이라 주문 구역(20번) 몫 | 계획서 1절 · 9절 · 경계 표(as-visits-boundary.tsv) |
| order_construction_attempts.order_id | foms/services/orders/cs_complete_service.py |  | foms/services/construction/undo.py | 시험 tests/domains/test_construction_undo_1222.py |
| order_construction_attempts.status | foms/services/orders/cs_complete_service.py |  | 뺌: 주문 단계를 완료로 넘기는 일이라 주문 구역(20번) 몫 | 계획서 1절 · 9절 · 경계 표(as-visits-boundary.tsv) |
| order_construction_attempts.completed_at | foms/services/orders/cs_complete_service.py |  | 뺌: 주문 단계를 완료로 넘기는 일이라 주문 구역(20번) 몫 | 계획서 1절 · 9절 · 경계 표(as-visits-boundary.tsv) |
| order_construction_attempts.completed_by | foms/services/orders/cs_complete_service.py |  | 뺌: 주문 단계를 완료로 넘기는 일이라 주문 구역(20번) 몫 | 계획서 1절 · 9절 · 경계 표(as-visits-boundary.tsv) |
| order_construction_attempts.is_current | foms/services/orders/cs_complete_service.py |  | foms/services/construction/undo.py | 시험 tests/domains/test_construction_undo_1222.py |
| order_mutation_receipts.id | foms/services/orders/cs_complete_service.py |  | foms/services/orders/revision.py | 답 as_board_read, 누르기 as_board_all |
| order_mutation_receipts.read_receipt_id | foms/services/orders/cs_complete_service.py |  | foms/services/orders/revision.py | 답 as_board_read, 누르기 as_board_all |
| order_mutation_receipts.actor_user_id | foms/services/orders/cs_complete_service.py |  | foms/services/orders/revision.py | 답 as_board_read, 누르기 as_board_all |
| order_mutation_receipts.policy_id | foms/services/orders/cs_complete_service.py |  | foms/services/orders/revision.py | 답 as_board_read, 누르기 as_board_all |
| order_mutation_receipts.idempotency_key | foms/services/orders/cs_complete_service.py |  | foms/services/orders/revision.py | 답 as_board_read, 누르기 as_board_all |
| order_mutation_receipts.scope_hash | foms/services/orders/cs_complete_service.py |  | foms/services/orders/revision.py | 답 as_board_read, 누르기 as_board_all |
| order_mutation_receipts.request_hash | foms/services/orders/cs_complete_service.py |  | foms/services/orders/revision.py | 답 as_board_read, 누르기 as_board_all |
| security_logs.id | foms/services/orders/cs_complete_service.py |  | 뺌: 주문 단계를 완료로 넘기는 일이라 주문 구역(20번) 몫 | 계획서 1절 · 9절 · 경계 표(as-visits-boundary.tsv) |
| security_logs.user_id | foms/services/orders/cs_complete_service.py |  | foms/services/security_log_writer.py, foms/services/shipment/as_recommendation_commit.py | 답 as_board_read, 누르기 as_board_all |
| security_logs.message | foms/services/orders/cs_complete_service.py |  | foms/services/security_log_writer.py, foms/services/shipment/as_recommendation_commit.py | 답 as_board_read, 누르기 as_board_all |
| orders.product | foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/page_search.py | 답 as_board_read, 누르기 as_board_all |
| orders.notes | foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/page_search.py | 답 as_board_read, 누르기 as_board_all |
| order_attachments.as_kind | foms/web/cs/as_dashboard.py |  | foms/areas/as_board/queries/attachments.py | 답 as_board_read, 누르기 as_board_all |
