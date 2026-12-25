# 기능 목록: 알림

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (42)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /erp/api/notifications | foms/api/notifications/__init__.py:171 | 표 notification_user_states, notifications, orders, system_settings, users | foms/areas/alerts/routes/bell.py:api_notifications_list |  |
| GET /erp/api/notifications/badge | foms/api/notifications/__init__.py:248 | 표 notification_user_states, users | foms/areas/alerts/routes/bell.py:api_notifications_badge |  |
| GET /erp/api/notifications/pending-interrupts | foms/api/notifications/__init__.py:288 | 표 notification_user_states, notifications, orders, users | foms/areas/alerts/routes/bell.py:api_notifications_pending_interrupts |  |
| GET /erp/api/notifications/pending-urgent | foms/api/notifications/__init__.py:374 | 표 notification_user_states, notifications, users | foms/areas/alerts/routes/bell.py:api_notifications_pending_urgent |  |
| POST /erp/api/notifications/<int:notification_id>/read | foms/api/notifications/__init__.py:427 | 저장 · 표 notification_events, notification_user_states, notifications | foms/areas/alerts/routes/bell_write.py:api_notification_mark_read |  |
| POST /erp/api/notifications/read-all | foms/api/notifications/__init__.py:468 | 저장 · 표 notification_events, notification_user_states | foms/areas/alerts/routes/bell_write.py:api_notifications_mark_all_read |  |
| POST /erp/api/notifications/<int:notification_id>/archive | foms/api/notifications/__init__.py:511 | 저장 · 표 notification_events, notification_user_states, security_logs | foms/areas/alerts/routes/bell_write.py:api_notification_archive |  |
| POST /erp/api/notifications/archive-all | foms/api/notifications/__init__.py:548 | 저장 · 표 notification_events, notification_user_states, security_logs | foms/areas/alerts/routes/bell_write.py:api_notifications_archive_all |  |
| POST /erp/api/notifications/<int:notification_id>/ack | foms/api/notifications/__init__.py:597 | 저장 · 표 notification_events, notification_user_states | foms/areas/alerts/routes/bell_write.py:api_notification_ack |  |
| GET /erp/api/urgent-targets | foms/api/notifications/__init__.py:668 | 표 system_settings, users | foms/areas/alerts/routes/urgent.py:api_urgent_targets |  |
| POST /erp/api/notifications/send | foms/api/notifications/__init__.py:687 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_settings, users | foms/areas/alerts/routes/send.py:api_notifications_send |  |
| POST /erp/api/urgent-call | foms/api/notifications/__init__.py:1016 | 대기열 side_effect · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, orders, security_logs, system_settings, users | foms/areas/alerts/routes/urgent.py:api_urgent_call |  |
| GET /erp/api/notifications/push/vapid-public-key | foms/api/notifications/push.py:169 | | foms/areas/alerts/routes/push.py:vapid_public_key |  |
| DELETE/POST /erp/api/notifications/push/subscribe | foms/api/notifications/push.py:182 | 저장 · 표 notification_push_subscriptions | foms/areas/alerts/routes/push.py:subscribe |  |
| POST /erp/api/notifications/push/test | foms/api/notifications/push.py:294 | 바깥 notifications/push_sender.py · 저장 · 표 notification_push_subscriptions | foms/areas/alerts/routes/push.py:push_test |  |
| POST /erp/api/notifications/push/event | foms/api/notifications/push.py:338 | 저장 · 표 notification_events, notification_user_states | foms/areas/alerts/routes/push.py:push_event |  |
| GET /erp/api/notifications/push/health | foms/api/notifications/push.py:414 | | foms/areas/alerts/routes/push.py:push_health |  |
| GET /erp/api/notifications/push/subscriptions-status | foms/api/notifications/push.py:451 | 표 notification_events, notification_push_subscriptions, users | foms/areas/alerts/routes/push.py:push_subscriptions_status |  |
| GET /erp/api/notifications/mobile-state | foms/api/notifications/push.py:465 | 표 notification_push_subscriptions, notification_user_states, users | foms/areas/alerts/routes/push.py:mobile_state |  |
| GET /admin/alimtalk-failures | foms/web/admin/alimtalk_failures.py:279 | 저장 · 표 domain_side_effect_outbox, order_events, orders, security_logs, users | foms/areas/alimtalk/routes/failures.py:alimtalk_failures |  |
| GET /api/kakao/alimtalk/preview/<int:order_id> | foms/api/kakao/__init__.py:66 | 저장 · 표 orders, security_logs, users | foms/areas/alimtalk/routes/api.py:api_alimtalk_preview |  |
| POST /api/kakao/alimtalk/send-manual/<int:order_id> | foms/api/kakao/__init__.py:94 | 저장 · 표 order_events, orders, security_logs, users | foms/areas/alimtalk/routes/api.py:api_alimtalk_send_manual |  |
| POST /api/kakao/alimtalk/confirm-channel/<int:order_id> | foms/api/kakao/__init__.py:146 | 저장 · 표 orders, security_logs, users | foms/areas/alimtalk/routes/api.py:api_alimtalk_confirm_channel |  |
| GET /api/admin/notices | foms/api/notices/__init__.py:133 | 표 notice_acks, notices, partner_orgs, users | foms/areas/notice_board/routes/admin_api.py:api_create_notice |  |
| GET /api/admin/notices/audience-options | foms/api/notices/__init__.py:143 | 표 partner_orgs, users | foms/areas/notice_board/routes/admin_api.py:audience_options |  |
| POST /api/admin/notices/images | foms/api/notices/__init__.py:152 | 바깥 storage.py · 저장 · 표 security_logs | foms/areas/notice_board/routes/admin_api.py:upload_image |  |
| GET /api/admin/notices/images/file | foms/api/notices/__init__.py:180 | 바깥 storage.py | foms/areas/notice_board/routes/admin_api.py:admin_image_file |  |
| POST /api/admin/notices | foms/api/notices/__init__.py:189 | 대기열 push_for_notification · 바깥 notifications/push_sender.py · 저장 · 표 notice_acks, notices, notification_events, notification_push_subscriptions, notification_user_states, notifications, order_freelancer_links, orders, partner_orgs, security_logs, system_settings, users | foms/areas/notice_board/routes/admin_api.py:api_create_notice |  |
| GET /api/admin/notices/<int:notice_id> | foms/api/notices/__init__.py:211 | 표 notices, partner_orgs | foms/areas/notice_board/routes/admin_api.py:api_delete_notice |  |
| PUT /api/admin/notices/<int:notice_id> | foms/api/notices/__init__.py:223 | 대기열 push_for_notification · 바깥 notifications/push_sender.py · 저장 · 표 notice_acks, notices, notification_events, notification_push_subscriptions, notification_user_states, notifications, order_freelancer_links, orders, partner_orgs, security_logs, system_settings, users | foms/areas/notice_board/routes/admin_api.py:api_delete_notice |  |
| DELETE /api/admin/notices/<int:notice_id> | foms/api/notices/__init__.py:248 | 저장 · 표 notice_acks, notices, notification_user_states, security_logs | foms/areas/notice_board/routes/admin_api.py:api_delete_notice |  |
| GET /api/admin/notices/<int:notice_id>/status | foms/api/notices/__init__.py:267 | 표 notice_acks, notices, partner_orgs, users | foms/areas/notice_board/routes/admin_api.py:notice_status |  |
| GET /api/notices | foms/api/notices/__init__.py:282 | 표 notice_acks, notices, partner_orgs | foms/areas/notice_board/routes/api.py:list_notices |  |
| GET /api/notices/<int:notice_id>/images/<int:idx> | foms/api/notices/__init__.py:300 | 바깥 storage.py · 표 notices, partner_orgs | foms/areas/notice_board/routes/api.py:notice_image |  |
| POST /api/notices/<int:notice_id>/ack | foms/api/notices/__init__.py:317 | 저장 · 표 notice_acks, notices, notification_user_states, partner_orgs | foms/areas/notice_board/routes/api.py:ack_notice |  |
| POST /api/notices/<int:notice_id>/read | foms/api/notices/__init__.py:336 | 저장 · 표 notice_acks, notices, notification_user_states, partner_orgs | foms/areas/notice_board/routes/api.py:read_notice |  |
| GET /admin/notices | foms/web/admin/notices.py:86 | 저장 · 표 security_logs, users | foms/areas/notice_board/routes/admin_pages.py:notices_list |  |
| GET /admin/notices/new | foms/web/admin/notices.py:94 | 저장 · 표 security_logs, users | foms/areas/notice_board/routes/admin_pages.py:notice_new |  |
| GET /admin/notices/<int:notice_id>/edit | foms/web/admin/notices.py:103 | 저장 · 표 notices, security_logs, users | foms/areas/notice_board/routes/admin_pages.py:notice_edit |  |
| GET /admin/notices/<int:notice_id>/status | foms/web/admin/notices.py:115 | 저장 · 표 notices, partner_orgs, security_logs, users | foms/areas/notice_board/routes/admin_pages.py:notice_status |  |
| GET /notices | foms/web/notices.py:20 | 표 notice_acks, notices, partner_orgs | foms/areas/notice_board/routes/pages.py:notice_list |  |
| GET /erp/notifications/<int:notification_id>/open | foms/web/notification_open.py:46 | 저장 · 표 notification_events, notification_user_states, notifications, orders, system_settings | foms/areas/alerts/routes/open.py:open_notification |  |

## 뒤에서 도는 일 (16)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/alimtalk_delivery_handler.py, foms/services/kakao_alimtalk.py, foms/services/notices/audience.py, foms/services/notices/push.py, foms/services/notices/service.py, foms/services/notifications/choice_catalog.py, foms/services/notifications/erp_action_push.py, foms/services/notifications/facts.py, foms/services/notifications/muted_teams.py, foms/services/notifications/notice_push.py, foms/services/notifications/notification_push_delivery.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py, foms/services/notifications/push_text.py, foms/services/notifications/recipients.py, foms/services/notifications/type_catalog.py | 남의 구역(부르기만 함) |  |
| drawing_agent_note.main | tools/cron/drawing_agent_note.py:74 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/muted_teams.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |
| brain_chat_gaps.main | tools/cron/brain_chat_gaps.py:56 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/muted_teams.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |
| ai_staff_sweep.main | tools/cron/ai_staff_sweep.py:78 | 닿는 파일 foms/services/erp_actions/notify.py, foms/services/notifications/choice_catalog.py, foms/services/notifications/erp_action_push.py, foms/services/notifications/muted_teams.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/kakao_alimtalk.py, foms/services/notifications/choice_catalog.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py, foms/services/notifications/realtime_notifications.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/erp_action_push.py, foms/services/notifications/facts.py, foms/services/notifications/muted_teams.py, foms/services/notifications/notice_push.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py, foms/services/notifications/push_text.py, foms/services/notifications/type_catalog.py | 남의 구역(부르기만 함) |  |
| tasks.run_naver_refresh_task | foms/services/jobs/tasks.py:524 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/facts.py, foms/services/notifications/muted_teams.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |
| tasks.run_naver_backfill_task | foms/services/jobs/tasks.py:566 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/facts.py, foms/services/notifications/muted_teams.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |
| tasks.run_naver_order_sync_task | foms/services/jobs/tasks.py:607 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/facts.py, foms/services/notifications/muted_teams.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |
| tasks.run_brain_change_request_task | foms/services/jobs/tasks.py:696 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/muted_teams.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |
| push_sender.send_push_for_notification | foms/services/notifications/push_sender.py:770 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/erp_action_push.py, foms/services/notifications/facts.py, foms/services/notifications/muted_teams.py, foms/services/notifications/notice_push.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py, foms/services/notifications/push_text.py, foms/services/notifications/type_catalog.py | foms/areas/notify/service/push_send.py:send_push_for_notification |  |
| push_sender.enqueue_push_for_notification | foms/services/notifications/push_sender.py:834 | 닿는 파일 foms/services/notifications/push_sender.py | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| push_sender.send_test_push | foms/services/notifications/push_sender.py:942 | 닿는 파일 foms/services/notifications/push_sender.py | foms/areas/notify/service/push_send.py:send_test_push |  |
| push_sender.subscription_status_rows | foms/services/notifications/push_sender.py:1016 | 닿는 파일 foms/services/notifications/push_sender.py | foms/areas/notify/service/push_status.py:subscription_status_rows |  |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/muted_teams.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/services/notifications/choice_catalog.py, foms/services/notifications/muted_teams.py, foms/services/notifications/recipients.py | 남의 구역(부르기만 함) |  |

