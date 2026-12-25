# 기능 목록: 협력사

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (82)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| POST /api/erp/shipment/partner-requests/<int:order_id>/confirm | foms/api/shipment/partner_request.py:122 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_field_changes, order_freelancer_links, orders, production_part_marks, security_logs, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/construction-schedule | foms/api/shipment/partner_request.py:128 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_field_changes, order_freelancer_links, orders, production_part_marks, security_logs, system_settings, users |  |  |
| POST /api/erp/shipment/partner-requests/<int:order_id>/revert | foms/api/shipment/partner_request.py:134 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_field_changes, order_freelancer_links, orders, production_part_marks, security_logs, system_settings, users |  |  |
| GET /admin/partners | foms/web/admin/partners.py:41 | 저장 · 표 notification_push_subscriptions, orders, partner_orgs, security_logs, users |  |  |
| GET /admin/partners/<int:org_id>/price-list | foms/web/admin/partners.py:53 | 저장 · 표 partner_orgs, security_logs, users |  |  |
| GET /admin/partners/<int:org_id>/statement-profile | foms/web/admin/partners.py:66 | 저장 · 표 partner_orgs, security_logs, users |  |  |
| POST /admin/partners | foms/web/admin/partners.py:79 | 저장 · 표 partner_orgs, security_logs, users |  |  |
| POST /admin/partners/<int:org_id>/toggle | foms/web/admin/partners.py:101 | 저장 · 표 partner_orgs, security_logs, users |  |  |
| POST /admin/partners/<int:org_id>/logo | foms/web/admin/partners.py:118 | 바깥 storage.py · 저장 · 표 partner_orgs, security_logs, users |  |  |
| GET /admin/partners/<int:org_id>/logo | foms/web/admin/partners.py:139 | 바깥 storage.py · 저장 · 표 partner_orgs, security_logs, users |  |  |
| POST /admin/partners/<int:org_id>/users | foms/web/admin/partners.py:151 | 저장 · 표 partner_orgs, security_logs, users |  |  |
| POST /admin/partners/users/<int:user_id>/toggle | foms/web/admin/partners.py:178 | 저장 · 표 security_logs, users |  |  |
| POST /admin/partners/users/<int:user_id>/phone | foms/web/admin/partners.py:195 | 저장 · 표 order_assignments, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| POST /admin/partners/users/<int:user_id>/password | foms/web/admin/partners.py:218 | 저장 · 표 security_logs, users |  |  |
| POST /api/partner/orders | foms/api/partner/__init__.py:95 | 대기열 order_address_geocode, side_effect · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_assignments, order_events, order_freelancer_links, order_item_identities, order_item_options, orders, partner_orgs, partner_price_lists, security_logs, system_settings, users |  |  |
| POST /api/partner/orders/<int:order_id>/files | foms/api/partner/__init__.py:117 | 대기열 list_thumb_generation, thumbnail_generation · 바깥 storage.py · 저장 · 표 order_attachments, order_events, order_item_identities, orders, security_logs |  |  |
| PATCH /api/partner/orders/<int:order_id>/attachments/<int:attachment_id> | foms/api/partner/__init__.py:187 | 저장 · 표 order_attachments, order_events, order_item_identities, orders, security_logs |  |  |
| POST /api/partner/orders/<int:order_id>/manager | foms/api/partner/__init__.py:224 | 저장 · 표 order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, partner_orgs, security_logs, users |  |  |
| PUT /api/partner/orders/<int:order_id>/items | foms/api/partner/__init__.py:239 | 저장 · 표 notification_events, notification_user_states, notifications, order_attachments, order_freelancer_links, order_item_identities, order_item_options, order_mutation_read_resources, order_mutation_receipts, orders, partner_price_lists, security_logs, system_settings, users |  |  |
| PUT /api/partner/orders/<int:order_id>/info | foms/api/partner/__init__.py:260 | 대기열 geocode_order_address · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| GET /api/partner/construction-calendar | foms/api/partner/__init__.py:281 | 저장 · 표 order_schedule_dates, orders, system_settings |  |  |
| POST /api/partner/me/phone | foms/api/partner/__init__.py:290 | 저장 · 표 order_assignments, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| POST /api/partner/orders/<int:order_id>/approve-drawing | foms/api/partner/__init__.py:314 | 대기열 side_effect · 바깥 channel_client.py, storage.py · 저장 · 표 domain_side_effect_outbox, order_attachments, order_events, order_item_options, order_mutation_read_resources, order_mutation_receipts, orders, partner_price_lists, security_logs, users |  |  |
| POST /api/partner/orders/<int:order_id>/drawing-receipt | foms/api/partner/__init__.py:337 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| POST /api/partner/orders/<int:order_id>/revision | foms/api/partner/__init__.py:392 | 대기열 push_for_notification · 바깥 storage.py · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| GET /api/partner/orders/<int:order_id>/logo | foms/api/partner/__init__.py:432 | 바깥 storage.py · 표 orders, partner_orgs |  |  |
| GET /api/partner/orders/<int:order_id>/channel-push | foms/api/partner/channel_push.py:82 | 표 orders |  |  |
| POST /api/partner/orders/<int:order_id>/channel-push | foms/api/partner/channel_push.py:94 | 대기열 side_effect · 바깥 channel_client.py, storage.py · 저장 · 표 domain_side_effect_outbox, order_attachments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| POST /api/partner/orders/<int:order_id>/request-drawing | foms/api/partner/channel_push.py:181 | 대기열 side_effect · 바깥 channel_client.py, storage.py · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_attachments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| POST /api/partner/notices/<int:notice_id>/ack | foms/api/partner/notices.py:17 | 저장 · 표 notification_user_states, notifications |  |  |
| POST /api/partner/orders/<int:order_id>/delete | foms/api/partner/order_delete.py:30 | 바깥 channel_client.py · 저장 · 표 notification_events, notification_user_states, notifications, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, partner_orgs, partner_statements, security_logs, system_settings, users |  |  |
| GET /api/partner/orders/<int:order_id>/as | foms/api/partner/as_intake.py:236 | 표 order_attachments, orders |  |  |
| POST /api/partner/orders/<int:order_id>/as | foms/api/partner/as_intake.py:256 | 대기열 as_drawing_push, list_thumb_generation, push_for_notification, side_effect, thumbnail_generation · 바깥 channel_client.py, storage.py · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_attachments, order_events, order_field_changes, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| POST /api/partner/orders/<int:order_id>/as/edit | foms/api/partner/as_intake.py:290 | 대기열 as_drawing_push, list_thumb_generation, push_for_notification, side_effect, thumbnail_generation · 바깥 channel_client.py, storage.py · 실시간 · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_attachments, order_events, order_field_changes, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| POST /api/partner/orders/<int:order_id>/as/files | foms/api/partner/as_intake.py:317 | 대기열 list_thumb_generation, thumbnail_generation · 바깥 storage.py · 저장 · 표 order_attachments, order_events, orders, security_logs |  |  |
| POST /api/partner/orders/<int:order_id>/as/push | foms/api/partner/as_intake.py:351 | 대기열 side_effect · 바깥 channel_client.py, storage.py · 저장 · 표 domain_side_effect_outbox, order_attachments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| GET /partner/notices | foms/web/partner/__init__.py:118 | 표 notice_acks, notices, partner_orgs |  |  |
| GET /partner | foms/web/partner/__init__.py:135 | 저장 · 표 order_assignments, order_schedule_dates, orders, partner_orgs, system_settings, users |  |  |
| GET /partner/shipments | foms/web/partner/__init__.py:163 | 저장 · 표 order_schedule_dates, orders, partner_orgs |  |  |
| GET /partner/orders/new | foms/web/partner/__init__.py:174 | 표 partner_orgs, partner_price_lists |  |  |
| GET /partner/orders/<int:order_id> | foms/web/partner/__init__.py:187 | 표 order_attachments, order_events, order_item_options, orders, partner_orgs, partner_price_lists, partner_statements, users |  |  |
| GET /api/admin/partners/<int:org_id>/price-lists | foms/api/partner_price_list.py:94 | 표 partner_orgs, partner_price_lists, users |  |  |
| GET /api/admin/partners/<int:org_id>/price-lists/<int:list_id> | foms/api/partner_price_list.py:112 | 표 partner_price_lists, users |  |  |
| POST /api/admin/partners/<int:org_id>/price-lists/import | foms/api/partner_price_list.py:126 | 표 partner_orgs, partner_price_lists |  |  |
| POST /api/admin/partners/<int:org_id>/price-lists | foms/api/partner_price_list.py:153 | 저장 · 표 partner_orgs, partner_price_lists, security_logs, users |  |  |
| GET /api/admin/partners/<int:org_id>/statement-profile | foms/api/partner_price_list.py:196 | 표 partner_orgs, system_settings |  |  |
| POST /api/admin/partners/<int:org_id>/statement-profile | foms/api/partner_price_list.py:209 | 저장 · 표 partner_orgs, security_logs, system_settings |  |  |
| GET /api/orders/<int:order_id>/partner-options | foms/api/partner_options_staff.py:21 | 표 order_item_options, orders, partner_price_lists |  |  |
| GET /api/partner-statements/pending | foms/api/partner_statements_staff.py:118 | 표 order_item_options, orders, partner_orgs, partner_price_lists, partner_statements |  |  |
| GET /api/partner-statements/issued | foms/api/partner_statements_staff.py:127 | 표 orders, partner_orgs, partner_statement_questions, partner_statements |  |  |
| GET /api/partner-statements/<int:statement_id> | foms/api/partner_statements_staff.py:136 | 표 orders, partner_statement_questions, partner_statements, system_settings, users |  |  |
| POST /api/partner-statements/orders/<int:order_id>/draft | foms/api/partner_statements_staff.py:149 | 저장 · 표 order_item_options, orders, partner_price_lists, partner_statement_questions, partner_statements, security_logs, system_settings, users |  |  |
| POST /api/partner-statements/<int:statement_id>/save | foms/api/partner_statements_staff.py:166 | 저장 · 표 orders, partner_price_lists, partner_statement_questions, partner_statements, security_logs, system_settings, users |  |  |
| POST /api/partner-statements/<int:statement_id>/recalc | foms/api/partner_statements_staff.py:184 | 저장 · 표 order_item_options, orders, partner_price_lists, partner_statement_questions, partner_statements, security_logs, system_settings, users |  |  |
| GET /api/partner-statements/<int:statement_id>/options | foms/api/partner_statements_staff.py:205 | 표 order_item_options, orders, partner_price_lists, partner_statements |  |  |
| POST /api/partner-statements/<int:statement_id>/options | foms/api/partner_statements_staff.py:222 | 저장 · 표 order_item_options, orders, partner_price_lists, partner_statement_questions, partner_statements, security_logs, system_settings, users |  |  |
| POST /api/partner-statements/<int:statement_id>/issue | foms/api/partner_statements_staff.py:239 | 저장 · 표 orders, partner_orgs, partner_payments, partner_statement_questions, partner_statements, security_logs, system_settings, users |  |  |
| POST /api/partner-statements/<int:statement_id>/revise | foms/api/partner_statements_staff.py:255 | 저장 · 표 orders, partner_statement_questions, partner_statements, security_logs, system_settings, users |  |  |
| POST /api/partner-statements/<int:statement_id>/void | foms/api/partner_statements_staff.py:271 | 저장 · 표 orders, partner_statement_questions, partner_statements, security_logs, system_settings, users |  |  |
| POST /api/partner-statements/<int:statement_id>/discard | foms/api/partner_statements_staff.py:286 | 저장 · 표 partner_statements, security_logs |  |  |
| POST /api/partner-statements/issue-complete | foms/api/partner_statements_staff.py:302 | 저장 · 표 order_item_options, orders, partner_orgs, partner_payments, partner_price_lists, partner_statements, security_logs, system_settings |  |  |
| POST /api/partner-statements/<int:statement_id>/questions/<int:question_id>/answer | foms/api/partner_statements_staff.py:328 | 저장 · 표 orders, partner_statement_questions, partner_statements, security_logs, system_settings, users |  |  |
| GET /api/partner-statements/width-presets/<int:org_id> | foms/api/partner_statements_staff.py:351 | 표 partner_orgs, partner_price_lists, system_settings |  |  |
| POST /api/partner-statements/width-presets/<int:org_id> | foms/api/partner_statements_staff.py:364 | 저장 · 표 partner_orgs, partner_price_lists, security_logs, system_settings |  |  |
| GET /api/partner-payments | foms/api/partner_payments_staff.py:63 | 표 partner_orgs, partner_payments, partner_statements |  |  |
| POST /api/partner-payments | foms/api/partner_payments_staff.py:73 | 저장 · 표 partner_orgs, partner_payments, partner_statements, security_logs |  |  |
| POST /api/partner-payments/<int:payment_id>/void | foms/api/partner_payments_staff.py:102 | 저장 · 표 partner_orgs, partner_payments, partner_statements, security_logs |  |  |
| GET /api/partner-payments/export.csv | foms/api/partner_payments_staff.py:128 | 표 orders, partner_orgs, partner_payments, partner_statements |  |  |
| GET /api/partner-statements/fill | foms/api/partner_option_fill_staff.py:37 | 표 order_item_options, orders, partner_orgs, partner_price_lists |  |  |
| GET /api/partner-statements/orders/<int:order_id>/options | foms/api/partner_option_fill_staff.py:46 | 표 order_item_options, orders, partner_price_lists |  |  |
| POST /api/partner-statements/orders/<int:order_id>/options | foms/api/partner_option_fill_staff.py:62 | 저장 · 표 order_item_options, orders, partner_price_lists, security_logs |  |  |
| GET /erp/partner-statements | foms/web/cs/partner_statements.py:31 |  |  |  |
| GET /erp/partner-statements/<int:statement_id> | foms/web/cs/partner_statements.py:45 | 표 partner_statements |  |  |
| GET /erp/partner-statements/<int:statement_id>/print | foms/web/cs/partner_statements.py:59 | 표 orders, partner_orgs, partner_statements, system_settings, users |  |  |
| GET /erp/partner-statements/orders/<int:order_id>/options | foms/web/cs/partner_statements.py:74 | 표 orders |  |  |
| GET /erp/partner-statements/width-presets | foms/web/cs/partner_statements.py:89 | 표 partner_orgs |  |  |
| POST /api/partner/statements/<int:statement_id>/ack | foms/api/partner/statements.py:36 | 저장 · 표 partner_statements, security_logs |  |  |
| POST /api/partner/statements/<int:statement_id>/questions | foms/api/partner/statements.py:57 | 저장 · 표 partner_statement_questions, partner_statements, security_logs, users |  |  |
| GET /partner/statements | foms/web/partner/statements.py:41 | 표 orders, partner_orgs, partner_payments, partner_statements |  |  |
| GET /partner/statements/export.csv | foms/web/partner/statements.py:49 | 표 orders, partner_orgs, partner_payments, partner_statements |  |  |
| GET /partner/statements/<int:statement_id> | foms/web/partner/statements.py:60 | 저장 · 표 orders, partner_orgs, partner_statement_questions, partner_statements, system_settings, users |  |  |
| GET /partner/statements/<int:statement_id>/print | foms/web/partner/statements.py:73 | 표 orders, partner_orgs, partner_statements, system_settings, users |  |  |

## 뒤에서 도는 일 (6)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/auth/partner_scope.py, foms/services/notifications/partner_push.py |  |  |
| ai_staff_sweep.main | tools/cron/ai_staff_sweep.py:78 | 닿는 파일 foms/services/auth/partner_scope.py |  |  |
| auto_advance_production.main | tools/cron/auto_advance_production.py:157 | 닿는 파일 foms/services/auth/partner_scope.py, foms/services/partners/schedule_request.py |  |  |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/auth/partner_scope.py |  |  |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/notifications/partner_push.py |  |  |
| push_sender.send_push_for_notification | foms/services/notifications/push_sender.py:770 | 닿는 파일 foms/services/notifications/partner_push.py |  |  |

