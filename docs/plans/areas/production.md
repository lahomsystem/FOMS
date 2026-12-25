# 기능 목록: 생산

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (50)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /erp/production/home | foms/web/production/home.py:327 | 저장 · 표 order_attachments, order_events, order_freelancer_links, order_schedule_dates, orders, production_defects, production_drawing_notes, production_inspect_photos, production_material_none, production_material_uses, production_part_marks, production_runs, system_settings, users |  |  |
| GET /erp/production/sheet/<int:order_id> | foms/web/production/home.py:448 | 표 order_assignments, order_attachments, order_events, orders, production_drawing_notes, production_part_marks, production_runs, system_settings, users |  |  |
| GET /erp/production/parts/thumb/<int:order_id> | foms/web/production/part_thumb.py:106 | 대기열 part_thumb_generation · 바깥 storage.py · 표 orders |  |  |
| GET /erp/production/materials | foms/web/production/materials_page.py:27 | 표 system_settings |  |  |
| GET /erp/production/materials/stats | foms/web/production/materials_page.py:45 | 표 system_settings |  |  |
| GET /api/erp/shipment/packing/<int:order_id> | foms/api/shipment/packing.py:175 | 표 orders, system_settings, users |  |  |
| POST /api/erp/shipment/packing/<int:order_id> | foms/api/shipment/packing.py:217 | 저장 · 표 order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/start | foms/api/production/orders.py:521 | 대기열 push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, production_runs, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/complete | foms/api/production/orders.py:686 | 대기열 push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, production_runs, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/rework | foms/api/production/orders.py:713 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_events, orders, production_part_marks, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/cancel | foms/api/production/orders.py:895 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, production_runs, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/uncomplete | foms/api/production/orders.py:993 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, production_runs, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/change-ack | foms/api/production/orders.py:1083 | 저장 · 표 order_events, order_mutation_receipts, orders, security_logs, users |  |  |
| POST /api/orders/<int:order_id>/production/steps | foms/api/production/orders.py:1150 | 저장 · 표 order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/defect | foms/api/production/orders.py:1241 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_attachments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_defects, production_part_marks, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/hold | foms/api/production/orders.py:1415 | 대기열 push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/logistics | foms/api/production/orders.py:1492 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| POST /api/orders/<int:order_id>/production/factory-done | foms/api/production/factory_done.py:47 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, production_runs, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/date-done | foms/api/production/date_done.py:52 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, production_runs, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/as-done | foms/api/production/as_done.py:39 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs |  |  |
| POST /api/production/part-marks | foms/api/production/part_marks.py:251 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, production_runs, security_logs, system_settings, users |  |  |
| POST /api/production/part-marks/basic | foms/api/production/part_marks.py:294 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, production_runs, security_logs, system_settings, users |  |  |
| GET /api/production/part-marks/cancel-preview | foms/api/production/part_marks.py:323 | 표 order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, production_runs, security_logs, system_settings, users |  |  |
| GET /api/production/part-marks/receivers | foms/api/production/part_marks.py:350 | 표 orders, production_part_marks, system_settings, users |  |  |
| GET /api/production/part-marks | foms/api/production/part_marks_read.py:198 | 표 orders, production_part_marks, system_settings |  |  |
| GET /api/production/part-history | foms/api/production/part_history.py:204 | 표 order_events, orders, users |  |  |
| GET /api/production/part-sheet | foms/api/production/part_sheet.py:84 | 표 orders, production_material_none, production_material_uses, production_part_marks, production_runs, system_settings |  |  |
| GET /api/production/alarms/pending | foms/api/production/alarms.py:54 | 표 notification_user_states, notifications, system_settings |  |  |
| POST /api/orders/<int:order_id>/production/defects/<int:defect_id>/resolve | foms/api/production/defects.py:67 | 저장 · 표 order_events, orders, production_defects, security_logs, system_settings |  |  |
| POST /api/production/lang | foms/api/production/lang.py:51 | 저장 · 표 security_logs |  |  |
| GET /api/production/materials | foms/api/production/materials.py:111 | 표 production_materials |  |  |
| POST /api/production/materials | foms/api/production/materials.py:117 | 저장 · 표 production_materials |  |  |
| PATCH /api/production/materials/<int:material_id> | foms/api/production/materials.py:123 | 저장 · 표 production_materials |  |  |
| POST /api/production/materials/reorder | foms/api/production/materials.py:129 | 저장 · 표 production_materials |  |  |
| GET /api/production/materials/free-names | foms/api/production/materials.py:135 | 표 production_material_uses |  |  |
| GET /api/production/materials/stats | foms/api/production/materials.py:141 | 표 order_events, orders, production_material_none, production_materials |  |  |
| POST /api/production/materials/promote | foms/api/production/materials.py:147 | 저장 · 표 production_material_uses, production_materials |  |  |
| GET /api/orders/<int:order_id>/production/materials | foms/api/production/materials.py:153 | 표 orders, production_material_none, production_material_uses |  |  |
| PUT /api/orders/<int:order_id>/production/materials/<path:ident> | foms/api/production/materials.py:159 | 저장 · 표 order_events, orders, production_material_none, production_material_uses, production_materials, security_logs |  |  |
| GET /api/orders/<int:order_id>/remake/form | foms/api/remake.py:204 | 표 orders |  |  |
| POST /api/orders/<int:order_id>/remake/photos | foms/api/remake.py:227 | 저장 · 표 order_attachments, orders, security_logs |  |  |
| POST /api/orders/<int:order_id>/remake | foms/api/remake.py:251 | 대기열 push_for_notification · 바깥 channel_client.py · 실시간 · 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, notification_events, notification_user_states, notifications, order_attachments, order_construction_attempts, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/remake/cancel | foms/api/remake.py:276 | 대기열 push_for_notification · 바깥 channel_client.py · 실시간 · 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, notification_events, notification_user_states, notifications, order_construction_attempts, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/remake/decide | foms/api/remake.py:301 | 대기열 push_for_notification · 바깥 channel_client.py · 실시간 · 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/remake/make | foms/api/remake.py:313 | 대기열 push_for_notification · 바깥 channel_client.py · 실시간 · 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/remake/visit | foms/api/remake.py:331 | 대기열 push_for_notification · 바깥 channel_client.py · 실시간 · 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| POST /api/installer-pay/remake-line | foms/api/remake.py:342 | 대기열 push_for_notification · 바깥 channel_client.py · 실시간 · 저장 · 표 installer_pay_distances, installer_pay_entries, installer_pay_statements, notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, order_schedule_dates, orders, security_logs, system_settings, users |  |  |
| GET /api/production/inspect-photos | foms/api/production/inspect_photos.py:80 | 저장 · 표 orders, production_inspect_photos, production_part_marks, system_settings |  |  |
| POST /api/production/inspect-photos | foms/api/production/inspect_photos.py:99 | 바깥 storage.py · 저장 · 표 order_events, orders, production_inspect_photos, production_part_marks, security_logs, system_settings |  |  |
| DELETE /api/production/inspect-photos/<int:photo_id> | foms/api/production/inspect_photos.py:115 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, orders, production_inspect_photos, security_logs, system_settings |  |  |

## 뒤에서 도는 일 (4)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/orders/remake_state.py | 뺌: 뒤에서 도는 일이라 스위치를 켠 뒤의 일로 미뤘다 | 옛 자리 그대로 |
| auto_advance_production.main | tools/cron/auto_advance_production.py:157 | 닿는 파일 foms/services/production/auto_advance.py, foms/services/production/auto_advance_early.py, foms/services/production/complete_order.py, foms/services/production/date_groups.py, foms/services/production/factory_constants.py, foms/services/production/factory_marks.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py, foms/services/production/order_write_helpers.py, foms/services/production/part_constants.py, foms/services/production/part_marks_query.py, foms/services/production/part_progress.py, foms/services/production/ship_dates.py, foms/services/production/start_run.py, foms/services/production/steps.py | 뺌: 뒤에서 도는 일이라 스위치를 켠 뒤의 일로 미뤘다 | 옛 자리 그대로 |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/orders/remake_state.py | 뺌: 뒤에서 도는 일이라 스위치를 켠 뒤의 일로 미뤘다 | 옛 자리 그대로 |
| push_sender.send_push_for_notification | foms/services/notifications/push_sender.py:770 | 닿는 파일 foms/services/orders/remake_state.py | 뺌: 뒤에서 도는 일이라 스위치를 켠 뒤의 일로 미뤘다 | 옛 자리 그대로 |

