# 기능 목록: 도면

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (68)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /erp/drawing-workbench | foms/web/drawing/workbench.py:1035 | 표 order_attachments, order_construction_attempts, order_freelancer_links, order_schedule_dates, orders, production_part_marks, system_settings, users | foms/areas/drawing_workbench/routes/list_page.py (erp_drawing_workbench_dashboard) | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| GET /erp/drawing-workbench/<int:order_id> | foms/web/drawing/workbench.py:1767 | 표 order_assignments, order_attachments, order_events, order_freelancer_links, order_share_tokens, orders, production_part_marks, system_settings, users | foms/areas/drawing_detail/routes/detail_page.py (erp_drawing_workbench_detail) | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| GET /erp/drawing-workbench/<int:order_id>/wizard | foms/web/drawing/wizard.py:60 | 표 orders | foms/areas/drawing_wizard/routes/page.py (erp_drawing_workbench_wizard) |  |
| GET /erp/drawing-workbench/tablet-sheet/<int:order_id> | foms/web/drawing/tablet_sheet.py:170 | 저장 · 표 orders, partner_orgs, system_settings | foms/areas/drawing_workbench/routes/tablet_sheet.py (erp_drawing_workbench_tablet_sheet) | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| GET /erp/drawing-workbench/agent-note | foms/web/drawing/agent_note.py:54 | 표 system_settings | foms/areas/drawing_agent/routes/note_page.py (erp_drawing_agent_note) | 답 drawing_agent_api, 답 drawing_agent_closed |
| POST /api/orders/<int:order_id>/transfer-drawing | foms/api/drawing/erp_orders_drawing.py:704 | 대기열 as_drawing_push, auto_bundle_send, list_thumb_generation, part_thumb_generation, push_for_notification, side_effect · 바깥 channel_client.py, storage.py · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_attachments, order_events, order_freelancer_links, order_item_options, order_mutation_read_resources, order_mutation_receipts, orders, partner_price_lists, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_handoff/routes/transfer.py (api_order_transfer_drawing) |  |
| POST /api/orders/<int:order_id>/cancel-transfer | foms/api/drawing/erp_orders_drawing.py:792 | 대기열 push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_attachments, order_events, order_freelancer_links, orders, production_inspect_photos, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_handoff/routes/cancel_transfer.py (api_order_cancel_transfer) |  |
| POST /api/orders/<int:order_id>/drawing-gateway-upload | foms/api/drawing/erp_orders_drawing.py:1109 | 바깥 storage.py · 저장 · 표 orders, security_logs, users | foms/areas/drawing_handoff/routes/transfer.py (api_drawing_gateway_upload) |  |
| POST /api/orders/<int:order_id>/drawing-gateway/complete | foms/api/drawing/erp_orders_drawing.py:1154 | 바깥 storage.py · 저장 · 표 orders, security_logs, users | foms/areas/drawing_handoff/routes/transfer.py (api_drawing_gateway_complete) |  |
| GET /api/orders/<int:order_id>/drawing/fix/progress | foms/api/drawing/erp_orders_drawing_fix_read.py:129 | 표 orders, production_part_marks | foms/areas/drawing_fix/routes/read.py (api_drawing_fix_progress) | 답 drawing_fix_api, 답 drawing_fix_closed |
| POST /api/orders/<int:order_id>/request-revision | foms/api/drawing/erp_orders_revision.py:74 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_confirm/routes/revision.py (api_order_request_revision) | 누르기 drawing_workbench_hand |
| POST /api/orders/<int:order_id>/request-revision/edit | foms/api/drawing/erp_orders_revision.py:267 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/drawing_confirm/routes/revision.py (api_order_edit_revision_request) |  |
| POST /api/orders/<int:order_id>/cancel-revision-request | foms/api/drawing/erp_orders_revision.py:380 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/drawing_confirm/routes/revision.py (api_order_cancel_revision_request) |  |
| POST /api/orders/<int:order_id>/request-revision-check | foms/api/drawing/erp_orders_revision.py:531 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/drawing_handoff/routes/revision_check.py (api_order_request_revision_check) |  |
| POST /api/orders/<int:order_id>/drawing/ack-order-change | foms/api/drawing/erp_orders_revision.py:631 | 저장 · 표 order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/drawing_handoff/routes/revision_check.py (api_ack_drawing_order_change) |  |
| POST /api/orders/batch-assign-draftsman | foms/api/drawing/erp_orders_draftsman.py:109 | 저장 · 표 order_events, orders, security_logs, users | foms/areas/drawing_handoff/routes/draftsman.py (api_orders_batch_assign_draftsman) | 누르기 drawing_workbench_list |
| POST /api/orders/<int:order_id>/assign-draftsman | foms/api/drawing/erp_orders_draftsman.py:224 | 저장 · 표 order_events, orders, security_logs, users | foms/areas/drawing_handoff/routes/draftsman.py (api_order_assign_draftsman) | 누르기 drawing_workbench_board, 누르기 drawing_workbench_list |
| POST /api/orders/<int:order_id>/confirm-drawing-receipt | foms/api/drawing/erp_orders_draftsman.py:360 | 대기열 push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_assignments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/drawing_confirm/routes/receipt.py (api_order_confirm_drawing_receipt) | 누르기 drawing_workbench_hand |
| POST /api/orders/<int:order_id>/items/<uid>/cancel | foms/api/drawing/erp_orders_item_cancel.py:91 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_confirm/routes/item_cancel.py (api_order_item_cancel_after_confirm) |  |
| POST /api/orders/<int:order_id>/drawing/files/remove | foms/api/drawing/erp_orders_drawing_remove.py:78 | 대기열 push_for_notification, side_effect · 바깥 channel_client.py · 실시간 · 저장 · 표 domain_side_effect_outbox, drawing_wizard_pending, notification_events, notification_user_states, notifications, order_assignments, order_attachments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/drawing_confirm/routes/remove.py (api_drawing_remove_one) |  |
| POST /api/orders/<int:order_id>/drawing/sheet-factory | foms/api/drawing/erp_orders_sheet_factory.py:179 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_fix/routes/sheet_factory.py (api_order_sheet_factory) | 답 drawing_fix_api, 답 drawing_fix_closed |
| POST /api/orders/<int:order_id>/drawing/fix/start | foms/api/drawing/erp_orders_drawing_fix.py:185 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_fix/routes/fix.py (api_drawing_fix_start) | 답 drawing_fix_api, 답 drawing_fix_closed |
| POST /api/orders/<int:order_id>/drawing/fix/stop | foms/api/drawing/erp_orders_drawing_fix.py:191 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_fix/routes/fix.py (api_drawing_fix_stop) | 답 drawing_fix_api, 답 drawing_fix_closed |
| POST /api/orders/<int:order_id>/drawing/fix/requests/<rid>/reject | foms/api/drawing/erp_orders_drawing_fix.py:340 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_fix/routes/fix.py (api_drawing_fix_request_reject) | 답 drawing_fix_api, 답 drawing_fix_closed |
| POST /api/orders/<int:order_id>/drawing/fix/requests/<rid>/check | foms/api/drawing/erp_orders_drawing_fix.py:346 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_fix/routes/fix.py (api_drawing_fix_request_check) | 답 drawing_fix_api, 답 drawing_fix_closed |
| GET /api/orders/<int:order_id>/drawing/as | foms/api/drawing/as_drawing.py:216 | 표 order_assignments, orders | foms/areas/drawing_as/routes/drawing.py (api_as_drawing_get) | 답 drawing_as_api, 답 drawing_as_closed |
| POST /api/orders/<int:order_id>/drawing/as/start | foms/api/drawing/as_drawing.py:255 | 대기열 as_drawing_push, push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_attachments, order_events, order_field_changes, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/drawing_as/routes/drawing.py (api_as_drawing_start) | 답 drawing_as_api |
| POST /api/orders/<int:order_id>/drawing/as/request | foms/api/drawing/as_drawing.py:319 | 대기열 as_drawing_push, push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/drawing_as/routes/drawing.py (api_as_drawing_request) | 답 drawing_as_api |
| POST /api/orders/<int:order_id>/drawing/as/transfer | foms/api/drawing/as_drawing.py:398 | 대기열 as_drawing_push, push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/drawing_as/routes/drawing.py (api_as_drawing_transfer) | 답 drawing_as_api, 답 drawing_as_closed |
| POST /api/orders/<int:order_id>/drawing/as/confirm | foms/api/drawing/as_drawing.py:415 | 대기열 as_drawing_push, push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/drawing_as/routes/drawing.py (api_as_drawing_confirm) | 답 drawing_as_api, 답 drawing_as_closed |
| POST /api/orders/<int:order_id>/drawing/as/request-revision | foms/api/drawing/as_drawing.py:440 | 대기열 as_drawing_push, push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/drawing_as/routes/drawing.py (api_as_drawing_request_revision) | 답 drawing_as_api, 답 drawing_as_closed |
| POST /api/orders/<int:order_id>/drawing/as/cancel | foms/api/drawing/as_drawing.py:467 | 대기열 as_drawing_push, push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_mutation_read_resources, order_mutation_receipts, orders, security_logs | foms/areas/drawing_as/routes/drawing.py (api_as_drawing_cancel) | 답 drawing_as_api, 답 drawing_as_closed |
| POST /api/orders/<int:order_id>/drawing/as/files | foms/api/drawing/as_drawing_files.py:99 | 대기열 as_drawing_push, push_for_notification · 바깥 storage.py · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_attachments, order_mutation_read_resources, order_mutation_receipts, orders, production_inspect_photos, security_logs | foms/areas/drawing_as/routes/drawing_files.py (api_as_drawing_files_add) | 답 drawing_as_api, 답 drawing_as_closed |
| DELETE /api/orders/<int:order_id>/drawing/as/files/<file_id> | foms/api/drawing/as_drawing_files.py:141 | 대기열 as_drawing_push, push_for_notification · 바깥 storage.py · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_attachments, order_mutation_read_resources, order_mutation_receipts, orders, production_inspect_photos, security_logs | foms/areas/drawing_as/routes/drawing_files.py (api_as_drawing_file_remove) | 답 drawing_as_api, 답 drawing_as_closed |
| GET /api/orders/<int:order_id>/drawing-wizard | foms/api/drawing/wizard.py:810 | 저장 · 표 order_attachments, orders, partner_orgs, system_settings, users | foms/areas/drawing_wizard/routes/state.py (api_get_drawing_wizard) |  |
| PUT /api/orders/<int:order_id>/drawing-wizard | foms/api/drawing/wizard.py:920 | 저장 · 표 order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/drawing_wizard/routes/state.py (api_put_drawing_wizard) |  |
| POST /api/orders/<int:order_id>/drawing-wizard/asset | foms/api/drawing/wizard.py:1089 | 바깥 storage.py · 저장 · 표 orders, security_logs, users | foms/areas/drawing_wizard/routes/assets.py (api_post_drawing_wizard_asset) |  |
| POST /api/orders/<int:order_id>/drawing-wizard/import-attachment | foms/api/drawing/wizard.py:1157 | 바깥 storage.py · 표 order_attachments, orders, users | foms/areas/drawing_wizard/routes/assets.py (api_post_drawing_wizard_import_attachment) |  |
| POST /api/orders/<int:order_id>/drawing-wizard/sheet-png | foms/api/drawing/wizard.py:1223 | 바깥 storage.py · 저장 · 표 order_attachments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_inspect_photos, security_logs, users | foms/areas/drawing_wizard/routes/assets.py (api_post_drawing_wizard_sheet_png) |  |
| GET /api/orders/<int:order_id>/drawing-wizard/pending | foms/api/drawing/wizard.py:1511 | 표 orders | foms/areas/drawing_wizard/routes/pending.py (api_get_drawing_wizard_pending) |  |
| DELETE /api/orders/<int:order_id>/drawing-wizard/pending/<sheet_id> | foms/api/drawing/wizard.py:1623 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, drawing_wizard_pending, order_attachments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/drawing_wizard/routes/pending.py (api_delete_drawing_wizard_pending) |  |
| POST /api/orders/<int:order_id>/drawing-wizard/transfer-pending | foms/api/drawing/wizard.py:1735 | 대기열 as_drawing_push, auto_bundle_send, list_thumb_generation, part_thumb_generation, push_for_notification, side_effect · 바깥 channel_client.py, storage.py · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_attachments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_wizard/routes/pending.py (api_post_drawing_wizard_transfer_pending) |  |
| GET /api/orders/<int:order_id>/drawing-wizard/versions | foms/api/drawing/wizard.py:1819 | 표 orders | foms/areas/drawing_wizard/routes/pending.py (api_get_drawing_wizard_versions) |  |
| GET /api/orders/<int:order_id>/drawing-wizard/version-content | foms/api/drawing/wizard.py:1835 | 바깥 storage.py · 표 orders | foms/areas/drawing_wizard/routes/pending.py (api_get_drawing_wizard_version_content) |  |
| GET /api/orders/<int:order_id>/drawing-wizard/asset-raw | foms/api/drawing/wizard.py:1867 | 바깥 storage.py · 표 orders | foms/areas/drawing_wizard/routes/assets.py (api_get_drawing_wizard_asset_raw) |  |
| GET /api/orders/drawing-wizard/presets | foms/api/drawing/wizard.py:1916 |  | foms/areas/drawing_wizard/routes/presets.py (api_get_drawing_wizard_presets) |  |
| POST /api/orders/drawing-wizard/presets | foms/api/drawing/wizard.py:1935 | 저장 · 표 order_assignments, security_logs, system_setting_receipts, users | foms/areas/drawing_wizard/routes/presets.py (api_post_drawing_wizard_presets) |  |
| GET /api/orders/drawing-wizard/bom-rules | foms/api/drawing/wizard.py:1994 | 표 order_assignments, security_logs, users | foms/areas/drawing_wizard/routes/presets.py (api_get_drawing_wizard_bom_rules) |  |
| POST /api/orders/drawing-wizard/bom-rules | foms/api/drawing/wizard.py:2013 | 저장 · 표 order_assignments, security_logs, users | foms/areas/drawing_wizard/routes/presets.py (api_post_drawing_wizard_bom_rules) |  |
| POST /api/orders/<int:order_id>/drawing-wizard/part-memory | foms/api/drawing/wizard.py:2083 | 저장 · 표 drawing_part_memory, orders, users | foms/areas/drawing_wizard/routes/presets.py (api_post_drawing_wizard_part_memory) |  |
| POST /api/orders/<int:order_id>/drawing-wizard/part-memory/match | foms/api/drawing/wizard.py:2112 | 표 drawing_part_memory, orders, users | foms/areas/drawing_wizard/routes/presets.py (api_post_drawing_wizard_part_memory_match) |  |
| POST /api/orders/<int:order_id>/production/drawing-request | foms/api/production/drawing_request.py:255 | 대기열 push_for_notification · 바깥 storage.py · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_attachments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_drawing_notes, production_part_marks, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/production/drawing-request/photo | foms/api/production/drawing_request.py:301 | 바깥 storage.py · 저장 · 표 orders, security_logs, system_settings |  |  |
| GET /api/orders/<int:order_id>/quest | foms/api/quest.py:80 | 표 orders |  |  |
| POST /api/orders/<int:order_id>/quest | foms/api/quest.py:141 | 저장 · 표 orders, security_logs, users |  |  |
| POST /api/orders/<int:order_id>/quest/approve | foms/api/quest.py:553 | 대기열 push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_assignments, order_construction_attempts, order_events, order_field_changes, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| PUT /api/orders/<int:order_id>/quest/status | foms/api/quest.py:908 | 저장 · 표 orders, security_logs, users |  |  |
| GET /api/production/drawing-notes | foms/api/production/drawing_notes.py:161 | 표 orders, production_drawing_notes |  |  |
| PUT /api/production/drawing-notes | foms/api/production/drawing_notes.py:184 | 대기열 side_effect · 바깥 storage.py · 저장 · 표 domain_side_effect_outbox, order_attachments, order_events, orders, production_drawing_notes, security_logs |  |  |
| DELETE /api/production/drawing-notes | foms/api/production/drawing_notes.py:198 | 대기열 side_effect · 바깥 storage.py · 저장 · 표 domain_side_effect_outbox, order_attachments, order_events, orders, production_drawing_notes, security_logs |  |  |
| POST /api/production/pen-log | foms/api/production/pen_log.py:110 |  |  |  |
| GET /api/production/pen-rec/state | foms/api/production/pen_rec.py:148 |  |  |  |
| POST /api/production/pen-rec | foms/api/production/pen_rec.py:158 | 바깥 storage.py |  |  |
| GET /api/orders/<int:order_id>/final-pen | foms/api/drawing/final_pen.py:121 | 바깥 storage.py · 표 orders | foms/areas/drawing_pen/routes/final_pen.py (api_order_final_pen_get) | 답 drawing_pen_api, 답 drawing_pen_closed |
| PUT /api/orders/<int:order_id>/final-pen | foms/api/drawing/final_pen.py:144 | 대기열 auto_bundle_send, list_thumb_generation, part_thumb_generation, push_for_notification, side_effect · 바깥 channel_client.py, storage.py · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_attachments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/drawing_pen/routes/final_pen.py (api_order_final_pen_put) | 답 drawing_pen_api, 답 drawing_pen_closed |
| GET /erp/api/drawing-workbench/request-drawer | foms/api/drawing/request_drawer.py:46 | 표 notification_user_states, notifications, orders, users | foms/areas/drawing_workbench/routes/request_drawer.py (api_request_drawer) | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| POST /erp/api/drawing-workbench/request-drawer/dismiss | foms/api/drawing/request_drawer.py:57 | 저장 · 표 notification_events, notification_user_states, notifications, orders, security_logs, users | foms/areas/drawing_workbench/routes/request_drawer.py (api_request_drawer_dismiss) | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| GET /erp/api/drawing-workbench/as-search | foms/api/drawing/as_search.py:18 | 표 order_freelancer_links, orders, system_settings | foms/areas/drawing_workbench/routes/as_search.py (api_as_search) | 답 drawing_workbench_api, 답 drawing_workbench_closed |

## 뒤에서 도는 일 (9)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/notifications/drawing_deadline_push.py, foms/services/notifications/drawing_factory_request_push.py, foms/services/notifications/open_path.py, foms/services/orders/drawing_confirm_partial.py, foms/services/orders/drawing_customer_send.py, foms/services/orders/drawing_key_safety.py, foms/services/orders/drawing_wizard_pending.py |  |  |
| drawing_agent_note.main | tools/cron/drawing_agent_note.py:74 | 닿는 파일 foms/services/drawing_wizard_part_memory.py |  |  |
| auto_advance_production.main | tools/cron/auto_advance_production.py:157 | 닿는 파일 foms/services/drawing_confirm_cleanup.py, foms/services/orders/confirm_drawing_gate.py, foms/services/orders/drawing_confirm_partial.py, foms/services/orders/drawing_factory.py, foms/services/orders/drawing_fix.py, foms/services/orders/drawing_fix_marks.py, foms/services/orders/drawing_fix_requests.py, foms/services/orders/drawing_gate_followups.py, foms/services/orders/drawing_transfer.py, foms/services/orders/final_drawing_gate.py, foms/services/orders/item_no_drawing.py, foms/services/orders/stage_override_drawing.py |  |  |
| tasks.convert_heic_attachment | foms/services/jobs/tasks.py:184 | 닿는 파일 foms/services/orders/drawing_key_safety.py |  |  |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/notifications/drawing_deadline_push.py, foms/services/notifications/drawing_factory_request_push.py, foms/services/notifications/open_path.py, foms/services/orders/drawing_confirm_partial.py |  |  |
| tasks.run_naver_refresh_task | foms/services/jobs/tasks.py:524 | 닿는 파일 foms/services/orders/drawing_confirm_partial.py |  |  |
| tasks.run_naver_backfill_task | foms/services/jobs/tasks.py:566 | 닿는 파일 foms/services/orders/drawing_confirm_partial.py |  |  |
| tasks.run_naver_order_sync_task | foms/services/jobs/tasks.py:607 | 닿는 파일 foms/services/orders/drawing_confirm_partial.py |  |  |
| push_sender.send_push_for_notification | foms/services/notifications/push_sender.py:770 | 닿는 파일 foms/services/notifications/drawing_deadline_push.py, foms/services/notifications/drawing_factory_request_push.py, foms/services/notifications/open_path.py, foms/services/orders/drawing_confirm_partial.py |  |  |

