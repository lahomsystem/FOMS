# 기능 목록: 채널톡

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (10)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| POST /api/channel/push-manual | foms/api/channel/channel_integration.py:857 | 대기열 side_effect · 바깥 channel_client.py, storage.py · 저장 · 표 domain_side_effect_outbox, order_attachments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/channel_push/routes/push.py (api_channel_push_manual) | 답 channel_push_send |
| GET /api/channel/push-preview | foms/api/channel/channel_integration.py:966 | 바깥 storage.py · 저장 · 표 order_attachments, orders, security_logs, users | foms/areas/channel_push/routes/preview.py (api_channel_push_preview) | 답 channel_push_read, 답 channel_push_send |
| POST /api/channel/push-estimate | foms/api/channel/channel_integration.py:1095 | 대기열 side_effect · 바깥 channel_client.py, storage.py · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/channel_push/routes/quote_image.py (api_channel_push_estimate) | 답 channel_push_send |
| GET /api/channel/health | foms/api/channel/channel_integration.py:1433 | 표 channel_delivery_logs, channel_inbound_event_logs | foms/areas/channel_push/routes/health.py (api_channel_health) | 답 channel_push_read |
| GET /api/channel/admin/delivery-status | foms/api/channel/channel_integration.py:1454 | 저장 · 표 channel_delivery_logs, channel_inbound_event_logs, security_logs, users | foms/areas/channel_push/routes/health.py (api_channel_admin_delivery_status) | 답 channel_push_read |
| GET/POST/PUT /api/channel/functions/v1 | foms/api/channel/channel_functions.py:149 | 바깥 channel_client.py, channel_send.py, cs_agent/channel_read.py, storage.py · 저장 · 표 channel_manager_links, notification_events, notification_user_states, notifications, order_assignments, order_freelancer_links, order_schedule_dates, orders, security_logs, system_settings, users | foms/areas/channel_inbound/routes/functions.py (handle_function) | 답 channel_inbound |
| GET/POST/PUT /api/channel/functions | foms/api/channel/channel_functions.py:149 | 바깥 channel_client.py, channel_send.py, cs_agent/channel_read.py, storage.py · 저장 · 표 channel_manager_links, notification_events, notification_user_states, notifications, order_assignments, order_freelancer_links, order_schedule_dates, orders, security_logs, system_settings, users | foms/areas/channel_inbound/routes/functions.py (handle_function) | 답 channel_inbound |
| POST /api/channel/webhooks | foms/api/channel/channel_webhooks.py:26 | 대기열 channeltalk_inbound · 저장 · 표 channel_webhook_conflicts, channel_webhook_intents, channel_webhook_jobs, channel_webhook_receipts | foms/areas/channel_inbound/routes/webhooks.py (handle_webhook) | 답 channel_inbound |
| GET /channel/wam/ | foms/api/channel/channel_wam.py:18 |  | foms/areas/channel_inbound/routes/short_link.py (wam_retired) | 답 channel_inbound |
| GET /w/<token> | foms/api/channel/channel_wam.py:23 | 표 security_signing_state | foms/areas/channel_inbound/routes/short_link.py (redirect_short_wam_link) | 답 channel_inbound |

## 뒤에서 도는 일 (4)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/channel_client.py, foms/services/channel_policy.py, foms/services/channel_token_cache.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다 | 뺌 |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/channel_client.py, foms/services/channel_inbound.py, foms/services/channel_send.py, foms/services/channel_token_cache.py | 뺌: 뒤에서 도는 일이라 옛 자리에 둔다. 새 코드는 foms/areas/channel_inbound/service/job.py 에 만들어 두었다 | 답 channel_inbound |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/services/channel_client.py | 뺌: 남의 구역(부르기만 함) | 옛 자리 그대로 |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/services/channel_client.py | 뺌: 남의 구역(부르기만 함) | 옛 자리 그대로 |