## 빌려 쓰는 곳 (206)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/admin/sales_freelancers.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/admin/sales_freelancers.py | 관리자 · 기록 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/drawing/erp_orders_draftsman.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/drawing/erp_orders_draftsman.py | 도면 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/drawing/erp_orders_drawing.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/drawing/erp_orders_drawing.py | 도면 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/drawing/erp_orders_drawing.py → notifications.resolve_notification_recipient_user_ids | foms/api/drawing/erp_orders_drawing.py | 도면 | foms/core/notify_people.py:resolve_notification_recipient_user_ids |  |
| foms/api/drawing/erp_orders_drawing.py → notifications.remake_notice | foms/api/drawing/erp_orders_drawing.py | 도면 | 남의 구역(생산) |  |
| foms/api/drawing/erp_orders_drawing.py → facts.make_facts | foms/api/drawing/erp_orders_drawing.py | 도면 | foms/areas/notify/schemas/facts.py:make_facts |  |
| foms/api/drawing/erp_orders_drawing.py → push_sender.enqueue_push_for_notification | foms/api/drawing/erp_orders_drawing.py | 도면 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/api/drawing/erp_orders_drawing.py → realtime_notifications.emit_erp_notification_to_users | foms/api/drawing/erp_orders_drawing.py | 도면 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/api/drawing/erp_orders_drawing.py → realtime_notifications.emit_production_drawing_changed | foms/api/drawing/erp_orders_drawing.py | 도면 | foms/areas/notify/service/realtime.py:emit_production_drawing_changed |  |
| foms/api/drawing/erp_orders_drawing.py → recipients.fan_out_new_notification | foms/api/drawing/erp_orders_drawing.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/api/drawing/erp_orders_drawing_fix.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/drawing/erp_orders_drawing_fix.py → push_sender.enqueue_push_for_notification | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/api/drawing/erp_orders_drawing_fix.py → realtime_notifications.emit_erp_notification_to_users | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/api/drawing/erp_orders_drawing_fix.py → recipients.fan_out_new_notification | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/api/drawing/erp_orders_drawing_remove.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/drawing/erp_orders_item_cancel.py → realtime_notifications.emit_production_drawing_changed | foms/api/drawing/erp_orders_item_cancel.py | 도면 | foms/areas/notify/service/realtime.py:emit_production_drawing_changed |  |
| foms/api/drawing/erp_orders_revision.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/drawing/erp_orders_revision.py | 도면 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/drawing/erp_orders_revision.py → notifications.resolve_notification_recipient_user_ids | foms/api/drawing/erp_orders_revision.py | 도면 | foms/core/notify_people.py:resolve_notification_recipient_user_ids |  |
| foms/api/drawing/erp_orders_revision.py → push_sender.enqueue_push_for_notification | foms/api/drawing/erp_orders_revision.py | 도면 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/api/drawing/erp_orders_revision.py → realtime_notifications.emit_erp_notification_to_users | foms/api/drawing/erp_orders_revision.py | 도면 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/api/drawing/erp_orders_revision.py → recipients.fan_out_new_notification | foms/api/drawing/erp_orders_revision.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/api/drawing/request_drawer.py → badge_cache.invalidate_badge_cache_for_user_ids | foms/api/drawing/request_drawer.py | 도면 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/erp_order_draft_send.py → kakao_alimtalk.build_draft_dedupe_key | foms/api/erp_order_draft_send.py | 주문 | foms/areas/alimtalk/schemas/template.py:build_draft_dedupe_key |  |
| foms/api/erp_order_draft_send.py → kakao_alimtalk.build_draft_history_entry | foms/api/erp_order_draft_send.py | 주문 | foms/areas/alimtalk/service/history.py:build_draft_history_entry |  |
| foms/api/erp_order_draft_send.py → kakao_alimtalk.build_draft_schedule_signature | foms/api/erp_order_draft_send.py | 주문 | foms/areas/alimtalk/schemas/template.py:build_draft_schedule_signature |  |
| foms/api/erp_order_draft_send.py → kakao_alimtalk.draft_ineligible_reason | foms/api/erp_order_draft_send.py | 주문 | foms/areas/alimtalk/service/send.py:draft_ineligible_reason |  |
| foms/api/erp_order_draft_send.py → kakao_alimtalk.is_configured | foms/api/erp_order_draft_send.py | 주문 | foms/areas/alimtalk/service/provider.py:is_configured |  |
| foms/api/erp_order_draft_send.py → kakao_alimtalk.render_preview | foms/api/erp_order_draft_send.py | 주문 | foms/areas/alimtalk/schemas/template.py:render_preview |  |
| foms/api/erp_order_draft_send.py → kakao_alimtalk.send_alimtalk_for_sd | foms/api/erp_order_draft_send.py | 주문 | foms/areas/alimtalk/service/send.py:send_alimtalk_for_sd |  |
| foms/api/erp_orders_structured.py → kakao_alimtalk.maybe_send_measure_alimtalk | foms/api/erp_orders_structured.py | 주문 | foms/areas/alimtalk/service/send.py:maybe_send_measure_alimtalk |  |
| foms/api/erp_orders_structured.py → date_change.date_change_fields | foms/api/erp_orders_structured.py | 주문 | foms/areas/notify/schemas/date_change.py:date_change_fields |  |
| foms/api/orders/field_update.py → kakao_alimtalk.maybe_send_measure_alimtalk | foms/api/orders/field_update.py | 주문 | foms/areas/alimtalk/service/send.py:maybe_send_measure_alimtalk |  |
| foms/api/orders/field_update.py → date_change.date_change_fields | foms/api/orders/field_update.py | 주문 | foms/areas/notify/schemas/date_change.py:date_change_fields |  |
| foms/api/partner/__init__.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/partner/__init__.py | 협력사 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/partner/__init__.py → notifications.resolve_notification_recipient_user_ids | foms/api/partner/__init__.py | 협력사 | foms/core/notify_people.py:resolve_notification_recipient_user_ids |  |
| foms/api/partner/__init__.py → push_sender.enqueue_push_for_notification | foms/api/partner/__init__.py | 협력사 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/api/partner/__init__.py → realtime_notifications.emit_erp_notification_to_users | foms/api/partner/__init__.py | 협력사 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/api/partner/as_intake.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/partner/as_intake.py | 협력사 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/partner/as_intake.py → notifications.resolve_notification_recipient_user_ids | foms/api/partner/as_intake.py | 협력사 | foms/core/notify_people.py:resolve_notification_recipient_user_ids |  |
| foms/api/partner/as_intake.py → recipients.fan_out_new_notification | foms/api/partner/as_intake.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/api/partner/channel_push.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/partner/channel_push.py | 협력사 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/partner/channel_push.py → notifications.resolve_notification_recipient_user_ids | foms/api/partner/channel_push.py | 협력사 | foms/core/notify_people.py:resolve_notification_recipient_user_ids |  |
| foms/api/partner/order_delete.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/partner/order_delete.py | 협력사 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/partner/order_delete.py → notifications.resolve_notification_recipient_user_ids | foms/api/partner/order_delete.py | 협력사 | foms/core/notify_people.py:resolve_notification_recipient_user_ids |  |
| foms/api/production/alarms.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/production/alarms.py | 생산 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/production/drawing_request.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/production/drawing_request.py | 도면 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/production/drawing_request.py → push_sender.enqueue_push_for_notification | foms/api/production/drawing_request.py | 도면 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/api/production/drawing_request.py → realtime_notifications.emit_erp_notification_to_users | foms/api/production/drawing_request.py | 도면 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/api/production/drawing_request.py → recipients.fan_out_new_notification | foms/api/production/drawing_request.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/api/production/orders.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/production/orders.py | 생산 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/production/orders.py → notifications.production_defect_notice | foms/api/production/orders.py | 생산 | 남의 구역(생산) |  |
| foms/api/quest.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/quest.py | 도면 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/api/remake.py → notifications.remake_notice | foms/api/remake.py | 생산 | 남의 구역(생산) |  |
| foms/api/shipment/settings.py → notifications.invalidate_badge_cache_for_user_ids | foms/api/shipment/settings.py | 출고 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/platform/blueprints.py → kakao.kakao_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | foms/areas/alimtalk/routes/__init__.py |  |
| foms/platform/blueprints.py → notices.notices_admin_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | foms/areas/notice_board/routes/__init__.py |  |
| foms/platform/blueprints.py → notices.notices_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | foms/areas/notice_board/routes/__init__.py |  |
| foms/platform/blueprints.py → notifications.notifications_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | foms/areas/alerts/routes/__init__.py |  |
| foms/platform/blueprints.py → push.push_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | foms/areas/alerts/routes/__init__.py |  |
| foms/platform/blueprints.py → push.push_state_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | foms/areas/alerts/routes/__init__.py |  |
| foms/platform/blueprints.py → realtime_notifications.register_realtime_socketio_handlers | foms/platform/blueprints.py | 공용 틀 · 로그인 | 남의 구역(공용 틀) |  |
| foms/platform/blueprints.py → notices.notices_admin_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | foms/areas/notice_board/routes/__init__.py |  |
| foms/platform/blueprints.py → notices.notices_web_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | foms/areas/notice_board/routes/__init__.py |  |
| foms/platform/blueprints.py → notification_open.notification_open_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | foms/areas/alerts/routes/__init__.py |  |
| foms/services/brain/change_request_apply.py → recipients.fan_out_new_notification | foms/services/brain/change_request_apply.py | 회사 지식 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/brain/chat_team_ask.py → push_sender.enqueue_push_for_notification | foms/services/brain/chat_team_ask.py | 회사 지식 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/brain/chat_team_ask.py → recipients.broad_recipient_ids | foms/services/brain/chat_team_ask.py | 회사 지식 | foms/areas/notify/queries/recipients.py:broad_recipient_ids |  |
| foms/services/brain/chat_team_ask.py → recipients.fan_out_new_notification | foms/services/brain/chat_team_ask.py | 회사 지식 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/brain/chat_team_ask.py → recipients.team_condition | foms/services/brain/chat_team_ask.py | 회사 지식 | foms/areas/notify/queries/recipients.py:team_condition |  |
| foms/services/channel_inbound.py → haud_consult_alert.alert_after_user_chat | foms/services/channel_inbound.py | 채널톡 | foms/areas/notify/service/consult_alert.py:alert_after_user_chat |  |
| foms/services/cs_agent/report.py → recipients.fan_out_new_notification | foms/services/cs_agent/report.py | 상담 AI · AI 직원 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/cs_agent/staff_alert.py → notifications.push_sender | foms/services/cs_agent/staff_alert.py | 상담 AI · AI 직원 | foms/areas/notify/schemas/push_rules.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py |  |
| foms/services/cs_agent/staff_alert.py → recipients.fan_out_new_notification | foms/services/cs_agent/staff_alert.py | 상담 AI · AI 직원 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/drawing/request_drawer.py → badge_cache.record_event | foms/services/drawing/request_drawer.py | 도면 | foms/areas/notify/service/badge.py:record_event |  |
| foms/services/drawing/request_drawer.py → link_target.open_target | foms/services/drawing/request_drawer.py | 도면 | foms/areas/notify/service/link_target.py:open_target |  |
| foms/services/drawing_agent_notes.py → recipients.fan_out_new_notification | foms/services/drawing_agent_notes.py | 상담 AI · AI 직원 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/erp_actions/lifecycle.py → notify.proposal_created | foms/services/erp_actions/lifecycle.py | 주문 | 남의 구역(주문 order_inbox) |  |
| foms/services/erp_actions/preview.py → kakao_alimtalk._env_flag | foms/services/erp_actions/preview.py | 주문 | foms/areas/alimtalk/service/provider.py:_env_flag |  |
| foms/services/erp_actions/preview.py → kakao_alimtalk._ineligible_reason | foms/services/erp_actions/preview.py | 주문 | foms/areas/alimtalk/service/send.py:_ineligible_reason |  |
| foms/services/integrations/naver_commerce/app_expiry.py → facts.safe_facts | foms/services/integrations/naver_commerce/app_expiry.py | 네이버 | foms/areas/notify/schemas/facts.py:safe_facts |  |
| foms/services/integrations/naver_commerce/app_expiry.py → recipients.fan_out_new_notification | foms/services/integrations/naver_commerce/app_expiry.py | 네이버 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/integrations/naver_commerce/auto_dispatch.py → facts.safe_facts | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 | foms/areas/notify/schemas/facts.py:safe_facts |  |
| foms/services/integrations/naver_commerce/auto_dispatch.py → recipients.fan_out_new_notification | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/integrations/naver_commerce/claim_watch.py → facts.safe_facts | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | foms/areas/notify/schemas/facts.py:safe_facts |  |
| foms/services/integrations/naver_commerce/claim_watch.py → recipients.fan_out_new_notification | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/jobs/tasks.py → push_sender.QUEUED_PUSH_STALE_AFTER | foms/services/jobs/tasks.py | 주문 | foms/areas/notify/schemas/push_rules.py:QUEUED_PUSH_STALE_AFTER |  |
| foms/services/jobs/tasks.py → push_sender.enqueue_push_for_notification | foms/services/jobs/tasks.py | 주문 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/jobs/tasks.py → push_sender.send_push_for_notification | foms/services/jobs/tasks.py | 주문 | foms/areas/notify/service/push_send.py:send_push_for_notification |  |
| foms/services/notifications/drawing_customer_confirmed.py → push_sender.enqueue_push_for_notification | foms/services/notifications/drawing_customer_confirmed.py | 도면 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/notifications/drawing_customer_confirmed.py → realtime_notifications.emit_erp_notification_to_users | foms/services/notifications/drawing_customer_confirmed.py | 도면 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/services/notifications/drawing_customer_confirmed.py → recipients.fan_out_new_notification | foms/services/notifications/drawing_customer_confirmed.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/drawing_customer_confirmed.py → recipients.resolve_recipients_for_notification | foms/services/notifications/drawing_customer_confirmed.py | 도면 | foms/areas/notify/service/recipients.py:resolve_recipients_for_notification |  |
| foms/services/notifications/drawing_deadline_alert.py → recipients.fan_out_new_notification | foms/services/notifications/drawing_deadline_alert.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/drawing_deadline_plan.py → recipients.broad_recipient_ids | foms/services/notifications/drawing_deadline_plan.py | 도면 | foms/areas/notify/queries/recipients.py:broad_recipient_ids |  |
| foms/services/notifications/drawing_deadline_plan.py → recipients.team_condition | foms/services/notifications/drawing_deadline_plan.py | 도면 | foms/areas/notify/queries/recipients.py:team_condition |  |
| foms/services/notifications/drawing_file_removed.py → facts.make_facts | foms/services/notifications/drawing_file_removed.py | 도면 | foms/areas/notify/schemas/facts.py:make_facts |  |
| foms/services/notifications/drawing_file_removed.py → push_sender.enqueue_push_for_notification | foms/services/notifications/drawing_file_removed.py | 도면 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/notifications/drawing_file_removed.py → realtime_notifications.emit_erp_notification_to_users | foms/services/notifications/drawing_file_removed.py | 도면 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/services/notifications/drawing_file_removed.py → recipients.fan_out_new_notification | foms/services/notifications/drawing_file_removed.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/drawing_file_removed.py → recipients.resolve_recipients_for_notification | foms/services/notifications/drawing_file_removed.py | 도면 | foms/areas/notify/service/recipients.py:resolve_recipients_for_notification |  |
| foms/services/notifications/drawing_handed_to_production.py → push_sender.enqueue_push_for_notification | foms/services/notifications/drawing_handed_to_production.py | 도면 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/notifications/drawing_handed_to_production.py → realtime_notifications.emit_erp_notification_to_users | foms/services/notifications/drawing_handed_to_production.py | 도면 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/services/notifications/drawing_handed_to_production.py → recipients.fan_out_new_notification | foms/services/notifications/drawing_handed_to_production.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/drawing_handed_to_production.py → recipients.manager_name_recipient_ids | foms/services/notifications/drawing_handed_to_production.py | 도면 | foms/areas/notify/service/recipients.py:manager_name_recipient_ids |  |
| foms/services/notifications/drawing_handed_to_production.py → recipients.resolve_recipients_for_notification | foms/services/notifications/drawing_handed_to_production.py | 도면 | foms/areas/notify/service/recipients.py:resolve_recipients_for_notification |  |
| foms/services/notifications/drawing_handoff_due.py → facts.make_facts | foms/services/notifications/drawing_handoff_due.py | 도면 | foms/areas/notify/schemas/facts.py:make_facts |  |
| foms/services/notifications/drawing_handoff_due.py → recipients.fan_out_new_notification | foms/services/notifications/drawing_handoff_due.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/drawing_notice_target.py → recipients.broad_recipient_ids | foms/services/notifications/drawing_notice_target.py | 도면 | foms/areas/notify/queries/recipients.py:broad_recipient_ids |  |
| foms/services/notifications/drawing_notice_target.py → recipients.linked_freelancers | foms/services/notifications/drawing_notice_target.py | 도면 | foms/areas/notify/service/recipients.py:linked_freelancers |  |
| foms/services/notifications/drawing_notice_target.py → recipients.manager_name_recipient_ids | foms/services/notifications/drawing_notice_target.py | 도면 | foms/areas/notify/service/recipients.py:manager_name_recipient_ids |  |
| foms/services/notifications/drawing_notice_target.py → recipients.matching_manager_names | foms/services/notifications/drawing_notice_target.py | 도면 | foms/areas/notify/queries/recipients.py:matching_manager_names |  |
| foms/services/notifications/drawing_notice_target.py → recipients.receiving_manager_names | foms/services/notifications/drawing_notice_target.py | 도면 | foms/areas/notify/service/recipients.py:receiving_manager_names |  |
| foms/services/notifications/drawing_notice_target.py → recipients.team_condition | foms/services/notifications/drawing_notice_target.py | 도면 | foms/areas/notify/queries/recipients.py:team_condition |  |
| foms/services/notifications/drawing_order_change.py → notifications.invalidate_badge_cache_for_user_ids | foms/services/notifications/drawing_order_change.py | 도면 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/services/notifications/drawing_order_change.py → notifications.resolve_notification_recipient_user_ids | foms/services/notifications/drawing_order_change.py | 도면 | foms/core/notify_people.py:resolve_notification_recipient_user_ids |  |
| foms/services/notifications/drawing_order_change.py → facts.make_facts | foms/services/notifications/drawing_order_change.py | 도면 | foms/areas/notify/schemas/facts.py:make_facts |  |
| foms/services/notifications/drawing_order_change.py → push_sender.enqueue_push_for_notification | foms/services/notifications/drawing_order_change.py | 도면 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/notifications/drawing_order_change.py → realtime_notifications.emit_erp_notification_to_users | foms/services/notifications/drawing_order_change.py | 도면 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/services/notifications/drawing_order_change.py → recipients.fan_out_new_notification | foms/services/notifications/drawing_order_change.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/installer_notices.py → notifications.push_sender | foms/services/notifications/installer_notices.py | 시공 | foms/areas/notify/schemas/push_rules.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py |  |
| foms/services/notifications/installer_notices.py → muted_teams.muted_user_ids | foms/services/notifications/installer_notices.py | 시공 | foms/areas/notify/queries/muted.py:muted_user_ids |  |
| foms/services/notifications/installer_notices.py → realtime_notifications.emit_erp_notification_to_users | foms/services/notifications/installer_notices.py | 시공 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/services/notifications/installer_notices.py → recipients._recipients_by_name | foms/services/notifications/installer_notices.py | 시공 | foms/areas/notify/queries/recipients.py:_recipients_by_name |  |
| foms/services/notifications/installer_notices.py → recipients.broad_recipient_ids | foms/services/notifications/installer_notices.py | 시공 | foms/areas/notify/queries/recipients.py:broad_recipient_ids |  |
| foms/services/notifications/installer_notices.py → recipients.fan_out_new_notification | foms/services/notifications/installer_notices.py | 시공 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/installer_notices.py → recipients.resolve_recipients_for_notification | foms/services/notifications/installer_notices.py | 시공 | foms/areas/notify/service/recipients.py:resolve_recipients_for_notification |  |
| foms/services/notifications/installer_notices.py → recipients.team_condition | foms/services/notifications/installer_notices.py | 시공 | foms/areas/notify/queries/recipients.py:team_condition |  |
| foms/services/notifications/installer_pay_inquiry_notice.py → facts.safe_facts | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | foms/areas/notify/schemas/facts.py:safe_facts |  |
| foms/services/notifications/measure_same_day.py → notifications.invalidate_badge_cache_for_user_ids | foms/services/notifications/measure_same_day.py | 실측 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/services/notifications/measure_same_day.py → notifications.push_sender | foms/services/notifications/measure_same_day.py | 실측 | foms/areas/notify/schemas/push_rules.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py |  |
| foms/services/notifications/measure_same_day.py → notifications.realtime_notifications | foms/services/notifications/measure_same_day.py | 실측 | foms/areas/notify/service/realtime.py |  |
| foms/services/notifications/measure_same_day.py → recipients.fan_out_new_notification | foms/services/notifications/measure_same_day.py | 실측 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/production_change.py → badge_cache.invalidate_badge_cache_for_user_ids | foms/services/notifications/production_change.py | 생산 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/services/notifications/production_change.py → facts.make_facts | foms/services/notifications/production_change.py | 생산 | foms/areas/notify/schemas/facts.py:make_facts |  |
| foms/services/notifications/production_change.py → facts.read_facts | foms/services/notifications/production_change.py | 생산 | foms/areas/notify/schemas/facts.py:read_facts |  |
| foms/services/notifications/production_change.py → push_sender.enqueue_push_for_notification | foms/services/notifications/production_change.py | 생산 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/notifications/production_change.py → realtime_notifications.emit_erp_notification_to_users | foms/services/notifications/production_change.py | 생산 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/services/notifications/production_change.py → recipients.fan_out_new_notification | foms/services/notifications/production_change.py | 생산 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/production_change.py → type_catalog.production_change_kind | foms/services/notifications/production_change.py | 생산 | foms/areas/notify/schemas/types.py:production_change_kind |  |
| foms/services/notifications/production_defect_notice.py → notifications.push_sender | foms/services/notifications/production_defect_notice.py | 생산 | foms/areas/notify/schemas/push_rules.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py |  |
| foms/services/notifications/production_defect_notice.py → notifications.realtime_notifications | foms/services/notifications/production_defect_notice.py | 생산 | foms/areas/notify/service/realtime.py |  |
| foms/services/notifications/production_defect_notice.py → recipients.fan_out_new_notification | foms/services/notifications/production_defect_notice.py | 생산 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/production_defect_notice.py → recipients.linked_freelancers | foms/services/notifications/production_defect_notice.py | 생산 | foms/areas/notify/service/recipients.py:linked_freelancers |  |
| foms/services/notifications/production_defect_notice.py → recipients.matching_manager_names | foms/services/notifications/production_defect_notice.py | 생산 | foms/areas/notify/queries/recipients.py:matching_manager_names |  |
| foms/services/notifications/regional_missing_alert.py → choice_catalog.users_who_turned_off | foms/services/notifications/regional_missing_alert.py | 실측 | foms/areas/notify/queries/choices.py:users_who_turned_off |  |
| foms/services/notifications/regional_missing_alert.py → recipients.broad_recipient_ids | foms/services/notifications/regional_missing_alert.py | 실측 | foms/areas/notify/queries/recipients.py:broad_recipient_ids |  |
| foms/services/notifications/regional_missing_alert.py → recipients.team_condition | foms/services/notifications/regional_missing_alert.py | 실측 | foms/areas/notify/queries/recipients.py:team_condition |  |
| foms/services/notifications/remake_notice.py → muted_teams.muted_user_ids | foms/services/notifications/remake_notice.py | 생산 | foms/areas/notify/queries/muted.py:muted_user_ids |  |
| foms/services/notifications/remake_notice.py → push_sender.enqueue_push_for_notification | foms/services/notifications/remake_notice.py | 생산 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/notifications/remake_notice.py → realtime_notifications.emit_erp_notification_to_users | foms/services/notifications/remake_notice.py | 생산 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/services/notifications/remake_notice.py → recipients.fan_out_new_notification | foms/services/notifications/remake_notice.py | 생산 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/remake_notice.py → recipients.resolve_recipients_for_notification | foms/services/notifications/remake_notice.py | 생산 | foms/areas/notify/service/recipients.py:resolve_recipients_for_notification |  |
| foms/services/notifications/shipment_change.py → notifications.invalidate_badge_cache_for_user_ids | foms/services/notifications/shipment_change.py | 출고 | foms/areas/notify/service/badge.py:invalidate_badge_cache_for_user_ids |  |
| foms/services/notifications/shipment_change.py → notifications.resolve_notification_recipient_user_ids | foms/services/notifications/shipment_change.py | 출고 | foms/core/notify_people.py:resolve_notification_recipient_user_ids |  |
| foms/services/notifications/shipment_change.py → date_change.date_change_fields | foms/services/notifications/shipment_change.py | 출고 | foms/areas/notify/schemas/date_change.py:date_change_fields |  |
| foms/services/notifications/shipment_change.py → facts.safe_facts | foms/services/notifications/shipment_change.py | 출고 | foms/areas/notify/schemas/facts.py:safe_facts |  |
| foms/services/notifications/shipment_change.py → push_sender.enqueue_push_for_notification | foms/services/notifications/shipment_change.py | 출고 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/notifications/shipment_change.py → realtime_notifications.emit_erp_notification_to_users | foms/services/notifications/shipment_change.py | 출고 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/services/notifications/shipment_change.py → recipients.fan_out_new_notification | foms/services/notifications/shipment_change.py | 출고 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/shipment_change_items.py → date_change.pick_day | foms/services/notifications/shipment_change_items.py | 출고 | foms/areas/notify/schemas/date_change.py:pick_day |  |
| foms/services/notifications/shipment_load_change.py → notifications.push_sender | foms/services/notifications/shipment_load_change.py | 출고 | foms/areas/notify/schemas/push_rules.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py |  |
| foms/services/notifications/shipment_load_change.py → notifications.realtime_notifications | foms/services/notifications/shipment_load_change.py | 출고 | foms/areas/notify/service/realtime.py |  |
| foms/services/notifications/shipment_load_change.py → facts.safe_facts | foms/services/notifications/shipment_load_change.py | 출고 | foms/areas/notify/schemas/facts.py:safe_facts |  |
| foms/services/notifications/shipment_load_change.py → recipients.fan_out_new_notification | foms/services/notifications/shipment_load_change.py | 출고 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/notifications/shipment_load_change.py → recipients.receiving_manager_names | foms/services/notifications/shipment_load_change.py | 출고 | foms/areas/notify/service/recipients.py:receiving_manager_names |  |
| foms/services/orders/as_drawing_notify.py → push_sender.enqueue_push_for_notification | foms/services/orders/as_drawing_notify.py | 도면 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/orders/as_drawing_notify.py → recipients.fan_out_new_notification | foms/services/orders/as_drawing_notify.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/orders/regional_auto_share.py → notifications.push_sender | foms/services/orders/regional_auto_share.py | 실측 | foms/areas/notify/schemas/push_rules.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py |  |
| foms/services/orders/regional_auto_share.py → facts.safe_facts | foms/services/orders/regional_auto_share.py | 실측 | foms/areas/notify/schemas/facts.py:safe_facts |  |
| foms/services/orders/regional_auto_share.py → recipients.fan_out_new_notification | foms/services/orders/regional_auto_share.py | 실측 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/partners/info_edit.py → recipients.fan_out_new_notification | foms/services/partners/info_edit.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/partners/items_edit.py → recipients.fan_out_new_notification | foms/services/partners/items_edit.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/partners/notices.py → recipients.fan_out_new_notification | foms/services/partners/notices.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/partners/notify.py → push_sender.enqueue_push_for_notification | foms/services/partners/notify.py | 협력사 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/partners/notify.py → recipients.fan_out_new_notification | foms/services/partners/notify.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/partners/notify_listeners.py → push_sender.enqueue_push_for_notification | foms/services/partners/notify_listeners.py | 협력사 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/partners/order_delete.py → recipients.fan_out_new_notification | foms/services/partners/order_delete.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/partners/orders.py → recipients.fan_out_new_notification | foms/services/partners/orders.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/partners/revision.py → recipients.fan_out_new_notification | foms/services/partners/revision.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/partners/schedule_request.py → recipients.fan_out_new_notification | foms/services/partners/schedule_request.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/partners/statement_reminder.py → recipients.fan_out_new_notification | foms/services/partners/statement_reminder.py | 협력사 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/production/floor_alarm.py → choice_catalog.item_key_for_type | foms/services/production/floor_alarm.py | 생산 | foms/areas/notify/schemas/choices.py:item_key_for_type |  |
| foms/services/production/floor_alarm.py → choice_catalog.read_off | foms/services/production/floor_alarm.py | 생산 | foms/areas/notify/schemas/choices.py:read_off |  |
| foms/services/production/floor_alarm.py → push_sender.enqueue_push_for_notification | foms/services/production/floor_alarm.py | 생산 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/production/floor_alarm.py → realtime_notifications.emit_erp_notification_to_users | foms/services/production/floor_alarm.py | 생산 | foms/areas/notify/service/realtime.py:emit_erp_notification_to_users |  |
| foms/services/sales_commission/deduction_notify.py → push_sender.enqueue_push_for_notification | foms/services/sales_commission/deduction_notify.py | 수당 · 시공비 | foms/areas/notify/service/push_queue.py:enqueue_push_for_notification |  |
| foms/services/sales_commission/deduction_notify.py → recipients.fan_out_new_notification | foms/services/sales_commission/deduction_notify.py | 수당 · 시공비 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/sales_commission/link_hook.py → notifications.push_sender | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | foms/areas/notify/schemas/push_rules.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py |  |
| foms/services/sales_commission/link_hook.py → notifications.recipients | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | foms/areas/notice_board/service/audience.py:recipients |  |
| foms/services/security/account_requests.py → recipients.fan_out_new_notification | foms/services/security/account_requests.py | 도면 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/services/worker_watchdog.py → recipients.fan_out_new_notification | foms/services/worker_watchdog.py | 공용 틀 · 로그인 | foms/areas/notify/service/recipients.py:fan_out_new_notification |  |
| foms/web/admin/sent_unregistered_drafts.py → draft_send_reminder.last_successful_send | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | foms/areas/notify/service/draft_reminder.py:last_successful_send |  |
| foms/web/auth/routes.py → choice_catalog.ALL_ITEM_KEYS | foms/web/auth/routes.py | 공용 틀 · 로그인 | foms/areas/notify/schemas/choices.py:ALL_ITEM_KEYS |  |
| foms/web/auth/routes.py → choice_catalog.GROUPS | foms/web/auth/routes.py | 공용 틀 · 로그인 | foms/areas/notify/schemas/choices.py:GROUPS |  |
| foms/web/auth/routes.py → choice_catalog.normalize_off | foms/web/auth/routes.py | 공용 틀 · 로그인 | foms/areas/notify/schemas/choices.py:normalize_off |  |
| foms/web/auth/routes.py → choice_catalog.read_off | foms/web/auth/routes.py | 공용 틀 · 로그인 | foms/areas/notify/schemas/choices.py:read_off |  |
| foms/web/auth/routes.py → choice_catalog.validate_off | foms/web/auth/routes.py | 공용 틀 · 로그인 | foms/areas/notify/queries/choices.py:validate_off |  |
| foms/web/partner/__init__.py → service.notice_summary | foms/web/partner/__init__.py | 협력사 | foms/areas/notice_board/service/notices.py:notice_summary |  |
| foms/web/partner/__init__.py → service.visible_notices | foms/web/partner/__init__.py | 협력사 | foms/areas/notice_board/service/notices.py:visible_notices |  |
| foms/web/shipment/phone_sheet.py → recipients.receiving_manager_names | foms/web/shipment/phone_sheet.py | 출고 | foms/areas/notify/service/recipients.py:receiving_manager_names |  |
| tools/ops/drawing_deadline_alert_preview.py → notifications.drawing_deadline_alert | tools/ops/drawing_deadline_alert_preview.py | 도면 | foms/areas/notify/service/drawing_deadline.py |  |
| tools/ops/drawing_deadline_alert_preview.py → notifications.drawing_deadline_plan | tools/ops/drawing_deadline_alert_preview.py | 도면 | foms/areas/notify/service/drawing_deadline_plan.py |  |
| tools/ops/run_domain_side_effect_outbox.py → alimtalk_delivery_handler.handle_alimtalk_send | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | foms/areas/alimtalk/service/outbox.py:handle_alimtalk_send |  |
| tools/ops/run_domain_side_effect_outbox.py → push.sweep_due_notice_pushes | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | foms/areas/notice_board/service/push.py:sweep_due_notice_pushes |  |
| tools/ops/run_domain_side_effect_outbox.py → notification_push_delivery.handle_notification_push | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | foms/areas/notify/service/push_outbox.py:handle_notification_push |  |
| tools/ops/run_domain_side_effect_outbox.py → push_sender.send_push_for_notification | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | foms/areas/notify/service/push_send.py:send_push_for_notification |  |