## 빌려 쓰는 곳 (544)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/channel/channel_integration.py → drawing_confirm_cleanup.exclude_superseded_drawing_rows | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → as_drawing_views.ROOM_PUSH_HISTORY_KEY | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → as_drawing_views.room_push_round | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → as_drawing_views.room_push_text | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → my_drawings.my_item_refs | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing.SOURCE_AS_REQUEST | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing.STATUS_WAITING | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing.current_round | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing.is_as_drawing_stage | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing.open_as_cycle_id | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing.open_round | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing.round_no | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing.round_view | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing_notify.enqueue_as_drawing_push | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → as_drawing_notify.notify_as_drawing | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → drawing_confirm_partial.active_items | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → request_utils.get_search_query_arg | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_action_runners.py → erp_orders_draftsman.assign_draftsman_from_payload | foms/api/erp_action_runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_action_runners.py → quest.approve_quest_from_payload | foms/api/erp_action_runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_action_runners.py → quest_approve_authz.QUEST_APPROVE_ROLES | foms/api/erp_action_runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → drawing_order_change.apply_drawing_order_change_alert | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → drawing_order_change.finalize_drawing_order_change_alert | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → as_drawing_files.without_drafts | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → drawing_confirm_partial.preserve_item_cancel_state | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → drawing_factory.strip_client_factory_state | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → item_no_drawing.keep_item_no_drawing | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → open_order_lookup.created_event_payload | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → drawing_upload_guard.ACK_FIELD | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → drawing_upload_guard.drawing_final_ack_block | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → drawing_confirm_cleanup.exclude_superseded_drawing_rows | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → drawing_confirm_cleanup.is_superseded_drawing_row | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → drawing_confirm_cleanup.superseded_drawing_keys | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → drawing_upload_guard.ACK_FIELD | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → drawing_upload_guard.drawing_final_ack_block | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → as_drawing.drawing_starter_may_upload_as_photo | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → drawing_key_safety.RETAIN_DRAWING_HISTORY | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → drawing_key_safety.drawing_keys_in_use | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → drawing_key_safety.split_deletable_keys | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → drawing_notes_read.annotate_production_old | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/fragment.py → request_utils.get_preserved_filter_args | foms/api/fragment.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → open_path.mark_alert_entry | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → request_write_guard.require_same_origin_write | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/push.py → request_write_guard.require_same_origin_write | foms/api/notifications/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → open_for_customer.open_orders_for_customer_response | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → drawing_order_change.apply_drawing_order_change_alert | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → drawing_order_change.finalize_drawing_order_change_alert | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → drawing_fix_marks.release_on_stage_exit | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → drawing_fix_marks.release_on_stage_exit | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → drawing_fix_marks.release_on_stage_exit | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → drawing_gate_followups.invalidate_after_drawing_revision | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_statements_staff.py → drawing_confirm_partial.file_item_uids | foms/api/partner_statements_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/__init__.py → drawing_notes.production_drawing_notes_bp | foms/api/production/__init__.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/__init__.py → drawing_request.erp_orders_drawing_request_bp | foms/api/production/__init__.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/__init__.py → pen_log.production_pen_log_bp | foms/api/production/__init__.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/__init__.py → pen_rec.production_pen_rec_bp | foms/api/production/__init__.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/inspect_photos.py → drawing_factory.sheet_factory | foms/api/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → confirm_drawing_gate.confirm_exit_block | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → confirm_drawing_gate.production_block_reason | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → confirm_drawing_gate.revision_in_flight_block | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → drawing_factory.has_second_factory | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → drawing_fix.confirm_extras | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → final_drawing_gate.final_drawing_block | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_marks.py → drawing_factory.sheet_factory | foms/api/production/part_marks.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_sheet.py → drawing_fix.confirm_extras | foms/api/production/part_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/regional_share.py → erp_orders_drawing.log_access | foms/api/regional_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → drawing_fix_transfer.can_fix_production_drawing | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → drawing_confirm_cleanup.superseded_drawing_keys | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → drawing_customer_send.resolve_send_phone | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → drawing_customer_send.send_event_tags | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → drawing_customer_send.share_doc_label | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → drawing_customer_send.share_round_label | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → drawing_transfer._is_drawing_key | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → drawing_customer_send.resolve_send_phone | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/api.py → request_utils.get_search_query_arg | foms/areas/completion/routes/api.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/page.py → request_utils.get_search_query_arg | foms/areas/completion/routes/page.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → drawing_confirm_partial.active_items | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → drawing_workbench_read_model.CONFIRM_STAGE_CODES | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → drawing_workbench_read_model.DRAWING_STAGE_CODES | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → drawing_workbench_read_model.PRODUCTION_TAB_STAGE_CODES | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/board.py → as_drawings.as_drawings | foms/areas/my_tasks/service/board.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/confirms.py → drawing_files.drawing_files | foms/areas/my_tasks/service/confirms.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/confirms.py → receipt_authz.can_confirm_drawing_receipt | foms/areas/my_tasks/service/confirms.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/confirms.py → sales_side_rights.is_sales_side | foms/areas/my_tasks/service/confirms.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/confirms.py → drawing_customer_send.drawing_round_info | foms/areas/my_tasks/service/confirms.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/confirms.py → drawing_customer_send.round_text | foms/areas/my_tasks/service/confirms.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/confirms.py → drawing_customer_sent_state.read_sent_state | foms/areas/my_tasks/service/confirms.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/customer_sent.py → drawing_customer_send_view.failed_text | foms/areas/my_tasks/service/customer_sent.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/customer_sent.py → drawing_customer_sent_state.Send | foms/areas/my_tasks/service/customer_sent.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/customer_sent.py → drawing_customer_sent_state.SentState | foms/areas/my_tasks/service/customer_sent.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/dialogs.py → receipt_authz.can_confirm_drawing_receipt | foms/areas/my_tasks/service/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/dialogs.py → sales_side_rights.is_sales_side | foms/areas/my_tasks/service/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/dialogs.py → confirm_drawing_gate.effective_drawing_status | foms/areas/my_tasks/service/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/dialogs.py → drawing_confirm_partial_view.build_ok_scope | foms/areas/my_tasks/service/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/dialogs.py → drawing_customer_send_view.build_customer_send_view | foms/areas/my_tasks/service/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/gather.py → drawing_customer_sent_state.load_send_records | foms/areas/my_tasks/service/gather.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/stages.py → drawing_workbench_read_model.CONFIRM_STAGE_CODES | foms/areas/my_tasks/service/stages.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/stages.py → drawing_workbench_read_model.DRAWING_STAGE_CODES | foms/areas/my_tasks/service/stages.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/stages.py → drawing_workbench_read_model.PRODUCTION_TAB_STAGE_CODES | foms/areas/my_tasks/service/stages.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/tags.py → drawing_workbench_read_model.PRODUCTION_TAB_STAGE_CODES | foms/areas/my_tasks/service/tags.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/waiting.py → drawing_rounds.last_request | foms/areas/my_tasks/service/waiting.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/waiting.py → drawing_rounds.open_as_round | foms/areas/my_tasks/service/waiting.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/waiting.py → as_drawing.STATUS_CONFIRMED | foms/areas/my_tasks/service/waiting.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/waiting.py → as_drawing.STATUS_IN_PROGRESS | foms/areas/my_tasks/service/waiting.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/waiting.py → as_drawing.STATUS_RETURNED | foms/areas/my_tasks/service/waiting.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/waiting.py → as_drawing.STATUS_WAITING | foms/areas/my_tasks/service/waiting.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/app_factory.py → request_phase_profile.install_request_phase_profile | foms/platform/app_factory.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/app_factory.py → request_write_guard.register_write_guard | foms/platform/app_factory.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_as_drawing_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_as_drawing_files_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_draftsman_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_drawing_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_drawing_fix_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_drawing_remove_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_drawing_wizard_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_item_cancel_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_revision_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_orders_sheet_factory_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → as_search.drawing_as_search_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → final_pen.erp_orders_final_pen_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → request_drawer.drawing_request_drawer_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → quest.quest_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → drawing.erp_drawing_workbench_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/http.py → request_phase_profile.HEADER_REQ_DIAG | foms/platform/http.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/http.py → request_phase_profile.format_request_diag | foms/platform/http.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → confirm_drawing_gate.confirm_exit_block | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → confirm_drawing_gate.is_confirm_stage | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → erp_policy_quests.check_quest_approvals_complete | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → as_drawing_views.can_request | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → as_drawing_views.status_view | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_filters.py → request_utils.get_search_query_arg | foms/services/as_dashboard_filters.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_message_display.py → drawing_order_change.format_value_for_display | foms/services/audit_message_display.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_message_display.py → drawing_order_change.is_unset_display_value | foms/services/audit_message_display.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_measure_message.py → drawing_confirm_partial.drop_cancelled | foms/services/channel_measure_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/partner_order_filter.py → open_path.is_alert_entry | foms/services/common/partner_order_filter.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → as_visit_drawings.drawing_pic | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → drawing_glance.drawing_glance | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → as_visit_drawings.attach_as_drawings | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → as_open_label.open_as_label | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first_cells.py → drawing_glance.drawing_glance | foms/services/construction/tablet_first_cells.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_view.py → drawing_glance.drawing_glance | foms/services/construction/tablet_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → drawing_confirm_cleanup.exclude_superseded_drawing_rows | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → as_open_label.as_view_flags | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_filters.py → request_utils.get_search_query_arg | foms/services/construction_dashboard_filters.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_read_model.py → drawing_confirm_cleanup.discount_superseded_drawing_rows | foms/services/construction_read_model.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_read_model.py → drawing_confirm_cleanup.load_structured_data_by_order | foms/services/construction_read_model.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/order_block.py → drawing_confirm_partial.drop_cancelled | foms/services/cs_agent/order_block.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_digest.py → drawing_wizard_part_memory.real_orders | foms/services/drawing_agent_digest.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_notes.py → drawing_wizard_part_memory.real_orders | foms/services/drawing_agent_notes.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/access.py → quest_approve_authz.QUEST_APPROVE_ROLES | foms/services/erp_actions/access.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → drawing_order_change.should_alert_drawing_team | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → final_drawing_gate.handover_block | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → quest_transition_service.find_stage_quest_for_approve | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → quest_transition_service.stage_advance_target | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_display.py → drawing_confirm_partial.drop_cancelled | foms/services/erp_display.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → drawing_confirm_cleanup.discount_superseded_drawing_rows | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → drawing_confirm_cleanup.drop_superseded_drawing_rows | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → drawing_confirm_cleanup.exclude_superseded_drawing_rows | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → drawing_confirm_cleanup.load_structured_data_by_order | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_quest_display.build_current_quest_payload | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_quest_display.load_assignee_user_map | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_quest_display.load_assignee_user_map_batch | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_quest_display.resolve_order_role_assignees | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → drawing_confirm_partial_view.cancel_label | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/read.py → drawing_confirm_partial.drop_cancelled | foms/services/erp_ontology/read.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_order_detail.py → erp_quest_display.load_assignee_user_map_batch | foms/services/erp_order_detail.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_order_detail.py → erp_quest_display.resolve_order_role_assignees | foms/services/erp_order_detail.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_quests.check_quest_approvals_complete | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_quests.create_quest_from_template | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_quests.get_next_stage_for_completed_quest | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_quests.get_quest_template_for_stage | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_quests.get_required_approval_teams_for_stage | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → confirm_drawing_gate.effective_drawing_status | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_view.py → drawing_confirm_partial.is_item_cancelled | foms/services/installer_pay/month_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → drawing_confirm_partial.drop_cancelled | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_dashboard_filters.py → request_utils.get_search_query_arg | foms/services/measurement_dashboard_filters.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_dates.py → drawing_confirm_partial.active_items | foms/services/measurement_dates.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → drawing_deadline_push.drawing_deadline_deep_link | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → drawing_deadline_push.is_drawing_deadline_type | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → drawing_factory_request_push.factory_request_deep_link | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → drawing_factory_request_push.is_factory_request_type | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → open_path.open_path | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_payload.py → open_path.mark_alert_entry | foms/services/notifications/measure_same_day_payload.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_change.py → drawing_notice_target.drawing_notice_target | foms/services/notifications/production_change.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → drawing_deadline_push.NOTIFICATION_TYPE | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → drawing_deadline_push.drawing_deadline_push_text | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → drawing_factory_request_push.REQUEST_TYPE | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → drawing_factory_request_push.factory_request_push_text | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → drawing_factory_request_push.is_factory_request_type | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → open_path.open_path | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_text.py → drawing_deadline_push.NOTIFICATION_TYPE | foms/services/notifications/push_text.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_text.py → drawing_factory_request_push.REJECTED_TYPE | foms/services/notifications/push_text.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_text.py → drawing_factory_request_push.REQUEST_TYPE | foms/services/notifications/push_text.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/remake_notice.py → drawing_file_removed.send_drawing_room_message | foms/services/notifications/remake_notice.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change.py → drawing_confirm_partial.active_items | foms/services/notifications/shipment_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change_items.py → drawing_confirm_partial.is_item_cancelled | foms/services/notifications/shipment_change_items.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change_items.py → drawing_confirm_partial.item_ref | foms/services/notifications/shipment_change_items.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → drawing_confirm_partial.active_items | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → drawing_confirm_partial.is_item_cancelled | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → drawing_confirm_partial.item_ref | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/type_catalog.py → drawing_deadline_push.NOTIFICATION_TYPE | foms/services/notifications/type_catalog.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/type_catalog.py → drawing_factory_request_push.REJECTED_TYPE | foms/services/notifications/type_catalog.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/type_catalog.py → drawing_factory_request_push.REQUEST_TYPE | foms/services/notifications/type_catalog.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_heic.py → drawing_key_safety.referenced_keys | foms/services/order_attachment_heic.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_date_sync.py → drawing_confirm_partial.is_item_cancelled | foms/services/order_date_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → drawing_transfer_cta.build_drawing_transfer_ctas | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → drawing_confirm_partial_view.build_confirm_result_view | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → drawing_confirm_partial_view.build_ok_scope | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → drawing_remove_one.can_remove_drawing_before_confirm | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/admin_override.py → confirm_drawing_gate.effective_drawing_status | foms/services/orders/admin_override.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_cancel.py → as_drawing.current_round | foms/services/orders/as_cycle_cancel.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_round_images.py → as_drawing_sent.sent_rounds | foms/services/orders/as_round_images.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/board_state_display.py → confirm_drawing_gate.revision_status_block | foms/services/orders/board_state_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/board_state_display.py → quest_approve_cta.display_quest_title | foms/services/orders/board_state_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/complete_path_policy.py → erp_policy_quests.check_quest_approvals_complete | foms/services/orders/complete_path_policy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/confirmed_item_removal_guard.py → drawing_confirm_partial.is_item_cancelled | foms/services/orders/confirmed_item_removal_guard.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_dates.py → drawing_confirm_partial.active_items | foms/services/orders/construction_dates.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_note.py → drawing_order_change.apply_drawing_order_change_alert | foms/services/orders/construction_note.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_note.py → drawing_order_change.finalize_drawing_order_change_alert | foms/services/orders/construction_note.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → drawing_order_change.apply_drawing_order_change_alert | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → drawing_order_change.finalize_drawing_order_change_alert | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → drawing_confirm_partial.is_item_cancelled | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → erp_policy_quests.check_quest_approvals_complete | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_quest_display.build_current_quest_payload | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_quest_display.resolve_order_role_assignees | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_filters.py → request_utils.get_search_query_arg | foms/services/orders/dashboard_filters.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → drawing_confirm_cleanup.discount_superseded_drawing_rows | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_done.py → drawing_confirm_partial.is_item_cancelled | foms/services/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_done.py → drawing_confirm_partial.item_ref | foms/services/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_create.py → drawing_factory.strip_client_factory_state | foms/services/orders/order_create.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_create.py → erp_policy_quests.create_quest_from_template | foms/services/orders/order_create.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_create.py → open_order_lookup.created_event_payload | foms/services/orders/order_create.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_transition_service.py → drawing_fix_marks.release_on_stage_exit | foms/services/orders/order_transition_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_transition_service.py → final_drawing_gate.DRAWING_GATED_COMMANDS | foms/services/orders/order_transition_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_transition_service.py → final_drawing_gate.handover_block | foms/services/orders/order_transition_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → drawing_customer_send.drawing_round_info | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → drawing_order_change.format_spec_rows_display | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → drawing_customer_send.resolve_send_phone | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → drawing_customer_send.send_event_tags | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_send_variables.py → drawing_customer_send.share_doc_label | foms/services/orders/share_send_variables.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → confirm_drawing_gate.effective_drawing_status | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → confirm_drawing_gate.stage_override_drawing_warning | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → stage_override_drawing.reopen_confirmed_drawing | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → confirm_drawing_gate.confirm_exit_block | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → confirm_drawing_gate.normalize_stage_code | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → drawing_confirm_partial.PartialConfirmError | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → drawing_confirm_partial.PartialConfirmPlan | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → drawing_confirm_partial.plan_partial_confirm | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → drawing_customer_send.drawing_round_info | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → drawing_receipt_command.advance_receipt_stage | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → drawing_receipt_command.record_drawing_receipt | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → drawing_transfer._is_drawing_key | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → quest_transition_service.advance_stage_on_quest_completion | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → quest_transition_service.find_stage_quest_for_approve | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_list_thumbs.py → drawing_transfer._is_drawing_key | foms/services/partners/drawing_list_thumbs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → confirm_drawing_gate.normalize_stage_code | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → quest_transition_service.advance_stage_on_quest_completion | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → quest_transition_service.find_stage_quest_for_approve | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_tab.py → drawing_revision_files.is_revision_reference_key | foms/services/partners/drawing_tab.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → drawing_customer_send.drawing_round_info | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_correct.py → drawing_confirm_partial.is_item_cancelled | foms/services/partners/option_correct.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_fill.py → drawing_confirm_partial.is_item_cancelled | foms/services/partners/option_fill.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/request_board.py → drawing_factory_items.factory_tag | foms/services/partners/request_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → drawing_gate_followups.invalidate_customer_confirmation | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → drawing_revision_files.normalize_revision_files | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → drawing_confirm_partial.is_item_cancelled | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → drawing_customer_send.drawing_round_info | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/turn_board.py → drawing_customer_send.drawing_round_info | foms/services/partners/turn_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/turn_board.py → drawing_customer_send.round_text | foms/services/partners/turn_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → as_drawing.AS_DRAWING_STATUS_KEY | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → as_drawing.STATUS_CANCELLED | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → as_drawing.open_as_cycle_id | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → as_drawing_sent.SENT_STATUSES | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → as_drawing_sent.latest_round | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_production_done.py → as_drawing.STATUS_CANCELLED | foms/services/production/as_production_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_production_done.py → as_drawing.rounds | foms/services/production/as_production_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_production_done.py → as_drawing_sent.last_transfer | foms/services/production/as_production_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_row.py → as_drawing.as_drawing_files | foms/services/production/as_row.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_sheet.py → as_drawing.as_drawing_files | foms/services/production/as_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → drawing_fix.blocked | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → drawing_fix.blocked_entries | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → drawing_fix.complete_blocked | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → drawing_fix_marks.release_on_stage_exit | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_items.py → drawing_fix.numbers_text | foms/services/production/change_items.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_items.py → drawing_fix_marks.FIX_STARTED_EVENT | foms/services/production/change_items.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_items.py → drawing_fix_marks.FIX_STOPPED_EVENT | foms/services/production/change_items.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_items.py → drawing_fix_requests.REJECT_EVENT | foms/services/production/change_items.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_items.py → drawing_fix_requests.reject_detail | foms/services/production/change_items.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_tag.py → confirm_drawing_gate.revision_request_target_keys | foms/services/production/change_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_tag.py → drawing_fix.file_successor | foms/services/production/change_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_tag.py → drawing_fix.fix_ident | foms/services/production/change_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_tag.py → drawing_fix.idents_for_keys | foms/services/production/change_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → drawing_factory.FACTORY_DONE_KEY | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → drawing_factory.current_factories | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → drawing_factory.factory_done_entry | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → drawing_factory.has_second_factory | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → drawing_factory.present_factories | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → drawing_fix.blocked | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → drawing_fix.blocked_entries | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → drawing_fix.complete_blocked | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_groups.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/date_groups.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_groups.py → drawing_confirm_partial.file_item_uids | foms/services/production/date_groups.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_groups.py → item_no_drawing.is_no_drawing | foms/services/production/date_groups.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_panes.py → drawing_confirm_partial.item_ref | foms/services/production/date_panes.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_write.py → drawing_factory.present_factories | foms/services/production/defect_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → drawing_factory.factory_done_entry | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → drawing_factory.present_factories | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → drawing_fix.blocked | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → drawing_fix.factory_complete_blocked | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → drawing_fix.per_drawing_numbers | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_home.py → drawing_factory.current_factories | foms/services/production/factory_home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_home.py → drawing_factory.factory_done_entry | foms/services/production/factory_home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_home.py → drawing_factory.has_second_factory | foms/services/production/factory_home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_home.py → drawing_factory.present_factories | foms/services/production/factory_home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_home.py → drawing_factory.sheet_factory | foms/services/production/factory_home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_item_chips.py → drawing_confirm_partial.file_item_uids | foms/services/production/factory_item_chips.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_item_chips.py → drawing_confirm_partial.is_item_cancelled | foms/services/production/factory_item_chips.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_item_chips.py → drawing_confirm_partial.item_ref | foms/services/production/factory_item_chips.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_item_chips.py → drawing_factory.current_factories | foms/services/production/factory_item_chips.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_item_chips.py → item_no_drawing.is_no_drawing | foms/services/production/factory_item_chips.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_scope.py → drawing_factory.has_second_factory | foms/services/production/factory_scope.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_scope.py → drawing_factory.present_factories | foms/services/production/factory_scope.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_scope.py → drawing_factory.sheet_factory | foms/services/production/factory_scope.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/finish_offer.py → drawing_factory.factory_done_entry | foms/services/production/finish_offer.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/finish_offer.py → drawing_factory.has_second_factory | foms/services/production/finish_offer.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/finish_offer.py → drawing_factory.present_factories | foms/services/production/finish_offer.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_rules.py → drawing_factory.present_factories | foms/services/production/floor_alarm_rules.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_rules.py → drawing_fix.blocked | foms/services/production/floor_alarm_rules.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_rules.py → drawing_fix.blocked_entries | foms/services/production/floor_alarm_rules.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_rules.py → drawing_fix_requests.find_request | foms/services/production/floor_alarm_rules.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_timed.py → drawing_factory.factory_made | foms/services/production/floor_alarm_timed.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_timed.py → drawing_factory.present_factories | foms/services/production/floor_alarm_timed.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/home_step_panel.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/home_step_panel.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/home_step_panel.py → drawing_fix.blocked_left_numbers | foms/services/production/home_step_panel.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/home_step_panel.py → drawing_fix.fixing_label | foms/services/production/home_step_panel.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/home_step_panel.py → drawing_fix.per_drawing_numbers | foms/services/production/home_step_panel.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_board.py → drawing_factory.sheet_factory | foms/services/production/inspect_photo_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_field.py → my_drawings.other_people_drawing_keys | foms/services/production/inspect_photo_field.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → drawing_factory.sheet_factory | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → drawing_fix.fix_ident | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → drawing_factory.factory_made | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → drawing_factory.hand_checked_parts | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → drawing_factory.sheet_factory | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → drawing_fix.fix_ident | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → drawing_notes_read.note_at | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → drawing_notes_read.note_view_url | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/item_cancel_tag.py → drawing_confirm_partial.CANCEL_SOURCE_AFTER_CONFIRM | foms/services/production/item_cancel_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/item_cancel_tag.py → drawing_confirm_partial.EXCLUDE_REASON_ITEM_CANCELLED | foms/services/production/item_cancel_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/item_cancel_tag.py → drawing_confirm_partial.EXCLUDE_REASON_ITEM_CANCELLED_AFTER | foms/services/production/item_cancel_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/item_cancel_tag.py → drawing_confirm_partial.is_item_cancelled | foms/services/production/item_cancel_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/item_cancel_tag.py → drawing_confirm_partial_view._REASON_LABELS | foms/services/production/item_cancel_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/lang_date.py → drawing_arrival.NO_DATE_WAIT_HEAD | foms/services/production/lang_date.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/lang_date.py → drawing_arrival.arrival_line | foms/services/production/lang_date.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/lang_date.py → drawing_arrival.wait_head_for_day | foms/services/production/lang_date.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/lang_row.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/lang_row.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/lang_row.py → drawing_arrival.drawing_people | foms/services/production/lang_row.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/late_rule.py → drawing_arrival.LATE | foms/services/production/late_rule.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/late_rule.py → drawing_arrival.SOON | foms/services/production/late_rule.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/late_rule.py → drawing_arrival.deadline_state | foms/services/production/late_rule.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/late_rule.py → drawing_arrival.drawing_deadline | foms/services/production/late_rule.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/late_rule.py → drawing_arrival.parse_day | foms/services/production/late_rule.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/late_rule.py → drawing_arrival.soon_word | foms/services/production/late_rule.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/materials.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials.py → drawing_fix.fix_ident | foms/services/production/materials.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_label.py → drawing_confirm_partial.file_item_uids | foms/services/production/materials_label.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_label.py → drawing_confirm_partial.item_ref | foms/services/production/materials_label.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → drawing_wizard_part_memory.TEST_ORDER_PREFIX | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → drawing_factory.current_factories | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → drawing_fix.fix_ident | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → item_no_drawing.drop_no_drawing | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → drawing_factory.current_factories | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → drawing_fix.fix_ident | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/my_steps.py → drawing_fix.file_successor | foms/services/production/my_steps.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/order_card.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → confirm_drawing_gate.normalize_stage_code | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → drawing_factory.sheet_factory | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → drawing_fix_marks.STAGE_WRITE_HOOKS | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → drawing_transfer.is_drawing_hotfix_stage | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → drawing_fix.blocked | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → drawing_fix.complete_blocked | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → drawing_fix.per_drawing_numbers | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → erp_policy_quests.check_quest_approvals_complete | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board.py → drawing_factory.sheet_factory | foms/services/production/part_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board.py → drawing_fix.file_successor | foms/services/production/part_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board.py → drawing_fix_requests.can_request_people | foms/services/production/part_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board.py → item_no_drawing.drop_no_drawing | foms/services/production/part_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board.py → drawing_notes_read.card_note | foms/services/production/part_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board_ctx.py → drawing_factory.sheet_factory | foms/services/production/part_board_ctx.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board_ctx.py → drawing_fix.blocked | foms/services/production/part_board_ctx.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board_ctx.py → drawing_fix.file_successor | foms/services/production/part_board_ctx.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board_ctx.py → drawing_fix_requests.board_request_options | foms/services/production/part_board_ctx.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board_ctx.py → drawing_notes_read.board_notes | foms/services/production/part_board_ctx.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_card_state.py → confirm_drawing_gate.drawing_revision_in_progress | foms/services/production/part_card_state.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_card_state.py → drawing_fix.Block | foms/services/production/part_card_state.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_card_state.py → drawing_fix.blocked | foms/services/production/part_card_state.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_card_state.py → drawing_fix.entry_blocked | foms/services/production/part_card_state.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_color.py → drawing_confirm_partial.file_item_uids | foms/services/production/part_color.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_color.py → drawing_confirm_partial.item_ref | foms/services/production/part_color.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_color.py → item_no_drawing.drop_no_drawing | foms/services/production/part_color.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_gates.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/part_mark_gates.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_gates.py → confirm_drawing_gate.drawing_revision_in_progress | foms/services/production/part_mark_gates.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_gates.py → drawing_fix.blocked | foms/services/production/part_mark_gates.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_gates.py → drawing_fix.entry_blocked | foms/services/production/part_mark_gates.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → drawing_factory.factory_done_entry | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → drawing_factory.has_second_factory | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → drawing_factory.present_factories | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → drawing_factory.sheet_factory | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → drawing_fix.complete_blocked | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → drawing_fix.factory_complete_blocked | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → drawing_fix.file_successor | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_progress.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/part_progress.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_progress.py → drawing_factory | foms/services/production/part_progress.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_steps_sync.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/part_steps_sync.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_steps_sync.py → drawing_transfer.is_drawing_hotfix_stage | foms/services/production/part_steps_sync.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pc_sheet.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/pc_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pc_sheet.py → drawing_factory.has_second_factory | foms/services/production/pc_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pc_sheet.py → drawing_factory.sheet_factory | foms/services/production/pc_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pc_sheet.py → drawing_fix.blocked | foms/services/production/pc_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pre_measure.py → drawing_arrival.deadline_fields | foms/services/production/pre_measure.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pre_measure.py → drawing_arrival.drawing_deadline | foms/services/production/pre_measure.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pre_measure.py → drawing_arrival.drawing_people | foms/services/production/pre_measure.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/remake_rows.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/remake_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → as_visit_drawings.as_drawing_items | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → as_visit_drawings.office_as_drawings | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/rework_sheets.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/rework_sheets.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/rework_sheets.py → drawing_factory.sheet_factory | foms/services/production/rework_sheets.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/sheet_parts.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/sheet_parts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/step_expand.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/step_expand.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/sync_blocks.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production/sync_blocks.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/sync_blocks.py → drawing_fix.blocked | foms/services/production/sync_blocks.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_change_alerts.py → drawing_fix_marks.written_by_current_stage_move | foms/services/production_change_alerts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_change_alerts.py → drawing_transfer_plan.changed_detail | foms/services/production_change_alerts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → drawing_confirm_partial.drop_cancelled | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → erp_policy_quests.check_quest_approvals_complete | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → item_no_drawing.drop_no_drawing | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_days.py → drawing_arrival.NO_DATE_WAIT_HEAD | foms/services/production_home_days.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_days.py → drawing_arrival.arrival_line | foms/services/production_home_days.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_days.py → drawing_arrival.deadline_fields | foms/services/production_home_days.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_days.py → drawing_arrival.drawing_deadline | foms/services/production_home_days.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_days.py → drawing_arrival.wait_head_for_day | foms/services/production_home_days.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_read_model.py → as_visit_drawings.office_as_drawings | foms/services/production_home_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_read_model.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production_home_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_read_model.py → drawing_arrival.LATE | foms/services/production_home_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_read_model.py → drawing_arrival.arrival_line | foms/services/production_home_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_read_model.py → drawing_arrival.attach_drawing_arrival | foms/services/production_home_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_read_model.py → drawing_confirm_cleanup.discount_superseded_drawing_rows | foms/services/production_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_read_model.py → drawing_confirm_cleanup.load_structured_data_by_order | foms/services/production_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → as_visit_drawings.office_as_drawings | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_deadline_alert.sheet_alert_line | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_confirm_partial.active_items | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_confirm_partial.file_item_uids | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_confirm_partial.item_ref | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_factory.has_second_factory | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_factory.sheet_factory | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_fix.confirm_extras | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → item_no_drawing.drop_no_drawing | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_arrival.sheet_wait_view | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → drawing_notes_read.attach_sheet_notes | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → production_drawing_gate_display.attach_production_drawing_gate | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/calc.py → drawing_confirm_partial.is_item_cancelled | foms/services/sales_commission/calc.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → drawing_confirm_partial.drop_cancelled | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → drawing_confirm_partial.is_item_cancelled | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_lines.py → drawing_confirm_partial.is_item_cancelled | foms/services/shipment/item_lines.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_lines.py → drawing_confirm_partial.item_ref | foms/services/shipment/item_lines.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_load.py → drawing_confirm_partial.is_item_cancelled | foms/services/shipment/item_load.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_load.py → drawing_confirm_partial.item_ref | foms/services/shipment/item_load.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_load.py → drawing_factory_items.factory_by_item | foms/services/shipment/item_load.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_workers.py → drawing_confirm_partial.is_item_cancelled | foms/services/shipment/item_workers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_workers.py → drawing_confirm_partial.item_ref | foms/services/shipment/item_workers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/load_line.py → drawing_factory.factory_made | foms/services/shipment/load_line.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/load_line.py → drawing_factory.has_second_factory | foms/services/shipment/load_line.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_factory.py → drawing_confirm_partial.file_item_uids | foms/services/shipment/packing_factory.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_factory.py → drawing_confirm_partial.item_ref | foms/services/shipment/packing_factory.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_factory.py → drawing_factory.current_factories | foms/services/shipment/packing_factory.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_factory.py → drawing_factory.has_second_factory | foms/services/shipment/packing_factory.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_factory.py → drawing_fix.Block | foms/services/shipment/packing_factory.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_factory.py → drawing_fix.blocked | foms/services/shipment/packing_factory.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_factory.py → drawing_fix.entry_blocked | foms/services/shipment/packing_factory.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_factory.py → drawing_transfer.clean_sheet_id | foms/services/shipment/packing_factory.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_items.py → drawing_confirm_partial.is_item_cancelled | foms/services/shipment/packing_items.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_items.py → drawing_confirm_partial.item_ref | foms/services/shipment/packing_items.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_load.py → drawing_confirm_partial.file_item_uids | foms/services/shipment/packing_load.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_load.py → drawing_factory.factory_done_entry | foms/services/shipment/packing_load.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_load.py → drawing_factory.factory_made | foms/services/shipment/packing_load.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → drawing_factory.load_split | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → drawing_arrival.LATE | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → drawing_arrival.NO_DATE_WAIT_HEAD | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → drawing_arrival.SOON | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → drawing_arrival.deadline_head | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → drawing_arrival.deadline_state | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → drawing_arrival.drawing_blocker | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → drawing_arrival.drawing_deadline | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → drawing_arrival.drawing_people | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/remake_board.py → drawing_confirm_partial.item_ref | foms/services/shipment/remake_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → drawing_confirm_partial.item_ref | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → drawing_factory_items.factory_by_item | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_filters.py → request_utils.get_search_query_arg | foms/services/shipment_dashboard_filters.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_helpers.py → drawing_confirm_partial.active_items | foms/services/shipment_dashboard_helpers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_helpers.py → drawing_confirm_partial.drop_cancelled | foms/services/shipment_dashboard_helpers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/storage_delete_handler.py → drawing_key_safety.referenced_keys | foms/services/storage_delete_handler.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/storage_delete_handler.py → drawing_wizard_pending.get_pending | foms/services/storage_delete_handler.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/storage_delete_handler.py → drawing_wizard_pending.mark_deleted | foms/services/storage_delete_handler.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → account_requests.APPROVAL_ACTIVE | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → account_requests.APPROVAL_PENDING | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → account_requests.NOTIF_ACCOUNT_SIGNUP | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → account_requests.RESET_DISMISSED | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → account_requests.RESET_DONE | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → account_requests.RESET_PENDING | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → account_requests.notify_admins_account_event | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → account_requests.submit_password_reset_request | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/team_menus.py → account_requests.APPROVAL_ACTIVE | foms/web/auth/team_menus.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/team_menus.py → account_requests.APPROVAL_PENDING | foms/web/auth/team_menus.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → as_visit_drawings.attach_as_drawings | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → my_drawings.other_people_drawing_views | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → open_path.ALERT_ENTRY_PARAM | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → open_path.is_alert_entry | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → drawing_confirm_partial.active_items | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → request_utils.get_search_query_arg | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → drawing_transfer_cta.build_drawing_transfer_ctas | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → open_path.mark_alert_entry | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → as_drawing_files.without_drafts | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → request_utils.get_preserved_filter_args | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → request_utils.redirect_if_legacy_open_erp_beta | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → request_utils.get_search_query_arg | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → request_utils.get_preserved_filter_args | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → request_utils.get_search_query_arg | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → request_utils.redirect_if_legacy_open_erp_beta | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → request_utils.get_preserved_filter_args | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → confirm_drawing_gate.confirm_exit_block | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → drawing_customer_send.drawing_round_info | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → drawing_customer_send.round_text | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → drawing_notes_read.pen_config | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → drawing_confirm_cleanup.resolve_final_drawing_files | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → my_drawings.other_people_drawing_views | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → erp_quest_display.load_assignee_user_map | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → drawing_fix_requests.add_request | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/my_tasks.py → drawing_customer_send.send_event_tags | tools/qa/fixtures/my_tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (59)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/services/common/template_warm.py → templates/drawing/partials/tablet_gallery_body.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/drawing/partials/workbench_dashboard_body.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/drawing/partials/workbench_detail_body.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → templates/drawing/partials/workbench_item_cancel_modal.html | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → templates/auth/password_reset_request.html | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → templates/orders/wizard/wizard_shell.html | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → templates/shipment/partials/shipment_phone_drawings.html | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| models.py → static/js/drawing/part-ai.js | models.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/measurement/map-urgent-bridge.js → static/js/drawing/wizard-alert-bridge.js | static/js/measurement/map-urgent-bridge.js | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/orders/share-contract.js → static/js/drawing/wizard.js | static/js/orders/share-contract.js | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → static/js/cs/as-dashboard-drawing-request.js | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → static/js/measurement/drawing-transfer-btn.js | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/self_measurement_dashboard.html → static/js/measurement/drawing-transfer-btn.js | templates/measurement/self_measurement_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/my_tasks/dialogs.html → templates/drawing/partials/workbench_customer_send_modals.html | templates/my_tasks/dialogs.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/my_tasks/shell.html → static/css/contexts/drawing/workbench-final-handover.css | templates/my_tasks/shell.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/my_tasks/shell.html → static/css/contexts/drawing/workbench-request-drawer.css | templates/my_tasks/shell.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/my_tasks/shell.html → static/js/foms/drawing-customer-ok.js | templates/my_tasks/shell.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/my_tasks/shell.html → static/js/foms/drawing-customer-send-self-sms.js | templates/my_tasks/shell.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/my_tasks/shell.html → static/js/foms/drawing-customer-send.js | templates/my_tasks/shell.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/my_tasks/shell.html → static/js/foms/drawing-customer-signal.js | templates/my_tasks/shell.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/my_tasks/shell.html → static/js/foms/drawing-ok-scope.js | templates/my_tasks/shell.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/mobile_order_detail.html → static/js/foms/mobile-detail-quest.js | templates/orders/mobile_order_detail.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/edit_order_body.html → templates/drawing/partials/workbench_item_cancel_modal.html | templates/orders/partials/edit_order_body.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/contexts/drawing/workbench-as.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/foms/drawing-item-cancel.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/foms/drawing-remove-one.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-as-drawing-panel.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_detail_mobile_v2.html → static/js/foms/erp-quest-approve.js | templates/orders/partials/order_detail_mobile_v2.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/share_bundle_view.html → static/css/components/foms-drawing-mobile.css | templates/orders/share_bundle_view.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/share_bundle_view.html → templates/orders/partials/share_drawing_body.html | templates/orders/share_bundle_view.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/share_view.html → static/css/components/foms-drawing-mobile.css | templates/orders/share_view.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/share_view.html → templates/orders/partials/share_drawing_body.html | templates/orders/share_view.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/14-drawing-ok-scope.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-drawing-mobile-card.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-drawing-mobile.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/foundation/foms-tablet-drawing-detail.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/foundation/foms-tablet-drawing-gallery.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/sheet-factory.html → static/css/contexts/drawing/sheet-factory.css | templates/partials/shared/css_bundles/sheet-factory.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/erp-dashboard-entry.html → static/js/orders/dashboard/erp-dashboard-drawing.js | templates/partials/shared/js_chains/erp-dashboard-entry.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/erp-dashboard-entry.html → static/js/orders/dashboard/erp-dashboard-quest.js | templates/partials/shared/js_chains/erp-dashboard-entry.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/css/components/foms-drawing-alert.css | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/erp-quest-approve.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/foms-drawing-alert.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/status_select_options.html → static/js/measurement/drawing-transfer-btn.js | templates/partials/shared/status_select_options.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/order_detail.html → static/css/components/foms-drawing-mobile.css | templates/partner/order_detail.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/partials/order_drawing.html → templates/drawing/partials/drawing_mobile_v2_gallery.html | templates/partner/partials/order_drawing.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_parts_overlays.html → static/js/production/foms-production-pen-erase.js | templates/production/partials/home_parts_overlays.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_parts_overlays.html → static/js/production/foms-production-pen-ink.js | templates/production/partials/home_parts_overlays.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_parts_overlays.html → static/js/production/foms-production-pen-live.js | templates/production/partials/home_parts_overlays.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_parts_overlays.html → static/js/production/foms-production-pen-mag-fwd.js | templates/production/partials/home_parts_overlays.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_parts_overlays.html → static/js/production/foms-production-pen-mag.js | templates/production/partials/home_parts_overlays.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_parts_overlays.html → static/js/production/foms-production-pen-native.js | templates/production/partials/home_parts_overlays.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_parts_overlays.html → static/js/production/foms-production-pen-rec.js | templates/production/partials/home_parts_overlays.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_parts_overlays.html → static/js/production/foms-production-pen-touch.js | templates/production/partials/home_parts_overlays.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_parts_overlays.html → static/js/production/foms-production-pen-white.js | templates/production/partials/home_parts_overlays.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_scripts.html → static/js/production/foms-production-drawing-request.js | templates/production/partials/home_scripts.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_scripts.html → static/js/production/foms-production-pen-owners.js | templates/production/partials/home_scripts.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_styles.html → static/css/contexts/production/pen-record.css | templates/production/partials/home_styles.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/sheet.html → static/css/contexts/production/pen-record.css | templates/production/sheet.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 화면 요소 (714)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-dashboard-drawing-request.js <a> class=d-block small lh-sm | static/js/cs/as-dashboard-drawing-request.js:33 |  |  |  |
| as-dashboard-drawing-request.js <button> class= | static/js/cs/as-dashboard-drawing-request.js:63 |  |  |  |
| as-dashboard-drawing-request.js <div> aria-label=도면팀에 정확한 도면 부탁 도면팀에 정확한 도면 부탁 | static/js/cs/as-dashboard-drawing-request.js:205 |  |  |  |
| as-dashboard-drawing-request.js <textarea> id | static/js/cs/as-dashboard-drawing-request.js:215 |  |  |  |
| as-dashboard-drawing-request.js <input> data-foms-no-capture | static/js/cs/as-dashboard-drawing-request.js:226 |  |  |  |
| as-dashboard-drawing-request.js <div> class=erp-as-drawing-req-pop__status | static/js/cs/as-dashboard-drawing-request.js:235 |  |  |  |
| bom-form.js <button> class= | static/js/drawing/bom-form.js:36 |  |  |  |
| bom-form.js <select> class= | static/js/drawing/bom-form.js:68, static/js/drawing/bom-form.js:160 |  |  |  |
| bom-form.js <input> class= | static/js/drawing/bom-form.js:76, static/js/drawing/bom-form.js:87 |  |  |  |
| bom-panel.js <button> class=dws-btn dws-calc-small | static/js/drawing/bom-panel.js:75 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/bom/form.ts |  |
| bom-panel.js <div> aria-label=계산 칸 폭 계산 칸 폭 | static/js/drawing/bom-panel.js:119 |  | frontend/drawing_wizard/bom/panel.ts |  |
| bom-panel.js <button> aria-label=자재표 계산 안내 ⓘ | static/js/drawing/bom-panel.js:193 |  |  |  |
| bom-panel.js <button> id=dws-calc-note ✕ | static/js/drawing/bom-panel.js:201 |  | frontend/drawing_wizard/bom/panel.ts |  |
| bom-results.js <button> class=dws-calc-more | static/js/drawing/bom-results.js:83 |  | frontend/drawing_wizard/bom/results.ts |  |
| bom-rules-dialog.js <dialog> id=dws-calc-rules-dialog | static/js/drawing/bom-rules-dialog.js:58 |  | frontend/drawing_wizard/bom/rules-dialog.ts |  |
| bom-rules-dialog.js <button> aria-label=규칙 창 닫기 ✕ | static/js/drawing/bom-rules-dialog.js:65 |  |  |  |
| bom-rules-dialog.js <button> class=dws-btn 닫기 | static/js/drawing/bom-rules-dialog.js:88 |  | frontend/drawing_wizard/bom/rules-dialog.ts, frontend/drawing_wizard/bom/rules.ts 등 7곳 |  |
| bom-rules.js <input> class= | static/js/drawing/bom-rules.js:102, static/js/drawing/bom-rules.js:115 |  |  |  |
| bom-rules.js <button> class=dws-btn 기본값으로 | static/js/drawing/bom-rules.js:143 |  | frontend/drawing_wizard/bom/rules.ts, frontend/drawing_wizard/bom/rules-dialog.ts 등 7곳 |  |
| bom-rules.js <button> class=dws-btn dws-btn-primary 규칙 저장 | static/js/drawing/bom-rules.js:144 |  | frontend/drawing_wizard/bom/rules.ts, frontend/drawing_wizard/part/arrange.ts |  |
| drawing-fix-picks.js <button> class=dfx-chip | static/js/drawing/drawing-fix-picks.js:140 |  | frontend/drawing_base/fix/picks.ts, frontend/drawing_detail/cards/item-link.ts |  |
| drawing-fix-send.js <dialog> class= (맨 위 층). 부트스트랩 창 위에서도 초점이 갇히지 않게 그 창 안에 | static/js/drawing/drawing-fix-send.js:10 |  |  |  |
| drawing-fix-send.js <dialog> class=dfx-dialog | static/js/drawing/drawing-fix-send.js:69 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_detail/cards/fix.ts |  |
| drawing-fix-send.js <button> class=dfx-btn dfx-btn--cancel 취소 | static/js/drawing/drawing-fix-send.js:86 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_detail/cards/fix.ts |  |
| drawing-fix-send.js <button> class=dfx-btn dfx-btn--go 그래도 보내기 | static/js/drawing/drawing-fix-send.js:87 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_detail/cards/fix.ts |  |
| drawing-item-link.js <button> class= | static/js/drawing/drawing-item-link.js:90 |  |  |  |
| drawing-item-link.js <div> data-file-index 제품을 골라 주세요. | static/js/drawing/drawing-item-link.js:133 |  | frontend/drawing_detail/cards/item-link.ts, frontend/drawing_base/fix/hotfix-factory-pick.ts |  |
| foms-drawing-final-pen.js <button> data-dw-fp-sheet 도면 | static/js/drawing/foms-drawing-final-pen.js:107 |  | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| foms-drawing-final-pen.js <input> class= | static/js/drawing/foms-drawing-final-pen.js:248 |  |  |  |
| hotfix-factory-pick.js <div> data-hfp 공장 지정 | static/js/drawing/hotfix-factory-pick.js:35 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts |  |
| hotfix-factory-pick.js <button> data-fac | static/js/drawing/hotfix-factory-pick.js:42 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_wizard/frame/factory.ts | 누르기 drawing_workbench_board |
| part-arrange.js <dialog> class=dws-dialog dws-arrange-dialog dws-ui | static/js/drawing/part-arrange.js:160 |  | frontend/drawing_wizard/part/arrange.ts |  |
| part-arrange.js <button> class=dws-btn | static/js/drawing/part-arrange.js:177 |  | frontend/drawing_wizard/part/arrange.ts, frontend/drawing_wizard/bom/form.ts 등 7곳 |  |
| part-status.js <button> class=dws-part-status-chip dws-part-status-unsure | static/js/drawing/part-status.js:141 |  | frontend/drawing_wizard/part/status.ts |  |
| part-status.js <button> class=dws-part-status-chip dws-part-status-eye | static/js/drawing/part-status.js:146 |  | frontend/drawing_wizard/part/status.ts |  |
| review-card.js <button> aria-label=AI 도면팀원 검수 메모 AI 도면팀원 검수 메모 | static/js/drawing/review-card.js:29 |  | frontend/drawing_wizard/review/card.ts, frontend/drawing_wizard/core/review.ts |  |
| review-card.js <button> aria-label=검수 메모 닫기 × | static/js/drawing/review-card.js:55 |  |  |  |
| save-send.js <input> class= | static/js/drawing/save-send.js:283 |  |  |  |
| sheet-factory.js <dialog> class= 창(showModal) — 초점 가두기 · Esc 닫기 · 맨 위 겹. | static/js/drawing/sheet-factory.js:59 |  |  |  |
| sheet-factory.js <dialog> class=dsf-dialog | static/js/drawing/sheet-factory.js:62 |  | frontend/drawing_base/fix/sheet-factory.ts |  |
| sheet-factory.js <div> id | static/js/drawing/sheet-factory.js:66 |  |  |  |
| sheet-factory.js <button> class=dsf-dialog__btn | static/js/drawing/sheet-factory.js:77 |  | frontend/drawing_base/fix/sheet-factory.ts |  |
| v2-check.js <div> data-id | static/js/drawing/v2-check.js:116 |  | frontend/drawing_wizard/v2/check.ts |  |
| v2-check.js <button> class=dws-v2-check-pic | static/js/drawing/v2-check.js:118 |  | frontend/drawing_wizard/v2/check.ts |  |
| v2-check.js <button> data-label | static/js/drawing/v2-check.js:131 |  | frontend/drawing_wizard/v2/check.ts, frontend/drawing_base/customer/send-self-sms.ts |  |
| v2-check.js <select> data-label 그 밖 종류 | static/js/drawing/v2-check.js:138 |  | frontend/drawing_wizard/v2/check.ts, frontend/drawing_base/customer/send-self-sms.ts |  |
| v2-chrome.js <button> class=dws-v2-banner-btn | static/js/drawing/v2-chrome.js:33 |  | frontend/drawing_wizard/v2/chrome.ts |  |
| v2-chrome.js <button> class= | static/js/drawing/v2-chrome.js:165 |  |  |  |
| v2-left.js <button> class=dws-v2-thumb | static/js/drawing/v2-left.js:69 |  | frontend/drawing_wizard/v2/left.ts |  |
| v2-left.js <button> class=dws-v2-choose-btn | static/js/drawing/v2-left.js:95 |  | frontend/drawing_wizard/v2/left.ts |  |
| v2-left.js <div> data-slot | static/js/drawing/v2-left.js:150 |  | frontend/drawing_wizard/v2/left.ts, frontend/drawing_wizard/v2/notes.ts |  |
| v2-left.js <button> class=dws-v2-link | static/js/drawing/v2-left.js:179 |  | frontend/drawing_wizard/v2/left.ts, frontend/drawing_wizard/v2/right.ts |  |
| v2-left.js <button> class=dws-v2-bom-add 자재표 칸 넣기 | static/js/drawing/v2-left.js:196 |  | frontend/drawing_wizard/v2/left.ts |  |
| v2-notes.js <button> id | static/js/drawing/v2-notes.js:28 |  |  |  |
| v2-notes.js <input> aria-label=특이 사항 특이 사항 | static/js/drawing/v2-notes.js:120 |  | frontend/drawing_wizard/v2/notes.ts, frontend/drawing_wizard/v2/layout.ts 등 5곳 |  |
| v2-notes.js <div> data-slot=notes | static/js/drawing/v2-notes.js:139 |  | frontend/drawing_wizard/v2/notes.ts |  |
| v2-notes.js <input> aria-label=특이 사항 더하기 특이 사항 더하기 | static/js/drawing/v2-notes.js:147 |  | frontend/drawing_wizard/v2/notes.ts |  |
| v2-notes.js <input> aria-label=강조 문구 직접 쓰기 — 넣으면 단추로 남아요 강조 문구 직접 쓰기 — 넣으면 단추로 남아요 | static/js/drawing/v2-notes.js:174 |  | frontend/drawing_wizard/v2/notes.ts |  |
| v2-right.js <button> class= | static/js/drawing/v2-right.js:84 |  |  |  |
| v2-right.js <button> class=dws-v2-split | static/js/drawing/v2-right.js:116 |  | frontend/drawing_wizard/v2/right.ts |  |
| v2-right.js <button> class=dws-v2-tpl | static/js/drawing/v2-right.js:151, static/js/drawing/v2-right.js:184 |  | frontend/drawing_wizard/v2/right.ts |  |
| v2-right.js <button> class=dws-v2-link dws-v2-tpl-back 추천 틀로 돌아가기 | static/js/drawing/v2-right.js:169 |  | frontend/drawing_wizard/v2/right.ts |  |
| v2-right.js <button> class=dws-v2-seen-row | static/js/drawing/v2-right.js:242 |  | frontend/drawing_wizard/v2/right.ts |  |
| v2-right.js <button> class=dws-v2-toggle | static/js/drawing/v2-right.js:263 |  | frontend/drawing_wizard/v2/right.ts |  |
| v2-shell.js <select> id | static/js/drawing/v2-shell.js:162 |  |  |  |
| v2-size.js <input> class=dws-v2-size-range | static/js/drawing/v2-size.js:42 |  | frontend/drawing_wizard/v2/size.ts |  |
| v2-size.js <button> aria-label=주 그림 크기(고르게 때 크기 대비 %) 자동으로 | static/js/drawing/v2-size.js:46 |  |  |  |
| v2-size.js <input> class= | static/js/drawing/v2-size.js:60 |  |  |  |
| wizard-as.js <input> name=dws-as-src ' + ' | static/js/drawing/wizard-as.js:134, static/js/drawing/wizard-as.js:138 | type=radio | frontend/drawing_wizard/frame/as.ts |  |
| wizard-as.js <select> class=dws-as-src-sel | static/js/drawing/wizard-as.js:136 |  | frontend/drawing_wizard/frame/as.ts |  |
| wizard-as.js <button> data-as-close 닫기 | static/js/drawing/wizard-as.js:140 | type=button | frontend/drawing_wizard/frame/as.ts |  |
| wizard-as.js <button> data-as-make 만들기 | static/js/drawing/wizard-as.js:141 | type=button | frontend/drawing_wizard/frame/as.ts |  |
| wizard-as.js <div> aria-label=AS 시트 만들기 AS 시트 만들기 | static/js/drawing/wizard-as.js:127 |  | frontend/drawing_wizard/frame/as.ts, frontend/drawing_wizard/core/core.ts |  |
| wizard-factory.js <div> class=dsf-sel | static/js/drawing/wizard-factory.js:72 |  | frontend/drawing_wizard/frame/factory.ts, frontend/drawing_base/fix/hotfix-factory-pick.ts | 누르기 drawing_workbench_board |
| wizard-factory.js <button> data-fac | static/js/drawing/wizard-factory.js:77 |  | frontend/drawing_wizard/frame/factory.ts, frontend/drawing_base/fix/hotfix-factory-pick.ts | 누르기 drawing_workbench_board |
| wizard-factory.js <button> id=dsf-fold 공장 지정 | static/js/drawing/wizard-factory.js:102 |  | frontend/drawing_wizard/frame/factory.ts |  |
| wizard-toast.js <dialog> class= showModal)이 열린 채 뜬 * 알림('다른 사람이 먼저 규칙을 고 | static/js/drawing/wizard-toast.js:6 |  |  |  |
| wizard.js <dialog> class= showModal — 계산 규칙 창·버전 기록·변경 메모·자동 채움·자동 | static/js/drawing/wizard.js:2056 |  | frontend/drawing_wizard/core/menus.ts, frontend/drawing_wizard/bom/rules-dialog.ts 등 11곳 |  |
| wizard.js <button> class= 이므로 버튼 중첩 금지 → span + stopPropagation) v | static/js/drawing/wizard.js:4393 |  |  |  |
| wizard.js <button> class= ) 안에 입력 칸을 넣으면 브라우저마다 Space·클릭이 단추로 새서, | static/js/drawing/wizard.js:4678 |  |  |  |
| wizard.js <button> data-logo | static/js/drawing/wizard.js:800 |  | frontend/drawing_wizard/core/logo.ts |  |
| wizard.js <input> class= | static/js/drawing/wizard.js:836, static/js/drawing/wizard.js:3234, static/js/drawing/wizard.js:6493, static/js/drawing/wizard.js:7035, static/js/drawing/wizard.js:7049, static/js/foms/wizard.js:788, static/js/foms/wizard.js:1251 |  |  |  |
| wizard.js <button> class=dws-mt-btn dws-pbadge-ok 맞음 | static/js/drawing/wizard.js:1996 |  | frontend/drawing_wizard/core/part-pick.ts |  |
| wizard.js <select> class= | static/js/drawing/wizard.js:2527, static/js/drawing/wizard.js:2720, static/js/drawing/wizard.js:4189, static/js/drawing/wizard.js:4600, static/js/drawing/wizard.js:5481, static/js/drawing/wizard.js:6404, static/js/drawing/wizard.js:6705 |  |  |  |
| wizard.js <button> data-product-index | static/js/drawing/wizard.js:4114 |  | frontend/drawing_wizard/core/side-lists.ts |  |
| wizard.js <button> class=dws-photo | static/js/drawing/wizard.js:4255 |  | frontend/drawing_wizard/core/side-lists.ts |  |
| wizard.js <button> class=dws-pending-item | static/js/drawing/wizard.js:4378 |  | frontend/drawing_wizard/core/pending.ts |  |
| wizard.js <button> class=dws-tab | static/js/drawing/wizard.js:4551 |  | frontend/drawing_wizard/core/tabs.ts |  |
| wizard.js <button> class=dws-tab-add + 시트 | static/js/drawing/wizard.js:4577 |  | frontend/drawing_wizard/core/tabs.ts |  |
| wizard.js <input> aria-label=시트 이름 시트 이름 | static/js/drawing/wizard.js:4683 |  | frontend/drawing_wizard/core/part-pick.ts, frontend/drawing_wizard/core/part-split.ts 등 6곳 |  |
| wizard.js <button> class=dws-toast-undo-btn 되돌리기 | static/js/drawing/wizard.js:4778 |  | frontend/drawing_wizard/core/tab-delete.ts |  |
| wizard.js <div> class=dws-toast dws-toast-error | static/js/drawing/wizard.js:4924 |  | frontend/drawing_wizard/core/toast.ts |  |
| wizard.js <button> class=dws-toast-retry 다시 시도 | static/js/drawing/wizard.js:4937 |  | frontend/drawing_wizard/core/toast.ts |  |
| wizard.js <button> aria-label=닫기 × | static/js/drawing/wizard.js:4944 |  |  |  |
| wizard.js <button> data-preset | static/js/drawing/wizard.js:4979 |  | frontend/drawing_wizard/core/preset-menu.ts |  |
| wizard.js <button> class=dws-menu-item dws-preset-ins | static/js/drawing/wizard.js:4991, static/js/drawing/wizard.js:5113 |  | frontend/drawing_wizard/core/edit-toolbar.ts, frontend/drawing_wizard/core/preset-menu.ts |  |
| wizard.js <button> aria-label=프리셋 삭제 × | static/js/drawing/wizard.js:4999 |  |  |  |
| wizard.js <button> class=dws-menu-item dws-preset-add + 현재 텍스트를 프리셋으로 저장 | static/js/drawing/wizard.js:5015 |  | frontend/drawing_wizard/core/preset-menu.ts |  |
| wizard.js <button> class=dws-menu-item | static/js/drawing/wizard.js:5105 |  | frontend/drawing_wizard/core/edit-toolbar.ts, frontend/drawing_wizard/core/preset-menu.ts |  |
| wizard.js <a> class= | static/js/drawing/wizard.js:5998, static/js/drawing/wizard.js:6222 |  |  |  |
| wizard.js <button> class=dws-btn dws-version-restore 새 시트로 복원 | static/js/drawing/wizard.js:6299 |  | frontend/drawing_wizard/core/versions.ts |  |
| workbench-board-actions.js <input> class= | static/js/drawing/workbench-board-actions.js:108 |  | frontend/drawing_workbench/list/board-actions.ts | 시험 tests/frontend/drawing_workbench/board-press.test.ts |
| workbench-board-as-search.js <a> class=b4-as-it | static/js/drawing/workbench-board-as-search.js:47 |  | frontend/drawing_workbench/list/board-as-search.ts | 누르기 drawing_workbench_board |
| workbench-board-as-search.js <span> data-b4-as-bound=1 AS 도면 진행 중 | static/js/drawing/workbench-board-as-search.js:52 |  | frontend/drawing_workbench/list/board-as-search.ts | 시험 tests/frontend/drawing_workbench/board-as-search.test.ts |
| workbench-board-as-search.js <input> class= | static/js/drawing/workbench-board-as-search.js:111 |  | frontend/drawing_workbench/list/board-as-search.ts | 시험 tests/frontend/drawing_workbench/board-as-search.test.ts |
| workbench-board-render.js <a> data-a= + id + 상세 보기 | static/js/drawing/workbench-board-render.js:65 |  | frontend/drawing_workbench/list/board-render.ts | 누르기 drawing_workbench_board |
| workbench-board-render.js <button> data-assign= + id + 도면 담당자 지정 | static/js/drawing/workbench-board-render.js:67 | type=button | frontend/drawing_workbench/list/board-render.ts | 누르기 drawing_workbench_board |
| workbench-board-render.js <a> data-a= + id + 최종 도면 고치기 | static/js/drawing/workbench-board-render.js:75 |  | frontend/drawing_workbench/list/board-render.ts | 누르기 drawing_workbench_board |
| workbench-board-render.js <a> data-a= + id + ' + label + ' | static/js/drawing/workbench-board-render.js:76 |  | frontend/drawing_workbench/list/board-render.ts | 누르기 drawing_workbench_board |
| workbench-board-render.js <a> data-a= + id + 작업 열기 | static/js/drawing/workbench-board-render.js:78 |  | frontend/drawing_workbench/list/board-render.ts | 누르기 drawing_workbench_board |
| workbench-board-render.js <button> data-day= + id + ' + ' | static/js/drawing/workbench-board-render.js:91 | type=button | frontend/drawing_workbench/list/board-render.ts | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench-board-render.js <button> data-o4= + Number(r.id) + ' + ' | static/js/drawing/workbench-board-render.js:139 | type=button | frontend/drawing_workbench/list/board-render.ts | 누르기 drawing_workbench_board |
| workbench-board-render.js <button> data-b4-prodonly 생산 중 주문만 보기 | static/js/drawing/workbench-board-render.js:169 | type=button | frontend/drawing_workbench/list/board-render.ts | 시험 tests/frontend/drawing_workbench/board-same.test.ts |
| workbench-dashboard.js <input> class=form-check-input flex-shrink-0 | static/js/drawing/workbench-dashboard.js:23 |  | frontend/drawing_workbench/list/assign.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-drawing-fix.js <dialog> class= (맨 위 층) — 모양은 D2 보내기 전 확인 창과 같은 dfx-dial | static/js/drawing/workbench-drawing-fix.js:9 |  |  |  |
| workbench-drawing-fix.js <dialog> class= 가 없는 옛 브라우저는 window.confirm. */ function | static/js/drawing/workbench-drawing-fix.js:31 |  |  |  |
| workbench-drawing-fix.js <dialog> class=dfx-dialog dwp-dialog | static/js/drawing/workbench-drawing-fix.js:34 |  | frontend/drawing_detail/cards/fix.ts |  |
| workbench-drawing-fix.js <button> class=dfx-btn dfx-btn--cancel | static/js/drawing/workbench-drawing-fix.js:44 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_detail/cards/fix.ts |  |
| workbench-drawing-fix.js <button> class=dfx-btn | static/js/drawing/workbench-drawing-fix.js:45 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_detail/cards/fix.ts |  |
| workbench-factory-request.js <dialog> class= (맨 위 층) — 모양은 D2 · D3 확인 창과 같은 dfx-dialo | static/js/drawing/workbench-factory-request.js:10 |  |  |  |
| workbench-factory-request.js <dialog> aria-label=요청 반려 요청 반려 | static/js/drawing/workbench-factory-request.js:57 |  |  |  |
| workbench-factory-request.js <textarea> class=dfr-note-input | static/js/drawing/workbench-factory-request.js:64 |  |  |  |
| workbench-factory-request.js <button> class=dfx-btn dfx-btn--cancel 취소 | static/js/drawing/workbench-factory-request.js:74 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_detail/cards/fix.ts |  |
| workbench-factory-request.js <button> class=dfx-btn dwp-btn--stop 요청 반려 | static/js/drawing/workbench-factory-request.js:75 |  | frontend/drawing_detail/cards/fix.ts |  |
| workbench-factory-request.js <input> class= | static/js/drawing/workbench-factory-request.js:83 |  |  |  |
| workbench-request-drawer.js <button> data-dwrd-open= + esc(it.id) + 작업실에서 열기 → | static/js/drawing/workbench-request-drawer.js:113 | type=button | frontend/drawing_base/request_drawer/cards.ts | 누르기 drawing_workbench_board |
| workbench-request-drawer.js <button> data-dwrd-dismiss= + esc(it.id) + 확인 | static/js/drawing/workbench-request-drawer.js:114 | type=button | frontend/drawing_base/request_drawer/cards.ts | 누르기 drawing_workbench_board |
| workbench-request-drawer.js <a> href= + esc(it.pen.url) + ' + ' | static/js/drawing/workbench-request-drawer.js:118 |  | frontend/drawing_base/request_drawer/cards.ts |  |
| workbench-request-drawer.js <button> data-dwrd-src= + k + ' + (k === 'all' ? '전체' : k === 'done' ? | static/js/drawing/workbench-request-drawer.js:164 | type=button | frontend/drawing_base/request_drawer/drawer.ts | 누르기 drawing_workbench_board |
| workbench-transfer-fix.js <input> id | static/js/drawing/workbench-transfer-fix.js:181 |  |  |  |
| drawing-customer-send.js <div> class=erp-pro-toast ✓ | static/js/foms/drawing-customer-send.js:174 |  | frontend/drawing_base/customer/send.ts |  |
| drawing-customer-send.js <input> class= | static/js/foms/drawing-customer-send.js:284 |  |  |  |
| drawing-ok-scope.js <div> class=dw-ok-seg | static/js/foms/drawing-ok-scope.js:60 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-ok-scope.js <button> data-ok-set | static/js/foms/drawing-ok-scope.js:64 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-ok-scope.js <button> data-ok-reason | static/js/foms/drawing-ok-scope.js:78 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-ok-scope.js <input> id=dw-ok-cancel-note- | static/js/foms/drawing-ok-scope.js:86 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-ok-scope.js <input> id=dw-ok-final- | static/js/foms/drawing-ok-scope.js:104 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-ok-scope.js <input> class= | static/js/foms/drawing-ok-scope.js:187 |  |  |  |
| drawing-remove-one.js <button> data-bs-dismiss=modal 닫기 | static/js/foms/drawing-remove-one.js:23 | type=button | frontend/drawing_base/items/remove-one.ts, templates/drawing_base/customer_send_modal.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| drawing-remove-one.js <textarea> id=dwRemoveOneReason | static/js/foms/drawing-remove-one.js:30 |  | frontend/drawing_base/items/remove-one.ts |  |
| drawing-remove-one.js <button> data-bs-dismiss=modal 취소 | static/js/foms/drawing-remove-one.js:35 | type=button | frontend/drawing_base/items/remove-one.ts, templates/drawing_base/workbench_customer_send_modals.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| drawing-remove-one.js <button> data-dw-remove-submit 빼기 | static/js/foms/drawing-remove-one.js:36 | type=button | frontend/drawing_base/items/remove-one.ts |  |
| drawing-remove-one.js <input> class= | static/js/foms/drawing-remove-one.js:53 |  |  |  |
| drawing-revision-edit.js <input> id=dw-edit-keep- | static/js/foms/drawing-revision-edit.js:58 |  | frontend/drawing_base/customer/revision-edit.ts |  |
| foms-drawing-alert.js <button> data-role=ack 확인했습니다 | static/js/foms/foms-drawing-alert.js:97 | type=button |  |  |
| foms-drawing-alert.js <a> data-role=open 작업실에서 열기 | static/js/foms/foms-drawing-alert.js:98 |  |  |  |
| foms-drawing-alert.js <a> data-role=open ' + openLabel + ' | static/js/foms/foms-drawing-alert.js:267 |  |  |  |
| foms-drawing-alert.js <button> data-role=close 닫기 | static/js/foms/foms-drawing-alert.js:268 | type=button |  |  |
| foms-drawing-alert.js <div> id | static/js/foms/foms-drawing-alert.js:83 |  |  |  |
| tablet-drawing-gallery.js <button> data-foms-drawing-select-assign 일괄 배정 | static/js/foms/tablet-drawing-gallery.js:197 | type=button | frontend/drawing_workbench/list/tablet-gallery-pick.ts | 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js <button> data-foms-drawing-select-clear 선택 해제 | static/js/foms/tablet-drawing-gallery.js:198 | type=button | frontend/drawing_workbench/list/tablet-gallery-pick.ts | 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js <a> class= — 안드/데스크톱 우클릭 콜아웃 차단; iOS 콜아웃은 CSS). doc | static/js/foms/tablet-drawing-gallery.js:372 |  |  |  |
| tablet-drawing-gallery.js <div> aria-label=도면 선택 작업 도면 선택 작업 | static/js/foms/tablet-drawing-gallery.js:190 |  | frontend/drawing_workbench/list/tablet-gallery-pick.ts | 누르기 drawing_workbench_hand |
| tablet-drawing-review.js <a> class= 라 네비 차단 책임이 여기 있다 * (tablet-side-sheet.j | static/js/foms/tablet-drawing-review.js:26 |  |  |  |
| tablet-drawing-review.js <a> class= 네비 차단 + 사이드 시트 열기 차단(책임이 side-sheet 에서 이 | static/js/foms/tablet-drawing-review.js:513 |  |  |  |
| tablet-drawing-review.js <button> class= | static/js/foms/tablet-drawing-review.js:169 |  |  |  |
| tablet-drawing-review.js <div> data-viewer-extra | static/js/foms/tablet-drawing-review.js:184, static/js/foms/tablet-drawing-review.js:229 |  | frontend/drawing_workbench/list/tablet-review-bar.ts | 누르기 drawing_workbench_hand |
| tablet-drawing-review.js <textarea> class=foms-viewer-actions__note | static/js/foms/tablet-drawing-review.js:258 |  | frontend/drawing_workbench/list/tablet-review-bar.ts | 누르기 drawing_workbench_hand |
| tablet-drawing-review.js <div> class=foms-viewer-actions__row | static/js/foms/tablet-drawing-review.js:263 |  | frontend/drawing_workbench/list/tablet-review-bar.ts | 누르기 drawing_workbench_hand |
| tablet-drawing-review.js <button> aria-label=안내 닫기 × | static/js/foms/tablet-drawing-review.js:486 |  |  |  |
| wizard-attachments.js <button> data-attachment-index | static/js/foms/wizard-attachments.js:33 |  |  |  |
| wizard-enrich.js <input> class= | static/js/foms/wizard-enrich.js:34, static/js/foms/wizard-enrich.js:60, static/js/foms/wizard-enrich.js:64, static/js/foms/wizard-enrich.js:135, static/js/foms/wizard-enrich.js:142, static/js/foms/wizard-enrich.js:145, static/js/foms/wizard-enrich.js:163 |  |  |  |
| wizard-same-customer.js <a> class= | static/js/foms/wizard-same-customer.js:81 |  |  |  |
| erp-dashboard-drawing.js <input> class=form-check-input flex-shrink-0 | static/js/orders/dashboard/erp-dashboard-drawing.js:177 |  | frontend/drawing_workbench/list/assign.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| erp-as-drawing-panel.js <a> class= | static/js/orders/erp-as-drawing-panel.js:51 |  |  |  |
| erp-as-drawing-panel.js <button> data-erp-as-act=confirm 확인했어요 | static/js/orders/erp-as-drawing-panel.js:98 |  |  |  |
| erp-as-drawing-panel.js <button> data-erp-as-act=revision-open 고쳐 주세요 | static/js/orders/erp-as-drawing-panel.js:101 |  |  |  |
| erp-as-drawing-panel.js <a> class=btn btn-sm btn-outline-secondary 도면 작업실에서 보기 | static/js/orders/erp-as-drawing-panel.js:107 |  | templates/drawing_base/customer_send_modal.html, templates/drawing_base/workbench_item_cancel_modal.html 등 3곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| erp-as-drawing-panel.js <div> data-erp-as-revision-form | static/js/orders/erp-as-drawing-panel.js:113 |  |  |  |
| erp-as-drawing-panel.js <textarea> id=erp-as-revision-reason | static/js/orders/erp-as-drawing-panel.js:117 |  |  |  |
| erp-as-drawing-panel.js <button> data-erp-as-act=revision 고쳐 달라고 보내기 | static/js/orders/erp-as-drawing-panel.js:121 |  |  |  |
| erp-as-drawing-panel.js <div> data-erp-as-status | static/js/orders/erp-as-drawing-panel.js:129 |  |  |  |
| foms-production-drawing-request.js <button> data-pp-rq-no | static/js/production/foms-production-drawing-request.js:65 |  |  |  |
| foms-production-pen-owners.js <button> data-pp-show | static/js/production/foms-production-pen-owners.js:51 |  |  |  |
| foms-production-pen-owners.js <span> data-pp-ptag | static/js/production/foms-production-pen-owners.js:93 |  |  |  |
| foms-production-pen-rec.js <button> class=pp-pb | static/js/production/foms-production-pen-rec.js:47 |  |  |  |
| foms-production-pen-rec.js <span> data-pp-rec | static/js/production/foms-production-pen-rec.js:63 |  |  |  |
| foms-production-pen-touch.js <div> data-pp-pendbg | static/js/production/foms-production-pen-touch.js:228 |  |  |  |
| password_reset_request.html <form> class= | templates/auth/password_reset_request.html:29 |  |  |  |
| password_reset_request.html <input> id=username | templates/auth/password_reset_request.html:32 | type=text |  |  |
| password_reset_request.html <button> class=btn btn-primary 재설정 요청 | templates/auth/password_reset_request.html:36 | type=submit | templates/drawing_base/customer_send_modal.html, templates/drawing_base/workbench_customer_send_modals.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| password_reset_request.html <a> href={{ url_for('auth.login') }} 로그인으로 돌아가기 | templates/auth/password_reset_request.html:40 |  |  |  |
| agent_note.html <a> href=/erp/drawing-workbench/{{ side.order }} 주문 #{{ side.order }} | templates/drawing/agent_note.html:59 |  | templates/drawing_agent/agent_note.html | 화면 drawing_agent_screens |
| agent_note.html <button> data-choice={{ key }} {{ text }} | templates/drawing/agent_note.html:67 | type=button | templates/drawing_agent/agent_note.html | 화면 drawing_agent_screens |
| _mobile_filter_drawer.html <button> data-bs-dismiss=offcanvas 닫기 | templates/drawing/partials/_mobile_filter_drawer.html:10 | type=button | templates/drawing_workbench/_mobile_filter_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| _mobile_filter_drawer.html <form> class=erp-drawing-mobile-filter-form | templates/drawing/partials/_mobile_filter_drawer.html:13 |  | templates/drawing_workbench/_mobile_filter_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| _mobile_filter_drawer.html <select> id=erp-drawing-filter-status | templates/drawing/partials/_mobile_filter_drawer.html:16 |  | templates/drawing_workbench/_mobile_filter_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| _mobile_filter_drawer.html <input> id=erp-drawing-filter-assignee | templates/drawing/partials/_mobile_filter_drawer.html:27 | type=text | templates/drawing_workbench/_mobile_filter_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| _mobile_filter_drawer.html <input> name=mine | templates/drawing/partials/_mobile_filter_drawer.html:38 | type=checkbox | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/tablet_gallery_body.html 등 3곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| _mobile_filter_drawer.html <input> name=unread | templates/drawing/partials/_mobile_filter_drawer.html:42 | type=checkbox | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/workbench_dashboard_filters.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| _mobile_filter_drawer.html <input> name=due_today | templates/drawing/partials/_mobile_filter_drawer.html:46 | type=checkbox | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/workbench_dashboard_filters.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| _mobile_filter_drawer.html <input> name=q | templates/drawing/partials/_mobile_filter_drawer.html:51 | type=hidden | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/drawing_mobile_controls.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| _mobile_filter_drawer.html <button> class=btn btn-primary 적용 | templates/drawing/partials/_mobile_filter_drawer.html:54 | type=submit | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_base/customer_send_modal.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| _mobile_filter_drawer.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_dashboard') }} 초기화 | templates/drawing/partials/_mobile_filter_drawer.html:55 |  | templates/drawing_workbench/_mobile_filter_drawer.html | 시험 tests/areas/drawing_workbench/test_same_r3f_html.py |
| drawing_mobile_controls.html <form> class=erp-drawing-mobile-controls__search | templates/drawing/partials/drawing_mobile_controls.html:4 |  | templates/drawing_workbench/drawing_mobile_controls.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| drawing_mobile_controls.html <input> id=erp-drawing-mobile-q | templates/drawing/partials/drawing_mobile_controls.html:6 | type=search | templates/drawing_workbench/drawing_mobile_controls.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| drawing_mobile_controls.html <button> aria-label=검색 검색 | templates/drawing/partials/drawing_mobile_controls.html:15 | type=submit | templates/drawing_workbench/drawing_mobile_controls.html, templates/drawing_workbench/tablet_gallery_body.html 등 3곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| drawing_mobile_controls.html <button> data-bs-toggle=offcanvas 필터 열기 | templates/drawing/partials/drawing_mobile_controls.html:19 | type=button | templates/drawing_workbench/drawing_mobile_controls.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| drawing_mobile_controls.html <a> href={{ _dw_base }}?{{ _dw_qs[1:] }} 전체 {{ stats.total }} | templates/drawing/partials/drawing_mobile_controls.html:36 |  | templates/drawing_workbench/drawing_mobile_controls.html | 시험 tests/areas/drawing_workbench/test_same_r3f_html.py |
| drawing_mobile_controls.html <a> href={{ _dw_base }}?status=WAITING{{ _dw_qs }} 대기중 {{ stats.WAITING }} | templates/drawing/partials/drawing_mobile_controls.html:37 |  | templates/drawing_workbench/drawing_mobile_controls.html | 시험 tests/areas/drawing_workbench/test_same_r3f_html.py |
| drawing_mobile_controls.html <a> href={{ _dw_base }}?status=IN_PROGRESS{{ _dw_qs }} 작업중 {{ stats.IN_PROGRESS }} | templates/drawing/partials/drawing_mobile_controls.html:38 |  | templates/drawing_workbench/drawing_mobile_controls.html | 시험 tests/areas/drawing_workbench/test_same_r3f_html.py |
| drawing_mobile_controls.html <a> href={{ _dw_base }}?status=RETURNED{{ _dw_qs }} 수정요청 {{ stats.RETURNED }} | templates/drawing/partials/drawing_mobile_controls.html:39 |  | templates/drawing_workbench/drawing_mobile_controls.html | 시험 tests/areas/drawing_workbench/test_same_r3f_html.py |
| drawing_mobile_controls.html <a> href={{ _dw_base }}?due_today=1{{ _dw_qs }} 지연 {{ stats.overdue }} | templates/drawing/partials/drawing_mobile_controls.html:40 |  | templates/drawing_workbench/drawing_mobile_controls.html | 시험 tests/areas/drawing_workbench/test_same_r3f_html.py |
| drawing_mobile_controls.html <a> href={{ _dw_base }}?unread=1{{ _dw_qs }} 미확인 {{ stats.unread }} | templates/drawing/partials/drawing_mobile_controls.html:41 |  | templates/drawing_workbench/drawing_mobile_controls.html | 시험 tests/areas/drawing_workbench/test_same_r3f_html.py |
| drawing_mobile_controls.html <a> data-chip=transferred 확정 대기 {{ stats.TRANSFERRED }} | templates/drawing/partials/drawing_mobile_controls.html:44 |  | templates/drawing_workbench/drawing_mobile_controls.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| drawing_mobile_controls.html <a> data-chip=handover-wait 최종 도면 기다림 {{ stats.HANDOVER_WAIT¦default | templates/drawing/partials/drawing_mobile_controls.html:45 |  | templates/drawing_workbench/drawing_mobile_controls.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| drawing_mobile_controls.html <a> data-chip=production 생산 중 {{ stats.PRODUCTION¦default(0) }} | templates/drawing/partials/drawing_mobile_controls.html:46 |  | templates/drawing_workbench/drawing_mobile_controls.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| drawing_mobile_v2_gallery.html <button> data-foms-lightbox-src={{ card.url }} {{ card.label }} | templates/drawing/partials/drawing_mobile_v2_gallery.html:20 | type=button |  |  |
| drawing_mobile_v2_gallery.html <a> data-share-card-save {{ card.label }} 저장 | templates/drawing/partials/drawing_mobile_v2_gallery.html:32 |  |  |  |
| sheet_factory_macros.html <button> data-fac=1 1공장 | templates/drawing/partials/sheet_factory_macros.html:8, templates/drawing/partials/sheet_factory_macros.html:16 | type=button | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_wizard/frame/factory.ts | 누르기 drawing_workbench_board |
| sheet_factory_macros.html <button> data-fac=2 2공장 | templates/drawing/partials/sheet_factory_macros.html:8, templates/drawing/partials/sheet_factory_macros.html:16 | type=button | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_wizard/frame/factory.ts | 누르기 drawing_workbench_board |
| tablet_gallery_body.html <button> data-foms-gallery-size=sm 작게 | templates/drawing/partials/tablet_gallery_body.html:30 | type=button | frontend/drawing_workbench/list/tablet-gallery-size.ts, templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <button> data-foms-gallery-size=md 보통 | templates/drawing/partials/tablet_gallery_body.html:31 | type=button | frontend/drawing_workbench/list/tablet-gallery-size.ts, templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <button> data-foms-gallery-size=lg 크게 | templates/drawing/partials/tablet_gallery_body.html:32 | type=button | frontend/drawing_workbench/list/tablet-gallery-size.ts, templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <button> data-foms-drawing-bulk-assign | templates/drawing/partials/tablet_gallery_body.html:34 | type=button | templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_wizard', order_id=rows[0].id) }} 도면 마법사 | templates/drawing/partials/tablet_gallery_body.html:38 |  | templates/drawing_workbench/tablet_gallery_body.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| tablet_gallery_body.html <button> class=foms-drawing-workshop__btn foms-drawing-workshop__btn--primary 도면 마법사 | templates/drawing/partials/tablet_gallery_body.html:44 | type=button | templates/drawing_workbench/tablet_gallery_body.html | 누르기 drawing_workbench_hand |
| tablet_gallery_body.html <form> class=foms-drawing-workshop__filters | templates/drawing/partials/tablet_gallery_body.html:52 |  | templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <input> name=status | templates/drawing/partials/tablet_gallery_body.html:53 | type=hidden | templates/drawing_workbench/tablet_gallery_body.html, templates/drawing_workbench/_mobile_filter_drawer.html 등 3곳 | 누르기 drawing_workbench_hand |
| tablet_gallery_body.html <input> name=mine | templates/drawing/partials/tablet_gallery_body.html:54 | type=hidden | templates/drawing_workbench/tablet_gallery_body.html, templates/drawing_workbench/_mobile_filter_drawer.html 등 3곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <select> name=sort aria-label=정렬 정렬 | templates/drawing/partials/tablet_gallery_body.html:55 |  | templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <input> name=dday3 | templates/drawing/partials/tablet_gallery_body.html:62 | type=checkbox | templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <input> name=pending | templates/drawing/partials/tablet_gallery_body.html:66 | type=checkbox | templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <input> name=q | templates/drawing/partials/tablet_gallery_body.html:69 | type=search | templates/drawing_workbench/tablet_gallery_body.html, frontend/drawing_base/items/remove-one.ts 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <button> aria-label=검색 검색 | templates/drawing/partials/tablet_gallery_body.html:71 | type=submit | templates/drawing_workbench/tablet_gallery_body.html, templates/drawing_workbench/drawing_mobile_controls.html 등 3곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <a> href={{ _dw_base }} | templates/drawing/partials/tablet_gallery_body.html:74 |  | templates/drawing_workbench/tablet_gallery_body.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| tablet_gallery_body.html <a> href={{ _dw_base }}?{{ _dw_q[1:] }} | templates/drawing/partials/tablet_gallery_body.html:81 |  | templates/drawing_workbench/tablet_gallery_body.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| tablet_gallery_body.html <a> href={{ _dw_base }}?dday3=1{{ _dw_q }} | templates/drawing/partials/tablet_gallery_body.html:85 |  | templates/drawing_workbench/tablet_gallery_body.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| tablet_gallery_body.html <a> href={{ _dw_base }}?pending=1{{ _dw_q }} | templates/drawing/partials/tablet_gallery_body.html:89 |  | templates/drawing_workbench/tablet_gallery_body.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| tablet_gallery_body.html <a> href={{ _dw_base }}?status=RETURNED{{ _dw_q }} | templates/drawing/partials/tablet_gallery_body.html:93 |  | templates/drawing_workbench/tablet_gallery_body.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| tablet_gallery_body.html <a> data-order-id={{ r.id }} {{ r.customer_name }} 관리 시트 열기 | templates/drawing/partials/tablet_gallery_body.html:111 |  | templates/drawing_workbench/tablet_gallery_body.html, frontend/drawing_workbench/list/tablet-review-bar.ts 등 13곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_gallery_body.html <a> href=?{{ wb.build_page_url(pagination.page + 1) }} | templates/drawing/partials/tablet_gallery_body.html:163 |  | frontend/drawing_agent/note/main.ts, templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_sheet_body.html <a> href={{ detail_url }} 원 주문 열기 | templates/drawing/partials/tablet_sheet_body.html:21 |  | templates/drawing_workbench/tablet_sheet_body.html | 시험 tests/areas/drawing_workbench/test_same_tablet_sheet.py |
| tablet_sheet_body.html <textarea> id=dw-sheet-fix-note | templates/drawing/partials/tablet_sheet_body.html:96 |  | templates/drawing_workbench/tablet_sheet_body.html | 시험 tests/areas/drawing_workbench/test_same_tablet_sheet.py |
| tablet_sheet_body.html <button> data-foms-drawing-transfer 전달할 저장 시트가 없습니다 | templates/drawing/partials/tablet_sheet_body.html:104 | type=button | templates/drawing_workbench/tablet_sheet_body.html | 시험 tests/areas/drawing_workbench/test_same_tablet_sheet.py |
| tablet_sheet_body.html <a> href={{ wizard_url }} 마법사 열기 | templates/drawing/partials/tablet_sheet_body.html:114 |  | templates/drawing_workbench/tablet_sheet_body.html | 시험 tests/areas/drawing_workbench/test_same_tablet_sheet.py |
| wizard_v2_canvas.html <button> id=dws-v2-drop | templates/drawing/partials/wizard_v2_canvas.html:2 | type=button |  |  |
| wizard_v2_canvas.html <select> id=dws-v2-zoom | templates/drawing/partials/wizard_v2_canvas.html:14 |  |  |  |
| wizard_v2_left.html <button> data-v2-tab=products 제품 | templates/drawing/partials/wizard_v2_left.html:5 | type=button |  |  |
| wizard_v2_left.html <button> data-v2-tab=slots 그림 | templates/drawing/partials/wizard_v2_left.html:6 | type=button |  |  |
| wizard_v2_left.html <button> data-v2-tab=photos 실측 사진 | templates/drawing/partials/wizard_v2_left.html:7 | type=button |  |  |
| wizard_v2_left.html <select> id=dws-v2-kind | templates/drawing/partials/wizard_v2_left.html:14 |  |  |  |
| wizard_v2_right.html <button> id=dws-v2-detail-toggle 자세히 ▸ | templates/drawing/partials/wizard_v2_right.html:19 | type=button |  |  |
| wizard_v2_right.html <button> id=dws-v2-relayout 다시 자동 배치 | templates/drawing/partials/wizard_v2_right.html:30 | type=button |  |  |
| wizard_v2_right.html <button> id=dws-v2-unpin 고정 풀고 모두 다시 | templates/drawing/partials/wizard_v2_right.html:31 | type=button |  |  |
| workbench_as_card.html <a> href={{ f.view_url }} | templates/drawing/partials/workbench_as_card.html:27 |  |  |  |
| workbench_as_card.html <button> data-dw-as-file-drop={{ s.id }} 빼기 | templates/drawing/partials/workbench_as_card.html:36 | type=button |  |  |
| workbench_as_card.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_wizard', order_id=order.id) }} AS 도면 그리기 | templates/drawing/partials/workbench_as_card.html:43 |  |  |  |
| workbench_as_card.html <button> data-dw-as-file-pick 도면 파일 올리기 | templates/drawing/partials/workbench_as_card.html:46 | type=button |  |  |
| workbench_as_card.html <input> data-dw-as-file-input | templates/drawing/partials/workbench_as_card.html:47 | type=file |  |  |
| workbench_as_card.html <button> data-dw-as-act=transfer AS 도면 보내기 ( | templates/drawing/partials/workbench_as_card.html:51 | type=button |  |  |
| workbench_as_card.html <button> class=btn btn-sm btn-success AS 도면 보내기 ({{ cur.files¦length }}장) | templates/drawing/partials/workbench_as_card.html:53 | type=button |  |  |
| workbench_as_card.html <button> data-dw-as-act=confirm | templates/drawing/partials/workbench_as_card.html:56 | type=button |  |  |
| workbench_as_card.html <button> data-dw-as-act=revision-open | templates/drawing/partials/workbench_as_card.html:57 | type=button |  |  |
| workbench_as_card.html <button> data-dw-as-act=room 채널톡 도면방에 [AS] 보내기 | templates/drawing/partials/workbench_as_card.html:60 | type=button |  |  |
| workbench_as_card.html <button> data-dw-as-act=channel 채널톡 AS방에 접수 올리기 | templates/drawing/partials/workbench_as_card.html:63 | type=button |  |  |
| workbench_as_card.html <button> data-dw-as-act=cancel AS 도면 그만두기 | templates/drawing/partials/workbench_as_card.html:66 | type=button |  |  |
| workbench_as_card.html <textarea> id=dw-as-revision-reason | templates/drawing/partials/workbench_as_card.html:84 |  |  |  |
| workbench_as_card.html <button> data-dw-as-act=revision 고쳐 달라고 보내기 | templates/drawing/partials/workbench_as_card.html:85 | type=button |  |  |
| workbench_as_card.html <form> data-dw-as-start-form | templates/drawing/partials/workbench_as_card.html:95 |  |  |  |
| workbench_as_card.html <textarea> id=dw-as-content | templates/drawing/partials/workbench_as_card.html:103 |  |  |  |
| workbench_as_card.html <input> id=dw-as-photos | templates/drawing/partials/workbench_as_card.html:105 | type=file |  |  |
| workbench_as_card.html <input> id=dw-as-memo | templates/drawing/partials/workbench_as_card.html:108 |  |  |  |
| workbench_as_card.html <input> id=dw-as-channel | templates/drawing/partials/workbench_as_card.html:111 | type=checkbox |  |  |
| workbench_as_card.html <button> class=btn btn-sm btn-primary {{ '시작하기' if asd.open_as else '접수하고 시작' | templates/drawing/partials/workbench_as_card.html:115 | type=submit | templates/drawing_workbench/workbench_dashboard_table.html, templates/drawing_base/customer_send_modal.html | 화면 drawing_workbench_screens, 누르기 drawing_workbench_board |
| workbench_as_card.html <button> data-dw-as-start-close 닫기 | templates/drawing/partials/workbench_as_card.html:116 | type=button |  |  |
| workbench_as_card.html <a> href={{ m.view_url }} aria-label={{ m.filename }} 동영상 보기 {{ m.filename }} 동영상 보기 | templates/drawing/partials/workbench_as_card.html:132 |  |  |  |
| workbench_as_card.html <button> data-dw-as-media={{ m.viewer_index }} {{ m.filename }} 크게 보기 | templates/drawing/partials/workbench_as_card.html:135 | type=button |  |  |
| workbench_as_card.html <summary> class=small 지난 AS 도면 {{ asd.past¦length }}개 | templates/drawing/partials/workbench_as_card.html:148 |  | frontend/drawing_detail/cards/as-start.ts, frontend/drawing_wizard/frame/as.ts 등 26곳 |  |
| workbench_as_card.html <a> href={{ f.view_url }} {{ f.name }} | templates/drawing/partials/workbench_as_card.html:152 |  |  |  |
| workbench_board_b4.html <button> data-b4-mine 내 할 일만 | templates/drawing/partials/workbench_board_b4.html:12 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <input> data-b4-q 고객 · 주문번호 찾기 | templates/drawing/partials/workbench_board_b4.html:14 | type=search | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <button> data-st2=WAITING 대기중 | templates/drawing/partials/workbench_board_b4.html:18 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <button> data-st2=IN_PROGRESS 작업중 | templates/drawing/partials/workbench_board_b4.html:19 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <button> data-st2=RETURNED 수정 요청됨 | templates/drawing/partials/workbench_board_b4.html:20 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <button> data-st2=TRANSFERRED 확정 대기 | templates/drawing/partials/workbench_board_b4.html:21 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <button> data-st2=FINAL_WAIT 최종 도면 기다림 | templates/drawing/partials/workbench_board_b4.html:22 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <button> data-st2=PRODUCTION 생산 중 | templates/drawing/partials/workbench_board_b4.html:23 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <summary> class=b2-st b4-remake 재시공 접수 | templates/drawing/partials/workbench_board_b4.html:26 |  | templates/drawing_workbench/workbench_board_b4.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_board_b4.html <a> href={{ it.href }} {{ it.customer or '이름 없음' }} | templates/drawing/partials/workbench_board_b4.html:28 |  | templates/drawing_workbench/workbench_board_b4.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_board_b4.html <a> data-b4-remake 재시공 접수 | templates/drawing/partials/workbench_board_b4.html:32 |  | templates/drawing_workbench/workbench_board_b4.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_board_b4.html <button> data-k=dl 도면 마감일로 보기 | templates/drawing/partials/workbench_board_b4.html:36 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <button> data-k=cd 시공일로 보기 | templates/drawing/partials/workbench_board_b4.html:37 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_board_b4.html <button> data-b3mine 내 일만 | templates/drawing/partials/workbench_board_b4.html:45 | type=button | templates/drawing_workbench/workbench_board_b4.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_confirm_result.html <summary> class= 제외된 도면 {{ cr.excluded¦length }}장 보기 | templates/drawing/partials/workbench_confirm_result.html:18 |  |  |  |
| workbench_confirm_result.html <a> href={{ f.view_url }} | templates/drawing/partials/workbench_confirm_result.html:20 |  |  |  |
| workbench_confirm_result.html <summary> class= 확정 뒤 제품 취소 | templates/drawing/partials/workbench_confirm_result.html:29 |  |  |  |
| workbench_confirm_result.html <button> data-bs-toggle=modal 이 제품 취소 | templates/drawing/partials/workbench_confirm_result.html:34 | type=button |  |  |
| workbench_customer_send_modals.html <button> data-bs-dismiss=modal 닫기 | templates/drawing/partials/workbench_customer_send_modals.html:38, templates/drawing/partials/workbench_customer_send_modals.html:141, templates/drawing/partials/workbench_customer_send_modals.html:159, templates/drawing/partials/workbench_customer_send_modals.html:182, templates/drawing/partials/workbench_customer_send_modals.html:234, templates/drawing/partials/workbench_customer_send_modals.html:269, templates/drawing/partials/workbench_customer_send_modals.html:286, templates/drawing/partials/workbench_customer_send_modals.html:293 | type=button | templates/drawing_base/workbench_customer_send_modals.html, templates/drawing_base/customer_send_modal.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_customer_send_modals.html <button> data-send-phone-toggle 번호 바꾸기 | templates/drawing/partials/workbench_customer_send_modals.html:56 | type=button | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id) }} 번호가 틀리면 주문 화면에서 고쳐요 | templates/drawing/partials/workbench_customer_send_modals.html:58 |  |  |  |
| workbench_customer_send_modals.html <input> id=dw-send-phone | templates/drawing/partials/workbench_customer_send_modals.html:64 | type=tel | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <input> id=dw-send-save-phone | templates/drawing/partials/workbench_customer_send_modals.html:69 | type=checkbox | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <input> id=dw-send-kind-drawing | templates/drawing/partials/workbench_customer_send_modals.html:96 | type=radio | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <input> id=dw-send-kind-estimate | templates/drawing/partials/workbench_customer_send_modals.html:100 | type=radio | templates/drawing_base/customer_send_modal.html |  |
| workbench_customer_send_modals.html <input> id=dw-send-kind-bundle | templates/drawing/partials/workbench_customer_send_modals.html:104 | type=radio | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <input> id=dw-send-channel-kakao | templates/drawing/partials/workbench_customer_send_modals.html:113 | type=radio | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <input> id=dw-send-channel-mine | templates/drawing/partials/workbench_customer_send_modals.html:117 | type=radio | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <textarea> id=dw-self-sms-text | templates/drawing/partials/workbench_customer_send_modals.html:132 |  | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <button> data-self-sms-copy 문자 내용 복사 | templates/drawing/partials/workbench_customer_send_modals.html:134 | type=button | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <a> data-self-sms-open 문자 앱 열기 | templates/drawing/partials/workbench_customer_send_modals.html:135 |  | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <button> data-send-submit 알림톡 보내기 | templates/drawing/partials/workbench_customer_send_modals.html:142 | type=button | templates/drawing_base/customer_send_modal.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <input> id=dw-ok-note | templates/drawing/partials/workbench_customer_send_modals.html:175 | type=text | templates/drawing_base/workbench_customer_send_modals.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <button> data-ok-submit 고객컨펌 완료 | templates/drawing/partials/workbench_customer_send_modals.html:183 | type=button | templates/drawing_base/workbench_customer_send_modals.html | 누르기 drawing_workbench_hand |
| workbench_customer_send_modals.html <button> data-bs-dismiss=modal 아직이요 | templates/drawing/partials/workbench_customer_send_modals.html:216 | type=button | templates/drawing_base/workbench_customer_send_modals.html, templates/drawing_base/customer_send_modal.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_customer_send_modals.html <button> data-handover-submit 생산으로 넘기기 | templates/drawing/partials/workbench_customer_send_modals.html:217 | type=button | templates/drawing_base/workbench_customer_send_modals.html |  |
| workbench_customer_send_modals.html <input> id=dw-edit-target-{{ loop.index }} | templates/drawing/partials/workbench_customer_send_modals.html:245 | type=checkbox |  |  |
| workbench_customer_send_modals.html <textarea> id=dw-edit-note | templates/drawing/partials/workbench_customer_send_modals.html:254 |  | templates/drawing_base/workbench_customer_send_modals.html |  |
| workbench_customer_send_modals.html <input> id=dw-edit-new-files | templates/drawing/partials/workbench_customer_send_modals.html:262 | type=file | templates/drawing_base/workbench_customer_send_modals.html |  |
| workbench_customer_send_modals.html <button> data-edit-submit 고친 요청 보내기 | templates/drawing/partials/workbench_customer_send_modals.html:270 | type=button | templates/drawing_base/workbench_customer_send_modals.html |  |
| workbench_customer_send_modals.html <button> data-cancel-transfer-confirm 그래도 취소 | templates/drawing/partials/workbench_customer_send_modals.html:294 | type=button | templates/drawing_base/workbench_customer_send_modals.html |  |
| workbench_customer_send_modals.html <button> data-dw-urgent-call | templates/drawing/partials/workbench_customer_send_modals.html:295 | type=button | templates/drawing_base/workbench_customer_send_modals.html | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_dashboard_body.html <a> href={{ url_for('erp_dashboard.erp_dashboard') }} | templates/drawing/partials/workbench_dashboard_body.html:15 |  | templates/drawing_workbench/workbench_dashboard_body.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_dashboard_body.html <div> data-status 전체 보기 | templates/drawing/partials/workbench_dashboard_body.html:39 |  | templates/drawing_workbench/workbench_dashboard_process_map.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <div> data-status=WAITING 대기중만 보기 | templates/drawing/partials/workbench_dashboard_body.html:45 |  | templates/drawing_workbench/workbench_dashboard_process_map.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <div> data-status=IN_PROGRESS 작업중만 보기 | templates/drawing/partials/workbench_dashboard_body.html:51 |  | templates/drawing_workbench/workbench_dashboard_process_map.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <div> data-status=RETURNED 수정 요청만 보기 | templates/drawing/partials/workbench_dashboard_body.html:57 |  | templates/drawing_workbench/workbench_dashboard_process_map.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <div> data-status=TRANSFERRED 확정 대기만 보기 | templates/drawing/partials/workbench_dashboard_body.html:63 |  | templates/drawing_workbench/workbench_dashboard_process_map.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <div> data-status=CONFIRMED 누적 완료만 보기(전체에 포함되지 않음) | templates/drawing/partials/workbench_dashboard_body.html:70 |  | templates/drawing_workbench/workbench_dashboard_process_map.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <div> data-filter=overdue 지연만 보기 | templates/drawing/partials/workbench_dashboard_body.html:75 |  | templates/drawing_workbench/workbench_dashboard_process_map.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <div> data-filter=unread 미확인 요청만 보기 | templates/drawing/partials/workbench_dashboard_body.html:80 |  | templates/drawing_workbench/workbench_dashboard_process_map.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <div> data-status=PRODUCTION | templates/drawing/partials/workbench_dashboard_body.html:86 |  | templates/drawing_workbench/workbench_dashboard_process_map.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <form> class=erp-pro-filter-form erp-pro-filter-form--inline-mobile | templates/drawing/partials/workbench_dashboard_body.html:114 |  | templates/drawing_workbench/workbench_dashboard_filters.html | 화면 drawing_workbench_screens, 누르기 drawing_workbench_board |
| workbench_dashboard_body.html <input> name=list | templates/drawing/partials/workbench_dashboard_body.html:116 | type=hidden | templates/drawing_workbench/workbench_dashboard_filters.html | 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <input> name=q | templates/drawing/partials/workbench_dashboard_body.html:119 | type=text | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/drawing_mobile_controls.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <select> name=status | templates/drawing/partials/workbench_dashboard_body.html:124 |  | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/tablet_gallery_body.html 등 3곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <input> name=assignee | templates/drawing/partials/workbench_dashboard_body.html:138 | type=text | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/workbench_dashboard_filters.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <input> name=mine | templates/drawing/partials/workbench_dashboard_body.html:143 | type=checkbox | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/tablet_gallery_body.html 등 3곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <input> name=unread | templates/drawing/partials/workbench_dashboard_body.html:147 | type=checkbox | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/workbench_dashboard_filters.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <input> name=due_today | templates/drawing/partials/workbench_dashboard_body.html:151 | type=checkbox | templates/drawing_workbench/_mobile_filter_drawer.html, templates/drawing_workbench/workbench_dashboard_filters.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <input> name=include_confirmed | templates/drawing/partials/workbench_dashboard_body.html:156 | type=checkbox | templates/drawing_workbench/workbench_dashboard_filters.html | 화면 drawing_workbench_screens, 누르기 drawing_workbench_board |
| workbench_dashboard_body.html <button> class=erp-pro-btn erp-pro-btn--primary | templates/drawing/partials/workbench_dashboard_body.html:161 | type=submit | templates/drawing_workbench/drawing_mobile_controls.html, templates/drawing_workbench/workbench_dashboard_filters.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_dashboard', list=1) if request.args.get('list') else url_for('erp_drawing_workbench.erp_drawing_workbench_dashboard') }} | templates/drawing/partials/workbench_dashboard_body.html:164 |  | templates/drawing_workbench/workbench_dashboard_filters.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_dashboard_body.html <button> class=btn btn-sm btn-primary | templates/drawing/partials/workbench_dashboard_body.html:185 | type=button onclick=openBatchAssignModal() | templates/drawing_workbench/workbench_dashboard_table.html, templates/drawing_base/customer_send_modal.html | 화면 drawing_workbench_screens, 누르기 drawing_workbench_board |
| workbench_dashboard_body.html <button> class=btn btn-sm btn-outline-secondary | templates/drawing/partials/workbench_dashboard_body.html:188 | type=button onclick=clearAllSelections() | templates/drawing_base/workbench_item_cancel_modal.html, templates/drawing_workbench/workbench_dashboard_table.html 등 3곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <input> id=select-all | templates/drawing/partials/workbench_dashboard_body.html:199 | type=checkbox onclick=toggleSelectAll(this) | templates/drawing_workbench/workbench_dashboard_table.html | 화면 drawing_workbench_screens, 누르기 drawing_workbench_board |
| workbench_dashboard_body.html <a> href=?{{ wb.build_sort_url('id') }} 주문/고객 | templates/drawing/partials/workbench_dashboard_body.html:202 |  | frontend/drawing_agent/note/main.ts, templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <a> href=?{{ wb.build_sort_url('status') }} 상태 | templates/drawing/partials/workbench_dashboard_body.html:211 |  | frontend/drawing_agent/note/main.ts, templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <a> href=?{{ wb.build_sort_url('updated_at') }} 최근 이벤트 | templates/drawing/partials/workbench_dashboard_body.html:218 |  | frontend/drawing_agent/note/main.ts, templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <a> href=?{{ wb.build_sort_url('sla') }} SLA | templates/drawing/partials/workbench_dashboard_body.html:224 |  | frontend/drawing_agent/note/main.ts, templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <a> href=?{{ wb.build_sort_url('unread') }} 미확인 | templates/drawing/partials/workbench_dashboard_body.html:230 |  | frontend/drawing_agent/note/main.ts, templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <td> class= | templates/drawing/partials/workbench_dashboard_body.html:241 | onclick=event.stopPropagation(); | templates/drawing_workbench/workbench_dashboard_table.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_dashboard_body.html <input> id | templates/drawing/partials/workbench_dashboard_body.html:242 | type=checkbox onchange=updateBatchBar() | templates/drawing_workbench/workbench_dashboard_table.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_dashboard_body.html <button> class=btn btn-sm btn-outline-primary ms-1 담당자 변경 | templates/drawing/partials/workbench_dashboard_body.html:277 | type=button onclick=event.stopPropagation(); openSingleAssignModal({{ r.id }}) | templates/drawing_workbench/workbench_dashboard_table.html | 화면 drawing_workbench_screens, 누르기 drawing_workbench_board |
| workbench_dashboard_body.html <details> class=dw-event-more | templates/drawing/partials/workbench_dashboard_body.html:320 | onclick=event.stopPropagation(); | templates/drawing_workbench/workbench_dashboard_table.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_dashboard_body.html <summary> class= 외 {{ r.latest_event_parts¦length - 2 }}건 | templates/drawing/partials/workbench_dashboard_body.html:321 |  | templates/drawing_workbench/workbench_dashboard_table.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_dashboard_body.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=r.id) }}?tab=timeline | templates/drawing/partials/workbench_dashboard_body.html:349 |  | templates/drawing_workbench/workbench_dashboard_table.html | 시험 tests/areas/drawing_workbench/test_same_r3e_html.py |
| workbench_dashboard_body.html <a> href=?{{ wb.build_page_url(pagination.page - 1) }} aria-label=이전 이전 | templates/drawing/partials/workbench_dashboard_body.html:364 |  | templates/drawing_workbench/workbench_dashboard_pages.html, frontend/drawing_wizard/core/tab-delete.ts 등 3곳 | 화면 drawing_workbench_screens, 누르기 drawing_workbench_board |
| workbench_dashboard_body.html <a> href=?{{ wb.build_page_url(1) }} 1 | templates/drawing/partials/workbench_dashboard_body.html:374 |  | frontend/drawing_agent/note/main.ts, templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <a> href=?{{ wb.build_page_url(p) }} {{ p }} | templates/drawing/partials/workbench_dashboard_body.html:383 |  | frontend/drawing_agent/note/main.ts, templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <a> href=?{{ wb.build_page_url(pagination.total_pages) }} {{ pagination.total_pages }} | templates/drawing/partials/workbench_dashboard_body.html:392 |  | frontend/drawing_agent/note/main.ts, templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <a> href=?{{ wb.build_page_url(pagination.page + 1) }} aria-label=다음 다음 | templates/drawing/partials/workbench_dashboard_body.html:397 |  | templates/drawing_agent/agent_note.html | 화면 drawing_workbench_screens, 누르기 drawing_workbench_board |
| workbench_dashboard_body.html <a> href={{ url_for('order_pages.add_order', open='erp-order', wizard=1) }} aria-label=주문 생성 주문 생성 | templates/drawing/partials/workbench_dashboard_body.html:433 |  | templates/drawing_workbench/workbench_dashboard_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <button> data-bs-dismiss=modal Close | templates/drawing/partials/workbench_dashboard_body.html:445, templates/drawing/partials/workbench_dashboard_body.html:467 | type=button | templates/drawing_workbench/workbench_dashboard_assign_modals.html, templates/drawing_base/workbench_customer_send_modals.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <button> data-bs-dismiss=modal 취소 | templates/drawing/partials/workbench_dashboard_body.html:454, templates/drawing/partials/workbench_dashboard_body.html:476 | type=button | templates/drawing_base/workbench_customer_send_modals.html, templates/drawing_base/workbench_item_cancel_modal.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <button> id=btn-save-batch-assign 저장 | templates/drawing/partials/workbench_dashboard_body.html:455 | type=button | templates/drawing_workbench/workbench_dashboard_assign_modals.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_dashboard_body.html <button> id=btn-save-single-assign 저장 | templates/drawing/partials/workbench_dashboard_body.html:477 | type=button | templates/drawing_workbench/workbench_dashboard_assign_modals.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_detail_body.html <button> data-group-key={{ group_key }} {{ t.no }}번 · {{ t.name }} 크게 보기 | templates/drawing/partials/workbench_detail_body.html:5 | type=button onclick=openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index)) |  |  |
| workbench_detail_body.html <button> data-dw-as-start-open | templates/drawing/partials/workbench_detail_body.html:29 | type=button |  |  |
| workbench_detail_body.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_wizard', order_id=order.id) }} | templates/drawing/partials/workbench_detail_body.html:33 |  |  |  |
| workbench_detail_body.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_dashboard') }} | templates/drawing/partials/workbench_detail_body.html:39 |  |  |  |
| workbench_detail_body.html <a> href={{ url_for('erp_dashboard.erp_dashboard') }} | templates/drawing/partials/workbench_detail_body.html:43 |  |  |  |
| workbench_detail_body.html <div> data-group-key={{ group_key }} {{ pen_label }} 크게 보기 | templates/drawing/partials/workbench_detail_body.html:84 | onclick=openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index)) |  |  |
| workbench_detail_body.html <a> href={{ download_url }} aria-label=내려받기 ⤓ | templates/drawing/partials/workbench_detail_body.html:101 |  |  |  |
| workbench_detail_body.html <a> href={{ download_url }} | templates/drawing/partials/workbench_detail_body.html:103 |  |  |  |
| workbench_detail_body.html <button> data-dw-remove-one 빼기 | templates/drawing/partials/workbench_detail_body.html:110 | type=button |  |  |
| workbench_detail_body.html <button> aria-label=담당자 변경 담당자 변경 | templates/drawing/partials/workbench_detail_body.html:1035 | type=button onclick=openDetailAssignModal() |  |  |
| workbench_detail_body.html <a> data-handover-review 최종 도면 다시 보기 | templates/drawing/partials/workbench_detail_body.html:1050 |  |  |  |
| workbench_detail_body.html <button> data-handover-pen 펜으로 확인하고 저장 | templates/drawing/partials/workbench_detail_body.html:1053 | type=button |  |  |
| workbench_detail_body.html <button> data-handover-upload 최종 도면 올리기 | templates/drawing/partials/workbench_detail_body.html:1056 | type=button |  |  |
| workbench_detail_body.html <button> data-bar-key=approve_confirm 생산으로 넘기기 | templates/drawing/partials/workbench_detail_body.html:1058 | type=button |  |  |
| workbench_detail_body.html <a> href={{ production_sheet_url }} 생산 작업 시트 열기 | templates/drawing/partials/workbench_detail_body.html:1074 |  |  |  |
| workbench_detail_body.html <button> class=btn btn-sm btn-outline-primary ms-2 담당자 변경 | templates/drawing/partials/workbench_detail_body.html:1080 | type=button onclick=openDetailAssignModal() |  |  |
| workbench_detail_body.html <button> data-dw-order-change-ack 이 주문 변경 {{ order_change_line.line_count | templates/drawing/partials/workbench_detail_body.html:1145 | type=button |  |  |
| workbench_detail_body.html <button> data-bs-toggle=modal | templates/drawing/partials/workbench_detail_body.html:1166, templates/drawing/partials/workbench_detail_body.html:1708, templates/drawing/partials/workbench_detail_body.html:1872, templates/drawing/partials/workbench_detail_body.html:1887 | type=button |  |  |
| workbench_detail_body.html <div> data-group-key=dw_pending | templates/drawing/partials/workbench_detail_body.html:1172 | onclick=openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index)) |  |  |
| workbench_detail_body.html <button> data-sheet-id={{ p.sheet_id }} &times; | templates/drawing/partials/workbench_detail_body.html:1180 | type=button | frontend/drawing_base/fix/hotfix-factory-pick.ts | 누르기 drawing_workbench_board |
| workbench_detail_body.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id) }}?open=erp-order | templates/drawing/partials/workbench_detail_body.html:1198 |  |  |  |
| workbench_detail_body.html <button> data-dw-rail-index={{ loop.index0 }} | templates/drawing/partials/workbench_detail_body.html:1262 | type=button |  |  |
| workbench_detail_body.html <input> class=form-control form-control-sm | templates/drawing/partials/workbench_detail_body.html:1302, templates/drawing/partials/workbench_detail_body.html:1306, templates/drawing/partials/workbench_detail_body.html:1310, templates/drawing/partials/workbench_detail_body.html:1314, templates/drawing/partials/workbench_detail_body.html:1318, templates/drawing/partials/workbench_detail_body.html:1322, templates/drawing/partials/workbench_detail_body.html:1326, templates/drawing/partials/workbench_detail_body.html:1330, templates/drawing/partials/workbench_detail_body.html:1334, templates/drawing/partials/workbench_detail_body.html:1338 |  | templates/drawing_base/workbench_customer_send_modals.html, templates/drawing_base/workbench_item_cancel_modal.html 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_detail_body.html <textarea> class=form-control form-control-sm {{ item.get('extra_input') or '' }} | templates/drawing/partials/workbench_detail_body.html:1344 |  | templates/drawing_base/workbench_customer_send_modals.html, templates/drawing_base/workbench_item_cancel_modal.html 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_detail_body.html <div> data-group-key=main_measure_item_{{ item_idx }} | templates/drawing/partials/workbench_detail_body.html:1358 | onclick=openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index)) |  |  |
| workbench_detail_body.html <div> data-group-key=main_measure_common | templates/drawing/partials/workbench_detail_body.html:1434 | onclick=openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index)) |  |  |
| workbench_detail_body.html <summary> class= | templates/drawing/partials/workbench_detail_body.html:1461, templates/drawing/partials/workbench_detail_body.html:1526, templates/drawing/partials/workbench_detail_body.html:1582 |  |  |  |
| workbench_detail_body.html <button> data-request-at={{ r.at or r.transferred_at or '' }} | templates/drawing/partials/workbench_detail_body.html:1564 |  |  |  |
| workbench_detail_body.html <a> href={{ f.view_url }} | templates/drawing/partials/workbench_detail_body.html:1649 |  |  |  |
| workbench_detail_body.html <a> href={{ f.view_url }} 보기 | templates/drawing/partials/workbench_detail_body.html:1661 |  |  |  |
| workbench_detail_body.html <button> data-dw-stray-delete 지우기 | templates/drawing/partials/workbench_detail_body.html:1663 | type=button |  |  |
| workbench_detail_body.html <button> class=btn btn-primary btn-sm 요청사항 탭에서 모든 수정 요청을 반영 완료 처리한 뒤 전달할 수 있습니 | templates/drawing/partials/workbench_detail_body.html:1713 | type=button | templates/drawing_workbench/workbench_dashboard_table.html, templates/drawing_base/customer_send_modal.html | 화면 drawing_workbench_screens, 누르기 drawing_workbench_board |
| workbench_detail_body.html <button> data-bar-key={{ k }} | templates/drawing/partials/workbench_detail_body.html:1743, templates/drawing/partials/workbench_detail_body.html:1749, templates/drawing/partials/workbench_detail_body.html:1763, templates/drawing/partials/workbench_detail_body.html:1778 | type=button |  |  |
| workbench_detail_body.html <button> id=btn-confirm-receipt | templates/drawing/partials/workbench_detail_body.html:1754 | type=button |  |  |
| workbench_detail_body.html <a> data-bar-key={{ k }} | templates/drawing/partials/workbench_detail_body.html:1769 |  |  |  |
| workbench_detail_body.html <button> id=btn-cancel-revision | templates/drawing/partials/workbench_detail_body.html:1774 | type=button |  |  |
| workbench_detail_body.html <button> id=btn-cancel-transfer | templates/drawing/partials/workbench_detail_body.html:1810 | type=button |  |  |
| workbench_detail_body.html <button> id=dw-btn-drawing-room-push 전달된 도면이 없습니다. 도면을 먼저 전달해주세요. | templates/drawing/partials/workbench_detail_body.html:1819 | type=button |  |  |
| workbench_detail_body.html <button> data-bar-key=urgent_call | templates/drawing/partials/workbench_detail_body.html:1826 | type=button |  |  |
| workbench_detail_body.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id) }}?open=erp-order&focus=attachments&category=drawing | templates/drawing/partials/workbench_detail_body.html:1853 |  |  |  |
| workbench_detail_body.html <button> id=btn-download-history-json | templates/drawing/partials/workbench_detail_body.html:1858 | type=button |  |  |
| workbench_detail_body.html <button> class=btn btn-primary 모든 수정 요청을 반영 완료 처리한 뒤 전달할 수 있습니다. | templates/drawing/partials/workbench_detail_body.html:1876 | type=button | templates/drawing_base/workbench_customer_send_modals.html, templates/drawing_workbench/_mobile_filter_drawer.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_detail_body.html <button> class=btn btn-outline-secondary 담당자만 전달할 수 있어요. | templates/drawing/partials/workbench_detail_body.html:1882 | type=button | templates/drawing_base/workbench_item_cancel_modal.html, templates/drawing_workbench/_mobile_filter_drawer.html 등 4곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_detail_body.html <button> id=btn-confirm-receipt-mobile | templates/drawing/partials/workbench_detail_body.html:1892 | type=button |  |  |
| workbench_detail_body.html <button> id=btn-cancel-revision-mobile | templates/drawing/partials/workbench_detail_body.html:1898 | type=button |  |  |
| workbench_detail_body.html <button> id=dw-btn-drawing-room-push-mobile 전달된 도면이 없습니다. 도면을 먼저 전달해주세요. | templates/drawing/partials/workbench_detail_body.html:1904 | type=button |  |  |
| workbench_detail_body.html <button> data-bs-dismiss=modal | templates/drawing/partials/workbench_detail_body.html:1917, templates/drawing/partials/workbench_detail_body.html:2132 | type=button | templates/drawing_base/workbench_customer_send_modals.html, templates/drawing_base/workbench_item_cancel_modal.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_detail_body.html <button> id=dw-pending-select-toggle 전체 해제 | templates/drawing/partials/workbench_detail_body.html:1926 | type=button onclick=toggleAllPendingCards() |  |  |
| workbench_detail_body.html <input> class=form-check-input dw-pending-checkbox | templates/drawing/partials/workbench_detail_body.html:1945 | type=checkbox |  |  |
| workbench_detail_body.html <select> id=dw-transfer-mode | templates/drawing/partials/workbench_detail_body.html:2006 | onchange=toggleTransferTargetCards() | frontend/drawing_detail/cards/transfer-fix.ts, frontend/drawing_base/fix/hotfix-factory-pick.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_detail_body.html <div> data-key={{ fkey }} | templates/drawing/partials/workbench_detail_body.html:2032, templates/drawing/partials/workbench_detail_body.html:2156 | onclick=toggleRevisionTargetCard(this) | frontend/drawing_base/items/remove-one.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_detail_body.html <input> class=drawing-target-checkbox d-none | templates/drawing/partials/workbench_detail_body.html:2034 | type=checkbox |  |  |
| workbench_detail_body.html <button> class=btn btn-sm btn-outline-secondary | templates/drawing/partials/workbench_detail_body.html:2051, templates/drawing/partials/workbench_detail_body.html:2176 | type=button onclick=selectAllRevisionCards() | templates/drawing_base/workbench_item_cancel_modal.html, templates/drawing_workbench/workbench_dashboard_table.html 등 3곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_detail_body.html <textarea> id=dw-transfer-note | templates/drawing/partials/workbench_detail_body.html:2082 |  | frontend/drawing_detail/cards/transfer-fix.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_detail_body.html <input> id=dw-transfer-files | templates/drawing/partials/workbench_detail_body.html:2100 | type=file onchange=handleTransferFilesChange(this) | frontend/drawing_detail/cards/transfer-fix.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_detail_body.html <button> data-bs-dismiss=modal 취소 | templates/drawing/partials/workbench_detail_body.html:2119, templates/drawing/partials/workbench_detail_body.html:2207, templates/drawing/partials/workbench_detail_body.html:2236 | type=button | templates/drawing_base/workbench_customer_send_modals.html, templates/drawing_base/workbench_item_cancel_modal.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_detail_body.html <button> id=btn-submit-transfer 전달하기 | templates/drawing/partials/workbench_detail_body.html:2120 | type=button |  |  |
| workbench_detail_body.html <input> class=revision-target-checkbox d-none | templates/drawing/partials/workbench_detail_body.html:2159 | type=checkbox |  |  |
| workbench_detail_body.html <textarea> id=dw-revision-note | templates/drawing/partials/workbench_detail_body.html:2185 |  |  |  |
| workbench_detail_body.html <input> id=dw-revision-files | templates/drawing/partials/workbench_detail_body.html:2194 | type=file onchange=handleRevisionFilesChange(this) |  |  |
| workbench_detail_body.html <button> id=btn-submit-revision 수정 요청 보내기 | templates/drawing/partials/workbench_detail_body.html:2208 | type=button |  |  |
| workbench_detail_body.html <button> data-bs-dismiss=modal Close | templates/drawing/partials/workbench_detail_body.html:2227 | type=button | templates/drawing_workbench/workbench_dashboard_assign_modals.html, templates/drawing_base/workbench_customer_send_modals.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_detail_body.html <button> id=btn-save-detail-assign 저장 | templates/drawing/partials/workbench_detail_body.html:2237 | type=button |  |  |
| workbench_detail_body.html <button> data-file-index=${idx} | templates/drawing/partials/workbench_detail_body.html:2567 | type=button onclick=removeFileFromPreview(this, '${previewId}', '${inputId ¦¦ ''}') | frontend/drawing_detail/cards/item-link.ts, frontend/drawing_base/fix/hotfix-factory-pick.ts |  |
| workbench_final_pen.html <button> data-pp-pen=cancel 취소 | templates/drawing/partials/workbench_final_pen.html:22 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-tool=pen 펜 | templates/drawing/partials/workbench_final_pen.html:26 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <button> data-pp-tool=marker 형광펜 | templates/drawing/partials/workbench_final_pen.html:26 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-tool=text 텍스트 | templates/drawing/partials/workbench_final_pen.html:26 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <button> data-pp-tool=arrow 화살표 | templates/drawing/partials/workbench_final_pen.html:26 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-tool=erase 지우개 | templates/drawing/partials/workbench_final_pen.html:26 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <button> data-pp-tool=white 화이트 | templates/drawing/partials/workbench_final_pen.html:26 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <button> data-pp-mag-toggle 돋보기 | templates/drawing/partials/workbench_final_pen.html:27 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-pen=undo 되돌리기 | templates/drawing/partials/workbench_final_pen.html:28 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-pen=redo 다시 하기 | templates/drawing/partials/workbench_final_pen.html:29 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-color=#e11d1d 빨강 | templates/drawing/partials/workbench_final_pen.html:30 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <button> data-pp-color=#1c62d6 파랑 | templates/drawing/partials/workbench_final_pen.html:30 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <button> data-pp-color=#000000 검정 | templates/drawing/partials/workbench_final_pen.html:30 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <button> data-pp-color=#ffd400 노랑 | templates/drawing/partials/workbench_final_pen.html:30 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <button> data-pp-color=#22e06b 초록 | templates/drawing/partials/workbench_final_pen.html:30 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <button> data-pp-color=#ff5fb4 분홍 | templates/drawing/partials/workbench_final_pen.html:30 | type=button | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| workbench_final_pen.html <input> data-pp-width-range 펜 굵기 | templates/drawing/partials/workbench_final_pen.html:31 | type=range |  |  |
| workbench_final_pen.html <button> data-pp-eraser=small 작게 | templates/drawing/partials/workbench_final_pen.html:31 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-eraser=normal 보통 | templates/drawing/partials/workbench_final_pen.html:31 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-eraser=large 크게 | templates/drawing/partials/workbench_final_pen.html:31 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-wmode=brush 붓 | templates/drawing/partials/workbench_final_pen.html:31 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-wmode=rect 네모 | templates/drawing/partials/workbench_final_pen.html:31 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-pen=fit 100% | templates/drawing/partials/workbench_final_pen.html:33 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-pen=save 최종 도면으로 저장 | templates/drawing/partials/workbench_final_pen.html:34 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-pen=keep 계속 쓰기 | templates/drawing/partials/workbench_final_pen.html:40 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-pen=drop 버리기 | templates/drawing/partials/workbench_final_pen.html:41 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-v-zoom 도면 | templates/drawing/partials/workbench_final_pen.html:44 | type=button |  |  |
| workbench_final_pen.html <input> data-pp-ptext 텍스트 | templates/drawing/partials/workbench_final_pen.html:45 | type=text |  |  |
| workbench_final_pen.html <button> data-pp-mag-next 다음 칸 → | templates/drawing/partials/workbench_final_pen.html:50 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-mag-line 줄 바꿈 ↵ | templates/drawing/partials/workbench_final_pen.html:51 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-mag-zoom=2 2배 | templates/drawing/partials/workbench_final_pen.html:52 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-mag-zoom=3 3배 | templates/drawing/partials/workbench_final_pen.html:52 | type=button |  |  |
| workbench_final_pen.html <button> data-pp-mag-zoom=4 4배 | templates/drawing/partials/workbench_final_pen.html:52 | type=button |  |  |
| workbench_fix_progress.html <summary> class= | templates/drawing/partials/workbench_fix_progress.html:11 |  |  |  |
| workbench_fix_progress.html <button> data-dwp-act=stop 수정 취소 | templates/drawing/partials/workbench_fix_progress.html:43 | type=button |  |  |
| workbench_fix_progress.html <button> data-dwp-act=start 수정 시작 | templates/drawing/partials/workbench_fix_progress.html:46 | type=button |  |  |
| workbench_fix_requests.html <button> data-dfr-act=check | templates/drawing/partials/workbench_fix_requests.html:38 | type=button |  |  |
| workbench_fix_requests.html <button> data-dfr-act=reject 요청 반려 | templates/drawing/partials/workbench_fix_requests.html:42 | type=button |  |  |
| workbench_item_cancel_modal.html <button> data-bs-dismiss=modal 닫기 | templates/drawing/partials/workbench_item_cancel_modal.html:10, templates/drawing/partials/workbench_item_cancel_modal.html:39 | type=button | templates/drawing_base/workbench_item_cancel_modal.html, templates/drawing_base/customer_send_modal.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_item_cancel_modal.html <input> id=dw-item-cancel-customer | templates/drawing/partials/workbench_item_cancel_modal.html:16 | type=radio | templates/drawing_base/workbench_item_cancel_modal.html |  |
| workbench_item_cancel_modal.html <input> id=dw-item-cancel-other | templates/drawing/partials/workbench_item_cancel_modal.html:18 | type=radio | templates/drawing_base/workbench_item_cancel_modal.html |  |
| workbench_item_cancel_modal.html <input> id=dw-item-cancel-note | templates/drawing/partials/workbench_item_cancel_modal.html:22 | type=text | templates/drawing_base/workbench_item_cancel_modal.html |  |
| workbench_item_cancel_modal.html <input> id=dw-item-cancel-dw-{{ d.no }} | templates/drawing/partials/workbench_item_cancel_modal.html:29 | type=checkbox |  |  |
| workbench_item_cancel_modal.html <button> data-item-cancel-submit 제품 취소 | templates/drawing/partials/workbench_item_cancel_modal.html:40 | type=button | templates/drawing_base/workbench_item_cancel_modal.html |  |
| workbench_mobile_handoff.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_dashboard') }} aria-label=도면 작업실 목록으로 돌아가기 도면 작업실 목록으로 돌아가기 | templates/drawing/partials/workbench_mobile_handoff.html:55 |  |  |  |
| workbench_mobile_handoff.html <a> href={{ mobile_handoff_files[0].detail_url }} {{ mobile_handoff_files[0].no }}번 도면에서 보 | templates/drawing/partials/workbench_mobile_handoff.html:76 |  |  |  |
| workbench_mobile_handoff.html <button> data-dw-order-change-focus 변경 보기 | templates/drawing/partials/workbench_mobile_handoff.html:79 | type=button |  |  |
| workbench_mobile_handoff.html <a> href={{ file.detail_url }} aria-label={{ file.no }}번 {{ file.filename }} 보기 {{ file.no }}번 {{ file.filename }} 보기 | templates/drawing/partials/workbench_mobile_handoff.html:178 |  |  |  |
| workbench_mobile_handoff.html <a> href={{ mobile_handoff_prev_url }} aria-label=이전 도면 이전 도면 | templates/drawing/partials/workbench_mobile_handoff.html:204 |  |  |  |
| workbench_mobile_handoff.html <a> href={{ mobile_handoff_next_url }} aria-label=다음 도면 다음 도면 | templates/drawing/partials/workbench_mobile_handoff.html:213 |  |  |  |
| workbench_mobile_handoff.html <a> href={{ mobile_handoff_list_url }} | templates/drawing/partials/workbench_mobile_handoff.html:218 |  |  |  |
| workbench_mobile_handoff.html <a> href={{ selected.download_url }} aria-label={{ selected.filename }} 다운로드 {{ selected.filename }} 다운로드 | templates/drawing/partials/workbench_mobile_handoff.html:232 |  |  |  |
| workbench_mobile_handoff.html <button> data-drawing-handoff-open=current {{ selected.filename }} 크게 보기 | templates/drawing/partials/workbench_mobile_handoff.html:237 | type=button |  |  |
| workbench_mobile_handoff.html <button> data-drawing-handoff-action=drawing-room-push 전달된 도면이 없습니다. 도면을 먼저 전달해주세요. | templates/drawing/partials/workbench_mobile_handoff.html:260 | type=button |  |  |
| workbench_mobile_handoff.html <summary> class= | templates/drawing/partials/workbench_mobile_handoff.html:270 |  |  |  |
| workbench_mobile_handoff.html <button> data-drawing-handoff-open=reference 참고사진 {{ loop.index }} 크게 보기 | templates/drawing/partials/workbench_mobile_handoff.html:321 | type=button |  |  |
| workbench_mobile_handoff.html <a> href={{ ref.view_url }} aria-label={{ ref.filename }} 열기 {{ ref.filename }} 열기 | templates/drawing/partials/workbench_mobile_handoff.html:331 |  |  |  |
| workbench_mobile_handoff.html <button> data-drawing-handoff-action=revision-check {{ event.at_text }} 수정요청 {{ '반영 완료 해제' i | templates/drawing/partials/workbench_mobile_handoff.html:353 | type=button |  |  |
| workbench_mobile_handoff.html <button> data-dw-order-change-ack 이 주문 변경 {{ order_change_line.line_count | templates/drawing/partials/workbench_mobile_handoff.html:370 | type=button |  |  |
| workbench_mobile_handoff.html <button> data-bs-toggle=modal | templates/drawing/partials/workbench_mobile_handoff.html:400 | type=button |  |  |
| workbench_mobile_handoff.html <button> class=foms-drawing-action-bar__btn foms-drawing-action-bar__btn--primary foms-drawing-action-bar__btn--gated | templates/drawing/partials/workbench_mobile_handoff.html:404 | type=button |  |  |
| workbench_mobile_handoff.html <button> class=foms-drawing-action-bar__btn | templates/drawing/partials/workbench_mobile_handoff.html:410 | type=button |  |  |
| workbench_mobile_handoff.html <button> data-dw-cancel-warn | templates/drawing/partials/workbench_mobile_handoff.html:418 | type=button |  |  |
| workbench_mobile_handoff.html <button> data-drawing-handoff-action=cancel | templates/drawing/partials/workbench_mobile_handoff.html:423 | type=button |  |  |
| workbench_mobile_handoff.html <a> id | templates/drawing/partials/workbench_mobile_handoff.html:436, templates/drawing/partials/workbench_mobile_handoff.html:462 |  |  |  |
| workbench_mobile_handoff.html <button> id | templates/drawing/partials/workbench_mobile_handoff.html:440, templates/drawing/partials/workbench_mobile_handoff.html:466 | type=button |  |  |
| workbench_mobile_handoff.html <button> data-foms-urgent-call | templates/drawing/partials/workbench_mobile_handoff.html:446, templates/drawing/partials/workbench_mobile_handoff.html:474 | type=button |  |  |
| workbench_mobile_handoff.html <button> data-bs-toggle=dropdown | templates/drawing/partials/workbench_mobile_handoff.html:454 | type=button |  |  |
| workbench_mobile_handoff.html <button> data-bs-dismiss=modal 닫기 | templates/drawing/partials/workbench_mobile_handoff.html:496, templates/drawing/partials/workbench_mobile_handoff.html:513 | type=button | templates/drawing_base/workbench_customer_send_modals.html, templates/drawing_base/workbench_item_cancel_modal.html 등 5곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_mobile_handoff.html <button> data-dw-cancel-warn-urgent | templates/drawing/partials/workbench_mobile_handoff.html:508 | type=button |  |  |
| workbench_mobile_handoff.html <button> data-dw-cancel-warn-confirm 그래도 취소 | templates/drawing/partials/workbench_mobile_handoff.html:512 | type=button |  |  |
| workbench_mobile_queue_card.html <div> data-order-id={{ r.id }} 주문 {{ r.id }} {{ r.customer_name }} 도면 협 | templates/drawing/partials/workbench_mobile_queue_card.html:1 |  | templates/drawing_workbench/workbench_mobile_queue_card.html, frontend/drawing_workbench/list/tablet-review-bar.ts 등 13곳 | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_mobile_queue_card.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id, open='erp-order', return_to='erp_drawing_workbench_dashboard') }} aria-label=ERP 주문 수정 ERP 주문 수정 | templates/drawing/partials/workbench_mobile_queue_card.html:66 |  | templates/drawing_workbench/workbench_mobile_queue_card.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_mobile_queue_card.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=r.id) }}{{ r.primary_action_query¦default('') }} | templates/drawing/partials/workbench_mobile_queue_card.html:73 |  | templates/drawing_workbench/workbench_mobile_queue_card.html | 시험 tests/areas/drawing_workbench/test_same_r3f_html.py |
| workbench_mobile_queue_card.html <button> class=foms-btn foms-btn--ghost foms-btn--sm foms-drawing-queue-card__assignee 담당자 변경 | templates/drawing/partials/workbench_mobile_queue_card.html:78 | type=button onclick=event.preventDefault(); event.stopPropagation(); openSingleAssignModal({{ r.id }}) | templates/drawing_workbench/workbench_mobile_queue_card.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_remake_card.html <a> href={{ p.url }} | templates/drawing/partials/workbench_remake_card.html:24 |  |  |  |
| workbench_remake_card.html <button> data-rmk-route=factory 도면 그대로 공장으로 | templates/drawing/partials/workbench_remake_card.html:30 | type=button |  |  |
| workbench_remake_card.html <button> data-rmk-route=fix 이 장 도면 고치기 | templates/drawing/partials/workbench_remake_card.html:31 | type=button |  |  |
| workbench_request_drawer.html <button> data-dwrd-tab 받은 요청 · 알림 열기 | templates/drawing/partials/workbench_request_drawer.html:7 | type=button | templates/drawing_base/workbench_request_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_request_drawer.html <button> data-dwrd-close ✕ | templates/drawing/partials/workbench_request_drawer.html:18 | type=button | templates/drawing_base/workbench_request_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_request_drawer.html <input> data-dwrd-opt=unseen | templates/drawing/partials/workbench_request_drawer.html:22 | type=checkbox | templates/drawing_base/workbench_request_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_request_drawer.html <input> data-dwrd-opt=open | templates/drawing/partials/workbench_request_drawer.html:23 | type=checkbox | templates/drawing_base/workbench_request_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_request_drawer.html <input> data-dwrd-opt=mine | templates/drawing/partials/workbench_request_drawer.html:24 | type=checkbox | templates/drawing_base/workbench_request_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_request_drawer.html <a> data-dwrd-bell 알림 전체 보기 → | templates/drawing/partials/workbench_request_drawer.html:29 |  | templates/drawing_base/workbench_request_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| wizard.html <button> id=dws-btn-exit 도면 작업실로 나가기 | templates/drawing/wizard.html:33 | type=button |  |  |
| wizard.html <button> id=dws-btn-panel 제품 목록 열기/닫기 | templates/drawing/wizard.html:37 | type=button |  |  |
| wizard.html <button> data-v2-mode=free 자유 배치 | templates/drawing/wizard.html:52 | type=button |  |  |
| wizard.html <button> data-v2-mode=auto 자동 배치 | templates/drawing/wizard.html:53 | type=button |  |  |
| wizard.html <button> id=dws-v2-rearrange 다시 자동 배치 | templates/drawing/wizard.html:55 | type=button |  |  |
| wizard.html <button> id=dws-btn-select 선택 · 이동 (V) | templates/drawing/wizard.html:58 | type=button |  |  |
| wizard.html <button> id=dws-btn-add-text 텍스트 추가 (T) | templates/drawing/wizard.html:62 | type=button |  |  |
| wizard.html <button> id=dws-btn-shape 도형 그리기 (U) | templates/drawing/wizard.html:67 | type=button |  |  |
| wizard.html <button> data-shape=rect 사각형 | templates/drawing/wizard.html:73 | type=button |  |  |
| wizard.html <button> data-shape=ellipse 원 | templates/drawing/wizard.html:74 | type=button |  |  |
| wizard.html <button> data-shape=arrow 화살표 | templates/drawing/wizard.html:75 | type=button |  |  |
| wizard.html <button> data-shape=line 선 | templates/drawing/wizard.html:76 | type=button |  |  |
| wizard.html <button> id=dws-btn-pen 펜 · 손그림 (태블릿·펜슬) (P) | templates/drawing/wizard.html:79 | type=button |  |  |
| wizard.html <button> id=dws-btn-eraser 지우개 · 획 통째 삭제 (펜슬·마우스) (E) | templates/drawing/wizard.html:83 | type=button |  |  |
| wizard.html <input> id=dws-file-input | templates/drawing/wizard.html:90 | type=file |  |  |
| wizard.html <button> id=dws-btn-autofill 자동 채움 | templates/drawing/wizard.html:97 | type=button |  |  |
| wizard.html <button> id=dws-btn-arrange 자동 배치 | templates/drawing/wizard.html:98 | type=button |  |  |
| wizard.html <button> id=dws-btn-calc 자재표 계산 | templates/drawing/wizard.html:99 | type=button |  |  |
| wizard.html <button> id=dws-btn-tools 자동 채움 · 자동 배치 · 자재표 계산 | templates/drawing/wizard.html:104 | type=button |  |  |
| wizard.html <button> data-tools-for=dws-btn-autofill 자동 채움 | templates/drawing/wizard.html:109 | type=button |  |  |
| wizard.html <button> data-tools-for=dws-btn-arrange 자동 배치 | templates/drawing/wizard.html:110 | type=button |  |  |
| wizard.html <button> data-tools-for=dws-btn-calc 자재표 계산 | templates/drawing/wizard.html:111 | type=button |  |  |
| wizard.html <button> data-tools-for=dws-btn-font-dec 표 글자 작게 (A−) | templates/drawing/wizard.html:113 | type=button |  |  |
| wizard.html <button> data-tools-for=dws-btn-font-inc 표 글자 크게 (A+) | templates/drawing/wizard.html:114 | type=button |  |  |
| wizard.html <button> data-tools-for=dws-btn-table-reset 표 칸 크기 원상 복구 | templates/drawing/wizard.html:115 | type=button |  |  |
| wizard.html <button> data-tools-for=dws-btn-zoom-fit 화면 폭 맞춤 (Ctrl+0) | templates/drawing/wizard.html:116 | type=button |  |  |
| wizard.html <button> id=dws-btn-preset | templates/drawing/wizard.html:121 | type=button |  |  |
| wizard.html <button> id=dws-btn-undo 실행취소 | templates/drawing/wizard.html:131 | type=button |  |  |
| wizard.html <button> id=dws-btn-redo 재실행 | templates/drawing/wizard.html:134 | type=button |  |  |
| wizard.html <button> id=dws-btn-zoom-fit 맞춤 | templates/drawing/wizard.html:141 | type=button |  |  |
| wizard.html <input> id=dws-zoom-range 줌 (Ctrl+휠 · Alt+휠) | templates/drawing/wizard.html:142 | type=range |  |  |
| wizard.html <button> id=dws-btn-help ? | templates/drawing/wizard.html:144 | type=button |  |  |
| wizard.html <button> id=dws-btn-font-dec A− | templates/drawing/wizard.html:148 | type=button |  |  |
| wizard.html <button> id=dws-btn-font-inc A+ | templates/drawing/wizard.html:149 | type=button |  |  |
| wizard.html <button> id=dws-btn-table-reset 표 칸 크기 원상 복구 | templates/drawing/wizard.html:150 | type=button |  |  |
| wizard.html <button> id=dws-btn-save 저장 | templates/drawing/wizard.html:165 | type=button |  |  |
| wizard.html <button> id=dws-btn-save-all 일괄 저장 | templates/drawing/wizard.html:166 | type=button |  |  |
| wizard.html <input> data-savesend=send | templates/drawing/wizard.html:171 | type=checkbox |  |  |
| wizard.html <input> data-savesend=push | templates/drawing/wizard.html:175 | type=checkbox |  |  |
| wizard.html <textarea> id=dws-savesend-note | templates/drawing/wizard.html:185 |  |  |  |
| wizard.html <button> data-savesend-cancel 취소 | templates/drawing/wizard.html:192 | type=button |  |  |
| wizard.html <button> data-savesend-go 저장만 | templates/drawing/wizard.html:193 | type=button |  |  |
| wizard.html <input> data-savesend-remember 다음에도 이대로 고르기 | templates/drawing/wizard.html:195 | type=checkbox |  |  |
| wizard.html <button> id=dws-btn-export | templates/drawing/wizard.html:200 | type=button |  |  |
| wizard.html <button> id=dws-btn-export-png PNG 다운로드 | templates/drawing/wizard.html:205 | type=button |  |  |
| wizard.html <button> id=dws-btn-export-all 일괄 내보내기 (폴더 저장) | templates/drawing/wizard.html:206 | type=button |  |  |
| wizard.html <button> id=dws-btn-export-dir-change 지정 | templates/drawing/wizard.html:210 | type=button |  |  |
| wizard.html <button> id=dws-btn-version-history 버전 이력… | templates/drawing/wizard.html:213 | type=button |  |  |
| wizard.html <button> data-v2-for=dws-btn-export-png PNG | templates/drawing/wizard.html:221 | type=button |  |  |
| wizard.html <button> id=dws-v2-more ⋯ | templates/drawing/wizard.html:223 | type=button |  |  |
| wizard.html <button> data-v2-for=dws-btn-save-all 일괄 저장 | templates/drawing/wizard.html:225 | type=button |  |  |
| wizard.html <button> data-v2-for=dws-btn-export-all 일괄 내보내기 (폴더 저장) | templates/drawing/wizard.html:226 | type=button |  |  |
| wizard.html <button> data-v2-for=dws-btn-version-history 버전 이력… | templates/drawing/wizard.html:227 | type=button |  |  |
| wizard.html <button> data-v2-for=dws-v2-unpin 고정 풀고 모두 다시 | templates/drawing/wizard.html:229 | type=button |  |  |
| wizard.html <button> data-v2-for=dws-btn-autofill 자동 채움 | templates/drawing/wizard.html:230 | type=button |  |  |
| wizard.html <button> data-v2-for=dws-btn-calc 자재표 계산 | templates/drawing/wizard.html:231 | type=button |  |  |
| wizard.html <button> data-v2-for=dws-btn-help 단축키 도움말 | templates/drawing/wizard.html:232 | type=button |  |  |
| wizard.html <button> data-dws-ui-switch=v1 예전 화면(V1)으로 | templates/drawing/wizard.html:234 | type=button |  |  |
| wizard.html <button> data-dws-ui-switch=v1 예전 화면 | templates/drawing/wizard.html:237 | type=button |  |  |
| wizard.html <button> id=dws-btn-room-push 도면방 PUSH | templates/drawing/wizard.html:244 | type=button |  |  |
| wizard.html <button> id=dws-btn-restore 복원 | templates/drawing/wizard.html:259 | type=button |  |  |
| wizard.html <button> id=dws-btn-restore-discard 버리기 | templates/drawing/wizard.html:260 | type=button |  |  |
| wizard.html <button> data-dws-ui-switch=v2 새 화면 V2 써 보기 | templates/drawing/wizard.html:275 | type=button |  |  |
| wizard.html <button> id=dws-products-toggle ◂ | templates/drawing/wizard.html:288 | type=button |  |  |
| wizard.html <button> id=dws-photos-toggle ▾ | templates/drawing/wizard.html:296 | type=button |  |  |
| wizard.html <button> id=dws-pending-toggle ▾ | templates/drawing/wizard.html:305 | type=button |  |  |
| wizard.html <input> id=dws-orderlist-on 발주 리스트 | templates/drawing/wizard.html:319 | type=checkbox |  |  |
| wizard.html <button> id=dws-btn-delete-saved × | templates/drawing/wizard.html:320 | type=button |  |  |
| wizard.html <button> id=dws-empty-add 빈 시트 추가 | templates/drawing/wizard.html:421 | type=button |  |  |
| wizard.html <button> data-pen-mode=pen 펜 | templates/drawing/wizard.html:440 | type=button |  |  |
| wizard.html <button> data-pen-mode=hi 형광펜 | templates/drawing/wizard.html:441 | type=button |  |  |
| wizard.html <button> data-pen-color=#e11d1d 빨강 | templates/drawing/wizard.html:446 | type=button |  |  |
| wizard.html <button> data-pen-color=#1c62d6 파랑 | templates/drawing/wizard.html:447 | type=button |  |  |
| wizard.html <button> data-pen-color=#000000 검정 | templates/drawing/wizard.html:448 | type=button |  |  |
| wizard.html <button> data-pen-color=#ffd43b 노랑 | templates/drawing/wizard.html:449 | type=button |  |  |
| wizard.html <button> data-pen-color=#ffffff 하양 | templates/drawing/wizard.html:450 | type=button |  |  |
| wizard.html <button> data-hi-color=#ffd400 노랑 | templates/drawing/wizard.html:454 | type=button |  |  |
| wizard.html <button> data-hi-color=#a3e635 연두 | templates/drawing/wizard.html:455 | type=button |  |  |
| wizard.html <button> data-hi-color=#f9a8d4 분홍 | templates/drawing/wizard.html:456 | type=button |  |  |
| wizard.html <button> data-pen-width=2 가늘게 | templates/drawing/wizard.html:461 | type=button |  |  |
| wizard.html <button> data-pen-width=4 보통 | templates/drawing/wizard.html:462 | type=button |  |  |
| wizard.html <button> data-pen-width=7 굵게 | templates/drawing/wizard.html:463 | type=button |  |  |
| wizard.html <button> data-hi-width=12 가늘게 | templates/drawing/wizard.html:467 | type=button |  |  |
| wizard.html <button> data-hi-width=16 보통 | templates/drawing/wizard.html:468 | type=button |  |  |
| wizard.html <button> data-hi-width=20 굵게 | templates/drawing/wizard.html:469 | type=button |  |  |
| wizard.html <select> id=dws-mt-size 크기 | templates/drawing/wizard.html:476 |  |  |  |
| wizard.html <button> data-color=#000000 검정 | templates/drawing/wizard.html:486 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <button> data-color=#e03131 빨강 | templates/drawing/wizard.html:487 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <button> data-color=#1c62d6 파랑 | templates/drawing/wizard.html:488 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <button> data-color=#ffd43b 노랑 | templates/drawing/wizard.html:489 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <button> data-color=#ffffff 하양 | templates/drawing/wizard.html:490 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <button> id=dws-mt-bold 굵게 | templates/drawing/wizard.html:491 | type=button |  |  |
| wizard.html <button> id=dws-mt-align 좌 | templates/drawing/wizard.html:492 | type=button |  |  |
| wizard.html <button> id=dws-mt-preset-btn 프리셋 ▾ | templates/drawing/wizard.html:495 | type=button |  |  |
| wizard.html <button> id=dws-mt-eyedrop-text 스포이트 | templates/drawing/wizard.html:498 | type=button |  |  |
| wizard.html <button> id=dws-mt-lock-text 잠금 | templates/drawing/wizard.html:499 | type=button |  |  |
| wizard.html <button> id=dws-mt-del-text 삭제 | templates/drawing/wizard.html:500 | type=button |  |  |
| wizard.html <select> id=dws-mt-part 그림 종류 | templates/drawing/wizard.html:503 |  |  |  |
| wizard.html <button> id=dws-mt-ratio 비율고정: 켬 | templates/drawing/wizard.html:504 | type=button |  |  |
| wizard.html <button> id=dws-mt-crop 자르기 | templates/drawing/wizard.html:505 | type=button |  |  |
| wizard.html <button> id=dws-mt-trim 여백 자르기 | templates/drawing/wizard.html:506 | type=button |  |  |
| wizard.html <button> id=dws-mt-flip-x 좌우 뒤집기 | templates/drawing/wizard.html:507 | type=button |  |  |
| wizard.html <button> id=dws-mt-flip-y 상하 뒤집기 | templates/drawing/wizard.html:508 | type=button |  |  |
| wizard.html <button> id=dws-mt-lock-image 잠금 | templates/drawing/wizard.html:509 | type=button |  |  |
| wizard.html <button> id=dws-mt-del-image 삭제 | templates/drawing/wizard.html:510 | type=button |  |  |
| wizard.html <button> data-shape-color=#000000 검정 | templates/drawing/wizard.html:513 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <button> data-shape-color=#e03131 빨강 | templates/drawing/wizard.html:514 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <button> data-shape-color=#1c62d6 파랑 | templates/drawing/wizard.html:515 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <button> data-shape-color=#ffd43b 노랑 | templates/drawing/wizard.html:516 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <button> data-shape-color=#ffffff 하양 | templates/drawing/wizard.html:517 | type=button | frontend/drawing_wizard/core/object-actions.ts |  |
| wizard.html <select> id=dws-mt-stroke 선 굵기 | templates/drawing/wizard.html:518 |  |  |  |
| wizard.html <button> id=dws-mt-eyedrop-shape 스포이트 | templates/drawing/wizard.html:523 | type=button |  |  |
| wizard.html <button> id=dws-mt-lock-shape 잠금 | templates/drawing/wizard.html:524 | type=button |  |  |
| wizard.html <button> id=dws-mt-del-shape 삭제 | templates/drawing/wizard.html:525 | type=button |  |  |
| wizard.html <button> id=dws-crop-apply 자르기 (Enter) | templates/drawing/wizard.html:532 | type=button |  |  |
| wizard.html <button> id=dws-crop-cancel 취소 (Esc) | templates/drawing/wizard.html:533 | type=button |  |  |
| wizard.html <button> data-align=left 왼쪽 정렬 | templates/drawing/wizard.html:538 | type=button | frontend/drawing_wizard/core/align.ts |  |
| wizard.html <button> data-align=hcenter 가로 가운데 정렬 | templates/drawing/wizard.html:541 | type=button | frontend/drawing_wizard/core/align.ts |  |
| wizard.html <button> data-align=right 오른쪽 정렬 | templates/drawing/wizard.html:544 | type=button | frontend/drawing_wizard/core/align.ts |  |
| wizard.html <button> data-align=top 위쪽 정렬 | templates/drawing/wizard.html:548 | type=button | frontend/drawing_wizard/core/align.ts |  |
| wizard.html <button> data-align=vcenter 세로 가운데 정렬 | templates/drawing/wizard.html:551 | type=button | frontend/drawing_wizard/core/align.ts |  |
| wizard.html <button> data-align=bottom 아래쪽 정렬 | templates/drawing/wizard.html:554 | type=button | frontend/drawing_wizard/core/align.ts |  |
| wizard.html <button> data-align=hdistribute 가로 간격 맞춤 | templates/drawing/wizard.html:558 | type=button | frontend/drawing_wizard/core/align.ts |  |
| wizard.html <button> data-align=vdistribute 세로 간격 맞춤 | templates/drawing/wizard.html:561 | type=button | frontend/drawing_wizard/core/align.ts |  |
| wizard.html <button> data-logo=haud 하우드 | templates/drawing/wizard.html:568 | type=button |  |  |
| wizard.html <button> data-logo=lahom 라홈 | templates/drawing/wizard.html:569 | type=button | frontend/drawing_wizard/core/logo.ts |  |
| wizard.html <dialog> id=dws-version-dialog | templates/drawing/wizard.html:574 |  |  |  |
| wizard.html <button> id=dws-version-close 닫기 | templates/drawing/wizard.html:580 | type=button |  |  |
| wizard.html <dialog> id=dws-autofill-dialog | templates/drawing/wizard.html:586 |  |  |  |
| wizard.html <input> id=dws-autofill-mode-empty 빈 칸만 채우기 | templates/drawing/wizard.html:592 | type=radio |  |  |
| wizard.html <input> id=dws-autofill-mode-all 모두 덮어쓰기 | templates/drawing/wizard.html:593 | type=radio |  |  |
| wizard.html <input> id=dws-autofill-scope-current 이 시트만 | templates/drawing/wizard.html:597 | type=radio |  |  |
| wizard.html <input> id=dws-autofill-scope-all 모든 시트 | templates/drawing/wizard.html:598 | type=radio |  |  |
| wizard.html <button> id=dws-autofill-cancel 취소 | templates/drawing/wizard.html:602 | type=button |  |  |
| wizard.html <button> id=dws-autofill-apply 채우기 | templates/drawing/wizard.html:603 | type=button |  |  |
| wizard.html <dialog> id=dws-note-dialog | templates/drawing/wizard.html:609 |  |  |  |
| wizard.html <textarea> id=dws-note-input | templates/drawing/wizard.html:613 |  |  |  |
| wizard.html <button> id=dws-note-cancel 취소 | templates/drawing/wizard.html:619 | type=button |  |  |
| wizard.html <button> id=dws-note-send 보내기 | templates/drawing/wizard.html:620 | type=button |  |  |
| wizard.html <a> href=/erp/drawing-workbench 도면 작업실로 돌아가기 | templates/drawing/wizard.html:629 |  | templates/drawing_agent/agent_note.html | 화면 drawing_agent_screens |
| wizard.html <button> id=dws-lightbox-close ✕ | templates/drawing/wizard.html:635 | type=button |  |  |
| wizard.html <button> id=dws-help-close ✕ | templates/drawing/wizard.html:644 | type=button |  |  |
| share_drawing_body.html <a> href={{ f.url }} {{ f.label }} | templates/orders/partials/share_drawing_body.html:18 |  |  |  |
| share_drawing_body.html <a> data-share-download-single 도면 저장 (1개) | templates/orders/partials/share_drawing_body.html:29 |  |  |  |
| share_drawing_body.html <a> data-share-sheet 도면 전체 저장 ({{ image_count }}장 · 사진 1장) | templates/orders/partials/share_drawing_body.html:37 |  |  |  |
| share_drawing_body.html <a> data-share-zip 도면 전체 저장 ({{ drawing_count }}개 · ZIP) | templates/orders/partials/share_drawing_body.html:56 |  |  |  |
| share_drawing_body.html <summary> class=foms-share-dl__each-summary 하나씩 저장 | templates/orders/partials/share_drawing_body.html:72 |  |  |  |
| share_drawing_body.html <a> href={{ f.url }} {{ f.label }} 내려받기 | templates/orders/partials/share_drawing_body.html:75 |  |  |  |
| step1_basic.html <input> id=wiz-customer-name | templates/orders/wizard/step1_basic.html:7 |  |  |  |
| step1_basic.html <input> id=wiz-phone | templates/orders/wizard/step1_basic.html:14 | type=tel |  |  |
| step1_basic.html <button> id=wiz-contacts-btn 📇 | templates/orders/wizard/step1_basic.html:15 | type=button |  |  |
| step1_basic.html <select> id=wiz-orderer-mode | templates/orders/wizard/step1_basic.html:23 |  |  |  |
| step1_basic.html <input> id=wiz-orderer-custom | templates/orders/wizard/step1_basic.html:29 |  |  |  |
| step1_basic.html <input> id=wiz-orderer | templates/orders/wizard/step1_basic.html:30 | type=hidden |  |  |
| step1_basic.html <input> id=wiz-address | templates/orders/wizard/step1_basic.html:36 |  |  |  |
| step1_basic.html <button> id=wiz-address-search 🔍 | templates/orders/wizard/step1_basic.html:37 | type=button |  |  |
| step1_basic.html <input> id=wiz-received-date | templates/orders/wizard/step1_basic.html:44 | type=date |  |  |
| step2_products.html <div> data-foms-product-toggle | templates/orders/wizard/step2_products.html:7 |  |  |  |
| step2_products.html <button> data-foms-product-remove ✕ | templates/orders/wizard/step2_products.html:10 | type=button |  |  |
| step2_products.html <button> aria-label=펼치기 ▾ | templates/orders/wizard/step2_products.html:11 | type=button |  |  |
| step2_products.html <input> data-wizard-field | templates/orders/wizard/step2_products.html:17, templates/orders/wizard/step2_products.html:53, templates/orders/wizard/step2_products.html:57, templates/orders/wizard/step2_products.html:70 |  |  |  |
| step2_products.html <textarea> data-product-field=spec_width 가로(총폭) — 복합 표기 가능 | templates/orders/wizard/step2_products.html:26 |  |  |  |
| step2_products.html <input> data-product-field=spec_depth 깊이 | templates/orders/wizard/step2_products.html:34 |  |  |  |
| step2_products.html <input> data-product-field=spec_height 높이 | templates/orders/wizard/step2_products.html:38 |  |  |  |
| step2_products.html <button> data-spec-del − | templates/orders/wizard/step2_products.html:40 | type=button |  |  |
| step2_products.html <button> data-spec-add ＋ 규격 1행 추가 | templates/orders/wizard/step2_products.html:44 | type=button |  |  |
| step2_products.html <textarea> data-wizard-field 상담 | templates/orders/wizard/step2_products.html:48, templates/orders/wizard/step2_products.html:62, templates/orders/wizard/step2_products.html:66 |  |  |  |
| step2_products.html <textarea> data-wizard-field | templates/orders/wizard/step2_products.html:74 |  |  |  |
| step2_products.html <button> data-action=camera 📷 촬영 | templates/orders/wizard/step2_products.html:80 | type=button |  |  |
| step2_products.html <button> data-action=gallery 🖼 갤러리 | templates/orders/wizard/step2_products.html:81 | type=button |  |  |
| step2_products.html <input> id=wiz-attach-input-0 | templates/orders/wizard/step2_products.html:83 | type=file |  |  |
| step2_products.html <input> class=visually-hidden foms-photo-capture__gallery-input | templates/orders/wizard/step2_products.html:85 | type=file |  |  |
| step2_products.html <input> id=wiz-deposit-amount 숫자 입력 시 1,000단위 쉼표가 적용됩니다. | templates/orders/wizard/step2_products.html:101 | type=text |  |  |
| step2_products.html <button> id=foms-wizard-add-product + 제품 추가 | templates/orders/wizard/step2_products.html:112 | type=button |  |  |
| step3_schedule.html <input> id=wiz-measurement-date | templates/orders/wizard/step3_schedule.html:8 | type=date |  |  |
| step3_schedule.html <select> id=wiz-measurement-time-mode | templates/orders/wizard/step3_schedule.html:12 |  |  |  |
| step3_schedule.html <input> id=wiz-measurement-time-custom | templates/orders/wizard/step3_schedule.html:16 | type=text |  |  |
| step3_schedule.html <input> id=wiz-measurement-time | templates/orders/wizard/step3_schedule.html:17 | type=hidden |  |  |
| step3_schedule.html <input> id=wiz-construction-date | templates/orders/wizard/step3_schedule.html:21 | type=date |  |  |
| step3_schedule.html <select> id=wiz-construction-time-mode | templates/orders/wizard/step3_schedule.html:25 |  |  |  |
| step3_schedule.html <input> id=wiz-construction-time-custom | templates/orders/wizard/step3_schedule.html:29 | type=text |  |  |
| step3_schedule.html <input> id=wiz-construction-time | templates/orders/wizard/step3_schedule.html:30 | type=hidden |  |  |
| step3_schedule.html <select> id=wiz-sales-manager | templates/orders/wizard/step3_schedule.html:37 |  |  |  |
| step3_schedule.html <select> id=wiz-construction-manager | templates/orders/wizard/step3_schedule.html:44 |  |  |  |
| step3_schedule.html <input> id=wiz-flag-regional | templates/orders/wizard/step3_schedule.html:55 | type=checkbox |  |  |
| step3_schedule.html <input> id=wiz-flag-factory2 | templates/orders/wizard/step3_schedule.html:62 | type=checkbox |  |  |
| step3_schedule.html <input> id=wiz-flag-urgent | templates/orders/wizard/step3_schedule.html:69 | type=checkbox |  |  |
| step3_schedule.html <select> id=wiz-regional-construction-type | templates/orders/wizard/step3_schedule.html:80 |  |  |  |
| step3_schedule.html <input> id=wiz-load-date | templates/orders/wizard/step3_schedule.html:87 | type=date |  |  |
| step3_schedule.html <textarea> id=wiz-urgent-reason | templates/orders/wizard/step3_schedule.html:93 |  |  |  |
| step3_schedule.html <textarea> id=wiz-notes | templates/orders/wizard/step3_schedule.html:99 |  |  |  |
| step4_confirm.html <button> data-wizard-goto=1 편집 | templates/orders/wizard/step4_confirm.html:12 | type=button |  |  |
| step4_confirm.html <button> data-wizard-goto=2 편집 | templates/orders/wizard/step4_confirm.html:20 | type=button |  |  |
| step4_confirm.html <button> data-wizard-goto=3 편집 | templates/orders/wizard/step4_confirm.html:28 | type=button |  |  |
| step4_confirm.html <button> id=foms-wizard-alimtalk-btn | templates/orders/wizard/step4_confirm.html:59 | type=button |  |  |
| step4_confirm.html <button> id=foms-wizard-register-only PUSH 없이 주문만 등록 | templates/orders/wizard/step4_confirm.html:69 | type=button |  |  |
| step4_confirm.html <input> id=foms-wizard-send-sheet-note | templates/orders/wizard/step4_confirm.html:89 | type=text |  |  |
| step4_confirm.html <button> id=foms-wizard-send-cancel 취소 | templates/orders/wizard/step4_confirm.html:92 | type=button |  |  |
| step4_confirm.html <button> id=foms-wizard-send-confirm 발송 | templates/orders/wizard/step4_confirm.html:93 | type=button |  |  |
| step4_confirm.html <button> id=foms-wizard-send-register-only PUSH 없이 주문만 등록 | templates/orders/wizard/step4_confirm.html:95 | type=button |  |  |
| wizard_shell.html <button> id=foms-wizard-close ✕ | templates/orders/wizard/wizard_shell.html:27 | type=button |  |  |
| wizard_shell.html <button> data-wizard-help ? | templates/orders/wizard/wizard_shell.html:29 | type=button |  |  |
| wizard_shell.html <button> id=foms-wizard-prev 이전 | templates/orders/wizard/wizard_shell.html:49 | type=button |  |  |
| wizard_shell.html <button> id=foms-wizard-next 다음 → | templates/orders/wizard/wizard_shell.html:50 | type=button |  |  |
| wizard_shell.html <button> id=foms-wizard-recover-btn 복구 | templates/orders/wizard/wizard_shell.html:55 | type=button |  |  |
| wizard_shell.html <button> data-conflict=mine 내 변경 유지 | templates/orders/wizard/wizard_shell.html:63 | type=button |  |  |
| wizard_shell.html <button> data-conflict=remote 다른 기기 내용 | templates/orders/wizard/wizard_shell.html:64 | type=button |  |  |
| wizard_shell.html <button> data-conflict=merge 병합 | templates/orders/wizard/wizard_shell.html:65 | type=button |  |  |
| wizard_shell.html <button> data-conflict=dismiss 나중에 | templates/orders/wizard/wizard_shell.html:66 | type=button |  |  |