## 빌려 쓰는 곳 (56)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/cs/as_construction_push.py → channel_integration.run_manual_push | foms/api/cs/as_construction_push.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_construction_push.py → channel_as_push_cycle.PUSH_HISTORY_KEY | foms/api/cs/as_construction_push.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_construction_push.py → channel_as_push_cycle.judge_as_push | foms/api/cs/as_construction_push.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_construction_push.py → channel_dispatch.dispatch_order_event | foms/api/cs/as_construction_push.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → channel_client.is_configured | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → channel_draft_push.collect_draft_measure_files | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → channel_draft_push.push_measure_room_for_draft | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → channel_measure_message.build_measure_push_text | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → channel_integration.run_manual_push | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → channel_as_attachments.last_pushed_max_attachment_id | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/channel_push.py → channel_integration.run_manual_push | foms/api/partner/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → channel.channel_functions_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → channel.channel_integration_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → channel.channel_shortlink_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → channel.channel_webhooks_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/channel_read.py → channel_client._OPEN_API_BASE | foms/services/cs_agent/channel_read.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/channel_read.py → channel_client._open_api_headers | foms/services/cs_agent/channel_read.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/drafting.py → channel_client._open_api_headers | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → channel_identity.get_user_by_manager_id | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → channel_send.CHAT_ID | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → channel_as_push_cycle.judge_as_push | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → channel_inbound.process_inbound_job | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_file_removed.py → channel_manager_room.resolve_manager_room | foms/services/notifications/drawing_file_removed.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_file_removed.py → channel_policy.build_message_blocks | foms/services/notifications/drawing_file_removed.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_file_removed.py → channel_policy.get_routing_group_id | foms/services/notifications/drawing_file_removed.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_delivery.py → channel_policy.build_message_blocks | foms/services/notifications/measure_same_day_delivery.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_delivery.py → channel_policy.get_routing_group_id | foms/services/notifications/measure_same_day_delivery.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → channel_as_push_cycle.PUSH_HISTORY_KEY | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → channel_as_push_cycle.judge_as_push | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/channel_push.py → channel_as_message.format_schedule_date_korean | foms/services/partners/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/channel_push.py → channel_measure_message.build_measure_push_text | foms/services/partners/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/channel_push.py → channel_measure_message.slice_for_channel_push | foms/services/partners/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → channel_client.build_channel_bot_name | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → channel_client.is_configured | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → channel_client.send_group_message | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → channel_policy.ChannelGroupBlockedError | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → channel_policy.get_routing_group_id | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/auth/routes.py → channel_manager_room.normalize_channel_group_id | foms/web/auth/routes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_create_disable.py → channel_order.consume | tools/ops/channel_create_disable.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_create_disable.py → channel_order.create_flag | tools/ops/channel_create_disable.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_create_enable.py → channel_order.consume | tools/ops/channel_create_enable.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_create_enable.py → channel_order.create_flag | tools/ops/channel_create_enable.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_activate.py → channel_order.consume | tools/ops/channel_key_rotation_activate.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_activate.py → channel_order.state_ops | tools/ops/channel_key_rotation_activate.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_finalize.py → channel_order.consume | tools/ops/channel_key_rotation_finalize.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_finalize.py → channel_order.key_state | tools/ops/channel_key_rotation_finalize.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_finalize.py → channel_order.state_ops | tools/ops/channel_key_rotation_finalize.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_prepare.py → channel_order.consume | tools/ops/channel_key_rotation_prepare.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_prepare.py → channel_order.state_ops | tools/ops/channel_key_rotation_prepare.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_recovery_create.py → channel_order.consume | tools/ops/channel_recovery_create.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_recovery_create.py → channel_order.receipt_ops | tools/ops/channel_recovery_create.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_recovery_ignore.py → channel_order.consume | tools/ops/channel_recovery_ignore.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_recovery_ignore.py → channel_order.receipt_ops | tools/ops/channel_recovery_ignore.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_retention_extend.py → channel_order.consume | tools/ops/channel_retention_extend.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_retention_extend.py → channel_order.receipt_ops | tools/ops/channel_retention_extend.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_foms_remediation_readiness.py → worker.evaluate_readiness | tools/ops/check_foms_remediation_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (17)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/share.py → templates/channel/wam_error.html | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/foundation/erp-pro/01-intro-tokens.css → templates/channel/wam_error.html | static/css/foundation/erp-pro/01-intro-tokens.css | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_main.html → templates/partials/shared/channel_mark.html | templates/measurement/partials/dashboard_main.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/mobile_list.html → templates/partials/shared/channel_mark.html | templates/measurement/partials/mobile_list.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/tablet_split_body.html → templates/partials/shared/channel_mark.html | templates/measurement/partials/tablet_split_body.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/index.html → templates/partials/shared/channel_mark.html | templates/orders/index.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_grid.html → templates/partials/shared/channel_mark.html | templates/orders/partials/dashboard_grid.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_styles.html → static/css/components/foms-channel-mark.css | templates/orders/partials/dashboard_styles.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/orders/erp-channel-push.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-channel-push-confirm.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_tab.html → templates/orders/partials/erp_channel_push_resend_modal.html | templates/orders/partials/erp_order_tab.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_tab_mobile.html → templates/orders/partials/erp_channel_push_picker_modal.html | templates/orders/partials/erp_order_tab_mobile.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_tab_mobile.html → templates/orders/partials/erp_channel_push_resend_modal.html | templates/orders/partials/erp_order_tab_mobile.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/tablet_dashboard_sheet.html → templates/partials/shared/channel_mark.html | templates/orders/partials/tablet_dashboard_sheet.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/tablet_workqueue_grid.html → templates/partials/shared/channel_mark.html | templates/orders/partials/tablet_workqueue_grid.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/erp_mobile_queue_card_v2.html → templates/partials/shared/channel_mark.html | templates/partials/shared/erp_mobile_queue_card_v2.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/components/foms-channel-mark.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## JS 듣는 움직임 (2)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| erp-channel-push-confirm.js click | static/js/orders/erp-channel-push-confirm.js:107, static/js/orders/erp-channel-push-confirm.js:196 |  | 뺌: 주문 창 구역이 옮겼다(frontend/order_edit/panels/push-confirm.ts) | 뺌 |
| erp-channel-push-confirm.js hidden.bs.modal | static/js/orders/erp-channel-push-confirm.js:122, static/js/orders/erp-channel-push-confirm.js:210 |  | 뺌: 주문 창 구역이 옮겼다(frontend/order_edit/panels/push-confirm.ts) | 뺌 |