## 빌려 쓰는 화면 파일 (47)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/web/admin/routes.py → templates/admin/notifications_send.html | foms/web/admin/routes.py | 관리자 · 기록 | templates/alerts/send.html |  |
| static/js/foms/wizard-send.js → static/js/orders/erp-alimtalk-send.js | static/js/foms/wizard-send.js | 도면 | frontend/alimtalk/send_preview.ts, frontend/alimtalk/send.ts, frontend/alimtalk/picker.ts |  |
| static/js/runtime/layout-head-init.js → static/js/foms/foms-urgent-alert.js | static/js/runtime/layout-head-init.js | 공용 틀 · 로그인 | frontend/alerts/urgent_view.ts, frontend/alerts/urgent.ts |  |
| templates/admin/admin.html → static/css/contexts/admin/notices.css | templates/admin/admin.html | 관리자 · 기록 | frontend/notice_board/admin/form.css, frontend/notice_board/admin/list.css |  |
| templates/auth/edit_user.html → static/css/contexts/admin/user-notif-choice.css | templates/auth/edit_user.html | 공용 틀 · 로그인 |  |  |
| templates/auth/edit_user.html → static/js/admin/user-notif-choice.js | templates/auth/edit_user.html | 공용 틀 · 로그인 |  |  |
| templates/brain/ds/layout.html → static/css/components/foms-urgent-alert.css | templates/brain/ds/layout.html | 회사 지식 | frontend/alerts/urgent.css |  |
| templates/brain/ds/layout.html → static/js/foms/foms-urgent-alert.js | templates/brain/ds/layout.html | 회사 지식 | frontend/alerts/urgent_view.ts, frontend/alerts/urgent.ts |  |
| templates/brain/ds/layout.html → static/js/foms/notification-write.js | templates/brain/ds/layout.html | 회사 지식 | frontend/alerts/write.ts |  |
| templates/brain/ds/layout.html → templates/partials/shared/notice_popup.html | templates/brain/ds/layout.html | 회사 지식 | templates/notice_board/popup.html |  |
| templates/drawing/wizard.html → static/css/components/foms-urgent-alert.css | templates/drawing/wizard.html | 도면 | frontend/alerts/urgent.css |  |
| templates/drawing/wizard.html → static/js/foms/foms-urgent-alert.js | templates/drawing/wizard.html | 도면 | frontend/alerts/urgent_view.ts, frontend/alerts/urgent.ts |  |
| templates/drawing/wizard.html → static/js/foms/notification-write.js | templates/drawing/wizard.html | 도면 | frontend/alerts/write.ts |  |
| templates/measurement/dashboard.html → static/css/orders/erp-alimtalk-trace.css | templates/measurement/dashboard.html | 실측 | frontend/alimtalk/trace.css |  |
| templates/measurement/map_view.html → static/css/components/foms-urgent-alert.css | templates/measurement/map_view.html | 실측 | frontend/alerts/urgent.css |  |
| templates/measurement/map_view.html → static/js/foms/foms-urgent-alert.js | templates/measurement/map_view.html | 실측 | frontend/alerts/urgent_view.ts, frontend/alerts/urgent.ts |  |
| templates/measurement/map_view.html → static/js/foms/notification-write.js | templates/measurement/map_view.html | 실측 | frontend/alerts/write.ts |  |
| templates/measurement/partials/dashboard_fragment.html → static/css/orders/erp-alimtalk-trace.css | templates/measurement/partials/dashboard_fragment.html | 실측 | frontend/alimtalk/trace.css |  |
| templates/orders/partials/dashboard_main.html → static/css/contexts/orders/dashboard-gateway-notifications.css | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | frontend/alerts/pc_bell.css |  |
| templates/orders/partials/erp_order_js.html → static/css/orders/erp-alimtalk-trace.css | templates/orders/partials/erp_order_js.html | 주문 | frontend/alimtalk/trace.css |  |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-alimtalk-send.js | templates/orders/partials/erp_order_js.html | 주문 | frontend/alimtalk/send_preview.ts, frontend/alimtalk/send.ts, frontend/alimtalk/picker.ts |  |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-same-customer-notice.js | templates/orders/partials/erp_order_js.html | 주문 |  |  |
| templates/orders/partials/erp_order_tab.html → templates/orders/partials/erp_alimtalk_modal.html | templates/orders/partials/erp_order_tab.html | 주문 | templates/alimtalk/send_modal.html |  |
| templates/orders/partials/erp_order_tab.html → templates/orders/partials/erp_alimtalk_trace_modal.html | templates/orders/partials/erp_order_tab.html | 주문 | templates/alimtalk/trace_modal.html |  |
| templates/orders/partials/erp_order_tab_mobile.html → templates/orders/partials/erp_alimtalk_modal.html | templates/orders/partials/erp_order_tab_mobile.html | 주문 | templates/alimtalk/send_modal.html |  |
| templates/orders/partials/erp_order_tab_mobile.html → templates/orders/partials/erp_alimtalk_picker_modal.html | templates/orders/partials/erp_order_tab_mobile.html | 주문 | templates/alimtalk/picker_modal.html |  |
| templates/orders/partials/erp_order_tab_mobile.html → templates/orders/partials/erp_alimtalk_trace_modal.html | templates/orders/partials/erp_order_tab_mobile.html | 주문 | templates/alimtalk/trace_modal.html |  |
| templates/partials/shared/js_chains/erp-dashboard-entry.html → static/js/orders/dashboard-notifications.js | templates/partials/shared/js_chains/erp-dashboard-entry.html | 파일 · 공유 링크 | frontend/alerts/pc_bell.ts |  |
| templates/partials/shared/layout_head.html → static/css/components/foms-notification-center.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | frontend/alerts/panel.css |  |
| templates/partials/shared/layout_head.html → static/css/components/foms-urgent-alert.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | frontend/alerts/urgent.css |  |
| templates/partials/shared/layout_head.html → static/js/foms/foms-urgent-alert.js | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | frontend/alerts/urgent_view.ts, frontend/alerts/urgent.ts |  |
| templates/partials/shared/layout_scripts.html → static/js/foms/foms-alert-sync.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | frontend/alerts/sync.ts |  |
| templates/partials/shared/layout_scripts.html → static/js/foms/mobile-notification-focus.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | frontend/alerts/focus.ts |  |
| templates/partials/shared/layout_scripts.html → static/js/foms/mobile-notification.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | frontend/alerts/panel_list.ts, frontend/alerts/panel_actions.ts, frontend/alerts/panel.ts |  |
| templates/partials/shared/layout_scripts.html → static/js/foms/mobile-push.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | frontend/alerts/push_device.ts, frontend/alerts/push_steps.ts, frontend/alerts/push_state.ts, frontend/alerts/push_subscribe.ts |  |
| templates/partials/shared/layout_scripts.html → static/js/foms/notification-write.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | frontend/alerts/write.ts |  |
| templates/partials/shared/layout_scripts.html → static/js/orders/erp-alimtalk-trace.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | frontend/alimtalk/trace_chip.ts, frontend/alimtalk/trace.ts, frontend/alimtalk/trace_history.ts |  |
| templates/partials/shared/layout_scripts.html → templates/partials/shared/erp_mobile_notification_panel.html | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | templates/alerts/panel.html |  |
| templates/partials/shared/layout_scripts.html → templates/partials/shared/notice_popup.html | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | templates/notice_board/popup.html |  |
| templates/partner/notices.html → static/css/components/foms-notice.css | templates/partner/notices.html | 협력사 | frontend/notice_board/notice_gallery.css, frontend/notice_board/notice.css |  |
| templates/partner/notices.html → static/js/foms/foms-notice-gallery-zoom.js | templates/partner/notices.html | 협력사 | frontend/notice_board/gallery_zoom.ts, frontend/notice_board/photo_view.ts |  |
| templates/partner/notices.html → static/js/foms/foms-notice-gallery.js | templates/partner/notices.html | 협력사 | frontend/notice_board/gallery.ts |  |
| templates/partner/notices.html → static/js/foms/foms-notice-popup.js | templates/partner/notices.html | 협력사 | frontend/notice_board/marks.ts, frontend/notice_board/popup.ts, frontend/notice_board/list.ts |  |
| templates/partner/notices.html → templates/notices/_items.html | templates/partner/notices.html | 협력사 | templates/notice_board/items.html |  |
| templates/partner/partials/notice_modal.html → static/css/components/foms-notice.css | templates/partner/partials/notice_modal.html | 협력사 | frontend/notice_board/notice_gallery.css, frontend/notice_board/notice.css |  |
| templates/partner/partials/notice_modal.html → static/js/foms/foms-notice-gallery-zoom.js | templates/partner/partials/notice_modal.html | 협력사 | frontend/notice_board/gallery_zoom.ts, frontend/notice_board/photo_view.ts |  |
| templates/partner/partials/notice_modal.html → static/js/foms/foms-notice-gallery.js | templates/partner/partials/notice_modal.html | 협력사 | frontend/notice_board/gallery.ts |  |