## JS 듣는 움직임 (243)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-dashboard-drawing-request.js change | static/js/cs/as-dashboard-drawing-request.js:252 |  | frontend/drawing_base/request_drawer/drawer.ts, frontend/drawing_detail/cards/as-files.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| as-dashboard-drawing-request.js keydown | static/js/cs/as-dashboard-drawing-request.js:253, static/js/cs/as-dashboard-drawing-request.js:295 |  | frontend/drawing_base/fix/sheet-factory.ts, frontend/drawing_detail/cards/final-pen.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| as-dashboard-drawing-request.js paste | static/js/cs/as-dashboard-drawing-request.js:256 |  |  |  |
| as-dashboard-drawing-request.js dragover | static/js/cs/as-dashboard-drawing-request.js:262 |  | frontend/drawing_wizard/core/image-add.ts, frontend/drawing_wizard/v2/chrome.ts 등 3곳 |  |
| as-dashboard-drawing-request.js dragleave | static/js/cs/as-dashboard-drawing-request.js:268 |  | frontend/drawing_wizard/core/image-add.ts, frontend/drawing_wizard/v2/chrome.ts 등 3곳 |  |
| as-dashboard-drawing-request.js drop | static/js/cs/as-dashboard-drawing-request.js:269 |  | frontend/drawing_wizard/core/image-add.ts, frontend/drawing_wizard/v2/chrome.ts 등 3곳 |  |
| as-dashboard-drawing-request.js click | static/js/cs/as-dashboard-drawing-request.js:275, static/js/cs/as-dashboard-drawing-request.js:284 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| agent-note.js click | static/js/drawing/agent-note.js:49 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| bom-form.js click | static/js/drawing/bom-form.js:55, static/js/drawing/bom-form.js:120, static/js/drawing/bom-form.js:133, static/js/drawing/bom-form.js:173, static/js/drawing/bom-form.js:178 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| bom-form.js change | static/js/drawing/bom-form.js:72 |  | frontend/drawing_wizard/bom/form.ts, frontend/drawing_detail/cards/transfer-fix-form.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| bom-form.js input | static/js/drawing/bom-form.js:87 |  | frontend/drawing_wizard/bom/form.ts, frontend/drawing_wizard/bom/rules.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| bom-panel.js click | static/js/drawing/bom-panel.js:78, static/js/drawing/bom-panel.js:205, static/js/drawing/bom-panel.js:209, static/js/drawing/bom-panel.js:217 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| bom-panel.js pointerdown | static/js/drawing/bom-panel.js:130 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/core/form-layout.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| bom-panel.js pointermove | static/js/drawing/bom-panel.js:135 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/core/form-layout.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| bom-panel.js pointerup | static/js/drawing/bom-panel.js:137 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/core/form-layout.ts 등 4곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| bom-panel.js pointercancel | static/js/drawing/bom-panel.js:138 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/core/form-layout.ts 등 4곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| bom-panel.js keydown | static/js/drawing/bom-panel.js:139 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/bom/rules-dialog.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| bom-results.js click | static/js/drawing/bom-results.js:87 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| bom-rules-dialog.js click | static/js/drawing/bom-rules-dialog.js:69, static/js/drawing/bom-rules-dialog.js:90 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| bom-rules-dialog.js keydown | static/js/drawing/bom-rules-dialog.js:71, static/js/drawing/bom-rules-dialog.js:75 |  | frontend/drawing_wizard/bom/rules-dialog.ts, frontend/drawing_wizard/bom/panel.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| bom-rules-dialog.js close | static/js/drawing/bom-rules-dialog.js:76 |  | frontend/drawing_wizard/bom/rules-dialog.ts, frontend/drawing_base/fix/send.ts 등 5곳 |  |
| bom-rules.js input | static/js/drawing/bom-rules.js:115 |  | frontend/drawing_wizard/bom/rules.ts, frontend/drawing_wizard/bom/form.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| bom-rules.js click | static/js/drawing/bom-rules.js:178, static/js/drawing/bom-rules.js:183 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-fix-picks.js click | static/js/drawing/drawing-fix-picks.js:153 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-fix-send.js click | static/js/drawing/drawing-fix-send.js:98, static/js/drawing/drawing-fix-send.js:99 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-fix-send.js close | static/js/drawing/drawing-fix-send.js:100 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_base/fix/sheet-factory.ts 등 5곳 |  |
| drawing-item-link.js click | static/js/drawing/drawing-item-link.js:92, static/js/drawing/drawing-item-link.js:207 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-item-link.js change | static/js/drawing/drawing-item-link.js:208 |  | frontend/drawing_detail/cards/item-link.ts, frontend/drawing_base/customer/ok-scope.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-item-link.js show.bs.modal | static/js/drawing/drawing-item-link.js:209 |  | frontend/drawing_detail/cards/item-link.ts, frontend/drawing_base/items/item-cancel.ts 등 8곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-drawing-final-pen-zoom.js touchstart | static/js/drawing/foms-drawing-final-pen-zoom.js:211 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_wizard/core/wire-view.ts |  |
| foms-drawing-final-pen-zoom.js touchmove | static/js/drawing/foms-drawing-final-pen-zoom.js:212 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_wizard/core/wire-view.ts |  |
| foms-drawing-final-pen-zoom.js touchend | static/js/drawing/foms-drawing-final-pen-zoom.js:213 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_wizard/core/wire-view.ts |  |
| foms-drawing-final-pen-zoom.js touchcancel | static/js/drawing/foms-drawing-final-pen-zoom.js:214 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_wizard/core/wire-view.ts |  |
| foms-drawing-final-pen-zoom.js wheel | static/js/drawing/foms-drawing-final-pen-zoom.js:215 |  | frontend/drawing_detail/cards/final-pen-gestures.ts | 누르기 drawing_workbench_hand |
| foms-drawing-final-pen-zoom.js mousedown | static/js/drawing/foms-drawing-final-pen-zoom.js:216 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_wizard/core/pointer.ts 등 4곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-drawing-final-pen-zoom.js mousemove | static/js/drawing/foms-drawing-final-pen-zoom.js:224 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_wizard/core/selection.ts 등 5곳 |  |
| foms-drawing-final-pen-zoom.js mouseup | static/js/drawing/foms-drawing-final-pen-zoom.js:225 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_wizard/core/selection.ts 등 4곳 |  |
| foms-drawing-final-pen-zoom.js resize | static/js/drawing/foms-drawing-final-pen-zoom.js:227 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_detail/cards/final-pen.ts 등 6곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-drawing-final-pen.js load | static/js/drawing/foms-drawing-final-pen.js:51 |  | frontend/drawing_detail/cards/final-pen-engines.ts, frontend/drawing_base/request_drawer/drawer.ts 등 3곳 | 누르기 drawing_workbench_hand |
| foms-drawing-final-pen.js error | static/js/drawing/foms-drawing-final-pen.js:52 |  | frontend/drawing_detail/cards/final-pen-engines.ts, frontend/drawing_base/customer/ok.ts 등 5곳 |  |
| foms-drawing-final-pen.js click | static/js/drawing/foms-drawing-final-pen.js:224, static/js/drawing/foms-drawing-final-pen.js:285 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| foms-drawing-final-pen.js input | static/js/drawing/foms-drawing-final-pen.js:248 |  | frontend/drawing_detail/cards/final-pen.ts, frontend/drawing_base/customer/ok-scope.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-drawing-final-pen.js keydown | static/js/drawing/foms-drawing-final-pen.js:254, static/js/drawing/foms-drawing-final-pen.js:291 |  | frontend/drawing_detail/cards/final-pen.ts, frontend/drawing_base/fix/sheet-factory.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-drawing-final-pen.js blur | static/js/drawing/foms-drawing-final-pen.js:259 |  | frontend/drawing_detail/cards/final-pen.ts, frontend/drawing_wizard/core/stage.ts 등 6곳 |  |
| foms-drawing-final-pen.js resize | static/js/drawing/foms-drawing-final-pen.js:290 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_detail/cards/final-pen.ts 등 6곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| hotfix-factory-pick.js click | static/js/drawing/hotfix-factory-pick.js:178 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| hotfix-factory-pick.js show.bs.modal | static/js/drawing/hotfix-factory-pick.js:209 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/customer/ok.ts 등 8곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| hotfix-factory-pick.js change | static/js/drawing/hotfix-factory-pick.js:212 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_wizard/core/part-pick.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| hotfix-factory-pick.js DOMContentLoaded | static/js/drawing/hotfix-factory-pick.js:215 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| image-crop.js click | static/js/drawing/image-crop.js:184, static/js/drawing/image-crop.js:185, static/js/drawing/image-crop.js:187 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| image-crop.js keydown | static/js/drawing/image-crop.js:188 |  | frontend/drawing_wizard/image/crop.ts, frontend/drawing_base/fix/sheet-factory.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| image-crop.js resize | static/js/drawing/image-crop.js:189 |  | frontend/drawing_wizard/image/crop.ts, frontend/drawing_detail/cards/final-pen-gestures.ts 등 6곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| image-crop.js scroll | static/js/drawing/image-crop.js:190 |  | frontend/drawing_wizard/image/crop.ts, frontend/drawing_wizard/frame/appbar.ts |  |
| image-crop.js DOMContentLoaded | static/js/drawing/image-crop.js:198 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| order-change-banner.js click | static/js/drawing/order-change-banner.js:149 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| part-arrange.js click | static/js/drawing/part-arrange.js:179 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| part-arrange.js cancel | static/js/drawing/part-arrange.js:184 |  | frontend/drawing_wizard/part/arrange.ts, frontend/drawing_base/customer/ok-scope.ts 등 7곳 |  |
| part-arrange.js keydown | static/js/drawing/part-arrange.js:185 |  | frontend/drawing_wizard/part/arrange.ts, frontend/drawing_wizard/core/part-pick.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| part-status.js click | static/js/drawing/part-status.js:145, static/js/drawing/part-status.js:149 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| part-status.js resize | static/js/drawing/part-status.js:171 |  | frontend/drawing_wizard/part/status.ts, frontend/drawing_detail/cards/final-pen-gestures.ts 등 6곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| review-card.js click | static/js/drawing/review-card.js:58, static/js/drawing/review-card.js:74, static/js/drawing/review-card.js:78 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| review-card.js keydown | static/js/drawing/review-card.js:64 |  | frontend/drawing_wizard/review/card.ts, frontend/drawing_base/fix/sheet-factory.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| save-send.js change | static/js/drawing/save-send.js:282, static/js/drawing/save-send.js:284 |  | frontend/drawing_base/customer/send.ts, frontend/drawing_base/customer/ok-scope.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| save-send.js input | static/js/drawing/save-send.js:283 |  | frontend/drawing_base/customer/send.ts, frontend/drawing_base/customer/ok-scope.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| save-send.js click | static/js/drawing/save-send.js:285, static/js/drawing/save-send.js:286, static/js/drawing/save-send.js:292 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| save-send.js keydown | static/js/drawing/save-send.js:287 |  | frontend/drawing_base/fix/sheet-factory.ts, frontend/drawing_detail/cards/final-pen.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| sheet-factory.js click | static/js/drawing/sheet-factory.js:79, static/js/drawing/sheet-factory.js:85 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| sheet-factory.js keydown | static/js/drawing/sheet-factory.js:87 |  | frontend/drawing_base/fix/sheet-factory.ts, frontend/drawing_detail/cards/final-pen.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| sheet-factory.js close | static/js/drawing/sheet-factory.js:88 |  | frontend/drawing_base/fix/sheet-factory.ts, frontend/drawing_base/fix/send.ts 등 5곳 |  |
| v2-check.js click | static/js/drawing/v2-check.js:125, static/js/drawing/v2-check.js:135, static/js/drawing/v2-check.js:209 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| v2-check.js mouseenter | static/js/drawing/v2-check.js:126 |  | frontend/drawing_wizard/v2/check.ts |  |
| v2-check.js mouseleave | static/js/drawing/v2-check.js:127 |  | frontend/drawing_wizard/v2/check.ts |  |
| v2-check.js change | static/js/drawing/v2-check.js:142 |  | frontend/drawing_wizard/v2/check.ts, frontend/drawing_wizard/v2/chrome.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| v2-check.js focusin | static/js/drawing/v2-check.js:145 |  | frontend/drawing_wizard/v2/check.ts |  |
| v2-check.js focusout | static/js/drawing/v2-check.js:206 |  | frontend/drawing_wizard/v2/check.ts |  |
| v2-chrome.js click | static/js/drawing/v2-chrome.js:35, static/js/drawing/v2-chrome.js:46, static/js/drawing/v2-chrome.js:52, static/js/drawing/v2-chrome.js:68, static/js/drawing/v2-chrome.js:100 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| v2-chrome.js keydown | static/js/drawing/v2-chrome.js:62 |  | frontend/drawing_wizard/v2/chrome.ts, frontend/drawing_wizard/v2/notes.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| v2-chrome.js dragover | static/js/drawing/v2-chrome.js:69 |  | frontend/drawing_wizard/v2/chrome.ts, frontend/drawing_wizard/v2/left.ts 등 3곳 |  |
| v2-chrome.js dragleave | static/js/drawing/v2-chrome.js:70 |  | frontend/drawing_wizard/v2/chrome.ts, frontend/drawing_wizard/v2/left.ts 등 3곳 |  |
| v2-chrome.js drop | static/js/drawing/v2-chrome.js:71 |  | frontend/drawing_wizard/v2/chrome.ts, frontend/drawing_wizard/v2/left.ts 등 3곳 |  |
| v2-chrome.js change | static/js/drawing/v2-chrome.js:83 |  | frontend/drawing_wizard/v2/chrome.ts, frontend/drawing_wizard/v2/check.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| v2-left.js click | static/js/drawing/v2-left.js:52, static/js/drawing/v2-left.js:79, static/js/drawing/v2-left.js:97, static/js/drawing/v2-left.js:144, static/js/drawing/v2-left.js:181, static/js/drawing/v2-left.js:200 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| v2-left.js change | static/js/drawing/v2-left.js:55 |  | frontend/drawing_wizard/v2/left.ts, frontend/drawing_wizard/v2/check.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| v2-left.js dragstart | static/js/drawing/v2-left.js:82 |  | frontend/drawing_wizard/v2/left.ts, frontend/drawing_wizard/core/side-lists.ts 등 3곳 |  |
| v2-left.js dragover | static/js/drawing/v2-left.js:119 |  | frontend/drawing_wizard/v2/left.ts, frontend/drawing_wizard/v2/chrome.ts 등 3곳 |  |
| v2-left.js dragleave | static/js/drawing/v2-left.js:122 |  | frontend/drawing_wizard/v2/left.ts, frontend/drawing_wizard/v2/chrome.ts 등 3곳 |  |
| v2-left.js drop | static/js/drawing/v2-left.js:123 |  | frontend/drawing_wizard/v2/left.ts, frontend/drawing_wizard/v2/chrome.ts 등 3곳 |  |
| v2-left.js blur | static/js/drawing/v2-left.js:271 |  | frontend/drawing_wizard/v2/left.ts, frontend/drawing_detail/cards/final-pen.ts 등 6곳 |  |
| v2-notes.js click | static/js/drawing/v2-notes.js:31 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| v2-notes.js keydown | static/js/drawing/v2-notes.js:115, static/js/drawing/v2-notes.js:152, static/js/drawing/v2-notes.js:186 |  | frontend/drawing_wizard/v2/notes.ts, frontend/drawing_wizard/v2/chrome.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| v2-notes.js change | static/js/drawing/v2-notes.js:127 |  | frontend/drawing_wizard/v2/notes.ts, frontend/drawing_wizard/v2/check.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| v2-right.js click | static/js/drawing/v2-right.js:58, static/js/drawing/v2-right.js:59, static/js/drawing/v2-right.js:62, static/js/drawing/v2-right.js:118, static/js/drawing/v2-right.js:165, static/js/drawing/v2-right.js:172, static/js/drawing/v2-right.js:194, static/js/drawing/v2-right.js:253, static/js/drawing/v2-right.js:269 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| v2-shell.js DOMContentLoaded | static/js/drawing/v2-shell.js:295 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| v2-size.js click | static/js/drawing/v2-size.js:50 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| v2-size.js input | static/js/drawing/v2-size.js:60 |  | frontend/drawing_wizard/v2/size.ts, frontend/drawing_wizard/v2/notes.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| v2-size.js change | static/js/drawing/v2-size.js:61 |  | frontend/drawing_wizard/v2/size.ts, frontend/drawing_wizard/v2/check.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard-alert-bridge.js DOMContentLoaded | static/js/drawing/wizard-alert-bridge.js:57 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| wizard-appbar.js keydown | static/js/drawing/wizard-appbar.js:168 |  | frontend/drawing_wizard/frame/appbar.ts, frontend/drawing_wizard/bom/panel.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard-appbar.js scroll | static/js/drawing/wizard-appbar.js:177 |  | frontend/drawing_wizard/frame/appbar.ts, frontend/drawing_wizard/image/crop.ts |  |
| wizard-appbar.js resize | static/js/drawing/wizard-appbar.js:184 |  | frontend/drawing_wizard/frame/appbar.ts, frontend/drawing_wizard/image/crop.ts 등 6곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard-as.js click | static/js/drawing/wizard-as.js:150 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| wizard-as.js DOMContentLoaded | static/js/drawing/wizard-as.js:198 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| wizard-chrome.js click | static/js/drawing/wizard-chrome.js:132, static/js/drawing/wizard-chrome.js:139 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| wizard-factory.js click | static/js/drawing/wizard-factory.js:83, static/js/drawing/wizard-factory.js:108 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| wizard-factory.js DOMContentLoaded | static/js/drawing/wizard-factory.js:160 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| wizard-toast.js close | static/js/drawing/wizard-toast.js:88 |  | frontend/drawing_wizard/frame/toast.ts, frontend/drawing_wizard/bom/rules-dialog.ts 등 5곳 |  |
| wizard-ui-switch.js click | static/js/drawing/wizard-ui-switch.js:45 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| wizard-ui-switch.js DOMContentLoaded | static/js/drawing/wizard-ui-switch.js:51 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| wizard.js focus | static/js/drawing/wizard.js:835 |  | frontend/drawing_wizard/core/form.ts |  |
| wizard.js input | static/js/drawing/wizard.js:836, static/js/drawing/wizard.js:3234, static/js/drawing/wizard.js:6493, static/js/drawing/wizard.js:7049, static/js/foms/wizard.js:788, static/js/foms/wizard.js:1251 |  | frontend/drawing_wizard/bom/form.ts, frontend/drawing_wizard/bom/rules.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js click | static/js/drawing/wizard.js:842, static/js/drawing/wizard.js:844, static/js/drawing/wizard.js:2002, static/js/drawing/wizard.js:4148, static/js/drawing/wizard.js:4266, static/js/drawing/wizard.js:4398, static/js/drawing/wizard.js:4407, static/js/drawing/wizard.js:4558, static/js/drawing/wizard.js:4565, static/js/drawing/wizard.js:4571, static/js/drawing/wizard.js:4581, static/js/drawing/wizard.js:4782, static/js/drawing/wizard.js:4941, static/js/drawing/wizard.js:4949, static/js/drawing/wizard.js:4984, static/js/drawing/wizard.js:4996, static/js/drawing/wizard.js:5005, static/js/drawing/wizard.js:5019, static/js/drawing/wizard.js:5109, static/js/drawing/wizard.js:5118, static/js/drawing/wizard.js:6303, static/js/drawing/wizard.js:6396, static/js/drawing/wizard.js:6398, static/js/drawing/wizard.js:6400, static/js/drawing/wizard.js:6403, static/js/drawing/wizard.js:6406, static/js/drawing/wizard.js:6409, static/js/drawing/wizard.js:6410, static/js/drawing/wizard.js:6411, static/js/drawing/wizard.js:6412, static/js/drawing/wizard.js:6413, static/js/drawing/wizard.js:6414, static/js/drawing/wizard.js:6415, static/js/drawing/wizard.js:6418, static/js/drawing/wizard.js:6421, static/js/drawing/wizard.js:6423, static/js/drawing/wizard.js:6424, static/js/drawing/wizard.js:6426, static/js/drawing/wizard.js:6428, static/js/drawing/wizard.js:6431, static/js/drawing/wizard.js:6438, static/js/drawing/wizard.js:6439, static/js/drawing/wizard.js:6440, static/js/drawing/wizard.js:6442, static/js/drawing/wizard.js:6445, static/js/drawing/wizard.js:6450, static/js/drawing/wizard.js:6455, static/js/drawing/wizard.js:6457, static/js/drawing/wizard.js:6462, static/js/drawing/wizard.js:6465, static/js/drawing/wizard.js:6468, static/js/drawing/wizard.js:6471, static/js/drawing/wizard.js:6474, static/js/drawing/wizard.js:6477, static/js/drawing/wizard.js:6483, static/js/drawing/wizard.js:6492, static/js/drawing/wizard.js:6496, static/js/drawing/wizard.js:6497, static/js/drawing/wizard.js:6498, static/js/drawing/wizard.js:6502, static/js/drawing/wizard.js:6503, static/js/drawing/wizard.js:6505, static/js/drawing/wizard.js:6507, static/js/drawing/wizard.js:6508, static/js/drawing/wizard.js:6530, static/js/drawing/wizard.js:6535, static/js/drawing/wizard.js:6539, static/js/drawing/wizard.js:6543, static/js/drawing/wizard.js:6552, static/js/drawing/wizard.js:6561, static/js/drawing/wizard.js:6569, static/js/drawing/wizard.js:6571, static/js/drawing/wizard.js:6572, static/js/drawing/wizard.js:6573, static/js/drawing/wizard.js:6575, static/js/drawing/wizard.js:6577, static/js/drawing/wizard.js:6582, static/js/drawing/wizard.js:6585, static/js/drawing/wizard.js:6590, static/js/drawing/wizard.js:6595, static/js/drawing/wizard.js:6602, static/js/drawing/wizard.js:6605, static/js/drawing/wizard.js:7050, static/js/drawing/wizard.js:7051, static/js/drawing/wizard.js:7256, static/js/drawing/wizard.js:7257, static/js/foms/wizard.js:1229, static/js/foms/wizard.js:1295, static/js/foms/wizard.js:1364, static/js/foms/wizard.js:1375, static/js/foms/wizard.js:1402, static/js/foms/wizard.js:1410, static/js/foms/wizard.js:1437, static/js/foms/wizard.js:1465 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| wizard.js change | static/js/drawing/wizard.js:845, static/js/drawing/wizard.js:1988, static/js/drawing/wizard.js:6486, static/js/drawing/wizard.js:6524, static/js/drawing/wizard.js:6584, static/js/drawing/wizard.js:7253, static/js/foms/wizard.js:1276, static/js/foms/wizard.js:1283 |  | frontend/drawing_wizard/bom/form.ts, frontend/drawing_wizard/core/autofill.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js pointerdown | static/js/drawing/wizard.js:1008, static/js/drawing/wizard.js:1976 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/core/form-layout.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js pointermove | static/js/drawing/wizard.js:1021, static/js/drawing/wizard.js:2842, static/js/drawing/wizard.js:2902 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/core/form-layout.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js pointerup | static/js/drawing/wizard.js:1046, static/js/drawing/wizard.js:2843, static/js/drawing/wizard.js:2903 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/core/form-layout.ts 등 4곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js pointercancel | static/js/drawing/wizard.js:1047, static/js/drawing/wizard.js:2844, static/js/drawing/wizard.js:2904 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/core/form-layout.ts 등 4곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js load | static/js/drawing/wizard.js:1363 |  | frontend/drawing_wizard/core/nodes.ts, frontend/drawing_base/request_drawer/drawer.ts 등 3곳 | 누르기 drawing_workbench_hand |
| wizard.js blur | static/js/drawing/wizard.js:1453, static/js/drawing/wizard.js:3217, static/js/drawing/wizard.js:4713, static/js/drawing/wizard.js:6863, static/js/drawing/wizard.js:6899, static/js/foms/wizard.js:818 |  | frontend/drawing_wizard/core/stage.ts, frontend/drawing_wizard/core/tabs.ts 등 6곳 |  |
| wizard.js keydown | static/js/drawing/wizard.js:1975, static/js/drawing/wizard.js:3222, static/js/drawing/wizard.js:4705, static/js/drawing/wizard.js:6674, static/js/drawing/wizard.js:6847, static/js/drawing/wizard.js:6894, static/js/foms/wizard.js:780 |  | frontend/drawing_wizard/bom/panel.ts, frontend/drawing_wizard/bom/rules-dialog.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js mousemove | static/js/drawing/wizard.js:2604, static/js/drawing/wizard.js:2700, static/js/drawing/wizard.js:6842 |  | frontend/drawing_wizard/core/selection.ts, frontend/drawing_wizard/core/shape-draw.ts 등 5곳 |  |
| wizard.js mouseup | static/js/drawing/wizard.js:2605, static/js/drawing/wizard.js:2701, static/js/drawing/wizard.js:6843 |  | frontend/drawing_wizard/core/selection.ts, frontend/drawing_wizard/core/shape-draw.ts 등 4곳 |  |
| wizard.js dragenter | static/js/drawing/wizard.js:4061 |  | frontend/drawing_wizard/core/image-add.ts |  |
| wizard.js dragover | static/js/drawing/wizard.js:4067 |  | frontend/drawing_wizard/core/image-add.ts, frontend/drawing_wizard/v2/chrome.ts 등 3곳 |  |
| wizard.js dragleave | static/js/drawing/wizard.js:4073 |  | frontend/drawing_wizard/core/image-add.ts, frontend/drawing_wizard/v2/chrome.ts 등 3곳 |  |
| wizard.js drop | static/js/drawing/wizard.js:4078 |  | frontend/drawing_wizard/core/image-add.ts, frontend/drawing_wizard/v2/chrome.ts 등 3곳 |  |
| wizard.js dragstart | static/js/drawing/wizard.js:4271 |  | frontend/drawing_wizard/core/side-lists.ts, frontend/drawing_wizard/core/stage.ts 등 3곳 |  |
| wizard.js dblclick | static/js/drawing/wizard.js:4560 |  | frontend/drawing_wizard/core/nodes.ts, frontend/drawing_wizard/core/stage.ts 등 3곳 |  |
| wizard.js keyup | static/js/drawing/wizard.js:4712, static/js/drawing/wizard.js:6856, static/js/drawing/wizard.js:6898 |  | frontend/drawing_wizard/core/stage.ts, frontend/drawing_wizard/core/tabs.ts 등 3곳 |  |
| wizard.js mousedown | static/js/drawing/wizard.js:6519, static/js/drawing/wizard.js:6834 |  | frontend/drawing_wizard/core/pointer.ts, frontend/drawing_wizard/core/stage.ts 등 4곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js paste | static/js/drawing/wizard.js:6615 |  |  |  |
| wizard.js copy | static/js/drawing/wizard.js:6670 |  | frontend/drawing_wizard/core/image-add.ts, frontend/drawing_wizard/core/side-lists.ts 등 3곳 |  |
| wizard.js cut | static/js/drawing/wizard.js:6671 |  |  |  |
| wizard.js scroll | static/js/drawing/wizard.js:6801 |  | frontend/drawing_wizard/frame/appbar.ts, frontend/drawing_wizard/image/crop.ts |  |
| wizard.js resize | static/js/drawing/wizard.js:6802 |  | frontend/drawing_wizard/frame/appbar.ts, frontend/drawing_wizard/image/crop.ts 등 6곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js wheel | static/js/drawing/wizard.js:6874 |  | frontend/drawing_detail/cards/final-pen-gestures.ts | 누르기 drawing_workbench_hand |
| wizard.js touchstart | static/js/drawing/wizard.js:6970 |  | frontend/drawing_wizard/core/wire-view.ts, frontend/drawing_detail/cards/final-pen-gestures.ts |  |
| wizard.js touchmove | static/js/drawing/wizard.js:6977 |  | frontend/drawing_wizard/core/wire-view.ts, frontend/drawing_detail/cards/final-pen-gestures.ts |  |
| wizard.js touchend | static/js/drawing/wizard.js:6978 |  | frontend/drawing_wizard/core/wire-view.ts, frontend/drawing_detail/cards/final-pen-gestures.ts |  |
| wizard.js touchcancel | static/js/drawing/wizard.js:6979 |  | frontend/drawing_wizard/core/wire-view.ts, frontend/drawing_detail/cards/final-pen-gestures.ts |  |
| wizard.js beforeunload | static/js/drawing/wizard.js:6987 |  |  |  |
| wizard.js cancel | static/js/drawing/wizard.js:7052 |  | frontend/drawing_wizard/core/room-push.ts, frontend/drawing_wizard/part/arrange.ts 등 7곳 |  |
| wizard.js DOMContentLoaded | static/js/drawing/wizard.js:7424, static/js/foms/wizard.js:1487 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| workbench-as-files.js click | static/js/drawing/workbench-as-files.js:116 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-as-files.js change | static/js/drawing/workbench-as-files.js:128 |  | frontend/drawing_detail/cards/as-files.ts, frontend/drawing_workbench/list/go.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-as.js click | static/js/drawing/workbench-as.js:231 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-as.js submit | static/js/drawing/workbench-as.js:268 |  | frontend/drawing_detail/cards/as.ts |  |
| workbench-board-actions.js click | static/js/drawing/workbench-board-actions.js:106 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-board-actions.js keydown | static/js/drawing/workbench-board-actions.js:107 |  | frontend/drawing_workbench/list/board-actions.ts, frontend/drawing_workbench/list/go.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-board-actions.js input | static/js/drawing/workbench-board-actions.js:108 |  | frontend/drawing_workbench/list/board-actions.ts, frontend/drawing_workbench/list/board-as-search.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-board-actions.js resize | static/js/drawing/workbench-board-actions.js:123 |  | frontend/drawing_workbench/list/board-main.ts, frontend/drawing_detail/cards/final-pen-gestures.ts 등 6곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-board-actions.js DOMContentLoaded | static/js/drawing/workbench-board-actions.js:124 |  | frontend/drawing_workbench/list/board-main.ts, frontend/drawing_workbench/list/dashboard-main.ts 등 6곳 | 시험 tests/frontend/drawing_workbench/board-press.test.ts |
| workbench-board-actions.js foms:erp-shell-fragment-swapped | static/js/drawing/workbench-board-actions.js:126 |  | frontend/drawing_workbench/list/board-main.ts, frontend/drawing_workbench/list/dashboard-main.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-board-as-search.js input | static/js/drawing/workbench-board-as-search.js:111 |  | frontend/drawing_workbench/list/board-as-search.ts, frontend/drawing_workbench/list/board-actions.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-board-as-search.js DOMContentLoaded | static/js/drawing/workbench-board-as-search.js:121 |  | frontend/drawing_workbench/list/board-main.ts, frontend/drawing_workbench/list/dashboard-main.ts 등 6곳 | 시험 tests/frontend/drawing_workbench/board-press.test.ts |
| workbench-board-as-search.js foms:erp-shell-fragment-swapped | static/js/drawing/workbench-board-as-search.js:123 |  | frontend/drawing_workbench/list/board-main.ts, frontend/drawing_workbench/list/dashboard-main.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js click | static/js/drawing/workbench-dashboard.js:239, static/js/drawing/workbench-dashboard.js:275, static/js/drawing/workbench-dashboard.js:349, static/js/drawing/workbench-dashboard.js:395, static/js/drawing/workbench-dashboard.js:439 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-dashboard.js keydown | static/js/drawing/workbench-dashboard.js:251, static/js/drawing/workbench-dashboard.js:306, static/js/drawing/workbench-dashboard.js:445 |  | frontend/drawing_workbench/list/board-actions.ts, frontend/drawing_workbench/list/go.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js change | static/js/drawing/workbench-dashboard.js:458, static/js/drawing/workbench-dashboard.js:471 |  | frontend/drawing_workbench/list/go.ts, frontend/drawing_workbench/list/press.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js DOMContentLoaded | static/js/drawing/workbench-dashboard.js:482 |  | frontend/drawing_workbench/list/board-main.ts, frontend/drawing_workbench/list/dashboard-main.ts 등 6곳 | 시험 tests/frontend/drawing_workbench/dashboard-swap.test.ts |
| workbench-dashboard.js foms:erp-shell-fragment-swapped | static/js/drawing/workbench-dashboard.js:489 |  | frontend/drawing_workbench/list/board-main.ts, frontend/drawing_workbench/list/dashboard-main.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-drawing-fix.js click | static/js/drawing/workbench-drawing-fix.js:54, static/js/drawing/workbench-drawing-fix.js:55, static/js/drawing/workbench-drawing-fix.js:115 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-drawing-fix.js close | static/js/drawing/workbench-drawing-fix.js:56 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_base/fix/sheet-factory.ts 등 5곳 |  |
| workbench-factory-request.js input | static/js/drawing/workbench-factory-request.js:83 |  | frontend/drawing_workbench/list/assign.ts, frontend/drawing_workbench/list/board-actions.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-factory-request.js click | static/js/drawing/workbench-factory-request.js:84, static/js/drawing/workbench-factory-request.js:85, static/js/drawing/workbench-factory-request.js:127 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-factory-request.js close | static/js/drawing/workbench-factory-request.js:98 |  | frontend/drawing_base/fix/sheet-factory.ts, frontend/drawing_base/fix/send.ts 등 5곳 |  |
| workbench-remake.js click | static/js/drawing/workbench-remake.js:72 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-request-drawer-dismiss.js click | static/js/drawing/workbench-request-drawer-dismiss.js:34 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-request-drawer-live.js foms:dwrd-loaded | static/js/drawing/workbench-request-drawer-live.js:86 |  | frontend/drawing_base/request_drawer/live.ts, frontend/drawing_base/request_drawer/drawer.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer-live.js visibilitychange | static/js/drawing/workbench-request-drawer-live.js:87 |  | frontend/drawing_base/request_drawer/live.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer-live.js foms:erp-shell-fragment-swapped | static/js/drawing/workbench-request-drawer-live.js:90 |  | frontend/drawing_base/request_drawer/live.ts, frontend/drawing_base/request_drawer/drawer.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer-live.js DOMContentLoaded | static/js/drawing/workbench-request-drawer-live.js:93 |  | frontend/drawing_base/request_drawer/live.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| workbench-request-drawer.js click | static/js/drawing/workbench-request-drawer.js:282 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-request-drawer.js change | static/js/drawing/workbench-request-drawer.js:283, static/js/drawing/workbench-request-drawer.js:286 |  | frontend/drawing_base/request_drawer/drawer.ts, frontend/drawing_workbench/list/go.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer.js foms:erp-shell-fragment-swapped | static/js/drawing/workbench-request-drawer.js:284 |  | frontend/drawing_base/request_drawer/drawer.ts, frontend/drawing_base/request_drawer/live.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer.js DOMContentLoaded | static/js/drawing/workbench-request-drawer.js:287 |  | frontend/drawing_base/request_drawer/drawer.ts, frontend/drawing_base/request_drawer/live.ts 등 6곳 |  |
| workbench-sheet-factory.js click | static/js/drawing/workbench-sheet-factory.js:125, static/js/drawing/workbench-sheet-factory.js:130 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-sheet-factory.js change | static/js/drawing/workbench-sheet-factory.js:127 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_workbench/list/go.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-transfer-fix.js change | static/js/drawing/workbench-transfer-fix.js:168 |  | frontend/drawing_detail/cards/transfer-fix-form.ts, frontend/drawing_detail/cards/transfer-fix.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-transfer-fix.js click | static/js/drawing/workbench-transfer-fix.js:174 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| workbench-transfer-fix.js input | static/js/drawing/workbench-transfer-fix.js:181 |  | frontend/drawing_detail/cards/transfer-fix.ts, frontend/drawing_workbench/list/assign.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-transfer-fix.js show.bs.modal | static/js/drawing/workbench-transfer-fix.js:184 |  | frontend/drawing_detail/cards/transfer-fix.ts, frontend/drawing_base/fix/hotfix-factory-pick.ts 등 8곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| zoom-sharp.js change | static/js/drawing/zoom-sharp.js:36 |  | frontend/drawing_wizard/image/zoom-sharp.ts, frontend/drawing_base/customer/ok-scope.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-cancel-warn-mobile.js shown.bs.modal | static/js/foms/drawing-cancel-warn-mobile.js:76 |  | frontend/drawing_detail/cards/cancel-warn-mobile.ts |  |
| drawing-cancel-warn-mobile.js hidden.bs.modal | static/js/foms/drawing-cancel-warn-mobile.js:77 |  | frontend/drawing_detail/cards/cancel-warn-mobile.ts, frontend/drawing_base/customer/send.ts 등 3곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-cancel-warn-mobile.js click | static/js/foms/drawing-cancel-warn-mobile.js:112 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-customer-ok.js show.bs.modal | static/js/foms/drawing-customer-ok.js:198 |  | frontend/drawing_base/customer/ok.ts, frontend/drawing_base/customer/revision-edit.ts 등 8곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-customer-ok.js click | static/js/foms/drawing-customer-ok.js:203 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-customer-send-self-sms.js foms:self-sms | static/js/foms/drawing-customer-send-self-sms.js:20 |  | frontend/drawing_base/customer/send-self-sms.ts, frontend/drawing_base/customer/send.ts |  |
| drawing-customer-send-self-sms.js click | static/js/foms/drawing-customer-send-self-sms.js:47 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-customer-send-self-sms.js show.bs.modal | static/js/foms/drawing-customer-send-self-sms.js:65 |  | frontend/drawing_base/customer/send-self-sms.ts, frontend/drawing_base/customer/send.ts 등 8곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-customer-send.js show.bs.modal | static/js/foms/drawing-customer-send.js:267 |  | frontend/drawing_base/customer/send-self-sms.ts, frontend/drawing_base/customer/send.ts 등 8곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-customer-send.js hidden.bs.modal | static/js/foms/drawing-customer-send.js:273 |  | frontend/drawing_base/customer/send.ts, frontend/drawing_base/customer/urgent-call-pc.ts 등 3곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-customer-send.js change | static/js/foms/drawing-customer-send.js:283 |  | frontend/drawing_base/customer/send.ts, frontend/drawing_base/customer/ok-scope.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-customer-send.js input | static/js/foms/drawing-customer-send.js:284 |  | frontend/drawing_base/customer/send.ts, frontend/drawing_base/customer/ok-scope.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-customer-send.js click | static/js/foms/drawing-customer-send.js:285 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-handoff.js DOMContentLoaded | static/js/foms/drawing-handoff.js:139 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| drawing-handoff.js click | static/js/foms/drawing-handoff.js:144 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-item-cancel.js show.bs.modal | static/js/foms/drawing-item-cancel.js:72 |  | frontend/drawing_base/items/item-cancel.ts, frontend/drawing_detail/cards/item-link.ts 등 8곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-item-cancel.js click | static/js/foms/drawing-item-cancel.js:127 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-ok-scope.js click | static/js/foms/drawing-ok-scope.js:165 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-ok-scope.js change | static/js/foms/drawing-ok-scope.js:181 |  | frontend/drawing_base/customer/ok-scope.ts, frontend/drawing_base/customer/send.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-ok-scope.js input | static/js/foms/drawing-ok-scope.js:187 |  | frontend/drawing_base/customer/ok-scope.ts, frontend/drawing_base/customer/revision-edit.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-remove-one.js input | static/js/foms/drawing-remove-one.js:53 |  | frontend/drawing_base/items/remove-one.ts, frontend/drawing_base/customer/ok-scope.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-remove-one.js click | static/js/foms/drawing-remove-one.js:124 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-revision-edit.js show.bs.modal | static/js/foms/drawing-revision-edit.js:161 |  | frontend/drawing_base/customer/revision-edit.ts, frontend/drawing_base/customer/ok.ts 등 8곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-revision-edit.js click | static/js/foms/drawing-revision-edit.js:164 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-stray-files.js click | static/js/foms/drawing-stray-files.js:61 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| drawing-urgent-call-pc.js hidden.bs.modal | static/js/foms/drawing-urgent-call-pc.js:50 |  | frontend/drawing_base/customer/urgent-call-pc.ts, frontend/drawing_base/customer/send.ts 등 3곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-urgent-call-pc.js click | static/js/foms/drawing-urgent-call-pc.js:105 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| erp-quest-approve.js click | static/js/foms/erp-quest-approve.js:208 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| erp-quest-approve.js DOMContentLoaded | static/js/foms/erp-quest-approve.js:218 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| foms-drawing-alert.js click | static/js/foms/foms-drawing-alert.js:104, static/js/foms/foms-drawing-alert.js:107, static/js/foms/foms-drawing-alert.js:271 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| mobile-detail-quest.js DOMContentLoaded | static/js/foms/mobile-detail-quest.js:24 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| tablet-drawing-gallery.js click | static/js/foms/tablet-drawing-gallery.js:201, static/js/foms/tablet-drawing-gallery.js:202, static/js/foms/tablet-drawing-gallery.js:347, static/js/foms/tablet-drawing-gallery.js:380 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| tablet-drawing-gallery.js pointerdown | static/js/foms/tablet-drawing-gallery.js:305 |  | frontend/drawing_workbench/list/tablet-gallery-press.ts, frontend/drawing_wizard/bom/panel.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js pointermove | static/js/foms/tablet-drawing-gallery.js:330 |  | frontend/drawing_workbench/list/tablet-gallery-press.ts, frontend/drawing_wizard/bom/panel.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js pointerup | static/js/foms/tablet-drawing-gallery.js:343 |  | frontend/drawing_workbench/list/tablet-gallery-press.ts, frontend/drawing_wizard/bom/panel.ts 등 4곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js pointercancel | static/js/foms/tablet-drawing-gallery.js:344 |  | frontend/drawing_workbench/list/tablet-gallery-press.ts, frontend/drawing_wizard/bom/panel.ts 등 4곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js contextmenu | static/js/foms/tablet-drawing-gallery.js:373 |  | frontend/drawing_workbench/list/tablet-gallery-press.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js change | static/js/foms/tablet-drawing-gallery.js:422, static/js/foms/tablet-drawing-gallery.js:434 |  | frontend/drawing_workbench/list/tablet-gallery-main.ts, frontend/drawing_workbench/list/tablet-gallery-pick.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js DOMContentLoaded | static/js/foms/tablet-drawing-gallery.js:444 |  | frontend/drawing_workbench/list/tablet-gallery-main.ts, frontend/drawing_base/fix/hotfix-factory-pick.ts 등 6곳 | 시험 tests/frontend/drawing_workbench/tablet-gallery-press.test.ts |
| tablet-drawing-gallery.js foms:erp-shell-fragment-swapped | static/js/foms/tablet-drawing-gallery.js:449 |  | frontend/drawing_workbench/list/tablet-gallery-main.ts, frontend/drawing_base/request_drawer/drawer.ts 등 5곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-review.js click | static/js/foms/tablet-drawing-review.js:277, static/js/foms/tablet-drawing-review.js:491, static/js/foms/tablet-drawing-review.js:505 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| wizard-attachments.js click | static/js/foms/wizard-attachments.js:97, static/js/foms/wizard-attachments.js:191 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| wizard-attachments.js change | static/js/foms/wizard-attachments.js:179 |  | frontend/drawing_wizard/bom/form.ts, frontend/drawing_wizard/core/autofill.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard-enrich.js DOMContentLoaded | static/js/foms/wizard-enrich.js:13 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| wizard-enrich.js click | static/js/foms/wizard-enrich.js:24, static/js/foms/wizard-enrich.js:52, static/js/foms/wizard-enrich.js:76 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| wizard-enrich.js change | static/js/foms/wizard-enrich.js:137, static/js/foms/wizard-enrich.js:150 |  | frontend/drawing_wizard/bom/form.ts, frontend/drawing_wizard/core/autofill.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard-enrich.js input | static/js/foms/wizard-enrich.js:142, static/js/foms/wizard-enrich.js:163 |  | frontend/drawing_wizard/bom/form.ts, frontend/drawing_wizard/bom/rules.ts 등 17곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard-send.js click | static/js/foms/wizard-send.js:624 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| wizard-send.js DOMContentLoaded | static/js/foms/wizard-send.js:666 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| wizard.js beforeinput | static/js/foms/wizard.js:784 |  |  |  |
| drawing-transfer-btn.js click | static/js/measurement/drawing-transfer-btn.js:85 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| erp-as-drawing-panel.js click | static/js/orders/erp-as-drawing-panel.js:174 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| erp-as-drawing-panel.js DOMContentLoaded | static/js/orders/erp-as-drawing-panel.js:184 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_base/request_drawer/drawer.ts 등 6곳 |  |
| foms-production-drawing-request.js click | static/js/production/foms-production-drawing-request.js:273 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| foms-production-drawing-request.js change | static/js/production/foms-production-drawing-request.js:291 |  | frontend/drawing_base/request_drawer/drawer.ts, frontend/drawing_base/customer/ok-scope.ts 등 25곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-production-drawing-request.js keydown | static/js/production/foms-production-drawing-request.js:295 |  | frontend/drawing_base/fix/sheet-factory.ts, frontend/drawing_detail/cards/final-pen.ts 등 18곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-production-pen-ink.js load | static/js/production/foms-production-pen-ink.js:230 |  | frontend/drawing_detail/cards/final-pen-engines.ts, frontend/drawing_base/request_drawer/drawer.ts 등 3곳 | 누르기 drawing_workbench_hand |
| foms-production-pen-mag.js click | static/js/production/foms-production-pen-mag.js:250 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| foms-production-pen-owners.js click | static/js/production/foms-production-pen-owners.js:165 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| foms-production-pen-rec.js click | static/js/production/foms-production-pen-rec.js:49 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| foms-production-pen-touch.js contextmenu | static/js/production/foms-production-pen-touch.js:242 |  | frontend/drawing_workbench/list/tablet-gallery-press.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |

## JS 누르는 자리 (137)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-dashboard-drawing-request.js [data-order-id] | static/js/cs/as-dashboard-drawing-request.js:27 |  | frontend/drawing_detail/cards/as-card.ts, frontend/drawing_base/items/confirmed-item.ts 등 12곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| as-dashboard-drawing-request.js [data-act] | static/js/cs/as-dashboard-drawing-request.js:276 |  |  |  |
| as-dashboard-drawing-request.js [data-as-drawing-request] | static/js/cs/as-dashboard-drawing-request.js:285 |  |  |  |
| agent-note.js .dan-btn[data-choice] | static/js/drawing/agent-note.js:50 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| agent-note.js .dan-q | static/js/drawing/agent-note.js:51 |  | frontend/drawing_agent/note/main.ts | 화면 drawing_agent_screens |
| foms-drawing-final-pen-zoom.js [data-dw-final-pen] | static/js/drawing/foms-drawing-final-pen-zoom.js:207 |  | frontend/drawing_detail/cards/final-pen-gestures.ts, frontend/drawing_detail/cards/final-pen.ts |  |
| foms-drawing-final-pen.js [data-dw-fp-sheet] | static/js/drawing/foms-drawing-final-pen.js:227 |  | frontend/drawing_detail/cards/final-pen.ts |  |
| foms-drawing-final-pen.js [data-pp-tool], [data-pp-color], [data-pp-eraser], [data-pp-wmode] | static/js/drawing/foms-drawing-final-pen.js:229 |  | frontend/drawing_detail/cards/final-pen.ts |  |
| foms-drawing-final-pen.js [data-pp-pen] | static/js/drawing/foms-drawing-final-pen.js:239 |  | frontend/drawing_detail/cards/final-pen-bar.ts, frontend/drawing_detail/cards/final-pen-zoom.ts 등 3곳 |  |
| foms-drawing-final-pen.js [data-handover-pen] | static/js/drawing/foms-drawing-final-pen.js:287 |  | frontend/drawing_detail/cards/final-pen.ts |  |
| hotfix-factory-pick.js .col-6 | static/js/drawing/hotfix-factory-pick.js:108 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| hotfix-factory-pick.js [data-hfp] [data-fac] | static/js/drawing/hotfix-factory-pick.js:179 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts |  |
| hotfix-factory-pick.js [data-hfp] | static/js/drawing/hotfix-factory-pick.js:181 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts |  |
| order-change-banner.js [data-ack-url] | static/js/drawing/order-change-banner.js:100 |  | frontend/drawing_detail/cards/order-change-banner.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| order-change-banner.js [data-dw-order-change-focus] | static/js/drawing/order-change-banner.js:150 |  | frontend/drawing_detail/cards/order-change-banner.ts |  |
| order-change-banner.js [data-dw-order-change-ack] | static/js/drawing/order-change-banner.js:156 |  | frontend/drawing_detail/cards/order-change-banner.ts |  |
| part-status.js .dws-appbar | static/js/drawing/part-status.js:153 |  | frontend/drawing_wizard/part/status.ts, frontend/drawing_wizard/frame/appbar.ts |  |
| save-send.js .dws-savesend-opt | static/js/drawing/save-send.js:99 |  | frontend/drawing_wizard/save/send.ts |  |
| save-send.js #dws-savesend, #dws-btn-save, #dws-btn-save-all, [data-v2-for="dws-btn-save-all"] | static/js/drawing/save-send.js:294 |  |  |  |
| sheet-factory.js .modal.show | static/js/drawing/sheet-factory.js:48 |  |  |  |
| v2-check.js .dws-v2-check-row | static/js/drawing/v2-check.js:90 |  | frontend/drawing_wizard/v2/check.ts |  |
| v2-check.js .dws-part-status-unsure | static/js/drawing/v2-check.js:194 |  | frontend/drawing_wizard/v2/check.ts |  |
| v2-chrome.js [data-v2-for] | static/js/drawing/v2-chrome.js:53 |  | frontend/drawing_wizard/v2/chrome.ts, frontend/drawing_wizard/v2/right.ts |  |
| v2-chrome.js .dws-v2-more | static/js/drawing/v2-chrome.js:60 |  | frontend/drawing_wizard/v2/chrome.ts |  |
| v2-left.js .dws-v2-note-add | static/js/drawing/v2-left.js:265 |  | frontend/drawing_wizard/v2/left.ts |  |
| wizard-as.js [data-as-close] | static/js/drawing/wizard-as.js:151 |  | frontend/drawing_wizard/frame/as.ts |  |
| wizard-as.js [data-as-make] | static/js/drawing/wizard-as.js:152 |  | frontend/drawing_wizard/frame/as.ts |  |
| wizard-toast.js :modal | static/js/drawing/wizard-toast.js:67 |  |  |  |
| wizard.js :modal | static/js/drawing/wizard.js:2062 |  |  |  |
| wizard.js [data-dws-form-key] | static/js/drawing/wizard.js:2631, static/js/drawing/wizard.js:2644 |  | frontend/drawing_wizard/core/form.ts, frontend/drawing_wizard/core/pointer.ts 등 5곳 |  |
| wizard.js [data-dws-check] | static/js/drawing/wizard.js:2652 |  | frontend/drawing_wizard/core/form.ts |  |
| wizard.js #dws-logo-cell | static/js/drawing/wizard.js:2652, static/js/drawing/wizard.js:6609 |  |  |  |
| wizard.js [data-logo] | static/js/drawing/wizard.js:6596 |  | frontend/drawing_wizard/core/wire-buttons.ts |  |
| wizard.js .dws-dropdown | static/js/drawing/wizard.js:6606 |  | frontend/drawing_wizard/core/wire-buttons.ts, frontend/drawing_wizard/frame/appbar.ts |  |
| wizard.js #dws-logo-popup | static/js/drawing/wizard.js:6609 |  |  |  |
| workbench-as-files.js li | static/js/drawing/workbench-as-files.js:90 |  |  |  |
| workbench-as-files.js #dw-as-card | static/js/drawing/workbench-as-files.js:118 |  |  |  |
| workbench-as-files.js [data-dw-as-file-pick] | static/js/drawing/workbench-as-files.js:119 |  | frontend/drawing_detail/cards/as-files.ts | 누르기 drawing_workbench_hand, 누르기 drawing_workbench_list |
| workbench-as-files.js [data-dw-as-file-drop] | static/js/drawing/workbench-as-files.js:124 |  | frontend/drawing_detail/cards/as-files.ts | 누르기 drawing_workbench_list |
| workbench-as-files.js [data-dw-as-file-input] | static/js/drawing/workbench-as-files.js:129 |  | frontend/drawing_detail/cards/as-files.ts | 누르기 drawing_workbench_hand, 누르기 drawing_workbench_list |
| workbench-as.js [data-dw-as-start-open] | static/js/drawing/workbench-as.js:234 |  | frontend/drawing_detail/cards/as.ts |  |
| workbench-as.js [data-dw-as-start-close] | static/js/drawing/workbench-as.js:245 |  | frontend/drawing_detail/cards/as.ts |  |
| workbench-as.js [data-dw-as-start-form] | static/js/drawing/workbench-as.js:247, static/js/drawing/workbench-as.js:269 |  | frontend/drawing_detail/cards/as.ts |  |
| workbench-as.js [data-dw-as-media] | static/js/drawing/workbench-as.js:251 |  | frontend/drawing_detail/cards/as.ts |  |
| workbench-as.js #dw-as-card | static/js/drawing/workbench-as.js:252, static/js/drawing/workbench-as.js:263 |  |  |  |
| workbench-as.js [data-dw-as-act] | static/js/drawing/workbench-as.js:262 |  | frontend/drawing_detail/cards/as-files.ts, frontend/drawing_detail/cards/as.ts | 누르기 drawing_workbench_hand, 누르기 drawing_workbench_list |
| workbench-board-actions.js button, a | static/js/drawing/workbench-board-actions.js:28 |  | frontend/drawing_workbench/list/board-actions.ts | 시험 tests/frontend/drawing_workbench/board-press.test.ts |
| workbench-dashboard.js .dw-process-map .erp-pro-pipeline__stage[data-status] | static/js/drawing/workbench-dashboard.js:240, static/js/drawing/workbench-dashboard.js:255 |  | frontend/drawing_workbench/list/go.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js .dw-process-map .erp-pro-pipeline__stage[data-filter] | static/js/drawing/workbench-dashboard.js:245, static/js/drawing/workbench-dashboard.js:261 |  | frontend/drawing_workbench/list/go.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js .erp-drawing-mobile-card | static/js/drawing/workbench-dashboard.js:276, static/js/drawing/workbench-dashboard.js:310 |  | frontend/drawing_workbench/list/row-open.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js a, button, input, select, label, .foms-drawing-queue-card__actions | static/js/drawing/workbench-dashboard.js:278, static/js/drawing/workbench-dashboard.js:440, static/js/drawing/workbench-dashboard.js:449 |  | frontend/drawing_workbench/list/row-open.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js .erp-workbench-row | static/js/drawing/workbench-dashboard.js:288 |  | frontend/drawing_workbench/list/row-open.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js a, button, input, select, label | static/js/drawing/workbench-dashboard.js:292, static/js/drawing/workbench-dashboard.js:314 |  | frontend/drawing_workbench/list/row-open.ts | 시험 tests/frontend/drawing_workbench/dashboard-rows.test.ts |
| workbench-dashboard.js form | static/js/drawing/workbench-dashboard.js:461, static/js/drawing/workbench-dashboard.js:472 |  | frontend/drawing_workbench/list/go.ts | 시험 tests/frontend/drawing_workbench/dashboard-go.test.ts |
| workbench-drawing-fix.js [data-dwp] [data-dwp-act] | static/js/drawing/workbench-drawing-fix.js:91 |  | frontend/drawing_detail/cards/fix.ts | 누르기 drawing_workbench_board |
| workbench-drawing-fix.js [data-dwp] | static/js/drawing/workbench-drawing-fix.js:94 |  | frontend/drawing_detail/cards/fix.ts | 누르기 drawing_workbench_board |
| workbench-factory-request.js [data-dfr-act] | static/js/drawing/workbench-factory-request.js:105 |  |  |  |
| workbench-factory-request.js [data-dfr] | static/js/drawing/workbench-factory-request.js:106 |  |  |  |
| workbench-factory-request.js [data-dfr-row] | static/js/drawing/workbench-factory-request.js:109 |  |  |  |
| workbench-remake.js #rmk-card [data-rmk-route] | static/js/drawing/workbench-remake.js:73 |  |  |  |
| workbench-request-drawer-dismiss.js [data-dwrd-root] | static/js/drawing/workbench-request-drawer-dismiss.js:10 |  | frontend/drawing_base/request_drawer/dismiss.ts, frontend/drawing_base/request_drawer/drawer.ts 등 3곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer-dismiss.js [data-dwrd-dismiss] | static/js/drawing/workbench-request-drawer-dismiss.js:35 |  | frontend/drawing_base/request_drawer/dismiss.ts | 누르기 drawing_workbench_board |
| workbench-request-drawer.js [data-dwrd-root] | static/js/drawing/workbench-request-drawer.js:250, static/js/drawing/workbench-request-drawer.js:266 |  | frontend/drawing_base/request_drawer/dismiss.ts, frontend/drawing_base/request_drawer/drawer.ts 등 3곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer.js [data-dwrd-tab] | static/js/drawing/workbench-request-drawer.js:251 |  | frontend/drawing_base/request_drawer/drawer.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer.js [data-dwrd-close] | static/js/drawing/workbench-request-drawer.js:252 |  | frontend/drawing_base/request_drawer/drawer.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer.js [data-dwrd-src] | static/js/drawing/workbench-request-drawer.js:253 |  | frontend/drawing_base/request_drawer/drawer.ts | 누르기 drawing_workbench_board |
| workbench-request-drawer.js [data-dwrd-open] | static/js/drawing/workbench-request-drawer.js:255 |  | frontend/drawing_base/request_drawer/drawer.ts | 누르기 drawing_workbench_board |
| workbench-request-drawer.js [data-dwrd-bell] | static/js/drawing/workbench-request-drawer.js:257 |  | frontend/drawing_base/request_drawer/drawer.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-sheet-factory.js .col-6 | static/js/drawing/workbench-sheet-factory.js:72 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-sheet-factory.js #dw-pending-select-toggle | static/js/drawing/workbench-sheet-factory.js:131 |  |  |  |
| workbench-transfer-fix.js #dw-transfer-preview [data-file-index] | static/js/drawing/workbench-transfer-fix.js:178 |  |  |  |
| workbench-transfer-fix.js #dw-transfer-target-cards .drawing-target-card | static/js/drawing/workbench-transfer-fix.js:179 |  |  |  |
| drawing-cancel-warn-mobile.js # | static/js/foms/drawing-cancel-warn-mobile.js:114 |  |  |  |
| drawing-cancel-warn-mobile.js [data-dw-cancel-warn-urgent] | static/js/foms/drawing-cancel-warn-mobile.js:117 |  | frontend/drawing_detail/cards/cancel-warn-mobile.ts |  |
| drawing-cancel-warn-mobile.js [data-dw-cancel-warn-confirm] | static/js/foms/drawing-cancel-warn-mobile.js:123 |  | frontend/drawing_detail/cards/cancel-warn-mobile.ts |  |
| drawing-customer-ok.js [data-ok-submit] | static/js/foms/drawing-customer-ok.js:206 |  | frontend/drawing_base/customer/ok-scope.ts, frontend/drawing_base/customer/ok.ts | 누르기 drawing_workbench_hand |
| drawing-customer-ok.js [data-handover-submit] | static/js/foms/drawing-customer-ok.js:208 |  | frontend/drawing_base/customer/ok.ts |  |
| drawing-customer-ok.js [data-customer-approve] | static/js/foms/drawing-customer-ok.js:210 |  | frontend/drawing_base/customer/ok.ts |  |
| drawing-customer-send-self-sms.js [data-self-sms-copy] | static/js/foms/drawing-customer-send-self-sms.js:48 |  | frontend/drawing_base/customer/send-self-sms.ts | 누르기 drawing_workbench_hand |
| drawing-customer-send.js [data-send-phone-toggle] | static/js/foms/drawing-customer-send.js:289 |  | frontend/drawing_base/customer/send.ts | 누르기 drawing_workbench_hand |
| drawing-customer-send.js [data-send-submit] | static/js/foms/drawing-customer-send.js:297 |  | frontend/drawing_base/customer/send-sheet.ts, frontend/drawing_base/customer/send.ts | 누르기 drawing_workbench_hand |
| drawing-handoff.js [data-handoff-ref-group] | static/js/foms/drawing-handoff.js:46 |  | frontend/drawing_detail/cards/handoff.ts |  |
| drawing-handoff.js [data-foms-drawing-handoff-files] | static/js/foms/drawing-handoff.js:49 |  | frontend/drawing_detail/cards/handoff.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-handoff.js [data-drawing-handoff-open] | static/js/foms/drawing-handoff.js:145 |  | frontend/drawing_detail/cards/handoff.ts | 누르기 drawing_workbench_board |
| drawing-handoff.js [data-drawing-handoff-action] | static/js/foms/drawing-handoff.js:152 |  | frontend/drawing_detail/cards/handoff.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-item-cancel.js [data-item-cancel-submit] | static/js/foms/drawing-item-cancel.js:128 |  | frontend/drawing_base/items/item-cancel.ts |  |
| drawing-ok-scope.js #dwCustomerOkModal | static/js/foms/drawing-ok-scope.js:163 |  |  |  |
| drawing-ok-scope.js [data-ok-set],[data-ok-reason] | static/js/foms/drawing-ok-scope.js:166 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-remove-one.js [data-dw-remove-one] | static/js/foms/drawing-remove-one.js:125 |  | frontend/drawing_base/items/remove-one.ts | 누르기 drawing_workbench_hand |
| drawing-remove-one.js [data-dw-remove-submit] | static/js/foms/drawing-remove-one.js:137 |  | frontend/drawing_base/items/remove-one.ts |  |
| drawing-revision-edit.js [data-edit-submit] | static/js/foms/drawing-revision-edit.js:165 |  | frontend/drawing_base/customer/revision-edit.ts |  |
| drawing-stray-files.js [data-dw-stray-item] | static/js/foms/drawing-stray-files.js:35 |  | frontend/drawing_detail/cards/stray-files.ts |  |
| drawing-stray-files.js [data-dw-stray-delete] | static/js/foms/drawing-stray-files.js:62 |  | frontend/drawing_detail/cards/stray-files.ts |  |
| drawing-stray-files.js #dw-stray-drawing-card | static/js/foms/drawing-stray-files.js:64 |  |  |  |
| drawing-urgent-call-pc.js .modal.show | static/js/foms/drawing-urgent-call-pc.js:47 |  |  |  |
| drawing-urgent-call-pc.js [data-dw-urgent-call] | static/js/foms/drawing-urgent-call-pc.js:108 |  | frontend/drawing_base/customer/urgent-call-pc.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-urgent-call-pc.js [data-cancel-transfer-confirm] | static/js/foms/drawing-urgent-call-pc.js:110 |  | frontend/drawing_base/customer/urgent-call-pc.ts |  |
| foms-drawing-alert.js [data-role] | static/js/foms/foms-drawing-alert.js:272 |  |  |  |
| tablet-drawing-gallery.js form | static/js/foms/tablet-drawing-gallery.js:95 |  |  |  |
| tablet-drawing-gallery.js [data-foms-gallery-size] | static/js/foms/tablet-drawing-gallery.js:384 |  |  |  |
| tablet-drawing-gallery.js [data-foms-drawing-bulk-assign] | static/js/foms/tablet-drawing-gallery.js:396 |  | frontend/drawing_workbench/list/tablet-gallery-main.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js [data-foms-drawing-transfer] | static/js/foms/tablet-drawing-gallery.js:409 |  | frontend/drawing_workbench/list/tablet-gallery-send.ts | 시험 tests/frontend/drawing_workbench/tablet-gallery-send.test.ts |
| tablet-drawing-gallery.js .foms-drawing-workshop__autofilter | static/js/foms/tablet-drawing-gallery.js:424 |  | frontend/drawing_workbench/list/tablet-gallery-main.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-review.js button | static/js/foms/tablet-drawing-review.js:453 |  |  |  |
| wizard-attachments.js [data-attachment-index] | static/js/foms/wizard-attachments.js:192 |  |  |  |
| wizard-enrich.js textarea.foms-wizard__autosize | static/js/foms/wizard-enrich.js:164 |  |  |  |
| wizard-send.js [data-wizard-send] | static/js/foms/wizard-send.js:629 |  |  |  |
| wizard-send.js [data-wizard-send-close] | static/js/foms/wizard-send.js:638 |  |  |  |
| wizard-send.js [data-wizard-register-only] | static/js/foms/wizard-send.js:646 |  |  |  |
| wizard-send.js #foms-wizard-send-confirm | static/js/foms/wizard-send.js:655 |  |  |  |
| wizard.js [data-spec-row] | static/js/foms/wizard.js:450, static/js/foms/wizard.js:1338 |  |  |  |
| wizard.js [hidden] | static/js/foms/wizard.js:969 |  |  |  |
| wizard.js [data-product-field="spec_width"] | static/js/foms/wizard.js:1253 |  |  |  |
| wizard.js [data-product-field="price"] | static/js/foms/wizard.js:1256 |  |  |  |
| wizard.js [data-product-field="product_name"] | static/js/foms/wizard.js:1259 |  |  |  |
| wizard.js [data-foms-product-remove] | static/js/foms/wizard.js:1296 |  |  |  |
| wizard.js [data-product-index] | static/js/foms/wizard.js:1301, static/js/foms/wizard.js:1325, static/js/foms/wizard.js:1339 |  | frontend/drawing_wizard/core/side-lists.ts |  |
| wizard.js [data-spec-add] | static/js/foms/wizard.js:1323 |  |  |  |
| wizard.js [data-spec-del] | static/js/foms/wizard.js:1336 |  |  |  |
| wizard.js [data-conflict] | static/js/foms/wizard.js:1376 |  |  |  |
| erp-as-drawing-panel.js [data-erp-as-act] | static/js/orders/erp-as-drawing-panel.js:175 |  |  |  |
| foms-production-drawing-request.js [data-pp-card], [data-pp-away] | static/js/production/foms-production-drawing-request.js:98 |  |  |  |
| foms-production-drawing-request.js [data-pp-pane] | static/js/production/foms-production-drawing-request.js:203 |  |  |  |
| foms-production-drawing-request.js [data-pp-act="bulk"] | static/js/production/foms-production-drawing-request.js:209 |  |  |  |
| foms-production-drawing-request.js [data-pp-v-req] | static/js/production/foms-production-drawing-request.js:276 |  |  |  |
| foms-production-drawing-request.js [data-pp-rq-close] | static/js/production/foms-production-drawing-request.js:279 |  |  |  |
| foms-production-drawing-request.js [data-pp-rq-no] | static/js/production/foms-production-drawing-request.js:280 |  |  |  |
| foms-production-drawing-request.js [data-pp-rq-add] | static/js/production/foms-production-drawing-request.js:288 |  |  |  |
| foms-production-drawing-request.js [data-pp-rq-send] | static/js/production/foms-production-drawing-request.js:289 |  |  |  |
| foms-production-pen-mag.js [data-pp-mag-toggle] | static/js/production/foms-production-pen-mag.js:117 |  |  |  |
| foms-production-pen-mag.js [data-pp-mag-zoom] | static/js/production/foms-production-pen-mag.js:119 |  |  |  |
| foms-production-pen-mag.js [data-pp-mag-next] | static/js/production/foms-production-pen-mag.js:120 |  |  |  |
| foms-production-pen-mag.js [data-pp-mag-line] | static/js/production/foms-production-pen-mag.js:122 |  |  |  |
| foms-production-pen-owners.js [data-pp-note-req] | static/js/production/foms-production-pen-owners.js:168 |  |  |  |
| foms-production-pen-owners.js [data-pp-v-req] | static/js/production/foms-production-pen-owners.js:178 |  |  |  |
| foms-production-pen-owners.js [data-pp-rq-no] | static/js/production/foms-production-pen-owners.js:178 |  |  |  |
| foms-production-pen-touch.js [data-pp-viewer] | static/js/production/foms-production-pen-touch.js:130 |  | frontend/drawing_detail/cards/final-pen.ts |  |