## 빌려 쓰는 곳 (157)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/construction/item_done.py → notify.notify_partner_construction_done | foms/api/construction/item_done.py | 시공 |  |  |
| foms/api/construction/orders.py → notify.notify_partner_construction_done | foms/api/construction/orders.py | 시공 |  |  |
| foms/api/construction/undo.py → notify.notify_partner_construction_undone | foms/api/construction/undo.py | 시공 |  |  |
| foms/api/cs/dashboard.py → partner_order_filter.partner_filter_value | foms/api/cs/dashboard.py | 완료 |  |  |
| foms/api/cs/dashboard.py → partner_order_filter.partner_order_clause | foms/api/cs/dashboard.py | 완료 |  |  |
| foms/api/cs/settlement.py → partner_order_filter.partner_filter_value | foms/api/cs/settlement.py | 정산 |  |  |
| foms/api/cs/settlement_channel.py → partner_order_filter.partner_filter_value | foms/api/cs/settlement_channel.py | 정산 |  |  |
| foms/api/drawing/as_drawing.py → partner_scope.is_partner_sd | foms/api/drawing/as_drawing.py | 도면 |  |  |
| foms/api/drawing/as_drawing.py → partner_scope.is_partner_user | foms/api/drawing/as_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_draftsman.py → notify.notify_partner_drawing_ready | foms/api/drawing/erp_orders_draftsman.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → partner_scope.is_partner_sd | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → item_options.ItemOptionsError | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → item_options.prepare_review_options | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → notify.notify_partner_drawing_ready | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/orders/field_update.py → notify.notify_partner_as_visit | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/regional_share.py → partner_scope.is_partner_order | foms/api/regional_share.py | 실측 |  |  |
| foms/api/share.py → partner_scope.is_partner_order | foms/api/share.py | 파일 · 공유 링크 |  |  |
| foms/api/share_sms_fallback.py → partner_scope.is_partner_order | foms/api/share_sms_fallback.py | 알림 |  |  |
| foms/areas/completion/queries.py → partner_order_filter.partner_order_clause | foms/areas/completion/queries.py | 완료 |  |  |
| foms/areas/completion/routes/api.py → partner_order_filter.partner_filter_value | foms/areas/completion/routes/api.py | 완료 |  |  |
| foms/areas/settlement/queries/orders.py → partner_order_filter.partner_order_clause | foms/areas/settlement/queries/orders.py | 정산 |  |  |
| foms/areas/settlement/routes/access.py → partner_order_filter.partner_filter_value | foms/areas/settlement/routes/access.py | 정산 |  |  |
| foms/areas/settlement/routes/page.py → partner_order_filter.partner_filter_value | foms/areas/settlement/routes/page.py | 정산 |  |  |
| foms/areas/settlement/routes/products.py → partner_order_filter.partner_filter_value | foms/areas/settlement/routes/products.py | 정산 |  |  |
| foms/areas/settlement/routes/summary.py → partner_order_filter.partner_filter_value | foms/areas/settlement/routes/summary.py | 정산 |  |  |
| foms/platform/blueprints.py → partner.partner_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner.partner_as_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner.partner_channel_push_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner.partner_notice_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner.partner_order_delete_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → statements.partner_statements_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner_option_fill_staff.partner_option_fill_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner_options_staff.partner_options_staff_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner_payments_staff.partner_payments_staff_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner_price_list.partner_price_list_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner_statements_staff.partner_statements_staff_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner_statements.erp_partner_statements_page_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → partner.partner_portal_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → statements.partner_statements_portal_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/http.py → partner_scope.partner_gate | foms/platform/http.py | 공용 틀 · 로그인 |  |  |
| foms/services/ai_staff/sweeps.py → schedule_request.REQUEST_CLOSED_STAGES | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/sweeps.py → schedule_request.clean_date | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/sweeps.py → schedule_request.pending_request | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 |  |  |
| foms/services/construction/pc_list_wait.py → schedule_request.clean_date | foms/services/construction/pc_list_wait.py | 시공 |  |  |
| foms/services/construction/pc_list_wait.py → schedule_request.partner_request_after | foms/services/construction/pc_list_wait.py | 시공 |  |  |
| foms/services/construction/pc_list_wait.py → schedule_request.wish_day_request | foms/services/construction/pc_list_wait.py | 시공 |  |  |
| foms/services/construction/phone_home.py → schedule_request.REQUEST_DATE_EXPR | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/phone_home.py → schedule_request.partner_request_after | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → partner_order_filter.partner_order_clause | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → schedule_request.REQUEST_DATE_EXPR | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → schedule_request.partner_request_on | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/cs_agent/send_auth.py → partner_scope.is_partner_user | foms/services/cs_agent/send_auth.py | 상담 AI · AI 직원 |  |  |
| foms/services/drawing_wizard_defaults.py → partner_scope.partner_drawing_manager_name | foms/services/drawing_wizard_defaults.py | 도면 |  |  |
| foms/services/drawing_wizard_defaults.py → logo.partner_logo_mode | foms/services/drawing_wizard_defaults.py | 도면 |  |  |
| foms/services/erp_actions/preview.py → partner_scope.is_partner_order | foms/services/erp_actions/preview.py | 주문 |  |  |
| foms/services/erp_actions/preview.py → schedule_request.request_open | foms/services/erp_actions/preview.py | 주문 |  |  |
| foms/services/erp_actions/runners.py → partner_scope.is_partner_order | foms/services/erp_actions/runners.py | 주문 |  |  |
| foms/services/erp_template_filters.py → partner_push_marks.partner_channel_push_marks | foms/services/erp_template_filters.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_template_filters.py → partner_push_marks.partner_measure_pending_mark | foms/services/erp_template_filters.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_template_filters.py → partner_push_marks.partner_requested_construction_mark | foms/services/erp_template_filters.py | 공용 틀 · 로그인 |  |  |
| foms/services/integrations/naver_commerce/run_now_access.py → partner_scope.is_partner_user | foms/services/integrations/naver_commerce/run_now_access.py | 네이버 |  |  |
| foms/services/kakao_alimtalk.py → partner_scope.is_partner_order | foms/services/kakao_alimtalk.py | 알림 |  |  |
| foms/services/kakao_alimtalk.py → partner_scope.is_partner_sd | foms/services/kakao_alimtalk.py | 알림 |  |  |
| foms/services/kakao_alimtalk_construction.py → partner_scope.is_partner_order | foms/services/kakao_alimtalk_construction.py | 시공 |  |  |
| foms/services/kakao_alimtalk_construction.py → partner_scope.is_partner_sd | foms/services/kakao_alimtalk_construction.py | 시공 |  |  |
| foms/services/measurement_read_model.py → partner_order_filter.partner_order_clause | foms/services/measurement_read_model.py | 실측 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → partner_scope.is_partner_sd | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/drawing_file_removed.py → partner_scope.is_partner_sd | foms/services/notifications/drawing_file_removed.py | 도면 |  |  |
| foms/services/notifications/drawing_handed_to_production.py → partner_scope.is_partner_order | foms/services/notifications/drawing_handed_to_production.py | 도면 |  |  |
| foms/services/notifications/haud_consult_alert.py → partner_scope.is_partner_order | foms/services/notifications/haud_consult_alert.py | 알림 |  |  |
| foms/services/notifications/link_target.py → partner_push.PARTNER_NOTIFICATION_TYPES | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/production_change.py → partner_scope.is_partner_sd | foms/services/notifications/production_change.py | 생산 |  |  |
| foms/services/notifications/production_defect_notice.py → partner_scope.is_partner_order | foms/services/notifications/production_defect_notice.py | 생산 |  |  |
| foms/services/notifications/push_sender.py → partner_push.is_partner_notification_type | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/notifications/push_sender.py → partner_push.partner_deep_link | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/notifications/push_sender.py → partner_push.partner_push_text | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/notifications/realtime_notifications.py → partner_scope.is_partner_user | foms/services/notifications/realtime_notifications.py | 알림 |  |  |
| foms/services/order_date_sync.py → notify_listeners.register_partner_construction_date_listener | foms/services/order_date_sync.py | 주문 |  |  |
| foms/services/orders/as_round_images.py → partner_scope.is_partner_user | foms/services/orders/as_round_images.py | AS |  |  |
| foms/services/orders/calendar_company_load.py → schedule_request.pending_request_orders | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/construction_schedule.py → schedule_request.REQUEST_CLOSED_STAGES | foms/services/orders/construction_schedule.py | 시공 |  |  |
| foms/services/orders/construction_schedule.py → schedule_request.clean_date | foms/services/orders/construction_schedule.py | 시공 |  |  |
| foms/services/orders/construction_schedule.py → schedule_request.request_open | foms/services/orders/construction_schedule.py | 시공 |  |  |
| foms/services/orders/dashboard_control_tower.py → schedule_request.partner_request_on | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_control_tower.py → schedule_request.pending_request_counts | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_control_tower.py → schedule_request.pending_request_rows | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_control_tower.py → schedule_request.wish_day_request | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_dto.py → partner_scope.partner_mark_name | foms/services/orders/dashboard_dto.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_dto.py → schedule_request.pending_request | foms/services/orders/dashboard_dto.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_dto.py → schedule_request.request_text | foms/services/orders/dashboard_dto.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_filters.py → partner_order_filter.partner_filter_value | foms/services/orders/dashboard_filters.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_read_model.py → partner_order_filter.partner_order_clause | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 |  |  |
| foms/services/orders/drawing_handover_view.py → partner_scope.is_partner_order | foms/services/orders/drawing_handover_view.py | 도면 |  |  |
| foms/services/orders/drawing_handover_view.py → partner_scope.is_partner_sd | foms/services/orders/drawing_handover_view.py | 도면 |  |  |
| foms/services/orders/erp_policy_quests.py → partner_scope.is_partner_sd | foms/services/orders/erp_policy_quests.py | 도면 |  |  |
| foms/services/orders/final_drawing_gate.py → partner_scope.is_partner_order | foms/services/orders/final_drawing_gate.py | 도면 |  |  |
| foms/services/orders/final_drawing_gate.py → partner_scope.is_partner_sd | foms/services/orders/final_drawing_gate.py | 도면 |  |  |
| foms/services/orders/final_pen_save.py → partner_scope.is_partner_order | foms/services/orders/final_pen_save.py | 도면 |  |  |
| foms/services/orders/final_pen_save.py → partner_scope.is_partner_sd | foms/services/orders/final_pen_save.py | 도면 |  |  |
| foms/services/orders/order_mutation_policy.py → partner_scope.PARTNER_ALLOWED_POLICIES | foms/services/orders/order_mutation_policy.py | 주문 |  |  |
| foms/services/orders/order_mutation_policy.py → partner_scope.is_partner_user | foms/services/orders/order_mutation_policy.py | 주문 |  |  |
| foms/services/orders/order_mutation_policy.py → partner_scope.partner_can_read_order | foms/services/orders/order_mutation_policy.py | 주문 |  |  |
| foms/services/orders/regional_auto_share.py → partner_scope.is_partner_order | foms/services/orders/regional_auto_share.py | 실측 |  |  |
| foms/services/orders/regional_auto_share_worker.py → partner_scope.is_partner_order | foms/services/orders/regional_auto_share_worker.py | 실측 |  |  |
| foms/services/orders/sales_delivery_map.py → partner_order_filter.partner_order_clause | foms/services/orders/sales_delivery_map.py | 주문 |  |  |
| foms/services/orders/share_bundle_send.py → partner_scope.is_partner_order | foms/services/orders/share_bundle_send.py | 파일 · 공유 링크 |  |  |
| foms/services/orders/structured_form_projection.py → partner_scope.is_partner_sd | foms/services/orders/structured_form_projection.py | 주문 |  |  |
| foms/services/production/defect_board_read.py → partner_order_filter.partner_order_clause | foms/services/production/defect_board_read.py | 생산 |  |  |
| foms/services/production/remake_rows.py → partner_order_filter.partner_order_clause | foms/services/production/remake_rows.py | 생산 |  |  |
| foms/services/production/ship_dates.py → schedule_request.clean_date | foms/services/production/ship_dates.py | 생산 |  |  |
| foms/services/production/ship_dates.py → schedule_request.wish_day_request | foms/services/production/ship_dates.py | 생산 |  |  |
| foms/services/production_change_alerts.py → partner_order_filter.partner_order_clause | foms/services/production_change_alerts.py | 생산 |  |  |
| foms/services/production_read_model.py → partner_order_filter.partner_order_clause | foms/services/production_read_model.py | 생산 |  |  |
| foms/services/settlement_aggregation.py → partner_order_filter.partner_order_clause | foms/services/settlement_aggregation.py | 정산 |  |  |
| foms/services/settlement_rows.py → partner_order_filter.partner_order_clause | foms/services/settlement_rows.py | 정산 |  |  |
| foms/services/share_consult.py → partner_scope.is_partner_order | foms/services/share_consult.py | 파일 · 공유 링크 |  |  |
| foms/services/shipment/separate_day_counts.py → schedule_request.pending_request_ids_by_date | foms/services/shipment/separate_day_counts.py | 출고 |  |  |
| foms/web/construction/dashboard.py → partner_order_filter.partner_filter_value | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/construction/dashboard.py → partner_order_filter.partner_order_clause | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/construction/dashboard.py → schedule_request.pending_request_ids_by_date | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/cs/as_dashboard.py → partner_order_filter.partner_filter_value | foms/web/cs/as_dashboard.py | AS |  |  |
| foms/web/cs/as_dashboard.py → partner_order_filter.partner_order_clause | foms/web/cs/as_dashboard.py | AS |  |  |
| foms/web/cs/completion_dashboard.py → partner_order_filter.partner_filter_value | foms/web/cs/completion_dashboard.py | 완료 |  |  |
| foms/web/cs/settlement_dashboard.py → partner_order_filter.partner_filter_value | foms/web/cs/settlement_dashboard.py | 정산 |  |  |
| foms/web/drawing/workbench.py → partner_order_filter.partner_filter_value | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench.py → partner_order_filter.partner_order_clause | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench.py → schedule_request.pending_request | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench.py → schedule_request.request_text | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench_handover_badge.py → partner_scope.is_partner_order | foms/web/drawing/workbench_handover_badge.py | 도면 |  |  |
| foms/web/measurement/dashboard.py → partner_scope.partner_mark_name | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/measurement/dashboard.py → partner_order_filter.partner_filter_value | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/measurement/dashboard.py → partner_order_filter.partner_order_clause | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/orders/dashboard.py → partner_order_filter.partner_filter_args | foms/web/orders/dashboard.py | 현황판 · 검색 |  |  |
| foms/web/orders/dashboard.py → partner_order_filter.partner_filter_value | foms/web/orders/dashboard.py | 현황판 · 검색 |  |  |
| foms/web/orders/dashboard.py → partner_order_filter.partner_order_clause | foms/web/orders/dashboard.py | 현황판 · 검색 |  |  |
| foms/web/orders/history.py → partner_order_filter.partner_filter_args | foms/web/orders/history.py | 현황판 · 검색 |  |  |
| foms/web/orders/history.py → partner_order_filter.partner_filter_value | foms/web/orders/history.py | 현황판 · 검색 |  |  |
| foms/web/orders/history.py → partner_order_filter.partner_order_clause | foms/web/orders/history.py | 현황판 · 검색 |  |  |
| foms/web/orders/listing.py → partner_scope.partner_mark_name | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/orders/listing.py → partner_order_filter.inject_partner_filter | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/orders/listing.py → partner_order_filter.partner_filter_value | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/orders/listing.py → partner_order_filter.partner_order_clause | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/orders/listing.py → partner_order_filter.persist_partner_filter | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/production/home.py → partner_order_filter.partner_filter_value | foms/web/production/home.py | 생산 |  |  |
| foms/web/production/home.py → partner_order_filter.partner_query_value | foms/web/production/home.py | 생산 |  |  |
| foms/web/shipment/dashboard.py → partner_order_filter.partner_filter_value | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → partner_order_filter.partner_order_clause | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → payments.unpaid_order_ids | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → request_board.build_request_board | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → schedule_request.pending_request_orders | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → schedule_request.request_text | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → schedule_request.shipment_pending_requests | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → schedule_request.wish_day_request | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/phone_sheet.py → payments.unpaid_order_ids | foms/web/shipment/phone_sheet.py | 출고 |  |  |
| foms/web/shipment/phone_sheet.py → schedule_request.request_text | foms/web/shipment/phone_sheet.py | 출고 |  |  |
| foms/web/shipment/phone_sheet.py → schedule_request.wish_day_request | foms/web/shipment/phone_sheet.py | 출고 |  |  |
| tools/ops/send_partner_notice.py → notices.create_partner_notice | tools/ops/send_partner_notice.py | 협력사 |  |  |

## 빌려 쓰는 화면 파일 (9)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| templates/brain/ds/layout.html → templates/partner/layout.html | templates/brain/ds/layout.html | 회사 지식 |  |  |
| templates/drawing/partials/workbench_detail_body.html → static/js/drawing/partner-option-review.js | templates/drawing/partials/workbench_detail_body.html | 도면 |  |  |
| templates/orders/partials/erp_order_tab.html → templates/orders/partials/erp_partner_requested_construction.html | templates/orders/partials/erp_order_tab.html | 주문 |  |  |
| templates/orders/partials/erp_order_tab_mobile.html → templates/orders/partials/erp_partner_requested_construction.html | templates/orders/partials/erp_order_tab_mobile.html | 주문 |  |  |
| templates/partials/shared/js_chains/shipment-entry.html → static/js/shipment/partner-request-board.js | templates/partials/shared/js_chains/shipment-entry.html | 출고 |  |  |
| templates/partials/shared/layout_scripts.html → static/js/foms/partner-order-filter.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/notice_popup.html → templates/partner/partials/notice_modal.html | templates/partials/shared/notice_popup.html | 알림 |  |  |
| templates/shipment/partials/dashboard_main.html → templates/shipment/partials/partner_request_board.html | templates/shipment/partials/dashboard_main.html | 출고 |  |  |
| templates/shipment/partials/dashboard_main.html → templates/shipment/partials/partner_request_drop_button.html | templates/shipment/partials/dashboard_main.html | 출고 |  |  |

