# 기능 목록: 주문

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (59)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /api/orders/nearby | foms/api/orders/__init__.py:26 | 바깥 common/address_converter.py · 표 order_schedule_dates, orders, system_settings | foms/areas/order_lookup/routes/api.py (api_orders_nearby) |  |
| GET /api/orders | foms/api/orders/__init__.py:33 | 표 order_schedule_dates, orders | foms/areas/order_lookup/routes/api.py (api_orders) |  |
| POST /api/update_regional_status | foms/api/orders/__init__.py:40 | 저장 · 표 order_assignments, order_events, order_field_changes, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | 뺌: 실측 구역이 옮긴다 | 뺌 |
| POST /api/update_regional_memo | foms/api/orders/__init__.py:48 | 저장 · 표 order_assignments, order_events, order_field_changes, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | 뺌: 실측 구역이 옮긴다 | 뺌 |
| POST /api/update_order_field | foms/api/orders/__init__.py:56 | 대기열 push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_assignments, order_construction_attempts, order_events, order_field_changes, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/order_field/routes/api.py (update_order_field) |  |
| POST /api/update_order_status | foms/api/orders/__init__.py:65 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_construction_attempts, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, users | foms/areas/order_stage/routes/status.py (update_order_status) |  |
| POST /api/bulk_update_order_status | foms/api/orders/__init__.py:73 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_assignments, order_construction_attempts, order_events, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, users | foms/areas/order_stage/routes/status.py (bulk_update_order_status) |  |
| POST /api/orders/workflow/stage-override/bulk | foms/api/orders/__init__.py:81 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_construction_attempts, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/order_stage/routes/override.py (api_bulk_stage_override) |  |
| POST /api/orders/<int:order_id>/workflow/stage-override | foms/api/orders/__init__.py:88 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_construction_attempts, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/order_stage/routes/override.py (api_order_stage_override) |  |
| POST /api/orders/copy | foms/api/orders/__init__.py:95 | 대기열 order_address_geocode, side_effect · 저장 · 표 domain_side_effect_outbox, order_assignments, order_events, order_item_identities, orders, security_logs, users | foms/areas/order_list/routes/copy.py (copy_orders) |  |
| GET /api/orders/open-for-customer | foms/api/orders/__init__.py:103 | 저장 · 표 order_schedule_dates, orders, security_logs, users | foms/areas/order_lookup/routes/api.py (api_open_orders_for_customer) |  |
| POST /api/orders/<int:order_id>/call-log | foms/api/orders/__init__.py:111 | 저장 · 표 order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/order_detail/routes/api.py (api_order_call_log) |  |
| POST /api/orders/<int:order_id>/measurement-visit | foms/api/orders/__init__.py:118 | 저장 · 표 order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs | 뺌: 실측 구역이 옮긴다 | 뺌 |
| POST /api/orders/<int:order_id>/items/<uid>/construction-done/undo | foms/api/orders/__init__.py:125 | 저장 · 표 order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs | foms/areas/order_stage/routes/complete.py (api_order_item_construction_done_undo) |  |
| GET /api/orders/<int:order_id>/qr.svg | foms/api/orders/__init__.py:132 | 표 orders | foms/areas/order_detail/routes/api.py (api_order_qr_svg) |  |
| POST /api/orders/<int:order_id>/mobile-delete | foms/api/orders/__init__.py:178 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_change_reasons, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/order_trash/routes/mobile.py (mobile_delete_order) |  |
| POST /api/orders/<int:order_id>/mobile-restore | foms/api/orders/__init__.py:185 | 저장 · 표 order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs | foms/areas/order_trash/routes/mobile.py (mobile_restore_order) |  |
| POST /api/orders/<int:order_id>/blueprint | foms/api/erp_orders_blueprint.py:83 | 바깥 storage.py · 저장 · 표 order_assignments, order_item_identities, orders, upload_tickets, users | 뺌: 도면 구역이 옮긴다 | 뺌 |
| POST /api/orders/<int:order_id>/blueprint/complete | foms/api/erp_orders_blueprint.py:127 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_assignments, order_attachments, order_events, order_item_identities, orders, security_logs, upload_tickets, users | 뺌: 도면 구역이 옮긴다 | 뺌 |
| GET /api/orders/<int:order_id>/blueprint | foms/api/erp_orders_blueprint.py:182 | 표 orders | 뺌: 도면 구역이 옮긴다 | 뺌 |
| DELETE /api/orders/<int:order_id>/blueprint | foms/api/erp_orders_blueprint.py:199 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_assignments, order_attachments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | 뺌: 도면 구역이 옮긴다 | 뺌 |
| GET /api/orders/<int:order_id>/structured | foms/api/erp_orders_structured.py:1051 | 표 orders | foms/areas/order_save/routes/read.py (api_get_order_structured) |  |
| GET /api/orders/<int:order_id>/detail-payload | foms/api/erp_orders_structured.py:1094 | 표 orders, users | foms/areas/order_save/routes/read.py (api_get_order_detail_payload) |  |
| PATCH /api/orders/<int:order_id>/structured/fields | foms/api/erp_orders_structured.py:1147 | 대기열 push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_assignments, order_events, order_field_changes, order_freelancer_links, orders, production_part_marks, security_logs, system_settings, users | foms/areas/order_save/routes/patch.py (api_patch_order_structured_fields) |  |
| PUT /api/orders/<int:order_id>/structured | foms/api/erp_orders_structured.py:1444 | 대기열 geocode_order_address, push_for_notification, side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_assignments, order_events, order_field_changes, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, order_tasks, orders, production_part_marks, security_logs, system_settings, users | foms/areas/order_save/routes/put.py (api_put_order_structured) |  |
| POST /api/orders/<int:order_id>/payment-confirm | foms/api/erp_orders_structured.py:1962 | 저장 · 표 orders, security_logs, users | foms/areas/order_save/routes/payment_confirm.py (api_payment_confirm) |  |
| POST /api/orders/erp/draft | foms/api/erp_orders_structured.py:2061 | 저장 · 표 order_events, orders, security_logs, users | foms/areas/order_save/routes/draft.py (api_erp_create_draft) |  |
| POST /api/orders/erp/draft/autosave | foms/api/erp_orders_structured.py:2436 | 저장 · 표 order_events, orders, security_logs, users | foms/areas/order_save/routes/draft.py (api_erp_draft_autosave) |  |
| GET /api/orders/erp/draft | foms/api/erp_orders_structured.py:2534 | 저장 · 표 orders, security_logs, users | foms/areas/order_save/routes/draft.py (api_erp_get_draft) |  |
| POST /api/orders/erp/draft/discard | foms/api/erp_orders_structured.py:2572 | 저장 · 표 order_events, orders, security_logs, users | foms/areas/order_save/routes/draft.py (api_erp_discard_draft) |  |
| GET /api/erp/order-draft | foms/api/erp_order_draft.py:257 | 저장 · 표 order_drafts, security_logs, users | foms/areas/order_new/routes/drafts.py (api_get_order_draft) |  |
| GET /api/erp/order-draft/list | foms/api/erp_order_draft.py:331 | 저장 · 표 order_drafts, security_logs, users | foms/areas/order_new/routes/drafts.py (api_list_order_drafts) |  |
| PUT /api/erp/order-draft | foms/api/erp_order_draft.py:352 | 저장 · 표 order_drafts, security_logs, users | foms/areas/order_new/routes/drafts.py (api_put_order_draft) |  |
| DELETE /api/erp/order-draft | foms/api/erp_order_draft.py:496 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_drafts, security_logs, users | foms/areas/order_new/routes/drafts.py (api_delete_order_draft) |  |
| POST /api/erp/order-draft/attachments | foms/api/erp_order_draft.py:526 | 바깥 storage.py · 저장 · 표 security_logs, users | foms/areas/order_new/routes/drafts.py (api_upload_order_draft_attachment) |  |
| POST /api/erp/order-draft/submit | foms/api/erp_order_draft.py:677 | 대기열 order_address_geocode, side_effect · 바깥 storage.py · 저장 · 표 domain_side_effect_outbox, order_assignments, order_attachments, order_drafts, order_events, order_item_identities, orders, security_logs, users | foms/areas/order_new/routes/drafts.py (api_submit_order_draft) |  |
| GET /api/erp/order-draft/alimtalk/preview | foms/api/erp_order_draft_send.py:228 | 저장 · 표 order_drafts, security_logs, users | foms/areas/order_new/routes/send.py (api_draft_alimtalk_preview) |  |
| POST /api/erp/order-draft/alimtalk/send | foms/api/erp_order_draft_send.py:260 | 저장 · 표 order_drafts, security_logs, users | foms/areas/order_new/routes/send.py (api_draft_alimtalk_send) |  |
| GET /api/erp/order-draft/channel-push/preview | foms/api/erp_order_draft_send.py:321 | 바깥 storage.py · 저장 · 표 order_drafts, security_logs, users | foms/areas/order_new/routes/send.py (api_draft_channel_push_preview) |  |
| POST /api/erp/order-draft/channel-push/send | foms/api/erp_order_draft_send.py:425 | 바깥 channel_client.py, storage.py · 저장 · 표 order_drafts, security_logs, users | foms/areas/order_new/routes/send.py (api_draft_channel_push_send) |  |
| GET /orders | foms/web/orders/listing.py:136 | 표 users | foms/areas/order_list/routes/page.py (orders_index_alias) |  |
| GET /orders/ | foms/web/orders/listing.py:136 | 표 users | foms/areas/order_list/routes/page.py (orders_index_alias) |  |
| GET / | foms/web/orders/listing.py:144 | 표 orders, users | foms/areas/order_list/routes/page.py (index) |  |
| GET/POST /add | foms/web/orders/listing.py:328 | 대기열 order_address_geocode, side_effect · 저장 · 표 domain_side_effect_outbox, order_assignments, order_events, order_item_identities, orders, security_logs, users | foms/areas/order_new/routes/page.py (add_order) |  |
| POST /bulk_action | foms/web/orders/listing.py:568 | 대기열 order_address_geocode, side_effect · 저장 · 표 domain_side_effect_outbox, order_assignments, order_events, order_item_identities, orders, security_logs, users | foms/areas/order_list/routes/bulk.py (bulk_action) |  |
| GET /erp/orders/<int:order_id> | foms/web/orders/edit.py:211 | 저장 · 표 security_logs, users | foms/areas/order_edit/routes/page.py (redirect_legacy_erp_order_detail) |  |
| GET/POST /edit/<int:order_id> | foms/web/orders/edit.py:676 | 대기열 geocode_order_address · 저장 · 표 external_order_links, order_assignments, order_events, order_field_changes, order_freelancer_links, orders, security_logs, system_settings, users | foms/areas/order_edit/routes/page.py (edit_order) |  |
| POST /delete/<int:order_id> | foms/web/orders/trash.py:152 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_change_reasons, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_part_marks, security_logs, system_settings, users | foms/areas/order_trash/routes/page.py (delete_order) |  |
| GET /trash | foms/web/orders/trash.py:232 | 저장 · 표 orders, security_logs, users | foms/areas/order_trash/routes/page.py (trash) |  |
| POST /restore_orders | foms/web/orders/trash.py:311 | 저장 · 표 order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/order_trash/routes/page.py (restore_orders) |  |
| GET /api/erp-actions/badge | foms/api/erp_actions.py:123 | 표 order_assignments, order_freelancer_links, orders | foms/areas/order_inbox/routes/api.py (erp_actions_badge) |  |
| GET /api/erp-actions/open | foms/api/erp_actions.py:136 | 표 order_assignments, order_freelancer_links, orders | foms/areas/order_inbox/routes/api.py (erp_actions_open) |  |
| GET /api/erp-actions/inbox | foms/api/erp_actions.py:153 | 저장 · 표 order_assignments, order_freelancer_links, orders, security_logs | foms/areas/order_inbox/routes/api.py (erp_actions_inbox) |  |
| GET /api/erp-actions/proposals/<int:proposal_id> | foms/api/erp_actions.py:173 | 표 order_assignments, orders, users | foms/areas/order_inbox/routes/api.py (erp_actions_detail) |  |
| POST /api/erp-actions/proposals/<int:proposal_id>/approve | foms/api/erp_actions.py:180 | 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_freelancer_links, orders, security_logs, system_settings, users | foms/areas/order_inbox/routes/api.py (erp_actions_approve) |  |
| POST /api/erp-actions/proposals/<int:proposal_id>/reject | foms/api/erp_actions.py:194 | 저장 · 표 order_assignments, orders, security_logs, users | foms/areas/order_inbox/routes/api.py (erp_actions_reject) |  |
| POST /api/erp-actions/proposals/<int:proposal_id>/snooze | foms/api/erp_actions.py:207 | 저장 · 표 order_assignments, orders, security_logs, users | foms/areas/order_inbox/routes/api.py (erp_actions_snooze) |  |
| GET /api/my-tasks | foms/areas/my_tasks/routes/board.py:17 | 표 order_assignments, order_events, order_freelancer_links, order_schedule_dates, order_share_tokens, orders, system_settings, users | 뺌: 내 할 일 구역이 옮겼다 | 뺌 |
| GET /api/my-tasks/orders/<int:order_id>/dialogs | foms/areas/my_tasks/routes/dialogs.py:16 | 표 order_assignments, order_events, order_freelancer_links, order_share_tokens, orders, system_settings, users | 뺌: 내 할 일 구역이 옮겼다 | 뺌 |

## 뒤에서 도는 일 (23)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/erp_order_flags.py, foms/services/order_date_sync.py, foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py, foms/services/orders/revision.py, foms/services/orders/structured_diff.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| drawing_agent_note.main | tools/cron/drawing_agent_note.py:74 | 닿는 파일 foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| brain_chat_gaps.main | tools/cron/brain_chat_gaps.py:56 | 닿는 파일 foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| erp_actions_expire.main | tools/cron/erp_actions_expire.py:71 | 닿는 파일 foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/preview.py, foms/services/erp_actions/registry.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| ai_staff_sweep.main | tools/cron/ai_staff_sweep.py:78 | 닿는 파일 foms/services/erp_actions/access.py, foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/preview.py, foms/services/erp_actions/registry.py, foms/services/orders/assignment.py, foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| installer_pay_distances.main | tools/cron/installer_pay_distances.py:79 | 닿는 파일 foms/services/erp_order_flags.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| auto_advance_production.main | tools/cron/auto_advance_production.py:157 | 닿는 파일 foms/services/erp_order_flags.py, foms/services/erp_sync_columns.py, foms/services/orders/draft_guard.py, foms/services/orders/hold_axis_release.py, foms/services/orders/logistics_overlay.py, foms/services/orders/order_mutation_policy.py, foms/services/orders/order_transition_service.py, foms/services/orders/revision.py, foms/services/orders/stage_override.py, foms/services/orders/state_axes.py, foms/services/orders/status_constants.py, foms/services/orders/structured_item_uid.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.create_thumbnail_for_attachment | foms/services/jobs/tasks.py:118 | 닿는 파일 foms/services/jobs/tasks.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.create_list_thumb_for_key | foms/services/jobs/tasks.py:152 | 닿는 파일 foms/services/jobs/tasks.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.create_part_thumb_for_key | foms/services/jobs/tasks.py:164 | 닿는 파일 foms/services/jobs/tasks.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.convert_heic_attachment | foms/services/jobs/tasks.py:184 | 닿는 파일 foms/services/jobs/tasks.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.geocode_order_address | foms/services/jobs/tasks.py:196 | 닿는 파일 foms/services/erp_order_flags.py, foms/services/jobs/tasks.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/jobs/tasks.py, foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/jobs/tasks.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.run_naver_fulfillment_task | foms/services/jobs/tasks.py:411 | 닿는 파일 foms/services/jobs/tasks.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.run_naver_refresh_task | foms/services/jobs/tasks.py:524 | 닿는 파일 foms/services/erp_order_flags.py, foms/services/jobs/tasks.py, foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.run_naver_backfill_task | foms/services/jobs/tasks.py:566 | 닿는 파일 foms/services/erp_order_flags.py, foms/services/jobs/tasks.py, foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.run_naver_order_sync_task | foms/services/jobs/tasks.py:607 | 닿는 파일 foms/services/erp_order_flags.py, foms/services/jobs/tasks.py, foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.run_naver_settle_sync_task | foms/services/jobs/tasks.py:646 | 닿는 파일 foms/services/jobs/tasks.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.run_brain_change_request_task | foms/services/jobs/tasks.py:696 | 닿는 파일 foms/services/jobs/tasks.py, foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| push_sender.subscription_status_rows | foms/services/notifications/push_sender.py:1016 | 닿는 파일 foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/services/orders/manager_names.py, foms/services/orders/order_mutation_policy.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |

## 빌려 쓰는 곳 (994)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/admin/sales_freelancers.py → order_mutation_policy.normalize_team | foms/api/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → revision.execute_order_mutation | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → order_transition_service.TransitionError | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → order_transition_service.transition_order | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → revision.RevisionError | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → revision.execute_order_mutation | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → revision.lock_order_row | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → state_axes.read_main_stage | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → erp_sync_columns.sync_erp_flat_columns | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → gate_helpers.idempotency_receipt_exists | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → order_transition_service.COMMAND_REGISTRY | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → order_transition_service.StageConflictError | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → order_transition_service.TransitionCommand | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → order_transition_service.TransitionError | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → order_transition_service.transition_order | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → revision.RevisionError | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → revision.execute_order_mutation | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → revision.lock_order_row | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → state_axes.AXIS_MAIN | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → state_axes.read_main_stage | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/undo.py → order_transition_service.TransitionError | foms/api/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/undo.py → revision.RevisionError | foms/api/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/visit_fail.py → revision.RevisionError | foms/api/construction/visit_fail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/visit_fail.py → revision.execute_order_mutation | foms/api/construction/visit_fail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/visit_fail.py → state_axes.read_main_stage | foms/api/construction/visit_fail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_close_no_visit_route.py → revision.RevisionError | foms/api/cs/as_close_no_visit_route.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_construction_push.py → order_mutation_policy.normalize_team | foms/api/cs/as_construction_push.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → erp_orders_structured._finalize_draft_state | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → erp_sync_columns.sync_erp_flat_columns | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → orders.sales_delivery_link | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → order_field_change_writer.record_field_changes | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → order_mutation_policy.team_has_capability | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → revision.RevisionError | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → revision.execute_order_mutation | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → sales_delivery_staff.is_freelancer_name | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → sales_delivery_staff.resolve_assignable_manager | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → structured_diff.diff_structured | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → structured_put_guards.can_read_ref_order | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → complete_path_policy.uses_regional_completion | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → state_axes.read_main_stage | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → erp_order_deeplink.load_focus_order_only | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → manager_names.manager_label_from_parties | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement_deductions.py → revision.RevisionError | foms/api/cs/settlement_deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → manager_names.order_manager_label | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → order_mutation_policy.POLICY_REGISTRY | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → order_mutation_policy.evaluate_policy | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → revision.RevisionError | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → revision.execute_order_mutation | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → order_transition_service.TransitionError | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → revision.RevisionError | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → revision.lock_order_row | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → state_axes.read_main_stage | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → orders.regional_auto_share | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → orders.remake_state | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → manager_names.order_manager_label | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → revision.execute_single_order_write | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → revision.lock_order_row | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → team_labels.team_label | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → revision.RevisionError | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → revision.execute_single_order_write | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → revision.lock_order_row | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix_read.py → state_axes.read_main_stage | foms/api/drawing/erp_orders_drawing_fix_read.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → order_mutation_policy.POLICY_REGISTRY | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → order_mutation_policy.evaluate_policy | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → order_mutation_policy.user_can_read_order | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → revision.RevisionError | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → revision.execute_order_mutation | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → order_mutation_policy.POLICY_REGISTRY | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → order_mutation_policy.evaluate_policy | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → revision.RevisionError | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → revision.execute_order_mutation | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → revision.RevisionError | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → revision.execute_single_order_write | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → revision.lock_order_row | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → erp_policy_permissions.can_set_sheet_factory | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → order_mutation_policy.POLICY_REGISTRY | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → order_mutation_policy.evaluate_policy | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → revision.RevisionError | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → revision.execute_order_mutation | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → stage_override.STAGE_FORWARD_RANK | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → state_axes.read_main_stage | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/final_pen.py → orders.final_pen_save | foms/api/drawing/final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/final_pen.py → revision.lock_order_row | foms/api/drawing/final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → erp_product_items.build_product_items_for_order | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → order_mutation_policy.POLICY_REGISTRY | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → order_mutation_policy.evaluate_policy | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → revision.MutationResult | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → revision.RevisionError | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → revision.execute_order_mutation | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → revision.execute_single_order_write | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → revision.lock_order_row | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → order_mutation_policy.POLICY_REGISTRY | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → order_mutation_policy.evaluate_policy | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → revision.RevisionError | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → revision.execute_order_mutation | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → tasks.geocode_order_address | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → manager_names.order_manager_label | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → revision.RevisionError | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → revision.execute_order_mutation | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → order_event_display.generate_change_description | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → order_event_display.translate_event_type_to_korean | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → order_event_display.translate_reason_to_korean | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → order_event_display.translate_target_to_korean | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → order_event_display.translate_value_to_korean | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → change_reason.REASON_CODES | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → change_reason.REASON_OTHER | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → change_reason.ReasonAttachError | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → change_reason.attach_reason | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → change_reason.reason_label | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → change_reason.reason_stats | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → change_reason.reasons_for_change_sets | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → field_restore.RestoreRejected | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → field_restore.apply_restore | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → field_restore.describe_restorability | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → field_restore.plan_restore | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → revision.RevisionError | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/events.py → revision.execute_order_mutation | foms/api/events.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/routes.py → order_mutation_policy.user_can_read_order | foms/api/files/routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/fragment.py → erp_mobile_order_display.build_mobile_queue_batch_context | foms/api/fragment.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/fragment.py → erp_mobile_order_display.build_mobile_queue_order_row | foms/api/fragment.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/fragment.py → erp_order_flags.is_erp_order_record | foms/api/fragment.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/fragment.py → order_edit_view_context.build_order_edit_get_context | foms/api/fragment.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/fragment.py → order_timeline_v3.load_order_timeline | foms/api/fragment.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → erp_order_flags.is_erp_order_record | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → erp_sync_columns.sync_erp_flat_columns | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → manager_names.normalize_manager_party | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → manager_names.normalize_name_list | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → revision.RevisionError | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → revision.execute_order_mutation | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → order_date_sync.collect_order_schedule_date_specs | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → order_mutation_policy.user_can_read_order | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/calendar.py → erp_order_flags.is_erp_order_record | foms/api/orders/calendar.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/calendar.py → status_constants.STATUS | foms/api/orders/calendar.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → order_mutation_policy.POLICY_REGISTRY | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → order_mutation_policy.evaluate_policy | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → revision.RevisionError | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → revision.execute_order_mutation | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → state_axes.read_main_stage | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → order_mutation_policy.POLICY_REGISTRY | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → order_mutation_policy.evaluate_policy | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → revision.RevisionError | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → revision.execute_order_mutation | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → order_field_change_writer.ledger_text | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → order_field_change_writer.record_field_changes | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → order_mutation_policy.POLICY_REGISTRY | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → order_mutation_policy.evaluate_policy | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → revision.RevisionError | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → revision.execute_order_mutation | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → structured_diff.CONTENT_MODIFIED_MARK | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override_targets.KIND_DELETE | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override_targets.KIND_MAIN | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override_targets.OVERRIDE_TARGET_MESSAGE | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override_targets.OverrideTargetError | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override_targets.complete_via_cs | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override_targets.map_target_exception | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override_targets.run_extended_target | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override.AS_OVERLAY_BLOCK_MESSAGE | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override.classify_stage_move | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → stage_override.current_stage_for_order | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override_admin.py → trash_mirror.invalidate_trash_caches | foms/api/orders/stage_override_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → item_identity.resolve_active_item_id | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → order_transition_service.TransitionError | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → revision.RevisionError | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/channel_push.py → order_transition_service.TransitionError | foms/api/partner/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/channel_push.py → revision.RevisionError | foms/api/partner/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/order_delete.py → revision.RevisionError | foms/api/partner/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/as_done.py → revision.RevisionError | foms/api/production/as_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/as_done.py → schedule_row_kind.is_as_status | foms/api/production/as_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_notes.py → order_mutation_policy.user_can_read_order | foms/api/production/drawing_notes.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → revision.RevisionError | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → revision.execute_order_mutation | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → revision.lock_order_row | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → state_axes.read_main_stage | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/inspect_photos.py → order_mutation_policy.user_can_read_order | foms/api/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/inspect_photos.py → state_axes.read_main_stage | foms/api/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → erp_sync_columns.sync_erp_flat_columns | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → assignment.active_assignee_ids | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → erp_policy_permissions.get_assignee_ids | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → hold_axis_release.reproject_legacy_status | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → order_mutation_policy.POLICY_REGISTRY | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → order_mutation_policy.evaluate_policy | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → order_transition_service.COMMAND_REGISTRY | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → order_transition_service.TransitionCommand | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → order_transition_service.TransitionError | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → order_transition_service.transition_order | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → revision.IDEMPOTENCY_REPLAY_WINDOW | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → revision.READ_RECEIPT_TTL | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → revision.RevisionError | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → revision.execute_order_mutation | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → revision.lock_order_row | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → state_axes.AXIS_MAIN | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → state_axes.open_as_outranks_main_status_write | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → state_axes.read_logistics | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → state_axes.read_main_stage | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_history.py → order_mutation_policy.user_can_read_order | foms/api/production/part_history.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_marks.py → revision.RevisionError | foms/api/production/part_marks.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_marks_read.py → order_mutation_policy.user_can_read_order | foms/api/production/part_marks_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_sheet.py → order_mutation_policy.user_can_read_order | foms/api/production/part_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_sheet.py → state_axes.read_main_stage | foms/api/production/part_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → erp_sync_columns.sync_erp_flat_columns | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → draft_guard.draft_not_promoted_body | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → draft_guard.is_unpromoted_draft | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → order_mutation_policy.normalize_team | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → order_transition_service.TransitionError | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → revision.RevisionError | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → revision.lock_order_row | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → team_labels.team_label | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/regional_share.py → orders.regional_auto_share | foms/api/regional_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/regional_share.py → orders.share_bundle_send | foms/api/regional_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/regional_share.py → revision.lock_order_row | foms/api/regional_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → orders.remake_service | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → orders.remake_state | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → revision.RevisionError | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → order_mutation_policy.user_can_read_order | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → revision.lock_order_row | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → revision.lock_order_row | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → revision.IDEMPOTENCY_REPLAY_WINDOW | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → revision.READ_RECEIPT_TTL | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/dayoff.py → order_mutation_policy.POLICY_REGISTRY | foms/api/shipment/dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/dayoff.py → order_mutation_policy.evaluate_policy | foms/api/shipment/dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/dayoff.py → order_mutation_policy.normalize_team | foms/api/shipment/dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/dayoff.py → order_mutation_policy.team_has_capability | foms/api/shipment/dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → order_mutation_policy.POLICY_REGISTRY | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → order_mutation_policy.evaluate_policy | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → revision.RevisionError | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → revision.execute_order_mutation | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → order_mutation_policy.POLICY_REGISTRY | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → order_mutation_policy.evaluate_policy | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → revision.lock_order_row | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → order_mutation_policy.POLICY_REGISTRY | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → order_mutation_policy.evaluate_policy | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → order_field_change_writer.record_field_changes | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → order_mutation_policy.POLICY_REGISTRY | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → order_mutation_policy.evaluate_policy | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → revision.RevisionError | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → revision.execute_order_mutation | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → structured_diff.diff_structured | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/queries.py → erp_policy_constants.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/areas/completion/queries.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → manager_names.manager_label_from_parties | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → orders.remake_state | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/remake_days.py → orders.remake_state | foms/areas/completion/service/remake_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → order_doc.read_doc | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → manager_names.manager_label_from_parties | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/search.py → erp_order_deeplink.load_focus_order_only | foms/areas/completion/service/search.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/work_days.py → manager_names.manager_label_from_parties | foms/areas/completion/service/work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → schemas.AsAction | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → schemas.AsDrawing | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → ages.begun | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → ages.kst_text | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → days.visit_day | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → gather.Gathered | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → order_mutation_policy.POLICY_REGISTRY | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → order_mutation_policy.evaluate_policy | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/drawing_files.py → schemas.DrawingFile | foms/areas/my_tasks/service/drawing_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/deductions.py → order_doc.lock_order_row | foms/areas/settlement/queries/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/orders.py → erp_policy_constants.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/areas/settlement/queries/orders.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/ledger.py → order_doc.RevisionError | foms/areas/settlement/routes/ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/recon.py → order_doc.read_doc | foms/areas/settlement/service/channel/recon.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/recon.py → order_doc.shipping_price | foms/areas/settlement/service/channel/recon.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/deductions.py → order_doc.editing | foms/areas/settlement/service/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/deductions.py → order_doc.execute_order_mutation | foms/areas/settlement/service/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/deductions.py → order_doc.read_doc | foms/areas/settlement/service/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/deductions.py → erp_policy_constants.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/areas/settlement/service/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/order_money.py → order_doc.deposit_amount | foms/areas/settlement/service/order_money.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/order_money.py → order_doc.shipping_price | foms/areas/settlement/service/order_money.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/products.py → order_doc.item_price | foms/areas/settlement/service/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/products.py → order_doc.read_doc | foms/areas/settlement/service/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/products.py → order_doc.shipping_price | foms/areas/settlement/service/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/products.py → erp_policy_constants.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/areas/settlement/service/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/rows.py → order_doc.read_doc | foms/areas/settlement/service/rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/summary.py → order_doc.read_doc | foms/areas/settlement/service/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/summary.py → order_doc.shipping_price | foms/areas/settlement/service/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/summary.py → erp_policy_constants.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/areas/settlement/service/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/summary.py → erp_policy_constants.STAGE_LABELS | foms/areas/settlement/service/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/core/auth.py → order_mutation_policy.normalize_team | foms/core/auth.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/app_factory.py → order_mutation_policy.register_order_mutation_policy | foms/platform/app_factory.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → erp_actions.erp_actions_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → erp_order_draft.erp_order_draft_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → erp_order_draft_send.erp_order_draft_send_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → erp_orders_blueprint.erp_orders_blueprint_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → erp_orders_structured.erp_orders_structured_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → orders.orders_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → orders.erp_dashboard_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → orders.erp_history_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → orders.order_edit_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → orders.order_pages_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → orders.order_trash_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/new_areas.py → my_tasks.routes | foms/platform/new_areas.py | 공용 틀 · 로그인 | 뺌: 내 할 일 구역이 옮겼다 | 뺌 |
| foms/services/ai_staff/instructions.py → registry.ACTIONS | foms/services/ai_staff/instructions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/instructions.py → registry.LEVEL_LABELS | foms/services/ai_staff/instructions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/levels.py → registry.ACTIONS | foms/services/ai_staff/levels.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/levels.py → registry.LEVEL_LABELS | foms/services/ai_staff/levels.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/levels.py → registry.MAX_LEVEL | foms/services/ai_staff/levels.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/metrics.py → views.RATE_DAYS | foms/services/ai_staff/metrics.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/metrics.py → views.approval_rate | foms/services/ai_staff/metrics.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/registry.py → registry.ACTIONS | foms/services/ai_staff/registry.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/registry.py → registry.MAX_LEVEL | foms/services/ai_staff/registry.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/runs.py → registry.ACTIONS | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/runs.py → registry.STATUS_FAILED | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/runs.py → registry.STATUS_OPEN | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → freshness.PROPOSAL_DAYS | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → lifecycle.propose | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → registry.STATUS_EXECUTING | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → registry.STATUS_FAILED | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → registry.STATUS_OPEN | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → registry.STATUS_REJECTED | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → registry.STATUS_SUPERSEDED | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → registry.TIME_SLOTS | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → erp_policy_constants.STAGE_LABELS | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → erp_policy_permissions.get_assignee_ids | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → stage_override.MAIN_PIPELINE_CODES | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/views.py → registry.LEVEL_LABELS | foms/services/ai_staff/views.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/app_init.py → order_date_sync.register_date_sync_listener | foms/services/app_init.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/app_init.py → order_payment_sync.register_payment_sync_listener | foms/services/app_init.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → order_mutation_policy.user_can_read_order | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → sales_delivery_link.derive_display_state | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → sales_delivery_link.evaluate_drift | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → sales_delivery_link.read_link | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → sales_delivery_link.read_method | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_message_display.py → status_constants.CABINET_STATUS | foms/services/audit_message_display.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_message_display.py → status_constants.STATUS | foms/services/audit_message_display.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_message_display.py → structured_diff.CONTENT_MODIFIED_MARK | foms/services/audit_message_display.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_message_display.py → structured_diff.NUMERIC_PATH_SUFFIXES | foms/services/audit_message_display.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_message_display.py → structured_diff.strip_markup | foms/services/audit_message_display.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_scope.py → freelancer_order_rights.OWN_ORDER_ENDPOINTS | foms/services/auth/freelancer_scope.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_scope.py → freelancer_order_rights.closed_order_request_is_foreign | foms/services/auth/freelancer_scope.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_scope.py → freelancer_order_rights.own_order_request_allowed | foms/services/auth/freelancer_scope.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_scope.py → freelancer_orders.freelancer_can_access_order | foms/services/auth/freelancer_scope.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_scope.py → order_mutation_policy.normalize_team | foms/services/auth/freelancer_scope.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/change_request_words.py → erp_policy_constants.STAGE_LABELS | foms/services/brain/change_request_words.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_log.py → team_labels.team_label | foms/services/brain/chat_log.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_prompt.py → team_labels.team_label | foms/services/brain/chat_prompt.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_team_ask.py → team_labels.team_label | foms/services/brain/chat_team_ask.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/display.py → team_labels.team_label | foms/services/brain/display.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/external.py → erp_policy_constants.STAGE_LABELS | foms/services/brain/external.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/ontology_view.py → registry.ACTIONS | foms/services/brain/ontology_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/ontology_view.py → registry.ActionSpec | foms/services/brain/ontology_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/ontology_view.py → registry.MODE_HUMAN | foms/services/brain/ontology_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/ontology_view.py → registry.MODE_LINK | foms/services/brain/ontology_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/ontology_view.py → registry.level_label | foms/services/brain/ontology_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/schemas.py → erp_policy_constants.STAGE_LABELS | foms/services/brain/schemas.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/scope.py → order_mutation_policy.normalize_team | foms/services/brain/scope.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_view.py → access.actions_viewer | foms/services/brain/usage_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_view.py → access.can_decide | foms/services/brain/usage_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_view.py → registry.ACTIONS | foms/services/brain/usage_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_view.py → erp_policy_constants.STAGE_LABELS | foms/services/brain/usage_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_manager_room.py → manager_names.MANAGER_NAMES_SEPARATOR | foms/services/channel_manager_room.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_manager_room.py → manager_names.order_manager_names | foms/services/channel_manager_room.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_measure_message.py → balance_payment_method.balance_confirmed_suffix | foms/services/channel_measure_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_measure_message.py → manager_names.order_manager_label | foms/services/channel_measure_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_quick_actions.py → manager_names.order_manager_label | foms/services/channel_quick_actions.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_quick_actions.py → order_mutation_policy.user_can_read_order | foms/services/channel_quick_actions.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/dashboard_cache.py → erp_order_flags.is_erp_draft_structured_data | foms/services/common/dashboard_cache.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/menu_choice.py → order_mutation_policy.user_can | foms/services/common/menu_choice.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer.py → order_mutation_policy.team_has_capability | foms/services/construction/as_installer.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → orders.as_drawing | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → team_labels.TEAM_LABELS | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_drawings.py → orders.as_drawing | foms/services/construction/as_visit_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/pc_list_wait.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/construction/pc_list_wait.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → schedule_row_kind.kind_pair_case | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → structured_item_uid.item_uid_of | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → schedule_row_kind.kind_pair_case | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → schedule_row_kind.row_as_visit_too | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → structured_item_uid.item_uid_of | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first_cells.py → board_state_display.construction_display_stage | foms/services/construction/tablet_first_cells.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first_cells.py → schedule_row_kind.row_is_as | foms/services/construction/tablet_first_cells.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_view.py → schedule_row_kind.ROW_DAY_ATTR | foms/services/construction/tablet_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_view.py → schedule_row_kind.ROW_IS_AS_ATTR | foms/services/construction/tablet_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_view.py → schedule_row_kind.as_hides_main_flow | foms/services/construction/tablet_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_view.py → schedule_row_kind.is_as_status | foms/services/construction/tablet_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → erp_sync_columns.sync_erp_flat_columns | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → order_transition_service.COMMAND_REGISTRY | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → order_transition_service.TransitionCommand | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → order_transition_service.transition_order | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → revision.execute_order_mutation | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → state_axes.AXIS_MAIN | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → state_axes.MAIN_PIPELINE_CODES | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → state_axes.read_logistics | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → state_axes.read_main_stage | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → erp_mobile_order_display.resolve_manager_phone_for_queue | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → board_state_display.construction_display_stage | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → manager_names.manager_label_from_parties | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → schedule_row_kind.row_is_as | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_workmode_fields.py → erp_mobile_order_display.product_subtitle_from_sd | foms/services/construction_workmode_fields.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → order_timeline_v3.STAGE_SEQUENCE | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → order_flag_permissions.can_toggle_factory2_flag | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → order_flag_permissions.can_toggle_order_flags | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → status_constants.BULK_ACTION_STATUS | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → status_constants.STATUS | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → team_labels.team_label | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → manager_names.manager_label_from_parties | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → orders.remake_state | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_remake_days.py → orders.remake_state | foms/services/cs/completion_remake_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → manager_names.manager_label_from_parties | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/graft_step.py → erp_actions.as_warranty | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/graft_step.py → lifecycle.clean_reason_text | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/graft_step.py → lifecycle.propose | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/graft_step.py → preview.date_label | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/graft_step.py → registry.MAX_EVIDENCE | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/graft_step.py → registry.TIME_SLOTS | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/graft_step.py → state_axes.read_as_status | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/order_block.py → erp_policy_constants.STAGE_LABELS | foms/services/cs_agent/order_block.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_auth.py → order_mutation_policy.team_has_capability | foms/services/cs_agent/send_auth.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_view.py → preview.check | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_view.py → registry.ACTIONS | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_view.py → registry.KIND_MASKED_TEXT | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_view.py → registry.STATUS_OPEN | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/staff_alert.py → order_mutation_policy.team_has_capability | foms/services/cs_agent/staff_alert.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → freshness.EXPIRED_REASON | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → lifecycle.ActionError | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → lifecycle.approve | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → lifecycle.reject | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → registry.STATUS_EXECUTED | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → runners.SERVICE_RUNNERS | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/as_search.py → erp_policy_constants.STAGE_LABELS | foms/services/drawing/as_search.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/receipt_authz.py → assignment.active_assignee_ids | foms/services/drawing/receipt_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/receipt_authz.py → manager_names.order_manager_match_names | foms/services/drawing/receipt_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/receipt_authz.py → order_mutation_policy.team_has_capability | foms/services/drawing/receipt_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → erp_policy_permissions.is_drawing_team_member | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer_as.py → orders.as_drawing | foms/services/drawing/request_drawer_as.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer_rows.py → orders.as_drawing | foms/services/drawing/request_drawer_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer_rows.py → orders.remake_state | foms/services/drawing/request_drawer_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer_rows.py → erp_policy_permissions.get_assignee_ids | foms/services/drawing/request_drawer_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/tablet_pc_same.py → erp_policy_permissions.is_drawing_team_member | foms/services/drawing/tablet_pc_same.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_defaults.py → erp_mobile_order_display.resolve_manager_phone_for_queue | foms/services/drawing_wizard_defaults.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → order_mutation_policy.POLICY_REGISTRY | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → order_mutation_policy.evaluate_policy | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_production.py → state_axes.read_main_stage | foms/services/drawing_workbench_production.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/construction_notice.py → registry.NOTIFY_CUSTOMER | foms/services/erp_actions/construction_notice.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → erp_actions.preview | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → registry.SOURCE_PROPOSAL | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → registry.STATUS_FAILED | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → registry.STATUS_OPEN | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → registry.dedupe_key | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → runners.OUTCOME_EXECUTED | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → runners.RunOutcome | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → runners.RunRequest | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notify.py → access.can_run | foms/services/erp_actions/notify.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notify.py → access.can_settle | foms/services/erp_actions/notify.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notify.py → registry.ACTIONS | foms/services/erp_actions/notify.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notify.py → registry.ActionSpec | foms/services/erp_actions/notify.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notify.py → manager_names.order_manager_names | foms/services/erp_actions/notify.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_display.py → erp_order_flags.is_erp_order_record | foms/services/erp_display.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_display.py → manager_names.order_manager_match_names | foms/services/erp_display.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/ask.py → order_mutation_policy.user_can_read_order | foms/services/erp_ontology/ask.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/read.py → erp_policy_constants.STAGE_LABELS | foms/services/erp_ontology/read.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/read.py → stage_override.MAIN_PIPELINE_CODES | foms/services/erp_ontology/read.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/read.py → team_labels.TEAM_LABELS | foms/services/erp_ontology/read.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_permissions.py → manager_names.order_manager_match_names | foms/services/erp_permissions.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_permissions.py → order_mutation_policy.normalize_team | foms/services/erp_permissions.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_permissions.py → order_mutation_policy.team_has_capability | foms/services/erp_permissions.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_constants.DEFAULT_OWNER_TEAM_BY_STAGE | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_constants.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_constants.STAGES_REQUIRING_TEAM | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_constants.STAGE_LABELS | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_constants.STAGE_SQL_FILTER_MAP | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_constants._POLICY_PATH | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_constants._QUEST_TEMPLATES_PATH | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_constants._TEMPLATES_PATH | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_data_access.get_policy | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_data_access.get_quest_templates | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_data_access.get_stage | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_data_access.get_task_templates | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_data_access.recommend_owner_team | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_permissions.can_modify_by_team_policy | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_permissions.can_modify_domain | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_permissions.can_transfer_drawing | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_permissions.get_assignee_ids | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_permissions.has_pending_unchecked_drawing_revision_requests | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_permissions.is_drawing_workbench_participant | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_tasks.AutoTaskSpec | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_tasks.build_auto_tasks | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_policy.py → erp_policy_tasks.build_stage_template_tasks | foms/services/erp_policy.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → erp_mobile_order_display.resolve_queue_card_schedule | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → manager_names.manager_label_filter | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/files/upload_authz.py → order_mutation_policy.user_can | foms/services/files/upload_authz.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_split_view.py → erp_mobile_order_display.resolve_queue_card_schedule | foms/services/foms_split_view.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_mobile_order_display.format_queue_card_schedule_summary | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_mobile_order_display.resolve_queue_card_schedule | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_order_deeplink.build_order_queue_focus_href | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_order_deeplink.resolve_order_stage_code | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/geocode_helpers.py → erp_order_flags.is_erp_order_record | foms/services/geocode_helpers.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/line_tick_view.py → order_mutation_policy.normalize_team | foms/services/installer_pay/line_tick_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/accounts.py → order_mutation_policy.normalize_team | foms/services/integrations/naver_commerce/accounts.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_assign.py → assignment.replace_sales_owner_in_tx | foms/services/integrations/naver_commerce/auto_assign.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ghost_orders.py → erp_policy_constants.STAGE_LABELS | foms/services/integrations/naver_commerce/ghost_orders.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ghost_orders.py → soft_delete.read_order_trash | foms/services/integrations/naver_commerce/ghost_orders.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/order_candidates.py → order_payment_history.last_deposit_changes | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/order_candidates.py → soft_delete.read_order_trash | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → order_create.create_order | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → revision.execute_order_mutation | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → soft_delete.soft_delete_order | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → state_axes.read_deleted | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/repay_reconcile.py → soft_delete.soft_delete_order | foms/services/integrations/naver_commerce/repay_reconcile.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/run_now_access.py → order_mutation_policy.normalize_team | foms/services/integrations/naver_commerce/run_now_access.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → order_date_sync._normalize_date_str | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement/drawing_transfer_cta.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/measurement/drawing_transfer_cta.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement/drawing_transfer_cta.py → erp_policy_data_access.get_stage | foms/services/measurement/drawing_transfer_cta.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement/drawing_transfer_cta.py → state_axes.read_as_status | foms/services/measurement/drawing_transfer_cta.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement/drawing_transfer_cta.py → state_axes.read_main_stage | foms/services/measurement/drawing_transfer_cta.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement/manager_color.py → order_mutation_policy.normalize_team | foms/services/measurement/manager_color.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_dates.py → erp_order_flags.is_erp_order_record | foms/services/measurement_dates.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_read_model.py → erp_product_items.build_product_items_for_orders | foms/services/measurement_read_model.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → erp_order_flags.is_erp_order_record | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → manager_names.order_manager_match_names | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → status_constants.STATUS | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/admin.py → order_mutation_policy.normalize_team | foms/services/notices/admin.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/audience.py → order_mutation_policy.normalize_team | foms/services/notices/audience.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/audience.py → team_labels.TEAM_LABELS | foms/services/notices/audience.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/payload.py → order_mutation_policy.normalize_team | foms/services/notices/payload.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/service.py → order_mutation_policy.normalize_team | foms/services/notices/service.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/draft_send_reminder.py → order_draft_service.SEND_KIND_ALIMTALK | foms/services/notifications/draft_send_reminder.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/draft_send_reminder.py → order_draft_service.SEND_KIND_CHANNEL_MEASURE | foms/services/notifications/draft_send_reminder.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/draft_send_reminder.py → order_draft_service.has_send_history_clause | foms/services/notifications/draft_send_reminder.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/draft_send_reminder.py → order_draft_service.write_draft_send_history_meta | foms/services/notifications/draft_send_reminder.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_customer_confirmed.py → erp_policy_permissions.get_assignee_ids | foms/services/notifications/drawing_customer_confirmed.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_plan.py → erp_policy_permissions.get_assignee_ids | foms/services/notifications/drawing_deadline_plan.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_plan.py → manager_names.order_manager_label | foms/services/notifications/drawing_deadline_plan.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_file_removed.py → erp_policy_permissions.get_assignee_ids | foms/services/notifications/drawing_file_removed.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_file_removed.py → manager_names.order_manager_label | foms/services/notifications/drawing_file_removed.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_handed_to_production.py → assignment.active_assignee_ids | foms/services/notifications/drawing_handed_to_production.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_handed_to_production.py → erp_policy_permissions.get_assignee_ids | foms/services/notifications/drawing_handed_to_production.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_handed_to_production.py → manager_names.order_manager_label | foms/services/notifications/drawing_handed_to_production.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_handoff_due.py → erp_policy_permissions.get_assignee_ids | foms/services/notifications/drawing_handoff_due.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_notice_target.py → manager_names.MANAGER_NAMES_SEPARATOR | foms/services/notifications/drawing_notice_target.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_notice_target.py → manager_names.normalize_name_list | foms/services/notifications/drawing_notice_target.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_order_change.py → erp_policy_constants.STAGE_LABELS | foms/services/notifications/drawing_order_change.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_order_change.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/notifications/drawing_order_change.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_order_change.py → manager_names.order_manager_label | foms/services/notifications/drawing_order_change.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_notices.py → manager_names.MANAGER_NAMES_SEPARATOR | foms/services/notifications/installer_notices.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_notices.py → manager_names.normalize_name_list | foms/services/notifications/installer_notices.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target_shipment.py → orders.remake_state | foms/services/notifications/link_target_shipment.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → erp_order_flags.is_erp_order_draft | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_delivery.py → order_date_sync.collect_order_schedule_date_specs | foms/services/notifications/measure_same_day_delivery.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_payload.py → manager_names.manager_label_from_parties | foms/services/notifications/measure_same_day_payload.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_change.py → manager_names.order_manager_label | foms/services/notifications/production_change.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_defect_notice.py → manager_names.MANAGER_NAMES_SEPARATOR | foms/services/notifications/production_defect_notice.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_defect_notice.py → manager_names.order_manager_names | foms/services/notifications/production_defect_notice.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → order_mutation_policy.normalize_team | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/recipients.py → manager_names.normalize_name_list | foms/services/notifications/recipients.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/recipients.py → order_mutation_policy._TEAM_NORMALIZE | foms/services/notifications/recipients.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/recipients.py → order_mutation_policy.normalize_team | foms/services/notifications/recipients.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/regional_missing_alert.py → order_flag_permissions.ORDER_FLAG_ALLOWED_ROLES | foms/services/notifications/regional_missing_alert.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change.py → order_date_sync.pending_construction_date_changes | foms/services/notifications/shipment_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change_items.py → order_date_sync.pending_construction_date_changes | foms/services/notifications/shipment_change_items.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → manager_names.MANAGER_NAMES_SEPARATOR | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_permissions.py → manager_names.order_manager_match_names | foms/services/order_attachment_permissions.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_permissions.py → order_mutation_policy.normalize_team | foms/services/order_attachment_permissions.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_permissions.py → order_mutation_policy.team_has_capability | foms/services/order_attachment_permissions.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_geocode.py → erp_order_flags.is_erp_order_record | foms/services/order_geocode.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cancel_policy.py → erp_order_flags.is_erp_order_record | foms/services/orders/as_cancel_policy.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cancel_policy.py → order_mutation_policy.team_has_capability | foms/services/orders/as_cancel_policy.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_close_no_visit.py → revision.MutationResult | foms/services/orders/as_close_no_visit.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_cancel.py → revision.MutationResult | foms/services/orders/as_cycle_cancel.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → erp_sync_columns.sync_erp_flat_columns | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → revision.MutationResult | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → revision.execute_order_mutation | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → sales_delivery_link.LINK_PATH | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → sales_delivery_link.METHOD_KEY | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → sales_delivery_link.PARCEL_KEY | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → schedule_row_kind.BEFORE_PRODUCTION_STAGE_CODES | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → schedule_row_kind.MAIN_FLOW_OPEN_STAGE_CODES | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → schedule_row_kind.is_main_flow_open | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → stage_override.normalize_main_stage | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → state_axes.legacy_status_projection | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → state_axes.read_as_status | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → state_axes.read_main_stage | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → state_axes.read_state_axes | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_drawing.py → state_axes.read_as_status | foms/services/orders/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_drawing.py → state_axes.read_main_stage | foms/services/orders/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_drawing_notify.py → erp_policy_permissions.get_assignee_ids | foms/services/orders/as_drawing_notify.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_late_day.py → schedule_row_kind.MAIN_FLOW_OPEN_STAGE_CODES | foms/services/orders/as_late_day.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_late_day.py → schedule_row_kind.has_main_installers | foms/services/orders/as_late_day.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_late_day.py → schedule_row_kind.is_as_status | foms/services/orders/as_late_day.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_late_day.py → schedule_row_kind.is_main_flow_open | foms/services/orders/as_late_day.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_no_visit_policy.py → erp_order_flags.is_erp_order_record | foms/services/orders/as_no_visit_policy.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_as_axis_drift.py → state_axes.derive_as_axis_status | foms/services/orders/audit_as_axis_drift.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/confirm_drawing_gate.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/orders/confirm_drawing_gate.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_dates.py → orders.construction_visit | foms/services/orders/construction_dates.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → order_transition_service.COMMAND_REGISTRY | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → order_transition_service.TransitionCommand | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → order_transition_service.TransitionError | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → order_transition_service.transition_order | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → revision.RevisionError | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → state_axes.AXIS_MAIN | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → state_axes.read_as_status | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → state_axes.read_hold | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → state_axes.read_main_stage | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_note.py → erp_sync_columns.sync_erp_flat_columns | foms/services/orders/construction_note.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_note.py → order_field_change_writer.record_field_changes | foms/services/orders/construction_note.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_note.py → revision.execute_single_order_write | foms/services/orders/construction_note.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_note.py → structured_diff.diff_structured | foms/services/orders/construction_note.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → erp_sync_columns.sync_erp_flat_columns | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → change_reason.is_reason_required | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → order_field_change_writer.record_field_changes | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → revision.bump_mutation_version | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → state_axes.read_main_stage | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → structured_diff.diff_structured | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_visit.py → orders.construction_dates | foms/services/orders/construction_visit.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_visit.py → orders.item_construction_done | foms/services/orders/construction_visit.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → erp_sync_columns.sync_erp_flat_columns | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → complete_path_policy.uses_regional_completion | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → order_transition_service.COMMAND_REGISTRY | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → order_transition_service.StageConflictError | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → order_transition_service.TransitionCommand | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → order_transition_service.TransitionError | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → order_transition_service.transition_order | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → revision.IdempotencyKeyConflictError | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → revision.RevisionError | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → stage_override.MAIN_PIPELINE_CODES | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → state_axes.AXIS_MAIN | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → state_axes.read_as_status | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → state_axes.read_hold | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → state_axes.read_logistics | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → state_axes.read_main_stage | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → balance_due.balance_due | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → erp_policy_constants.STAGE_LABELS | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → glance_rules.INSTALL_READY_CODES | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → glance_rules.business_window_dates | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → glance_rules.items_label | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → glance_rules.man_label | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → manager_names.manager_label_from_parties | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_mobile_order_display.product_subtitle_from_sd | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_mobile_order_display.resolve_manager_phone_for_queue | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_mobile_order_display.stage_badge_label | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_mobile_order_display.stage_badge_modifier | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → board_state_display.build_board_state | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → manager_names.manager_label_from_parties | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → state_axes.erp_row_is_on_hold | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_assignee_write.py → erp_policy_permissions.get_assignee_ids | foms/services/orders/drawing_assignee_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_blank_cleanup.py → revision.execute_single_order_write | foms/services/orders/drawing_blank_cleanup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_blank_cleanup.py → revision.lock_order_row | foms/services/orders/drawing_blank_cleanup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_blank_cleanup.py → status_constants.STATUS | foms/services/orders/drawing_blank_cleanup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_confirm_partial.py → structured_item_uid.ITEM_UID_KEY | foms/services/orders/drawing_confirm_partial.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_confirm_partial.py → structured_item_uid.item_uid_of | foms/services/orders/drawing_confirm_partial.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_factory.py → stage_override.STAGE_FORWARD_RANK | foms/services/orders/drawing_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_factory_view.py → stage_override.STAGE_FORWARD_RANK | foms/services/orders/drawing_factory_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_marks.py → erp_policy_permissions.can_set_sheet_factory | foms/services/orders/drawing_fix_marks.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_marks.py → state_axes.read_main_stage | foms/services/orders/drawing_fix_marks.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_requests.py → state_axes.read_main_stage | foms/services/orders/drawing_fix_requests.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_transfer.py → erp_policy_permissions.can_set_sheet_factory | foms/services/orders/drawing_fix_transfer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_transfer.py → erp_policy_permissions.can_transfer_drawing | foms/services/orders/drawing_fix_transfer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_transfer.py → state_axes.read_main_stage | foms/services/orders/drawing_fix_transfer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_handover_view.py → state_axes.read_main_stage | foms/services/orders/drawing_handover_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_hotfix_factory.py → erp_policy_permissions.can_set_sheet_factory | foms/services/orders/drawing_hotfix_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_hotfix_factory.py → stage_override.STAGE_FORWARD_RANK | foms/services/orders/drawing_hotfix_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_hotfix_factory.py → state_axes.read_main_stage | foms/services/orders/drawing_hotfix_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → erp_sync_columns.sync_erp_flat_columns | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → order_transition_service.COMMAND_REGISTRY | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → order_transition_service.StageConflictError | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → order_transition_service.TransitionCommand | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → order_transition_service.transition_order | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → revision.execute_single_order_write | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → state_axes.AXIS_MAIN | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → state_axes.read_main_stage | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_remove_one.py → order_mutation_policy.POLICY_REGISTRY | foms/services/orders/drawing_remove_one.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_remove_one.py → order_mutation_policy.evaluate_policy | foms/services/orders/drawing_remove_one.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_remove_one.py → order_mutation_policy.user_can_read_order | foms/services/orders/drawing_remove_one.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_revision_source.py → team_labels.team_label | foms/services/orders/drawing_revision_source.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_transfer.py → state_axes.read_main_stage | foms/services/orders/drawing_transfer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_audit.py → erp_order_flags.is_erp_order_record | foms/services/orders/erp_flat_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_audit.py → erp_sync_columns.sync_erp_flat_columns | foms/services/orders/erp_flat_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_audit.py → erp_sync_columns.sync_identity_phone_column | foms/services/orders/erp_flat_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_policy_quests.py → erp_policy_constants.STAGE_LABELS | foms/services/orders/erp_policy_quests.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_policy_quests.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/orders/erp_policy_quests.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_policy_quests.py → erp_policy_data_access.get_quest_templates | foms/services/orders/erp_policy_quests.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/final_drawing_gate.py → state_axes.read_main_stage | foms/services/orders/final_drawing_gate.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/final_pen_save.py → state_axes.read_main_stage | foms/services/orders/final_pen_save.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_done.py → structured_item_uid.ITEM_UID_KEY | foms/services/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_done.py → structured_item_uid.item_uid_of | foms/services/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_view.py → order_mutation_policy.POLICY_REGISTRY | foms/services/orders/item_construction_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_view.py → order_mutation_policy.evaluate_policy | foms/services/orders/item_construction_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_view.py → order_mutation_policy.team_has_capability | foms/services/orders/item_construction_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_view.py → state_axes.read_main_stage | foms/services/orders/item_construction_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_no_drawing.py → structured_item_uid.item_uid_of | foms/services/orders/item_no_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/items_construction_gate.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/orders/items_construction_gate.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/items_construction_gate.py → revision.lock_order_row | foms/services/orders/items_construction_gate.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/measure_progress.py → order_timeline_v3.STAGE_SEQUENCE | foms/services/orders/measure_progress.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/measure_progress.py → order_timeline_v3.STATUS_TO_STAGE | foms/services/orders/measure_progress.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/measure_progress.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/orders/measure_progress.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/open_order_lookup.py → erp_sync_columns.is_placeholder_phone | foms/services/orders/open_order_lookup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/open_order_lookup.py → erp_policy_constants.STAGE_LABELS | foms/services/orders/open_order_lookup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_approve_authz.py → assignment.active_assignee_ids | foms/services/orders/quest_approve_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_approve_authz.py → erp_policy_constants.DEFAULT_OWNER_TEAM_BY_STAGE | foms/services/orders/quest_approve_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_approve_authz.py → order_mutation_policy.normalize_team | foms/services/orders/quest_approve_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_approve_authz.py → order_mutation_policy.team_has_capability | foms/services/orders/quest_approve_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_approve_cta.py → erp_policy_constants.STAGE_LABELS | foms/services/orders/quest_approve_cta.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_transition_service.py → erp_policy_constants.STAGE_LABELS | foms/services/orders/quest_transition_service.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_transition_service.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/orders/quest_transition_service.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_transition_service.py → erp_policy_data_access.get_stage | foms/services/orders/quest_transition_service.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_transition_service.py → order_transition_service.TransitionError | foms/services/orders/quest_transition_service.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_transition_service.py → order_transition_service.TransitionResult | foms/services/orders/quest_transition_service.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_transition_service.py → order_transition_service.transition_order | foms/services/orders/quest_transition_service.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → revision.lock_order_row | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share_worker.py → orders.regional_auto_share | foms/services/orders/regional_auto_share_worker.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_checklist.py → order_field_change_writer.record_field_changes | foms/services/orders/regional_checklist.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_missing_orders.py → freelancer_orders.DRAFT_CREATED_EVENT | foms/services/orders/regional_missing_orders.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_missing_orders.py → order_create.CREATED_EVENT | foms/services/orders/regional_missing_orders.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_missing_orders.py → order_mutation_policy.user_can_read_order | foms/services/orders/regional_missing_orders.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → orders.remake_state | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → revision.MutationResult | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → revision.execute_order_mutation | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → state_axes.read_as_status | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → state_axes.read_hold | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → state_axes.read_main_stage | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → orders.share_send_variables | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → revision.lock_order_row | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/upload_ticket.py → item_identity.resolve_active_item_id | foms/services/orders/upload_ticket.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/construction_calendar.py → glance_rules.man_label | foms/services/partners/construction_calendar.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → erp_sync_columns.sync_erp_flat_columns | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → revision.lock_order_row | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → state_axes.read_main_stage | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → erp_sync_columns.sync_erp_flat_columns | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → revision.lock_order_row | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/history.py → order_timeline_v3._stage_reach_events | foms/services/partners/history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/info_edit.py → revision.execute_single_order_write | foms/services/partners/info_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/info_edit.py → revision.lock_order_row | foms/services/partners/info_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → item_identity.get_or_create_identity | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → revision.execute_single_order_write | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → revision.lock_order_row | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → structured_item_uid.ensure_item_uids | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → structured_item_uid.item_uid_of | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → erp_sync_columns.sync_erp_flat_columns | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → assignment.replace_sales_owner_in_tx | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → revision.execute_single_order_write | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → revision.lock_order_row | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_correct.py → revision.lock_order_row | foms/services/partners/option_correct.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_fill.py → erp_policy_constants.STAGE_NAME_TO_CODE | foms/services/partners/option_fill.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_fill.py → revision.lock_order_row | foms/services/partners/option_fill.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → revision.lock_order_row | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → soft_delete.soft_delete_order | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → order_create.create_order | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/request_board.py → team_labels.team_label | foms/services/partners/request_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → revision.execute_single_order_write | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → revision.lock_order_row | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → order_mutation_policy.team_has_capability | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/post_auth_navigation.py → order_mutation_policy.normalize_team | foms/services/post_auth_navigation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_production_done.py → revision.execute_order_mutation | foms/services/production/as_production_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_row.py → schedule_row_kind.is_as_status | foms/services/production/as_row.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_sheet.py → schedule_row_kind.SHIPMENT_OPEN_STAGE_CODES | foms/services/production/as_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_sheet.py → schedule_row_kind.as_hides_main_flow | foms/services/production/as_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_sheet.py → schedule_row_kind.is_as_status | foms/services/production/as_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → order_transition_service.transition_order | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → revision.execute_order_mutation | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → revision.lock_order_row | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → stage_override.AS_OVERLAY_STATUSES | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → state_axes.read_main_stage | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → logistics_overlay.close_logistics_before_main | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → revision.execute_order_mutation | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → revision.lock_order_row | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → stage_override.AS_OVERLAY_STATUSES | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → stage_override.apply_stage_override | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → state_axes.read_hold | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → state_axes.read_main_stage | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_move.py → erp_order_flags.is_erp_order_record | foms/services/production/complete_move.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_move.py → stage_override.is_production_complete_move | foms/services/production/complete_move.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → erp_sync_columns.sync_erp_flat_columns | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → hold_axis_release.reproject_legacy_status | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → order_transition_service.TransitionError | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → order_transition_service.transition_order | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → revision.RevisionError | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → revision.lock_order_row | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → state_axes.read_main_stage | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → order_transition_service.TransitionError | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → revision.RevisionError | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → revision.execute_order_mutation | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → revision.lock_order_row | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → state_axes.read_main_stage | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_done_clear.py → revision.execute_single_order_write | foms/services/production/date_done_clear.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_done_clear.py → revision.lock_order_row | foms/services/production/date_done_clear.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_done_clear.py → state_axes.read_main_stage | foms/services/production/date_done_clear.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_board.py → team_labels.team_label | foms/services/production/defect_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_arrival.py → erp_policy_permissions.get_assignee_ids | foms/services/production/drawing_arrival.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → order_mutation_policy.user_can_read_order | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → revision.lock_order_row | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → order_transition_service.TransitionError | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → revision.RevisionError | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → revision.execute_order_mutation | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → revision.lock_order_row | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → state_axes.read_main_stage | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_rules.py → order_mutation_policy.normalize_team | foms/services/production/floor_alarm_rules.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_rules.py → state_axes.read_main_stage | foms/services/production/floor_alarm_rules.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/home_access.py → order_mutation_policy.team_has_capability | foms/services/production/home_access.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → order_mutation_policy.user_can_read_order | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → revision.lock_order_row | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → state_axes.read_main_stage | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/item_cancel_tag.py → structured_item_uid.item_uid_of | foms/services/production/item_cancel_tag.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → order_mutation_policy.user_can_read_order | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → revision.lock_order_row | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → gate_helpers.idempotency_receipt_exists | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → gate_helpers.punch_or_return | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → hold_axis_release.release_hold_axis_in_sd | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → order_transition_service.StageConflictError | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → order_transition_service.get_command | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_constants.py → order_mutation_policy.team_has_capability | foms/services/production/part_constants.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → revision.execute_order_mutation | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → revision.lock_order_row | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → state_axes.read_main_stage | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pre_measure.py → manager_names.manager_label_from_parties | foms/services/production/pre_measure.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/remake_rows.py → orders.remake_state | foms/services/production/remake_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → orders.remake_state | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → schedule_row_kind.AS_ORDER_STATUSES | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → schedule_row_kind.SHIPMENT_OPEN_STAGE_CODES | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → schedule_row_kind.as_hides_main_flow | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → schedule_row_kind.is_as_status | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/start_run.py → erp_sync_columns.sync_erp_flat_columns | foms/services/production/start_run.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/sync_blocks.py → state_axes.read_main_stage | foms/services/production/sync_blocks.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/write_access.py → order_mutation_policy.team_has_capability | foms/services/production/write_access.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → erp_mobile_order_display.resolve_manager_phone_for_queue | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → manager_names.manager_label_from_parties | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_drawing_gate_display.py → erp_policy_permissions.get_assignee_ids | foms/services/production_drawing_gate_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_changes.py → team_labels.team_label | foms/services/production_home_changes.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_read_model.py → schedule_row_kind.is_as_status | foms/services/production_home_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → manager_names.manager_label_from_parties | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → schedule_row_kind.is_as_status | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/link_hook.py → erp_order_flags.is_erp_draft_structured_data | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/link_hook.py → erp_order_flags.is_erp_order_draft | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/link_hook.py → erp_order_flags.is_erp_order_record | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/links.py → erp_order_flags.is_erp_draft_structured_data | foms/services/sales_commission/links.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/links.py → manager_names.order_manager_names | foms/services/sales_commission/links.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/settings.py → order_mutation_policy.normalize_team | foms/services/sales_commission/settings.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → freelancer_orders.prime_freelancer_access | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → order_mutation_policy.user_can_read_order | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/schedule_recommendations.py → erp_order_flags.is_erp_order_record | foms/services/schedule_recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/schedule_recommendations.py → sales_delivery_staff.drop_freelancer_items | foms/services/schedule_recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/creation.py → order_create.create_order | foms/services/security/channel_order/creation.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/creation.py → order_mutation_policy.normalize_team | foms/services/security/channel_order/creation.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → erp_policy_constants.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → erp_policy_constants.STAGE_LABELS | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_deduction_service.py → revision.execute_order_mutation | foms/services/settlement_deduction_service.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_deduction_service.py → revision.lock_order_row | foms/services/settlement_deduction_service.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_products.py → erp_policy_constants.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/services/settlement_products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → erp_policy_constants.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/share_consult.py → manager_names.order_manager_label | foms/services/share_consult.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → order_date_sync._normalize_date_str | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → order_field_change_writer.record_field_changes | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → revision.execute_order_mutation | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → structured_diff.diff_structured | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/balance_badge.py → order_mutation_policy.normalize_team | foms/services/shipment/balance_badge.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/day_load.py → schedule_row_kind.row_is_as | foms/services/shipment/day_load.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_load.py → schedule_row_kind.row_is_as | foms/services/shipment/item_load.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_workers.py → structured_item_uid.ITEM_UID_KEY | foms/services/shipment/item_workers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_workers.py → structured_item_uid.item_uid_of | foms/services/shipment/item_workers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/load_line.py → schedule_row_kind.row_is_as | foms/services/shipment/load_line.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/load_line.py → stage_override.STAGE_FORWARD_RANK | foms/services/shipment/load_line.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_access.py → order_mutation_policy.team_has_capability | foms/services/shipment/packing_access.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/phone_rows.py → schedule_row_kind.row_as_keeps_units | foms/services/shipment/phone_rows.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/phone_rows.py → schedule_row_kind.row_as_visit_too | foms/services/shipment/phone_rows.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/phone_rows.py → schedule_row_kind.row_is_as | foms/services/shipment/phone_rows.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/phone_scope.py → order_mutation_policy.normalize_team | foms/services/shipment/phone_scope.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/phone_scope.py → order_mutation_policy.team_has_capability | foms/services/shipment/phone_scope.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → erp_policy_constants.STAGE_LABELS | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → schedule_row_kind.row_is_as | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → stage_override.STAGE_FORWARD_RANK | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/remake_board.py → orders.remake_state | foms/services/shipment/remake_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/separate_install.py → schedule_row_kind.ROW_DAY_ATTR | foms/services/shipment/separate_install.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/separate_install.py → schedule_row_kind.row_is_as | foms/services/shipment/separate_install.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/tablet_day_sheet.py → schedule_row_kind.row_as_keeps_units | foms/services/shipment/tablet_day_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/tablet_day_sheet.py → schedule_row_kind.row_as_visit_too | foms/services/shipment/tablet_day_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/tablet_day_sheet.py → schedule_row_kind.row_is_as | foms/services/shipment/tablet_day_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/writer.py → structured_data_readers.strip_worker_name_digits | foms/services/shipment/writer.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.ROW_AS_KEEPS_UNITS_ATTR | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.ROW_AS_VISIT_TEXT_ATTR | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.ROW_AS_VISIT_TOO_ATTR | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.ROW_DAY_ATTR | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.ROW_IS_AS_ATTR | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.SHIPMENT_OPEN_STAGE_CODES | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.as_hides_main_flow | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.as_visit_text | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.is_as_status | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.row_is_as | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → schedule_row_kind.row_kind | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_helpers.py → erp_order_flags.is_erp_order_record | foms/services/shipment_dashboard_helpers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_helpers.py → order_date_sync._normalize_date_str | foms/services/shipment_dashboard_helpers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_read_model.py → schedule_row_kind.SHIPMENT_OPEN_STAGE_CODES | foms/services/shipment_read_model.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_read_model.py → schedule_row_kind.as_hides_main_flow | foms/services/shipment_read_model.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_read_model.py → schedule_row_kind.is_as_status | foms/services/shipment_read_model.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_read_model.py → schedule_row_kind.row_kind | foms/services/shipment_read_model.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_reference.py → structured_data_readers.strip_worker_name_digits | foms/services/shipment_reference.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/wdcalculator/freelancer_estimates.py → freelancer_orders.freelancer_can_access_order | foms/services/wdcalculator/freelancer_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → assignment.set_sales_assignee | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → order_mutation_policy.normalize_team | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → revision.RevisionError | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → soft_delete.read_order_trash | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → soft_delete.soft_delete_order | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sent_unregistered_drafts.py → erp_order_draft._enqueue_draft_attachment_cleanup | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sent_unregistered_drafts.py → order_draft_service.has_send_history_clause | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/storage.py → order_field_change_writer.record_field_changes | foms/web/admin/storage.py | 파일 · 공유 링크 | 뺌: 수납장 주문 현황 화면 | 빼기로 하심(2026-12-25) |
| foms/web/admin/storage.py → order_mutation_policy.Decision | foms/web/admin/storage.py | 파일 · 공유 링크 | 뺌: 수납장 주문 현황 화면 | 빼기로 하심(2026-12-25) |
| foms/web/admin/storage.py → order_mutation_policy.POLICY_REGISTRY | foms/web/admin/storage.py | 파일 · 공유 링크 | 뺌: 수납장 주문 현황 화면 | 빼기로 하심(2026-12-25) |
| foms/web/admin/storage.py → order_mutation_policy.evaluate_policy | foms/web/admin/storage.py | 파일 · 공유 링크 | 뺌: 수납장 주문 현황 화면 | 빼기로 하심(2026-12-25) |
| foms/web/admin/storage.py → revision.RevisionError | foms/web/admin/storage.py | 파일 · 공유 링크 | 뺌: 수납장 주문 현황 화면 | 빼기로 하심(2026-12-25) |
| foms/web/admin/storage.py → revision.execute_order_mutation | foms/web/admin/storage.py | 파일 · 공유 링크 | 뺌: 수납장 주문 현황 화면 | 빼기로 하심(2026-12-25) |
| foms/web/admin/storage.py → status_constants.CABINET_STATUS | foms/web/admin/storage.py | 파일 · 공유 링크 | 뺌: 수납장 주문 현황 화면 | 빼기로 하심(2026-12-25) |
| foms/web/admin/storage.py → status_constants.STATUS | foms/web/admin/storage.py | 파일 · 공유 링크 | 뺌: 수납장 주문 현황 화면 | 빼기로 하심(2026-12-25) |
| foms/web/brain.py → access.actions_viewer | foms/web/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/brain.py → views.decidable_count | foms/web/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → schedule_row_kind.as_hides_main_flow | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → schedule_row_kind.is_as_status | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → team_labels.TEAM_LABELS | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/wizard.py → erp_policy_permissions.can_set_sheet_factory | foms/web/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/wizard.py → state_axes.read_main_stage | foms/web/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_product_items.build_product_items_for_order | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_policy_permissions.can_set_sheet_factory | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → manager_names.manager_label_from_parties | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → order_mutation_policy.POLICY_REGISTRY | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → order_mutation_policy.evaluate_policy | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → state_axes.erp_row_is_on_hold | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → state_axes.read_main_stage | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → orders.remake_state | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → erp_policy_permissions.get_assignee_ids | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → manager_names.manager_label_from_parties | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → order_mutation_policy.normalize_team | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_mobile_order_display.build_mobile_queue_batch_context | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_mobile_order_display.build_mobile_queue_order_row | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_mobile_order_display.stage_badge_label | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_mobile_order_display.stage_badge_modifier | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → orders.regional_auto_share | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → complete_path_policy.build_complete_ctas | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → manager_names.order_manager_match_names | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → order_flag_permissions.can_toggle_order_flags | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → order_mutation_policy.POLICY_REGISTRY | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → order_mutation_policy.evaluate_policy | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → sales_delivery_map.build_sales_delivery_by_ref | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → sales_delivery_staff.assignable_manager_names | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → state_axes.read_main_stage | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → status_constants.METRO_BOARD_STATUS | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → status_constants.SELF_BOARD_STATUS | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → status_constants.STATUS | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → registry.ACTIONS | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → registry.REJECT_CODES | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → registry.REJECT_LABELS | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → views.NOTICE_HEAD | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → views.open_for_orders | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → views.quick_view | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_mobile_order_display.batch_resolve_queue_attachment_preview_items | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_mobile_order_display.build_mobile_queue_batch_context | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_mobile_order_display.build_mobile_queue_order_row | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_order_deeplink.resolve_edit_return_back_endpoint | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_order_flags.is_erp_order_record | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → order_draft_service.count_open_drafts | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → order_timeline_v3.load_order_timeline | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → board_state_display.production_run_ids_for | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → mobile_delete_guard.build_mobile_delete_context | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → status_constants.BULK_ACTION_STATUS | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → team_labels.TEAM_LABELS | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_mobile_order_display.build_mobile_queue_batch_context | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_mobile_order_display.build_mobile_queue_order_row | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_order_flags.is_erp_order_record | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_product_items.build_product_items_for_orders | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → status_constants.STATUS | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → order_mutation_policy.user_can_read_order | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → order_mutation_policy.user_can_read_order | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/sales_commission.py → order_mutation_policy.normalize_team | foms/web/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/sales_commission.py → order_mutation_policy.user_can_read_order | foms/web/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → schedule_row_kind.row_is_as | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → erp_mobile_order_display.MobileQueueBatchContext | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → erp_mobile_order_display.batch_resolve_queue_attachment_preview_items | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → erp_mobile_order_display.build_mobile_queue_order_row | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → erp_mobile_order_display.drawing_attachment_counts | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → board_state_display.production_run_ids_for | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → manager_names.normalize_name_list | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → order_mutation_policy.normalize_team | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → schedule_row_kind.ROW_DAY_ATTR | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → schedule_row_kind.row_as_visit_too | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| models.py → state_axes.derive_as_axis_status | models.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/erp_actions_expire.py → lifecycle.expire_due | tools/cron/erp_actions_expire.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/erp_actions_expire.py → lifecycle.reconcile | tools/cron/erp_actions_expire.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/apply_delete_retention.py → delete_retention.DeleteRetentionError | tools/ops/apply_delete_retention.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/apply_delete_retention.py → delete_retention.apply_delete_retention | tools/ops/apply_delete_retention.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_erp_flat_columns.py → erp_flat_artifact.write_audit_artifact | tools/ops/audit_erp_flat_columns.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_axis_status.py → state_axes.derive_as_axis_status | tools/ops/backfill_as_axis_status.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → orders.erp_flat_audit | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → erp_flat_artifact.load_audit_artifact | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → erp_flat_backfill.ApplyAuthorizationError | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → erp_flat_backfill.count_flat_drift | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → erp_flat_backfill.resolve_apply_mode | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → erp_flat_backfill.run_backfill | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_geocode_missing.py → tasks.geocode_order_address | tools/ops/backfill_geocode_missing.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_draft_flag_invariant.py → draft_guard.hidden_draft_shape_filter | tools/ops/check_draft_flag_invariant.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_completed_logistics.py → order_transition_service.TransitionError | tools/ops/close_completed_logistics.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_completed_logistics.py → revision.RevisionError | tools/ops/close_completed_logistics.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_completed_logistics.py → state_axes.read_logistics | tools/ops/close_completed_logistics.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_completed_logistics.py → state_axes.read_main_stage | tools/ops/close_completed_logistics.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → order_transition_service.TransitionError | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → revision.RevisionError | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → state_axes.read_as_status | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → state_axes.read_hold | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → state_axes.read_main_stage | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/exclude_blank_drawing_sheets.py → orders.drawing_blank_cleanup | tools/ops/exclude_blank_drawing_sheets.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/feature_list.py → order_mutation_policy.policy_id_for_endpoint | tools/qa/feature_list.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (67)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/fragment.py → templates/orders/partials/order_detail_split_panel.html | foms/api/fragment.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/fragment.py → templates/orders/partials/order_timeline_sheet_body.html | foms/api/fragment.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/security_headers.py → static/js/orders/foms-call-log.js | foms/platform/security_headers.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_scope.py → static/js/foms/urgent-call-order.js | foms/services/auth/freelancer_scope.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_scope.py → static/js/orders/erp-spec-calc.js | foms/services/auth/freelancer_scope.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/orders/index.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → templates/orders/index.html | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_split_view.py → templates/orders/layout.html | foms/services/foms_split_view.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/gnav_contract.py → templates/orders/gnav_swap_shell.html | foms/services/gnav_contract.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/gnav_contract.py → templates/orders/layout.html | foms/services/gnav_contract.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → templates/orders/label.html | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → templates/orders/mobile_order_detail.html | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/contexts/orders/dashboard-grid.css → templates/orders/layout.html | static/css/contexts/orders/dashboard-grid.css | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/construction/dashboard.js → static/js/foms/order-items-md.js | static/js/construction/dashboard.js | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/orders/dashboard/erp-dashboard-detail-dom.js → static/js/foms/order-items-md.js | static/js/orders/dashboard/erp-dashboard-detail-dom.js | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/change_reasons.html → static/js/orders/change-reason-stats.js | templates/admin/change_reasons.html | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → static/js/orders/order-detail-fragment.js | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/filters_grid.html → templates/orders/partials/sort_header_macro.html | templates/construction/partials/filters_grid.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/styles.html → static/css/components/foms-order-items-md.css | templates/construction/partials/styles.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_option_fill.html → static/js/orders/erp-spec-picker.js | templates/cs/partner_option_fill.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_statement_edit.html → static/js/orders/erp-spec-picker.js | templates/cs/partner_statement_edit.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_detail_body.html → static/js/orders/erp-spec-picker.js | templates/drawing/partials/workbench_detail_body.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/installer_pay/my_statement.html → templates/orders/layout.html | templates/installer_pay/my_statement.html | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/metropolitan_dashboard.html → static/js/orders/erp-stage-override.js | templates/measurement/metropolitan_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/metropolitan_dashboard.html → templates/orders/partials/erp_stage_override_modal.html | templates/measurement/metropolitan_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_main.html → templates/orders/partials/deposit_coin_badge.html | templates/measurement/partials/dashboard_main.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → static/js/orders/erp-stage-override.js | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → templates/orders/partials/erp_stage_override_modal.html | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/notices/list.html → templates/orders/layout.html | templates/notices/list.html | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/dashboard.html → templates/orders/layout.html | templates/orders/dashboard.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/history_dashboard.html → templates/orders/layout.html | templates/orders/history_dashboard.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_grid.html → templates/orders/partials/deposit_coin_badge.html | templates/orders/partials/dashboard_grid.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_grid.html → templates/orders/partials/sort_header_macro.html | templates/orders/partials/dashboard_grid.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/js/orders/erp-stage-override.js | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/js/orders/foms-call-filter.js | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/js/orders/foms-call-log.js | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → templates/orders/partials/erp_stage_override_modal.html | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_mobile_tower.html → templates/orders/partials/draft_resume_bar.html | templates/orders/partials/dashboard_mobile_tower.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_mobile_v2_body.html → templates/orders/partials/call_log_sheet.html | templates/orders/partials/dashboard_mobile_v2_body.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_mobile_v2_body.html → templates/orders/partials/draft_resume_bar.html | templates/orders/partials/dashboard_mobile_v2_body.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_mobile_v2_body.html → templates/orders/partials/risk_frame.html | templates/orders/partials/dashboard_mobile_v2_body.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_styles.html → static/css/components/foms-order-items-md.css | templates/orders/partials/dashboard_styles.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/tablet_dashboard_sheet.html → templates/orders/partials/tablet_sheet_ai_proposal.html | templates/orders/partials/tablet_dashboard_sheet.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/tablet_workqueue_grid.html → templates/orders/partials/sort_header_macro.html | templates/orders/partials/tablet_workqueue_grid.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → templates/orders/layout.html | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/08-order-list-page.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/css/components/foms-order-timeline.css | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/js/foms/foms-order-timeline-sheet.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_order_detail_fragment.html → static/css/orders/erp-wdc-split.css | templates/partials/shared/foms_order_detail_fragment.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_order_detail_fragment.html → templates/orders/partials/edit_order_body.html | templates/partials/shared/foms_order_detail_fragment.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_order_detail_fragment.html → templates/orders/partials/erp_order_js.html | templates/partials/shared/foms_order_detail_fragment.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/erp-dashboard-entry.html → static/js/orders/order-detail-fragment.js | templates/partials/shared/js_chains/erp-dashboard-entry.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → templates/orders/layout.html | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/order-items-md.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/urgent-call-order.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/orders/order-change-reason.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/orders/order-delete-reason.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → templates/my_tasks/shell.html | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/new_order.html → static/css/orders/erp-items-master-detail.css | templates/partner/new_order.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/new_order.html → static/css/orders/erp-spec-calc.css | templates/partner/new_order.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/new_order.html → static/js/orders/erp-spec-picker.js | templates/partner/new_order.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/order_detail.html → static/css/orders/erp-items-master-detail.css | templates/partner/order_detail.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/order_detail.html → static/css/orders/erp-spec-calc.css | templates/partner/order_detail.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/order_detail.html → static/js/orders/erp-spec-picker.js | templates/partner/order_detail.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/sales_commission/my_commission.html → templates/orders/layout.html | templates/sales_commission/my_commission.html | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/orderer_logos_tab.html → static/css/components/foms-orderer-logos.css | templates/shipment/partials/orderer_logos_tab.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/wdcalculator/calculator.html → static/css/orders/erp-wdc-split.css | templates/wdcalculator/calculator.html | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 화면 요소 (478)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-order-timeline-sheet.js <div> data-foms-tl-sheet-loading 불러오는 중 | static/js/foms/foms-order-timeline-sheet.js:29 |  | templates/order_detail/erp_mobile_order_timeline_sheet.html, frontend/order_detail/mobile/timeline.ts |  |
| order-items-md.js <button> data-od-nav=-1 이전 제품 | static/js/foms/order-items-md.js:50 | type=button | frontend/order_edit/items/view.ts |  |
| order-items-md.js <button> data-od-nav=1 다음 제품 | static/js/foms/order-items-md.js:52 | type=button | frontend/order_edit/items/view.ts |  |
| order-items-md.js <button> data-od-rail-index= + idx + ' + ' | static/js/foms/order-items-md.js:64 | type=button | frontend/order_edit/items/view.ts |  |
| urgent-call-order.js <button> data-foms-urgent-order-hit | static/js/foms/urgent-call-order.js:90 |  | frontend/order_detail/mobile/urgent-call.ts |  |
| erp-date-multi.js <button> class=erp-fp-clear-btn 지우기 | static/js/orders/erp-date-multi.js:46 |  | frontend/order_edit/fields/date-multi.ts |  |
| erp-date-multi.js <button> class=erp-fp-done-btn | static/js/orders/erp-date-multi.js:54 |  | frontend/order_edit/fields/date-multi.ts |  |
| erp-date-multi.js <div> class= | static/js/orders/erp-date-multi.js:103 |  | frontend/order_edit/fields/date-multi-view.ts (buildView) |  |
| erp-discount-items.js <input> class= | static/js/orders/erp-discount-items.js:88, static/js/orders/erp-discount-items.js:97, static/js/orders/erp-discount-items.js:114, static/js/orders/erp-discount-items.js:137 |  | frontend/order_edit/fields/discounts.ts (bindExprInput) |  |
| erp-discount-items.js <input> aria-label=할인 이름 할인 이름 | static/js/orders/erp-discount-items.js:107 |  | frontend/order_edit/fields/discounts.ts |  |
| erp-discount-items.js <input> aria-label=할인 금액 할인 금액 | static/js/orders/erp-discount-items.js:116 |  | frontend/order_edit/fields/discounts.ts |  |
| erp-discount-items.js <button> aria-label=이 할인 지우기 × | static/js/orders/erp-discount-items.js:126 |  | frontend/order_edit/fields/discounts.ts (buildRow) |  |
| erp-items-master-detail.js <div> class=rail-item | static/js/orders/erp-items-master-detail.js:161 |  | frontend/order_edit/items/master.ts, frontend/order_edit/items/view.ts |  |
| erp-items-master-detail.js <input> class= | static/js/orders/erp-items-master-detail.js:259 |  | frontend/order_edit/items/master.ts (erp-md-rail-search) |  |
| erp-name-chips.js <input> class= | static/js/orders/erp-name-chips.js:66, static/js/orders/erp-name-chips.js:185 |  | frontend/order_edit/fields/name-chips.ts (bindEntry) |  |
| erp-name-chips.js <input> id | static/js/orders/erp-name-chips.js:82 |  | frontend/order_edit/fields/name-chips.ts (createEntry) |  |
| erp-name-chips.js <button> class=foms-name-chips__remove × | static/js/orders/erp-name-chips.js:126 |  | frontend/order_edit/fields/name-chips.ts |  |
| erp-order-autosave.js <input> class= | static/js/orders/erp-order-autosave.js:534 |  | frontend/order_edit/autosave/restore.ts (bindInputs) |  |
| erp-order-cohort.js <div> id=erp-cohort-freeze-banner 화면 방향이 바뀌었습니다. | static/js/orders/erp-order-cohort.js:74 |  | frontend/order_edit/autosave/cohort.ts |  |
| erp-send-trace.js <button> data-erp-send-trace-toggle=1 | static/js/orders/erp-send-trace.js:220 |  | frontend/order_edit/fields/send-trace.ts |  |
| erp-spec-calc.js <button> class=erp-calc-trigger | static/js/orders/erp-spec-calc.js:168 |  | frontend/order_edit/items/calc-fields.ts |  |
| erp-spec-calc.js <input> class= | static/js/orders/erp-spec-calc.js:277, static/js/orders/erp-spec-calc.js:411, static/js/orders/erp-spec-calc.js:439, static/js/orders/erp-spec-calc.js:505, static/js/orders/erp-spec-calc.js:514 |  | frontend/order_edit/items/calc-fields.ts (setTextControl), frontend/order_edit/items/calc.ts (_bindRow) |  |
| erp-spec-picker.js <div> class=wd-cat-panel | static/js/orders/erp-spec-picker.js:37 |  | frontend/order_edit/items/pick-one.ts |  |
| erp-spec-picker.js <button> aria-label=닫기 \u2715 | static/js/orders/erp-spec-picker.js:46, static/js/orders/erp-spec-picker.js:270 |  | frontend/order_edit/items/pick-one.ts (wd-cat-panel__close), frontend/order_edit/items/pick-many.ts (wd-madd-panel__close) |  |
| erp-spec-picker.js <button> class=wd-cat-opt | static/js/orders/erp-spec-picker.js:78 |  | frontend/order_edit/items/picker-place.ts |  |
| erp-spec-picker.js <button> class=wd-cat-group__head | static/js/orders/erp-spec-picker.js:217 |  | frontend/order_edit/items/pick-one.ts |  |
| erp-spec-picker.js <div> class=wd-madd-panel | static/js/orders/erp-spec-picker.js:261 |  | frontend/order_edit/items/pick-many.ts |  |
| erp-spec-picker.js <input> class=wd-madd-search-input | static/js/orders/erp-spec-picker.js:281 |  | frontend/order_edit/items/pick-many.ts |  |
| erp-spec-picker.js <input> class= | static/js/orders/erp-spec-picker.js:285 |  | frontend/order_edit/items/pick-many.ts (wd-madd-search-input) |  |
| erp-spec-picker.js <button> class=wd-madd-btn wd-madd-btn--primary | static/js/orders/erp-spec-picker.js:293 |  | frontend/order_edit/items/pick-many.ts |  |
| erp-spec-picker.js <label> data-search | static/js/orders/erp-spec-picker.js:315 |  | frontend/order_edit/items/pick-many.ts |  |
| erp-spec-picker.js <input> class=wd-madd-opt__cb | static/js/orders/erp-spec-picker.js:318 |  | frontend/order_edit/items/pick-many.ts |  |
| erp-spec-picker.js <button> class=wd-madd-group__head | static/js/orders/erp-spec-picker.js:358 |  | frontend/order_edit/items/pick-many.ts |  |
| erp-wdc-split.js <input> class= | static/js/orders/erp-wdc-split.js:96 |  | frontend/order_edit/items/wdc-split.ts (splitWhenReady) |  |
| order-change-reason.js <button> class=foms-reason-choice | static/js/orders/order-change-reason.js:91 |  | frontend/order_changes/history/reason.ts |  |
| order-change-reason.js <div> class=foms-reason-modal | static/js/orders/order-change-reason.js:113 |  | frontend/order_changes/history/reason.ts |  |
| order-change-reason.js <input> class=foms-reason-note 기타 사유를 적고 Enter 를 눌러주세요. | static/js/orders/order-change-reason.js:135 |  | frontend/order_changes/history/reason.ts |  |
| order-change-reason.js <button> class=foms-reason-later | static/js/orders/order-change-reason.js:164 |  | frontend/order_changes/history/reason.ts |  |
| order-change-reason.js <button> class=foms-reason-later 닫기 | static/js/orders/order-change-reason.js:201 |  | frontend/order_changes/history/reason.ts |  |
| order-delete-reason.js <form> class= | static/js/orders/order-delete-reason.js:18 |  | 없앰: 도구가 getAttribute('form') 을 입력 틀로 잘못 뽑음 | 없앰 |
| order-delete-reason.js <input> class= | static/js/orders/order-delete-reason.js:42 |  | frontend/order_trash/page/delete-reason.ts (setHidden) |  |
| order-detail-fragment.js <div> class=dw-attach-thumb | static/js/orders/order-detail-fragment.js:55 | onclick=openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index)) | frontend/order_edit/autosave/detail-item-files.ts |  |
| order-detail-fragment.js <div> class=dw-attach-thumb d-flex align-items-center justify-content-center bg-light text-secondary | static/js/orders/order-detail-fragment.js:61 | onclick= + onclickModal + | frontend/order_edit/autosave/detail-item-files.ts |  |
| add_order.html <button> id=tab-legacy | templates/orders/add_order.html:14 | type=button | templates/order_new/add_order.html |  |
| add_order.html <button> id=erp-order-tab | templates/orders/add_order.html:20 | type=button | templates/order_new/add_order.html, templates/order_edit/edit_tabs.html |  |
| add_order.html <form> id=addOrderForm | templates/orders/add_order.html:30 |  | templates/order_new/add_order.html |  |
| add_order.html <input> name=create_mode | templates/orders/add_order.html:31 | type=hidden | templates/order_new/add_order.html |  |
| add_order.html <input> id=received_date | templates/orders/add_order.html:36 | type=date | templates/order_new/add/plain_basic.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=received_time | templates/orders/add_order.html:41 | type=time | templates/order_new/add/plain_basic.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <select> id=status | templates/orders/add_order.html:46 |  | templates/order_new/add/plain_basic.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=customer_name | templates/orders/add_order.html:59 | type=text | templates/order_new/add/plain_basic.html, frontend/order_edit/page/estimate-search.ts 등 4곳 |  |
| add_order.html <input> id=manual_phone_input | templates/orders/add_order.html:67 | type=checkbox | templates/order_new/add/plain_basic.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=phone | templates/orders/add_order.html:74 | type=tel | templates/order_new/add/plain_basic.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <textarea> id=address | templates/orders/add_order.html:83 |  | templates/order_new/add/plain_basic.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=product | templates/orders/add_order.html:91 | type=text | templates/order_new/add/plain_basic.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <select> id=option_type | templates/orders/add_order.html:97 |  | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <textarea> id=options_online 실측일 : 시 간 : 고객명 : 발주사 : 라홈 시공일 : 상담 주 소 | templates/orders/add_order.html:105 |  | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <button> id=clear_direct_options_btn 모두 삭제 | templates/orders/add_order.html:136 | type=button | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <button> id=restore_direct_options_btn 복구 | templates/orders/add_order.html:138 | type=button | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=direct_product_name | templates/orders/add_order.html:145 | type=text | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=direct_standard | templates/orders/add_order.html:150 | type=text | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=direct_internal | templates/orders/add_order.html:155 | type=text | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=direct_color | templates/orders/add_order.html:162 | type=text | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=direct_option_detail | templates/orders/add_order.html:167 | type=text | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=direct_handle | templates/orders/add_order.html:172 | type=text | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=direct_misc | templates/orders/add_order.html:179 | type=text | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <textarea> id=direct_quote | templates/orders/add_order.html:185 |  | templates/order_new/add/plain_options.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=payment_amount | templates/orders/add_order.html:192 | type=text | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <textarea> id=notes | templates/orders/add_order.html:198 |  | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=measurement_date | templates/orders/add_order.html:206 | type=date | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <select> id=measurement_time_select | templates/orders/add_order.html:211 |  | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=measurement_time | templates/orders/add_order.html:218 | type=text | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=scheduled_date | templates/orders/add_order.html:224 | type=date | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=completion_date | templates/orders/add_order.html:231 | type=date | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=as_received_date | templates/orders/add_order.html:236 | type=date | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=as_completed_date | templates/orders/add_order.html:241 | type=date | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=manager_name | templates/orders/add_order.html:247 | type=text | templates/order_new/add/plain_schedule.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=is_regional | templates/orders/add_order.html:260 | type=checkbox | templates/order_new/add/plain_regional.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=is_self_measurement | templates/orders/add_order.html:268 | type=checkbox | templates/order_new/add/plain_regional.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <input> id=is_cabinet | templates/orders/add_order.html:276 | type=checkbox | templates/order_new/add/plain_regional.html, templates/order_edit/plain_order_form.html |  |
| add_order.html <select> id=construction_type | templates/orders/add_order.html:295 |  | templates/order_new/add/plain_regional.html, templates/order_edit/regional_progress.html |  |
| add_order.html <input> id=measurement_completed | templates/orders/add_order.html:307 | type=checkbox | templates/order_new/add/plain_regional.html, templates/order_edit/regional_progress.html |  |
| add_order.html <input> id=regional_sales_order_upload | templates/orders/add_order.html:315 | type=checkbox | templates/order_new/add/plain_regional.html, templates/order_edit/regional_progress.html |  |
| add_order.html <input> id=regional_blueprint_sent | templates/orders/add_order.html:323 | type=checkbox | templates/order_new/add/plain_regional.html, templates/order_edit/regional_progress.html |  |
| add_order.html <input> id=regional_order_upload | templates/orders/add_order.html:333 | type=checkbox | templates/order_new/add/plain_regional.html, templates/order_edit/regional_progress.html |  |
| add_order.html <input> id=regional_cargo_sent | templates/orders/add_order.html:342 | type=checkbox | templates/order_new/add/plain_regional.html, templates/order_edit/regional_progress.html |  |
| add_order.html <input> id=regional_construction_info_sent | templates/orders/add_order.html:349 | type=checkbox | templates/order_new/add/plain_regional.html, templates/order_edit/regional_progress.html |  |
| add_order.html <a> href={{ url_for('order_pages.index') }} 취소 | templates/orders/add_order.html:364 |  | templates/order_new/add_order.html |  |
| add_order.html <button> class=btn btn-primary 기존 주문 추가 | templates/orders/add_order.html:365 | type=submit | templates/order_new/add_order.html, frontend/order_changes/history/restore.ts 등 19곳 |  |
| edit_order.html <button> data-estimate-id=${estimate.id} 매칭 해제 | templates/orders/edit_order.html:583 |  | frontend/order_edit/page/estimate-search.ts, frontend/order_edit/page/matched-estimate-card.ts |  |
| edit_order.html <button> data-estimate-id=${estimate.id} 견적 수정 | templates/orders/edit_order.html:588 |  | frontend/order_edit/page/estimate-search.ts, frontend/order_edit/page/matched-estimate-card.ts |  |
| edit_order.html <button> data-estimate-id=${estimate.id} | templates/orders/edit_order.html:933 |  | frontend/order_edit/page/estimate-search.ts, frontend/order_edit/page/matched-estimate-card.ts |  |
| index.html <a> href={{ url_for('admin.naver_ingest_triage') }} 확인하기 | templates/orders/index.html:624 |  | templates/order_list/index.html |  |
| index.html <a> href={{ url_for('order_pages.add_order') }} | templates/orders/index.html:638 |  | templates/order_list/index.html |  |
| index.html <form> id=main-filter-form | templates/orders/index.html:646 |  | templates/order_list/index.html |  |
| index.html <select> id=bulk-action | templates/orders/index.html:655 |  | templates/order_list/toolbar.html |  |
| index.html <select> id=status-select | templates/orders/index.html:666 |  | templates/order_list/toolbar.html |  |
| index.html <input> id=measurement-date-input | templates/orders/index.html:672 | type=date | templates/order_list/toolbar.html |  |
| index.html <input> id=manager-name-input | templates/orders/index.html:674 | type=text | templates/order_list/toolbar.html |  |
| index.html <button> id=bulk-action-btn | templates/orders/index.html:676 | type=submit | templates/order_list/toolbar.html |  |
| index.html <input> id=order-search-input | templates/orders/index.html:686 | type=text | templates/order_list/toolbar.html |  |
| index.html <button> aria-label=전체 검색 전체 검색 | templates/orders/index.html:688 | type=submit | templates/order_list/toolbar.html |  |
| index.html <button> id=apply-column-filters-btn 필터 적용 | templates/orders/index.html:694 | type=button | templates/order_list/toolbar.html |  |
| index.html <a> href={{ url_for('order_pages.index', status=current_status, search=search_query) }} 초기화 | templates/orders/index.html:696 |  | templates/order_list/toolbar.html |  |
| index.html <form> id=bulk-action-form | templates/orders/index.html:702 |  | templates/order_list/index.html |  |
| index.html <input> id=select-all 전체 주문 선택 | templates/orders/index.html:709 | type=checkbox | templates/order_list/table_head.html |  |
| index.html <button> id=toggle-all-options 모든 옵션 토글 | templates/orders/index.html:738 | type=button | templates/order_list/table_head.html |  |
| index.html <button> id=toggle-all-notes 모든 비고 펼치기 또는 접기 | templates/orders/index.html:748 | type=button | templates/order_list/table_head.html |  |
| index.html <input> id | templates/orders/index.html:773, templates/orders/index.html:831 | type=checkbox | templates/order_list/table_head.html, templates/order_list/order_row.html |  |
| index.html <input> name=filter_received_date | templates/orders/index.html:776 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_received_time | templates/orders/index.html:779 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_customer_name | templates/orders/index.html:782 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_phone | templates/orders/index.html:785 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_address | templates/orders/index.html:788 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_product | templates/orders/index.html:791 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_options | templates/orders/index.html:794 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_notes | templates/orders/index.html:797 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_payment_amount | templates/orders/index.html:800 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_measurement_date | templates/orders/index.html:803 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_measurement_time | templates/orders/index.html:806 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_scheduled_date | templates/orders/index.html:809 | type=text | templates/order_list/table_head.html |  |
| index.html <input> name=filter_manager_name | templates/orders/index.html:812 | type=text | templates/order_list/table_head.html |  |
| index.html <select> name=filter_status | templates/orders/index.html:816 |  | templates/order_list/table_head.html |  |
| index.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id) }} aria-label=주문 {{ order.id }} 수정 주문 {{ order.id }} 수정 | templates/orders/index.html:849 |  | templates/order_list/index.html, frontend/order_changes/history/restore.ts 등 132곳 |  |
| index.html <button> data-foms-delete-reason={{ order.id }} 주문 {{ order.id }} 휴지통으로 이동 | templates/orders/index.html:861 | type=submit onclick=return confirm('이 주문을 휴지통으로 이동하시겠습니까?'); | templates/order_list/order_row.html |  |
| index.html <button> aria-label=옵션 상세 내용 보기 옵션 상세 내용 보기 | templates/orders/index.html:1000 | type=button | templates/order_list/options_cell.html |  |
| index.html <button> id 비고 상세 내용 보기 | templates/orders/index.html:1071 | type=button | templates/order_list/order_row.html |  |
| index.html <form> id=order-trash-move-form | templates/orders/index.html:1122 |  | templates/order_list/index.html |  |
| label.html <button> data-foms-label-print 인쇄 | templates/orders/label.html:21 | type=button | templates/order_detail/label.html |  |
| call_log_sheet.html <button> data-foms-call-log-close 닫기 | templates/orders/partials/call_log_sheet.html:16 | type=button | templates/order_rules/shared/call_log_sheet.html |  |
| call_log_sheet.html <form> data-foms-call-log-form | templates/orders/partials/call_log_sheet.html:24 |  | templates/order_rules/shared/call_log_sheet.html |  |
| call_log_sheet.html <input> name=call_result | templates/orders/partials/call_log_sheet.html:27, templates/orders/partials/call_log_sheet.html:31, templates/orders/partials/call_log_sheet.html:35, templates/orders/partials/call_log_sheet.html:39 | type=radio | templates/order_rules/shared/call_log_sheet.html |  |
| call_log_sheet.html <button> data-foms-call-log-mic 음성으로 메모 받아쓰기 | templates/orders/partials/call_log_sheet.html:46 | type=button | templates/order_rules/shared/call_log_sheet.html |  |
| call_log_sheet.html <textarea> name=call_memo | templates/orders/partials/call_log_sheet.html:56 |  | templates/order_rules/shared/call_log_sheet.html |  |
| call_log_sheet.html <button> data-foms-call-log-date-chip | templates/orders/partials/call_log_sheet.html:66, templates/orders/partials/call_log_sheet.html:71, templates/orders/partials/call_log_sheet.html:76 | type=button | templates/order_rules/shared/call_log_sheet.html |  |
| call_log_sheet.html <input> name=measurement_date | templates/orders/partials/call_log_sheet.html:82 | type=date | templates/order_rules/shared/call_log_sheet.html, templates/order_edit/plain_order_form.html 등 4곳 |  |
| call_log_sheet.html <button> data-foms-call-log-save 저장 | templates/orders/partials/call_log_sheet.html:85 | type=submit | templates/order_rules/shared/call_log_sheet.html |  |
| draft_resume_bar.html <button> id=foms-draft-resume-bar | templates/orders/partials/draft_resume_bar.html:9 | type=button | templates/order_rules/shared/draft_resume_bar.html |  |
| edit_order_body.html <input> name=referrer | templates/orders/partials/edit_order_body.html:11, templates/orders/partials/edit_order_body.html:111 | type=hidden | templates/order_edit/edit_order_body.html, templates/order_edit/plain_order_form.html |  |
| edit_order_body.html <button> id=erp-order-tab | templates/orders/partials/edit_order_body.html:37, templates/orders/partials/edit_order_body.html:75 | type=button | templates/order_edit/edit_tabs.html, templates/order_new/add_order.html |  |
| edit_order_body.html <button> id=calculator-tab | templates/orders/partials/edit_order_body.html:43, templates/orders/partials/edit_order_body.html:62 | type=button | templates/order_edit/edit_tabs.html |  |
| edit_order_body.html <button> id=erp-estimate-tab | templates/orders/partials/edit_order_body.html:49 | type=button | templates/order_edit/edit_tabs.html, templates/order_edit/erp_order_tab.html |  |
| edit_order_body.html <button> id=order-info-tab | templates/orders/partials/edit_order_body.html:56 | type=button | templates/order_edit/edit_tabs.html |  |
| edit_order_body.html <button> id=blueprint-tab | templates/orders/partials/edit_order_body.html:68 | type=button | templates/order_edit/edit_tabs.html |  |
| edit_order_body.html <button> id=change-history-tab | templates/orders/partials/edit_order_body.html:86 | type=button | templates/order_edit/edit_tabs.html |  |
| edit_order_body.html <button> id=erpWdcSplitToggle | templates/orders/partials/edit_order_body.html:93 | type=button | templates/order_edit/edit_tabs.html |  |
| edit_order_body.html <form> id=editOrderForm | templates/orders/partials/edit_order_body.html:108 |  | templates/order_edit/plain_order_form.html |  |
| edit_order_body.html <input> id=received_date | templates/orders/partials/edit_order_body.html:117 | type=date | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_basic.html |  |
| edit_order_body.html <input> id=received_time | templates/orders/partials/edit_order_body.html:122 | type=time | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_basic.html |  |
| edit_order_body.html <select> id=status | templates/orders/partials/edit_order_body.html:127 |  | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_basic.html |  |
| edit_order_body.html <input> id=customer_name | templates/orders/partials/edit_order_body.html:140 | type=text | frontend/order_edit/page/estimate-search.ts, frontend/order_edit/page/matched-estimate-card.ts 등 4곳 |  |
| edit_order_body.html <input> id=manual_phone_input | templates/orders/partials/edit_order_body.html:148 | type=checkbox | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_basic.html |  |
| edit_order_body.html <input> id=phone | templates/orders/partials/edit_order_body.html:155 | type=tel | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_basic.html |  |
| edit_order_body.html <input> id=address | templates/orders/partials/edit_order_body.html:162 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_basic.html |  |
| edit_order_body.html <input> id=product | templates/orders/partials/edit_order_body.html:168 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_basic.html |  |
| edit_order_body.html <select> id=option_type | templates/orders/partials/edit_order_body.html:174 |  | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <textarea> id=options_online {{ online_options }} | templates/orders/partials/edit_order_body.html:185 |  | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <button> id=clear_direct_options_btn 모두 삭제 | templates/orders/partials/edit_order_body.html:194 | type=button | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <button> id=restore_direct_options_btn 복구 | templates/orders/partials/edit_order_body.html:196 | type=button | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <input> id=direct_product_name | templates/orders/partials/edit_order_body.html:203 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <input> id=direct_standard | templates/orders/partials/edit_order_body.html:209 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <input> id=direct_internal | templates/orders/partials/edit_order_body.html:215 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <input> id=direct_color | templates/orders/partials/edit_order_body.html:223 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <input> id=direct_option_detail | templates/orders/partials/edit_order_body.html:228 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <input> id=direct_handle | templates/orders/partials/edit_order_body.html:234 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <input> id=direct_misc | templates/orders/partials/edit_order_body.html:241 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <textarea> id=direct_quote {{ direct_options.quote }} | templates/orders/partials/edit_order_body.html:247 |  | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_options.html |  |
| edit_order_body.html <input> id=payment_amount | templates/orders/partials/edit_order_body.html:254 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <textarea> id=notes {{ order.notes or '' }} | templates/orders/partials/edit_order_body.html:261 |  | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <input> id=measurement_date | templates/orders/partials/edit_order_body.html:269 | type=date | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <select> id=measurement_time_select | templates/orders/partials/edit_order_body.html:274 |  | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <input> id=measurement_time | templates/orders/partials/edit_order_body.html:281 | type=time | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <input> id=scheduled_date | templates/orders/partials/edit_order_body.html:288 | type=date | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <input> id=shipping_scheduled_date | templates/orders/partials/edit_order_body.html:293 | type=date | templates/order_edit/plain_order_form.html |  |
| edit_order_body.html <input> id=as_received_date | templates/orders/partials/edit_order_body.html:299 | type=date | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <input> id=completion_date | templates/orders/partials/edit_order_body.html:306 | type=date | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <input> id=as_completed_date | templates/orders/partials/edit_order_body.html:311 | type=date | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <input> id=manager_name | templates/orders/partials/edit_order_body.html:318 | type=text | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_schedule.html |  |
| edit_order_body.html <input> id=is_regional | templates/orders/partials/edit_order_body.html:332 | type=checkbox | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <input> id=is_self_measurement | templates/orders/partials/edit_order_body.html:340 | type=checkbox | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <input> id=is_cabinet | templates/orders/partials/edit_order_body.html:349 | type=checkbox | templates/order_edit/plain_order_form.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <input> id=measurement_completed | templates/orders/partials/edit_order_body.html:371 | type=checkbox | templates/order_edit/regional_progress.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <input> id=regional_sales_order_upload | templates/orders/partials/edit_order_body.html:380 | type=checkbox | templates/order_edit/regional_progress.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <input> id=regional_blueprint_sent | templates/orders/partials/edit_order_body.html:390 | type=checkbox | templates/order_edit/regional_progress.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <input> id=regional_order_upload | templates/orders/partials/edit_order_body.html:402 | type=checkbox | templates/order_edit/regional_progress.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <input> id=regional_cargo_sent | templates/orders/partials/edit_order_body.html:413 | type=checkbox | templates/order_edit/regional_progress.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <input> id=regional_construction_info_sent | templates/orders/partials/edit_order_body.html:424 | type=checkbox | templates/order_edit/regional_progress.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <select> id=construction_type | templates/orders/partials/edit_order_body.html:453 |  | templates/order_edit/regional_progress.html, templates/order_new/add/plain_regional.html |  |
| edit_order_body.html <input> name={{ key }} | templates/orders/partials/edit_order_body.html:469 | type=hidden | templates/order_edit/plain_order_form.html |  |
| edit_order_body.html <a> href={{ regional_missing_return or request.referrer or (url_for('order_pages.index', **preserved_args) if preserved_args else url_for('order_pages.index')) }} 취소 | templates/orders/partials/edit_order_body.html:474 |  | templates/order_edit/plain_order_form.html |  |
| edit_order_body.html <button> class=btn btn-primary 주문 수정 | templates/orders/partials/edit_order_body.html:476 | type=submit | templates/order_edit/plain_order_form.html, frontend/order_edit/panels/construction-only.ts 등 19곳 |  |
| edit_order_body.html <input> id=matchCustomerName | templates/orders/partials/edit_order_body.html:496 | type=text | templates/order_edit/edit_order_body.html |  |
| edit_order_body.html <button> id=searchEstimatesForMatchBtn | templates/orders/partials/edit_order_body.html:498 | type=button | templates/order_edit/edit_order_body.html |  |
| edit_order_body.html <div> class=border rounded p-4 text-center | templates/orders/partials/edit_order_body.html:522 | onclick=document.getElementById('blueprint-file-input').click() ondrop=handleBlueprintDrop(event) ondragover=event.preventDefault(); this.style.backgroundColor='#e9ecef'; ondragleave=event.preventDefault(); this.style.backgroundColor='#f8f9fa'; | templates/order_edit/blueprint_tab.html |  |
| edit_order_body.html <input> id=blueprint-file-input | templates/orders/partials/edit_order_body.html:531 | type=file onchange=handleBlueprintSelect(event) | templates/order_edit/blueprint_tab.html |  |
| edit_order_body.html <button> class=btn btn-sm btn-info me-2 도면 보기 | templates/orders/partials/edit_order_body.html:543 | onclick=if(typeof window.openBlueprintViewer === 'function') { window.openBlueprintViewer('{{ order.id }}'); } else { alert('도면 뷰어를 불러올 수 없습니다.'); } | templates/order_edit/blueprint_tab.html |  |
| edit_order_body.html <button> class=btn btn-sm btn-danger 도면 삭제 | templates/orders/partials/edit_order_body.html:548 | onclick=deleteBlueprint('{{ order.id }}') | templates/order_edit/blueprint_tab.html, frontend/order_edit/panels/as-drawing.ts |  |
| edit_order_body.html <img> id=blueprint-preview-img | templates/orders/partials/edit_order_body.html:554 | onclick=if(typeof window.openBlueprintViewer === 'function') { window.openBlueprintViewer('{{ order.id }}'); } else { alert('도면 뷰어를 불러올 수 없습니다.'); } | templates/order_edit/blueprint_tab.html |  |
| edit_order_body.html <form> class= 조상 없음 → 문서 한 묶음) 파싱 중 뒤 표면의 // checked 가 | templates/orders/partials/edit_order_body.html:606 |  | 없앰: 도구가 주석 속 글자를 요소로 잘못 뽑음 | 없앰 |
| edit_order_body.html <button> id=erpWdcSplitClose 닫기 | templates/orders/partials/edit_order_body.html:649 | type=button | templates/order_edit/edit_order_body.html |  |
| erp_order_tab.html <a> id=erp-draft-edit-link | templates/orders/partials/erp_order_tab.html:48 |  | templates/order_edit/order_tab/banners.html, templates/order_edit/order_tab_mobile/banners.html |  |
| erp_order_tab.html <button> id=erp-restore-resume | templates/orders/partials/erp_order_tab.html:62 | type=button | templates/order_edit/order_tab/banners.html, templates/order_edit/order_tab_mobile/banners.html |  |
| erp_order_tab.html <button> id=erp-restore-discard 버리기 | templates/orders/partials/erp_order_tab.html:65 | type=button | templates/order_edit/order_tab/banners.html, templates/order_edit/order_tab_mobile/banners.html |  |
| erp_order_tab.html <button> id=erp-form-tab | templates/orders/partials/erp_order_tab.html:87 | type=button | templates/order_edit/erp_order_tab.html |  |
| erp_order_tab.html <button> id=erp-estimate-tab | templates/orders/partials/erp_order_tab.html:93 | type=button | templates/order_edit/erp_order_tab.html, templates/order_edit/edit_tabs.html |  |
| erp_order_tab.html <input> id=erp-received-date | templates/orders/partials/erp_order_tab.html:117 | type=date | templates/order_edit/order_tab/intake.html, templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab.html <input> id=erp-received-time | templates/orders/partials/erp_order_tab.html:122 | type=time | templates/order_edit/order_tab/intake.html, templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab.html <input> id=erp-urgent-flag | templates/orders/partials/erp_order_tab.html:133 | type=checkbox | templates/order_edit/order_tab/intake.html, templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab.html <input> id=erp-self-measurement | templates/orders/partials/erp_order_tab.html:138 | type=checkbox | templates/order_edit/order_tab/intake.html, templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab.html <input> id=erp-regional-order | templates/orders/partials/erp_order_tab.html:145 | type=checkbox | templates/order_edit/order_tab/intake.html, templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab.html <input> id=erp-urgent-reason | templates/orders/partials/erp_order_tab.html:150 | type=text | templates/order_edit/order_tab/intake.html, templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab.html <select> id=erp-regional-construction-type | templates/orders/partials/erp_order_tab.html:154 |  | templates/order_edit/order_tab/intake.html, templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab.html <input> id=erp-partner-load-date | templates/orders/partials/erp_order_tab.html:163 | type=date | templates/order_edit/order_tab/intake.html, templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab.html <input> id=erp-customer-name | templates/orders/partials/erp_order_tab.html:169 | type=text | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/customer.html |  |
| erp_order_tab.html <input> id=erp-customer-phone | templates/orders/partials/erp_order_tab.html:174 | type=tel | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/customer.html |  |
| erp_order_tab.html <input> id=erp-manual-phone-input | templates/orders/partials/erp_order_tab.html:177 | type=checkbox | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/customer.html |  |
| erp_order_tab.html <button> data-bs-toggle=collapse | templates/orders/partials/erp_order_tab.html:181, templates/orders/partials/erp_order_tab.html:348, templates/orders/partials/erp_order_tab.html:362 | type=button | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab/schedule.html 등 8곳 |  |
| erp_order_tab.html <input> id=erp-phone-note | templates/orders/partials/erp_order_tab.html:187 | type=text | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/customer.html |  |
| erp_order_tab.html <input> id=erp-orderer-direct | templates/orders/partials/erp_order_tab.html:195 | type=checkbox | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <input> id=erp-factory2 | templates/orders/partials/erp_order_tab.html:200 | type=checkbox | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <select> id=erp-orderer-select | templates/orders/partials/erp_order_tab.html:204 |  | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <input> id=erp-orderer | templates/orders/partials/erp_order_tab.html:210 | type=text | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <input> id=erp-manager | templates/orders/partials/erp_order_tab.html:215 | type=text | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <input> id=erp-construction-workers | templates/orders/partials/erp_order_tab.html:229 | type=text | templates/order_edit/order_tab/people.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <button> data-erp-as-reregister-open AS 접수 수정 | templates/orders/partials/erp_order_tab.html:241 | type=button | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <button> data-erp-as-receive-open AS 접수 | templates/orders/partials/erp_order_tab.html:244 | type=button | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <select> id=erp-workflow-stage | templates/orders/partials/erp_order_tab.html:249 |  | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <button> data-erp-stage-override-open 역행·건너뛰기는 사유 확인 후 강제 변경 | templates/orders/partials/erp_order_tab.html:263 | type=button | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <select> id=erp-happy-call 해피콜 상태 | templates/orders/partials/erp_order_tab.html:278 |  | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <input> id=erp-notes | templates/orders/partials/erp_order_tab.html:283 | type=text | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab.html <button> id=erp-address-search-btn | templates/orders/partials/erp_order_tab.html:289 | type=button | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/customer.html |  |
| erp_order_tab.html <input> id=erp-address | templates/orders/partials/erp_order_tab.html:294 | type=text | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/customer.html |  |
| erp_order_tab.html <button> id=erp-collapse-address-note-btn | templates/orders/partials/erp_order_tab.html:296 | type=button | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/customer.html |  |
| erp_order_tab.html <input> id=erp-address-note | templates/orders/partials/erp_order_tab.html:303 | type=text | templates/order_edit/order_tab/stage_address.html, templates/order_edit/order_tab_mobile/customer.html |  |
| erp_order_tab.html <input> id=erp-measurement-date 클릭하거나 달력 아이콘을 누르면 날짜 선택 | templates/orders/partials/erp_order_tab.html:331 | type=text | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <button> id=erp-measurement-date-open 달력 열기 | templates/orders/partials/erp_order_tab.html:334 | type=button | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <input> id=erp-construction-date 클릭하거나 달력 아이콘을 누르면 날짜 선택 | templates/orders/partials/erp_order_tab.html:340 | type=text | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <button> id=erp-construction-date-open 달력 열기 | templates/orders/partials/erp_order_tab.html:343 | type=button | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <input> id=erp-measurement-note | templates/orders/partials/erp_order_tab.html:356 | type=text | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <input> id=erp-construction-note | templates/orders/partials/erp_order_tab.html:370 | type=text | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <select> id=erp-measurement-time-select | templates/orders/partials/erp_order_tab.html:377 |  | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <input> id=erp-measurement-time | templates/orders/partials/erp_order_tab.html:385 | type=text | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <select> id=erp-construction-time-select | templates/orders/partials/erp_order_tab.html:390 |  | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <input> id=erp-construction-time | templates/orders/partials/erp_order_tab.html:398 | type=text | templates/order_edit/order_tab/schedule.html, templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab.html <button> id=erp-md-rail-add-item + 항목 | templates/orders/partials/erp_order_tab.html:418 | type=button | templates/order_edit/order_tab/items.html |  |
| erp_order_tab.html <input> id=erp-md-rail-search 항목 검색 | templates/orders/partials/erp_order_tab.html:420 | type=search | templates/order_edit/order_tab/items.html |  |
| erp_order_tab.html <button> id=erp-md-rail-summary-btn 전체 항목 요약 | templates/orders/partials/erp_order_tab.html:428 | type=button | templates/order_edit/order_tab/items.html |  |
| erp_order_tab.html <button> id=erp-md-btn-prev ◀ 이전 | templates/orders/partials/erp_order_tab.html:443 | type=button | templates/order_edit/order_tab/items.html |  |
| erp_order_tab.html <button> id=erp-md-btn-next 다음 항목 ▶ | templates/orders/partials/erp_order_tab.html:444 | type=button | templates/order_edit/order_tab/items.html |  |
| erp_order_tab.html <button> id=erp-save-btn | templates/orders/partials/erp_order_tab.html:451 | type=button | templates/order_edit/order_tab/items.html, templates/order_edit/order_tab_mobile/action_bar.html |  |
| erp_order_tab.html <button> id=erp-add-item-btn | templates/orders/partials/erp_order_tab.html:454 | type=button | templates/order_edit/order_tab/items.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <button> data-payment-type=deposit 예약금 확인 상태(변경 권한 없음) | templates/orders/partials/erp_order_tab.html:466 | type=button onclick=window.erpTogglePayment(this, 'deposit') | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <button> id=erp-coupon-icon 쿠폰 내역 보기 | templates/orders/partials/erp_order_tab.html:469 | type=button | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <input> id=erp-deposit-amount 숫자 입력 시 1,000단위 쉼표가 적용됩니다. | templates/orders/partials/erp_order_tab.html:472 | type=text | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <input> id=erp-free-input-text 항목명 등 자유 텍스트 | templates/orders/partials/erp_order_tab.html:479 | type=text | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html 등 3곳 |  |
| erp_order_tab.html <input> id=erp-free-input-amount 금액. 총 견적·잔금에 합산됩니다. | templates/orders/partials/erp_order_tab.html:480 | type=text | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html 등 3곳 |  |
| erp_order_tab.html <button> id=erp-discount-add + 추가 | templates/orders/partials/erp_order_tab.html:487 | type=button | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <input> id=erp-discount-amount | templates/orders/partials/erp_order_tab.html:490 | type=hidden | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <button> data-payment-type=balance 잔금 확인 상태(변경 권한 없음) | templates/orders/partials/erp_order_tab.html:494 | type=button onclick=window.erpTogglePayment(this, 'balance') | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <select> id=erp-balance-method 잔금 결제수단 | templates/orders/partials/erp_order_tab.html:504 |  | templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab.html <input> id=erp-balance-method-text 잔금 결제수단 직접입력 | templates/orders/partials/erp_order_tab.html:513 | type=text | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <button> id=erp-balance-note-toggle + | templates/orders/partials/erp_order_tab.html:517 | type=button | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <input> id=erp-balance-note 잔금 관련 메모. 비어 있으면 PUSH·변환 텍스트에 표시되지 않습니다. | templates/orders/partials/erp_order_tab.html:520 | type=text | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <input> id=erp-cash-receipt 현금영수증 발급 연락처(휴대폰 등). 비어 있으면 PUSH·변환 텍스트에 | templates/orders/partials/erp_order_tab.html:524 | type=text | templates/order_edit/order_tab/amounts.html, templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab.html <button> id=erp-channeltalk-push-drawing-btn 변환 텍스트 + 도면 첨부만 발주방으로 전송 | templates/orders/partials/erp_order_tab.html:534 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> data-erp-measure-done 저장하고 도면 단계로 넘기며 영발방에 보냅니다 | templates/orders/partials/erp_order_tab.html:539 | type=button | templates/order_edit/order_tab/send_card.html, templates/order_edit/order_tab_mobile/action_bar.html |  |
| erp_order_tab.html <button> id=erp-channeltalk-push-btn 변환 텍스트 + 실측 첨부만 영발방으로 전송 | templates/orders/partials/erp_order_tab.html:544 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> id=erp-channeltalk-push-measure-btn 변환 텍스트 + 실측 첨부만 실측방으로 전송 | templates/orders/partials/erp_order_tab.html:547 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> id=erp-channeltalk-push-as-btn AS 접수 내용 + AS 첨부만 AS방으로 전송 | templates/orders/partials/erp_order_tab.html:550 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> data-bs-toggle=dropdown 고객에게 카카오 알림톡 발송 (실패 시 문자 대체발송) | templates/orders/partials/erp_order_tab.html:554 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> id=erp-alimtalk-send-btn 예약 내역 (실측 예약 안내) | templates/orders/partials/erp_order_tab.html:558 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> id=erp-share-alimtalk-quick-btn 도면 발송 | templates/orders/partials/erp_order_tab.html:559 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> id=erp-share-alimtalk-quick-est-btn 계약서 발송 | templates/orders/partials/erp_order_tab.html:560 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> id=erp-share-alimtalk-quick-bundle-btn 도면+계약서 발송 | templates/orders/partials/erp_order_tab.html:561 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> id=erp-share-open-btn 링크 복사·문자·카톡 공유·발급 이력·회수 | templates/orders/partials/erp_order_tab.html:563 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> id=erp-gen-text-btn | templates/orders/partials/erp_order_tab.html:567 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <button> id=erp-copy-text-btn | templates/orders/partials/erp_order_tab.html:570 | type=button | templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab.html <textarea> id=erp-conversion-text | templates/orders/partials/erp_order_tab.html:578 |  | templates/order_edit/order_tab/send_card.html, templates/order_edit/order_tab_mobile/photos.html |  |
| erp_order_tab.html <select> id=erp-attachments-category | templates/orders/partials/erp_order_tab.html:589 |  | templates/order_edit/order_tab/attachments.html, templates/order_edit/order_tab_mobile/photos.html |  |
| erp_order_tab.html <button> data-as-kind 사진 | templates/orders/partials/erp_order_tab.html:597, templates/orders/partials/erp_order_tab.html:780 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab/attachments.html 등 4곳 |  |
| erp_order_tab.html <button> data-as-kind=drawing 도면 | templates/orders/partials/erp_order_tab.html:597, templates/orders/partials/erp_order_tab.html:780 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab/attachments.html 등 4곳 |  |
| erp_order_tab.html <input> id=erp-attachments-input | templates/orders/partials/erp_order_tab.html:598 | type=file | templates/order_edit/order_tab/attachments.html, templates/order_edit/order_tab_mobile/photos.html |  |
| erp_order_tab.html <button> id=erp-attachments-upload-btn | templates/orders/partials/erp_order_tab.html:600 | type=button | templates/order_edit/order_tab/attachments.html, templates/order_edit/order_tab_mobile/photos.html |  |
| erp_order_tab.html <button> data-bs-dismiss=modal Close | templates/orders/partials/erp_order_tab.html:644, templates/orders/partials/erp_order_tab.html:680 | type=button | templates/order_edit/order_tab/address_search_modal.html, templates/order_edit/order_tab/as_receive_modal.html 등 8곳 |  |
| erp_order_tab.html <input> id=erp-address-modal-query | templates/orders/partials/erp_order_tab.html:648 | type=text | templates/order_edit/order_tab/address_search_modal.html, templates/order_edit/order_tab_mobile/address_search_modal.html |  |
| erp_order_tab.html <button> id=erp-address-modal-search-btn | templates/orders/partials/erp_order_tab.html:650 | type=button | templates/order_edit/order_tab/address_search_modal.html, templates/order_edit/order_tab_mobile/address_search_modal.html |  |
| erp_order_tab.html <input> id=erp-address-modal-detail | templates/orders/partials/erp_order_tab.html:656 | type=text | templates/order_edit/order_tab/address_search_modal.html, templates/order_edit/order_tab_mobile/address_search_modal.html |  |
| erp_order_tab.html <button> id=erp-address-modal-apply-btn | templates/orders/partials/erp_order_tab.html:663 | type=button | templates/order_edit/order_tab/address_search_modal.html, templates/order_edit/order_tab_mobile/address_search_modal.html |  |
| erp_order_tab.html <button> data-bs-dismiss=modal | templates/orders/partials/erp_order_tab.html:666 | type=button | templates/order_edit/order_tab/address_search_modal.html, templates/order_edit/order_tab/as_receive_modal.html 등 8곳 |  |
| erp_order_tab.html <summary> id=as-receive-prev-summary 지난 AS 요약 보기 | templates/orders/partials/erp_order_tab.html:690 |  | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <textarea> id=as-receive-content | templates/orders/partials/erp_order_tab.html:705 |  | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <button> id=as-receive-load-prev 지난 증상 불러오기 | templates/orders/partials/erp_order_tab.html:708 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <button> id=as-receive-clear-content &#8634; 지우기 | templates/orders/partials/erp_order_tab.html:709 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <input> id=as-receive-recurrence | templates/orders/partials/erp_order_tab.html:715 | type=checkbox | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <input> id=as-receive-worker-names | templates/orders/partials/erp_order_tab.html:721 | type=text | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <input> id=as-receive-installer-fault | templates/orders/partials/erp_order_tab.html:727 | type=checkbox | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <input> id=as-billing-free | templates/orders/partials/erp_order_tab.html:736 | type=radio | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <input> id=as-billing-paid | templates/orders/partials/erp_order_tab.html:738 | type=radio | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <input> id=as-billing-undecided | templates/orders/partials/erp_order_tab.html:740 | type=radio | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <input> id=as-receive-amount | templates/orders/partials/erp_order_tab.html:745 | type=number | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <input> id=as-receive-shipping-date | templates/orders/partials/erp_order_tab.html:753 | type=date | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <button> data-action=camera | templates/orders/partials/erp_order_tab.html:760 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html 등 3곳 |  |
| erp_order_tab.html <button> data-action=gallery | templates/orders/partials/erp_order_tab.html:763 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html 등 3곳 |  |
| erp_order_tab.html <input> id=as-receive-files | templates/orders/partials/erp_order_tab.html:770 | type=file | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <input> class=visually-hidden foms-photo-capture__gallery-input | templates/orders/partials/erp_order_tab.html:772 | type=file | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html 등 3곳 |  |
| erp_order_tab.html <input> id=as-receive-drawing-request | templates/orders/partials/erp_order_tab.html:797 | type=checkbox | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <textarea> id=as-receive-drawing-memo | templates/orders/partials/erp_order_tab.html:802 |  | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <button> data-erp-as-cancel 이 AS 접수 취소 | templates/orders/partials/erp_order_tab.html:812 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <button> data-erp-as-close-no-visit 방문 없이 종료 | templates/orders/partials/erp_order_tab.html:822 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab.html <button> data-bs-dismiss=modal 취소 | templates/orders/partials/erp_order_tab.html:825 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html 등 8곳 |  |
| erp_order_tab.html <button> id=as-receive-submit-btn | templates/orders/partials/erp_order_tab.html:826 | type=button | templates/order_edit/order_tab/as_receive_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html |  |
| erp_order_tab_mobile.html <button> data-erp-order-source=NAVER_SMARTSTORE 네이버 스마트스토어에서 자동 수집된 주문입니다 — 눌러서 원본 보기 | templates/orders/partials/erp_order_tab_mobile.html:22 | type=button | templates/order_edit/erp_order_tab_mobile.html, templates/order_edit/erp_order_tab.html |  |
| erp_order_tab_mobile.html <a> id=erp-draft-edit-link | templates/orders/partials/erp_order_tab_mobile.html:37 |  | templates/order_edit/order_tab_mobile/banners.html, templates/order_edit/order_tab/banners.html |  |
| erp_order_tab_mobile.html <button> id=erp-restore-resume | templates/orders/partials/erp_order_tab_mobile.html:53 | type=button | templates/order_edit/order_tab_mobile/banners.html, templates/order_edit/order_tab/banners.html |  |
| erp_order_tab_mobile.html <button> id=erp-restore-discard 버리기 | templates/orders/partials/erp_order_tab_mobile.html:56 | type=button | templates/order_edit/order_tab_mobile/banners.html, templates/order_edit/order_tab/banners.html |  |
| erp_order_tab_mobile.html <button> data-erp-secnav-target=erp-mobile-sec-customer 고객 | templates/orders/partials/erp_order_tab_mobile.html:67 | type=button | templates/order_edit/erp_order_tab_mobile.html |  |
| erp_order_tab_mobile.html <button> data-erp-secnav-target=erp-mobile-sec-schedule 일정 | templates/orders/partials/erp_order_tab_mobile.html:68 | type=button | templates/order_edit/erp_order_tab_mobile.html |  |
| erp_order_tab_mobile.html <button> data-erp-secnav-target=erp-mobile-sec-spec 스펙 | templates/orders/partials/erp_order_tab_mobile.html:69 | type=button | templates/order_edit/erp_order_tab_mobile.html |  |
| erp_order_tab_mobile.html <button> data-erp-secnav-target=erp-mobile-sec-photo 사진 | templates/orders/partials/erp_order_tab_mobile.html:70 | type=button | templates/order_edit/erp_order_tab_mobile.html |  |
| erp_order_tab_mobile.html <button> data-erp-secnav-target=erp-mobile-sec-order 발주 | templates/orders/partials/erp_order_tab_mobile.html:71 | type=button | templates/order_edit/erp_order_tab_mobile.html |  |
| erp_order_tab_mobile.html <button> data-erp-secnav-target=erp-mobile-sec-received 접수 | templates/orders/partials/erp_order_tab_mobile.html:72 | type=button | templates/order_edit/erp_order_tab_mobile.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-customer-name | templates/orders/partials/erp_order_tab_mobile.html:80 |  | templates/order_edit/order_tab_mobile/customer.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-customer-phone | templates/orders/partials/erp_order_tab_mobile.html:84 |  | templates/order_edit/order_tab_mobile/customer.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <input> id=erp-manual-phone-input | templates/orders/partials/erp_order_tab_mobile.html:89 | type=checkbox | templates/order_edit/order_tab_mobile/customer.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <button> data-bs-toggle=collapse | templates/orders/partials/erp_order_tab_mobile.html:92, templates/orders/partials/erp_order_tab_mobile.html:191, templates/orders/partials/erp_order_tab_mobile.html:203 | type=button | templates/order_edit/order_tab_mobile/customer.html, templates/order_edit/order_tab_mobile/managers.html 등 8곳 |  |
| erp_order_tab_mobile.html <textarea> id=erp-phone-note | templates/orders/partials/erp_order_tab_mobile.html:99 |  | templates/order_edit/order_tab_mobile/customer.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-address | templates/orders/partials/erp_order_tab_mobile.html:105 |  | templates/order_edit/order_tab_mobile/customer.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <button> id=erp-address-search-btn 주소 찾기 | templates/orders/partials/erp_order_tab_mobile.html:107 | type=button | templates/order_edit/order_tab_mobile/customer.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <button> id=erp-collapse-address-note-btn | templates/orders/partials/erp_order_tab_mobile.html:113 | type=button | templates/order_edit/order_tab_mobile/customer.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-address-note | templates/orders/partials/erp_order_tab_mobile.html:119 |  | templates/order_edit/order_tab_mobile/customer.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <button> id=erp-mobile-collapse-schedule-toggle | templates/orders/partials/erp_order_tab_mobile.html:126 | type=button | templates/order_edit/order_tab_mobile/schedule.html |  |
| erp_order_tab_mobile.html <input> id=erp-measurement-date 클릭하거나 달력 아이콘을 누르면 날짜 선택 | templates/orders/partials/erp_order_tab_mobile.html:139 | type=text | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <button> id=erp-measurement-date-open 달력 열기 | templates/orders/partials/erp_order_tab_mobile.html:142 | type=button | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <select> id=erp-measurement-time-select | templates/orders/partials/erp_order_tab_mobile.html:150 |  | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-measurement-time | templates/orders/partials/erp_order_tab_mobile.html:157 |  | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <input> id=erp-construction-date 클릭하거나 달력 아이콘을 누르면 날짜 선택 | templates/orders/partials/erp_order_tab_mobile.html:167 | type=text | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <button> id=erp-construction-date-open 달력 열기 | templates/orders/partials/erp_order_tab_mobile.html:170 | type=button | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <select> id=erp-construction-time-select | templates/orders/partials/erp_order_tab_mobile.html:179 |  | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-construction-time | templates/orders/partials/erp_order_tab_mobile.html:186 |  | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-measurement-note | templates/orders/partials/erp_order_tab_mobile.html:199 |  | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-construction-note | templates/orders/partials/erp_order_tab_mobile.html:211 |  | templates/order_edit/order_tab_mobile/schedule.html, templates/order_edit/order_tab/schedule.html |  |
| erp_order_tab_mobile.html <button> id=erp-add-item-btn | templates/orders/partials/erp_order_tab_mobile.html:223 | type=button | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/items.html |  |
| erp_order_tab_mobile.html <button> data-payment-type=deposit 예약금 확인 상태(변경 권한 없음) | templates/orders/partials/erp_order_tab_mobile.html:233 | type=button onclick=window.erpTogglePayment(this, 'deposit') | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <input> id=erp-deposit-amount 숫자 입력 시 1,000단위 쉼표가 적용됩니다. | templates/orders/partials/erp_order_tab_mobile.html:238 | type=text | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <button> id=erp-coupon-icon 쿠폰 내역 보기 | templates/orders/partials/erp_order_tab_mobile.html:243 | type=button | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <input> id=erp-free-input-text 항목명 등 자유 텍스트 | templates/orders/partials/erp_order_tab_mobile.html:253 | type=text | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html 등 3곳 |  |
| erp_order_tab_mobile.html <input> id=erp-free-input-amount 금액. 총 견적·잔금에 합산됩니다. | templates/orders/partials/erp_order_tab_mobile.html:254 | type=text | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html 등 3곳 |  |
| erp_order_tab_mobile.html <button> id=erp-discount-add + 추가 | templates/orders/partials/erp_order_tab_mobile.html:262 | type=button | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <input> id=erp-discount-amount | templates/orders/partials/erp_order_tab_mobile.html:265 | type=hidden | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <button> data-payment-type=balance 잔금 확인 상태(변경 권한 없음) | templates/orders/partials/erp_order_tab_mobile.html:269 | type=button onclick=window.erpTogglePayment(this, 'balance') | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <button> data-balance-method=네이버 네이버 | templates/orders/partials/erp_order_tab_mobile.html:278 | type=button | templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab_mobile.html <button> data-balance-method=카드 카드 | templates/orders/partials/erp_order_tab_mobile.html:279 | type=button | templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab_mobile.html <button> data-balance-method=계좌입금 계좌입금 | templates/orders/partials/erp_order_tab_mobile.html:280 | type=button | templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab_mobile.html <button> data-balance-method=custom 직접입력 | templates/orders/partials/erp_order_tab_mobile.html:281 | type=button | templates/order_edit/order_tab_mobile/spec.html |  |
| erp_order_tab_mobile.html <input> id=erp-balance-method-text | templates/orders/partials/erp_order_tab_mobile.html:287 | type=text | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <button> id=erp-balance-note-toggle + | templates/orders/partials/erp_order_tab_mobile.html:292 | type=button | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-balance-note 잔금 관련 메모. 비어 있으면 PUSH·변환 텍스트에 표시되지 않습니다. | templates/orders/partials/erp_order_tab_mobile.html:298 |  | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-cash-receipt 현금영수증 발급 연락처(휴대폰 등). 비어 있으면 PUSH·변환 텍스트에 | templates/orders/partials/erp_order_tab_mobile.html:304 |  | templates/order_edit/order_tab_mobile/spec.html, templates/order_edit/order_tab/amounts.html |  |
| erp_order_tab_mobile.html <button> id=erp-mobile-collapse-attachments-toggle | templates/orders/partials/erp_order_tab_mobile.html:311 | type=button | templates/order_edit/order_tab_mobile/photos.html |  |
| erp_order_tab_mobile.html <select> id=erp-attachments-category | templates/orders/partials/erp_order_tab_mobile.html:324 |  | templates/order_edit/order_tab_mobile/photos.html, templates/order_edit/order_tab/attachments.html |  |
| erp_order_tab_mobile.html <button> data-as-kind 사진 | templates/orders/partials/erp_order_tab_mobile.html:333, templates/orders/partials/erp_order_tab_mobile.html:736 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab_mobile/photos.html 등 4곳 |  |
| erp_order_tab_mobile.html <button> data-as-kind=drawing 도면 | templates/orders/partials/erp_order_tab_mobile.html:333, templates/orders/partials/erp_order_tab_mobile.html:736 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab_mobile/photos.html 등 4곳 |  |
| erp_order_tab_mobile.html <input> id=erp-attachments-input | templates/orders/partials/erp_order_tab_mobile.html:336 | type=file | templates/order_edit/order_tab_mobile/photos.html, templates/order_edit/order_tab/attachments.html |  |
| erp_order_tab_mobile.html <input> id=erp-attachments-gallery-input | templates/orders/partials/erp_order_tab_mobile.html:337 | type=file | templates/order_edit/order_tab_mobile/photos.html |  |
| erp_order_tab_mobile.html <button> id=erp-attachments-upload-btn | templates/orders/partials/erp_order_tab_mobile.html:340 | type=button | templates/order_edit/order_tab_mobile/photos.html, templates/order_edit/order_tab/attachments.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-conversion-text | templates/orders/partials/erp_order_tab_mobile.html:359 |  | templates/order_edit/order_tab_mobile/photos.html, templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab_mobile.html <button> id=erp-mobile-collapse-order-toggle | templates/orders/partials/erp_order_tab_mobile.html:364 | type=button | templates/order_edit/order_tab_mobile/managers.html |  |
| erp_order_tab_mobile.html <input> id=erp-orderer-direct | templates/orders/partials/erp_order_tab_mobile.html:376 | type=checkbox | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <input> id=erp-factory2 | templates/orders/partials/erp_order_tab_mobile.html:382 | type=checkbox | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <select> id=erp-orderer-select | templates/orders/partials/erp_order_tab_mobile.html:386 |  | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-orderer | templates/orders/partials/erp_order_tab_mobile.html:392 |  | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <input> id=erp-manager | templates/orders/partials/erp_order_tab_mobile.html:397 | type=text | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-construction-workers | templates/orders/partials/erp_order_tab_mobile.html:411 |  | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/people.html |  |
| erp_order_tab_mobile.html <select> id=erp-workflow-stage | templates/orders/partials/erp_order_tab_mobile.html:424 |  | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <button> data-erp-stage-override-open 단계 강제 변경 | templates/orders/partials/erp_order_tab_mobile.html:438 | type=button | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <button> data-erp-as-reregister-open AS | templates/orders/partials/erp_order_tab_mobile.html:450 | type=button | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <button> data-erp-as-receive-open AS | templates/orders/partials/erp_order_tab_mobile.html:453 | type=button | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <select> id=erp-happy-call 해피콜 상태 | templates/orders/partials/erp_order_tab_mobile.html:463 |  | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-notes | templates/orders/partials/erp_order_tab_mobile.html:468 |  | templates/order_edit/order_tab_mobile/managers.html, templates/order_edit/order_tab/stage_address.html |  |
| erp_order_tab_mobile.html <button> id=erp-mobile-collapse-received-toggle | templates/orders/partials/erp_order_tab_mobile.html:476 | type=button | templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab_mobile.html <input> id=erp-received-date | templates/orders/partials/erp_order_tab_mobile.html:492 | type=date | templates/order_edit/order_tab_mobile/received.html, templates/order_edit/order_tab/intake.html |  |
| erp_order_tab_mobile.html <select> id=erp-received-time-select | templates/orders/partials/erp_order_tab_mobile.html:497 |  | templates/order_edit/order_tab_mobile/received.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-received-time | templates/orders/partials/erp_order_tab_mobile.html:503 |  | templates/order_edit/order_tab_mobile/received.html, templates/order_edit/order_tab/intake.html |  |
| erp_order_tab_mobile.html <input> id=erp-urgent-flag | templates/orders/partials/erp_order_tab_mobile.html:510 | type=checkbox | templates/order_edit/order_tab_mobile/received.html, templates/order_edit/order_tab/intake.html |  |
| erp_order_tab_mobile.html <input> id=erp-self-measurement | templates/orders/partials/erp_order_tab_mobile.html:514 | type=checkbox | templates/order_edit/order_tab_mobile/received.html, templates/order_edit/order_tab/intake.html |  |
| erp_order_tab_mobile.html <input> id=erp-regional-order | templates/orders/partials/erp_order_tab_mobile.html:519 | type=checkbox | templates/order_edit/order_tab_mobile/received.html, templates/order_edit/order_tab/intake.html |  |
| erp_order_tab_mobile.html <textarea> id=erp-urgent-reason | templates/orders/partials/erp_order_tab_mobile.html:525 |  | templates/order_edit/order_tab_mobile/received.html, templates/order_edit/order_tab/intake.html |  |
| erp_order_tab_mobile.html <select> id=erp-regional-construction-type | templates/orders/partials/erp_order_tab_mobile.html:530 |  | templates/order_edit/order_tab_mobile/received.html, templates/order_edit/order_tab/intake.html |  |
| erp_order_tab_mobile.html <input> id=erp-partner-load-date | templates/orders/partials/erp_order_tab_mobile.html:539 | type=date | templates/order_edit/order_tab_mobile/received.html, templates/order_edit/order_tab/intake.html |  |
| erp_order_tab_mobile.html <button> data-erp-action-fold-toggle | templates/orders/partials/erp_order_tab_mobile.html:552 | type=button | templates/order_edit/order_tab_mobile/action_bar.html |  |
| erp_order_tab_mobile.html <button> data-erp-measure-done | templates/orders/partials/erp_order_tab_mobile.html:564 | type=button | templates/order_edit/order_tab_mobile/action_bar.html, templates/order_edit/order_tab/send_card.html |  |
| erp_order_tab_mobile.html <button> id=erp-save-btn | templates/orders/partials/erp_order_tab_mobile.html:569 | type=button | templates/order_edit/order_tab_mobile/action_bar.html, templates/order_edit/order_tab/items.html |  |
| erp_order_tab_mobile.html <button> id=erp-channeltalk-push-picker-btn | templates/orders/partials/erp_order_tab_mobile.html:572 | type=button | templates/order_edit/order_tab_mobile/action_bar.html |  |
| erp_order_tab_mobile.html <button> id=erp-alimtalk-picker-btn 고객에게 카카오 알림톡 발송 (실패 시 문자 대체발송) | templates/orders/partials/erp_order_tab_mobile.html:575 | type=button | templates/order_edit/order_tab_mobile/action_bar.html |  |
| erp_order_tab_mobile.html <button> data-bs-dismiss=modal Close | templates/orders/partials/erp_order_tab_mobile.html:600, templates/orders/partials/erp_order_tab_mobile.html:636 | type=button | templates/order_edit/order_tab_mobile/address_search_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html 등 8곳 |  |
| erp_order_tab_mobile.html <input> id=erp-address-modal-query | templates/orders/partials/erp_order_tab_mobile.html:604 | type=text | templates/order_edit/order_tab_mobile/address_search_modal.html, templates/order_edit/order_tab/address_search_modal.html |  |
| erp_order_tab_mobile.html <button> id=erp-address-modal-search-btn | templates/orders/partials/erp_order_tab_mobile.html:606 | type=button | templates/order_edit/order_tab_mobile/address_search_modal.html, templates/order_edit/order_tab/address_search_modal.html |  |
| erp_order_tab_mobile.html <input> id=erp-address-modal-detail | templates/orders/partials/erp_order_tab_mobile.html:612 | type=text | templates/order_edit/order_tab_mobile/address_search_modal.html, templates/order_edit/order_tab/address_search_modal.html |  |
| erp_order_tab_mobile.html <button> id=erp-address-modal-apply-btn | templates/orders/partials/erp_order_tab_mobile.html:619 | type=button | templates/order_edit/order_tab_mobile/address_search_modal.html, templates/order_edit/order_tab/address_search_modal.html |  |
| erp_order_tab_mobile.html <button> data-bs-dismiss=modal | templates/orders/partials/erp_order_tab_mobile.html:622 | type=button | templates/order_edit/order_tab_mobile/address_search_modal.html, templates/order_edit/order_tab_mobile/as_receive_modal.html 등 8곳 |  |
| erp_order_tab_mobile.html <summary> id=as-receive-prev-summary 지난 AS 요약 보기 | templates/orders/partials/erp_order_tab_mobile.html:646 |  | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <textarea> id=as-receive-content | templates/orders/partials/erp_order_tab_mobile.html:661 |  | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <button> id=as-receive-load-prev 지난 증상 불러오기 | templates/orders/partials/erp_order_tab_mobile.html:664 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <button> id=as-receive-clear-content &#8634; 지우기 | templates/orders/partials/erp_order_tab_mobile.html:665 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <input> id=as-receive-recurrence | templates/orders/partials/erp_order_tab_mobile.html:671 | type=checkbox | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <input> id=as-receive-worker-names | templates/orders/partials/erp_order_tab_mobile.html:677 | type=text | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <input> id=as-receive-installer-fault | templates/orders/partials/erp_order_tab_mobile.html:683 | type=checkbox | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <input> id=as-billing-free | templates/orders/partials/erp_order_tab_mobile.html:692 | type=radio | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <input> id=as-billing-paid | templates/orders/partials/erp_order_tab_mobile.html:694 | type=radio | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <input> id=as-billing-undecided | templates/orders/partials/erp_order_tab_mobile.html:696 | type=radio | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <input> id=as-receive-amount | templates/orders/partials/erp_order_tab_mobile.html:701 | type=number | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <input> id=as-receive-shipping-date | templates/orders/partials/erp_order_tab_mobile.html:709 | type=date | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <button> data-action=camera | templates/orders/partials/erp_order_tab_mobile.html:716 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html 등 3곳 |  |
| erp_order_tab_mobile.html <button> data-action=gallery | templates/orders/partials/erp_order_tab_mobile.html:719 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html 등 3곳 |  |
| erp_order_tab_mobile.html <input> id=as-receive-files | templates/orders/partials/erp_order_tab_mobile.html:726 | type=file | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <input> class=visually-hidden foms-photo-capture__gallery-input | templates/orders/partials/erp_order_tab_mobile.html:728 | type=file | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html 등 3곳 |  |
| erp_order_tab_mobile.html <input> id=as-receive-drawing-request | templates/orders/partials/erp_order_tab_mobile.html:753 | type=checkbox | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <textarea> id=as-receive-drawing-memo | templates/orders/partials/erp_order_tab_mobile.html:758 |  | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <button> data-erp-as-cancel 이 AS 접수 취소 | templates/orders/partials/erp_order_tab_mobile.html:767 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <button> data-erp-as-close-no-visit 방문 없이 종료 | templates/orders/partials/erp_order_tab_mobile.html:777 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_order_tab_mobile.html <button> data-bs-dismiss=modal 취소 | templates/orders/partials/erp_order_tab_mobile.html:780 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html 등 8곳 |  |
| erp_order_tab_mobile.html <button> id=as-receive-submit-btn | templates/orders/partials/erp_order_tab_mobile.html:781 | type=button | templates/order_edit/order_tab_mobile/as_receive_modal.html, templates/order_edit/order_tab/as_receive_modal.html |  |
| erp_stage_override_modal.html <button> data-bs-dismiss=modal Close | templates/orders/partials/erp_stage_override_modal.html:13 | type=button | templates/order_rules/shared/erp_stage_override_modal.html, templates/order_edit/order_tab/address_search_modal.html 등 8곳 |  |
| erp_stage_override_modal.html <select> id=erp-stage-override-to | templates/orders/partials/erp_stage_override_modal.html:26 |  | templates/order_rules/shared/erp_stage_override_modal.html |  |
| erp_stage_override_modal.html <input> id=erp-stage-override-include-as | templates/orders/partials/erp_stage_override_modal.html:61 | type=checkbox | templates/order_rules/shared/erp_stage_override_modal.html |  |
| erp_stage_override_modal.html <textarea> id=erp-stage-override-reason | templates/orders/partials/erp_stage_override_modal.html:68 |  | templates/order_rules/shared/erp_stage_override_modal.html |  |
| erp_stage_override_modal.html <input> id=erp-stage-override-confirm | templates/orders/partials/erp_stage_override_modal.html:72 | type=checkbox | templates/order_rules/shared/erp_stage_override_modal.html |  |
| erp_stage_override_modal.html <button> data-bs-dismiss=modal 취소 | templates/orders/partials/erp_stage_override_modal.html:83 | type=button | templates/order_rules/shared/erp_stage_override_modal.html, templates/order_edit/panels/erp_channel_push_picker_modal.html 등 8곳 |  |
| erp_stage_override_modal.html <button> id=erp-stage-override-submit | templates/orders/partials/erp_stage_override_modal.html:84 | type=button | templates/order_rules/shared/erp_stage_override_modal.html |  |
| order_delete_mobile_sheet.html <button> data-mdel-open-confirm | templates/orders/partials/order_delete_mobile_sheet.html:24 | type=button | templates/order_trash/order_delete_mobile_sheet.html |  |
| order_delete_mobile_sheet.html <button> data-mdel-blocked | templates/orders/partials/order_delete_mobile_sheet.html:29 | type=button | templates/order_trash/order_delete_mobile_sheet.html |  |
| order_delete_mobile_sheet.html <button> data-mdel-close 닫기 | templates/orders/partials/order_delete_mobile_sheet.html:34 | type=button | templates/order_trash/order_delete_mobile_sheet.html |  |
| order_delete_mobile_sheet.html <button> data-mdel-reason=customer_request 고객 취소 | templates/orders/partials/order_delete_mobile_sheet.html:51 | type=button | templates/order_trash/order_delete_mobile_sheet.html |  |
| order_delete_mobile_sheet.html <button> data-mdel-reason=input_correction 잘못 입력 | templates/orders/partials/order_delete_mobile_sheet.html:52 | type=button | templates/order_trash/order_delete_mobile_sheet.html |  |
| order_delete_mobile_sheet.html <button> data-mdel-reason=other 직접 입력 | templates/orders/partials/order_delete_mobile_sheet.html:53 | type=button | templates/order_trash/order_delete_mobile_sheet.html |  |
| order_delete_mobile_sheet.html <input> data-mdel-note | templates/orders/partials/order_delete_mobile_sheet.html:55 | type=text | templates/order_trash/order_delete_mobile_sheet.html |  |
| order_delete_mobile_sheet.html <button> data-mdel-hold | templates/orders/partials/order_delete_mobile_sheet.html:56 | type=button | templates/order_trash/order_delete_mobile_sheet.html |  |
| order_delete_mobile_sheet.html <button> data-mdel-close 취소 | templates/orders/partials/order_delete_mobile_sheet.html:61 | type=button | templates/order_trash/order_delete_mobile_sheet.html |  |
| order_detail_mobile_v2.html <button> data-foms-attachment-preview {{ att.label }} | templates/orders/partials/order_detail_mobile_v2.html:9 | type=button | templates/order_detail/mobile_v2_attach.html |  |
| order_detail_mobile_v2.html <a> href={{ url_for('order_edit.edit_order', order_id=order_id, open='erp-order') }}#attachments {{ att.label }} | templates/orders/partials/order_detail_mobile_v2.html:21 |  | templates/order_detail/mobile_v2_attach.html |  |
| order_detail_mobile_v2.html <a> href={{ url_for('order_edit.edit_order', order_id=order_id, open='erp-order') }}#attachments aria-label=첨부 추가 첨부 추가 | templates/orders/partials/order_detail_mobile_v2.html:30 |  | templates/order_detail/mobile_v2_attach.html |  |
| order_detail_mobile_v2.html <button> data-foms-attachment-preview {{ f.filename }} | templates/orders/partials/order_detail_mobile_v2.html:50 | type=button | templates/order_detail/mobile_v2_attach.html |  |
| order_detail_mobile_v2.html <a> href={{ f.view_url }} {{ f.filename }} | templates/orders/partials/order_detail_mobile_v2.html:58 |  | templates/order_detail/mobile_v2_attach.html |  |
| order_detail_mobile_v2.html <button> data-foms-mobile-attach-panel-toggle | templates/orders/partials/order_detail_mobile_v2.html:78 | type=button | templates/order_detail/mobile_v2_attach.html |  |
| order_detail_mobile_v2.html <button> data-foms-mobile-attach-tab={{ cat.key }} {{ cat.label }} | templates/orders/partials/order_detail_mobile_v2.html:92 | type=button | templates/order_detail/mobile_v2_attach.html |  |
| order_detail_mobile_v2.html <a> href=tel:{{ safe_phone }} | templates/orders/partials/order_detail_mobile_v2.html:172 |  | templates/order_detail/order_detail_mobile_v2.html |  |
| order_detail_mobile_v2.html <a> href=https://map.kakao.com/?q={{ order.address¦urlencode }} | templates/orders/partials/order_detail_mobile_v2.html:183 |  | templates/order_detail/order_detail_mobile_v2.html |  |
| order_detail_mobile_v2.html <a> href=sms:{{ safe_phone }} | templates/orders/partials/order_detail_mobile_v2.html:194 |  | templates/order_detail/order_detail_mobile_v2.html, frontend/order_edit/fields/send-trace.ts |  |
| order_detail_mobile_v2.html <button> data-copy-value={{ copy_summary¦e }} | templates/orders/partials/order_detail_mobile_v2.html:204 | type=button | templates/order_detail/order_detail_mobile_v2.html |  |
| order_detail_mobile_v2.html <header> data-foms-product-toggle | templates/orders/partials/order_detail_mobile_v2.html:257 |  | templates/order_detail/order_detail_mobile_v2.html, templates/order_new/wizard/step2_products.html |  |
| order_detail_mobile_v2.html <button> aria-label={{ '펼치기' if item.collapsed_default else '접기' }} {{ '⌄' if item.collapsed_default else '⌃ | templates/orders/partials/order_detail_mobile_v2.html:260 | type=button | templates/order_detail/order_detail_mobile_v2.html |  |
| order_detail_mobile_v2.html <a> href={{ url_for(bs.link_endpoint, **bs.link_params) }} {{ bs.link_label }} | templates/orders/partials/order_detail_mobile_v2.html:306 |  | templates/order_detail/mobile_v2_quest.html |  |
| order_detail_mobile_v2.html <button> data-order-id={{ order.id }} {{ order.current_quest.retransition_labe | templates/orders/partials/order_detail_mobile_v2.html:332 | type=button | templates/order_detail/mobile_v2_quest.html, templates/order_detail/order_detail_mobile_v2.html 등 21곳 |  |
| order_detail_mobile_v2.html <button> data-order-id={{ order.id }} {{ quest_approve_label }} | templates/orders/partials/order_detail_mobile_v2.html:354, templates/orders/partials/order_detail_mobile_v2.html:378, templates/orders/partials/order_detail_mobile_v2.html:460 | type=button | templates/order_detail/mobile_v2_quest.html, templates/order_detail/order_detail_mobile_v2.html 등 21곳 |  |
| order_detail_mobile_v2.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=order.id) }} 도면 창구 열기 | templates/orders/partials/order_detail_mobile_v2.html:402 |  | templates/order_detail/order_detail_mobile_v2.html |  |
| order_detail_mobile_v2.html <summary> class=foms-detail-section__head foms-detail-changelog__summary | templates/orders/partials/order_detail_mobile_v2.html:436 |  | templates/order_detail/order_detail_mobile_v2.html |  |
| order_detail_mobile_v2.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id, open='erp-order') }} ERP 주문 편집 | templates/orders/partials/order_detail_mobile_v2.html:471 |  | templates/order_detail/order_detail_mobile_v2.html |  |
| order_detail_timeline_stages.html <summary> aria-label={{ s.label }} 단계 상세 접기/펼치기 {{ s.label }} 단계 상세 접기/펼치기 | templates/orders/partials/order_detail_timeline_stages.html:19 |  | templates/order_detail/order_detail_timeline_stages.html |  |
| order_timeline_sheet_body.html <button> data-tl-toggle {{ s.label }} 단계 상세 접기/펼치기 | templates/orders/partials/order_timeline_sheet_body.html:26 | type=button | templates/order_detail/order_timeline_sheet_body.html |  |
| order_timeline_sheet_body.html <a> href={{ url_for('erp_dashboard.erp_order_mobile_detail', order_id=_t.order_id) }} 전체 상세 보기 | templates/orders/partials/order_timeline_sheet_body.html:61 |  | templates/order_detail/order_timeline_sheet_body.html |  |
| risk_frame.html <a> href={{ risk_frame.back_href }} ← 위험 주문 | templates/orders/partials/risk_frame.html:4 |  | templates/order_rules/shared/risk_frame.html |  |
| sort_header_macro.html <a> href={{ _href }} {{ label }} 정렬 ({{ '오름차순' if not _active | templates/orders/partials/sort_header_macro.html:31 |  | templates/order_rules/shared/sort_header_macro.html |  |
| tablet_sheet_ai_proposal.html <a> data-foms-erp-no-shell 주문에서 처리 | templates/orders/partials/tablet_sheet_ai_proposal.html:22 |  | templates/order_rules/shared/tablet_sheet_ai_proposal.html |  |
| tablet_sheet_ai_proposal.html <button> data-graft-act=approve 승인 | templates/orders/partials/tablet_sheet_ai_proposal.html:24 | type=button | templates/order_rules/shared/tablet_sheet_ai_proposal.html |  |
| tablet_sheet_ai_proposal.html <a> data-foms-erp-no-shell 고쳐서 | templates/orders/partials/tablet_sheet_ai_proposal.html:27 |  | templates/order_rules/shared/tablet_sheet_ai_proposal.html |  |
| tablet_sheet_ai_proposal.html <button> data-graft-act=reject-open 거절 | templates/orders/partials/tablet_sheet_ai_proposal.html:29 | type=button | templates/order_rules/shared/tablet_sheet_ai_proposal.html |  |
| tablet_sheet_ai_proposal.html <button> data-graft-act=reject {{ label }} | templates/orders/partials/tablet_sheet_ai_proposal.html:33 | type=button | templates/order_rules/shared/tablet_sheet_ai_proposal.html |  |
| trash.html <a> href={{ url_for('order_pages.index') }} 돌아가기 | templates/orders/trash.html:46 |  | templates/order_trash/trash.html |  |
| trash.html <form> class=mb-3 | templates/orders/trash.html:50 |  | templates/order_trash/trash.html, frontend/order_detail/panel/detail-info.ts 등 19곳 |  |
| trash.html <input> name=search | templates/orders/trash.html:52 | type=text | templates/order_trash/trash.html, templates/order_list/toolbar.html |  |
| trash.html <button> class=btn btn-primary 검색 | templates/orders/trash.html:53 | type=submit | templates/order_trash/trash.html, templates/order_edit/edit_order_body.html 등 19곳 |  |
| trash.html <form> id=trash-action-form | templates/orders/trash.html:58 |  | templates/order_trash/trash.html |  |
| trash.html <button> name=action 선택 복원 | templates/orders/trash.html:60 | type=submit onclick=return confirm('선택한 주문을 복원하시겠습니까?'); | templates/order_trash/trash.html, frontend/order_list/page/bulk-action.ts 등 3곳 |  |
| trash.html <input> id=select-all-trash | templates/orders/trash.html:69 | type=checkbox | templates/order_trash/trash.html |  |
| trash.html <input> aria-label={{ draft_not_restorable_label }} {{ draft_not_restorable_label }} | templates/orders/trash.html:88 | type=checkbox | templates/order_trash/trash.html |  |
| trash.html <input> id | templates/orders/trash.html:90 | type=checkbox | templates/order_trash/trash.html |  |
| trash.html <button> class=btn btn-sm btn-primary toggle-options + | templates/orders/trash.html:105, templates/orders/trash.html:130 | type=button | templates/order_trash/trash.html |  |
| trash.html <button> class=btn btn-sm btn-primary toggle-options - | templates/orders/trash.html:124, templates/orders/trash.html:134 | type=button | templates/order_trash/trash.html |  |

## JS 듣는 움직임 (69)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-order-timeline-sheet.js click | static/js/foms/foms-order-timeline-sheet.js:96, static/js/foms/foms-order-timeline-sheet.js:110 |  | frontend/order_detail/mobile/timeline.ts, frontend/order_new/add/order-sheet.ts 등 84곳 |  |
| order-items-md.js click | static/js/foms/order-items-md.js:101 |  | frontend/order_edit/items/calc-fields.ts, frontend/order_edit/items/master.ts 등 84곳 |  |
| change-reason-stats.js change | static/js/orders/change-reason-stats.js:76 |  | frontend/order_changes/history/stats.ts, frontend/order_detail/mobile/call-log.ts 등 44곳 |  |
| erp-date-multi.js click | static/js/orders/erp-date-multi.js:51, static/js/orders/erp-date-multi.js:58, static/js/orders/erp-date-multi.js:152, static/js/orders/erp-date-multi.js:168 |  | frontend/order_edit/fields/date-multi-view.ts, frontend/order_edit/fields/date-multi.ts 등 84곳 |  |
| erp-date-multi.js keydown | static/js/orders/erp-date-multi.js:153, static/js/orders/erp-date-multi.js:239 |  | frontend/order_edit/fields/date-multi-view.ts, frontend/order_edit/fields/date-multi.ts 등 18곳 |  |
| erp-date-multi.js pointerdown | static/js/orders/erp-date-multi.js:240 |  | frontend/order_edit/fields/date-multi.ts, frontend/order_edit/shared/start.ts 등 3곳 |  |
| erp-discount-items.js keydown | static/js/orders/erp-discount-items.js:81 |  | frontend/order_edit/items/master.ts, frontend/order_edit/items/pick-many.ts 등 18곳 |  |
| erp-discount-items.js change | static/js/orders/erp-discount-items.js:91 |  | frontend/order_edit/items/calc.ts, frontend/order_edit/items/pick-many.ts 등 44곳 |  |
| erp-discount-items.js input | static/js/orders/erp-discount-items.js:97, static/js/orders/erp-discount-items.js:114 |  | frontend/order_edit/items/calc-fields.ts, frontend/order_edit/items/calc.ts 등 40곳 |  |
| erp-discount-items.js click | static/js/orders/erp-discount-items.js:132, static/js/orders/erp-discount-items.js:193 |  | frontend/order_edit/items/calc-fields.ts, frontend/order_edit/items/master.ts 등 84곳 |  |
| erp-discount-items.js DOMContentLoaded | static/js/orders/erp-discount-items.js:206 |  | frontend/order_edit/items/calc.ts, frontend/order_edit/items/master.ts 등 35곳 |  |
| erp-items-master-detail.js click | static/js/orders/erp-items-master-detail.js:183, static/js/orders/erp-items-master-detail.js:255, static/js/orders/erp-items-master-detail.js:264, static/js/orders/erp-items-master-detail.js:268, static/js/orders/erp-items-master-detail.js:274 |  | frontend/order_edit/items/master.ts, frontend/order_detail/label-print.ts 등 84곳 |  |
| erp-items-master-detail.js input | static/js/orders/erp-items-master-detail.js:259 |  | frontend/order_edit/items/master.ts, frontend/order_detail/panel/drawing-assign.ts 등 40곳 |  |
| erp-items-master-detail.js keydown | static/js/orders/erp-items-master-detail.js:288 |  | frontend/order_edit/items/master.ts, frontend/order_detail/mobile/call-log.ts 등 18곳 |  |
| erp-items-master-detail.js DOMContentLoaded | static/js/orders/erp-items-master-detail.js:329 |  | frontend/order_edit/items/master.ts, frontend/order_detail/mobile/attachments.ts 등 35곳 |  |
| erp-items-master-detail.js foms:main-content-swapped | static/js/orders/erp-items-master-detail.js:333 |  | frontend/order_edit/items/master.ts, frontend/order_detail/mobile/attachments.ts 등 9곳 |  |
| erp-name-chips.js click | static/js/orders/erp-name-chips.js:131, static/js/orders/erp-name-chips.js:193 |  | frontend/order_edit/fields/name-chips.ts, frontend/order_changes/history/reason.ts 등 84곳 |  |
| erp-name-chips.js keydown | static/js/orders/erp-name-chips.js:175 |  | frontend/order_edit/fields/name-chips.ts, frontend/order_detail/mobile/call-log.ts 등 18곳 |  |
| erp-name-chips.js input | static/js/orders/erp-name-chips.js:185 |  | frontend/order_edit/fields/name-chips.ts, frontend/order_changes/history/reason.ts 등 40곳 |  |
| erp-name-chips.js blur | static/js/orders/erp-name-chips.js:192 |  | frontend/order_edit/fields/name-chips.ts, frontend/order_edit/autosave/inline.ts 등 8곳 |  |
| erp-name-chips.js DOMContentLoaded | static/js/orders/erp-name-chips.js:210 |  | frontend/order_edit/fields/name-chips.ts, frontend/order_detail/mobile/attachments.ts 등 35곳 |  |
| erp-order-autosave.js input | static/js/orders/erp-order-autosave.js:534 |  | frontend/order_edit/autosave/restore.ts, frontend/order_new/draft/autosave.ts 등 40곳 |  |
| erp-order-autosave.js change | static/js/orders/erp-order-autosave.js:535 |  | frontend/order_edit/autosave/cohort.ts, frontend/order_edit/autosave/restore.ts 등 44곳 |  |
| erp-order-autosave.js click | static/js/orders/erp-order-autosave.js:536 |  | frontend/order_edit/autosave/detail-thumbs.ts, frontend/order_edit/autosave/inline.ts 등 84곳 |  |
| erp-order-autosave.js blur | static/js/orders/erp-order-autosave.js:546 |  | frontend/order_edit/autosave/inline.ts, frontend/order_edit/autosave/restore.ts 등 8곳 |  |
| erp-order-autosave.js beforeunload | static/js/orders/erp-order-autosave.js:559 |  | frontend/order_edit/autosave/restore.ts, frontend/order_new/draft/autosave.ts 등 3곳 |  |
| erp-order-autosave.js online | static/js/orders/erp-order-autosave.js:566 |  | frontend/order_edit/autosave/restore.ts, frontend/order_new/draft/autosave.ts 등 4곳 |  |
| erp-order-autosave.js visibilitychange | static/js/orders/erp-order-autosave.js:568 |  | frontend/order_edit/autosave/restore.ts, frontend/order_new/draft/autosave.ts 등 3곳 |  |
| erp-order-autosave.js foms:erp-structured-loaded | static/js/orders/erp-order-autosave.js:992 |  | frontend/order_edit/autosave/start.ts, frontend/order_edit/fields/send-trace.ts 등 3곳 |  |
| erp-order-autosave.js erp:order-saving | static/js/orders/erp-order-autosave.js:995 |  | frontend/order_edit/autosave/start.ts, frontend/order_edit/shared/save-once.ts |  |
| erp-order-autosave.js erp:order-saved | static/js/orders/erp-order-autosave.js:1007 |  | frontend/order_edit/autosave/cohort.ts, frontend/order_edit/autosave/start.ts 등 3곳 |  |
| erp-order-autosave.js DOMContentLoaded | static/js/orders/erp-order-autosave.js:1059 |  | frontend/order_edit/autosave/inline.ts, frontend/order_edit/autosave/start.ts 등 35곳 |  |
| erp-order-autosave.js shown.bs.tab | static/js/orders/erp-order-autosave.js:1063 |  | frontend/order_edit/autosave/start.ts, frontend/order_changes/history/history.ts 등 8곳 |  |
| erp-order-cohort.js change | static/js/orders/erp-order-cohort.js:107 |  | frontend/order_edit/autosave/cohort.ts, frontend/order_changes/history/stats.ts 등 44곳 |  |
| erp-order-cohort.js erp:order-saved | static/js/orders/erp-order-cohort.js:114 |  | frontend/order_edit/autosave/cohort.ts, frontend/order_edit/autosave/start.ts 등 3곳 |  |
| erp-send-trace.js click | static/js/orders/erp-send-trace.js:266 |  | frontend/order_edit/fields/send-trace.ts, frontend/order_edit/estimate/send.ts 등 84곳 |  |
| erp-send-trace.js DOMContentLoaded | static/js/orders/erp-send-trace.js:284 |  | frontend/order_edit/fields/send-trace.ts, frontend/order_new/send/enrich.ts 등 35곳 |  |
| erp-spec-calc.js click | static/js/orders/erp-spec-calc.js:174 |  | frontend/order_edit/items/calc-fields.ts, frontend/order_changes/history/reason.ts 등 84곳 |  |
| erp-spec-calc.js input | static/js/orders/erp-spec-calc.js:505, static/js/orders/erp-spec-calc.js:514 |  | frontend/order_edit/items/calc-fields.ts, frontend/order_edit/items/calc.ts 등 40곳 |  |
| erp-spec-calc.js change | static/js/orders/erp-spec-calc.js:515 |  | frontend/order_edit/items/calc.ts, frontend/order_changes/history/stats.ts 등 44곳 |  |
| erp-spec-calc.js DOMContentLoaded | static/js/orders/erp-spec-calc.js:590 |  | frontend/order_edit/items/calc.ts, frontend/order_detail/mobile/attachments.ts 등 35곳 |  |
| erp-spec-calc.js foms:main-content-swapped | static/js/orders/erp-spec-calc.js:594 |  | frontend/order_edit/items/calc.ts, frontend/order_detail/mobile/attachments.ts 등 9곳 |  |
| erp-spec-picker.js click | static/js/orders/erp-spec-picker.js:35, static/js/orders/erp-spec-picker.js:51, static/js/orders/erp-spec-picker.js:82, static/js/orders/erp-spec-picker.js:231, static/js/orders/erp-spec-picker.js:259, static/js/orders/erp-spec-picker.js:275, static/js/orders/erp-spec-picker.js:296, static/js/orders/erp-spec-picker.js:370 |  | frontend/order_edit/items/picker-place.ts, frontend/order_changes/history/reason.ts 등 84곳 |  |
| erp-spec-picker.js resize | static/js/orders/erp-spec-picker.js:65 |  | frontend/order_edit/estimate/columns.ts, frontend/order_edit/items/pick-one.ts |  |
| erp-spec-picker.js keydown | static/js/orders/erp-spec-picker.js:71, static/js/orders/erp-spec-picker.js:308 |  | frontend/order_detail/mobile/call-log.ts, frontend/order_detail/mobile/products.ts 등 18곳 |  |
| erp-spec-picker.js scroll | static/js/orders/erp-spec-picker.js:114 |  | frontend/order_edit/items/pick-one.ts |  |
| erp-spec-picker.js input | static/js/orders/erp-spec-picker.js:285 |  | frontend/order_changes/history/reason.ts, frontend/order_changes/history/restore.ts 등 40곳 |  |
| erp-spec-picker.js change | static/js/orders/erp-spec-picker.js:328 |  | frontend/order_changes/history/stats.ts, frontend/order_detail/mobile/call-log.ts 등 44곳 |  |
| erp-stage-override.js click | static/js/orders/erp-stage-override.js:640, static/js/orders/erp-stage-override.js:661 |  | frontend/order_stage/override/wire.ts, frontend/order_changes/history/reason.ts 등 84곳 |  |
| erp-stage-override.js change | static/js/orders/erp-stage-override.js:651, static/js/orders/erp-stage-override.js:656, static/js/orders/erp-stage-override.js:680 |  | frontend/order_stage/override/guard.ts, frontend/order_stage/override/wire.ts 등 44곳 |  |
| erp-stage-override.js hide.bs.modal | static/js/orders/erp-stage-override.js:668 |  | frontend/order_stage/override/wire.ts |  |
| erp-stage-override.js focus | static/js/orders/erp-stage-override.js:677 |  | frontend/order_stage/override/guard.ts, frontend/order_detail/panel/arrive.ts 등 6곳 |  |
| erp-stage-override.js DOMContentLoaded | static/js/orders/erp-stage-override.js:831 |  | frontend/order_stage/override/wire.ts, frontend/order_detail/mobile/attachments.ts 등 35곳 |  |
| erp-stage-override.js foms:main-content-swapped | static/js/orders/erp-stage-override.js:832 |  | frontend/order_stage/override/wire.ts, frontend/order_detail/mobile/attachments.ts 등 9곳 |  |
| erp-stage-override.js foms:erp-shell-fragment-swapped | static/js/orders/erp-stage-override.js:833 |  | frontend/order_stage/override/wire.ts, frontend/order_detail/panel/entry.ts 등 4곳 |  |
| erp-wdc-split.js DOMContentLoaded | static/js/orders/erp-wdc-split.js:9 |  | frontend/order_edit/items/wdc-split.ts, frontend/order_detail/mobile/attachments.ts 등 35곳 |  |
| erp-wdc-split.js click | static/js/orders/erp-wdc-split.js:74, static/js/orders/erp-wdc-split.js:79 |  | frontend/order_edit/items/wdc-split.ts, frontend/order_changes/history/reason.ts 등 84곳 |  |
| erp-wdc-split.js load | static/js/orders/erp-wdc-split.js:84 |  | frontend/order_edit/items/wdc-split.ts, frontend/order_edit/estimate/capture.ts |  |
| erp-wdc-split.js input | static/js/orders/erp-wdc-split.js:96 |  | frontend/order_edit/items/wdc-split.ts, frontend/order_changes/history/reason.ts 등 40곳 |  |
| foms-call-filter.js click | static/js/orders/foms-call-filter.js:42 |  | frontend/order_detail/mobile/call-filter.ts, frontend/order_detail/mobile/call-log.ts 등 84곳 |  |
| foms-call-log.js click | static/js/orders/foms-call-log.js:251 |  | frontend/order_detail/mobile/call-log.ts, frontend/order_detail/mobile/call-filter.ts 등 84곳 |  |
| foms-call-log.js submit | static/js/orders/foms-call-log.js:285 |  | frontend/order_detail/mobile/call-log.ts, frontend/order_detail/panel/filters.ts 등 6곳 |  |
| foms-call-log.js keydown | static/js/orders/foms-call-log.js:297 |  | frontend/order_detail/mobile/call-log.ts, frontend/order_detail/mobile/products.ts 등 18곳 |  |
| foms-call-log.js change | static/js/orders/foms-call-log.js:308 |  | frontend/order_detail/mobile/call-log.ts, frontend/order_changes/history/stats.ts 등 44곳 |  |
| order-change-reason.js click | static/js/orders/order-change-reason.js:95, static/js/orders/order-change-reason.js:168, static/js/orders/order-change-reason.js:205 |  | frontend/order_changes/history/reason.ts, frontend/order_trash/page/delete-reason.ts 등 84곳 |  |
| order-change-reason.js foms:change-reason-required | static/js/orders/order-change-reason.js:246 |  | frontend/order_changes/history/reason.ts, frontend/order_edit/autosave/inline.ts 등 4곳 |  |
| order-delete-reason.js click | static/js/orders/order-delete-reason.js:13 |  | frontend/order_trash/page/delete-reason.ts, frontend/order_changes/history/reason.ts 등 84곳 |  |
| order-detail-fragment.js click | static/js/orders/order-detail-fragment.js:118 |  | frontend/order_detail/label-print.ts, frontend/order_detail/mobile/attachments.ts 등 84곳 |  |
| order-detail-fragment.js keydown | static/js/orders/order-detail-fragment.js:155 |  | frontend/order_detail/mobile/call-log.ts, frontend/order_detail/mobile/products.ts 등 18곳 |  |

## JS 누르는 자리 (24)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-order-timeline-sheet.js [data-foms-tl-open] | static/js/foms/foms-order-timeline-sheet.js:98 |  | frontend/order_detail/mobile/timeline.ts |  |
| foms-order-timeline-sheet.js [data-tl-toggle] | static/js/foms/foms-order-timeline-sheet.js:112 |  | frontend/order_detail/mobile/timeline.ts |  |
| foms-order-timeline-sheet.js .fos-tl-card | static/js/foms/foms-order-timeline-sheet.js:115 |  | frontend/order_detail/mobile/timeline.ts |  |
| order-items-md.js [data-od-items-md] | static/js/foms/order-items-md.js:104 |  | frontend/order_edit/items/view.ts |  |
| order-items-md.js [data-od-rail-index] | static/js/foms/order-items-md.js:106 |  | frontend/order_edit/items/view.ts |  |
| order-items-md.js [data-od-nav] | static/js/foms/order-items-md.js:108 |  | frontend/order_edit/items/view.ts |  |
| erp-date-multi.js .erp-order-mobile-form | static/js/orders/erp-date-multi.js:27 |  | frontend/order_edit/fields/date-multi.ts, frontend/order_edit/autosave/cohort.ts 등 4곳 |  |
| erp-order-autosave.js .erp-payment-confirm-btn | static/js/orders/erp-order-autosave.js:539 |  | frontend/order_edit/autosave/restore.ts, frontend/order_edit/shared/message-parts.ts 등 3곳 |  |
| erp-send-trace.js [data-erp-send-trace-toggle] | static/js/orders/erp-send-trace.js:269 |  | frontend/order_edit/fields/send-trace.ts |  |
| erp-spec-calc.js [data-erp="internal"] | static/js/orders/erp-spec-calc.js:508 |  | frontend/order_edit/items/calc.ts |  |
| erp-spec-calc.js [data-erp="option_detail"] | static/js/orders/erp-spec-calc.js:509 |  | frontend/order_edit/items/calc-fields.ts, frontend/order_edit/items/calc.ts 등 3곳 |  |
| erp-wdc-split.js .erp-wdc-split-frame-wrap | static/js/orders/erp-wdc-split.js:85 |  | frontend/order_edit/items/wdc-split.ts |  |
| foms-call-filter.js [data-foms-lastcall-scope] | static/js/orders/foms-call-filter.js:20 |  | frontend/order_detail/mobile/call-filter.ts |  |
| foms-call-filter.js [data-foms-lastcall-filter] | static/js/orders/foms-call-filter.js:47 |  | frontend/order_detail/mobile/call-filter.ts |  |
| foms-call-filter.js .foms-v2h-chip | static/js/orders/foms-call-filter.js:57 |  | frontend/order_detail/mobile/call-filter.ts |  |
| foms-call-log.js [data-foms-call-log-open] | static/js/orders/foms-call-log.js:255 |  | frontend/order_detail/mobile/call-log.ts |  |
| foms-call-log.js [data-foms-call-log-date-chip] | static/js/orders/foms-call-log.js:261 |  | frontend/order_detail/mobile/call-log.ts |  |
| foms-call-log.js [data-foms-call-log-mic] | static/js/orders/foms-call-log.js:270 |  | frontend/order_detail/mobile/call-log.ts |  |
| foms-call-log.js [data-foms-call-log-close] | static/js/orders/foms-call-log.js:279 |  | frontend/order_detail/mobile/call-log.ts |  |
| foms-call-log.js [data-foms-call-log-form] | static/js/orders/foms-call-log.js:286 |  | frontend/order_detail/mobile/call-log.ts |  |
| foms-call-log.js [name="measurement_date"] | static/js/orders/foms-call-log.js:309 |  | frontend/order_detail/mobile/call-log.ts |  |
| order-delete-reason.js [data-foms-delete-reason] | static/js/orders/order-delete-reason.js:14 |  | frontend/order_trash/page/delete-reason.ts |  |
| order-detail-fragment.js [data-foms-attach-strip] .erp-attach-thumb[data-view-url] | static/js/orders/order-detail-fragment.js:119, static/js/orders/order-detail-fragment.js:157 |  | frontend/order_edit/autosave/detail-thumbs.ts |  |
| order-detail-fragment.js [data-foms-attach-strip] | static/js/orders/order-detail-fragment.js:122 |  | frontend/order_edit/autosave/detail-thumbs.ts |  |

## JS 부르는 주소 (15)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-order-timeline-sheet.js /api/foms/fragment/order/ | static/js/foms/foms-order-timeline-sheet.js:74 |  | templates/order_detail/erp_mobile_order_timeline_sheet.html, frontend/order_detail/mobile/timeline.ts |  |
| urgent-call-order.js /api/foms/search?group=all&q= | static/js/foms/urgent-call-order.js:58 |  | frontend/order_detail/mobile/urgent-call.ts |  |
| erp-order-autosave.js /api/orders/erp/draft/autosave | static/js/orders/erp-order-autosave.js:22 |  | frontend/order_edit/autosave/save.ts |  |
| erp-order-autosave.js /api/orders/erp/draft | static/js/orders/erp-order-autosave.js:23 |  | frontend/order_edit/autosave/resume.ts, frontend/order_edit/autosave/save.ts 등 4곳 |  |
| erp-order-autosave.js /api/orders/erp/draft/discard | static/js/orders/erp-order-autosave.js:24 |  | frontend/order_edit/autosave/resume.ts |  |
| erp-order-autosave.js /api/orders/ | static/js/orders/erp-order-autosave.js:739 |  | frontend/order_edit/autosave/detail-refill.ts, frontend/order_edit/autosave/inline.ts 등 35곳 |  |
| erp-spec-calc.js /api/wdcalculator/products | static/js/orders/erp-spec-calc.js:121 |  | frontend/order_edit/items/catalog.ts |  |
| erp-spec-calc.js /api/wdcalculator/spec-field-presets | static/js/orders/erp-spec-calc.js:124 |  | frontend/order_edit/items/catalog.ts |  |
| erp-spec-calc.js /api/wdcalculator/additional-options/categories | static/js/orders/erp-spec-calc.js:127 |  | frontend/order_edit/items/catalog.ts |  |
| erp-stage-override.js /api/orders/workflow/stage-override/bulk | static/js/orders/erp-stage-override.js:485 |  | frontend/order_stage/override/send.ts |  |
| erp-stage-override.js /api/orders/ | static/js/orders/erp-stage-override.js:486 |  | frontend/order_stage/override/send.ts, frontend/order_changes/history/reason.ts 등 35곳 |  |
| foms-call-log.js /api/orders/ | static/js/orders/foms-call-log.js:220 |  | frontend/order_detail/mobile/call-log.ts, frontend/order_changes/history/reason.ts 등 35곳 |  |
| order-change-reason.js /api/orders/change-reason-codes | static/js/orders/order-change-reason.js:13, static/js/orders/order-change-reason.js:22 |  | frontend/order_changes/history/reason.ts |  |
| order-change-reason.js /api/orders/ | static/js/orders/order-change-reason.js:64 |  | frontend/order_changes/history/reason.ts, frontend/order_changes/history/restore.ts 등 35곳 |  |
| order-detail-fragment.js /api/orders/ | static/js/orders/order-detail-fragment.js:302 |  | frontend/order_detail/mobile/call-log.ts, frontend/order_detail/panel/attachment-list.ts 등 35곳 |  |

## JS 붙이는 표지 (24)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-order-timeline-sheet.js data-foms-tl-sheet-loading | static/js/foms/foms-order-timeline-sheet.js:31 |  | templates/order_detail/erp_mobile_order_timeline_sheet.html, frontend/order_detail/mobile/timeline.ts |  |
| order-items-md.js data-od-current | static/js/foms/order-items-md.js:88 |  | frontend/order_edit/items/view.ts |  |
| urgent-call-order.js data-foms-urgent-order-hit | static/js/foms/urgent-call-order.js:93 |  | frontend/order_detail/mobile/urgent-call.ts |  |
| urgent-call-order.js data-order-label | static/js/foms/urgent-call-order.js:94 |  | frontend/order_detail/mobile/urgent-call.ts |  |
| erp-discount-items.js data-erp-discount-bound | static/js/orders/erp-discount-items.js:192 |  | frontend/order_edit/fields/discounts.ts |  |
| erp-items-master-detail.js data-item-index | static/js/orders/erp-items-master-detail.js:169 |  | frontend/order_edit/items/master.ts, frontend/order_edit/shared/item-rows.ts 등 4곳 |  |
| erp-items-master-detail.js data-erp-md-controls-bound | static/js/orders/erp-items-master-detail.js:253 |  | frontend/order_edit/items/master.ts |  |
| erp-send-trace.js data-erp-alimtalk-trace-open | static/js/orders/erp-send-trace.js:167 |  | frontend/order_edit/fields/send-trace.ts |  |
| erp-send-trace.js data-foms-no-autodismiss | static/js/orders/erp-send-trace.js:171, static/js/orders/erp-send-trace.js:224 |  | frontend/order_edit/fields/send-trace.ts, templates/order_rules/shared/erp_stage_override_modal.html 등 6곳 |  |
| erp-send-trace.js data-erp-send-trace-toggle | static/js/orders/erp-send-trace.js:223 |  | frontend/order_edit/fields/send-trace.ts |  |
| erp-spec-calc.js data-erp-calc-trigger | static/js/orders/erp-spec-calc.js:162 |  | frontend/order_edit/items/calc-fields.ts |  |
| erp-spec-calc.js data-erp-calc-enhanced | static/js/orders/erp-spec-calc.js:524 |  | frontend/order_edit/items/calc.ts |  |
| erp-spec-picker.js data-search | static/js/orders/erp-spec-picker.js:317 |  | frontend/order_edit/items/pick-many.ts |  |
| erp-stage-override.js data-stage-code | static/js/orders/erp-stage-override.js:385 |  | frontend/order_stage/override/move.ts |  |
| erp-stage-override.js data-drawing-known | static/js/orders/erp-stage-override.js:407 |  | frontend/order_stage/override/move.ts |  |
| erp-stage-override.js data-drawing-status | static/js/orders/erp-stage-override.js:408 |  | frontend/order_stage/override/move.ts, frontend/order_stage/override/words.ts 등 4곳 |  |
| erp-stage-override.js data-bound | static/js/orders/erp-stage-override.js:634, static/js/orders/erp-stage-override.js:650, static/js/orders/erp-stage-override.js:655, static/js/orders/erp-stage-override.js:660 |  | frontend/order_stage/override/wire.ts, frontend/order_detail/panel/bulk.ts |  |
| erp-stage-override.js data-override-guard | static/js/orders/erp-stage-override.js:675 |  | frontend/order_stage/override/guard.ts |  |
| foms-call-log.js data-value | static/js/orders/foms-call-log.js:65 |  | frontend/order_detail/mobile/call-log.ts, templates/order_rules/shared/status_select_options.html |  |
| foms-call-log.js data-order-id | static/js/orders/foms-call-log.js:153 |  | frontend/order_detail/mobile/call-log.ts, templates/order_rules/shared/call_log_sheet.html 등 21곳 |  |
| order-delete-reason.js data-foms-reason-picked | static/js/orders/order-delete-reason.js:33 |  | frontend/order_trash/page/delete-reason.ts |  |
| order-detail-fragment.js data-loaded | static/js/orders/order-detail-fragment.js:326 |  | frontend/order_detail/panel/detail.ts, frontend/order_edit/autosave/detail-refill.ts |  |
| order-detail-fragment.js data-attach-phase | static/js/orders/order-detail-fragment.js:327, static/js/orders/order-detail-fragment.js:342 |  | frontend/order_detail/panel/detail.ts, frontend/order_edit/autosave/detail-refill.ts |  |
| order-detail-fragment.js data-attach-error | static/js/orders/order-detail-fragment.js:343 |  | frontend/order_edit/autosave/detail-refill.ts |  |

## 화면이 넘기는 주소 (6)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| order-detail-fragment.js data-view-url | static/js/orders/order-detail-fragment.js | ' + escapeHtml(viewUrl) + ' | frontend/order_edit/autosave/detail-item-files.ts, frontend/order_edit/autosave/detail-thumbs.ts |  |
| order-detail-fragment.js data-download-url | static/js/orders/order-detail-fragment.js | ' + escapeHtml(downloadUrl) + ' | frontend/order_edit/autosave/detail-item-files.ts, frontend/order_edit/autosave/detail-thumbs.ts |  |
| edit_order_body.html data-endpoint | templates/orders/partials/edit_order_body.html | {{ url_for('events.api_order_field_changes', order_id=order.id) }} | templates/order_edit/edit_order_body.html |  |
| erp_order_tab.html data-lookup-url | templates/orders/partials/erp_order_tab.html | {{ url_for('orders.api_open_orders_for_customer') }} | templates/order_edit/order_tab/banners.html, templates/order_new/wizard/step4_confirm.html |  |
| order_detail_mobile_v2.html data-foms-attachment-view-url | templates/orders/partials/order_detail_mobile_v2.html | {{ f.view_url }} | templates/order_detail/mobile_v2_attach.html |  |
| order_detail_mobile_v2.html data-foms-attachment-download-url | templates/orders/partials/order_detail_mobile_v2.html | {{ f.download_url }} | templates/order_detail/mobile_v2_attach.html |  |

## 설정 (2)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| FOMS_INLINE_EDIT_ENABLED | foms/api/erp_orders_structured.py |  | foms/areas/order_save/service/patch_fields.py (FOMS_INLINE_EDIT_ENABLED) |  |
| FOMS_ALIMTALK_AUTO_ENABLED | foms/services/erp_actions/preview.py |  | foms/areas/order_inbox/service/preview.py (FOMS_ALIMTALK_AUTO_ENABLED) |  |

## DB 칸 (196)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/erp_action_runners.py, foms/api/erp_order_draft.py, foms/api/erp_orders_blueprint.py, foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/api/orders/field_update.py, foms/api/orders/mobile_delete.py, foms/api/orders/qr.py, foms/api/orders/stage_override.py, foms/api/orders/status.py, foms/areas/my_tasks/queries/days.py, foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/queries/mine.py, foms/areas/my_tasks/queries/owners.py, foms/areas/my_tasks/service/gather.py, foms/areas/my_tasks/service/waiting.py, foms/services/auth/freelancer_orders.py, foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/runners.py, foms/services/erp_actions/views.py, foms/services/erp_order_deeplink.py, foms/services/jobs/tasks.py, foms/services/order_copy.py, foms/services/order_date_sync.py, foms/services/order_edit_view_context.py, foms/services/order_payment_sync.py, foms/services/orders/blueprint_projection.py, foms/services/orders/draft_guard.py, foms/services/orders/erp_flat_backfill.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/revision.py, foms/services/orders/sales_delivery_map.py, foms/services/orders/soft_delete.py, foms/services/orders/stage_override.py, foms/services/orders/structured_put_guards.py, foms/web/orders/edit.py, foms/web/orders/listing.py, foms/web/orders/trash.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_detail/queries/call_log.py 등 34곳 |  |
| orders.status | foms/api/erp_action_runners.py, foms/api/erp_order_draft.py, foms/api/erp_orders_blueprint.py, foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/api/orders/mobile_delete.py, foms/api/orders/qr.py, foms/api/orders/stage_override.py, foms/api/orders/status.py, foms/services/auth/freelancer_orders.py, foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py, foms/services/erp_order_deeplink.py, foms/services/order_copy.py, foms/services/order_date_sync.py, foms/services/orders/draft_guard.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/stage_override.py, foms/services/orders/trash_mirror.py, foms/web/orders/edit.py, foms/web/orders/listing.py, foms/web/orders/trash.py |  | foms/areas/order_list/queries/listing.py, foms/areas/order_lookup/queries/calendar.py 등 6곳 |  |
| orders.erp_stage_code | foms/api/erp_action_runners.py, foms/areas/my_tasks/queries/mine.py, foms/services/erp_order_deeplink.py, foms/services/orders/order_transition_service.py |  | foms/areas/order_lookup/queries/open_orders.py, foms/areas/order_rules/service/item_construction_view.py |  |
| orders.received_date | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/areas/order_list/queries/listing.py, foms/areas/order_lookup/queries/calendar.py 등 3곳 |  |
| orders.received_time | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/areas/order_list/queries/listing.py, foms/areas/order_save/queries/draft_session.py |  |
| orders.customer_name | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/api/orders/mobile_delete.py, foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/service/gather.py, foms/services/order_copy.py, foms/services/orders/sales_delivery_map.py, foms/web/orders/edit.py, foms/web/orders/listing.py, foms/web/orders/trash.py |  | foms/areas/order_lookup/queries/open_orders.py, foms/areas/order_new/queries/draft_payload.py 등 5곳 |  |
| orders.phone | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/service/gather.py, foms/services/order_copy.py, foms/services/orders/sales_delivery_map.py, foms/web/orders/edit.py, foms/web/orders/listing.py, foms/web/orders/trash.py |  | foms/areas/order_rules/queries/sales_delivery_map.py, foms/areas/order_save/queries/draft_session.py 등 3곳 |  |
| orders.address | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/service/gather.py, foms/services/order_copy.py, foms/services/orders/order_create.py, foms/services/orders/sales_delivery_map.py, foms/web/orders/edit.py, foms/web/orders/listing.py, foms/web/orders/trash.py |  | foms/areas/order_lookup/queries/open_orders.py, foms/areas/order_rules/queries/sales_delivery_map.py 등 4곳 |  |
| orders.product | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/web/orders/edit.py, foms/web/orders/listing.py, foms/web/orders/trash.py |  | foms/areas/order_save/queries/draft_session.py, foms/areas/order_trash/queries/orders.py |  |
| orders.options | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/services/orders/blueprint_projection.py, foms/services/orders/sales_delivery_map.py, foms/services/orders/structured_put_guards.py, foms/web/orders/listing.py, foms/web/orders/trash.py |  | foms/areas/order_list/queries/listing.py, foms/areas/order_save/queries/draft_session.py 등 3곳 |  |
| orders.notes | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/web/orders/edit.py, foms/web/orders/listing.py, foms/web/orders/trash.py |  | foms/areas/order_list/queries/listing.py, foms/areas/order_save/queries/draft_session.py 등 3곳 |  |
| orders.deleted_at | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/api/orders/mobile_delete.py, foms/api/orders/stage_override.py, foms/services/orders/soft_delete.py, foms/web/orders/trash.py |  | foms/areas/order_new/queries/draft_payload.py, foms/areas/order_trash/queries/orders.py |  |
| orders.created_at | foms/api/erp_order_draft.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py, foms/services/order_edit_view_context.py, foms/services/orders/blueprint_projection.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/soft_delete.py |  | foms/areas/order_new/queries/draft_payload.py |  |
| orders.is_regional | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/web/orders/listing.py |  | foms/areas/order_list/queries/listing.py |  |
| orders.construction_type | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/web/orders/listing.py |  | foms/areas/order_edit/service/save_edit.py, foms/areas/order_list/service/copy.py 등 3곳 |  |
| orders.shipping_scheduled_date | foms/api/erp_order_draft.py, foms/web/orders/edit.py |  | foms/areas/order_save/service/put_save.py |  |
| orders.is_erp_order | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/services/orders/draft_guard.py, foms/services/orders/order_create.py, foms/web/orders/listing.py |  | foms/areas/order_detail/routes/fragment.py, foms/areas/order_detail/routes/page.py 등 7곳 |  |
| orders.raw_order_text | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/areas/order_lookup/queries/calendar.py, foms/areas/order_save/queries/draft_session.py |  |
| orders.structured_data | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/api/orders/stage_override.py, foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/queries/mine.py, foms/areas/my_tasks/queries/owners.py, foms/areas/my_tasks/service/days.py, foms/areas/my_tasks/service/dialogs.py, foms/areas/my_tasks/service/gather.py, foms/areas/my_tasks/service/waiting.py, foms/core/order_doc.py, foms/services/erp_actions/runners.py, foms/services/erp_order_deeplink.py, foms/services/order_copy.py, foms/services/order_date_sync.py, foms/services/order_payment_sync.py, foms/services/orders/blueprint_projection.py, foms/services/orders/erp_flat_backfill.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/sales_delivery_map.py, foms/services/orders/soft_delete.py, foms/services/orders/stage_override.py, foms/web/orders/edit.py, foms/web/orders/listing.py, foms/web/orders/trash.py |  | foms/areas/order_new/queries/draft_payload.py, foms/areas/order_new/service/create.py 등 7곳 |  |
| orders.structured_confidence | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/services/order_copy.py, foms/web/orders/listing.py |  | foms/areas/order_save/queries/draft_session.py |  |
| order_drafts.id | foms/api/erp_order_draft.py, foms/api/erp_order_draft_send.py, foms/services/order_draft_service.py |  | foms/areas/order_new/service/drafts.py |  |
| order_drafts.user_id | foms/api/erp_order_draft.py, foms/api/erp_order_draft_send.py, foms/services/order_draft_service.py |  | foms/areas/order_new/queries/drafts.py, foms/areas/order_new/queries/send.py 등 3곳 |  |
| order_drafts.order_id | foms/api/erp_order_draft.py, foms/services/order_draft_service.py |  | foms/areas/order_new/service/drafts.py |  |
| order_drafts.draft_key | foms/api/erp_order_draft.py, foms/api/erp_order_draft_send.py, foms/services/order_draft_service.py |  | foms/areas/order_new/queries/drafts.py, foms/areas/order_new/queries/send.py 등 3곳 |  |
| order_drafts.step | foms/api/erp_order_draft.py, foms/services/order_draft_service.py |  | foms/areas/order_new/service/drafts.py |  |
| order_drafts.payload | foms/api/erp_order_draft.py, foms/api/erp_order_draft_send.py, foms/services/order_draft_service.py |  | foms/areas/order_new/service/drafts.py |  |
| order_drafts.created_at | foms/api/erp_order_draft.py |  | 없앰: 도구가 orders.created_at 을 초안 칸으로 잘못 뽑음 | 없앰 |
| order_drafts.updated_at | foms/api/erp_order_draft.py, foms/services/order_draft_service.py |  | foms/areas/order_new/service/drafts.py |  |
| order_drafts.expires_at | foms/api/erp_order_draft.py, foms/services/order_draft_service.py |  | foms/areas/order_new/service/drafts.py |  |
| order_drafts.send_history | foms/api/erp_order_draft.py, foms/api/erp_order_draft_send.py, foms/services/order_draft_service.py |  | foms/areas/order_new/service/drafts.py |  |
| order_events.id | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/api/orders/status.py, foms/areas/my_tasks/service/gather.py, foms/services/auth/freelancer_orders.py, foms/services/erp_mobile_order_display.py, foms/services/order_date_sync.py, foms/services/order_edit_view_context.py, foms/services/order_payment_history.py, foms/services/order_payment_sync.py, foms/services/order_timeline_v3.py, foms/services/orders/assignment.py, foms/services/orders/blueprint_projection.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/soft_delete.py, foms/services/orders/stage_override.py |  | foms/areas/order_changes/queries/undo.py, foms/areas/order_edit/queries/view_context.py 등 4곳 |  |
| order_events.order_id | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/api/orders/status.py, foms/services/auth/freelancer_orders.py, foms/services/erp_mobile_order_display.py, foms/services/order_date_sync.py, foms/services/order_edit_view_context.py, foms/services/order_payment_history.py, foms/services/order_payment_sync.py, foms/services/order_timeline_v3.py, foms/services/orders/assignment.py, foms/services/orders/blueprint_projection.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/soft_delete.py, foms/services/orders/stage_override.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_changes/queries/undo.py 등 24곳 |  |
| order_events.event_type | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/api/orders/status.py, foms/services/auth/freelancer_orders.py, foms/services/erp_mobile_order_display.py, foms/services/order_date_sync.py, foms/services/order_edit_view_context.py, foms/services/order_payment_history.py, foms/services/order_payment_sync.py, foms/services/orders/assignment.py, foms/services/orders/blueprint_projection.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/soft_delete.py, foms/services/orders/stage_override.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_changes/service/restore_change.py 등 21곳 |  |
| order_events.payload | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/api/orders/status.py, foms/services/erp_mobile_order_display.py, foms/services/order_date_sync.py, foms/services/order_payment_history.py, foms/services/order_payment_sync.py, foms/services/order_timeline_v3.py, foms/services/orders/assignment.py, foms/services/orders/blueprint_projection.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/soft_delete.py, foms/services/orders/stage_override.py |  | foms/areas/order_changes/service/restore_change.py, foms/areas/order_changes/service/undo_event.py 등 17곳 |  |
| order_events.created_by_user_id | foms/api/erp_order_draft.py, foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/api/orders/status.py, foms/services/auth/freelancer_orders.py, foms/services/order_date_sync.py, foms/services/order_edit_view_context.py, foms/services/order_payment_history.py, foms/services/order_payment_sync.py, foms/services/order_timeline_v3.py, foms/services/orders/assignment.py, foms/services/orders/blueprint_projection.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/soft_delete.py, foms/services/orders/stage_override.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_changes/service/restore_change.py 등 21곳 |  |
| order_events.created_at | foms/api/erp_order_draft.py, foms/services/erp_mobile_order_display.py, foms/services/order_edit_view_context.py, foms/services/order_payment_history.py, foms/services/order_timeline_v3.py, foms/services/orders/assignment.py, foms/services/orders/blueprint_projection.py, foms/services/orders/order_create.py, foms/services/orders/order_transition_service.py, foms/services/orders/soft_delete.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_edit/queries/view_context.py 등 9곳 |  |
| users.id | foms/api/erp_order_draft_send.py, foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/api/orders/stage_override.py, foms/areas/my_tasks/queries/owners.py, foms/services/erp_actions/preview.py, foms/services/erp_actions/views.py, foms/services/order_copy.py, foms/services/order_edit_view_context.py, foms/services/order_payment_history.py, foms/services/order_timeline_v3.py, foms/services/orders/assignment.py, foms/services/orders/order_create.py, foms/web/orders/listing.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_changes/queries/undo.py 등 16곳 |  |
| orders.blueprint_image_url | foms/api/erp_orders_blueprint.py, foms/services/orders/blueprint_projection.py |  | foms/services/order_storage_cleanup.py |  |
| orders.original_status | foms/api/erp_orders_structured.py, foms/services/orders/trash_mirror.py, foms/web/orders/trash.py |  | foms/areas/order_list/service/bulk.py, foms/areas/order_trash/service/trash_mirror.py 등 3곳 |  |
| orders.is_self_measurement | foms/api/erp_orders_structured.py, foms/areas/my_tasks/queries/mine.py, foms/services/order_copy.py, foms/web/orders/listing.py |  | foms/areas/order_edit/service/save_edit.py, foms/areas/order_list/service/copy.py 등 4곳 |  |
| orders.structured_schema_version | foms/api/erp_orders_structured.py, foms/services/orders/order_create.py |  | foms/areas/order_save/queries/draft_session.py |  |
| orders.structured_updated_at | foms/api/erp_orders_structured.py, foms/services/orders/order_create.py |  | foms/areas/order_save/queries/draft_session.py |  |
| orders.mutation_version | foms/api/erp_orders_structured.py, foms/api/orders/mobile_delete.py, foms/services/orders/order_create.py, foms/services/orders/revision.py |  | foms/areas/order_new/service/create.py, foms/areas/order_rules/service/mutation.py 등 3곳 |  |
| users.name | foms/api/erp_orders_structured.py, foms/api/orders/call_log.py, foms/services/erp_actions/preview.py, foms/services/erp_actions/views.py, foms/services/order_edit_view_context.py, foms/services/order_payment_history.py, foms/services/order_timeline_v3.py, foms/web/orders/listing.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_changes/queries/undo.py 등 6곳 |  |
| security_logs.id | foms/api/orders/mobile_delete.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/runners.py, foms/services/orders/change_reason.py |  | foms/areas/order_changes/queries/reasons.py |  |
| security_logs.user_id | foms/api/orders/mobile_delete.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/runners.py |  | foms/areas/order_changes/service/restore_change.py, foms/areas/order_changes/service/undo_event.py 등 9곳 |  |
| security_logs.message | foms/api/orders/mobile_delete.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/runners.py |  | foms/areas/order_changes/service/restore_change.py, foms/areas/order_changes/service/undo_event.py 등 9곳 |  |
| security_logs.action | foms/api/orders/mobile_delete.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/runners.py, foms/services/orders/change_reason.py |  | foms/areas/order_changes/queries/reasons.py, foms/areas/order_changes/service/restore_change.py 등 7곳 |  |
| security_logs.target_type | foms/api/orders/mobile_delete.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/runners.py |  | foms/areas/order_changes/service/restore_change.py, foms/areas/order_inbox/service/lifecycle.py 등 6곳 |  |
| security_logs.target_id | foms/api/orders/mobile_delete.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/runners.py |  | foms/areas/order_changes/service/restore_change.py, foms/areas/order_inbox/service/lifecycle.py 등 6곳 |  |
| security_logs.detail | foms/api/orders/mobile_delete.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/runners.py, foms/services/orders/change_reason.py |  | foms/areas/order_changes/queries/reasons.py, foms/areas/order_inbox/service/lifecycle.py 등 6곳 |  |
| order_schedule_dates.id | foms/areas/my_tasks/queries/days.py, foms/areas/my_tasks/service/gather.py, foms/services/order_date_sync.py |  | foms/areas/order_lookup/queries/calendar.py |  |
| order_schedule_dates.order_id | foms/areas/my_tasks/queries/days.py, foms/services/order_date_sync.py |  | foms/areas/order_lookup/queries/calendar.py, foms/areas/order_lookup/queries/open_orders.py 등 3곳 |  |
| order_schedule_dates.kind | foms/areas/my_tasks/queries/days.py, foms/areas/my_tasks/service/days.py, foms/areas/my_tasks/service/gather.py, foms/services/order_date_sync.py |  | foms/areas/order_lookup/queries/open_orders.py, foms/areas/order_rules/service/date_specs.py 등 3곳 |  |
| order_schedule_dates.date | foms/areas/my_tasks/queries/days.py, foms/areas/my_tasks/service/days.py, foms/areas/my_tasks/service/gather.py, foms/services/order_date_sync.py |  | foms/areas/order_lookup/queries/calendar.py, foms/areas/order_lookup/queries/open_orders.py 등 4곳 |  |
| order_assignments.id | foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/queries/mine.py, foms/areas/my_tasks/queries/owners.py, foms/services/orders/assignment.py, foms/services/orders/order_create.py |  | foms/areas/order_new/service/create.py, foms/areas/order_rules/service/assignment.py |  |
| order_assignments.order_id | foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/queries/mine.py, foms/areas/my_tasks/queries/owners.py, foms/services/orders/assignment.py, foms/services/orders/order_create.py |  | foms/areas/order_new/service/create.py, foms/areas/order_rules/queries/assignment.py 등 3곳 |  |
| order_assignments.domain | foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/queries/mine.py, foms/areas/my_tasks/queries/owners.py, foms/services/orders/assignment.py, foms/services/orders/order_create.py |  | foms/areas/order_new/service/create.py, foms/areas/order_rules/queries/assignment.py 등 3곳 |  |
| order_assignments.user_id | foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/queries/mine.py, foms/areas/my_tasks/queries/owners.py, foms/services/orders/assignment.py, foms/services/orders/order_create.py |  | foms/areas/order_new/service/create.py, foms/areas/order_rules/service/assignment.py |  |
| order_assignments.active | foms/areas/my_tasks/queries/documents.py, foms/areas/my_tasks/queries/mine.py, foms/areas/my_tasks/queries/owners.py, foms/services/orders/assignment.py, foms/services/orders/order_create.py |  | foms/areas/order_new/service/create.py, foms/areas/order_rules/queries/assignment.py 등 3곳 |  |
| orders.partner_org_id | foms/areas/my_tasks/queries/mine.py, foms/services/orders/structured_put_guards.py |  | foms/areas/order_save/queries/put_guards.py |  |
| orders.regional_sales_order_upload | foms/areas/my_tasks/queries/mine.py, foms/web/orders/listing.py |  | foms/areas/order_new/service/page_form.py (regional_sales_order_upload), foms/areas/order_field/service/field_values.py (regional_sales_order_upload) |  |
| orders.regional_blueprint_sent | foms/areas/my_tasks/queries/mine.py, foms/web/orders/listing.py |  | foms/areas/order_new/service/page_form.py (regional_blueprint_sent), foms/areas/order_field/service/field_values.py (regional_blueprint_sent) |  |
| orders.regional_order_upload | foms/areas/my_tasks/queries/mine.py, foms/web/orders/listing.py |  | foms/areas/order_new/service/page_form.py (regional_order_upload), foms/areas/order_field/service/field_values.py (regional_order_upload) |  |
| orders.measurement_completed | foms/areas/my_tasks/queries/mine.py, foms/web/orders/listing.py |  | foms/areas/order_new/service/page_form.py (measurement_completed), foms/areas/order_field/service/field_values.py (measurement_completed) |  |
| orders.erp_stage_updated_at | foms/areas/my_tasks/queries/mine.py, foms/services/orders/order_transition_service.py |  | foms/areas/order_rules/service/transition_commands.py |  |
| orders.as_axis_status | foms/areas/my_tasks/queries/mine.py |  | foms/services/as_dashboard_helpers.py |  |
| order_assignments.source | foms/areas/my_tasks/queries/mine.py, foms/areas/my_tasks/queries/owners.py, foms/services/orders/assignment.py, foms/services/orders/order_create.py |  | foms/areas/order_new/service/create.py, foms/areas/order_rules/service/assignment.py |  |
| orders.manager_name | foms/areas/my_tasks/queries/owners.py, foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/services/erp_dashboard_search.py, foms/services/schedule_recommendations.py |  |
| order_freelancer_links.id | foms/areas/my_tasks/queries/owners.py, foms/services/auth/freelancer_orders.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py |  |
| order_freelancer_links.order_id | foms/areas/my_tasks/queries/owners.py, foms/services/auth/freelancer_orders.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py |  |
| order_freelancer_links.user_id | foms/areas/my_tasks/queries/owners.py, foms/services/auth/freelancer_orders.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py |  |
| users.is_active | foms/areas/my_tasks/queries/owners.py, foms/services/erp_actions/preview.py, foms/services/orders/assignment.py, foms/services/orders/order_create.py, foms/web/orders/listing.py |  | foms/areas/order_changes/queries/undo.py, foms/areas/order_inbox/queries/preview.py 등 3곳 |  |
| order_share_tokens.id | foms/areas/my_tasks/service/gather.py |  | 뺌: 내 할 일 구역이 옮겼다 | 뺌 |
| order_share_tokens.kind | foms/areas/my_tasks/service/gather.py |  | 뺌: 내 할 일 구역이 옮겼다 | 뺌 |
| erp_action_proposals.id | foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/lifecycle.py, foms/areas/order_inbox/queries/views.py 등 4곳 |  |
| erp_action_proposals.action | foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/freshness.py, foms/areas/order_inbox/queries/views.py 등 4곳 |  |
| erp_action_proposals.order_id | foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/freshness.py, foms/areas/order_inbox/queries/lifecycle.py 등 6곳 |  |
| erp_action_proposals.params | foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.status | foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/freshness.py, foms/areas/order_inbox/queries/lifecycle.py 등 5곳 |  |
| erp_action_proposals.dedupe_key | foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py |  | foms/areas/order_inbox/queries/lifecycle.py, foms/areas/order_inbox/service/lifecycle.py 등 3곳 |  |
| erp_action_proposals.expires_at | foms/services/erp_actions/freshness.py, foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/freshness.py, foms/areas/order_inbox/service/lifecycle.py 등 3곳 |  |
| erp_action_proposals.proposed_by | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py, foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.preview | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.reason | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.evidence | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.level | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.reject_code | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py, foms/areas/order_inbox/service/views.py |  |
| erp_action_proposals.base_version | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.source_kind | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.source_ref | foms/services/erp_actions/lifecycle.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.decided_by | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py, foms/areas/order_inbox/service/views.py |  |
| erp_action_proposals.decided_at | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py, foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.decided_action | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py |  |
| erp_action_proposals.view_ms | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py |  |
| erp_action_proposals.edited_params | foms/services/erp_actions/lifecycle.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.result | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py, foms/areas/order_inbox/service/notice_retry.py 등 3곳 |  |
| erp_action_proposals.error_code | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py, foms/areas/order_inbox/service/views.py |  |
| erp_action_proposals.snoozed_until | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/views.py |  |
| erp_action_proposals.snoozed_by | foms/services/erp_actions/lifecycle.py |  | foms/areas/order_inbox/service/lifecycle.py |  |
| erp_action_proposals.created_at | foms/services/erp_actions/lifecycle.py, foms/services/erp_actions/views.py |  | foms/areas/order_inbox/service/lifecycle.py, foms/areas/order_inbox/service/views.py |  |
| users.team | foms/services/erp_actions/preview.py, foms/services/orders/order_create.py, foms/web/orders/listing.py |  | foms/areas/order_inbox/queries/preview.py, foms/areas/order_new/queries/page_staff.py |  |
| brain_objects.id | foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py |  |
| brain_objects.item_key | foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py |  |
| brain_objects.name | foms/services/erp_actions/views.py |  | 없앰: 도구가 직원 이름(User.name)을 잘못 뽑음 | 없앰 |
| brain_objects.status | foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py |  |
| brain_objects.visibility | foms/services/erp_actions/views.py |  | foms/areas/order_inbox/queries/views.py |  |
| order_freelancer_links.created_at | foms/services/erp_actions/views.py |  | 없앰: 도구가 AI 제안 기록의 created_at 을 잘못 뽑음 | 없앰 |
| users.created_at | foms/services/erp_actions/views.py, foms/services/order_edit_view_context.py, foms/services/order_payment_history.py, foms/services/order_timeline_v3.py, foms/services/orders/assignment.py, foms/services/orders/order_create.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_changes/service/field_history.py 등 8곳 |  |
| order_attachments.id | foms/services/erp_mobile_order_display.py, foms/services/erp_product_items.py, foms/services/jobs/tasks.py, foms/services/orders/blueprint_projection.py |  | foms/areas/order_rules/queries/card_files.py |  |
| order_attachments.order_id | foms/services/erp_mobile_order_display.py, foms/services/erp_product_items.py, foms/services/orders/blueprint_projection.py |  | foms/areas/order_new/service/draft_attachments.py, foms/areas/order_rules/queries/card_files.py 등 3곳 |  |
| order_attachments.filename | foms/services/erp_mobile_order_display.py, foms/services/erp_product_items.py, foms/services/orders/blueprint_projection.py |  | foms/areas/order_new/service/draft_attachments.py |  |
| order_attachments.category | foms/services/erp_mobile_order_display.py, foms/services/erp_product_items.py |  | foms/areas/order_new/service/draft_attachments.py, foms/areas/order_rules/queries/card_files.py 등 3곳 |  |
| order_attachments.created_at | foms/services/erp_mobile_order_display.py, foms/services/erp_product_items.py, foms/services/orders/blueprint_projection.py |  | foms/areas/order_rules/queries/card_files.py, foms/areas/order_rules/queries/product_items.py |  |
| order_attachments.storage_key | foms/services/erp_product_items.py, foms/services/orders/blueprint_projection.py |  | foms/areas/order_new/service/draft_attachments.py |  |
| notifications.id | foms/services/jobs/tasks.py |  | foms/areas/order_inbox/service/notify.py |  |
| notifications.notification_type | foms/services/jobs/tasks.py |  | foms/areas/order_inbox/service/notify.py |  |
| order_attachments.thumbnail_key | foms/services/jobs/tasks.py |  | foms/areas/order_new/service/draft_attachments.py |  |
| orders.is_cabinet | foms/services/order_copy.py, foms/web/orders/listing.py |  | foms/areas/order_edit/service/save_edit.py, foms/areas/order_list/service/copy.py |  |
| orders.regional_memo | foms/services/order_copy.py |  | foms/areas/order_lookup/queries/calendar.py |  |
| orders.shipping_fee | foms/services/order_copy.py |  | foms/areas/order_list/service/copy.py |  |
| order_schedule_dates.source | foms/services/order_date_sync.py |  | foms/areas/order_rules/service/date_specs.py |  |
| order_schedule_dates.item_index | foms/services/order_date_sync.py |  | foms/areas/order_rules/service/date_specs.py |  |
| order_schedule_dates.item_id | foms/services/order_date_sync.py |  | foms/areas/order_rules/service/date_specs.py |  |
| order_drafts.schema_version | foms/services/order_draft_service.py |  | foms/areas/order_new/service/drafts.py |  |
| users.username | foms/services/order_edit_view_context.py |  | foms/areas/order_edit/queries/view_context.py |  |
| order_assignments.assigned_at | foms/services/orders/assignment.py, foms/services/orders/order_create.py |  | foms/areas/order_new/service/create.py, foms/areas/order_rules/service/assignment.py |  |
| order_assignments.assigned_by_user_id | foms/services/orders/assignment.py, foms/services/orders/order_create.py |  | foms/areas/order_new/service/create.py, foms/areas/order_rules/service/assignment.py |  |
| order_assignments.released_at | foms/services/orders/assignment.py |  | foms/areas/order_rules/service/assignment.py |  |
| order_assignments.released_by_user_id | foms/services/orders/assignment.py |  | foms/areas/order_rules/service/assignment.py |  |
| order_assignments.release_reason | foms/services/orders/assignment.py |  | foms/areas/order_rules/service/assignment.py |  |
| order_change_reasons.id | foms/services/orders/change_reason.py |  | foms/areas/order_changes/queries/reasons.py |  |
| order_change_reasons.change_set_id | foms/services/orders/change_reason.py |  | foms/areas/order_changes/queries/reasons.py, foms/areas/order_changes/service/reasons.py |  |
| order_change_reasons.order_id | foms/services/orders/change_reason.py |  | foms/areas/order_changes/service/reasons.py |  |
| order_change_reasons.reason_code | foms/services/orders/change_reason.py |  | foms/areas/order_changes/queries/reasons.py, foms/areas/order_changes/service/reasons.py |  |
| order_change_reasons.reason_note | foms/services/orders/change_reason.py |  | foms/areas/order_changes/service/reasons.py |  |
| order_change_reasons.actor_user_id | foms/services/orders/change_reason.py |  | foms/areas/order_changes/service/reasons.py |  |
| order_change_reasons.created_at | foms/services/orders/change_reason.py |  | foms/areas/order_changes/queries/reasons.py |  |
| order_field_changes.id | foms/services/orders/change_reason.py, foms/services/orders/field_restore.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_changes/queries/undo.py |  |
| order_field_changes.change_set_id | foms/services/orders/change_reason.py, foms/services/orders/field_restore.py, foms/services/orders/order_field_change_writer.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_changes/queries/reasons.py 등 3곳 |  |
| order_field_changes.order_id | foms/services/orders/change_reason.py, foms/services/orders/field_restore.py, foms/services/orders/order_field_change_writer.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_changes/queries/undo.py 등 3곳 |  |
| order_field_changes.actor_user_id | foms/services/orders/change_reason.py, foms/services/orders/field_restore.py, foms/services/orders/order_field_change_writer.py |  | foms/areas/order_changes/queries/history.py, foms/areas/order_rules/service/field_change_writer.py |  |
| order_field_changes.created_at | foms/services/orders/change_reason.py |  | foms/areas/order_changes/queries/history.py |  |
| security_logs.timestamp | foms/services/orders/change_reason.py |  | foms/areas/order_changes/queries/reasons.py |  |
| order_tasks.id | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/queries/auto_tasks.py |  |
| order_tasks.order_id | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/queries/auto_tasks.py, foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.title | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.status | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/queries/auto_tasks.py, foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.owner_team | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.owner_user_id | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.due_date | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.meta | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.task_uuid | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.version | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.provenance | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.created_at | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_tasks.updated_at | foms/services/orders/erp_automation.py |  | foms/areas/order_stage/service/auto_tasks.py |  |
| order_field_changes.path | foms/services/orders/field_restore.py, foms/services/orders/order_field_change_writer.py |  | foms/areas/order_rules/service/field_change_writer.py |  |
| order_field_changes.path_template | foms/services/orders/field_restore.py, foms/services/orders/order_field_change_writer.py |  | foms/areas/order_rules/service/field_change_writer.py |  |
| order_field_changes.before_value | foms/services/orders/field_restore.py, foms/services/orders/order_field_change_writer.py |  | foms/areas/order_rules/service/field_change_writer.py |  |
| order_field_changes.after_value | foms/services/orders/field_restore.py, foms/services/orders/order_field_change_writer.py |  | foms/areas/order_rules/service/field_change_writer.py |  |
| order_mutation_receipts.read_receipt_id | foms/services/orders/gate_helpers.py, foms/services/orders/revision.py |  | foms/areas/order_rules/queries/gates.py, foms/areas/order_rules/service/mutation.py |  |
| order_mutation_receipts.actor_user_id | foms/services/orders/gate_helpers.py, foms/services/orders/revision.py |  | foms/areas/order_rules/queries/gates.py, foms/areas/order_rules/queries/mutation.py |  |
| order_mutation_receipts.policy_id | foms/services/orders/gate_helpers.py, foms/services/orders/revision.py |  | foms/areas/order_rules/queries/gates.py, foms/areas/order_rules/queries/mutation.py |  |
| order_mutation_receipts.idempotency_key | foms/services/orders/gate_helpers.py, foms/services/orders/revision.py |  | foms/areas/order_rules/queries/gates.py, foms/areas/order_rules/queries/mutation.py |  |
| order_item_identities.id | foms/services/orders/item_identity.py |  | foms/areas/order_rules/queries/item_identity.py |  |
| order_item_identities.order_id | foms/services/orders/item_identity.py |  | foms/areas/order_rules/queries/item_identity.py |  |
| order_item_identities.item_index | foms/services/orders/item_identity.py |  | foms/areas/order_rules/queries/item_identity.py |  |
| order_item_identities.is_active | foms/services/orders/item_identity.py |  | foms/areas/order_rules/queries/item_identity.py |  |
| order_item_identities.created_at | foms/services/orders/item_identity.py |  | foms/areas/order_rules/queries/item_identity.py |  |
| order_field_changes.item_index | foms/services/orders/order_field_change_writer.py |  | foms/areas/order_rules/service/field_change_writer.py |  |
| order_field_changes.item_uid | foms/services/orders/order_field_change_writer.py |  | foms/areas/order_rules/service/field_change_writer.py |  |
| order_field_changes.item_name | foms/services/orders/order_field_change_writer.py |  | foms/areas/order_rules/service/field_change_writer.py |  |
| order_field_changes.op | foms/services/orders/order_field_change_writer.py |  | foms/areas/order_rules/service/field_change_writer.py |  |
| orders.erp_drawing_updated_at | foms/services/orders/order_transition_service.py |  | foms/areas/order_rules/service/transition_commands.py |  |
| order_mutation_read_resources.read_receipt_id | foms/services/orders/revision.py |  | foms/areas/order_rules/queries/mutation.py |  |
| order_mutation_read_resources.order_id | foms/services/orders/revision.py |  | foms/areas/order_rules/queries/mutation.py |  |
| order_mutation_read_resources.resulting_version | foms/services/orders/revision.py |  | foms/areas/order_rules/queries/mutation.py |  |
| order_mutation_read_resources.changed_cache_families_json | foms/services/orders/revision.py |  | foms/areas/order_rules/queries/mutation.py |  |
| order_mutation_receipts.id | foms/services/orders/revision.py |  | foms/areas/order_rules/queries/mutation.py, foms/areas/order_rules/service/mutation.py |  |
| order_mutation_receipts.scope_hash | foms/services/orders/revision.py |  | foms/areas/order_rules/service/mutation.py |  |
| order_mutation_receipts.request_hash | foms/services/orders/revision.py |  | foms/areas/order_rules/service/mutation.py |  |
| order_mutation_receipts.response_status | foms/services/orders/revision.py |  | foms/areas/order_rules/service/mutation.py |  |
| order_mutation_receipts.response_body | foms/services/orders/revision.py |  | foms/areas/order_rules/service/mutation.py |  |
| order_mutation_receipts.resulting_versions | foms/services/orders/revision.py |  | foms/areas/order_rules/service/mutation.py |  |
| order_mutation_receipts.read_expires_at | foms/services/orders/revision.py |  | foms/areas/order_rules/service/mutation.py |  |
| order_mutation_receipts.expires_at | foms/services/orders/revision.py |  | foms/areas/order_rules/service/mutation.py |  |
| orders.measurement_date | foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/areas/order_list/queries/listing.py |  |
| orders.measurement_time | foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/areas/order_list/queries/listing.py |  |
| orders.completion_date | foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/areas/order_list/queries/listing.py, foms/areas/order_lookup/queries/calendar.py |  |
| orders.scheduled_date | foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/areas/order_list/queries/listing.py |  |
| orders.as_received_date | foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/areas/order_lookup/queries/calendar.py |  |
| orders.as_completed_date | foms/web/orders/edit.py, foms/web/orders/listing.py |  | foms/areas/order_lookup/queries/calendar.py |  |
| orders.payment_amount | foms/web/orders/listing.py |  | foms/areas/order_edit/service/save_edit.py |  |
| orders.cabinet_status | foms/web/orders/listing.py |  | foms/areas/order_edit/service/save_edit.py |  |
| users.role | foms/web/orders/listing.py |  | foms/areas/order_inbox/service/notify.py, foms/areas/order_new/queries/page_staff.py |  |