## JS 부르는 주소 (82)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-dashboard-drawing-request.js /edit/ | static/js/cs/as-dashboard-drawing-request.js:34 |  |  |  |
| as-dashboard-drawing-request.js /api/orders/ | static/js/cs/as-dashboard-drawing-request.js:115 |  | frontend/drawing_detail/cards/as-card.ts, frontend/drawing_detail/cards/as-start.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| agent-note.js /api/drawing-agent/notes/ | static/js/drawing/agent-note.js:35 |  | frontend/drawing_agent/note/main.ts | 답 drawing_agent_api, 답 drawing_agent_closed |
| as-room-push.js /api/channel/push-manual | static/js/drawing/as-room-push.js:21 |  | frontend/drawing_base/fix/as-room-push.ts, frontend/drawing_wizard/core/room-push.ts 등 3곳 |  |
| bom-rules.js /api/orders/drawing-wizard/bom-rules | static/js/drawing/bom-rules.js:20 |  | frontend/drawing_wizard/bom/rules.ts |  |
| drawing-fix-picks.js /api/files/view/ | static/js/drawing/drawing-fix-picks.js:131 |  | frontend/drawing_base/fix/picks.ts, frontend/drawing_detail/cards/final-pen-note.ts 등 4곳 | 누르기 drawing_workbench_hand |
| drawing-fix-send.js /api/orders/ | static/js/drawing/drawing-fix-send.js:39 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_base/fix/sheet-factory.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-item-link.js /api/files/view/ | static/js/drawing/drawing-item-link.js:78 |  | frontend/drawing_detail/cards/item-link-rows.ts, frontend/drawing_base/fix/picks.ts 등 4곳 | 누르기 drawing_workbench_hand |
| foms-drawing-final-pen-note.js /api/orders/ | static/js/drawing/foms-drawing-final-pen-note.js:15 |  | frontend/drawing_detail/cards/final-pen-note.ts, frontend/drawing_base/customer/ok.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-drawing-final-pen-note.js /api/files/view/ | static/js/drawing/foms-drawing-final-pen-note.js:37 |  | frontend/drawing_detail/cards/final-pen-note.ts, frontend/drawing_base/fix/picks.ts 등 4곳 | 누르기 drawing_workbench_hand |
| foms-drawing-final-pen.js /api/orders/ | static/js/drawing/foms-drawing-final-pen.js:74, static/js/drawing/foms-drawing-final-pen.js:217 |  | frontend/drawing_detail/cards/final-pen-note.ts, frontend/drawing_base/customer/ok.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| save-send.js /api/orders/ | static/js/drawing/save-send.js:167, static/js/drawing/save-send.js:194 |  | frontend/drawing_wizard/save/send.ts, frontend/drawing_base/customer/save-phone.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| sheet-factory.js /api/orders/ | static/js/drawing/sheet-factory.js:30 |  | frontend/drawing_base/fix/sheet-factory.ts, frontend/drawing_base/customer/ok.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard-ui-switch.js /erp/drawing-workbench | static/js/drawing/wizard-ui-switch.js:16 |  | templates/drawing_agent/agent_note.html | 답 drawing_agent_api, 답 drawing_agent_closed |
| wizard.js /api/orders/ | static/js/drawing/wizard.js:36 |  | frontend/drawing_wizard/bom/rules.ts, frontend/drawing_wizard/core/config.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard.js /api/partner/orders/ | static/js/drawing/wizard.js:769 |  | frontend/drawing_wizard/core/logo.ts |  |
| wizard.js /api/erp/orderer-logos/ | static/js/drawing/wizard.js:790 |  | frontend/drawing_wizard/core/logo.ts |  |
| wizard.js /api/orders/drawing-wizard/presets | static/js/drawing/wizard.js:4969 |  | frontend/drawing_wizard/core/preset-menu.ts |  |
| wizard.js /api/channel/push-preview?order_id= | static/js/drawing/wizard.js:6998 |  | frontend/drawing_wizard/core/room-push.ts |  |
| wizard.js /api/channel/push-manual | static/js/drawing/wizard.js:7007 |  | frontend/drawing_wizard/core/room-push.ts, frontend/drawing_base/fix/as-room-push.ts 등 3곳 |  |
| wizard.js /erp/drawing-workbench/ | static/js/drawing/wizard.js:7123 |  | templates/drawing_agent/agent_note.html | 답 drawing_agent_api, 답 drawing_agent_closed |
| wizard.js /erp/drawing-workbench | static/js/drawing/wizard.js:7127 |  | templates/drawing_agent/agent_note.html | 답 drawing_agent_api, 답 drawing_agent_closed |
| workbench-as.js /api/orders/ | static/js/drawing/workbench-as.js:51, static/js/drawing/workbench-as.js:94 |  | frontend/drawing_detail/cards/as-card.ts, frontend/drawing_detail/cards/as-start.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-as.js /api/channel/push-manual | static/js/drawing/workbench-as.js:109 |  | frontend/drawing_base/fix/as-room-push.ts, frontend/drawing_detail/cards/as-card.ts 등 3곳 |  |
| workbench-board-as-search.js /erp/api/drawing-workbench/as-search | static/js/drawing/workbench-board-as-search.js:12 |  | frontend/drawing_workbench/list/board-as-search.ts | 누르기 drawing_workbench_board, 답 drawing_workbench_api |
| workbench-board-as-search.js /erp/drawing-workbench/ | static/js/drawing/workbench-board-as-search.js:13 |  | templates/drawing_agent/agent_note.html | 답 drawing_agent_api, 답 drawing_agent_closed |
| workbench-dashboard.js /erp/api/users?team=DRAWING | static/js/drawing/workbench-dashboard.js:111, static/js/drawing/workbench-dashboard.js:158 |  | frontend/drawing_workbench/list/assign.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js /api/orders/ | static/js/drawing/workbench-dashboard.js:144, static/js/drawing/workbench-dashboard.js:408 |  | frontend/drawing_workbench/list/assign.ts, frontend/drawing_workbench/list/tablet-gallery-send.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-dashboard.js /api/orders/batch-assign-draftsman | static/js/drawing/workbench-dashboard.js:369 |  | frontend/drawing_workbench/list/assign.ts | 누르기 drawing_workbench_list |
| workbench-drawing-fix.js /api/orders/ | static/js/drawing/workbench-drawing-fix.js:68 |  | frontend/drawing_base/fix/send.ts, frontend/drawing_base/fix/sheet-factory.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-factory-request.js /api/orders/ | static/js/drawing/workbench-factory-request.js:32 |  | frontend/drawing_base/fix/sheet-factory.ts, frontend/drawing_workbench/list/assign.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-remake.js /api/orders/ | static/js/drawing/workbench-remake.js:30 |  | frontend/drawing_workbench/list/assign.ts, frontend/drawing_workbench/list/tablet-gallery-send.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench-request-drawer.js /erp/api/notifications/ | static/js/drawing/workbench-request-drawer.js:233 |  | frontend/drawing_base/request_drawer/drawer.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-cancel-warn-mobile.js /api/orders/ | static/js/foms/drawing-cancel-warn-mobile.js:92 |  | frontend/drawing_detail/cards/cancel-warn-mobile.ts, frontend/drawing_base/items/item-cancel.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-cancel-warn-mobile.js /erp/drawing-workbench/ | static/js/foms/drawing-cancel-warn-mobile.js:104 |  | templates/drawing_agent/agent_note.html | 답 drawing_agent_api, 답 drawing_agent_closed |
| drawing-customer-ok.js /erp/drawing-workbench/ | static/js/foms/drawing-customer-ok.js:41 |  | templates/drawing_agent/agent_note.html | 답 drawing_agent_api, 답 drawing_agent_closed |
| drawing-customer-ok.js /api/orders/ | static/js/foms/drawing-customer-ok.js:72, static/js/foms/drawing-customer-ok.js:127 |  | frontend/drawing_base/customer/ok.ts, frontend/drawing_base/customer/revision-edit.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-customer-send.js /api/share/revoke/ | static/js/foms/drawing-customer-send.js:133 |  | frontend/drawing_base/customer/send.ts |  |
| drawing-customer-send.js /api/orders/ | static/js/foms/drawing-customer-send.js:148 |  | frontend/drawing_base/customer/ok.ts, frontend/drawing_base/customer/revision-edit.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-customer-send.js /api/share/create/ | static/js/foms/drawing-customer-send.js:218 |  | frontend/drawing_base/customer/send.ts |  |
| drawing-customer-send.js /api/share/send-sms/ | static/js/foms/drawing-customer-send.js:239 |  |  |  |
| drawing-customer-send.js /api/share/send-alimtalk/ | static/js/foms/drawing-customer-send.js:239 |  |  |  |
| drawing-handoff.js /api/orders/ | static/js/foms/drawing-handoff.js:104 |  | frontend/drawing_detail/cards/handoff.ts, frontend/drawing_base/customer/ok.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-item-cancel.js /api/orders/ | static/js/foms/drawing-item-cancel.js:56 |  | frontend/drawing_base/items/item-cancel.ts, frontend/drawing_detail/cards/cancel-warn-mobile.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-remove-one.js /api/orders/ | static/js/foms/drawing-remove-one.js:87 |  | frontend/drawing_base/items/remove-one.ts, frontend/drawing_base/customer/ok.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-revision-edit.js /api/orders/ | static/js/foms/drawing-revision-edit.js:138 |  | frontend/drawing_base/customer/revision-edit.ts, frontend/drawing_base/customer/ok.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-revision-edit.js /erp/drawing-workbench/ | static/js/foms/drawing-revision-edit.js:152 |  | templates/drawing_agent/agent_note.html | 답 drawing_agent_api, 답 drawing_agent_closed |
| drawing-stray-files.js /api/orders/ | static/js/foms/drawing-stray-files.js:44 |  | frontend/drawing_detail/cards/stray-files.ts, frontend/drawing_base/customer/ok.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-urgent-call-pc.js /api/orders/ | static/js/foms/drawing-urgent-call-pc.js:87 |  | frontend/drawing_base/customer/urgent-call-pc.ts, frontend/drawing_base/customer/ok.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| drawing-urgent-call-pc.js /erp/drawing-workbench/ | static/js/foms/drawing-urgent-call-pc.js:98 |  | templates/drawing_agent/agent_note.html | 답 drawing_agent_api, 답 drawing_agent_closed |
| erp-quest-approve.js /api/orders/ | static/js/foms/erp-quest-approve.js:170 |  | frontend/drawing_base/customer/ok.ts, frontend/drawing_base/customer/revision-edit.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-drawing-alert.js /erp/notifications/ | static/js/foms/foms-drawing-alert.js:74 |  |  |  |
| foms-drawing-alert.js /erp/ | static/js/foms/foms-drawing-alert.js:77 |  | templates/drawing_agent/agent_note.html | 답 drawing_agent_api, 답 drawing_agent_closed |
| foms-drawing-alert.js /erp/api/notifications/ | static/js/foms/foms-drawing-alert.js:125 |  | frontend/drawing_base/request_drawer/drawer.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-gallery.js /api/orders/ | static/js/foms/tablet-drawing-gallery.js:122, static/js/foms/tablet-drawing-gallery.js:145 |  | frontend/drawing_workbench/list/tablet-gallery-send.ts, frontend/drawing_workbench/list/tablet-review-judge.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| tablet-drawing-review.js /api/orders/ | static/js/foms/tablet-drawing-review.js:382, static/js/foms/tablet-drawing-review.js:413 |  | frontend/drawing_workbench/list/tablet-review-judge.ts, frontend/drawing_workbench/list/tablet-gallery-send.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| wizard-attachments.js /api/erp/order-draft/attachments | static/js/foms/wizard-attachments.js:7 |  |  |  |
| wizard-attachments.js /api/files/view/ | static/js/foms/wizard-attachments.js:231 |  | frontend/drawing_base/fix/picks.ts, frontend/drawing_detail/cards/final-pen-note.ts 등 4곳 | 누르기 drawing_workbench_hand |
| wizard-send.js /api/erp/order-draft/alimtalk/preview | static/js/foms/wizard-send.js:19 |  |  |  |
| wizard-send.js /api/erp/order-draft/alimtalk/send | static/js/foms/wizard-send.js:20 |  |  |  |
| wizard-send.js /api/erp/order-draft/channel-push/preview | static/js/foms/wizard-send.js:24 |  |  |  |
| wizard-send.js /api/channel/push-manual | static/js/foms/wizard-send.js:28 |  | frontend/drawing_wizard/core/room-push.ts, frontend/drawing_base/fix/as-room-push.ts 등 3곳 |  |
| wizard-send.js /edit/ | static/js/foms/wizard-send.js:56 |  |  |  |
| wizard-send.js /erp/dashboard | static/js/foms/wizard-send.js:58 |  |  |  |
| wizard.js /erp/dashboard | static/js/foms/wizard.js:8 |  |  |  |
| drawing-transfer-btn.js /api/orders/ | static/js/measurement/drawing-transfer-btn.js:33, static/js/measurement/drawing-transfer-btn.js:56 |  | frontend/drawing_base/customer/ok.ts, frontend/drawing_base/customer/revision-edit.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| erp-dashboard-drawing.js /api/orders/${orderId}/drawing-gateway-upload | static/js/orders/dashboard/erp-dashboard-drawing.js:26 |  |  |  |
| erp-dashboard-drawing.js /api/upload/session/batch | static/js/orders/dashboard/erp-dashboard-drawing.js:39 |  |  |  |
| erp-dashboard-drawing.js /api/upload/session | static/js/orders/dashboard/erp-dashboard-drawing.js:64 |  |  |  |
| erp-dashboard-drawing.js /api/orders/${orderId}/drawing-gateway/complete | static/js/orders/dashboard/erp-dashboard-drawing.js:83 |  |  |  |
| erp-dashboard-drawing.js /api/orders/${__currentRevisionOrderId}/request-revision | static/js/orders/dashboard/erp-dashboard-drawing.js:142 |  | frontend/drawing_base/customer/revision-edit.ts, frontend/drawing_detail/cards/as.ts 등 4곳 | 누르기 drawing_workbench_hand |
| erp-dashboard-drawing.js /erp/api/users?team=DRAWING | static/js/orders/dashboard/erp-dashboard-drawing.js:205 |  | frontend/drawing_workbench/list/assign.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| erp-dashboard-drawing.js /api/orders/${orderId}/structured | static/js/orders/dashboard/erp-dashboard-drawing.js:219 |  | frontend/drawing_base/customer/save-phone.ts, frontend/drawing_workbench/list/assign.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| erp-dashboard-drawing.js /api/orders/${__currentAssignOrderId}/assign-draftsman | static/js/orders/dashboard/erp-dashboard-drawing.js:251 |  | frontend/drawing_workbench/list/assign.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_list |
| erp-dashboard-quest.js /api/orders/${orderId}/quest/approve | static/js/orders/dashboard/erp-dashboard-quest.js:29, static/js/orders/dashboard/erp-dashboard-quest.js:48, static/js/orders/dashboard/erp-dashboard-quest.js:93 |  | frontend/drawing_base/customer/ok.ts |  |
| erp-as-drawing-panel.js /api/orders/ | static/js/orders/erp-as-drawing-panel.js:139, static/js/orders/erp-as-drawing-panel.js:146 |  | frontend/drawing_detail/cards/as-card.ts, frontend/drawing_detail/cards/as-start.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-production-drawing-request.js /api/orders/ | static/js/production/foms-production-drawing-request.js:140, static/js/production/foms-production-drawing-request.js:244 |  | frontend/drawing_base/customer/ok.ts, frontend/drawing_base/customer/revision-edit.ts 등 22곳 | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| foms-production-drawing-request.js /production/drawing-request/photo | static/js/production/foms-production-drawing-request.js:140 |  |  |  |
| foms-production-drawing-request.js /production/drawing-request | static/js/production/foms-production-drawing-request.js:244 |  |  |  |
| foms-production-pen-native.js /api/production/pen-log | static/js/production/foms-production-pen-native.js:188 |  |  |  |
| foms-production-pen-rec.js /api/production/pen-rec | static/js/production/foms-production-pen-rec.js:130 |  |  |  |
| foms-production-pen-rec.js /api/production/pen-rec/state | static/js/production/foms-production-pen-rec.js:203 |  |  |  |

