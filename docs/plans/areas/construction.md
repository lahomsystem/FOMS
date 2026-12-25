# 기능 목록: 시공

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (14)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /erp/as/installer-detail/<int:order_id> | foms/web/cs/as_installer_page.py:57 | 표 order_attachments, orders | foms/areas/as_installer/routes/page.py (erp_as_installer_detail) |  |
| GET /erp/construction/dashboard | foms/web/construction/dashboard.py:145 | 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_inquiry, installer_pay_statements, order_attachments, order_construction_attempts, order_events, order_freelancer_links, order_schedule_dates, orders, production_inspect_photos, system_settings, users | foms/areas/construction_home/routes/page.py (erp_construction_dashboard) |  |
| POST /api/orders/<int:order_id>/construction/start | foms/api/construction/orders.py:191 | 저장 · 표 order_construction_attempts, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/construction_work/routes/start_complete.py (api_construction_start) |  |
| GET /api/orders/<int:order_id>/construction/visit-items | foms/api/construction/item_done.py:134 | 표 orders, users | foms/areas/construction_work/routes/visit_items.py (api_construction_visit_items) |  |
| POST /api/orders/<int:order_id>/construction/complete | foms/api/construction/orders.py:350 | 대기열 push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_construction_attempts, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/construction_work/routes/start_complete.py (api_construction_complete) |  |
| POST /api/orders/<int:order_id>/construction/evidence | foms/api/construction/orders.py:454 | 저장 · 표 order_attachments, order_construction_attempts, order_events, orders, security_logs, users | foms/areas/construction_work/routes/evidence.py (api_construction_evidence) |  |
| DELETE /api/orders/<int:order_id>/construction/evidence | foms/api/construction/orders.py:555 | 저장 · 표 order_events, orders, security_logs, users | foms/areas/construction_work/routes/evidence.py (api_construction_evidence_remove) |  |
| POST /api/orders/<int:order_id>/construction/fail | foms/api/construction/orders.py:702 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_construction_attempts, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/construction_work/routes/fail.py (api_construction_fail) |  |
| POST /api/orders/<int:order_id>/construction/undo | foms/api/construction/undo.py:41 | 대기열 push_for_notification, side_effect · 바깥 channel_client.py · 실시간 · 저장 · 표 domain_side_effect_outbox, installer_pay_statements, notification_events, notification_user_states, notifications, order_construction_attempts, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/construction_work/routes/undo.py (api_construction_undo) |  |
| POST /api/orders/<int:order_id>/as/installer-done | foms/api/cs/as_installer_done.py:125 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_installer/routes/done.py (api_as_installer_done) |  |
| PATCH /api/orders/<int:order_id>/as/installer-done | foms/api/cs/as_installer_done.py:184 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_installer/routes/done.py (api_as_installer_done_patch) |  |
| POST /api/orders/<int:order_id>/as/installer-done/cancel | foms/api/cs/as_installer_done.py:238 | 저장 · 표 order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_installer/routes/done.py (api_as_installer_done_cancel) |  |
| POST /api/orders/<int:order_id>/as/installer-verdict | foms/api/cs/as_installer_verdict.py:189 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/as_installer/routes/verdict.py (api_as_installer_verdict) |  |
| GET /api/as/installer-board | foms/api/cs/as_installer_verdict.py:292 | 표 orders | foms/areas/as_installer/routes/board.py (api_as_installer_board) |  |

## 뒤에서 도는 일 (4)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/notifications/installer_notice_text.py, foms/services/orders/construction_dates.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| auto_advance_production.main | tools/cron/auto_advance_production.py:157 | 닿는 파일 foms/services/orders/construction_dates.py, foms/services/orders/item_construction_done.py, foms/services/orders/items_construction_gate.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/notifications/installer_notice_text.py, foms/services/orders/construction_dates.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| push_sender.send_push_for_notification | foms/services/notifications/push_sender.py:770 | 닿는 파일 foms/services/notifications/installer_notice_text.py, foms/services/orders/construction_dates.py | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |

## 빌려 쓰는 곳 (172)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/channel/channel_integration.py → construction_type.partner_load_date | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_construction_push.is_construction_member | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_construction_push.push_as_room_after_register | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_installer_done.api_as_installer_done | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_installer_done.api_as_installer_done_cancel | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_installer_done.api_as_installer_done_patch | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_installer_verdict.api_as_installer_verdict | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → undo.as_register_hook | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → undo.capture | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → installer_notices.added_names | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → installer_notices.notify_installer_assigned | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → construction_finish_service.asks_finish_on_as_register | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → construction_finish_service.close_before_as_register | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → construction_type.normalize_regional_construction_type | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → construction_type.PARTNER_CONSTRUCTION_TYPE | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → installer_notices.added_names | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → installer_notices.notify_installer_assigned | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → construction_type.normalize_regional_construction_type | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → done_photos.mark_signatures | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → item_construction_done.item_construction_done_undo_response | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_board.AsCompleteDenied | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → as_board.require_as_completer | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → installer_notices.added_names | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → installer_notices.notify_installer_assigned | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → construction_schedule.move_first_date_for_field | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → construction_type.normalize_regional_construction_type | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → items_construction_gate.items_gate_blocks_locked | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → items_construction_gate.items_open_body | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → items_construction_gate.ItemsConstructionOpen | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → items_construction_gate.items_gate_blocks | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → items_construction_gate.items_open_bulk_body | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → items_construction_gate.items_open_response | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → items_construction_gate.order_stage | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → items_construction_gate.ITEMS_CONSTRUCTION_OPEN | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_targets.py → items_construction_gate.items_open_body | foms/api/orders/stage_override_targets.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → items_construction_gate.items_gate_blocks_locked | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → items_construction_gate.items_open_body | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → installer_notices.added_names | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → installer_notices.notify_installer_assigned | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → item_construction_done.item_lines | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → construction_dates.all_construction_dates | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → construction_schedule.ScheduleConflict | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → construction_schedule.ScheduleInputError | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → construction_schedule.confirm_partner_request | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → construction_schedule.finalize_schedule_notifications | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → construction_schedule.one_day_move_applies | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → construction_schedule.revert_to_partner_request | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → construction_schedule.validate_schedule_input | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → construction_schedule.write_construction_schedule | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → installer_notices.added_names | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → installer_notices.notify_installer_assigned | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → as_board.as_worker_names | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → item_construction_done.remaining_summary | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/remake_days.py → item_construction_done.item_lines | foms/areas/completion/service/remake_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/remake_days.py → item_construction_done.order_construction_dates | foms/areas/completion/service/remake_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/work_days.py → construction_visit.VISITED_STATUS | foms/areas/completion/service/work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/work_days.py → construction_visit.names_for_uids | foms/areas/completion/service/work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/schedule.py → item_construction_done.is_split_order | foms/areas/my_tasks/service/schedule.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/schedule.py → item_construction_done.remaining_lines | foms/areas/my_tasks/service/schedule.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → construction.erp_orders_construction_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → as_installer_verdict.as_installer_board_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → construction.erp_construction_page_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/http.py → as_installer.account_as_installer | foms/platform/http.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/http.py → as_tab_access.account_sees_as_tab | foms/platform/http.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → as_installer_done.installer_done_entry | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/menu_choice.py → as_tab_access.account_sees_as_tab | foms/services/common/menu_choice.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/drawing_glance.py → construction_dashboard_display._is_drawing_file_entry | foms/services/construction/drawing_glance.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/my_drawings.py → construction_dashboard_display._preview_item_from_file_entry | foms/services/construction/my_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → as_tab_access.account_sees_as_tab | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → as_board.as_worker_names | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → item_construction_done.remaining_summary | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_remake_days.py → item_construction_done.item_lines | foms/services/cs/completion_remake_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_remake_days.py → item_construction_done.order_construction_dates | foms/services/cs/completion_remake_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → construction_visit.VISITED_STATUS | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → construction_visit.names_for_uids | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → construction_note.note_lines | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → construction_note.note_problem | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → construction_schedule.ScheduleInputError | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → construction_schedule.move_landed | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → construction_schedule.move_preview_day | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → construction_schedule.validate_schedule_input | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_note.NoteInputError | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_note.NoteWrite | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_note.add_construction_note | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_note.finalize_note_notifications | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_note.note_lines | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_schedule.ScheduleConflict | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_schedule.ScheduleInputError | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_schedule.ScheduleWrite | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_schedule.confirm_partner_request | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_schedule.finalize_schedule_notifications | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_schedule.nearest_order_date | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_schedule.validate_schedule_input | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → construction_schedule.write_construction_schedule | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/views.py → construction_notice.param_shown | foms/services/erp_actions/views.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_display.py → construction_dates.pick_nearest_date | foms/services/erp_display.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_display.py → construction_dates.split_date_text | foms/services/erp_display.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → item_construction_view.order_item_done_view | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/as_duty.py → as_installer.AS_INSTALLER_TEAM | foms/services/installer_pay/as_duty.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/as_duty.py → as_installer.account_as_installer | foms/services/installer_pay/as_duty.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/entry_guards.py → item_construction_done.item_lines | foms/services/installer_pay/entry_guards.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/home_card.py → as_installer.account_as_installer | foms/services/installer_pay/home_card.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/order_input.py → construction_dates.split_date_text | foms/services/installer_pay/order_input.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/order_input.py → item_construction_done.item_lines | foms/services/installer_pay/order_input.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/order_input.py → item_construction_done.order_construction_dates | foms/services/installer_pay/order_input.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → installer_notice_text.TITLE_PAY_ANSWERED | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → installer_notice_text.TYPE_PAY_ANSWERED | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → installer_notice_text.TYPE_PAY_INQUIRY | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → installer_notice_text.pay_answer_message | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → installer_notice_text.pay_inquiry_message | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → installer_notice_text.pay_inquiry_title | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → installer_notices._rollback | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → installer_notices._save_and_push | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → installer_notice_text.CONSTRUCTION_HOME | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → installer_notice_text.PAY_INQUIRY_TYPES | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → installer_notice_text.TYPE_ASSIGNED | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → installer_notice_text.TYPE_DAYOFF_DECIDED | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → installer_notice_text.TYPE_DONE | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → installer_notice_text.TYPE_UNDONE | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → installer_notice_text.assigned_day | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → installer_notice_text.construction_home_link | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → installer_notice_text.pay_inquiry_url | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target_shipment.py → installer_notice_text.construction_home_link | foms/services/notifications/link_target_shipment.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → installer_notice_text.PUSH_TYPES | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → installer_notice_text.TYPE_ASSIGNED | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → installer_notice_text.TYPE_PAY_ANSWERED | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → installer_notice_text.assigned_day | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → installer_notice_text.pay_inquiry_url | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → installer_notice_text.push_parts | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_date_sync.py → construction_time_mirror.mirror_construction_time | foms/services/order_date_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → construction_finish_service.close_main_flow | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_round_chart.py → as_installer_done.installer_done_entry | foms/services/orders/as_round_chart.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/board_state_display.py → item_construction_view.partial_board_label | foms/services/orders/board_state_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/board_state_display.py → item_construction_view.partial_visit_closed | foms/services/orders/board_state_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/complete_path_policy.py → construction_dates.remaining_construction_note | foms/services/orders/complete_path_policy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → items_construction_gate.close_remaining_items | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → items_construction_gate.items_gate_blocks | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → items_construction_gate.items_open_body | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_handover_view.py → construction_dates.all_construction_dates | foms/services/orders/drawing_handover_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_policy_tasks.py → construction_dates.all_construction_dates | foms/services/orders/erp_policy_tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_policy_tasks.py → construction_dates.pick_nearest_date | foms/services/orders/erp_policy_tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_policy_tasks.py → construction_dates.split_date_text | foms/services/orders/erp_policy_tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_transition_service.py → items_construction_gate.ItemsConstructionOpen | foms/services/orders/order_transition_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_transition_service.py → items_construction_gate.items_gate_message | foms/services/orders/order_transition_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → item_construction_done.item_lines | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → item_construction_done.order_construction_dates | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → items_construction_gate.close_remaining_items | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → items_construction_gate.items_gate_blocks | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → items_construction_gate.items_open_error | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → item_construction_done.has_done_marks | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/channel_push.py → construction_type.partner_load_date | foms/services/partners/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_groups.py → item_construction_done.item_lines | foms/services/production/date_groups.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pc_view.py → construction_dates.all_construction_dates | foms/services/production/pc_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → as_board.as_worker_names | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → construction_read_model.CONSTRUCTION_ALL_STAGE_CODES | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/separate_rows.py → construction_dates.all_construction_dates | foms/services/production/separate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/sheet_day.py → construction_dates.split_date_text | foms/services/production/sheet_day.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/sheet_day.py → item_construction_done.order_construction_dates | foms/services/production/sheet_day.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/ship_dates.py → construction_dates.all_construction_dates | foms/services/production/ship_dates.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → construction_dates.production_split_note | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → construction_dates.production_split_note | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → as_installer.account_as_installer | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → as_installer.as_installer_for_team | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → as_installer.stored_as_installer | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → construction_dates.all_construction_dates | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → construction_schedule.one_day_move_applies | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → construction_type.normalize_regional_construction_type | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → item_construction_done.blocked_message | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → items_construction_gate.items_gate_blocks_locked | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → items_construction_gate.items_gate_blocks_locked | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → construction_finish_service.OPEN_AS_STATUSES | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → construction_finish_service.close_main_flow | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (12)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/cs/dashboard.py → static/js/construction/foms-complete-gate.js | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → templates/construction/partials/mobile_site_card.html | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/construction/partials/filters_grid.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/construction/partials/mobile_queue.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/construction/partials/tablet_workmode_body.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → templates/construction/partials/mobile_site_card.html | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/edit_order.html → static/css/orders/erp-construction-only.css | templates/orders/edit_order.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-construction-only.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-item-construction-done.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/foundation/foms-tablet-construction.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_reason_sheet.html → templates/construction/partials/complete_gate_sheet.html | templates/partials/shared/foms_reason_sheet.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/shipment-entry.html → templates/construction/partials/dashboard_body.html | templates/partials/shared/js_chains/shipment-entry.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 화면 요소 (214)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dashboard.js <button> class=btn btn-sm ${activeCls} | static/js/construction/dashboard.js:167 | type=button onclick=selectAttachmentCategory('${key}') | frontend/construction_home/pc/attachment-cards.ts, frontend/construction_home/work/complete.ts 등 4곳 |  |
| dashboard.js <img> class=img-fluid rounded `; return ` | static/js/construction/dashboard.js:202 | onclick=openAttachmentFromCategory('${__activeAttachmentCategory}', ` + index + `) | frontend/construction_home/pc/attachment-cards.ts |  |
| dashboard.js <button> class=btn btn-outline-secondary 미리보기 | static/js/construction/dashboard.js:214 | type=button onclick=openAttachmentFromCategory('${__activeAttachmentCategory}', ` + index + `) | frontend/construction_home/pc/attachment-cards.ts, templates/construction_home/pc/queue.html 등 4곳 |  |
| dashboard.js <a> href=${downloadUrl} 다운로드 | static/js/construction/dashboard.js:218 |  | frontend/construction_home/pc/attachment-cards.ts (download_url) |  |
| dashboard.js <button> class=btn btn-outline-danger 삭제 | static/js/construction/dashboard.js:222 | type=button onclick=deleteAttachmentFromCategory('${__activeAttachmentCategory}', ` + index + `, '${a.id}') | frontend/construction_home/pc/attachment-cards.ts |  |
| dashboard.js <button> data-order-id= + esc(String(orderId)) + 완료 준비 열기 | static/js/construction/dashboard.js:730 | type=button | frontend/construction_home/gate/sheet.ts, frontend/construction_home/tablet/work.ts 등 11곳 |  |
| dashboard.js <div> data-notification-id= + n.id + ' + ' | static/js/construction/dashboard.js:1320 |  | 없앰: 여는 단추가 없어 한 번도 보이지 않던 옛 알림 칸. 종 단추는 공용 알림 창을 연다 |  |
| dashboard.js <input> name=alert_type | static/js/construction/dashboard.js:1171 |  | templates/construction_home/pc/filters.html |  |
| dashboard.js <input> class= | static/js/construction/dashboard.js:1216 |  | frontend/construction_home/pc/list.ts (createElement) |  |
| foms-as-done.js <span> data-asdone-new | static/js/construction/foms-as-done.js:79 |  | frontend/construction_home/site/as-photos.ts |  |
| foms-as-done.js <button> data-asdone-act=photo-remove × | static/js/construction/foms-as-done.js:88 |  | templates/construction_home/site/as_done.html, frontend/construction_home/site/as-photos.ts |  |
| foms-as-done.js <input> class= | static/js/construction/foms-as-done.js:268 |  | frontend/construction_home/site/as-done.ts (input) |  |
| foms-as-left.js <input> class= | static/js/construction/foms-as-left.js:138 |  | frontend/construction_home/site/as-left.ts (input) |  |
| foms-cgate-thumbs.js <button> class= | static/js/construction/foms-cgate-thumbs.js:22 |  | frontend/construction_home/gate/thumbs.ts (button) |  |
| foms-cgate-thumbs.js <span> data-foms-cgate-full | static/js/construction/foms-cgate-thumbs.js:24 |  | frontend/construction_home/gate/thumbs.ts |  |
| foms-cgate-thumbs.js <button> data-foms-cgate-remove × | static/js/construction/foms-cgate-thumbs.js:44 |  | frontend/construction_home/gate/thumbs.ts |  |
| foms-visit-items.js <input> data-foms-visit-item | static/js/construction/foms-visit-items.js:97 |  | frontend/construction_home/gate/visit-rows.ts |  |
| foms-visit-items.js <span> data-foms-visit-items 오늘 끝낸 제품 | static/js/construction/foms-visit-items.js:106 |  | frontend/construction_home/gate/visit-rows.ts |  |
| foms-visit-items.js <div> data-foms-visit-items-failed 제품 목록을 읽는 중이에요 | static/js/construction/foms-visit-items.js:148 |  | frontend/construction_home/gate/visit-rows.ts |  |
| foms-visit-items.js <button> class=foms-visit-items__retry 다시 읽기 | static/js/construction/foms-visit-items.js:159 |  | frontend/construction_home/gate/visit-rows.ts |  |
| as-installer-board.js <button> data-asi-open= + esc(row.order_id) + ' + ' | static/js/cs/as-installer-board.js:47 | type=button | frontend/as_installer/board-rows.ts |  |
| as-installer-board.js <button> data-asi-day= + iso + ' + WD[i] + ' | static/js/cs/as-installer-board.js:72 | type=button | frontend/as_installer/board-view.ts |  |
| as-installer-board.js <button> data-asi-region=all 전체 | static/js/cs/as-installer-board.js:107 | type=button | frontend/as_installer/board-view.ts |  |
| as-installer-board.js <button> data-asi-region= + esc(g.name) + ' + esc(g.name) + ' | static/js/cs/as-installer-board.js:109 | type=button | frontend/as_installer/board-view.ts |  |
| as-installer-detail.js <button> data-asi-close ← | static/js/cs/as-installer-detail.js:25 | type=button | frontend/as_installer/detail.ts, templates/as_installer/detail.html |  |
| as-installer-verdict.js <button> data-v-drop= + i + × | static/js/cs/as-installer-verdict.js:30 | type=button | frontend/as_installer/verdict.ts |  |
| erp-construction-only.js <select> id=erp-construction-only-from | static/js/orders/erp-construction-only.js:172 |  | 뺌: 주문 화면의 시공만 보기(주문 구역이 옮긴다) |  |
| erp-construction-only.js <button> id=erp-construction-only-save 시공일 저장 | static/js/orders/erp-construction-only.js:173 | type=button | 뺌: 주문 화면의 시공만 보기(주문 구역이 옮긴다) |  |
| erp-item-construction-done.js <button> data-erp-item-done-undo 되돌리기 | static/js/orders/erp-item-construction-done.js:49 |  | 뺌: 주문 화면의 제품별 시공 완료(주문 구역이 옮긴다) |  |
| complete_gate_sheet.html <button> data-foms-cgate-close 닫기 | templates/construction/partials/complete_gate_sheet.html:25 | type=button | templates/construction_home/gate/sheet.html |  |
| complete_gate_sheet.html <input> data-foms-no-capture | templates/construction/partials/complete_gate_sheet.html:51, templates/construction/partials/complete_gate_sheet.html:91 | type=file | templates/construction_home/gate/sheet.html, templates/as_installer/body.html 등 4곳 |  |
| complete_gate_sheet.html <span> aria-label=사진 올리기 사진 올리기 | templates/construction/partials/complete_gate_sheet.html:52, templates/construction/partials/complete_gate_sheet.html:92 |  | templates/construction_home/gate/sheet.html, frontend/construction_home/work/upload.ts 등 4곳 |  |
| complete_gate_sheet.html <button> data-foms-cgate-sign-clear | templates/construction/partials/complete_gate_sheet.html:72 | type=button | templates/construction_home/gate/sheet.html |  |
| complete_gate_sheet.html <button> data-foms-cgate-sign-save | templates/construction/partials/complete_gate_sheet.html:75 | type=button | templates/construction_home/gate/sheet.html |  |
| complete_gate_sheet.html <textarea> data-foms-cgate-note | templates/construction/partials/complete_gate_sheet.html:102 |  | templates/construction_home/gate/sheet.html |  |
| complete_gate_sheet.html <button> data-foms-cgate-complete 시공 완료 | templates/construction/partials/complete_gate_sheet.html:110 | type=button | templates/construction_home/gate/sheet.html |  |
| dashboard_body.html <button> id=notification-btn 알림 | templates/construction/partials/dashboard_body.html:18 | type=button | templates/construction_home/body.html |  |
| dashboard_body.html <a> href={{ url_for('order_pages.add_order', open='erp-order') }} | templates/construction/partials/dashboard_body.html:25 |  | templates/construction_home/body.html (order_pages add_order) |  |
| dashboard_body.html <a> href={{ url_for('order_pages.index') }} | templates/construction/partials/dashboard_body.html:30 |  | templates/construction_home/body.html (order_pages index) |  |
| dashboard_body.html <div> data-alert-type=urgent | templates/construction/partials/dashboard_body.html:49 |  | templates/construction_home/body.html |  |
| dashboard_body.html <div> data-alert-type=measurement_d4 | templates/construction/partials/dashboard_body.html:60 |  | templates/construction_home/body.html |  |
| dashboard_body.html <div> data-alert-type=construction_d3 | templates/construction/partials/dashboard_body.html:71 |  | templates/construction_home/body.html |  |
| dashboard_body.html <div> data-alert-type=production_d2 | templates/construction/partials/dashboard_body.html:82 |  | templates/construction_home/body.html |  |
| dashboard_body.html <div> data-stage={{ step.label }} 클릭하면 '{{ step.display¦default(step.label | templates/construction/partials/dashboard_body.html:99 |  | templates/construction_home/body.html |  |
| dashboard_body.html <a> href={{ url_for('order_pages.add_order', open='erp-order', wizard=1) }} aria-label=주문 생성 주문 생성 | templates/construction/partials/dashboard_body.html:150 |  | templates/construction_home/body.html |  |
| filters.html <form> id=erp-filters-form | templates/construction/partials/filters.html:2 |  | templates/construction_home/pc/filters.html |  |
| filters.html <input> name=alert_type | templates/construction/partials/filters.html:4 | type=hidden | templates/construction_home/pc/filters.html |  |
| filters.html <input> name=mine | templates/construction/partials/filters.html:7 | type=hidden | templates/construction_home/pc/filters.html, templates/construction_home/phone/filters.html 등 3곳 |  |
| filters.html <input> name=q | templates/construction/partials/filters.html:16 | type=text | templates/construction_home/pc/filters.html, templates/construction_home/phone/filters.html 등 3곳 |  |
| filters.html <button> aria-label=검색 검색 | templates/construction/partials/filters.html:17 | type=submit | templates/construction_home/pc/filters.html, templates/construction_home/phone/filters.html |  |
| filters.html <select> name=stage | templates/construction/partials/filters.html:23 | onchange=this.form.submit() | templates/construction_home/pc/filters.html, templates/construction_home/phone/filters.html |  |
| filters.html <select> name=team | templates/construction/partials/filters.html:37 | onchange=this.form.submit() | templates/construction_home/pc/filters.html |  |
| filters.html <input> id=f-urgent | templates/construction/partials/filters.html:50 | type=checkbox onchange=this.form.submit() | templates/construction_home/pc/filters.html |  |
| filters.html <input> id=f-has-alert | templates/construction/partials/filters.html:54 | type=checkbox onchange=this.form.submit() | templates/construction_home/pc/filters.html |  |
| filters.html <a> href={{ url_for('erp_construction_page.erp_construction_dashboard') }} | templates/construction/partials/filters.html:60 |  | templates/construction_home/pc/filters.html (erp_construction_dashboard) |  |
| filters_grid.html <button> data-order-id={{ o.id }} | templates/construction/partials/filters_grid.html:76, templates/construction/partials/filters_grid.html:82, templates/construction/partials/filters_grid.html:88, templates/construction/partials/filters_grid.html:96 | type=button | frontend/construction_home/gate/sheet.ts, frontend/construction_home/tablet/work.ts 등 11곳 |  |
| filters_grid.html <button> data-order-id={{ o.id }} 이번 AS를 접수할 때 올린 사진을 새 사진으로 바꿉니다 | templates/construction/partials/filters_grid.html:92 | type=button | frontend/construction_home/gate/sheet.ts, frontend/construction_home/tablet/work.ts 등 11곳 |  |
| filters_grid.html <button> data-cons-undo={{ o.id }} | templates/construction/partials/filters_grid.html:107 | type=button | templates/construction_home/pc/queue.html, templates/construction_home/phone/card.html 등 6곳 |  |
| filters_grid.html <a> href={{ url_for('order_edit.edit_order', order_id=order_id_detail) }}?open=erp-order 제품 상세정보 | templates/construction/partials/filters_grid.html:165 |  | templates/construction_home/pc/queue.html (edit_order order_id_detail) |  |
| filters_grid.html <button> data-bs-toggle=collapse 열기 | templates/construction/partials/filters_grid.html:174 | type=button | templates/construction_home/pc/queue.html |  |
| filters_grid.html <a> href={{ url_for('erp_construction_page.erp_construction_dashboard', page=page-1, stage=filters.get('stage') or '', q=filters.get('q') or '', mine='1' if erp_mine_only else '', sort=filters.get('sort') or '', dir=filters.get('dir') or '') }} aria-label=Previous Previous | templates/construction/partials/filters_grid.html:208 |  | templates/construction_home/pc/queue.html |  |
| filters_grid.html <a> href={{ url_for('erp_construction_page.erp_construction_dashboard', page=p, stage=filters.get('stage') or '', q=filters.get('q') or '', mine='1' if erp_mine_only else '', sort=filters.get('sort') or '', dir=filters.get('dir') or '') }} {{ p }} | templates/construction/partials/filters_grid.html:220 |  | templates/construction_home/pc/queue.html (erp_construction_dashboard page-link) |  |
| filters_grid.html <a> href={{ url_for('erp_construction_page.erp_construction_dashboard', page=page+1, stage=filters.get('stage') or '', q=filters.get('q') or '', mine='1' if erp_mine_only else '', sort=filters.get('sort') or '', dir=filters.get('dir') or '') }} aria-label=Next Next | templates/construction/partials/filters_grid.html:224 |  | templates/construction_home/pc/queue.html |  |
| mobile_as_done.html <a> href={{ p.url }} aria-label=완결 영상 {{ n }} 완결 영상 {{ n }} | templates/construction/partials/mobile_as_done.html:11 |  | templates/construction_home/site/as_done.html |  |
| mobile_as_done.html <a> href={{ p.url }} | templates/construction/partials/mobile_as_done.html:12 |  | templates/construction_home/site/as_done.html (fld-asdone__thumb) |  |
| mobile_as_done.html <button> data-asdone-act=photo-remove × | templates/construction/partials/mobile_as_done.html:13 | type=button | templates/construction_home/site/as_done.html, frontend/construction_home/site/as-photos.ts |  |
| mobile_as_done.html <input> data-foms-no-capture | templates/construction/partials/mobile_as_done.html:20 | type=file | templates/construction_home/site/as_done.html, templates/as_installer/body.html 등 4곳 |  |
| mobile_as_done.html <span> aria-label=사진 올리기 사진 올리기 | templates/construction/partials/mobile_as_done.html:21 |  | templates/construction_home/site/as_done.html, frontend/construction_home/work/upload.ts 등 4곳 |  |
| mobile_as_done.html <textarea> data-asdone-text {{ text }} | templates/construction/partials/mobile_as_done.html:38 |  | templates/construction_home/site/as_done.html |  |
| mobile_as_done.html <input> data-asleft-pick | templates/construction/partials/mobile_as_done.html:57, templates/construction/partials/mobile_as_done.html:58 | type=radio | templates/construction_home/site/as_done.html |  |
| mobile_as_done.html <textarea> data-asdone-text | templates/construction/partials/mobile_as_done.html:64 |  | templates/construction_home/site/as_done.html |  |
| mobile_as_done.html <button> data-asdone-act=edit | templates/construction/partials/mobile_as_done.html:104 | type=button | templates/construction_home/site/as_done.html |  |
| mobile_as_done.html <button> data-asdone-act=cancel-ask | templates/construction/partials/mobile_as_done.html:105, templates/construction/partials/mobile_as_done.html:117 | type=button | templates/construction_home/site/as_done.html |  |
| mobile_done_photos.html <a> href={{ p.url }} aria-label={{ g.label }} 영상 {{ loop.index }} {{ g.label }} 영상 {{ loop.index }} | templates/construction/partials/mobile_done_photos.html:9 |  | templates/construction_home/site/done_photos.html (fld-asdone__thumb) |  |
| mobile_filters.html <form> action={{ url_for('erp_construction_page.erp_construction_dashboard') }} | templates/construction/partials/mobile_filters.html:2, templates/construction/partials/mobile_filters.html:67 |  | templates/construction_home/phone/filters.html (erp_construction_dashboard) |  |
| mobile_filters.html <input> name=mine | templates/construction/partials/mobile_filters.html:4 | type=hidden | templates/construction_home/pc/filters.html, templates/construction_home/phone/filters.html 등 3곳 |  |
| mobile_filters.html <input> name=stage | templates/construction/partials/mobile_filters.html:7 | type=hidden | templates/construction_home/pc/filters.html, templates/construction_home/phone/filters.html |  |
| mobile_filters.html <input> id=erp-construction-mobile-search | templates/construction/partials/mobile_filters.html:10 | type=text | templates/construction_home/phone/filters.html |  |
| mobile_filters.html <button> aria-label=검색 검색 | templates/construction/partials/mobile_filters.html:17 | type=submit | templates/construction_home/pc/filters.html, templates/construction_home/phone/filters.html |  |
| mobile_filters.html <button> data-bs-toggle=offcanvas | templates/construction/partials/mobile_filters.html:20 | type=button | templates/construction_home/phone/filters.html |  |
| mobile_filters.html <a> href={{ _ct_base }}?{{ _ct_keep_qs }} 전체 {{ total_orders }} | templates/construction/partials/mobile_filters.html:47 |  | templates/construction_home/phone/filters.html (_ct_base) |  |
| mobile_filters.html <a> href={{ _ct_base }}?stage={{ step.label¦urlencode }}&{{ _ct_keep_qs }} {{ step.display¦default(step.label) }} { | templates/construction/partials/mobile_filters.html:49 |  | templates/construction_home/phone/filters.html (_ct_base) |  |
| mobile_filters.html <button> data-bs-dismiss=offcanvas 닫기 | templates/construction/partials/mobile_filters.html:64 | type=button | templates/construction_home/phone/filters.html |  |
| mobile_filters.html <input> id=erp-construction-mobile-search-drawer | templates/construction/partials/mobile_filters.html:70 | type=text | templates/construction_home/phone/filters.html |  |
| mobile_filters.html <select> id=erp-construction-mobile-stage | templates/construction/partials/mobile_filters.html:80 |  | templates/construction_home/phone/filters.html |  |
| mobile_filters.html <a> href={{ url_for('erp_construction_page.erp_construction_dashboard') }} 초기화 | templates/construction/partials/mobile_filters.html:88 |  | templates/construction_home/phone/filters.html (erp_construction_dashboard) |  |
| mobile_filters.html <button> class=btn btn-primary 적용 | templates/construction/partials/mobile_filters.html:89 | type=submit | templates/construction_home/phone/filters.html, templates/construction_home/pc/filters.html 등 3곳 |  |
| mobile_home.html <a> data-fld-week-prev 지난 주 보기 | templates/construction/partials/mobile_home.html:12 |  | templates/construction_home/phone/home.html |  |
| mobile_home.html <a> data-fld-week-next 다음 주 보기 | templates/construction/partials/mobile_home.html:13 |  | templates/construction_home/phone/home.html |  |
| mobile_home.html <a> data-date={{ d.date }} {{ d.day_num }}일 {{ d.weekday_label }}요일 | templates/construction/partials/mobile_home.html:22 |  | templates/construction_home/phone/home.html |  |
| mobile_home.html <a> data-fld-today 오늘로 돌아가기 | templates/construction/partials/mobile_home.html:67 |  | templates/construction_home/phone/home.html |  |
| mobile_home.html <a> href={{ url_for(_self, focus_order=f.id) }} {{ f.customer }} | templates/construction/partials/mobile_home.html:84 |  | templates/construction_home/phone/home.html (_self) |  |
| mobile_home.html <button> data-cons-undo={{ f.id }} {{ f.undo.label }} | templates/construction/partials/mobile_home.html:85 | type=button | templates/construction_home/pc/queue.html, templates/construction_home/phone/card.html 등 6곳 |  |
| mobile_home.html <a> href={{ url_for(_self, view='list', sort='construction_date') }} 이 날 시공이 {{ _h.hidden }}곳 더 있습니다. 전체 목록에서 | templates/construction/partials/mobile_home.html:89 |  | templates/construction_home/phone/home.html (_self) |  |
| mobile_home.html <a> href={{ url_for(_self, date=_h.next.date) }} | templates/construction/partials/mobile_home.html:93 |  | templates/construction_home/phone/home.html (_self) |  |
| mobile_home.html <a> href={{ url_for(_self, view='list', sort='construction_date') }} ☰ 전체 목록으로 보기 | templates/construction/partials/mobile_home.html:100 |  | templates/construction_home/phone/home.html (_self) |  |
| mobile_home.html <a> href={{ url_for('installer_pay_web.my_installer_pay') }} aria-label={{ _pay.label }} {{ _pay.net }}원, {{ _pay.badge.text }}. 내 시공비 보기 {{ _pay.label }} {{ _pay.net }}원, {{ _pa | templates/construction/partials/mobile_home.html:104 |  | templates/construction_home/phone/home.html (my_installer_pay) |  |
| mobile_home.html <a> data-foms-dayoff-open 🌙 휴무 신청 | templates/construction/partials/mobile_home.html:114 |  | templates/construction_home/phone/home.html |  |
| mobile_queue.html <a> href=tel:{{ _ch_tel }} aria-label={{ _chero.customer_name or '고객' }} 전화 {{ _chero.customer_name or '고객' }} 전화 | templates/construction/partials/mobile_queue.html:48 |  | templates/construction_home/phone/queue.html, templates/as_installer/detail.html 등 5곳 |  |
| mobile_queue.html <button> data-foms-pf-triggerdata-foms-packing-trigger {{ _chero.customer_name or '현장' }} 자재 확인 | templates/construction/partials/mobile_queue.html:53 | type=button | templates/construction_home/phone/queue.html (data-foms-packing-trigger) |  |
| mobile_queue.html <a> href={{ url_for('erp_dashboard.erp_order_mobile_detail', order_id=_chero.id) }} 현장 상세 | templates/construction/partials/mobile_queue.html:58 |  | templates/construction_home/phone/queue.html (erp_order_mobile_detail) |  |
| mobile_queue.html <button> data-cons-undo={{ o.id }} | templates/construction/partials/mobile_queue.html:138 | type=button | templates/construction_home/pc/queue.html, templates/construction_home/phone/queue.html 등 6곳 |  |
| mobile_site_card.html <a> href={{ _href }} aria-label={{ card.customer }} 현장 자세히 보기 {{ card.customer }} 고객 · {{ card.product | templates/construction/partials/mobile_site_card.html:39 |  | templates/construction_home/phone/card.html (_href) |  |
| mobile_site_card.html <a> href=https://map.kakao.com/?q={{ _map¦urlencode }} 길 찾기 | templates/construction/partials/mobile_site_card.html:55 |  | templates/construction_home/phone/card.html, templates/construction_home/site/detail.html 등 3곳 |  |
| mobile_site_card.html <button> data-order-id={{ _id }} 시공 완료 | templates/construction/partials/mobile_site_card.html:60 | type=button | templates/construction_home/phone/card.html, templates/construction_home/site/as_done.html 등 11곳 |  |
| mobile_site_card.html <button> data-cons-undo={{ card.id }} {{ card.undo.label }} | templates/construction/partials/mobile_site_card.html:64, templates/construction/partials/mobile_site_card.html:173 | type=button | templates/construction_home/phone/card.html, templates/construction_home/site/detail.html 등 6곳 |  |
| mobile_site_card.html <a> href={{ _href }} aria-label={{ card.customer }} 현장 자세히 보기 {{ card.customer }} | templates/construction/partials/mobile_site_card.html:103 |  | templates/construction_home/phone/card.html (_href) |  |
| mobile_site_card.html <a> href=tel:{{ _tel }} | templates/construction/partials/mobile_site_card.html:124 |  | templates/construction_home/phone/card.html, templates/construction_home/site/detail.html 등 5곳 |  |
| mobile_site_card.html <a> href=https://map.kakao.com/?q={{ _map¦urlencode }} | templates/construction/partials/mobile_site_card.html:129 |  | templates/construction_home/phone/card.html, templates/construction_home/site/detail.html 등 3곳 |  |
| mobile_site_card.html <a> data-fld-as-drawing | templates/construction/partials/mobile_site_card.html:134 |  | templates/construction_home/phone/card.html |  |
| mobile_site_card.html <button> data-order-id={{ _id }} | templates/construction/partials/mobile_site_card.html:138, templates/construction/partials/mobile_site_card.html:141, templates/construction/partials/mobile_site_card.html:143 | type=button | templates/construction_home/phone/card.html, templates/construction_home/site/as_done.html 등 11곳 |  |
| mobile_site_card.html <a> data-fld-as-done-go | templates/construction/partials/mobile_site_card.html:148 |  | templates/construction_home/phone/card.html |  |
| mobile_site_card.html <button> data-foms-pf-triggerdata-foms-packing-trigger 자재 확인 | templates/construction/partials/mobile_site_card.html:156 | type=button | templates/construction_home/phone/card.html (data-foms-packing-trigger) |  |
| mobile_site_card.html <button> data-insp-photos={{ _insp.viewer¦tojson¦forceescape }} 공장 검수 사진 {{ _insp.count }} | templates/construction/partials/mobile_site_card.html:160 | type=button | templates/construction_home/phone/card.html, templates/construction_home/site/detail.html |  |
| mobile_site_card.html <button> data-order-id={{ _id }} 시공 불가 | templates/construction/partials/mobile_site_card.html:163 | type=button | templates/construction_home/phone/card.html, templates/construction_home/site/as_done.html 등 11곳 |  |
| mobile_site_card.html <button> data-remake-open={{ _id }} 재시공 접수 | templates/construction/partials/mobile_site_card.html:165 | type=button | templates/construction_home/phone/card.html, templates/construction_home/site/detail.html |  |
| mobile_site_card.html <button> data-remake-cancel={{ _id }} 재시공 취소 · AS 접수 | templates/construction/partials/mobile_site_card.html:168 | type=button | templates/construction_home/phone/card.html, templates/construction_home/site/detail.html |  |
| mobile_site_card.html <button> data-order-id={{ _id }} {{ 'AS 사진 다시 올리기' if card.as_received_do | templates/construction/partials/mobile_site_card.html:170 | type=button | templates/construction_home/phone/card.html, templates/construction_home/site/as_done.html 등 11곳 |  |
| mobile_site_detail.html <a> href={{ _home }} aria-label=첫 화면으로 돌아가기 첫 화면으로 돌아가기 | templates/construction/partials/mobile_site_detail.html:34 |  | templates/construction_home/site/detail.html |  |
| mobile_site_detail.html <a> id=fld-tab-{{ key }}-{{ _id }} {{ label }} {{ _drawings¦length }} | templates/construction/partials/mobile_site_detail.html:53 |  | templates/construction_home/site/detail.html (fld-tab-) |  |
| mobile_site_detail.html <a> data-fld-drawing-stage 도면 크게 보기 | templates/construction/partials/mobile_site_detail.html:62 |  | templates/construction_home/site/detail.html |  |
| mobile_site_detail.html <button> data-fld-thumb={{ loop.index0 }} 도면 {{ loop.index }} {{ d.title }} | templates/construction/partials/mobile_site_detail.html:70 | type=button | templates/construction_home/site/detail.html |  |
| mobile_site_detail.html <button> data-insp-at={{ _at.n }} 검수 사진 {{ _at.n + 1 }} 크게 보기 | templates/construction/partials/mobile_site_detail.html:97 | type=button | templates/construction_home/site/detail.html, templates/construction_home/phone/card.html |  |
| mobile_site_detail.html <a> href=tel:{{ _tel }} | templates/construction/partials/mobile_site_detail.html:113, templates/construction/partials/mobile_site_detail.html:220 |  | templates/construction_home/site/detail.html, templates/as_installer/detail.html 등 5곳 |  |
| mobile_site_detail.html <a> href=https://map.kakao.com/?q={{ _map¦urlencode }} | templates/construction/partials/mobile_site_detail.html:117, templates/construction/partials/mobile_site_detail.html:223 |  | templates/construction_home/site/detail.html, templates/construction_home/phone/card.html 등 3곳 |  |
| mobile_site_detail.html <button> data-foms-pf-triggerdata-foms-packing-trigger {{ site.customer }} 자재 확인 | templates/construction/partials/mobile_site_detail.html:143 | type=button | templates/construction_home/site/detail.html (data-foms-packing-trigger) |  |
| mobile_site_detail.html <button> data-order-id={{ _id }} | templates/construction/partials/mobile_site_detail.html:187, templates/construction/partials/mobile_site_detail.html:203, templates/construction/partials/mobile_site_detail.html:208, templates/construction/partials/mobile_site_detail.html:237, templates/construction/partials/mobile_site_detail.html:241, templates/construction/partials/mobile_site_detail.html:245 | type=button | templates/construction_home/site/detail.html, templates/construction_home/site/as_done.html 등 11곳 |  |
| mobile_site_detail.html <button> data-remake-open={{ _id }} | templates/construction/partials/mobile_site_detail.html:191 | type=button | templates/construction_home/site/detail.html, templates/construction_home/phone/card.html |  |
| mobile_site_detail.html <button> data-remake-cancel={{ _id }} | templates/construction/partials/mobile_site_detail.html:198 | type=button | templates/construction_home/site/detail.html, templates/construction_home/phone/card.html |  |
| mobile_site_detail.html <button> data-cons-undo={{ site.id }} | templates/construction/partials/mobile_site_detail.html:215 | type=button | templates/construction_home/site/detail.html, templates/construction_home/pc/queue.html 등 6곳 |  |
| mobile_site_detail.html <a> data-asdone-act=go | templates/construction/partials/mobile_site_detail.html:228 |  | templates/construction_home/site/detail.html |  |
| mobile_site_detail.html <button> data-asdone-act=submit | templates/construction/partials/mobile_site_detail.html:230 | type=button | templates/construction_home/site/detail.html |  |
| mobile_site_detail.html <button> data-asleft-submit 사진 올리고 다시 AS 접수 | templates/construction/partials/mobile_site_detail.html:231 | type=button | templates/construction_home/site/detail.html |  |
| mobile_site_detail.html <button> data-asdone-act=save | templates/construction/partials/mobile_site_detail.html:234 | type=button | templates/construction_home/site/detail.html |  |
| mobile_site_detail.html <button> data-asdone-act=keep 그대로 두기 | templates/construction/partials/mobile_site_detail.html:255 | type=button | templates/construction_home/site/detail.html |  |
| mobile_site_detail.html <button> data-asdone-act=cancel-do 취소하기 | templates/construction/partials/mobile_site_detail.html:256 | type=button | templates/construction_home/site/detail.html |  |
| modals.html <button> data-bs-dismiss=modal Close | templates/construction/partials/modals.html:7, templates/construction/partials/modals.html:31, templates/construction/partials/modals.html:104 | type=button | templates/construction_home/pc/modals.html |  |
| modals.html <button> data-bs-dismiss=modal | templates/construction/partials/modals.html:14 | type=button | templates/construction_home/pc/modals.html |  |
| modals.html <textarea> id=erp-cons-complete-note | templates/construction/partials/modals.html:36 |  | templates/construction_home/pc/modals.html |  |
| modals.html <input> id=erp-cons-complete-order-id | templates/construction/partials/modals.html:37 | type=hidden | templates/construction_home/pc/modals.html |  |
| modals.html <input> id=erp-cons-complete-input | templates/construction/partials/modals.html:40 | type=file | templates/construction_home/pc/modals.html |  |
| modals.html <button> data-bs-dismiss=modal 취소 | templates/construction/partials/modals.html:51, templates/construction/partials/modals.html:89, templates/construction/partials/modals.html:128 | type=button | templates/construction_home/pc/modals.html |  |
| modals.html <button> id=erp-cons-complete-btn | templates/construction/partials/modals.html:52 | type=button onclick=submitConstructionComplete() | templates/construction_home/pc/modals.html |  |
| modals.html <button> data-bs-dismiss=modal 닫기 | templates/construction/partials/modals.html:66 | type=button | templates/construction_home/pc/modals.html |  |
| modals.html <input> id=erp-cons-reupload-order-id | templates/construction/partials/modals.html:70 | type=hidden | templates/construction_home/pc/modals.html |  |
| modals.html <input> id=erp-cons-reupload-input | templates/construction/partials/modals.html:76 | type=file | templates/construction_home/pc/modals.html |  |
| modals.html <span> aria-label=사진 올리기 사진 올리기 | templates/construction/partials/modals.html:77 |  | templates/construction_home/pc/modals.html, frontend/construction_home/work/upload.ts 등 4곳 |  |
| modals.html <button> id=erp-cons-reupload-btn | templates/construction/partials/modals.html:90 | type=button onclick=submitConstructionReupload() | templates/construction_home/pc/modals.html |  |
| modals.html <input> id=erp-cons-as-order-id | templates/construction/partials/modals.html:108 | type=hidden | templates/construction_home/pc/modals.html |  |
| modals.html <input> id=erp-cons-as-reupload-mode | templates/construction/partials/modals.html:109 | type=hidden | templates/construction_home/pc/modals.html |  |
| modals.html <textarea> id=erp-cons-as-content | templates/construction/partials/modals.html:112 |  | templates/construction_home/pc/modals.html |  |
| modals.html <input> id=erp-cons-as-input | templates/construction/partials/modals.html:117 | type=file | templates/construction_home/pc/modals.html |  |
| modals.html <button> id=erp-cons-as-btn | templates/construction/partials/modals.html:129 | type=button onclick=submitAsAccept() | templates/construction_home/pc/modals.html |  |
| scripts.html <button> class=notification-panel__close | templates/construction/partials/scripts.html:11 | onclick=toggleNotificationPanel() | 없앰: 여는 단추가 없어 한 번도 보이지 않던 옛 알림 칸. 종 단추는 공용 알림 창을 연다 |  |
| scripts.html <button> class=btn btn-sm btn-outline-secondary | templates/construction/partials/scripts.html:16 | onclick=markAllNotificationsRead() | frontend/construction_home/pc/attachment-cards.ts, templates/construction_home/pc/filters.html 등 3곳 |  |
| tablet_first_body.html <button> data-ship-days-nav=-1 &#9664; | templates/construction/partials/tablet_first_body.html:25 | type=button | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <a> data-ship-day={{ F.selected }} {{ F.selected }} | templates/construction/partials/tablet_first_body.html:28 |  | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <a> data-ship-day={{ d.date }} {{ d.date }} {{ d.weekday_label }}요일 휴일 | templates/construction/partials/tablet_first_body.html:31 |  | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <button> data-ship-days-nav=1 &#9654; | templates/construction/partials/tablet_first_body.html:34 | type=button | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <button> data-ship-more-toggle | templates/construction/partials/tablet_first_body.html:39 | type=button | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <a> href={{ _url(F.selected, '') }} 전체 | templates/construction/partials/tablet_first_body.html:43 |  | templates/construction_home/tablet/first.html (_url) |  |
| tablet_first_body.html <a> data-ship-color={{ F.worker_colors.get(name) }} {{ name }} | templates/construction/partials/tablet_first_body.html:45 |  | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <a> data-cons-reload 다시 받기 | templates/construction/partials/tablet_first_body.html:50 |  | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <button> data-ship-more-toggle 더보기 &#9662; | templates/construction/partials/tablet_first_body.html:52 | type=button | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <form> aria-label=다른 날짜 고르기 다른 날짜 고르기 | templates/construction/partials/tablet_first_body.html:54 |  | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <input> id=foms-cons-date | templates/construction/partials/tablet_first_body.html:56 | type=date | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <input> name=worker | templates/construction/partials/tablet_first_body.html:57 | type=hidden | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <input> name=mine | templates/construction/partials/tablet_first_body.html:58, templates/construction/partials/tablet_first_body.html:68 | type=hidden | templates/construction_home/tablet/first.html, templates/construction_home/pc/filters.html 등 3곳 |  |
| tablet_first_body.html <button> class=foms-cons-pop__go 열기 | templates/construction/partials/tablet_first_body.html:59 | type=submit | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <a> data-cons-undated 날짜 미정 {{ F.undated_count }}집 보기 | templates/construction/partials/tablet_first_body.html:63 |  | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <form> aria-label=찾기 찾기 | templates/construction/partials/tablet_first_body.html:65 |  | templates/construction_home/tablet/first.html, templates/construction_home/tablet/work.html 등 6곳 |  |
| tablet_first_body.html <input> id=foms-cons-q | templates/construction/partials/tablet_first_body.html:67 | type=search | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <button> class=foms-cons-pop__go 찾기 | templates/construction/partials/tablet_first_body.html:69 | type=submit | templates/construction_home/tablet/first.html |  |
| tablet_first_body.html <a> href={{ _url(F.next_date, F.worker) }} {{ F.next_date[5:7]¦int }}/{{ F.next_dat | templates/construction/partials/tablet_first_body.html:83 |  | templates/construction_home/tablet/first.html (_url) |  |
| tablet_first_body.html <a> data-order-id={{ r.id }} | templates/construction/partials/tablet_first_body.html:98 |  | templates/construction_home/tablet/first.html, frontend/construction_home/tablet/work.ts 등 11곳 |  |
| tablet_workmode_body.html <a> data-cwork-back &#9664; {{ _ct_detail.get('date_label') | templates/construction/partials/tablet_workmode_body.html:25 |  | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <a> data-cwork-back &#9664; 날짜 목록 | templates/construction/partials/tablet_workmode_body.html:31 |  | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <a> data-cwork-back 첫 화면으로 | templates/construction/partials/tablet_workmode_body.html:37 |  | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <button> data-cwork-range=today 오늘 | templates/construction/partials/tablet_workmode_body.html:45 | type=button | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <button> data-cwork-range=tomorrow 내일 | templates/construction/partials/tablet_workmode_body.html:46 | type=button | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <button> data-cwork-range=week 주간 | templates/construction/partials/tablet_workmode_body.html:47 | type=button | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <button> data-cwork-range=all 전체 | templates/construction/partials/tablet_workmode_body.html:48 | type=button | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <button> data-order-id={{ o.id }} | templates/construction/partials/tablet_workmode_body.html:55 | type=button | frontend/construction_home/tablet/work.ts, templates/construction_home/tablet/first.html 등 11곳 |  |
| tablet_workmode_body.html <a> href=tel:{{ o.phone¦replace('-','')¦replace(' ','')¦replace('(','')¦replace(')','') }} | templates/construction/partials/tablet_workmode_body.html:90 |  | templates/construction_home/tablet/work.html, templates/as_installer/detail.html 등 5곳 |  |
| tablet_workmode_body.html <a> href=https://map.kakao.com/?q={{ o.address¦urlencode }} | templates/construction/partials/tablet_workmode_body.html:95 |  | templates/construction_home/tablet/work.html, templates/construction_home/phone/card.html 등 3곳 |  |
| tablet_workmode_body.html <button> data-cwork-sheet {{ item.label¦default('시트 ' ~ loop.index | templates/construction/partials/tablet_workmode_body.html:105 | type=button | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <img> data-cwork-stage-img | templates/construction/partials/tablet_workmode_body.html:115 |  | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <button> data-cons-undo={{ o.id }} | templates/construction/partials/tablet_workmode_body.html:157 | type=button | templates/construction_home/tablet/work.html, templates/construction_home/pc/queue.html 등 6곳 |  |
| tablet_workmode_body.html <button> data-action=openCompleteGate 시공 완료 | templates/construction/partials/tablet_workmode_body.html:166, templates/construction/partials/tablet_workmode_body.html:175 | type=button | templates/construction_home/tablet/work.html, frontend/construction_home/work/complete.ts 등 5곳 |  |
| tablet_workmode_body.html <button> data-cwork-fail 시공 불가 | templates/construction/partials/tablet_workmode_body.html:169 | type=button | templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html <button> data-action=openAsAcceptModal AS 접수 | templates/construction/partials/tablet_workmode_body.html:170 | type=button | templates/construction_home/tablet/work.html, templates/construction_home/pc/queue.html 등 5곳 |  |
| tablet_workmode_body.html <button> data-action=startConstruction 시공 시작 | templates/construction/partials/tablet_workmode_body.html:173 | type=button | templates/construction_home/tablet/work.html, templates/construction_home/pc/queue.html 등 5곳 |  |
| tablet_workmode_body.html <button> data-action=openCompleteGate 완료 사진 등록 | templates/construction/partials/tablet_workmode_body.html:218, templates/construction/partials/tablet_workmode_body.html:222 | type=button | templates/construction_home/tablet/work.html, frontend/construction_home/work/actions.ts 등 5곳 |  |
| tablet_workmode_body.html <button> data-action=openCompleteGate | templates/construction/partials/tablet_workmode_body.html:230, templates/construction/partials/tablet_workmode_body.html:234 | type=button | templates/construction_home/tablet/work.html, frontend/construction_home/work/actions.ts 등 5곳 |  |
| as_installer_body.html <button> data-asi-state=open 진행 중 | templates/cs/partials/as_installer_body.html:13 | type=button | templates/as_installer/body.html |  |
| as_installer_body.html <button> data-asi-state=done 끝낸 AS | templates/cs/partials/as_installer_body.html:14 | type=button | templates/as_installer/body.html |  |
| as_installer_body.html <button> data-asi-view=date 날짜 | templates/cs/partials/as_installer_body.html:17 | type=button | templates/as_installer/body.html |  |
| as_installer_body.html <button> data-asi-view=region 지역 | templates/cs/partials/as_installer_body.html:18 | type=button | templates/as_installer/body.html |  |
| as_installer_body.html <button> data-asi-nodate | templates/cs/partials/as_installer_body.html:28 | type=button | templates/as_installer/body.html |  |
| as_installer_body.html <button> data-v-photo 사진 찍기 · 앨범에서 고르기 | templates/cs/partials/as_installer_body.html:49 | type=button | templates/as_installer/body.html |  |
| as_installer_body.html <input> data-foms-no-capture | templates/cs/partials/as_installer_body.html:50 | type=file | templates/as_installer/body.html, templates/construction_home/site/as_done.html 등 4곳 |  |
| as_installer_body.html <textarea> id=asi-v-text | templates/cs/partials/as_installer_body.html:54 |  | templates/as_installer/body.html |  |
| as_installer_body.html <button> data-v-cancel 취소 | templates/cs/partials/as_installer_body.html:55 | type=button | templates/as_installer/body.html |  |
| as_installer_body.html <button> data-v-save | templates/cs/partials/as_installer_body.html:55 | type=button | templates/as_installer/body.html |  |
| as_installer_detail.html <a> href={{ it.href }} | templates/cs/partials/as_installer_detail.html:8, templates/cs/partials/as_installer_detail.html:19 |  | templates/as_installer/detail.html (it.href) |  |
| as_installer_detail.html <button> data-asi-close ← | templates/cs/partials/as_installer_detail.html:28 | type=button | frontend/as_installer/detail.ts, templates/as_installer/detail.html |  |
| as_installer_detail.html <button> data-asi-p={{ t.key }} {{ t.label }} | templates/cs/partials/as_installer_detail.html:54 | type=button | templates/as_installer/detail.html |  |
| as_installer_detail.html <a> href=tel:{{ d.customer.phone }} {{ d.customer.phone }} | templates/cs/partials/as_installer_detail.html:110 |  | templates/as_installer/detail.html, templates/construction_home/site/detail.html 등 5곳 |  |
| as_installer_detail.html <a> href=tel:{{ d.customer.phone }} 전화 | templates/cs/partials/as_installer_detail.html:121 |  | templates/as_installer/detail.html, templates/construction_home/site/detail.html 등 5곳 |  |
| as_installer_detail.html <button> class=call-btn 전화 | templates/cs/partials/as_installer_detail.html:121 | type=button | templates/as_installer/detail.html |  |
| as_installer_detail.html <a> href=https://map.kakao.com/link/search/{{ d.map_query¦urlencode }} 길찾기 | templates/cs/partials/as_installer_detail.html:122 |  | templates/as_installer/detail.html |  |
| as_installer_detail.html <button> class=call-btn 길찾기 | templates/cs/partials/as_installer_detail.html:122 | type=button | templates/as_installer/detail.html |  |
| as_installer_detail.html <button> data-asi-verdict=ok 완결 | templates/cs/partials/as_installer_detail.html:123 | type=button | templates/as_installer/detail.html |  |
| as_installer_detail.html <button> data-asi-verdict=ng 미결 | templates/cs/partials/as_installer_detail.html:123 | type=button | templates/as_installer/detail.html |  |

## JS 듣는 움직임 (55)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dashboard.js click | static/js/construction/dashboard.js:644, static/js/construction/dashboard.js:1230, static/js/construction/dashboard.js:1241, static/js/construction/dashboard.js:1256, static/js/construction/dashboard.js:1340, static/js/construction/dashboard.js:1402 |  | frontend/as_installer/board.ts, frontend/as_installer/detail.ts 등 15곳 |  |
| dashboard.js submit | static/js/construction/dashboard.js:1157 |  | frontend/construction_home/pc/list.ts, frontend/construction_home/site/as-done.ts 등 4곳 |  |
| dashboard.js shown.bs.collapse | static/js/construction/dashboard.js:1182 |  | frontend/construction_home/pc/list.ts |  |
| dashboard.js keydown | static/js/construction/dashboard.js:1231, static/js/construction/dashboard.js:1242 |  | frontend/as_installer/detail.ts, frontend/construction_home/gate/sheet.ts 등 6곳 |  |
| foms-as-done.js click | static/js/construction/foms-as-done.js:238 |  | frontend/construction_home/site/as-done.ts, frontend/as_installer/board.ts 등 15곳 |  |
| foms-as-done.js change | static/js/construction/foms-as-done.js:264 |  | frontend/construction_home/site/as-done.ts, frontend/as_installer/verdict.ts 등 7곳 |  |
| foms-as-done.js input | static/js/construction/foms-as-done.js:268 |  | frontend/construction_home/site/as-done.ts, frontend/construction_home/site/as-left.ts 등 5곳 |  |
| foms-as-done.js keydown | static/js/construction/foms-as-done.js:274 |  | frontend/as_installer/detail.ts, frontend/construction_home/site/as-dialog.ts 등 6곳 |  |
| foms-as-done.js DOMContentLoaded | static/js/construction/foms-as-done.js:297 |  | 없앰: 새 스크립트는 화면 조각과 함께 실려 바로 시작한다(frontend/shell/start.ts) |  |
| foms-as-left.js change | static/js/construction/foms-as-left.js:132 |  | frontend/construction_home/site/as-left.ts, frontend/as_installer/verdict.ts 등 7곳 |  |
| foms-as-left.js input | static/js/construction/foms-as-left.js:138 |  | frontend/construction_home/site/as-left.ts, frontend/construction_home/site/as-done.ts 등 5곳 |  |
| foms-as-left.js click | static/js/construction/foms-as-left.js:144 |  | frontend/construction_home/site/as-left.ts, frontend/as_installer/board.ts 등 15곳 |  |
| foms-cgate-thumbs.js click | static/js/construction/foms-cgate-thumbs.js:158 |  | frontend/construction_home/gate/thumbs.ts, frontend/as_installer/board.ts 등 15곳 |  |
| foms-complete-gate.js touchmove | static/js/construction/foms-complete-gate.js:201 |  | frontend/construction_home/gate/drag.ts, frontend/construction_home/phone/week.ts |  |
| foms-complete-gate.js touchstart | static/js/construction/foms-complete-gate.js:249 |  | frontend/construction_home/gate/drag.ts, frontend/construction_home/phone/week.ts |  |
| foms-complete-gate.js touchend | static/js/construction/foms-complete-gate.js:289 |  | frontend/construction_home/gate/drag.ts, frontend/construction_home/phone/week.ts |  |
| foms-complete-gate.js touchcancel | static/js/construction/foms-complete-gate.js:290 |  | frontend/construction_home/gate/drag.ts, frontend/construction_home/phone/week.ts |  |
| foms-complete-gate.js pointerdown | static/js/construction/foms-complete-gate.js:518 |  | frontend/construction_home/gate/signature.ts, frontend/as_installer/board.ts |  |
| foms-complete-gate.js pointermove | static/js/construction/foms-complete-gate.js:541 |  | frontend/construction_home/gate/signature.ts |  |
| foms-complete-gate.js pointerup | static/js/construction/foms-complete-gate.js:554 |  | frontend/construction_home/gate/signature.ts, frontend/as_installer/board.ts |  |
| foms-complete-gate.js pointercancel | static/js/construction/foms-complete-gate.js:555 |  | frontend/construction_home/gate/signature.ts |  |
| foms-complete-gate.js click | static/js/construction/foms-complete-gate.js:558 |  | frontend/construction_home/gate/sheet.ts, frontend/construction_home/gate/thumbs.ts 등 15곳 |  |
| foms-complete-gate.js change | static/js/construction/foms-complete-gate.js:587 |  | frontend/construction_home/gate/sheet.ts, frontend/construction_home/gate/visit-rows.ts 등 7곳 |  |
| foms-complete-gate.js keydown | static/js/construction/foms-complete-gate.js:602 |  | frontend/construction_home/gate/sheet.ts, frontend/as_installer/detail.ts 등 6곳 |  |
| foms-cons-undo.js click | static/js/construction/foms-cons-undo.js:54 |  | frontend/construction_home/undo.ts, frontend/as_installer/board.ts 등 15곳 |  |
| foms-field-home.js touchstart | static/js/construction/foms-field-home.js:220 |  | frontend/construction_home/gate/drag.ts, frontend/construction_home/phone/week.ts |  |
| foms-field-home.js touchmove | static/js/construction/foms-field-home.js:221 |  | frontend/construction_home/gate/drag.ts, frontend/construction_home/phone/week.ts |  |
| foms-field-home.js touchend | static/js/construction/foms-field-home.js:222 |  | frontend/construction_home/gate/drag.ts, frontend/construction_home/phone/week.ts |  |
| foms-field-home.js touchcancel | static/js/construction/foms-field-home.js:223 |  | frontend/construction_home/gate/drag.ts, frontend/construction_home/phone/week.ts |  |
| foms-field-home.js click | static/js/construction/foms-field-home.js:224, static/js/construction/foms-field-home.js:240 |  | frontend/construction_home/gate/sheet.ts, frontend/construction_home/gate/thumbs.ts 등 15곳 |  |
| foms-field-home.js pageshow | static/js/construction/foms-field-home.js:232 |  | frontend/construction_home/phone/week.ts |  |
| foms-field-home.js keydown | static/js/construction/foms-field-home.js:252 |  | frontend/construction_home/gate/sheet.ts, frontend/construction_home/pc/list.ts 등 6곳 |  |
| foms-field-home.js foms:cgate-evidence | static/js/construction/foms-field-home.js:259 |  | frontend/construction_home/gate/state.ts, frontend/construction_home/phone/evidence.ts |  |
| foms-visit-items.js change | static/js/construction/foms-visit-items.js:134 |  | frontend/construction_home/gate/visit-rows.ts, frontend/as_installer/verdict.ts 등 7곳 |  |
| foms-visit-items.js click | static/js/construction/foms-visit-items.js:161 |  | frontend/construction_home/gate/visit-rows.ts, frontend/as_installer/board.ts 등 15곳 |  |
| as-installer-board.js pointerdown | static/js/cs/as-installer-board.js:168 |  | frontend/as_installer/board.ts, frontend/construction_home/gate/signature.ts |  |
| as-installer-board.js pointerup | static/js/cs/as-installer-board.js:169 |  | frontend/as_installer/board.ts, frontend/construction_home/gate/signature.ts |  |
| as-installer-board.js click | static/js/cs/as-installer-board.js:180 |  | frontend/as_installer/board.ts, frontend/as_installer/detail.ts 등 15곳 |  |
| as-installer-board.js foms:main-content-swapped | static/js/cs/as-installer-board.js:204 |  | frontend/as_installer/detail.ts, frontend/construction_home/tablet/work.ts |  |
| as-installer-board.js DOMContentLoaded | static/js/cs/as-installer-board.js:205 |  | 없앰: 새 스크립트는 화면 조각과 함께 실려 바로 시작한다(frontend/shell/start.ts) |  |
| as-installer-detail.js click | static/js/cs/as-installer-detail.js:45 |  | frontend/as_installer/detail.ts, frontend/as_installer/board.ts 등 15곳 |  |
| as-installer-detail.js keydown | static/js/cs/as-installer-detail.js:60 |  | frontend/as_installer/detail.ts, frontend/construction_home/site/as-dialog.ts 등 6곳 |  |
| as-installer-detail.js foms:main-content-swapped | static/js/cs/as-installer-detail.js:64 |  | frontend/as_installer/detail.ts, frontend/construction_home/tablet/work.ts |  |
| as-installer-verdict.js click | static/js/cs/as-installer-verdict.js:140 |  | frontend/as_installer/verdict.ts, frontend/as_installer/board.ts 등 15곳 |  |
| as-installer-verdict.js change | static/js/cs/as-installer-verdict.js:153 |  | frontend/as_installer/verdict.ts, frontend/construction_home/site/as-done.ts 등 7곳 |  |
| tablet-construction-workmode.js click | static/js/foms/tablet-construction-workmode.js:75, static/js/foms/tablet-construction-workmode.js:222, static/js/foms/tablet-construction-workmode.js:295, static/js/foms/tablet-construction-workmode.js:332, static/js/foms/tablet-construction-workmode.js:355 |  | frontend/construction_home/tablet/work.ts, frontend/construction_home/gate/sheet.ts 등 15곳 |  |
| tablet-construction-workmode.js keydown | static/js/foms/tablet-construction-workmode.js:343 |  | frontend/construction_home/tablet/work.ts, frontend/construction_home/gate/sheet.ts 등 6곳 |  |
| tablet-construction-workmode.js DOMContentLoaded | static/js/foms/tablet-construction-workmode.js:413 |  | 없앰: 새 스크립트는 화면 조각과 함께 실려 바로 시작한다(frontend/shell/start.ts) |  |
| tablet-construction-workmode.js foms:main-content-swapped | static/js/foms/tablet-construction-workmode.js:417 |  | frontend/construction_home/tablet/work.ts, frontend/as_installer/detail.ts |  |
| erp-construction-only.js click | static/js/orders/erp-construction-only.js:177 |  | frontend/construction_home/gate/sheet.ts, frontend/construction_home/gate/thumbs.ts 등 15곳 |  |
| erp-construction-only.js change | static/js/orders/erp-construction-only.js:181 |  | frontend/construction_home/gate/sheet.ts, frontend/construction_home/gate/visit-rows.ts 등 7곳 |  |
| erp-construction-only.js DOMContentLoaded | static/js/orders/erp-construction-only.js:191 |  | 뺌: 주문 화면의 시공만 보기(주문 구역이 옮긴다) |  |
| erp-item-construction-done.js click | static/js/orders/erp-item-construction-done.js:190 |  | frontend/construction_home/site/as-done.ts, frontend/construction_home/gate/sheet.ts 등 15곳 |  |
| erp-item-construction-done.js foms:main-content-swapped | static/js/orders/erp-item-construction-done.js:191 |  | frontend/construction_home/tablet/work.ts, frontend/as_installer/detail.ts |  |
| erp-item-construction-done.js DOMContentLoaded | static/js/orders/erp-item-construction-done.js:195 |  | 뺌: 주문 화면의 제품별 시공 완료(주문 구역이 옮긴다) |  |

## JS 누르는 자리 (53)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dashboard.js .erp-construction-action | static/js/construction/dashboard.js:645 |  | frontend/construction_home/tablet/work.ts, frontend/construction_home/work/actions.ts |  |
| dashboard.js .erp-btn-attachments-preview | static/js/construction/dashboard.js:1258 |  | frontend/construction_home/pc/list.ts |  |
| dashboard.js #notification-list .notification-item[data-notification-id] | static/js/construction/dashboard.js:1341 |  | 없앰: 여는 단추가 없어 한 번도 보이지 않던 옛 알림 칸. 종 단추는 공용 알림 창을 연다 |  |
| foms-as-done.js [data-fld-detail] | static/js/construction/foms-as-done.js:15 |  | frontend/construction_home/site/as-done.ts, frontend/construction_home/site/as-form.ts 등 4곳 |  |
| foms-as-done.js [data-asdone-form] | static/js/construction/foms-as-done.js:100, static/js/construction/foms-as-done.js:116, static/js/construction/foms-as-done.js:270 |  | frontend/construction_home/site/as-done.ts, frontend/construction_home/site/as-form.ts 등 4곳 |  |
| foms-as-done.js .fld-asdone__photo | static/js/construction/foms-as-done.js:115 |  | frontend/construction_home/site/as-form.ts, frontend/construction_home/site/as-photos.ts 등 3곳 |  |
| foms-as-done.js [data-asdone-file] | static/js/construction/foms-as-done.js:239, static/js/construction/foms-as-done.js:265 |  | frontend/construction_home/site/as-done.ts, frontend/construction_home/site/as-left.ts |  |
| foms-as-done.js [data-asdone-dialog] | static/js/construction/foms-as-done.js:245, static/js/construction/foms-as-done.js:256 |  | frontend/construction_home/site/as-done.ts, frontend/construction_home/site/as-dialog.ts 등 3곳 |  |
| foms-as-done.js [data-asdone-act] | static/js/construction/foms-as-done.js:247 |  | frontend/construction_home/site/as-done.ts, frontend/construction_home/site/as-dialog.ts 등 5곳 |  |
| foms-as-done.js [data-asdone-text] | static/js/construction/foms-as-done.js:269 |  | frontend/construction_home/site/as-done.ts, frontend/construction_home/site/as-form.ts 등 3곳 |  |
| foms-as-left.js [data-fld-detail] | static/js/construction/foms-as-left.js:14 |  | frontend/construction_home/site/as-done.ts, frontend/construction_home/site/as-form.ts 등 4곳 |  |
| foms-as-left.js [data-asleft-pick] | static/js/construction/foms-as-left.js:133 |  | frontend/construction_home/site/as-left.ts |  |
| foms-as-left.js [data-asdone-text] | static/js/construction/foms-as-left.js:139 |  | frontend/construction_home/site/as-left.ts, frontend/construction_home/site/as-done.ts 등 3곳 |  |
| foms-as-left.js [data-asleft-submit] | static/js/construction/foms-as-left.js:145 |  | frontend/construction_home/site/as-left.ts |  |
| foms-cgate-thumbs.js .foms-cgate-tile | static/js/construction/foms-cgate-thumbs.js:160 |  | frontend/construction_home/gate/thumbs.ts |  |
| foms-cgate-thumbs.js [data-foms-cgate-sheet] | static/js/construction/foms-cgate-thumbs.js:161 |  | frontend/construction_home/gate/thumbs.ts, frontend/construction_home/gate/state.ts |  |
| foms-cgate-thumbs.js [data-foms-cgate-remove] | static/js/construction/foms-cgate-thumbs.js:166 |  | frontend/construction_home/gate/thumbs.ts |  |
| foms-complete-gate.js [data-foms-cgate-canvas], textarea, input, select | static/js/construction/foms-complete-gate.js:245 |  | frontend/construction_home/gate/state.ts |  |
| foms-complete-gate.js .foms-cgate-sheet__panel | static/js/construction/foms-complete-gate.js:246 |  | frontend/construction_home/gate/drag.ts |  |
| foms-complete-gate.js [data-foms-cgate-canvas] | static/js/construction/foms-complete-gate.js:519 |  | frontend/construction_home/gate/state.ts |  |
| foms-complete-gate.js [data-foms-cgate-close] | static/js/construction/foms-complete-gate.js:562 |  | frontend/construction_home/gate/sheet.ts |  |
| foms-complete-gate.js [data-foms-cgate-sign-clear] | static/js/construction/foms-complete-gate.js:571 |  | frontend/construction_home/gate/sheet.ts |  |
| foms-complete-gate.js [data-foms-cgate-sign-save] | static/js/construction/foms-complete-gate.js:576 |  | frontend/construction_home/gate/sheet.ts, frontend/construction_home/gate/signature.ts |  |
| foms-complete-gate.js [data-foms-cgate-complete] | static/js/construction/foms-complete-gate.js:581 |  | frontend/construction_home/gate/state.ts |  |
| foms-complete-gate.js [data-foms-cgate-input] | static/js/construction/foms-complete-gate.js:588 |  | frontend/construction_home/gate/photos.ts |  |
| foms-cons-undo.js [data-cons-undo] | static/js/construction/foms-cons-undo.js:55 |  | frontend/construction_home/undo.ts |  |
| foms-field-home.js [data-fld-detail] | static/js/construction/foms-field-home.js:53, static/js/construction/foms-field-home.js:77, static/js/construction/foms-field-home.js:103 |  | frontend/construction_home/phone/drawings.ts, frontend/construction_home/phone/tabs.ts 등 4곳 |  |
| foms-field-home.js [role="tablist"] | static/js/construction/foms-field-home.js:64 |  | frontend/construction_home/phone/tabs.ts (tablist) |  |
| foms-field-home.js [data-fld-week] | static/js/construction/foms-field-home.js:177, static/js/construction/foms-field-home.js:226 |  | frontend/construction_home/phone/week.ts |  |
| foms-field-home.js [data-fld-tab-key] | static/js/construction/foms-field-home.js:244, static/js/construction/foms-field-home.js:255 |  | frontend/construction_home/phone/home.ts, frontend/construction_home/phone/tabs.ts 등 3곳 |  |
| foms-field-home.js [data-fld-thumb] | static/js/construction/foms-field-home.js:246 |  | frontend/construction_home/phone/drawings.ts, frontend/construction_home/phone/home.ts |  |
| foms-field-home.js [data-fld-drawing-stage] | static/js/construction/foms-field-home.js:248 |  | frontend/construction_home/phone/drawings.ts, frontend/construction_home/phone/home.ts |  |
| as-installer-board.js [data-asi-day],[data-asi-view],[data-asi-state],[data-asi-region],[data-asi-nodate],[data-asi-open] | static/js/cs/as-installer-board.js:183 |  | frontend/as_installer/board.ts |  |
| as-installer-detail.js [data-asi-close] | static/js/cs/as-installer-detail.js:48 |  | frontend/as_installer/detail.ts |  |
| as-installer-detail.js .asi-ptab | static/js/cs/as-installer-detail.js:49 |  | frontend/as_installer/detail.ts |  |
| as-installer-detail.js [data-asi-ptabs] | static/js/cs/as-installer-detail.js:51 |  | frontend/as_installer/detail.ts |  |
| as-installer-detail.js [data-asi-verdict] | static/js/cs/as-installer-detail.js:56 |  | frontend/as_installer/verdict.ts |  |
| as-installer-verdict.js [data-v-cancel] | static/js/cs/as-installer-verdict.js:143 |  | frontend/as_installer/verdict.ts |  |
| as-installer-verdict.js [data-v-save] | static/js/cs/as-installer-verdict.js:144 |  | frontend/as_installer/verdict.ts |  |
| as-installer-verdict.js [data-v-drop] | static/js/cs/as-installer-verdict.js:145 |  | frontend/as_installer/verdict.ts |  |
| as-installer-verdict.js [data-v-photo] | static/js/cs/as-installer-verdict.js:147 |  | frontend/as_installer/verdict.ts |  |
| as-installer-verdict.js [data-v-file] | static/js/cs/as-installer-verdict.js:155 |  | templates/as_installer/body.html (data-v-file) |  |
| tablet-construction-workmode.js [data-cwork-fail] | static/js/foms/tablet-construction-workmode.js:79 |  | frontend/construction_home/tablet/work.ts |  |
| tablet-construction-workmode.js .erp-construction-action | static/js/foms/tablet-construction-workmode.js:79 |  | frontend/construction_home/tablet/work.ts, frontend/construction_home/work/actions.ts |  |
| tablet-construction-workmode.js .foms-cwork-card[data-order-id] | static/js/foms/tablet-construction-workmode.js:80 |  | frontend/construction_home/tablet/panels.ts, frontend/construction_home/gate/sheet.ts |  |
| tablet-construction-workmode.js .foms-cwork-chip[data-cwork-range] | static/js/foms/tablet-construction-workmode.js:226 |  | frontend/construction_home/tablet/panels.ts |  |
| tablet-construction-workmode.js [data-cwork-fail][data-order-id] | static/js/foms/tablet-construction-workmode.js:299 |  | frontend/construction_home/tablet/work.ts (data-cwork-fail) |  |
| tablet-construction-workmode.js .foms-cwork-viewer__panel | static/js/foms/tablet-construction-workmode.js:323, static/js/foms/tablet-construction-workmode.js:362 |  | frontend/construction_home/tablet/stage.ts |  |
| tablet-construction-workmode.js [data-cwork-stage-img] | static/js/foms/tablet-construction-workmode.js:336, static/js/foms/tablet-construction-workmode.js:348 |  | frontend/construction_home/tablet/stage.ts |  |
| tablet-construction-workmode.js .foms-cwork-sheet-chip[data-cwork-sheet-idx] | static/js/foms/tablet-construction-workmode.js:359 |  | frontend/construction_home/tablet/stage.ts |  |
| erp-construction-only.js .card | static/js/orders/erp-construction-only.js:87 |  | 뺌: 주문 화면의 시공만 보기(주문 구역이 옮긴다) |  |
| erp-construction-only.js [data-bs-toggle="tab"], [data-bs-toggle="pill"], [data-bs-toggle="collapse"], .nav-link, .flatpickr-calendar | static/js/orders/erp-construction-only.js:91 |  | 뺌: 주문 화면의 시공만 보기(주문 구역이 옮긴다) |  |
| erp-construction-only.js .col-md-6 | static/js/orders/erp-construction-only.js:175 |  | 뺌: 주문 화면의 시공만 보기(주문 구역이 옮긴다) |  |

## JS 부르는 주소 (27)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dashboard.js /api/orders/${orderId}/detail-payload | static/js/construction/dashboard.js:61 |  | frontend/construction_home/pc/detail-data.ts, templates/construction_home/pc/queue.html |  |
| dashboard.js /api/orders/${orderId}/attachments | static/js/construction/dashboard.js:73, static/js/construction/dashboard.js:287 |  | frontend/as_installer/verdict-save.ts, frontend/construction_home/gate/signature.ts 등 9곳 |  |
| dashboard.js /api/orders/ | static/js/construction/dashboard.js:263 |  | frontend/as_installer/verdict-save.ts, frontend/construction_home/gate/save.ts 등 11곳 |  |
| dashboard.js /api/orders/${orderId}/construction/start | static/js/construction/dashboard.js:405, static/js/construction/dashboard.js:411 |  | frontend/as_installer/main.ts, frontend/construction_home/main.ts 등 4곳 |  |
| dashboard.js /api/orders/${orderId}/construction/fail | static/js/construction/dashboard.js:542 |  | frontend/construction_home/tablet/fail.ts, frontend/construction_home/tablet/work.ts 등 3곳 |  |
| dashboard.js /api/orders/${orderId}/construction/complete | static/js/construction/dashboard.js:694, static/js/construction/dashboard.js:702 |  | frontend/construction_home/gate/complete.ts, frontend/construction_home/gate/sheet.ts 등 4곳 |  |
| dashboard.js /erp/construction/dashboard | static/js/construction/dashboard.js:717, static/js/construction/dashboard.js:720 |  | frontend/construction_home/work/complete.ts |  |
| dashboard.js /api/orders/${orderId}/attachments?category=${category} | static/js/construction/dashboard.js:751 |  | frontend/as_installer/verdict-save.ts, frontend/construction_home/gate/signature.ts 등 8곳 |  |
| dashboard.js /api/orders/${orderId}/attachments/${id} | static/js/construction/dashboard.js:761 |  | frontend/as_installer/verdict-save.ts, frontend/construction_home/gate/signature.ts 등 9곳 |  |
| dashboard.js /api/orders/${orderId}/as/register | static/js/construction/dashboard.js:846 |  | frontend/construction_home/site/as-left.ts, frontend/construction_home/work/as-accept.ts |  |
| dashboard.js /erp/api/notifications?limit=20 | static/js/construction/dashboard.js:1299 |  | 없앰: 여는 단추가 없어 한 번도 보이지 않던 옛 알림 칸. 종 단추는 공용 알림 창을 연다 |  |
| dashboard.js /erp/api/notifications/${notificationId}/read | static/js/construction/dashboard.js:1361 |  | 없앰: 여는 단추가 없어 한 번도 보이지 않던 옛 알림 칸. 종 단추는 공용 알림 창을 연다 |  |
| dashboard.js /erp/notifications/${notificationId}/open | static/js/construction/dashboard.js:1363 |  | frontend/as_installer/board-state.ts, frontend/as_installer/board-view.ts 등 6곳 |  |
| dashboard.js /erp/api/notifications/read-all | static/js/construction/dashboard.js:1372 |  | 없앰: 여는 단추가 없어 한 번도 보이지 않던 옛 알림 칸. 종 단추는 공용 알림 창을 연다 |  |
| foms-as-done.js /api/orders/ | static/js/construction/foms-as-done.js:160, static/js/construction/foms-as-done.js:178, static/js/construction/foms-as-done.js:190 |  | frontend/as_installer/verdict-save.ts, frontend/construction_home/site/as-left.ts 등 11곳 |  |
| foms-as-left.js /api/orders/ | static/js/construction/foms-as-left.js:100 |  | frontend/construction_home/site/as-left.ts, frontend/as_installer/verdict-save.ts 등 11곳 |  |
| foms-cgate-thumbs.js /api/orders/ | static/js/construction/foms-cgate-thumbs.js:72, static/js/construction/foms-cgate-thumbs.js:135 |  | frontend/construction_home/gate/thumbs.ts, frontend/as_installer/verdict-save.ts 등 11곳 |  |
| foms-complete-gate.js /api/orders/ | static/js/construction/foms-complete-gate.js:203, static/js/construction/foms-complete-gate.js:322, static/js/construction/foms-complete-gate.js:337, static/js/construction/foms-complete-gate.js:481 |  | frontend/construction_home/gate/save.ts, frontend/construction_home/gate/thumbs.ts 등 11곳 |  |
| foms-cons-undo.js /api/orders/ | static/js/construction/foms-cons-undo.js:25 |  | frontend/construction_home/undo.ts, frontend/as_installer/verdict-save.ts 등 11곳 |  |
| foms-visit-items.js /api/orders/ | static/js/construction/foms-visit-items.js:63 |  | frontend/construction_home/gate/visit-items.ts, frontend/as_installer/verdict-save.ts 등 11곳 |  |
| as-installer-board.js /api/as/installer-board?view=date&state= | static/js/cs/as-installer-board.js:146 |  | frontend/as_installer/board.ts |  |
| as-installer-detail.js /erp/as/installer-detail/ | static/js/cs/as-installer-detail.js:30 |  | frontend/as_installer/detail.ts |  |
| as-installer-verdict.js /erp/as | static/js/cs/as-installer-verdict.js:64 |  | frontend/as_installer/verdict.ts, frontend/as_installer/detail.ts |  |
| as-installer-verdict.js /api/orders/ | static/js/cs/as-installer-verdict.js:127 |  | frontend/as_installer/verdict-save.ts, frontend/construction_home/site/as-left.ts 등 11곳 |  |
| tablet-construction-workmode.js /api/orders/ | static/js/foms/tablet-construction-workmode.js:265 |  | frontend/construction_home/gate/save.ts, frontend/construction_home/gate/thumbs.ts 등 11곳 |  |
| erp-construction-only.js /api/orders/ | static/js/orders/erp-construction-only.js:143 |  | frontend/construction_home/gate/save.ts, frontend/construction_home/gate/thumbs.ts 등 11곳 |  |
| erp-item-construction-done.js /api/orders/ | static/js/orders/erp-item-construction-done.js:129 |  | frontend/construction_home/gate/save.ts, frontend/construction_home/gate/thumbs.ts 등 11곳 |  |

## JS 붙이는 표지 (29)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dashboard.js data-lead-text | static/js/construction/dashboard.js:485 |  | frontend/construction_home/work/complete.ts |  |
| dashboard.js data-busy | static/js/construction/dashboard.js:672 |  | frontend/construction_home/gate/complete.ts, frontend/construction_home/work/complete.ts |  |
| dashboard.js data-loaded | static/js/construction/dashboard.js:88, static/js/construction/dashboard.js:1114 |  | frontend/construction_home/pc/detail.ts |  |
| dashboard.js data-attach-phase | static/js/construction/dashboard.js:89, static/js/construction/dashboard.js:99, static/js/construction/dashboard.js:902, static/js/construction/dashboard.js:1111, static/js/construction/dashboard.js:1115 |  | frontend/construction_home/pc/detail.ts |  |
| dashboard.js data-attach-error | static/js/construction/dashboard.js:100 |  | frontend/construction_home/pc/detail.ts |  |
| dashboard.js data-shell-loaded | static/js/construction/dashboard.js:1110 |  | frontend/construction_home/pc/detail.ts |  |
| foms-as-done.js data-asdone-new | static/js/construction/foms-as-done.js:81 |  | frontend/construction_home/site/as-photos.ts |  |
| foms-as-done.js data-asdone-act | static/js/construction/foms-as-done.js:91 |  | templates/construction_home/site/as_done.html, frontend/construction_home/site/as-photos.ts 등 3곳 |  |
| foms-as-left.js data-asdone-hint-ready | static/js/construction/foms-as-left.js:43 |  | frontend/construction_home/site/as-left.ts, templates/construction_home/site/as_done.html |  |
| foms-cgate-thumbs.js data-foms-cgate-full | static/js/construction/foms-cgate-thumbs.js:39 |  | frontend/construction_home/gate/thumbs.ts |  |
| foms-cgate-thumbs.js data-foms-cgate-name | static/js/construction/foms-cgate-thumbs.js:40 |  | frontend/construction_home/gate/thumbs.ts |  |
| foms-cgate-thumbs.js data-foms-cgate-video | static/js/construction/foms-cgate-thumbs.js:42 |  | frontend/construction_home/gate/thumbs.ts |  |
| foms-cgate-thumbs.js data-foms-cgate-remove | static/js/construction/foms-cgate-thumbs.js:47 |  | frontend/construction_home/gate/thumbs.ts |  |
| foms-cgate-thumbs.js data-att-id | static/js/construction/foms-cgate-thumbs.js:53, static/js/construction/foms-cgate-thumbs.js:62 |  | frontend/construction_home/gate/thumbs.ts |  |
| foms-complete-gate.js data-order-id | static/js/construction/foms-complete-gate.js:174 |  | frontend/construction_home/gate/sheet.ts, frontend/construction_home/work/complete.ts 등 11곳 |  |
| foms-complete-gate.js data-busy | static/js/construction/foms-complete-gate.js:474 |  | frontend/construction_home/gate/complete.ts, frontend/construction_home/work/complete.ts |  |
| foms-field-home.js data-fld-tab | static/js/construction/foms-field-home.js:29 |  | frontend/construction_home/phone/tabs.ts, templates/construction_home/site/detail.html |  |
| foms-field-home.js data-fld-index | static/js/construction/foms-field-home.js:85 |  | frontend/construction_home/phone/drawings.ts, templates/construction_home/site/detail.html |  |
| foms-field-home.js data-fld-ok | static/js/construction/foms-field-home.js:149, static/js/construction/foms-field-home.js:156, static/js/construction/foms-field-home.js:165 |  | frontend/construction_home/phone/evidence.ts, templates/construction_home/site/detail.html |  |
| foms-visit-items.js data-foms-visit-item | static/js/construction/foms-visit-items.js:100 |  | frontend/construction_home/gate/visit-rows.ts |  |
| foms-visit-items.js data-foms-visit-items | static/js/construction/foms-visit-items.js:121 |  | frontend/construction_home/gate/visit-rows.ts |  |
| foms-visit-items.js data-foms-visit-items-loading | static/js/construction/foms-visit-items.js:147 |  | frontend/construction_home/gate/visit-rows.ts |  |
| foms-visit-items.js data-foms-visit-items-failed | static/js/construction/foms-visit-items.js:157 |  | frontend/construction_home/gate/visit-rows.ts |  |
| tablet-construction-workmode.js data-cwork-active-idx | static/js/foms/tablet-construction-workmode.js:379 |  | frontend/construction_home/tablet/stage.ts, templates/construction_home/tablet/work.html |  |
| erp-construction-only.js data-erp-co-locked | static/js/orders/erp-construction-only.js:96 |  | 뺌: 주문 화면의 시공만 보기(주문 구역이 옮긴다) |  |
| erp-item-construction-done.js data-erp-item-done-undo | static/js/orders/erp-item-construction-done.js:52 |  | 뺌: 주문 화면의 제품별 시공 완료(주문 구역이 옮긴다) |  |
| erp-item-construction-done.js data-uid | static/js/orders/erp-item-construction-done.js:53 |  | 뺌: 주문 화면의 제품별 시공 완료(주문 구역이 옮긴다) |  |
| erp-item-construction-done.js data-name | static/js/orders/erp-item-construction-done.js:54 |  | 뺌: 주문 화면의 제품별 시공 완료(주문 구역이 옮긴다) |  |
| erp-item-construction-done.js data-busy | static/js/orders/erp-item-construction-done.js:126 |  | frontend/construction_home/gate/complete.ts, frontend/construction_home/work/complete.ts |  |

## JS 내보내는 신호 (2)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-complete-gate.js foms:cgate-evidence | static/js/construction/foms-complete-gate.js:134 |  | frontend/construction_home/gate/state.ts (cgate-evidence) |  |
| erp-construction-only.js foms:change-reason-required | static/js/orders/erp-construction-only.js:156 |  | 뺌: 주문 화면의 시공만 보기(주문 구역이 옮긴다) |  |

## 화면이 넘기는 주소 (4)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| mobile_site_detail.html data-foms-erp-attachment-view-url | templates/construction/partials/mobile_site_detail.html | {{ d.url }} | templates/construction_home/site/detail.html, frontend/construction_home/tablet/stage.ts 등 3곳 |  |
| mobile_site_detail.html data-foms-erp-attachment-download-url | templates/construction/partials/mobile_site_detail.html | {{ d.url }} | templates/construction_home/site/detail.html, templates/construction_home/tablet/work.html |  |
| tablet_workmode_body.html data-foms-erp-attachment-view-url | templates/construction/partials/tablet_workmode_body.html | {{ item.view }} | frontend/construction_home/tablet/stage.ts, templates/construction_home/tablet/work.html 등 3곳 |  |
| tablet_workmode_body.html data-foms-erp-attachment-download-url | templates/construction/partials/tablet_workmode_body.html | {{ item.download¦default(item.view) }} | templates/construction_home/tablet/work.html, templates/construction_home/site/detail.html |  |

## 설정 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| FOMS_CONSTRUCTION_GATE_ENABLED | foms/api/construction/item_done.py, foms/api/construction/orders.py |  | foms/areas/construction_work/service/complete.py (FOMS_CONSTRUCTION_GATE_ENABLED) |  |

## DB 칸 (78)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/api/cs/as_construction_push.py, foms/api/orders/item_construction_done.py, foms/services/construction/as_board.py, foms/services/construction/as_tab_access.py, foms/services/construction/pc_list_wait.py, foms/services/construction/phone_home.py, foms/services/construction/tablet_first.py, foms/services/construction/undo.py, foms/services/construction/undo_screen.py, foms/services/construction_read_model.py, foms/services/kakao_alimtalk_construction.py, foms/services/orders/construction_finish_service.py, foms/services/orders/item_construction_view.py, foms/web/construction/dashboard.py, foms/web/cs/as_installer_page.py |  | foms/areas/as_installer/queries/board.py, foms/areas/as_installer/queries/detail.py 등 8곳 |  |
| orders.status | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/undo.py, foms/api/construction/visit_fail.py, foms/api/orders/item_construction_done.py, foms/services/construction/undo.py, foms/services/orders/construction_finish_service.py |  | foms/areas/construction_work/service/fail.py, foms/areas/construction_work/service/start.py 등 3곳 |  |
| orders.scheduled_date | foms/api/construction/item_done.py, foms/api/construction/orders.py |  | foms/areas/construction_work/service/start.py, foms/areas/construction_work/service/visit_partial.py |  |
| orders.structured_data | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/api/cs/as_construction_push.py, foms/api/orders/item_construction_done.py, foms/services/construction/pc_list_wait.py, foms/services/construction/phone_home.py, foms/services/construction/tablet_first.py, foms/services/construction/undo.py, foms/services/construction/undo_screen.py, foms/services/construction_read_model.py, foms/services/kakao_alimtalk_construction.py, foms/services/orders/construction_finish_service.py, foms/services/orders/item_construction_view.py, foms/web/cs/as_installer_page.py |  | foms/areas/construction_home/queries/orders.py, foms/areas/construction_home/queries/tablet_days.py |  |
| orders.erp_stage_code | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/services/construction/pc_list_wait.py, foms/services/construction/phone_home.py, foms/services/construction/tablet_first.py, foms/services/construction_read_model.py, foms/services/orders/item_construction_view.py |  | foms/areas/construction_home/queries/orders.py, foms/areas/construction_home/queries/phone_days.py 등 3곳 |  |
| order_construction_attempts.id | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/services/construction/done_photos.py, foms/services/construction/undo.py |  | foms/areas/construction_work/service/start.py, foms/areas/construction_work/service/visit_partial.py |  |
| order_construction_attempts.order_id | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/services/construction/done_photos.py, foms/services/construction/undo.py |  | foms/areas/construction_home/queries/done_records.py, foms/areas/construction_work/queries/attempts.py 등 4곳 |  |
| order_construction_attempts.status | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/services/construction/undo.py |  | foms/areas/construction_work/queries/attempts.py, foms/areas/construction_work/service/start.py 등 3곳 |  |
| order_construction_attempts.scheduled_date | foms/api/construction/item_done.py, foms/api/construction/orders.py |  | foms/areas/construction_work/service/start.py, foms/areas/construction_work/service/visit_partial.py |  |
| order_construction_attempts.completed_at | foms/api/construction/item_done.py, foms/api/construction/orders.py |  | foms/areas/construction_work/service/visit_partial.py |  |
| order_construction_attempts.completed_by | foms/api/construction/item_done.py, foms/api/construction/orders.py |  | foms/areas/construction_work/service/visit_partial.py |  |
| order_construction_attempts.completion_note | foms/api/construction/item_done.py, foms/api/construction/orders.py |  | foms/areas/construction_work/service/visit_partial.py |  |
| order_construction_attempts.evidence | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/services/construction/done_photos.py, foms/services/construction/undo.py |  | foms/areas/construction_home/queries/done_records.py, foms/areas/construction_work/queries/attempts.py 등 3곳 |  |
| order_construction_attempts.is_current | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/services/construction/undo.py |  | foms/areas/construction_work/queries/attempts.py, foms/areas/construction_work/service/start.py 등 3곳 |  |
| order_events.id | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/api/orders/item_construction_done.py, foms/services/construction/undo.py, foms/services/construction/undo_screen.py |  | foms/areas/construction_work/queries/undo.py |  |
| order_events.order_id | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/api/orders/item_construction_done.py, foms/services/construction/undo.py, foms/services/construction/undo_screen.py |  | foms/areas/construction_home/queries/done_records.py, foms/areas/construction_work/queries/undo.py 등 8곳 |  |
| order_events.event_type | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/api/orders/item_construction_done.py, foms/services/construction/undo.py, foms/services/construction/undo_screen.py |  | foms/areas/construction_home/queries/done_records.py, foms/areas/construction_work/queries/undo.py 등 8곳 |  |
| order_events.payload | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/api/orders/item_construction_done.py, foms/services/construction/undo.py |  | foms/areas/construction_work/service/evidence.py, foms/areas/construction_work/service/start.py 등 6곳 |  |
| order_events.created_by_user_id | foms/api/construction/item_done.py, foms/api/construction/orders.py, foms/api/construction/visit_fail.py, foms/api/orders/item_construction_done.py, foms/services/construction/undo.py, foms/services/construction/undo_screen.py |  | foms/areas/construction_home/queries/done_records.py, foms/areas/construction_work/service/evidence.py 등 7곳 |  |
| order_mutation_receipts.id | foms/api/construction/item_done.py |  | foms/services/orders/revision.py |  |
| order_mutation_receipts.read_receipt_id | foms/api/construction/item_done.py |  | foms/areas/construction_work/queries/attempts.py |  |
| order_mutation_receipts.actor_user_id | foms/api/construction/item_done.py, foms/api/cs/as_installer_verdict.py |  | foms/areas/as_installer/queries/receipt.py, foms/areas/construction_work/queries/attempts.py |  |
| order_mutation_receipts.policy_id | foms/api/construction/item_done.py, foms/api/cs/as_installer_verdict.py |  | foms/areas/as_installer/queries/receipt.py, foms/areas/construction_work/queries/attempts.py |  |
| order_mutation_receipts.idempotency_key | foms/api/construction/item_done.py, foms/api/cs/as_installer_verdict.py |  | foms/areas/as_installer/queries/receipt.py, foms/areas/construction_work/queries/attempts.py |  |
| order_mutation_receipts.scope_hash | foms/api/construction/item_done.py, foms/api/cs/as_installer_verdict.py |  | foms/areas/as_installer/queries/receipt.py |  |
| order_mutation_receipts.request_hash | foms/api/construction/item_done.py, foms/api/cs/as_installer_verdict.py |  | foms/areas/as_installer/service/verdict.py |  |
| order_mutation_receipts.response_body | foms/api/construction/item_done.py, foms/api/cs/as_installer_verdict.py |  | foms/areas/as_installer/service/verdict.py |  |
| users.id | foms/api/construction/item_done.py, foms/services/construction/as_visit_done.py, foms/services/notifications/installer_notices.py |  | foms/areas/construction_home/queries/done_records.py, foms/areas/construction_work/service/requests.py |  |
| order_attachments.id | foms/api/construction/orders.py, foms/services/construction/as_visit_done.py, foms/services/construction/done_photos.py, foms/services/construction_dashboard_display.py, foms/web/cs/as_installer_page.py |  | foms/areas/construction_home/queries/done_records.py, foms/areas/construction_home/queries/previews.py |  |
| order_attachments.order_id | foms/api/construction/orders.py, foms/services/construction/as_visit_done.py, foms/services/construction/done_photos.py, foms/services/construction_dashboard_display.py, foms/web/cs/as_installer_page.py |  | foms/areas/as_installer/queries/detail.py, foms/areas/construction_home/queries/done_records.py 등 3곳 |  |
| order_attachments.category | foms/api/construction/orders.py, foms/services/construction/as_visit_done.py, foms/services/construction/done_photos.py, foms/services/construction_dashboard_display.py, foms/web/cs/as_installer_page.py |  | foms/areas/as_installer/queries/detail.py, foms/areas/construction_home/queries/done_records.py 등 3곳 |  |
| order_attachments.user_id | foms/api/construction/orders.py |  | foms/areas/construction_work/service/requests.py (user_id) |  |
| order_construction_attempts.started_at | foms/api/construction/orders.py |  | foms/areas/construction_work/service/start.py |  |
| order_construction_attempts.started_by | foms/api/construction/orders.py |  | foms/areas/construction_work/service/start.py |  |
| order_construction_attempts.fail_reason | foms/api/construction/orders.py |  | foms/areas/construction_work/service/fail.py |  |
| order_construction_attempts.fail_detail | foms/api/construction/orders.py |  | foms/areas/construction_work/service/fail.py |  |
| orders.deleted_at | foms/api/construction/undo.py, foms/services/orders/construction_finish_service.py |  | foms/services/as_dashboard_display.py |  |
| orders.customer_name | foms/api/cs/as_construction_push.py, foms/services/construction/as_board.py, foms/services/construction/undo_screen.py |  | foms/areas/as_installer/queries/board.py |  |
| order_mutation_receipts.expires_at | foms/api/cs/as_installer_verdict.py |  | foms/areas/as_installer/service/verdict.py |  |
| security_logs.id | foms/api/orders/item_construction_done.py, foms/services/kakao_alimtalk_construction.py, foms/services/orders/items_construction_gate.py |  | 뺌: 주문 화면의 제품별 시공 완료와 알림톡이 남기는 기록(그 구역이 옮긴다) |  |
| security_logs.user_id | foms/api/orders/item_construction_done.py, foms/services/kakao_alimtalk_construction.py, foms/services/orders/items_construction_gate.py |  | foms/services/orders/admin_override.py, foms/services/security_log_writer.py |  |
| security_logs.message | foms/api/orders/item_construction_done.py, foms/services/kakao_alimtalk_construction.py, foms/services/orders/items_construction_gate.py |  | foms/services/orders/admin_override.py, foms/services/security_log_writer.py |  |
| security_logs.action | foms/api/orders/item_construction_done.py, foms/services/kakao_alimtalk_construction.py |  | foms/services/orders/admin_override.py, foms/services/security_log_writer.py |  |
| security_logs.target_type | foms/api/orders/item_construction_done.py, foms/services/kakao_alimtalk_construction.py |  | foms/services/orders/admin_override.py, foms/services/security_log_writer.py |  |
| security_logs.target_id | foms/api/orders/item_construction_done.py, foms/services/kakao_alimtalk_construction.py |  | foms/services/orders/admin_override.py, foms/services/security_log_writer.py |  |
| security_logs.detail | foms/api/orders/item_construction_done.py, foms/services/kakao_alimtalk_construction.py |  | foms/services/orders/admin_override.py, foms/services/security_log_writer.py |  |
| orders.address | foms/services/construction/as_board.py |  | foms/areas/as_installer/queries/board.py |  |
| orders.as_completed_date | foms/services/construction/as_board.py |  | foms/areas/as_installer/queries/board.py |  |
| order_attachments.as_log_id | foms/services/construction/as_visit_done.py, foms/services/construction/done_photos.py |  | foms/areas/construction_home/queries/done_records.py |  |
| order_attachments.sort_order | foms/services/construction/as_visit_done.py, foms/services/construction/done_photos.py |  | foms/areas/construction_home/queries/done_records.py |  |
| order_attachments.file_type | foms/services/construction/done_photos.py, foms/services/construction_dashboard_display.py |  | foms/areas/construction_home/schemas/preview_items.py |  |
| order_attachments.storage_key | foms/services/construction/done_photos.py, foms/services/construction_dashboard_display.py |  | foms/areas/construction_home/schemas/preview_items.py |  |
| order_attachments.deleted_at | foms/services/construction/done_photos.py |  | foms/areas/construction_home/service/done_photos.py (deleted_at) |  |
| order_schedule_dates.id | foms/services/construction/pc_list_wait.py, foms/services/construction/phone_home.py, foms/services/construction/tablet_first.py, foms/services/construction/tablet_view.py, foms/services/orders/item_construction_view.py |  | foms/areas/construction_home/queries/orders.py, foms/areas/construction_home/queries/phone_days.py 등 4곳 |  |
| order_schedule_dates.kind | foms/services/construction/pc_list_wait.py, foms/services/construction/phone_home.py, foms/services/construction/tablet_first.py, foms/services/construction/tablet_view.py, foms/services/orders/item_construction_view.py |  | foms/areas/construction_home/queries/order_days.py, foms/areas/construction_home/queries/orders.py 등 5곳 |  |
| order_schedule_dates.date | foms/services/construction/pc_list_wait.py, foms/services/construction/phone_home.py, foms/services/construction/tablet_first.py, foms/services/construction/tablet_view.py, foms/services/orders/item_construction_view.py |  | foms/areas/construction_home/queries/order_days.py, foms/areas/construction_home/queries/orders.py 등 4곳 |  |
| order_schedule_dates.order_id | foms/services/construction/phone_home.py, foms/services/construction/tablet_first.py, foms/services/construction/tablet_view.py, foms/services/orders/item_construction_view.py |  | foms/areas/construction_home/queries/order_days.py, foms/areas/construction_home/queries/phone_days.py 등 4곳 |  |
| orders.is_erp_order | foms/services/construction/tablet_first.py, foms/web/construction/dashboard.py |  | foms/areas/construction_home/queries/list_scope.py, foms/areas/construction_home/queries/tablet_days.py |  |
| orders.created_at | foms/services/construction/undo_screen.py, foms/services/construction_read_model.py |  | foms/areas/construction_home/queries/orders.py |  |
| order_events.created_at | foms/services/construction/undo_screen.py |  | foms/areas/construction_home/queries/done_records.py |  |
| order_attachments.filename | foms/services/construction_dashboard_display.py |  | foms/areas/construction_home/schemas/preview_items.py |  |
| order_attachments.thumbnail_key | foms/services/construction_dashboard_display.py |  | foms/areas/construction_home/schemas/preview_items.py |  |
| order_attachments.created_at | foms/services/construction_dashboard_display.py |  | foms/areas/construction_home/queries/previews.py |  |
| orders.is_self_measurement | foms/services/construction_read_model.py |  | foms/areas/construction_home/queries/orders.py |  |
| orders.erp_measurement_date | foms/services/construction_read_model.py |  | foms/areas/construction_home/queries/orders.py |  |
| orders.erp_construction_date | foms/services/construction_read_model.py |  | foms/areas/construction_home/queries/orders.py |  |
| notifications.id | foms/services/notifications/installer_notices.py |  | foms/services/notifications/push_sender.py |  |
| notifications.order_id | foms/services/notifications/installer_notices.py |  | foms/services/partners/notify.py |  |
| notifications.notification_type | foms/services/notifications/installer_notices.py |  | foms/services/partners/notify.py |  |
| notifications.target_type | foms/services/notifications/installer_notices.py |  | foms/services/partners/notify.py |  |
| notifications.target_team | foms/services/notifications/installer_notices.py |  | foms/services/notifications/installer_notices.py |  |
| notifications.target_manager_name | foms/services/notifications/installer_notices.py |  | foms/services/notifications/installer_notices.py |  |
| notifications.target_user_id | foms/services/notifications/installer_notices.py |  | foms/services/partners/notify.py |  |
| notifications.title | foms/services/notifications/installer_notices.py |  | foms/services/partners/notify.py |  |
| notifications.message | foms/services/notifications/installer_notices.py |  | foms/services/partners/notify.py |  |
| notifications.created_by_user_id | foms/services/notifications/installer_notices.py |  | foms/services/notifications/installer_notices.py |  |
| notifications.is_read | foms/services/notifications/installer_notices.py |  | foms/services/notifications/installer_notices.py |  |
| orders.phone | foms/web/construction/dashboard.py |  | foms/services/erp_dashboard_search.py |  |