## JS 내보내는 신호 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| erp-channel-push-confirm.js foms:channel-push-trace-update | static/js/orders/erp-channel-push-confirm.js:74 |  | 뺌: 주문 창 구역이 옮겼다(frontend/order_edit/panels/push-confirm.ts) | 뺌 |

## 화면 요소 (11)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| wam_error.html <a> href=#wam-main 본문으로 건너뛰기 | templates/channel/wam_error.html:26 |  | 뺌: 오류 화면의 틀은 옛것을 그대로 쓴다(foms/areas/channel_inbound/routes/short_link.py 가 부른다) | 답 channel_inbound |
| erp_channel_push_picker_modal.html <button> data-bs-dismiss=modal 닫기 | templates/orders/partials/erp_channel_push_picker_modal.html:8 | type=button | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_picker_modal.html) | 뺌 |
| erp_channel_push_picker_modal.html <button> data-erp-push-kind=measurement | templates/orders/partials/erp_channel_push_picker_modal.html:12 | type=button | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_picker_modal.html) | 뺌 |
| erp_channel_push_picker_modal.html <button> data-erp-push-kind=measure_room | templates/orders/partials/erp_channel_push_picker_modal.html:16 | type=button | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_picker_modal.html) | 뺌 |
| erp_channel_push_picker_modal.html <button> data-erp-push-kind=drawing | templates/orders/partials/erp_channel_push_picker_modal.html:20 | type=button | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_picker_modal.html) | 뺌 |
| erp_channel_push_picker_modal.html <button> data-erp-push-kind=as | templates/orders/partials/erp_channel_push_picker_modal.html:24 | type=button | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_picker_modal.html) | 뺌 |
| erp_channel_push_picker_modal.html <button> data-bs-dismiss=modal 취소 | templates/orders/partials/erp_channel_push_picker_modal.html:31 | type=button | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_picker_modal.html) | 뺌 |
| erp_channel_push_resend_modal.html <button> data-bs-dismiss=modal 닫기 | templates/orders/partials/erp_channel_push_resend_modal.html:8 | type=button | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_resend_modal.html) | 뺌 |
| erp_channel_push_resend_modal.html <textarea> id=erp-channel-push-resend-note | templates/orders/partials/erp_channel_push_resend_modal.html:12 |  | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_resend_modal.html) | 뺌 |
| erp_channel_push_resend_modal.html <button> data-bs-dismiss=modal 취소 | templates/orders/partials/erp_channel_push_resend_modal.html:17 | type=button | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_resend_modal.html) | 뺌 |
| erp_channel_push_resend_modal.html <button> id=erp-channel-push-resend-send-btn | templates/orders/partials/erp_channel_push_resend_modal.html:19 | type=button | 뺌: 주문 창 구역이 옮겼다(templates/order_edit/panels/erp_channel_push_resend_modal.html) | 뺌 |