## JS 붙이는 표지 (66)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| as-dashboard-drawing-request.js data-foms-no-capture | static/js/cs/as-dashboard-drawing-request.js:231 |  |  |  |
| as-dashboard-drawing-request.js data-act | static/js/cs/as-dashboard-drawing-request.js:65 |  | frontend/drawing_workbench/list/tablet-review-bar.ts | 누르기 drawing_workbench_hand |
| as-dashboard-drawing-request.js data-for-order | static/js/cs/as-dashboard-drawing-request.js:206 |  |  |  |
| drawing-item-link.js data-file-index | static/js/drawing/drawing-item-link.js:139 |  | frontend/drawing_detail/cards/item-link.ts, frontend/drawing_base/fix/hotfix-factory-pick.ts |  |
| foms-drawing-final-pen.js data-dw-fp-sheet | static/js/drawing/foms-drawing-final-pen.js:109 |  | frontend/drawing_detail/cards/final-pen-bar.ts |  |
| hotfix-factory-pick.js data-hfp | static/js/drawing/hotfix-factory-pick.js:39 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts |  |
| hotfix-factory-pick.js data-fac | static/js/drawing/hotfix-factory-pick.js:45 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts, frontend/drawing_wizard/frame/factory.ts | 누르기 drawing_workbench_board |
| hotfix-factory-pick.js data-by-sheet | static/js/drawing/hotfix-factory-pick.js:174 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts |  |
| hotfix-factory-pick.js data-touched | static/js/drawing/hotfix-factory-pick.js:183 |  | frontend/drawing_base/fix/hotfix-factory-pick.ts |  |
| v2-check.js data-id | static/js/drawing/v2-check.js:117 |  | frontend/drawing_wizard/v2/check.ts |  |
| v2-check.js data-label | static/js/drawing/v2-check.js:133, static/js/drawing/v2-check.js:140 |  | frontend/drawing_wizard/v2/check.ts, frontend/drawing_base/customer/send-self-sms.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_list |
| v2-left.js data-slot | static/js/drawing/v2-left.js:151 |  | frontend/drawing_wizard/v2/left.ts, frontend/drawing_wizard/v2/notes.ts |  |
| v2-notes.js data-slot | static/js/drawing/v2-notes.js:140 |  | frontend/drawing_wizard/v2/notes.ts, frontend/drawing_wizard/v2/left.ts |  |
| wizard-appbar.js data-seg-names | static/js/drawing/wizard-appbar.js:150 |  | frontend/drawing_wizard/frame/appbar.ts |  |
| wizard-factory.js data-fac | static/js/drawing/wizard-factory.js:80 |  | frontend/drawing_wizard/frame/factory.ts, frontend/drawing_base/fix/hotfix-factory-pick.ts | 누르기 drawing_workbench_board |
| wizard.js data-logo | static/js/drawing/wizard.js:803 |  | frontend/drawing_wizard/core/logo.ts |  |
| wizard.js data-dws-wired | static/js/drawing/wizard.js:832 |  | frontend/drawing_wizard/core/form.ts |  |
| wizard.js data-dws-base-font | static/js/drawing/wizard.js:934 |  | frontend/drawing_wizard/core/form-layout.ts |  |
| wizard.js data-src | static/js/drawing/wizard.js:1908 |  | frontend/drawing_wizard/core/mini-toolbar.ts |  |
| wizard.js data-kind | static/js/drawing/wizard.js:1914 |  | frontend/drawing_wizard/core/mini-toolbar.ts |  |
| wizard.js data-product-index | static/js/drawing/wizard.js:4117, static/js/foms/wizard.js:345, static/js/foms/wizard.js:378 |  | frontend/drawing_wizard/core/side-lists.ts |  |
| wizard.js data-preset | static/js/drawing/wizard.js:4982 |  | frontend/drawing_wizard/core/preset-menu.ts |  |
| workbench-as-files.js data-count | static/js/drawing/workbench-as-files.js:86 |  | frontend/drawing_detail/cards/as-files.ts | 누르기 drawing_workbench_list |
| workbench-as.js data-dw-as-locked | static/js/drawing/workbench-as.js:59 |  | frontend/drawing_detail/cards/as-card.ts |  |
| workbench-board-actions.js data-b4-bound | static/js/drawing/workbench-board-actions.js:100 |  | frontend/drawing_workbench/list/board-actions.ts | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench-board-as-search.js data-b4-as-bound | static/js/drawing/workbench-board-as-search.js:67 |  | frontend/drawing_workbench/list/board-as-search.ts | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench-sheet-factory.js data-mutation-version | static/js/drawing/workbench-sheet-factory.js:99 |  | templates/drawing_base/workbench_item_cancel_modal.html, frontend/drawing_base/items/confirmed-item.ts 등 4곳 | 누르기 drawing_workbench_hand |
| drawing-customer-ok.js data-mode | static/js/foms/drawing-customer-ok.js:99 |  | frontend/drawing_base/customer/ok.ts, templates/drawing_base/workbench_customer_send_modals.html | 누르기 drawing_workbench_hand |
| drawing-customer-send-self-sms.js data-label | static/js/foms/drawing-customer-send-self-sms.js:42 |  | frontend/drawing_base/customer/send-self-sms.ts, frontend/drawing_wizard/v2/check.ts | 누르기 drawing_workbench_board, 누르기 drawing_workbench_list |
| drawing-customer-signal.js data-waiting | static/js/foms/drawing-customer-signal.js:27 |  | frontend/drawing_base/customer/signal.ts |  |
| drawing-item-cancel.js data-mutation-version | static/js/foms/drawing-item-cancel.js:119 |  | frontend/drawing_base/items/item-cancel.ts, templates/drawing_base/workbench_item_cancel_modal.html 등 4곳 | 누르기 drawing_workbench_hand |
| drawing-item-cancel.js data-item-cancel-uid | static/js/foms/drawing-item-cancel.js:121 |  | frontend/drawing_base/items/item-cancel.ts, frontend/drawing_base/items/confirmed-item.ts |  |
| drawing-item-cancel.js data-item-cancel-name | static/js/foms/drawing-item-cancel.js:122 |  | frontend/drawing_base/items/item-cancel.ts, frontend/drawing_base/items/confirmed-item.ts |  |
| drawing-ok-scope.js data-ok-set | static/js/foms/drawing-ok-scope.js:67 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-ok-scope.js data-uid | static/js/foms/drawing-ok-scope.js:68, static/js/foms/drawing-ok-scope.js:82 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-ok-scope.js data-ok-reason | static/js/foms/drawing-ok-scope.js:81 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-ok-scope.js data-ok-note | static/js/foms/drawing-ok-scope.js:92 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-ok-scope.js data-ok-final | static/js/foms/drawing-ok-scope.js:109 |  | frontend/drawing_base/customer/ok-scope.ts |  |
| drawing-revision-edit.js data-edit-keep-index | static/js/foms/drawing-revision-edit.js:63 |  | frontend/drawing_base/customer/revision-edit.ts |  |
| foms-drawing-alert.js data-notification-id | static/js/foms/foms-drawing-alert.js:116, static/js/foms/foms-drawing-alert.js:191 |  |  |  |
| foms-drawing-alert.js data-kind | static/js/foms/foms-drawing-alert.js:183 |  | frontend/drawing_wizard/core/mini-toolbar.ts |  |
| tablet-drawing-review.js data-viewer-extra | static/js/foms/tablet-drawing-review.js:186, static/js/foms/tablet-drawing-review.js:231 |  | frontend/drawing_workbench/list/tablet-review-bar.ts | 누르기 drawing_workbench_hand |
| tablet-drawing-review.js data-foms-drawing-status | static/js/foms/tablet-drawing-review.js:358 |  | frontend/drawing_workbench/list/tablet-review-cards.ts, templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| wizard-attachments.js data-empty | static/js/foms/wizard-attachments.js:28 |  |  |  |
| wizard-attachments.js data-attachment-index | static/js/foms/wizard-attachments.js:36 |  |  |  |
| wizard-attachments.js data-wizard-preview-bound | static/js/foms/wizard-attachments.js:94 |  |  |  |
| wizard.js data-target-input | static/js/foms/wizard.js:361, static/js/foms/wizard.js:414 |  |  |  |
| wizard.js data-current-step | static/js/foms/wizard.js:1096 |  |  |  |
| wizard.js data-foms-wizard-product-bound | static/js/foms/wizard.js:423 |  |  |  |
| wizard.js data-foms-wizard-amount-bound | static/js/foms/wizard.js:734 |  |  |  |
| wizard.js data-foms-wizard-deposit-blur-bound | static/js/foms/wizard.js:817 |  |  |  |
| erp-as-drawing-panel.js data-erp-as-act | static/js/orders/erp-as-drawing-panel.js:100, static/js/orders/erp-as-drawing-panel.js:103, static/js/orders/erp-as-drawing-panel.js:123 |  |  |  |
| erp-as-drawing-panel.js data-erp-as-revision-form | static/js/orders/erp-as-drawing-panel.js:114 |  |  |  |
| erp-as-drawing-panel.js data-erp-as-status | static/js/orders/erp-as-drawing-panel.js:130 |  |  |  |
| foms-production-drawing-request.js data-pp-rq-no | static/js/production/foms-production-drawing-request.js:68 |  |  |  |
| foms-production-drawing-request.js data-pp-block | static/js/production/foms-production-drawing-request.js:198 |  |  |  |
| foms-production-drawing-request.js data-pp-block-text | static/js/production/foms-production-drawing-request.js:199 |  |  |  |
| foms-production-drawing-request.js data-pp-block-why | static/js/production/foms-production-drawing-request.js:200 |  |  |  |
| foms-production-drawing-request.js data-pp-unseen-text | static/js/production/foms-production-drawing-request.js:217 |  |  |  |
| foms-production-drawing-request.js data-pp-req-opts | static/js/production/foms-production-drawing-request.js:230 |  |  |  |
| foms-production-pen-live.js data-pp-live | static/js/production/foms-production-pen-live.js:66 |  |  |  |
| foms-production-pen-owners.js data-pp-show | static/js/production/foms-production-pen-owners.js:53 |  |  |  |
| foms-production-pen-owners.js data-pp-ptag | static/js/production/foms-production-pen-owners.js:95 |  |  |  |
| foms-production-pen-owners.js data-notes | static/js/production/foms-production-pen-owners.js:107, static/js/production/foms-production-pen-owners.js:112 |  |  |  |
| foms-production-pen-rec.js data-pp-rec | static/js/production/foms-production-pen-rec.js:66 |  |  |  |
| foms-production-pen-touch.js data-pp-pendbg | static/js/production/foms-production-pen-touch.js:230 |  |  |  |