## 빌려 쓰는 곳 (285)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/construction/item_done.py → remake_service.close_on_complete | foms/api/construction/item_done.py | 시공 |  |  |
| foms/api/construction/orders.py → remake_service.close_on_complete | foms/api/construction/orders.py | 시공 |  |  |
| foms/api/construction/orders.py → remake_state.REMAKE_GATE_CODE | foms/api/construction/orders.py | 시공 |  |  |
| foms/api/construction/orders.py → remake_state.complete_gate_message | foms/api/construction/orders.py | 시공 |  |  |
| foms/api/construction/orders.py → remake_state.remake_block_body | foms/api/construction/orders.py | 시공 |  |  |
| foms/api/cs/as_orders.py → remake_state.remake_block_body | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/drawing/erp_orders_drawing.py → production_change.apply_production_change_alert | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → production_change.finalize_production_change_alert | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → production.floor_alarm | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → part_board.is_part_thumb_image | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → part_steps_sync.TRIGGER_TRANSFER | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → part_steps_sync.TRIGGER_TRANSFER_CANCEL | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → part_steps_sync.sync_steps_in_drawing_write | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing_fix.py → production.floor_alarm | foms/api/drawing/erp_orders_drawing_fix.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → production_change.apply_production_change_alert | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → production_change.finalize_production_change_alert | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → item_cancel_stop.stop_excluded_sheets | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → item_cancel_tag.ITEM_CANCEL_EVENT | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → part_steps_sync.TRIGGER_ITEM_CANCEL | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → part_steps_sync.sync_steps_in_drawing_write | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_revision.py → production_change.apply_production_change_alert | foms/api/drawing/erp_orders_revision.py | 도면 |  |  |
| foms/api/drawing/erp_orders_revision.py → production_change.finalize_production_change_alert | foms/api/drawing/erp_orders_revision.py | 도면 |  |  |
| foms/api/drawing/erp_orders_sheet_factory.py → production.floor_alarm | foms/api/drawing/erp_orders_sheet_factory.py | 도면 |  |  |
| foms/api/drawing/erp_orders_sheet_factory.py → factory_constants.FACTORIES | foms/api/drawing/erp_orders_sheet_factory.py | 도면 |  |  |
| foms/api/drawing/erp_orders_sheet_factory.py → part_marks_query.order_marks | foms/api/drawing/erp_orders_sheet_factory.py | 도면 |  |  |
| foms/api/erp_orders_structured.py → production_change.apply_production_change_alert | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → production_change.finalize_production_change_alert | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → packing_factory.strip_client_packing_state | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/files/direct_upload.py → inspect_photos.is_inspect_photo_key | foms/api/files/direct_upload.py | 파일 · 공유 링크 |  |  |
| foms/api/notifications/__init__.py → floor_alarm_text.LIKE_ESCAPE | foms/api/notifications/__init__.py | 알림 |  |  |
| foms/api/notifications/__init__.py → floor_alarm_text.LIKE_PATTERN | foms/api/notifications/__init__.py | 알림 |  |  |
| foms/api/notifications/__init__.py → part_access.is_part_admin | foms/api/notifications/__init__.py | 알림 |  |  |
| foms/api/orders/field_update.py → production_change.apply_production_change_alert | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → production_change.finalize_production_change_alert | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → complete_move.production_complete_move_block | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/mobile_delete.py → production_change.apply_production_change_alert | foms/api/orders/mobile_delete.py | 주문 |  |  |
| foms/api/orders/mobile_delete.py → production_change.finalize_production_change_alert | foms/api/orders/mobile_delete.py | 주문 |  |  |
| foms/api/orders/status.py → complete_move.production_complete_move_block | foms/api/orders/status.py | 주문 |  |  |
| foms/api/orders/status.py → part_marks_query.marks_by_order | foms/api/orders/status.py | 주문 |  |  |
| foms/api/production/drawing_notes.py → production.pen_record | foms/api/production/drawing_notes.py | 도면 |  |  |
| foms/api/production/drawing_notes.py → home_access.can_view_production_home | foms/api/production/drawing_notes.py | 도면 |  |  |
| foms/api/production/drawing_request.py → production.floor_alarm | foms/api/production/drawing_request.py | 도면 |  |  |
| foms/api/production/drawing_request.py → part_card_state.order_block | foms/api/production/drawing_request.py | 도면 |  |  |
| foms/api/production/pen_log.py → home_access.can_view_production_home | foms/api/production/pen_log.py | 도면 |  |  |
| foms/api/production/pen_rec.py → home_access.can_view_production_home | foms/api/production/pen_rec.py | 도면 |  |  |
| foms/areas/my_tasks/service/days.py → ship_dates.PANE_PAST | foms/areas/my_tasks/service/days.py | 주문 |  |  |
| foms/areas/my_tasks/service/days.py → ship_dates.pane_key | foms/areas/my_tasks/service/days.py | 주문 |  |  |
| foms/areas/my_tasks/service/gather.py → remake_state.enabled | foms/areas/my_tasks/service/gather.py | 주문 |  |  |
| foms/platform/blueprints.py → production.erp_orders_as_done_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.erp_orders_date_done_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.erp_orders_drawing_request_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.erp_orders_factory_done_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.erp_orders_production_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.erp_orders_production_defects_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.production_alarms_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.production_drawing_notes_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.production_inspect_photos_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.production_lang_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.production_materials_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.production_part_marks_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.production_pen_log_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.production_pen_rec_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → remake.remake_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → production.erp_production_page_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/http.py → home_access.PRODUCTION_VIEW_PATH_PREFIXES | foms/platform/http.py | 공용 틀 · 로그인 |  |  |
| foms/services/construction/drawing_glance.py → change_entry_time.parse_entry_time | foms/services/construction/drawing_glance.py | 도면 |  |  |
| foms/services/construction/drawing_glance.py → defect_board.WINDOW_DAYS | foms/services/construction/drawing_glance.py | 도면 |  |  |
| foms/services/construction/drawing_glance.py → production_change_alerts.is_hotfix_transfer | foms/services/construction/drawing_glance.py | 도면 |  |  |
| foms/services/construction/phone_home.py → remake_state.card_view | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/phone_home.py → remake_state.enabled | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/phone_home.py → inspect_photo_field.attach_card_photos | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/phone_home.py → packing_factory.packing_glance | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → remake_state.enabled | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first_cells.py → production_home_read_model.production_home_steps | foms/services/construction/tablet_first_cells.py | 시공 |  |  |
| foms/services/construction/tablet_first_cells.py → packing_factory.packing_glance | foms/services/construction/tablet_first_cells.py | 시공 |  |  |
| foms/services/construction/tablet_view.py → remake_state.enabled | foms/services/construction/tablet_view.py | 시공 |  |  |
| foms/services/construction/undo.py → remake_service.reproject | foms/services/construction/undo.py | 시공 |  |  |
| foms/services/construction/undo.py → remake_state.open_cycle | foms/services/construction/undo.py | 시공 |  |  |
| foms/services/construction_dashboard_display.py → remake_state.card_view | foms/services/construction_dashboard_display.py | 시공 |  |  |
| foms/services/construction_workmode_fields.py → production_dashboard_display._production_first_item | foms/services/construction_workmode_fields.py | 시공 |  |  |
| foms/services/construction_workmode_fields.py → production_dashboard_display._production_spec_display | foms/services/construction_workmode_fields.py | 시공 |  |  |
| foms/services/context_processors.py → remake_state.enabled | foms/services/context_processors.py | 공용 틀 · 로그인 |  |  |
| foms/services/context_processors.py → screen_flags.production_template_flags | foms/services/context_processors.py | 공용 틀 · 로그인 |  |  |
| foms/services/drawing/request_drawer_as.py → part_mark_rules.subject_particle | foms/services/drawing/request_drawer_as.py | 도면 |  |  |
| foms/services/drawing_fix_progress.py → production.mark_crew | foms/services/drawing_fix_progress.py | 도면 |  |  |
| foms/services/drawing_fix_progress.py → part_constants.MARK_STATE_BASIC | foms/services/drawing_fix_progress.py | 도면 |  |  |
| foms/services/drawing_fix_progress.py → part_constants.MARK_STATE_DONE | foms/services/drawing_fix_progress.py | 도면 |  |  |
| foms/services/drawing_fix_progress.py → part_constants.MARK_STATE_NEED | foms/services/drawing_fix_progress.py | 도면 |  |  |
| foms/services/drawing_fix_progress.py → part_constants.PRODUCTION_PART_KEYS | foms/services/drawing_fix_progress.py | 도면 |  |  |
| foms/services/drawing_fix_progress.py → part_constants.PRODUCTION_PART_LABELS | foms/services/drawing_fix_progress.py | 도면 |  |  |
| foms/services/drawing_fix_progress.py → part_mark_rules.subject_particle | foms/services/drawing_fix_progress.py | 도면 |  |  |
| foms/services/drawing_fix_progress.py → part_progress.marks_by_part | foms/services/drawing_fix_progress.py | 도면 |  |  |
| foms/services/drawing_workbench_production.py → factory_constants.FACTORIES | foms/services/drawing_workbench_production.py | 도면 |  |  |
| foms/services/drawing_workbench_production.py → factory_constants.factory_label | foms/services/drawing_workbench_production.py | 도면 |  |  |
| foms/services/drawing_workbench_production.py → part_constants.PRODUCTION_PART_LABELS | foms/services/drawing_workbench_production.py | 도면 |  |  |
| foms/services/drawing_workbench_production.py → part_constants.WORK_PART_KEYS | foms/services/drawing_workbench_production.py | 도면 |  |  |
| foms/services/drawing_workbench_production.py → part_marks_query.marks_by_order | foms/services/drawing_workbench_production.py | 도면 |  |  |
| foms/services/drawing_workbench_read_model.py → ship_dates.window_condition | foms/services/drawing_workbench_read_model.py | 도면 |  |  |
| foms/services/erp_actions/preview.py → production_change_alerts.PROD_STAGES | foms/services/erp_actions/preview.py | 주문 |  |  |
| foms/services/erp_order_deeplink.py → home_access.PRODUCTION_HOME_PATH | foms/services/erp_order_deeplink.py | 주문 |  |  |
| foms/services/erp_order_deeplink.py → nav_target.HOME_ORDER_PARAM | foms/services/erp_order_deeplink.py | 주문 |  |  |
| foms/services/erp_order_deeplink.py → nav_target.PRODUCTION_HOME_ENDPOINT | foms/services/erp_order_deeplink.py | 주문 |  |  |
| foms/services/erp_template_filters.py → factory_chip.factory_chips | foms/services/erp_template_filters.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_template_filters.py → factory_chip.factory_item_chips | foms/services/erp_template_filters.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_template_filters.py → factory_chip.factory_line_chips | foms/services/erp_template_filters.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_template_filters.py → factory_chip.factory_order_chips | foms/services/erp_template_filters.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_template_filters.py → packing_entry.packing_prod_entry | foms/services/erp_template_filters.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_template_filters.py → packing_factory.packing_glance | foms/services/erp_template_filters.py | 공용 틀 · 로그인 |  |  |
| foms/services/foms_split_view.py → nav_target.production_nav_href | foms/services/foms_split_view.py | 공용 틀 · 로그인 |  |  |
| foms/services/installer_pay/month_view.py → ship_dates.loaded_build_days | foms/services/installer_pay/month_view.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/remake_lines.py → remake_state.OPEN_STATUSES | foms/services/installer_pay/remake_lines.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/remake_lines.py → remake_state.enabled | foms/services/installer_pay/remake_lines.py | 수당 · 시공비 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → separate_rows.has_workers | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → separate_rows.is_outsource_sd | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → separate_rows.stored_sep_map | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → ship_dates.due_day | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → ship_dates.kind_word | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → ship_dates.ship_dates | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → ship_dates.window_condition | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → production_dashboard_display._production_first_item | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → production_dashboard_display._production_product_label | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_factory_request_push.py → nav_target.PRODUCTION_CHANGES_HREF | foms/services/notifications/drawing_factory_request_push.py | 도면 |  |  |
| foms/services/notifications/installer_notice_text.py → remake_state.open_cycle | foms/services/notifications/installer_notice_text.py | 시공 |  |  |
| foms/services/notifications/installer_notices.py → production_defect_notice.sales_names | foms/services/notifications/installer_notices.py | 시공 |  |  |
| foms/services/notifications/link_target.py → production_defect_notice.NOTIFICATION_TYPE | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → floor_alarm_text.PREFIX | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → home_access.PRODUCTION_HOME_PATH | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → nav_target.PRODUCTION_CHANGES_HREF | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → nav_target.production_defect_href | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → nav_target.production_order_href | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/realtime_notifications.py → home_access.can_view_production_home | foms/services/notifications/realtime_notifications.py | 알림 |  |  |
| foms/services/notifications/type_catalog.py → production.floor_alarm_text | foms/services/notifications/type_catalog.py | 알림 |  |  |
| foms/services/order_date_sync.py → remake_state.schedule_rows | foms/services/order_date_sync.py | 주문 |  |  |
| foms/services/orders/admin_override.py → remake_state.REMAKE_ACTIVE_CODE | foms/services/orders/admin_override.py | 관리자 · 기록 |  |  |
| foms/services/orders/admin_override.py → steps.STEPS_INCOMPLETE_CODE | foms/services/orders/admin_override.py | 관리자 · 기록 |  |  |
| foms/services/orders/as_late_day.py → remake_state.schedule_rows | foms/services/orders/as_late_day.py | AS |  |  |
| foms/services/orders/as_round_images.py → part_mark_rules.subject_particle | foms/services/orders/as_round_images.py | AS |  |  |
| foms/services/orders/board_state_display.py → nav_target.production_order_link | foms/services/orders/board_state_display.py | 주문 |  |  |
| foms/services/orders/board_state_display.py → nav_target.request_user | foms/services/orders/board_state_display.py | 주문 |  |  |
| foms/services/orders/board_state_display.py → production_read_model._kpi_stage_label_from_erp_stage | foms/services/orders/board_state_display.py | 주문 |  |  |
| foms/services/orders/board_state_display.py → production_read_model.fetch_production_current_run_ids | foms/services/orders/board_state_display.py | 주문 |  |  |
| foms/services/orders/complete_path_policy.py → remake_state.REMAKE_ACTIVE_CODE | foms/services/orders/complete_path_policy.py | 주문 |  |  |
| foms/services/orders/complete_path_policy.py → remake_state.remake_open | foms/services/orders/complete_path_policy.py | 주문 |  |  |
| foms/services/orders/construction_finish_service.py → remake_state.remake_open | foms/services/orders/construction_finish_service.py | 시공 |  |  |
| foms/services/orders/construction_schedule.py → production_change.apply_production_change_alert | foms/services/orders/construction_schedule.py | 시공 |  |  |
| foms/services/orders/construction_schedule.py → production_change.finalize_production_change_alert | foms/services/orders/construction_schedule.py | 시공 |  |  |
| foms/services/orders/cs_complete_service.py → remake_service.close_on_forced_complete | foms/services/orders/cs_complete_service.py | AS |  |  |
| foms/services/orders/cs_complete_service.py → remake_state.REMAKE_ACTIVE_CODE | foms/services/orders/cs_complete_service.py | AS |  |  |
| foms/services/orders/cs_complete_service.py → remake_state.remake_open | foms/services/orders/cs_complete_service.py | AS |  |  |
| foms/services/orders/drawing_blank_cleanup.py → item_cancel_stop.stop_excluded_sheets | foms/services/orders/drawing_blank_cleanup.py | 도면 |  |  |
| foms/services/orders/drawing_blank_cleanup.py → part_steps_sync.sync_steps_in_drawing_write | foms/services/orders/drawing_blank_cleanup.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → production.mark_crew | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → factory_constants.DEFAULT_FACTORY | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → factory_constants.FACTORIES | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → factory_constants.FACTORY_2 | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → factory_constants.factory_label | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → part_constants.PRODUCTION_PART_KEYS | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → part_constants.PRODUCTION_PART_LABELS | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → part_mark_rules.subject_particle | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → part_mark_rules.toward_particle | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → part_progress.cards_used | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory.py → steps.step_done_map | foms/services/orders/drawing_factory.py | 도면 |  |  |
| foms/services/orders/drawing_factory_view.py → factory_constants.FACTORIES | foms/services/orders/drawing_factory_view.py | 도면 |  |  |
| foms/services/orders/drawing_factory_view.py → factory_constants.factory_label | foms/services/orders/drawing_factory_view.py | 도면 |  |  |
| foms/services/orders/drawing_fix_requests.py → factory_scope.other_factory_message | foms/services/orders/drawing_fix_requests.py | 도면 |  |  |
| foms/services/orders/drawing_fix_requests.py → part_access.VIEW_ADMIN | foms/services/orders/drawing_fix_requests.py | 도면 |  |  |
| foms/services/orders/drawing_fix_requests.py → part_access.VIEW_PART | foms/services/orders/drawing_fix_requests.py | 도면 |  |  |
| foms/services/orders/drawing_fix_requests.py → part_access.VIEW_SUB | foms/services/orders/drawing_fix_requests.py | 도면 |  |  |
| foms/services/orders/drawing_fix_requests.py → part_access.can_write_sheet | foms/services/orders/drawing_fix_requests.py | 도면 |  |  |
| foms/services/orders/drawing_fix_requests.py → part_access.part_view_mode | foms/services/orders/drawing_fix_requests.py | 도면 |  |  |
| foms/services/orders/drawing_fix_requests.py → part_card_state.BLOCK_REVISE | foms/services/orders/drawing_fix_requests.py | 도면 |  |  |
| foms/services/orders/drawing_fix_requests.py → part_card_state.order_block | foms/services/orders/drawing_fix_requests.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → remake_service.advance_after_drawing_fix | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → order_card_carry.carry_order_card | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → order_card_carry.first_arrival | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → order_card_carry.leftover_order_card | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → part_mark_write.actor_name | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → part_steps_sync.StepChange | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → part_steps_sync.TRIGGER_TRANSFER | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → part_steps_sync.apply_part_step_changes | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → part_steps_sync.step_event_rows | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → step_expand.expand_hand_step | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → steps.step_done_map | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_fix_transfer.py → packing_factory.release_packing_checks | foms/services/orders/drawing_fix_transfer.py | 도면 |  |  |
| foms/services/orders/drawing_handover_view.py → ship_dates.due_day | foms/services/orders/drawing_handover_view.py | 도면 |  |  |
| foms/services/orders/drawing_hotfix_factory.py → production.floor_alarm | foms/services/orders/drawing_hotfix_factory.py | 도면 |  |  |
| foms/services/orders/drawing_hotfix_factory.py → factory_constants.DEFAULT_FACTORY | foms/services/orders/drawing_hotfix_factory.py | 도면 |  |  |
| foms/services/orders/drawing_hotfix_factory.py → factory_constants.FACTORIES | foms/services/orders/drawing_hotfix_factory.py | 도면 |  |  |
| foms/services/orders/drawing_hotfix_factory.py → part_marks_query.order_marks | foms/services/orders/drawing_hotfix_factory.py | 도면 |  |  |
| foms/services/orders/final_pen_save.py → part_board.is_part_thumb_image | foms/services/orders/final_pen_save.py | 도면 |  |  |
| foms/services/orders/item_construction_view.py → date_groups.date_done_map | foms/services/orders/item_construction_view.py | 시공 |  |  |
| foms/services/orders/order_create.py → packing_factory.strip_client_packing_state | foms/services/orders/order_create.py | 주문 |  |  |
| foms/services/orders/schedule_row_kind.py → remake_state.OPEN_STATUSES | foms/services/orders/schedule_row_kind.py | 주문 |  |  |
| foms/services/orders/soft_delete.py → remake_service.close_on_order_cancel | foms/services/orders/soft_delete.py | 주문 |  |  |
| foms/services/orders/stage_override.py → factory_marks.clear_date_done | foms/services/orders/stage_override.py | 주문 |  |  |
| foms/services/orders/stage_override.py → factory_marks.clear_factory_marks | foms/services/orders/stage_override.py | 주문 |  |  |
| foms/services/production/drawing_arrival.py → lang.EN | foms/services/production/drawing_arrival.py | 도면 |  |  |
| foms/services/production/drawing_arrival.py → lang.KO | foms/services/production/drawing_arrival.py | 도면 |  |  |
| foms/services/production/drawing_arrival.py → lang.STRIP_SCOPE | foms/services/production/drawing_arrival.py | 도면 |  |  |
| foms/services/production/drawing_arrival.py → lang.inner | foms/services/production/drawing_arrival.py | 도면 |  |  |
| foms/services/production/drawing_arrival.py → lang.t | foms/services/production/drawing_arrival.py | 도면 |  |  |
| foms/services/production/drawing_arrival.py → ship_dates.row_due | foms/services/production/drawing_arrival.py | 도면 |  |  |
| foms/services/production/drawing_item_link.py → date_groups.split_day_items | foms/services/production/drawing_item_link.py | 도면 |  |  |
| foms/services/production/drawing_note_write.py → production.pen_record | foms/services/production/drawing_note_write.py | 도면 |  |  |
| foms/services/production/drawing_note_write.py → part_board.is_part_thumb_image | foms/services/production/drawing_note_write.py | 도면 |  |  |
| foms/services/production/drawing_note_write.py → part_mark_notes.actor_name | foms/services/production/drawing_note_write.py | 도면 |  |  |
| foms/services/production/drawing_notes_read.py → production.pen_record | foms/services/production/drawing_notes_read.py | 도면 |  |  |
| foms/services/production/pen_record.py → part_constants.account_pen_first | foms/services/production/pen_record.py | 도면 |  |  |
| foms/services/production/pen_record.py → part_constants.account_pen_write | foms/services/production/pen_record.py | 도면 |  |  |
| foms/services/production/pen_record.py → write_access.can_write_production | foms/services/production/pen_record.py | 도면 |  |  |
| foms/services/production/request_pen_copy.py → production.pen_record | foms/services/production/request_pen_copy.py | 도면 |  |  |
| foms/services/production_drawing_gate_display.py → part_mark_gates.REVISING_MESSAGE | foms/services/production_drawing_gate_display.py | 도면 |  |  |
| foms/services/shipment/item_load.py → factory_constants.FACTORIES | foms/services/shipment/item_load.py | 출고 |  |  |
| foms/services/shipment/item_load.py → factory_constants.FACTORY_1 | foms/services/shipment/item_load.py | 출고 |  |  |
| foms/services/shipment/item_load.py → factory_constants.normalize_factory | foms/services/shipment/item_load.py | 출고 |  |  |
| foms/services/shipment/load_line.py → factory_constants.FACTORIES | foms/services/shipment/load_line.py | 출고 |  |  |
| foms/services/shipment/load_line.py → factory_constants.FACTORY_2 | foms/services/shipment/load_line.py | 출고 |  |  |
| foms/services/shipment/load_line.py → factory_constants.factory_label | foms/services/shipment/load_line.py | 출고 |  |  |
| foms/services/shipment/readiness.py → factory_constants.factory_label | foms/services/shipment/readiness.py | 출고 |  |  |
| foms/services/shipment/readiness.py → part_progress.parts_progress | foms/services/shipment/readiness.py | 출고 |  |  |
| foms/services/shipment/readiness.py → pre_measure.PRE_MEASURE_LABEL | foms/services/shipment/readiness.py | 출고 |  |  |
| foms/services/shipment/readiness.py → ship_dates.due_day | foms/services/shipment/readiness.py | 출고 |  |  |
| foms/services/shipment/readiness.py → ship_dates.order_ship_dates | foms/services/shipment/readiness.py | 출고 |  |  |
| foms/services/shipment/readiness.py → production_home_read_model.production_home_stage | foms/services/shipment/readiness.py | 출고 |  |  |
| foms/services/shipment/readiness.py → production_home_read_model.production_home_steps | foms/services/shipment/readiness.py | 출고 |  |  |
| foms/services/shipment/readiness.py → packing_items.packing_state | foms/services/shipment/readiness.py | 출고 |  |  |
| foms/services/shipment/separate_day_counts.py → ship_dates.on_loading_condition | foms/services/shipment/separate_day_counts.py | 출고 |  |  |
| foms/services/shipment/separate_install.py → ship_dates.SHIP_LOAD | foms/services/shipment/separate_install.py | 출고 |  |  |
| foms/services/shipment/separate_install.py → ship_dates.loaded_build_days | foms/services/shipment/separate_install.py | 출고 |  |  |
| foms/services/shipment/separate_install.py → ship_dates.loading_day | foms/services/shipment/separate_install.py | 출고 |  |  |
| foms/services/shipment_dashboard_helpers.py → remake_board.remake_visit_dates | foms/services/shipment_dashboard_helpers.py | 출고 |  |  |
| foms/services/shipment_dashboard_helpers.py → remake_board.remake_visit_items | foms/services/shipment_dashboard_helpers.py | 출고 |  |  |
| foms/services/shipment_read_model.py → remake_board.remake_visit_dates | foms/services/shipment_read_model.py | 출고 |  |  |
| foms/web/auth/routes.py → production.mark_crew | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → factory_constants.FACTORY_2 | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → factory_constants.FACTORY_LABELS | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → factory_constants.account_production_factory | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → factory_constants.factory_label | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → factory_constants.normalize_factory | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → factory_constants.production_factory_for_team | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → factory_constants.stored_production_factory | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → lang.EN | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → lang.KO | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → lang.column_value | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → lang.normalize_lang | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → lang.stored_lang | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.PRODUCTION_PART_DEFS | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.account_production_lead | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.account_production_parts | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.normalize_production_parts | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.pen_flag_for | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.production_lead_for_team | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.production_part_columns | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.production_parts_label | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.stored_production_lead | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_constants.stored_production_parts | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/auth/routes.py → part_mark_rules.subject_particle | foms/web/auth/routes.py | 공용 틀 · 로그인 |  |  |
| foms/web/construction/dashboard.py → inspect_photo_field.attach_card_photos | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/drawing/workbench.py → home_access.can_view_production_home | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench_board.py → remake_notice._customer | foms/web/drawing/workbench_board.py | 도면 |  |  |
| foms/web/drawing/workbench_board.py → ship_dates.SHIP_LOAD | foms/web/drawing/workbench_board.py | 도면 |  |  |
| foms/web/drawing/workbench_board.py → ship_dates.SHIP_WISH | foms/web/drawing/workbench_board.py | 도면 |  |  |
| foms/web/drawing/workbench_board.py → ship_dates.ship_fields | foms/web/drawing/workbench_board.py | 도면 |  |  |
| foms/web/orders/dashboard.py → defect_board_read.mark_open_defects | foms/web/orders/dashboard.py | 현황판 · 검색 |  |  |
| foms/web/orders/trash.py → production_change.apply_production_change_alert | foms/web/orders/trash.py | 주문 |  |  |
| foms/web/orders/trash.py → production_change.finalize_production_change_alert | foms/web/orders/trash.py | 주문 |  |  |
| foms/web/shipment/dashboard.py → inspect_photo_field.attach_row_counts | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → part_marks_query.order_marks | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → production_read_model.fetch_production_current_run_ids | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → remake_board.attach_remake_visit_text | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → remake_board.build_remake_board | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → remake_board.kind_condition | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/phone_sheet.py → production.inspect_photos | foms/web/shipment/phone_sheet.py | 출고 |  |  |
| foms/web/shipment/phone_sheet.py → inspect_photo_field.field_view | foms/web/shipment/phone_sheet.py | 출고 |  |  |
| foms/web/shipment/phone_sheet.py → packing_factory.packing_glance | foms/web/shipment/phone_sheet.py | 출고 |  |  |
| foms/web/shipment/phone_view.py → packing_factory.packing_glance | foms/web/shipment/phone_view.py | 출고 |  |  |
| tools/cron/auto_advance_production.py → auto_advance.ADVANCED | tools/cron/auto_advance_production.py | 생산 |  |  |
| tools/cron/auto_advance_production.py → auto_advance.DATES_MARKED | tools/cron/auto_advance_production.py | 생산 |  |  |
| tools/cron/auto_advance_production.py → auto_advance.advance_one | tools/cron/auto_advance_production.py | 생산 |  |  |
| tools/cron/auto_advance_production.py → auto_advance.batch_name | tools/cron/auto_advance_production.py | 생산 |  |  |
| tools/cron/auto_advance_production.py → auto_advance.candidate_ids | tools/cron/auto_advance_production.py | 생산 |  |  |
| tools/cron/auto_advance_production.py → auto_advance_early.MOVED | tools/cron/auto_advance_production.py | 생산 |  |  |
| tools/cron/auto_advance_production.py → auto_advance_early.early_candidate_ids | tools/cron/auto_advance_production.py | 생산 |  |  |
| tools/cron/auto_advance_production.py → auto_advance_early.move_early_one | tools/cron/auto_advance_production.py | 생산 |  |  |
| tools/ops/clear_production_date_done.py → production.date_done_clear | tools/ops/clear_production_date_done.py | 생산 |  |  |

## 빌려 쓰는 화면 파일 (29)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| static/js/drawing/foms-drawing-final-pen-zoom.js → static/js/production/foms-production-parts-zoom.js | static/js/drawing/foms-drawing-final-pen-zoom.js | 도면 |  |  |
| templates/auth/user_list.html → static/css/components/foms-factory-chip.css | templates/auth/user_list.html | 관리자 · 기록 |  |  |
| templates/construction/dashboard.html → static/css/components/foms-packing.css | templates/construction/dashboard.html | 시공 |  |  |
| templates/construction/dashboard.html → static/css/components/foms-remake-phone.css | templates/construction/dashboard.html | 시공 |  |  |
| templates/construction/partials/dashboard_body.html → templates/construction/partials/remake_report_sheet.html | templates/construction/partials/dashboard_body.html | 시공 |  |  |
| templates/construction/partials/dashboard_body.html → static/js/shipment/foms-packing.js | templates/construction/partials/dashboard_body.html | 시공 |  |  |
| templates/construction/partials/dashboard_fragment.html → static/css/components/foms-packing.css | templates/construction/partials/dashboard_fragment.html | 시공 |  |  |
| templates/construction/partials/dashboard_fragment.html → static/css/components/foms-remake-phone.css | templates/construction/partials/dashboard_fragment.html | 시공 |  |  |
| templates/construction/partials/mobile_home.html → templates/shipment/partials/packing_factory_assets.html | templates/construction/partials/mobile_home.html | 시공 |  |  |
| templates/construction/partials/mobile_home.html → templates/shipment/partials/packing_sheet.html | templates/construction/partials/mobile_home.html | 시공 |  |  |
| templates/construction/partials/mobile_queue.html → templates/shipment/partials/packing_factory_assets.html | templates/construction/partials/mobile_queue.html | 시공 |  |  |
| templates/construction/partials/mobile_queue.html → templates/shipment/partials/packing_sheet.html | templates/construction/partials/mobile_queue.html | 시공 |  |  |
| templates/construction/partials/mobile_site_detail.html → templates/shipment/partials/packing_factory_assets.html | templates/construction/partials/mobile_site_detail.html | 시공 |  |  |
| templates/construction/partials/mobile_site_detail.html → templates/shipment/partials/packing_sheet.html | templates/construction/partials/mobile_site_detail.html | 시공 |  |  |
| templates/construction/partials/tablet_first_body.html → templates/partials/shared/css_bundles/foms-packing-factory.html | templates/construction/partials/tablet_first_body.html | 시공 |  |  |
| templates/drawing/partials/workbench_dashboard_body.html → static/css/components/foms-factory-chip.css | templates/drawing/partials/workbench_dashboard_body.html | 도면 |  |  |
| templates/drawing/partials/workbench_detail_body.html → templates/partials/shared/css_bundles/sheet-factory.html | templates/drawing/partials/workbench_detail_body.html | 도면 |  |  |
| templates/drawing/partials/workbench_final_pen.html → static/css/contexts/production/parts.css | templates/drawing/partials/workbench_final_pen.html | 도면 |  |  |
| templates/drawing/partials/workbench_fix_progress.html → static/css/components/foms-factory-chip.css | templates/drawing/partials/workbench_fix_progress.html | 도면 |  |  |
| templates/drawing/wizard.html → templates/partials/shared/css_bundles/sheet-factory.html | templates/drawing/wizard.html | 도면 |  |  |
| templates/partials/shared/css_bundles/foms-load-split.html → static/css/components/foms-factory-chip.css | templates/partials/shared/css_bundles/foms-load-split.html | 출고 |  |  |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/foundation/foms-tablet-production-kanban.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/js_chains/shipment-entry.html → static/js/shipment/foms-packing.js | templates/partials/shared/js_chains/shipment-entry.html | 출고 |  |  |
| templates/shipment/dashboard.html → static/css/components/foms-packing.css | templates/shipment/dashboard.html | 출고 |  |  |
| templates/shipment/partials/dashboard_fragment.html → static/css/components/foms-packing.css | templates/shipment/partials/dashboard_fragment.html | 출고 |  |  |
| templates/shipment/partials/dashboard_main.html → templates/shipment/partials/remake_board.html | templates/shipment/partials/dashboard_main.html | 출고 |  |  |
| templates/shipment/partials/partner_request_board.html → static/css/components/foms-factory-chip.css | templates/shipment/partials/partner_request_board.html | 협력사 |  |  |
| templates/shipment/partials/shipment_phone.html → templates/shipment/partials/packing_factory_assets.html | templates/shipment/partials/shipment_phone.html | 출고 |  |  |
| templates/shipment/partials/shipment_phone.html → templates/shipment/partials/packing_sheet.html | templates/shipment/partials/shipment_phone.html | 출고 |  |  |