## JS 듣는 움직임 (65)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| notices-draft.js click | static/js/admin/notices-draft.js:66 |  | frontend/notice_board/admin/draft.ts |  |
| notices-draft.js change | static/js/admin/notices-draft.js:70 |  | frontend/notice_board/admin/draft.ts |  |
| notices-draft.js visibilitychange | static/js/admin/notices-draft.js:71 |  | frontend/notice_board/admin/draft.ts |  |
| notices-draft.js pagehide | static/js/admin/notices-draft.js:74 |  | frontend/notice_board/admin/draft.ts |  |
| notices-form.js click | static/js/admin/notices-form.js:273 |  | frontend/notice_board/admin/form.ts |  |
| notices-form.js input | static/js/admin/notices-form.js:277 |  | frontend/notice_board/admin/form.ts |  |
| notices-form.js change | static/js/admin/notices-form.js:278 |  | frontend/notice_board/admin/form.ts |  |
| notices-form.js submit | static/js/admin/notices-form.js:279 |  | frontend/notice_board/admin/form.ts |  |
| notices-images.js click | static/js/admin/notices-images.js:187 |  | frontend/notice_board/admin/images.ts |  |
| notices-images.js change | static/js/admin/notices-images.js:191 |  | frontend/notice_board/admin/images.ts |  |
| notices-images.js drop | static/js/admin/notices-images.js:199 |  | frontend/notice_board/admin/images.ts |  |
| notices-list.js click | static/js/admin/notices-list.js:179 |  | frontend/notice_board/admin/list.ts |  |
| notices-status.js click | static/js/admin/notices-status.js:155, static/js/admin/notices-status.js:160 |  | frontend/notice_board/admin/status.ts |  |
| notices-status.js change | static/js/admin/notices-status.js:159 |  | frontend/notice_board/admin/status.ts |  |
| push-subscription-status.js click | static/js/admin/push-subscription-status.js:101 |  | frontend/alerts/call_main.ts, frontend/alerts/panel_main.ts, frontend/alerts/pc_bell.ts, frontend/alerts/pc_bell_main.ts, frontend/alerts/push_main.ts, frontend/alerts/send_main.ts, frontend/alerts/urgent.ts, frontend/alerts/urgent_main.ts, frontend/alerts/urgent_sound.ts, frontend/alerts/urgent_view.ts |  |
| push-subscription-status.js DOMContentLoaded | static/js/admin/push-subscription-status.js:110 |  | frontend/alerts/pc_bell_main.ts, frontend/alerts/push_main.ts, frontend/alerts/send_main.ts, frontend/alerts/sync_main.ts, frontend/alerts/urgent.ts, frontend/alerts/urgent_main.ts |  |
| user-notif-choice.js change | static/js/admin/user-notif-choice.js:42 |  | 남의 구역(company_admin) |  |
| user-notif-choice.js click | static/js/admin/user-notif-choice.js:56 |  | 남의 구역(company_admin) |  |
| user-notif-choice.js DOMContentLoaded | static/js/admin/user-notif-choice.js:87 |  | 남의 구역(company_admin) |  |
| foms-alert-sync.js foms:alert-ack | static/js/foms/foms-alert-sync.js:50 |  | frontend/alerts/sync.ts |  |
| foms-alert-sync.js visibilitychange | static/js/foms/foms-alert-sync.js:113 |  | frontend/alerts/push_main.ts, frontend/alerts/sync_main.ts, frontend/alerts/urgent_main.ts |  |
| foms-alert-sync.js DOMContentLoaded | static/js/foms/foms-alert-sync.js:118 |  | frontend/alerts/pc_bell_main.ts, frontend/alerts/push_main.ts, frontend/alerts/send_main.ts, frontend/alerts/sync_main.ts, frontend/alerts/urgent.ts, frontend/alerts/urgent_main.ts |  |
| foms-notice-gallery-zoom.js touchstart | static/js/foms/foms-notice-gallery-zoom.js:152 |  | frontend/notice_board/gallery_zoom.ts |  |
| foms-notice-gallery-zoom.js touchmove | static/js/foms/foms-notice-gallery-zoom.js:153 |  | frontend/notice_board/gallery_zoom.ts |  |
| foms-notice-gallery-zoom.js touchend | static/js/foms/foms-notice-gallery-zoom.js:154 |  | frontend/notice_board/gallery_zoom.ts |  |
| foms-notice-gallery-zoom.js touchcancel | static/js/foms/foms-notice-gallery-zoom.js:155 |  | frontend/notice_board/gallery_zoom.ts |  |
| foms-notice-gallery-zoom.js mousedown | static/js/foms/foms-notice-gallery-zoom.js:161 |  | frontend/notice_board/gallery_zoom.ts |  |
| foms-notice-gallery-zoom.js mousemove | static/js/foms/foms-notice-gallery-zoom.js:168 |  | frontend/notice_board/gallery_zoom.ts |  |
| foms-notice-gallery-zoom.js mouseup | static/js/foms/foms-notice-gallery-zoom.js:178 |  | frontend/notice_board/gallery_zoom.ts |  |
| foms-notice-gallery-zoom.js click | static/js/foms/foms-notice-gallery-zoom.js:184 |  | frontend/notice_board/gallery_zoom.ts |  |
| foms-notice-gallery-zoom.js wheel | static/js/foms/foms-notice-gallery-zoom.js:188 |  | frontend/notice_board/gallery_zoom.ts |  |
| foms-notice-gallery.js click | static/js/foms/foms-notice-gallery.js:112, static/js/foms/foms-notice-gallery.js:115, static/js/foms/foms-notice-gallery.js:116, static/js/foms/foms-notice-gallery.js:205 |  | frontend/notice_board/gallery.ts |  |
| foms-notice-gallery.js keydown | static/js/foms/foms-notice-gallery.js:202 |  | frontend/notice_board/gallery.ts |  |
| foms-notice-gallery.js focusin | static/js/foms/foms-notice-gallery.js:203 |  | frontend/notice_board/gallery.ts |  |
| foms-notice-popup.js click | static/js/foms/foms-notice-popup.js:120 |  | frontend/notice_board/popup.ts |  |
| foms-notice-popup.js focusin | static/js/foms/foms-notice-popup.js:139 |  | frontend/notice_board/popup.ts |  |
| foms-notice-popup.js keydown | static/js/foms/foms-notice-popup.js:140 |  | frontend/notice_board/popup.ts |  |
| foms-notice-popup.js toggle | static/js/foms/foms-notice-popup.js:166 |  | frontend/notice_board/popup.ts, frontend/notice_board/list.ts |  |
| foms-notice-popup.js DOMContentLoaded | static/js/foms/foms-notice-popup.js:186 |  | frontend/notice_board/main.ts |  |
| foms-urgent-alert.js click | static/js/foms/foms-urgent-alert.js:65, static/js/foms/foms-urgent-alert.js:74, static/js/foms/foms-urgent-alert.js:83, static/js/foms/foms-urgent-alert.js:88 |  | frontend/alerts/urgent_view.ts, frontend/alerts/urgent.ts |  |
| foms-urgent-alert.js DOMContentLoaded | static/js/foms/foms-urgent-alert.js:224, static/js/foms/foms-urgent-alert.js:292 |  | frontend/alerts/urgent.ts |  |
| foms-urgent-alert.js message | static/js/foms/foms-urgent-alert.js:279 |  | frontend/alerts/urgent_view.ts, frontend/alerts/urgent.ts |  |
| foms-urgent-alert.js visibilitychange | static/js/foms/foms-urgent-alert.js:286 |  | frontend/alerts/push_main.ts, frontend/alerts/sync_main.ts, frontend/alerts/urgent_main.ts |  |
| mobile-notification-focus.js foms:notif-list-rendered | static/js/foms/mobile-notification-focus.js:118 |  | frontend/alerts/focus_main.ts, frontend/alerts/panel_list.ts |  |
| mobile-notification-focus.js foms:main-content-swapped | static/js/foms/mobile-notification-focus.js:120 |  | frontend/alerts/focus_main.ts, frontend/alerts/panel_main.ts |  |
| mobile-notification-focus.js DOMContentLoaded | static/js/foms/mobile-notification-focus.js:123 |  | frontend/alerts/pc_bell_main.ts, frontend/alerts/push_main.ts, frontend/alerts/send_main.ts, frontend/alerts/sync_main.ts, frontend/alerts/urgent.ts, frontend/alerts/urgent_main.ts |  |
| mobile-notification.js hidden.bs.offcanvas | static/js/foms/mobile-notification.js:406 |  | frontend/alerts/panel.ts |  |
| mobile-notification.js click | static/js/foms/mobile-notification.js:433, static/js/foms/mobile-notification.js:445 |  | frontend/alerts/call_main.ts, frontend/alerts/panel_main.ts, frontend/alerts/pc_bell.ts, frontend/alerts/pc_bell_main.ts, frontend/alerts/push_main.ts, frontend/alerts/send_main.ts, frontend/alerts/urgent.ts, frontend/alerts/urgent_main.ts, frontend/alerts/urgent_sound.ts, frontend/alerts/urgent_view.ts |  |
| mobile-notification.js DOMContentLoaded | static/js/foms/mobile-notification.js:476 |  | frontend/alerts/pc_bell_main.ts, frontend/alerts/push_main.ts, frontend/alerts/send_main.ts, frontend/alerts/sync_main.ts, frontend/alerts/urgent.ts, frontend/alerts/urgent_main.ts |  |
| mobile-notification.js foms:main-content-swapped | static/js/foms/mobile-notification.js:483 |  | frontend/alerts/focus_main.ts, frontend/alerts/panel_main.ts |  |
| mobile-push.js click | static/js/foms/mobile-push.js:605 |  | frontend/alerts/call_main.ts, frontend/alerts/panel_main.ts, frontend/alerts/pc_bell.ts, frontend/alerts/pc_bell_main.ts, frontend/alerts/push_main.ts, frontend/alerts/send_main.ts, frontend/alerts/urgent.ts, frontend/alerts/urgent_main.ts, frontend/alerts/urgent_sound.ts, frontend/alerts/urgent_view.ts |  |
| mobile-push.js visibilitychange | static/js/foms/mobile-push.js:644 |  | frontend/alerts/push_main.ts, frontend/alerts/sync_main.ts, frontend/alerts/urgent_main.ts |  |
| mobile-push.js DOMContentLoaded | static/js/foms/mobile-push.js:658 |  | frontend/alerts/pc_bell_main.ts, frontend/alerts/push_main.ts, frontend/alerts/send_main.ts, frontend/alerts/sync_main.ts, frontend/alerts/urgent.ts, frontend/alerts/urgent_main.ts |  |
| dashboard-notifications.js click | static/js/orders/dashboard-notifications.js:55, static/js/orders/dashboard-notifications.js:129 |  | frontend/alerts/pc_bell.ts |  |
| dashboard-notifications.js DOMContentLoaded | static/js/orders/dashboard-notifications.js:121 |  | frontend/alerts/pc_bell_main.ts, frontend/alerts/push_main.ts, frontend/alerts/send_main.ts, frontend/alerts/sync_main.ts, frontend/alerts/urgent.ts, frontend/alerts/urgent_main.ts |  |
| erp-alimtalk-send.js click | static/js/orders/erp-alimtalk-send.js:323, static/js/orders/erp-alimtalk-send.js:332, static/js/orders/erp-alimtalk-send.js:357, static/js/orders/erp-alimtalk-send.js:407 |  | frontend/alimtalk/picker.ts |  |
| erp-alimtalk-send.js hidden.bs.modal | static/js/orders/erp-alimtalk-send.js:376 |  | frontend/alimtalk/picker.ts |  |
| erp-alimtalk-trace.js click | static/js/orders/erp-alimtalk-trace.js:561 |  | frontend/alimtalk/trace_chip.ts |  |
| erp-alimtalk-trace.js foms:alimtalk-trace-update | static/js/orders/erp-alimtalk-trace.js:570 |  | frontend/alimtalk/send.ts, frontend/alimtalk/trace_main.ts |  |
| erp-alimtalk-trace.js foms:share-trace-update | static/js/orders/erp-alimtalk-trace.js:578 |  | frontend/alimtalk/trace_main.ts |  |
| erp-alimtalk-trace.js foms:erp-structured-loaded | static/js/orders/erp-alimtalk-trace.js:584 |  | frontend/alimtalk/trace_main.ts |  |
| erp-alimtalk-trace.js DOMContentLoaded | static/js/orders/erp-alimtalk-trace.js:590 |  | frontend/alimtalk/trace_main.ts |  |
| erp-same-customer-notice.js blur | static/js/orders/erp-same-customer-notice.js:175 |  | 남의 구역(주문) |  |
| erp-same-customer-notice.js change | static/js/orders/erp-same-customer-notice.js:176 |  | 남의 구역(주문) |  |
| erp-same-customer-notice.js hidden.bs.modal | static/js/orders/erp-same-customer-notice.js:179 |  | 남의 구역(주문) |  |

