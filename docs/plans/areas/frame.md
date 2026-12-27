# 기능 목록: 공용 틀 · 로그인

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (32)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET/POST /login | foms/web/auth/routes.py:439 | 저장 · 표 security_logs, users | foms/areas/account/routes/session.py (login) | 답 account, 누르기 account_login |
| POST /logout | foms/web/auth/routes.py:531 | 저장 · 표 security_logs, users | foms/areas/account/routes/session.py (logout) | 답 account, 누르기 account_login |
| POST /switch-user/<int:target_user_id> | foms/web/auth/routes.py:556 | 저장 · 표 security_logs, users | foms/areas/account/routes/session.py (switch_user) | 답 account |
| POST /switch-back | foms/web/auth/routes.py:609 | 저장 · 표 security_logs, users | foms/areas/account/routes/session.py (switch_back) | 답 account |
| GET/POST /register | foms/web/auth/routes.py:639 | 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_settings, users | foms/areas/account/routes/join.py (register) | 답 account, 누르기 account_requests |
| GET/POST /password-reset/request | foms/web/auth/routes.py:744 | 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, password_reset_requests, security_logs, system_settings, users | foms/areas/account/routes/join.py (password_reset_request) | 답 account, 누르기 account_requests |
| GET /admin/users | foms/web/auth/routes.py:940 | 저장 · 표 password_reset_requests, security_logs, users | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| GET/POST /admin/users/add | foms/web/auth/routes.py:1007 | 저장 · 표 security_logs, users | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| GET/POST /admin/users/edit/<int:user_id> | foms/web/auth/routes.py:1085 | 저장 · 표 production_part_marks, security_logs, users | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| POST /admin/users/delete/<int:user_id> | foms/web/auth/routes.py:1268 | 저장 · 표 security_logs, users | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| POST /admin/users/approve/<int:user_id> | foms/web/auth/routes.py:1344 | 저장 · 표 security_logs, users | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| POST /admin/users/reject/<int:user_id> | foms/web/auth/routes.py:1407 | 저장 · 표 notification_events, notification_user_states, security_logs, users | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| POST /admin/password-reset/<int:request_id>/handle | foms/web/auth/routes.py:1443 | 저장 · 표 password_reset_requests, security_logs, users | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| GET/POST /profile | foms/web/auth/routes.py:1492 | 저장 · 표 security_logs, system_settings, users | foms/areas/account/routes/profile.py (profile) | 답 account, 답 frame_pages |
| GET /admin/team-menus | foms/web/auth/team_menus.py:157 | 저장 · 표 security_logs, system_settings, users | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| POST /admin/team-menus/save | foms/web/auth/team_menus.py:170 | 저장 · 표 order_assignments, orders, security_logs, system_settings, users | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| GET /api/orders/<int:order_id>/events | foms/api/events.py:112 | 표 order_events, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| GET /api/orders/<int:order_id>/field-changes | foms/api/events.py:169 | 표 order_change_reasons, order_field_changes, orders, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| GET /api/orders/change-reason-stats | foms/api/events.py:301 | 저장 · 표 order_change_reasons, security_logs, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| GET /api/orders/change-reason-codes | foms/api/events.py:321 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| POST /api/orders/<int:order_id>/change-reason | foms/api/events.py:337 | 저장 · 표 order_change_reasons, order_field_changes, orders, security_logs, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| GET /api/orders/<int:order_id>/change-events | foms/api/events.py:407 | 표 order_events, orders, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| GET /api/me/change-events | foms/api/events.py:479 | 표 order_events, orders, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| POST /api/orders/<int:order_id>/change-events/<int:event_id>/compensate | foms/api/events.py:664 | 저장 · 표 order_events, orders, security_logs, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| POST /api/orders/<int:order_id>/field-changes/<int:change_id>/restore | foms/api/events.py:761 | 저장 · 표 order_events, order_field_changes, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| GET /api/foms/fragment/order/<int:order_id>/edit | foms/api/fragment.py:104 | 저장 · 표 external_order_links, order_assignments, order_attachments, order_events, order_freelancer_links, orders, production_runs, security_logs, system_settings, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| GET /api/foms/fragment/order/<int:order_id>/timeline | foms/api/fragment.py:132 | 표 order_events, orders, users | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| GET /healthz | foms/api/health.py:26 |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| GET /healthz/cpu | foms/api/health.py:50 |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| GET /api/foms/release | foms/api/health.py:72 |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| GET /favicon.ico | foms/platform/http.py:454 |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| GET /__build | foms/platform/http.py:459 |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |

## 뒤에서 도는 일 (40)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| worker_supervisor.main | tools/ops/worker_supervisor.py:467 | 닿는 파일 foms/services/sidefx_worker.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| release_interrupted_evals.main | tools/ops/release_interrupted_evals.py:69 | 닿는 파일 foms/services/datetime_kst.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| run_rq_worker.main | tools/ops/run_rq_worker.py:259 | 닿는 파일 foms/platform/sentry_setup.py, foms/services/datetime_kst.py, foms/services/loop_heartbeat.py, foms/services/sidefx_worker.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 db.py, foms/platform/base_url.py, foms/platform/sentry_setup.py, foms/services/datetime_kst.py, foms/services/db_url_resolver.py, foms/services/erp_display.py, foms/services/integrations/kma/seoul_daily_weather.py, foms/services/integrations/kma/weather_classify.py, foms/services/loop_heartbeat.py, foms/services/outbound_msg_guard.py, foms/services/railway_env.py, foms/services/record_only_effects.py, foms/services/sidefx_outbox.py, foms/services/sidefx_worker.py, foms/services/worker_watchdog.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| nightly.main | tools/cron/nightly.py:218 | 닿는 파일 foms/platform/sentry_setup.py, foms/services/datetime_kst.py, foms/services/loop_heartbeat.py, foms/services/sidefx_worker.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| cleanup_order_drafts.main | tools/cron/cleanup_order_drafts.py:195 | 닿는 파일 foms/services/datetime_kst.py, foms/services/db_url_resolver.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| purge_order_mutation_receipts.main | tools/ops/purge_order_mutation_receipts.py:222 | 닿는 파일 foms/services/db_url_resolver.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| purge_audit_logs.main | tools/ops/purge_audit_logs.py:429 | 닿는 파일 foms/services/db_url_resolver.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| drawing_agent_note.main | tools/cron/drawing_agent_note.py:74 | 닿는 파일 foms/services/datetime_kst.py, foms/services/db_url_resolver.py, foms/services/security/password_policy.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| purge_cs_edit_photos.main | tools/cron/purge_cs_edit_photos.py:74 | 닿는 파일 foms/services/datetime_kst.py, foms/services/db_url_resolver.py, foms/services/railway_env.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| expire_brain_proposals.main | tools/cron/expire_brain_proposals.py:70 | 닿는 파일 foms/services/datetime_kst.py, foms/services/db_url_resolver.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| purge_brain_questions.main | tools/cron/purge_brain_questions.py:57 | 닿는 파일 foms/services/datetime_kst.py, foms/services/db_url_resolver.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| brain_chat_gaps.main | tools/cron/brain_chat_gaps.py:56 | 닿는 파일 foms/services/datetime_kst.py, foms/services/db_url_resolver.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| brain_embed.main | tools/cron/brain_embed.py:54 | 닿는 파일 foms/services/datetime_kst.py, foms/services/db_url_resolver.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| erp_actions_expire.main | tools/cron/erp_actions_expire.py:71 | 닿는 파일 foms/persistence/graft/models.py, foms/services/datetime_kst.py, foms/services/db_url_resolver.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| ai_staff_sweep.main | tools/cron/ai_staff_sweep.py:78 | 닿는 파일 foms/persistence/graft/models.py, foms/services/datetime_kst.py, foms/services/db_url_resolver.py, foms/services/feature_flags.py, foms/services/graft_flags.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| installer_pay_distances.main | tools/cron/installer_pay_distances.py:79 | 닿는 파일 foms/services/datetime_kst.py, foms/services/db_url_resolver.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| backfill_erp_search_text.main | tools/ops/backfill_erp_search_text.py:138 | 닿는 파일 foms/services/db_url_resolver.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| auto_advance_production.main | tools/cron/auto_advance_production.py:157 | 닿는 파일 foms/services/datetime_kst.py, foms/services/db_url_resolver.py, foms/services/erp_display.py, foms/services/feature_flags.py, foms/services/sidefx_outbox.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| auto_complete_past_construction.main | tools/cron/auto_complete_past_construction.py:164 | 닿는 파일 foms/services/db_url_resolver.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| wait_for_schema.main | tools/ops/wait_for_schema.py:162 | 닿는 파일 foms/platform/sentry_setup.py, foms/services/db_url_resolver.py, foms/services/loop_heartbeat.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.create_thumbnail_for_attachment | foms/services/jobs/tasks.py:118 | 닿는 파일 foms/services/datetime_kst.py, foms/services/railway_env.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.create_list_thumb_for_key | foms/services/jobs/tasks.py:152 | 닿는 파일 foms/services/railway_env.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.create_part_thumb_for_key | foms/services/jobs/tasks.py:164 | 닿는 파일 foms/services/railway_env.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.convert_heic_attachment | foms/services/jobs/tasks.py:184 | 닿는 파일 foms/services/datetime_kst.py, foms/services/railway_env.py, foms/services/sidefx_outbox.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.geocode_order_address | foms/services/jobs/tasks.py:196 | 닿는 파일 foms/services/datetime_kst.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 db.py, foms/platform/base_url.py, foms/platform/sentry_setup.py, foms/services/datetime_kst.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/datetime_kst.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.run_naver_fulfillment_task | foms/services/jobs/tasks.py:411 | 닿는 파일 foms/services/datetime_kst.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.run_naver_refresh_task | foms/services/jobs/tasks.py:524 | 닿는 파일 db.py, foms/services/datetime_kst.py, foms/services/erp_display.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.run_naver_backfill_task | foms/services/jobs/tasks.py:566 | 닿는 파일 foms/services/datetime_kst.py, foms/services/erp_display.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.run_naver_order_sync_task | foms/services/jobs/tasks.py:607 | 닿는 파일 db.py, foms/services/datetime_kst.py, foms/services/erp_display.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.run_naver_settle_sync_task | foms/services/jobs/tasks.py:646 | 닿는 파일 foms/services/datetime_kst.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| tasks.run_brain_change_request_task | foms/services/jobs/tasks.py:696 | 닿는 파일 foms/services/datetime_kst.py, models.py | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| push_sender.send_push_for_notification | foms/services/notifications/push_sender.py:770 | 닿는 파일 foms/services/datetime_kst.py, models.py | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| push_sender.enqueue_push_for_notification | foms/services/notifications/push_sender.py:834 | 닿는 파일 db.py, foms/services/datetime_kst.py, models.py | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| push_sender.send_test_push | foms/services/notifications/push_sender.py:942 | 닿는 파일 db.py, foms/services/datetime_kst.py, models.py | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| push_sender.subscription_status_rows | foms/services/notifications/push_sender.py:1016 | 닿는 파일 foms/services/datetime_kst.py, models.py | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/persistence/graft/models.py, foms/services/datetime_kst.py, models.py, wdcalculator_models.py | 뺌: 상담 AI · AI 직원 것 | 옮기지 않아 옛 자리 그대로 |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/persistence/graft/models.py, foms/services/datetime_kst.py, models.py, wdcalculator_models.py | 뺌: 상담 AI · AI 직원 것 | 옮기지 않아 옛 자리 그대로 |

## 빌려 쓰는 곳 (3380)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/address.py → auth.login_required | foms/api/address.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/admin/cs_agent.py → db.get_db | foms/api/admin/cs_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/admin/cs_agent.py → datetime_kst.now_kst | foms/api/admin/cs_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/admin/cs_agent.py → datetime_kst.now_utc_naive | foms/api/admin/cs_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/admin/sales_freelancers.py → db.get_db | foms/api/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/admin/sales_freelancers.py → freelancer_designation.apply_designation_side_effects | foms/api/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/admin/sales_freelancers.py → freelancer_designation.disconnect_realtime | foms/api/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/admin/sales_freelancers.py → datetime_kst.get_today_kst | foms/api/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/admin/sales_freelancers.py → models.SecurityLog | foms/api/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/admin/sales_freelancers.py → models.User | foms/api/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ai_staff.py → db.get_db | foms/api/ai_staff.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ai_staff.py → datetime_kst.now_utc_naive | foms/api/ai_staff.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ai_staff.py → graft_flags.enabled | foms/api/ai_staff.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain.py → db.get_db | foms/api/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain.py → datetime_kst.get_today_kst | foms/api/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain.py → datetime_kst.now_utc_naive | foms/api/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain.py → graft_flags.enabled | foms/api/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain.py → models.SecurityLog | foms/api/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain_change_requests.py → db.get_db | foms/api/brain_change_requests.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain_chat.py → db.get_db | foms/api/brain_chat.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain_chat.py → datetime_kst.get_today_kst | foms/api/brain_chat.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain_chat.py → datetime_kst.now_utc_naive | foms/api/brain_chat.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain_chat.py → graft_flags.enabled | foms/api/brain_chat.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain_review.py → db.get_db | foms/api/brain_review.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain_review.py → datetime_kst.get_today_kst | foms/api/brain_review.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/brain_review.py → datetime_kst.now_utc_naive | foms/api/brain_review.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_functions.py → db.get_db | foms/api/channel/channel_functions.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_functions.py → datetime_kst.now_kst | foms/api/channel/channel_functions.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → db.get_db | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → sidefx_outbox.enqueue_side_effect | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → auth.log_access | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → auth.login_required | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → auth.role_required | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → models.ChannelDeliveryLog | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → models.Order | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → models.OrderAttachment | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → models.OrderEvent | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/dayoff.py → db.get_db | foms/api/construction/dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → db.get_db | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → datetime_kst.get_today_kst | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → datetime_kst.now_kst | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → datetime_kst.now_utc_naive | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → erp_display._ensure_dict | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → erp_permissions.erp_construction_edit_required | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → feature_flags.env_bool | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → feature_flags.is_item_construction_done_enabled | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → models.Order | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → models.OrderConstructionAttempt | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → models.OrderEvent | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → models.OrderMutationReceipt | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/item_done.py → models.User | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → db.get_db | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → datetime_kst.get_today_kst | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → datetime_kst.now_utc_naive | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → erp_display._ensure_dict | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → erp_permissions.erp_construction_edit_required | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → feature_flags.env_bool | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → auth.get_user_by_id | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → auth.log_access | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → auth.login_required | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → models.Order | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → models.OrderAttachment | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → models.OrderConstructionAttempt | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/orders.py → models.OrderEvent | foms/api/construction/orders.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/undo.py → db.get_db | foms/api/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/undo.py → datetime_kst.get_today_kst | foms/api/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/undo.py → erp_permissions.erp_construction_edit_required | foms/api/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/undo.py → models.Order | foms/api/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/visit_fail.py → models.Order | foms/api/construction/visit_fail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/visit_fail.py → models.OrderConstructionAttempt | foms/api/construction/visit_fail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/construction/visit_fail.py → models.OrderEvent | foms/api/construction/visit_fail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_close_no_visit_route.py → db.get_db | foms/api/cs/as_close_no_visit_route.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_close_no_visit_route.py → erp_permissions.erp_edit_required | foms/api/cs/as_close_no_visit_route.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_construction_push.py → models.Order | foms/api/cs/as_construction_push.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_fault_routes.py → db.get_db | foms/api/cs/as_fault_routes.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_fault_routes.py → datetime_kst.now_utc_naive | foms/api/cs/as_fault_routes.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_fault_routes.py → erp_permissions.can_edit_erp | foms/api/cs/as_fault_routes.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → db.get_db | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → datetime_kst.now_utc_naive | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → erp_display.get_today_kst | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_done.py → erp_permissions.erp_construction_edit_required | foms/api/cs/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → db.get_db | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → datetime_kst.now_utc_naive | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → erp_display.get_today_kst | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → erp_permissions.can_edit_erp | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_installer_verdict.py → models.OrderMutationReceipt | foms/api/cs/as_installer_verdict.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_map.py → db.get_db | foms/api/cs/as_map.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → db.get_db | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → db_lock_timeout.SAVE_FAILED_MESSAGE | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → db_lock_timeout.is_lock_wait_timeout | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → db_lock_timeout.lock_wait_timeout_payload | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → datetime_kst.now_utc_naive | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → erp_display.get_today_kst | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → erp_display.normalize_manager_name | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → erp_permissions.can_edit_erp | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → erp_permissions.erp_construction_edit_required | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → erp_permissions.erp_edit_required | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → erp_utils.ensure_path | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → auth.get_user_by_id | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → auth.log_access | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → auth.login_required | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → models.Order | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → db.get_db | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → erp_permissions.erp_edit_required | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → auth.get_user_by_id | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → auth.login_required | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/complete.py → models.Order | foms/api/cs/complete.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → db.get_db | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → erp_mine_filter.erp_mine_only_for_construction | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → datetime_kst.format_datetime_kst | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → datetime_kst.get_today_kst | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → erp_display._ensure_dict | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → erp_permissions.build_mine_sql_filter | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → erp_permissions.is_order_related_to_user | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → erp_permissions.mine_membership_clause | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → erp_policy.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → auth.get_user_by_id | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → auth.login_required | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → models.Order | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → models.OrderAttachment | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → models.OrderEvent | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → models.SecurityLog | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → models.User | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement.py → db.get_db | foms/api/cs/settlement.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement.py → datetime_kst.get_today_kst | foms/api/cs/settlement.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement.py → auth.login_required | foms/api/cs/settlement.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement_channel.py → db.get_db | foms/api/cs/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement_channel.py → datetime_kst.get_today_kst | foms/api/cs/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement_channel.py → datetime_kst.now_utc_naive | foms/api/cs/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement_channel.py → auth.log_access | foms/api/cs/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement_channel.py → auth.login_required | foms/api/cs/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement_channel.py → models.NaverSettleSyncRun | foms/api/cs/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/settlement_deductions.py → db.get_db | foms/api/cs/settlement_deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs_agent_edit_detail.py → db.get_db | foms/api/cs_agent_edit_detail.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs_agent_edit_detail.py → datetime_kst.now_kst | foms/api/cs_agent_edit_detail.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs_agent_fix_proposals.py → db.get_db | foms/api/cs_agent_fix_proposals.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs_agent_fix_proposals.py → datetime_kst.now_kst | foms/api/cs_agent_fix_proposals.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs_agent_pc.py → db.get_db | foms/api/cs_agent_pc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs_agent_send.py → db.get_db | foms/api/cs_agent_send.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs_agent_send.py → models.CsAgentTurn | foms/api/cs_agent_send.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs_agent_send.py → datetime_kst.now_kst | foms/api/cs_agent_send.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → db.get_db | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → datetime_kst.now_utc_naive | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → models.Order | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → models.SecurityLog | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing_files.py → db.get_db | foms/api/drawing/as_drawing_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing_files.py → models.Order | foms/api/drawing/as_drawing_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_search.py → db.get_db | foms/api/drawing/as_search.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → db.get_db | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → erp_display._ensure_dict | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → erp_permissions.can_edit_erp | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → erp_policy.can_modify_domain | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → auth.get_user_by_id | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → auth.log_access | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → auth.login_required | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → models.Order | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → models.OrderEvent | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → models.User | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → db.get_db | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → table_version_counter.mark_tables_dirty | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → datetime_kst.now_utc_naive | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → erp_permissions.erp_edit_required | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → erp_policy.can_modify_domain | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → erp_policy.can_transfer_drawing | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → erp_policy.get_assignee_ids | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → erp_policy.has_pending_unchecked_drawing_revision_requests | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → sidefx_outbox.enqueue_side_effect | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → auth.get_user_by_id | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → auth.log_access | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → auth.login_required | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → models.Notification | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → models.Order | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → models.OrderAttachment | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → models.OrderEvent | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → db.get_db | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → datetime_kst.now_utc_naive | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → erp_display._ensure_dict | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → models.Notification | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → models.OrderEvent | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix.py → models.User | foms/api/drawing/erp_orders_drawing_fix.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix_read.py → db.get_db | foms/api/drawing/erp_orders_drawing_fix_read.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix_read.py → erp_display._ensure_dict | foms/api/drawing/erp_orders_drawing_fix_read.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix_read.py → erp_policy.is_drawing_workbench_participant | foms/api/drawing/erp_orders_drawing_fix_read.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_fix_read.py → models.Order | foms/api/drawing/erp_orders_drawing_fix_read.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → db.get_db | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → datetime_kst.now_utc_naive | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → models.Order | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → models.OrderAttachment | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing_remove.py → models.OrderEvent | foms/api/drawing/erp_orders_drawing_remove.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → db.get_db | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → datetime_kst.now_utc_naive | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → models.Order | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_item_cancel.py → models.OrderEvent | foms/api/drawing/erp_orders_item_cancel.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → db.get_db | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → datetime_kst.format_datetime_kst | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → datetime_kst.now_utc_naive | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → erp_display._can_modify_sales_domain | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → erp_display._ensure_dict | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → erp_permissions.erp_edit_required | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → erp_policy.is_drawing_workbench_participant | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → auth.get_user_by_id | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → auth.log_access | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → auth.login_required | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → models.Notification | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_revision.py → models.SecurityLog | foms/api/drawing/erp_orders_revision.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → db.get_db | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → datetime_kst.now_utc_naive | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → models.Order | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → models.OrderEvent | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_sheet_factory.py → models.SecurityLog | foms/api/drawing/erp_orders_sheet_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/final_pen.py → db.get_db | foms/api/drawing/final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/final_pen.py → models.Order | foms/api/drawing/final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/request_drawer.py → db.get_db | foms/api/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → db.get_db | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → services.drawing_wizard_part_memory | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → datetime_kst.now_kst | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → datetime_kst.now_utc_naive | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → erp_display._erp_coerce_item_price_krw | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → erp_policy.is_drawing_workbench_participant | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → sidefx_outbox.enqueue_side_effect | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → auth.get_user_by_id | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → auth.log_access | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → auth.login_required | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → models.DrawingWizardPending | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → models.Order | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → models.OrderAttachment | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → models.OrderEvent | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → models.User | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing_agent.py → db.get_db | foms/api/drawing_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing_agent.py → services.drawing_agent_digest | foms/api/drawing_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing_agent.py → services.drawing_agent_notes | foms/api/drawing_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_action_runners.py → datetime_kst.get_today_kst | foms/api/erp_action_runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_action_runners.py → erp_display.clean_dict_like_name | foms/api/erp_action_runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_action_runners.py → models.Order | foms/api/erp_action_runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_actions.py → db.get_db | foms/api/erp_actions.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_actions.py → datetime_kst.format_datetime_kst | foms/api/erp_actions.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_actions.py → datetime_kst.now_utc_naive | foms/api/erp_actions.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → db.get_db | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → auth.get_user_by_id | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → auth.log_access | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → auth.login_required | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → models.Order | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → models.OrderEstimate | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_estimates.py → models.OrderEvent | foms/api/erp_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → db.get_db | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → datetime_kst.now_utc_naive | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → erp_display._normalize_for_search | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → erp_display.normalize_manager_name | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → erp_display.self_measurement_four_checks_done | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → erp_permissions.erp_edit_required | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → auth.log_access | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → auth.login_required | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → models.Order | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → models.OrderScheduleDate | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_map.py → models.User | foms/api/erp_map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → db.get_db | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → datetime_kst.format_datetime_kst | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → datetime_kst.get_today_kst | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → datetime_kst.now_kst | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → datetime_kst.now_utc_naive | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → feature_flags.wizard_new_order_enabled | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → sidefx_outbox.enqueue_side_effect | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → auth.log_access | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → auth.login_required | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → auth.role_required | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → models.Order | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → models.OrderDraft | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → models.OrderEvent | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → db.get_db | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → datetime_kst.now_utc_naive | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → feature_flags.wizard_new_order_enabled | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → auth.log_access | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → auth.login_required | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → auth.role_required | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → models.OrderDraft | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft_send.py → models.User | foms/api/erp_order_draft_send.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → db.get_db | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → auth.get_user_by_id | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → auth.log_access | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → auth.login_required | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → models.Order | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → db.get_db | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → db_lock_timeout.SAVE_FAILED_MESSAGE | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → db_lock_timeout.is_lock_wait_timeout | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → db_lock_timeout.lock_wait_timeout_payload | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → datetime_kst.now_kst | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → datetime_kst.now_utc_naive | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → erp_inline_patch.apply_field_patch | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → erp_inline_patch.is_critical_field | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → feature_flags.env_bool | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → auth.log_access | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → auth.login_required | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → auth.role_required | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → models.Order | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → models.OrderEvent | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → models.User | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/common.py → models.OrderAttachment | foms/api/files/common.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → db.get_db | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → db_lock_timeout.SAVE_FAILED_MESSAGE | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → db_lock_timeout.is_lock_wait_timeout | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → db_lock_timeout.lock_wait_timeout_payload | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → auth.get_user_by_id | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → auth.login_required | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → models.Order | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → models.OrderAttachment | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → db.get_db | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → db_lock_timeout.SAVE_FAILED_MESSAGE | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → db_lock_timeout.is_lock_wait_timeout | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → db_lock_timeout.lock_wait_timeout_payload | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → datetime_kst.now_utc_naive | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → sidefx_outbox.enqueue_side_effect | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → auth.get_user_by_id | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → auth.log_access | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → auth.login_required | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → models.DomainSideEffectOutbox | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → models.Order | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → models.OrderAttachment | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → models.OrderEvent | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/routes.py → db.get_db | foms/api/files/routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/routes.py → services.audit_writer | foms/api/files/routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/routes.py → auth.login_required | foms/api/files/routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/routes.py → models.Order | foms/api/files/routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/routes.py → models.OrderAttachment | foms/api/files/routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/routes.py → models.ProductionInspectPhoto | foms/api/files/routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/search.py → db.get_db | foms/api/files/search.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/search.py → datetime_kst.format_datetime_kst | foms/api/files/search.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/search.py → auth.login_required | foms/api/files/search.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/search.py → models.Order | foms/api/files/search.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/search.py → models.OrderAttachment | foms/api/files/search.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/foms_search.py → db.get_db | foms/api/foms_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/foms_search.py → auth.login_required | foms/api/foms_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/closing_api.py → db.get_db | foms/api/installer_pay/closing_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/closing_api.py → models.SecurityLog | foms/api/installer_pay/closing_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/entries_api.py → db.get_db | foms/api/installer_pay/entries_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/entries_api.py → models.SecurityLog | foms/api/installer_pay/entries_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/export_api.py → db.get_db | foms/api/installer_pay/export_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/export_api.py → datetime_kst.get_today_kst | foms/api/installer_pay/export_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/inquiries_api.py → db.get_db | foms/api/installer_pay/inquiries_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/inquiries_api.py → datetime_kst.get_today_kst | foms/api/installer_pay/inquiries_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/inquiries_api.py → models.InstallerPayInquiry | foms/api/installer_pay/inquiries_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/inquiries_api.py → models.SecurityLog | foms/api/installer_pay/inquiries_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/manual_api.py → db.get_db | foms/api/installer_pay/manual_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/manual_api.py → models.SecurityLog | foms/api/installer_pay/manual_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/read.py → db.get_db | foms/api/installer_pay/read.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/read.py → datetime_kst.get_today_kst | foms/api/installer_pay/read.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/settings_api.py → db.get_db | foms/api/installer_pay/settings_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/settings_api.py → models.InstallerPayDistance | foms/api/installer_pay/settings_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/settings_api.py → models.Order | foms/api/installer_pay/settings_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/settings_api.py → models.SecurityLog | foms/api/installer_pay/settings_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/ticks_api.py → db.get_db | foms/api/installer_pay/ticks_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/ticks_api.py → models.SecurityLog | foms/api/installer_pay/ticks_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/year_api.py → db.get_db | foms/api/installer_pay/year_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/year_api.py → datetime_kst.get_today_kst | foms/api/installer_pay/year_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/kakao/__init__.py → db.get_db | foms/api/kakao/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/kakao/__init__.py → auth.log_access | foms/api/kakao/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/kakao/__init__.py → auth.login_required | foms/api/kakao/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/kakao/__init__.py → auth.role_required | foms/api/kakao/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/kakao/__init__.py → models.Order | foms/api/kakao/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/__init__.py → erp_display.get_today_kst | foms/api/measurement/__init__.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/__init__.py → erp_display.self_measurement_four_checks_done | foms/api/measurement/__init__.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/__init__.py → erp_permissions.erp_edit_required | foms/api/measurement/__init__.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/map.py → db.get_db | foms/api/measurement/map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/map.py → datetime_kst.now_utc_naive | foms/api/measurement/map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/map.py → erp_display.self_measurement_four_checks_done | foms/api/measurement/map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/map.py → erp_permissions.is_order_related_to_user | foms/api/measurement/map.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → db.get_db | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → erp_mine_filter.erp_mine_only_from_request | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → erp_display.clean_dict_like_name | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → erp_permissions.is_order_related_to_user | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → auth.log_access | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → auth.login_required | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → auth.role_required | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → models.Order | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/measurement/routes.py → models.OrderEvent | foms/api/measurement/routes.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notices/__init__.py → db.get_db | foms/api/notices/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → db.get_db | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → freelancer_lists.is_list_freelancer | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → freelancer_scope.FREELANCER_URGENT_TARGET_MSG | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → freelancer_scope.FREELANCER_URGENT_TARGET_TEAMS | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → datetime_kst.format_datetime_kst | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → datetime_kst.get_today_kst | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → datetime_kst.now_utc_naive | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → datetime_kst.to_utc_naive | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → erp_display._ensure_dict | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → sidefx_outbox.enqueue_side_effect | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → auth.TEAMS | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → auth.log_access | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → auth.login_required | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → models.Notification | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → models.NotificationDeliveryStatus | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → models.NotificationEvent | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → models.NotificationEventType | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → models.NotificationRecipientSource | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → models.NotificationUserState | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → models.Order | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → models.User | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/push.py → db.get_db | foms/api/notifications/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/push.py → datetime_kst.now_utc_naive | foms/api/notifications/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/push.py → auth.login_required | foms/api/notifications/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/push.py → models.NotificationDeliveryStatus | foms/api/notifications/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/push.py → models.NotificationEvent | foms/api/notifications/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/push.py → models.NotificationEventType | foms/api/notifications/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/push.py → models.NotificationPushSubscription | foms/api/notifications/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/push.py → models.NotificationUserState | foms/api/notifications/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_drift.py → db.get_db | foms/api/ops_drift.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_drift.py → db.relax_statement_timeout | foms/api/ops_drift.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_worker_heartbeat.py → db.get_db | foms/api/ops_worker_heartbeat.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_worker_heartbeat.py → sidefx_worker.NIGHTLY_PHASE_RUNNING | foms/api/ops_worker_heartbeat.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_worker_heartbeat.py → sidefx_worker.NIGHTLY_RUNNING_LIMIT_SECONDS | foms/api/ops_worker_heartbeat.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_worker_heartbeat.py → sidefx_worker.ReadinessThresholds | foms/api/ops_worker_heartbeat.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_worker_heartbeat.py → sidefx_worker.WORKER_KINDS | foms/api/ops_worker_heartbeat.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_worker_heartbeat.py → sidefx_worker.WORKER_KIND_NIGHTLY_CRON | foms/api/ops_worker_heartbeat.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_worker_heartbeat.py → sidefx_worker.WORKER_KIND_SPECS | foms/api/ops_worker_heartbeat.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_worker_heartbeat.py → sidefx_worker.collect_readiness_observations | foms/api/ops_worker_heartbeat.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/ops_worker_heartbeat.py → sidefx_worker.evaluate_readiness | foms/api/ops_worker_heartbeat.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → erp_display.clean_dict_like_name | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → erp_display.get_today_kst | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → erp_permissions.can_edit_erp | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → erp_permissions.erp_edit_required | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → auth.login_required | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → auth.role_required | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/calendar.py → db.get_db | foms/api/orders/calendar.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/calendar.py → models.Order | foms/api/orders/calendar.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/calendar.py → models.OrderScheduleDate | foms/api/orders/calendar.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/call_log.py → db.get_db | foms/api/orders/call_log.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/call_log.py → auth.get_user_by_id | foms/api/orders/call_log.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/call_log.py → auth.log_access | foms/api/orders/call_log.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/call_log.py → models.Order | foms/api/orders/call_log.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/call_log.py → models.OrderEvent | foms/api/orders/call_log.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/call_log.py → models.User | foms/api/orders/call_log.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/copy.py → db.get_db | foms/api/orders/copy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/copy.py → auth.get_user_by_id | foms/api/orders/copy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/copy.py → auth.log_access | foms/api/orders/copy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → db.get_db | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → datetime_kst.now_utc_naive | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → erp_display._normalize_date_to_yyyymmdd | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → erp_permissions.can_edit_erp | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → auth.get_user_by_id | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → auth.log_access | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/field_update.py → models.Order | foms/api/orders/field_update.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → db.get_db | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → feature_flags.is_item_construction_done_enabled | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → models.Order | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → models.OrderEvent | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/item_construction_done.py → models.SecurityLog | foms/api/orders/item_construction_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → db.get_db | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → datetime_kst.now_kst | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → models.Order | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → models.OrderEvent | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/measurement_visit.py → models.SecurityLog | foms/api/orders/measurement_visit.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/mobile_delete.py → db.get_db | foms/api/orders/mobile_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/mobile_delete.py → models.Order | foms/api/orders/mobile_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/mobile_delete.py → models.SecurityLog | foms/api/orders/mobile_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/nearby.py → db.get_db | foms/api/orders/nearby.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/nearby.py → datetime_kst.now_utc_naive | foms/api/orders/nearby.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/open_for_customer.py → db.get_db | foms/api/orders/open_for_customer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/qr.py → db.get_db | foms/api/orders/qr.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/qr.py → models.Order | foms/api/orders/qr.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → db.get_db | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → auth.get_user_by_id | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → auth.log_access | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → models.Order | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/regional.py → models.OrderEvent | foms/api/orders/regional.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → db.get_db | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → auth.log_access | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → models.Order | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/stage_override.py → models.User | foms/api/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → db.get_db | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → datetime_kst.now_utc_naive | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → erp_display.get_today_kst | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → auth.get_user_by_id | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → auth.log_access | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → models.Order | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/status.py → models.OrderEvent | foms/api/orders/status.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → db.get_db | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → models.Order | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → models.OrderAttachment | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → models.PartnerOrg | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → models.SecurityLog | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → db.get_db | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → models.Notification | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → models.Order | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → models.OrderAttachment | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → models.SecurityLog | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/channel_push.py → db.get_db | foms/api/partner/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/channel_push.py → models.Order | foms/api/partner/channel_push.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/notices.py → db.get_db | foms/api/partner/notices.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/order_delete.py → db.get_db | foms/api/partner/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/statements.py → db.get_db | foms/api/partner/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/statements.py → models.SecurityLog | foms/api/partner/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/uploads.py → models.Order | foms/api/partner/uploads.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_option_fill_staff.py → db.get_db | foms/api/partner_option_fill_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_option_fill_staff.py → models.Order | foms/api/partner_option_fill_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_option_fill_staff.py → models.SecurityLog | foms/api/partner_option_fill_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_options_staff.py → db.get_db | foms/api/partner_options_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_options_staff.py → models.Order | foms/api/partner_options_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_payments_staff.py → db.get_db | foms/api/partner_payments_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_payments_staff.py → models.PartnerOrg | foms/api/partner_payments_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_payments_staff.py → models.PartnerStatement | foms/api/partner_payments_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_payments_staff.py → models.SecurityLog | foms/api/partner_payments_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_price_list.py → db.get_db | foms/api/partner_price_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_price_list.py → models.PartnerOrg | foms/api/partner_price_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_price_list.py → models.PartnerPriceList | foms/api/partner_price_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_price_list.py → models.SecurityLog | foms/api/partner_price_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_price_list.py → models.User | foms/api/partner_price_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_statements_staff.py → db.get_db | foms/api/partner_statements_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_statements_staff.py → models.Order | foms/api/partner_statements_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_statements_staff.py → models.PartnerOrg | foms/api/partner_statements_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_statements_staff.py → models.PartnerStatement | foms/api/partner_statements_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_statements_staff.py → models.SecurityLog | foms/api/partner_statements_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/__init__.py → foms | foms/api/production/__init__.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/alarms.py → db.get_db | foms/api/production/alarms.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/alarms.py → datetime_kst.now_utc_naive | foms/api/production/alarms.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/alarms.py → models.Notification | foms/api/production/alarms.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/alarms.py → models.NotificationUserState | foms/api/production/alarms.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/as_done.py → db.get_db | foms/api/production/as_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/as_done.py → models.Order | foms/api/production/as_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/date_done.py → db.get_db | foms/api/production/date_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/date_done.py → models.Order | foms/api/production/date_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/defects.py → db.get_db | foms/api/production/defects.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/defects.py → models.Order | foms/api/production/defects.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/defects.py → models.ProductionDefect | foms/api/production/defects.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_notes.py → db.get_db | foms/api/production/drawing_notes.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → db.get_db | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → datetime_kst.now_utc_naive | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → erp_display._ensure_dict | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → models.Notification | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → models.NotificationUserState | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → models.Order | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → models.OrderEvent | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/factory_done.py → db.get_db | foms/api/production/factory_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/factory_done.py → models.Order | foms/api/production/factory_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/inspect_photos.py → db.get_db | foms/api/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/inspect_photos.py → models.Order | foms/api/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/lang.py → db.get_db | foms/api/production/lang.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/lang.py → models.SecurityLog | foms/api/production/lang.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/materials.py → db.get_db | foms/api/production/materials.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → db.get_db | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → datetime_kst.now_utc_naive | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → erp_display._ensure_dict | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → erp_permissions.erp_edit_required | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → auth.get_user_by_id | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → auth.log_access | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → auth.login_required | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → models.Order | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → models.OrderEvent | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → models.OrderMutationReceipt | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → models.ProductionRun | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/orders.py → models.User | foms/api/production/orders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_history.py → db.get_db | foms/api/production/part_history.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_history.py → datetime_kst.parse_datetime_utc | foms/api/production/part_history.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_history.py → models.Order | foms/api/production/part_history.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_history.py → models.OrderEvent | foms/api/production/part_history.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_history.py → models.User | foms/api/production/part_history.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_marks.py → db.get_db | foms/api/production/part_marks.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_marks_read.py → db.get_db | foms/api/production/part_marks_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_marks_read.py → models.Order | foms/api/production/part_marks_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_marks_read.py → models.ProductionPartMark | foms/api/production/part_marks_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_sheet.py → db.get_db | foms/api/production/part_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_sheet.py → datetime_kst.get_today_kst | foms/api/production/part_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/part_sheet.py → models.Order | foms/api/production/part_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/pen_rec.py → datetime_kst.get_today_kst | foms/api/production/pen_rec.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → db.get_db | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → erp_permissions.can_edit_erp | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → erp_policy.STAGE_LABELS | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → erp_policy.STAGE_NAME_TO_CODE | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → erp_policy.check_quest_approvals_complete | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → erp_policy.create_quest_from_template | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → erp_policy.get_next_stage_for_completed_quest | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → erp_policy.get_quest_template_for_stage | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → erp_policy.get_stage | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → auth.log_access | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → auth.login_required | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → auth.role_required | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → models.Order | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → models.OrderEvent | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → models.User | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/regional_share.py → db.get_db | foms/api/regional_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/regional_share.py → erp_permissions._is_admin_user | foms/api/regional_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/regional_share.py → models.Order | foms/api/regional_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → db.get_db | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → erp_display._ensure_dict | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → erp_permissions.can_act_construction | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → erp_permissions.can_edit_shipment | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → models.Order | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/remake.py → models.OrderAttachment | foms/api/remake.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/sales_commission.py → db.get_db | foms/api/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/sales_commission.py → datetime_kst.get_today_kst | foms/api/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/sales_commission.py → models.Order | foms/api/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/sales_commission.py → models.SalesCommissionInput | foms/api/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/sales_commission.py → models.SecurityLog | foms/api/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → db.db_session | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → services.kakao_alimtalk | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → services.order_share | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → services.order_share_history | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → services.share_consult | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → freelancer_lists.is_list_freelancer | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → datetime_kst.format_datetime_kst | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → datetime_kst.get_today_kst | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → datetime_kst.now_utc_naive | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → sidefx_outbox.enqueue_side_effect | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → auth.log_access | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → auth.login_required | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → auth.role_required | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → models.Order | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → models.OrderAttachment | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → models.OrderEvent | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → models.OrderShareSnapshot | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → models.OrderShareToken | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → api.share | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → base_url.get_base_url | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → services.kakao_alimtalk | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → services.order_share | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → services.share_consult | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → datetime_kst.now_utc_naive | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → models.Order | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share_sms_fallback.py → models.OrderEvent | foms/api/share_sms_fallback.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/__init__.py → foms | foms/api/shipment/__init__.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → db.get_db | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → datetime_kst.now_utc_naive | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → auth.log_access | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → models.Order | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → models.OrderEvent | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/change_ack.py → models.OrderMutationReceipt | foms/api/shipment/change_ack.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/dayoff.py → db.get_db | foms/api/shipment/dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/orderer_logos.py → db.get_db | foms/api/shipment/orderer_logos.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → db.get_db | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → auth.get_request_user | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → auth.get_user_by_id | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → auth.log_access | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → models.Order | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/packing.py → models.OrderEvent | foms/api/shipment/packing.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → db.get_db | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → auth.get_user_by_id | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/partner_request.py → auth.log_access | foms/api/shipment/partner_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → db.get_db | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → ept_b7_profile.apply_ept_b7_render_headers | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → ept_b7_profile.phase | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → erp_permissions.shipment_edit_required | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → auth.get_user_by_id | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → auth.login_required | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → auth.role_required | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → models.InstallationWorker | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → models.Order | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → db.get_db | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → freelancer_lists.is_list_freelancer | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → erp_shell_http.wants_erp_shell_tab_body | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → datetime_kst.now_utc_naive | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → erp_permissions.can_edit_erp | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → erp_permissions.shipment_edit_required | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → auth.get_user_by_id | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → auth.log_access | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → auth.login_required | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → auth.role_required | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → models.Order | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → models.OrderEvent | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/settings.py → models.SystemSetting | foms/api/shipment/settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/ship_map.py → db.get_db | foms/api/shipment/ship_map.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/ship_map.py → datetime_kst.now_utc_naive | foms/api/shipment/ship_map.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/ship_map.py → models.Order | foms/api/shipment/ship_map.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/ship_map.py → models.OrderScheduleDate | foms/api/shipment/ship_map.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → db.get_db | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → erp_display._ensure_dict | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → erp_display._normalize_for_search | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → auth.log_access | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → auth.login_required | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → models.Order | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → wdcalculator_db.get_wdcalculator_db | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → wdcalculator_models.Estimate | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → wdcalculator_models.EstimateHistory | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → wdcalculator_models.EstimateOrderMatch | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/wdcalculator/blueprint.py → wdcalculator_models.WDCalculatorProductSettings | foms/api/wdcalculator/blueprint.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/queries.py → erp_permissions.build_mine_sql_filter | foms/areas/completion/queries.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/queries.py → erp_permissions.mine_membership_clause | foms/areas/completion/queries.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/queries.py → models.Order | foms/areas/completion/queries.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/queries.py → models.OrderAttachment | foms/areas/completion/queries.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/queries.py → models.User | foms/areas/completion/queries.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/api.py → auth.current_user | foms/areas/completion/routes/api.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/api.py → auth.login_required | foms/areas/completion/routes/api.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/api.py → clock.get_today_kst | foms/areas/completion/routes/api.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/api.py → db.get_db | foms/areas/completion/routes/api.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/api.py → erp_mine_filter.erp_mine_only_for_construction | foms/areas/completion/routes/api.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/api.py → models.User | foms/areas/completion/routes/api.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/page.py → auth.current_user | foms/areas/completion/routes/page.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/page.py → auth.login_required | foms/areas/completion/routes/page.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/page.py → ept_b7_profile.apply_ept_b7_render_headers | foms/areas/completion/routes/page.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/page.py → erp_mine_filter.erp_mine_only_for_construction | foms/areas/completion/routes/page.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/page.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/areas/completion/routes/page.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/page.py → erp_shell_http.wants_erp_shell_tab_body | foms/areas/completion/routes/page.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/page.py → models.User | foms/areas/completion/routes/page.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → clock.format_datetime_kst | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → erp_display._ensure_dict | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → erp_permissions.is_order_related_to_user | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → models.Order | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → models.OrderAttachment | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → clock.format_datetime_kst | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → freelancer_lists.is_list_freelancer | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → erp_display._ensure_dict | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → models.Order | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/feed.py → models.OrderConstructionAttempt | foms/areas/completion/service/feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → clock.format_datetime_kst | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → erp_permissions.is_order_related_to_user | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → models.Order | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → models.OrderAttachment | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → models.User | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/search.py → clock.get_today_kst | foms/areas/completion/service/search.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/search.py → erp_permissions.is_order_related_to_user | foms/areas/completion/service/search.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/search.py → models.Order | foms/areas/completion/service/search.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/search.py → models.User | foms/areas/completion/service/search.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/work_days.py → erp_display._ensure_dict | foms/areas/completion/service/work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/work_days.py → models.Order | foms/areas/completion/service/work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/work_days.py → models.OrderAttachment | foms/areas/completion/service/work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/work_days.py → models.OrderConstructionAttempt | foms/areas/completion/service/work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/days.py → models.Order | foms/areas/my_tasks/queries/days.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/days.py → models.OrderScheduleDate | foms/areas/my_tasks/queries/days.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/documents.py → models.Order | foms/areas/my_tasks/queries/documents.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/documents.py → models.OrderAssignment | foms/areas/my_tasks/queries/documents.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → erp_display.self_measurement_four_checks_done | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → erp_permissions.build_mine_sql_filter | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → erp_permissions.is_list_freelancer | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → erp_permissions.mine_membership_clause | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → models.Order | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → models.OrderAssignment | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/order.py → models.Order | foms/areas/my_tasks/queries/order.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/owners.py → models.Order | foms/areas/my_tasks/queries/owners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/owners.py → models.OrderAssignment | foms/areas/my_tasks/queries/owners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/owners.py → models.OrderFreelancerLink | foms/areas/my_tasks/queries/owners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/owners.py → models.User | foms/areas/my_tasks/queries/owners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/__init__.py → auth.current_user | foms/areas/my_tasks/routes/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/board.py → answers.done | foms/areas/my_tasks/routes/board.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/board.py → auth.current_user | foms/areas/my_tasks/routes/board.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/board.py → clock.now_kst | foms/areas/my_tasks/routes/board.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/board.py → db.get_db | foms/areas/my_tasks/routes/board.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/dialogs.py → answers.done | foms/areas/my_tasks/routes/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/dialogs.py → answers.refused | foms/areas/my_tasks/routes/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/dialogs.py → auth.current_user | foms/areas/my_tasks/routes/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/dialogs.py → db.get_db | foms/areas/my_tasks/routes/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/gate.py → answers.refused | foms/areas/my_tasks/routes/gate.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/gate.py → auth.current_user | foms/areas/my_tasks/routes/gate.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/routes/gate.py → auth.login_required | foms/areas/my_tasks/routes/gate.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/access.py → feature_flags.env_bool | foms/areas/my_tasks/service/access.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/ages.py → clock.format_datetime_kst | foms/areas/my_tasks/service/ages.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → datetime_kst.parse_datetime_utc | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/as_drawings.py → models.Order | foms/areas/my_tasks/service/as_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/confirms.py → datetime_kst.parse_datetime_utc | foms/areas/my_tasks/service/confirms.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/customer_sent.py → datetime_kst.md_hm | foms/areas/my_tasks/service/customer_sent.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/days.py → models.Order | foms/areas/my_tasks/service/days.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/days.py → models.OrderScheduleDate | foms/areas/my_tasks/service/days.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/dialogs.py → models.Order | foms/areas/my_tasks/service/dialogs.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/drawing_rounds.py → models.Order | foms/areas/my_tasks/service/drawing_rounds.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/gather.py → models.Order | foms/areas/my_tasks/service/gather.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/gather.py → models.OrderEvent | foms/areas/my_tasks/service/gather.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/gather.py → models.OrderScheduleDate | foms/areas/my_tasks/service/gather.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/gather.py → models.OrderShareToken | foms/areas/my_tasks/service/gather.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/schedule.py → feature_flags.is_item_construction_done_enabled | foms/areas/my_tasks/service/schedule.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/undated.py → datetime_kst.parse_datetime_utc | foms/areas/my_tasks/service/undated.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/undated.py → erp_permissions.can_edit_construction_schedule | foms/areas/my_tasks/service/undated.py | 주문 | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| foms/areas/my_tasks/service/unowned.py → freelancer_lists.is_list_freelancer | foms/areas/my_tasks/service/unowned.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/unowned.py → erp_permissions.ADMIN_EXTRA_MINE_MANAGER_NAME | foms/areas/my_tasks/service/unowned.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/waiting.py → datetime_kst.parse_datetime_utc | foms/areas/my_tasks/service/waiting.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/waiting.py → models.Order | foms/areas/my_tasks/service/waiting.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel.py → models.NaverSettleCase | foms/areas/settlement/queries/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel.py → models.NaverSettleCommission | foms/areas/settlement/queries/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel.py → models.NaverSettleDaily | foms/areas/settlement/queries/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel.py → models.NaverSettleSyncRun | foms/areas/settlement/queries/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel.py → models.NaverVatDaily | foms/areas/settlement/queries/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel.py → models.Order | foms/areas/settlement/queries/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel_export.py → models.NaverSettleCase | foms/areas/settlement/queries/channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel_export.py → models.NaverSettleCommission | foms/areas/settlement/queries/channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel_export.py → models.NaverSettleDaily | foms/areas/settlement/queries/channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel_export.py → models.NaverVatCase | foms/areas/settlement/queries/channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel_export.py → models.NaverVatDaily | foms/areas/settlement/queries/channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel_ledger.py → models.NaverSettleCase | foms/areas/settlement/queries/channel_ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel_ledger.py → models.NaverSettleCommission | foms/areas/settlement/queries/channel_ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel_ledger.py → models.NaverVatCase | foms/areas/settlement/queries/channel_ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/deductions.py → models.Order | foms/areas/settlement/queries/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/deductions.py → models.OrderEvent | foms/areas/settlement/queries/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/deductions.py → models.SecurityLog | foms/areas/settlement/queries/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/deductions.py → models.User | foms/areas/settlement/queries/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/orders.py → jsonb_projection.json_object_absent | foms/areas/settlement/queries/orders.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/orders.py → jsonb_projection.jsonb_key_order | foms/areas/settlement/queries/orders.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/orders.py → jsonb_projection.supports_sql_projection | foms/areas/settlement/queries/orders.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/orders.py → models.ExternalOrderLink | foms/areas/settlement/queries/orders.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/orders.py → models.Order | foms/areas/settlement/queries/orders.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/products.py → models.Order | foms/areas/settlement/queries/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/rows.py → models.Order | foms/areas/settlement/queries/rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/summary.py → models.Order | foms/areas/settlement/queries/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/sync.py → models.NaverSettleSyncRun | foms/areas/settlement/queries/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/access.py → answers.refused | foms/areas/settlement/routes/access.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/access.py → auth.is_accounting_or_admin | foms/areas/settlement/routes/access.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/channel.py → answers.done | foms/areas/settlement/routes/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/channel.py → answers.refused | foms/areas/settlement/routes/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/channel.py → auth.current_user | foms/areas/settlement/routes/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/channel.py → auth.log_access | foms/areas/settlement/routes/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/channel.py → auth.login_required | foms/areas/settlement/routes/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/channel.py → clock.get_today_kst | foms/areas/settlement/routes/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/channel.py → db.get_db | foms/areas/settlement/routes/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/ledger.py → auth.current_user | foms/areas/settlement/routes/ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/ledger.py → auth.is_accounting_or_admin | foms/areas/settlement/routes/ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/ledger.py → db.get_db | foms/areas/settlement/routes/ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/ledger.py → models.User | foms/areas/settlement/routes/ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/page.py → auth.current_user | foms/areas/settlement/routes/page.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/page.py → auth.is_accounting_or_admin | foms/areas/settlement/routes/page.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/page.py → auth.login_required | foms/areas/settlement/routes/page.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/page.py → company.current_company | foms/areas/settlement/routes/page.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/page.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/areas/settlement/routes/page.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/page.py → erp_shell_http.wants_erp_shell_tab_body | foms/areas/settlement/routes/page.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/products.py → answers.done | foms/areas/settlement/routes/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/products.py → answers.refused | foms/areas/settlement/routes/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/products.py → auth.current_user | foms/areas/settlement/routes/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/products.py → auth.login_required | foms/areas/settlement/routes/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/products.py → db.get_db | foms/areas/settlement/routes/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/summary.py → answers.done | foms/areas/settlement/routes/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/summary.py → answers.refused | foms/areas/settlement/routes/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/summary.py → auth.current_user | foms/areas/settlement/routes/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/summary.py → auth.is_accounting_or_admin | foms/areas/settlement/routes/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/summary.py → auth.login_required | foms/areas/settlement/routes/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/summary.py → clock.get_today_kst | foms/areas/settlement/routes/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/summary.py → db.get_db | foms/areas/settlement/routes/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/sync.py → answers.done | foms/areas/settlement/routes/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/sync.py → answers.refused | foms/areas/settlement/routes/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/sync.py → auth.current_user | foms/areas/settlement/routes/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/sync.py → auth.login_required | foms/areas/settlement/routes/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/sync.py → clock.get_today_kst | foms/areas/settlement/routes/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/routes/sync.py → db.get_db | foms/areas/settlement/routes/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → models.NaverSettleCase | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → models.NaverSettleCommission | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → models.NaverVatCase | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/dashboard.py → clock.get_today_kst | foms/areas/settlement/service/channel/dashboard.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/dashboard.py → models.NaverSettleDaily | foms/areas/settlement/service/channel/dashboard.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/ledger.py → models.NaverSettleCase | foms/areas/settlement/service/channel/ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/recon.py → models.NaverSettleCase | foms/areas/settlement/service/channel/recon.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/recon.py → models.NaverSettleDaily | foms/areas/settlement/service/channel/recon.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/recon.py → models.NaverSettleSyncRun | foms/areas/settlement/service/channel/recon.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/strip.py → clock.get_today_kst | foms/areas/settlement/service/channel/strip.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/strip.py → clock.now_utc_naive | foms/areas/settlement/service/channel/strip.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/strip.py → clock.to_utc_naive | foms/areas/settlement/service/channel/strip.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/strip.py → settings.read_setting | foms/areas/settlement/service/channel/strip.py | 정산 | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| foms/areas/settlement/service/channel/strip.py → models.NaverSettleDaily | foms/areas/settlement/service/channel/strip.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/deductions.py → clock.now_kst | foms/areas/settlement/service/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/deductions.py → clock.server_now | foms/areas/settlement/service/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/deductions.py → models.Order | foms/areas/settlement/service/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/deductions.py → models.User | foms/areas/settlement/service/deductions.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/forecast.py → company.current_company | foms/areas/settlement/service/forecast.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/order_money.py → core.money | foms/areas/settlement/service/order_money.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/order_money.py → company.current_company | foms/areas/settlement/service/order_money.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/product_rules.py → company.current_company | foms/areas/settlement/service/product_rules.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/products.py → clock.get_today_kst | foms/areas/settlement/service/products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/rows.py → clock.get_today_kst | foms/areas/settlement/service/rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/summary.py → clock.get_today_kst | foms/areas/settlement/service/summary.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/sync.py → auth.log_access | foms/areas/settlement/service/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/sync.py → clock.now_utc_naive | foms/areas/settlement/service/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/sync.py → jobs.NAVER_SETTLE_JOB_ID | foms/areas/settlement/service/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/sync.py → jobs.SETTLE_ENQUEUE_QUEUED | foms/areas/settlement/service/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/sync.py → jobs.enqueue_naver_settle_sync | foms/areas/settlement/service/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/core/order_doc.py → erp_display._ensure_dict | foms/core/order_doc.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/core/order_doc.py → erp_display._erp_coerce_item_price_krw | foms/core/order_doc.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/core/order_doc.py → erp_display.erp_deposit_amount_from_structured | foms/core/order_doc.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/core/order_doc.py → erp_display.erp_shipping_price_from_structured | foms/core/order_doc.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/core/order_doc.py → models.Order | foms/core/order_doc.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/persistence/brain/models.py → db.Base | foms/persistence/brain/models.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/ask_eval.py → datetime_kst.format_datetime_kst | foms/services/ai_staff/ask_eval.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/ask_eval.py → models.SystemSetting | foms/services/ai_staff/ask_eval.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals.py → datetime_kst.parse_datetime_utc | foms/services/ai_staff/evals.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals.py → models.CsAgentTurn | foms/services/ai_staff/evals.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals.py → models.SecurityLog | foms/services/ai_staff/evals.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals.py → models.SystemSetting | foms/services/ai_staff/evals.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_added.py → models.CsAgentTurn | foms/services/ai_staff/evals_added.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_cq.py → models.AiStaffEvalMark | foms/services/ai_staff/evals_cq.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_cq.py → datetime_kst.format_datetime_kst | foms/services/ai_staff/evals_cq.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_cq.py → models.SystemSetting | foms/services/ai_staff/evals_cq.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_grow.py → models.CsAgentTurn | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_grow.py → models.SystemSetting | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_marks.py → models.AiStaffEvalMark | foms/services/ai_staff/evals_marks.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_marks.py → models.MARK_ANSWERS | foms/services/ai_staff/evals_marks.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_marks.py → models.MARK_FAIL_KINDS | foms/services/ai_staff/evals_marks.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_marks.py → models.CsAgentTurn | foms/services/ai_staff/evals_marks.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_marks.py → models.SecurityLog | foms/services/ai_staff/evals_marks.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_restart.py → models.SystemSetting | foms/services/ai_staff/evals_restart.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_resume.py → models.AiStaffEvalMark | foms/services/ai_staff/evals_resume.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_run.py → db.db_session | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_settings.py → models.SystemSetting | foms/services/ai_staff/evals_settings.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_view.py → datetime_kst.format_datetime_kst | foms/services/ai_staff/evals_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_view.py → datetime_kst.get_today_kst | foms/services/ai_staff/evals_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/evals_view.py → datetime_kst.parse_datetime_utc | foms/services/ai_staff/evals_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/levels.py → models.SecurityLog | foms/services/ai_staff/levels.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/levels.py → models.SystemSetting | foms/services/ai_staff/levels.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/metrics.py → models.AiAgentRun | foms/services/ai_staff/metrics.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/metrics.py → models.ErpActionProposal | foms/services/ai_staff/metrics.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/metrics.py → models.CsAgentTurn | foms/services/ai_staff/metrics.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/registry.py → models.SystemSetting | foms/services/ai_staff/registry.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/runs.py → models.AiAgentRun | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/runs.py → models.ErpActionProposal | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/runs.py → datetime_kst.format_datetime_kst | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/runs.py → models.CsAgentTurn | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/runs.py → models.User | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → models.ErpActionProposal | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → services.kakao_alimtalk_construction | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → datetime_kst.get_today_kst | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → datetime_kst.now_utc_naive | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → graft_flags.enabled_global | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → models.Order | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → models.OrderScheduleDate | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/views.py → graft_flags.enabled | foms/services/ai_staff/views.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/alimtalk_delivery_handler.py → sidefx_outbox.payload_order_id | foms/services/alimtalk_delivery_handler.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/alimtalk_delivery_handler.py → models.DomainSideEffectOutbox | foms/services/alimtalk_delivery_handler.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/alimtalk_delivery_handler.py → models.Order | foms/services/alimtalk_delivery_handler.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → freelancer_lists.is_list_freelancer | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → ept_b7_profile.phase | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → ept_b7_profile.record_phase | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → datetime_kst.parse_iso_date | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → erp_display._ensure_dict | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → erp_display.apply_erp_display_fields_to_orders | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → erp_display.get_today_kst | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → feature_flags.env_bool_or_mobile_v2 | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → models.Order | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → models.OrderAttachment | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → models.OrderScheduleDate | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_helpers.py → models.Order | foms/services/as_dashboard_helpers.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/attachment_sort.py → models.OrderAttachment | foms/services/attachment_sort.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/attachment_visibility.py → models.OrderAttachment | foms/services/attachment_visibility.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_writer.py → db.DB_URL | foms/services/audit_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_writer.py → db.engine | foms/services/audit_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_writer.py → datetime_kst.now_utc_naive | foms/services/audit_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_writer.py → db_url_resolver.postgres_dbapi_connect | foms/services/audit_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_writer.py → db_url_resolver.postgresql_connect_kwargs_from_url | foms/services/audit_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_writer.py → db_url_resolver.sqlalchemy_url | foms/services/audit_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_writer.py → models.AccessLog | foms/services/audit_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/audit_writer.py → models.SecurityLog | foms/services/audit_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_orders.py → db.db_session | foms/services/auth/freelancer_orders.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_orders.py → models.Order | foms/services/auth/freelancer_orders.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_orders.py → models.OrderEvent | foms/services/auth/freelancer_orders.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/freelancer_orders.py → models.OrderFreelancerLink | foms/services/auth/freelancer_orders.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/partner_scope.py → db.get_db | foms/services/auth/partner_scope.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/partner_scope.py → models.PARTNER_ROLE | foms/services/auth/partner_scope.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/auth/partner_scope.py → models.PartnerOrg | foms/services/auth/partner_scope.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/backup_status.py → datetime_kst.now_utc_naive | foms/services/backup_status.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/backup_status.py → models.SystemSetting | foms/services/backup_status.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/action_runner.py → datetime_kst.now_utc_naive | foms/services/brain/action_runner.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/ai_gates.py → datetime_kst.get_today_kst | foms/services/brain/ai_gates.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/ai_gates.py → datetime_kst.now_kst | foms/services/brain/ai_gates.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/apply.py → datetime_kst.now_utc_naive | foms/services/brain/apply.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/apply.py → models.SecurityLog | foms/services/brain/apply.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/auto_lane.py → models.User | foms/services/brain/auto_lane.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/auto_recheck.py → models.SecurityLog | foms/services/brain/auto_recheck.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/auto_switch.py → models.SystemSetting | foms/services/brain/auto_switch.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/browse.py → models.User | foms/services/brain/browse.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/bundle_apply.py → datetime_kst.now_utc_naive | foms/services/brain/bundle_apply.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/bundle_apply.py → models.SecurityLog | foms/services/brain/bundle_apply.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/bundle_plan.py → datetime_kst.now_utc_naive | foms/services/brain/bundle_plan.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/bundle_plan.py → models.SecurityLog | foms/services/brain/bundle_plan.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/card.py → datetime_kst.format_datetime_kst | foms/services/brain/card.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/card.py → models.User | foms/services/brain/card.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/card_evidence.py → models.CsAgentTurn | foms/services/brain/card_evidence.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/card_pending.py → datetime_kst.format_datetime_kst | foms/services/brain/card_pending.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/case_backrefs.py → datetime_kst.format_datetime_kst | foms/services/brain/case_backrefs.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/case_backrefs.py → models.CsAgentLearnHeld | foms/services/brain/case_backrefs.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/case_backrefs.py → models.CsAgentTurn | foms/services/brain/case_backrefs.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/case_link.py → models.CsAgentTurn | foms/services/brain/case_link.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/case_link.py → models.SystemSetting | foms/services/brain/case_link.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/change_request.py → datetime_kst.now_utc_naive | foms/services/brain/change_request.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/change_request_apply.py → datetime_kst.now_utc_naive | foms/services/brain/change_request_apply.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/change_request_apply.py → models.Notification | foms/services/brain/change_request_apply.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/change_request_job.py → db.db_session | foms/services/brain/change_request_job.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/change_request_job.py → models.User | foms/services/brain/change_request_job.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/change_request_store.py → datetime_kst.now_utc_naive | foms/services/brain/change_request_store.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/change_request_store.py → graft_flags.enabled | foms/services/brain/change_request_store.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/change_request_store.py → models.SecurityLog | foms/services/brain/change_request_store.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_answer.py → datetime_kst.now_kst | foms/services/brain/chat_answer.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_answer.py → graft_flags.enabled | foms/services/brain/chat_answer.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_gaps.py → models.SystemSetting | foms/services/brain/chat_gaps.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_log.py → models.BrainUsageEvent | foms/services/brain/chat_log.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_settings.py → datetime_kst.now_utc_naive | foms/services/brain/chat_settings.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_settings.py → models.SecurityLog | foms/services/brain/chat_settings.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_settings.py → models.SystemSetting | foms/services/brain/chat_settings.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_team_ask.py → models.Notification | foms/services/brain/chat_team_ask.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/chat_team_ask.py → models.User | foms/services/brain/chat_team_ask.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/conflicts.py → datetime_kst.get_today_kst | foms/services/brain/conflicts.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/decide.py → datetime_kst.now_utc_naive | foms/services/brain/decide.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/decide.py → models.SecurityLog | foms/services/brain/decide.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/doc_import.py → datetime_kst.now_utc_naive | foms/services/brain/doc_import.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/doc_sync.py → datetime_kst.now_utc_naive | foms/services/brain/doc_sync.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/embed_sources.py → models.CsAgentTurn | foms/services/brain/embed_sources.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/eval_set.py → models.SystemSetting | foms/services/brain/eval_set.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/external.py → models.SystemSetting | foms/services/brain/external.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/group_decide.py → datetime_kst.now_utc_naive | foms/services/brain/group_decide.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/group_undo.py → datetime_kst.now_utc_naive | foms/services/brain/group_undo.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/group_undo.py → models.SecurityLog | foms/services/brain/group_undo.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/inbox.py → datetime_kst.format_datetime_kst | foms/services/brain/inbox.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/interfaces.py → datetime_kst.now_utc_naive | foms/services/brain/interfaces.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/learned.py → datetime_kst.format_datetime_kst | foms/services/brain/learned.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/learned.py → models.SecurityLog | foms/services/brain/learned.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/link_life_act.py → datetime_kst.now_utc_naive | foms/services/brain/link_life_act.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/link_pick.py → datetime_kst.now_utc_naive | foms/services/brain/link_pick.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/link_pick.py → models.SecurityLog | foms/services/brain/link_pick.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/link_recheck.py → models.SecurityLog | foms/services/brain/link_recheck.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/merge_apply.py → datetime_kst.now_utc_naive | foms/services/brain/merge_apply.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/merge_apply.py → models.SecurityLog | foms/services/brain/merge_apply.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/merge_plan.py → datetime_kst.now_utc_naive | foms/services/brain/merge_plan.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/metrics.py → models.SecurityLog | foms/services/brain/metrics.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/metrics.py → models.User | foms/services/brain/metrics.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/orphan_candidates.py → datetime_kst.now_utc_naive | foms/services/brain/orphan_candidates.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/photo_cards.py → datetime_kst.now_utc_naive | foms/services/brain/photo_cards.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/plan_proposals.py → datetime_kst.now_utc_naive | foms/services/brain/plan_proposals.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/plan_proposals.py → models.SecurityLog | foms/services/brain/plan_proposals.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/proposals.py → datetime_kst.now_utc_naive | foms/services/brain/proposals.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/question_answer.py → datetime_kst.now_utc_naive | foms/services/brain/question_answer.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/read.py → datetime_kst.get_today_kst | foms/services/brain/read.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/recheck.py → datetime_kst.now_utc_naive | foms/services/brain/recheck.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/rollback.py → datetime_kst.now_utc_naive | foms/services/brain/rollback.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/rollback.py → models.SecurityLog | foms/services/brain/rollback.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/unsure.py → datetime_kst.now_utc_naive | foms/services/brain/unsure.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/unsure.py → models.SecurityLog | foms/services/brain/unsure.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_events.py → models.BrainUsageEvent | foms/services/brain/usage_events.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_events.py → datetime_kst.now_utc_naive | foms/services/brain/usage_events.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_view.py → models.BrainUsageEvent | foms/services/brain/usage_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_view.py → models.ErpActionProposal | foms/services/brain/usage_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_view.py → models.CsAgentTurn | foms/services/brain/usage_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/usage_view.py → models.Order | foms/services/brain/usage_view.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_push_cycle.py → datetime_kst.parse_iso_as_utc | foms/services/channel_as_push_cycle.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_client.py → base_url.get_base_url | foms/services/channel_client.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_client.py → services.channel_token_cache | foms/services/channel_client.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_delivery.py → models.ChannelDeliveryLog | foms/services/channel_delivery.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_delivery.py → models.ChannelInboundEventLog | foms/services/channel_delivery.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_identity.py → db.db_session | foms/services/channel_identity.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_identity.py → models.ChannelManagerLink | foms/services/channel_identity.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_identity.py → models.User | foms/services/channel_identity.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_inbound.py → db.db_session | foms/services/channel_inbound.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_inbound.py → db.get_db | foms/services/channel_inbound.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_inbound.py → models.ChannelInboundEventLog | foms/services/channel_inbound.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_inbound.py → models.Order | foms/services/channel_inbound.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_manager_room.py → models.User | foms/services/channel_manager_room.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_measure_message.py → erp_display.erp_deposit_amount_from_structured | foms/services/channel_measure_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_measure_message.py → erp_display.erp_shipping_price_from_structured | foms/services/channel_measure_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_memo.py → services.channel_client | foms/services/channel_memo.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_policy.py → base_url.get_base_url | foms/services/channel_policy.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_quick_actions.py → db.get_db | foms/services/channel_quick_actions.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_quick_actions.py → models.Order | foms/services/channel_quick_actions.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_security.py → db.db_session | foms/services/channel_security.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_security.py → datetime_kst.now_utc_naive | foms/services/channel_security.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_security.py → crypto.lp | foms/services/channel_security.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_security.py → signing_keys.resolve_legacy_secret | foms/services/channel_security.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_security.py → signing_keys.resolve_secret_key_list | foms/services/channel_security.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_security.py → models.ChannelWebhookConflict | foms/services/channel_security.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_security.py → models.ChannelWebhookIntent | foms/services/channel_security.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_security.py → models.ChannelWebhookJob | foms/services/channel_security.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_security.py → models.ChannelWebhookReceipt | foms/services/channel_security.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_send.py → services.channel_client | foms/services/channel_send.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_token_cache.py → sentry_setup.resolve_environment | foms/services/channel_token_cache.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/business_calendar.py → datetime_kst.get_today_kst | foms/services/common/business_calendar.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/dashboard_cache.py → datetime_kst.get_today_kst | foms/services/common/dashboard_cache.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/partner_order_filter.py → db.get_db | foms/services/common/partner_order_filter.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/partner_order_filter.py → models.Order | foms/services/common/partner_order_filter.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/partner_order_filter.py → models.PartnerOrg | foms/services/common/partner_order_filter.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → erp_permissions.can_edit_erp | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → erp_permissions.can_edit_erp_construction | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_board.py → models.Order | foms/services/construction/as_board.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → datetime_kst.format_datetime_kst | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_tab_access.py → db.get_db | foms/services/construction/as_tab_access.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_tab_access.py → models.Order | foms/services/construction/as_tab_access.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → datetime_kst.format_datetime_kst | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → models.OrderAttachment | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → models.User | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_drawings.py → models.OrderAttachment | foms/services/construction/as_visit_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/done_photos.py → models.OrderAttachment | foms/services/construction/done_photos.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/done_photos.py → models.OrderConstructionAttempt | foms/services/construction/done_photos.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/drawing_glance.py → datetime_kst.format_datetime_kst | foms/services/construction/drawing_glance.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/drawing_glance.py → datetime_kst.get_today_kst | foms/services/construction/drawing_glance.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/pc_list_wait.py → models.Order | foms/services/construction/pc_list_wait.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/pc_list_wait.py → models.OrderScheduleDate | foms/services/construction/pc_list_wait.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → datetime_kst.get_today_kst | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → models.Order | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/phone_home.py → models.OrderScheduleDate | foms/services/construction/phone_home.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → datetime_kst.get_today_kst | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → erp_permissions._current_dialect_name | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → erp_permissions._json_string_token_condition | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → erp_permissions.build_mine_sql_filter | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → erp_permissions.mine_membership_clause | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → erp_template_filters.strip_product_w_filter | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → models.Order | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first.py → models.OrderScheduleDate | foms/services/construction/tablet_first.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first_cells.py → datetime_kst.format_datetime_kst | foms/services/construction/tablet_first_cells.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_view.py → datetime_kst.get_today_kst | foms/services/construction/tablet_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_view.py → models.OrderScheduleDate | foms/services/construction/tablet_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → datetime_kst.now_kst | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → datetime_kst.now_utc_naive | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → erp_permissions.can_edit_erp | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → models.Order | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → models.OrderConstructionAttempt | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo.py → models.OrderEvent | foms/services/construction/undo.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo_screen.py → datetime_kst.to_utc_naive | foms/services/construction/undo_screen.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo_screen.py → models.Order | foms/services/construction/undo_screen.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/undo_screen.py → models.OrderEvent | foms/services/construction/undo_screen.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → erp_display._ensure_dict | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → erp_display._erp_alerts | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → erp_display._erp_has_media | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → erp_display.self_measurement_four_checks_done | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → models.OrderAttachment | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_filters.py → erp_mine_filter.erp_mine_only_for_construction | foms/services/construction_dashboard_filters.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_read_model.py → erp_display._ensure_dict | foms/services/construction_read_model.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_read_model.py → erp_display._erp_alerts | foms/services/construction_read_model.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_read_model.py → erp_display.self_measurement_four_checks_done | foms/services/construction_read_model.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_read_model.py → models.Order | foms/services/construction_read_model.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/crew/assignments.py → datetime_kst.now_utc_naive | foms/services/crew/assignments.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/crew/assignments.py → models.InstallationWorker | foms/services/crew/assignments.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/crew/assignments.py → models.Order | foms/services/crew/assignments.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/crew/assignments.py → models.OrderInstallationAssignment | foms/services/crew/assignments.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/crew/workers.py → datetime_kst.now_utc_naive | foms/services/crew/workers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/crew/workers.py → models.InstallationWorker | foms/services/crew/workers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/crew/workers.py → models.OrderInstallationAssignment | foms/services/crew/workers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/crew/workers.py → models.User | foms/services/crew/workers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → datetime_kst.format_datetime_kst | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → erp_display._ensure_dict | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → erp_permissions.is_order_related_to_user | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → models.Order | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → models.OrderAttachment | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_chosung_scan.py → models.Order | foms/services/cs/completion_chosung_scan.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → freelancer_lists.is_list_freelancer | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → datetime_kst.format_datetime_kst | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → erp_display._ensure_dict | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → models.Order | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_feed.py → models.OrderConstructionAttempt | foms/services/cs/completion_feed.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → erp_display._ensure_dict | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → models.Order | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → models.OrderAttachment | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → models.OrderConstructionAttempt | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/brain.py → db.db_session | foms/services/cs_agent/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/brain.py → models.SystemSetting | foms/services/cs_agent/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/brain_spend.py → datetime_kst.now_kst | foms/services/cs_agent/brain_spend.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/brain_spend.py → sidefx_worker.WORKER_KIND_CS_LOOP | foms/services/cs_agent/brain_spend.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/brain_spend.py → models.SideEffectWorkerHeartbeat | foms/services/cs_agent/brain_spend.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/brain_spend.py → models.SystemSetting | foms/services/cs_agent/brain_spend.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/case_material.py → models.CsAgentTurn | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/case_material.py → models.CsAgentTurnPhoto | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/case_meaning.py → models.CsAgentTurn | foms/services/cs_agent/case_meaning.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/case_memory.py → models.CsAgentChat | foms/services/cs_agent/case_memory.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/case_memory.py → models.CsAgentMessage | foms/services/cs_agent/case_memory.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/case_memory.py → models.CsAgentTurn | foms/services/cs_agent/case_memory.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/drafting.py → models.CsAgentChat | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/drafting.py → models.CsAgentTurn | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/drafting.py → datetime_kst.get_today_kst | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/drafting.py → datetime_kst.now_utc_naive | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/drafting_pass.py → models.CsAgentTurn | foms/services/cs_agent/drafting_pass.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/drafting_pass.py → datetime_kst.get_today_kst | foms/services/cs_agent/drafting_pass.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/edit_detail.py → models.CsAgentTurn | foms/services/cs_agent/edit_detail.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/edit_detail.py → models.CsAgentTurnPhoto | foms/services/cs_agent/edit_detail.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/edit_detail.py → models.SecurityLog | foms/services/cs_agent/edit_detail.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/graft_step.py → datetime_kst.get_today_kst | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/graft_step.py → models.Order | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning.py → models.CsAgentTurn | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning.py → models.SecurityLog | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning.py → models.SystemSetting | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning.py → models.User | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_cache.py → models.SystemSetting | foms/services/cs_agent/handoff_learning_cache.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_day.py → models.SystemSetting | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_gates.py → models.CsAgentTurn | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_gates.py → models.SecurityLog | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_held.py → models.CsAgentLearnHeld | foms/services/cs_agent/handoff_learning_held.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_link.py → models.SystemSetting | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_orphans.py → models.SystemSetting | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_photos.py → models.CsAgentImageRead | foms/services/cs_agent/handoff_learning_photos.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_resort.py → models.CsAgentTurn | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_learning_resort.py → models.SystemSetting | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/handoff_send.py → models.CsAgentTurn | foms/services/cs_agent/handoff_send.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/heldout.py → models.CsAgentTurn | foms/services/cs_agent/heldout.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/image_preread.py → datetime_kst.now_kst | foms/services/cs_agent/image_preread.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/image_preread.py → models.CsAgentChat | foms/services/cs_agent/image_preread.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/image_preread.py → models.CsAgentImageRead | foms/services/cs_agent/image_preread.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/image_preread.py → models.CsAgentMessage | foms/services/cs_agent/image_preread.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/image_store.py → models.CsAgentImageRead | foms/services/cs_agent/image_store.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/image_summaries.py → models.CsAgentImageRead | foms/services/cs_agent/image_summaries.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/knowledge.py → datetime_kst.now_utc_naive | foms/services/cs_agent/knowledge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/knowledge.py → models.SecurityLog | foms/services/cs_agent/knowledge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/knowledge.py → models.SystemSetting | foms/services/cs_agent/knowledge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/knowledge.py → models.SystemSettingReceipt | foms/services/cs_agent/knowledge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/knowledge_doc.py → datetime_kst.get_today_kst | foms/services/cs_agent/knowledge_doc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/latest_models.py → datetime_kst.now_utc_naive | foms/services/cs_agent/latest_models.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/latest_models.py → models.SecurityLog | foms/services/cs_agent/latest_models.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/latest_models.py → models.SystemSetting | foms/services/cs_agent/latest_models.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/loop.py → table_version_counter.mark_tables_dirty | foms/services/cs_agent/loop.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/loop.py → datetime_kst.now_kst | foms/services/cs_agent/loop.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/loop.py → models.CsAgentChat | foms/services/cs_agent/loop.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/loop.py → models.SystemSetting | foms/services/cs_agent/loop.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/memo.py → sentry_setup.resolve_environment | foms/services/cs_agent/memo.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/memo.py → services.channel_memo | foms/services/cs_agent/memo.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/metrics.py → models.CsAgentMessage | foms/services/cs_agent/metrics.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/metrics.py → models.CsAgentTurn | foms/services/cs_agent/metrics.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/missing_products.py → models.CsAgentTurn | foms/services/cs_agent/missing_products.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/order_block.py → datetime_kst.coerce_date | foms/services/cs_agent/order_block.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/order_find.py → models.Order | foms/services/cs_agent/order_find.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/order_step.py → models.SystemSetting | foms/services/cs_agent/order_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/panel.py → sidefx_worker.WORKER_KIND_CS_LOOP | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/panel.py → sidefx_worker.WORKER_KIND_SPECS | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/panel.py → models.CsAgentTurn | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/panel.py → models.Notification | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/panel.py → models.SecurityLog | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/panel.py → models.SideEffectWorkerHeartbeat | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/panel.py → models.SystemSetting | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/panel.py → models.SystemSettingReceipt | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/panel.py → models.User | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/photo_desc.py → models.CsAgentTurn | foms/services/cs_agent/photo_desc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/photo_desc.py → models.CsAgentTurnPhoto | foms/services/cs_agent/photo_desc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/photo_learning.py → models.CsAgentTurn | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/photo_learning.py → models.SystemSetting | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/photo_purge.py → models.CsAgentTurnPhoto | foms/services/cs_agent/photo_purge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/photo_rule_node.py → datetime_kst.now_utc_naive | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/photo_step.py → models.CsAgentImageRead | foms/services/cs_agent/photo_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/photo_step.py → models.CsAgentTurn | foms/services/cs_agent/photo_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_check.py → models.SecurityLog | foms/services/cs_agent/quote_check.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_check.py → models.SystemSetting | foms/services/cs_agent/quote_check.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_check.py → models.User | foms/services/cs_agent/quote_check.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/realtime.py → models.CsAgentChat | foms/services/cs_agent/realtime.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/realtime.py → models.CsAgentMessage | foms/services/cs_agent/realtime.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/realtime.py → models.CsAgentTurn | foms/services/cs_agent/realtime.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/realtime.py → datetime_kst.now_kst | foms/services/cs_agent/realtime.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/report.py → sidefx_worker.WORKER_KIND_CS_LOOP | foms/services/cs_agent/report.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/report.py → models.ChannelWebhookJob | foms/services/cs_agent/report.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/report.py → models.Notification | foms/services/cs_agent/report.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/report.py → models.SideEffectWorkerHeartbeat | foms/services/cs_agent/report.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/report.py → models.SystemSetting | foms/services/cs_agent/report.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/rewrite.py → models.CsAgentTurn | foms/services/cs_agent/rewrite.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/rule_settings.py → models.SystemSetting | foms/services/cs_agent/rule_settings.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send.py → services.channel_send | foms/services/cs_agent/send.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_flow.py → models.CsAgentTurn | foms/services/cs_agent/send_flow.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_flow.py → datetime_kst.get_today_kst | foms/services/cs_agent/send_flow.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_flow.py → models.SecurityLog | foms/services/cs_agent/send_flow.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_record.py → models.CsAgentChat | foms/services/cs_agent/send_record.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_record.py → models.CsAgentMessage | foms/services/cs_agent/send_record.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_record.py → models.CsAgentTurn | foms/services/cs_agent/send_record.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_view.py → models.ErpActionProposal | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_view.py → models.CsAgentTurn | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_view.py → datetime_kst.now_utc_naive | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/send_view.py → models.Order | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/settings.py → datetime_kst.now_utc_naive | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/settings.py → models.SecurityLog | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/settings.py → models.SystemSetting | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/settings.py → models.SystemSettingReceipt | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/staff_alert.py → models.Notification | foms/services/cs_agent/staff_alert.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/staff_alert.py → models.NotificationPushSubscription | foms/services/cs_agent/staff_alert.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/staff_alert.py → models.NotificationUserState | foms/services/cs_agent/staff_alert.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/staff_alert.py → models.User | foms/services/cs_agent/staff_alert.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/state_store.py → models.ChannelInboundEventLog | foms/services/cs_agent/state_store.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/state_store.py → models.CsAgentChat | foms/services/cs_agent/state_store.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/state_store.py → models.CsAgentMessage | foms/services/cs_agent/state_store.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/state_store.py → datetime_kst.now_utc_naive | foms/services/cs_agent/state_store.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/turn_end.py → models.SystemSetting | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/turns.py → models.CsAgentTurn | foms/services/cs_agent/turns.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/turns.py → models.SystemSetting | foms/services/cs_agent/turns.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → models.ErpActionProposal | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/wam_functions.py → models.User | foms/services/cs_agent/wam_functions.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/weekly_fix.py → models.CsAgentTurn | foms/services/cs_agent/weekly_fix.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/weekly_fix.py → models.CsAgentTurnPhoto | foms/services/cs_agent/weekly_fix.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/weekly_fix_store.py → datetime_kst.get_today_kst | foms/services/cs_agent/weekly_fix_store.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/weekly_fix_store.py → models.SecurityLog | foms/services/cs_agent/weekly_fix_store.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/weekly_fix_store.py → models.SystemSetting | foms/services/cs_agent/weekly_fix_store.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/as_search.py → freelancer_lists.freelancer_mine_sql_filter | foms/services/drawing/as_search.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/as_search.py → freelancer_lists.is_list_freelancer | foms/services/drawing/as_search.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/as_search.py → models.Order | foms/services/drawing/as_search.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/receipt_authz.py → erp_display.manager_display_name | foms/services/drawing/receipt_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/receipt_authz.py → erp_policy.can_modify_domain | foms/services/drawing/receipt_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/receipt_authz.py → erp_policy.get_assignee_ids | foms/services/drawing/receipt_authz.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → datetime_kst.get_today_kst | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → datetime_kst.now_utc_naive | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → feature_flags.env_bool | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → models.Notification | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → models.NotificationEventType | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → models.NotificationRecipientSource | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → models.NotificationUserState | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → models.Order | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer.py → models.User | foms/services/drawing/request_drawer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer_as.py → datetime_kst.md_hm | foms/services/drawing/request_drawer_as.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer_rows.py → datetime_kst.md_hm | foms/services/drawing/request_drawer_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer_rows.py → datetime_kst.parse_datetime_utc | foms/services/drawing/request_drawer_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/sales_side_rights.py → erp_display._can_modify_sales_domain | foms/services/drawing/sales_side_rights.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/tablet_pc_same.py → feature_flags.env_bool | foms/services/drawing/tablet_pc_same.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_account.py → password_policy.hash_password | foms/services/drawing_agent_account.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_account.py → models.User | foms/services/drawing_agent_account.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_digest.py → models.DrawingPartMemory | foms/services/drawing_agent_digest.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_digest.py → models.Order | foms/services/drawing_agent_digest.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_notes.py → datetime_kst.now_utc_naive | foms/services/drawing_agent_notes.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_notes.py → models.DrawingPartMemory | foms/services/drawing_agent_notes.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_notes.py → models.Notification | foms/services/drawing_agent_notes.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_notes.py → models.Order | foms/services/drawing_agent_notes.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_agent_notes.py → models.SystemSetting | foms/services/drawing_agent_notes.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_confirm_cleanup.py → models.Order | foms/services/drawing_confirm_cleanup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_confirm_cleanup.py → models.OrderAttachment | foms/services/drawing_confirm_cleanup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_fix_requests_view.py → datetime_kst.md_hm | foms/services/drawing_fix_requests_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_bom_rules.py → models.SystemSetting | foms/services/drawing_wizard_bom_rules.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_bom_rules.py → datetime_kst.format_datetime_kst | foms/services/drawing_wizard_bom_rules.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_bom_rules.py → models.SecurityLog | foms/services/drawing_wizard_bom_rules.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_bom_rules.py → models.User | foms/services/drawing_wizard_bom_rules.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_defaults.py → erp_display._normalize_date_to_yyyymmdd | foms/services/drawing_wizard_defaults.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_defaults.py → erp_template_filters.format_phone_no_prefix | foms/services/drawing_wizard_defaults.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_defaults.py → erp_template_filters.item_spec_w300_display | foms/services/drawing_wizard_defaults.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_part_memory.py → models.SystemSetting | foms/services/drawing_wizard_part_memory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_part_memory.py → datetime_kst.now_utc_naive | foms/services/drawing_wizard_part_memory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_part_memory.py → models.DrawingPartMemory | foms/services/drawing_wizard_part_memory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_part_memory.py → models.Order | foms/services/drawing_wizard_part_memory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_presets.py → db.db_session | foms/services/drawing_wizard_presets.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_presets.py → models.SystemSetting | foms/services/drawing_wizard_presets.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_presets.py → datetime_kst.now_utc_naive | foms/services/drawing_wizard_presets.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_presets.py → models.SecurityLog | foms/services/drawing_wizard_presets.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_wizard_presets.py → models.SystemSettingReceipt | foms/services/drawing_wizard_presets.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → datetime_kst.format_datetime_kst | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → models.OrderAttachment | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_display.py → datetime_kst.format_datetime_kst | foms/services/drawing_workbench_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_display.py → models.OrderAttachment | foms/services/drawing_workbench_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_display.py → models.User | foms/services/drawing_workbench_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_production.py → datetime_kst.md_hm | foms/services/drawing_workbench_production.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_production.py → datetime_kst.parse_datetime_utc | foms/services/drawing_workbench_production.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_read_model.py → models.Order | foms/services/drawing_workbench_read_model.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_read_model.py → models.OrderConstructionAttempt | foms/services/drawing_workbench_read_model.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/access.py → erp_permissions.can_edit_erp | foms/services/erp_actions/access.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/access.py → graft_flags.enabled | foms/services/erp_actions/access.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/construction_notice.py → services.kakao_alimtalk | foms/services/erp_actions/construction_notice.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/construction_notice.py → services.kakao_alimtalk_construction | foms/services/erp_actions/construction_notice.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/construction_notice.py → datetime_kst.format_datetime_kst | foms/services/erp_actions/construction_notice.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/construction_notice.py → datetime_kst.get_today_kst | foms/services/erp_actions/construction_notice.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/freshness.py → models.ErpActionProposal | foms/services/erp_actions/freshness.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/freshness.py → models.Order | foms/services/erp_actions/freshness.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/lifecycle.py → models.ErpActionProposal | foms/services/erp_actions/lifecycle.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/lifecycle.py → models.Order | foms/services/erp_actions/lifecycle.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/lifecycle.py → models.SecurityLog | foms/services/erp_actions/lifecycle.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/measure_notice.py → services.kakao_alimtalk | foms/services/erp_actions/measure_notice.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/measure_notice.py → datetime_kst.format_datetime_kst | foms/services/erp_actions/measure_notice.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/measure_notice.py → datetime_kst.get_today_kst | foms/services/erp_actions/measure_notice.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → models.ErpActionProposal | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → datetime_kst.now_utc_naive | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → graft_flags.enabled_global | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notice_retry.py → models.Order | foms/services/erp_actions/notice_retry.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notify.py → graft_flags.enabled_global | foms/services/erp_actions/notify.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notify.py → models.Notification | foms/services/erp_actions/notify.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notify.py → models.Order | foms/services/erp_actions/notify.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/notify.py → models.User | foms/services/erp_actions/notify.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → db.db_session | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → datetime_kst.get_today_kst | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → models.User | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/registry.py → datetime_kst.get_today_kst | foms/services/erp_actions/registry.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → services.kakao_alimtalk | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → services.kakao_alimtalk_construction | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → models.Order | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/runners.py → models.SecurityLog | foms/services/erp_actions/runners.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/views.py → models.ErpActionProposal | foms/services/erp_actions/views.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/views.py → datetime_kst.format_datetime_kst | foms/services/erp_actions/views.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/views.py → datetime_kst.now_utc_naive | foms/services/erp_actions/views.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/views.py → graft_flags.enabled | foms/services/erp_actions/views.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/views.py → models.Order | foms/services/erp_actions/views.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/views.py → models.OrderFreelancerLink | foms/services/erp_actions/views.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/views.py → models.User | foms/services/erp_actions/views.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_dashboard_search.py → models.Order | foms/services/erp_dashboard_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_display._ensure_dict | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_display._erp_alerts | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_display._erp_get_stage | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_display._erp_has_media | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_display.erp_payment_amount_from_structured | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_display.erp_shipping_price_from_structured | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_policy.STAGE_LABELS | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → models.OrderAttachment | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → models.OrderEvent | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/ask.py → models.AiAgentRun | foms/services/erp_ontology/ask.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/ask.py → models.Order | foms/services/erp_ontology/ask.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/read.py → datetime_kst.coerce_date | foms/services/erp_ontology/read.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/read.py → datetime_kst.format_datetime_kst | foms/services/erp_ontology/read.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_ontology/read.py → erp_display.manager_display_name | foms/services/erp_ontology/read.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_order_deeplink.py → erp_display._ensure_dict | foms/services/erp_order_deeplink.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_order_deeplink.py → erp_display._erp_get_stage | foms/services/erp_order_deeplink.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_order_deeplink.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/erp_order_deeplink.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_order_deeplink.py → models.Order | foms/services/erp_order_deeplink.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_order_detail.py → erp_display._ensure_dict | foms/services/erp_order_detail.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_product_items.py → erp_display._ensure_dict | foms/services/erp_product_items.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_product_items.py → models.OrderAttachment | foms/services/erp_product_items.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_quest_display.py → erp_display.manager_display_name | foms/services/erp_quest_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_quest_display.py → erp_display.normalize_manager_name | foms/services/erp_quest_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_quest_display.py → erp_policy.STAGE_LABELS | foms/services/erp_quest_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_quest_display.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/erp_quest_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_quest_display.py → erp_policy.can_modify_domain | foms/services/erp_quest_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_quest_display.py → erp_policy.create_quest_from_template | foms/services/erp_quest_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_quest_display.py → erp_policy.get_quest_template_for_stage | foms/services/erp_quest_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_quest_display.py → models.User | foms/services/erp_quest_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_search_text_column.py → db.engine | foms/services/erp_search_text_column.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_search_text_column.py → feature_flags.env_bool | foms/services/erp_search_text_column.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_shipment_settings.py → db.db_session | foms/services/erp_shipment_settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_shipment_settings.py → models.SystemSetting | foms/services/erp_shipment_settings.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_sync_columns.py → datetime_kst.to_utc_naive | foms/services/erp_sync_columns.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_sync_columns.py → erp_display._normalize_date_to_yyyymmdd | foms/services/erp_sync_columns.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_sync_columns.py → erp_display.clean_dict_like_name | foms/services/erp_sync_columns.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_sync_columns.py → erp_display.erp_deposit_amount_from_structured | foms/services/erp_sync_columns.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_sync_columns.py → erp_display.manager_display_name | foms/services/erp_sync_columns.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/estimate_service.py → datetime_kst.get_today_kst | foms/services/estimate_service.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/estimate_service.py → models.Order | foms/services/estimate_service.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/estimate_service.py → models.OrderEstimate | foms/services/estimate_service.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/files/legacy_attachment_audit.py → models.Order | foms/services/files/legacy_attachment_audit.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/files/legacy_attachment_audit.py → models.OrderAttachment | foms/services/files/legacy_attachment_audit.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → freelancer_lists.is_list_freelancer | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_display._ensure_dict | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_display._erp_get_stage | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_display._normalize_for_search | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_permissions.build_mine_sql_filter | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_permissions.is_order_related_to_user | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_permissions.mine_membership_clause | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → erp_policy.STAGE_LABELS | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/foms_unified_search.py → models.Order | foms/services/foms_unified_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/geocode_candidates.py → models.Order | foms/services/geocode_candidates.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/geocode_delivery_handler.py → sidefx_outbox.payload_order_id | foms/services/geocode_delivery_handler.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/geocode_delivery_handler.py → models.DomainSideEffectOutbox | foms/services/geocode_delivery_handler.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/geocode_delivery_handler.py → models.Order | foms/services/geocode_delivery_handler.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/geocode_helpers.py → datetime_kst.now_utc_naive | foms/services/geocode_helpers.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/history_read_model.py → models.Order | foms/services/history_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_dayoff.py → datetime_kst.format_datetime_kst | foms/services/installer_dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_dayoff.py → datetime_kst.get_today_kst | foms/services/installer_dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_dayoff.py → datetime_kst.now_utc_naive | foms/services/installer_dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_dayoff.py → models.InstallerDayoffRequest | foms/services/installer_dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_dayoff.py → models.SecurityLog | foms/services/installer_dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_dayoff.py → models.SystemSetting | foms/services/installer_dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_dayoff.py → models.User | foms/services/installer_dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_dayoff_schedule.py → models.Order | foms/services/installer_dayoff_schedule.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_dayoff_schedule.py → models.OrderScheduleDate | foms/services/installer_dayoff_schedule.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/advance_guards.py → models.InstallerPayStatement | foms/services/installer_pay/advance_guards.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/advances.py → models.InstallerPayEntry | foms/services/installer_pay/advances.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/as_duty.py → models.User | foms/services/installer_pay/as_duty.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/closing.py → datetime_kst.now_utc_naive | foms/services/installer_pay/closing.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/closing.py → models.InstallerPayStatement | foms/services/installer_pay/closing.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/co_install.py → models.InstallerPayEntry | foms/services/installer_pay/co_install.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/co_install.py → models.Order | foms/services/installer_pay/co_install.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/distance.py → datetime_kst.get_today_kst | foms/services/installer_pay/distance.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/distance.py → datetime_kst.now_utc_naive | foms/services/installer_pay/distance.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/distance.py → models.InstallerPayDistance | foms/services/installer_pay/distance.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/distance.py → models.Order | foms/services/installer_pay/distance.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/distance.py → models.OrderScheduleDate | foms/services/installer_pay/distance.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/entries.py → services.datetime_kst | foms/services/installer_pay/entries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/entries.py → datetime_kst.now_utc_naive | foms/services/installer_pay/entries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/entries.py → models.InstallerPayDistance | foms/services/installer_pay/entries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/entries.py → models.InstallerPayEntry | foms/services/installer_pay/entries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/entries.py → models.Order | foms/services/installer_pay/entries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/entry_guards.py → erp_template_filters.item_spec_w300_value | foms/services/installer_pay/entry_guards.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/entry_guards.py → models.InstallerPayEntry | foms/services/installer_pay/entry_guards.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/entry_guards.py → models.Order | foms/services/installer_pay/entry_guards.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/home_card.py → services.datetime_kst | foms/services/installer_pay/home_card.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/inquiries.py → datetime_kst.format_datetime_kst | foms/services/installer_pay/inquiries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/inquiries.py → datetime_kst.now_utc_naive | foms/services/installer_pay/inquiries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/inquiries.py → models.InstallerPayInquiry | foms/services/installer_pay/inquiries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/inquiries.py → models.SystemSetting | foms/services/installer_pay/inquiries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/inquiries.py → models.User | foms/services/installer_pay/inquiries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/inquiry_lines.py → models.InstallerPayInquiry | foms/services/installer_pay/inquiry_lines.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/line_tick_view.py → datetime_kst.format_datetime_kst | foms/services/installer_pay/line_tick_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/line_tick_view.py → models.InstallerPayEntry | foms/services/installer_pay/line_tick_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/line_tick_view.py → models.User | foms/services/installer_pay/line_tick_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/line_ticks.py → datetime_kst.now_utc_naive | foms/services/installer_pay/line_ticks.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/line_ticks.py → models.InstallerPayEntry | foms/services/installer_pay/line_ticks.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/manual_entries.py → datetime_kst.now_utc_naive | foms/services/installer_pay/manual_entries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/manual_entries.py → models.InstallerPayEntry | foms/services/installer_pay/manual_entries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/manual_entries.py → models.Order | foms/services/installer_pay/manual_entries.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/manual_lines.py → models.Order | foms/services/installer_pay/manual_lines.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_extras.py → datetime_kst.format_datetime_kst | foms/services/installer_pay/month_extras.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_extras.py → models.InstallerPayEntry | foms/services/installer_pay/month_extras.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_extras.py → models.Order | foms/services/installer_pay/month_extras.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_extras.py → models.User | foms/services/installer_pay/month_extras.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_view.py → services.datetime_kst | foms/services/installer_pay/month_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_view.py → erp_template_filters.item_spec_w300_value | foms/services/installer_pay/month_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_view.py → models.InstallerPayEntry | foms/services/installer_pay/month_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_view.py → models.InstallerPayStatement | foms/services/installer_pay/month_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_view.py → models.Order | foms/services/installer_pay/month_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_view.py → models.OrderScheduleDate | foms/services/installer_pay/month_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/phone_view.py → datetime_kst.format_datetime_kst | foms/services/installer_pay/phone_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/phone_view.py → models.InstallerPayStatement | foms/services/installer_pay/phone_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/phone_view.py → models.SystemSetting | foms/services/installer_pay/phone_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/settings.py → datetime_kst.now_kst | foms/services/installer_pay/settings.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/settings.py → models.SystemSetting | foms/services/installer_pay/settings.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/settings.py → models.User | foms/services/installer_pay/settings.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/settings_phone.py → models.User | foms/services/installer_pay/settings_phone.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/statements.py → models.InstallerPayStatement | foms/services/installer_pay/statements.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/worker_phones.py → models.InstallationWorker | foms/services/installer_pay/worker_phones.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/year_view.py → services.datetime_kst | foms/services/installer_pay/year_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/year_view.py → models.InstallerPayStatement | foms/services/installer_pay/year_view.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/accounts.py → models.User | foms/services/integrations/naver_commerce/accounts.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/app_expiry.py → datetime_kst.now_utc_naive | foms/services/integrations/naver_commerce/app_expiry.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/app_expiry.py → models.Notification | foms/services/integrations/naver_commerce/app_expiry.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/app_expiry.py → models.SystemSetting | foms/services/integrations/naver_commerce/app_expiry.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/app_expiry.py → models.User | foms/services/integrations/naver_commerce/app_expiry.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_assign.py → models.OrderAssignment | foms/services/integrations/naver_commerce/auto_assign.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_assign.py → models.User | foms/services/integrations/naver_commerce/auto_assign.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_dispatch.py → datetime_kst.now_kst | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_dispatch.py → datetime_kst.now_utc_naive | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_dispatch.py → feature_flags.env_bool | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_dispatch.py → feature_flags.is_naver_bulk_dispatch_enabled | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_dispatch.py → models.Notification | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_dispatch.py → models.SecurityLog | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/auto_dispatch.py → models.SystemSetting | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/backfill.py → models.SystemSetting | foms/services/integrations/naver_commerce/backfill.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/bulk_dispatch.py → datetime_kst.format_datetime_kst | foms/services/integrations/naver_commerce/bulk_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/bulk_dispatch.py → datetime_kst.now_utc_naive | foms/services/integrations/naver_commerce/bulk_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/bulk_dispatch.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/bulk_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/bulk_dispatch.py → models.Order | foms/services/integrations/naver_commerce/bulk_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/bulk_dispatch.py → models.OrderScheduleDate | foms/services/integrations/naver_commerce/bulk_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/claim_watch.py → datetime_kst.now_utc_naive | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/claim_watch.py → datetime_kst.to_utc_naive | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/claim_watch.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/claim_watch.py → models.Notification | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/claim_watch.py → models.Order | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/claim_watch.py → models.OrderAssignment | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/claim_watch.py → models.SecurityLog | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/claim_watch.py → models.User | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/dock.py → feature_flags.is_naver_workbench_enabled | foms/services/integrations/naver_commerce/dock.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/dock.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/dock.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/fulfillment.py → datetime_kst.format_datetime_kst | foms/services/integrations/naver_commerce/fulfillment.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/fulfillment.py → datetime_kst.now_utc_naive | foms/services/integrations/naver_commerce/fulfillment.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/fulfillment.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/fulfillment.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ghost_orders.py → datetime_kst.now_kst | foms/services/integrations/naver_commerce/ghost_orders.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ghost_orders.py → erp_display.manager_display_name | foms/services/integrations/naver_commerce/ghost_orders.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ghost_orders.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/ghost_orders.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ghost_orders.py → models.Order | foms/services/integrations/naver_commerce/ghost_orders.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/grouping.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/grouping.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ingest.py → datetime_kst.get_today_kst | foms/services/integrations/naver_commerce/ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ingest.py → datetime_kst.now_utc_naive | foms/services/integrations/naver_commerce/ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ingest.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/order_candidates.py → datetime_kst.now_utc_naive | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/order_candidates.py → erp_display.erp_deposit_amount_from_structured | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/order_candidates.py → erp_display.erp_shipping_price_from_structured | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/order_candidates.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/order_candidates.py → models.Order | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → datetime_kst.get_today_kst | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → datetime_kst.now_utc_naive | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → erp_display._erp_coerce_item_price_krw | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → erp_display.erp_deposit_amount_from_structured | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/promotion.py → models.Order | foms/services/integrations/naver_commerce/promotion.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/reject_templates.py → models.SystemSetting | foms/services/integrations/naver_commerce/reject_templates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/repay_reconcile.py → erp_display.erp_deposit_amount_from_structured | foms/services/integrations/naver_commerce/repay_reconcile.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/repay_reconcile.py → models.Order | foms/services/integrations/naver_commerce/repay_reconcile.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → db.engine | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → datetime_kst.now_utc_naive | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.ExternalOrderLink | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.NAVER_SETTLE_CHANNEL_DEFAULT | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.NAVER_SETTLE_RUN_TRIGGERS | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.NaverSettleCase | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.NaverSettleCommission | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.NaverSettleDaily | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.NaverSettleSyncRun | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.NaverVatCase | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.NaverVatDaily | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/settle_sync.py → models.SystemSetting | foms/services/integrations/naver_commerce/settle_sync.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/watermark.py → models.SystemSetting | foms/services/integrations/naver_commerce/watermark.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → db.db_session | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → sentry_setup.init_sentry | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → table_version_counter.register_table_version_listener | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → datetime_kst.get_today_kst | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → models.Notification | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → models.Order | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → models.OrderAttachment | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → db.engine | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → datetime_kst.now_utc_naive | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → erp_display.erp_deposit_amount_from_structured | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → outbound_msg_guard.BLOCKED_ERROR_CODE | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → outbound_msg_guard.OutboundMessageBlocked | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → outbound_msg_guard.ensure_recipient_allowed | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → sidefx_outbox.enqueue_side_effect | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → models.Order | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → models.OrderEvent | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk.py → models.User | foms/services/kakao_alimtalk.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk_construction.py → services.kakao_alimtalk | foms/services/kakao_alimtalk_construction.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk_construction.py → datetime_kst.now_utc_naive | foms/services/kakao_alimtalk_construction.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk_construction.py → graft_flags.enabled_global | foms/services/kakao_alimtalk_construction.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk_construction.py → models.Order | foms/services/kakao_alimtalk_construction.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/kakao_alimtalk_construction.py → models.SecurityLog | foms/services/kakao_alimtalk_construction.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → models.Order | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → models.OrderScheduleDate | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → erp_display.get_today_kst | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/map_snapshot.py → erp_display.normalize_manager_name | foms/services/map_snapshot.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement/manager_color.py → models.User | foms/services/measurement/manager_color.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement/same_day_mark.py → datetime_kst.format_datetime_kst | foms/services/measurement/same_day_mark.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement/same_day_mark.py → models.Notification | foms/services/measurement/same_day_mark.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_dates.py → erp_display._normalize_date_to_yyyymmdd | foms/services/measurement_dates.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_read_model.py → erp_display._ensure_dict | foms/services/measurement_read_model.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_read_model.py → erp_display.apply_erp_display_fields_to_orders | foms/services/measurement_read_model.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_read_model.py → erp_display.self_measurement_four_checks_done | foms/services/measurement_read_model.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_read_model.py → erp_permissions.build_mine_sql_filter | foms/services/measurement_read_model.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_read_model.py → erp_permissions.is_order_related_to_user | foms/services/measurement_read_model.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_read_model.py → erp_permissions.mine_membership_clause | foms/services/measurement_read_model.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_read_model.py → models.Order | foms/services/measurement_read_model.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_read_model.py → models.OrderScheduleDate | foms/services/measurement_read_model.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → erp_display._ensure_dict | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → erp_display.apply_erp_display_fields_to_orders | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → erp_display.normalize_manager_name | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → erp_display.self_measurement_four_checks_done | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → erp_permissions.build_mine_sql_filter | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → erp_permissions.mine_membership_clause | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → erp_policy.STAGE_LABELS | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/measurement_undated.py → models.Order | foms/services/measurement_undated.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/admin.py → datetime_kst.format_datetime_kst | foms/services/notices/admin.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/admin.py → datetime_kst.now_utc_naive | foms/services/notices/admin.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/admin.py → models.Notice | foms/services/notices/admin.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/admin.py → models.NoticeAck | foms/services/notices/admin.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/admin.py → models.NotificationUserState | foms/services/notices/admin.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/admin.py → models.PartnerOrg | foms/services/notices/admin.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/admin.py → models.SecurityLog | foms/services/notices/admin.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/audience.py → datetime_kst.now_utc_naive | foms/services/notices/audience.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/audience.py → models.Notice | foms/services/notices/audience.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/audience.py → models.PartnerOrg | foms/services/notices/audience.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/audience.py → models.User | foms/services/notices/audience.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/images.py → datetime_kst.now_utc_naive | foms/services/notices/images.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/payload.py → datetime_kst.format_datetime_kst | foms/services/notices/payload.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/payload.py → datetime_kst.to_utc_naive | foms/services/notices/payload.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/payload.py → models.PartnerOrg | foms/services/notices/payload.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/push.py → datetime_kst.now_utc_naive | foms/services/notices/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/push.py → models.Notice | foms/services/notices/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/push.py → models.Notification | foms/services/notices/push.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/service.py → datetime_kst.format_datetime_kst | foms/services/notices/service.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/service.py → datetime_kst.now_utc_naive | foms/services/notices/service.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/service.py → models.Notice | foms/services/notices/service.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/service.py → models.NoticeAck | foms/services/notices/service.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/service.py → models.NotificationUserState | foms/services/notices/service.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/service.py → models.PartnerOrg | foms/services/notices/service.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/backfill.py → models.Notification | foms/services/notifications/backfill.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/backfill.py → models.NotificationEvent | foms/services/notifications/backfill.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/backfill.py → models.NotificationEventType | foms/services/notifications/backfill.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/backfill.py → models.NotificationUserState | foms/services/notifications/backfill.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/badge_cache.py → models.NotificationEvent | foms/services/notifications/badge_cache.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/choice_catalog.py → models.User | foms/services/notifications/choice_catalog.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/date_change.py → datetime_kst.get_today_kst | foms/services/notifications/date_change.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/date_change.py → erp_display._normalize_date_to_yyyymmdd | foms/services/notifications/date_change.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/draft_send_reminder.py → datetime_kst.now_utc_naive | foms/services/notifications/draft_send_reminder.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/draft_send_reminder.py → models.Notification | foms/services/notifications/draft_send_reminder.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/draft_send_reminder.py → models.Order | foms/services/notifications/draft_send_reminder.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/draft_send_reminder.py → models.OrderDraft | foms/services/notifications/draft_send_reminder.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/draft_send_reminder.py → models.User | foms/services/notifications/draft_send_reminder.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_customer_confirmed.py → models.Notification | foms/services/notifications/drawing_customer_confirmed.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_alert.py → datetime_kst.now_kst | foms/services/notifications/drawing_deadline_alert.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_alert.py → datetime_kst.to_utc_naive | foms/services/notifications/drawing_deadline_alert.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_alert.py → feature_flags.env_bool | foms/services/notifications/drawing_deadline_alert.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_alert.py → feature_flags.env_id_list | foms/services/notifications/drawing_deadline_alert.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_alert.py → models.Notification | foms/services/notifications/drawing_deadline_alert.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_alert.py → models.SystemSetting | foms/services/notifications/drawing_deadline_alert.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_plan.py → erp_permissions.ADMIN_EXTRA_MINE_MANAGER_NAME | foms/services/notifications/drawing_deadline_plan.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_plan.py → models.Order | foms/services/notifications/drawing_deadline_plan.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_plan.py → models.User | foms/services/notifications/drawing_deadline_plan.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_file_removed.py → services.channel_client | foms/services/notifications/drawing_file_removed.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_file_removed.py → models.Notification | foms/services/notifications/drawing_file_removed.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_handed_to_production.py → models.Notification | foms/services/notifications/drawing_handed_to_production.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_handoff_due.py → datetime_kst.now_kst | foms/services/notifications/drawing_handoff_due.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_handoff_due.py → models.Notification | foms/services/notifications/drawing_handoff_due.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_handoff_due.py → models.Order | foms/services/notifications/drawing_handoff_due.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_handoff_due.py → models.SystemSetting | foms/services/notifications/drawing_handoff_due.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_notice_target.py → models.User | foms/services/notifications/drawing_notice_target.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_order_change.py → datetime_kst.now_utc_naive | foms/services/notifications/drawing_order_change.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_order_change.py → erp_policy.get_assignee_ids | foms/services/notifications/drawing_order_change.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_order_change.py → models.Notification | foms/services/notifications/drawing_order_change.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_order_change.py → models.Order | foms/services/notifications/drawing_order_change.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/escalation.py → datetime_kst.now_utc_naive | foms/services/notifications/escalation.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/escalation.py → models.Notification | foms/services/notifications/escalation.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/escalation.py → models.NotificationEvent | foms/services/notifications/escalation.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/escalation.py → models.NotificationEventType | foms/services/notifications/escalation.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/escalation.py → models.NotificationUserState | foms/services/notifications/escalation.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/escalation.py → models.User | foms/services/notifications/escalation.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → services.kakao_alimtalk | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → datetime_kst.now_utc_naive | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → models.Notification | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → models.NotificationEvent | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → models.NotificationEventType | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → models.NotificationRecipientSource | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → models.NotificationUserState | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → models.Order | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → models.OrderEvent | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_notices.py → datetime_kst.get_today_kst | foms/services/notifications/installer_notices.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_notices.py → datetime_kst.now_kst | foms/services/notifications/installer_notices.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_notices.py → models.Notification | foms/services/notifications/installer_notices.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_notices.py → models.User | foms/services/notifications/installer_notices.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → models.Notification | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_pay_inquiry_notice.py → models.User | foms/services/notifications/installer_pay_inquiry_notice.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → freelancer_lists.is_list_freelancer | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → freelancer_scope.could_be_freelancer | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → datetime_kst.get_today_kst | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → feature_flags.wants_mobile_width_surfaces | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → db.engine | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → services.order_date_sync | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → datetime_kst.get_today_kst | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → datetime_kst.now_utc_naive | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → sidefx_outbox.enqueue_side_effect | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → models.DomainSideEffectOutbox | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → models.Notification | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → models.Order | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → models.OrderEvent | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day.py → models.User | foms/services/notifications/measure_same_day.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_delivery.py → services.channel_client | foms/services/notifications/measure_same_day_delivery.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_delivery.py → datetime_kst.get_today_kst | foms/services/notifications/measure_same_day_delivery.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_delivery.py → datetime_kst.now_utc_naive | foms/services/notifications/measure_same_day_delivery.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_delivery.py → models.DomainSideEffectOutbox | foms/services/notifications/measure_same_day_delivery.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_delivery.py → models.Order | foms/services/notifications/measure_same_day_delivery.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/measure_same_day_payload.py → datetime_kst.format_datetime_kst | foms/services/notifications/measure_same_day_payload.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/muted_teams.py → models.User | foms/services/notifications/muted_teams.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/notification_push_delivery.py → datetime_kst.now_utc_naive | foms/services/notifications/notification_push_delivery.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/notification_push_delivery.py → models.DomainSideEffectOutbox | foms/services/notifications/notification_push_delivery.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/notification_push_delivery.py → models.Notification | foms/services/notifications/notification_push_delivery.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_change.py → datetime_kst.get_today_kst | foms/services/notifications/production_change.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_change.py → datetime_kst.now_utc_naive | foms/services/notifications/production_change.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_change.py → models.Notification | foms/services/notifications/production_change.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_change.py → models.NotificationUserState | foms/services/notifications/production_change.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_change.py → models.Order | foms/services/notifications/production_change.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/production_defect_notice.py → models.Notification | foms/services/notifications/production_defect_notice.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_overlap.py → models.Notification | foms/services/notifications/push_overlap.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_overlap.py → models.NotificationDeliveryStatus | foms/services/notifications/push_overlap.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_overlap.py → models.NotificationUserState | foms/services/notifications/push_overlap.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → db.db_session | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → db.get_db | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → datetime_kst.format_datetime_kst | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → datetime_kst.get_today_kst | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → datetime_kst.now_utc_naive | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → models.Notification | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → models.NotificationDeliveryStatus | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → models.NotificationEvent | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → models.NotificationEventType | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → models.NotificationPushSubscription | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → models.NotificationUserState | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → models.Order | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/push_sender.py → models.User | foms/services/notifications/push_sender.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/realtime_notifications.py → db.db_session | foms/services/notifications/realtime_notifications.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/realtime_notifications.py → db.get_db | foms/services/notifications/realtime_notifications.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/realtime_notifications.py → models.User | foms/services/notifications/realtime_notifications.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/recipients.py → models.NotificationEvent | foms/services/notifications/recipients.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/recipients.py → models.NotificationEventType | foms/services/notifications/recipients.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/recipients.py → models.NotificationRecipientSource | foms/services/notifications/recipients.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/recipients.py → models.NotificationUserState | foms/services/notifications/recipients.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/recipients.py → models.OrderFreelancerLink | foms/services/notifications/recipients.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/recipients.py → models.User | foms/services/notifications/recipients.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/regional_missing_alert.py → models.Notification | foms/services/notifications/regional_missing_alert.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/regional_missing_alert.py → models.NotificationEvent | foms/services/notifications/regional_missing_alert.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/regional_missing_alert.py → models.NotificationEventType | foms/services/notifications/regional_missing_alert.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/regional_missing_alert.py → models.NotificationRecipientSource | foms/services/notifications/regional_missing_alert.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/regional_missing_alert.py → models.NotificationUserState | foms/services/notifications/regional_missing_alert.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/regional_missing_alert.py → models.SystemSetting | foms/services/notifications/regional_missing_alert.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/regional_missing_alert.py → models.User | foms/services/notifications/regional_missing_alert.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/remake_notice.py → models.Notification | foms/services/notifications/remake_notice.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/remake_notice.py → models.User | foms/services/notifications/remake_notice.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change.py → datetime_kst.now_utc_naive | foms/services/notifications/shipment_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change.py → erp_display._normalize_date_to_yyyymmdd | foms/services/notifications/shipment_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change.py → models.Notification | foms/services/notifications/shipment_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change.py → models.Order | foms/services/notifications/shipment_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change.py → models.User | foms/services/notifications/shipment_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change_items.py → erp_display._normalize_date_to_yyyymmdd | foms/services/notifications/shipment_change_items.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_change_items.py → models.Order | foms/services/notifications/shipment_change_items.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → datetime_kst.get_today_kst | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → datetime_kst.now_utc_naive | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → erp_display._normalize_date_to_yyyymmdd | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → models.Notification | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → models.NotificationEvent | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/shipment_load_change.py → models.NotificationUserState | foms/services/notifications/shipment_load_change.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_heic.py → db.db_session | foms/services/order_attachment_heic.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_heic.py → services.order_attachment_thumbnail | foms/services/order_attachment_heic.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_heic.py → datetime_kst.now_utc_naive | foms/services/order_attachment_heic.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_heic.py → sidefx_outbox.enqueue_side_effect | foms/services/order_attachment_heic.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_heic.py → models.Order | foms/services/order_attachment_heic.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_heic.py → models.OrderAttachment | foms/services/order_attachment_heic.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_heic.py → models.OrderEvent | foms/services/order_attachment_heic.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_permissions.py → db.get_db | foms/services/order_attachment_permissions.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_permissions.py → erp_display._can_modify_sales_domain | foms/services/order_attachment_permissions.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_permissions.py → erp_permissions.is_order_related_to_user | foms/services/order_attachment_permissions.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_permissions.py → models.User | foms/services/order_attachment_permissions.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_thumbnail.py → db.db_session | foms/services/order_attachment_thumbnail.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_attachment_thumbnail.py → models.OrderAttachment | foms/services/order_attachment_thumbnail.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_copy.py → datetime_kst.now_kst | foms/services/order_copy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_copy.py → datetime_kst.now_utc_naive | foms/services/order_copy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_copy.py → models.Order | foms/services/order_copy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_copy.py → models.User | foms/services/order_copy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_date_sync.py → db.get_db | foms/services/order_date_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_date_sync.py → models.Order | foms/services/order_date_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_date_sync.py → models.OrderEvent | foms/services/order_date_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_date_sync.py → models.OrderScheduleDate | foms/services/order_date_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_draft_attachments.py → models.OrderAttachment | foms/services/order_draft_attachments.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_draft_service.py → datetime_kst.get_today_kst | foms/services/order_draft_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_draft_service.py → datetime_kst.now_utc_naive | foms/services/order_draft_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_draft_service.py → models.OrderDraft | foms/services/order_draft_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → db.get_db | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → datetime_kst.format_datetime_kst | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → erp_display.apply_erp_display_fields | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → models.Order | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → models.OrderEvent | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_edit_view_context.py → models.User | foms/services/order_edit_view_context.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_event_display.py → datetime_kst.format_datetime_kst | foms/services/order_event_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_event_display.py → erp_policy.STAGE_LABELS | foms/services/order_event_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_event_display.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/order_event_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_geocode.py → models.Order | foms/services/order_geocode.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_geocode_outbox.py → sidefx_outbox.enqueue_side_effect | foms/services/order_geocode_outbox.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_geocode_outbox.py → models.DomainSideEffectOutbox | foms/services/order_geocode_outbox.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_geocode_outbox.py → models.OrderEvent | foms/services/order_geocode_outbox.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_history.py → datetime_kst.format_datetime_kst | foms/services/order_payment_history.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_history.py → models.OrderEvent | foms/services/order_payment_history.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_history.py → models.User | foms/services/order_payment_history.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_sync.py → services.order_date_sync | foms/services/order_payment_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_sync.py → erp_display.erp_deposit_amount_from_structured | foms/services/order_payment_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_sync.py → models.Order | foms/services/order_payment_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_sync.py → models.OrderEvent | foms/services/order_payment_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_share.py → datetime_kst.get_today_kst | foms/services/order_share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_share.py → datetime_kst.now_utc_naive | foms/services/order_share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_share.py → models.Order | foms/services/order_share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_share.py → models.OrderShareToken | foms/services/order_share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_share_history.py → datetime_kst.now_utc_naive | foms/services/order_share_history.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_share_history.py → models.OrderShareSnapshot | foms/services/order_share_history.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_storage_cleanup.py → models.DrawingWizardPending | foms/services/order_storage_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_storage_cleanup.py → models.Order | foms/services/order_storage_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_storage_cleanup.py → models.OrderAttachment | foms/services/order_storage_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_storage_cleanup.py → models.UploadDraft | foms/services/order_storage_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_storage_cleanup.py → models.UploadTicket | foms/services/order_storage_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_timeline_v3.py → datetime_kst.format_datetime_kst | foms/services/order_timeline_v3.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_timeline_v3.py → models.OrderEvent | foms/services/order_timeline_v3.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_timeline_v3.py → models.User | foms/services/order_timeline_v3.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/admin_override.py → models.OrderEvent | foms/services/orders/admin_override.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/admin_override.py → models.SecurityLog | foms/services/orders/admin_override.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_close_no_visit.py → datetime_kst.now_utc_naive | foms/services/orders/as_close_no_visit.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_cancel.py → datetime_kst.now_utc_naive | foms/services/orders/as_cycle_cancel.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_cancel.py → models.Order | foms/services/orders/as_cycle_cancel.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → datetime_kst.now_utc_naive | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → erp_display.get_today_kst | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → models.Order | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → models.OrderEvent | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_cycle_service.py → models.User | foms/services/orders/as_cycle_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_drawing_notify.py → models.Notification | foms/services/orders/as_drawing_notify.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_installer_done.py → erp_permissions.can_edit_erp | foms/services/orders/as_installer_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_late_day.py → datetime_kst.format_datetime_kst | foms/services/orders/as_late_day.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_log.py → datetime_kst.format_datetime_kst | foms/services/orders/as_log.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_log.py → datetime_kst.now_utc_naive | foms/services/orders/as_log.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_log.py → datetime_kst.parse_datetime_utc | foms/services/orders/as_log.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_round_chart.py → datetime_kst.parse_iso_date | foms/services/orders/as_round_chart.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_round_chart.py → erp_display.get_today_kst | foms/services/orders/as_round_chart.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_round_images.py → datetime_kst.md_hm | foms/services/orders/as_round_images.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_upload_anchor.py → datetime_kst.now_utc_naive | foms/services/orders/as_upload_anchor.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_upload_anchor.py → models.OrderAttachment | foms/services/orders/as_upload_anchor.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/assignment.py → datetime_kst.now_utc_naive | foms/services/orders/assignment.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/assignment.py → models.ORDER_ASSIGNMENT_DOMAINS | foms/services/orders/assignment.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/assignment.py → models.ORDER_ASSIGNMENT_SOURCES | foms/services/orders/assignment.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/assignment.py → models.OrderAssignment | foms/services/orders/assignment.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/assignment.py → models.OrderEvent | foms/services/orders/assignment.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/assignment.py → models.User | foms/services/orders/assignment.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_as_axis_drift.py → models.Order | foms/services/orders/audit_as_axis_drift.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_estimate_order_links.py → manifest.compute_manifest_sha256 | foms/services/orders/audit_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_estimate_order_links.py → manifest.compute_mapping_sha256 | foms/services/orders/audit_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_estimate_order_links.py → wdcalculator_models.EstimateOrderMatch | foms/services/orders/audit_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_wdc_link_cleanup.py → datetime_kst.now_utc_naive | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_wdc_link_cleanup.py → backfill.crypto | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_wdc_link_cleanup.py → backfill.manifest | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_wdc_link_cleanup.py → backfill.runs | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → datetime_kst.now_utc_naive | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → backfill.crypto | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → backfill.manifest | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → backfill.runs | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → wdc_link_fence.TOPOLOGY_SAME | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → wdc_link_fence.TOPOLOGY_SEPARATE | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → wdc_link_fence.WDCLinkFenceError | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → wdc_link_fence.begin_wdc_link_legacy_write | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → models.EstimateOrderLinkV2 | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/backfill_estimate_order_links.py → wdcalculator_models.EstimateOrderMatch | foms/services/orders/backfill_estimate_order_links.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/balance_due.py → erp_display._ensure_dict | foms/services/orders/balance_due.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/balance_due.py → erp_display.erp_payment_amount_from_structured | foms/services/orders/balance_due.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/balance_due.py → erp_template_filters.payment_confirmed_bool | foms/services/orders/balance_due.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/blueprint_projection.py → datetime_kst.now_utc_naive | foms/services/orders/blueprint_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/blueprint_projection.py → sidefx_outbox.enqueue_side_effect | foms/services/orders/blueprint_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/blueprint_projection.py → models.Order | foms/services/orders/blueprint_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/blueprint_projection.py → models.OrderAttachment | foms/services/orders/blueprint_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/blueprint_projection.py → models.OrderEvent | foms/services/orders/blueprint_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/board_state_display.py → erp_display._erp_get_stage | foms/services/orders/board_state_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/calendar_amount_colors.py → models.SystemSetting | foms/services/orders/calendar_amount_colors.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/calendar_company_load.py → freelancer_lists.is_list_freelancer | foms/services/orders/calendar_company_load.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/calendar_company_load.py → models.Order | foms/services/orders/calendar_company_load.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/calendar_company_load.py → models.OrderScheduleDate | foms/services/orders/calendar_company_load.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/calendar_weather_timeline.py → datetime_kst.now_kst | foms/services/orders/calendar_weather_timeline.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/change_reason.py → datetime_kst.now_utc_naive | foms/services/orders/change_reason.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/change_reason.py → models.OrderChangeReason | foms/services/orders/change_reason.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/change_reason.py → models.OrderFieldChange | foms/services/orders/change_reason.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/change_reason.py → models.SecurityLog | foms/services/orders/change_reason.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/complete_path_policy.py → erp_permissions.can_edit_erp | foms/services/orders/complete_path_policy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_dates.py → datetime_kst.get_today_kst | foms/services/orders/construction_dates.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → datetime_kst.get_today_kst | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_finish_service.py → models.Order | foms/services/orders/construction_finish_service.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_note.py → datetime_kst.now_utc_naive | foms/services/orders/construction_note.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → datetime_kst.format_datetime_kst | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → datetime_kst.get_today_kst | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → datetime_kst.now_utc_naive | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_schedule.py → feature_flags.is_item_construction_done_enabled | foms/services/orders/construction_schedule.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/construction_visit.py → feature_flags.is_item_construction_done_enabled | foms/services/orders/construction_visit.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → datetime_kst.now_utc_naive | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → erp_display._ensure_dict | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → models.Order | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → models.OrderConstructionAttempt | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → models.OrderMutationReceipt | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/cs_complete_service.py → models.SecurityLog | foms/services/orders/cs_complete_service.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → freelancer_lists.is_list_freelancer | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → datetime_kst.now_utc_naive | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → erp_display._ensure_dict | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → erp_display._erp_get_stage | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → erp_display.erp_shipping_price_from_structured | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → erp_display.get_today_kst | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → erp_display.manager_display_name | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → erp_permissions.build_mine_sql_filter | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → erp_permissions.mine_membership_clause | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → seoul_daily_weather.load_days | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → models.Order | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → models.OrderScheduleDate | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_display._erp_alerts | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_display._erp_get_stage | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_display._erp_has_media | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_policy.DEFAULT_OWNER_TEAM_BY_STAGE | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → erp_policy.recommend_owner_team | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_filters.py → erp_mine_filter.erp_mine_only_from_request | foms/services/orders/dashboard_filters.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_filters.py → erp_mine_filter.erp_tower_mine_from_request | foms/services/orders/dashboard_filters.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → datetime_kst.now_utc_naive | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → erp_display._erp_get_stage | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → erp_display.get_today_kst | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → erp_permissions.build_mine_sql_filter | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → erp_permissions.mine_membership_clause | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → erp_policy.STAGES_REQUIRING_TEAM | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → erp_policy.STAGE_SQL_FILTER_MAP | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → models.Order | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → models.OrderAssignment | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → models.OrderAttachment | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → models.OrderScheduleDate | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → models.User | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/delete_retention.py → db.Base | foms/services/orders/delete_retention.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/delete_retention.py → table_version_counter.mark_tables_dirty | foms/services/orders/delete_retention.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/delete_retention.py → datetime_kst.now_utc_naive | foms/services/orders/delete_retention.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/draft_guard.py → models.Order | foms/services/orders/draft_guard.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_assignee_write.py → models.OrderEvent | foms/services/orders/drawing_assignee_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_blank_cleanup.py → datetime_kst.now_utc_naive | foms/services/orders/drawing_blank_cleanup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_blank_cleanup.py → models.Order | foms/services/orders/drawing_blank_cleanup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_send.py → services.kakao_alimtalk | foms/services/orders/drawing_customer_send.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_send_view.py → services.kakao_alimtalk | foms/services/orders/drawing_customer_send_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_send_view.py → datetime_kst.format_datetime_kst | foms/services/orders/drawing_customer_send_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_send_view.py → datetime_kst.get_today_kst | foms/services/orders/drawing_customer_send_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_send_view.py → datetime_kst.parse_datetime_utc | foms/services/orders/drawing_customer_send_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_send_view.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/orders/drawing_customer_send_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_send_view.py → feature_flags.env_bool | foms/services/orders/drawing_customer_send_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_sent_state.py → datetime_kst.parse_datetime_utc | foms/services/orders/drawing_customer_sent_state.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_sent_state.py → models.OrderEvent | foms/services/orders/drawing_customer_sent_state.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_sent_state.py → models.OrderShareToken | foms/services/orders/drawing_customer_sent_state.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_marks.py → datetime_kst.now_utc_naive | foms/services/orders/drawing_fix_marks.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_marks.py → models.OrderEvent | foms/services/orders/drawing_fix_marks.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_marks.py → models.User | foms/services/orders/drawing_fix_marks.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_transfer.py → datetime_kst.now_utc_naive | foms/services/orders/drawing_fix_transfer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_transfer.py → datetime_kst.parse_datetime_utc | foms/services/orders/drawing_fix_transfer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_transfer.py → models.OrderEvent | foms/services/orders/drawing_fix_transfer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_fix_transfer.py → models.ProductionPartMark | foms/services/orders/drawing_fix_transfer.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_gate_followups.py → datetime_kst.now_utc_naive | foms/services/orders/drawing_gate_followups.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_handover_view.py → datetime_kst.format_datetime_kst | foms/services/orders/drawing_handover_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_handover_view.py → datetime_kst.get_today_kst | foms/services/orders/drawing_handover_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_hotfix_factory.py → datetime_kst.now_utc_naive | foms/services/orders/drawing_hotfix_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_hotfix_factory.py → models.Order | foms/services/orders/drawing_hotfix_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_hotfix_factory.py → models.OrderEvent | foms/services/orders/drawing_hotfix_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_hotfix_factory.py → models.SecurityLog | foms/services/orders/drawing_hotfix_factory.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_key_safety.py → models.OrderAttachment | foms/services/orders/drawing_key_safety.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_key_safety.py → models.ProductionInspectPhoto | foms/services/orders/drawing_key_safety.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → datetime_kst.now_utc_naive | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → erp_display._ensure_dict | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → models.OrderEvent | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_receipt_command.py → models.SecurityLog | foms/services/orders/drawing_receipt_command.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_remove_one.py → datetime_kst.now_utc_naive | foms/services/orders/drawing_remove_one.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_wizard_pending.py → datetime_kst.now_utc_naive | foms/services/orders/drawing_wizard_pending.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_wizard_pending.py → models.DRAWING_WIZARD_PENDING_TTL_SECONDS | foms/services/orders/drawing_wizard_pending.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_wizard_pending.py → models.DrawingWizardPending | foms/services/orders/drawing_wizard_pending.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_automation.py → datetime_kst.now_utc_naive | foms/services/orders/erp_automation.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_automation.py → erp_policy.build_auto_tasks | foms/services/orders/erp_automation.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_automation.py → models.OrderTask | foms/services/orders/erp_automation.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → datetime_kst.now_utc_naive | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → backfill.crypto | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_artifact.py → backfill.manifest | foms/services/orders/erp_flat_artifact.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_audit.py → manifest.compute_manifest_sha256 | foms/services/orders/erp_flat_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_audit.py → manifest.compute_mapping_sha256 | foms/services/orders/erp_flat_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_audit.py → models.Order | foms/services/orders/erp_flat_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_backfill.py → datetime_kst.now_utc_naive | foms/services/orders/erp_flat_backfill.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_backfill.py → backfill.runs | foms/services/orders/erp_flat_backfill.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_flat_backfill.py → models.Order | foms/services/orders/erp_flat_backfill.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_policy_tasks.py → datetime_kst.get_today_kst | foms/services/orders/erp_policy_tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/erp_policy_tasks.py → datetime_kst.parse_datetime_utc | foms/services/orders/erp_policy_tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → datetime_kst.now_utc_naive | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → transactional.begin_transactional_mode | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdc_link_fence.STATE_CANONICAL | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdc_link_fence.STATE_FROZEN | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdc_link_fence.STATE_LEGACY | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdc_link_fence.TOPOLOGY_SAME | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdc_link_fence.TOPOLOGY_SEPARATE | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdc_link_fence.WDC_LINK_FAMILY | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdc_link_fence.WDC_LINK_STATE_ID | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdc_link_fence.WDC_LINK_TOPOLOGIES | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdc_link_fence.begin_wdc_link_legacy_write | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → models.EstimateOrderLinkV2 | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/estimate_order_link_runtime.py → wdcalculator_models.EstimateOrderMatch | foms/services/orders/estimate_order_link_runtime.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/field_restore.py → models.OrderFieldChange | foms/services/orders/field_restore.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/final_pen_save.py → feature_flags.env_bool | foms/services/orders/final_pen_save.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/gate_helpers.py → models.OrderMutationReceipt | foms/services/orders/gate_helpers.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/hold_axis_release.py → datetime_kst.now_utc_naive | foms/services/orders/hold_axis_release.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_view.py → datetime_kst.get_today_kst | foms/services/orders/item_construction_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_view.py → feature_flags.is_item_construction_done_enabled | foms/services/orders/item_construction_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_view.py → models.Order | foms/services/orders/item_construction_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_construction_view.py → models.OrderScheduleDate | foms/services/orders/item_construction_view.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_identity.py → datetime_kst.now_utc_naive | foms/services/orders/item_identity.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/item_identity.py → models.OrderItemIdentity | foms/services/orders/item_identity.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/items_construction_gate.py → datetime_kst.get_today_kst | foms/services/orders/items_construction_gate.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/items_construction_gate.py → datetime_kst.now_kst | foms/services/orders/items_construction_gate.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/items_construction_gate.py → feature_flags.is_item_construction_done_enabled | foms/services/orders/items_construction_gate.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/items_construction_gate.py → models.SecurityLog | foms/services/orders/items_construction_gate.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/measure_progress.py → datetime_kst.get_today_kst | foms/services/orders/measure_progress.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/open_order_lookup.py → models.Order | foms/services/orders/open_order_lookup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/open_order_lookup.py → models.OrderScheduleDate | foms/services/orders/open_order_lookup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_create.py → datetime_kst.now_utc_naive | foms/services/orders/order_create.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_create.py → models.Order | foms/services/orders/order_create.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_create.py → models.OrderAssignment | foms/services/orders/order_create.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_create.py → models.OrderEvent | foms/services/orders/order_create.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_create.py → models.User | foms/services/orders/order_create.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_field_change_writer.py → models.OrderFieldChange | foms/services/orders/order_field_change_writer.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_mutation_policy.py → db.db_session | foms/services/orders/order_mutation_policy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_mutation_policy.py → auth.get_user_by_id | foms/services/orders/order_mutation_policy.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_transition_service.py → datetime_kst.now_utc_naive | foms/services/orders/order_transition_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_transition_service.py → sidefx_outbox.enqueue_side_effect | foms/services/orders/order_transition_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_transition_service.py → models.Order | foms/services/orders/order_transition_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_transition_service.py → models.OrderEvent | foms/services/orders/order_transition_service.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/partner_push_marks.py → datetime_kst.format_datetime_kst | foms/services/orders/partner_push_marks.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/quest_transition_service.py → models.Order | foms/services/orders/quest_transition_service.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → services.kakao_alimtalk | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → datetime_kst.format_datetime_kst | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → models.Notification | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → models.Order | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → models.OrderEvent | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → models.SystemSetting | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share_worker.py → models.DomainSideEffectOutbox | foms/services/orders/regional_auto_share_worker.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share_worker.py → models.Order | foms/services/orders/regional_auto_share_worker.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share_worker.py → models.OrderEvent | foms/services/orders/regional_auto_share_worker.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_checklist.py → models.OrderEvent | foms/services/orders/regional_checklist.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_missing_orders.py → datetime_kst.format_datetime_kst | foms/services/orders/regional_missing_orders.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_missing_orders.py → datetime_kst.now_kst | foms/services/orders/regional_missing_orders.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_missing_orders.py → datetime_kst.to_utc_naive | foms/services/orders/regional_missing_orders.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_missing_orders.py → models.Order | foms/services/orders/regional_missing_orders.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_missing_orders.py → models.OrderEvent | foms/services/orders/regional_missing_orders.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_missing_orders.py → models.User | foms/services/orders/regional_missing_orders.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → datetime_kst.get_today_kst | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → datetime_kst.now_utc_naive | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → models.Order | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → models.OrderConstructionAttempt | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_service.py → models.OrderEvent | foms/services/orders/remake_service.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/remake_state.py → feature_flags.env_bool | foms/services/orders/remake_state.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/revision.py → datetime_kst.now_utc_naive | foms/services/orders/revision.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/revision.py → models.Order | foms/services/orders/revision.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/revision.py → models.OrderMutationReadResource | foms/services/orders/revision.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/revision.py → models.OrderMutationReceipt | foms/services/orders/revision.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/sales_delivery_link.py → datetime_kst.now_utc_naive | foms/services/orders/sales_delivery_link.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/sales_delivery_map.py → models.Order | foms/services/orders/sales_delivery_map.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → db.db_session | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → services.kakao_alimtalk | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → services.order_share | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → services.share_consult | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → datetime_kst.now_utc_naive | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → sidefx_outbox.enqueue_side_effect | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → models.DomainSideEffectOutbox | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → models.Order | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_bundle_send.py → models.OrderEvent | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_send_variables.py → db.db_session | foms/services/orders/share_send_variables.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_send_variables.py → services.kakao_alimtalk | foms/services/orders/share_send_variables.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_send_variables.py → services.order_share | foms/services/orders/share_send_variables.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_send_variables.py → services.share_consult | foms/services/orders/share_send_variables.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_send_variables.py → models.Order | foms/services/orders/share_send_variables.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/share_send_variables.py → models.User | foms/services/orders/share_send_variables.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/soft_delete.py → datetime_kst.format_datetime_kst | foms/services/orders/soft_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/soft_delete.py → datetime_kst.now_utc_naive | foms/services/orders/soft_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/soft_delete.py → models.Order | foms/services/orders/soft_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/soft_delete.py → models.OrderEvent | foms/services/orders/soft_delete.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → datetime_kst.now_utc_naive | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → models.Order | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/stage_override.py → models.OrderEvent | foms/services/orders/stage_override.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/structured_form_projection.py → erp_display._erp_coerce_item_price_krw | foms/services/orders/structured_form_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/structured_form_projection.py → erp_display.erp_deposit_amount_from_structured | foms/services/orders/structured_form_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/structured_put_guards.py → models.Order | foms/services/orders/structured_put_guards.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/trash_mirror.py → common.dashboard_cache | foms/services/orders/trash_mirror.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/trash_mirror.py → models.Order | foms/services/orders/trash_mirror.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/upload_ticket.py → datetime_kst.now_utc_naive | foms/services/orders/upload_ticket.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/upload_ticket.py → models.Order | foms/services/orders/upload_ticket.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/upload_ticket.py → models.OrderAttachment | foms/services/orders/upload_ticket.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/upload_ticket.py → models.OrderItemIdentity | foms/services/orders/upload_ticket.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/upload_ticket.py → models.UPLOAD_TICKET_TTL_SECONDS | foms/services/orders/upload_ticket.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/upload_ticket.py → models.UploadTicket | foms/services/orders/upload_ticket.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → datetime_kst.format_datetime_kst | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → models.Order | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_history.py → models.OrderAttachment | foms/services/partners/as_history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → datetime_kst.parse_iso_as_utc | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/as_intake.py → feature_flags.is_item_construction_done_enabled | foms/services/partners/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/calendar_day_orders.py → models.Order | foms/services/partners/calendar_day_orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/calendar_day_orders.py → models.OrderScheduleDate | foms/services/partners/calendar_day_orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/completion.py → models.Order | foms/services/partners/completion.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/completion.py → models.OrderAttachment | foms/services/partners/completion.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/construction_calendar.py → datetime_kst.get_today_kst | foms/services/partners/construction_calendar.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/construction_calendar.py → models.Order | foms/services/partners/construction_calendar.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → erp_policy.create_quest_from_template | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → erp_policy.get_stage | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → models.OrderEvent | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_confirm.py → models.SecurityLog | foms/services/partners/drawing_confirm.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_list_thumbs.py → models.Order | foms/services/partners/drawing_list_thumbs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → erp_policy.STAGE_NAME_TO_CODE | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → erp_policy.create_quest_from_template | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → erp_policy.get_stage | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → models.OrderEvent | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_request.py → models.SecurityLog | foms/services/partners/drawing_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_tab.py → datetime_kst.format_datetime_kst | foms/services/partners/drawing_tab.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_tab.py → datetime_kst.parse_datetime_utc | foms/services/partners/drawing_tab.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/history.py → datetime_kst.format_datetime_kst | foms/services/partners/history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/history.py → datetime_kst.parse_datetime_utc | foms/services/partners/history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/history.py → models.Order | foms/services/partners/history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/history.py → models.OrderEvent | foms/services/partners/history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/history.py → models.User | foms/services/partners/history.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/info_edit.py → datetime_kst.now_kst | foms/services/partners/info_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/info_edit.py → models.Notification | foms/services/partners/info_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/info_edit.py → models.SecurityLog | foms/services/partners/info_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/item_options.py → datetime_kst.now_utc_naive | foms/services/partners/item_options.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/item_options.py → models.OrderItemOption | foms/services/partners/item_options.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/item_options.py → models.PartnerPriceList | foms/services/partners/item_options.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → datetime_kst.now_kst | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → models.Notification | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → models.OrderAttachment | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/items_edit.py → models.SecurityLog | foms/services/partners/items_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/list_view.py → models.Order | foms/services/partners/list_view.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/logo.py → models.PartnerOrg | foms/services/partners/logo.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → models.Order | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → models.OrderAssignment | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → models.PartnerOrg | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → models.SecurityLog | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/manager.py → models.User | foms/services/partners/manager.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/measure_ready.py → datetime_kst.get_today_kst | foms/services/partners/measure_ready.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notices.py → datetime_kst.now_utc_naive | foms/services/partners/notices.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notices.py → models.Notification | foms/services/partners/notices.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notices.py → models.NotificationUserState | foms/services/partners/notices.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notices.py → models.PartnerOrg | foms/services/partners/notices.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notices.py → models.User | foms/services/partners/notices.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notify.py → datetime_kst.now_utc_naive | foms/services/partners/notify.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notify.py → models.Notification | foms/services/partners/notify.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notify.py → models.NotificationPushSubscription | foms/services/partners/notify.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notify.py → models.Order | foms/services/partners/notify.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notify.py → models.User | foms/services/partners/notify.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/notify_listeners.py → models.Order | foms/services/partners/notify_listeners.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_correct.py → datetime_kst.now_utc_naive | foms/services/partners/option_correct.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_correct.py → models.OrderItemOption | foms/services/partners/option_correct.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_correct.py → models.PartnerPriceList | foms/services/partners/option_correct.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_correct.py → models.PartnerStatement | foms/services/partners/option_correct.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_fill.py → datetime_kst.now_utc_naive | foms/services/partners/option_fill.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_fill.py → models.Order | foms/services/partners/option_fill.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_fill.py → models.OrderItemOption | foms/services/partners/option_fill.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_fill.py → models.PartnerOrg | foms/services/partners/option_fill.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/option_fill.py → models.PartnerPriceList | foms/services/partners/option_fill.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → models.Notification | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → models.PartnerOrg | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → models.PartnerStatement | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_delete.py → models.SecurityLog | foms/services/partners/order_delete.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_list.py → datetime_kst.get_today_kst | foms/services/partners/order_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_list.py → models.Order | foms/services/partners/order_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/order_list.py → models.OrderAssignment | foms/services/partners/order_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → datetime_kst.get_today_kst | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → datetime_kst.now_kst | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → models.Notification | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → models.Order | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → models.PartnerOrg | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → models.SecurityLog | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → models.User | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orgs.py → password_policy.WeakPasswordError | foms/services/partners/orgs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orgs.py → password_policy.set_strong_password | foms/services/partners/orgs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orgs.py → models.Order | foms/services/partners/orgs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orgs.py → models.PARTNER_ROLE | foms/services/partners/orgs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orgs.py → models.PartnerOrg | foms/services/partners/orgs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orgs.py → models.User | foms/services/partners/orgs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/payments.py → datetime_kst.now_utc_naive | foms/services/partners/payments.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/payments.py → models.PartnerOrg | foms/services/partners/payments.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/payments.py → models.PartnerPayment | foms/services/partners/payments.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/payments.py → models.PartnerStatement | foms/services/partners/payments.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/price_list.py → models.PartnerOrg | foms/services/partners/price_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/price_list.py → models.PartnerPriceList | foms/services/partners/price_list.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/request_board.py → models.Order | foms/services/partners/request_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → datetime_kst.format_datetime_kst | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → datetime_kst.now_utc_naive | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → datetime_kst.parse_datetime_utc | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → models.Notification | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/revision.py → models.SecurityLog | foms/services/partners/revision.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/schedule_request.py → datetime_kst.now_utc_naive | foms/services/partners/schedule_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/schedule_request.py → models.Notification | foms/services/partners/schedule_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/schedule_request.py → models.Order | foms/services/partners/schedule_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/schedule_request.py → models.OrderFieldChange | foms/services/partners/schedule_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/schedule_request.py → models.OrderScheduleDate | foms/services/partners/schedule_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/schedule_request.py → models.PartnerOrg | foms/services/partners/schedule_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/schedule_request.py → models.User | foms/services/partners/schedule_request.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/shipment_board.py → erp_template_filters.strip_product_w_filter | foms/services/partners/shipment_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/shipment_board.py → models.Order | foms/services/partners/shipment_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/shipment_board.py → models.OrderScheduleDate | foms/services/partners/shipment_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_edits.py → models.PartnerStatement | foms/services/partners/statement_edits.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_partner.py → datetime_kst.format_datetime_kst | foms/services/partners/statement_partner.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_partner.py → datetime_kst.get_today_kst | foms/services/partners/statement_partner.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_partner.py → datetime_kst.now_utc_naive | foms/services/partners/statement_partner.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_partner.py → models.Order | foms/services/partners/statement_partner.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_partner.py → models.PartnerPayment | foms/services/partners/statement_partner.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_partner.py → models.PartnerStatement | foms/services/partners/statement_partner.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_partner.py → models.PartnerStatementQuestion | foms/services/partners/statement_partner.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_partner.py → models.User | foms/services/partners/statement_partner.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_profile.py → models.SystemSetting | foms/services/partners/statement_profile.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_reminder.py → datetime_kst.now_kst | foms/services/partners/statement_reminder.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_reminder.py → models.Notification | foms/services/partners/statement_reminder.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_reminder.py → models.Order | foms/services/partners/statement_reminder.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_reminder.py → models.PartnerPriceList | foms/services/partners/statement_reminder.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_reminder.py → models.PartnerStatement | foms/services/partners/statement_reminder.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_reminder.py → models.SystemSetting | foms/services/partners/statement_reminder.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_view.py → datetime_kst.format_datetime_kst | foms/services/partners/statement_view.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_view.py → models.Order | foms/services/partners/statement_view.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_view.py → models.OrderItemOption | foms/services/partners/statement_view.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_view.py → models.PartnerOrg | foms/services/partners/statement_view.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_view.py → models.PartnerStatement | foms/services/partners/statement_view.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_view.py → models.PartnerStatementQuestion | foms/services/partners/statement_view.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statement_view.py → models.User | foms/services/partners/statement_view.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → datetime_kst.get_today_kst | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → datetime_kst.now_utc_naive | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → models.OrderItemOption | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → models.PartnerOrg | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → models.PartnerPayment | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → models.PartnerPriceList | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/statements.py → models.PartnerStatement | foms/services/partners/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/turn_board.py → datetime_kst.format_datetime_kst | foms/services/partners/turn_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/turn_board.py → datetime_kst.parse_datetime_utc | foms/services/partners/turn_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/turn_board.py → models.Order | foms/services/partners/turn_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/view.py → models.Order | foms/services/partners/view.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/width_presets.py → models.SystemSetting | foms/services/partners/width_presets.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → datetime_kst.format_datetime_kst | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_nodate_rows.py → models.Order | foms/services/production/as_nodate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_production_done.py → datetime_kst.format_datetime_kst | foms/services/production/as_production_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_production_done.py → datetime_kst.parse_iso_as_utc | foms/services/production/as_production_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → erp_display._ensure_dict | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → models.Order | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance.py → models.OrderEvent | foms/services/production/auto_advance.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → erp_display._ensure_dict | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/auto_advance_early.py → models.Order | foms/services/production/auto_advance_early.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/cancel_rows.py → datetime_kst.parse_datetime_utc | foms/services/production/cancel_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_entered_at.py → erp_display._ensure_dict | foms/services/production/change_entered_at.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/change_items.py → models.OrderEvent | foms/services/production/change_items.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → datetime_kst.now_utc_naive | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → erp_display._ensure_dict | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/complete_order.py → models.Order | foms/services/production/complete_order.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → erp_display._ensure_dict | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → models.Order | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_complete.py → models.OrderEvent | foms/services/production/date_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_done_clear.py → erp_display._ensure_dict | foms/services/production/date_done_clear.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_done_clear.py → models.OrderEvent | foms/services/production/date_done_clear.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/date_groups.py → feature_flags.is_production_date_split_enabled | foms/services/production/date_groups.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_board.py → feature_flags.env_bool | foms/services/production/defect_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_board_read.py → freelancer_lists.freelancer_mine_sql_filter | foms/services/production/defect_board_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_board_read.py → datetime_kst.to_utc_naive | foms/services/production/defect_board_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_board_read.py → models.Order | foms/services/production/defect_board_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_board_read.py → models.OrderAttachment | foms/services/production/defect_board_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_board_read.py → models.ProductionDefect | foms/services/production/defect_board_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_write.py → datetime_kst.now_utc_naive | foms/services/production/defect_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_write.py → models.Order | foms/services/production/defect_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_write.py → models.OrderAttachment | foms/services/production/defect_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_write.py → models.OrderEvent | foms/services/production/defect_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_write.py → models.ProductionDefect | foms/services/production/defect_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → datetime_kst.now_utc_naive | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → sidefx_outbox.enqueue_side_effect | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → models.Order | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → models.OrderAttachment | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → models.OrderEvent | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → models.ProductionDrawingNote | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → models.SecurityLog | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_notes_read.py → datetime_kst.md_hm | foms/services/production/drawing_notes_read.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_notes_read.py → models.OrderAttachment | foms/services/production/drawing_notes_read.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_notes_read.py → models.ProductionDrawingNote | foms/services/production/drawing_notes_read.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → erp_display._ensure_dict | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → models.Order | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/factory_complete.py → models.OrderEvent | foms/services/production/factory_complete.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm.py → datetime_kst.get_today_kst | foms/services/production/floor_alarm.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm.py → datetime_kst.now_utc_naive | foms/services/production/floor_alarm.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm.py → feature_flags.env_bool | foms/services/production/floor_alarm.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm.py → models.Notification | foms/services/production/floor_alarm.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm.py → models.NotificationEvent | foms/services/production/floor_alarm.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm.py → models.NotificationEventType | foms/services/production/floor_alarm.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm.py → models.NotificationRecipientSource | foms/services/production/floor_alarm.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm.py → models.NotificationUserState | foms/services/production/floor_alarm.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_reads.py → freelancer_lists.is_list_freelancer | foms/services/production/floor_alarm_reads.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_reads.py → models.Notification | foms/services/production/floor_alarm_reads.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_reads.py → models.NotificationUserState | foms/services/production/floor_alarm_reads.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_reads.py → models.Order | foms/services/production/floor_alarm_reads.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_reads.py → models.User | foms/services/production/floor_alarm_reads.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_timed.py → datetime_kst.now_kst | foms/services/production/floor_alarm_timed.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_timed.py → datetime_kst.to_utc_naive | foms/services/production/floor_alarm_timed.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_timed.py → models.Notification | foms/services/production/floor_alarm_timed.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_timed.py → models.Order | foms/services/production/floor_alarm_timed.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/floor_alarm_timed.py → models.ProductionRun | foms/services/production/floor_alarm_timed.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/home_scope.py → freelancer_lists.is_list_freelancer | foms/services/production/home_scope.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_field.py → models.Order | foms/services/production/inspect_photo_field.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → datetime_kst.now_utc_naive | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → sidefx_outbox.enqueue_side_effect | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → models.Order | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → models.OrderEvent | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → models.ProductionInspectPhoto | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → models.SecurityLog | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → models.ProductionInspectPhoto | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/item_cancel_stop.py → datetime_kst.now_utc_naive | foms/services/production/item_cancel_stop.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/lang.py → feature_flags.env_bool | foms/services/production/lang.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/lang_tabs.py → datetime_kst.get_today_kst | foms/services/production/lang_tabs.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/mark_crew.py → datetime_kst.parse_datetime_utc | foms/services/production/mark_crew.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/mark_crew.py → datetime_kst.to_utc_naive | foms/services/production/mark_crew.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials.py → datetime_kst.now_utc_naive | foms/services/production/materials.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials.py → feature_flags.env_bool | foms/services/production/materials.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials.py → models.Order | foms/services/production/materials.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials.py → models.ProductionMaterial | foms/services/production/materials.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials.py → models.ProductionMaterialNone | foms/services/production/materials.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials.py → models.ProductionMaterialUse | foms/services/production/materials.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → datetime_kst.get_today_kst | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → models.Order | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → models.OrderEvent | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → models.ProductionMaterial | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → models.ProductionMaterialNone | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_stats.py → models.ProductionMaterialUse | foms/services/production/materials_stats.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → datetime_kst.now_utc_naive | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → models.Order | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → models.OrderEvent | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → models.ProductionMaterial | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → models.ProductionMaterialNone | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → models.ProductionMaterialUse | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/materials_write.py → models.SecurityLog | foms/services/production/materials_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/nav_target.py → services.datetime_kst | foms/services/production/nav_target.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → datetime_kst.now_utc_naive | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → models.Order | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → models.OrderEvent | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → models.ProductionPartMark | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_card_carry.py → models.User | foms/services/production/order_card_carry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → datetime_kst.now_utc_naive | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → models.OrderEvent | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/order_write_helpers.py → models.ProductionRun | foms/services/production/order_write_helpers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_access.py → freelancer_lists.is_list_freelancer | foms/services/production/part_access.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board.py → datetime_kst.now_utc_naive | foms/services/production/part_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board_ctx.py → datetime_kst.get_today_kst | foms/services/production/part_board_ctx.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_board_ctx.py → models.ProductionPartMark | foms/services/production/part_board_ctx.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_holders.py → datetime_kst.format_datetime_kst | foms/services/production/part_holders.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_bulk.py → datetime_kst.now_utc_naive | foms/services/production/part_mark_bulk.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_bulk.py → models.Order | foms/services/production/part_mark_bulk.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_bulk.py → models.ProductionPartMark | foms/services/production/part_mark_bulk.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_decide.py → datetime_kst.now_utc_naive | foms/services/production/part_mark_decide.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_rules.py → datetime_kst.format_datetime_kst | foms/services/production/part_mark_rules.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_rules.py → datetime_kst.parse_datetime_utc | foms/services/production/part_mark_rules.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → datetime_kst.now_utc_naive | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → models.Order | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → models.OrderEvent | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → models.ProductionPartMark | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → models.ProductionRun | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → models.SecurityLog | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_mark_write.py → models.User | foms/services/production/part_mark_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_marks_query.py → models.ProductionPartMark | foms/services/production/part_marks_query.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_marks_query.py → models.ProductionRun | foms/services/production/part_marks_query.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_progress.py → feature_flags.pointer_hint | foms/services/production/part_progress.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_receivers.py → models.Order | foms/services/production/part_receivers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_receivers.py → models.ProductionPartMark | foms/services/production/part_receivers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_receivers.py → models.User | foms/services/production/part_receivers.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_screen.py → datetime_kst.to_utc_naive | foms/services/production/part_screen.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_screen.py → models.ProductionPartMark | foms/services/production/part_screen.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_steps_sync.py → datetime_kst.now_utc_naive | foms/services/production/part_steps_sync.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_steps_sync.py → models.OrderEvent | foms/services/production/part_steps_sync.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/part_steps_sync.py → models.ProductionPartMark | foms/services/production/part_steps_sync.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pc_sheet.py → datetime_kst.md_hm | foms/services/production/pc_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pc_sheet.py → datetime_kst.parse_datetime_utc | foms/services/production/pc_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pc_view.py → feature_flags.pointer_hint | foms/services/production/pc_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/pen_record.py → feature_flags.env_bool | foms/services/production/pen_record.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/remake_rows.py → freelancer_lists.freelancer_mine_sql_filter | foms/services/production/remake_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/remake_rows.py → models.Order | foms/services/production/remake_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/remake_rows.py → models.OrderAttachment | foms/services/production/remake_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/request_pen_copy.py → models.OrderAttachment | foms/services/production/request_pen_copy.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/request_pen_copy.py → models.ProductionDrawingNote | foms/services/production/request_pen_copy.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → models.Order | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/revisit_rows.py → models.OrderScheduleDate | foms/services/production/revisit_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/rework_sheets.py → datetime_kst.now_utc_naive | foms/services/production/rework_sheets.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/rework_sheets.py → models.OrderEvent | foms/services/production/rework_sheets.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/rework_sheets.py → models.ProductionPartMark | foms/services/production/rework_sheets.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/separate_rows.py → models.SystemSetting | foms/services/production/separate_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/sheet_parts.py → datetime_kst.md_hm | foms/services/production/sheet_parts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/ship_dates.py → datetime_kst.coerce_date | foms/services/production/ship_dates.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/ship_dates.py → models.Order | foms/services/production/ship_dates.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/ship_dates.py → models.OrderScheduleDate | foms/services/production/ship_dates.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/start_rollback.py → models.OrderEvent | foms/services/production/start_rollback.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/start_run.py → datetime_kst.now_utc_naive | foms/services/production/start_run.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/start_run.py → models.OrderEvent | foms/services/production/start_run.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/start_run.py → models.ProductionRun | foms/services/production/start_run.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/step_expand.py → models.OrderEvent | foms/services/production/step_expand.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/step_expand.py → models.ProductionPartMark | foms/services/production/step_expand.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/uncomplete_pick.py → datetime_kst.now_utc_naive | foms/services/production/uncomplete_pick.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/uncomplete_pick.py → models.OrderEvent | foms/services/production/uncomplete_pick.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/uncomplete_pick.py → models.ProductionPartMark | foms/services/production/uncomplete_pick.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_change_alerts.py → datetime_kst.format_datetime_kst | foms/services/production_change_alerts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_change_alerts.py → datetime_kst.get_today_kst | foms/services/production_change_alerts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_change_alerts.py → erp_display._ensure_dict | foms/services/production_change_alerts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_change_alerts.py → erp_permissions.is_order_related_to_user | foms/services/production_change_alerts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_change_alerts.py → models.Order | foms/services/production_change_alerts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_change_alerts.py → models.OrderEvent | foms/services/production_change_alerts.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → datetime_kst.get_today_kst | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → datetime_kst.parse_datetime_utc | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → erp_display._ensure_dict | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → erp_display._erp_alerts | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → erp_display._erp_get_stage | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → erp_display._erp_has_media | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → erp_display._normalize_date_to_yyyymmdd | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_drawing_gate_display.py → erp_display._ensure_dict | foms/services/production_drawing_gate_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_drawing_gate_display.py → models.OrderAssignment | foms/services/production_drawing_gate_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_drawing_gate_display.py → models.User | foms/services/production_drawing_gate_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_changes.py → datetime_kst.now_utc_naive | foms/services/production_home_changes.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_changes.py → models.User | foms/services/production_home_changes.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_days.py → datetime_kst.get_today_kst | foms/services/production_home_days.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_read_model.py → datetime_kst.get_today_kst | foms/services/production_home_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_home_read_model.py → models.Order | foms/services/production_home_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_read_model.py → erp_permissions.build_mine_sql_filter | foms/services/production_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_read_model.py → erp_permissions.mine_membership_clause | foms/services/production_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_read_model.py → models.Order | foms/services/production_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_read_model.py → models.ProductionRun | foms/services/production_read_model.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → datetime_kst.get_today_kst | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → erp_display._erp_get_stage | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → erp_template_filters.eval_spec_width_mm | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → erp_template_filters.item_spec_w300_value | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → models.Order | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → models.ProductionRun | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/adjust.py → models.SalesCommissionClosing | foms/services/sales_commission/adjust.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/calc.py → erp_display._erp_coerce_item_price_krw | foms/services/sales_commission/calc.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/calc.py → erp_display.erp_payment_amount_from_structured | foms/services/sales_commission/calc.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/calc.py → erp_display.erp_shipping_price_from_structured | foms/services/sales_commission/calc.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/closing.py → datetime_kst.format_datetime_kst | foms/services/sales_commission/closing.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/closing.py → datetime_kst.get_today_kst | foms/services/sales_commission/closing.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/closing.py → datetime_kst.now_utc_naive | foms/services/sales_commission/closing.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/closing.py → models.SalesCommissionClosing | foms/services/sales_commission/closing.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/closing.py → models.SecurityLog | foms/services/sales_commission/closing.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/deduction_notify.py → models.Notification | foms/services/sales_commission/deduction_notify.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/deduction_notify.py → models.Order | foms/services/sales_commission/deduction_notify.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/deduction_notify.py → models.User | foms/services/sales_commission/deduction_notify.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/link_hook.py → db.engine | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/link_hook.py → models.Notification | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/link_hook.py → models.Order | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/link_hook.py → models.OrderFreelancerLink | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/link_hook.py → models.User | foms/services/sales_commission/link_hook.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/links.py → datetime_kst.format_datetime_kst | foms/services/sales_commission/links.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/links.py → models.Order | foms/services/sales_commission/links.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/links.py → models.OrderEvent | foms/services/sales_commission/links.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/links.py → models.OrderFreelancerLink | foms/services/sales_commission/links.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → datetime_kst.format_datetime_kst | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → erp_display._ensure_dict | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → models.ExternalOrderLink | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → models.Order | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → models.OrderFieldChange | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → models.SalesCommissionClosing | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/read_model.py → models.SalesCommissionInput | foms/services/sales_commission/read_model.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/settings.py → datetime_kst.now_kst | foms/services/sales_commission/settings.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/settings.py → models.SalesCommissionClosing | foms/services/sales_commission/settings.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/settings.py → models.SystemSetting | foms/services/sales_commission/settings.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/settings.py → models.User | foms/services/sales_commission/settings.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → erp_display._erp_coerce_item_price_krw | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → models.Order | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/schedule_recommendations.py → ept_b7_profile.phase | foms/services/schedule_recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/schedule_recommendations.py → datetime_kst.get_today_kst | foms/services/schedule_recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/schedule_recommendations.py → erp_display.normalize_manager_name | foms/services/schedule_recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/schedule_recommendations.py → models.Order | foms/services/schedule_recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/schedule_recommendations.py → models.OrderScheduleDate | foms/services/schedule_recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/account_requests.py → datetime_kst.now_utc_naive | foms/services/security/account_requests.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/account_requests.py → models.Notification | foms/services/security/account_requests.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/account_requests.py → models.PasswordResetRequest | foms/services/security/account_requests.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/account_requests.py → models.User | foms/services/security/account_requests.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/create_flag.py → datetime_kst.now_utc_naive | foms/services/security/channel_order/create_flag.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/create_flag.py → models.ChannelCreateFlag | foms/services/security/channel_order/create_flag.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/create_flag.py → models.ChannelInboundEventLog | foms/services/security/channel_order/create_flag.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/creation.py → datetime_kst.get_today_kst | foms/services/security/channel_order/creation.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/creation.py → datetime_kst.now_utc_naive | foms/services/security/channel_order/creation.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/creation.py → models.ChannelInboundEventLog | foms/services/security/channel_order/creation.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/creation.py → models.Order | foms/services/security/channel_order/creation.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/creation.py → models.User | foms/services/security/channel_order/creation.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/crypto.py → crypto.lp | foms/services/security/channel_order/crypto.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/key_state.py → datetime_kst.now_utc_naive | foms/services/security/channel_order/key_state.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/key_state.py → models.ChannelInboundEventLog | foms/services/security/channel_order/key_state.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/key_state.py → models.ChannelInboundKeyState | foms/services/security/channel_order/key_state.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/receipt_ops.py → datetime_kst.now_utc_naive | foms/services/security/channel_order/receipt_ops.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/receipt_ops.py → models.ChannelInboundEventLog | foms/services/security/channel_order/receipt_ops.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/state_ops.py → datetime_kst.now_utc_naive | foms/services/security/channel_order/state_ops.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/state_ops.py → models.ChannelInboundKeyState | foms/services/security/channel_order/state_ops.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/worker.py → datetime_kst.now_utc_naive | foms/services/security/channel_order/worker.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/worker.py → sidefx_worker.backoff_seconds | foms/services/security/channel_order/worker.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/worker.py → models.ChannelInboundEventLog | foms/services/security/channel_order/worker.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/channel_order/worker.py → models.ChannelInboundWorkerHeartbeat | foms/services/security/channel_order/worker.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/ops_approval.py → datetime_kst.now_utc_naive | foms/services/security/ops_approval.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/ops_approval.py → security.ops_control_root | foms/services/security/ops_approval.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/ops_approval.py → models.OpsApprovalRequest | foms/services/security/ops_approval.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/ops_approval.py → models.OpsApprovalTargetAudit | foms/services/security/ops_approval.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/ops_approval.py → models.SecurityPrincipalVersion | foms/services/security/ops_approval.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/ops_approval.py → models.User | foms/services/security/ops_approval.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security/ops_approval_consume.py → models.OpsApprovalRequest | foms/services/security/ops_approval_consume.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security_log_writer.py → db.get_db | foms/services/security_log_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/security_log_writer.py → models.SecurityLog | foms/services/security_log_writer.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → datetime_kst.get_today_kst | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → erp_display._ensure_dict | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → erp_display.erp_deposit_amount_from_structured | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → erp_display.erp_shipping_price_from_structured | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → models.ExternalOrderLink | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → models.Order | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → datetime_kst.get_today_kst | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → datetime_kst.now_utc_naive | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → datetime_kst.to_utc_naive | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → erp_display._ensure_dict | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → erp_display.erp_shipping_price_from_structured | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → models.NaverSettleCase | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → models.NaverSettleCommission | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → models.NaverSettleDaily | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → models.NaverSettleSyncRun | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → models.NaverVatCase | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → models.NaverVatDaily | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → models.Order | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → models.SystemSetting | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_access.py → auth.ACCOUNTING_TEAM | foms/services/settlement_channel_access.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_access.py → auth.is_accounting_or_admin | foms/services/settlement_channel_access.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → models.NaverSettleCase | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → models.NaverSettleCommission | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → models.NaverSettleDaily | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → models.NaverVatCase | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → models.NaverVatDaily | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_deduction_service.py → datetime_kst.now_kst | foms/services/settlement_deduction_service.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_deduction_service.py → erp_display._ensure_dict | foms/services/settlement_deduction_service.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_deduction_service.py → erp_policy.ORDER_SETTLEMENT_ALERT_TARGET_STATUSES | foms/services/settlement_deduction_service.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_deduction_service.py → models.Order | foms/services/settlement_deduction_service.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_deduction_service.py → models.OrderEvent | foms/services/settlement_deduction_service.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_deduction_service.py → models.SecurityLog | foms/services/settlement_deduction_service.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_deduction_service.py → models.User | foms/services/settlement_deduction_service.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_products.py → datetime_kst.get_today_kst | foms/services/settlement_products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_products.py → erp_display._ensure_dict | foms/services/settlement_products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_products.py → erp_display._erp_coerce_item_price_krw | foms/services/settlement_products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_products.py → erp_display.erp_shipping_price_from_structured | foms/services/settlement_products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_products.py → models.Order | foms/services/settlement_products.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → datetime_kst.get_today_kst | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → erp_display._ensure_dict | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → erp_display.erp_deposit_amount_from_structured | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → erp_display.erp_shipping_price_from_structured | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → models.ExternalOrderLink | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → models.NaverSettleCase | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → models.Order | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_source.py → jsonb_projection.json_object_absent | foms/services/settlement_source.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_source.py → jsonb_projection.jsonb_key_order | foms/services/settlement_source.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_source.py → jsonb_projection.supports_sql_projection | foms/services/settlement_source.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_source.py → models.Order | foms/services/settlement_source.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/share_consult.py → base_url.get_base_url | foms/services/share_consult.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/share_consult.py → services.channel_client | foms/services/share_consult.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/share_consult.py → services.kakao_alimtalk | foms/services/share_consult.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/share_consult.py → services.order_share | foms/services/share_consult.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/share_consult.py → datetime_kst.now_utc_naive | foms/services/share_consult.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/share_consult.py → models.Order | foms/services/share_consult.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/share_consult.py → models.OrderEvent | foms/services/share_consult.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/share_consult.py → models.OrderShareToken | foms/services/share_consult.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → datetime_kst.now_utc_naive | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → models.InstallationWorker | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → models.Order | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation.py → models.OrderEvent | foms/services/shipment/as_recommendation.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_commit.py → services.shipment_as_recommendation_cache | foms/services/shipment/as_recommendation_commit.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_commit.py → common.dashboard_cache | foms/services/shipment/as_recommendation_commit.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_commit.py → datetime_kst.now_utc_naive | foms/services/shipment/as_recommendation_commit.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_commit.py → models.Order | foms/services/shipment/as_recommendation_commit.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_commit.py → models.SecurityLog | foms/services/shipment/as_recommendation_commit.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_parts.py → models.Order | foms/services/shipment/as_recommendation_parts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_sync.py → datetime_kst.now_utc_naive | foms/services/shipment/as_recommendation_sync.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_sync.py → models.Order | foms/services/shipment/as_recommendation_sync.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/as_recommendation_sync.py → models.SecurityLog | foms/services/shipment/as_recommendation_sync.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/balance_badge.py → freelancer_lists.is_list_freelancer | foms/services/shipment/balance_badge.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/balance_badge.py → erp_display._ensure_dict | foms/services/shipment/balance_badge.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/balance_badge.py → erp_template_filters.payment_confirmed_bool | foms/services/shipment/balance_badge.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_lines.py → erp_template_filters.item_spec_w300_value | foms/services/shipment/item_lines.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_lines.py → erp_template_filters.strip_product_w_filter | foms/services/shipment/item_lines.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_load.py → datetime_kst.now_kst | foms/services/shipment/item_load.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_load.py → erp_template_filters.item_spec_w300_display | foms/services/shipment/item_load.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/item_load.py → erp_template_filters.strip_product_w_filter | foms/services/shipment/item_load.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/orderer_logos.py → datetime_kst.now_utc_naive | foms/services/shipment/orderer_logos.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/orderer_logos.py → models.SystemSetting | foms/services/shipment/orderer_logos.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_entry.py → db.get_db | foms/services/shipment/packing_entry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_entry.py → models.Order | foms/services/shipment/packing_entry.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/packing_factory.py → datetime_kst.parse_iso_as_utc | foms/services/shipment/packing_factory.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/phone_rows.py → erp_permissions.is_order_related_to_user | foms/services/shipment/phone_rows.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/phone_rows.py → erp_template_filters.strip_product_w_filter | foms/services/shipment/phone_rows.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → datetime_kst.coerce_date | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/readiness.py → datetime_kst.format_datetime_kst | foms/services/shipment/readiness.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/remake_board.py → models.Order | foms/services/shipment/remake_board.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/separate_day_counts.py → models.Order | foms/services/shipment/separate_day_counts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/separate_day_counts.py → models.OrderScheduleDate | foms/services/shipment/separate_day_counts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/separate_install.py → erp_template_filters.item_spec_w300_value | foms/services/shipment/separate_install.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/ship_list_download.py → erp_template_filters.format_phone_no_prefix | foms/services/shipment/ship_list_download.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment/writer.py → datetime_kst.now_utc_naive | foms/services/shipment/writer.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_as_recommendation_cache.py → models.Order | foms/services/shipment_as_recommendation_cache.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_change_alerts.py → erp_display._ensure_dict | foms/services/shipment_change_alerts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_change_alerts.py → erp_display._normalize_date_to_yyyymmdd | foms/services/shipment_change_alerts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_change_alerts.py → models.Order | foms/services/shipment_change_alerts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_change_alerts.py → models.OrderEvent | foms/services/shipment_change_alerts.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → erp_display._ensure_dict | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_display.py → erp_display.manager_display_name | foms/services/shipment_dashboard_display.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_filters.py → erp_mine_filter.erp_mine_only_for_construction | foms/services/shipment_dashboard_filters.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_helpers.py → erp_template_filters.item_spec_w300_value | foms/services/shipment_dashboard_helpers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_dashboard_helpers.py → models.Order | foms/services/shipment_dashboard_helpers.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_reference.py → datetime_kst.now_utc_naive | foms/services/shipment_reference.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_reference.py → models.SecurityLog | foms/services/shipment_reference.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_reference.py → models.SystemSetting | foms/services/shipment_reference.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_reference.py → models.SystemSettingReceipt | foms/services/shipment_reference.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/storage.py → railway_env.is_railway | foms/services/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/storage_delete_handler.py → models.DomainSideEffectOutbox | foms/services/storage_delete_handler.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/storage_delete_handler.py → models.Order | foms/services/storage_delete_handler.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/upload_cleanup.py → datetime_kst.now_utc_naive | foms/services/upload_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/upload_cleanup.py → sidefx_outbox.enqueue_side_effect | foms/services/upload_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/upload_cleanup.py → models.OrderItemIdentity | foms/services/upload_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/upload_cleanup.py → models.UploadDraft | foms/services/upload_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/upload_cleanup.py → models.UploadTicket | foms/services/upload_cleanup.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_activity.py → db.engine | foms/services/user_activity.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_activity.py → datetime_kst.now_utc_naive | foms/services/user_activity.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_activity.py → models.User | foms/services/user_activity.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → table_version_counter.mark_tables_dirty | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → password_policy.set_strong_password | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.AccessLog | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.AddressLearningRequest | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.AuthRateKeyState | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.ChannelCreateFlag | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.ChannelInboundKeyState | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.ChannelManagerLink | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.FeatureCutoverMarker | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.InstallationWorker | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.Notification | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.NotificationEvent | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.NotificationPushSubscription | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.NotificationUserState | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.OpsApprovalRequest | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.OrderAssignment | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.OrderAttachment | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.OrderEstimate | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.OrderEvent | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.OrderInstallationAssignment | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.OrderMutationReceipt | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.OrderTask | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.SecurityLog | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.SecurityPrincipalVersion | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.SecuritySigningState | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.SystemSettingReceipt | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.UploadDraft | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/user_deletion.py → models.WDCLinkRuntimeState | foms/services/user_deletion.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/wdcalculator/catalog.py → wdcalculator_db.wd_calculator_engine | foms/services/wdcalculator/catalog.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/wdcalculator/catalog.py → wdcalculator_models.WDCalculatorProductSettings | foms/services/wdcalculator/catalog.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/wdcalculator/freelancer_estimates.py → db.get_db | foms/services/wdcalculator/freelancer_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/wdcalculator/freelancer_estimates.py → freelancer_lists.freelancer_mine_sql_filter | foms/services/wdcalculator/freelancer_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/wdcalculator/freelancer_estimates.py → freelancer_lists.freelancer_order_ids | foms/services/wdcalculator/freelancer_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/wdcalculator/freelancer_estimates.py → freelancer_scope.FREELANCER_ORDER_NOT_FOUND_MSG | foms/services/wdcalculator/freelancer_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/wdcalculator/freelancer_estimates.py → freelancer_scope.is_freelancer_user | foms/services/wdcalculator/freelancer_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/wdcalculator/freelancer_estimates.py → wdcalculator_models.EstimateOrderMatch | foms/services/wdcalculator/freelancer_estimates.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/__init__.py → foms | foms/web/admin/__init__.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → db.get_db | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → datetime_kst.format_datetime_kst | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → datetime_kst.now_utc_naive | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → auth.login_required | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → auth.role_required | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → models.DomainSideEffectOutbox | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → models.Order | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → models.OrderEvent | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/alimtalk_failures.py → models.User | foms/web/admin/alimtalk_failures.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/area_switches.py → db.get_db | foms/web/admin/area_switches.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/area_switches.py → platform.area_switch | foms/web/admin/area_switches.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/area_switches.py → auth.log_access | foms/web/admin/area_switches.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/area_switches.py → auth.login_required | foms/web/admin/area_switches.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/area_switches.py → auth.role_required | foms/web/admin/area_switches.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/audit.py → db.get_db | foms/web/admin/audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/audit.py → datetime_kst.to_utc_naive | foms/web/admin/audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/audit.py → auth.login_required | foms/web/admin/audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/audit.py → auth.role_required | foms/web/admin/audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/audit.py → models.AccessLog | foms/web/admin/audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/audit.py → models.Order | foms/web/admin/audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/audit.py → models.OrderFieldChange | foms/web/admin/audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/audit.py → models.SecurityLog | foms/web/admin/audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/audit.py → models.User | foms/web/admin/audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/backup_status.py → db.get_db | foms/web/admin/backup_status.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/backup_status.py → auth.login_required | foms/web/admin/backup_status.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/backup_status.py → auth.role_required | foms/web/admin/backup_status.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/backup_status.py → models.SecurityLog | foms/web/admin/backup_status.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/cs_agent.py → db.get_db | foms/web/admin/cs_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/cs_agent.py → datetime_kst.now_kst | foms/web/admin/cs_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/cs_agent.py → auth.login_required | foms/web/admin/cs_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/cs_agent.py → auth.role_required | foms/web/admin/cs_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → db.get_db | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → freelancer_scope.is_freelancer_user | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → ept_b7_profile.phase | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → datetime_kst.format_datetime_kst | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → datetime_kst.get_today_kst | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → datetime_kst.now_kst | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → datetime_kst.now_utc_naive | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → feature_flags.is_naver_bulk_dispatch_enabled | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → feature_flags.is_naver_cancel_approve_enabled | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → feature_flags.is_naver_partial_claim_enabled | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → feature_flags.is_naver_return_approve_enabled | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → feature_flags.is_naver_return_reject_enabled | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → feature_flags.is_naver_workbench_enabled | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → auth.log_access | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → auth.login_required | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → auth.role_required | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → models.ExternalOrderLink | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → models.Order | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → models.OrderAssignment | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → models.OrderEvent | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → models.OrderFreelancerLink | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_ingest.py → models.User | foms/web/admin/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_list_snapshot.py → jsonb_projection.json_object_absent | foms/web/admin/naver_list_snapshot.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_list_snapshot.py → jsonb_projection.jsonb_key_order | foms/web/admin/naver_list_snapshot.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_list_snapshot.py → jsonb_projection.supports_sql_projection | foms/web/admin/naver_list_snapshot.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/naver_list_snapshot.py → models.ExternalOrderLink | foms/web/admin/naver_list_snapshot.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/notices.py → db.get_db | foms/web/admin/notices.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/notices.py → datetime_kst.format_datetime_kst | foms/web/admin/notices.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/notices.py → auth.login_required | foms/web/admin/notices.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/notices.py → auth.role_required | foms/web/admin/notices.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/notices.py → models.Notice | foms/web/admin/notices.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/ops_approvals.py → db.get_db | foms/web/admin/ops_approvals.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/ops_approvals.py → datetime_kst.now_utc_naive | foms/web/admin/ops_approvals.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/ops_approvals.py → auth.log_access | foms/web/admin/ops_approvals.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/ops_approvals.py → auth.login_required | foms/web/admin/ops_approvals.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/ops_approvals.py → auth.role_required | foms/web/admin/ops_approvals.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/ops_approvals.py → models.OpsApprovalRequest | foms/web/admin/ops_approvals.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/partners.py → db.get_db | foms/web/admin/partners.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/partners.py → auth.log_access | foms/web/admin/partners.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/partners.py → auth.login_required | foms/web/admin/partners.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/partners.py → auth.role_required | foms/web/admin/partners.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/partners.py → models.PartnerOrg | foms/web/admin/partners.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/routes.py → db.get_db | foms/web/admin/routes.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/routes.py → auth.get_user_by_id | foms/web/admin/routes.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/routes.py → auth.log_access | foms/web/admin/routes.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/routes.py → auth.login_required | foms/web/admin/routes.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/routes.py → auth.role_required | foms/web/admin/routes.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/routes.py → models.User | foms/web/admin/routes.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sales_freelancers.py → auth.login_required | foms/web/admin/sales_freelancers.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sent_unregistered_drafts.py → db.get_db | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sent_unregistered_drafts.py → datetime_kst.format_datetime_kst | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sent_unregistered_drafts.py → auth.log_access | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sent_unregistered_drafts.py → auth.login_required | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sent_unregistered_drafts.py → auth.role_required | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sent_unregistered_drafts.py → models.OrderDraft | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/sent_unregistered_drafts.py → models.User | foms/web/admin/sent_unregistered_drafts.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/storage.py → db.get_db | foms/web/admin/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/storage.py → auth.get_user_by_id | foms/web/admin/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/storage.py → auth.log_access | foms/web/admin/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/storage.py → auth.login_required | foms/web/admin/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/storage.py → models.Order | foms/web/admin/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/storage.py → models.OrderEvent | foms/web/admin/storage.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/brain.py → db.get_db | foms/web/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/brain.py → services.graft_flags | foms/web/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/brain.py → datetime_kst.format_datetime_kst | foms/web/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/brain.py → datetime_kst.get_today_kst | foms/web/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/brain.py → datetime_kst.now_utc_naive | foms/web/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/brain.py → auth.login_required | foms/web/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → db.get_db | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → freelancer_lists.is_list_freelancer | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → ept_b7_profile.phase | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → datetime_kst.get_today_kst | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_display._ensure_dict | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_display._erp_alerts | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_display._erp_get_stage | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_display._erp_has_media | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_display.self_measurement_four_checks_done | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_permissions.build_mine_sql_filter | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_permissions.can_act_construction | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_permissions.can_edit_erp | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_permissions.is_order_related_to_user | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_permissions.mine_membership_clause | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → erp_policy.STAGE_LABELS | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → feature_flags.is_mobile_v2_shell | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → feature_flags.resolve_shell_variant_cached | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → feature_flags.wants_coarse_pointer_surfaces | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → feature_flags.wants_wide_only_surfaces | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → feature_flags.wants_wide_viewport_surfaces | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → auth.login_required | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/construction/dashboard.py → models.Order | foms/web/construction/dashboard.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → db.get_db | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → ept_b7_profile.phase | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_mine_filter.erp_mine_only_from_request | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_display._ensure_dict | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_display._normalize_for_search | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_display.apply_erp_display_fields_to_orders | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_display.get_today_kst | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_permissions.build_mine_sql_filter | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_permissions.can_edit_erp | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → erp_permissions.mine_membership_clause | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → feature_flags.is_mobile_v2_shell | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → feature_flags.resolve_shell_variant_cached | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → auth.login_required | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → models.Order | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → models.OrderAttachment | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → db.get_db | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → erp_display.apply_erp_display_fields_to_orders | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → erp_display.get_today_kst | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → feature_flags.is_mobile_v2_shell | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → feature_flags.resolve_shell_variant_cached | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → auth.login_required | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → models.Order | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → models.OrderAttachment | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → db.get_db | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → erp_mine_filter.erp_mine_only_for_construction | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → datetime_kst.get_today_kst | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → erp_display._ensure_dict | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → erp_display.erp_deposit_amount_from_structured | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → erp_display.erp_shipping_price_from_structured | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → erp_permissions.can_view_order_amounts | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → erp_permissions.is_order_related_to_user | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → auth.login_required | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → models.Order | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → models.OrderAttachment | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/partner_statements.py → db.get_db | foms/web/cs/partner_statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/partner_statements.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/cs/partner_statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/partner_statements.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/cs/partner_statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/partner_statements.py → auth.login_required | foms/web/cs/partner_statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/partner_statements.py → models.Order | foms/web/cs/partner_statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/partner_statements.py → models.PartnerOrg | foms/web/cs/partner_statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/partner_statements.py → models.PartnerStatement | foms/web/cs/partner_statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/settlement_dashboard.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/cs/settlement_dashboard.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/settlement_dashboard.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/cs/settlement_dashboard.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/settlement_dashboard.py → auth.login_required | foms/web/cs/settlement_dashboard.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs_agent_send.py → db.get_db | foms/web/cs_agent_send.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs_agent_send.py → datetime_kst.now_kst | foms/web/cs_agent_send.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs_agent_send.py → auth.login_required | foms/web/cs_agent_send.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs_draft_wam.py → db.get_db | foms/web/cs_draft_wam.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/agent_note.py → db.get_db | foms/web/drawing/agent_note.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/agent_note.py → services.drawing_agent_notes | foms/web/drawing/agent_note.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/agent_note.py → auth.login_required | foms/web/drawing/agent_note.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/tablet_sheet.py → db.get_db | foms/web/drawing/tablet_sheet.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/tablet_sheet.py → erp_display._ensure_dict | foms/web/drawing/tablet_sheet.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/tablet_sheet.py → erp_policy.has_pending_unchecked_drawing_revision_requests | foms/web/drawing/tablet_sheet.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/tablet_sheet.py → auth.login_required | foms/web/drawing/tablet_sheet.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/tablet_sheet.py → models.Order | foms/web/drawing/tablet_sheet.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/wizard.py → db.get_db | foms/web/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/wizard.py → erp_display._ensure_dict | foms/web/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/wizard.py → erp_policy.is_drawing_workbench_participant | foms/web/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/wizard.py → auth.login_required | foms/web/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/wizard.py → models.Order | foms/web/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → db.get_db | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → freelancer_lists.is_list_freelancer | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → ept_b7_profile.record_phase | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_mine_filter.erp_mine_only_from_request | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → datetime_kst.format_datetime_kst | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → datetime_kst.get_today_kst | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → datetime_kst.parse_datetime_utc | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_display._can_modify_sales_domain | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_display._drawing_next_action_text | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_display._drawing_status_label | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_display._ensure_dict | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_display._erp_alerts | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_display._erp_get_stage | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_display._normalize_date_to_yyyymmdd | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_permissions.build_mine_sql_filter | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_permissions.can_edit_erp | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_permissions.is_order_related_to_user | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_permissions.mine_membership_clause | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_permissions.resolve_mine_scope_for_user | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_policy.STAGE_NAME_TO_CODE | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_policy.can_transfer_drawing | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_policy.get_assignee_ids | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_policy.has_pending_unchecked_drawing_revision_requests | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → erp_policy.is_drawing_workbench_participant | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → feature_flags.is_mobile_v2_shell | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → feature_flags.resolve_shell_variant_cached | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → auth.login_required | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → models.Order | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → models.OrderAttachment | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → models.User | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → datetime_kst.format_datetime_kst | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → datetime_kst.get_today_kst | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → erp_permissions.is_order_related_to_user | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → feature_flags.is_drawing_board_b4_enabled | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → feature_flags.wants_desktop_queue_surfaces | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → feature_flags.wants_wide_viewport_surfaces | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → models.Order | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench_board.py → models.OrderAttachment | foms/web/drawing/workbench_board.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/installer_pay.py → db.get_db | foms/web/installer_pay.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/installer_pay.py → services.datetime_kst | foms/web/installer_pay.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/installer_pay.py → datetime_kst.format_datetime_kst | foms/web/installer_pay.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/installer_pay.py → auth.login_required | foms/web/installer_pay.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → db.get_db | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → freelancer_lists.is_list_freelancer | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → freelancer_lists.list_user_visibility_fingerprint | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → ept_b7_profile.phase | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_mine_filter.erp_mine_only_from_request | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_display._ensure_dict | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_display._erp_get_stage | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_display._normalize_date_to_yyyymmdd | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_display.apply_erp_display_fields_to_orders | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_display.get_today_kst | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_display.normalize_manager_name | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_display.self_measurement_four_checks_done | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_permissions.build_mine_sql_filter | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_permissions.can_edit_erp | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → erp_permissions.mine_membership_clause | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → feature_flags.is_mobile_v2_shell | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → feature_flags.is_naver_bulk_dispatch_enabled | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → feature_flags.resolve_shell_variant_cached | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → feature_flags.wants_mobile_width_surfaces | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → feature_flags.wants_wide_viewport_surfaces | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → auth.login_required | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → models.Order | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → models.OrderScheduleDate | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notices.py → db.get_db | foms/web/notices.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notices.py → auth.login_required | foms/web/notices.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → db.get_db | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → datetime_kst.now_utc_naive | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → erp_display._ensure_dict | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → auth.login_required | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → models.Notification | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → models.NotificationEventType | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → models.NotificationUserState | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/notification_open.py → models.Order | foms/web/notification_open.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → db.get_db | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → models.ErpActionProposal | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → services.graft_flags | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → freelancer_lists.freelancer_mine_sql_filter | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → freelancer_lists.is_list_freelancer | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → ept_b7_profile.phase | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_mine_filter.erp_tower_mine_from_request | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_shell_http.shell_marker_args | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_display._ensure_dict | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_display._erp_alerts | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_display._erp_get_stage | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_display._erp_has_media | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_display.get_today_kst | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_permissions.can_edit_construction_schedule | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_permissions.can_edit_erp | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_permissions.can_view_order_amounts | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_policy.STAGE_LABELS | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_policy.STAGE_NAME_TO_CODE | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → erp_policy.recommend_owner_team | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → feature_flags.env_bool_or_mobile_v2 | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → feature_flags.is_mobile_v2_shell | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → feature_flags.resolve_shell_variant_cached | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → feature_flags.wants_mobile_width_surfaces | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → feature_flags.wants_wide_viewport_surfaces | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → feature_flags.wizard_new_order_enabled | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → foms_split_view.build_split_master_cards | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → foms_split_view.build_split_side_items | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → seoul_daily_weather.weather_version | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → auth.log_access | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → auth.login_required | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → auth.role_required | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/dashboard.py → models.Order | foms/web/orders/dashboard.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → db.get_db | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → erp_display._ensure_dict | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → erp_permissions.can_edit_construction_schedule | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → erp_permissions.can_edit_erp | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → auth.get_request_user | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → auth.get_user_by_id | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → auth.log_access | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → auth.login_required | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → auth.role_required | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → models.Order | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → db.get_db | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → freelancer_lists.freelancer_mine_sql_filter | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → freelancer_lists.is_list_freelancer | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_mine_filter.erp_mine_only_for_construction | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_navigation_contract.ERP_SHELL_FRAGMENT_QUERY_PARAM | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_shell_http.shell_marker_args | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → fragment_revalidation.RELEASE_ID | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → fragment_revalidation.SHADOW_HEADER | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → fragment_revalidation.SHADOW_RELEASE_HEADER | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → fragment_revalidation.build_fragment_version_key | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → fragment_revalidation.is_shadow_revalidation_enabled | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → fragment_revalidation.record_shadow_observation | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → menu_choice.team_defaults_fingerprint | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_display._ensure_dict | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_display._erp_get_stage | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_display.apply_erp_display_fields | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_display.erp_deposit_amount_from_structured | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_display.erp_shipping_price_from_structured | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_permissions.build_mine_sql_filter | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_permissions.can_edit_erp | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_permissions.is_order_related_to_user | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → erp_permissions.mine_membership_clause | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → auth.login_required | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → models.Order | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → db.get_db | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → datetime_kst.get_today_kst | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → datetime_kst.now_kst | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → datetime_kst.now_utc_naive | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → erp_display.erp_deposit_amount_from_structured | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → erp_display.manager_display_name | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → feature_flags.should_render_new_order_wizard | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → gnav_contract.gnav_orders_layout_parent | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → gnav_contract.wants_gnav_fragment | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → post_auth_navigation._is_production_home_user_id | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → post_auth_navigation.production_home_url | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → post_auth_navigation.redirect_to_authenticated_home | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → post_auth_navigation.should_use_erp_mobile_home | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → auth.get_request_user | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → auth.get_user_by_id | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → auth.log_access | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → auth.login_required | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → auth.role_required | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → models.Order | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → models.User | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → db.get_db | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → erp_display._ensure_dict | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → erp_display.apply_erp_display_fields | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → gnav_contract.gnav_orders_layout_parent | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → gnav_contract.wants_gnav_fragment | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → auth.get_user_by_id | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → auth.log_access | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → auth.login_required | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → auth.role_required | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/trash.py → models.Order | foms/web/orders/trash.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → db.get_db | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → datetime_kst.format_datetime_kst | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → datetime_kst.get_today_kst | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → models.Order | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → models.OrderAttachment | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → models.PartnerOrg | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/statements.py → db.get_db | foms/web/partner/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/statements.py → models.Order | foms/web/partner/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/statements.py → models.PartnerOrg | foms/web/partner/statements.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/__init__.py → foms | foms/web/production/__init__.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → db.get_db | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → datetime_kst.get_today_kst | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → feature_flags.wants_wide_only_surfaces | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → feature_flags.wants_wide_viewport_surfaces | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → auth.login_required | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home.py → models.Order | foms/web/production/home.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home_flow.py → datetime_kst.to_utc_naive | foms/web/production/home_flow.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home_flow.py → feature_flags.is_mobile_v2_shell | foms/web/production/home_flow.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home_flow.py → feature_flags.resolve_shell_variant_cached | foms/web/production/home_flow.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home_flow.py → feature_flags.wants_coarse_pointer_surfaces | foms/web/production/home_flow.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/home_flow.py → feature_flags.wants_wide_only_surfaces | foms/web/production/home_flow.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/materials_page.py → auth.login_required | foms/web/production/materials_page.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → db.get_db | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → auth.login_required | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → models.Order | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/sales_commission.py → db.get_db | foms/web/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/sales_commission.py → freelancer_menu.freelancer_menu_items | foms/web/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/sales_commission.py → datetime_kst.get_today_kst | foms/web/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/sales_commission.py → auth.login_required | foms/web/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/sales_commission.py → models.Order | foms/web/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/sales_commission.py → models.SalesCommissionClosing | foms/web/sales_commission.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → db.get_db | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → freelancer_lists.freelancer_mine_sql_filter | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → freelancer_lists.is_list_freelancer | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → freelancer_lists.list_user_visibility_fingerprint | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → ept_b7_profile.apply_ept_b7_render_headers | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → erp_shell_http.apply_erp_shell_fragment_headers | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → erp_shell_http.wants_erp_shell_tab_body | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → erp_display._ensure_dict | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → erp_display.apply_erp_display_fields_to_orders | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → erp_display.get_today_kst | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → erp_permissions.can_edit_construction_schedule | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → erp_permissions.can_edit_erp | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → erp_permissions.can_edit_shipment | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → erp_permissions.is_order_related_to_user | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → feature_flags.is_mobile_v2_shell | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → feature_flags.resolve_shell_variant_cached | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → feature_flags.wants_mobile_width_surfaces | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → feature_flags.wants_wide_viewport_surfaces | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → auth.login_required | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → models.Order | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → models.OrderScheduleDate | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → freelancer_lists.is_list_freelancer | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → erp_display._ensure_dict | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → erp_permissions.can_edit_shipment | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → erp_template_filters.strip_product_w_filter | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_view.py → erp_permissions.is_order_related_to_user | foms/web/shipment/phone_view.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_view.py → models.Order | foms/web/shipment/phone_view.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_view.py → models.OrderScheduleDate | foms/web/shipment/phone_view.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/ai_staff_sweep.py → db_url_resolver.sqlalchemy_url | tools/cron/ai_staff_sweep.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/ai_staff_sweep.py → graft_flags.enabled_global | tools/cron/ai_staff_sweep.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/auto_advance_production.py → foms | tools/cron/auto_advance_production.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/auto_advance_production.py → datetime_kst.get_today_kst | tools/cron/auto_advance_production.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/auto_advance_production.py → models.User | tools/cron/auto_advance_production.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/auto_complete_past_construction.py → db_url_resolver._strip_postgres_driver | tools/cron/auto_complete_past_construction.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/brain_chat_gaps.py → datetime_kst.now_kst | tools/cron/brain_chat_gaps.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/brain_embed.py → datetime_kst.now_kst | tools/cron/brain_embed.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/cleanup_order_drafts.py → datetime_kst.now_utc_naive | tools/cron/cleanup_order_drafts.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/cleanup_order_drafts.py → db_url_resolver.sqlalchemy_url | tools/cron/cleanup_order_drafts.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/drawing_agent_note.py → services.drawing_agent_notes | tools/cron/drawing_agent_note.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/drawing_agent_note.py → datetime_kst.now_utc_naive | tools/cron/drawing_agent_note.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/drawing_agent_note.py → db_url_resolver.sqlalchemy_url | tools/cron/drawing_agent_note.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/erp_actions_expire.py → datetime_kst.now_utc_naive | tools/cron/erp_actions_expire.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/erp_actions_expire.py → db_url_resolver.sqlalchemy_url | tools/cron/erp_actions_expire.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/expire_brain_proposals.py → datetime_kst.now_utc_naive | tools/cron/expire_brain_proposals.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/expire_brain_proposals.py → db_url_resolver.sqlalchemy_url | tools/cron/expire_brain_proposals.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/installer_pay_distances.py → db_url_resolver.sqlalchemy_url | tools/cron/installer_pay_distances.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/nightly.py → db.engine | tools/cron/nightly.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/nightly.py → loop_heartbeat.capture_exception | tools/cron/nightly.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/nightly.py → loop_heartbeat.init_sentry_once | tools/cron/nightly.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/nightly.py → sidefx_worker.upsert_heartbeat | tools/cron/nightly.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/purge_brain_questions.py → datetime_kst.now_utc_naive | tools/cron/purge_brain_questions.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/purge_brain_questions.py → models.SecurityLog | tools/cron/purge_brain_questions.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/purge_cs_edit_photos.py → datetime_kst.now_utc_naive | tools/cron/purge_cs_edit_photos.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/purge_cs_edit_photos.py → db_url_resolver.sqlalchemy_url | tools/cron/purge_cs_edit_photos.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/harness/pg_test_server.py → db_url_resolver.postgres_dbapi_connect | tools/harness/pg_test_server.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/harness/verify_build_compatibility.py → families.FEATURE_CUTOVER_FAMILIES | tools/harness/verify_build_compatibility.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/abort_feature_cutover_drain.py → db.engine | tools/ops/abort_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/abort_feature_cutover_drain.py → security.ops_control_root | tools/ops/abort_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/abort_feature_cutover_drain.py → cutover.mark_ops | tools/ops/abort_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/abort_feature_cutover_drain.py → cli_support.build_scope | tools/ops/abort_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/abort_feature_cutover_drain.py → cli_support.consume_cutover_operation | tools/ops/abort_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/abort_feature_cutover_drain.py → cli_support.sha256_file | tools/ops/abort_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/activate_compromised_signing_key_rotation.py → signing.activate_ops | tools/ops/activate_compromised_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/activate_compromised_signing_key_rotation.py → activation_cli.run_activation | tools/ops/activate_compromised_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/activate_signing_key_cutover.py → signing.activate_ops | tools/ops/activate_signing_key_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/activate_signing_key_cutover.py → activation_cli.run_activation | tools/ops/activate_signing_key_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/activate_signing_key_rotation.py → signing.activate_ops | tools/ops/activate_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/activate_signing_key_rotation.py → activation_cli.run_activation | tools/ops/activate_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/apply_delete_retention.py → db.engine | tools/ops/apply_delete_retention.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/apply_delete_retention.py → security.ops_control_root | tools/ops/apply_delete_retention.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_as_axis_drift.py → db_url_resolver.sqlalchemy_url | tools/ops/audit_as_axis_drift.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_erp_flat_columns.py → db.engine | tools/ops/audit_erp_flat_columns.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_erp_flat_columns.py → backfill.artifact_root | tools/ops/audit_erp_flat_columns.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_legacy_attachments.py → db.engine | tools/ops/audit_legacy_attachments.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_axis_status.py → db_url_resolver.sqlalchemy_url | tools/ops/backfill_as_axis_status.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_axis_status.py → models.Order | tools/ops/backfill_as_axis_status.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_schedule_links.py → db.engine | tools/ops/backfill_as_schedule_links.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_schedule_links.py → datetime_kst.now_utc_naive | tools/ops/backfill_as_schedule_links.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_schedule_links.py → models.Order | tools/ops/backfill_as_schedule_links.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_as_schedule_links.py → models.OrderEvent | tools/ops/backfill_as_schedule_links.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_deleted_at_core.py → datetime_kst.now_utc_naive | tools/ops/backfill_deleted_at_core.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_deleted_at_core.py → models.Order | tools/ops/backfill_deleted_at_core.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_deleted_at_utc.py → db.engine | tools/ops/backfill_deleted_at_utc.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_deleted_at_utc.py → datetime_kst.now_utc_naive | tools/ops/backfill_deleted_at_utc.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → db.engine | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → backfill.artifact_root | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → backfill.runs | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → manifest.BACKFILL_APPLY_OPERATION_ID | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_flat_columns.py → models.OpsApprovalRequest | tools/ops/backfill_erp_flat_columns.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_erp_search_text.py → db_url_resolver.sqlalchemy_url | tools/ops/backfill_erp_search_text.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_geocode_missing.py → db.engine | tools/ops/backfill_geocode_missing.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_geocode_missing.py → models.Order | tools/ops/backfill_geocode_missing.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_link_match_keys.py → db.db_session | tools/ops/backfill_link_match_keys.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_link_match_keys.py → models.ExternalOrderLink | tools/ops/backfill_link_match_keys.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/begin_feature_cutover_drain.py → db.engine | tools/ops/begin_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/begin_feature_cutover_drain.py → security.ops_control_root | tools/ops/begin_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/begin_feature_cutover_drain.py → cutover.mark_ops | tools/ops/begin_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/begin_feature_cutover_drain.py → cli_support.build_scope | tools/ops/begin_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/begin_feature_cutover_drain.py → cli_support.consume_cutover_operation | tools/ops/begin_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/begin_feature_cutover_drain.py → cli_support.sha256_file | tools/ops/begin_feature_cutover_drain.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/bootstrap_admin.py → db.db_session | tools/ops/bootstrap_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/bootstrap_admin.py → db.init_db | tools/ops/bootstrap_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/bootstrap_admin.py → password_policy.hash_password | tools/ops/bootstrap_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/bootstrap_admin.py → models.User | tools/ops/bootstrap_admin.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_create_disable.py → db.engine | tools/ops/channel_create_disable.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_create_disable.py → security.ops_control_root | tools/ops/channel_create_disable.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_create_enable.py → db.engine | tools/ops/channel_create_enable.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_create_enable.py → security.ops_control_root | tools/ops/channel_create_enable.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_activate.py → db.engine | tools/ops/channel_key_rotation_activate.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_activate.py → security.ops_control_root | tools/ops/channel_key_rotation_activate.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_finalize.py → db.engine | tools/ops/channel_key_rotation_finalize.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_finalize.py → security.ops_control_root | tools/ops/channel_key_rotation_finalize.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_prepare.py → db.engine | tools/ops/channel_key_rotation_prepare.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_key_rotation_prepare.py → security.ops_control_root | tools/ops/channel_key_rotation_prepare.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_recovery_create.py → db.engine | tools/ops/channel_recovery_create.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_recovery_create.py → security.ops_control_root | tools/ops/channel_recovery_create.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_recovery_ignore.py → db.engine | tools/ops/channel_recovery_ignore.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_recovery_ignore.py → security.ops_control_root | tools/ops/channel_recovery_ignore.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_retention_extend.py → db.engine | tools/ops/channel_retention_extend.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/channel_retention_extend.py → security.ops_control_root | tools/ops/channel_retention_extend.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_draft_flag_invariant.py → db_url_resolver.sqlalchemy_url | tools/ops/check_draft_flag_invariant.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_draft_flag_invariant.py → models.Order | tools/ops/check_draft_flag_invariant.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_feature_cutover_modes.py → db.engine | tools/ops/check_feature_cutover_modes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_feature_cutover_modes.py → db_url_resolver.sqlalchemy_url | tools/ops/check_feature_cutover_modes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_feature_cutover_modes.py → mode_manifest.MANIFEST_PATH | tools/ops/check_feature_cutover_modes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_feature_cutover_modes.py → mode_manifest.assert_row_shape | tools/ops/check_feature_cutover_modes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_feature_cutover_modes.py → mode_manifest.load_manifest | tools/ops/check_feature_cutover_modes.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_foms_remediation_readiness.py → sidefx_worker.ReadinessThresholds | tools/ops/check_foms_remediation_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_foms_remediation_readiness.py → sidefx_worker.collect_readiness_observations | tools/ops/check_foms_remediation_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_foms_remediation_readiness.py → sidefx_worker.evaluate_readiness | tools/ops/check_foms_remediation_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_foms_remediation_readiness.py → sidefx_worker.make_engine_from_env | tools/ops/check_foms_remediation_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_naver_repay_origin_alive.py → db_url_resolver.sqlalchemy_url | tools/ops/check_naver_repay_origin_alive.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_naver_repay_origin_alive.py → models.ExternalOrderLink | tools/ops/check_naver_repay_origin_alive.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_naver_repay_origin_alive.py → models.Order | tools/ops/check_naver_repay_origin_alive.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_sidefx_readiness.py → sidefx_worker.ReadinessThresholds | tools/ops/check_sidefx_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_sidefx_readiness.py → sidefx_worker.WORKER_KINDS | tools/ops/check_sidefx_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_sidefx_readiness.py → sidefx_worker.WORKER_KIND_SPECS | tools/ops/check_sidefx_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_sidefx_readiness.py → sidefx_worker.collect_readiness_observations | tools/ops/check_sidefx_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_sidefx_readiness.py → sidefx_worker.evaluate_readiness | tools/ops/check_sidefx_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_sidefx_readiness.py → sidefx_worker.make_engine_from_env | tools/ops/check_sidefx_readiness.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_worker_redeploy_safe.py → db_url_resolver.sqlalchemy_url | tools/ops/check_worker_redeploy_safe.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/clear_production_date_done.py → db_url_resolver.prepare_database_url_env | tools/ops/clear_production_date_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/clear_production_date_done.py → db_url_resolver.sqlalchemy_url | tools/ops/clear_production_date_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/clear_production_date_done.py → models.User | tools/ops/clear_production_date_done.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_completed_logistics.py → db_url_resolver.prepare_database_url_env | tools/ops/close_completed_logistics.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_completed_logistics.py → db_url_resolver.sqlalchemy_url | tools/ops/close_completed_logistics.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_completed_logistics.py → models.Order | tools/ops/close_completed_logistics.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_completed_logistics.py → models.User | tools/ops/close_completed_logistics.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → db_url_resolver.prepare_database_url_env | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → db_url_resolver.sqlalchemy_url | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → models.Order | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/close_cs_stage_orders.py → models.User | tools/ops/close_cs_stage_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/count_heic_files.py → db.engine | tools/ops/count_heic_files.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/count_heic_files.py → models.Order | tools/ops/count_heic_files.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/count_heic_files.py → models.OrderAttachment | tools/ops/count_heic_files.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/create_ops_approval_request.py → db.engine | tools/ops/create_ops_approval_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/create_ops_approval_request.py → datetime_kst.now_utc_naive | tools/ops/create_ops_approval_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/create_ops_approval_request.py → security.ops_control_root | tools/ops/create_ops_approval_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/create_ops_approval_request.py → models.OpsApprovalRequest | tools/ops/create_ops_approval_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/cs_agent_knowledge.py → app.app | tools/ops/cs_agent_knowledge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/cs_agent_knowledge.py → db.DB_URL | tools/ops/cs_agent_knowledge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/cs_agent_knowledge.py → db.db_session | tools/ops/cs_agent_knowledge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/cs_agent_knowledge.py → sentry_setup.resolve_environment | tools/ops/cs_agent_knowledge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/cs_agent_knowledge.py → models.User | tools/ops/cs_agent_knowledge.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/drawing_deadline_alert_preview.py → db_url_resolver.sqlalchemy_url | tools/ops/drawing_deadline_alert_preview.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/enter_signing_force_maintenance.py → signing.activate_ops | tools/ops/enter_signing_force_maintenance.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/enter_signing_force_maintenance.py → activation_cli.run_activation | tools/ops/enter_signing_force_maintenance.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/exclude_blank_drawing_sheets.py → db_url_resolver.prepare_database_url_env | tools/ops/exclude_blank_drawing_sheets.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/exclude_blank_drawing_sheets.py → db_url_resolver.sqlalchemy_url | tools/ops/exclude_blank_drawing_sheets.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/exclude_blank_drawing_sheets.py → models.User | tools/ops/exclude_blank_drawing_sheets.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/exit_signing_force_maintenance.py → signing.activate_ops | tools/ops/exit_signing_force_maintenance.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/exit_signing_force_maintenance.py → activation_cli.run_activation | tools/ops/exit_signing_force_maintenance.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/finalize_signing_key_rotation.py → signing.activate_ops | tools/ops/finalize_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/finalize_signing_key_rotation.py → activation_cli.run_activation | tools/ops/finalize_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/finalize_signing_legacy_cutover.py → signing.activate_ops | tools/ops/finalize_signing_legacy_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/finalize_signing_legacy_cutover.py → activation_cli.run_activation | tools/ops/finalize_signing_legacy_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/inspect_signing_key_slot.py → datetime_kst.now_utc_naive | tools/ops/inspect_signing_key_slot.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/inspect_signing_key_slot.py → signing_key_format.ROOT_KEY_BYTES | tools/ops/inspect_signing_key_slot.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/inspect_signing_key_slot.py → signing_key_format.SigningKeyFormatError | tools/ops/inspect_signing_key_slot.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/inspect_signing_key_slot.py → signing_key_format.decode_root_key | tools/ops/inspect_signing_key_slot.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/inspect_signing_key_slot.py → signing_key_format.key_id_from_root | tools/ops/inspect_signing_key_slot.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/mark_feature_cutover.py → db.engine | tools/ops/mark_feature_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/mark_feature_cutover.py → security.ops_control_root | tools/ops/mark_feature_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/mark_feature_cutover.py → cutover.mark_ops | tools/ops/mark_feature_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/mark_feature_cutover.py → cli_support.build_scope | tools/ops/mark_feature_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/mark_feature_cutover.py → cli_support.consume_cutover_operation | tools/ops/mark_feature_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/mark_feature_cutover.py → cli_support.sha256_file | tools/ops/mark_feature_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/mark_feature_cutover.py → mode_manifest.load_manifest | tools/ops/mark_feature_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/mark_feature_cutover.py → models.OpsApprovalRequest | tools/ops/mark_feature_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → db.db_session | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → db.init_db | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → password_policy.WeakPasswordError | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → password_policy._legacy_version_filter | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → password_policy.active_legacy_count | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → password_policy.is_password_legacy | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → password_policy.is_policy_enforced | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → password_policy.legacy_counts_by_role | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → password_policy.set_strong_password | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/password_policy_audit.py → models.User | tools/ops/password_policy_audit.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/preflight_env.py → railway_env.is_railway | tools/ops/preflight_env.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_emergency_recovery.py → db.engine | tools/ops/prepare_signing_emergency_recovery.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_emergency_recovery.py → security.ops_control_root | tools/ops/prepare_signing_emergency_recovery.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_emergency_recovery.py → signing.prepare_ops | tools/ops/prepare_signing_emergency_recovery.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_emergency_recovery.py → signing_key_format.SigningKeyFormatError | tools/ops/prepare_signing_emergency_recovery.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_emergency_recovery.py → signing_key_format.key_id_from_env | tools/ops/prepare_signing_emergency_recovery.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_cutover.py → db.engine | tools/ops/prepare_signing_key_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_cutover.py → security.ops_control_root | tools/ops/prepare_signing_key_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_cutover.py → signing.prepare_ops | tools/ops/prepare_signing_key_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_cutover.py → signing_key_format.SigningKeyFormatError | tools/ops/prepare_signing_key_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_cutover.py → signing_key_format.key_id_from_env | tools/ops/prepare_signing_key_cutover.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_rotation.py → db.engine | tools/ops/prepare_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_rotation.py → security.ops_control_root | tools/ops/prepare_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_rotation.py → signing.prepare_ops | tools/ops/prepare_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_rotation.py → signing_key_format.SigningKeyFormatError | tools/ops/prepare_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/prepare_signing_key_rotation.py → signing_key_format.key_id_from_env | tools/ops/prepare_signing_key_rotation.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/purge_audit_logs.py → db_url_resolver.sqlalchemy_url | tools/ops/purge_audit_logs.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/purge_domain_side_effect_outbox.py → db_url_resolver.sqlalchemy_url | tools/ops/purge_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/purge_order_mutation_receipts.py → db_url_resolver.sqlalchemy_url | tools/ops/purge_order_mutation_receipts.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/reconcile_ops_approval_reservations.py → db_url_resolver.sqlalchemy_url | tools/ops/reconcile_ops_approval_reservations.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/release_interrupted_evals.py → db.db_session | tools/ops/release_interrupted_evals.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/release_interrupted_evals.py → datetime_kst.now_utc_naive | tools/ops/release_interrupted_evals.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/requeue_dead_side_effect_outbox.py → db_url_resolver.sqlalchemy_url | tools/ops/requeue_dead_side_effect_outbox.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/rescue_signing_rollforward.py → signing.activate_ops | tools/ops/rescue_signing_rollforward.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/rescue_signing_rollforward.py → activation_cli.run_activation | tools/ops/rescue_signing_rollforward.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/restore_naver_lost_contacts.py → db.engine | tools/ops/restore_naver_lost_contacts.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/restore_naver_lost_contacts.py → models.ExternalOrderLink | tools/ops/restore_naver_lost_contacts.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/restore_naver_lost_contacts.py → models.Order | tools/ops/restore_naver_lost_contacts.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → datetime_kst.now_utc_naive | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → seoul_daily_weather.refresh_mid | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → seoul_daily_weather.refresh_short | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → loop_heartbeat.capture_exception | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → loop_heartbeat.init_sentry_once | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → record_only_effects.CHANNEL_PUSH_RECORDED_EFFECT_TYPE | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → record_only_effects.HOLD_NOTIFICATION_EFFECT_TYPE | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → record_only_effects.LOGISTICS_NOTIFICATION_EFFECT_TYPE | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → record_only_effects.STAGE_NOTIFICATION_EFFECT_TYPE | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → record_only_effects.handle_record_only | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → record_only_effects.handle_unimplemented_consumer | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.DEFAULT_BATCH_SIZE | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.DEFAULT_LEASE_SECONDS | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.DEFAULT_MAX_ATTEMPTS | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.HEARTBEAT_INTERVAL_SECONDS | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.WORKER_KIND_DELIVERY | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.WORKER_KIND_EXPIRY_SCAN | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.WORKER_KIND_RETENTION | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.make_engine_from_env | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.oldest_pending_lag_seconds | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.register_expiry_scan_provider | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.register_handler | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.run_delivery_once | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.run_expiry_scan_once | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.run_retention_once | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → sidefx_worker.upsert_heartbeat | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → worker_watchdog.is_enabled | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → worker_watchdog.run_watchdog_once | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_migrations.py → db_url_resolver.pg_error_code | tools/ops/run_migrations.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_migrations.py → db_url_resolver.sqlalchemy_url | tools/ops/run_migrations.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_migrations.py → loop_heartbeat.capture_exception | tools/ops/run_migrations.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_migrations.py → loop_heartbeat.init_sentry_once | tools/ops/run_migrations.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_rq_worker.py → db.engine | tools/ops/run_rq_worker.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_rq_worker.py → datetime_kst.now_utc_naive | tools/ops/run_rq_worker.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_rq_worker.py → loop_heartbeat.emit_heartbeat | tools/ops/run_rq_worker.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_rq_worker.py → loop_heartbeat.init_sentry_once | tools/ops/run_rq_worker.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_rq_worker.py → sidefx_worker.WORKER_KIND_RQ_WORKER | tools/ops/run_rq_worker.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/send_partner_notice.py → db_url_resolver.sqlalchemy_url | tools/ops/send_partner_notice.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/split_orderer_buyer_axis.py → db.engine | tools/ops/split_orderer_buyer_axis.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/split_orderer_buyer_axis.py → models.ExternalOrderLink | tools/ops/split_orderer_buyer_axis.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/split_orderer_buyer_axis.py → models.Order | tools/ops/split_orderer_buyer_axis.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/wait_for_schema.py → db_url_resolver.sqlalchemy_url | tools/ops/wait_for_schema.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/wait_for_schema.py → loop_heartbeat.capture_exception | tools/ops/wait_for_schema.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/wait_for_schema.py → loop_heartbeat.init_sentry_once | tools/ops/wait_for_schema.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/worker_stall_watch.py → loop_heartbeat.capture_exception | tools/ops/worker_stall_watch.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/worker_stall_watch.py → loop_heartbeat.init_sentry_once | tools/ops/worker_stall_watch.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/worker_supervisor.py → sidefx_worker.effective_heartbeat_budget | tools/ops/worker_supervisor.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/perf/browser_tab_stress_compare.py → erp_navigation_contract.ERP_PRIMARY_NAV_PATHS | tools/perf/browser_tab_stress_compare.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/perf/measure_erp_tab_switch.py → erp_navigation_contract.ERP_PRIMARY_NAV_PATHS | tools/perf/measure_erp_tab_switch.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/compare_server.py → jobs.queue | tools/qa/compare_server.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/feature_list.py → app.app | tools/qa/feature_list.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/feature_list.py → db.Base | tools/qa/feature_list.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/__init__.py → app.app | tools/qa/fixtures/__init__.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/__init__.py → db.Base | tools/qa/fixtures/__init__.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/__init__.py → db.db_session | tools/qa/fixtures/__init__.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/__init__.py → db.engine | tools/qa/fixtures/__init__.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/__init__.py → password_policy.hash_password | tools/qa/fixtures/__init__.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/__init__.py → models.User | tools/qa/fixtures/__init__.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/as_finish.py → datetime_kst.get_today_kst | tools/qa/fixtures/as_finish.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/as_finish.py → models | tools/qa/fixtures/as_finish.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/as_owners.py → models | tools/qa/fixtures/as_owners.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/compare_probe.py → models.Order | tools/qa/fixtures/compare_probe.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/completion.py → models | tools/qa/fixtures/completion.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/completion_as.py → models | tools/qa/fixtures/completion_as.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → datetime_kst.get_today_kst | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → datetime_kst.now_utc_naive | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → models.Notification | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → models.NotificationUserState | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → models.Order | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → models.OrderAttachment | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → models.ProductionDrawingNote | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → models.ProductionRun | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/eval_grow.py → models.CsAgentTurn | tools/qa/fixtures/eval_grow.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/eval_grow.py → models.SystemSetting | tools/qa/fixtures/eval_grow.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/installer_dayoff.py → datetime_kst.now_utc_naive | tools/qa/fixtures/installer_dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/installer_dayoff.py → models | tools/qa/fixtures/installer_dayoff.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/installer_pay.py → datetime_kst.now_utc_naive | tools/qa/fixtures/installer_pay.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/installer_pay.py → models | tools/qa/fixtures/installer_pay.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/installer_pay.py → models.InstallationWorker | tools/qa/fixtures/installer_pay.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/installer_pay.py → models.Order | tools/qa/fixtures/installer_pay.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/my_tasks.py → models | tools/qa/fixtures/my_tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/naver_ingest.py → datetime_kst.get_today_kst | tools/qa/fixtures/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/naver_ingest.py → models | tools/qa/fixtures/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/naver_ingest.py → models.ExternalOrderLink | tools/qa/fixtures/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/partner_portal.py → models | tools/qa/fixtures/partner_portal.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/people.py → models | tools/qa/fixtures/people.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/phone_sheets.py → models | tools/qa/fixtures/phone_sheets.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement.py → models.NaverSettleCase | tools/qa/fixtures/settlement.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement.py → models.Order | tools/qa/fixtures/settlement.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → datetime_kst.get_today_kst | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → datetime_kst.now_utc_naive | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → models.ExternalOrderLink | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → models.NaverSettleCase | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → models.NaverSettleSyncRun | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → models.NaverVatDaily | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → models.Order | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → models.SystemSetting | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_orders.py → models | tools/qa/fixtures/settlement_orders.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/word_usage.py → db_url_resolver.sqlalchemy_url | tools/qa/word_usage.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (210)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/foms_rum_stuck.py → static/js/foms/scroll-stuck-probe.js | foms/api/foms_rum_stuck.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → static/js/foms/draft_resume.js | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/brain.py → static/js/foms/graft-cells.js | foms/web/brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/contexts/construction/tablet-first.css → static/css/components/foms-tablet-day-strip.css | static/css/contexts/construction/tablet-first.css | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/contexts/production/floor-alarm.css → static/js/foms/foms-floor-alarm.js | static/css/contexts/production/floor-alarm.css | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/contexts/shipment/shipment-dashboard-columns.css → static/css/components/foms-tablet-day-strip.css | static/css/contexts/shipment/shipment-dashboard-columns.css | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/contexts/shipment/tablet-day-sheet.css → static/css/components/foms-tablet-day-strip.css | static/css/contexts/shipment/tablet-day-sheet.css | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/measurement/map-mobile.css → static/css/foundation/foms-shell.css | static/css/measurement/map-mobile.css | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/settlement/settlement-dashboard.css → static/css/foundation/erp-pro.css | static/css/settlement/settlement-dashboard.css | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/settlement/settlement-dashboard.css → static/js/runtime/script.js | static/css/settlement/settlement-dashboard.css | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/settlement/settlement-operations.css → static/css/foundation/erp-pro.css | static/css/settlement/settlement-operations.css | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/construction/dashboard.js → static/js/runtime/erp-shell.js | static/js/construction/dashboard.js | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/cs/as-dashboard.js → static/js/common/foms-schedule-map.js | static/js/cs/as-dashboard.js | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/foms/foms-admin-override.js → static/js/foms/foms-reason-sheet.js | static/js/foms/foms-admin-override.js | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/foms/tablet-construction-workmode.js → static/js/foms/foms-reason-sheet.js | static/js/foms/tablet-construction-workmode.js | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/measurement/map-mobile-sheet.js → static/css/foundation/foms-shell.css | static/js/measurement/map-mobile-sheet.js | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/orders/erp-date-multi.js → static/js/foms/inline-edit.js | static/js/orders/erp-date-multi.js | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/orders/estimate-table-columns.js → static/js/runtime/column-resizer.js | static/js/orders/estimate-table-columns.js | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/production/foms-production-parts-zoom.js → static/js/runtime/layout-scripts-core.js | static/js/production/foms-production-parts-zoom.js | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/production/foms-production-sheet-swipe.js → static/js/runtime/layout-scripts-core.js | static/js/production/foms-production-sheet-swipe.js | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/shipment/shipment-dashboard.js → static/js/common/foms-schedule-map.js | static/js/shipment/shipment-dashboard.js | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/shipment/shipment-dashboard.js → static/js/runtime/foms-pointer-hint-boot.js | static/js/shipment/shipment-dashboard.js | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/shipment/tablet-ship-datebar.js → static/css/components/foms-tablet-day-strip.css | static/js/shipment/tablet-ship-datebar.js | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/file_access_logs.html → static/js/runtime/column-resizer.js | templates/admin/file_access_logs.html | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/security_logs.html → static/js/runtime/column-resizer.js | templates/admin/security_logs.html | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/password_reset_request.html → templates/auth/layout.html | templates/auth/password_reset_request.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/user_list.html → templates/auth/layout.html | templates/auth/user_list.html | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/brain/ds/layout.html → static/css/components/foms-ui-zoom.css | templates/brain/ds/layout.html | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/brain/ds/layout.html → static/js/foms/foms-urgent-keytrap.js | templates/brain/ds/layout.html | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/brain/ds/layout.html → static/js/foms/urgent-sound.js | templates/brain/ds/layout.html | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/channel/wam_error.html → static/css/foundation/foms-tokens.css | templates/channel/wam_error.html | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/dashboard.html → static/css/components/foms-inspect-viewer.css | templates/construction/dashboard.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/dashboard.html → static/css/components/foms-v2-domain-heroes.css | templates/construction/dashboard.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → static/css/components/foms-reason-sheet.css | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → static/js/foms/foms-reason-sheet.js | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_fragment.html → static/css/components/foms-inspect-viewer.css | templates/construction/partials/dashboard_fragment.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_fragment.html → static/css/components/foms-v2-domain-heroes.css | templates/construction/partials/dashboard_fragment.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/styles.html → static/css/components/foms-tablet-day-strip.css | templates/construction/partials/styles.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/tablet_first_body.html → static/css/components/foms-tablet-day-strip.css | templates/construction/partials/tablet_first_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/cs_agent_send.html → static/css/foundation/foms-tokens.css | templates/cs/cs_agent_send.html | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → static/css/components/foms-reason-sheet.css | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → static/js/common/foms-schedule-map.js | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → static/js/foms/foms-reason-sheet.js | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/settlement_operations_body.html → static/js/runtime/script.js | templates/cs/partials/settlement_operations_body.html | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_option_fill.html → static/css/components/foms-item-options.css | templates/cs/partner_option_fill.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_statement_edit.html → static/css/components/foms-item-options.css | templates/cs/partner_statement_edit.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_detail_body.html → static/css/components/foms-item-options.css | templates/drawing/partials/workbench_detail_body.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/wizard.html → static/js/foms/foms-urgent-keytrap.js | templates/drawing/wizard.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/wizard.html → static/js/foms/urgent-sound.js | templates/drawing/wizard.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/dashboard.html → static/css/components/foms-v2-domain-heroes.css | templates/measurement/dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/map_view.html → static/js/foms/foms-urgent-keytrap.js | templates/measurement/map_view.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/map_view.html → static/js/foms/urgent-sound.js | templates/measurement/map_view.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/map_view.html → static/js/runtime/common_utils.js | templates/measurement/map_view.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/metropolitan_dashboard.html → static/css/components/foms-reason-sheet.css | templates/measurement/metropolitan_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/metropolitan_dashboard.html → static/js/foms/foms-reason-sheet.js | templates/measurement/metropolitan_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_fragment.html → static/css/components/foms-v2-domain-heroes.css | templates/measurement/partials/dashboard_fragment.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → static/css/components/foms-reason-sheet.css | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → static/js/foms/foms-reason-sheet.js | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/self_measurement_dashboard.html → static/css/components/foms-reason-sheet.css | templates/measurement/self_measurement_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/self_measurement_dashboard.html → static/js/foms/foms-reason-sheet.js | templates/measurement/self_measurement_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/dashboard.html → static/css/components/foms-call-log.css | templates/orders/dashboard.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/dashboard.html → static/css/components/foms-draft-resume.css | templates/orders/dashboard.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/dashboard.html → static/css/components/foms-mobile-delete.css | templates/orders/dashboard.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/edit_order.html → static/css/components/foms-inline-edit.css | templates/orders/edit_order.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/edit_order.html → static/css/components/foms-product-item.css | templates/orders/edit_order.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/mobile_order_detail.html → static/css/components/foms-mobile-delete.css | templates/orders/mobile_order_detail.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/mobile_order_detail.html → static/js/foms/mobile-detail-delete.js | templates/orders/mobile_order_detail.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/mobile_order_detail.html → static/js/foms/mobile-detail-products.js | templates/orders/mobile_order_detail.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/css/components/foms-call-log.css | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/css/components/foms-draft-resume.css | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/css/components/foms-mobile-delete.css | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/css/components/foms-reason-sheet.css | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/css/foundation/foms-mobile-v2-surfaces-hide.css | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/js/foms/foms-reason-sheet.js | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → static/js/foms/mobile-detail-delete.js | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/draft_resume_bar.html → static/js/foms/draft_resume.js | templates/orders/partials/draft_resume_bar.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/components/foms-reason-sheet.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/foms/foms-reason-sheet.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/foms/inline-edit.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/foms/product-item.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/foms/sync.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/runtime/column-resizer.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_stage_override_modal.html → static/js/runtime/script.js | templates/orders/partials/erp_stage_override_modal.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_delete_mobile_sheet.html → static/js/foms/mobile-detail-delete.js | templates/orders/partials/order_delete_mobile_sheet.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_detail_mobile_v2.html → static/css/components/foms-reason-sheet.css | templates/orders/partials/order_detail_mobile_v2.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_detail_mobile_v2.html → static/js/foms/foms-reason-sheet.js | templates/orders/partials/order_detail_mobile_v2.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_detail_mobile_v2.html → templates/macros/foms_kv.html | templates/orders/partials/order_detail_mobile_v2.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/tablet_sheet_ai_proposal.html → static/js/foms/graft-cells.js | templates/orders/partials/tablet_sheet_ai_proposal.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/css/components/foms-buttons.css | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/css/components/foms-form-field.css | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/css/components/foms-product-item.css | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/foms/draft-device.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/foms/draft.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/foms/haptic.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/foms/product-item.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/foms/sync.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/foms/voice-input.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/alpine_layout.html → static/js/foms/alpine-store.js | templates/partials/shared/alpine_layout.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/01-intro-tokens.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/02-base-layout.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/03-card-pipeline.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/04-filter-table-badges-buttons.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/05-date-through-toast.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/06-mobile-print-utilities.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/07-forms-responsive-filters.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/09-mobile-erp-optimization.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/10-erp-mobile-v2-shell.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/12-runtime-shell-loading.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/13-foms-shell-bridge.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-a2hs-bar.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-alpine-toast.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-bottom-nav.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-buttons.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-chip-strip.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-detail-extras.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-detail-hero.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-form-field.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-kv-row.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-mobile-delete.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-mobile-filter-bar.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-product-item.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-swipe-actions.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/foundation/foms-shell.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/foundation/foms-split-view.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/components/foms-tablet-side-sheet.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/foundation/foms-tablet-landscape.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/foundation/foms-tablet-rail.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/css/components/foms-qr-scan.css | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/css/components/foms-sync-badge.css | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/js/foms/foms-qr-scan.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/js/foms/foms-write.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/js/foms/kv-copy.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/js/foms/mobile-tower-colors.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/js/foms/mobile-tower.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_app_shell.html → static/js/runtime/erp-mobile-shell.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_font_scale_control.html → static/js/foms/font-scale.js | templates/partials/shared/foms_font_scale_control.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_order_contact_kv.html → templates/macros/foms_kv.html | templates/partials/shared/foms_order_contact_kv.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_order_detail_fragment.html → static/css/components/foms-inline-edit.css | templates/partials/shared/foms_order_detail_fragment.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_order_detail_fragment.html → static/css/components/foms-product-item.css | templates/partials/shared/foms_order_detail_fragment.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_p2_surface_bundle.html → static/js/foms/bottom-nav-shell.js | templates/partials/shared/foms_p2_surface_bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_p2_surface_bundle.html → static/js/foms/haptic.js | templates/partials/shared/foms_p2_surface_bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_p2_surface_bundle.html → static/js/foms/voice-input.js | templates/partials/shared/foms_p2_surface_bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_reason_sheet.html → static/js/foms/foms-reason-sheet.js | templates/partials/shared/foms_reason_sheet.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_split_shell.html → static/js/foms/split-shell.js | templates/partials/shared/foms_split_shell.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/foms_ui_zoom_control.html → static/js/foms/ui-zoom.js | templates/partials/shared/foms_ui_zoom_control.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/erp-dashboard-entry.html → static/js/foms/tablet-bulk-select.js | templates/partials/shared/js_chains/erp-dashboard-entry.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/measurement-entry.html → static/js/runtime/column-resizer.js | templates/partials/shared/js_chains/measurement-entry.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/measurement-entry.html → static/js/runtime/common_utils.js | templates/partials/shared/js_chains/measurement-entry.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/shipment-entry.html → static/js/foms/tablet-domain-sheets.js | templates/partials/shared/js_chains/shipment-entry.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/components/foms-change-reason.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/components/foms-flatpickr-theme.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/components/foms-graft-cells.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/components/foms-mobile-select.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/components/foms-sticky-action-bar.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/components/foms-theme-toggle.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/components/foms-ui-zoom.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/foundation/foms-mobile-v2-surfaces-hide.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/foundation/foms-tokens.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/css/foundation/style-pro-max.css | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/js/erp-sub-nav-sticky.js | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/js/foms/foms-urgent-keytrap.js | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/js/foms/font-scale.js | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/js/foms/ui-zoom.js | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/js/foms/urgent-sound.js | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_head.html → static/js/runtime/foms-viewport-hint-boot.js | templates/partials/shared/layout_head.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_nav.html → static/js/foms/tablet-rail-nav.js | templates/partials/shared/layout_nav.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/components/foms-mobile-select.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/a2hs-prompt.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/draft_resume.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/erp-mine-only.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/foms-nav-triage-badge.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/font-scale.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/fragment-loader.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/graft-cells.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/scroll-stuck-probe.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/sync.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/tablet-density-toggle.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/tablet-side-sheet.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/theme.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/ui-zoom.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/urgent-call.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/visual-viewport.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/global-nav-runtime.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/runtime/erp-shell.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/runtime/foms-release-watch.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/runtime/script.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/mobile_surface_omitted_marker.html → static/js/runtime/erp-shell.js | templates/partials/shared/mobile_surface_omitted_marker.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/urgent_call.html → static/js/foms/urgent-call.js | templates/partials/shared/urgent_call.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/wide_surface_omitted_marker.html → static/js/runtime/foms-wide-surface-recover.js | templates/partials/shared/wide_surface_omitted_marker.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/layout.html → static/css/components/foms-reason-sheet.css | templates/partner/layout.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/layout.html → static/css/foundation/foms-tokens.css | templates/partner/layout.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/layout.html → static/css/foundation/style-pro-max.css | templates/partner/layout.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/new_order.html → static/css/components/foms-item-options.css | templates/partner/new_order.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/order_detail.html → static/css/components/foms-item-options.css | templates/partner/order_detail.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/partials/flatpickr_head.html → static/css/components/foms-flatpickr-theme.css | templates/partner/partials/flatpickr_head.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/floor_alarm.html → static/js/foms/foms-floor-alarm.js | templates/production/partials/floor_alarm.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_body.html → static/css/components/foms-reason-sheet.css | templates/production/partials/home_body.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_body.html → static/js/foms/foms-reason-sheet.js | templates/production/partials/home_body.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_body.html → static/js/foms/tablet-domain-sheets.js | templates/production/partials/home_body.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_styles.html → static/css/components/foms-inspect-viewer.css | templates/production/partials/home_styles.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_styles.html → static/css/components/foms-reason-sheet.css | templates/production/partials/home_styles.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/write_omitted_marker.html → static/js/runtime/foms-wide-surface-recover.js | templates/production/partials/write_omitted_marker.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/sheet.html → static/css/components/foms-reason-sheet.css | templates/production/sheet.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/sheet.html → static/js/foms/foms-reason-sheet.js | templates/production/sheet.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/sheet.html → static/js/foms/tablet-domain-sheets.js | templates/production/sheet.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → static/css/components/foms-inspect-viewer.css | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → static/css/components/foms-tablet-day-strip.css | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → static/js/common/foms-schedule-map.js | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → static/js/foms/foms-reason-sheet.js | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## JS 듣는 움직임 (219)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-schedule-map.js hidden.bs.modal | static/js/common/foms-schedule-map.js:232 |  | frontend/frame/files/schedule-map.ts, frontend/frame/pieces/preview-modal.ts 등 3곳 | 누르기 account_login, 누르기 account_requests |
| foms-schedule-map.js shown.bs.modal | static/js/common/foms-schedule-map.js:266 |  | frontend/frame/files/schedule-map.ts, frontend/frame/pieces/photo-capture.ts | 화면 frame_layouts |
| foms-mobile-select.js click | static/js/components/foms-mobile-select.js:64, static/js/components/foms-mobile-select.js:65, static/js/components/foms-mobile-select.js:100 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-mobile-select.js touchstart | static/js/components/foms-mobile-select.js:178 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/pieces/lightbox-gestures.ts 등 7곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-mobile-select.js touchend | static/js/components/foms-mobile-select.js:179 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/pieces/drawing-alert-sound.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-mobile-select.js mousedown | static/js/components/foms-mobile-select.js:180 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/pieces/lightbox-gestures.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-mobile-select.js keydown | static/js/components/foms-mobile-select.js:181, static/js/components/foms-mobile-select.js:182 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/files/inspect-viewer.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-sub-nav-sticky.js resize | static/js/erp-sub-nav-sticky.js:25 |  | frontend/frame/nav/sub-nav-sticky.ts, frontend/frame/files/inspect-viewer.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-sub-nav-sticky.js DOMContentLoaded | static/js/erp-sub-nav-sticky.js:33 |  | frontend/frame/nav/sub-nav-sticky.ts, frontend/frame/nav/bottom-nav.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| a2hs-prompt.js beforeinstallprompt | static/js/foms/a2hs-prompt.js:27 |  | frontend/frame/write/add-to-home.ts | 누르기 frame_looks, 누르기 frame_menu |
| a2hs-prompt.js click | static/js/foms/a2hs-prompt.js:51, static/js/foms/a2hs-prompt.js:58 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| a2hs-prompt.js DOMContentLoaded | static/js/foms/a2hs-prompt.js:69 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| alpine-store.js alpine:init | static/js/foms/alpine-store.js:7 |  | frontend/frame/tail/toast_main.ts | 누르기 frame_looks, 누르기 frame_menu |
| alpine-store.js DOMContentLoaded | static/js/foms/alpine-store.js:101 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| bottom-nav-shell.js animationend | static/js/foms/bottom-nav-shell.js:63 |  | frontend/frame/nav/bottom-nav.ts | 시험 tests/frontend/frame/nav-bars.test.ts |
| bottom-nav-shell.js pointerdown | static/js/foms/bottom-nav-shell.js:73 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/shell/anchors.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| bottom-nav-shell.js foms:erp-shell-fragment-swapped | static/js/foms/bottom-nav-shell.js:129 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/nav/tablet-rail.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js DOMContentLoaded | static/js/foms/bottom-nav-shell.js:130 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/nav/main.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| bottom-nav-shell.js popstate | static/js/foms/bottom-nav-shell.js:134 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/nav/main.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| draft.js input | static/js/foms/draft.js:245 |  | frontend/account/main.ts, frontend/frame/pieces/mobile-select.ts 등 6곳 | 누르기 account_login, 누르기 account_requests |
| draft.js blur | static/js/foms/draft.js:248 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| draft.js beforeunload | static/js/foms/draft.js:288 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| draft.js pagehide | static/js/foms/draft.js:289 |  | frontend/frame/write/speed.ts | 누르기 frame_looks, 누르기 frame_menu |
| draft.js visibilitychange | static/js/foms/draft.js:290 |  | frontend/frame/runtime/release-watch.ts, frontend/frame/shell/heartbeat.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| draft.js online | static/js/foms/draft.js:297 |  | frontend/frame/runtime/release-watch.ts, frontend/frame/write/offline-queue.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| draft_resume.js click | static/js/foms/draft_resume.js:216, static/js/foms/draft_resume.js:267 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| draft_resume.js DOMContentLoaded | static/js/foms/draft_resume.js:292 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| draft_resume.js foms:main-content-swapped | static/js/foms/draft_resume.js:296 |  | frontend/frame/head/density.ts, frontend/frame/head/font-scale.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| draft_resume.js foms:erp-shell-fragment-swapped | static/js/foms/draft_resume.js:297 |  | frontend/frame/head/density.ts, frontend/frame/nav/bottom-nav.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| erp-mine-only.js click | static/js/foms/erp-mine-only.js:290, static/js/foms/erp-mine-only.js:291 |  | frontend/frame/pieces/mine-only.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-mine-only.js DOMContentLoaded | static/js/foms/erp-mine-only.js:310 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-floor-alarm.js click | static/js/foms/foms-floor-alarm.js:106, static/js/foms/foms-floor-alarm.js:107 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-floor-alarm.js release | static/js/foms/foms-floor-alarm.js:210 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js foms:urgent-shown | static/js/foms/foms-floor-alarm.js:227 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js foms:urgent-acked | static/js/foms/foms-floor-alarm.js:228 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js foms:urgent-sound-state | static/js/foms/foms-floor-alarm.js:241 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js foms:erp-shell-fragment-swapped | static/js/foms/foms-floor-alarm.js:242 |  | frontend/frame/head/density.ts, frontend/frame/nav/bottom-nav.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| foms-floor-alarm.js visibilitychange | static/js/foms/foms-floor-alarm.js:243 |  | frontend/frame/runtime/release-watch.ts, frontend/frame/shell/heartbeat.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-floor-alarm.js DOMContentLoaded | static/js/foms/foms-floor-alarm.js:248 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-nav-triage-badge.js foms:erp-shell-fragment-swapped | static/js/foms/foms-nav-triage-badge.js:59 |  | frontend/frame/nav/triage-badge.ts, frontend/frame/nav/bottom-nav.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| foms-nav-triage-badge.js DOMContentLoaded | static/js/foms/foms-nav-triage-badge.js:65 |  | frontend/frame/nav/triage-badge.ts, frontend/frame/nav/bottom-nav.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-qr-scan.js click | static/js/foms/foms-qr-scan.js:149 |  | frontend/frame/pieces/qr-scan.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-qr-scan.js keydown | static/js/foms/foms-qr-scan.js:161 |  | frontend/frame/pieces/qr-scan.ts, frontend/frame/files/inspect-viewer.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-qr-scan.js foms:main-content-swapped | static/js/foms/foms-qr-scan.js:170 |  | frontend/frame/pieces/qr-scan.ts, frontend/frame/head/density.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-reason-sheet.js click | static/js/foms/foms-reason-sheet.js:222 |  | frontend/frame/pieces/reason-sheet.ts, frontend/frame/pieces/side-sheet-panel.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-reason-sheet.js change | static/js/foms/foms-reason-sheet.js:241 |  | frontend/frame/pieces/reason-sheet.ts, frontend/frame/pieces/side-sheet.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-reason-sheet.js keydown | static/js/foms/foms-reason-sheet.js:253 |  | frontend/frame/pieces/reason-sheet.ts, frontend/frame/pieces/side-sheet.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-write.js foms:sync-changed | static/js/foms/foms-write.js:214 |  | frontend/frame/write/device-queue.ts, frontend/frame/write/mutation.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-write.js online | static/js/foms/foms-write.js:215 |  | frontend/frame/write/offline-queue.ts, frontend/frame/write/sync-badge.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-write.js offline | static/js/foms/foms-write.js:216 |  | frontend/frame/write/sync-badge.ts, frontend/frame/runtime/safe-to-reload.ts | 누르기 frame_looks, 누르기 frame_menu |
| foms-write.js visibilitychange | static/js/foms/foms-write.js:217 |  | frontend/frame/write/offline-queue.ts, frontend/frame/write/speed.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-write.js DOMContentLoaded | static/js/foms/foms-write.js:220 |  | frontend/frame/write/add-to-home.ts, frontend/frame/write/offline-queue.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| font-scale.js click | static/js/foms/font-scale.js:46 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| font-scale.js foms:main-content-swapped | static/js/foms/font-scale.js:60 |  | frontend/frame/head/font-scale.ts, frontend/frame/head/density.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| font-scale.js popstate | static/js/foms/font-scale.js:63 |  | frontend/frame/head/font-scale.ts, frontend/frame/nav/bottom-nav.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| font-scale.js DOMContentLoaded | static/js/foms/font-scale.js:66 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| fragment-loader.js click | static/js/foms/fragment-loader.js:118 |  | frontend/frame/shell/fragment-loader.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| graft-cells.js click | static/js/foms/graft-cells.js:222 |  | frontend/frame/pieces/graft-cells.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| graft-cells.js foms:erp-shell-fragment-swapped | static/js/foms/graft-cells.js:239 |  | frontend/frame/pieces/graft-cells.ts, frontend/frame/head/density.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| graft-cells.js foms:main-content-swapped | static/js/foms/graft-cells.js:240 |  | frontend/frame/pieces/graft-cells.ts, frontend/frame/head/density.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| graft-cells.js DOMContentLoaded | static/js/foms/graft-cells.js:254 |  | frontend/frame/pieces/graft-cells.ts, frontend/frame/head/ready.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| haptic.js click | static/js/foms/haptic.js:11 |  | frontend/frame/pieces/haptic.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| inline-edit.js click | static/js/foms/inline-edit.js:47, static/js/foms/inline-edit.js:150, static/js/foms/inline-edit.js:195 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| inline-edit.js focus | static/js/foms/inline-edit.js:155 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js blur | static/js/foms/inline-edit.js:159, static/js/foms/inline-edit.js:170 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js focusin | static/js/foms/inline-edit.js:209 |  | frontend/frame/nav/main.ts, frontend/frame/pieces/as-kind-toggle.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| inline-edit.js DOMContentLoaded | static/js/foms/inline-edit.js:264 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| kv-copy.js click | static/js/foms/kv-copy.js:29 |  | frontend/frame/pieces/kv-copy.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-detail-delete.js click | static/js/foms/mobile-detail-delete.js:68, static/js/foms/mobile-detail-delete.js:127, static/js/foms/mobile-detail-delete.js:151, static/js/foms/mobile-detail-delete.js:184, static/js/foms/mobile-detail-delete.js:280 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-detail-delete.js input | static/js/foms/mobile-detail-delete.js:201 |  | frontend/frame/pieces/mobile-select.ts, frontend/account/main.ts 등 6곳 | 누르기 account_login, 누르기 account_requests |
| mobile-detail-delete.js pointerdown | static/js/foms/mobile-detail-delete.js:220 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/pieces/preview-gestures.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-detail-delete.js contextmenu | static/js/foms/mobile-detail-delete.js:230 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-detail-delete.js DOMContentLoaded | static/js/foms/mobile-detail-delete.js:287 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-detail-products.js click | static/js/foms/mobile-detail-products.js:34 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-detail-products.js keydown | static/js/foms/mobile-detail-products.js:37 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/files/inspect-viewer.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-detail-products.js DOMContentLoaded | static/js/foms/mobile-detail-products.js:50 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-detail-products.js foms:main-content-swapped | static/js/foms/mobile-detail-products.js:56 |  | frontend/frame/head/density.ts, frontend/frame/head/font-scale.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-tower-colors.js click | static/js/foms/mobile-tower-colors.js:153 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-tower-colors.js submit | static/js/foms/mobile-tower-colors.js:164 |  | frontend/frame/shell/anchors.ts | 누르기 frame_looks, 누르기 frame_menu |
| mobile-tower-colors.js keydown | static/js/foms/mobile-tower-colors.js:173 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/files/inspect-viewer.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-tower.js click | static/js/foms/mobile-tower.js:188, static/js/foms/mobile-tower.js:200 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-tower.js keydown | static/js/foms/mobile-tower.js:220 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/files/inspect-viewer.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-tower.js foms:tower-calendar-reload | static/js/foms/mobile-tower.js:227 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js foms:erp-mine-only-changed | static/js/foms/mobile-tower.js:269 |  | frontend/frame/pieces/mine-screen.ts | 시험 tests/frontend/frame/mine-only.test.ts |
| mobile-tower.js DOMContentLoaded | static/js/foms/mobile-tower.js:282 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| mobile-tower.js foms:main-content-swapped | static/js/foms/mobile-tower.js:286 |  | frontend/frame/head/density.ts, frontend/frame/head/font-scale.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| product-item.js click | static/js/foms/product-item.js:140, static/js/foms/product-item.js:215 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| product-item.js keydown | static/js/foms/product-item.js:147 |  | frontend/frame/files/inspect-viewer.ts, frontend/frame/pieces/drawing-alert-sound.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| product-item.js input | static/js/foms/product-item.js:224, static/js/foms/product-item.js:280 |  | frontend/account/main.ts, frontend/frame/pieces/mobile-select.ts 등 6곳 | 누르기 account_login, 누르기 account_requests |
| product-item.js foms-inline-saved | static/js/foms/product-item.js:329 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js DOMContentLoaded | static/js/foms/product-item.js:336 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| product-item.js foms:wizard-product-added | static/js/foms/product-item.js:339 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| scroll-stuck-probe.js touchstart | static/js/foms/scroll-stuck-probe.js:92 |  | frontend/frame/write/scroll-stuck.ts, frontend/frame/pieces/lightbox-gestures.ts 등 7곳 | 누르기 frame_looks, 누르기 frame_menu |
| scroll-stuck-probe.js touchend | static/js/foms/scroll-stuck-probe.js:99 |  | frontend/frame/write/scroll-stuck.ts, frontend/frame/pieces/drawing-alert-sound.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| split-shell.js click | static/js/foms/split-shell.js:22 |  | frontend/frame/shell/anchors.ts, frontend/frame/shell/fragment-loader.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| split-shell.js load | static/js/foms/split-shell.js:68 |  | frontend/frame/shell/idle.ts, frontend/frame/shell/stylesheets.ts 등 9곳 | 누르기 frame_looks, 누르기 frame_menu |
| split-shell.js DOMContentLoaded | static/js/foms/split-shell.js:97 |  | frontend/frame/shell/phone-shell.ts, frontend/frame/split/main.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| sync.js DOMContentLoaded | static/js/foms/sync.js:288, static/js/foms/sync.js:294 |  | frontend/frame/write/sync-badge.ts, frontend/frame/write/sync.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| sync.js controllerchange | static/js/foms/sync.js:291 |  | frontend/frame/write/sync.ts | 누르기 frame_looks, 누르기 frame_menu |
| tablet-bulk-select.js click | static/js/foms/tablet-bulk-select.js:88, static/js/foms/tablet-bulk-select.js:89, static/js/foms/tablet-bulk-select.js:220 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js pointerdown | static/js/foms/tablet-bulk-select.js:174 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js pointermove | static/js/foms/tablet-bulk-select.js:203 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js pointerup | static/js/foms/tablet-bulk-select.js:216 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js pointercancel | static/js/foms/tablet-bulk-select.js:217 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js change | static/js/foms/tablet-bulk-select.js:247, static/js/foms/tablet-bulk-select.js:259 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js foms:erp-shell-fragment-swapped | static/js/foms/tablet-bulk-select.js:270 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js foms:main-content-swapped | static/js/foms/tablet-bulk-select.js:271 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-density-toggle.js click | static/js/foms/tablet-density-toggle.js:82 |  | frontend/frame/head/density.ts, frontend/frame/pieces/as-kind-toggle.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| tablet-density-toggle.js foms:erp-shell-fragment-swapped | static/js/foms/tablet-density-toggle.js:98 |  | frontend/frame/head/density.ts, frontend/frame/nav/tablet-rail.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| tablet-density-toggle.js foms:main-content-swapped | static/js/foms/tablet-density-toggle.js:99 |  | frontend/frame/head/density.ts, frontend/frame/head/font-scale.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| tablet-density-toggle.js DOMContentLoaded | static/js/foms/tablet-density-toggle.js:102 |  | frontend/frame/pieces/as-kind-toggle.ts, frontend/frame/head/ready.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| tablet-domain-sheets.js click | static/js/foms/tablet-domain-sheets.js:462 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| tablet-rail-nav.js foms:erp-shell-fragment-swapped | static/js/foms/tablet-rail-nav.js:126 |  | frontend/frame/nav/tablet-rail.ts, frontend/frame/nav/bottom-nav.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| tablet-rail-nav.js popstate | static/js/foms/tablet-rail-nav.js:127 |  | frontend/frame/nav/tablet-rail.ts, frontend/frame/nav/bottom-nav.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| tablet-side-sheet.js click | static/js/foms/tablet-side-sheet.js:156, static/js/foms/tablet-side-sheet.js:412 |  | frontend/frame/pieces/side-sheet-panel.ts, frontend/frame/pieces/side-sheet.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| tablet-side-sheet.js keydown | static/js/foms/tablet-side-sheet.js:432 |  | frontend/frame/pieces/side-sheet.ts, frontend/frame/pieces/reason-sheet.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| tablet-side-sheet.js change | static/js/foms/tablet-side-sheet.js:443 |  | frontend/frame/pieces/side-sheet.ts, frontend/frame/pieces/reason-sheet.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| tablet-side-sheet.js foms:main-content-swapped | static/js/foms/tablet-side-sheet.js:454 |  | frontend/frame/pieces/side-sheet.ts, frontend/frame/head/density.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| tablet-side-sheet.js foms:erp-shell-fragment-swapped | static/js/foms/tablet-side-sheet.js:455 |  | frontend/frame/pieces/side-sheet.ts, frontend/frame/nav/tablet-rail.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| tablet-side-sheet.js DOMContentLoaded | static/js/foms/tablet-side-sheet.js:471 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| theme.js click | static/js/foms/theme.js:96 |  | frontend/frame/head/theme.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| theme.js shown.bs.offcanvas | static/js/foms/theme.js:111 |  | frontend/frame/head/theme.ts | 누르기 frame_looks, 누르기 frame_menu |
| theme.js foms:main-content-swapped | static/js/foms/theme.js:124 |  | frontend/frame/head/theme.ts, frontend/frame/head/density.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| theme.js change | static/js/foms/theme.js:134, static/js/foms/theme.js:146 |  | frontend/frame/head/theme.ts, frontend/frame/pieces/as-kind-toggle.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| theme.js DOMContentLoaded | static/js/foms/theme.js:164 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| ui-zoom.js click | static/js/foms/ui-zoom.js:55 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| ui-zoom.js DOMContentLoaded | static/js/foms/ui-zoom.js:67 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| urgent-call.js input | static/js/foms/urgent-call.js:239 |  | frontend/account/main.ts, frontend/frame/pieces/mobile-select.ts 등 6곳 | 누르기 account_login, 누르기 account_requests |
| urgent-call.js click | static/js/foms/urgent-call.js:246 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| urgent-sound.js click | static/js/foms/urgent-sound.js:243, static/js/foms/urgent-sound.js:248 |  | frontend/frame/pieces/drawing-alert-sound.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| urgent-sound.js keydown | static/js/foms/urgent-sound.js:244 |  | frontend/frame/pieces/drawing-alert-sound.ts, frontend/frame/files/inspect-viewer.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| urgent-sound.js shown.bs.modal | static/js/foms/urgent-sound.js:245 |  | frontend/frame/files/schedule-map.ts, frontend/frame/pieces/photo-capture.ts | 화면 frame_layouts |
| urgent-sound.js pagehide | static/js/foms/urgent-sound.js:253 |  | frontend/frame/write/speed.ts | 누르기 frame_looks, 누르기 frame_menu |
| urgent-sound.js pageshow | static/js/foms/urgent-sound.js:262 |  | frontend/frame/nav/main.ts, frontend/frame/runtime/release-watch.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| urgent-sound.js foms:erp-shell-fragment-swapped | static/js/foms/urgent-sound.js:263 |  | frontend/frame/head/density.ts, frontend/frame/nav/bottom-nav.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| visual-viewport.js resize | static/js/foms/visual-viewport.js:25, static/js/foms/visual-viewport.js:27 |  | frontend/frame/head/visual-viewport.ts, frontend/frame/files/inspect-viewer.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| visual-viewport.js scroll | static/js/foms/visual-viewport.js:26 |  | frontend/frame/head/visual-viewport.ts, frontend/frame/files/inspect-window.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| voice-input.js click | static/js/foms/voice-input.js:49 |  | frontend/frame/pieces/voice-input.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| voice-input.js result | static/js/foms/voice-input.js:59 |  | frontend/frame/pieces/voice-input.ts | 누르기 frame_looks, 누르기 frame_menu |
| voice-input.js end | static/js/foms/voice-input.js:74 |  | frontend/frame/pieces/voice-input.ts | 누르기 frame_looks, 누르기 frame_menu |
| voice-input.js error | static/js/foms/voice-input.js:78 |  | frontend/frame/pieces/voice-input.ts, frontend/frame/head/socket.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| voice-input.js DOMContentLoaded | static/js/foms/voice-input.js:115 |  | frontend/frame/pieces/voice-input.ts, frontend/frame/head/ready.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| voice-input.js foms:main-content-swapped | static/js/foms/voice-input.js:124 |  | frontend/frame/pieces/voice-input.ts, frontend/frame/head/density.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| global-nav-runtime.js click | static/js/global-nav-runtime.js:430 |  | frontend/frame/nav/main.ts, frontend/frame/files/inspect-open.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| global-nav-runtime.js mouseover | static/js/global-nav-runtime.js:431 |  | frontend/frame/nav/main.ts, frontend/frame/shell/anchors.ts | 누르기 frame_looks, 누르기 frame_menu |
| global-nav-runtime.js focusin | static/js/global-nav-runtime.js:432 |  | frontend/frame/nav/main.ts, frontend/frame/pieces/as-kind-toggle.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| global-nav-runtime.js popstate | static/js/global-nav-runtime.js:433 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/nav/main.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| global-nav-runtime.js pageshow | static/js/global-nav-runtime.js:434 |  | frontend/frame/nav/main.ts, frontend/frame/runtime/release-watch.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| global-nav-runtime.js load | static/js/global-nav-runtime.js:435 |  | frontend/frame/nav/main.ts, frontend/frame/runtime/wide-surface.ts 등 9곳 | 누르기 frame_looks, 누르기 frame_menu |
| global-nav-runtime.js DOMContentLoaded | static/js/global-nav-runtime.js:439 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/nav/main.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| blueprint-viewer-global.js pageshow | static/js/runtime/blueprint-viewer-global.js:57 |  | frontend/frame/nav/main.ts, frontend/frame/runtime/release-watch.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| blueprint-viewer-global.js DOMContentLoaded | static/js/runtime/blueprint-viewer-global.js:88, static/js/runtime/blueprint-viewer-global.js:188 |  | frontend/frame/tail/blueprint.ts, frontend/frame/viewer/index.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| blueprint-viewer-global.js wheel | static/js/runtime/blueprint-viewer-global.js:195 |  | frontend/frame/viewer/pan-zoom.ts, frontend/frame/pieces/lightbox-gestures.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| blueprint-viewer-global.js mousedown | static/js/runtime/blueprint-viewer-global.js:228 |  | frontend/frame/viewer/pan-zoom.ts, frontend/frame/pieces/lightbox-gestures.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| blueprint-viewer-global.js mousemove | static/js/runtime/blueprint-viewer-global.js:240 |  | frontend/frame/viewer/index.ts, frontend/frame/viewer/pan-zoom.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| blueprint-viewer-global.js mouseup | static/js/runtime/blueprint-viewer-global.js:250 |  | frontend/frame/viewer/pan-zoom.ts, frontend/frame/pieces/lightbox-gestures.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| blueprint-viewer-global.js hidden.bs.modal | static/js/runtime/blueprint-viewer-global.js:258 |  | frontend/frame/tail/blueprint.ts, frontend/frame/files/schedule-map.ts 등 3곳 | 누르기 account_login, 누르기 account_requests |
| column-resizer.js touchmove | static/js/runtime/column-resizer.js:1 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/pieces/preview-gestures.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| column-resizer.js mousemove | static/js/runtime/column-resizer.js:1 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/tail/drag-zoom.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| column-resizer.js touchend | static/js/runtime/column-resizer.js:1 |  | frontend/frame/pieces/drawing-alert-sound.ts, frontend/frame/pieces/lightbox-gestures.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| column-resizer.js mouseup | static/js/runtime/column-resizer.js:1 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/tail/drag-zoom.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| column-resizer.js touchstart | static/js/runtime/column-resizer.js:1 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/pieces/mobile-select.ts 등 7곳 | 누르기 frame_looks, 누르기 frame_menu |
| column-resizer.js mousedown | static/js/runtime/column-resizer.js:1 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/pieces/mobile-select.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| column-resizer.js resize | static/js/runtime/column-resizer.js:1 |  | frontend/frame/files/inspect-viewer.ts, frontend/frame/head/ui-zoom.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-mobile-shell.js click | static/js/runtime/erp-mobile-shell.js:82, static/js/runtime/erp-mobile-shell.js:99 |  | frontend/frame/pieces/mobile-select.ts, frontend/frame/shell/anchors.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-mobile-shell.js DOMContentLoaded | static/js/runtime/erp-mobile-shell.js:135 |  | frontend/frame/shell/phone-shell.ts, frontend/frame/head/ready.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-mobile-shell.js foms:main-content-swapped | static/js/runtime/erp-mobile-shell.js:136 |  | frontend/frame/shell/phone-shell.ts, frontend/frame/shell/swap.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-mobile-shell.js resize | static/js/runtime/erp-mobile-shell.js:138 |  | frontend/frame/files/inspect-viewer.ts, frontend/frame/head/ui-zoom.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js error | static/js/runtime/erp-shell.js:772, static/js/runtime/erp-shell.js:1171 |  | frontend/frame/shell/scripts.ts, frontend/frame/shell/stylesheets.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js hidden.bs. | static/js/runtime/erp-shell.js:961 |  | frontend/frame/shell/bootstrap-cleanup.ts (onHidden) | 시험 tests/frontend/frame/shell-overlays.test.ts |
| erp-shell.js shown.bs. | static/js/runtime/erp-shell.js:963 |  | frontend/frame/shell/bootstrap-cleanup.ts (onShown) | 시험 tests/frontend/frame/shell-overlays.test.ts |
| erp-shell.js load | static/js/runtime/erp-shell.js:1170, static/js/runtime/erp-shell.js:1712 |  | frontend/frame/shell/idle.ts, frontend/frame/shell/stylesheets.ts 등 9곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js click | static/js/runtime/erp-shell.js:1878 |  | frontend/frame/shell/anchors.ts, frontend/frame/shell/fragment-loader.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js mouseover | static/js/runtime/erp-shell.js:1893 |  | frontend/frame/shell/anchors.ts, frontend/frame/nav/main.ts | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js focusin | static/js/runtime/erp-shell.js:1894 |  | frontend/frame/shell/anchors.ts, frontend/frame/nav/main.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js pointerdown | static/js/runtime/erp-shell.js:1896 |  | frontend/frame/shell/anchors.ts, frontend/frame/shell/heartbeat.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js show.bs.offcanvas | static/js/runtime/erp-shell.js:1898 |  | frontend/frame/shell/anchors.ts | 누르기 account_login, 누르기 account_requests |
| erp-shell.js submit | static/js/runtime/erp-shell.js:1900 |  | frontend/frame/shell/anchors.ts | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js popstate | static/js/runtime/erp-shell.js:1939 |  | frontend/frame/shell/anchors.ts, frontend/frame/head/font-scale.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js visibilitychange | static/js/runtime/erp-shell.js:1982 |  | frontend/frame/shell/heartbeat.ts, frontend/frame/runtime/release-watch.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js pageshow | static/js/runtime/erp-shell.js:1989, static/js/runtime/erp-shell.js:2239 |  | frontend/frame/shell/heartbeat.ts, frontend/frame/shell/omitted-surface.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js change | static/js/runtime/erp-shell.js:2234 |  | frontend/frame/shell/omitted-surface.ts, frontend/frame/head/theme.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| erp-shell.js foms:erp-shell-fragment-swapped | static/js/runtime/erp-shell.js:2238 |  | frontend/frame/shell/fragment-loader.ts, frontend/frame/shell/omitted-surface.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| foms-pointer-hint-boot.js change | static/js/runtime/foms-pointer-hint-boot.js:50 |  | frontend/frame/head/theme.ts, frontend/frame/pieces/as-kind-toggle.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-release-watch.js loadend | static/js/runtime/foms-release-watch.js:236 |  | frontend/frame/runtime/write-counter.ts | 시험 tests/frontend/frame/release-watch-work.test.ts |
| foms-release-watch.js input | static/js/runtime/foms-release-watch.js:262 |  | frontend/account/main.ts, frontend/frame/pieces/mobile-select.ts 등 6곳 | 누르기 account_login, 누르기 account_requests |
| foms-release-watch.js change | static/js/runtime/foms-release-watch.js:263 |  | frontend/frame/head/theme.ts, frontend/frame/pieces/as-kind-toggle.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-release-watch.js beforeprint | static/js/runtime/foms-release-watch.js:264 |  | frontend/frame/runtime/safe-to-reload.ts | 누르기 frame_looks, 누르기 frame_menu |
| foms-release-watch.js afterprint | static/js/runtime/foms-release-watch.js:265 |  | frontend/frame/runtime/safe-to-reload.ts | 누르기 frame_looks, 누르기 frame_menu |
| foms-release-watch.js visibilitychange | static/js/runtime/foms-release-watch.js:266 |  | frontend/frame/runtime/release-watch.ts, frontend/frame/shell/heartbeat.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-release-watch.js pageshow | static/js/runtime/foms-release-watch.js:269 |  | frontend/frame/runtime/release-watch.ts, frontend/frame/nav/main.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-release-watch.js online | static/js/runtime/foms-release-watch.js:272 |  | frontend/frame/runtime/release-watch.ts, frontend/frame/write/offline-queue.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-viewport-hint-boot.js change | static/js/runtime/foms-viewport-hint-boot.js:45 |  | frontend/frame/head/theme.ts, frontend/frame/pieces/as-kind-toggle.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-wide-surface-recover.js change | static/js/runtime/foms-wide-surface-recover.js:146 |  | frontend/frame/runtime/wide-surface.ts, frontend/frame/shell/omitted-surface.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-wide-surface-recover.js foms:erp-shell-fragment-swapped | static/js/runtime/foms-wide-surface-recover.js:151 |  | frontend/frame/runtime/wide-surface.ts, frontend/frame/shell/omitted-surface.ts 등 11곳 | 누르기 account_login, 누르기 account_requests |
| foms-wide-surface-recover.js pageshow | static/js/runtime/foms-wide-surface-recover.js:155 |  | frontend/frame/runtime/wide-surface.ts, frontend/frame/shell/omitted-surface.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-wide-surface-recover.js DOMContentLoaded | static/js/runtime/foms-wide-surface-recover.js:164 |  | frontend/frame/runtime/wide-surface.ts, frontend/frame/head/ready.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| foms-wide-surface-recover.js load | static/js/runtime/foms-wide-surface-recover.js:165 |  | frontend/frame/runtime/wide-surface.ts, frontend/frame/head/socket.ts 등 9곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-head-init.js load | static/js/runtime/layout-head-init.js:9 |  | frontend/frame/head/socket.ts, frontend/frame/nav/main.ts 등 9곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-head-init.js error | static/js/runtime/layout-head-init.js:10 |  | frontend/frame/head/socket.ts, frontend/frame/pieces/voice-input.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-chat.js DOMContentLoaded | static/js/runtime/layout-scripts-chat.js:133 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-chat.js click | static/js/runtime/layout-scripts-chat.js:139 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js click | static/js/runtime/layout-scripts-core.js:65, static/js/runtime/layout-scripts-core.js:66, static/js/runtime/layout-scripts-core.js:67, static/js/runtime/layout-scripts-core.js:68, static/js/runtime/layout-scripts-core.js:98 |  | frontend/frame/files/inspect-open.ts, frontend/frame/files/inspect-window.ts 등 33곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js mousemove | static/js/runtime/layout-scripts-core.js:71, static/js/runtime/layout-scripts-core.js:83 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/tail/drag-zoom.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js mouseleave | static/js/runtime/layout-scripts-core.js:74 |  | frontend/frame/viewer/index.ts | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js wheel | static/js/runtime/layout-scripts-core.js:79, static/js/runtime/layout-scripts-core.js:208 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/pieces/preview-gestures.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js mousedown | static/js/runtime/layout-scripts-core.js:82, static/js/runtime/layout-scripts-core.js:209 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/pieces/mobile-select.ts 등 4곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js mouseup | static/js/runtime/layout-scripts-core.js:84 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/tail/drag-zoom.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js keydown | static/js/runtime/layout-scripts-core.js:87 |  | frontend/frame/files/inspect-viewer.ts, frontend/frame/pieces/drawing-alert-sound.ts 등 13곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js load | static/js/runtime/layout-scripts-core.js:90, static/js/runtime/layout-scripts-core.js:207 |  | frontend/frame/head/socket.ts, frontend/frame/nav/main.ts 등 9곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js resize | static/js/runtime/layout-scripts-core.js:91 |  | frontend/frame/files/inspect-viewer.ts, frontend/frame/head/ui-zoom.ts 등 5곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js touchstart | static/js/runtime/layout-scripts-core.js:104 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/pieces/mobile-select.ts 등 7곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js touchmove | static/js/runtime/layout-scripts-core.js:105 |  | frontend/frame/pieces/lightbox-gestures.ts, frontend/frame/pieces/preview-gestures.ts 등 3곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js touchend | static/js/runtime/layout-scripts-core.js:106 |  | frontend/frame/pieces/drawing-alert-sound.ts, frontend/frame/pieces/lightbox-gestures.ts 등 6곳 | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js touchcancel | static/js/runtime/layout-scripts-core.js:107 |  | frontend/frame/viewer/touch.ts | 누르기 frame_looks, 누르기 frame_menu |
| layout-scripts-core.js DOMContentLoaded | static/js/runtime/layout-scripts-core.js:697 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| script.js DOMContentLoaded | static/js/runtime/script.js:6 |  | frontend/frame/head/ready.ts, frontend/frame/head/socket.ts 등 24곳 | 누르기 frame_looks, 누르기 frame_menu |
| script.js input | static/js/runtime/script.js:43, static/js/runtime/script.js:129 |  | frontend/account/main.ts, frontend/frame/pieces/mobile-select.ts 등 6곳 | 누르기 account_login, 누르기 account_requests |
| script.js change | static/js/runtime/script.js:50, static/js/runtime/script.js:63 |  | frontend/frame/head/theme.ts, frontend/frame/pieces/as-kind-toggle.ts 등 10곳 | 누르기 frame_looks, 누르기 frame_menu |

## JS 부르는 주소 (73)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-schedule-map.js /api/calculate_route | static/js/common/foms-schedule-map.js:5 |  | frontend/frame/files/schedule-map-route.ts | 시험 tests/frontend/frame/files-schedule-map.test.ts |
| foms-schedule-map.js /api/calculate_route?start_lat= | static/js/common/foms-schedule-map.js:141 |  | frontend/frame/files/schedule-map-route.ts | 시험 tests/frontend/frame/files-schedule-map.test.ts |
| bottom-nav-shell.js /erp/dashboard | static/js/foms/bottom-nav-shell.js:8 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/shell/addresses.ts 등 7곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js /erp/measurement | static/js/foms/bottom-nav-shell.js:9 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/shell/addresses.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js /erp/drawing-workbench | static/js/foms/bottom-nav-shell.js:10 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/shell/addresses.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js /erp/production | static/js/foms/bottom-nav-shell.js:11 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/shell/addresses.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js /erp/shipment | static/js/foms/bottom-nav-shell.js:12 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/shell/addresses.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js /erp/as | static/js/foms/bottom-nav-shell.js:13 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/nav/tablet-rail.ts 등 5곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js /erp/construction | static/js/foms/bottom-nav-shell.js:14 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/shell/addresses.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js /erp/completion | static/js/foms/bottom-nav-shell.js:15 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/shell/addresses.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js /erp/history | static/js/foms/bottom-nav-shell.js:16 |  | frontend/frame/nav/bottom-nav.ts, frontend/frame/shell/addresses.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| bottom-nav-shell.js /erp/my-commission | static/js/foms/bottom-nav-shell.js:18 |  | frontend/frame/nav/bottom-nav.ts | 화면 frame_menu_pc, 화면 frame_menu_phone |
| draft-device.js /api/erp/order-draft | static/js/foms/draft-device.js:21 |  | frontend/frame/write/old-drafts.ts | 누르기 account_login, 누르기 account_requests |
| draft.js /api/erp/order-draft | static/js/foms/draft.js:10 |  | frontend/frame/write/old-drafts.ts | 누르기 account_login, 누르기 account_requests |
| draft_resume.js /add?key= | static/js/foms/draft_resume.js:8, static/js/foms/draft_resume.js:181 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| draft_resume.js /api/erp/order-draft/list | static/js/foms/draft_resume.js:18 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| draft_resume.js /api/erp/order-draft | static/js/foms/draft_resume.js:19 |  | frontend/frame/write/old-drafts.ts | 누르기 account_login, 누르기 account_requests |
| erp-mine-only.js /erp/ | static/js/foms/erp-mine-only.js:9 |  | frontend/frame/pieces/mine-address.ts, templates/frame/scripts/erp_page.html 등 17곳 | 누르기 account_login, 누르기 account_requests |
| erp-mine-only.js /erp/dashboard | static/js/foms/erp-mine-only.js:10 |  | frontend/frame/pieces/mine-address.ts, frontend/frame/nav/bottom-nav.ts 등 7곳 | 누르기 account_login, 누르기 account_requests |
| foms-floor-alarm.js /api/production/alarms/pending | static/js/foms/foms-floor-alarm.js:13 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js /erp/production/home | static/js/foms/foms-floor-alarm.js:13 |  | frontend/frame/pieces/partner-filter.ts, frontend/frame/shell/addresses.ts | 누르기 account_login, 누르기 account_requests |
| foms-floor-alarm.js /erp/api/notifications/ | static/js/foms/foms-floor-alarm.js:55 |  | frontend/frame/pieces/drawing-alert-post.ts, frontend/frame/tail/bell-count.ts | 누르기 account_login, 누르기 account_requests |
| foms-nav-triage-badge.js /admin/naver-ingest/triage/pending-count | static/js/foms/foms-nav-triage-badge.js:18 |  | frontend/frame/nav/triage-badge.ts | 누르기 account_login, 누르기 account_requests |
| foms-qr-scan.js /erp/orders/ | static/js/foms/foms-qr-scan.js:91 |  | frontend/frame/pieces/qr-scan.ts, frontend/frame/shell/fragment-loader.ts | 누르기 frame_shell, 화면 frame_menu_pc |
| foms-qr-scan.js /erp/ | static/js/foms/foms-qr-scan.js:96 |  | frontend/frame/pieces/qr-scan.ts, frontend/frame/nav/bottom-nav.ts 등 17곳 | 누르기 account_login, 누르기 account_requests |
| fragment-loader.js /erp/orders/ | static/js/foms/fragment-loader.js:101 |  | frontend/frame/shell/fragment-loader.ts, frontend/frame/pieces/qr-scan.ts | 누르기 frame_shell, 화면 frame_menu_pc |
| graft-cells.js /api/erp-actions | static/js/foms/graft-cells.js:23 |  | frontend/frame/pieces/graft-cells-data.ts | 시험 tests/frontend/frame/pieces-graft-cells.test.ts |
| graft-cells.js /proposals/ | static/js/foms/graft-cells.js:203, static/js/foms/graft-cells.js:215 |  | frontend/frame/pieces/graft-cells-box.ts | 시험 tests/frontend/frame/pieces-graft-cells.test.ts |
| inline-edit.js /api/orders/ | static/js/foms/inline-edit.js:60, static/js/foms/inline-edit.js:219 |  | frontend/frame/tail/blueprint.ts, frontend/frame/write/drain.ts | 누르기 frame_shell, 화면 frame_layouts |
| mobile-detail-delete.js /api/orders/ | static/js/foms/mobile-detail-delete.js:103, static/js/foms/mobile-detail-delete.js:241 |  | frontend/frame/tail/blueprint.ts, frontend/frame/write/drain.ts | 누르기 frame_shell, 화면 frame_layouts |
| mobile-tower-colors.js /erp/dashboard/calendar-colors | static/js/foms/mobile-tower-colors.js:41 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js /erp/dashboard/field-ops | static/js/foms/mobile-tower.js:48 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js /erp/dashboard/field-calendar | static/js/foms/mobile-tower.js:50 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| scroll-stuck-probe.js /api/foms/rum | static/js/foms/scroll-stuck-probe.js:16 |  | frontend/frame/write/scroll-stuck.ts, frontend/frame/write/speed.ts | 누르기 account_login, 누르기 account_requests |
| tablet-domain-sheets.js /api/orders/ | static/js/foms/tablet-domain-sheets.js:123, static/js/foms/tablet-domain-sheets.js:167, static/js/foms/tablet-domain-sheets.js:325, static/js/foms/tablet-domain-sheets.js:383 |  | frontend/frame/tail/blueprint.ts, frontend/frame/write/drain.ts | 누르기 frame_shell, 화면 frame_layouts |
| tablet-domain-sheets.js /production/start | static/js/foms/tablet-domain-sheets.js:195 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js /production/complete | static/js/foms/tablet-domain-sheets.js:216 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js /production/rework | static/js/foms/tablet-domain-sheets.js:253 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js /production/cancel | static/js/foms/tablet-domain-sheets.js:265 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js /production/uncomplete | static/js/foms/tablet-domain-sheets.js:278, static/js/foms/tablet-domain-sheets.js:281 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js /production/hold | static/js/foms/tablet-domain-sheets.js:325 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js /production/change-ack | static/js/foms/tablet-domain-sheets.js:383 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js /api/erp/shipment/update/ | static/js/foms/tablet-domain-sheets.js:425 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-rail-nav.js /erp/ashley | static/js/foms/tablet-rail-nav.js:84 |  | frontend/frame/nav/tablet-rail.ts | 시험 tests/frontend/frame/nav-bars.test.ts |
| tablet-rail-nav.js /erp/as | static/js/foms/tablet-rail-nav.js:84 |  | frontend/frame/nav/tablet-rail.ts, frontend/frame/nav/bottom-nav.ts 등 5곳 | 누르기 account_login, 누르기 account_requests |
| tablet-side-sheet.js /api/foms/fragment/order/ | static/js/foms/tablet-side-sheet.js:92 |  | frontend/frame/pieces/side-sheet-panel.ts | 시험 tests/frontend/frame/side-sheet.test.ts |
| tablet-side-sheet.js /edit?open=erp-order | static/js/foms/tablet-side-sheet.js:92 |  | frontend/frame/pieces/side-sheet-panel.ts | 누르기 account_login, 누르기 account_requests |
| urgent-call.js /erp/api/urgent-targets | static/js/foms/urgent-call.js:147 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js /erp/api/urgent-call | static/js/foms/urgent-call.js:211 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| blueprint-viewer-global.js /api/orders/${orderId}/blueprint | static/js/runtime/blueprint-viewer-global.js:149 |  | frontend/frame/tail/blueprint.ts, frontend/frame/tail/main.ts | 시험 tests/frontend/frame/tail-blueprint.test.ts |
| erp-mobile-shell.js /erp/dashboard | static/js/runtime/erp-mobile-shell.js:113 |  | frontend/frame/shell/addresses.ts, frontend/frame/shell/phone-shell.ts 등 7곳 | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/dashboard | static/js/runtime/erp-shell.js:13, static/js/runtime/erp-shell.js:26, static/js/runtime/erp-shell.js:47 |  | frontend/frame/shell/addresses.ts, frontend/frame/shell/phone-shell.ts 등 7곳 | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/measurement | static/js/runtime/erp-shell.js:14, static/js/runtime/erp-shell.js:27, static/js/runtime/erp-shell.js:50 |  | frontend/frame/shell/addresses.ts, frontend/frame/nav/bottom-nav.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/drawing-workbench | static/js/runtime/erp-shell.js:15, static/js/runtime/erp-shell.js:28 |  | frontend/frame/shell/addresses.ts, frontend/frame/nav/bottom-nav.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/production/home | static/js/runtime/erp-shell.js:16, static/js/runtime/erp-shell.js:29, static/js/runtime/erp-shell.js:45, static/js/runtime/erp-shell.js:54 |  | frontend/frame/shell/addresses.ts, frontend/frame/pieces/partner-filter.ts | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/shipment | static/js/runtime/erp-shell.js:17, static/js/runtime/erp-shell.js:30 |  | frontend/frame/shell/addresses.ts, frontend/frame/nav/bottom-nav.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/as | static/js/runtime/erp-shell.js:18, static/js/runtime/erp-shell.js:31 |  | frontend/frame/shell/addresses.ts, frontend/frame/nav/bottom-nav.ts 등 5곳 | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/construction/dashboard | static/js/runtime/erp-shell.js:19, static/js/runtime/erp-shell.js:32 |  | frontend/frame/shell/addresses.ts, frontend/frame/pieces/partner-filter.ts | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/completion | static/js/runtime/erp-shell.js:20, static/js/runtime/erp-shell.js:33 |  | frontend/frame/shell/addresses.ts, frontend/frame/nav/bottom-nav.ts 등 4곳 | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/history/ | static/js/runtime/erp-shell.js:21, static/js/runtime/erp-shell.js:34 |  | frontend/frame/shell/addresses.ts, frontend/frame/pieces/partner-filter.ts | 누르기 account_login, 누르기 account_requests |
| erp-shell.js /erp/shipment-settings | static/js/runtime/erp-shell.js:379 |  | frontend/frame/shell/addresses.ts | 누르기 frame_shell, 화면 frame_layouts |
| foms-release-watch.js /api/foms/release | static/js/runtime/foms-release-watch.js:27 |  | frontend/frame/runtime/release-watch.ts | 시험 tests/frontend/frame/release-watch.test.ts |
| layout-scripts-chat.js /erp/api/notifications/badge | static/js/runtime/layout-scripts-chat.js:77 |  | frontend/frame/tail/bell-count.ts | 누르기 account_login, 누르기 account_requests |
| layout-scripts-chat.js /erp/api/notifications?limit=10 | static/js/runtime/layout-scripts-chat.js:202 |  | 없앰: 이 파일을 싣는 화면이 없다 | 쓰는 곳이 없음을 확인 |
| layout-scripts-chat.js /erp/api/notifications/${id}/read | static/js/runtime/layout-scripts-chat.js:239 |  | frontend/frame/pieces/drawing-alert-notice.ts, frontend/frame/pieces/drawing-alert-post.ts 등 3곳 | 시험 tests/frontend/frame/tail-bell.test.ts |
| layout-scripts-chat.js /erp/notifications/${encodeURIComponent | static/js/runtime/layout-scripts-chat.js:244 |  | frontend/frame/pieces/drawing-alert-data.ts | 시험 tests/frontend/frame/tail-bell.test.ts |
| layout-scripts-chat.js /erp/api/notifications/read-all | static/js/runtime/layout-scripts-chat.js:253 |  | 없앰: 이 파일을 싣는 화면이 없다 | 쓰는 곳이 없음을 확인 |
| layout-scripts-chat.js /erp/api/notifications/archive-all | static/js/runtime/layout-scripts-chat.js:264 |  | 없앰: 이 파일을 싣는 화면이 없다 | 쓰는 곳이 없음을 확인 |
| layout-scripts-core.js /api/files/download/ | static/js/runtime/layout-scripts-core.js:132 |  | frontend/frame/viewer/addresses.ts | 시험 tests/frontend/frame/viewer.test.ts |
| layout-scripts-core.js /api/files/view/ | static/js/runtime/layout-scripts-core.js:132, static/js/runtime/layout-scripts-core.js:690 |  | frontend/frame/viewer/addresses.ts | 시험 tests/frontend/frame/viewer.test.ts |
| layout-scripts-core.js /api/files/view/${encodePath | static/js/runtime/layout-scripts-core.js:133 |  | frontend/frame/viewer/addresses.ts | 시험 tests/frontend/frame/viewer.test.ts |
| layout-scripts-core.js /api/files/download/${encodePath | static/js/runtime/layout-scripts-core.js:134 |  | frontend/frame/viewer/addresses.ts | 시험 tests/frontend/frame/viewer.test.ts |
| script.js /edit/ | static/js/runtime/script.js:27 |  | frontend/frame/runtime/common-form.ts | 누르기 account_login, 누르기 account_requests |

## 화면 요소 (123)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-mobile-select.js <select> class= 는 데이터 소스로 그대로 유지(change 계약·폼 제출 보존). 모바일 | static/js/components/foms-mobile-select.js:4 |  | 없앰: 쪽지의 글이 표로 잡힌 줄(실제 요소가 아님) | 쓰는 곳이 없음을 확인 |
| foms-mobile-select.js <button> aria-label=닫기 ✕ | static/js/components/foms-mobile-select.js:58 | type=button | frontend/frame/pieces/mobile-select.ts (foms-msel-sheet__close) | 시험 tests/frontend/frame/pieces-mobile-select.test.ts |
| foms-mobile-select.js <button> class=foms-msel-opt | static/js/components/foms-mobile-select.js:93 |  | frontend/frame/pieces/mobile-select.ts | 시험 tests/frontend/frame/pieces-mobile-select.test.ts |
| foms-mobile-select.js <input> class= | static/js/components/foms-mobile-select.js:103 |  | 없앰: 쪽지의 글이 표로 잡힌 줄(실제 요소가 아님) | 쓰는 곳이 없음을 확인 |
| a2hs-prompt.js <button> data-a2hs-install 설치 | static/js/foms/a2hs-prompt.js:48 | type=button | frontend/frame/write/add-to-home.ts | 시험 tests/frontend/frame/speed-and-add.test.ts |
| a2hs-prompt.js <button> data-a2hs-dismiss 나중에 | static/js/foms/a2hs-prompt.js:49 | type=button | frontend/frame/write/add-to-home.ts | 시험 tests/frontend/frame/speed-and-add.test.ts |
| draft.js <input> class= | static/js/foms/draft.js:245 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| draft_resume.js <a> class= )라 지우기 버튼을 그 안에 넣을 수 없다(중첩 인터랙티브 — * 모바일 | static/js/foms/draft_resume.js:164 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| draft_resume.js <a> class=foms-draft-resume__row | static/js/foms/draft_resume.js:179 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| draft_resume.js <div> data-draft-key | static/js/foms/draft_resume.js:208 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| draft_resume.js <button> class=foms-draft-resume__delete \u2715 | static/js/foms/draft_resume.js:212 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js <div> data-foms-floor-band | static/js/foms/foms-floor-alarm.js:99 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js <button> class=foms-floor-band__go | static/js/foms/foms-floor-alarm.js:102 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js <button> class=foms-floor-band__ok | static/js/foms/foms-floor-alarm.js:104 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-qr-scan.js <button> data-foms-qr-scan-close 닫기 | static/js/foms/foms-qr-scan.js:51 | type=button | frontend/frame/pieces/qr-scan.ts | 시험 tests/frontend/frame/pieces-qr-scan.test.ts |
| foms-qr-scan.js <div> id QR 스캔 | static/js/foms/foms-qr-scan.js:40 |  | frontend/frame/pieces/qr-scan.ts | 시험 tests/frontend/frame/pieces-qr-scan.test.ts |
| foms-reason-sheet.js <input> data-foms-reason-option | static/js/foms/foms-reason-sheet.js:114 |  | frontend/frame/pieces/reason-view.ts | 시험 tests/frontend/frame/pieces-reason-sheet.test.ts |
| fragment-loader.js <a> href=/erp/orders/' + m[1] + '/mobile 상세 | static/js/foms/fragment-loader.js:101 |  | frontend/frame/shell/fragment-loader.ts, frontend/frame/pieces/qr-scan.ts | 화면 frame_menu_pc, 화면 frame_layouts |
| fragment-loader.js <button> class=foms-fragment-retry foms-tablet-sheet__retry 다시 시도 | static/js/foms/fragment-loader.js:114 | type=button | frontend/frame/shell/fragment-loader.ts | 시험 tests/frontend/frame/fragment-loader.test.ts |
| graft-cells.js <span> data-foms-erp-no-shell AI 제안 · | static/js/foms/graft-cells.js:122 |  | frontend/frame/pieces/graft-cells-paint.ts, frontend/frame/shell/anchors.ts 등 4곳 | 시험 tests/frontend/frame/pieces-graft-cells.test.ts |
| inline-edit.js <button> class=foms-inline-toast__undo 실행 취소 | static/js/foms/inline-edit.js:43 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js <button> class=foms-btn foms-btn--sm foms-inline-save-btn 저장 | static/js/foms/inline-edit.js:146 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-detail-delete.js <div> class=foms-mdel-toast | static/js/foms/mobile-detail-delete.js:55 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-detail-delete.js <button> class=foms-mdel-toast__action | static/js/foms/mobile-detail-delete.js:64 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-detail-delete.js <input> class= | static/js/foms/mobile-detail-delete.js:201 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js <button> aria-label=접기 ⌃ | static/js/foms/product-item.js:126 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js <input> class= | static/js/foms/product-item.js:224, static/js/foms/product-item.js:280 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js <button> class=foms-tablet-bulk-bar__action 상태 일괄 변경 | static/js/foms/tablet-bulk-select.js:84 | type=button | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js <button> class=foms-tablet-bulk-bar__clear 선택 해제 | static/js/foms/tablet-bulk-select.js:85 | type=button | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-bulk-select.js <div> aria-label=선택 작업 선택 작업 | static/js/foms/tablet-bulk-select.js:77 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-side-sheet.js <a> class= ): data-foms-erp-no-shell 로 erp-shell 인터 | static/js/foms/tablet-side-sheet.js:81 |  | 없앰: 쪽지의 글이 표로 잡힌 줄(실제 요소가 아님) | 쓰는 곳이 없음을 확인 |
| tablet-side-sheet.js <button> aria-label=닫기 ✕ | static/js/foms/tablet-side-sheet.js:148 | type=button | frontend/frame/pieces/side-sheet-panel.ts (foms-tablet-sheet__close) | 시험 tests/frontend/frame/side-sheet.test.ts |
| urgent-call.js <button> data-foms-urgent-remove | static/js/foms/urgent-call.js:80 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js <button> data-foms-urgent-team | static/js/foms/urgent-call.js:121 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js <button> data-foms-urgent-target | static/js/foms/urgent-call.js:132 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js <input> class= | static/js/foms/urgent-call.js:239 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| voice-input.js <button> aria-label=음성 입력 음성 입력 | static/js/foms/voice-input.js:37 |  | frontend/frame/pieces/voice-input.ts | 화면 frame_menu_pc, 화면 frame_menu_phone |
| voice-input.js <input> class= | static/js/foms/voice-input.js:71 |  | 없앰: 쪽지의 글이 표로 잡힌 줄(실제 요소가 아님) | 쓰는 곳이 없음을 확인 |
| blueprint-viewer-global.js <a> class= | static/js/runtime/blueprint-viewer-global.js:138 |  | 없앰: 이 파일을 싣는 화면이 없다 | 쓰는 곳이 없음을 확인 |
| erp-shell.js <a> class= or | static/js/runtime/erp-shell.js:5 |  | 없앰: 옛 파일 머리말의 설명 글이고 화면에 그리는 것이 아님 | 머리말 글이라 볼 것 없음 |
| erp-shell.js <form> class= . * Excluded from shell swap + prefetch: | static/js/runtime/erp-shell.js:5 |  | 없앰: 쪽지의 글이 표로 잡힌 줄(실제 요소가 아님) | 쓰는 곳이 없음을 확인 |
| erp-shell.js <div> id=foms-erp-shell-loading-overlay | static/js/runtime/erp-shell.js:244 |  | frontend/frame/shell/loading.ts (foms-erp-shell-loading-overlay) | 화면 frame_layouts, 누르기 frame_menu |
| foms-release-watch.js <input> class= | static/js/runtime/foms-release-watch.js:262 |  | 없앰: 쪽지의 글이 표로 잡힌 줄(실제 요소가 아님) | 쓰는 곳이 없음을 확인 |
| layout-scripts-chat.js <div> class=list-group-item notification-item ${isUnread ? 'unread' : ''} | static/js/runtime/layout-scripts-chat.js:216 | onclick=readGlobalNotification(${noti.id}) | 없앰: 이 파일을 싣는 화면이 없다 | 쓰는 곳이 없음을 확인 |
| script.js <input> class= | static/js/runtime/script.js:43, static/js/runtime/script.js:129 |  | 없앰: 쪽지의 글이 표로 잡힌 줄(실제 요소가 아님) | 쓰는 곳이 없음을 확인 |
| add_user.html <form> class= | templates/auth/add_user.html:39 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <input> id=username | templates/auth/add_user.html:42 | type=text | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <input> id=password | templates/auth/add_user.html:47 | type=password | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <input> id=name | templates/auth/add_user.html:53 | type=text | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <select> id=role | templates/auth/add_user.html:57 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <select> id=team | templates/auth/add_user.html:65 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <input> id=production_parts_{{ part_key }} | templates/auth/add_user.html:78 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <select> id=production_factory | templates/auth/add_user.html:88 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <input> id=production_lead | templates/auth/add_user.html:97 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <input> id=as_installer | templates/auth/add_user.html:103 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <input> name=production_pen_fields | templates/auth/add_user.html:110 | type=hidden | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <input> id=production_pen_write | templates/auth/add_user.html:112 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <input> id=production_pen_first | templates/auth/add_user.html:117 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <select> id=production_lang | templates/auth/add_user.html:126 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <a> href={{ url_for('auth.user_list') }} 취소 | templates/auth/add_user.html:134 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| add_user.html <button> class=btn btn-primary 사용자 추가 | templates/auth/add_user.html:135 | type=submit | frontend/frame/pieces/preview-window.ts, templates/account/login.html 등 7곳 | 화면 frame_menu_pc, 화면 frame_menu_phone |
| edit_user.html <form> class= | templates/auth/edit_user.html:50 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=username | templates/auth/edit_user.html:54, templates/auth/edit_user.html:58 | type=text | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=name | templates/auth/edit_user.html:65 | type=text | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <select> id=role | templates/auth/edit_user.html:70 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <select> id=team | templates/auth/edit_user.html:84 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=production_parts_{{ part_key }} | templates/auth/edit_user.html:101 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <select> id=production_factory | templates/auth/edit_user.html:111 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=production_lead | templates/auth/edit_user.html:120 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=as_installer | templates/auth/edit_user.html:126 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> name=production_pen_fields | templates/auth/edit_user.html:133 | type=hidden | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=production_pen_write | templates/auth/edit_user.html:135 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=production_pen_first | templates/auth/edit_user.html:140 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <select> id=production_lang | templates/auth/edit_user.html:150 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=is_active | templates/auth/edit_user.html:158 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=sender_phone | templates/auth/edit_user.html:164 | type=text | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=channel_drawing_group_id | templates/auth/edit_user.html:171 | type=text | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> name=notif_form_present | templates/auth/edit_user.html:181 | type=hidden | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <button> data-notif-all-on 모두 받기 | templates/auth/edit_user.html:185 | type=button | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=notif_group_{{ group.key }} {{ group.label }} 묶음 전체 받기 | templates/auth/edit_user.html:193 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <button> data-notif-toggle {{ '접기' if group_open else '펼치기' }} | templates/auth/edit_user.html:196 | type=button | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=notif_on_{{ group.key }}_{{ loop.index }} | templates/auth/edit_user.html:201 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> name=menu_form_present | templates/auth/edit_user.html:214 | type=hidden | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <button> data-menu-reset 팀 기본값으로 | templates/auth/edit_user.html:219 | type=button | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <button> data-menu-zero-close 닫기 | templates/auth/edit_user.html:223 | type=button | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id | templates/auth/edit_user.html:229 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <input> id=new_password | templates/auth/edit_user.html:244 | type=password | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <a> href={{ url_for('auth.user_list') }} 취소 | templates/auth/edit_user.html:249 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| edit_user.html <button> class=btn btn-primary 정보 수정 | templates/auth/edit_user.html:250 | type=submit | templates/account/profile.html, frontend/frame/pieces/preview-window.ts 등 7곳 | 화면 frame_menu_pc, 화면 frame_menu_phone |
| login.html <form> action={{ url_for('auth.login') }} | templates/auth/login.html:37 |  | templates/account/login.html (auth.login) | 답 account, 누르기 account_login |
| login.html <input> name=next | templates/auth/login.html:38 | type=hidden | templates/account/login.html | 누르기 account_login, 누르기 account_requests |
| login.html <input> id=username | templates/auth/login.html:41 | type=text | templates/account/login.html, templates/account/password_reset_request.html 등 4곳 | 화면 frame_layouts, 누르기 account_login |
| login.html <input> id=password | templates/auth/login.html:47 | type=password | templates/account/login.html, templates/account/register.html | 누르기 account_login, 누르기 account_requests |
| login.html <button> class=btn btn-primary 로그인 | templates/auth/login.html:52 | type=submit | templates/account/login.html, templates/account/password_reset_request.html 등 7곳 | 화면 frame_menu_pc, 화면 frame_menu_phone |
| login.html <a> href={{ url_for('auth.register') }} 회원가입 | templates/auth/login.html:57 |  | templates/account/login.html (auth.register) | 답 account, 누르기 account_login |
| login.html <a> href={{ url_for('auth.password_reset_request') }} 비밀번호 재설정 요청 | templates/auth/login.html:59 |  | templates/account/login.html (auth.password_reset_request) | 답 account, 누르기 account_login |
| profile.html <form> class= | templates/auth/profile.html:35 |  | templates/account/profile.html (post) | 답 account, 누르기 account_requests |
| profile.html <input> id=username | templates/auth/profile.html:38 | type=text | templates/account/profile.html, templates/account/login.html 등 4곳 | 화면 frame_layouts, 누르기 account_login |
| profile.html <input> id=name | templates/auth/profile.html:42 | type=text | templates/account/profile.html, templates/account/register.html | 화면 frame_layouts, 누르기 account_login |
| profile.html <input> id=current_password | templates/auth/profile.html:48 | type=password | templates/account/profile.html | 화면 frame_layouts, 누르기 account_login |
| profile.html <input> id=new_password | templates/auth/profile.html:52 | type=password | templates/account/profile.html | 화면 frame_layouts, 누르기 account_login |
| profile.html <input> id=confirm_password | templates/auth/profile.html:56 | type=password | templates/account/profile.html, templates/account/register.html | 화면 frame_layouts, 누르기 account_login |
| profile.html <button> class=btn btn-primary 정보 저장 | templates/auth/profile.html:60 | type=submit | templates/account/profile.html, frontend/frame/pieces/preview-window.ts 등 7곳 | 화면 frame_menu_pc, 화면 frame_menu_phone |
| register.html <form> class= | templates/auth/register.html:43 |  | templates/account/register.html (post) | 답 account, 누르기 account_requests |
| register.html <input> id=username | templates/auth/register.html:46 | type=text | templates/account/register.html, templates/account/login.html 등 4곳 | 화면 frame_layouts, 누르기 account_login |
| register.html <input> id=name | templates/auth/register.html:51 | type=text | templates/account/register.html, templates/account/profile.html | 화면 frame_layouts, 누르기 account_login |
| register.html <select> id=team | templates/auth/register.html:56 |  | templates/account/register.html | 누르기 account_requests |
| register.html <input> id=password | templates/auth/register.html:67 | type=password | templates/account/register.html, templates/account/login.html | 누르기 account_login, 누르기 account_requests |
| register.html <input> id=confirm_password | templates/auth/register.html:72 | type=password | templates/account/register.html, templates/account/profile.html | 화면 frame_layouts, 누르기 account_login |
| register.html <button> class=btn btn-primary 관리자 등록가입 신청 | templates/auth/register.html:77 | type=submit | templates/account/register.html, frontend/frame/pieces/preview-window.ts 등 7곳 | 화면 frame_menu_pc, 화면 frame_menu_phone |
| register.html <a> href={{ url_for('auth.login') }} 로그인 | templates/auth/register.html:81 |  | templates/account/register.html (auth.login) | 답 account, 누르기 account_requests |
| team_menus.html <form> id=team-{{ box.key }} | templates/auth/team_menus.html:17 |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| team_menus.html <input> name=team | templates/auth/team_menus.html:21 | type=hidden | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| team_menus.html <input> name=base_version | templates/auth/team_menus.html:22 | type=hidden | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| team_menus.html <button> data-bs-dismiss=alert 닫기 | templates/auth/team_menus.html:32 | type=button | templates/frame/flash.html | 누르기 account_login, 누르기 account_requests |
| team_menus.html <input> id | templates/auth/team_menus.html:40 | type=checkbox | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| team_menus.html <button> data-team-menu-first 처음 값으로 | templates/auth/team_menus.html:54 | type=button | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| team_menus.html <button> class=btn btn-primary foms-team-menus__btn 저장 | templates/auth/team_menus.html:55 | type=submit | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| foms_kv.html <a> href=tel:{{ tel_value ¦ replace('-', '') ¦ replace(' ', '') }} 전화 | templates/macros/foms_kv.html:9 |  | templates/frame/pieces/kv.html, templates/frame/pieces/queue_card_body.html 등 3곳 | 화면 frame_menu_pc, 화면 frame_layouts |
| foms_kv.html <a> href=https://map.kakao.com/?q={{ map_query ¦ urlencode }} 지도 | templates/macros/foms_kv.html:12 |  | templates/frame/pieces/kv.html, templates/frame/pieces/queue_card_body.html | 화면 frame_layouts, 누르기 frame_shell |
| foms_kv.html <a> href=mailto:{{ mail_value }} 메일 | templates/macros/foms_kv.html:15 |  | templates/frame/pieces/kv.html | 시험 tests/areas/frame/test_shared_macros.py |
| foms_kv.html <a> href={{ href }} {{ href_label or '열기' }} | templates/macros/foms_kv.html:18 |  | templates/frame/pieces/kv.html | 시험 tests/areas/frame/test_shared_macros.py |
| foms_kv.html <button> data-copy-value={{ copy_value }} 복사 | templates/macros/foms_kv.html:21 | type=button | templates/frame/pieces/kv.html | 시험 tests/areas/frame/test_shared_macros.py |

## JS 누르는 자리 (70)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms-mobile-select.js .foms-field, .mb-3, .form-group, .field, td, [class*='col-'] | static/js/components/foms-mobile-select.js:73 |  | frontend/frame/pieces/mobile-select.ts (labelFor) | 시험 tests/frontend/frame/pieces-mobile-select.test.ts |
| foms-mobile-select.js select | static/js/components/foms-mobile-select.js:136, static/js/components/foms-mobile-select.js:144, static/js/components/foms-mobile-select.js:165 |  | frontend/frame/pieces/mobile-select.ts | 시험 tests/frontend/frame/pieces-mobile-select.test.ts |
| bottom-nav-shell.js .erp-mobile-bottom-nav__item | static/js/foms/bottom-nav-shell.js:77 |  | frontend/frame/nav/bottom-nav.ts | 누르기 account_login, 누르기 account_requests |
| erp-mine-only.js a[href] | static/js/foms/erp-mine-only.js:237 |  | frontend/frame/pieces/mine-only.ts | 시험 tests/frontend/frame/mine-only.test.ts |
| erp-mine-only.js [data-foms-mytasks-toggle] | static/js/foms/erp-mine-only.js:273 |  | frontend/frame/pieces/mine-only.ts, frontend/frame/pieces/mine-screen.ts | 누르기 account_login, 누르기 account_requests |
| foms-floor-alarm.js header | static/js/foms/foms-floor-alarm.js:97 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-qr-scan.js [data-foms-qr-scan-open] | static/js/foms/foms-qr-scan.js:150 |  | frontend/frame/pieces/qr-scan.ts | 누르기 account_login, 누르기 account_requests |
| foms-qr-scan.js [data-foms-qr-scan-close] | static/js/foms/foms-qr-scan.js:155 |  | frontend/frame/pieces/qr-scan.ts | 시험 tests/frontend/frame/pieces-qr-scan.test.ts |
| foms-reason-sheet.js [data-foms-reason-close] | static/js/foms/foms-reason-sheet.js:226 |  | frontend/frame/pieces/reason-sheet.ts, frontend/frame/pieces/reason-view.ts | 누르기 account_login, 누르기 account_requests |
| foms-reason-sheet.js [data-foms-reason-submit] | static/js/foms/foms-reason-sheet.js:235 |  | frontend/frame/pieces/reason-sheet.ts | 누르기 account_login, 누르기 account_requests |
| foms-reason-sheet.js [data-foms-reason-option] | static/js/foms/foms-reason-sheet.js:242 |  | frontend/frame/pieces/reason-sheet.ts, frontend/frame/pieces/reason-view.ts | 시험 tests/frontend/frame/pieces-reason-sheet.test.ts |
| font-scale.js [data-foms-fs-step],[data-foms-fs-reset] | static/js/foms/font-scale.js:47 |  | frontend/frame/head/font-scale.ts (data-foms-fs) | 누르기 account_login, 누르기 account_requests |
| graft-cells.js a | static/js/foms/graft-cells.js:78 |  | 뺌: 상담 AI · AI 직원 것 | 옮기지 않아 옛 자리 그대로 |
| graft-cells.js [data-graft-act] | static/js/foms/graft-cells.js:223 |  | frontend/frame/pieces/graft-cells-box.ts | 시험 tests/frontend/frame/pieces-graft-cells.test.ts |
| graft-cells.js [data-graft-box] | static/js/foms/graft-cells.js:224 |  | frontend/frame/pieces/graft-cells-box.ts | 시험 tests/frontend/frame/pieces-graft-cells.test.ts |
| haptic.js .foms-btn, .erp-mobile-queue-card__action, [data-foms-haptic] | static/js/foms/haptic.js:12 |  | frontend/frame/pieces/haptic.ts | 시험 tests/frontend/frame/pieces-taps.test.ts |
| inline-edit.js .col-md-6, .col-md-4, .col-12 | static/js/foms/inline-edit.js:144 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js .card | static/js/foms/inline-edit.js:176 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js .erp-item-row | static/js/foms/inline-edit.js:177 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js [data-item-index] | static/js/foms/inline-edit.js:178 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js #erp-items > div | static/js/foms/inline-edit.js:179 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js [data-foms-inline-save-item] | static/js/foms/inline-edit.js:196 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js .card, .erp-item-row, #erp-items > div | static/js/foms/inline-edit.js:198 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| kv-copy.js [data-copy-value] | static/js/foms/kv-copy.js:30 |  | frontend/frame/pieces/kv-copy.ts | 시험 tests/frontend/frame/pieces-taps.test.ts |
| mobile-tower-colors.js [data-foms-colors-open] | static/js/foms/mobile-tower-colors.js:154 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower-colors.js [data-foms-colors-close] | static/js/foms/mobile-tower-colors.js:159 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower-colors.js [data-foms-colors-form] | static/js/foms/mobile-tower-colors.js:165 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower-colors.js [data-foms-colors-sheet] | static/js/foms/mobile-tower-colors.js:170 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js [data-foms-day-tile] | static/js/foms/mobile-tower.js:189 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js [data-foms-cal-month] | static/js/foms/mobile-tower.js:194 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js [data-foms-sheet-close] | static/js/foms/mobile-tower.js:201 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js [data-foms-day-step] | static/js/foms/mobile-tower.js:205 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js [data-foms-day-tab] | static/js/foms/mobile-tower.js:212 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js .erp-remove-item-btn | static/js/foms/product-item.js:141 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js .foms-product-item__expand | static/js/foms/product-item.js:142 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js [data-foms-product-remove] | static/js/foms/product-item.js:217 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js .erp-item-row | static/js/foms/product-item.js:283 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| split-shell.js [data-foms-master-card] | static/js/foms/split-shell.js:23 |  | frontend/frame/split/main.ts | 누르기 account_login, 누르기 account_requests |
| tablet-bulk-select.js tr.erp-main-row | static/js/foms/tablet-bulk-select.js:116 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-density-toggle.js .foms-density-toggle__btn | static/js/foms/tablet-density-toggle.js:85 |  | frontend/frame/head/density.ts | 누르기 account_login, 누르기 account_requests |
| tablet-density-toggle.js .foms-density-toggle | static/js/foms/tablet-density-toggle.js:87 |  | frontend/frame/head/density.ts | 누르기 account_login, 누르기 account_requests |
| tablet-domain-sheets.js [data-foms-prod-sheet-page] | static/js/foms/tablet-domain-sheets.js:106, static/js/foms/tablet-domain-sheets.js:212 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js .fph-inbox | static/js/foms/tablet-domain-sheets.js:355 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js [data-foms-prod-sheet-page], [data-foms-prod-home] | static/js/foms/tablet-domain-sheets.js:466 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js [data-kanban-action='change-ack'] | static/js/foms/tablet-domain-sheets.js:469 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js [data-foms-home-inbox] | static/js/foms/tablet-domain-sheets.js:472 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-domain-sheets.js [data-tablet-sheet-action] | static/js/foms/tablet-domain-sheets.js:477 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-side-sheet.js [data-foms-drawing-viewer] | static/js/foms/tablet-side-sheet.js:418 |  | frontend/frame/pieces/side-sheet.ts | 시험 tests/frontend/frame/side-sheet.test.ts |
| theme.js [data-foms-theme-option] | static/js/foms/theme.js:97 |  | frontend/frame/head/theme.ts | 누르기 account_login, 누르기 account_requests |
| ui-zoom.js [data-foms-ui-zoom-step],[data-foms-ui-zoom-reset] | static/js/foms/ui-zoom.js:56 |  | frontend/frame/head/ui-zoom.ts (data-foms-ui-zoom) | 누르기 account_login, 누르기 account_requests |
| urgent-call.js # | static/js/foms/urgent-call.js:241 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js [data-foms-urgent-open] | static/js/foms/urgent-call.js:250 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js [data-foms-urgent-call] | static/js/foms/urgent-call.js:257 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js [data-foms-urgent-team] | static/js/foms/urgent-call.js:272 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js [data-foms-urgent-remove] | static/js/foms/urgent-call.js:275 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js [data-foms-urgent-target] | static/js/foms/urgent-call.js:276 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js [data-foms-urgent-order-add] | static/js/foms/urgent-call.js:290 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js [data-foms-urgent-order-clear] | static/js/foms/urgent-call.js:291 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js [data-foms-urgent-order-hit] | static/js/foms/urgent-call.js:292 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js [data-foms-urgent-send] | static/js/foms/urgent-call.js:295 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-sound.js [data-foms-urgent-sound-test] | static/js/foms/urgent-sound.js:233 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-sound.js [data-foms-urgent-sound-toggle] | static/js/foms/urgent-sound.js:235 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-sound.js .foms-urgent-alert[data-ntype^="PRODUCTION_FLOOR_"] | static/js/foms/urgent-sound.js:250 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| voice-input.js .foms-voice-wrap | static/js/foms/voice-input.js:18 |  | frontend/frame/pieces/voice-input.ts | 화면 frame_layouts |
| voice-input.js .foms-search-overlay__input-wrap | static/js/foms/voice-input.js:27 |  | frontend/frame/pieces/voice-input.ts | 누르기 account_login, 누르기 account_requests |
| global-nav-runtime.js nav.layout-global-nav | static/js/global-nav-runtime.js:320, static/js/global-nav-runtime.js:403 |  | frontend/frame/nav/loading.ts, frontend/frame/nav/main.ts 등 3곳 | 누르기 account_login, 누르기 account_requests |
| global-nav-runtime.js a[href] | static/js/global-nav-runtime.js:327, static/js/global-nav-runtime.js:410 |  | frontend/frame/nav/main.ts | 시험 tests/frontend/frame/nav.test.ts |
| column-resizer.js table | static/js/runtime/column-resizer.js:1 |  | 뺌: 제자리에 남김(여러 구역이 직접 싣는다) | 옮기지 않아 옛 자리 그대로 |
| erp-shell.js a[href] | static/js/runtime/erp-shell.js:1787, static/js/runtime/erp-shell.js:1823, static/js/runtime/erp-shell.js:1881 |  | frontend/frame/shell/anchors.ts | 시험 tests/frontend/frame/shell-navigate.test.ts |
| foms-release-watch.js [hidden], [aria-hidden="true"], [inert] | static/js/runtime/foms-release-watch.js:120 |  | frontend/frame/pieces/as-kind-toggle.ts, frontend/frame/runtime/safe-to-reload.ts 등 6곳 | 시험 tests/frontend/frame/release-watch.test.ts |

## JS 기억해 두는 값 (2)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| a2hs-prompt.js foms.a2hs.dismissed | static/js/foms/a2hs-prompt.js:40, static/js/foms/a2hs-prompt.js:60 |  | frontend/frame/write/add-to-home.ts | 시험 tests/frontend/frame/speed-and-add.test.ts |
| alpine-store.js foms_flash_toast | static/js/foms/alpine-store.js:70, static/js/foms/alpine-store.js:79, static/js/foms/alpine-store.js:81 |  | frontend/frame/tail/toast.ts | 시험 tests/frontend/frame/tail-toast.test.ts |

## JS 붙이는 표지 (41)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| bottom-nav-shell.js data-tap-feedback | static/js/foms/bottom-nav-shell.js:72 |  | frontend/frame/nav/bottom-nav.ts | 화면 frame_menu_pc, 화면 frame_menu_phone |
| bottom-nav-shell.js data-foms-active-nav | static/js/foms/bottom-nav-shell.js:105 |  | frontend/frame/nav/bottom-nav.ts | 화면 frame_menu_pc, 화면 frame_menu_phone |
| draft_resume.js data-draft-key | static/js/foms/draft_resume.js:209 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js data-foms-ko | static/js/foms/foms-floor-alarm.js:37 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-floor-alarm.js data-foms-floor-band | static/js/foms/foms-floor-alarm.js:100 |  | 뺌: 생산 것 | 옮기지 않아 옛 자리 그대로 |
| foms-reason-sheet.js data-foms-reason-option | static/js/foms/foms-reason-sheet.js:118 |  | frontend/frame/pieces/reason-view.ts | 시험 tests/frontend/frame/pieces-reason-sheet.test.ts |
| foms-reason-sheet.js data-default-placeholder | static/js/foms/foms-reason-sheet.js:183 |  | frontend/frame/pieces/reason-sheet.ts | 시험 tests/frontend/frame/pieces-reason-sheet.test.ts |
| graft-cells.js data-graft-done | static/js/foms/graft-cells.js:105 |  | frontend/frame/pieces/graft-cells-paint.ts | 시험 tests/frontend/frame/pieces-graft-cells.test.ts |
| graft-cells.js data-foms-erp-no-shell | static/js/foms/graft-cells.js:134 |  | frontend/frame/pieces/graft-cells-paint.ts, frontend/frame/shell/anchors.ts 등 4곳 | 화면 frame_menu_pc, 화면 frame_menu_phone |
| graft-cells.js data-gnav-ignore | static/js/foms/graft-cells.js:135 |  | frontend/frame/pieces/graft-cells-paint.ts, templates/frame/nav/top.html | 화면 frame_menu_pc, 화면 frame_menu_phone |
| inline-edit.js data-foms-inline | static/js/foms/inline-edit.js:141, static/js/foms/inline-edit.js:183 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js data-foms-inline-critical | static/js/foms/inline-edit.js:143, static/js/foms/inline-edit.js:185 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js data-foms-inline-prev | static/js/foms/inline-edit.js:156, static/js/foms/inline-edit.js:213 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-detail-products.js data-foms-mobile-product-bound | static/js/foms/mobile-detail-products.js:27 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js data-tower-mine | static/js/foms/mobile-tower.js:235 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower.js data-foms-tower-bound | static/js/foms/mobile-tower.js:256 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js data-foms-accordion-bound | static/js/foms/product-item.js:139 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js data-foms-product-item | static/js/foms/product-item.js:161 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js data-item-index | static/js/foms/product-item.js:162 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js data-foms-wizard-product-bound | static/js/foms/product-item.js:199 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js data-foms-product-item-bound | static/js/foms/product-item.js:279 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| product-item.js data-foms-product-item-observer | static/js/foms/product-item.js:321 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| tablet-density-toggle.js data-foms-density | static/js/foms/tablet-density-toggle.js:57 |  | frontend/frame/head/density.ts | 화면 frame_menu_pc, 화면 frame_menu_phone |
| theme.js data-theme | static/js/foms/theme.js:64 |  | frontend/frame/head/theme.ts, templates/frame/head/early_look.html | 화면 frame_menu_pc, 화면 frame_menu_phone |
| theme.js data-theme-preference | static/js/foms/theme.js:65 |  | frontend/frame/head/theme.ts, templates/frame/head/early_look.html | 화면 frame_menu_pc, 화면 frame_menu_phone |
| theme.js data-bs-theme | static/js/foms/theme.js:66 |  | frontend/frame/head/theme.ts, templates/frame/head/early_look.html | 화면 frame_menu_pc, 화면 frame_menu_phone |
| ui-zoom.js data-foms-ui-zoom | static/js/foms/ui-zoom.js:25 |  | frontend/frame/head/ui-zoom.ts, frontend/frame/head/percent-control.ts 등 3곳 | 누르기 frame_looks |
| urgent-call.js data-foms-urgent-remove | static/js/foms/urgent-call.js:83 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js data-foms-urgent-team | static/js/foms/urgent-call.js:124 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js data-foms-urgent-target | static/js/foms/urgent-call.js:135 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| urgent-call.js data-target-name | static/js/foms/urgent-call.js:136 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| voice-input.js data-foms-voice-bound | static/js/foms/voice-input.js:32 |  | frontend/frame/pieces/voice-input.ts | 화면 frame_menu_pc, 화면 frame_menu_phone |
| global-nav-runtime.js data-nav-loading | static/js/global-nav-runtime.js:129 |  | frontend/frame/nav/loading.ts | 시험 tests/frontend/frame/nav.test.ts |
| erp-mobile-shell.js data-foms-drawer-links-bound | static/js/runtime/erp-mobile-shell.js:78 |  | frontend/frame/shell/phone-shell.ts | 화면 frame_menu_pc, 화면 frame_menu_phone |
| erp-mobile-shell.js data-foms-shell-back-bound | static/js/runtime/erp-mobile-shell.js:98 |  | frontend/frame/shell/phone-shell.ts (fomsShellBackBound) | 시험 tests/frontend/frame/phone-shell.test.ts |
| erp-shell.js data-foms-erp-shell-wrapped | static/js/runtime/erp-shell.js:252 |  | frontend/frame/shell/loading.ts | 화면 frame_layouts, 누르기 frame_menu |
| foms-shell-mode-boot.js data-foms-shell | static/js/runtime/foms-shell-mode-boot.js:11 |  | templates/frame/head/early_look.html | 시험 tests/frontend/frame/early-tap.test.ts |
| foms-theme-boot.js data-theme | static/js/runtime/foms-theme-boot.js:16 |  | frontend/frame/head/theme.ts, templates/frame/head/early_look.html | 화면 frame_menu_pc, 화면 frame_menu_phone |
| foms-theme-boot.js data-theme-preference | static/js/runtime/foms-theme-boot.js:17 |  | frontend/frame/head/theme.ts, templates/frame/head/early_look.html | 화면 frame_menu_pc, 화면 frame_menu_phone |
| foms-theme-boot.js data-bs-theme | static/js/runtime/foms-theme-boot.js:18 |  | frontend/frame/head/theme.ts, templates/frame/head/early_look.html | 화면 frame_menu_pc, 화면 frame_menu_phone |
| layout-head-init.js data-foms-socket-load-bound | static/js/runtime/layout-head-init.js:8 |  | frontend/frame/head/socket.ts | 화면 frame_menu_pc, 화면 frame_menu_phone |

## JS 내보내는 신호 (11)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| erp-mine-only.js foms:erp-mine-only-changed | static/js/foms/erp-mine-only.js:127 |  | frontend/frame/pieces/mine-screen.ts | 시험 tests/frontend/frame/mine-only.test.ts |
| foms-write.js foms:sync-changed | static/js/foms/foms-write.js:62 |  | frontend/frame/write/mutation.ts | 시험 tests/frontend/frame/write-queue.test.ts |
| fragment-loader.js foms:erp-shell-fragment-swapped | static/js/foms/fragment-loader.js:157 |  | frontend/frame/shell/fragment-loader.ts | 시험 tests/frontend/frame/fragment-loader.test.ts |
| inline-edit.js foms:change-reason-required | static/js/foms/inline-edit.js:102 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| inline-edit.js foms-inline-saved | static/js/foms/inline-edit.js:111 |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| mobile-tower-colors.js foms:tower-calendar-reload | static/js/foms/mobile-tower-colors.js:149 |  | 뺌: 현황판 · 검색 것 | 옮기지 않아 옛 자리 그대로 |
| sync.js foms:sync-changed | static/js/foms/sync.js:106 |  | frontend/frame/write/device-queue.ts | 시험 tests/frontend/frame/write-queue.test.ts |
| urgent-sound.js foms:urgent-sound-state | static/js/foms/urgent-sound.js:35 |  | 뺌: 알림 것 | 옮기지 않아 옛 자리 그대로 |
| erp-shell.js foms:main-content-swapped | static/js/runtime/erp-shell.js:809 |  | frontend/frame/shell/swap.ts | 시험 tests/frontend/frame/shell-swap.test.ts |
| erp-shell.js foms:erp-shell-fragment-swapped | static/js/runtime/erp-shell.js:816 |  | frontend/frame/shell/swap.ts | 시험 tests/frontend/frame/shell-swap.test.ts |
| erp-shell.js foms:shell-fragment-checked | static/js/runtime/erp-shell.js:1052 |  | frontend/frame/shell/swap.ts | 시험 tests/frontend/frame/shell-navigate.test.ts |

## 화면이 넘기는 주소 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| team_menus.html data-page-url | templates/auth/team_menus.html | {{ url_for('team_menus.team_menus_page') }} | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |

## 설정 (62)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| SERVER_SOFTWARE | app.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| GUNICORN_CMD_ARGS | app.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| DATABASE_URL | db.py, foms/services/db_url_resolver.py, foms/services/sidefx_worker.py, wdcalculator_db.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| RAILWAY_GIT_COMMIT_SHA | foms/api/health.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| HTTP_IF_NONE_MATCH | foms/platform/app_factory.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| PATH_INFO | foms/platform/app_factory.py, foms/platform/client_ip_trust.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| QUERY_STRING | foms/platform/app_factory.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FLASK_ENV | foms/platform/app_factory.py, foms/services/rate_limit.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| RAILWAY_ENVIRONMENT | foms/platform/app_factory.py, foms/platform/client_ip_trust.py, foms/platform/sentry_setup.py, foms/services/rate_limit.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_SESSION_DAYS | foms/platform/app_factory.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| REV_IF_MATCH_ENFORCED | foms/platform/app_factory.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| TRUST_PROXY | foms/platform/app_factory.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| REDIS_URL | foms/platform/app_factory.py, foms/services/rate_limit.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| HTTP_X_FORWARDED_FOR | foms/platform/client_ip_trust.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| REMOTE_ADDR | foms/platform/client_ip_trust.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| HTTP_X_REAL_IP | foms/platform/client_ip_trust.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| HTTP_X_FORWARDED_HOST | foms/platform/client_ip_trust.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| HTTP_HOST | foms/platform/client_ip_trust.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| HTTP_X_RAILWAY_EDGE | foms/platform/client_ip_trust.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_DB_LEAK_TRACE | foms/platform/db_leak_trace.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| ERP_ORDER_DEBUG | foms/platform/erp_blueprint.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| ERP_NOTIFICATION_BADGE_RATE_LIMIT | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| ERP_NOTIFICATION_READ_RATE_LIMIT | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| ERP_PUSH_SUBSCRIBE_RATE_LIMIT | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| ERP_PUSH_TEST_RATE_LIMIT | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| ERP_PUSH_EVENT_RATE_LIMIT | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_RUM_INGEST_RATE_LIMIT | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_ACCOUNT_REQUEST_RATE_LIMIT | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| CORS_ALLOWED_ORIGINS | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| SOCKETIO_ASYNC_MODE | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| SOCKETIO_ALLOW_POLLING_FALLBACK | foms/platform/realtime.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_ENV | foms/platform/sentry_setup.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| RAILWAY_PROJECT_NAME | foms/platform/sentry_setup.py, foms/services/outbound_msg_guard.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| USE_DIRECT_UPLOAD | foms/services/context_processors.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_TABLET_SPLIT_VIEW_ENABLED | foms/services/context_processors.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_INLINE_EDIT_ENABLED | foms/services/context_processors.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_ERP_SPEC_PICKER_ENABLED | foms/services/context_processors.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_RUM_BASELINE_ENABLED | foms/services/context_processors.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_OFFLINE_SW_ENABLED | foms/services/context_processors.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| KAKAO_SHARE_JS_KEY | foms/services/context_processors.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| PGHOST | foms/services/db_url_resolver.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| PGPORT | foms/services/db_url_resolver.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| PGUSER | foms/services/db_url_resolver.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| PGPASSWORD | foms/services/db_url_resolver.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| PGDATABASE | foms/services/db_url_resolver.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_NAVER_BULK_DISPATCH_ENABLED | foms/services/feature_flags.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_NAVER_RETURN_REJECT_ENABLED | foms/services/feature_flags.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_NAVER_CANCEL_APPROVE_ENABLED | foms/services/feature_flags.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_NAVER_RETURN_APPROVE_ENABLED | foms/services/feature_flags.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_WIZARD_NEW_ORDER_ENABLED | foms/services/feature_flags.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_ITEM_CONSTRUCTION_DONE_ENABLED | foms/services/feature_flags.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_PRODUCTION_DATE_SPLIT_ENABLED | foms/services/feature_flags.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| FLASK_DEFAULT_RATE_LIMITS | foms/services/rate_limit.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| USERPROFILE | foms/services/security/backfill/artifact_root.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| HOME | foms/services/security/backfill/artifact_root.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| SECRET_KEY | foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_TEST_DATABASE_URL | foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| PORT | run.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| WERKZEUG_RUN_MAIN | run.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| FOMS_SKIP_STARTUP_TASKS | run.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| WD_CALCULATOR_SCHEMA | wdcalculator_db.py |  | 뺌: 견적 계산기 것 | 옮기지 않아 옛 자리 그대로 |
| WD_CALCULATOR_DATABASE_URL | wdcalculator_db.py |  | 뺌: 견적 계산기 것 | 옮기지 않아 옛 자리 그대로 |

## DB 칸 (218)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/events.py, foms/api/fragment.py, foms/services/auth/freelancer_lists.py, foms/services/erp_permissions.py, models.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| orders.customer_name | foms/api/events.py, models.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| orders.status | foms/api/events.py, models.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| orders.created_at | foms/api/events.py, models.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| orders.structured_data | foms/api/events.py, foms/services/erp_permissions.py, models.py |  | foms/services/as_dashboard_helpers.py | 누르기 account_login, 답 frame_pages |
| order_events.id | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_events.order_id | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_events.event_type | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_events.payload | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_events.created_by_user_id | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_events.created_at | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.id | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.change_set_id | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.order_id | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.path | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.item_name | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.op | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.before_value | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.after_value | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.actor_user_id | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| order_field_changes.created_at | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| security_logs.id | foms/api/events.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| security_logs.user_id | foms/api/events.py |  | foms/services/security_log_writer.py | 답 account, 누르기 account_login |
| security_logs.message | foms/api/events.py |  | foms/services/security_log_writer.py | 답 account, 누르기 account_login |
| security_logs.action | foms/api/events.py |  | foms/services/security_log_writer.py | 답 account, 누르기 account_login |
| security_logs.target_type | foms/api/events.py |  | foms/services/security_log_writer.py | 답 account, 누르기 account_login |
| security_logs.target_id | foms/api/events.py |  | foms/services/security_log_writer.py | 답 account, 누르기 account_login |
| security_logs.detail | foms/api/events.py |  | foms/services/security_log_writer.py | 답 account, 누르기 account_login |
| users.id | foms/api/events.py, foms/services/context_processors.py, foms/services/erp_display.py, foms/services/security/password_policy.py, foms/web/auth/routes.py |  | foms/areas/account/routes/profile.py, foms/areas/account/service.py | 답 account, 누르기 account_login |
| users.username | foms/api/events.py, foms/services/context_processors.py, foms/services/erp_display.py, foms/web/auth/routes.py, foms/web/auth/team_menus.py |  | foms/areas/account/service.py | 누르기 account_requests |
| users.name | foms/api/events.py, foms/services/context_processors.py, foms/services/erp_display.py, foms/web/auth/routes.py, foms/web/auth/team_menus.py |  | foms/areas/account/service.py | 누르기 account_requests |
| users.role | foms/api/events.py, foms/services/context_processors.py, foms/services/security/password_policy.py, foms/services/security/session_guard.py, foms/web/auth/routes.py |  | foms/areas/account/service.py | 누르기 account_requests |
| users.team | foms/api/events.py, foms/web/auth/routes.py, foms/web/auth/team_menus.py |  | foms/areas/account/service.py | 누르기 account_requests |
| users.is_active | foms/api/events.py, foms/core/auth.py, foms/services/context_processors.py, foms/services/security/password_policy.py, foms/services/security/session_guard.py, foms/web/auth/routes.py, foms/web/auth/team_menus.py |  | foms/areas/account/service.py | 누르기 account_requests |
| users.created_at | foms/api/events.py, foms/web/auth/routes.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| orders.is_erp_order | foms/api/fragment.py, models.py |  | 뺌: 주문 것 | 옮기지 않아 옛 자리 그대로 |
| system_settings.setting_value | foms/core/settings.py, foms/platform/area_switch.py, foms/services/common/menu_choice.py, foms/services/integrations/kma/seoul_daily_weather.py, foms/services/worker_watchdog.py |  | foms/core/settings.py | 시험에서 쓰고 읽기 test_menu_save.py |
| system_settings.setting_key | foms/platform/area_switch.py, foms/services/common/menu_choice.py, foms/services/integrations/kma/seoul_daily_weather.py, foms/services/worker_watchdog.py |  | foms/core/settings.py, foms/services/sales_commission/settings.py | 답 account, 누르기 account_login |
| system_settings.description | foms/platform/area_switch.py, foms/services/common/menu_choice.py, foms/services/integrations/kma/seoul_daily_weather.py, foms/services/worker_watchdog.py |  | foms/core/settings.py | 시험에서 쓰고 읽기 test_menu_save.py |
| notifications.id | foms/services/auth/freelancer_designation.py, foms/services/worker_watchdog.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| notifications.order_id | foms/services/auth/freelancer_designation.py, foms/services/worker_watchdog.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| notifications.target_team | foms/services/auth/freelancer_designation.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| notification_events.id | foms/services/auth/freelancer_designation.py |  | foms/services/notifications/recipients.py | 답 account, 누르기 account_login |
| notification_events.notification_id | foms/services/auth/freelancer_designation.py |  | foms/services/notifications/recipients.py | 답 account, 누르기 account_login |
| notification_events.actor_user_id | foms/services/auth/freelancer_designation.py |  | foms/services/notifications/recipients.py | 답 account, 누르기 account_login |
| notification_events.recipient_user_id | foms/services/auth/freelancer_designation.py |  | foms/services/notifications/recipients.py | 답 account, 누르기 account_login |
| notification_events.event_type | foms/services/auth/freelancer_designation.py |  | foms/services/notifications/recipients.py | 답 account, 누르기 account_login |
| notification_events.metadata_json | foms/services/auth/freelancer_designation.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| notification_user_states.id | foms/services/auth/freelancer_designation.py |  | foms/services/notifications/recipients.py | 답 account, 누르기 account_login |
| notification_user_states.notification_id | foms/services/auth/freelancer_designation.py |  | foms/services/notifications/recipients.py | 답 account, 누르기 account_login |
| notification_user_states.user_id | foms/services/auth/freelancer_designation.py |  | foms/services/notifications/recipients.py | 답 account, 누르기 account_login |
| notification_user_states.recipient_source | foms/services/auth/freelancer_designation.py |  | foms/services/notifications/recipients.py | 답 account, 누르기 account_login |
| notification_user_states.archived_at | foms/services/auth/freelancer_designation.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| order_freelancer_links.id | foms/services/auth/freelancer_designation.py, foms/services/auth/freelancer_lists.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| order_freelancer_links.order_id | foms/services/auth/freelancer_designation.py, foms/services/auth/freelancer_lists.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| order_freelancer_links.user_id | foms/services/auth/freelancer_designation.py, foms/services/auth/freelancer_lists.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| system_settings.version | foms/services/common/menu_choice.py |  | foms/core/settings.py | 시험에서 쓰고 읽기 test_menu_save.py |
| orders.manager_name | foms/services/erp_permissions.py, models.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| orders.partner_org_id | foms/services/erp_permissions.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.id | foms/services/record_only_effects.py, foms/services/sidefx_outbox.py, foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.source_domain | foms/services/record_only_effects.py, foms/services/sidefx_outbox.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.effect_type | foms/services/record_only_effects.py, foms/services/sidefx_outbox.py, foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.id | foms/services/security/auth_rate/key_state.py, foms/services/security/auth_rate/state_ops.py, models.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.mode | foms/services/security/auth_rate/key_state.py, foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.generation | foms/services/security/auth_rate/key_state.py, foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.previous_key_id | foms/services/security/auth_rate/key_state.py, foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.previous_key_ciphertext | foms/services/security/auth_rate/key_state.py, foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.previous_not_after | foms/services/security/auth_rate/key_state.py, foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.version | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.active_key_id | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.pending_key_id | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.active_key_ciphertext | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.pending_key_ciphertext | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.prepared_key_artifact_sha256 | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.prepared_rollout_artifact_sha256 | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.prepared_at | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.activated_at | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.updated_at | foms/services/security/auth_rate/state_ops.py, models.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| auth_rate_key_state.updated_by_admin_user_id | foms/services/security/auth_rate/state_ops.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_approvals.run_id | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_approvals.seq | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_approvals.approval_id | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_approvals.kind | foms/services/security/backfill/runs.py, models.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_approvals.admin_principal_version | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_approvals.composite_sha256 | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_approvals.reason_code | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_approvals.created_at | foms/services/security/backfill/runs.py, models.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_checkpoints.run_id | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_checkpoints.batch_seq | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_checkpoints.completed_rows | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_checkpoints.checkpoint_sha256 | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_checkpoints.created_at | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.run_id | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.packet_id | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.phase | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.db_instance_id | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.manifest_sha256 | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.mapping_sha256 | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.current_approval_seq | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.state | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.lease_owner_hash | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.lease_token_hash | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.lease_expires_at | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.heartbeat_at | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.total_rows | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.completed_rows | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.last_error_code | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.started_at | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.completed_at | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_runs.row_version | foms/services/security/backfill/runs.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| users.password | foms/services/security/password_policy.py, foms/web/auth/routes.py |  | foms/core/auth.py | 답 account, 누르기 account_login |
| users.password_policy_version | foms/services/security/password_policy.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| users.session_version | foms/services/security/session_guard.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| users.revoked_session_ids | foms/services/security/session_guard.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.mode | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.maintenance_mode | foms/services/security/signing/activate_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.maintenance_started_at | foms/services/security/signing/activate_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.generation | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.session_epoch | foms/services/security/signing/activate_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.wam_not_before | foms/services/security/signing/activate_ops.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.active_key_id | foms/services/security/signing/activate_ops.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.previous_key_id | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.pending_key_id | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.previous_not_after | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.legacy_cutover_mode | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.legacy_flask_not_after | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.legacy_wam_not_after | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py, foms/services/security/signing/signing_keys.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.grace_seconds | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.row_version | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.prepared_rollout_artifact_sha256 | foms/services/security/signing/activate_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.rescue_deployment_sha | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.activated_at | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.updated_at | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py, models.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.updated_by_admin_user_id | foms/services/security/signing/activate_ops.py, foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.id | foms/services/security/signing/prepare_ops.py, foms/services/security/signing/signing_keys.py, models.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.prepared_consumer_sha | foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.prepared_key_artifact_sha256 | foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| security_signing_state.prepared_at | foms/services/security/signing/prepare_ops.py |  | 뺌: 공용 틀 · 보안 운영 도구 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.payload | foms/services/sidefx_outbox.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.schema_version | foms/services/sidefx_outbox.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.source_generation | foms/services/sidefx_outbox.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.provider_idempotency_key | foms/services/sidefx_outbox.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.dedupe_key | foms/services/sidefx_outbox.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.status | foms/services/sidefx_outbox.py, foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.attempts | foms/services/sidefx_outbox.py, foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.available_at | foms/services/sidefx_outbox.py, foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.created_at | foms/services/sidefx_outbox.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.completed_at | foms/services/sidefx_outbox.py, foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.dead_at | foms/services/sidefx_outbox.py, foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · core 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.last_error | foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.lease_owner_hash | foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.lease_token | foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| domain_side_effect_outbox.lease_expires_at | foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| side_effect_worker_heartbeats.worker_kind | foms/services/sidefx_worker.py, foms/services/worker_watchdog.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| side_effect_worker_heartbeats.last_heartbeat_at | foms/services/sidefx_worker.py, foms/services/worker_watchdog.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| side_effect_worker_heartbeats.oldest_lag_seconds | foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| side_effect_worker_heartbeats.metadata_json | foms/services/sidefx_worker.py, foms/services/worker_watchdog.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| side_effect_worker_heartbeats.updated_at | foms/services/sidefx_worker.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| notifications.notification_type | foms/services/worker_watchdog.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| notifications.target_type | foms/services/worker_watchdog.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| notifications.target_role | foms/services/worker_watchdog.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| notifications.is_urgent | foms/services/worker_watchdog.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| notifications.title | foms/services/worker_watchdog.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| notifications.message | foms/services/worker_watchdog.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| notifications.is_read | foms/services/worker_watchdog.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| notifications.created_at | foms/services/worker_watchdog.py |  | 뺌: 공용 틀 · 워커 것 | 옮기지 않아 옛 자리 그대로 |
| password_reset_requests.id | foms/web/auth/routes.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| password_reset_requests.username_submitted | foms/web/auth/routes.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| password_reset_requests.user_id | foms/web/auth/routes.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| password_reset_requests.status | foms/web/auth/routes.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| password_reset_requests.created_at | foms/web/auth/routes.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| password_reset_requests.handled_by_user_id | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| password_reset_requests.handled_at | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| password_reset_requests.request_ip | foms/web/auth/routes.py |  | foms/services/security/account_requests.py | 누르기 account_requests |
| production_part_marks.id | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| production_part_marks.state | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| production_part_marks.picked_by_user_id | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| production_part_marks.holders | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.approval_status | foms/web/auth/routes.py |  | foms/areas/account/service.py | 누르기 account_requests |
| users.sender_phone | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.channel_drawing_group_id | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.production_part | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.production_parts | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.production_lead | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.production_factory | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.production_pen_write | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.production_pen_first | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.production_lang | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.as_installer | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.notification_off | foms/web/auth/routes.py |  | foms/services/notifications/choice_catalog.py | 답 account, 누르기 account_login |
| users.menu_choice | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.partner_org_id | foms/web/auth/routes.py |  | 뺌: 관리자 · 기록 것 | 옮기지 않아 옛 자리 그대로 |
| users.last_login | foms/web/auth/routes.py |  | foms/areas/account/service.py | 답 account, 누르기 account_login |
| channel_create_flag.id | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| channel_create_flag.updated_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| channel_inbound_key_state.id | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| channel_inbound_key_state.updated_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| cs_agent_turns.id | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| cs_agent_turns.created_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| cs_agent_turns.updated_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| feature_cutover_fences.updated_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| feature_cutover_markers.created_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| maintenance_backfill_approvals.id | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| orders.notes | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| orders.deleted_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| orders.scheduled_date | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| orders.structured_updated_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| orders.erp_stage_code | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| orders.erp_stage_updated_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| orders.as_axis_status | models.py |  | foms/services/as_dashboard_helpers.py | 누르기 account_login, 답 frame_pages |
| production_materials.id | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| production_materials.name | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| production_materials.category | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| production_materials.sort_order | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| production_materials.updated_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| production_materials.created_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| security_principal_versions.user_id | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
| security_principal_versions.updated_at | models.py |  | 뺌: 공용 틀 · 뼈대 것 | 옮기지 않아 옛 자리 그대로 |