## JS 듣는 움직임 (135)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-remake-cancel.js hidden.bs.modal | static/js/construction/foms-remake-cancel.js:40 |  |  |  |
| foms-remake-cancel.js click | static/js/construction/foms-remake-cancel.js:57 |  |  |  |
| foms-remake-report.js click | static/js/construction/foms-remake-report.js:244 |  |  |  |
| foms-remake-report.js change | static/js/construction/foms-remake-report.js:269 |  |  |  |
| foms-remake-report.js input | static/js/construction/foms-remake-report.js:275 |  |  |  |
| foms-remake-report.js keydown | static/js/construction/foms-remake-report.js:279 |  |  |  |
| foms-production-as-done.js click | static/js/production/foms-production-as-done.js:115 |  |  |  |
| foms-production-defect-report.js keydown | static/js/production/foms-production-defect-report.js:122 |  |  |  |
| foms-production-defect-report.js click | static/js/production/foms-production-defect-report.js:263 |  |  |  |
| foms-production-defect-report.js change | static/js/production/foms-production-defect-report.js:280 |  |  |  |
| foms-production-defects.js click | static/js/production/foms-production-defects.js:149 |  |  |  |
| foms-production-edit.js foms:erp-shell-fragment-swapped | static/js/production/foms-production-edit.js:41 |  |  |  |
| foms-production-edit.js foms:main-content-swapped | static/js/production/foms-production-edit.js:42 |  |  |  |
| foms-production-edit.js click | static/js/production/foms-production-edit.js:44 |  |  |  |
| foms-production-flow.js click | static/js/production/foms-production-flow.js:202 |  |  |  |
| foms-production-home-days.js click | static/js/production/foms-production-home-days.js:125 |  |  |  |
| foms-production-home-steps.js click | static/js/production/foms-production-home-steps.js:244 |  |  |  |
| foms-production-home.js input | static/js/production/foms-production-home.js:98 |  |  |  |
| foms-production-home.js click | static/js/production/foms-production-home.js:190, static/js/production/foms-production-home.js:243 |  |  |  |
| foms-production-home.js resize | static/js/production/foms-production-home.js:290 |  |  |  |
| foms-production-home.js online | static/js/production/foms-production-home.js:291 |  |  |  |
| foms-production-home.js offline | static/js/production/foms-production-home.js:292 |  |  |  |
| foms-production-home.js foms:shell-fragment-checked | static/js/production/foms-production-home.js:294 |  |  |  |
| foms-production-home.js foms:prod-parts-synced | static/js/production/foms-production-home.js:295 |  |  |  |
| foms-production-inspect-photos.js click | static/js/production/foms-production-inspect-photos.js:201, static/js/production/foms-production-inspect-photos.js:224 |  |  |  |
| foms-production-inspect-photos.js change | static/js/production/foms-production-inspect-photos.js:217 |  |  |  |
| foms-production-inspect-photos.js keydown | static/js/production/foms-production-inspect-photos.js:247 |  |  |  |
| foms-production-inspect-photos.js foms:prod-parts-written | static/js/production/foms-production-inspect-photos.js:248 |  |  |  |
| foms-production-lang.js DOMContentLoaded | static/js/production/foms-production-lang.js:102 |  |  |  |
| foms-production-lang.js foms:erp-shell-fragment-swapped | static/js/production/foms-production-lang.js:103 |  |  |  |
| foms-production-materials-admin-view.js change | static/js/production/foms-production-materials-admin-view.js:33, static/js/production/foms-production-materials-admin-view.js:105 |  |  |  |
| foms-production-materials-admin-view.js click | static/js/production/foms-production-materials-admin-view.js:51, static/js/production/foms-production-materials-admin-view.js:93, static/js/production/foms-production-materials-admin-view.js:136, static/js/production/foms-production-materials-admin-view.js:166 |  |  |  |
| foms-production-materials-admin-view.js keydown | static/js/production/foms-production-materials-admin-view.js:62 |  |  |  |
| foms-production-materials-admin.js click | static/js/production/foms-production-materials-admin.js:130 |  |  |  |
| foms-production-materials-picker.js click | static/js/production/foms-production-materials-picker.js:30, static/js/production/foms-production-materials-picker.js:43 |  |  |  |
| foms-production-materials-stats.js click | static/js/production/foms-production-materials-stats.js:206 |  |  |  |
| foms-production-materials-stats.js change | static/js/production/foms-production-materials-stats.js:228 |  |  |  |
| foms-production-materials-view.js click | static/js/production/foms-production-materials-view.js:44, static/js/production/foms-production-materials-view.js:59, static/js/production/foms-production-materials-view.js:78, static/js/production/foms-production-materials-view.js:83, static/js/production/foms-production-materials-view.js:91, static/js/production/foms-production-materials-view.js:110, static/js/production/foms-production-materials-view.js:127, static/js/production/foms-production-materials-view.js:193 |  |  |  |
| foms-production-materials-view.js input | static/js/production/foms-production-materials-view.js:126 |  |  |  |
| foms-production-materials-view.js load | static/js/production/foms-production-materials-view.js:163 |  |  |  |
| foms-production-materials.js click | static/js/production/foms-production-materials.js:184, static/js/production/foms-production-materials.js:197, static/js/production/foms-production-materials.js:209, static/js/production/foms-production-materials.js:225 |  |  |  |
| foms-production-materials.js keydown | static/js/production/foms-production-materials.js:204, static/js/production/foms-production-materials.js:226 |  |  |  |
| foms-production-parts-claim.js click | static/js/production/foms-production-parts-claim.js:197, static/js/production/foms-production-parts-claim.js:255 |  |  |  |
| foms-production-parts-claim.js keydown | static/js/production/foms-production-parts-claim.js:266 |  |  |  |
| foms-production-parts-finish.js foms:prod-parts-written | static/js/production/foms-production-parts-finish.js:122 |  |  |  |
| foms-production-parts-finish.js click | static/js/production/foms-production-parts-finish.js:142, static/js/production/foms-production-parts-finish.js:151 |  |  |  |
| foms-production-parts-fresh.js foms:part-card-updated | static/js/production/foms-production-parts-fresh.js:114 |  |  |  |
| foms-production-parts-fresh.js foms:prod-parts-written | static/js/production/foms-production-parts-fresh.js:115 |  |  |  |
| foms-production-parts-live.js click | static/js/production/foms-production-parts-live.js:166 |  |  |  |
| foms-production-parts-live.js visibilitychange | static/js/production/foms-production-parts-live.js:176 |  |  |  |
| foms-production-parts-modal.js click | static/js/production/foms-production-parts-modal.js:141 |  |  |  |
| foms-production-parts-modal.js keydown | static/js/production/foms-production-parts-modal.js:286 |  |  |  |
| foms-production-parts-near.js click | static/js/production/foms-production-parts-near.js:30 |  |  |  |
| foms-production-parts-swipe.js load | static/js/production/foms-production-parts-swipe.js:116 |  |  |  |
| foms-production-parts-swipe.js error | static/js/production/foms-production-parts-swipe.js:117 |  |  |  |
| foms-production-parts-swipe.js dragstart | static/js/production/foms-production-parts-swipe.js:118 |  |  |  |
| foms-production-parts-swipe.js pointerdown | static/js/production/foms-production-parts-swipe.js:119 |  |  |  |
| foms-production-parts-swipe.js pointermove | static/js/production/foms-production-parts-swipe.js:126 |  |  |  |
| foms-production-parts-swipe.js pointerup | static/js/production/foms-production-parts-swipe.js:136 |  |  |  |
| foms-production-parts-swipe.js pointercancel | static/js/production/foms-production-parts-swipe.js:143 |  |  |  |
| foms-production-parts-swipe.js click | static/js/production/foms-production-parts-swipe.js:144 |  |  |  |
| foms-production-parts-swipe.js keydown | static/js/production/foms-production-parts-swipe.js:159 |  |  |  |
| foms-production-parts-viewer.js load | static/js/production/foms-production-parts-viewer.js:222 |  |  |  |
| foms-production-parts-viewer.js error | static/js/production/foms-production-parts-viewer.js:223, static/js/production/foms-production-parts-viewer.js:270 |  |  |  |
| foms-production-parts-viewer.js click | static/js/production/foms-production-parts-viewer.js:244 |  |  |  |
| foms-production-parts-viewer.js keydown | static/js/production/foms-production-parts-viewer.js:287 |  |  |  |
| foms-production-parts-viewer.js foms:part-card-updated | static/js/production/foms-production-parts-viewer.js:294 |  |  |  |
| foms-production-parts-zoom.js touchstart | static/js/production/foms-production-parts-zoom.js:215 |  |  |  |
| foms-production-parts-zoom.js touchmove | static/js/production/foms-production-parts-zoom.js:216 |  |  |  |
| foms-production-parts-zoom.js touchend | static/js/production/foms-production-parts-zoom.js:217 |  |  |  |
| foms-production-parts-zoom.js touchcancel | static/js/production/foms-production-parts-zoom.js:218 |  |  |  |
| foms-production-parts-zoom.js wheel | static/js/production/foms-production-parts-zoom.js:219 |  |  |  |
| foms-production-parts-zoom.js mousedown | static/js/production/foms-production-parts-zoom.js:220 |  |  |  |
| foms-production-parts-zoom.js click | static/js/production/foms-production-parts-zoom.js:221 |  |  |  |
| foms-production-parts-zoom.js mousemove | static/js/production/foms-production-parts-zoom.js:227 |  |  |  |
| foms-production-parts-zoom.js mouseup | static/js/production/foms-production-parts-zoom.js:228 |  |  |  |
| foms-production-parts-zoom.js resize | static/js/production/foms-production-parts-zoom.js:230 |  |  |  |
| foms-production-parts.js click | static/js/production/foms-production-parts.js:273 |  |  |  |
| foms-production-pc-sheet.js error | static/js/production/foms-production-pc-sheet.js:68 |  |  |  |
| foms-production-pc-sheet.js click | static/js/production/foms-production-pc-sheet.js:259 |  |  |  |
| foms-production-pc-sheet.js keydown | static/js/production/foms-production-pc-sheet.js:270, static/js/production/foms-production-pc-sheet.js:291 |  |  |  |
| foms-production-pen.js click | static/js/production/foms-production-pen.js:196 |  |  |  |
| foms-production-pen.js input | static/js/production/foms-production-pen.js:218 |  |  |  |
| foms-production-pen.js keydown | static/js/production/foms-production-pen.js:224 |  |  |  |
| foms-production-pen.js blur | static/js/production/foms-production-pen.js:229 |  |  |  |
| foms-production-pen.js resize | static/js/production/foms-production-pen.js:268 |  |  |  |
| foms-production-remake.js click | static/js/production/foms-production-remake.js:96 |  |  |  |
| foms-production-row-return.js click | static/js/production/foms-production-row-return.js:76, static/js/production/foms-production-row-return.js:118, static/js/production/foms-production-row-return.js:119 |  |  |  |
| foms-production-row-return.js load | static/js/production/foms-production-row-return.js:112 |  |  |  |
| foms-production-row-return.js touchstart | static/js/production/foms-production-row-return.js:117 |  |  |  |
| foms-production-row-return.js pageshow | static/js/production/foms-production-row-return.js:120 |  |  |  |
| foms-production-rq-image.js error | static/js/production/foms-production-rq-image.js:53 |  |  |  |
| foms-production-rq-image.js click | static/js/production/foms-production-rq-image.js:54 |  |  |  |
| foms-production-sheet-date.js click | static/js/production/foms-production-sheet-date.js:64 |  |  |  |
| foms-production-sheet-date.js DOMContentLoaded | static/js/production/foms-production-sheet-date.js:79 |  |  |  |
| foms-production-sheet-factory.js foms:sheet-steps | static/js/production/foms-production-sheet-factory.js:62 |  |  |  |
| foms-production-sheet-factory.js click | static/js/production/foms-production-sheet-factory.js:74 |  |  |  |
| foms-production-sheet-factory.js DOMContentLoaded | static/js/production/foms-production-sheet-factory.js:100 |  |  |  |
| foms-production-sheet-page.js online | static/js/production/foms-production-sheet-page.js:81 |  |  |  |
| foms-production-sheet-page.js offline | static/js/production/foms-production-sheet-page.js:82 |  |  |  |
| foms-production-sheet-page.js click | static/js/production/foms-production-sheet-page.js:242, static/js/production/foms-production-sheet-page.js:252 |  |  |  |
| foms-production-sheet-page.js keydown | static/js/production/foms-production-sheet-page.js:269 |  |  |  |
| foms-production-sheet-page.js foms:erp-shell-fragment-swapped | static/js/production/foms-production-sheet-page.js:296 |  |  |  |
| foms-production-sheet-page.js foms:main-content-swapped | static/js/production/foms-production-sheet-page.js:297 |  |  |  |
| foms-production-sheet-parts.js click | static/js/production/foms-production-sheet-parts.js:254 |  |  |  |
| foms-production-sheet-parts.js keydown | static/js/production/foms-production-sheet-parts.js:266 |  |  |  |
| foms-production-sheet-rework.js click | static/js/production/foms-production-sheet-rework.js:143, static/js/production/foms-production-sheet-rework.js:147 |  |  |  |
| foms-production-sheet-rework.js keydown | static/js/production/foms-production-sheet-rework.js:169 |  |  |  |
| foms-production-sheet-rework.js DOMContentLoaded | static/js/production/foms-production-sheet-rework.js:181 |  |  |  |
| foms-production-sheet-swipe.js touchstart | static/js/production/foms-production-sheet-swipe.js:35 |  |  |  |
| foms-production-sheet-swipe.js touchmove | static/js/production/foms-production-sheet-swipe.js:43 |  |  |  |
| foms-production-sheet-swipe.js touchend | static/js/production/foms-production-sheet-swipe.js:49 |  |  |  |
| foms-production-sheet-swipe.js touchcancel | static/js/production/foms-production-sheet-swipe.js:70 |  |  |  |
| foms-production-sheet-swipe.js click | static/js/production/foms-production-sheet-swipe.js:73 |  |  |  |
| foms-production-sheet-swipe.js foms:erp-shell-fragment-swapped | static/js/production/foms-production-sheet-swipe.js:91 |  |  |  |
| foms-production-sheet-swipe.js foms:main-content-swapped | static/js/production/foms-production-sheet-swipe.js:92 |  |  |  |
| foms-production-stylus-tap.js pointerdown | static/js/production/foms-production-stylus-tap.js:171 |  |  |  |
| foms-production-stylus-tap.js pointermove | static/js/production/foms-production-stylus-tap.js:172 |  |  |  |
| foms-production-stylus-tap.js pointerup | static/js/production/foms-production-stylus-tap.js:173 |  |  |  |
| foms-production-stylus-tap.js pointercancel | static/js/production/foms-production-stylus-tap.js:174 |  |  |  |
| foms-production-stylus-tap.js touchstart | static/js/production/foms-production-stylus-tap.js:175 |  |  |  |
| foms-production-stylus-tap.js touchmove | static/js/production/foms-production-stylus-tap.js:176 |  |  |  |
| foms-production-stylus-tap.js touchend | static/js/production/foms-production-stylus-tap.js:177 |  |  |  |
| foms-production-stylus-tap.js contextmenu | static/js/production/foms-production-stylus-tap.js:178 |  |  |  |
| foms-production-stylus-tap.js keydown | static/js/production/foms-production-stylus-tap.js:179 |  |  |  |
| foms-production-stylus-tap.js click | static/js/production/foms-production-stylus-tap.js:181 |  |  |  |
| foms-packing-factory.js click | static/js/shipment/foms-packing-factory.js:214 |  |  |  |
| foms-packing-factory.js change | static/js/shipment/foms-packing-factory.js:242 |  |  |  |
| foms-packing-factory.js submit | static/js/shipment/foms-packing-factory.js:251 |  |  |  |
| foms-packing.js click | static/js/shipment/foms-packing.js:357 |  |  |  |
| foms-packing.js change | static/js/shipment/foms-packing.js:395 |  |  |  |
| foms-packing.js submit | static/js/shipment/foms-packing.js:408 |  |  |  |
| shipment-remake.js click | static/js/shipment/shipment-remake.js:77 |  |  |  |
| shipment-remake.js change | static/js/shipment/shipment-remake.js:103 |  |  |  |
| shipment-remake.js keydown | static/js/shipment/shipment-remake.js:108 |  |  |  |