## JS 누르는 자리 (31)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| notices-draft.js a[href] | static/js/admin/notices-draft.js:67 |  | frontend/notice_board/admin/draft.ts |  |
| notices-form.js [data-audience-chip] | static/js/admin/notices-form.js:274 |  | frontend/notice_board/admin/audience.ts, frontend/notice_board/admin/form.ts |  |
| notices-images.js [data-image-action] | static/js/admin/notices-images.js:188 |  | frontend/notice_board/admin/images.ts |  |
| notices-list.js [data-notice-delete] | static/js/admin/notices-list.js:180 |  | frontend/notice_board/admin/list.ts |  |
| notices-status.js [data-status-tab] | static/js/admin/notices-status.js:156 |  | frontend/notice_board/admin/status.ts |  |
| push-subscription-status.js [data-push-status-reload] | static/js/admin/push-subscription-status.js:103 |  | frontend/alerts/send_status.ts |  |
| user-notif-choice.js [data-notif-group] | static/js/admin/user-notif-choice.js:45, static/js/admin/user-notif-choice.js:61 |  | 남의 구역(company_admin) |  |
| user-notif-choice.js [data-notif-toggle] | static/js/admin/user-notif-choice.js:59 |  | 남의 구역(company_admin) |  |
| user-notif-choice.js [data-notif-all-on] | static/js/admin/user-notif-choice.js:65 |  | 남의 구역(company_admin) |  |
| foms-notice-gallery.js [data-gallery-close] | static/js/foms/foms-notice-gallery.js:113 |  | frontend/notice_board/gallery.ts |  |
| foms-notice-gallery.js [data-foms-notice-thumb] | static/js/foms/foms-notice-gallery.js:206 |  | frontend/notice_board/gallery.ts |  |
| foms-notice-gallery.js [data-foms-notice-images] | static/js/foms/foms-notice-gallery.js:208 |  | frontend/notice_board/gallery.ts |  |
| foms-notice-popup.js [data-foms-notice-item] | static/js/foms/foms-notice-popup.js:168 |  | frontend/notice_board/list.ts |  |
| mobile-notification.js [data-foms-notif-row] | static/js/foms/mobile-notification.js:281, static/js/foms/mobile-notification.js:310, static/js/foms/mobile-notification.js:332 |  | frontend/alerts/panel_actions.ts |  |
| mobile-notification.js [data-foms-notif-open] | static/js/foms/mobile-notification.js:435 |  | frontend/alerts/panel.ts |  |
| mobile-notification.js [data-foms-notif-consult] | static/js/foms/mobile-notification.js:449 |  | frontend/alerts/panel_actions.ts |  |
| mobile-notification.js [data-foms-notif-ack] | static/js/foms/mobile-notification.js:451 |  | frontend/alerts/panel_actions.ts |  |
| mobile-notification.js [data-foms-notif-read-item] | static/js/foms/mobile-notification.js:454 |  | frontend/alerts/panel_actions.ts |  |
| mobile-notification.js [data-foms-notif-archive-item] | static/js/foms/mobile-notification.js:457 |  | frontend/alerts/panel_actions.ts |  |
| mobile-notification.js [data-foms-notif-read-all] | static/js/foms/mobile-notification.js:460 |  | frontend/alerts/panel_actions.ts |  |
| mobile-notification.js [data-foms-notif-archive-all] | static/js/foms/mobile-notification.js:463 |  | frontend/alerts/panel_actions.ts |  |
| mobile-notification.js [data-foms-notif-item] | static/js/foms/mobile-notification.js:466 |  | frontend/alerts/panel_actions.ts |  |
| mobile-push.js [data-foms-push-toggle] | static/js/foms/mobile-push.js:607 |  | frontend/alerts/push_steps.ts |  |
| mobile-push.js [data-foms-push-test] | static/js/foms/mobile-push.js:616 |  | frontend/alerts/push_steps.ts |  |
| mobile-push.js [data-foms-push-guide-toggle] | static/js/foms/mobile-push.js:623 |  | frontend/alerts/push_steps.ts |  |
| mobile-push.js [data-foms-notif-open] | static/js/foms/mobile-push.js:635 |  | frontend/alerts/panel.ts, frontend/alerts/panel_main.ts, frontend/alerts/push_main.ts |  |
| dashboard-notifications.js #notification-list .notification-item[data-notification-id] | static/js/orders/dashboard-notifications.js:56 |  | frontend/alerts/pc_bell.ts |  |
| erp-alimtalk-send.js .erp-alimtalk-send-btn:not([data-tmf-alimtalk-send]) | static/js/orders/erp-alimtalk-send.js:326 |  | frontend/alimtalk/send.ts |  |
| erp-alimtalk-send.js #erp-alimtalk-confirm-btn | static/js/orders/erp-alimtalk-send.js:335 |  | frontend/alimtalk/send.ts |  |
| erp-alimtalk-send.js #erp-alimtalk-picker-btn | static/js/orders/erp-alimtalk-send.js:410 |  | frontend/alimtalk/picker.ts |  |
| erp-alimtalk-trace.js [data-erp-alimtalk-trace-open] | static/js/orders/erp-alimtalk-trace.js:564 |  | frontend/alimtalk/trace_history.ts |  |

## JS 붙이는 표지 (25)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| notices-draft.js data-notice | static/js/admin/notices-draft.js:51 |  | frontend/notice_board/admin/draft.ts |  |
| notices-form.js data-audience-chip | static/js/admin/notices-form.js:84 |  | frontend/notice_board/admin/audience.ts, frontend/notice_board/admin/form.ts |  |
| notices-form.js data-value | static/js/admin/notices-form.js:85 |  | frontend/notice_board/admin/audience.ts |  |
| notices-form.js data-side | static/js/admin/notices-form.js:166 |  | frontend/notice_board/admin/preview.ts |  |
| notices-images.js data-image-action | static/js/admin/notices-images.js:61 |  | frontend/notice_board/admin/images.ts |  |
| notices-images.js data-image-index | static/js/admin/notices-images.js:62 |  | frontend/notice_board/admin/images.ts |  |
| notices-images.js data-foms-notice-images | static/js/admin/notices-images.js:83 |  | frontend/notice_board/admin/images.ts |  |
| notices-images.js data-foms-notice-thumb | static/js/admin/notices-images.js:86 |  | frontend/notice_board/admin/images.ts |  |
| notices-images.js data-index | static/js/admin/notices-images.js:87 |  | frontend/notice_board/admin/images.ts |  |
| notices-list.js data-notice-id | static/js/admin/notices-list.js:105 |  | frontend/notice_board/admin/row.ts |  |
| notices-list.js data-notice-delete | static/js/admin/notices-list.js:135 |  | frontend/notice_board/admin/row.ts, frontend/notice_board/admin/list.ts |  |
| notices-list.js data-notice-title | static/js/admin/notices-list.js:136 |  | frontend/notice_board/admin/row.ts, frontend/notice_board/admin/list.ts |  |
| push-subscription-status.js data-push-status-message | static/js/admin/push-subscription-status.js:35 |  | frontend/alerts/send_status.ts |  |
| foms-notice-popup.js data-read | static/js/foms/foms-notice-popup.js:170, static/js/foms/foms-notice-popup.js:181 |  | frontend/notice_board/list.ts |  |
| foms-urgent-alert.js data-foms-urgent-sound-status | static/js/foms/foms-urgent-alert.js:85 |  | frontend/alerts/urgent_view.ts |  |
| foms-urgent-alert.js data-ntype | static/js/foms/foms-urgent-alert.js:119 |  | frontend/alerts/urgent_view.ts |  |
| mobile-notification.js data-foms-notif-hide-bound | static/js/foms/mobile-notification.js:405 |  | frontend/alerts/panel.ts |  |
| mobile-push.js data-foms-push-toggle | static/js/foms/mobile-push.js:199 |  | frontend/alerts/push_steps.ts |  |
| mobile-push.js data-foms-push-guide | static/js/foms/mobile-push.js:285 |  | frontend/alerts/push_steps.ts |  |
| mobile-push.js data-foms-push-guide-toggle | static/js/foms/mobile-push.js:321 |  | frontend/alerts/push_steps.ts |  |
| mobile-push.js data-foms-push-test | static/js/foms/mobile-push.js:346 |  | frontend/alerts/push_steps.ts |  |
| erp-alimtalk-send.js data-erp-alimtalk-replay | static/js/orders/erp-alimtalk-send.js:385 |  | frontend/alimtalk/picker.ts |  |
| erp-alimtalk-trace.js data-erp-alimtalk-trace-open | static/js/orders/erp-alimtalk-trace.js:225, static/js/orders/erp-alimtalk-trace.js:284 |  | frontend/alimtalk/trace_chip.ts, frontend/alimtalk/trace_history.ts |  |
| erp-alimtalk-trace.js data-foms-no-autodismiss | static/js/orders/erp-alimtalk-trace.js:228, static/js/orders/erp-alimtalk-trace.js:288 |  | frontend/alimtalk/trace_chip.ts |  |
| erp-alimtalk-trace.js data-erp-share-trace | static/js/orders/erp-alimtalk-trace.js:289 |  | frontend/alimtalk/trace_chip.ts |  |