## 설정 (22)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| CHANNEL_PUSH_ENABLED | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_PUSH_ENABLED) | 답 channel_push_read |
| CHANNEL_COMMAND_ENABLED | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_COMMAND_ENABLED) | 답 channel_push_read |
| CHANNEL_WAM_ENABLED | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_WAM_ENABLED) | 답 channel_push_read |
| CHANNEL_WEBHOOK_ENABLED | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_WEBHOOK_ENABLED) | 답 channel_push_read |
| CHANNEL_INBOUND_CREATE_ENABLED | foms/api/channel/channel_integration.py, foms/services/channel_inbound.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_INBOUND_CREATE_ENABLED), foms/areas/channel_inbound/service/job.py (CHANNEL_INBOUND_CREATE_ENABLED) | 답 channel_push_read, 답 channel_inbound |
| CHANNEL_WRITE_ACTION_ENABLED | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_WRITE_ACTION_ENABLED) | 답 channel_push_read |
| CHANNEL_APP_SECRET | foms/api/channel/channel_integration.py, foms/services/channel_client.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_APP_SECRET) | 답 channel_push_read |
| CHANNEL_ID | foms/api/channel/channel_integration.py, foms/services/channel_client.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_ID) | 답 channel_push_read |
| CHANNEL_SIGNING_KEY | foms/api/channel/channel_integration.py, foms/services/channel_security.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_SIGNING_KEY), foms/areas/channel_inbound/service/signing.py (CHANNEL_SIGNING_KEY) | 답 channel_push_read, 답 channel_inbound |
| FOMS_BASE_URL | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/readiness.py (FOMS_BASE_URL), foms/areas/channel_push/service/policy.py (FOMS_BASE_URL) | 답 channel_push_read, 답 channel_push_send |
| CHANNEL_REPLAY_WINDOW_SECONDS | foms/api/channel/channel_integration.py, foms/services/channel_security.py |  | foms/areas/channel_push/service/readiness.py (CHANNEL_REPLAY_WINDOW_SECONDS), foms/areas/channel_inbound/routes/signature.py (CHANNEL_REPLAY_WINDOW_SECONDS) | 답 channel_push_read, 답 channel_inbound |
| CHANNEL_GROUP_MEASUREMENT | foms/services/channel_client.py |  | foms/areas/channel_push/service/policy.py (CHANNEL_GROUP_MEASUREMENT) | 답 channel_push_send |
| CHANNEL_GROUP_CONSTRUCTION | foms/services/channel_client.py |  | 뺌: 채널톡 통로는 옛 자리에 두고 foms/core/channeltalk.py 로 부른다 | 옛 자리 그대로 |
| CHANNEL_GROUP_GENERAL | foms/services/channel_client.py |  | 뺌: 채널톡 통로는 옛 자리에 두고 foms/core/channeltalk.py 로 부른다 | 옛 자리 그대로 |
| CHANNEL_ALLOWED_GROUP_IDS | foms/services/channel_inbound.py |  | foms/areas/channel_inbound/service/receive.py (CHANNEL_ALLOWED_GROUP_IDS) | 답 channel_inbound |
| CHANNEL_GROUP_URGENT_MEASURE | foms/services/channel_policy.py |  | foms/areas/channel_push/service/policy.py (CHANNEL_GROUP_URGENT_MEASURE) | 시험 tests/areas/channel_push/test_room_texts_same.py |
| CHANNEL_SIGNING_KEY_HAUD | foms/services/channel_security.py |  | foms/areas/channel_inbound/service/signing.py (CHANNEL_SIGNING_KEY_HAUD) | 시험 tests/areas/channel_inbound/test_gate_same.py |
| CHANNEL_SIGNING_KEY_LAHOM | foms/services/channel_security.py |  | foms/areas/channel_inbound/service/signing.py (CHANNEL_SIGNING_KEY_LAHOM) | 시험 tests/areas/channel_inbound/test_gate_same.py |
| CHANNEL_INBOUND_ENABLED | foms/services/channel_security.py |  | foms/areas/channel_inbound/routes/signature.py (CHANNEL_INBOUND_ENABLED) | 답 channel_inbound |
| RAILWAY_ENVIRONMENT | foms/services/channel_security.py |  | foms/areas/channel_inbound/service/startup.py (RAILWAY_ENVIRONMENT) | 시험 tests/areas/channel_inbound/test_tokens_same.py |
| REDIS_URL | foms/services/channel_token_cache.py |  | 뺌: 채널톡 통로는 옛 자리에 두고 foms/core/channeltalk.py 로 부른다 | 옛 자리 그대로 |
| RAILWAY_PROJECT_NAME | foms/services/channel_token_cache.py |  | 뺌: 채널톡 통로는 옛 자리에 두고 foms/core/channeltalk.py 로 부른다 | 옛 자리 그대로 |