## JS 누르는 자리 (148)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-remake-cancel.js [data-remake-cancel] | static/js/construction/foms-remake-cancel.js:58 |  |  |  |
| foms-remake-report.js [data-remake-photo] | static/js/construction/foms-remake-report.js:176 |  |  |  |
| foms-remake-report.js [data-remake-open] | static/js/construction/foms-remake-report.js:246 |  |  |  |
| foms-remake-report.js [data-remake-file] | static/js/construction/foms-remake-report.js:251, static/js/construction/foms-remake-report.js:271 |  |  |  |
| foms-remake-report.js [data-remake-reason] | static/js/construction/foms-remake-report.js:257 |  |  |  |
| foms-remake-report.js [data-remake-rest] | static/js/construction/foms-remake-report.js:259 |  |  |  |
| foms-remake-report.js [data-remake-act] | static/js/construction/foms-remake-report.js:261 |  |  |  |
| foms-remake-report.js [data-remake-item] | static/js/construction/foms-remake-report.js:272 |  |  |  |
| foms-remake-report.js [data-remake-note] | static/js/construction/foms-remake-report.js:276 |  |  |  |
| foms-production-as-done.js [data-foms-as-done] button | static/js/production/foms-production-as-done.js:116 |  |  |  |
| foms-production-as-done.js [data-foms-as-done] | static/js/production/foms-production-as-done.js:118 |  |  |  |
| foms-production-defect-report.js [data-foms-prod-sheet-page] | static/js/production/foms-production-defect-report.js:81 |  |  |  |
| foms-production-defect-report.js [hidden] | static/js/production/foms-production-defect-report.js:128 |  | frontend/production_floor/actions/defect-report.ts (hidden) |  |
| foms-production-defect-report.js [data-foms-defect-open] | static/js/production/foms-production-defect-report.js:266 |  |  |  |
| foms-production-defect-report.js [data-foms-defect-report-close] | static/js/production/foms-production-defect-report.js:269 |  | frontend/production_floor/actions/defect-report.ts (data-foms-defect-report) |  |
| foms-production-defect-report.js [data-foms-defect-report-reason] | static/js/production/foms-production-defect-report.js:270 |  | frontend/production_floor/actions/defect-report.ts (data-foms-defect-report-reason) |  |
| foms-production-defect-report.js [data-foms-defect-report-pick] | static/js/production/foms-production-defect-report.js:272 |  | frontend/production_floor/actions/defect-report.ts (data-foms-defect-report) |  |
| foms-production-defect-report.js [data-foms-defect-report-drop] | static/js/production/foms-production-defect-report.js:277 |  | frontend/production_floor/actions/defect-report.ts (data-foms-defect-report) |  |
| foms-production-defect-report.js [data-foms-defect-report-send] | static/js/production/foms-production-defect-report.js:278 |  | frontend/production_floor/actions/defect-report.ts (data-foms-defect-report) |  |
| foms-production-defect-report.js [data-foms-defect-report-file] | static/js/production/foms-production-defect-report.js:282 |  |  |  |
| foms-production-defects.js [data-foms-defect-photo] | static/js/production/foms-production-defects.js:150 |  |  |  |
| foms-production-defects.js [data-foms-defect-act] | static/js/production/foms-production-defects.js:155 |  | frontend/production_floor/defects/defects-end.ts (data-foms-defect-act) |  |
| foms-production-defects.js [data-foms-defect] | static/js/production/foms-production-defects.js:158 |  |  |  |
| foms-production-edit.js [data-foms-prod-edit] | static/js/production/foms-production-edit.js:46 |  | frontend/production_floor/home/edit.ts (data-foms-prod-edit) |  |
| foms-production-flow.js [data-flow-done] | static/js/production/foms-production-flow.js:158 |  |  |  |
| foms-production-flow.js [data-flow-day] | static/js/production/foms-production-flow.js:204 |  |  |  |
| foms-production-home-days.js [data-foms-home-daybtn] | static/js/production/foms-production-home-days.js:128 |  |  |  |
| foms-production-home-steppane.js [data-foms-home-stepq] | static/js/production/foms-production-home-steppane.js:112 |  |  |  |
| foms-production-home-steps.js [data-foms-home-stepq] | static/js/production/foms-production-home-steps.js:89, static/js/production/foms-production-home-steps.js:254, static/js/production/foms-production-home-steps.js:274 |  |  |  |
| foms-production-home-steps.js [data-foms-step-pane] | static/js/production/foms-production-home-steps.js:159, static/js/production/foms-production-home-steps.js:266 |  |  |  |
| foms-production-home-steps.js [data-foms-step-undo] | static/js/production/foms-production-home-steps.js:247 |  |  |  |
| foms-production-home-steps.js [data-foms-step-finish] | static/js/production/foms-production-home-steps.js:248 |  |  |  |
| foms-production-home-steps.js [data-foms-step-view] | static/js/production/foms-production-home-steps.js:250 |  |  |  |
| foms-production-home-steps.js [data-foms-step-retry] | static/js/production/foms-production-home-steps.js:252 |  |  |  |
| foms-production-home-steps.js [data-foms-home-steptab] | static/js/production/foms-production-home-steps.js:258 |  |  |  |
| foms-production-home-steps.js [data-tablet-sheet-action] | static/js/production/foms-production-home-steps.js:268 |  |  |  |
| foms-production-home-steps.js [data-foms-home-qrow] | static/js/production/foms-production-home-steps.js:271 |  |  |  |
| foms-production-home-steps.js [data-foms-home-step-done], [data-foms-step-cards] | static/js/production/foms-production-home-steps.js:272 |  |  |  |
| foms-production-home-steps.js [data-foms-step-sheet] | static/js/production/foms-production-home-steps.js:273 |  |  |  |
| foms-production-home.js [data-foms-home-dayrow], [data-foms-home-qrow] | static/js/production/foms-production-home.js:181 |  |  |  |
| foms-production-home.js [data-foms-home-more] | static/js/production/foms-production-home.js:193 |  |  |  |
| foms-production-home.js [data-foms-home-tog] | static/js/production/foms-production-home.js:195 |  |  |  |
| foms-production-home.js [data-foms-home-grp] | static/js/production/foms-production-home.js:197 |  |  |  |
| foms-production-home.js [data-foms-home-all] | static/js/production/foms-production-home.js:201 |  |  |  |
| foms-production-home.js [data-foms-home-view] | static/js/production/foms-production-home.js:208 |  |  |  |
| foms-production-home.js [data-foms-home-reload] | static/js/production/foms-production-home.js:219 |  |  |  |
| foms-production-home.js .foms-prod-home__navtab, .pp-part | static/js/production/foms-production-home.js:227 |  |  |  |
| foms-production-home.js [data-foms-home-steptab] | static/js/production/foms-production-home.js:235 |  |  |  |
| foms-production-home.js [data-foms-home-step-done] | static/js/production/foms-production-home.js:237 |  |  |  |
| foms-production-home.js [data-foms-prod-lang-set] [data-lang] | static/js/production/foms-production-home.js:244 |  |  |  |
| foms-production-inspect-photos.js [data-pp-card] | static/js/production/foms-production-inspect-photos.js:67, static/js/production/foms-production-inspect-photos.js:204 |  |  |  |
| foms-production-inspect-photos.js [data-pp-modal-run] | static/js/production/foms-production-inspect-photos.js:151 |  |  |  |
| foms-production-inspect-photos.js [data-pp-insp-see], [data-pp-insp-add], [data-pp-insp-dsee], [data-pp-insp-rm] | static/js/production/foms-production-inspect-photos.js:204 |  |  |  |
| foms-production-inspect-photos.js [data-pp-insp-close] | static/js/production/foms-production-inspect-photos.js:214, static/js/production/foms-production-inspect-photos.js:215 |  |  |  |
| foms-production-inspect-photos.js [data-pp-insp-save] | static/js/production/foms-production-inspect-photos.js:214 |  |  |  |
| foms-production-inspect-photos.js [data-pp-insp-delok] | static/js/production/foms-production-inspect-photos.js:215 |  |  |  |
| foms-production-materials-stats.js [data-fms-period], [data-fms-factory] | static/js/production/foms-production-materials-stats.js:207 |  |  |  |
| foms-production-materials.js .dwg | static/js/production/foms-production-materials.js:198, static/js/production/foms-production-materials.js:206 |  | frontend/production_materials/sheet/window.ts (dwg) |  |
| foms-production-materials.js [data-foms-mat] | static/js/production/foms-production-materials.js:212 |  |  |  |
| foms-production-parts-claim.js [data-pp-card], [data-pp-away], [data-pp-elsewhere] | static/js/production/foms-production-parts-claim.js:203 |  |  |  |
| foms-production-parts-claim.js [data-pp-fold] | static/js/production/foms-production-parts-claim.js:226 |  |  |  |
| foms-production-parts-claim.js [data-pp-why] | static/js/production/foms-production-parts-claim.js:258 |  |  |  |
| foms-production-parts-claim.js [data-pp-mpop] a | static/js/production/foms-production-parts-claim.js:260 |  |  |  |
| foms-production-parts-claim.js [data-pp-mchip] | static/js/production/foms-production-parts-claim.js:262 |  |  |  |
| foms-production-parts-claim.js [data-pp-mpop] | static/js/production/foms-production-parts-claim.js:263 |  |  |  |
| foms-production-parts-claim.js .pp-why | static/js/production/foms-production-parts-claim.js:264 |  |  |  |
| foms-production-parts-finish.js [data-pp-modal-run] | static/js/production/foms-production-parts-finish.js:144, static/js/production/foms-production-parts-finish.js:153 |  |  |  |
| foms-production-parts-live.js [data-pp-open] | static/js/production/foms-production-parts-live.js:168 |  |  |  |
| foms-production-parts-live.js [data-pp-card] | static/js/production/foms-production-parts-live.js:169 |  |  |  |
| foms-production-parts-modal.js [hidden] | static/js/production/foms-production-parts-modal.js:216 |  | frontend/production_floor/board/modal.ts (hidden) |  |
| foms-production-parts-near.js [data-pp-act] | static/js/production/foms-production-parts-near.js:32 |  |  |  |
| foms-production-parts-near.js [data-pp-modal] | static/js/production/foms-production-parts-near.js:33 |  |  |  |
| foms-production-parts-near.js [data-pp-card], [data-pp-away] | static/js/production/foms-production-parts-near.js:34 |  |  |  |
| foms-production-parts-viewer.js [data-pp-pane] | static/js/production/foms-production-parts-viewer.js:53 |  |  |  |
| foms-production-parts-viewer.js .pp-grid | static/js/production/foms-production-parts-viewer.js:108 |  |  |  |
| foms-production-parts-viewer.js [data-pp-view] | static/js/production/foms-production-parts-viewer.js:247 |  |  |  |
| foms-production-parts-viewer.js [data-pp-open] | static/js/production/foms-production-parts-viewer.js:249 |  |  |  |
| foms-production-parts-viewer.js [data-pp-card] | static/js/production/foms-production-parts-viewer.js:250 |  |  |  |
| foms-production-parts-viewer.js [data-pp-v-step] | static/js/production/foms-production-parts-viewer.js:252 |  |  |  |
| foms-production-parts-viewer.js [data-pp-sheet] | static/js/production/foms-production-parts-viewer.js:254 |  |  |  |
| foms-production-parts-viewer.js [data-pp-show] | static/js/production/foms-production-parts-viewer.js:256 |  |  |  |
| foms-production-parts-viewer.js [data-pp-pen-open] | static/js/production/foms-production-parts-viewer.js:258 |  |  |  |
| foms-production-parts-viewer.js [data-pp-v-close] | static/js/production/foms-production-parts-viewer.js:259 |  |  |  |
| foms-production-parts-viewer.js [data-pp-v-zoom] | static/js/production/foms-production-parts-viewer.js:260 |  |  |  |
| foms-production-parts-viewer.js [data-pp-proxy] | static/js/production/foms-production-parts-viewer.js:261 |  |  |  |
| foms-production-parts.js [data-flow-done] | static/js/production/foms-production-parts.js:113 |  |  |  |
| foms-production-parts.js [data-pp-modal-close] | static/js/production/foms-production-parts.js:277 |  |  |  |
| foms-production-parts.js [data-pp-choice] | static/js/production/foms-production-parts.js:278 |  |  |  |
| foms-production-parts.js [data-pp-who] | static/js/production/foms-production-parts.js:285 |  |  |  |
| foms-production-parts.js [data-pp-modal-run] | static/js/production/foms-production-parts.js:287 |  |  |  |
| foms-production-parts.js [data-pp-act] | static/js/production/foms-production-parts.js:288 |  |  |  |
| foms-production-parts.js [data-pp-card], [data-pp-away] | static/js/production/foms-production-parts.js:296 |  |  |  |
| foms-production-pc-sheet-write.js .foms-prod-page__box | static/js/production/foms-production-pc-sheet-write.js:104, static/js/production/foms-production-pc-sheet-write.js:105 |  |  |  |
| foms-production-pc-sheet.js [data-foms-home-dayrow] | static/js/production/foms-production-pc-sheet.js:166 |  |  |  |
| foms-production-pc-sheet.js [data-foms-pc-sheet] | static/js/production/foms-production-pc-sheet.js:262, static/js/production/foms-production-pc-sheet.js:271 |  | frontend/production_floor/pc/sheet.ts (data-foms-pc-sheet) |  |
| foms-production-pc-sheet.js [data-foms-pc-sheet-act] | static/js/production/foms-production-pc-sheet.js:266 |  |  |  |
| foms-production-pc-sheet.js [data-foms-pc-sheet-close] | static/js/production/foms-production-pc-sheet.js:268 |  |  |  |
| foms-production-pen.js [data-pp-pen] | static/js/production/foms-production-pen.js:199 |  |  |  |
| foms-production-pen.js [data-pp-tool], [data-pp-color], [data-pp-eraser], [data-pp-wmode] | static/js/production/foms-production-pen.js:201 |  | frontend/production_floor/pen/pen.ts (data-pp-tool) |  |
| foms-production-remake.js [data-foms-remake-step] | static/js/production/foms-production-remake.js:97 |  |  |  |
| foms-production-remake.js [data-foms-remake-card] | static/js/production/foms-production-remake.js:99 |  |  |  |
| foms-production-row-return.js button, a[href], [role="button"] | static/js/production/foms-production-row-return.js:43 |  |  |  |
| foms-production-row-return.js .fph-dr, .fph-wi | static/js/production/foms-production-row-return.js:45 |  |  |  |
| foms-production-row-return.js a[href] | static/js/production/foms-production-row-return.js:46, static/js/production/foms-production-row-return.js:54 |  | frontend/production_floor/common/row-return.ts (href) |  |
| foms-production-row-return.js [data-foms-home-grp].is-closed | static/js/production/foms-production-row-return.js:96 |  |  |  |
| foms-production-rq-image.js [data-pp-rq-no] | static/js/production/foms-production-rq-image.js:57 |  |  |  |
| foms-production-rq-image.js [data-pp-v-req] | static/js/production/foms-production-rq-image.js:62 |  |  |  |
| foms-production-rq-image.js [data-pp-note-req] | static/js/production/foms-production-rq-image.js:62 |  |  |  |
| foms-production-sheet-date.js [data-foms-sheet-date] | static/js/production/foms-production-sheet-date.js:67 |  | frontend/production_floor/sheet-more/date.ts (data-foms-sheet-date) |  |
| foms-production-sheet-factory.js [data-foms-sheet-factory] | static/js/production/foms-production-sheet-factory.js:78 |  | frontend/production_floor/sheet-more/factory.ts (data-foms-sheet-factory) |  |
| foms-production-sheet-factory.js [data-foms-sheet-reopen] | static/js/production/foms-production-sheet-factory.js:88 |  | frontend/production_floor/sheet-more/factory.ts (data-foms-sheet-reopen) |  |
| foms-production-sheet-page.js [data-foms-sheet-dwg-th] | static/js/production/foms-production-sheet-page.js:255 |  |  |  |
| foms-production-sheet-page.js [data-foms-sheet-dwg-prev] | static/js/production/foms-production-sheet-page.js:257 |  |  |  |
| foms-production-sheet-page.js [data-foms-sheet-dwg-next] | static/js/production/foms-production-sheet-page.js:258 |  |  |  |
| foms-production-sheet-page.js [data-foms-sheet-dwg-open] | static/js/production/foms-production-sheet-page.js:259 |  |  |  |
| foms-production-sheet-page.js [data-foms-sheet-step] | static/js/production/foms-production-sheet-page.js:260 |  |  |  |
| foms-production-sheet-page.js [data-foms-sheet-defect-toggle] | static/js/production/foms-production-sheet-page.js:262 |  |  |  |
| foms-production-sheet-page.js [data-foms-sheet-defect-reason] | static/js/production/foms-production-sheet-page.js:263 |  |  |  |
| foms-production-sheet-parts.js [data-foms-sheet-confirm-yes], [data-foms-sheet-confirm-no] | static/js/production/foms-production-sheet-parts.js:257 |  | frontend/production_floor/sheet/parts-confirm.ts (data-foms-sheet-confirm-yes) |  |
| foms-production-sheet-parts.js [data-foms-sheet-loglink] | static/js/production/foms-production-sheet-parts.js:262 |  |  |  |
| foms-production-sheet-parts.js [data-foms-prod-sheet-page] | static/js/production/foms-production-sheet-parts.js:263 |  |  |  |
| foms-production-sheet-rework.js [data-foms-prod-sheet-page] | static/js/production/foms-production-sheet-rework.js:81 |  |  |  |
| foms-production-sheet-rework.js [data-foms-reason-sheet] | static/js/production/foms-production-sheet-rework.js:145 |  |  |  |
| foms-production-sheet-rework.js [data-foms-rework-close] | static/js/production/foms-production-sheet-rework.js:152 |  |  |  |
| foms-production-sheet-rework.js [data-foms-rework-item] | static/js/production/foms-production-sheet-rework.js:153 |  |  |  |
| foms-production-sheet-rework.js [data-foms-rework-next] | static/js/production/foms-production-sheet-rework.js:161 |  |  |  |
| foms-production-sheet-swipe.js [data-foms-prod-sheet-page] | static/js/production/foms-production-sheet-swipe.js:27 |  |  |  |
| foms-packing-factory.js [data-foms-packing-trigger] | static/js/shipment/foms-packing-factory.js:217 |  |  |  |
| foms-packing-factory.js [data-foms-pf-trigger] | static/js/shipment/foms-packing-factory.js:218 |  |  |  |
| foms-packing-factory.js [data-pf-load] | static/js/shipment/foms-packing-factory.js:221 |  |  |  |
| foms-packing-factory.js [data-pf-issue-toggle] | static/js/shipment/foms-packing-factory.js:223 |  |  |  |
| foms-packing-factory.js [data-pf-issue] | static/js/shipment/foms-packing-factory.js:233 |  |  |  |
| foms-packing-factory.js [data-pf-key] | static/js/shipment/foms-packing-factory.js:236, static/js/shipment/foms-packing-factory.js:245 |  |  |  |
| foms-packing-factory.js [data-pf-check] | static/js/shipment/foms-packing-factory.js:243 |  |  |  |
| foms-packing-factory.js [data-pf-add] | static/js/shipment/foms-packing-factory.js:252 |  |  |  |
| foms-packing.js [data-foms-packing-trigger] | static/js/shipment/foms-packing.js:358 |  |  |  |
| foms-packing.js [data-foms-packing-depart] | static/js/shipment/foms-packing.js:364 |  |  |  |
| foms-packing.js [data-foms-packing-issue-toggle] | static/js/shipment/foms-packing.js:370 |  |  |  |
| foms-packing.js .foms-packing-row | static/js/shipment/foms-packing.js:373, static/js/shipment/foms-packing.js:385, static/js/shipment/foms-packing.js:398 |  |  |  |
| foms-packing.js [data-foms-packing-issue-chip] | static/js/shipment/foms-packing.js:382 |  |  |  |
| foms-packing.js [data-foms-packing-check] | static/js/shipment/foms-packing.js:396 |  |  |  |
| foms-packing.js [data-foms-packing-add] | static/js/shipment/foms-packing.js:409 |  |  |  |
| shipment-remake.js [data-ship-rmk] [data-rmk-wk] | static/js/shipment/shipment-remake.js:80 |  |  |  |
| shipment-remake.js [data-ship-rmk] [data-rmk-pill] | static/js/shipment/shipment-remake.js:90 |  |  |  |
| shipment-remake.js [data-rmk-row] | static/js/shipment/shipment-remake.js:95, static/js/shipment/shipment-remake.js:100 |  |  |  |
| shipment-remake.js [data-rmk-pop] | static/js/shipment/shipment-remake.js:98 |  |  |  |
| shipment-remake.js [data-ship-rmk] [data-rmk-save] | static/js/shipment/shipment-remake.js:99 |  |  |  |
| shipment-remake.js [data-ship-rmk] [data-rmk-date] | static/js/shipment/shipment-remake.js:105 |  |  |  |

## JS 부르는 주소 (59)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-remake-cancel.js /api/orders/ | static/js/construction/foms-remake-cancel.js:18 |  |  |  |
| foms-remake-report.js /api/orders/ | static/js/construction/foms-remake-report.js:125, static/js/construction/foms-remake-report.js:227 |  |  |  |
| foms-production-as-done.js /api/orders/ | static/js/production/foms-production-as-done.js:72 |  |  |  |
| foms-production-as-done.js /production/as-done | static/js/production/foms-production-as-done.js:72 |  |  |  |
| foms-production-defect-report.js /production/defect | static/js/production/foms-production-defect-report.js:176, static/js/production/foms-production-defect-report.js:189 |  |  |  |
| foms-production-defect-report.js /api/orders/ | static/js/production/foms-production-defect-report.js:189 |  |  |  |
| foms-production-defects.js /api/orders/ | static/js/production/foms-production-defects.js:96 |  |  |  |
| foms-production-defects.js /production/defects/ | static/js/production/foms-production-defects.js:96 |  |  |  |
| foms-production-edit.js /erp/production | static/js/production/foms-production-edit.js:17 |  |  |  |
| foms-production-home-steps.js /api/orders/ | static/js/production/foms-production-home-steps.js:118 |  |  |  |
| foms-production-home-steps.js /production/steps | static/js/production/foms-production-home-steps.js:118 |  |  |  |
| foms-production-home.js /api/orders/ | static/js/production/foms-production-home.js:166 |  |  |  |
| foms-production-home.js /production/steps | static/js/production/foms-production-home.js:166 |  |  |  |
| foms-production-inspect-upload.js /api/production/inspect-photos | static/js/production/foms-production-inspect-upload.js:6 |  |  |  |
| foms-production-materials-admin.js /api/production/materials | static/js/production/foms-production-materials-admin.js:14 |  |  |  |
| foms-production-materials-admin.js /promote | static/js/production/foms-production-materials-admin.js:118 |  |  |  |
| foms-production-materials-picker.js /api/production/materials | static/js/production/foms-production-materials-picker.js:54 |  |  |  |
| foms-production-materials-stats.js /api/production/materials/stats | static/js/production/foms-production-materials-stats.js:28 |  |  |  |
| foms-production-materials.js /erp/production/parts/thumb/ | static/js/production/foms-production-materials.js:81 |  |  |  |
| foms-production-materials.js /api/production/materials | static/js/production/foms-production-materials.js:93 |  |  |  |
| foms-production-materials.js /api/orders/ | static/js/production/foms-production-materials.js:94, static/js/production/foms-production-materials.js:162 |  |  |  |
| foms-production-materials.js /production/materials | static/js/production/foms-production-materials.js:94 |  |  |  |
| foms-production-materials.js /production/materials/ | static/js/production/foms-production-materials.js:162 |  |  |  |
| foms-production-parts-cancel.js /api/production/part-marks/cancel-preview | static/js/production/foms-production-parts-cancel.js:27 |  |  |  |
| foms-production-parts-finish.js /api/orders/ | static/js/production/foms-production-parts-finish.js:135 |  |  |  |
| foms-production-parts-finish.js /production/date-done | static/js/production/foms-production-parts-finish.js:135 |  |  |  |
| foms-production-parts-fresh.js /erp/production/home?view=counts | static/js/production/foms-production-parts-fresh.js:22 |  |  |  |
| foms-production-parts-give.js /api/production/part-marks/receivers | static/js/production/foms-production-parts-give.js:31 |  |  |  |
| foms-production-parts-sync.js /api/production/part-marks | static/js/production/foms-production-parts-sync.js:32 |  |  |  |
| foms-production-parts.js /api/production/part-marks/basic | static/js/production/foms-production-parts.js:181 |  |  |  |
| foms-production-parts.js /api/orders/ | static/js/production/foms-production-parts.js:186 |  |  |  |
| foms-production-parts.js /production/complete | static/js/production/foms-production-parts.js:187 |  |  |  |
| foms-production-parts.js /production/factory-done | static/js/production/foms-production-parts.js:188 |  |  |  |
| foms-production-parts.js /api/production/part-marks | static/js/production/foms-production-parts.js:196 |  |  |  |
| foms-production-pc-sheet-write.js /api/production/part-marks | static/js/production/foms-production-pc-sheet-write.js:51 |  |  |  |
| foms-production-pc-sheet-write.js /api/orders/ | static/js/production/foms-production-pc-sheet-write.js:70, static/js/production/foms-production-pc-sheet-write.js:90 |  |  |  |
| foms-production-pc-sheet-write.js /production/steps | static/js/production/foms-production-pc-sheet-write.js:70 |  |  |  |
| foms-production-pc-sheet-write.js /production/complete | static/js/production/foms-production-pc-sheet-write.js:90 |  |  |  |
| foms-production-pc-sheet.js /api/production/part-sheet? | static/js/production/foms-production-pc-sheet.js:154 |  |  |  |
| foms-production-pc-sheet.js /api/production/part-history? | static/js/production/foms-production-pc-sheet.js:154 |  |  |  |
| foms-production-pen.js /api/production/drawing-notes | static/js/production/foms-production-pen.js:16 |  |  |  |
| foms-production-pen.js /api/production/pen-log | static/js/production/foms-production-pen.js:279 |  |  |  |
| foms-production-remake.js /api/orders/ | static/js/production/foms-production-remake.js:34 |  |  |  |
| foms-production-sheet-date.js /api/orders/ | static/js/production/foms-production-sheet-date.js:50 |  |  |  |
| foms-production-sheet-date.js /production/date-done | static/js/production/foms-production-sheet-date.js:50 |  |  |  |
| foms-production-sheet-factory.js /api/orders/ | static/js/production/foms-production-sheet-factory.js:84, static/js/production/foms-production-sheet-factory.js:91 |  |  |  |
| foms-production-sheet-factory.js /production/factory-done | static/js/production/foms-production-sheet-factory.js:84 |  |  |  |
| foms-production-sheet-factory.js /production/uncomplete | static/js/production/foms-production-sheet-factory.js:91 |  |  |  |
| foms-production-sheet-page.js /api/orders/ | static/js/production/foms-production-sheet-page.js:189, static/js/production/foms-production-sheet-page.js:222 |  |  |  |
| foms-production-sheet-page.js /production/steps | static/js/production/foms-production-sheet-page.js:189 |  |  |  |
| foms-production-sheet-page.js /production/defect | static/js/production/foms-production-sheet-page.js:222 |  |  |  |
| foms-production-sheet-parts.js /api/production/part-history?order_id= | static/js/production/foms-production-sheet-parts.js:237 |  |  |  |
| foms-production-sheet-rework.js /production/start | static/js/production/foms-production-sheet-rework.js:21 |  |  |  |
| foms-production-sheet-rework.js /production/complete | static/js/production/foms-production-sheet-rework.js:21 |  |  |  |
| foms-production-sheet-rework.js /production/uncomplete | static/js/production/foms-production-sheet-rework.js:21 |  |  |  |
| foms-production-sheet-rework.js /production/cancel | static/js/production/foms-production-sheet-rework.js:22 |  |  |  |
| foms-packing-factory.js /api/erp/shipment/packing/ | static/js/shipment/foms-packing-factory.js:53 |  |  |  |
| foms-packing.js /api/erp/shipment/packing/ | static/js/shipment/foms-packing.js:85 |  |  |  |
| shipment-remake.js /api/orders/ | static/js/shipment/shipment-remake.js:55 |  |  |  |