## JS 내보내는 신호 (3)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| workbench-request-drawer.js foms:dwrd-loaded | static/js/drawing/workbench-request-drawer.js:174 |  | frontend/drawing_base/request_drawer/drawer.ts |  |
| drawing-customer-send.js foms:self-sms | static/js/foms/drawing-customer-send.js:235 |  |  |  |
| erp-quest-approve.js foms:quest-approve:before-restore | static/js/foms/erp-quest-approve.js:120 |  |  |  |

## 화면이 넘기는 주소 (20)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| tablet_gallery_body.html data-foms-sheet-url | templates/drawing/partials/tablet_gallery_body.html | {{ url_for('erp_drawing_workbench.erp_drawing_workbench_tablet_sheet', order_id=r.id) }} | templates/drawing_workbench/tablet_gallery_body.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| tablet_sheet_body.html data-view-url | templates/drawing/partials/tablet_sheet_body.html | {{ s.view_url }} | templates/drawing_workbench/tablet_sheet_body.html | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_as_card.html data-view-url | templates/drawing/partials/workbench_as_card.html | {{ m.view_url }} | templates/drawing_workbench/tablet_sheet_body.html | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_as_card.html data-download-url | templates/drawing/partials/workbench_as_card.html | {{ m.download_url }} |  |  |
| workbench_dashboard_body.html data-href | templates/drawing/partials/workbench_dashboard_body.html | {{ url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=r.id) }}?tab=timeline | templates/drawing_workbench/workbench_dashboard_table.html, templates/drawing_workbench/workbench_mobile_queue_card.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_detail_body.html data-view-url | templates/drawing/partials/workbench_detail_body.html | {{ view_url }} | templates/drawing_workbench/tablet_sheet_body.html | 누르기 drawing_workbench_board, 누르기 drawing_workbench_hand |
| workbench_detail_body.html data-download-url | templates/drawing/partials/workbench_detail_body.html | {{ photo.download_url }} |  |  |
| workbench_detail_body.html data-ack-url | templates/drawing/partials/workbench_detail_body.html | /api/orders/{{ order.id }}/drawing/ack-order-change |  |  |
| workbench_detail_body.html data-url | templates/drawing/partials/workbench_detail_body.html | /api/orders/{{ order.id }}/partner-options |  |  |
| workbench_mobile_handoff.html data-handoff-view-url | templates/drawing/partials/workbench_mobile_handoff.html | {{ ref.view_url }} |  |  |
| workbench_mobile_handoff.html data-handoff-download-url | templates/drawing/partials/workbench_mobile_handoff.html | {{ ref.download_url }} |  |  |
| workbench_mobile_handoff.html data-ack-url | templates/drawing/partials/workbench_mobile_handoff.html | /api/orders/{{ order.id }}/drawing/ack-order-change |  |  |
| workbench_mobile_queue_card.html data-href | templates/drawing/partials/workbench_mobile_queue_card.html | {{ url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=r.id) }} | templates/drawing_workbench/workbench_mobile_queue_card.html, templates/drawing_workbench/workbench_dashboard_table.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| workbench_remake_card.html data-wizard-url | templates/drawing/partials/workbench_remake_card.html | {{ url_for('erp_drawing_workbench.erp_drawing_workbench_wizard', order_id=order.id) }} |  |  |
| workbench_request_drawer.html data-dwrd-url | templates/drawing/partials/workbench_request_drawer.html | /erp/api/drawing-workbench/request-drawer | templates/drawing_base/workbench_request_drawer.html | 화면 drawing_workbench_screens_phone, 화면 drawing_workbench_screens |
| wizard.html data-head-url | templates/drawing/wizard.html | {{ asset_url('js/drawing/part-head.json') }} |  |  |
| step4_confirm.html data-lookup-url | templates/orders/wizard/step4_confirm.html | {{ url_for('orders.api_open_orders_for_customer') }} |  |  |
| wizard_shell.html data-exit-href | templates/orders/wizard/wizard_shell.html | {{ url_for('erp_dashboard.erp_dashboard') }} |  |  |
| shipment_phone_drawings.html data-foms-erp-attachment-view-url | templates/shipment/partials/shipment_phone_drawings.html | {{ item.view }} |  |  |
| shipment_phone_drawings.html data-foms-erp-attachment-download-url | templates/shipment/partials/shipment_phone_drawings.html | {{ item.download¦default(item.view) }} |  |  |