## 화면 요소 (89)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| notices-form.js <button> data-audience-chip | static/js/admin/notices-form.js:82 |  | frontend/notice_board/admin/audience.ts, frontend/notice_board/admin/form.ts |  |
| notices-form.js <input> class= | static/js/admin/notices-form.js:277 |  | frontend/notice_board/admin/audience.ts, frontend/notice_board/admin/preview.ts, frontend/notice_board/admin/form.ts |  |
| notices-images.js <button> data-image-action | static/js/admin/notices-images.js:58 |  | frontend/notice_board/admin/images.ts |  |
| notices-images.js <div> data-foms-notice-images | static/js/admin/notices-images.js:82 |  | frontend/notice_board/admin/images.ts |  |
| notices-images.js <button> data-foms-notice-thumb 사진 | static/js/admin/notices-images.js:84 |  | frontend/notice_board/admin/images.ts |  |
| notices-list.js <a> data-notice-id | static/js/admin/notices-list.js:98 |  | frontend/notice_board/admin/row.ts |  |
| notices-list.js <button> data-notice-delete 지우기 | static/js/admin/notices-list.js:133 |  | frontend/notice_board/admin/row.ts, frontend/notice_board/admin/list.ts |  |
| foms-notice-gallery.js <button> class=foms-notice-thumb | static/js/foms/foms-notice-gallery.js:67 |  | frontend/notice_board/gallery.ts |  |
| foms-notice-gallery.js <button> class=foms-notice-gallery__close | static/js/foms/foms-notice-gallery.js:103 |  | frontend/notice_board/gallery.ts |  |
| foms-notice-gallery.js <button> class=foms-notice-gallery__nav foms-notice-gallery__nav--prev | static/js/foms/foms-notice-gallery.js:105 |  | frontend/notice_board/gallery.ts |  |
| foms-notice-gallery.js <button> class=foms-notice-gallery__nav foms-notice-gallery__nav--next | static/js/foms/foms-notice-gallery.js:107 |  | frontend/notice_board/gallery.ts |  |
| foms-urgent-alert.js <div> class=foms-urgent-alert__count | static/js/foms/foms-urgent-alert.js:56 |  | frontend/alerts/urgent_view.ts |  |
| foms-urgent-alert.js <button> class=foms-urgent-alert__btn 확인 | static/js/foms/foms-urgent-alert.js:62 |  | frontend/alerts/urgent_view.ts |  |
| foms-urgent-alert.js <button> class=foms-urgent-alert__btn foms-urgent-alert__open 주문 열기 | static/js/foms/foms-urgent-alert.js:70 |  | frontend/alerts/urgent_view.ts |  |
| foms-urgent-alert.js <button> data-foms-urgent-sound-status 사이렌 소리 켜기·시험 | static/js/foms/foms-urgent-alert.js:80 |  | frontend/alerts/urgent_view.ts |  |
| mobile-notification.js <a> data-foms-notif-consult 상담 열기 | static/js/foms/mobile-notification.js:141 |  | frontend/alerts/panel_list.ts, frontend/alerts/panel_actions.ts |  |
| mobile-notification.js <a> class= when a deep link exists; action buttons | static/js/foms/mobile-notification.js:158 |  | frontend/alerts/panel_list.ts, frontend/alerts/panel_actions.ts, frontend/alerts/panel.ts |  |
| mobile-notification.js <button> data-foms-notif-ack ' + ' | static/js/foms/mobile-notification.js:174 | type=button | frontend/alerts/panel_list.ts, frontend/alerts/panel_actions.ts |  |
| mobile-notification.js <button> data-foms-notif-read-item ' + ' | static/js/foms/mobile-notification.js:180 | type=button | frontend/alerts/panel_list.ts, frontend/alerts/panel_actions.ts |  |
| mobile-notification.js <button> data-foms-notif-archive-item ' + ' | static/js/foms/mobile-notification.js:186 | type=button | frontend/alerts/panel_list.ts, frontend/alerts/panel_actions.ts |  |
| mobile-notification.js <a> class= -adjacent row never trigger navigation. | static/js/foms/mobile-notification.js:444 |  | frontend/alerts/panel_list.ts, frontend/alerts/panel_actions.ts, frontend/alerts/panel.ts |  |
| mobile-push.js <button> data-foms-push-toggle | static/js/foms/mobile-push.js:196 |  | frontend/alerts/push_steps.ts |  |
| mobile-push.js <div> data-foms-push-guide | static/js/foms/mobile-push.js:283 |  | frontend/alerts/push_steps.ts |  |
| mobile-push.js <button> data-foms-push-guide-toggle | static/js/foms/mobile-push.js:318 |  | frontend/alerts/push_steps.ts |  |
| mobile-push.js <button> data-foms-push-test | static/js/foms/mobile-push.js:343 |  | frontend/alerts/push_steps.ts |  |
| dashboard-notifications.js <div> data-notification-id= + n.id + ' + ' | static/js/orders/dashboard-notifications.js:45 |  | frontend/alerts/pc_bell.ts |  |
| erp-alimtalk-trace.js <span> data-erp-alimtalk-trace-open=1 | static/js/orders/erp-alimtalk-trace.js:205 |  | frontend/alimtalk/trace_chip.ts, frontend/alimtalk/trace_history.ts |  |
| erp-same-customer-notice.js <a> class=alert-link text-nowrap | static/js/orders/erp-same-customer-notice.js:102 |  | 남의 구역(주문) |  |
| alimtalk_failures.html <form> action={{ url_for('admin.alimtalk_failures') }} | templates/admin/alimtalk_failures.html:20 |  | templates/alimtalk/failures.html |  |
| alimtalk_failures.html <input> id=days | templates/admin/alimtalk_failures.html:23 | type=number | templates/alimtalk/failures.html |  |
| alimtalk_failures.html <select> id=kind | templates/admin/alimtalk_failures.html:28 |  | templates/alimtalk/failures.html |  |
| alimtalk_failures.html <button> class=btn btn-primary 조회 | templates/admin/alimtalk_failures.html:35 | type=submit | templates/alimtalk/failures.html |  |
| alimtalk_failures.html <a> href={{ url_for('admin.alimtalk_failures') }} 초기화 | templates/admin/alimtalk_failures.html:36 |  | templates/alimtalk/failures.html |  |
| alimtalk_failures.html <a> href={{ url_for('order_edit.edit_order', order_id=row.order_id, open='erp-order') }} {{ row.customer_name }} (#{{ row.order_i | templates/admin/alimtalk_failures.html:70 |  | templates/alimtalk/failures.html |  |
| alimtalk_failures.html <a> href={{ url_for('admin.alimtalk_failures', page=page-1, days=days, kind=kind) }} 이전 | templates/admin/alimtalk_failures.html:100 |  | templates/alimtalk/failures.html |  |
| alimtalk_failures.html <a> href={{ url_for('admin.alimtalk_failures', page=page+1, days=days, kind=kind) }} 다음 | templates/admin/alimtalk_failures.html:106 |  | templates/alimtalk/failures.html |  |
| form.html <a> href={{ url_for('notices_admin.notices_list') }} | templates/admin/notices/form.html:17 |  | templates/notice_board/admin_form.html |  |
| form.html <form> data-notice-form-el | templates/admin/notices/form.html:25 |  | templates/notice_board/admin_form.html |  |
| form.html <input> id=notice-title | templates/admin/notices/form.html:29 | type=text | templates/notice_board/admin_form.html |  |
| form.html <textarea> id=notice-body | templates/admin/notices/form.html:32 |  | templates/notice_board/admin_form.html |  |
| form.html <input> data-foms-no-capture | templates/admin/notices/form.html:39 | type=file | templates/notice_board/admin_form.html |  |
| form.html <button> data-audience-chip=staff-all 본사 전체 | templates/admin/notices/form.html:56 | type=button | templates/notice_board/admin_form.html |  |
| form.html <button> data-audience-chip=partner-all 협력사 전체 | templates/admin/notices/form.html:64 | type=button | templates/notice_board/admin_form.html |  |
| form.html <input> data-notice-field=display_mode | templates/admin/notices/form.html:76, templates/admin/notices/form.html:81 | type=radio | templates/notice_board/admin_form.html |  |
| form.html <input> id=notice-starts | templates/admin/notices/form.html:93 | type=datetime-local | templates/notice_board/admin_form.html |  |
| form.html <input> id=notice-ends | templates/admin/notices/form.html:98 | type=datetime-local | templates/notice_board/admin_form.html |  |
| form.html <input> id=notice-pinned | templates/admin/notices/form.html:103 | type=checkbox | templates/notice_board/admin_form.html |  |
| form.html <a> href={{ url_for('notices_admin.notices_list') }} 취소 | templates/admin/notices/form.html:109 |  | templates/notice_board/admin_form.html |  |
| form.html <button> data-notice-submit 고친 내용 저장공지 올리기 | templates/admin/notices/form.html:110 | type=submit | templates/notice_board/admin_form.html |  |
| list.html <a> href={{ url_for('admin.admin_notifications') }} 공지/알림 발송 | templates/admin/notices/list.html:16 |  | templates/notice_board/admin_list.html |  |
| list.html <a> data-notice-new | templates/admin/notices/list.html:18 |  | templates/notice_board/admin_list.html |  |
| status.html <a> href={{ url_for('notices_admin.notices_list') }} | templates/admin/notices/status.html:16 |  | templates/notice_board/admin_status.html |  |
| status.html <button> data-status-refresh | templates/admin/notices/status.html:22 | type=button | templates/notice_board/admin_status.html |  |
| status.html <a> href={{ url_for('notices_admin.notice_edit', notice_id=notice_id) }} 고치기 | templates/admin/notices/status.html:23 |  | templates/notice_board/admin_status.html |  |
| status.html <button> data-status-tab=staff 본사 | templates/admin/notices/status.html:40 | type=button | templates/notice_board/admin_status.html |  |
| status.html <button> data-status-tab=partner 협력사 | templates/admin/notices/status.html:42 | type=button | templates/notice_board/admin_status.html |  |
| status.html <input> id=notice-only-pending | templates/admin/notices/status.html:46 | type=checkbox | templates/notice_board/admin_status.html |  |
| notifications_send.html <form> id=notifSendForm | templates/admin/notifications_send.html:12 |  | templates/alerts/send.html |  |
| notifications_send.html <input> id=noti-title | templates/admin/notifications_send.html:16 | type=text | templates/alerts/send.html |  |
| notifications_send.html <textarea> id=noti-message | templates/admin/notifications_send.html:23 |  | templates/alerts/send.html |  |
| notifications_send.html <input> id=tt-all | templates/admin/notifications_send.html:31 | type=radio | templates/alerts/send.html |  |
| notifications_send.html <input> id=tt-team | templates/admin/notifications_send.html:35 | type=radio | templates/alerts/send.html |  |
| notifications_send.html <input> id=tt-user | templates/admin/notifications_send.html:39 | type=radio | templates/alerts/send.html |  |
| notifications_send.html <select> id=noti-team | templates/admin/notifications_send.html:48 |  | templates/alerts/send.html |  |
| notifications_send.html <select> id=noti-users | templates/admin/notifications_send.html:61 |  | templates/alerts/send.html |  |
| notifications_send.html <input> id=noti-urgent | templates/admin/notifications_send.html:69 | type=checkbox | templates/alerts/send.html |  |
| notifications_send.html <button> id=send-btn | templates/admin/notifications_send.html:79 | type=submit | templates/alerts/send.html |  |
| notifications_send.html <button> data-push-status-reload | templates/admin/notifications_send.html:97 | type=button | templates/alerts/send.html |  |
| _items.html <a> href={{ filter_url }}?filter={{ code }} {{ label }} | templates/notices/_items.html:12 |  | templates/notice_board/items.html |  |
| _items.html <summary> class=foms-notice-item__head | templates/notices/_items.html:20 |  | templates/notice_board/items.html |  |
| _items.html <button> data-foms-notice-thumb 사진 {{ loop.index }} / {{ n.images¦length | templates/notices/_items.html:37 | type=button | templates/notice_board/items.html |  |
| erp_alimtalk_modal.html <button> data-bs-dismiss=modal 닫기 | templates/orders/partials/erp_alimtalk_modal.html:8 | type=button | templates/alimtalk/send_modal.html |  |
| erp_alimtalk_modal.html <button> data-bs-dismiss=modal 취소 | templates/orders/partials/erp_alimtalk_modal.html:17 | type=button | templates/alimtalk/send_modal.html |  |
| erp_alimtalk_modal.html <button> id=erp-alimtalk-confirm-btn | templates/orders/partials/erp_alimtalk_modal.html:19 | type=button | templates/alimtalk/send_modal.html |  |
| erp_alimtalk_picker_modal.html <button> data-bs-dismiss=modal 닫기 | templates/orders/partials/erp_alimtalk_picker_modal.html:10 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_picker_modal.html <button> id=erp-alimtalk-send-btn-sheet | templates/orders/partials/erp_alimtalk_picker_modal.html:14 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_picker_modal.html <button> id=erp-share-alimtalk-quick-btn-sheet | templates/orders/partials/erp_alimtalk_picker_modal.html:19 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_picker_modal.html <button> id=erp-share-alimtalk-quick-est-btn-sheet | templates/orders/partials/erp_alimtalk_picker_modal.html:24 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_picker_modal.html <button> id=erp-share-alimtalk-quick-bundle-btn-sheet | templates/orders/partials/erp_alimtalk_picker_modal.html:29 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_picker_modal.html <button> id=erp-share-sms-self-drawing-btn-sheet | templates/orders/partials/erp_alimtalk_picker_modal.html:34 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_picker_modal.html <button> id=erp-share-sms-self-estimate-btn-sheet | templates/orders/partials/erp_alimtalk_picker_modal.html:39 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_picker_modal.html <button> id=erp-share-open-btn-sheet | templates/orders/partials/erp_alimtalk_picker_modal.html:44 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_picker_modal.html <button> id=erp-alimtalk-trace-open-btn-sheet | templates/orders/partials/erp_alimtalk_picker_modal.html:52 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_picker_modal.html <button> data-bs-dismiss=modal 취소 | templates/orders/partials/erp_alimtalk_picker_modal.html:60 | type=button | templates/alimtalk/picker_modal.html |  |
| erp_alimtalk_trace_modal.html <button> data-bs-dismiss=modal 닫기 | templates/orders/partials/erp_alimtalk_trace_modal.html:9, templates/orders/partials/erp_alimtalk_trace_modal.html:16 | type=button | templates/alimtalk/trace_modal.html |  |
| erp_mobile_notification_panel.html <button> data-foms-notif-read-all | templates/partials/shared/erp_mobile_notification_panel.html:17 | type=button | templates/alerts/panel.html |  |
| erp_mobile_notification_panel.html <button> data-foms-notif-archive-all | templates/partials/shared/erp_mobile_notification_panel.html:20 | type=button | templates/alerts/panel.html |  |
| erp_mobile_notification_panel.html <button> data-bs-dismiss=offcanvas 알림 닫기 | templates/partials/shared/erp_mobile_notification_panel.html:23 | type=button | templates/alerts/panel.html |  |
| notice_popup.html <button> data-foms-notice-ok 확인 | templates/partials/shared/notice_popup.html:21 | type=button | templates/notice_board/popup.html |  |

## JS 부르는 주소 (28)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| notices-form.js /api/admin/notices | static/js/admin/notices-form.js:18 |  | frontend/notice_board/admin/form.ts |  |
| notices-form.js /admin/notices | static/js/admin/notices-form.js:19 |  | frontend/notice_board/admin/form.ts |  |
| notices-images.js /api/admin/notices/images | static/js/admin/notices-images.js:22 |  | frontend/notice_board/admin/images.ts |  |
| notices-list.js /api/admin/notices | static/js/admin/notices-list.js:13 |  | frontend/notice_board/admin/list.ts |  |
| notices-list.js /admin/notices | static/js/admin/notices-list.js:14 |  | frontend/notice_board/admin/list.ts |  |
| notices-list.js /edit | static/js/admin/notices-list.js:132 |  | frontend/notice_board/admin/row.ts |  |
| push-subscription-status.js /erp/api/notifications/push/subscriptions-status?team=SALES | static/js/admin/push-subscription-status.js:13 |  | frontend/alerts/send_status.ts |  |
| foms-alert-sync.js /erp/api/notifications/pending-interrupts | static/js/foms/foms-alert-sync.js:19 |  | frontend/alerts/sync.ts |  |
| foms-urgent-alert.js /erp/api/notifications/pending-urgent | static/js/foms/foms-urgent-alert.js:12 |  | frontend/alerts/urgent.ts |  |
| foms-urgent-alert.js /erp/notifications/ | static/js/foms/foms-urgent-alert.js:78 |  | frontend/alerts/urgent.ts |  |
| foms-urgent-alert.js /erp/api/notifications/ | static/js/foms/foms-urgent-alert.js:156 |  | frontend/alerts/urgent.ts |  |
| mobile-notification.js /erp/notifications/ | static/js/foms/mobile-notification.js:55 |  | frontend/alerts/panel_list.ts |  |
| mobile-notification.js /erp/api/notifications?limit= | static/js/foms/mobile-notification.js:249 |  | frontend/alerts/panel_list.ts |  |
| mobile-notification.js /erp/api/notifications/ | static/js/foms/mobile-notification.js:290, static/js/foms/mobile-notification.js:308, static/js/foms/mobile-notification.js:330, static/js/foms/mobile-notification.js:348 |  | frontend/alerts/panel_list.ts, frontend/alerts/panel_actions.ts |  |
| mobile-notification.js /erp/api/notifications/read-all | static/js/foms/mobile-notification.js:363 |  | frontend/alerts/panel_actions.ts, frontend/alerts/pc_bell.ts |  |
| mobile-notification.js /erp/api/notifications/archive-all | static/js/foms/mobile-notification.js:376 |  | frontend/alerts/panel_actions.ts |  |
| mobile-push.js /erp/api/notifications/mobile-state | static/js/foms/mobile-push.js:28 |  | frontend/alerts/push_state.ts |  |
| mobile-push.js /erp/api/notifications/push/vapid-public-key | static/js/foms/mobile-push.js:29 |  | frontend/alerts/push_subscribe.ts |  |
| mobile-push.js /erp/api/notifications/push/subscribe | static/js/foms/mobile-push.js:30 |  | frontend/alerts/push_subscribe.ts |  |
| mobile-push.js /erp/api/notifications/push/test | static/js/foms/mobile-push.js:31 |  | frontend/alerts/push_subscribe.ts |  |
| dashboard-notifications.js /erp/api/notifications?limit=20 | static/js/orders/dashboard-notifications.js:24 |  | frontend/alerts/pc_bell.ts |  |
| dashboard-notifications.js /erp/api/notifications/${notificationId}/read | static/js/orders/dashboard-notifications.js:76 |  | frontend/alerts/pc_bell.ts |  |
| dashboard-notifications.js /erp/notifications/${encodeURIComponent | static/js/orders/dashboard-notifications.js:80 |  | frontend/alerts/pc_bell.ts |  |
| dashboard-notifications.js /erp/api/notifications/read-all | static/js/orders/dashboard-notifications.js:88 |  | frontend/alerts/pc_bell.ts |  |
| erp-alimtalk-send.js /api/kakao/alimtalk/send-manual/ | static/js/orders/erp-alimtalk-send.js:248 |  | frontend/alimtalk/send.ts |  |
| erp-alimtalk-send.js /api/kakao/alimtalk/preview/ | static/js/orders/erp-alimtalk-send.js:296 |  | frontend/alimtalk/send.ts |  |
| erp-alimtalk-trace.js /api/kakao/alimtalk/confirm-channel/ | static/js/orders/erp-alimtalk-trace.js:351 |  | frontend/alimtalk/trace.ts |  |
| erp-alimtalk-trace.js /api/orders/ | static/js/orders/erp-alimtalk-trace.js:524 |  | frontend/alimtalk/trace_history.ts |  |

## JS 기억해 두는 값 (2)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| notices-form.js foms-notice-flash | static/js/admin/notices-form.js:258 |  | frontend/notice_board/admin/form.ts |  |
| notices-list.js foms-notice-flash | static/js/admin/notices-list.js:185, static/js/admin/notices-list.js:187 |  | frontend/notice_board/admin/list.ts |  |

## JS 내보내는 신호 (5)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-urgent-alert.js foms:urgent-shown | static/js/foms/foms-urgent-alert.js:137 |  | frontend/alerts/urgent.ts |  |
| foms-urgent-alert.js foms:urgent-acked | static/js/foms/foms-urgent-alert.js:183 |  | frontend/alerts/urgent.ts |  |
| mobile-notification.js foms:notif-list-rendered | static/js/foms/mobile-notification.js:203 |  | frontend/alerts/panel_list.ts |  |
| erp-alimtalk-send.js foms:alimtalk-trace-update | static/js/orders/erp-alimtalk-send.js:237 |  | frontend/alimtalk/send.ts |  |
| erp-alimtalk-trace.js foms:send-trace-refresh | static/js/orders/erp-alimtalk-trace.js:322 |  | frontend/alimtalk/trace.ts |  |

## 화면이 넘기는 주소 (10)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| mobile-notification.js data-foms-notif-href | static/js/foms/mobile-notification.js | ' + esc(href) + ' | frontend/alerts/panel_list.ts, frontend/alerts/panel_actions.ts |  |
| form.html data-api-url | templates/admin/notices/form.html | {{ api_base }} | templates/notice_board/admin_form.html |  |
| form.html data-options-url | templates/admin/notices/form.html | {{ api_base }}/audience-options | templates/notice_board/admin_form.html |  |
| form.html data-upload-url | templates/admin/notices/form.html | {{ api_base }}/images | templates/notice_board/admin_form.html |  |
| list.html data-api-url | templates/admin/notices/list.html | {{ api_base }} | templates/notice_board/admin_list.html |  |
| status.html data-status-url | templates/admin/notices/status.html | {{ api_base }}/{{ notice_id }}/status | templates/notice_board/admin_status.html |  |
| status.html data-edit-url | templates/admin/notices/status.html | {{ url_for('notices_admin.notice_edit', notice_id=notice_id) }} | templates/notice_board/admin_status.html |  |
| _items.html data-read-url | templates/notices/_items.html | {{ url_for('notices_api.read_notice', notice_id=0) }} | templates/notice_board/items.html |  |
| notice_popup.html data-list-url | templates/partials/shared/notice_popup.html | {{ url_for('notices_api.list_notices', view='popup') }} | templates/notice_board/popup.html |  |
| notice_popup.html data-ack-url | templates/partials/shared/notice_popup.html | {{ url_for('notices_api.ack_notice', notice_id=0) }} | templates/notice_board/popup.html |  |

## 설정 (7)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| VAPID_PRIVATE_KEY | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/routes/push.py, foms/areas/notify/service/push_send.py |  |
| FOMS_ALIMTALK_AUTO_ENABLED | foms/services/kakao_alimtalk.py |  | foms/areas/alimtalk/service/send.py |  |
| FOMS_ESCALATION_MINUTES | foms/services/notifications/escalation.py |  | foms/areas/notify/schemas/escalation_rules.py |  |
| FOMS_ESCALATION_EXEMPT_TYPES | foms/services/notifications/escalation.py |  | foms/areas/notify/schemas/escalation_rules.py |  |
| FOMS_WEB_PUSH_ENABLED | foms/services/notifications/push_sender.py |  | foms/areas/notify/service/push_queue.py |  |
| VAPID_CLAIMS_SUB | foms/services/notifications/push_sender.py |  | foms/areas/notify/service/push_send.py |  |
| FOMS_PUSH_P1_TYPES | foms/services/notifications/push_sender.py |  | foms/areas/notify/schemas/push_rules.py |  |

## DB 칸 (146)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/kakao/__init__.py, foms/api/notifications/__init__.py, foms/api/share_sms_fallback.py, foms/services/alimtalk_delivery_handler.py, foms/services/erp_actions/notice_retry.py, foms/services/erp_actions/notify.py, foms/services/kakao_alimtalk.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py, foms/web/admin/alimtalk_failures.py, foms/web/notification_open.py |  | foms/areas/alimtalk/routes/api.py, foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent_targets.py, foms/areas/alerts/service/urgent.py, foms/areas/alimtalk/service/outbox.py, foms/areas/alimtalk/schemas/template.py, foms/areas/alimtalk/service/provider.py, foms/areas/alimtalk/service/history.py, foms/areas/alimtalk/service/send.py, foms/areas/alimtalk/service/channel.py, foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py, foms/areas/alerts/routes/open.py |  |
| orders.structured_data | foms/api/kakao/__init__.py, foms/api/notifications/__init__.py, foms/api/share_sms_fallback.py, foms/services/erp_actions/notify.py, foms/services/kakao_alimtalk.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py, foms/web/admin/alimtalk_failures.py, foms/web/notification_open.py |  | foms/areas/alimtalk/routes/api.py, foms/areas/alerts/queries/bell.py, foms/areas/alimtalk/schemas/template.py, foms/areas/alimtalk/service/provider.py, foms/areas/alimtalk/service/history.py, foms/areas/alimtalk/service/send.py, foms/areas/alimtalk/service/channel.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/queries/push.py, foms/areas/alimtalk/service/failures.py, foms/areas/alerts/routes/open.py |  |
| notifications.id | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py, foms/services/notifications/backfill.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/notification_push_delivery.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py, foms/web/notification_open.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent_targets.py, foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/backfill.py, foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_outbox.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py, foms/areas/alerts/routes/open.py |  |
| notifications.order_id | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py, foms/web/notification_open.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/routes/bell.py, foms/areas/alerts/routes/urgent.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/alerts/routes/open.py |  |
| notifications.notification_type | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/schemas/push_rules.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py |  |
| notifications.target_type | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/web/notification_open.py |  | foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/alerts/routes/open.py |  |
| notifications.target_team | foms/api/notifications/__init__.py, foms/services/notifications/push_overlap.py |  | foms/areas/notify/service/push_overlap.py |  |
| notifications.target_user_id | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/web/notification_open.py |  | foms/areas/alerts/routes/urgent.py, foms/areas/alerts/schemas/urgent_call.py, foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/alerts/routes/open.py |  |
| notifications.is_urgent | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/schemas/push_rules.py, foms/areas/notify/service/push_payload.py |  |
| notifications.title | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py |  |
| notifications.message | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/routes/urgent.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/schemas/urgent_call.py, foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/escalation.py, foms/areas/notify/schemas/consult_link.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_payload.py |  |
| notifications.facts | foms/api/notifications/__init__.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/push_overlap.py |  | foms/areas/alerts/service/urgent.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/push_overlap.py |  |
| notifications.created_by_user_id | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py |  | foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py |  |
| notifications.created_by_name | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py, foms/services/notifications/haud_consult_alert.py |  | foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/consult_alert.py |  |
| notifications.is_read | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notices/push.py, foms/services/notifications/backfill.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/web/notification_open.py |  | foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/backfill.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/escalation.py, foms/areas/alerts/routes/open.py |  |
| notifications.read_at | foms/api/notifications/__init__.py, foms/services/notices/push.py, foms/services/notifications/backfill.py, foms/services/notifications/push_sender.py, foms/web/notification_open.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/notice_board/service/push.py, foms/areas/notify/service/backfill.py, foms/areas/notify/queries/push.py, foms/areas/alerts/routes/open.py |  |
| notifications.read_by_user_id | foms/api/notifications/__init__.py, foms/services/notifications/backfill.py, foms/web/notification_open.py |  | foms/areas/notify/service/backfill.py, foms/areas/alerts/routes/open.py |  |
| notifications.created_at | foms/api/notifications/__init__.py, foms/services/notifications/backfill.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/notify/service/backfill.py, foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py |  |
| notification_events.id | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notifications/backfill.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent_targets.py, foms/areas/alerts/service/urgent.py, foms/areas/alerts/queries/push.py, foms/areas/alerts/routes/push_guard.py, foms/areas/alerts/routes/push.py, foms/areas/notify/service/backfill.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py |  |
| notification_events.notification_id | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notifications/backfill.py, foms/services/notifications/badge_cache.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/routes/bell_write.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent.py, foms/areas/alerts/schemas/push_input.py, foms/areas/notify/service/backfill.py, foms/areas/notify/service/badge.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py |  |
| notification_events.user_state_id | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notifications/backfill.py, foms/services/notifications/badge_cache.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/service/urgent.py, foms/areas/notify/service/backfill.py, foms/areas/notify/service/badge.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/recipients.py |  |
| notification_events.actor_user_id | foms/api/notifications/__init__.py, foms/services/notifications/badge_cache.py, foms/services/notifications/escalation.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/service/urgent.py, foms/areas/notify/service/badge.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/recipients.py |  |
| notification_events.recipient_user_id | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notifications/backfill.py, foms/services/notifications/badge_cache.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/service/urgent.py, foms/areas/notify/service/backfill.py, foms/areas/notify/service/badge.py, foms/areas/notify/service/escalation.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/recipients.py |  |
| notification_events.event_type | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notifications/backfill.py, foms/services/notifications/badge_cache.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/service/urgent.py, foms/areas/notify/service/backfill.py, foms/areas/notify/service/badge.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/recipients.py |  |
| notification_events.created_at | foms/api/notifications/__init__.py, foms/services/notifications/backfill.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/notify/service/backfill.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py |  |
| notification_user_states.id | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notices/admin.py, foms/services/notices/service.py, foms/services/notifications/backfill.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py, foms/web/notification_open.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent_targets.py, foms/areas/alerts/service/urgent.py, foms/areas/alerts/queries/push.py, foms/areas/alerts/routes/push_guard.py, foms/areas/alerts/routes/push.py, foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py, foms/areas/notify/service/backfill.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py, foms/areas/alerts/routes/open.py |  |
| notification_user_states.notification_id | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notices/admin.py, foms/services/notices/service.py, foms/services/notifications/backfill.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py, foms/web/notification_open.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/routes/bell_write.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent.py, foms/areas/alerts/schemas/push_input.py, foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py, foms/areas/notify/service/backfill.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py, foms/areas/alerts/routes/open.py |  |
| notification_user_states.user_id | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notices/admin.py, foms/services/notices/service.py, foms/services/notifications/backfill.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py, foms/web/notification_open.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/routes/bell.py, foms/areas/alerts/routes/bell_write.py, foms/areas/alerts/routes/urgent.py, foms/areas/alerts/routes/send.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent_targets.py, foms/areas/alerts/service/urgent.py, foms/areas/alerts/queries/push.py, foms/areas/alerts/routes/push_guard.py, foms/areas/alerts/routes/push.py, foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py, foms/areas/notify/service/backfill.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py, foms/areas/alerts/routes/open.py |  |
| notification_user_states.recipient_source | foms/api/notifications/__init__.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/service/urgent.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py |  |
| notification_user_states.read_at | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notices/admin.py, foms/services/notices/service.py, foms/services/notifications/backfill.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py, foms/web/notification_open.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py, foms/areas/notify/service/backfill.py, foms/areas/notify/queries/push.py, foms/areas/notify/queries/recipients.py, foms/areas/alerts/routes/open.py |  |
| notification_user_states.archived_at | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notices/admin.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/notice_board/service/admin.py, foms/areas/notify/queries/push.py |  |
| notification_user_states.ack_at | foms/api/notifications/__init__.py, foms/services/notices/admin.py, foms/services/notices/service.py, foms/services/notifications/escalation.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py, foms/areas/notify/queries/escalation.py |  |
| notification_user_states.last_delivery_status | foms/api/notifications/__init__.py, foms/api/notifications/push.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py |  | foms/areas/notify/service/push_overlap.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py |  |
| notification_user_states.created_at | foms/api/notifications/__init__.py, foms/services/notices/admin.py, foms/services/notices/service.py, foms/services/notifications/backfill.py, foms/services/notifications/escalation.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_overlap.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py, foms/areas/notify/service/backfill.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/service/push_overlap.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py |  |
| orders.customer_name | foms/api/notifications/__init__.py, foms/services/notifications/push_sender.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alerts/service/urgent.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/alimtalk/service/failures.py |  |
| orders.phone | foms/api/notifications/__init__.py, foms/services/notifications/draft_send_reminder.py, foms/web/admin/alimtalk_failures.py, foms/web/notification_open.py |  | foms/areas/alerts/routes/bell.py, foms/areas/alerts/service/bell.py, foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/service/draft_reminder.py, foms/areas/alimtalk/service/failures.py, foms/areas/alerts/routes/open.py |  |
| orders.created_at | foms/api/notifications/__init__.py, foms/api/share_sms_fallback.py, foms/services/kakao_alimtalk.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/haud_consult_alert.py, foms/services/notifications/push_sender.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/alimtalk/service/history.py, foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/consult_alert.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| orders.partner_org_id | foms/api/notifications/__init__.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/service/urgent_targets.py, foms/areas/notify/queries/push.py |  |
| users.id | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/kakao_alimtalk.py, foms/services/notices/audience.py, foms/services/notifications/choice_catalog.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/muted_teams.py, foms/services/notifications/push_sender.py, foms/services/notifications/realtime_notifications.py, foms/services/notifications/recipients.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/alerts/service/urgent_targets.py, foms/areas/alerts/service/urgent.py, foms/areas/alimtalk/schemas/template.py, foms/areas/alimtalk/service/provider.py, foms/areas/alimtalk/service/history.py, foms/areas/alimtalk/service/send.py, foms/areas/alimtalk/service/channel.py, foms/areas/notice_board/queries/audience.py, foms/areas/notice_board/schemas/audience.py, foms/areas/notice_board/service/audience.py, foms/areas/notify/queries/choices.py, foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/queries/muted.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| users.username | foms/api/notifications/__init__.py, foms/services/notifications/push_sender.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alerts/service/urgent_targets.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_status.py, foms/areas/alimtalk/service/failures.py |  |
| users.name | foms/api/notifications/__init__.py, foms/services/notices/audience.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alerts/service/urgent_targets.py, foms/areas/alerts/service/urgent.py, foms/areas/notice_board/queries/audience.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_status.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py, foms/areas/alimtalk/service/failures.py |  |
| users.role | foms/api/notifications/__init__.py, foms/services/erp_actions/notify.py, foms/services/notifications/choice_catalog.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/routes/send.py, foms/areas/alerts/service/urgent_targets.py, foms/areas/notify/queries/choices.py, foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py |  |
| users.team | foms/api/notifications/__init__.py, foms/services/notifications/escalation.py, foms/services/notifications/muted_teams.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/service/urgent_targets.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/queries/muted.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_status.py, foms/areas/notify/queries/recipients.py |  |
| users.is_active | foms/api/notifications/__init__.py, foms/services/notices/audience.py, foms/services/notifications/choice_catalog.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/push_sender.py, foms/services/notifications/realtime_notifications.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/service/urgent_targets.py, foms/areas/notice_board/queries/audience.py, foms/areas/notice_board/schemas/audience.py, foms/areas/notify/queries/choices.py, foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/queries/push.py, foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py |  |
| users.partner_org_id | foms/api/notifications/__init__.py, foms/services/notices/audience.py, foms/services/notifications/push_sender.py, foms/services/notifications/recipients.py |  | foms/areas/alerts/service/urgent_targets.py, foms/areas/notice_board/queries/audience.py, foms/areas/notice_board/schemas/audience.py, foms/areas/notice_board/service/audience.py, foms/areas/notify/queries/push.py, foms/areas/notify/queries/recipients.py |  |
| users.created_at | foms/api/notifications/__init__.py, foms/services/kakao_alimtalk.py, foms/services/notifications/draft_send_reminder.py, foms/services/notifications/escalation.py, foms/services/notifications/push_sender.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alerts/queries/bell.py, foms/areas/alerts/service/bell.py, foms/areas/alimtalk/service/history.py, foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/service/draft_reminder.py, foms/areas/notify/service/escalation.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| notification_events.channel | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py |  |
| notification_push_subscriptions.id | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/queries/push.py, foms/areas/alerts/routes/push_guard.py, foms/areas/alerts/routes/push.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_payload.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py |  |
| notification_push_subscriptions.user_id | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/queries/push.py, foms/areas/alerts/routes/push_guard.py, foms/areas/alerts/routes/push.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_queue.py, foms/areas/notify/service/push_status.py |  |
| notification_push_subscriptions.endpoint | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/schemas/push_input.py, foms/areas/alerts/queries/push.py, foms/areas/notify/schemas/push_rules.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py, foms/areas/notify/service/push_status.py |  |
| notification_push_subscriptions.p256dh | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/schemas/push_input.py, foms/areas/notify/service/push_send.py |  |
| notification_push_subscriptions.auth | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/schemas/push_input.py, foms/areas/alerts/routes/push.py, foms/areas/notify/service/push_send.py |  |
| notification_push_subscriptions.platform | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/schemas/push_input.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_status.py |  |
| notification_push_subscriptions.browser | foms/api/notifications/push.py |  | foms/areas/alerts/schemas/push_input.py |  |
| notification_push_subscriptions.device_label | foms/api/notifications/push.py |  | foms/areas/alerts/schemas/push_input.py |  |
| notification_push_subscriptions.permission_state | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/schemas/push_input.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_status.py |  |
| notification_push_subscriptions.last_seen_at | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/schemas/push_input.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_status.py |  |
| notification_push_subscriptions.revoked_at | foms/api/notifications/push.py, foms/services/notifications/push_sender.py |  | foms/areas/alerts/schemas/push_input.py, foms/areas/alerts/queries/push.py, foms/areas/alerts/routes/push.py, foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py |  |
| notification_user_states.last_opened_at | foms/api/notifications/push.py |  | foms/areas/alerts/service/push_subscriptions.py |  |
| order_events.id | foms/api/share_sms_fallback.py, foms/services/kakao_alimtalk.py, foms/services/notifications/haud_consult_alert.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/schemas/template.py, foms/areas/alimtalk/service/provider.py, foms/areas/alimtalk/service/history.py, foms/areas/alimtalk/service/send.py, foms/areas/alimtalk/service/channel.py, foms/areas/notify/service/consult_alert.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| order_events.order_id | foms/api/share_sms_fallback.py, foms/services/kakao_alimtalk.py, foms/services/notifications/haud_consult_alert.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/schemas/template.py, foms/areas/alimtalk/service/history.py, foms/areas/alimtalk/service/send.py, foms/areas/alimtalk/service/channel.py, foms/areas/notify/service/consult_alert.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| order_events.event_type | foms/api/share_sms_fallback.py, foms/services/kakao_alimtalk.py, foms/services/notifications/haud_consult_alert.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/service/history.py, foms/areas/alimtalk/service/send.py, foms/areas/notify/service/consult_alert.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| order_events.payload | foms/api/share_sms_fallback.py, foms/services/kakao_alimtalk.py, foms/services/notifications/haud_consult_alert.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/service/history.py, foms/areas/alimtalk/service/send.py, foms/areas/notify/service/consult_alert.py, foms/areas/alimtalk/schemas/failures.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| order_events.created_at | foms/api/share_sms_fallback.py, foms/services/kakao_alimtalk.py, foms/services/notifications/haud_consult_alert.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/service/history.py, foms/areas/notify/service/consult_alert.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| domain_side_effect_outbox.id | foms/services/alimtalk_delivery_handler.py, foms/services/notifications/notification_push_delivery.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/service/outbox.py, foms/areas/notify/service/push_outbox.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| domain_side_effect_outbox.order_event_id | foms/services/alimtalk_delivery_handler.py |  | foms/areas/alimtalk/service/outbox.py |  |
| domain_side_effect_outbox.dedupe_key | foms/services/alimtalk_delivery_handler.py |  | foms/areas/alimtalk/service/outbox.py |  |
| erp_action_proposals.id | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.action | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.proposed_by | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.order_id | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.params | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.reason | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.evidence | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.level | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.status | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.dedupe_key | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.source_kind | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.source_ref | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| erp_action_proposals.result | foms/services/erp_actions/notice_retry.py |  | 남의 구역(주문 order_inbox) |  |
| orders.status | foms/services/erp_actions/notice_retry.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/schemas/failures.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| order_events.created_by_user_id | foms/services/kakao_alimtalk.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/service/history.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| notices.id | foms/services/notices/admin.py, foms/services/notices/audience.py, foms/services/notices/push.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/audience.py, foms/areas/notice_board/schemas/audience.py, foms/areas/notice_board/service/audience.py, foms/areas/notice_board/service/push.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.title | foms/services/notices/admin.py, foms/services/notices/push.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/push.py, foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.body | foms/services/notices/admin.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.created_by_user_id | foms/services/notices/admin.py, foms/services/notices/push.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/push.py |  |
| notices.created_by_name | foms/services/notices/admin.py, foms/services/notices/push.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/push.py, foms/areas/notice_board/service/notices.py |  |
| notices.audience_staff_all | foms/services/notices/admin.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.audience_partner_all | foms/services/notices/admin.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.display_mode | foms/services/notices/admin.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.pinned | foms/services/notices/admin.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.starts_at | foms/services/notices/admin.py, foms/services/notices/push.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/push.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.ends_at | foms/services/notices/admin.py, foms/services/notices/push.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/push.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.created_at | foms/services/notices/admin.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py |  |
| notices.updated_at | foms/services/notices/admin.py |  | foms/areas/notice_board/service/admin.py |  |
| notices.deleted_at | foms/services/notices/admin.py, foms/services/notices/push.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/push.py, foms/areas/notice_board/queries/notices.py |  |
| notices.images | foms/services/notices/admin.py, foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notice_acks.id | foms/services/notices/admin.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py |  |
| notice_acks.notice_id | foms/services/notices/admin.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py |  |
| notice_acks.user_id | foms/services/notices/admin.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py |  |
| notice_acks.read_at | foms/services/notices/admin.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py |  |
| notice_acks.ack_at | foms/services/notices/admin.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py |  |
| notice_acks.created_at | foms/services/notices/admin.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py |  |
| notice_acks.notification_id | foms/services/notices/admin.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/service/notices.py |  |
| notification_user_states.updated_at | foms/services/notices/admin.py, foms/services/notifications/backfill.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notify/service/backfill.py |  |
| partner_orgs.id | foms/services/notices/admin.py, foms/services/notices/audience.py, foms/services/notices/payload.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/audience.py, foms/areas/notice_board/schemas/audience.py, foms/areas/notice_board/service/audience.py, foms/areas/notice_board/service/payload.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py |  |
| partner_orgs.name | foms/services/notices/admin.py, foms/services/notices/audience.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/audience.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py |  |
| partner_orgs.created_at | foms/services/notices/admin.py, foms/services/notices/service.py |  | foms/areas/notice_board/service/admin.py, foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py |  |
| partner_orgs.updated_at | foms/services/notices/admin.py |  | foms/areas/notice_board/service/admin.py |  |
| security_logs.id | foms/services/notices/admin.py |  | foms/areas/notice_board/service/admin.py |  |
| security_logs.user_id | foms/services/notices/admin.py |  | foms/areas/notice_board/service/admin.py |  |
| security_logs.message | foms/services/notices/admin.py |  | foms/areas/notice_board/service/admin.py |  |
| security_logs.action | foms/services/notices/admin.py |  | foms/areas/notice_board/service/admin.py |  |
| security_logs.target_type | foms/services/notices/admin.py |  | foms/areas/notice_board/service/admin.py |  |
| security_logs.target_id | foms/services/notices/admin.py |  | foms/areas/notice_board/service/admin.py |  |
| security_logs.detail | foms/services/notices/admin.py |  | foms/areas/notice_board/service/admin.py |  |
| partner_orgs.is_active | foms/services/notices/audience.py, foms/services/notices/service.py |  | foms/areas/notice_board/queries/audience.py, foms/areas/notice_board/schemas/audience.py, foms/areas/notice_board/service/notices.py |  |
| notices.push_sent_at | foms/services/notices/push.py |  | foms/areas/notice_board/service/push.py |  |
| notices.audience_staff_teams | foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notices.audience_partner_org_ids | foms/services/notices/service.py, foms/web/admin/notices.py |  | foms/areas/notice_board/queries/notices.py, foms/areas/notice_board/service/notices.py, foms/areas/notice_board/routes/admin_pages.py |  |
| notification_events.metadata_json | foms/services/notifications/backfill.py, foms/services/notifications/badge_cache.py, foms/services/notifications/escalation.py, foms/services/notifications/push_sender.py |  | foms/areas/notify/service/backfill.py, foms/areas/notify/service/badge.py, foms/areas/notify/queries/escalation.py, foms/areas/notify/service/escalation.py, foms/areas/notify/service/push_send.py |  |
| users.notification_off | foms/services/notifications/choice_catalog.py |  | foms/areas/notify/schemas/choices.py, foms/areas/notify/queries/choices.py |  |
| orders.deleted_at | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/queries/draft_reminder.py |  |
| order_drafts.id | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/service/draft_reminder.py |  |
| order_drafts.user_id | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/service/draft_reminder.py |  |
| order_drafts.order_id | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/service/draft_reminder.py |  |
| order_drafts.draft_key | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/service/draft_reminder.py |  |
| order_drafts.step | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/service/draft_reminder.py |  |
| order_drafts.payload | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/service/draft_reminder.py |  |
| order_drafts.created_at | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/queries/draft_reminder.py, foms/areas/notify/service/draft_reminder.py |  |
| order_drafts.updated_at | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/service/draft_reminder.py |  |
| order_drafts.send_history | foms/services/notifications/draft_send_reminder.py |  | foms/areas/notify/service/draft_reminder.py |  |
| notification_user_states.resolved_at | foms/services/notifications/escalation.py |  | foms/areas/notify/queries/escalation.py |  |
| notification_user_states.escalated_at | foms/services/notifications/escalation.py |  | foms/areas/notify/service/escalation.py |  |
| orders.is_regional | foms/services/notifications/haud_consult_alert.py |  | foms/areas/notify/service/consult_alert.py |  |
| domain_side_effect_outbox.payload | foms/services/notifications/notification_push_delivery.py, foms/web/admin/alimtalk_failures.py |  | foms/areas/notify/service/push_outbox.py, foms/areas/alimtalk/schemas/failures.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| notification_events.endpoint_hash | foms/services/notifications/push_sender.py |  | foms/areas/notify/service/push_send.py |  |
| notification_push_subscriptions.created_at | foms/services/notifications/push_sender.py |  | foms/areas/notify/queries/push.py, foms/areas/notify/service/push_send.py |  |
| order_freelancer_links.id | foms/services/notifications/recipients.py |  | foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py |  |
| order_freelancer_links.order_id | foms/services/notifications/recipients.py |  | foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py |  |
| order_freelancer_links.user_id | foms/services/notifications/recipients.py |  | foms/areas/notify/queries/recipients.py, foms/areas/notify/service/recipients.py |  |
| order_freelancer_links.relation | foms/services/notifications/recipients.py |  | foms/areas/notify/queries/recipients.py |  |
| domain_side_effect_outbox.effect_type | foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/queries/failures.py |  |
| domain_side_effect_outbox.provider_idempotency_key | foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/queries/failures.py |  |
| domain_side_effect_outbox.status | foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/schemas/failures.py, foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
| domain_side_effect_outbox.created_at | foms/web/admin/alimtalk_failures.py |  | foms/areas/alimtalk/queries/failures.py, foms/areas/alimtalk/service/failures.py |  |