## 화면 요소 (329)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-remake-report.js <input> data-remake-item | static/js/construction/foms-remake-report.js:80 |  |  |  |
| foms-remake-report.js <div> data-remake-photo | static/js/construction/foms-remake-report.js:147 |  |  |  |
| foms-remake-report.js <button> data-remake-act=photo-remove × | static/js/construction/foms-remake-report.js:162 |  |  |  |
| foms-remake-report.js <input> class= | static/js/construction/foms-remake-report.js:275 |  | frontend/remake/report/main.ts (input) |  |
| foms-production-as-done.js <button> class= | static/js/production/foms-production-as-done.js:51 | type=button | frontend/production_floor/actions/as-done.ts (button) |  |
| foms-production-as-done.js <button> class=fph-asdone | static/js/production/foms-production-as-done.js:57 | type=button |  |  |
| foms-production-defects.js <button> data-foms-defect-act | static/js/production/foms-production-defects.js:54 | type=button |  |  |
| foms-production-home-steps.js <button> data-foms-step-undo | static/js/production/foms-production-home-steps.js:208 |  |  |  |
| foms-production-home.js <input> class= | static/js/production/foms-production-home.js:98 |  | frontend/production_floor/home/home-list.ts (input) |  |
| foms-production-inspect-photos.js <span> data-pp-insp-add + | static/js/production/foms-production-inspect-photos.js:55 |  |  |  |
| foms-production-inspect-upload.js <button> class= | static/js/production/foms-production-inspect-upload.js:13 |  | frontend/production_floor/board/inspect-upload-cells.ts (button) |  |
| foms-production-inspect-upload.js <input> class= | static/js/production/foms-production-inspect-upload.js:59 |  | frontend/production_floor/board/inspect-upload-cells.ts (input) |  |
| foms-production-inspect-upload.js <span> data-foms-no-capture | static/js/production/foms-production-inspect-upload.js:61 |  |  |  |
| foms-production-inspect-upload.js <div> data-pp-insp-dsee | static/js/production/foms-production-inspect-upload.js:81 |  |  |  |
| foms-production-materials-admin-view.js <input> class= | static/js/production/foms-production-materials-admin-view.js:29 |  | frontend/production_materials/admin/cells.ts (input) |  |
| foms-production-materials-admin-view.js <button> class= × | static/js/production/foms-production-materials-admin-view.js:48 |  | frontend/production_materials/admin/cells.ts (button) |  |
| foms-production-materials-admin-view.js <input> class=fpm-cell fpm-addm | static/js/production/foms-production-materials-admin-view.js:59 |  |  |  |
| foms-production-materials-admin-view.js <tr> data-material-id | static/js/production/foms-production-materials-admin-view.js:85 |  |  |  |
| foms-production-materials-admin-view.js <button> class=fpm-mini | static/js/production/foms-production-materials-admin-view.js:90 |  |  |  |
| foms-production-materials-admin-view.js <button> class=fpm-sel | static/js/production/foms-production-materials-admin-view.js:134 |  |  |  |
| foms-production-materials-admin-view.js <button> class=fpm-sel on 목록에 넣기 | static/js/production/foms-production-materials-admin-view.js:163 |  |  |  |
| foms-production-materials-picker.js <button> class=chip | static/js/production/foms-production-materials-picker.js:26, static/js/production/foms-production-materials-picker.js:39 |  |  |  |
| foms-production-materials-stats.js <a> class=fms-link | static/js/production/foms-production-materials-stats.js:144 |  |  |  |
| foms-production-materials-view.js <button> data-s=-1 − | static/js/production/foms-production-materials-view.js:39 | type=button |  |  |
| foms-production-materials-view.js <button> data-s=1 + | static/js/production/foms-production-materials-view.js:40 | type=button |  |  |
| foms-production-materials-view.js <button> data-i= + i + ' + esc(x) + ' | static/js/production/foms-production-materials-view.js:53 | type=button |  |  |
| foms-production-materials-view.js <button> class=del ' + esc(T('빼기')) + ' | static/js/production/foms-production-materials-view.js:71, static/js/production/foms-production-materials-view.js:107, static/js/production/foms-production-materials-view.js:121 | type=button |  |  |
| foms-production-materials-view.js <button> class=dupadd ' + esc(T('+ 같은 자재 다른 번호')) + ' | static/js/production/foms-production-materials-view.js:72 | type=button |  |  |
| foms-production-materials-view.js <button> class=chip add ' + esc(T('+ 다른 번호')) + ' | static/js/production/foms-production-materials-view.js:74 | type=button |  |  |
| foms-production-materials-view.js <input> class=etcname | static/js/production/foms-production-materials-view.js:122 | type=text |  |  |
| foms-production-materials-view.js <button> data-mat-undo ' + esc(T('자재 다시 넣기')) + ' | static/js/production/foms-production-materials-view.js:191 | type=button |  |  |
| foms-production-materials-view.js <input> class= | static/js/production/foms-production-materials-view.js:126 |  | frontend/production_materials/sheet/rows.ts (etcname) |  |
| foms-production-materials-view.js <div> data-d | static/js/production/foms-production-materials-view.js:152 |  |  |  |
| foms-production-materials.js <a> class= 라 document 잡기 단계(capture)에서 받아 * prevent | static/js/production/foms-production-materials.js:2 |  | 없앰: 옛 파일의 설명글을 요소로 잘못 읽은 줄이라 옮길 것이 없다 | 옮길 것 없음 |
| foms-production-parts-claim.js <button> data-pp-why | static/js/production/foms-production-parts-claim.js:89 |  |  |  |
| foms-production-parts-claim.js <button> data-pp-act=held | static/js/production/foms-production-parts-claim.js:98 |  |  |  |
| foms-production-parts-claim.js <button> data-pp-act | static/js/production/foms-production-parts-claim.js:112 |  |  |  |
| foms-production-parts-claim.js <span> data-pp-tag 내 작업 | static/js/production/foms-production-parts-claim.js:151 |  |  |  |
| foms-production-parts-claim.js <span> data-picked-id | static/js/production/foms-production-parts-claim.js:155 |  |  |  |
| foms-production-parts-claim.js <span> data-pp-notice | static/js/production/foms-production-parts-claim.js:194 |  |  |  |
| foms-production-parts-crew.js <button> class=foms-prod-home__btn pp-undo | static/js/production/foms-production-parts-crew.js:68 |  |  |  |
| foms-production-parts-crew.js <button> class= | static/js/production/foms-production-parts-crew.js:75 |  | frontend/production_floor/board/crew-cells.ts (joinButton) |  |
| foms-production-parts-crew.js <button> class=foms-prod-home__btn pp-undo 같이\u00a0작업 | static/js/production/foms-production-parts-crew.js:83 |  |  |  |
| foms-production-parts-crew.js <button> class=foms-prod-home__btn foms-prod-home__btn--pri pp-act pp-restart | static/js/production/foms-production-parts-crew.js:102 |  |  |  |
| foms-production-parts-crew.js <button> class=foms-prod-home__btn pp-pick-basic | static/js/production/foms-production-parts-crew.js:109, static/js/production/foms-production-parts-crew.js:123 |  |  |  |
| foms-production-parts-crew.js <button> class=foms-prod-home__btn | static/js/production/foms-production-parts-crew.js:111 |  |  |  |
| foms-production-parts-crew.js <button> class=fph-qr__done pp-act pp-fin pp-only-need | static/js/production/foms-production-parts-crew.js:131 |  |  |  |
| foms-production-parts-finish.js <button> class=foms-prod-home__btn pp-release | static/js/production/foms-production-parts-finish.js:100 |  |  |  |
| foms-production-parts-finish.js <button> class=fph-qr__done pp-act pp-fin is-pair | static/js/production/foms-production-parts-finish.js:101 |  |  |  |
| foms-production-parts-give.js <button> data-pp-who | static/js/production/foms-production-parts-give.js:60 |  |  |  |
| foms-production-parts-modal.js <button> data-pp-choice=check | static/js/production/foms-production-parts-modal.js:142 |  |  |  |
| foms-production-parts-modal.js <button> data-pp-who | static/js/production/foms-production-parts-modal.js:153 |  |  |  |
| foms-production-parts-viewer.js <button> class= | static/js/production/foms-production-parts-viewer.js:146 |  | frontend/production_floor/board/viewer-draw.ts (data-pp-sheet) |  |
| foms-production-pc-sheet.js <button> data-foms-pc-sheet-act | static/js/production/foms-production-pc-sheet.js:43 |  |  |  |
| foms-production-pc-sheet.js <a> class=fpc-sheet__pic | static/js/production/foms-production-pc-sheet.js:61 |  |  |  |
| foms-production-pc-sheet.js <li> data-key | static/js/production/foms-production-pc-sheet.js:74 |  |  |  |
| foms-production-pc-sheet.js <span> class= | static/js/production/foms-production-pc-sheet.js:85 |  | frontend/production_floor/pc/sheet-row.ts (span) |  |
| foms-production-pen.js <span> data-pp-ptag | static/js/production/foms-production-pen.js:120 |  |  |  |
| foms-production-pen.js <input> class= | static/js/production/foms-production-pen.js:218 |  | frontend/production_floor/pen/pen.ts (onSlide) |  |
| foms-packing-factory-view.js <button> class=foms-packing-row__issue-btn 누락 신고 | static/js/shipment/foms-packing-factory-view.js:48 |  |  |  |
| foms-packing-factory-view.js <button> class=foms-packing-issue-chip | static/js/shipment/foms-packing-factory-view.js:53 |  |  |  |
| foms-packing-factory-view.js <input> class=foms-packing-row__check | static/js/shipment/foms-packing-factory-view.js:66 |  |  |  |
| foms-packing-factory-view.js <form> class=foms-packing-add foms-pf__add | static/js/shipment/foms-packing-factory-view.js:96 |  |  |  |
| foms-packing-factory-view.js <input> name=label | static/js/shipment/foms-packing-factory-view.js:97 |  |  |  |
| foms-packing-factory-view.js <select> name=factory | static/js/shipment/foms-packing-factory-view.js:101 |  |  |  |
| foms-packing-factory-view.js <input> name=qty | static/js/shipment/foms-packing-factory-view.js:111 |  |  |  |
| foms-packing-factory-view.js <button> class=foms-btn foms-btn--secondary foms-btn--sm foms-packing-add__btn 추가 | static/js/shipment/foms-packing-factory-view.js:116 |  |  |  |
| foms-packing-factory-view.js <button> class=foms-btn foms-btn--primary foms-packing-depart foms-pf__load foms-pf__load-- | static/js/shipment/foms-packing-factory-view.js:125 |  |  |  |
| foms-packing-factory.js <div> data-armed=false | static/js/shipment/foms-packing-factory.js:138 |  |  |  |
| foms-packing-factory.js <div> class=alert alert-danger foms-pf__err | static/js/shipment/foms-packing-factory.js:204 |  |  |  |
| foms-packing.js <input> data-foms-packing-check | static/js/shipment/foms-packing.js:216 |  |  |  |
| remake_report_sheet.html <button> data-remake-reason=make 제작 잘못 | templates/construction/partials/remake_report_sheet.html:24 | type=button |  |  |
| remake_report_sheet.html <button> data-remake-reason=drawing 도면 잘못 | templates/construction/partials/remake_report_sheet.html:25 | type=button |  |  |
| remake_report_sheet.html <button> data-remake-reason=measure 실측 잘못 | templates/construction/partials/remake_report_sheet.html:26 | type=button |  |  |
| remake_report_sheet.html <button> data-remake-reason=unknown 모름 | templates/construction/partials/remake_report_sheet.html:27 | type=button |  |  |
| remake_report_sheet.html <input> data-foms-no-capture | templates/construction/partials/remake_report_sheet.html:34 | type=file |  |  |
| remake_report_sheet.html <span> aria-label=사진 더하기 + | templates/construction/partials/remake_report_sheet.html:35 |  | templates/remake/report_sheet.html (fld-rm-add__box) |  |
| remake_report_sheet.html <textarea> data-remake-note 내용 | templates/construction/partials/remake_report_sheet.html:38 |  |  |  |
| remake_report_sheet.html <button> data-remake-rest=1 네, 나머지는 설치 | templates/construction/partials/remake_report_sheet.html:43 | type=button |  |  |
| remake_report_sheet.html <button> data-remake-rest=0 아니요, 전부 못 함 | templates/construction/partials/remake_report_sheet.html:44 | type=button |  |  |
| remake_report_sheet.html <button> data-remake-act=close 닫기 | templates/construction/partials/remake_report_sheet.html:50 | type=button |  |  |
| remake_report_sheet.html <button> data-remake-act=submit 재시공 접수 | templates/construction/partials/remake_report_sheet.html:51 | type=button |  |  |
| materials.html <a> data-foms-erp-no-shell=1 자재 통계 | templates/production/materials.html:20 |  |  |  |
| materials.html <input> id=fpmNfName | templates/production/materials.html:29 |  |  |  |
| materials.html <select> id=fpmNfCat | templates/production/materials.html:30 |  |  |  |
| materials.html <select> id=fpmNfUnit | templates/production/materials.html:31 |  |  |  |
| materials.html <input> id=fpmNfModels | templates/production/materials.html:32 |  |  |  |
| materials.html <input> id=fpmNfPin 태블릿에 늘 보이기 | templates/production/materials.html:33 | type=checkbox |  |  |
| materials.html <button> id=fpmNfAdd 목록에 넣기 | templates/production/materials.html:34 | type=button |  |  |
| materials_stats.html <button> data-fms-period=week {{ T('이번 주') }} | templates/production/materials_stats.html:22 | type=button |  |  |
| materials_stats.html <button> data-fms-period=month {{ T('{n}월', n=presets.month.month) }} | templates/production/materials_stats.html:22 | type=button |  |  |
| materials_stats.html <button> data-fms-period=last {{ T('{n}월', n=presets.last.month) }} | templates/production/materials_stats.html:22 | type=button |  |  |
| materials_stats.html <button> data-fms-period=custom {{ T('직접 고르기') }} | templates/production/materials_stats.html:22 | type=button |  |  |
| materials_stats.html <input> id=fmsFrom ~ | templates/production/materials_stats.html:23 | type=date |  |  |
| materials_stats.html <input> id=fmsTo to | templates/production/materials_stats.html:23 | type=date |  |  |
| materials_stats.html <button> data-fms-factory=0 {{ T('전체 공장') }} | templates/production/materials_stats.html:25 | type=button |  |  |
| materials_stats.html <button> data-fms-factory=1 {{ T('{n}공장', n=1) }} | templates/production/materials_stats.html:25 | type=button |  |  |
| materials_stats.html <button> data-fms-factory=2 {{ T('{n}공장', n=2) }} | templates/production/materials_stats.html:25 | type=button |  |  |
| defect_report_sheet.html <button> data-foms-defect-report-close {{ T('닫기') }} | templates/production/partials/defect_report_sheet.html:12, templates/production/partials/defect_report_sheet.html:25 | type=button |  |  |
| defect_report_sheet.html <button> data-foms-defect-report-reason={{ r }} {{ T(r) }} | templates/production/partials/defect_report_sheet.html:16 | type=button |  |  |
| defect_report_sheet.html <button> data-foms-defect-report-pick | templates/production/partials/defect_report_sheet.html:18 | type=button |  |  |
| defect_report_sheet.html <input> data-foms-no-capture | templates/production/partials/defect_report_sheet.html:19 | type=file |  |  |
| defect_report_sheet.html <button> data-foms-defect-report-drop {{ T('빼기') }} | templates/production/partials/defect_report_sheet.html:20 | type=button |  |  |
| defect_report_sheet.html <input> data-foms-defect-report-memo | templates/production/partials/defect_report_sheet.html:22 | type=text |  |  |
| defect_report_sheet.html <button> data-foms-defect-report-send {{ T('알리기') }} | templates/production/partials/defect_report_sheet.html:26 | type=button |  |  |
| floor_alarm.html <button> data-foms-floor-sound | templates/production/partials/floor_alarm.html:7 | type=button |  |  |
| home_all.html <button> data-foms-home-view=all {{ T('전체') }} | templates/production/partials/home_all.html:11 | type=button |  |  |
| home_all.html <button> data-foms-home-view=prod {{ T('생산 중') }} | templates/production/partials/home_all.html:12 | type=button |  |  |
| home_all.html <button> data-foms-home-view=changed {{ T('바뀐 것') }} | templates/production/partials/home_all.html:13 | type=button |  |  |
| home_all.html <input> id=foms-prod-home-q | templates/production/partials/home_all.html:17 | type=search |  |  |
| home_all.html <button> data-foms-home-all={{ 'close' if _open_n == groups ¦ length else 'open' }} | templates/production/partials/home_all.html:22 | type=button |  |  |
| home_all.html <button> data-foms-home-tog | templates/production/partials/home_all.html:30 | type=button |  |  |
| home_all.html <a> data-foms-home-job | templates/production/partials/home_all.html:39 |  |  |  |
| home_body.html <a> href=#foms-remake {{ T('재시공 {n}', n=remake_tab.count) }} | templates/production/partials/home_body.html:11 |  | templates/production_floor/partials/home_body.html (fph-rm-chip) |  |
| home_body.html <a> href={{ home_href(None, nav_part) }} {{ T('날짜') }} | templates/production/partials/home_body.html:20 |  | templates/production_floor/partials/home_body.html (foms-prod-home__navtab) |  |
| home_body.html <a> data-flow-tab={{ ft }} {{ _tk }}{{ '내 공정' if ft == 'mine' else | templates/production/partials/home_body.html:30 |  |  |  |
| home_body.html <a> href={{ home_href('steps') }} {{ T('탭 줄: 남은 공정' if defect_tab else '남은 | templates/production/partials/home_body.html:31 |  | templates/production_floor/partials/home_body.html (foms-prod-home__navtab) |  |
| home_body.html <a> href={{ home_href('changes', nav_part) }} {{ T('바뀐 것') }} | templates/production/partials/home_body.html:32 |  | templates/production_floor/partials/home_body.html (foms-prod-home__navtab) |  |
| home_body.html <a> href={{ home_href('defects') }} {{ T('불량') }} | templates/production/partials/home_body.html:33 |  | templates/production_floor/partials/home_body.html (foms-prod-home__navtab) |  |
| home_body.html <a> href={{ home_href('all', nav_part) }} {{ T('찾기') }} | templates/production/partials/home_body.html:34 |  | templates/production_floor/partials/home_body.html (foms-prod-home__navtab) |  |
| home_body.html <a> data-foms-erp-no-shell=1 {{ T('자재 목록') }} | templates/production/partials/home_body.html:38 |  |  |  |
| home_body.html <a> data-foms-erp-no-shell=1 {{ T('자재 통계') }} | templates/production/partials/home_body.html:38 |  |  |  |
| home_body.html <a> data-foms-home-reload | templates/production/partials/home_body.html:42 |  |  |  |
| home_changes.html <button> data-kanban-action=change-ack {{ T('확인했어요') }} | templates/production/partials/home_changes.html:29 | type=button |  |  |
| home_changes.html <a> href={{ home_href('changes', nav_part, done='all') }} {{ T('확인한 것 {n}건 더 보기', n=changes.done_m | templates/production/partials/home_changes.html:41 |  | templates/production_floor/partials/home_changes.html (fph-inbox__more) |  |
| home_crew.html <a> href={{ p.href }} {{ p.label }} | templates/production/partials/home_crew.html:14 |  | templates/production_floor/partials/home_crew.html (pp-part) |  |
| home_crew.html <a> href={{ f.href }} {{ (f.key ~ '공장') ¦ factory_chips }} | templates/production/partials/home_crew.html:15 |  | templates/production_floor/partials/home_crew.html (pp-parts--fac) |  |
| home_crew.html <a> href={{ p.href }} {{ p.label }} 미정 {{ cw.none.counts[p.key | templates/production/partials/home_crew.html:32 |  | templates/production_floor/partials/home_crew.html (fpf-none__btn) |  |
| home_date.html <a> data-foms-erp-no-shell=1 | templates/production/partials/home_date.html:19 |  |  |  |
| home_date.html <a> data-foms-erp-no-shell=1 {{ T('{label} {n}건', label=d.label, n=d. | templates/production/partials/home_date.html:41 |  |  |  |
| home_date_macros.html <button> data-foms-home-more {{ T('그 외 {n}건', n=r.change_more ¦ lengt | templates/production/partials/home_date_macros.html:70 | type=button |  |  |
| home_date_macros.html <a> data-foms-home-dayrow={{ r.id }} | templates/production/partials/home_date_macros.html:88 |  |  |  |
| home_date_macros.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=r.id, day=(r.date_group or {}).day or none) }} {{ fph_due(r, false, ship=False) }} | templates/production/partials/home_date_macros.html:111 |  | templates/production_floor/partials/home_date_macros.html (fph-wi) |  |
| home_date_macros.html <a> data-foms-home-revisit-dw {{ T('AS 도면 {n}', n=loop.index) if r.hom | templates/production/partials/home_date_macros.html:151 |  |  |  |
| home_date_macros.html <button> class= {{ T('생산 완료 취소') }}취소 | templates/production/partials/home_date_macros.html:155 | type=button | templates/production_floor/partials/home_date_macros.html (fph-asdone) |  |
| home_date_macros.html <button> class=fph-asdone | templates/production/partials/home_date_macros.html:155 | type=button |  |  |
| home_date_macros.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=r.id) }} | templates/production/partials/home_date_macros.html:161 |  | templates/production_floor/partials/home_date_macros.html (fph-rv__go) |  |
| home_day_pane.html <a> data-foms-home-partslink {{ T('도면으로 보기') }} | templates/production/partials/home_day_pane.html:14 |  |  |  |
| home_defects.html <button> data-foms-defect-act=unresolve {{ T('처리 취소') }} | templates/production/partials/home_defects.html:17 | type=button |  |  |
| home_defects.html <button> data-foms-defect-act=resolve {{ T('처리했어요') }} | templates/production/partials/home_defects.html:17 | type=button |  |  |
| home_defects.html <a> data-foms-defect-photo {{ T('{name} 불량 사진 크게 보기', name=nm) }} | templates/production/partials/home_defects.html:25 |  |  |  |
| home_defects.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=it.order_id) }} | templates/production/partials/home_defects.html:30 |  | templates/production_floor/partials/home_defects.html (fpc-nm) |  |
| home_defects.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=it.order_id) }} {{ nm }} | templates/production/partials/home_defects.html:37 |  | templates/production_floor/partials/home_defects.html (fdf-nm) |  |
| home_defects.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=it.order_id) }} {{ it.memo }} | templates/production/partials/home_defects.html:38 |  | templates/production_floor/partials/home_defects.html (fdf-memo) |  |
| home_mine.html <button> data-flow-day={{ s.key }} | templates/production/partials/home_mine.html:19 | type=button |  |  |
| home_parts.html <button> data-pp-open {{ c.customer_name }} 도면 {{ c.no }}/{{ c | templates/production/partials/home_parts.html:63 | type=button |  |  |
| home_parts.html <a> href={{ c.view_url }} | templates/production/partials/home_parts.html:65 |  | templates/production_floor/partials/home_parts.html (pp-file) |  |
| home_parts.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=c.order_id, day=c.group_day or none) }} aria-label={{ c.customer_name }} #{{ c.order_id }} 작업 시트 열기 · {{ sheet_no }} {{ c.customer_name }} #{{ c.order_id }} | templates/production/partials/home_parts.html:68 |  | templates/production_floor/partials/home_parts.html (pp-sheetlink) |  |
| home_parts.html <button> data-pp-why={{ c.block.why }} {{ c.block.text }} | templates/production/partials/home_parts.html:110 | type=button |  |  |
| home_parts.html <button> data-pp-act=held {{ head }} · {{ note }} | templates/production/partials/home_parts.html:113 | type=button |  |  |
| home_parts.html <button> data-pp-act={{ 'join' if c.state == 'need' else 'take' }} {{ c.restart }} | templates/production/partials/home_parts.html:126 | type=button |  |  |
| home_parts.html <button> data-pp-why={{ c.hand.why }} | templates/production/partials/home_parts.html:128 | type=button |  |  |
| home_parts.html <button> data-pp-act=basic {{ pb.basic.word }} | templates/production/partials/home_parts.html:136, templates/production/partials/home_parts.html:151 | type=button |  |  |
| home_parts.html <button> data-pp-act=take {{ pb.part_label }} 시작 | templates/production/partials/home_parts.html:136, templates/production/partials/home_parts.html:138 | type=button |  |  |
| home_parts.html <button> data-pp-act=release {{ pb.part_label }} 시작&nbsp;취소 | templates/production/partials/home_parts.html:143 | type=button |  |  |
| home_parts.html <button> data-pp-act=done {{ pb.part_label }} 완료 | templates/production/partials/home_parts.html:143 | type=button |  |  |
| home_parts.html <button> data-pp-act=undo {{ pb.part_label }} 완료 취소 | templates/production/partials/home_parts.html:146, templates/production/partials/home_parts.html:155 | type=button |  |  |
| home_parts.html <button> data-pp-act=join {{ pb.part_label }} 같이&nbsp;작업 | templates/production/partials/home_parts.html:151, templates/production/partials/home_parts.html:171 | type=button |  |  |
| home_parts.html <button> data-pp-act=check {{ pb.part_label }} 완료 | templates/production/partials/home_parts.html:154 | type=button |  |  |
| home_parts.html <button> data-pp-act=undo {{ pb.part_label }} 완료&nbsp;취소 | templates/production/partials/home_parts.html:167 | type=button |  |  |
| home_parts.html <button> data-pp-act=finish {{ c.finish.run }} | templates/production/partials/home_parts.html:167 | type=button |  |  |
| home_parts.html <button> data-pp-act=undo {{ pb.basic.undo if pb.basic else '기본 취소 | templates/production/partials/home_parts.html:173 | type=button |  |  |
| home_parts.html <button> data-pp-act=join 같이&nbsp;작업 | templates/production/partials/home_parts.html:173 | type=button |  |  |
| home_parts.html <button> data-pp-act=undo {{ (pb.part_label ~ ' 완료 취소') if c.state | templates/production/partials/home_parts.html:182 | type=button |  |  |
| home_parts.html <a> data-pp-pick={{ p.key }} {{ p.label }} | templates/production/partials/home_parts.html:201 |  |  |  |
| home_parts.html <button> data-pp-mchip 어제부터 내 작업 {{ part_morning.count }}장 | templates/production/partials/home_parts.html:205 | type=button |  |  |
| home_parts.html <a> href={{ flow.mine_href if flow else home_href(None, dd.part or pb.url_part, dd.key) ~ '#pp-mine' }} aria-label={{ dd.label }} {{ dd.part_label }} 보기 보기 | templates/production/partials/home_parts.html:205 |  | templates/production_floor/partials/home_parts.html (pp-mpop) |  |
| home_parts.html <a> href={{ home_href('parts', p.key, d.key, factory=pb.url_factory) }} {{ p.label }} | templates/production/partials/home_parts.html:208 |  | templates/production_floor/partials/home_parts.html (pp-part) |  |
| home_parts.html <a> href={{ home_href('parts', pb.part, d.key, factory=f) }} {{ (f ~ '공장') ¦ factory_chips }} | templates/production/partials/home_parts.html:210 |  | templates/production_floor/partials/home_parts.html (pp-parts--fac) |  |
| home_parts.html <button> data-pp-act=bulk | templates/production/partials/home_parts.html:218 | type=button |  |  |
| home_parts.html <button> data-pp-view=all 남은 도면 | templates/production/partials/home_parts.html:222 | type=button |  |  |
| home_parts.html <button> data-pp-view=need {{ '내 작업' if pb.mine else '작업 중' }} | templates/production/partials/home_parts.html:226 | type=button |  |  |
| home_parts.html <button> data-pp-view=done 완료 | templates/production/partials/home_parts.html:228 | type=button |  |  |
| home_parts.html <summary> class=pp-fold__sum | templates/production/partials/home_parts.html:250 |  |  |  |
| home_parts.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=c.order_id, day=c.group_day or none) }} aria-label={{ c.customer_name }} #{{ c.order_id }} 작업 시트 열기 · 도면 {{ c.no }}/{{ c.of }} {{ c.customer_name }} #{{ c.order_id }} | templates/production/partials/home_parts.html:256 |  | templates/production_floor/partials/home_parts.html (pp-sheetlink) |  |
| home_parts.html <button> data-pp-why={{ c.elsewhere.why }} {{ c.elsewhere.chip ¦ factory_chips }} | templates/production/partials/home_parts.html:260 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-modal-close 닫기 | templates/production/partials/home_parts_overlays.html:25 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-modal-run 확인 | templates/production/partials/home_parts_overlays.html:26 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-modal-run 제작 완료도 같이 | templates/production/partials/home_parts_overlays.html:29 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-direct 이미 끝난 작업이면 바로 완료 | templates/production/partials/home_parts_overlays.html:33 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-insp-close 닫기 | templates/production/partials/home_parts_overlays.html:45, templates/production/partials/home_parts_overlays.html:57 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-insp-save 저장 | templates/production/partials/home_parts_overlays.html:46 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-insp-delok 사진 지우기 | templates/production/partials/home_parts_overlays.html:58 | type=button |  |  |
| home_parts_overlays.html <textarea> id=pp-rq-note | templates/production/partials/home_parts_overlays.html:80 |  |  |  |
| home_parts_overlays.html <button> data-pp-rq-add 사진 올리기 | templates/production/partials/home_parts_overlays.html:87 | type=button |  |  |
| home_parts_overlays.html <input> data-foms-no-capture | templates/production/partials/home_parts_overlays.html:88 | type=file |  |  |
| home_parts_overlays.html <button> data-pp-rq-close 닫기 | templates/production/partials/home_parts_overlays.html:94 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-rq-send 요청 보내기 | templates/production/partials/home_parts_overlays.html:95 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-v-close ‹ 닫기 | templates/production/partials/home_parts_overlays.html:109 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-show=orig 원본 | templates/production/partials/home_parts_overlays.html:115 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-note-req 도면팀에 수정 요청 | templates/production/partials/home_parts_overlays.html:116 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-pen-open 내 기록 쓰기 | templates/production/partials/home_parts_overlays.html:117 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-pen=cancel {{ T('쓰기 취소') }}취소 | templates/production/partials/home_parts_overlays.html:121 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-tool=pen 펜 | templates/production/partials/home_parts_overlays.html:124 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-tool=marker 형광펜 | templates/production/partials/home_parts_overlays.html:124 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-tool=text 텍스트 | templates/production/partials/home_parts_overlays.html:124 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-tool=arrow 화살표 | templates/production/partials/home_parts_overlays.html:124 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-tool=erase 지우개 | templates/production/partials/home_parts_overlays.html:124 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-tool=white 화이트 | templates/production/partials/home_parts_overlays.html:124 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-mag-toggle 돋보기 | templates/production/partials/home_parts_overlays.html:125 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-pen=undo 되돌리기 | templates/production/partials/home_parts_overlays.html:126 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-pen=redo 다시 하기 | templates/production/partials/home_parts_overlays.html:127 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-color=#e11d1d 빨강 | templates/production/partials/home_parts_overlays.html:128 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-color=#1c62d6 파랑 | templates/production/partials/home_parts_overlays.html:128 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-color=#000000 검정 | templates/production/partials/home_parts_overlays.html:128 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-color=#ffd400 노랑 | templates/production/partials/home_parts_overlays.html:128 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-color=#22e06b 초록 | templates/production/partials/home_parts_overlays.html:128 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-color=#ff5fb4 분홍 | templates/production/partials/home_parts_overlays.html:128 | type=button |  |  |
| home_parts_overlays.html <input> data-pp-width-range 펜 굵기 | templates/production/partials/home_parts_overlays.html:129 | type=range |  |  |
| home_parts_overlays.html <button> data-pp-eraser=small 작게 | templates/production/partials/home_parts_overlays.html:129 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-eraser=normal 보통 | templates/production/partials/home_parts_overlays.html:129 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-eraser=large 크게 | templates/production/partials/home_parts_overlays.html:129 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-wmode=brush 붓 | templates/production/partials/home_parts_overlays.html:129 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-wmode=rect 네모 | templates/production/partials/home_parts_overlays.html:129 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-pen=fit 100% | templates/production/partials/home_parts_overlays.html:131 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-pen=save 저장 | templates/production/partials/home_parts_overlays.html:132 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-pen=keep 계속 쓰기 | templates/production/partials/home_parts_overlays.html:138 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-pen=drop 버리기 | templates/production/partials/home_parts_overlays.html:139 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-v-zoom 손가락으로 크게 보기 | templates/production/partials/home_parts_overlays.html:149 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-v-step=-1 ◀ | templates/production/partials/home_parts_overlays.html:153 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-v-step=1 ▶ | templates/production/partials/home_parts_overlays.html:155 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-v-big 크게 | templates/production/partials/home_parts_overlays.html:160 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-v-req 도면 수정 요청 | templates/production/partials/home_parts_overlays.html:161 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-v-close 닫기 | templates/production/partials/home_parts_overlays.html:163 | type=button |  |  |
| home_parts_overlays.html <input> data-pp-ptext 텍스트 | templates/production/partials/home_parts_overlays.html:166 | type=text |  |  |
| home_parts_overlays.html <button> data-pp-mag-next 다음 칸 → | templates/production/partials/home_parts_overlays.html:172 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-mag-line 줄 바꿈 ↵ | templates/production/partials/home_parts_overlays.html:173 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-mag-zoom=2 2배 | templates/production/partials/home_parts_overlays.html:174 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-mag-zoom=3 3배 | templates/production/partials/home_parts_overlays.html:174 | type=button |  |  |
| home_parts_overlays.html <button> data-pp-mag-zoom=4 4배 | templates/production/partials/home_parts_overlays.html:174 | type=button |  |  |
| home_pc_all.html <button> data-foms-home-view=all 전체 | templates/production/partials/home_pc_all.html:8 | type=button |  |  |
| home_pc_all.html <button> data-foms-home-view=prod 생산 중 | templates/production/partials/home_pc_all.html:9 | type=button |  |  |
| home_pc_all.html <button> data-foms-home-view=changed 바뀐 것 | templates/production/partials/home_pc_all.html:10 | type=button |  |  |
| home_pc_all.html <input> id=foms-prod-home-q | templates/production/partials/home_pc_all.html:14 | type=search |  |  |
| home_pc_all.html <button> data-foms-home-all={{ 'close' if _open_n == groups ¦ length else 'open' }} | templates/production/partials/home_pc_all.html:19 | type=button |  |  |
| home_pc_all.html <button> data-foms-home-tog | templates/production/partials/home_pc_all.html:27 | type=button |  |  |
| home_pc_band.html <button> data-foms-prod-edit=off 그만 고치기 | templates/production/partials/home_pc_band.html:3 | type=button |  |  |
| home_pc_macros.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=r.id, day=(r.date_group or {}).day or none) }} | templates/production/partials/home_pc_macros.html:40 |  | templates/production_floor/partials/home_pc_macros.html (fpc-nm) |  |
| home_pc_macros.html <span> data-tip={{ tip }} {{ tip }} | templates/production/partials/home_pc_macros.html:68 |  |  |  |
| home_pc_macros.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=r.id) }} | templates/production/partials/home_pc_macros.html:102 |  | templates/production_floor/partials/home_pc_macros.html (fpc-nm) |  |
| home_pc_macros.html <a> data-foms-step-cards {{ r.step_block.text }} | templates/production/partials/home_pc_macros.html:140 |  |  |  |
| home_pc_macros.html <button> data-foms-home-step-done | templates/production/partials/home_pc_macros.html:140 | type=button |  |  |
| home_pc_sheet.html <button> data-foms-pc-sheet-close 닫기 | templates/production/partials/home_pc_sheet.html:21 | type=button |  |  |
| home_pc_sheet.html <button> data-foms-pc-sheet-act=ask-no 나중에 | templates/production/partials/home_pc_sheet.html:29 | type=button |  |  |
| home_pc_sheet.html <button> data-foms-pc-sheet-act=ask-yes 제작 완료 | templates/production/partials/home_pc_sheet.html:29 | type=button |  |  |
| home_pc_steps.html <button> data-foms-home-steptab={{ q.key }} {{ q.label }} | templates/production/partials/home_pc_steps.html:8 | type=button |  |  |
| home_pc_tools.html <button> data-foms-prod-edit={{ 'off' if edit_on else 'on' }} | templates/production/partials/home_pc_tools.html:4 | type=button |  |  |
| home_remake.html <a> href={{ p.view_url }} | templates/production/partials/home_remake.html:18 |  | templates/remake/factory_cards.html (fph-rm__pic) |  |
| home_remake.html <a> href={{ c.drawing.view_url }} | templates/production/partials/home_remake.html:20 |  | templates/remake/factory_cards.html (fph-rm__draw) |  |
| home_remake.html <button> data-foms-remake-step=start {{ T('제작 중') if c.status != 'TO_FACTORY' | templates/production/partials/home_remake.html:24 | type=button |  |  |
| home_remake.html <button> data-foms-remake-step=done {{ T('제작 완료 → 출고로') }} | templates/production/partials/home_remake.html:25 | type=button |  |  |
| home_step_panel.html <a> data-foms-step-name {{ p.name }} | templates/production/partials/home_step_panel.html:8 |  |  |  |
| home_step_panel.html <button> data-foms-step-view={{ p.pic.files ¦ tojson ¦ forceescape }} {{ T('도면 크게 보기') }} | templates/production/partials/home_step_panel.html:11 | type=button |  |  |
| home_step_panel.html <a> href={{ p.pic.href }} | templates/production/partials/home_step_panel.html:13 |  | templates/production_floor/partials/home_step_panel.html (fph-sp__pic) |  |
| home_step_panel.html <a> data-foms-step-cards | templates/production/partials/home_step_panel.html:29 |  |  |  |
| home_step_panel.html <button> data-foms-step-finish | templates/production/partials/home_step_panel.html:33 | type=button |  |  |
| home_step_panel.html <button> data-foms-defect-open | templates/production/partials/home_step_panel.html:36 | type=button |  |  |
| home_step_panel.html <button> data-foms-sheet-defect-toggle | templates/production/partials/home_step_panel.html:36 | type=button |  |  |
| home_step_panel.html <button> data-tablet-sheet-action=production-hold | templates/production/partials/home_step_panel.html:37 | type=button |  |  |
| home_step_panel.html <button> data-foms-sheet-defect-reason={{ r }} {{ T(r) }} | templates/production/partials/home_step_panel.html:39 | type=button |  |  |
| home_steps.html <button> data-foms-home-steptab={{ q.key }} {{ T(q.label) }} | templates/production/partials/home_steps.html:20 | type=button |  |  |
| home_steps.html <a> data-foms-erp-no-shell=1 | templates/production/partials/home_steps.html:28 |  |  |  |
| home_steps.html <a> data-foms-step-cards {{ r.step_block.text }} | templates/production/partials/home_steps.html:41 |  |  |  |
| home_steps.html <button> data-foms-home-step-done | templates/production/partials/home_steps.html:45 | type=button |  |  |
| home_steps.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=r.id) }} | templates/production/partials/home_steps.html:56 |  | templates/production_floor/partials/home_steps.html (fph-nx) |  |
| home_steps.html <button> data-foms-step-retry {{ T('다시 해 보기') }} | templates/production/partials/home_steps.html:65 | type=button |  |  |
| lang_toggle.html <button> data-lang=ko 한 | templates/production/partials/lang_toggle.html:9 | type=button |  |  |
| lang_toggle.html <button> data-lang=en EN | templates/production/partials/lang_toggle.html:9 | type=button |  |  |
| materials_macros.html <span> data-foms-mat={{ r.id }} {{ T('자재') }} | templates/production/partials/materials_macros.html:9 |  |  |  |
| materials_modal.html <button> data-mat-close {{ T('닫기') }} | templates/production/partials/materials_modal.html:9 | type=button |  |  |
| materials_modal.html <button> data-mat-copy {{ T('앞 도면과 같게') }} | templates/production/partials/materials_modal.html:18 | type=button |  |  |
| materials_modal.html <button> data-mat-none {{ T('이 도면은 자재 없음') }} | templates/production/partials/materials_modal.html:18 | type=button |  |  |
| materials_modal.html <button> data-mat-add {{ T('+ 자재 추가') }} | templates/production/partials/materials_modal.html:21 | type=button |  |  |
| materials_modal.html <input> data-pk-free | templates/production/partials/materials_modal.html:27 | type=text |  |  |
| materials_modal.html <input> data-pk-tolist {{ T('자재 목록에도 넣기 — 다음부터 누구나 눌러 고를 수 있어요' | templates/production/partials/materials_modal.html:28 | type=checkbox |  |  |
| materials_modal.html <button> data-pk-cancel {{ T('그만두기') }} | templates/production/partials/materials_modal.html:29 | type=button |  |  |
| materials_modal.html <button> data-pk-ok {{ T('이 자재 넣기') }} | templates/production/partials/materials_modal.html:29 | type=button |  |  |
| materials_modal.html <button> data-mat-save {{ T('저장') }} | templates/production/partials/materials_modal.html:35 | type=button |  |  |
| notif_bell.html <button> data-foms-notif-open {{ foms_prod_bell_label or '알림' }} | templates/production/partials/notif_bell.html:6 | type=button |  |  |
| sheet_rework_pick.html <button> data-foms-rework-item={{ r.key }} | templates/production/partials/sheet_rework_pick.html:13 | type=button |  |  |
| sheet_rework_pick.html <button> data-foms-rework-close {{ T('닫기') }} | templates/production/partials/sheet_rework_pick.html:23 | type=button |  |  |
| sheet_rework_pick.html <button> data-foms-rework-next {{ T('다음') }} | templates/production/partials/sheet_rework_pick.html:24 | type=button |  |  |
| sheet_step_confirm.html <button> data-foms-sheet-confirm-no {{ T('닫기') if prod_lang() == 'en' else ' | templates/production/partials/sheet_step_confirm.html:11 | type=button |  |  |
| sheet_step_confirm.html <button> data-foms-sheet-confirm-yes {{ T('완료') }} | templates/production/partials/sheet_step_confirm.html:12 | type=button |  |  |
| sheet.html <a> data-foms-prod-back | templates/production/sheet.html:27 |  |  |  |
| sheet.html <a> href={{ url_for('erp_dashboard.erp_order_mobile_detail', order_id=order.id) }} {{ T('상세') }} | templates/production/sheet.html:37 |  | templates/production_floor/sheet.html (foms-prod-page__btn--ghost) |  |
| sheet.html <a> href={{ url_for('erp_production_page.erp_production_sheet_page', order_id=order.id, day=d.day) }} | templates/production/sheet.html:55 |  | templates/production_floor/sheet.html (foms-prod-page__day) |  |
| sheet.html <button> data-foms-sheet-dwg-open {{ T('도면 크게 보기') }} | templates/production/sheet.html:60 | type=button |  |  |
| sheet.html <button> data-foms-sheet-dwg-prev {{ T('이전 도면') }} | templates/production/sheet.html:64 | type=button |  |  |
| sheet.html <button> data-foms-sheet-dwg-next {{ T('다음 도면') }} | templates/production/sheet.html:65 | type=button |  |  |
| sheet.html <button> data-foms-sheet-dwg-th={{ _k.i }} {{ T('AS 도면 {nums}', nums=f.as_no) if f. | templates/production/sheet.html:79 | type=button |  |  |
| sheet.html <a> href={{ f.view }} | templates/production/sheet.html:88 |  | templates/production_floor/sheet.html (foms-prod-page__th--file) |  |
| sheet.html <div> data-foms-pc-sheet={{ s.key }} {{ _inner }} | templates/production/sheet.html:124 |  |  |  |
| sheet.html <a> data-foms-sheet-line={{ s.key }} {{ _inner }} | templates/production/sheet.html:125 |  |  |  |
| sheet.html <button> data-foms-sheet-step={{ s.key }} | templates/production/sheet.html:131, templates/production/sheet.html:136 | type=button |  |  |
| sheet.html <div> data-foms-pc-sheet={{ s.key }} | templates/production/sheet.html:137 |  |  |  |
| sheet.html <button> data-foms-sheet-loglink {{ T('바뀐 기록 보기 ›') }} | templates/production/sheet.html:149 | type=button |  |  |
| sheet.html <button> data-kanban-action=change-ack {{ T('확인했어요') }} | templates/production/sheet.html:163 | type=button |  |  |
| sheet.html <a> href=tel:{{ order.phone_digits }} | templates/production/sheet.html:200 |  |  |  |
| sheet.html <a> href=https://map.kakao.com/?q={{ order.address ¦ urlencode }} | templates/production/sheet.html:204 |  |  |  |
| sheet.html <button> data-foms-defect-open | templates/production/sheet.html:217 | type=button |  |  |
| sheet.html <button> data-foms-sheet-defect-toggle | templates/production/sheet.html:217 | type=button |  |  |
| sheet.html <button> data-tablet-sheet-action=production-hold | templates/production/sheet.html:218 | type=button |  |  |
| sheet.html <button> data-foms-sheet-defect-reason={{ r }} {{ T(r) }} | templates/production/sheet.html:227 | type=button |  |  |
| sheet.html <button> data-tablet-sheet-action=production-start {{ T('제작 시작') }} | templates/production/sheet.html:234 | type=button |  |  |
| sheet.html <button> data-tablet-sheet-action=production-cancel {{ T('제작 시작 취소') }} | templates/production/sheet.html:242 | type=button |  |  |
| sheet.html <button> data-tablet-sheet-action=production-cancel 제작 시작 취소 | templates/production/sheet.html:242 | type=button |  |  |
| sheet.html <button> data-foms-sheet-factory={{ b.factory }} | templates/production/sheet.html:250 | type=button |  |  |
| sheet.html <button> data-foms-sheet-date={{ b.day }} | templates/production/sheet.html:251 | type=button |  |  |
| sheet.html <button> data-tablet-sheet-action=production-complete | templates/production/sheet.html:251 | type=button |  |  |
| sheet.html <button> data-tablet-sheet-action=production-uncomplete {{ T('제작 완료 취소') if prod_lang() == 'en' | templates/production/sheet.html:253 | type=button |  |  |
| sheet.html <button> data-foms-sheet-reopen={{ b.factory }} {{ b.label ¦ factory_chips }} | templates/production/sheet.html:253 | type=button |  |  |
| sheet.html <button> data-tablet-sheet-action=production-rework {{ T('수정 제작') }} | templates/production/sheet.html:254 | type=button |  |  |
| packing_prod_entry.html <button> data-foms-pf-trigger 패킹 체크 열기 | templates/shipment/partials/packing_prod_entry.html:9 | type=button |  |  |
| packing_sheet.html <button> data-bs-dismiss=offcanvas 닫기 | templates/shipment/partials/packing_sheet.html:11 | type=button |  |  |
| packing_sheet.html <button> data-foms-packing-issue-toggle 누락 신고 | templates/shipment/partials/packing_sheet.html:27 | type=button |  |  |
| packing_sheet.html <button> data-foms-packing-issue-chip=missing 미입고 | templates/shipment/partials/packing_sheet.html:31 | type=button |  |  |
| packing_sheet.html <button> data-foms-packing-issue-chip=damaged 파손 | templates/shipment/partials/packing_sheet.html:32 | type=button |  |  |
| packing_sheet.html <button> data-foms-packing-issue-chip=short 수량 부족 | templates/shipment/partials/packing_sheet.html:33 | type=button |  |  |
| packing_sheet.html <form> data-foms-packing-add | templates/shipment/partials/packing_sheet.html:38 |  |  |  |
| packing_sheet.html <input> name=label aria-label=추가 항목 이름 추가 항목 이름 | templates/shipment/partials/packing_sheet.html:39 | type=text |  |  |
| packing_sheet.html <input> name=qty aria-label=수량 수량 | templates/shipment/partials/packing_sheet.html:41 | type=number |  |  |
| packing_sheet.html <button> class=foms-btn foms-btn--secondary foms-btn--sm foms-packing-add__btn 추가 | templates/shipment/partials/packing_sheet.html:43 | type=submit |  |  |
| packing_sheet.html <button> data-foms-packing-depart | templates/shipment/partials/packing_sheet.html:49 | type=button |  |  |
| remake_board.html <input> data-rmk-date {{ r.customer }} 재방문 날짜 | templates/shipment/partials/remake_board.html:25 | type=date |  |  |
| remake_board.html <select> data-rmk-time {{ r.customer }} 재방문 시간 | templates/shipment/partials/remake_board.html:26 |  |  |  |
| remake_board.html <button> data-rmk-wk {{ r.chosen¦join(', ') if r.chosen else | templates/shipment/partials/remake_board.html:33 | type=button |  |  |
| remake_board.html <button> data-rmk-pill={{ w }} {{ w }} | templates/shipment/partials/remake_board.html:36 | type=button |  |  |
| remake_board.html <button> data-rmk-save 저장 | templates/shipment/partials/remake_board.html:39 | type=button |  |  |

## JS 붙이는 표지 (87)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-remake-report.js data-remake-item | static/js/construction/foms-remake-report.js:83 |  |  |  |
| foms-remake-report.js data-remake-photo | static/js/construction/foms-remake-report.js:149 |  |  |  |
| foms-remake-report.js data-remake-act | static/js/construction/foms-remake-report.js:165 |  |  |  |
| foms-production-as-done.js data-foms-as-done-bound | static/js/production/foms-production-as-done.js:11 |  | frontend/production_floor/lib/start.ts (data-started) |  |
| foms-production-defect-report.js data-foms-defect-report-bound | static/js/production/foms-production-defect-report.js:121 |  | frontend/production_floor/lib/start.ts (data-started) |  |
| foms-production-defects.js data-foms-defects-bound | static/js/production/foms-production-defects.js:17 |  | frontend/production_floor/lib/start.ts (data-started) |  |
| foms-production-defects.js data-foms-defect-act | static/js/production/foms-production-defects.js:56 |  |  |  |
| foms-production-home-days.js data-foms-home-days-bound | static/js/production/foms-production-home-days.js:15 |  | frontend/production_floor/lib/start.ts (data-started) |  |
| foms-production-home-steppane.js data-state | static/js/production/foms-production-home-steppane.js:39 |  |  |  |
| foms-production-home-steps.js data-foms-home-steps-bound | static/js/production/foms-production-home-steps.js:26 |  | frontend/production_floor/lib/start.ts (data-started) |  |
| foms-production-home-steps.js data-foms-step-undo | static/js/production/foms-production-home-steps.js:211 |  |  |  |
| foms-production-home.js data-foms-home-bound | static/js/production/foms-production-home.js:18 |  | frontend/production_floor/lib/start.ts (data-started) |  |
| foms-production-home.js data-foms-home-all | static/js/production/foms-production-home.js:56 |  |  |  |
| foms-production-inspect-photos.js data-pp-insp | static/js/production/foms-production-inspect-photos.js:30 |  |  |  |
| foms-production-inspect-photos.js data-pp-insp-see | static/js/production/foms-production-inspect-photos.js:53 |  |  |  |
| foms-production-inspect-photos.js data-pp-insp-add | static/js/production/foms-production-inspect-photos.js:60 |  |  |  |
| foms-production-inspect-upload.js data-foms-no-capture | static/js/production/foms-production-inspect-upload.js:64 |  |  |  |
| foms-production-inspect-upload.js data-pp-insp-file | static/js/production/foms-production-inspect-upload.js:65 |  |  |  |
| foms-production-inspect-upload.js data-pp-insp-dsee | static/js/production/foms-production-inspect-upload.js:84 |  |  |  |
| foms-production-inspect-upload.js data-pp-insp-rm | static/js/production/foms-production-inspect-upload.js:86 |  |  |  |
| foms-production-materials-admin-view.js data-f | static/js/production/foms-production-materials-admin-view.js:23 |  |  |  |
| foms-production-materials-admin-view.js data-material-id | static/js/production/foms-production-materials-admin-view.js:86 |  |  |  |
| foms-production-materials-admin.js data-fpm-bound | static/js/production/foms-production-materials-admin.js:11 |  |  |  |
| foms-production-materials-view.js data-d | static/js/production/foms-production-materials-view.js:156 |  |  |  |
| foms-production-materials.js data-foms-mat-bound | static/js/production/foms-production-materials.js:183 |  |  |  |
| foms-production-parts-claim.js data-pp-why | static/js/production/foms-production-parts-claim.js:93 |  |  |  |
| foms-production-parts-claim.js data-pp-act | static/js/production/foms-production-parts-claim.js:100, static/js/production/foms-production-parts-claim.js:112 |  |  |  |
| foms-production-parts-claim.js data-pp-tag | static/js/production/foms-production-parts-claim.js:152 |  |  |  |
| foms-production-parts-claim.js data-picked-id | static/js/production/foms-production-parts-claim.js:160 |  |  |  |
| foms-production-parts-claim.js data-picked-day | static/js/production/foms-production-parts-claim.js:161 |  |  |  |
| foms-production-parts-claim.js data-picked-at | static/js/production/foms-production-parts-claim.js:162 |  |  |  |
| foms-production-parts-claim.js data-handed-from | static/js/production/foms-production-parts-claim.js:163 |  |  |  |
| foms-production-parts-claim.js data-handed-at | static/js/production/foms-production-parts-claim.js:164 |  |  |  |
| foms-production-parts-claim.js data-pp-notice | static/js/production/foms-production-parts-claim.js:195 |  |  |  |
| foms-production-parts-crew.js data-pp-act | static/js/production/foms-production-parts-crew.js:41 |  |  |  |
| foms-production-parts-crew.js data-pp-crew | static/js/production/foms-production-parts-crew.js:58 |  |  |  |
| foms-production-parts-finish.js data-pp-finish | static/js/production/foms-production-parts-finish.js:91 |  |  |  |
| foms-production-parts-give.js data-pp-who | static/js/production/foms-production-parts-give.js:63 |  |  |  |
| foms-production-parts-give.js data-pp-give | static/js/production/foms-production-parts-give.js:64 |  |  |  |
| foms-production-parts-give.js data-pp-line | static/js/production/foms-production-parts-give.js:65 |  |  |  |
| foms-production-parts-live.js data-pp-fresh | static/js/production/foms-production-parts-live.js:86 |  |  |  |
| foms-production-parts-modal.js data-pp-choice | static/js/production/foms-production-parts-modal.js:143, static/js/production/foms-production-parts-modal.js:157 |  |  |  |
| foms-production-parts-modal.js data-pp-modal-run | static/js/production/foms-production-parts-modal.js:143 |  |  |  |
| foms-production-parts-modal.js data-pp-who | static/js/production/foms-production-parts-modal.js:156 |  |  |  |
| foms-production-parts-modal.js data-pp-line | static/js/production/foms-production-parts-modal.js:156 |  |  |  |
| foms-production-parts-modal.js data-pp-target | static/js/production/foms-production-parts-modal.js:158 |  |  |  |
| foms-production-parts-swipe.js data-pp-at | static/js/production/foms-production-parts-swipe.js:50 |  |  |  |
| foms-production-parts-swipe.js data-pp-away | static/js/production/foms-production-parts-swipe.js:51 |  |  |  |
| foms-production-parts-viewer.js data-pp-on | static/js/production/foms-production-parts-viewer.js:63 |  |  |  |
| foms-production-parts-viewer.js data-pp-empty-all | static/js/production/foms-production-parts-viewer.js:82 |  |  |  |
| foms-production-parts-viewer.js data-pp-proxy | static/js/production/foms-production-parts-viewer.js:118 |  |  |  |
| foms-production-parts.js data-pp-act | static/js/production/foms-production-parts.js:43 |  |  |  |
| foms-production-parts.js data-pp-unseen-text | static/js/production/foms-production-parts.js:101 |  |  |  |
| foms-production-parts.js data-state | static/js/production/foms-production-parts.js:134 |  |  |  |
| foms-production-parts.js data-picked-me | static/js/production/foms-production-parts.js:135 |  |  |  |
| foms-production-parts.js data-done-me | static/js/production/foms-production-parts.js:136 |  |  |  |
| foms-production-parts.js data-picked-name | static/js/production/foms-production-parts.js:137 |  |  |  |
| foms-production-parts.js data-done-name | static/js/production/foms-production-parts.js:138 |  |  |  |
| foms-production-parts.js data-in-need | static/js/production/foms-production-parts.js:139 |  |  |  |
| foms-production-parts.js data-in-done | static/js/production/foms-production-parts.js:140 |  |  |  |
| foms-production-parts.js data-pp-first | static/js/production/foms-production-parts.js:214 |  |  |  |
| foms-production-pc-sheet.js data-foms-pc-sheet-bound | static/js/production/foms-production-pc-sheet.js:18 |  | frontend/production_floor/lib/start.ts (data-started) |  |
| foms-production-pc-sheet.js data-foms-pc-sheet-act | static/js/production/foms-production-pc-sheet.js:45 |  |  |  |
| foms-production-pc-sheet.js data-label | static/js/production/foms-production-pc-sheet.js:46 |  |  |  |
| foms-production-pc-sheet.js data-key | static/js/production/foms-production-pc-sheet.js:47, static/js/production/foms-production-pc-sheet.js:75 |  |  |  |
| foms-production-pc-sheet.js data-order-id | static/js/production/foms-production-pc-sheet.js:107 |  |  |  |
| foms-production-pc-sheet.js data-foms-sheet-parts | static/js/production/foms-production-pc-sheet.js:108 |  |  |  |
| foms-production-pen.js data-pp-ptag | static/js/production/foms-production-pen.js:122 |  |  |  |
| foms-production-remake.js data-foms-remake-bound | static/js/production/foms-production-remake.js:12 |  |  |  |
| foms-production-remake.js data-status | static/js/production/foms-production-remake.js:52 |  |  |  |
| foms-production-sheet-date.js data-foms-sheet-date-bound | static/js/production/foms-production-sheet-date.js:35 |  |  |  |
| foms-production-sheet-factory.js data-foms-sheet-factory-bound | static/js/production/foms-production-sheet-factory.js:33 |  |  |  |
| foms-production-sheet-factory.js data-foms-sheet-factory-why | static/js/production/foms-production-sheet-factory.js:71 |  |  |  |
| foms-production-sheet-page.js data-foms-sheet-init | static/js/production/foms-production-sheet-page.js:55 |  |  |  |
| foms-production-sheet-page.js data-foms-sheet-asked | static/js/production/foms-production-sheet-page.js:185 |  |  |  |
| foms-production-sheet-parts.js data-foms-sheet-parts | static/js/production/foms-production-sheet-parts.js:118 |  |  |  |
| foms-production-sheet-parts.js data-loaded | static/js/production/foms-production-sheet-parts.js:244 |  |  |  |
| foms-production-sheet-rework.js data-foms-rework-orig | static/js/production/foms-production-sheet-rework.js:52 |  |  |  |
| foms-production-sheet-rework.js data-foms-rework-undo | static/js/production/foms-production-sheet-rework.js:56 |  |  |  |
| foms-production-sheet-rework.js data-foms-rework-note | static/js/production/foms-production-sheet-rework.js:109 |  |  |  |
| foms-packing-factory.js data-armed | static/js/shipment/foms-packing-factory.js:152, static/js/shipment/foms-packing-factory.js:169 |  |  |  |
| foms-packing-factory.js data-pf-text | static/js/shipment/foms-packing-factory.js:168 |  |  |  |
| foms-packing-factory.js data-submitting | static/js/shipment/foms-packing-factory.js:262, static/js/shipment/foms-packing-factory.js:265 |  |  |  |
| foms-packing.js data-armed | static/js/shipment/foms-packing.js:122, static/js/shipment/foms-packing.js:161 |  |  |  |
| foms-packing.js data-foms-packing-check | static/js/shipment/foms-packing.js:221 |  |  |  |
| foms-packing.js data-key | static/js/shipment/foms-packing.js:211 |  |  |  |
| foms-packing.js data-submitting | static/js/shipment/foms-packing.js:424, static/js/shipment/foms-packing.js:427 |  |  |  |

## JS 내보내는 신호 (6)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-production-home-days.js foms:prod-home-day-loaded | static/js/production/foms-production-home-days.js:100 |  | frontend/production_floor/home/days.ts (prod-home-day-loaded) |  |
| foms-production-parts-sync.js foms:part-card-updated | static/js/production/foms-production-parts-sync.js:134 |  | frontend/production_floor/board/sync-marks.ts (part-card-updated) |  |
| foms-production-parts-sync.js foms:prod-parts-synced | static/js/production/foms-production-parts-sync.js:195 |  | frontend/production_floor/board/sync.ts (prod-parts-synced) |  |
| foms-production-parts.js foms:part-card-updated | static/js/production/foms-production-parts.js:148 |  | frontend/production_floor/board/parts-cards.ts (part-card-updated) |  |
| foms-production-parts.js foms:prod-parts-written | static/js/production/foms-production-parts.js:229 |  | frontend/production_floor/board/parts-answer.ts (prod-parts-written) |  |
| foms-production-sheet-parts.js foms:sheet-steps | static/js/production/foms-production-sheet-parts.js:109 |  | frontend/production_floor/sheet/parts.ts (sheet-steps) |  |

## 화면이 넘기는 주소 (8)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| materials.html data-fpm-api | templates/production/materials.html | {{ url_for('production_materials.api_materials_list') }} |  |  |
| materials_stats.html data-fms-api | templates/production/materials_stats.html | {{ url_for('production_materials.api_materials_stats') }} |  |  |
| home_defects.html data-download-url | templates/production/partials/home_defects.html | {{ it.photo.download_url }} |  |  |
| home_parts.html data-view-url | templates/production/partials/home_parts.html | {{ c.view_url }} |  |  |
| home_parts.html data-note-url | templates/production/partials/home_parts.html | {{ c.note.view_url }} |  |  |
| lang_toggle.html data-url | templates/production/partials/lang_toggle.html | {{ url_for('production_lang.api_production_lang') }} |  |  |
| sheet.html data-foms-erp-attachment-view-url | templates/production/sheet.html | {{ f.view }} |  |  |
| sheet.html data-foms-erp-attachment-download-url | templates/production/sheet.html | {{ f.download }} |  |  |

## DB 칸 (200)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| notifications.id | foms/api/production/alarms.py, foms/services/notifications/production_change.py, foms/services/notifications/production_defect_notice.py, foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py, foms/services/production/floor_alarm_timed.py |  |  |  |
| notifications.notification_type | foms/api/production/alarms.py, foms/services/notifications/production_change.py, foms/services/notifications/production_defect_notice.py, foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py, foms/services/production/floor_alarm_timed.py |  |  |  |
| notifications.is_urgent | foms/api/production/alarms.py, foms/services/production/floor_alarm.py |  |  |  |
| notifications.created_at | foms/api/production/alarms.py, foms/services/notifications/production_change.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py, foms/services/production/floor_alarm_timed.py |  |  |  |
| notification_user_states.id | foms/api/production/alarms.py, foms/services/notifications/production_change.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py |  |  |  |
| notification_user_states.notification_id | foms/api/production/alarms.py, foms/services/notifications/production_change.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py |  |  |  |
| notification_user_states.user_id | foms/api/production/alarms.py, foms/services/notifications/production_change.py, foms/services/production/floor_alarm.py |  |  |  |
| notification_user_states.archived_at | foms/api/production/alarms.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py |  |  |  |
| notification_user_states.ack_at | foms/api/production/alarms.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py |  |  |  |
| notification_user_states.created_at | foms/api/production/alarms.py, foms/services/notifications/production_change.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py |  |  |  |
| orders.id | foms/api/production/as_done.py, foms/api/production/defects.py, foms/api/production/inspect_photos.py, foms/api/production/orders.py, foms/api/production/part_history.py, foms/api/production/part_marks_read.py, foms/api/production/part_sheet.py, foms/api/remake.py, foms/api/shipment/packing.py, foms/services/notifications/production_change.py, foms/services/orders/remake_service.py, foms/services/production/auto_advance.py, foms/services/production/auto_advance_early.py, foms/services/production/complete_order.py, foms/services/production/date_complete.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py, foms/services/production/factory_complete.py, foms/services/production/floor_alarm_reads.py, foms/services/production/floor_alarm_timed.py, foms/services/production/inspect_photo_field.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py, foms/services/production/order_card_carry.py, foms/services/production/part_mark_bulk.py, foms/services/production/part_mark_write.py, foms/services/production/part_receivers.py, foms/services/production/remake_rows.py, foms/services/production/revisit_rows.py, foms/services/production/ship_dates.py, foms/services/production_change_alerts.py, foms/services/production_home_read_model.py, foms/services/production_read_model.py, foms/services/production_sheet_view.py, foms/services/shipment/remake_board.py, foms/web/production/home.py, foms/web/production/part_thumb.py |  |  |  |
| orders.deleted_at | foms/api/production/as_done.py, foms/api/production/orders.py, foms/api/remake.py, foms/services/production/auto_advance.py, foms/services/production/auto_advance_early.py, foms/services/production/complete_order.py, foms/services/production/date_complete.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py, foms/services/production/factory_complete.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py, foms/services/production_change_alerts.py |  |  |  |
| production_defects.id | foms/api/production/defects.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.order_id | foms/api/production/defects.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.reason | foms/api/production/defects.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.resolved_at | foms/api/production/defects.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| orders.status | foms/api/production/inspect_photos.py, foms/api/production/orders.py, foms/api/production/part_marks_read.py, foms/api/remake.py, foms/api/shipment/packing.py, foms/services/orders/remake_service.py, foms/services/production/as_nodate_rows.py, foms/services/production/auto_advance.py, foms/services/production/auto_advance_early.py, foms/services/production/complete_order.py, foms/services/production/date_complete.py, foms/services/production/defect_board_read.py, foms/services/production/factory_complete.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py, foms/services/production/revisit_rows.py, foms/services/production_change_alerts.py |  |  |  |
| orders.is_erp_order | foms/api/production/inspect_photos.py, foms/api/production/part_history.py, foms/api/production/part_marks_read.py, foms/api/production/part_sheet.py, foms/services/production/auto_advance.py, foms/services/production/auto_advance_early.py, foms/services/production/floor_alarm_timed.py, foms/services/production/inspect_photo_field.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py, foms/services/production_change_alerts.py, foms/services/production_read_model.py, foms/web/production/home.py, foms/web/production/part_thumb.py |  |  |  |
| orders.structured_data | foms/api/production/inspect_photos.py, foms/api/production/orders.py, foms/api/production/part_marks_read.py, foms/api/production/part_sheet.py, foms/api/remake.py, foms/api/shipment/packing.py, foms/services/notifications/production_change.py, foms/services/orders/remake_service.py, foms/services/production/as_nodate_rows.py, foms/services/production/auto_advance.py, foms/services/production/auto_advance_early.py, foms/services/production/complete_order.py, foms/services/production/date_complete.py, foms/services/production/defect_write.py, foms/services/production/factory_complete.py, foms/services/production/floor_alarm_timed.py, foms/services/production/inspect_photo_field.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py, foms/services/production/part_mark_bulk.py, foms/services/production/part_mark_write.py, foms/services/production/remake_rows.py, foms/services/production/revisit_rows.py, foms/services/production/ship_dates.py, foms/services/production_change_alerts.py, foms/services/production_read_model.py, foms/services/production_sheet_view.py, foms/services/shipment/packing_entry.py, foms/services/shipment/remake_board.py, foms/web/production/home.py, foms/web/production/part_thumb.py |  |  |  |
| security_logs.id | foms/api/production/lang.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py |  |  |  |
| security_logs.user_id | foms/api/production/lang.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py |  |  |  |
| security_logs.message | foms/api/production/lang.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py |  |  |  |
| security_logs.action | foms/api/production/lang.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py |  |  |  |
| security_logs.target_type | foms/api/production/lang.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py |  |  |  |
| security_logs.target_id | foms/api/production/lang.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py |  |  |  |
| security_logs.detail | foms/api/production/lang.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/part_mark_write.py |  |  |  |
| orders.created_at | foms/api/production/orders.py, foms/api/production/part_history.py, foms/services/notifications/production_change.py, foms/services/orders/remake_service.py, foms/services/production/floor_alarm_reads.py, foms/services/production/floor_alarm_timed.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py, foms/services/production_change_alerts.py, foms/services/production_home_read_model.py, foms/services/production_read_model.py |  |  |  |
| orders.erp_stage_code | foms/api/production/orders.py, foms/api/production/part_marks_read.py, foms/services/production/auto_advance.py, foms/services/production/auto_advance_early.py, foms/services/production/complete_order.py, foms/services/production/defect_board_read.py, foms/services/production/factory_complete.py, foms/services/production/floor_alarm_timed.py, foms/services/production/revisit_rows.py, foms/services/production/ship_dates.py, foms/services/production_change_alerts.py, foms/services/production_home_read_model.py, foms/services/production_read_model.py, foms/services/production_sheet_view.py |  |  |  |
| order_events.id | foms/api/production/orders.py, foms/api/production/part_history.py, foms/api/shipment/packing.py, foms/services/orders/remake_service.py, foms/services/production/auto_advance.py, foms/services/production/date_complete.py, foms/services/production/date_done_clear.py, foms/services/production/defect_write.py, foms/services/production/factory_complete.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py, foms/services/production/order_card_carry.py, foms/services/production/order_write_helpers.py, foms/services/production/part_mark_write.py, foms/services/production/part_steps_sync.py, foms/services/production/rework_sheets.py, foms/services/production/start_rollback.py, foms/services/production/start_run.py, foms/services/production/uncomplete_pick.py, foms/services/production_change_alerts.py |  |  |  |
| order_events.order_id | foms/api/production/orders.py, foms/api/production/part_history.py, foms/api/shipment/packing.py, foms/services/orders/remake_service.py, foms/services/production/auto_advance.py, foms/services/production/date_complete.py, foms/services/production/date_done_clear.py, foms/services/production/defect_write.py, foms/services/production/factory_complete.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py, foms/services/production/order_card_carry.py, foms/services/production/order_write_helpers.py, foms/services/production/part_mark_write.py, foms/services/production/part_steps_sync.py, foms/services/production/start_rollback.py, foms/services/production/start_run.py, foms/services/production_change_alerts.py |  |  |  |
| order_events.event_type | foms/api/production/orders.py, foms/api/production/part_history.py, foms/api/shipment/packing.py, foms/services/orders/remake_service.py, foms/services/production/auto_advance.py, foms/services/production/change_items.py, foms/services/production/date_complete.py, foms/services/production/date_done_clear.py, foms/services/production/defect_write.py, foms/services/production/factory_complete.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py, foms/services/production/order_write_helpers.py, foms/services/production/start_rollback.py, foms/services/production_change_alerts.py |  |  |  |
| order_events.payload | foms/api/production/orders.py, foms/api/production/part_history.py, foms/api/shipment/packing.py, foms/services/orders/remake_service.py, foms/services/production/auto_advance.py, foms/services/production/change_items.py, foms/services/production/date_complete.py, foms/services/production/date_done_clear.py, foms/services/production/defect_write.py, foms/services/production/factory_complete.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/order_write_helpers.py, foms/services/production/start_rollback.py, foms/services/production_change_alerts.py |  |  |  |
| order_events.created_by_user_id | foms/api/production/orders.py, foms/api/production/part_history.py, foms/api/shipment/packing.py, foms/services/orders/remake_service.py, foms/services/production/auto_advance.py, foms/services/production/change_items.py, foms/services/production/date_complete.py, foms/services/production/date_done_clear.py, foms/services/production/defect_write.py, foms/services/production/factory_complete.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_write.py, foms/services/production/order_write_helpers.py, foms/services/production_change_alerts.py |  |  |  |
| order_events.created_at | foms/api/production/orders.py, foms/api/production/part_history.py, foms/services/orders/remake_service.py, foms/services/production/inspect_photo_write.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py, foms/services/production/start_rollback.py, foms/services/production_change_alerts.py |  |  |  |
| order_mutation_receipts.id | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.read_receipt_id | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.actor_user_id | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.policy_id | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.idempotency_key | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.scope_hash | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.request_hash | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.response_status | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.response_body | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.resulting_versions | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.read_expires_at | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.expires_at | foms/api/production/orders.py |  |  |  |
| order_mutation_receipts.created_at | foms/api/production/orders.py |  |  |  |
| production_runs.id | foms/api/production/orders.py, foms/services/production/floor_alarm_timed.py, foms/services/production/order_write_helpers.py, foms/services/production/part_mark_write.py, foms/services/production/part_marks_query.py, foms/services/production/start_run.py, foms/services/production_read_model.py, foms/services/production_sheet_view.py |  |  |  |
| production_runs.order_id | foms/api/production/orders.py, foms/services/production/floor_alarm_timed.py, foms/services/production/order_write_helpers.py, foms/services/production/part_mark_write.py, foms/services/production/part_marks_query.py, foms/services/production/start_run.py, foms/services/production_read_model.py, foms/services/production_sheet_view.py |  |  |  |
| production_runs.status | foms/api/production/orders.py, foms/services/production/order_write_helpers.py, foms/services/production/part_mark_write.py |  |  |  |
| production_runs.defects | foms/api/production/orders.py |  | foms/areas/production_steps/service/defect.py (defects) |  |
| production_runs.is_current | foms/api/production/orders.py, foms/services/production/floor_alarm_timed.py, foms/services/production/order_write_helpers.py, foms/services/production/part_marks_query.py, foms/services/production/start_run.py, foms/services/production_read_model.py, foms/services/production_sheet_view.py |  |  |  |
| production_runs.created_at | foms/api/production/orders.py, foms/services/production/floor_alarm_timed.py, foms/services/production_read_model.py |  |  |  |
| users.id | foms/api/production/orders.py, foms/api/production/part_history.py, foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm_reads.py, foms/services/production/order_card_carry.py, foms/services/production/part_mark_write.py, foms/services/production/part_receivers.py, foms/services/production_home_changes.py |  |  |  |
| users.name | foms/api/production/orders.py, foms/api/production/part_history.py, foms/services/production/order_card_carry.py, foms/services/production_home_changes.py |  |  |  |
| users.created_at | foms/api/production/orders.py, foms/api/production/part_history.py, foms/services/production/floor_alarm_reads.py |  |  |  |
| users.username | foms/api/production/part_history.py, foms/services/production/order_card_carry.py, foms/services/production/part_receivers.py |  |  |  |
| orders.is_regional | foms/api/production/part_marks_read.py, foms/services/production/auto_advance.py, foms/services/production/ship_dates.py |  |  |  |
| orders.shipping_scheduled_date | foms/api/production/part_marks_read.py, foms/services/production/auto_advance.py, foms/services/production/ship_dates.py, foms/services/production_home_read_model.py |  |  |  |
| orders.mutation_version | foms/api/production/part_marks_read.py, foms/api/remake.py |  |  |  |
| production_part_marks.id | foms/api/production/part_marks_read.py, foms/services/production/order_card_carry.py, foms/services/production/part_mark_bulk.py, foms/services/production/part_mark_write.py, foms/services/production/part_marks_query.py, foms/services/production/part_receivers.py, foms/services/production/part_steps_sync.py, foms/services/production/rework_sheets.py, foms/services/production/uncomplete_pick.py |  |  |  |
| production_part_marks.order_id | foms/api/production/part_marks_read.py, foms/services/production/order_card_carry.py, foms/services/production/part_board_ctx.py, foms/services/production/part_mark_bulk.py, foms/services/production/part_mark_write.py, foms/services/production/part_marks_query.py, foms/services/production/part_receivers.py, foms/services/production/part_screen.py, foms/services/production/part_steps_sync.py |  |  |  |
| production_part_marks.drawing_key | foms/api/production/part_marks_read.py, foms/services/production/order_card_carry.py, foms/services/production/part_board_ctx.py, foms/services/production/part_mark_bulk.py, foms/services/production/part_mark_write.py, foms/services/production/part_receivers.py, foms/services/production/part_screen.py |  |  |  |
| production_part_marks.part | foms/api/production/part_marks_read.py, foms/services/production/order_card_carry.py, foms/services/production/part_board_ctx.py, foms/services/production/part_mark_bulk.py, foms/services/production/part_mark_write.py, foms/services/production/part_marks_query.py, foms/services/production/part_receivers.py, foms/services/production/part_screen.py, foms/services/production/rework_sheets.py, foms/services/production/step_expand.py, foms/services/production/uncomplete_pick.py |  |  |  |
| production_part_marks.updated_at | foms/api/production/part_marks_read.py, foms/services/production/order_card_carry.py, foms/services/production/part_board_ctx.py |  |  |  |
| orders.customer_name | foms/api/production/part_sheet.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py, foms/services/production/inspect_photo_field.py, foms/services/production/materials_stats.py, foms/services/production/remake_rows.py, foms/services/production/revisit_rows.py, foms/services/production_read_model.py, foms/services/shipment/remake_board.py |  |  |  |
| orders.erp_construction_date | foms/api/production/part_sheet.py, foms/services/production/auto_advance.py, foms/services/production/auto_advance_early.py, foms/services/production/ship_dates.py, foms/services/production_home_read_model.py, foms/services/production_read_model.py, foms/web/production/home.py |  |  |  |
| order_attachments.id | foms/api/remake.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py, foms/services/production/remake_rows.py |  |  |  |
| order_attachments.order_id | foms/api/remake.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py, foms/services/production/remake_rows.py |  |  |  |
| order_attachments.category | foms/api/remake.py, foms/services/production/defect_write.py |  |  |  |
| order_attachments.deleted_at | foms/api/remake.py, foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| notifications.order_id | foms/services/notifications/production_change.py, foms/services/notifications/production_defect_notice.py, foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm.py, foms/services/production/floor_alarm_reads.py, foms/services/production/floor_alarm_timed.py |  |  |  |
| notifications.target_type | foms/services/notifications/production_change.py, foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm.py |  |  |  |
| notifications.target_team | foms/services/notifications/production_change.py, foms/services/notifications/remake_notice.py |  |  |  |
| notifications.target_manager_name | foms/services/notifications/production_change.py, foms/services/notifications/production_defect_notice.py |  |  |  |
| notifications.target_role | foms/services/notifications/production_change.py, foms/services/notifications/remake_notice.py |  |  |  |
| notifications.title | foms/services/notifications/production_change.py, foms/services/notifications/production_defect_notice.py, foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm.py |  |  |  |
| notifications.message | foms/services/notifications/production_change.py, foms/services/notifications/production_defect_notice.py, foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm.py |  |  |  |
| notifications.facts | foms/services/notifications/production_change.py |  |  |  |
| notifications.created_by_user_id | foms/services/notifications/production_change.py, foms/services/notifications/production_defect_notice.py, foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm.py |  |  |  |
| notifications.created_by_name | foms/services/notifications/production_change.py, foms/services/notifications/production_defect_notice.py, foms/services/production/floor_alarm.py |  |  |  |
| notices.id | foms/services/notifications/production_defect_notice.py |  |  |  |
| notices.title | foms/services/notifications/production_defect_notice.py |  |  |  |
| notices.created_by_user_id | foms/services/notifications/production_defect_notice.py |  |  |  |
| notices.created_by_name | foms/services/notifications/production_defect_notice.py |  |  |  |
| notifications.target_user_id | foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm.py |  |  |  |
| notifications.is_read | foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm.py |  |  |  |
| users.production_lead | foms/services/notifications/remake_notice.py, foms/services/production/floor_alarm_reads.py |  |  |  |
| orders.remake_status | foms/services/orders/remake_service.py, foms/services/production/remake_rows.py, foms/services/shipment/remake_board.py |  |  |  |
| order_construction_attempts.id | foms/services/orders/remake_service.py |  |  |  |
| order_construction_attempts.order_id | foms/services/orders/remake_service.py |  |  |  |
| order_construction_attempts.status | foms/services/orders/remake_service.py |  |  |  |
| order_construction_attempts.fail_reason | foms/services/orders/remake_service.py |  |  |  |
| order_construction_attempts.fail_detail | foms/services/orders/remake_service.py |  |  |  |
| order_construction_attempts.evidence | foms/services/orders/remake_service.py |  |  |  |
| order_construction_attempts.is_current | foms/services/orders/remake_service.py |  |  |  |
| order_construction_attempts.created_at | foms/services/orders/remake_service.py |  | foms/areas/remake/service/remake_service.py (created_at) |  |
| orders.notes | foms/services/production/auto_advance.py, foms/services/production_sheet_view.py, foms/web/production/home.py |  |  |  |
| order_attachments.storage_key | foms/services/production/defect_board_read.py, foms/services/production/remake_rows.py |  |  |  |
| production_defects.memo | foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.attachment_id | foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.factory | foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.customer_name | foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.product_label | foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.reported_by_name | foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.reported_by_label | foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.reported_at | foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| production_defects.resolved_by_name | foms/services/production/defect_board_read.py, foms/services/production/defect_write.py |  |  |  |
| order_attachments.file_type | foms/services/production/defect_write.py |  |  |  |
| order_attachments.user_id | foms/services/production/defect_write.py |  |  |  |
| production_defects.event_id | foms/services/production/defect_write.py |  |  |  |
| production_defects.request_key | foms/services/production/defect_write.py |  |  |  |
| production_defects.reported_by_user_id | foms/services/production/defect_write.py |  |  |  |
| production_defects.resolved_by_user_id | foms/services/production/defect_write.py |  |  |  |
| notification_events.id | foms/services/production/floor_alarm.py |  |  |  |
| notification_events.notification_id | foms/services/production/floor_alarm.py |  |  |  |
| notification_events.user_state_id | foms/services/production/floor_alarm.py |  |  |  |
| notification_events.actor_user_id | foms/services/production/floor_alarm.py |  |  |  |
| notification_events.recipient_user_id | foms/services/production/floor_alarm.py |  |  |  |
| notification_events.event_type | foms/services/production/floor_alarm.py |  |  |  |
| notification_events.metadata_json | foms/services/production/floor_alarm.py |  |  |  |
| notification_events.created_at | foms/services/production/floor_alarm.py |  |  |  |
| notification_user_states.recipient_source | foms/services/production/floor_alarm.py |  |  |  |
| orders.partner_org_id | foms/services/production/floor_alarm_reads.py, foms/services/production/part_receivers.py, foms/services/production/ship_dates.py |  |  |  |
| users.is_active | foms/services/production/floor_alarm_reads.py, foms/services/production/part_receivers.py |  |  |  |
| users.partner_org_id | foms/services/production/floor_alarm_reads.py, foms/services/production/part_receivers.py |  |  |  |
| orders.product | foms/services/production/inspect_photo_field.py, foms/services/production/remake_rows.py, foms/services/production/revisit_rows.py |  |  |  |
| orders.options | foms/services/production/inspect_photo_field.py, foms/services/production/revisit_rows.py |  |  |  |
| orders.scheduled_date | foms/services/production/inspect_photo_field.py |  |  |  |
| production_inspect_photos.id | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_inspect_photos.order_id | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_inspect_photos.drawing_ident | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_inspect_photos.drawing_key | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_inspect_photos.factory | foms/services/production/inspect_photo_write.py |  |  |  |
| production_inspect_photos.storage_key | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_inspect_photos.filename | foms/services/production/inspect_photo_write.py |  |  |  |
| production_inspect_photos.file_size | foms/services/production/inspect_photo_write.py |  |  |  |
| production_inspect_photos.created_by_user_id | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_inspect_photos.upload_token | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_inspect_photos.created_by_name | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_inspect_photos.created_at | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_inspect_photos.deleted_by_user_id | foms/services/production/inspect_photo_write.py |  | foms/areas/production_marks/service/inspect_photo_write.py (deleted_by_user_id) |  |
| production_inspect_photos.deleted_by_name | foms/services/production/inspect_photo_write.py |  | foms/areas/production_marks/service/inspect_photo_write.py (deleted_by_name) |  |
| production_inspect_photos.deleted_at | foms/services/production/inspect_photo_write.py, foms/services/production/inspect_photos.py |  |  |  |
| production_materials.id | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_materials.name | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_materials.category | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_materials.unit | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_materials.models | foms/services/production/materials.py |  |  |  |
| production_materials.pinned | foms/services/production/materials.py, foms/services/production/materials_stats.py |  |  |  |
| production_materials.active | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_materials.sort_order | foms/services/production/materials.py, foms/services/production/materials_stats.py |  |  |  |
| production_materials.updated_by_user_id | foms/services/production/materials.py, foms/services/production/materials_write.py |  |  |  |
| production_materials.updated_by_name | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_materials.updated_at | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_none.order_id | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_none.drawing_ident | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.id | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.order_id | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.drawing_ident | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.material_id | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.material_name | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.category | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.unit | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.qty | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.updated_by_user_id | foms/services/production/materials.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.updated_by_name | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.updated_at | foms/services/production/materials.py, foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_materials.created_at | foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_none.factory | foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.model_no | foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.factory | foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.created_by_name | foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_uses.created_at | foms/services/production/materials_stats.py, foms/services/production/materials_write.py |  |  |  |
| production_material_none.drawing_key | foms/services/production/materials_write.py |  |  |  |
| production_material_none.by_user_id | foms/services/production/materials_write.py |  |  |  |
| production_material_none.by_name | foms/services/production/materials_write.py |  |  |  |
| production_material_none.at | foms/services/production/materials_write.py |  |  |  |
| production_material_uses.drawing_key | foms/services/production/materials_write.py |  |  |  |
| production_material_uses.created_by_user_id | foms/services/production/materials_write.py |  |  |  |
| production_part_marks.sheet_id | foms/services/production/order_card_carry.py, foms/services/production/part_board_ctx.py, foms/services/production/part_mark_write.py |  |  |  |
| production_part_marks.state | foms/services/production/order_card_carry.py, foms/services/production/part_board_ctx.py, foms/services/production/part_mark_write.py, foms/services/production/part_marks_query.py, foms/services/production/rework_sheets.py, foms/services/production/step_expand.py, foms/services/production/uncomplete_pick.py |  |  |  |
| production_part_marks.picked_by_name | foms/services/production/order_card_carry.py |  |  |  |
| production_part_marks.done_by_name | foms/services/production/order_card_carry.py, foms/services/production/rework_sheets.py, foms/services/production/step_expand.py, foms/services/production/uncomplete_pick.py |  |  |  |
| production_part_marks.done_at | foms/services/production/order_card_carry.py, foms/services/production/rework_sheets.py, foms/services/production/step_expand.py, foms/services/production/uncomplete_pick.py |  |  |  |
| production_part_marks.updated_by_user_id | foms/services/production/order_card_carry.py |  |  |  |
| production_part_marks.holders | foms/services/production/order_card_carry.py |  |  |  |
| order_schedule_dates.id | foms/services/production/revisit_rows.py, foms/services/production/ship_dates.py |  |  |  |
| order_schedule_dates.kind | foms/services/production/revisit_rows.py, foms/services/production/ship_dates.py |  |  |  |
| order_schedule_dates.date | foms/services/production/revisit_rows.py, foms/services/production/ship_dates.py |  |  |  |
| production_part_marks.done_by_user_id | foms/services/production/rework_sheets.py, foms/services/production/step_expand.py |  |  |  |
| system_settings.setting_key | foms/services/production/separate_rows.py |  |  |  |
| system_settings.setting_value | foms/services/production/separate_rows.py |  |  |  |
| order_schedule_dates.order_id | foms/services/production/ship_dates.py |  |  |  |
| orders.erp_stage_updated_at | foms/services/production_change_alerts.py |  |  |  |
| users.team | foms/services/production_home_changes.py |  |  |  |
| orders.phone | foms/services/production_read_model.py |  |  |  |
| orders.address | foms/services/production_read_model.py |  |  |  |
| orders.erp_measurement_date | foms/services/production_read_model.py |  |  |  |
| production_runs.started_at | foms/services/production_read_model.py |  |  |  |