## 설정 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| FOMS_INLINE_EDIT_ENABLED | foms/services/orders/drawing_customer_send_view.py |  |  |  |

## DB 칸 (169)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/drawing/as_drawing.py, foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix_read.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/erp_orders_item_cancel.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/final_pen.py, foms/api/drawing/wizard.py, foms/api/production/drawing_request.py, foms/api/quest.py, foms/areas/my_tasks/service/as_drawings.py, foms/services/drawing/as_search.py, foms/services/drawing/request_drawer.py, foms/services/drawing_confirm_cleanup.py, foms/services/drawing_wizard_part_memory.py, foms/services/drawing_workbench_read_model.py, foms/services/notifications/drawing_deadline_plan.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/drawing_blank_cleanup.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/open_order_lookup.py, foms/services/production/drawing_note_write.py, foms/web/drawing/tablet_sheet.py, foms/web/drawing/wizard.py, foms/web/drawing/workbench.py, foms/web/drawing/workbench_board.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api |
| orders.status | foms/api/drawing/as_drawing.py, foms/api/drawing/as_drawing_files.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/erp_orders_item_cancel.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/final_pen.py, foms/api/drawing/wizard.py, foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_handoff_due.py, foms/services/orders/drawing_blank_cleanup.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/open_order_lookup.py, foms/services/production/drawing_note_write.py, foms/web/drawing/workbench_board.py |  | foms/areas/drawing_pen/routes/final_pen.py | 답 drawing_pen_api, 화면 drawing_pen_screens |
| orders.deleted_at | foms/api/drawing/as_drawing.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_as/routes/drawing.py | 답 drawing_as_api, 답 drawing_as_closed |
| orders.structured_data | foms/api/drawing/as_drawing.py, foms/api/drawing/as_drawing_files.py, foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix_read.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/erp_orders_item_cancel.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/final_pen.py, foms/api/drawing/wizard.py, foms/api/production/drawing_request.py, foms/api/quest.py, foms/areas/my_tasks/service/as_drawings.py, foms/areas/my_tasks/service/drawing_rounds.py, foms/services/drawing/as_search.py, foms/services/drawing/request_drawer.py, foms/services/drawing_confirm_cleanup.py, foms/services/drawing_workbench_read_model.py, foms/services/notifications/drawing_deadline_plan.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/drawing_blank_cleanup.py, foms/services/orders/quest_transition_service.py, foms/services/production/drawing_note_write.py, foms/web/drawing/tablet_sheet.py, foms/web/drawing/wizard.py, foms/web/drawing/workbench.py, foms/web/drawing/workbench_board.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api |
| security_logs.id | foms/api/drawing/as_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/services/drawing_wizard_bom_rules.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/drawing_receipt_command.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_wizard/queries/bom_rules.py |  |
| security_logs.user_id | foms/api/drawing/as_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/services/drawing_wizard_bom_rules.py, foms/services/drawing_wizard_presets.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/drawing_receipt_command.py, foms/services/production/drawing_note_write.py |  | foms/services/security_log_writer.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| security_logs.message | foms/api/drawing/as_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/services/drawing_wizard_bom_rules.py, foms/services/drawing_wizard_presets.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/drawing_receipt_command.py, foms/services/production/drawing_note_write.py |  | foms/services/security_log_writer.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| security_logs.action | foms/api/drawing/as_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/services/drawing_wizard_bom_rules.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/production/drawing_note_write.py |  | foms/services/security_log_writer.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| security_logs.target_type | foms/api/drawing/as_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/services/drawing_wizard_bom_rules.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/production/drawing_note_write.py |  | foms/services/security_log_writer.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| security_logs.target_id | foms/api/drawing/as_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/services/drawing_wizard_bom_rules.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/production/drawing_note_write.py |  | foms/services/security_log_writer.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| security_logs.detail | foms/api/drawing/as_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/services/drawing_wizard_bom_rules.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/production/drawing_note_write.py |  | foms/services/security_log_writer.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| order_events.id | foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/erp_orders_item_cancel.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/wizard.py, foms/api/production/drawing_request.py, foms/api/quest.py, foms/services/orders/drawing_assignee_write.py, foms/services/orders/drawing_customer_sent_state.py, foms/services/orders/drawing_fix_transfer.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/drawing_receipt_command.py, foms/services/production/drawing_note_write.py |  | foms/services/orders/regional_auto_share.py |  |
| order_events.order_id | foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/erp_orders_item_cancel.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/wizard.py, foms/api/production/drawing_request.py, foms/api/quest.py, foms/services/orders/drawing_assignee_write.py, foms/services/orders/drawing_customer_sent_state.py, foms/services/orders/drawing_fix_marks.py, foms/services/orders/drawing_fix_transfer.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/drawing_receipt_command.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_handoff/service/transfer.py, foms/services/orders/regional_auto_share.py 등 3곳 | 답 drawing_as_api, 답 drawing_as_closed |
| order_events.event_type | foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/erp_orders_item_cancel.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/wizard.py, foms/api/production/drawing_request.py, foms/api/quest.py, foms/services/orders/drawing_assignee_write.py, foms/services/orders/drawing_customer_sent_state.py, foms/services/orders/drawing_fix_marks.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/drawing_receipt_command.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_handoff/service/transfer.py, foms/services/orders/regional_auto_share.py 등 3곳 | 답 drawing_as_api, 답 drawing_as_closed |
| order_events.payload | foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/erp_orders_item_cancel.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/wizard.py, foms/api/production/drawing_request.py, foms/api/quest.py, foms/services/orders/drawing_assignee_write.py, foms/services/orders/drawing_customer_sent_state.py, foms/services/orders/drawing_fix_marks.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/drawing_receipt_command.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_handoff/service/transfer.py, foms/services/orders/regional_auto_share.py 등 3곳 | 답 drawing_as_api, 답 drawing_as_closed |
| order_events.created_by_user_id | foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/erp_orders_item_cancel.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/wizard.py, foms/api/production/drawing_request.py, foms/api/quest.py, foms/services/orders/drawing_assignee_write.py, foms/services/orders/drawing_customer_sent_state.py, foms/services/orders/drawing_fix_marks.py, foms/services/orders/drawing_hotfix_factory.py, foms/services/orders/drawing_receipt_command.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_handoff/service/transfer.py, foms/services/orders/regional_auto_share.py | 답 drawing_as_api, 답 drawing_as_closed |
| users.id | foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/wizard.py, foms/api/quest.py, foms/services/drawing/request_drawer.py, foms/services/drawing_wizard_bom_rules.py, foms/services/drawing_workbench_display.py, foms/services/erp_quest_display.py, foms/services/notifications/drawing_deadline_plan.py, foms/services/production_drawing_gate_display.py, foms/services/security/account_requests.py, foms/web/drawing/workbench.py |  | foms/services/notifications/choice_catalog.py, foms/services/notifications/muted_teams.py 등 3곳 | 답 drawing_agent_api, 답 drawing_agent_closed |
| users.name | foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/wizard.py, foms/api/quest.py, foms/services/drawing_wizard_bom_rules.py, foms/services/drawing_workbench_display.py, foms/services/notifications/drawing_deadline_plan.py, foms/services/notifications/drawing_notice_target.py, foms/services/production_drawing_gate_display.py, foms/services/security/account_requests.py, foms/web/drawing/workbench.py |  | foms/areas/drawing_agent/queries/account.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| users.role | foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/wizard.py, foms/api/quest.py, foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_deadline_plan.py, foms/services/notifications/drawing_notice_target.py, foms/services/security/account_requests.py, foms/web/drawing/workbench.py |  | foms/areas/drawing_agent/queries/account.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| users.team | foms/api/drawing/erp_orders_draftsman.py, foms/api/quest.py, foms/web/drawing/workbench.py |  | foms/areas/drawing_agent/queries/account.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| users.is_active | foms/api/drawing/erp_orders_draftsman.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/services/drawing/request_drawer.py, foms/services/security/account_requests.py |  | foms/areas/drawing_agent/queries/account.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.id | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_revision.py, foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/as_drawing_notify.py, foms/services/security/account_requests.py |  | foms/services/notifications/production_change.py, foms/services/notifications/push_sender.py 등 3곳 | 답 drawing_fix_api |
| notifications.order_id | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_revision.py, foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/as_drawing_notify.py |  | foms/areas/drawing_agent/queries/notice.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.notification_type | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_revision.py, foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/as_drawing_notify.py, foms/services/security/account_requests.py |  | foms/areas/drawing_agent/queries/notice.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.target_type | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_revision.py, foms/api/production/drawing_request.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_handoff_due.py, foms/services/orders/as_drawing_notify.py, foms/services/security/account_requests.py |  | foms/services/notifications/production_change.py, foms/services/notifications/remake_notice.py 등 5곳 | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.target_team | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/api/production/drawing_request.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/as_drawing_notify.py |  | foms/areas/drawing_agent/queries/notice.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.target_manager_name | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/as_drawing_notify.py |  | foms/areas/drawing_handoff/service/transfer.py, foms/services/notifications/production_change.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.target_role | foms/api/drawing/erp_orders_drawing.py, foms/services/notifications/drawing_file_removed.py, foms/services/orders/as_drawing_notify.py, foms/services/security/account_requests.py |  | foms/areas/drawing_handoff/service/transfer.py, foms/services/notifications/production_change.py 등 4곳 | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.title | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_revision.py, foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/as_drawing_notify.py, foms/services/security/account_requests.py |  | foms/areas/drawing_agent/queries/notice.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.message | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_revision.py, foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/as_drawing_notify.py, foms/services/security/account_requests.py |  | foms/areas/drawing_agent/queries/notice.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.facts | foms/api/drawing/erp_orders_drawing.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py |  | foms/areas/drawing_handoff/service/transfer.py, foms/services/notifications/production_change.py 등 3곳 | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.created_by_user_id | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_revision.py, foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/as_drawing_notify.py |  | foms/areas/drawing_agent/queries/notice.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.created_by_name | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_fix.py, foms/api/drawing/erp_orders_revision.py, foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_handoff_due.py, foms/services/notifications/drawing_order_change.py, foms/services/orders/as_drawing_notify.py |  | foms/areas/drawing_agent/queries/notice.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.is_read | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_revision.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_handoff_due.py, foms/services/orders/as_drawing_notify.py |  | foms/areas/drawing_handoff/service/transfer.py, foms/services/production/floor_alarm.py | 답 drawing_as_api, 답 drawing_as_closed |
| orders.mutation_version | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/final_pen.py, foms/api/production/drawing_request.py |  | foms/areas/drawing_pen/routes/final_pen.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| order_attachments.id | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/wizard.py, foms/services/drawing_confirm_cleanup.py, foms/services/drawing_workbench_display.py, foms/services/orders/drawing_key_safety.py, foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py, foms/web/drawing/workbench.py, foms/web/drawing/workbench_board.py |  | foms/areas/drawing_base/queries/key_safety.py, foms/services/orders/as_upload_anchor.py |  |
| order_attachments.order_id | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/wizard.py, foms/services/construction/as_visit_drawings.py, foms/services/drawing_confirm_cleanup.py, foms/services/drawing_workbench_as_rows.py, foms/services/drawing_workbench_display.py, foms/services/orders/drawing_key_safety.py, foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py, foms/web/drawing/workbench.py, foms/web/drawing/workbench_board.py |  | foms/areas/drawing_handoff/service/transfer_marks.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| order_attachments.filename | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/wizard.py, foms/services/drawing_workbench_as_rows.py, foms/services/drawing_workbench_display.py, foms/services/production/drawing_note_write.py, foms/web/drawing/workbench.py, foms/web/drawing/workbench_board.py |  | foms/areas/drawing_handoff/service/transfer_marks.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| order_attachments.file_type | foms/api/drawing/erp_orders_drawing.py, foms/services/construction/as_visit_drawings.py, foms/services/drawing_workbench_as_rows.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_handoff/service/transfer_marks.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| order_attachments.category | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/wizard.py, foms/services/construction/as_visit_drawings.py, foms/services/drawing_confirm_cleanup.py, foms/services/drawing_workbench_as_rows.py, foms/services/production/drawing_note_write.py, foms/web/drawing/workbench.py |  | foms/areas/drawing_handoff/service/transfer_marks.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| order_attachments.file_size | foms/api/drawing/erp_orders_drawing.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_handoff/service/transfer_marks.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| order_attachments.storage_key | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/erp_orders_drawing_remove.py, foms/api/drawing/wizard.py, foms/services/construction/as_visit_drawings.py, foms/services/drawing_confirm_cleanup.py, foms/services/drawing_workbench_as_rows.py, foms/services/drawing_workbench_display.py, foms/services/orders/drawing_key_safety.py, foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py, foms/web/drawing/workbench.py, foms/web/drawing/workbench_board.py |  | foms/areas/drawing_handoff/service/transfer_marks.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| order_attachments.thumbnail_key | foms/api/drawing/erp_orders_drawing.py, foms/api/drawing/wizard.py, foms/services/construction/as_visit_drawings.py, foms/services/drawing_workbench_as_rows.py, foms/services/drawing_workbench_display.py, foms/services/orders/drawing_key_safety.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_base/queries/key_safety.py | 답 drawing_as_api |
| order_attachments.user_id | foms/api/drawing/erp_orders_drawing.py, foms/services/drawing_workbench_display.py, foms/services/production/drawing_note_write.py |  | foms/areas/drawing_handoff/service/transfer_marks.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| notifications.target_user_id | foms/api/drawing/erp_orders_drawing_fix.py, foms/services/notifications/drawing_customer_confirmed.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_file_removed.py, foms/services/notifications/drawing_handed_to_production.py, foms/services/notifications/drawing_handoff_due.py, foms/services/orders/as_drawing_notify.py |  | foms/services/notifications/remake_notice.py, foms/services/partners/notify.py 등 3곳 | 답 drawing_as_api, 답 drawing_as_closed |
| orders.is_erp_order | foms/api/drawing/erp_orders_drawing_fix_read.py, foms/api/drawing/erp_orders_sheet_factory.py, foms/api/drawing/wizard.py, foms/api/production/drawing_request.py, foms/services/drawing/as_search.py, foms/services/notifications/drawing_deadline_plan.py, foms/services/notifications/drawing_handoff_due.py, foms/services/orders/open_order_lookup.py, foms/services/production/drawing_note_write.py, foms/web/drawing/tablet_sheet.py, foms/web/drawing/wizard.py, foms/web/drawing/workbench.py |  | foms/services/orders/open_order_lookup.py | 답 drawing_fix_api, 답 drawing_fix_closed |
| drawing_wizard_pending.id | foms/api/drawing/wizard.py, foms/services/orders/drawing_wizard_pending.py |  | foms/areas/drawing_wizard/queries/pending.py |  |
| drawing_wizard_pending.order_id | foms/api/drawing/wizard.py, foms/services/orders/drawing_wizard_pending.py |  | foms/areas/drawing_wizard/service/pending.py |  |
| drawing_wizard_pending.owner_user_id | foms/api/drawing/wizard.py, foms/services/orders/drawing_wizard_pending.py |  | foms/areas/drawing_wizard/service/pending.py |  |
| drawing_wizard_pending.object_key | foms/api/drawing/wizard.py, foms/services/orders/drawing_wizard_pending.py |  | foms/areas/drawing_wizard/service/pending.py |  |
| drawing_wizard_pending.state | foms/api/drawing/wizard.py, foms/services/orders/drawing_wizard_pending.py |  | foms/areas/drawing_wizard/service/pending.py |  |
| drawing_wizard_pending.row_version | foms/api/drawing/wizard.py, foms/services/orders/drawing_wizard_pending.py |  | foms/areas/drawing_wizard/service/pending.py |  |
| drawing_wizard_pending.created_at | foms/api/drawing/wizard.py, foms/services/orders/drawing_wizard_pending.py |  | foms/areas/drawing_wizard/service/pending.py |  |
| orders.created_at | foms/api/drawing/wizard.py, foms/services/drawing/as_search.py, foms/services/drawing/request_drawer.py, foms/services/drawing_confirm_cleanup.py, foms/services/drawing_wizard_part_memory.py, foms/services/drawing_workbench_read_model.py, foms/services/notifications/drawing_order_change.py, foms/services/production/drawing_note_write.py, foms/web/drawing/workbench.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_as_api, 답 drawing_as_closed |
| order_attachments.item_index | foms/api/drawing/wizard.py |  | foms/services/orders/upload_ticket.py |  |
| order_attachments.created_at | foms/api/drawing/wizard.py, foms/services/drawing_confirm_cleanup.py, foms/services/drawing_workbench_display.py, foms/services/production/drawing_note_write.py, foms/web/drawing/workbench.py |  | foms/areas/drawing_base/queries/confirm_cleanup.py, foms/areas/drawing_detail/queries/detail_page.py 등 3곳 |  |
| order_events.created_at | foms/api/drawing/wizard.py, foms/services/orders/drawing_customer_sent_state.py, foms/services/production/drawing_note_write.py |  | foms/services/orders/as_cycle_service.py | 답 drawing_as_api, 답 drawing_as_closed |
| users.created_at | foms/api/drawing/wizard.py, foms/services/drawing/request_drawer.py, foms/services/drawing_workbench_display.py, foms/services/security/account_requests.py, foms/web/drawing/workbench.py |  | foms/services/production/floor_alarm_reads.py | 답 drawing_fix_api |
| notification_user_states.id | foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py |  | foms/services/notifications/recipients.py | 답 drawing_agent_api, 답 drawing_agent_closed |
| notification_user_states.notification_id | foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py |  | foms/services/notifications/recipients.py | 답 drawing_agent_api, 답 drawing_agent_closed |
| notification_user_states.user_id | foms/api/production/drawing_request.py, foms/services/drawing/request_drawer.py |  | foms/services/notifications/recipients.py | 답 drawing_agent_api, 답 drawing_agent_closed |
| orders.erp_stage_code | foms/api/quest.py, foms/services/drawing/as_search.py, foms/services/drawing/request_drawer.py, foms/services/drawing_workbench_read_model.py, foms/services/notifications/drawing_deadline_plan.py, foms/services/notifications/drawing_handoff_due.py, foms/services/orders/open_order_lookup.py, foms/web/drawing/workbench.py, foms/web/drawing/workbench_board.py |  | foms/services/partners/notify.py | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| orders.phone | foms/areas/my_tasks/service/as_drawings.py, foms/services/drawing/request_drawer.py, foms/services/orders/open_order_lookup.py |  | foms/services/erp_dashboard_search.py | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| order_attachments.as_kind | foms/services/construction/as_visit_drawings.py |  |  |  |
| orders.customer_name | foms/services/drawing/as_search.py, foms/services/drawing/request_drawer.py, foms/services/drawing_wizard_part_memory.py, foms/services/drawing_workbench_read_model.py, foms/services/notifications/drawing_deadline_plan.py, foms/services/orders/open_order_lookup.py, foms/web/drawing/tablet_sheet.py, foms/web/drawing/wizard.py, foms/web/drawing/workbench.py, foms/web/drawing/workbench_board.py |  | foms/areas/drawing_wizard/service/part_memory.py | 답 drawing_agent_api |
| notifications.read_at | foms/services/drawing/request_drawer.py |  | foms/areas/drawing_workbench/queries/request_drawer.py, foms/areas/drawing_workbench/service/request_drawer.py | 답 drawing_workbench_api, 누르기 drawing_workbench_board |
| notifications.created_at | foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_order_change.py, foms/services/security/account_requests.py |  | foms/services/partners/notify.py, foms/services/production/floor_alarm.py 등 3곳 | 답 drawing_fix_api |
| notification_user_states.recipient_source | foms/services/drawing/request_drawer.py |  | foms/services/notifications/recipients.py | 답 drawing_agent_api, 답 drawing_agent_closed |
| notification_user_states.read_at | foms/services/drawing/request_drawer.py |  | foms/services/notifications/recipients.py | 답 drawing_agent_api, 답 drawing_agent_closed |
| notification_user_states.archived_at | foms/services/drawing/request_drawer.py |  | foms/services/production/floor_alarm.py | 답 drawing_fix_api |
| notification_user_states.ack_at | foms/services/drawing/request_drawer.py |  | foms/areas/drawing_workbench/queries/request_drawer.py, foms/areas/drawing_workbench/service/request_drawer.py | 답 drawing_workbench_api, 누르기 drawing_workbench_board |
| notification_user_states.created_at | foms/services/drawing/request_drawer.py |  | foms/services/production/floor_alarm.py | 답 drawing_fix_api |
| orders.partner_org_id | foms/services/drawing/request_drawer.py, foms/services/drawing_workbench_read_model.py, foms/services/notifications/drawing_deadline_plan.py, foms/web/drawing/workbench_board.py |  | foms/services/partners/notify.py, foms/services/production/floor_alarm_reads.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| orders.erp_construction_date | foms/services/drawing/request_drawer.py, foms/services/drawing_workbench_read_model.py, foms/services/notifications/drawing_deadline_plan.py, foms/services/notifications/drawing_handoff_due.py |  | foms/areas/drawing_workbench/queries/read_model.py, foms/areas/drawing_workbench/queries/request_drawer.py | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| users.partner_org_id | foms/services/drawing/request_drawer.py, foms/services/notifications/drawing_deadline_plan.py |  | foms/services/partners/notify.py, foms/services/production/floor_alarm_reads.py | 답 drawing_fix_api |
| security_logs.timestamp | foms/services/drawing_wizard_bom_rules.py |  | foms/areas/drawing_wizard/queries/bom_rules.py |  |
| system_settings.setting_key | foms/services/drawing_wizard_bom_rules.py, foms/services/drawing_wizard_part_memory.py, foms/services/drawing_wizard_presets.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_handoff_due.py |  | foms/core/settings.py, foms/services/sales_commission/settings.py | 답 drawing_agent_api, 답 drawing_agent_closed |
| system_settings.setting_value | foms/services/drawing_wizard_bom_rules.py, foms/services/drawing_wizard_presets.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_handoff_due.py |  | foms/core/settings.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| system_settings.description | foms/services/drawing_wizard_bom_rules.py, foms/services/drawing_wizard_presets.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_handoff_due.py |  | foms/core/settings.py | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| system_settings.version | foms/services/drawing_wizard_bom_rules.py, foms/services/drawing_wizard_presets.py, foms/services/notifications/drawing_deadline_alert.py, foms/services/notifications/drawing_handoff_due.py |  | foms/core/settings.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| drawing_part_memory.id | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api, 답 drawing_agent_closed |
| drawing_part_memory.order_id | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api |
| drawing_part_memory.asset_key | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/service/digest.py, foms/areas/drawing_agent/service/notes.py | 답 drawing_agent_api |
| drawing_part_memory.feat | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/queries/memory.py |  |
| drawing_part_memory.feat_v | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api |
| drawing_part_memory.label | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api |
| drawing_part_memory.src | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api |
| drawing_part_memory.active | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api |
| drawing_part_memory.created_by | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/service/digest.py | 답 drawing_agent_api |
| drawing_part_memory.updated_by | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/service/digest.py, foms/areas/drawing_agent/service/notes.py | 답 drawing_agent_api, 답 drawing_agent_closed |
| drawing_part_memory.created_at | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/queries/memory.py |  |
| drawing_part_memory.updated_at | foms/services/drawing_wizard_part_memory.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api |
| system_settings.updated_at | foms/services/drawing_wizard_part_memory.py |  |  |  |
| system_setting_receipts.read_receipt_id | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/service/presets.py |  |
| system_setting_receipts.actor_user_id | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/queries/presets.py |  |
| system_setting_receipts.setting_key | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/service/presets.py |  |
| system_setting_receipts.policy_id | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/queries/presets.py |  |
| system_setting_receipts.idempotency_key | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/queries/presets.py |  |
| system_setting_receipts.request_hash | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/service/presets.py |  |
| system_setting_receipts.response_status | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/service/presets.py |  |
| system_setting_receipts.response_body | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/service/presets.py |  |
| system_setting_receipts.resulting_version | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/service/presets.py |  |
| system_setting_receipts.expires_at | foms/services/drawing_wizard_presets.py |  | foms/areas/drawing_wizard/service/presets.py |  |
| order_attachments.as_log_id | foms/services/drawing_workbench_as_rows.py |  | foms/services/attachment_sort.py, foms/services/orders/as_upload_anchor.py |  |
| orders.is_regional | foms/services/drawing_workbench_read_model.py, foms/services/notifications/drawing_deadline_plan.py, foms/web/drawing/workbench_board.py |  | foms/areas/drawing_workbench/queries/read_model.py | 답 drawing_workbench_api, 누르기 drawing_workbench_board |
| orders.shipping_scheduled_date | foms/services/drawing_workbench_read_model.py, foms/services/notifications/drawing_deadline_plan.py, foms/web/drawing/workbench_board.py |  | foms/api/cs/as_orders.py, foms/services/orders/as_cycle_service.py | 답 drawing_as_api, 답 drawing_as_closed |
| orders.erp_stage_updated_at | foms/services/drawing_workbench_read_model.py |  | foms/areas/drawing_workbench/queries/read_model.py | 답 drawing_workbench_api, 누르기 drawing_workbench_board |
| orders.as_axis_status | foms/services/drawing_workbench_read_model.py |  | foms/services/orders/as_cycle_service.py | 답 drawing_as_api, 답 drawing_as_closed |
| order_construction_attempts.id | foms/services/drawing_workbench_read_model.py |  | foms/areas/drawing_workbench/queries/read_model.py | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| order_construction_attempts.order_id | foms/services/drawing_workbench_read_model.py |  | foms/areas/drawing_workbench/queries/read_model.py | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| order_construction_attempts.is_current | foms/services/drawing_workbench_read_model.py |  | foms/areas/drawing_workbench/queries/read_model.py | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| order_construction_attempts.created_at | foms/services/drawing_workbench_read_model.py |  | foms/areas/drawing_workbench/queries/read_model.py | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| notifications.is_urgent | foms/services/notifications/drawing_deadline_alert.py |  | foms/services/orders/regional_auto_share.py, foms/services/production/floor_alarm.py | 답 drawing_fix_api |
| orders.product | foms/services/notifications/drawing_deadline_plan.py |  | foms/areas/drawing_agent/queries/memory.py | 답 drawing_agent_api |
| users.username | foms/services/notifications/drawing_deadline_plan.py, foms/services/security/account_requests.py |  | foms/areas/drawing_agent/queries/account.py |  |
| order_share_tokens.id | foms/services/orders/drawing_customer_sent_state.py |  | foms/areas/drawing_confirm/service/customer_sent_state.py |  |
| order_share_tokens.order_id | foms/services/orders/drawing_customer_sent_state.py |  | foms/areas/drawing_confirm/service/customer_sent_state.py |  |
| order_share_tokens.kind | foms/services/orders/drawing_customer_sent_state.py |  | foms/areas/drawing_confirm/service/customer_sent_state.py |  |
| order_share_tokens.created_by_user_id | foms/services/orders/drawing_customer_sent_state.py |  | foms/areas/drawing_confirm/service/customer_sent_state.py |  |
| order_share_tokens.revoked_at | foms/services/orders/drawing_customer_sent_state.py |  | foms/areas/drawing_confirm/service/customer_sent_state.py |  |
| order_share_tokens.created_at | foms/services/orders/drawing_customer_sent_state.py |  | foms/areas/drawing_confirm/service/customer_sent_state.py |  |
| order_share_tokens.view_count | foms/services/orders/drawing_customer_sent_state.py |  | foms/areas/drawing_confirm/service/customer_sent_state.py |  |
| order_share_tokens.last_viewed_at | foms/services/orders/drawing_customer_sent_state.py |  | foms/areas/drawing_confirm/service/customer_sent_state.py |  |
| production_part_marks.id | foms/services/orders/drawing_fix_transfer.py |  | foms/services/production/part_mark_write.py, foms/services/production/part_steps_sync.py | 답 drawing_pen_api, 답 drawing_pen_closed |
| production_part_marks.order_id | foms/services/orders/drawing_fix_transfer.py |  | foms/areas/drawing_fix/queries/transfer.py, foms/services/production/part_marks_query.py 등 3곳 | 답 drawing_pen_api, 답 drawing_pen_closed |
| production_part_marks.done_by_name | foms/services/orders/drawing_fix_transfer.py |  |  |  |
| production_part_marks.done_at | foms/services/orders/drawing_fix_transfer.py |  |  |  |
| order_attachments.deleted_at | foms/services/orders/drawing_key_safety.py, foms/services/production/drawing_note_write.py, foms/services/production/request_pen_copy.py |  | foms/areas/drawing_base/queries/key_safety.py | 답 drawing_as_api |
| production_inspect_photos.id | foms/services/orders/drawing_key_safety.py |  | foms/areas/drawing_base/queries/key_safety.py |  |
| production_inspect_photos.order_id | foms/services/orders/drawing_key_safety.py |  | foms/areas/drawing_base/queries/key_safety.py | 답 drawing_as_api |
| production_inspect_photos.storage_key | foms/services/orders/drawing_key_safety.py |  | foms/areas/drawing_base/queries/key_safety.py | 답 drawing_as_api |
| production_inspect_photos.deleted_at | foms/services/orders/drawing_key_safety.py |  | foms/areas/drawing_base/queries/key_safety.py | 답 drawing_as_api |
| drawing_wizard_pending.expires_at | foms/services/orders/drawing_wizard_pending.py |  | foms/areas/drawing_wizard/service/pending.py |  |
| orders.address | foms/services/orders/open_order_lookup.py |  | foms/services/orders/open_order_lookup.py | 답 drawing_workbench_api, 답 drawing_workbench_closed |
| orders.erp_phone_digits | foms/services/orders/open_order_lookup.py |  | foms/services/orders/open_order_lookup.py |  |
| order_schedule_dates.id | foms/services/orders/open_order_lookup.py |  |  |  |
| order_schedule_dates.order_id | foms/services/orders/open_order_lookup.py |  |  |  |
| order_schedule_dates.kind | foms/services/orders/open_order_lookup.py |  | foms/services/production/ship_dates.py | 답 drawing_workbench_api, 누르기 drawing_workbench_board |
| order_schedule_dates.date | foms/services/orders/open_order_lookup.py |  | foms/services/production/ship_dates.py | 답 drawing_workbench_api, 누르기 drawing_workbench_board |
| order_attachments.deleted_by_user_id | foms/services/production/drawing_note_write.py |  |  |  |
| production_drawing_notes.id | foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py |  |  |  |
| production_drawing_notes.order_id | foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py |  |  |  |
| production_drawing_notes.drawing_key | foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py |  |  |  |
| production_drawing_notes.objects | foms/services/production/drawing_note_write.py |  |  |  |
| production_drawing_notes.base_w | foms/services/production/drawing_note_write.py |  |  |  |
| production_drawing_notes.base_h | foms/services/production/drawing_note_write.py |  |  |  |
| production_drawing_notes.version | foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py |  |  |  |
| production_drawing_notes.attachment_id | foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py |  |  |  |
| production_drawing_notes.updated_by_name | foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py |  |  |  |
| production_drawing_notes.updated_at | foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py |  |  |  |
| production_drawing_notes.created_by_user_id | foms/services/production/drawing_note_write.py |  |  |  |
| production_drawing_notes.created_at | foms/services/production/drawing_note_write.py |  |  |  |
| production_drawing_notes.owner_user_id | foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py |  |  |  |
| production_drawing_notes.owner_name | foms/services/production/drawing_note_write.py, foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py |  |  |  |
| production_drawing_notes.sheet_id | foms/services/production/drawing_notes_read.py |  |  |  |
| production_drawing_notes.drawing_no | foms/services/production/drawing_notes_read.py, foms/services/production/request_pen_copy.py |  |  |  |
| order_assignments.id | foms/services/production_drawing_gate_display.py |  |  |  |
| order_assignments.order_id | foms/services/production_drawing_gate_display.py |  | foms/services/orders/assignment.py | 답 drawing_as_api, 답 drawing_as_closed |
| order_assignments.domain | foms/services/production_drawing_gate_display.py |  | foms/services/orders/assignment.py | 답 drawing_as_api, 답 drawing_as_closed |
| order_assignments.user_id | foms/services/production_drawing_gate_display.py |  | foms/services/orders/assignment.py | 답 drawing_as_api, 답 drawing_as_closed |
| order_assignments.active | foms/services/production_drawing_gate_display.py |  | foms/services/orders/assignment.py | 답 drawing_as_api, 답 drawing_as_closed |
| password_reset_requests.id | foms/services/security/account_requests.py |  |  |  |
| password_reset_requests.username_submitted | foms/services/security/account_requests.py |  |  |  |
| password_reset_requests.user_id | foms/services/security/account_requests.py |  |  |  |
| password_reset_requests.status | foms/services/security/account_requests.py |  |  |  |
| password_reset_requests.created_at | foms/services/security/account_requests.py |  |  |  |
| password_reset_requests.request_ip | foms/services/security/account_requests.py |  |  |  |
| orders.manager_name | foms/web/drawing/workbench.py |  | foms/areas/drawing_handoff/service/cancel_transfer_save.py |  |
| orders.remake_status | foms/web/drawing/workbench_board.py |  | foms/areas/drawing_workbench/queries/remake.py | 시험 tests/areas/drawing_workbench/test_same_board.py |