## DB 칸 (121)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| channel_delivery_logs.id | foms/api/channel/channel_integration.py, foms/services/channel_delivery.py |  | foms/areas/channel_push/queries/delivery.py | 답 channel_push_read |
| channel_delivery_logs.event_key | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/delivery.py (recent_delivery_logs) | 답 channel_push_read |
| channel_delivery_logs.source_type | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/delivery.py (recent_delivery_logs) | 답 channel_push_read |
| channel_delivery_logs.source_id | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/delivery.py (recent_delivery_logs) | 답 channel_push_read |
| channel_delivery_logs.target_type | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/delivery.py (recent_delivery_logs) | 답 channel_push_read |
| channel_delivery_logs.target_id | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/delivery.py (recent_delivery_logs) | 답 channel_push_read |
| channel_delivery_logs.status | foms/api/channel/channel_integration.py, foms/services/channel_delivery.py |  | foms/areas/channel_push/queries/delivery.py | 답 channel_push_read |
| channel_delivery_logs.retry_count | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/delivery.py (recent_delivery_logs) | 답 channel_push_read |
| channel_delivery_logs.last_error | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/delivery.py (recent_delivery_logs) | 답 channel_push_read |
| channel_delivery_logs.order_id | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/delivery.py (recent_delivery_logs) | 답 channel_push_read |
| channel_delivery_logs.created_at | foms/api/channel/channel_integration.py, foms/services/channel_delivery.py |  | foms/areas/channel_push/queries/delivery.py | 답 channel_push_read |
| orders.id | foms/api/channel/channel_integration.py, foms/services/channel_quick_actions.py, foms/services/security/channel_order/creation.py |  | foms/areas/channel_inbound/service/quick_actions.py, foms/areas/channel_push/queries/push_order.py | 답 channel_inbound, 답 channel_push_read |
| orders.customer_name | foms/api/channel/channel_integration.py, foms/services/channel_quick_actions.py |  | foms/areas/channel_inbound/service/quick_actions.py | 답 channel_inbound |
| orders.status | foms/api/channel/channel_integration.py, foms/services/channel_quick_actions.py, foms/services/security/channel_order/creation.py |  | foms/areas/channel_inbound/service/quick_actions.py | 답 channel_inbound |
| orders.created_at | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/push_order.py (active_order) | 답 channel_push_read, 답 channel_push_send |
| orders.manager_name | foms/api/channel/channel_integration.py, foms/services/channel_quick_actions.py |  | foms/areas/channel_inbound/service/quick_actions.py | 답 channel_inbound |
| orders.structured_data | foms/api/channel/channel_integration.py, foms/services/channel_quick_actions.py |  | foms/areas/channel_inbound/service/quick_actions.py, foms/areas/channel_push/service/push_checks.py | 답 channel_inbound, 답 channel_push_send |
| order_attachments.id | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/push_order.py | 답 channel_push_read, 답 channel_push_send |
| order_attachments.order_id | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/push_order.py | 답 channel_push_read, 답 channel_push_send |
| order_attachments.filename | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/push_order.py (attachments_of, attachments_to_choose) | 답 channel_push_read, 답 channel_push_send |
| order_attachments.file_type | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/push_order.py (attachments_of, attachments_to_choose) | 답 channel_push_read, 답 channel_push_send |
| order_attachments.category | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/push_order.py | 답 channel_push_read, 답 channel_push_send |
| order_attachments.storage_key | foms/api/channel/channel_integration.py |  | foms/services/drawing_confirm_cleanup.py | 답 channel_push_send |
| order_attachments.thumbnail_key | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/push_order.py (attachments_of, attachments_to_choose) | 답 channel_push_read, 답 channel_push_send |
| order_attachments.created_at | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/queries/push_order.py (attachments_of, attachments_to_choose) | 답 channel_push_read, 답 channel_push_send |
| order_events.id | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/push_record.py | 답 channel_push_send |
| order_events.order_id | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/push_record.py | 답 channel_push_send |
| order_events.event_type | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/push_record.py | 답 channel_push_send |
| order_events.payload | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/push_record.py | 답 channel_push_send |
| order_events.created_by_user_id | foms/api/channel/channel_integration.py |  | foms/areas/channel_push/service/push_record.py | 답 channel_push_send |
| order_events.created_at | foms/api/channel/channel_integration.py |  | foms/services/notifications/haud_consult_alert.py | 답 channel_inbound |
| channel_delivery_logs.parent_delivery_id | foms/services/channel_delivery.py |  | foms/areas/channel_push/queries/delivery.py | 답 channel_push_read |
| channel_inbound_event_logs.id | foms/services/channel_delivery.py, foms/services/channel_inbound.py, foms/services/security/channel_order/create_flag.py, foms/services/security/channel_order/creation.py, foms/services/security/channel_order/key_state.py, foms/services/security/channel_order/receipt_ops.py, foms/services/security/channel_order/worker.py |  | foms/areas/channel_inbound/queries/event_log.py, foms/areas/channel_push/queries/delivery.py | 답 channel_inbound, 답 channel_push_read |
| channel_inbound_event_logs.status | foms/services/channel_delivery.py, foms/services/channel_inbound.py, foms/services/security/channel_order/creation.py, foms/services/security/channel_order/receipt_ops.py |  | foms/areas/channel_inbound/queries/event_log.py, foms/areas/channel_inbound/service/receive.py 등 3곳 | 답 channel_inbound, 답 channel_push_read |
| channel_inbound_event_logs.received_at | foms/services/channel_delivery.py, foms/services/channel_inbound.py, foms/services/security/channel_order/worker.py |  | foms/areas/channel_inbound/queries/event_log.py, foms/areas/channel_push/queries/delivery.py | 답 channel_inbound, 답 channel_push_read |
| channel_manager_links.channel_manager_id | foms/services/channel_identity.py |  | foms/areas/channel_inbound/queries/identity.py | 답 channel_inbound |
| channel_manager_links.is_active | foms/services/channel_identity.py |  | foms/areas/channel_inbound/queries/identity.py | 답 channel_inbound |
| users.is_active | foms/services/channel_identity.py, foms/services/security/channel_order/creation.py |  | foms/areas/channel_inbound/queries/identity.py | 답 channel_inbound |
| channel_inbound_event_logs.provider_event_id | foms/services/channel_inbound.py |  | foms/areas/channel_inbound/service/receive.py | 답 channel_inbound |
| channel_inbound_event_logs.dedupe_key | foms/services/channel_inbound.py |  | foms/areas/channel_inbound/service/receive.py | 답 channel_inbound |
| channel_inbound_event_logs.creation_key | foms/services/channel_inbound.py |  | foms/areas/channel_inbound/service/receive.py | 답 channel_inbound |
| channel_inbound_event_logs.payload_hash | foms/services/channel_inbound.py |  | foms/areas/channel_inbound/service/receive.py | 답 channel_inbound |
| channel_inbound_event_logs.raw_payload | foms/services/channel_inbound.py, foms/services/security/channel_order/creation.py |  | foms/areas/channel_inbound/service/receive.py | 답 channel_inbound |
| channel_inbound_event_logs.chat_type | foms/services/channel_inbound.py |  | foms/areas/channel_inbound/service/receive.py | 답 channel_inbound |
| channel_inbound_event_logs.source_chat_id | foms/services/channel_inbound.py |  | foms/areas/channel_inbound/service/receive.py | 답 channel_inbound |
| channel_inbound_event_logs.parsed_result | foms/services/channel_inbound.py |  | foms/areas/channel_inbound/service/job.py | 답 channel_inbound |
| channel_inbound_event_logs.error_reason | foms/services/channel_inbound.py |  | foms/areas/channel_inbound/service/job.py | 답 channel_inbound |
| channel_inbound_event_logs.processed_at | foms/services/channel_inbound.py, foms/services/security/channel_order/creation.py, foms/services/security/channel_order/receipt_ops.py |  | foms/areas/channel_inbound/queries/event_log.py | 답 channel_inbound |
| channel_inbound_event_logs.receipt_state | foms/services/channel_inbound.py, foms/services/security/channel_order/create_flag.py, foms/services/security/channel_order/creation.py, foms/services/security/channel_order/receipt_ops.py, foms/services/security/channel_order/worker.py |  | foms/areas/channel_inbound/service/job.py | 답 channel_inbound |
| users.name | foms/services/channel_manager_room.py |  | foms/areas/channel_push/service/manager_room.py | 답 channel_push_read, 답 channel_push_send |
| users.channel_drawing_group_id | foms/services/channel_manager_room.py |  | foms/areas/channel_push/service/manager_room.py | 답 channel_push_read, 답 channel_push_send |
| orders.received_date | foms/services/channel_quick_actions.py |  | foms/areas/channel_inbound/service/quick_actions.py | 답 channel_inbound |
| orders.phone | foms/services/channel_quick_actions.py |  | foms/areas/channel_inbound/service/quick_actions.py | 답 channel_inbound |
| orders.address | foms/services/channel_quick_actions.py |  | foms/areas/channel_inbound/service/quick_actions.py | 답 channel_inbound |
| orders.product | foms/services/channel_quick_actions.py |  | foms/areas/channel_inbound/service/quick_actions.py | 답 channel_inbound |
| orders.measurement_date | foms/services/channel_quick_actions.py |  | foms/areas/channel_inbound/service/quick_actions.py | 답 channel_inbound |
| orders.scheduled_date | foms/services/channel_quick_actions.py |  | foms/areas/channel_inbound/service/quick_actions.py | 답 channel_inbound |
| channel_webhook_conflicts.id | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_conflicts.receipt_id | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_conflicts.content_hash | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_conflicts.source | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_conflicts.observed_at | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_conflicts.created_at | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_intents.id | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_intents.receipt_id | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_intents.intent_type | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_intents.created_at | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_jobs.id | foms/services/channel_security.py |  | foms/areas/channel_inbound/service/accept.py | 답 channel_inbound |
| channel_webhook_jobs.receipt_id | foms/services/channel_security.py |  | foms/areas/channel_inbound/service/accept.py | 답 channel_inbound |
| channel_webhook_jobs.status | foms/services/channel_security.py |  | foms/areas/channel_inbound/service/accept.py | 답 channel_inbound |
| channel_webhook_jobs.legacy_log_id | foms/services/channel_security.py |  | foms/areas/channel_inbound/service/accept.py | 답 channel_inbound |
| channel_webhook_jobs.created_at | foms/services/channel_security.py |  | foms/areas/channel_inbound/service/accept.py | 답 channel_inbound |
| channel_webhook_jobs.updated_at | foms/services/channel_security.py |  | foms/areas/channel_inbound/service/accept.py | 답 channel_inbound |
| channel_webhook_receipts.id | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_receipts.source | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_receipts.content_hash | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_receipts.accepted_at | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_receipts.dedup_expires_at | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_receipts.envelope | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py | 답 channel_inbound |
| channel_webhook_receipts.created_at | foms/services/channel_security.py |  | foms/areas/channel_inbound/queries/receipts.py, foms/areas/channel_inbound/service/accept.py | 답 channel_inbound |
| channel_create_flag.id | foms/services/security/channel_order/create_flag.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_create_flag.state | foms/services/security/channel_order/create_flag.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_create_flag.version | foms/services/security/channel_order/create_flag.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_create_flag.updated_at | foms/services/security/channel_order/create_flag.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_create_flag.updated_by_admin_user_id | foms/services/security/channel_order/create_flag.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.created_order_id | foms/services/security/channel_order/creation.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.created_order_ref | foms/services/security/channel_order/creation.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| orders.is_erp_order | foms/services/security/channel_order/creation.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| users.id | foms/services/security/channel_order/creation.py |  | foms/core/access.py, foms/services/erp_actions/notify.py 등 5곳 | 답 channel_inbound |
| users.team | foms/services/security/channel_order/creation.py |  | foms/services/notifications/muted_teams.py, foms/services/notifications/recipients.py | 답 channel_inbound |
| channel_inbound_event_logs.key_generation | foms/services/security/channel_order/key_state.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.sealed_secret | foms/services/security/channel_order/key_state.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.id | foms/services/security/channel_order/key_state.py, foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.mode | foms/services/security/channel_order/key_state.py, foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.generation | foms/services/security/channel_order/key_state.py, foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.active_key_id | foms/services/security/channel_order/key_state.py, foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.previous_key_id | foms/services/security/channel_order/key_state.py, foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.previous_key_ciphertext | foms/services/security/channel_order/key_state.py, foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.previous_not_after | foms/services/security/channel_order/key_state.py, foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.retention_deadline | foms/services/security/channel_order/receipt_ops.py, foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.retention_alert_stage | foms/services/security/channel_order/receipt_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.legal_hold | foms/services/security/channel_order/receipt_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.version | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.pending_key_id | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.active_key_ciphertext | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.pending_key_ciphertext | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.prepared_key_artifact_sha256 | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.prepared_rollout_artifact_sha256 | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.prepared_at | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.activated_at | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.updated_at | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_key_state.updated_by_admin_user_id | foms/services/security/channel_order/state_ops.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.create_attempts | foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.lease_owner_hash | foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.lease_token | foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_event_logs.lease_expires_at | foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_worker_heartbeats.worker_kind | foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_worker_heartbeats.last_heartbeat_at | foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_worker_heartbeats.oldest_lag_seconds | foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_worker_heartbeats.metadata_json | foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
| channel_inbound_worker_heartbeats.updated_at | foms/services/security/channel_order/worker.py |  | 뺌: 채널톡 글로 주문 만들기는 옮기지 않는다 | 뺌 |