## 화면 요소 (351)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| partner-price-list-panel.js <select> class=form-select form-select-sm | static/js/admin/partner-price-list-panel.js:35 |  |  |  |
| partner-price-list-panel.js <input> class=form-control form-control-sm | static/js/admin/partner-price-list-panel.js:46 |  |  |  |
| partner-price-list-panel.js <textarea> class=form-control form-control-sm | static/js/admin/partner-price-list-panel.js:53 |  |  |  |
| partner-price-list-panel.js <input> class= | static/js/admin/partner-price-list-panel.js:82, static/js/admin/partner-price-list-panel.js:89, static/js/admin/partner-price-list-panel.js:101, static/js/admin/partner-price-list-panel.js:114, static/js/admin/partner-price-list-panel.js:115, static/js/admin/partner-price-list-panel.js:179, static/js/admin/partner-price-list-panel.js:183, static/js/admin/partner-price-list-panel.js:190 |  |  |  |
| partner-price-list-panel.js <input> class=form-check-input | static/js/admin/partner-price-list-panel.js:194 |  |  |  |
| partner-price-list-tree.js <summary> class= | static/js/admin/partner-price-list-tree.js:74 |  |  |  |
| partner-price-list-tree.js <button> class=foms-pl-tree__move | static/js/admin/partner-price-list-tree.js:78 |  |  |  |
| partner-price-list.js <input> class=form-control form-control-sm | static/js/admin/partner-price-list.js:110 |  |  |  |
| partner-price-list.js <button> class=foms-pl__tool | static/js/admin/partner-price-list.js:150 |  |  |  |
| partner-price-list.js <button> class=btn btn-outline-secondary btn-sm mt-1 + 줄 넣기 | static/js/admin/partner-price-list.js:181 |  |  |  |
| partner-option-fill.js <button> class= | static/js/cs/partner-option-fill.js:23 |  |  |  |
| partner-option-fill.js <input> class=pp-optline__memo | static/js/cs/partner-option-fill.js:56, static/js/cs/partner-option-fill.js:71 |  |  |  |
| partner-option-fill.js <input> class= | static/js/cs/partner-option-fill.js:60, static/js/cs/partner-option-fill.js:75 |  |  |  |
| partner-payments.js <button> id 지우기 | static/js/cs/partner-payments.js:64 |  |  |  |
| partner-statement-edit.js <input> class=foms-pse__input | static/js/cs/partner-statement-edit.js:49 |  |  |  |
| partner-statement-edit.js <input> class= | static/js/cs/partner-statement-edit.js:61, static/js/cs/partner-statement-edit.js:80, static/js/cs/partner-statement-edit.js:81 |  |  |  |
| partner-statement-edit.js <button> class=foms-pse__dthumb | static/js/cs/partner-statement-edit.js:103 |  |  |  |
| partner-statement-edit.js <a> class=foms-pse__dbig | static/js/cs/partner-statement-edit.js:134 |  |  |  |
| partner-statement-edit.js <button> class=foms-ps__btn | static/js/cs/partner-statement-edit.js:201 |  |  |  |
| partner-statement-edit.js <a> class=foms-ps__btn 양식 보기 · 인쇄 | static/js/cs/partner-statement-edit.js:226 |  |  |  |
| partner-statement-options.js <button> class= | static/js/cs/partner-statement-options.js:23 |  |  |  |
| partner-statement-options.js <input> aria-label=옵션을 바꾼 이유 옵션을 바꾼 이유 | static/js/cs/partner-statement-options.js:59 |  |  |  |
| partner-statement-options.js <input> class=pp-optline__memo | static/js/cs/partner-statement-options.js:84, static/js/cs/partner-statement-options.js:100 |  |  |  |
| partner-statement-options.js <input> class= | static/js/cs/partner-statement-options.js:88, static/js/cs/partner-statement-options.js:104 |  |  |  |
| partner-statement-width.js <button> class= | static/js/cs/partner-statement-width.js:43 |  |  |  |
| partner-statement-width.js <button> class=foms-pse__chip | static/js/cs/partner-statement-width.js:132 |  |  |  |
| partner-statement-width.js <tr> data-pse-wref | static/js/cs/partner-statement-width.js:147 |  |  |  |
| partner-statement-width.js <input> data-pse-w=minus | static/js/cs/partner-statement-width.js:153 |  |  |  |
| partner-statement-width.js <input> data-pse-w=reason | static/js/cs/partner-statement-width.js:159 |  |  |  |
| partner-statement-width.js <span> data-pse-wbusy 저장 중… | static/js/cs/partner-statement-width.js:164 |  |  |  |
| partner-statement-width.js <input> class= | static/js/cs/partner-statement-width.js:187, static/js/cs/partner-statement-width.js:188 |  |  |  |
| partner-statement-width.js <button> class=foms-ps__btn 빼지 않음 | static/js/cs/partner-statement-width.js:197 |  |  |  |
| partner-statements.js <tr> data-ps-q | static/js/cs/partner-statements.js:53 |  |  |  |
| partner-statements.js <button> class=foms-ps__btn | static/js/cs/partner-statements.js:107 |  |  |  |
| partner-statements.js <a> class=foms-ps__btn 보기 | static/js/cs/partner-statements.js:134 |  |  |  |
| partner-statements.js <a> class=foms-ps__btn 옵션 채우기 | static/js/cs/partner-statements.js:155 |  |  |  |
| partner-statements.js <input> class= | static/js/cs/partner-statements.js:180 |  |  |  |
| partner-width-presets.js <select> data-pwp-product 어느 품목에 | static/js/cs/partner-width-presets.js:51 |  |  |  |
| partner-width-presets.js <input> class=foms-pse__input | static/js/cs/partner-width-presets.js:63 |  |  |  |
| partner-width-presets.js <button> class=foms-ps__btn foms-ps__btn--danger | static/js/cs/partner-width-presets.js:77 |  |  |  |
| partner-width-presets.js <input> class= | static/js/cs/partner-width-presets.js:135 |  |  |  |
| partner-option-review.js <button> class= | static/js/drawing/partner-option-review.js:25 |  |  |  |
| partner-option-review.js <input> class=pp-optline__memo | static/js/drawing/partner-option-review.js:60, static/js/drawing/partner-option-review.js:75 |  |  |  |
| partner-option-review.js <input> class= | static/js/drawing/partner-option-review.js:64, static/js/drawing/partner-option-review.js:79, static/js/drawing/partner-option-review.js:153, static/js/drawing/partner-option-review.js:157 |  |  |  |
| partner-order-filter.js <button> data-bs-dismiss=offcanvas 닫기 | static/js/foms/partner-order-filter.js:46 |  |  |  |
| partner-as-receive.js <input> class= | static/js/partner/partner-as-receive.js:95 |  |  |  |
| partner-item-options.js <button> class= | static/js/partner/partner-item-options.js:38 |  |  |  |
| partner-item-options.js <input> class=pp-optline__memo | static/js/partner/partner-item-options.js:78 |  |  |  |
| partner-item-options.js <input> class= | static/js/partner/partner-item-options.js:83, static/js/partner/partner-item-options.js:99 |  |  |  |
| partner-item-options.js <input> aria-label=커스텀 내용 커스텀 내용 | static/js/partner/partner-item-options.js:94 |  |  |  |
| partner-items-rail.js <div> class=rail-item | static/js/partner/partner-items-rail.js:55 |  |  |  |
| partner-items-rail.js <input> class= | static/js/partner/partner-items-rail.js:95, static/js/partner/partner-items-rail.js:98 |  |  |  |
| partner-order-entry.js <input> class= | static/js/partner/partner-order-entry.js:44, static/js/partner/partner-order-entry.js:208 |  |  |  |
| partner-order-entry.js <button> class=list-group-item list-group-item-action | static/js/partner/partner-order-entry.js:143 |  |  |  |
| partner-order.js <form> class= | static/js/partner/partner-order.js:83 |  |  |  |
| partner-photo-stage.js <button> class=btn btn-sm | static/js/partner/partner-photo-stage.js:84 |  |  |  |
| partner-photo-stage.js <select> data-pp-photo-link 제품 연결 | static/js/partner/partner-photo-stage.js:102 |  |  |  |
| partner-product-picker.js <button> class=ppp-item | static/js/partner/partner-product-picker.js:47 |  |  |  |
| partner-product-picker.js <input> aria-label=목록에 없는 제품 이름 목록에 없는 제품 이름 | static/js/partner/partner-product-picker.js:68 |  |  |  |
| partner-product-picker.js <button> class=btn btn-primary btn-sm 이 이름으로 넣기 | static/js/partner/partner-product-picker.js:76 |  |  |  |
| partner-product-picker.js <input> class= | static/js/partner/partner-product-picker.js:79, static/js/partner/partner-product-picker.js:147 |  |  |  |
| partner-product-picker.js <div> class=ppp__panel | static/js/partner/partner-product-picker.js:130 |  |  |  |
| partner-product-picker.js <button> class=ppp__back ‹ 뒤로 | static/js/partner/partner-product-picker.js:135 |  |  |  |
| partner-product-picker.js <button> aria-label=닫기 × | static/js/partner/partner-product-picker.js:139 |  |  |  |
| partner-product-picker.js <input> aria-label=제품 찾기 제품 찾기 | static/js/partner/partner-product-picker.js:143 |  |  |  |
| partner-product-picker.js <div> data-col | static/js/partner/partner-product-picker.js:150 |  |  |  |
| partner-request-board.js <button> data-prb-undo 되돌리기 | static/js/shipment/partner-request-board.js:79 | type=button |  |  |
| partner-request-board.js <input> id=prb-pop-date | static/js/shipment/partner-request-board.js:110 | type=date |  |  |
| partner-request-board.js <button> class= + (it.time === t ? 'is-on' : '') + ' + t + ' | static/js/shipment/partner-request-board.js:113 | type=button |  |  |
| partner-request-board.js <button> data-prb-pop-close 닫기 | static/js/shipment/partner-request-board.js:116 | type=button |  |  |
| partner-request-board.js <button> data-prb-pop-ok 확정 | static/js/shipment/partner-request-board.js:117 | type=button |  |  |
| partner-request-board.js <div> id=prb-toast | static/js/shipment/partner-request-board.js:77 |  |  |  |
| partner-request-board.js <div> id=prb-pop # | static/js/shipment/partner-request-board.js:103 |  |  |  |
| partner-request-board.js <input> class= | static/js/shipment/partner-request-board.js:130 |  |  |  |
| partner_price_list.html <a> href={{ url_for('admin.partners') }} | templates/admin/partner_price_list.html:16 |  |  |  |
| partner_price_list.html <select> id=pl-version | templates/admin/partner_price_list.html:24 |  |  |  |
| partner_price_list.html <button> data-pl-edit 편집하기 | templates/admin/partner_price_list.html:25 | type=button |  |  |
| partner_price_list.html <button> data-pl-import-btn | templates/admin/partner_price_list.html:26 | type=button |  |  |
| partner_price_list.html <input> data-pl-import-file 단가표 HTML 파일 | templates/admin/partner_price_list.html:27 | type=file |  |  |
| partner_price_list.html <select> data-pl-brand 불러올 브랜드 | templates/admin/partner_price_list.html:28 |  |  |  |
| partner_price_list.html <button> data-pl-save-open | templates/admin/partner_price_list.html:29 | type=button |  |  |
| partner_price_list.html <form> data-pl-save-form | templates/admin/partner_price_list.html:33 |  |  |  |
| partner_price_list.html <input> id=pl-label | templates/admin/partner_price_list.html:37 |  |  |  |
| partner_price_list.html <input> id=pl-from | templates/admin/partner_price_list.html:41 | type=date |  |  |
| partner_price_list.html <button> class=btn btn-primary btn-sm 새 판 저장 | templates/admin/partner_price_list.html:43 | type=submit |  |  |
| partner_price_list.html <button> data-pl-save-cancel 취소 | templates/admin/partner_price_list.html:44 | type=button |  |  |
| partner_statement_profile.html <a> href={{ url_for('admin.partners') }} | templates/admin/partner_statement_profile.html:14 |  |  |  |
| partner_statement_profile.html <form> data-sp-form | templates/admin/partner_statement_profile.html:17 |  |  |  |
| partner_statement_profile.html <button> class=btn btn-primary btn-sm 저장 | templates/admin/partner_statement_profile.html:21 | type=submit |  |  |
| partners.html <form> action={{ url_for('admin.partners_create') }} | templates/admin/partners.html:16 |  |  |  |
| partners.html <input> name=csrf_token | templates/admin/partners.html:17, templates/admin/partners.html:57, templates/admin/partners.html:63, templates/admin/partners.html:87, templates/admin/partners.html:98, templates/admin/partners.html:105, templates/admin/partners.html:117 | type=hidden |  |  |
| partners.html <input> id=pt-name | templates/admin/partners.html:20 |  |  |  |
| partners.html <input> id=pt-biz | templates/admin/partners.html:24 |  |  |  |
| partners.html <input> id=pt-cname | templates/admin/partners.html:28 |  |  |  |
| partners.html <input> id=pt-cphone | templates/admin/partners.html:32 |  |  |  |
| partners.html <button> class=btn btn-primary btn-sm 협력사 만들기 | templates/admin/partners.html:35 | type=submit |  |  |
| partners.html <a> href={{ url_for('admin.partner_price_list', org_id=org.id) }} | templates/admin/partners.html:54 |  |  |  |
| partners.html <a> href={{ url_for('admin.partner_statement_profile', org_id=org.id) }} | templates/admin/partners.html:55 |  |  |  |
| partners.html <form> action={{ url_for('admin.partners_toggle', org_id=org.id) }} | templates/admin/partners.html:56 |  |  |  |
| partners.html <button> class=btn btn-outline-secondary btn-sm {{ '끄기' if org.is_active else '켜기' }} | templates/admin/partners.html:58 | type=submit |  |  |
| partners.html <form> action={{ url_for('admin.partners_upload_logo', org_id=org.id) }} | templates/admin/partners.html:62 |  |  |  |
| partners.html <input> id=pt-logo-{{ org.id }} | templates/admin/partners.html:73 | type=file |  |  |
| partners.html <button> class=btn btn-outline-primary btn-sm 로고 올리기 | templates/admin/partners.html:75 | type=submit |  |  |
| partners.html <form> action={{ url_for('admin.partners_set_user_phone', user_id=u.id) }} | templates/admin/partners.html:86 |  |  |  |
| partners.html <input> name=contact_phone aria-label={{ u.username }} 연락처 {{ u.username }} 연락처 | templates/admin/partners.html:88 | type=tel |  |  |
| partners.html <button> class=btn btn-outline-primary btn-sm text-nowrap 저장 | templates/admin/partners.html:89 | type=submit |  |  |
| partners.html <form> action={{ url_for('admin.partners_reset_password', user_id=u.id) }} | templates/admin/partners.html:97 |  |  |  |
| partners.html <input> name=password | templates/admin/partners.html:99 | type=password |  |  |
| partners.html <button> class=btn btn-outline-primary btn-sm text-nowrap 바꾸기 | templates/admin/partners.html:100 | type=submit |  |  |
| partners.html <form> action={{ url_for('admin.partners_toggle_user', user_id=u.id) }} | templates/admin/partners.html:104 |  |  |  |
| partners.html <button> class=btn btn-outline-secondary btn-sm text-nowrap {{ '끄기' if u.is_active else '켜기' }} | templates/admin/partners.html:106 | type=submit |  |  |
| partners.html <form> action={{ url_for('admin.partners_add_user', org_id=org.id) }} | templates/admin/partners.html:116 |  |  |  |
| partners.html <input> id=pt-u-{{ org.id }} | templates/admin/partners.html:120 |  |  |  |
| partners.html <input> id=pt-n-{{ org.id }} | templates/admin/partners.html:124 |  |  |  |
| partners.html <input> id=pt-ph-{{ org.id }} | templates/admin/partners.html:128 | type=tel |  |  |
| partners.html <input> id=pt-p-{{ org.id }} | templates/admin/partners.html:132 | type=password |  |  |
| partners.html <button> class=btn btn-primary btn-sm 계정 만들기 | templates/admin/partners.html:134 | type=submit |  |  |
| partner_statements_body.html <a> href={{ url_for('erp_partner_statements_page.erp_partner_width_presets') }} | templates/cs/partials/partner_statements_body.html:16 |  |  |  |
| partner_statements_body.html <input> id=ps-search | templates/cs/partials/partner_statements_body.html:27 | type=search |  |  |
| partner_statements_body.html <button> data-ps-bulk 자동 완성만 한꺼번에 발행 | templates/cs/partials/partner_statements_body.html:36 | type=button |  |  |
| partner_statements_body.html <select> id=ps-pay-org | templates/cs/partials/partner_statements_body.html:56 |  |  |  |
| partner_statements_body.html <a> data-pay-export 이달 장부 엑셀로 받기 | templates/cs/partials/partner_statements_body.html:58 |  |  |  |
| partner_statements_body.html <form> data-pay-form | templates/cs/partials/partner_statements_body.html:60 |  |  |  |
| partner_statements_body.html <input> name=paid_on | templates/cs/partials/partner_statements_body.html:61 | type=date |  |  |
| partner_statements_body.html <input> name=amount | templates/cs/partials/partner_statements_body.html:62 | type=text |  |  |
| partner_statements_body.html <select> data-pay-statements | templates/cs/partials/partner_statements_body.html:65 |  |  |  |
| partner_statements_body.html <input> name=memo | templates/cs/partials/partner_statements_body.html:66 | type=text |  |  |
| partner_statements_body.html <button> class=foms-ps__btn foms-ps__btn--primary 입금 기록 | templates/cs/partials/partner_statements_body.html:67 | type=submit |  |  |
| partner_option_fill.html <a> href={{ url_for('order_edit.edit_order', order_id=order_id) }} 주문 화면 (사진 · 도면) | templates/cs/partner_option_fill.html:16 |  |  |  |
| partner_option_fill.html <a> href={{ url_for('erp_partner_statements_page.erp_partner_statements') }} 목록 | templates/cs/partner_option_fill.html:17 |  |  |  |
| partner_option_fill.html <button> data-pof-save 저장 | templates/cs/partner_option_fill.html:23 | type=button |  |  |
| partner_statement_edit.html <a> href={{ url_for('erp_partner_statements_page.erp_partner_statements') }} 목록 | templates/cs/partner_statement_edit.html:20 |  |  |  |
| partner_width_presets.html <a> href={{ url_for('erp_partner_statements_page.erp_partner_statements') }} 명세서 목록 | templates/cs/partner_width_presets.html:11 |  |  |  |
| partner_width_presets.html <select> id=pwp-org | templates/cs/partner_width_presets.html:17 |  |  |  |
| partner_width_presets.html <button> data-pwp-add | templates/cs/partner_width_presets.html:27 | type=button |  |  |
| partner_width_presets.html <button> data-pwp-save 저장 | templates/cs/partner_width_presets.html:28 | type=button |  |  |
| home.html <a> href={{ url_for('partner_portal.new_order') }} | templates/partner/home.html:12 |  |  |  |
| home.html <a> href={{ url_for('partner_portal.home', stage=step.label) }} {{ step.label }}' 단계만 보기 | templates/partner/home.html:17 |  |  |  |
| home.html <form> data-pp-autosubmit | templates/partner/home.html:26 |  |  |  |
| home.html <input> name=q aria-label=검색 검색 | templates/partner/home.html:29 | type=text |  |  |
| home.html <button> aria-label=검색 검색 | templates/partner/home.html:30, templates/partner/home.html:69 | type=submit |  |  |
| home.html <select> name=stage aria-label=단계 단계 | templates/partner/home.html:32 |  |  |  |
| home.html <select> name=manager aria-label=담당 담당 | templates/partner/home.html:37 |  |  |  |
| home.html <input> name=turn | templates/partner/home.html:42, templates/partner/home.html:62 | type=hidden |  |  |
| home.html <input> name=mine | templates/partner/home.html:43, templates/partner/home.html:63 | type=hidden |  |  |
| home.html <a> href={{ url_for('partner_portal.home') }} | templates/partner/home.html:44 |  |  |  |
| home.html <form> action={{ url_for('partner_portal.home') }} | templates/partner/home.html:60 |  |  |  |
| home.html <input> name=stage | templates/partner/home.html:61 | type=hidden |  |  |
| home.html <input> name=aftercare | templates/partner/home.html:64 | type=hidden |  |  |
| home.html <input> name=sort | templates/partner/home.html:65 | type=hidden |  |  |
| home.html <input> name=view | templates/partner/home.html:66 | type=hidden |  |  |
| home.html <input> id=ppMobileSearch | templates/partner/home.html:68 | type=text |  |  |
| home.html <a> href={{ url_for('partner_portal.home', view='orders', q=q) }} 전체 {{ pipeline ¦ sum(attribute='count') | templates/partner/home.html:72 |  |  |  |
| home.html <a> href={{ url_for('partner_portal.home', stage=step.label, q=q) }} {{ step.label }} {{ step.count }} | templates/partner/home.html:74 |  |  |  |
| home.html <a> href={{ url_for('partner_portal.home', mine='1', q=q) }} | templates/partner/home.html:76 |  |  |  |
| home.html <a> href={{ url_for('partner_portal.home', sort=key, q=q, stage=filters.stage or None, turn=filters.turn or None, mine=filters.mine or None, aftercare=filters.aftercare or None) }} {{ label }} | templates/partner/home.html:83 |  |  |  |
| home.html <a> href={{ url_for('partner_portal.home', sort=key, q=filters.q or None, stage=filters.stage or None, turn=filters.turn or None, mine=filters.mine or None, manager=filters.manager or None, aftercare=filters.aftercare or None) }} {{ label }} | templates/partner/home.html:106 |  |  |  |
| home.html <button> data-pp-as-open={{ url_for('partner_as.as_form', order_id=o.id) }} {{ o.as_action }} | templates/partner/home.html:119 | type=button |  |  |
| home.html <a> href={{ url_for('partner_portal.order_detail', order_id=o.id) }} {{ o.customer_name }} | templates/partner/home.html:120 |  |  |  |
| home.html <form> data-pp-json-url={{ url_for('partner_api.update_my_phone') }} | templates/partner/home.html:135 |  |  |  |
| home.html <input> name=contact_phone | templates/partner/home.html:137 | type=tel |  |  |
| home.html <button> class=pp-btn 저장 | templates/partner/home.html:139 | type=submit |  |  |
| layout.html <a> href={{ pp_back }} aria-label=뒤로 가기 뒤로 가기 | templates/partner/layout.html:38 |  |  |  |
| layout.html <button> data-pp-sheet-open=ppMoreSheet 더보기 | templates/partner/layout.html:40 | type=button |  |  |
| layout.html <button> data-pp-push-toggle 알림 받기 | templates/partner/layout.html:44 | type=button |  |  |
| layout.html <a> data-pp-nav={{ id }} | templates/partner/layout.html:49 |  |  |  |
| layout.html <a> href={{ url_for('partner_portal.home') }} {{ org.name }} · 주문 | templates/partner/layout.html:60 |  |  |  |
| layout.html <form> action={{ url_for('auth.switch_back') }} | templates/partner/layout.html:64, templates/partner/layout.html:110 |  |  |  |
| layout.html <input> name=csrf_token | templates/partner/layout.html:65, templates/partner/layout.html:75, templates/partner/layout.html:111, templates/partner/layout.html:116 | type=hidden |  |  |
| layout.html <button> class=btn btn-sm btn-outline-primary 관리자로 돌아가기 | templates/partner/layout.html:66 | type=submit |  |  |
| layout.html <button> data-pp-push-toggle | templates/partner/layout.html:70 | type=button |  |  |
| layout.html <form> action={{ url_for('auth.logout') }} | templates/partner/layout.html:74, templates/partner/layout.html:115 |  |  |  |
| layout.html <button> class=btn btn-sm btn-outline-secondary 로그아웃 | templates/partner/layout.html:76 | type=submit |  |  |
| layout.html <a> href={{ url_for('partner_portal.home') }} | templates/partner/layout.html:82 |  |  |  |
| layout.html <a> href={{ url_for('partner_portal.home', turn='1') }} | templates/partner/layout.html:83 |  |  |  |
| layout.html <a> href={{ url_for('partner_portal.shipments') }} | templates/partner/layout.html:84 |  |  |  |
| layout.html <a> href={{ url_for('partner_portal.home', aftercare='1') }} | templates/partner/layout.html:85 |  |  |  |
| layout.html <a> href={{ url_for('partner_portal.new_order') }} | templates/partner/layout.html:86 |  |  |  |
| layout.html <a> href={{ url_for('partner_statements_portal.ledger') }} | templates/partner/layout.html:87, templates/partner/layout.html:107 |  |  |  |
| layout.html <a> href={{ url_for('partner_portal.notices') }} | templates/partner/layout.html:89, templates/partner/layout.html:108 |  |  |  |
| layout.html <button> data-pp-sheet-close 닫기 | templates/partner/layout.html:102 | type=button |  |  |
| layout.html <button> class=btn btn-outline-primary 관리자로 돌아가기 | templates/partner/layout.html:112 | type=submit |  |  |
| layout.html <button> class=btn btn-outline-secondary 로그아웃 | templates/partner/layout.html:117 | type=submit |  |  |
| new_order.html <form> id=ppNewOrder | templates/partner/new_order.html:22 |  |  |  |
| new_order.html <button> class=nav-link active | templates/partner/new_order.html:29 | type=button |  |  |
| new_order.html <button> class=nav-link 저장한 뒤 열립니다 | templates/partner/new_order.html:30, templates/partner/new_order.html:32 | type=button |  |  |
| new_order.html <button> class=nav-link 시공이 끝나면 열립니다 | templates/partner/new_order.html:31 | type=button |  |  |
| new_order.html <input> id=ppCustomerName | templates/partner/new_order.html:46 |  |  |  |
| new_order.html <input> id=ppMeasuredYes | templates/partner/new_order.html:66 | type=radio |  |  |
| new_order.html <input> id=ppMeasuredNo | templates/partner/new_order.html:68 | type=radio |  |  |
| new_order.html <textarea> id=ppMemo | templates/partner/new_order.html:80 |  |  |  |
| new_order.html <button> class=btn btn-primary | templates/partner/new_order.html:99 | type=submit |  |  |
| new_order.html <a> href={{ url_for('partner_portal.home') }} 목록으로 | templates/partner/new_order.html:100 |  |  |  |
| order_detail.html <button> data-pp-tab=order 주문 | templates/partner/order_detail.html:28 | type=button |  |  |
| order_detail.html <button> data-pp-tab=drawing 도면 | templates/partner/order_detail.html:29 | type=button |  |  |
| order_detail.html <button> data-pp-tab=completion 완공·AS | templates/partner/order_detail.html:30 | type=button |  |  |
| order_detail.html <button> data-pp-tab=history 이력 | templates/partner/order_detail.html:31 | type=button |  |  |
| order_detail.html <button> data-pp-tab=statements 명세서 | templates/partner/order_detail.html:32 | type=button |  |  |
| order_detail.html <button> data-pp-tab=order | templates/partner/order_detail.html:40 | type=button |  |  |
| order_detail.html <button> data-pp-tab=drawing | templates/partner/order_detail.html:41 | type=button |  |  |
| order_detail.html <button> data-pp-tab=completion 시공이 끝나면 열립니다 | templates/partner/order_detail.html:42 | type=button |  |  |
| order_detail.html <button> data-pp-tab=history | templates/partner/order_detail.html:43 | type=button |  |  |
| order_detail.html <button> data-pp-tab=statements | templates/partner/order_detail.html:44 | type=button |  |  |
| order_detail.html <a> href={{ url_for('partner_statements_portal.view', statement_id=s.id) }} {{ s.date }} · {{ s.doc_no }} · {{ '{:,} | templates/partner/order_detail.html:67 |  |  |  |
| address_modal.html <button> data-pp-sheet-close 닫기 | templates/partner/partials/address_modal.html:8 | type=button |  |  |
| address_modal.html <input> data-pp-address-query 주소 검색어 | templates/partner/partials/address_modal.html:12 | type=text |  |  |
| address_modal.html <button> data-pp-address-search | templates/partner/partials/address_modal.html:13 | type=button |  |  |
| address_modal.html <input> id=ppAddressDetail | templates/partner/partials/address_modal.html:17 | type=text |  |  |
| address_modal.html <button> data-pp-address-apply | templates/partner/partials/address_modal.html:23 | type=button |  |  |
| address_modal.html <button> data-pp-sheet-close | templates/partner/partials/address_modal.html:24 | type=button |  |  |
| as_receive_modal.html <button> data-pp-asm-close 닫기 | templates/partner/partials/as_receive_modal.html:14 | type=button |  |  |
| as_receive_modal.html <summary> class=small fw-bold 지난 AS 요약 보기 | templates/partner/partials/as_receive_modal.html:22 |  |  |  |
| as_receive_modal.html <textarea> id=ppAsContent | templates/partner/partials/as_receive_modal.html:33 |  |  |  |
| as_receive_modal.html <button> data-pp-asm-load-prev 지난 증상 불러오기 | templates/partner/partials/as_receive_modal.html:36 | type=button |  |  |
| as_receive_modal.html <input> id=ppAsRecurrence | templates/partner/partials/as_receive_modal.html:42 | type=checkbox |  |  |
| as_receive_modal.html <input> id=ppAsChangeNote | templates/partner/partials/as_receive_modal.html:48 | type=text |  |  |
| as_receive_modal.html <summary> class=small fw-bold 저희 시공팀 완공 사진에서 고르기 | templates/partner/partials/as_receive_modal.html:51 |  |  |  |
| as_receive_modal.html <button> data-action=camera | templates/partner/partials/as_receive_modal.html:61 | type=button |  |  |
| as_receive_modal.html <button> data-action=gallery | templates/partner/partials/as_receive_modal.html:62 | type=button |  |  |
| as_receive_modal.html <input> id=ppAsFiles | templates/partner/partials/as_receive_modal.html:64 | type=file |  |  |
| as_receive_modal.html <input> class=visually-hidden foms-photo-capture__gallery-input | templates/partner/partials/as_receive_modal.html:65 | type=file |  |  |
| as_receive_modal.html <button> data-pp-asm-close 취소 | templates/partner/partials/as_receive_modal.html:78 | type=button |  |  |
| as_receive_modal.html <button> data-pp-asm-retry AS방 다시 보내기 | templates/partner/partials/as_receive_modal.html:79 | type=button |  |  |
| as_receive_modal.html <button> data-pp-asm-submit | templates/partner/partials/as_receive_modal.html:80 | type=button |  |  |
| calendar_day_sheet.html <button> data-pp-sheet-close 목록 닫기 | templates/partner/partials/calendar_day_sheet.html:7 | type=button |  |  |
| calendar_day_sheet.html <button> data-pp-day-step=-1 전날 | templates/partner/partials/calendar_day_sheet.html:12 | type=button |  |  |
| calendar_day_sheet.html <button> data-pp-day-step=1 다음날 | templates/partner/partials/calendar_day_sheet.html:17 | type=button |  |  |
| calendar_day_sheet.html <button> data-pp-sheet-close 닫기 | templates/partner/partials/calendar_day_sheet.html:18 | type=button |  |  |
| calendar_day_sheet.html <a> href={{ url_for('partner_portal.order_detail', order_id=row.id) }} | templates/partner/partials/calendar_day_sheet.html:29 |  |  |  |
| construction_calendar.html <a> href={{ cal_url }}?cal={{ cal.prev }} aria-label=지난달 지난달 | templates/partner/partials/construction_calendar.html:11 |  |  |  |
| construction_calendar.html <a> href={{ cal_url }}?cal={{ cal.next }} aria-label=다음달 다음달 | templates/partner/partials/construction_calendar.html:14 |  |  |  |
| construction_calendar.html <a> href={{ cal_url }} 이번 달 | templates/partner/partials/construction_calendar.html:17 |  |  |  |
| construction_calendar.html <button> data-pp-day-tile {{ c.day }}일 시공 {{ c.count }}건, 내 회사 주문 | templates/partner/partials/construction_calendar.html:40 | type=button |  |  |
| drawing_thumbs.html <a> data-foms-lightbox-src={{ t.url }} {{ t.label }} | templates/partner/partials/drawing_thumbs.html:5 |  |  |  |
| home_today.html <button> data-pp-day-open={{ cal.today.iso }} 오늘 목록 | templates/partner/partials/home_today.html:14 | type=button |  |  |
| home_today.html <a> href={{ url_for('partner_portal.home', turn='1') }} | templates/partner/partials/home_today.html:17 |  |  |  |
| home_today.html <a> href={{ url_for('partner_portal.home', view='orders') }} | templates/partner/partials/home_today.html:18 |  |  |  |
| home_today.html <a> href={{ url_for('partner_portal.new_order') }} | templates/partner/partials/home_today.html:19 |  |  |  |
| info_fields.html <input> id={{ id }} | templates/partner/partials/info_fields.html:6, templates/partner/partials/info_fields.html:18 |  |  |  |
| info_fields.html <input> id={{ id }}Manual | templates/partner/partials/info_fields.html:8 | type=checkbox |  |  |
| info_fields.html <button> data-pp-sheet-open=ppAddressModal | templates/partner/partials/info_fields.html:16 | type=button |  |  |
| info_fields.html <input> id={{ id }} 누르거나 달력 단추를 누르면 날짜 선택 | templates/partner/partials/info_fields.html:24 | type=text |  |  |
| info_fields.html <button> data-pp-date-open={{ id }} {{ label }} 달력 열기 | templates/partner/partials/info_fields.html:25 | type=button |  |  |
| info_fields.html <select> id={{ id }}Select | templates/partner/partials/info_fields.html:33 |  |  |  |
| info_fields.html <input> id={{ id }} {{ label }} 직접 입력 | templates/partner/partials/info_fields.html:38 | type=text |  |  |
| info_fields.html <input> id={{ input_id }} | templates/partner/partials/info_fields.html:46 | type=text |  |  |
| item_card.html <input> data-s=spec_width | templates/partner/partials/item_card.html:11 |  |  |  |
| item_card.html <input> data-s=spec_depth | templates/partner/partials/item_card.html:13 |  |  |  |
| item_card.html <input> data-s=spec_height | templates/partner/partials/item_card.html:15 |  |  |  |
| item_card.html <button> data-pp-remove-spec 이 규격 줄 빼기 | templates/partner/partials/item_card.html:16 | type=button |  |  |
| item_card.html <button> data-pp-remove-item 이 항목 빼기 | templates/partner/partials/item_card.html:24 | type=button |  |  |
| item_card.html <input> data-k=product_name | templates/partner/partials/item_card.html:30, templates/partner/partials/item_card.html:33 |  |  |  |
| item_card.html <button> data-pp-product-pick 제품명 목록 열기 | templates/partner/partials/item_card.html:31 | type=button |  |  |
| item_card.html <button> data-pp-add-spec | templates/partner/partials/item_card.html:40 | type=button |  |  |
| item_card.html <input> data-k={{ key }} | templates/partner/partials/item_card.html:56 |  |  |  |
| item_card.html <textarea> data-k=extra_input {{ it.extra_input or '' }} | templates/partner/partials/item_card.html:65 |  |  |  |
| item_card.html <a> data-foms-lightbox-src={{ p.url }} | templates/partner/partials/item_card.html:72 |  |  |  |
| item_card.html <button> data-pp-att-unlink={{ p.id }} {{ p.filename }} 공통으로 이동 | templates/partner/partials/item_card.html:72 | type=button |  |  |
| items_rail.html <button> data-pp-add-item + 항목 | templates/partner/partials/items_rail.html:11 | type=button |  |  |
| items_rail.html <input> data-pp-rail-search 항목 검색 | templates/partner/partials/items_rail.html:13 | type=search |  |  |
| items_rail.html <button> data-pp-rail-summary 전체 항목 요약 | templates/partner/partials/items_rail.html:17 | type=button |  |  |
| items_rail.html <button> data-pp-add-item | templates/partner/partials/items_rail.html:25 | type=button |  |  |
| items_rail.html <button> data-pp-rail-prev ◀ 이전 | templates/partner/partials/items_rail.html:33 | type=button |  |  |
| items_rail.html <button> data-pp-rail-next 다음 항목 ▶ | templates/partner/partials/items_rail.html:34 | type=button |  |  |
| notice_modal.html <button> data-pp-notice-ok 확인 | templates/partner/partials/notice_modal.html:22 | type=button |  |  |
| order_actions.html <button> data-pp-items-url={{ url_for('partner_api.update_items', order_id=view.id) }} | templates/partner/partials/order_actions.html:6 | type=button |  |  |
| order_actions.html <button> data-pp-goto-tab=drawing 수정 요청 보내기 | templates/partner/partials/order_actions.html:9 | type=button |  |  |
| order_actions.html <button> data-pp-receive-url={{ url_for('partner_api.confirm_drawing_receipt', order_id=view.id) }} | templates/partner/partials/order_actions.html:12 | type=button |  |  |
| order_actions.html <button> data-pp-approve-url={{ url_for('partner_api.confirm_drawing_receipt', order_id=view.id) }} | templates/partner/partials/order_actions.html:14 | type=button |  |  |
| order_actions.html <button> data-pp-approve-url={{ url_for('partner_api.approve_drawing', order_id=view.id) }} | templates/partner/partials/order_actions.html:17 | type=button |  |  |
| order_actions.html <button> data-pp-as-open={{ url_for('partner_as.as_form', order_id=view.id) }} {{ 'AS 접수 수정' if as_open else ('AS 재접수' | templates/partner/partials/order_actions.html:21 | type=button |  |  |
| order_actions.html <a> href={{ url_for('partner_portal.home') }} 목록으로 | templates/partner/partials/order_actions.html:23 |  |  |  |
| order_completion.html <input> id {{ p.filename }} 를 AS 에 붙이기 | templates/partner/partials/order_completion.html:8 | type=checkbox |  |  |
| order_completion.html <a> data-foms-lightbox-src={{ p.url }} 크게 보기 | templates/partner/partials/order_completion.html:9 |  |  |  |
| order_completion.html <summary> class= 고친 기록 {{ c.edits ¦ length }}번 | templates/partner/partials/order_completion.html:17 |  |  |  |
| order_completion.html <button> data-pp-as-open={{ as_url }} AS 접수 수정 | templates/partner/partials/order_completion.html:35 | type=button |  |  |
| order_completion.html <button> data-pp-as-push={{ as_url }}/push AS방 다시 보내기 | templates/partner/partials/order_completion.html:43 | type=button |  |  |
| order_completion.html <summary> class=fw-semibold {{ c.ordinal }}번째 AS · 접수 {{ c.received_ | templates/partner/partials/order_completion.html:53 |  |  |  |
| order_completion.html <button> data-pp-as-open={{ as_url }} {{ 'AS 재접수' if as_mode == 'reintake' els | templates/partner/partials/order_completion.html:67 | type=button |  |  |
| order_delete.html <button> data-pp-delete-open | templates/partner/partials/order_delete.html:5 | type=button |  |  |
| order_delete.html <input> id=ppDeleteReason | templates/partner/partials/order_delete.html:9 | type=text |  |  |
| order_delete.html <button> data-pp-delete-go 지우기 | templates/partner/partials/order_delete.html:11 | type=button |  |  |
| order_delete.html <button> data-pp-delete-cancel 그만두기 | templates/partner/partials/order_delete.html:12 | type=button |  |  |
| order_drawing.html <a> href={{ f.url }} {{ f.label }} | templates/partner/partials/order_drawing.html:32 |  |  |  |
| order_drawing.html <input> data-pp-pick-no={{ f.no }} {{ f.label }} | templates/partner/partials/order_drawing.html:40 | type=checkbox |  |  |
| order_drawing.html <form> data-pp-post-url={{ url_for('partner_api.request_revision', order_id=view.id) }} | templates/partner/partials/order_drawing.html:50 |  |  |  |
| order_drawing.html <textarea> id=ppRevisionNote | templates/partner/partials/order_drawing.html:52 |  |  |  |
| order_drawing.html <input> id=ppRevisionPhotos | templates/partner/partials/order_drawing.html:53 | type=file |  |  |
| order_drawing.html <button> class=btn btn-sm btn-outline-primary w-100 수정 요청 보내기 | templates/partner/partials/order_drawing.html:54 | type=submit |  |  |
| order_drawing.html <a> data-foms-lightbox-src={{ r.url }} 참고 사진 {{ loop.index }} 열기 | templates/partner/partials/order_drawing.html:67 |  |  |  |
| order_files.html <form> id=ppMoreFiles | templates/partner/partials/order_files.html:7 |  |  |  |
| order_files.html <button> class=btn btn-sm btn-primary mt-2 | templates/partner/partials/order_files.html:12 | type=submit |  |  |
| order_files.html <a> data-foms-lightbox-src={{ f.url }} | templates/partner/partials/order_files.html:22 |  |  |  |
| order_files.html <select> data-pp-att-link={{ f.id }} {{ f.filename }} 제품 연결 | templates/partner/partials/order_files.html:24 |  |  |  |
| order_files.html <a> data-foms-lightbox-src={{ f.url }} {{ f.filename }} | templates/partner/partials/order_files.html:44 |  |  |  |
| order_info.html <input> id=ppCustomerName {{ ro('고객명', view.customer_name) }} | templates/partner/partials/order_info.html:17 |  |  |  |
| order_info.html <form> data-pp-json-url={{ url_for('partner_api.change_manager', order_id=view.id) }} | templates/partner/partials/order_info.html:27 |  |  |  |
| order_info.html <select> name=user_id aria-label=담당 바꾸기 담당 바꾸기 | templates/partner/partials/order_info.html:28 |  |  |  |
| order_info.html <button> class=btn btn-sm btn-outline-primary text-nowrap 담당 바꾸기 | templates/partner/partials/order_info.html:31 | type=submit |  |  |
| order_info.html <input> class=form-control form-control-sm | templates/partner/partials/order_info.html:35 | type=text |  |  |
| order_info.html <button> data-pp-info-save | templates/partner/partials/order_info.html:71 | type=button |  |  |
| order_options.html <input> data-k=product_name | templates/partner/partials/order_options.html:11 | type=hidden |  |  |
| order_push.html <button> data-pp-push=measurement 보낼 글과 실측 사진 {{ measure_file_count }}장을 영 | templates/partner/partials/order_push.html:11 | type=button |  |  |
| order_push.html <button> data-pp-push=drawing 보낼 글 + 최종 도면을 발주방으로 | templates/partner/partials/order_push.html:12 | type=button |  |  |
| order_push.html <button> data-pp-push-preview | templates/partner/partials/order_push.html:13 | type=button |  |  |
| order_push.html <button> data-pp-request-drawing | templates/partner/partials/order_push.html:21 | type=button |  |  |
| order_push.html <textarea> data-pp-push-text 보낼 글 | templates/partner/partials/order_push.html:26 |  |  |  |
| order_rows.html <a> data-pp-order-id={{ o.id }} {{ date_cell(o.date_cell) }} | templates/partner/partials/order_rows.html:8 |  |  |  |
| photo_zone.html <input> data-pp-photo-input {{ title }} 고르기 | templates/partner/partials/photo_zone.html:12 | type=file |  |  |
| photo_zone.html <button> data-pp-photo-pick | templates/partner/partials/photo_zone.html:13 | type=button |  |  |
| photo_zone.html <input> data-pp-photo-album {{ title }} 앨범에서 고르기 | templates/partner/partials/photo_zone.html:14 | type=file |  |  |
| photo_zone.html <input> data-pp-photo-camera {{ title }} 찍기 | templates/partner/partials/photo_zone.html:15 | type=file |  |  |
| photo_zone.html <button> data-pp-photo-shoot | templates/partner/partials/photo_zone.html:16 | type=button |  |  |
| push_panel.html <button> data-pp-push-enable 이 기기에서 알림 받기 | templates/partner/partials/push_panel.html:6 | type=button |  |  |
| push_panel.html <button> data-pp-push-test 시험 알림 | templates/partner/partials/push_panel.html:7 | type=button |  |  |
| push_panel.html <button> data-pp-push-disable 알림 끄기 | templates/partner/partials/push_panel.html:8 | type=button |  |  |
| turn_board.html <button> data-foms-lightbox-src={{ s.url }} {{ s.label }} 크게 보기 | templates/partner/partials/turn_board.html:21 | type=button |  |  |
| turn_board.html <a> href={{ url_for('partner_portal.order_detail', order_id=c.id) }}#drawing 주문 열기 | templates/partner/partials/turn_board.html:25 |  |  |  |
| turn_board.html <a> href={{ url_for('partner_portal.order_detail', order_id=c.id) }}#drawing 수정 요청 | templates/partner/partials/turn_board.html:26 |  |  |  |
| turn_board.html <a> href={{ url_for('partner_portal.order_detail', order_id=c.id) }}#drawing 도면 골라 확인 | templates/partner/partials/turn_board.html:28 |  |  |  |
| turn_board.html <button> data-pp-approve-url={{ url_for('partner_api.confirm_drawing_receipt', order_id=c.id) }} 확인했어요 | templates/partner/partials/turn_board.html:30 | type=button |  |  |
| turn_board.html <button> data-pp-approve-url={{ url_for('partner_api.approve_drawing', order_id=c.id) }} 이대로 만들어 주세요 | templates/partner/partials/turn_board.html:32 | type=button |  |  |
| turn_board.html <a> data-pp-order-id={{ o.id }} {{ date_cell(o.date_cell) }} | templates/partner/partials/turn_board.html:42 |  |  |  |
| shipments.html <form> data-pp-autosubmit | templates/partner/shipments.html:15 |  |  |  |
| shipments.html <input> id=ppShipDate | templates/partner/shipments.html:17 | type=date |  |  |
| shipments.html <a> href={{ url_for('partner_portal.shipments', date=board.selected) }} | templates/partner/shipments.html:22 |  |  |  |
| shipments.html <a> href={{ url_for('partner_portal.shipments', date=d.iso) }} | templates/partner/shipments.html:25 |  |  |  |
| shipments.html <a> href={{ url_for('partner_portal.order_detail', order_id=row.id) }} | templates/partner/shipments.html:43 |  |  |  |
| statement_form.html <button> data-psf-print 인쇄 · PDF 저장 | templates/partner/statement_form.html:13 | type=button |  |  |
| statement_view.html <a> href={{ url_for('partner_statements_portal.ledger', month=stmt.date[:7]) }} | templates/partner/statement_view.html:15 |  |  |  |
| statement_view.html <a> href={{ url_for('partner_statements_portal.print_form', statement_id=stmt.id) }} | templates/partner/statement_view.html:16 |  |  |  |
| statement_view.html <button> data-pp-statement-ack | templates/partner/statement_view.html:19 | type=button |  |  |
| statement_view.html <button> data-pp-copy={{ a }} | templates/partner/statement_view.html:29 | type=button |  |  |
| statement_view.html <a> href={{ d.url }} | templates/partner/statement_view.html:36 |  |  |  |
| statement_view.html <a> href={{ url_for('partner_portal.order_detail', order_id=order_id) }}#drawing 주문 화면에서 보기 | templates/partner/statement_view.html:38 |  |  |  |
| statement_view.html <form> data-pp-statement-ask | templates/partner/statement_view.html:49 |  |  |  |
| statement_view.html <select> id=ppSvLine | templates/partner/statement_view.html:51 |  |  |  |
| statement_view.html <textarea> id=ppSvText | templates/partner/statement_view.html:56 |  |  |  |
| statement_view.html <button> class=pp-sv__btn pp-sv__btn--primary 문의 보내기 | templates/partner/statement_view.html:57 | type=submit |  |  |
| statements.html <a> href={{ url_for('partner_statements_portal.ledger', month=ledger.prev) }} aria-label=지난달 지난달 | templates/partner/statements.html:11 |  |  |  |
| statements.html <a> href={{ url_for('partner_statements_portal.ledger', month=ledger.next) }} aria-label=다음 달 다음 달 | templates/partner/statements.html:13 |  |  |  |
| statements.html <a> href={{ url_for('partner_statements_portal.export', month=ledger.month) }} | templates/partner/statements.html:21 |  |  |  |
| statements.html <a> href={{ url_for('partner_statements_portal.view', statement_id=r.id) }} | templates/partner/statements.html:33 |  |  |  |
| statements.html <summary> class= 제품 {{ r.products¦length }}개 | templates/partner/statements.html:40 |  |  |  |
| partner_request_board.html <div> data-prb-fold | templates/shipment/partials/partner_request_board.html:14 |  |  |  |
| partner_request_board.html <a> href={{ url_for('order_edit.edit_order', order_id=h.order_id, open='erp-order') }} #{{ h.order_id }} {{ h.customer_name }} | templates/shipment/partials/partner_request_board.html:47 |  |  |  |
| partner_request_board.html <button> data-prb-revert={{ h.order_id }} 되돌리기 | templates/shipment/partials/partner_request_board.html:52 | type=button |  |  |
| partner_request_board.html <button> data-prb-log-toggle | templates/shipment/partials/partner_request_board.html:53 | type=button |  |  |
| partner_request_board.html <button> data-prb-drop-close 닫기 ▴ | templates/shipment/partials/partner_request_board.html:59 | type=button |  |  |
| partner_request_chip.html <a> data-prb-chip={{ p.id }} {{ p.date[5:] }} #{{ p.id }} | templates/shipment/partials/partner_request_chip.html:6 |  |  |  |
| partner_request_drop_button.html <button> data-prb-drop-toggle 협력사 희망 {{ _prb.count }} | templates/shipment/partials/partner_request_drop_button.html:7 | type=button |  |  |

## JS 듣는 움직임 (107)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| partner-price-list-panel.js change | static/js/admin/partner-price-list-panel.js:77, static/js/admin/partner-price-list-panel.js:93, static/js/admin/partner-price-list-panel.js:153, static/js/admin/partner-price-list-panel.js:157, static/js/admin/partner-price-list-panel.js:163, static/js/admin/partner-price-list-panel.js:197 |  |  |  |
| partner-price-list-panel.js input | static/js/admin/partner-price-list-panel.js:82, static/js/admin/partner-price-list-panel.js:89, static/js/admin/partner-price-list-panel.js:101, static/js/admin/partner-price-list-panel.js:114, static/js/admin/partner-price-list-panel.js:115, static/js/admin/partner-price-list-panel.js:179, static/js/admin/partner-price-list-panel.js:183, static/js/admin/partner-price-list-panel.js:190 |  |  |  |
| partner-price-list-tree.js click | static/js/admin/partner-price-list-tree.js:82 |  |  |  |
| partner-price-list.js change | static/js/admin/partner-price-list.js:113, static/js/admin/partner-price-list.js:245, static/js/admin/partner-price-list.js:262, static/js/admin/partner-price-list.js:265 |  |  |  |
| partner-price-list.js click | static/js/admin/partner-price-list.js:129, static/js/admin/partner-price-list.js:152, static/js/admin/partner-price-list.js:183, static/js/admin/partner-price-list.js:244, static/js/admin/partner-price-list.js:264, static/js/admin/partner-price-list.js:272, static/js/admin/partner-price-list.js:279 |  |  |  |
| partner-price-list.js submit | static/js/admin/partner-price-list.js:280 |  |  |  |
| partner-price-list.js beforeunload | static/js/admin/partner-price-list.js:292 |  |  |  |
| partner-statement-profile.js submit | static/js/admin/partner-statement-profile.js:66 |  |  |  |
| partner-option-fill.js click | static/js/cs/partner-option-fill.js:49, static/js/cs/partner-option-fill.js:50, static/js/cs/partner-option-fill.js:63, static/js/cs/partner-option-fill.js:78, static/js/cs/partner-option-fill.js:154, static/js/cs/partner-option-fill.js:165, static/js/cs/partner-option-fill.js:209 |  |  |  |
| partner-option-fill.js input | static/js/cs/partner-option-fill.js:60, static/js/cs/partner-option-fill.js:75 |  |  |  |
| partner-option-fill.js DOMContentLoaded | static/js/cs/partner-option-fill.js:220 |  |  |  |
| partner-payments.js click | static/js/cs/partner-payments.js:66 |  |  |  |
| partner-payments.js change | static/js/cs/partner-payments.js:103 |  |  |  |
| partner-payments.js submit | static/js/cs/partner-payments.js:105 |  |  |  |
| partner-payments.js DOMContentLoaded | static/js/cs/partner-payments.js:122 |  |  |  |
| partner-payments.js foms:erp-shell-fragment-swapped | static/js/cs/partner-payments.js:123 |  |  |  |
| partner-statement-edit.js input | static/js/cs/partner-statement-edit.js:61, static/js/cs/partner-statement-edit.js:80, static/js/cs/partner-statement-edit.js:81 |  |  |  |
| partner-statement-edit.js click | static/js/cs/partner-statement-edit.js:115, static/js/cs/partner-statement-edit.js:203 |  |  |  |
| partner-statement-options.js click | static/js/cs/partner-statement-options.js:77, static/js/cs/partner-statement-options.js:78, static/js/cs/partner-statement-options.js:91, static/js/cs/partner-statement-options.js:107, static/js/cs/partner-statement-options.js:158, static/js/cs/partner-statement-options.js:184, static/js/cs/partner-statement-options.js:185 |  |  |  |
| partner-statement-options.js input | static/js/cs/partner-statement-options.js:88, static/js/cs/partner-statement-options.js:104 |  |  |  |
| partner-statement-width.js click | static/js/cs/partner-statement-width.js:45, static/js/cs/partner-statement-width.js:135, static/js/cs/partner-statement-width.js:199 |  |  |  |
| partner-statement-width.js compositionstart | static/js/cs/partner-statement-width.js:184 |  |  |  |
| partner-statement-width.js compositionend | static/js/cs/partner-statement-width.js:185 |  |  |  |
| partner-statement-width.js blur | static/js/cs/partner-statement-width.js:186 |  |  |  |
| partner-statement-width.js input | static/js/cs/partner-statement-width.js:187, static/js/cs/partner-statement-width.js:188 |  |  |  |
| partner-statement-width.js change | static/js/cs/partner-statement-width.js:189, static/js/cs/partner-statement-width.js:190 |  |  |  |
| partner-statements.js click | static/js/cs/partner-statements.js:109, static/js/cs/partner-statements.js:181 |  |  |  |
| partner-statements.js input | static/js/cs/partner-statements.js:180 |  |  |  |
| partner-statements.js DOMContentLoaded | static/js/cs/partner-statements.js:195 |  |  |  |
| partner-statements.js foms:erp-shell-fragment-swapped | static/js/cs/partner-statements.js:196 |  |  |  |
| partner-width-presets.js click | static/js/cs/partner-width-presets.js:82, static/js/cs/partner-width-presets.js:128, static/js/cs/partner-width-presets.js:138 |  |  |  |
| partner-width-presets.js input | static/js/cs/partner-width-presets.js:135 |  |  |  |
| partner-width-presets.js change | static/js/cs/partner-width-presets.js:136, static/js/cs/partner-width-presets.js:153 |  |  |  |
| partner-option-review.js click | static/js/drawing/partner-option-review.js:53, static/js/drawing/partner-option-review.js:54, static/js/drawing/partner-option-review.js:67, static/js/drawing/partner-option-review.js:82, static/js/drawing/partner-option-review.js:147 |  |  |  |
| partner-option-review.js input | static/js/drawing/partner-option-review.js:64, static/js/drawing/partner-option-review.js:79, static/js/drawing/partner-option-review.js:157 |  |  |  |
| partner-option-review.js DOMContentLoaded | static/js/drawing/partner-option-review.js:211 |  |  |  |
| partner-option-review.js show.bs.modal | static/js/drawing/partner-option-review.js:213 |  |  |  |
| partner-order-filter.js show.bs.dropdown | static/js/foms/partner-order-filter.js:23 |  |  |  |
| partner-order-filter.js click | static/js/foms/partner-order-filter.js:26 |  |  |  |
| partner-as-receive.js click | static/js/partner/partner-as-receive.js:255, static/js/partner/partner-as-receive.js:256, static/js/partner/partner-as-receive.js:270, static/js/partner/partner-as-receive.js:271, static/js/partner/partner-as-receive.js:278, static/js/partner/partner-as-receive.js:279, static/js/partner/partner-as-receive.js:282 |  |  |  |
| partner-as-receive.js change | static/js/partner/partner-as-receive.js:258, static/js/partner/partner-as-receive.js:268 |  |  |  |
| partner-as-receive.js paste | static/js/partner/partner-as-receive.js:260 |  |  |  |
| partner-as-receive.js keydown | static/js/partner/partner-as-receive.js:269 |  |  |  |
| partner-calendar.js click | static/js/partner/partner-calendar.js:85, static/js/partner/partner-calendar.js:91, static/js/partner/partner-calendar.js:97 |  |  |  |
| partner-calendar.js keydown | static/js/partner/partner-calendar.js:107 |  |  |  |
| partner-calendar.js DOMContentLoaded | static/js/partner/partner-calendar.js:115 |  |  |  |
| partner-channel-push.js click | static/js/partner/partner-channel-push.js:89, static/js/partner/partner-channel-push.js:103, static/js/partner/partner-channel-push.js:145 |  |  |  |
| partner-channel-push.js DOMContentLoaded | static/js/partner/partner-channel-push.js:161 |  |  |  |
| partner-item-options.js click | static/js/partner/partner-item-options.js:74, static/js/partner/partner-item-options.js:75, static/js/partner/partner-item-options.js:86, static/js/partner/partner-item-options.js:102, static/js/partner/partner-item-options.js:115, static/js/partner/partner-item-options.js:122, static/js/partner/partner-item-options.js:128, static/js/partner/partner-item-options.js:232, static/js/partner/partner-item-options.js:238 |  |  |  |
| partner-item-options.js input | static/js/partner/partner-item-options.js:83, static/js/partner/partner-item-options.js:99 |  |  |  |
| partner-item-options.js submit | static/js/partner/partner-item-options.js:229 |  |  |  |
| partner-item-options.js DOMContentLoaded | static/js/partner/partner-item-options.js:269 |  |  |  |
| partner-item-options.js pp:items-changed | static/js/partner/partner-item-options.js:272 |  |  |  |
| partner-items-rail.js click | static/js/partner/partner-items-rail.js:65, static/js/partner/partner-items-rail.js:99 |  |  |  |
| partner-items-rail.js pp:items-changed | static/js/partner/partner-items-rail.js:90 |  |  |  |
| partner-items-rail.js input | static/js/partner/partner-items-rail.js:95, static/js/partner/partner-items-rail.js:98 |  |  |  |
| partner-items-rail.js keydown | static/js/partner/partner-items-rail.js:104 |  |  |  |
| partner-items-rail.js change | static/js/partner/partner-items-rail.js:109 |  |  |  |
| partner-items-rail.js DOMContentLoaded | static/js/partner/partner-items-rail.js:113 |  |  |  |
| partner-items.js click | static/js/partner/partner-items.js:155, static/js/partner/partner-items.js:158 |  |  |  |
| partner-items.js paste | static/js/partner/partner-items.js:156 |  |  |  |
| partner-notice.js focusin | static/js/partner/partner-notice.js:80 |  |  |  |
| partner-notice.js keydown | static/js/partner/partner-notice.js:81 |  |  |  |
| partner-notice.js click | static/js/partner/partner-notice.js:104 |  |  |  |
| partner-notice.js DOMContentLoaded | static/js/partner/partner-notice.js:132 |  |  |  |
| partner-order-delete.js click | static/js/partner/partner-order-delete.js:16, static/js/partner/partner-order-delete.js:20, static/js/partner/partner-order-delete.js:26 |  |  |  |
| partner-order-entry.js click | static/js/partner/partner-order-entry.js:34, static/js/partner/partner-order-entry.js:124, static/js/partner/partner-order-entry.js:156, static/js/partner/partner-order-entry.js:212, static/js/partner/partner-order-entry.js:223, static/js/partner/partner-order-entry.js:226, static/js/partner/partner-order-entry.js:227 |  |  |  |
| partner-order-entry.js change | static/js/partner/partner-order-entry.js:80, static/js/partner/partner-order-entry.js:131 |  |  |  |
| partner-order-entry.js keydown | static/js/partner/partner-order-entry.js:228 |  |  |  |
| partner-order-entry.js DOMContentLoaded | static/js/partner/partner-order-entry.js:235 |  |  |  |
| partner-order.js click | static/js/partner/partner-order.js:38, static/js/partner/partner-order.js:72, static/js/partner/partner-order.js:108, static/js/partner/partner-order.js:162 |  |  |  |
| partner-order.js change | static/js/partner/partner-order.js:166 |  |  |  |
| partner-order.js DOMContentLoaded | static/js/partner/partner-order.js:172 |  |  |  |
| partner-photo-stage.js click | static/js/partner/partner-photo-stage.js:180, static/js/partner/partner-photo-stage.js:193 |  |  |  |
| partner-photo-stage.js change | static/js/partner/partner-photo-stage.js:201 |  |  |  |
| partner-photo-stage.js paste | static/js/partner/partner-photo-stage.js:211 |  |  |  |
| partner-photo-stage.js focusin | static/js/partner/partner-photo-stage.js:233 |  |  |  |
| partner-photo-stage.js DOMContentLoaded | static/js/partner/partner-photo-stage.js:251 |  |  |  |
| partner-portal.js submit | static/js/partner/partner-portal.js:93, static/js/partner/partner-portal.js:152, static/js/partner/partner-portal.js:201, static/js/partner/partner-portal.js:236 |  |  |  |
| partner-portal.js click | static/js/partner/partner-portal.js:171, static/js/partner/partner-portal.js:266 |  |  |  |
| partner-portal.js change | static/js/partner/partner-portal.js:262 |  |  |  |
| partner-portal.js DOMContentLoaded | static/js/partner/partner-portal.js:287 |  |  |  |
| partner-product-picker.js click | static/js/partner/partner-product-picker.js:51, static/js/partner/partner-product-picker.js:81, static/js/partner/partner-product-picker.js:129, static/js/partner/partner-product-picker.js:137, static/js/partner/partner-product-picker.js:142 |  |  |  |
| partner-product-picker.js input | static/js/partner/partner-product-picker.js:79, static/js/partner/partner-product-picker.js:147 |  |  |  |
| partner-product-picker.js keydown | static/js/partner/partner-product-picker.js:80, static/js/partner/partner-product-picker.js:173 |  |  |  |
| partner-push.js click | static/js/partner/partner-push.js:157 |  |  |  |
| partner-push.js DOMContentLoaded | static/js/partner/partner-push.js:171 |  |  |  |
| partner-receive-pick.js click | static/js/partner/partner-receive-pick.js:55 |  |  |  |
| partner-shell.js click | static/js/partner/partner-shell.js:25, static/js/partner/partner-shell.js:55 |  |  |  |
| partner-shell.js keydown | static/js/partner/partner-shell.js:36 |  |  |  |
| partner-shell.js change | static/js/partner/partner-shell.js:62 |  |  |  |
| partner-statement-form.js click | static/js/partner/partner-statement-form.js:6 |  |  |  |
| partner-statement.js click | static/js/partner/partner-statement.js:49, static/js/partner/partner-statement.js:87, static/js/partner/partner-statement.js:94 |  |  |  |
| partner-statement.js submit | static/js/partner/partner-statement.js:59 |  |  |  |
| partner-statement.js keydown | static/js/partner/partner-statement.js:88 |  |  |  |
| partner-request-board.js input | static/js/shipment/partner-request-board.js:130 |  |  |  |
| partner-request-board.js change | static/js/shipment/partner-request-board.js:130 |  |  |  |
| partner-request-board.js click | static/js/shipment/partner-request-board.js:131, static/js/shipment/partner-request-board.js:135, static/js/shipment/partner-request-board.js:136, static/js/shipment/partner-request-board.js:214 |  |  |  |
| partner-request-board.js pagehide | static/js/shipment/partner-request-board.js:189 |  |  |  |
| partner-request-board.js keydown | static/js/shipment/partner-request-board.js:244 |  |  |  |
| partner-request-board.js dragstart | static/js/shipment/partner-request-board.js:249 |  |  |  |
| partner-request-board.js dragover | static/js/shipment/partner-request-board.js:256 |  |  |  |
| partner-request-board.js dragleave | static/js/shipment/partner-request-board.js:260 |  |  |  |
| partner-request-board.js drop | static/js/shipment/partner-request-board.js:264 |  |  |  |
| partner-request-board.js dragend | static/js/shipment/partner-request-board.js:273 |  |  |  |
| partner-request-board.js foms:erp-shell-fragment-swapped | static/js/shipment/partner-request-board.js:275 |  |  |  |
| partner-request-board.js DOMContentLoaded | static/js/shipment/partner-request-board.js:276 |  |  |  |

## JS 부르는 주소 (21)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| partner-option-fill.js /orders/ | static/js/cs/partner-option-fill.js:198 |  |  |  |
| partner-statements.js /orders/ | static/js/cs/partner-statements.js:111, static/js/cs/partner-statements.js:156 |  |  |  |
| partner-statements.js /pending | static/js/cs/partner-statements.js:166 |  |  |  |
| partner-order-filter.js /erp/dashboard | static/js/foms/partner-order-filter.js:7, static/js/foms/partner-order-filter.js:14 |  |  |  |
| partner-order-filter.js /erp/dashboard/ | static/js/foms/partner-order-filter.js:7 |  |  |  |
| partner-order-filter.js /erp/measurement | static/js/foms/partner-order-filter.js:7 |  |  |  |
| partner-order-filter.js /erp/drawing-workbench | static/js/foms/partner-order-filter.js:7 |  |  |  |
| partner-order-filter.js /erp/production/home | static/js/foms/partner-order-filter.js:8 |  |  |  |
| partner-order-filter.js /erp/shipment | static/js/foms/partner-order-filter.js:8 |  |  |  |
| partner-order-filter.js /erp/as | static/js/foms/partner-order-filter.js:8 |  |  |  |
| partner-order-filter.js /erp/construction/dashboard | static/js/foms/partner-order-filter.js:8 |  |  |  |
| partner-order-filter.js /erp/completion | static/js/foms/partner-order-filter.js:9 |  |  |  |
| partner-order-filter.js /erp/settlement | static/js/foms/partner-order-filter.js:9 |  |  |  |
| partner-order-filter.js /erp/history/ | static/js/foms/partner-order-filter.js:9 |  |  |  |
| partner-as-receive.js /push | static/js/partner/partner-as-receive.js:176 |  |  |  |
| partner-as-receive.js /edit | static/js/partner/partner-as-receive.js:215 |  |  |  |
| partner-order-delete.js /partner | static/js/partner/partner-order-delete.js:44 |  |  |  |
| partner-portal.js /orders/0/ | static/js/partner/partner-portal.js:138 |  |  |  |
| partner-portal.js /orders/ | static/js/partner/partner-portal.js:138 |  |  |  |
| partner-push.js /erp/api/notifications/push | static/js/partner/partner-push.js:23 |  |  |  |
| partner-request-board.js /api/erp/shipment/partner-requests/ | static/js/shipment/partner-request-board.js:166, static/js/shipment/partner-request-board.js:197 |  |  |  |

## JS 붙이는 표지 (16)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| partner-payments.js data-pay-ready | static/js/cs/partner-payments.js:40 |  |  |  |
| partner-statement-width.js data-pse-wref | static/js/cs/partner-statement-width.js:148 |  |  |  |
| partner-statement-width.js data-pse-w | static/js/cs/partner-statement-width.js:158, static/js/cs/partner-statement-width.js:162 |  |  |  |
| partner-statement-width.js data-pse-wbusy | static/js/cs/partner-statement-width.js:165 |  |  |  |
| partner-statements.js data-ps-q | static/js/cs/partner-statements.js:54 |  |  |  |
| partner-statements.js data-ps-order | static/js/cs/partner-statements.js:55 |  |  |  |
| partner-statements.js data-ps-focused | static/js/cs/partner-statements.js:74 |  |  |  |
| partner-statements.js data-ps-ready | static/js/cs/partner-statements.js:179 |  |  |  |
| partner-width-presets.js data-pwp-product | static/js/cs/partner-width-presets.js:52 |  |  |  |
| partner-order-filter.js data-bs-dismiss | static/js/foms/partner-order-filter.js:49 |  |  |  |
| partner-channel-push.js data-pp-pushed | static/js/partner/partner-channel-push.js:81 |  |  |  |
| partner-notice.js data-pp-notice-id | static/js/partner/partner-notice.js:94 |  |  |  |
| partner-notice.js data-pp-notice-source | static/js/partner/partner-notice.js:95 |  |  |  |
| partner-photo-stage.js data-pp-photo-link | static/js/partner/partner-photo-stage.js:104 |  |  |  |
| partner-product-picker.js data-level | static/js/partner/partner-product-picker.js:110 |  |  |  |
| partner-product-picker.js data-col | static/js/partner/partner-product-picker.js:151 |  |  |  |

## JS 누르는 자리 (62)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| partner-order-filter.js [data-foms-partner-choice] | static/js/foms/partner-order-filter.js:27 |  |  |  |
| partner-order-filter.js [data-foms-partner-open] | static/js/foms/partner-order-filter.js:28 |  |  |  |
| partner-as-receive.js [data-pp-asm-pick-list] | static/js/partner/partner-as-receive.js:268 |  |  |  |
| partner-as-receive.js [data-pp-asm-close] | static/js/partner/partner-as-receive.js:270 |  |  |  |
| partner-as-receive.js [data-pp-as-open] | static/js/partner/partner-as-receive.js:283 |  |  |  |
| partner-as-receive.js [data-pp-as-push] | static/js/partner/partner-as-receive.js:285 |  |  |  |
| partner-calendar.js [data-pp-day-open] | static/js/partner/partner-calendar.js:86 |  |  |  |
| partner-calendar.js [data-pp-day-tile] | static/js/partner/partner-calendar.js:92 |  |  |  |
| partner-calendar.js [data-pp-sheet-close] | static/js/partner/partner-calendar.js:98 |  |  |  |
| partner-calendar.js [data-pp-day-step] | static/js/partner/partner-calendar.js:102 |  |  |  |
| partner-item-options.js .pp-item | static/js/partner/partner-item-options.js:46, static/js/partner/partner-item-options.js:59 |  |  |  |
| partner-item-options.js [data-pp-items-url] | static/js/partner/partner-item-options.js:233 |  |  |  |
| partner-item-options.js [data-pp-approve-url] | static/js/partner/partner-item-options.js:239 |  |  |  |
| partner-items-rail.js [data-k="product_name"], [data-s] | static/js/partner/partner-items-rail.js:96 |  |  |  |
| partner-items-rail.js [data-pp-rail-prev] | static/js/partner/partner-items-rail.js:100 |  |  |  |
| partner-items-rail.js [data-pp-rail-next] | static/js/partner/partner-items-rail.js:101 |  |  |  |
| partner-items-rail.js [data-pp-rail-summary] | static/js/partner/partner-items-rail.js:102 |  |  |  |
| partner-items.js [data-s="spec_width"] | static/js/partner/partner-items.js:54 |  |  |  |
| partner-items.js .pp-spec | static/js/partner/partner-items.js:60, static/js/partner/partner-items.js:94 |  |  |  |
| partner-items.js .pp-item | static/js/partner/partner-items.js:89 |  |  |  |
| partner-items.js [data-pp-add-spec] | static/js/partner/partner-items.js:90 |  |  |  |
| partner-items.js [data-pp-remove-spec] | static/js/partner/partner-items.js:92 |  |  |  |
| partner-items.js [data-pp-remove-item] | static/js/partner/partner-items.js:96 |  |  |  |
| partner-order-entry.js [data-pp-product-pick] | static/js/partner/partner-order-entry.js:35 |  |  |  |
| partner-order-entry.js .erp-calc-field | static/js/partner/partner-order-entry.js:38 |  |  |  |
| partner-order-entry.js [data-pp-sheet-open=" | static/js/partner/partner-order-entry.js:213 |  |  |  |
| partner-order.js [data-pp-tab], [data-pp-goto-tab] | static/js/partner/partner-order.js:39 |  |  |  |
| partner-order.js [data-pp-att-unlink] | static/js/partner/partner-order.js:163 |  |  |  |
| partner-order.js [data-pp-att-link] | static/js/partner/partner-order.js:167 |  |  |  |
| partner-photo-stage.js [data-pp-photo-zone] | static/js/partner/partner-photo-stage.js:163, static/js/partner/partner-photo-stage.js:181, static/js/partner/partner-photo-stage.js:202, static/js/partner/partner-photo-stage.js:224 |  |  |  |
| partner-photo-stage.js .pp-item | static/js/partner/partner-photo-stage.js:165, static/js/partner/partner-photo-stage.js:194 |  |  |  |
| partner-photo-stage.js [ | static/js/partner/partner-photo-stage.js:183 |  |  |  |
| partner-photo-stage.js [data-pp-remove-item] | static/js/partner/partner-photo-stage.js:194 |  |  |  |
| partner-photo-stage.js [data-pp-photo-input], [data-pp-photo-album], [data-pp-photo-camera] | static/js/partner/partner-photo-stage.js:204 |  |  |  |
| partner-photo-stage.js [data-pp-photo-link] | static/js/partner/partner-photo-stage.js:207, static/js/partner/partner-photo-stage.js:234 |  |  |  |
| partner-portal.js select, input[type="checkbox"], input[type="date"] | static/js/partner/partner-portal.js:263 |  |  |  |
| partner-portal.js [data-pp-row-href] | static/js/partner/partner-portal.js:267 |  |  |  |
| partner-portal.js a, button | static/js/partner/partner-portal.js:268 |  |  |  |
| partner-push.js [data-pp-push-toggle] | static/js/partner/partner-push.js:158, static/js/partner/partner-push.js:160 |  |  |  |
| partner-push.js [data-pp-push-enable] | static/js/partner/partner-push.js:162 |  |  |  |
| partner-push.js [data-pp-push-disable] | static/js/partner/partner-push.js:163 |  |  |  |
| partner-push.js [data-pp-push-test] | static/js/partner/partner-push.js:164 |  |  |  |
| partner-receive-pick.js [data-pp-receive-url] | static/js/partner/partner-receive-pick.js:56 |  |  |  |
| partner-shell.js [data-pp-sheet-open] | static/js/partner/partner-shell.js:26 |  |  |  |
| partner-shell.js [data-pp-sheet-close] | static/js/partner/partner-shell.js:32 |  |  |  |
| partner-shell.js [data-pp-sheet] | static/js/partner/partner-shell.js:33 |  |  |  |
| partner-shell.js [data-pp-msheet-open] | static/js/partner/partner-shell.js:56 |  |  |  |
| partner-shell.js [data-pp-msheet-close] | static/js/partner/partner-shell.js:58 |  |  |  |
| partner-shell.js [data-pp-msheet] | static/js/partner/partner-shell.js:59 |  |  |  |
| partner-shell.js [data-pp-msheet-picks] | static/js/partner/partner-shell.js:63 |  |  |  |
| partner-statement-form.js [data-psf-print] | static/js/partner/partner-statement-form.js:7 |  |  |  |
| partner-statement.js [data-pp-copy] | static/js/partner/partner-statement.js:95 |  |  |  |
| partner-request-board.js button | static/js/shipment/partner-request-board.js:132 |  |  |  |
| partner-request-board.js [data-prb-undo] | static/js/shipment/partner-request-board.js:216 |  |  |  |
| partner-request-board.js [data-prb-revert] | static/js/shipment/partner-request-board.js:217 |  |  |  |
| partner-request-board.js [data-prb-fold] | static/js/shipment/partner-request-board.js:218, static/js/shipment/partner-request-board.js:246 |  |  |  |
| partner-request-board.js [data-prb-log-toggle] | static/js/shipment/partner-request-board.js:219 |  |  |  |
| partner-request-board.js [data-prb-log] | static/js/shipment/partner-request-board.js:220 |  |  |  |
| partner-request-board.js [data-prb-more] | static/js/shipment/partner-request-board.js:225 |  |  |  |
| partner-request-board.js [data-prb-chip] | static/js/shipment/partner-request-board.js:230, static/js/shipment/partner-request-board.js:250 |  |  |  |
| partner-request-board.js [data-prb-cell] | static/js/shipment/partner-request-board.js:237, static/js/shipment/partner-request-board.js:257, static/js/shipment/partner-request-board.js:261, static/js/shipment/partner-request-board.js:265 |  |  |  |
| partner-request-board.js #prb-pop | static/js/shipment/partner-request-board.js:242 |  |  |  |

## JS 내보내는 신호 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| partner-items.js pp:items-changed | static/js/partner/partner-items.js:47 |  |  |  |

## 화면이 넘기는 주소 (32)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| partner_price_list.html data-api-url | templates/admin/partner_price_list.html | {{ api_base }} |  |  |
| partner_statement_profile.html data-api-url | templates/admin/partner_statement_profile.html | {{ api_url }} |  |  |
| partner_statements_body.html data-api | templates/cs/partials/partner_statements_body.html | /api/partner-payments |  |  |
| partner_option_fill.html data-api | templates/cs/partner_option_fill.html | /api/partner-statements |  |  |
| partner_statement_edit.html data-api | templates/cs/partner_statement_edit.html | /api/partner-statements |  |  |
| partner_statement_edit.html data-presets-url | templates/cs/partner_statement_edit.html | {{ url_for('erp_partner_statements_page.erp_partner_width_presets') }} |  |  |
| partner_width_presets.html data-api | templates/cs/partner_width_presets.html | /api/partner-statements/width-presets |  |  |
| home.html data-pp-row-href | templates/partner/home.html | {{ url_for('partner_portal.order_detail', order_id=o.id) }}{% if o.as_action %}#completion{% endif %} |  |  |
| home.html data-pp-json-url | templates/partner/home.html | {{ url_for('partner_api.update_my_phone') }} |  |  |
| new_order.html data-create-url | templates/partner/new_order.html | {{ url_for('partner_api.create_order') }} |  |  |
| new_order.html data-list-url | templates/partner/new_order.html | {{ url_for('partner_portal.home') }} |  |  |
| new_order.html data-upload-url | templates/partner/new_order.html | {{ url_for('partner_api.upload_file', order_id=0) }} |  |  |
| new_order.html data-channel-push-url | templates/partner/new_order.html | {{ url_for('partner_channel_push.send_channel_push', order_id=0) }} |  |  |
| address_modal.html data-pp-address-url | templates/partner/partials/address_modal.html | {{ url_for('address.search') }} |  |  |
| notice_modal.html data-pp-notice-url | templates/partner/partials/notice_modal.html | {{ url_for('partner_notice.ack_notice', notice_id=0) }} |  |  |
| notice_modal.html data-pp-notice-new-url | templates/partner/partials/notice_modal.html | {{ url_for('notices_api.ack_notice', notice_id=0) }} |  |  |
| order_actions.html data-pp-items-url | templates/partner/partials/order_actions.html | {{ url_for('partner_api.update_items', order_id=view.id) }} |  |  |
| order_actions.html data-pp-upload-url | templates/partner/partials/order_actions.html | {{ url_for('partner_api.upload_file', order_id=view.id) }} |  |  |
| order_actions.html data-pp-list-url | templates/partner/partials/order_actions.html | {{ url_for('partner_portal.home') }} |  |  |
| order_actions.html data-pp-receive-url | templates/partner/partials/order_actions.html | {{ url_for('partner_api.confirm_drawing_receipt', order_id=view.id) }} |  |  |
| order_actions.html data-pp-approve-url | templates/partner/partials/order_actions.html | {{ url_for('partner_api.approve_drawing', order_id=view.id) }} |  |  |
| order_delete.html data-url | templates/partner/partials/order_delete.html | {{ url_for('partner_order_delete.delete_order', order_id=view.id) }} |  |  |
| order_drawing.html data-pp-post-url | templates/partner/partials/order_drawing.html | {{ url_for('partner_api.request_revision', order_id=view.id) }} |  |  |
| order_files.html data-upload-url | templates/partner/partials/order_files.html | {{ url_for('partner_api.upload_file', order_id=view.id) }} |  |  |
| order_files.html data-url | templates/partner/partials/order_files.html | {{ url_for('partner_api.link_attachment', order_id=view.id, attachment_id=0) }} |  |  |
| order_info.html data-pp-json-url | templates/partner/partials/order_info.html | {{ url_for('partner_api.change_manager', order_id=view.id) }} |  |  |
| order_info.html data-pp-info-url | templates/partner/partials/order_info.html | {{ url_for('partner_api.update_info', order_id=view.id) }} |  |  |
| order_push.html data-pp-push-url | templates/partner/partials/order_push.html | {{ url_for('partner_channel_push.send_channel_push', order_id=view.id) }} |  |  |
| order_push.html data-pp-request-url | templates/partner/partials/order_push.html | {{ url_for('partner_channel_push.request_drawing', order_id=view.id) }} |  |  |
| turn_board.html data-pp-approve-url | templates/partner/partials/turn_board.html | {{ url_for('partner_api.approve_drawing', order_id=c.id) }} |  |  |
| statement_view.html data-ack-url | templates/partner/statement_view.html | {{ url_for('partner_statements_api.ack', statement_id=stmt.id) }} |  |  |
| statement_view.html data-ask-url | templates/partner/statement_view.html | {{ url_for('partner_statements_api.ask', statement_id=stmt.id) }} |  |  |

## DB 칸 (182)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/channel_push.py, foms/api/partner_option_fill_staff.py, foms/api/partner_options_staff.py, foms/api/partner_statements_staff.py, foms/services/common/partner_order_filter.py, foms/services/partners/as_history.py, foms/services/partners/calendar_day_orders.py, foms/services/partners/completion.py, foms/services/partners/drawing_list_thumbs.py, foms/services/partners/history.py, foms/services/partners/list_view.py, foms/services/partners/manager.py, foms/services/partners/notify.py, foms/services/partners/notify_listeners.py, foms/services/partners/option_fill.py, foms/services/partners/order_list.py, foms/services/partners/orders.py, foms/services/partners/orgs.py, foms/services/partners/request_board.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_reminder.py, foms/services/partners/statement_view.py, foms/services/partners/turn_board.py, foms/services/partners/view.py, foms/web/cs/partner_statements.py, foms/web/partner/__init__.py, foms/web/partner/statements.py |  |  |  |
| orders.options | foms/api/partner/__init__.py, foms/services/partners/orders.py, foms/services/partners/shipment_board.py |  |  |  |
| orders.status | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/channel_push.py, foms/api/partner_statements_staff.py, foms/services/partners/manager.py, foms/services/partners/option_fill.py, foms/services/partners/orders.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_reminder.py, foms/services/partners/statement_view.py |  |  |  |
| orders.partner_org_id | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner_option_fill_staff.py, foms/api/partner_options_staff.py, foms/api/partner_statements_staff.py, foms/services/common/partner_order_filter.py, foms/services/partners/construction_calendar.py, foms/services/partners/history.py, foms/services/partners/manager.py, foms/services/partners/notify.py, foms/services/partners/notify_listeners.py, foms/services/partners/option_fill.py, foms/services/partners/order_list.py, foms/services/partners/orders.py, foms/services/partners/orgs.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_reminder.py, foms/services/partners/statement_view.py, foms/services/partners/turn_board.py, foms/web/cs/partner_statements.py, foms/web/partner/__init__.py, foms/web/partner/statements.py |  |  |  |
| orders.structured_data | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/uploads.py, foms/api/partner_statements_staff.py, foms/services/partners/as_history.py, foms/services/partners/calendar_day_orders.py, foms/services/partners/completion.py, foms/services/partners/drawing_list_thumbs.py, foms/services/partners/history.py, foms/services/partners/list_view.py, foms/services/partners/manager.py, foms/services/partners/notify.py, foms/services/partners/option_fill.py, foms/services/partners/order_list.py, foms/services/partners/orders.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py, foms/services/partners/turn_board.py, foms/services/partners/view.py, foms/web/partner/__init__.py |  |  |  |
| orders.erp_stage_code | foms/api/partner/__init__.py, foms/services/partners/calendar_day_orders.py, foms/services/partners/manager.py, foms/services/partners/notify.py, foms/services/partners/option_fill.py, foms/services/partners/order_list.py, foms/services/partners/schedule_request.py, foms/services/partners/turn_board.py, foms/services/partners/view.py |  |  |  |
| order_attachments.id | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/services/partners/as_history.py, foms/services/partners/completion.py, foms/services/partners/items_edit.py, foms/web/partner/__init__.py |  |  |  |
| order_attachments.order_id | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/services/partners/as_history.py, foms/services/partners/completion.py, foms/services/partners/items_edit.py, foms/web/partner/__init__.py |  |  |  |
| order_attachments.filename | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/services/partners/as_history.py, foms/services/partners/completion.py, foms/web/partner/__init__.py |  |  |  |
| order_attachments.file_type | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/services/partners/as_history.py, foms/services/partners/completion.py, foms/web/partner/__init__.py |  |  |  |
| order_attachments.category | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/services/partners/as_history.py, foms/services/partners/completion.py, foms/web/partner/__init__.py |  |  |  |
| order_attachments.item_index | foms/api/partner/__init__.py, foms/services/partners/items_edit.py, foms/web/partner/__init__.py |  |  |  |
| order_attachments.item_id | foms/api/partner/__init__.py, foms/services/partners/items_edit.py |  |  |  |
| order_attachments.file_size | foms/api/partner/__init__.py, foms/api/partner/as_intake.py |  |  |  |
| order_attachments.storage_key | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/services/partners/as_history.py, foms/services/partners/completion.py, foms/web/partner/__init__.py |  |  |  |
| order_attachments.thumbnail_key | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/services/partners/as_history.py, foms/services/partners/completion.py, foms/web/partner/__init__.py |  |  |  |
| order_attachments.user_id | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/services/partners/items_edit.py |  |  |  |
| partner_orgs.id | foms/api/partner/__init__.py, foms/api/partner_payments_staff.py, foms/api/partner_price_list.py, foms/api/partner_statements_staff.py, foms/services/auth/partner_scope.py, foms/services/common/partner_order_filter.py, foms/services/partners/logo.py, foms/services/partners/manager.py, foms/services/partners/notices.py, foms/services/partners/option_fill.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/orgs.py, foms/services/partners/payments.py, foms/services/partners/price_list.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py, foms/web/admin/partners.py, foms/web/cs/partner_statements.py, foms/web/partner/__init__.py, foms/web/partner/statements.py |  |  |  |
| partner_orgs.contact_phone | foms/api/partner/__init__.py, foms/services/partners/manager.py, foms/services/partners/orgs.py, foms/web/admin/partners.py |  |  |  |
| security_logs.id | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/statements.py, foms/api/partner_option_fill_staff.py, foms/api/partner_payments_staff.py, foms/api/partner_price_list.py, foms/api/partner_statements_staff.py, foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/manager.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py |  |  |  |
| security_logs.user_id | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/statements.py, foms/api/partner_option_fill_staff.py, foms/api/partner_payments_staff.py, foms/api/partner_price_list.py, foms/api/partner_statements_staff.py, foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/manager.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py |  |  |  |
| security_logs.message | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/statements.py, foms/api/partner_option_fill_staff.py, foms/api/partner_payments_staff.py, foms/api/partner_price_list.py, foms/api/partner_statements_staff.py, foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/manager.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py |  |  |  |
| security_logs.action | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/statements.py, foms/api/partner_option_fill_staff.py, foms/api/partner_payments_staff.py, foms/api/partner_price_list.py, foms/api/partner_statements_staff.py, foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/manager.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py |  |  |  |
| security_logs.target_type | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/statements.py, foms/api/partner_option_fill_staff.py, foms/api/partner_payments_staff.py, foms/api/partner_price_list.py, foms/api/partner_statements_staff.py, foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/manager.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py |  |  |  |
| security_logs.target_id | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/statements.py, foms/api/partner_option_fill_staff.py, foms/api/partner_payments_staff.py, foms/api/partner_price_list.py, foms/api/partner_statements_staff.py, foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/manager.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py |  |  |  |
| security_logs.detail | foms/api/partner/__init__.py, foms/api/partner/as_intake.py, foms/api/partner/statements.py, foms/api/partner_option_fill_staff.py, foms/api/partner_payments_staff.py, foms/api/partner_price_list.py, foms/api/partner_statements_staff.py, foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/manager.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py |  |  |  |
| notifications.id | foms/api/partner/as_intake.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_reminder.py |  |  |  |
| notifications.order_id | foms/api/partner/as_intake.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/notify.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_reminder.py |  |  |  |
| notifications.notification_type | foms/api/partner/as_intake.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_reminder.py |  |  |  |
| notifications.target_type | foms/api/partner/as_intake.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py |  |  |  |
| notifications.target_team | foms/api/partner/as_intake.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_reminder.py |  |  |  |
| notifications.target_manager_name | foms/api/partner/as_intake.py |  |  |  |
| notifications.title | foms/api/partner/as_intake.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_reminder.py |  |  |  |
| notifications.message | foms/api/partner/as_intake.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_reminder.py |  |  |  |
| notifications.created_by_user_id | foms/api/partner/as_intake.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/notices.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py, foms/services/partners/schedule_request.py |  |  |  |
| notifications.created_by_name | foms/api/partner/as_intake.py, foms/services/partners/info_edit.py, foms/services/partners/items_edit.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/revision.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_reminder.py |  |  |  |
| order_attachments.as_log_id | foms/api/partner/as_intake.py, foms/services/partners/as_history.py, foms/services/partners/completion.py |  |  |  |
| order_attachments.sort_order | foms/api/partner/as_intake.py, foms/services/partners/as_history.py |  |  |  |
| partner_orgs.name | foms/api/partner_payments_staff.py, foms/api/partner_price_list.py, foms/api/partner_statements_staff.py, foms/services/common/partner_order_filter.py, foms/services/partners/manager.py, foms/services/partners/notices.py, foms/services/partners/option_fill.py, foms/services/partners/order_delete.py, foms/services/partners/orders.py, foms/services/partners/orgs.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_view.py, foms/web/admin/partners.py, foms/web/cs/partner_statements.py, foms/web/partner/__init__.py |  |  |  |
| partner_orgs.is_active | foms/api/partner_payments_staff.py, foms/services/auth/partner_scope.py, foms/services/partners/manager.py, foms/services/partners/notices.py, foms/services/partners/orgs.py, foms/web/admin/partners.py |  |  |  |
| partner_statements.id | foms/api/partner_payments_staff.py, foms/api/partner_statements_staff.py, foms/services/partners/option_correct.py, foms/services/partners/order_delete.py, foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_reminder.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py, foms/web/cs/partner_statements.py |  |  |  |
| partner_statements.partner_org_id | foms/api/partner_payments_staff.py, foms/api/partner_statements_staff.py, foms/services/partners/option_correct.py, foms/services/partners/order_delete.py, foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_reminder.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py, foms/web/cs/partner_statements.py |  |  |  |
| partner_statements.doc_no | foms/api/partner_payments_staff.py, foms/api/partner_statements_staff.py, foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.statement_date | foms/api/partner_payments_staff.py, foms/api/partner_statements_staff.py, foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.status | foms/api/partner_payments_staff.py, foms/api/partner_statements_staff.py, foms/services/partners/option_correct.py, foms/services/partners/order_delete.py, foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_reminder.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.total | foms/api/partner_payments_staff.py, foms/api/partner_statements_staff.py, foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_orgs.biz_reg_no | foms/api/partner_price_list.py, foms/services/partners/orgs.py, foms/web/admin/partners.py |  |  |  |
| partner_price_lists.id | foms/api/partner_price_list.py, foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/price_list.py, foms/services/partners/statement_reminder.py, foms/services/partners/statements.py |  |  |  |
| partner_price_lists.partner_org_id | foms/api/partner_price_list.py, foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/price_list.py, foms/services/partners/statement_reminder.py, foms/services/partners/statements.py |  |  |  |
| partner_price_lists.version | foms/api/partner_price_list.py, foms/services/partners/option_correct.py, foms/services/partners/price_list.py, foms/services/partners/statement_reminder.py, foms/services/partners/statements.py |  |  |  |
| partner_price_lists.label | foms/api/partner_price_list.py, foms/services/partners/price_list.py |  |  |  |
| partner_price_lists.effective_from | foms/api/partner_price_list.py, foms/services/partners/price_list.py, foms/services/partners/statements.py |  |  |  |
| partner_price_lists.status | foms/api/partner_price_list.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/price_list.py, foms/services/partners/statement_reminder.py, foms/services/partners/statements.py |  |  |  |
| partner_price_lists.sheet | foms/api/partner_price_list.py, foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/price_list.py, foms/services/partners/statements.py |  |  |  |
| partner_price_lists.rules | foms/api/partner_price_list.py, foms/services/partners/price_list.py, foms/services/partners/statements.py |  |  |  |
| partner_price_lists.created_by | foms/api/partner_price_list.py, foms/services/partners/price_list.py, foms/services/partners/statements.py |  |  |  |
| users.id | foms/api/partner_price_list.py, foms/services/partners/history.py, foms/services/partners/manager.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/orders.py, foms/services/partners/orgs.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py |  |  |  |
| users.username | foms/api/partner_price_list.py, foms/services/partners/orgs.py, foms/services/partners/statement_partner.py |  |  |  |
| users.name | foms/api/partner_price_list.py, foms/services/partners/history.py, foms/services/partners/manager.py, foms/services/partners/notices.py, foms/services/partners/orders.py, foms/services/partners/orgs.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py |  |  |  |
| users.partner_org_id | foms/api/partner_price_list.py, foms/services/partners/history.py, foms/services/partners/manager.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/orders.py, foms/services/partners/orgs.py, foms/services/partners/schedule_request.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py |  |  |  |
| partner_statements.order_id | foms/api/partner_statements_staff.py, foms/services/partners/option_correct.py, foms/services/partners/order_delete.py, foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_reminder.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py, foms/web/cs/partner_statements.py |  |  |  |
| partner_statements.revision_of | foms/api/partner_statements_staff.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.reason | foms/api/partner_statements_staff.py, foms/services/partners/order_delete.py, foms/services/partners/statement_edits.py, foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| orders.customer_name | foms/services/partners/calendar_day_orders.py, foms/services/partners/notify.py, foms/services/partners/order_list.py, foms/services/partners/orders.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py, foms/services/partners/view.py |  |  |  |
| orders.address | foms/services/partners/calendar_day_orders.py, foms/services/partners/order_list.py, foms/services/partners/orders.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py, foms/services/partners/view.py |  |  |  |
| orders.product | foms/services/partners/calendar_day_orders.py, foms/services/partners/order_list.py, foms/services/partners/orders.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py |  |  |  |
| orders.as_axis_status | foms/services/partners/calendar_day_orders.py, foms/services/partners/order_list.py, foms/services/partners/view.py |  |  |  |
| order_schedule_dates.id | foms/services/partners/calendar_day_orders.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py |  |  |  |
| order_schedule_dates.order_id | foms/services/partners/calendar_day_orders.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py |  |  |  |
| order_schedule_dates.kind | foms/services/partners/calendar_day_orders.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py |  |  |  |
| order_schedule_dates.date | foms/services/partners/calendar_day_orders.py, foms/services/partners/schedule_request.py, foms/services/partners/shipment_board.py |  |  |  |
| orders.created_at | foms/services/partners/completion.py, foms/services/partners/history.py, foms/services/partners/notify.py, foms/services/partners/schedule_request.py |  |  |  |
| order_attachments.created_at | foms/services/partners/completion.py |  |  |  |
| orders.is_erp_order | foms/services/partners/construction_calendar.py, foms/services/partners/orders.py |  |  |  |
| order_events.id | foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/history.py |  |  |  |
| order_events.order_id | foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/history.py |  |  |  |
| order_events.event_type | foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/history.py |  |  |  |
| order_events.payload | foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py, foms/services/partners/history.py |  |  |  |
| order_events.created_by_user_id | foms/services/partners/drawing_confirm.py, foms/services/partners/drawing_request.py |  |  |  |
| order_events.created_at | foms/services/partners/history.py |  |  |  |
| users.created_at | foms/services/partners/history.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/schedule_request.py |  |  |  |
| order_item_options.id | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| order_item_options.order_id | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| order_item_options.item_uid | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/statements.py |  |  |  |
| order_item_options.stage | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| order_item_options.state | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py |  |  |  |
| order_item_options.base_key | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/statements.py |  |  |  |
| order_item_options.lines | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/statements.py |  |  |  |
| order_item_options.customs | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/statements.py |  |  |  |
| order_item_options.changes | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/statements.py |  |  |  |
| order_item_options.price_list_id | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py, foms/services/partners/statements.py |  |  |  |
| order_item_options.updated_by | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py |  |  |  |
| order_item_options.updated_at | foms/services/partners/item_options.py, foms/services/partners/option_correct.py, foms/services/partners/option_fill.py |  |  |  |
| order_attachments.deleted_at | foms/services/partners/items_edit.py |  |  |  |
| partner_orgs.logo_storage_key | foms/services/partners/logo.py |  |  |  |
| orders.deleted_at | foms/services/partners/manager.py |  |  |  |
| order_assignments.id | foms/services/partners/manager.py, foms/services/partners/order_list.py |  |  |  |
| order_assignments.order_id | foms/services/partners/manager.py, foms/services/partners/order_list.py |  |  |  |
| order_assignments.domain | foms/services/partners/manager.py, foms/services/partners/order_list.py |  |  |  |
| order_assignments.user_id | foms/services/partners/manager.py, foms/services/partners/order_list.py |  |  |  |
| order_assignments.active | foms/services/partners/manager.py, foms/services/partners/order_list.py |  |  |  |
| users.is_active | foms/services/partners/manager.py, foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/orgs.py |  |  |  |
| users.contact_phone | foms/services/partners/manager.py, foms/services/partners/orgs.py |  |  |  |
| notifications.target_user_id | foms/services/partners/notices.py, foms/services/partners/notify.py |  |  |  |
| notifications.is_urgent | foms/services/partners/notices.py |  |  |  |
| notifications.is_read | foms/services/partners/notices.py |  |  |  |
| notifications.read_at | foms/services/partners/notices.py |  |  |  |
| notifications.created_at | foms/services/partners/notices.py, foms/services/partners/notify.py, foms/services/partners/schedule_request.py |  |  |  |
| notification_user_states.id | foms/services/partners/notices.py |  |  |  |
| notification_user_states.notification_id | foms/services/partners/notices.py |  |  |  |
| notification_user_states.user_id | foms/services/partners/notices.py |  |  |  |
| notification_user_states.read_at | foms/services/partners/notices.py |  |  |  |
| notification_user_states.ack_at | foms/services/partners/notices.py |  |  |  |
| notification_user_states.created_at | foms/services/partners/notices.py |  |  |  |
| partner_orgs.created_at | foms/services/partners/notices.py, foms/services/partners/price_list.py, foms/services/partners/schedule_request.py |  |  |  |
| notification_push_subscriptions.id | foms/services/partners/notify.py |  |  |  |
| notification_push_subscriptions.user_id | foms/services/partners/notify.py |  |  |  |
| notification_push_subscriptions.revoked_at | foms/services/partners/notify.py |  |  |  |
| notification_push_subscriptions.created_at | foms/services/partners/notify.py |  |  |  |
| partner_statements.price_list_id | foms/services/partners/option_correct.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.version | foms/services/partners/option_correct.py, foms/services/partners/statement_reminder.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.updated_at | foms/services/partners/option_correct.py |  |  |  |
| partner_orgs.updated_at | foms/services/partners/option_fill.py |  |  |  |
| orders.received_date | foms/services/partners/order_list.py, foms/services/partners/orders.py, foms/services/partners/view.py |  |  |  |
| orders.phone | foms/services/partners/order_list.py, foms/services/partners/orders.py, foms/services/partners/shipment_board.py, foms/services/partners/view.py |  |  |  |
| orders.as_completed_date | foms/services/partners/order_list.py, foms/services/partners/view.py |  |  |  |
| orders.erp_construction_date | foms/services/partners/order_list.py, foms/services/partners/schedule_request.py, foms/services/partners/view.py |  |  |  |
| orders.received_time | foms/services/partners/orders.py, foms/services/partners/view.py |  |  |  |
| orders.notes | foms/services/partners/orders.py |  |  |  |
| orders.measurement_completed | foms/services/partners/orders.py |  |  |  |
| orders.raw_order_text | foms/services/partners/orders.py |  |  |  |
| orders.structured_confidence | foms/services/partners/orders.py |  |  |  |
| partner_orgs.owner_user_id | foms/services/partners/orders.py |  |  |  |
| partner_orgs.contact_name | foms/services/partners/orgs.py, foms/web/admin/partners.py |  |  |  |
| users.role | foms/services/partners/orgs.py |  |  |  |
| users.team | foms/services/partners/orgs.py, foms/services/partners/schedule_request.py |  |  |  |
| partner_payments.id | foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statements.py |  |  |  |
| partner_payments.partner_org_id | foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statements.py |  |  |  |
| partner_payments.paid_on | foms/services/partners/payments.py, foms/services/partners/statement_partner.py |  |  |  |
| partner_payments.amount | foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statements.py |  |  |  |
| partner_payments.memo | foms/services/partners/payments.py, foms/services/partners/statement_partner.py |  |  |  |
| partner_payments.statement_id | foms/services/partners/payments.py, foms/services/partners/statement_partner.py |  |  |  |
| partner_payments.recorded_by | foms/services/partners/payments.py |  |  |  |
| partner_payments.voided_at | foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statements.py |  |  |  |
| partner_payments.voided_by | foms/services/partners/payments.py, foms/services/partners/statements.py |  |  |  |
| partner_payments.void_reason | foms/services/partners/payments.py |  |  |  |
| partner_statements.voided_at | foms/services/partners/payments.py, foms/services/partners/statement_partner.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.voided_by | foms/services/partners/payments.py, foms/services/partners/statements.py |  |  |  |
| partner_price_lists.created_at | foms/services/partners/price_list.py |  |  |  |
| order_field_changes.id | foms/services/partners/schedule_request.py |  |  |  |
| order_field_changes.order_id | foms/services/partners/schedule_request.py |  |  |  |
| order_field_changes.path_template | foms/services/partners/schedule_request.py |  |  |  |
| order_field_changes.before_value | foms/services/partners/schedule_request.py |  |  |  |
| order_field_changes.after_value | foms/services/partners/schedule_request.py |  |  |  |
| order_field_changes.actor_user_id | foms/services/partners/schedule_request.py |  |  |  |
| order_field_changes.created_at | foms/services/partners/schedule_request.py |  |  |  |
| partner_statements.groups | foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.partner_viewed_at | foms/services/partners/statement_partner.py |  |  |  |
| partner_statements.partner_ack_at | foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py |  |  |  |
| partner_statements.partner_ack_by | foms/services/partners/statement_partner.py |  |  |  |
| partner_statement_questions.id | foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py |  |  |  |
| partner_statement_questions.statement_id | foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py |  |  |  |
| partner_statement_questions.line_ref | foms/services/partners/statement_partner.py |  |  |  |
| partner_statement_questions.text | foms/services/partners/statement_partner.py |  |  |  |
| partner_statement_questions.asked_by | foms/services/partners/statement_partner.py |  |  |  |
| partner_statement_questions.asked_at | foms/services/partners/statement_partner.py |  |  |  |
| partner_statement_questions.answer | foms/services/partners/statement_partner.py |  |  |  |
| partner_statement_questions.answered_by | foms/services/partners/statement_partner.py |  |  |  |
| partner_statement_questions.answered_at | foms/services/partners/statement_partner.py, foms/services/partners/statement_view.py |  |  |  |
| system_settings.setting_key | foms/services/partners/statement_profile.py, foms/services/partners/statement_reminder.py, foms/services/partners/width_presets.py |  |  |  |
| system_settings.setting_value | foms/services/partners/statement_profile.py, foms/services/partners/statement_reminder.py, foms/services/partners/width_presets.py |  |  |  |
| system_settings.description | foms/services/partners/statement_profile.py, foms/services/partners/statement_reminder.py, foms/services/partners/width_presets.py |  |  |  |
| system_settings.version | foms/services/partners/statement_profile.py, foms/services/partners/statement_reminder.py, foms/services/partners/width_presets.py |  |  |  |
| partner_statements.prev_balance | foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.after_balance | foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.issued_at | foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.issued_by | foms/services/partners/statement_view.py, foms/services/partners/statements.py |  |  |  |
| partner_statements.drawing_round | foms/services/partners/statements.py |  |  |  |
| partner_statements.drawing_keys | foms/services/partners/statements.py |  |  |  |
| partner_statements.supply | foms/services/partners/statements.py |  |  |  |
| partner_statements.vat | foms/services/partners/statements.py |  |  |  |
| partner_statements.created_by | foms/services/partners/statements.py |  |  |  |
