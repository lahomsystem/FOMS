# 기능 목록: 파일 · 공유 링크

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (27)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /api/files/view/<path:storage_key> | foms/api/files/routes.py:242 | 바깥 storage.py · 표 access_logs, order_attachments, orders, production_inspect_photos | foms/areas/files/routes/open.py (view) | 답 files_read |
| GET /api/files/thumb/<path:storage_key> | foms/api/files/routes.py:296 | 대기열 list_thumb_generation · 바깥 storage.py · 표 order_attachments, orders, production_inspect_photos | foms/areas/files/routes/open.py (thumb) | 답 files_read |
| GET /api/files/download/<path:storage_key> | foms/api/files/routes.py:356 | 바깥 storage.py · 표 access_logs, order_attachments, orders, production_inspect_photos | foms/areas/files/routes/open.py (download) | 답 files_read |
| POST /api/files/image-handoff | foms/api/files/image_handoff.py:33 |  | foms/areas/files/routes/handoff.py (api_image_handoff_put) | 답 files_write |
| GET /api/files/image-handoff/<token>/<name> | foms/api/files/image_handoff.py:53 |  | foms/areas/files/routes/handoff.py (api_image_handoff_get) | 답 files_write |
| GET /storage_dashboard | foms/web/admin/storage.py:37 | 표 orders | 뺌: 수납장 현황 화면은 이 구역에서 옮기지 않음 | 옛 화면 그대로 |
| POST /api/storage_dashboard/order/<int:order_id>/field | foms/web/admin/storage.py:338 | 저장 · 표 order_assignments, order_events, order_field_changes, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | 뺌: 수납장 현황 화면은 이 구역에서 옮기지 않음 | 옛 화면 그대로 |
| GET /api/orders/<int:order_id>/attachments | foms/api/files/order_routes.py:314 | 표 order_attachments, order_construction_attempts, order_freelancer_links, orders, production_drawing_notes, system_settings, users | foms/areas/attachments/routes/listing.py (api_order_attachments_list) | 답 attachments_local, 답 attachments_read |
| POST /api/orders/<int:order_id>/attachments | foms/api/files/order_routes.py:408 | 대기열 list_thumb_generation, push_for_notification, thumbnail_generation · 바깥 storage.py · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_attachments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users | foms/areas/attachments/routes/upload.py (api_order_attachments_upload) | 답 attachments_local, 답 attachments_write |
| PATCH /api/orders/<int:order_id>/attachments/<int:attachment_id> | foms/api/files/order_routes.py:587 | 저장 · 표 order_attachments, order_events, order_freelancer_links, orders, security_logs, system_settings, users | foms/areas/attachments/routes/edit.py (api_order_attachments_patch) | 답 attachments_write |
| POST /api/orders/<int:order_id>/attachments/reorder | foms/api/files/order_routes.py:710 | 저장 · 표 order_attachments, order_events, order_freelancer_links, orders, security_logs, system_settings, users | foms/areas/attachments/routes/edit.py (api_order_attachments_reorder) | 답 attachments_write |
| DELETE /api/orders/<int:order_id>/attachments/<int:attachment_id> | foms/api/files/order_routes.py:785 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_attachments, order_events, order_freelancer_links, orders, production_inspect_photos, security_logs, system_settings, users | foms/areas/attachments/routes/remove.py (api_order_attachments_delete) | 답 attachments_local, 답 attachments_write |
| POST /api/orders/<int:order_id>/attachments/<int:attachment_id>/restore | foms/api/files/order_routes.py:867 | 바깥 storage.py · 저장 · 표 domain_side_effect_outbox, order_attachments, order_events, order_freelancer_links, orders, security_logs, system_settings, users | foms/areas/attachments/routes/remove.py (api_order_attachments_restore) | 답 attachments_write |
| POST /api/upload/session | foms/api/files/direct_upload.py:76 | 바깥 storage.py · 표 order_assignments, orders, users | foms/areas/attachments/routes/direct_upload.py (api_upload_session) | 답 attachments_local, 답 attachments_write |
| POST /api/upload/session/batch | foms/api/files/direct_upload.py:141 | 바깥 storage.py · 표 order_assignments, orders, users | foms/areas/attachments/routes/direct_upload.py (api_upload_session_batch) | 답 attachments_local, 답 attachments_write |
| POST /api/orders/<int:order_id>/attachments/complete | foms/api/files/direct_upload.py:211 | 대기열 heic_conversion, list_thumb_generation, push_for_notification, side_effect, thumbnail_generation · 바깥 storage.py · 저장 · 표 domain_side_effect_outbox, notification_events, notification_user_states, notifications, order_assignments, order_attachments, order_events, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, production_inspect_photos, security_logs, system_settings, users | foms/areas/attachments/routes/direct_upload.py (api_order_attachments_complete) | 답 attachments_local, 답 attachments_write |
| GET /api/search | foms/api/files/search.py:14 | 표 order_attachments, orders | foms/areas/attachments/routes/search.py (api_search_attachments) | 답 attachments_read |
| GET /s/<token> | foms/api/share.py:433 | 바깥 storage.py · 저장 · 표 access_logs, order_attachments, order_share_snapshots, order_share_tokens, orders | foms/areas/share/routes/customer.py (view_shared_order) | 답 share_local, 답 share_read |
| GET /s/<token>/drawings.zip | foms/api/share.py:544 | 바깥 storage.py · 저장 · 표 access_logs, order_attachments, order_share_tokens, orders | foms/areas/share/routes/customer.py (download_shared_drawings_zip) | 답 share_local, 답 share_read |
| GET /s/<token>/drawings-sheet.png | foms/api/share.py:854 | 바깥 storage.py · 저장 · 표 access_logs, order_attachments, order_share_tokens, orders | foms/areas/share/routes/customer.py (download_shared_drawings_sheet) | 답 share_local, 답 share_read |
| POST /api/share/create/<int:order_id> | foms/api/share.py:965 | 저장 · 표 order_share_tokens, orders, security_logs, users | foms/areas/share/routes/staff.py (api_share_create) | 답 share_write |
| GET /api/share/list/<int:order_id> | foms/api/share.py:1033 | 저장 · 표 order_share_tokens, security_logs, users | foms/areas/share/routes/staff.py (api_share_list) | 답 share_read, 답 share_write |
| GET /api/share/history/<int:share_id> | foms/api/share.py:1077 | 저장 · 표 order_share_snapshots, order_share_tokens, orders, security_logs, system_settings, users | foms/areas/share/routes/staff.py (api_share_history) | 답 share_read |
| GET /api/share/history/<int:snapshot_id>/page | foms/api/share.py:1113 | 저장 · 표 order_share_snapshots, orders, security_logs, system_settings, users | foms/areas/share/routes/staff.py (api_share_history_page) | 답 share_read |
| POST /api/share/send-sms/<int:share_id> | foms/api/share.py:1219 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_share_tokens, orders, security_logs, system_settings, users | foms/areas/share/routes/send.py (api_share_send_sms) | 답 share_write |
| POST /api/share/send-alimtalk/<int:share_id> | foms/api/share.py:1385 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_share_tokens, orders, security_logs, system_settings, users | foms/areas/share/routes/send.py (api_share_send_alimtalk) | 답 share_write |
| POST /api/share/revoke/<int:share_id> | foms/api/share.py:1550 | 저장 · 표 order_share_tokens, orders, security_logs, system_settings, users | foms/areas/share/routes/staff.py (api_share_revoke) | 답 share_write |

## 뒤에서 도는 일 (9)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/files/list_thumb.py, foms/services/order_share.py, foms/services/orders/share_bundle_send.py, foms/services/orders/share_send_variables.py, foms/services/share_consult.py, foms/services/storage.py, foms/services/storage_delete_handler.py, foms/services/upload_cleanup.py | 뺌: 워커와 예약 작업은 옛 함수를 계속 부름(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| purge_cs_edit_photos.main | tools/cron/purge_cs_edit_photos.py:74 | 닿는 파일 foms/services/storage.py | 뺌: 워커와 예약 작업은 옛 함수를 계속 부름(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.create_thumbnail_for_attachment | foms/services/jobs/tasks.py:118 | 닿는 파일 foms/services/storage.py | 뺌: 워커와 예약 작업은 옛 함수를 계속 부름(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.create_list_thumb_for_key | foms/services/jobs/tasks.py:152 | 닿는 파일 foms/services/files/list_thumb.py, foms/services/storage.py | 뺌: 워커와 예약 작업은 옛 함수를 계속 부름(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.create_part_thumb_for_key | foms/services/jobs/tasks.py:164 | 닿는 파일 foms/services/files/list_thumb.py, foms/services/files/part_thumb.py, foms/services/storage.py | 뺌: 워커와 예약 작업은 옛 함수를 계속 부름(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.convert_heic_attachment | foms/services/jobs/tasks.py:184 | 닿는 파일 foms/services/files/cpu_offload.py, foms/services/files/heic_convert.py, foms/services/files/list_thumb.py, foms/services/files/list_thumb_schedule.py, foms/services/order_attachment_heic.py, foms/services/order_attachment_thumbnail.py, foms/services/storage.py | 뺌: 워커와 예약 작업은 옛 함수를 계속 부름(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/order_share.py, foms/services/share_consult.py | 뺌: 워커와 예약 작업은 옛 함수를 계속 부름(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/services/share_consult.py | 뺌: 워커와 예약 작업은 옛 함수를 계속 부름(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/services/share_consult.py | 뺌: 워커와 예약 작업은 옛 함수를 계속 부름(옛 코드를 지울 때 새 service 로 돌린다) | 옛 자리 그대로 |

## 빌려 쓰는 곳 (197)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| app.py → storage.get_storage | app.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → attachment_sort.attachment_sort_key | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → list_thumb.list_thumb_url | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/channel/channel_integration.py → storage.get_storage | foms/api/channel/channel_integration.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_orders.py → attachment_sort.next_attachment_sort_order | foms/api/cs/as_orders.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → files.build_file_download_url | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → files.build_file_view_url | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/dashboard.py → list_thumb.list_thumb_url | foms/api/cs/dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing.py → list_thumb.list_thumb_url | foms/api/drawing/as_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/as_drawing_files.py → storage.get_storage | foms/api/drawing/as_drawing_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_draftsman.py → storage.get_storage | foms/api/drawing/erp_orders_draftsman.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → files.build_file_download_url | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → files.build_file_view_url | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → list_thumb_schedule.schedule_list_thumbs | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → part_thumb_schedule.part_thumb_worker_enabled | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → part_thumb_schedule.schedule_part_thumbs | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → purge_policy.ATTACHMENT_PURGE_GRACE | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → upload_ticket._file_type | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/erp_orders_drawing.py → storage.get_storage | foms/api/drawing/erp_orders_drawing.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → cpu_offload.run_cpu | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → list_thumb.list_thumb_url | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → image_margin_trim.trim_uniform_margins | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/drawing/wizard.py → storage.get_storage | foms/api/drawing/wizard.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → routes.build_file_view_url | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → order_draft_attachments.draft_attachment_folder | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → order_draft_attachments.promote_draft_attachments | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → order_draft_attachments.validate_draft_attachment_upload | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → storage.get_storage | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → upload_ticket.UploadTicketError | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → upload_ticket.UploadTicketForbidden | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → upload_ticket.complete_ticket | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → upload_ticket.issue_ticket | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_blueprint.py → storage.get_storage | foms/api/erp_orders_blueprint.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → common.DRAWING_ATTACHMENT_EXTRA_EXTENSIONS | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → common.get_erp_media_max_size | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → order_routes.ATTACHMENT_ADDED | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → order_routes.ATTACHMENT_META_UPDATED | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → order_routes.emit_attachment_event | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → heic_convert.jpeg_if_heic | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → upload_policy.ERP_MEDIA_ALLOWED_EXTENSIONS | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → order_attachment_permissions.is_partner_original_key | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → order_attachment_thumbnail.schedule_order_attachment_thumbnail_generation | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/__init__.py → storage.get_storage | foms/api/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → common.get_erp_media_max_size | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → order_routes.ATTACHMENT_ADDED | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → order_routes.emit_attachment_event | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → routes.build_file_view_url | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → heic_convert.jpeg_if_heic | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → list_thumb.list_thumb_url | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → upload_policy.ERP_MEDIA_ALLOWED_EXTENSIONS | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → order_attachment_thumbnail.schedule_order_attachment_thumbnail_generation | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/as_intake.py → storage.get_storage | foms/api/partner/as_intake.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner/uploads.py → common.parse_attachment_item_index | foms/api/partner/uploads.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_statements_staff.py → routes.build_file_view_url | foms/api/partner_statements_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_statements_staff.py → list_thumb.list_thumb_url | foms/api/partner_statements_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/partner_statements_staff.py → upload_ticket._file_type | foms/api/partner_statements_staff.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/drawing_request.py → storage.get_storage | foms/api/production/drawing_request.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/production/pen_rec.py → storage.get_storage | foms/api/production/pen_rec.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/orderer_logos.py → storage.get_storage | foms/api/shipment/orderer_logos.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/routes/page.py → upload_authz.category_upload_allowed | foms/areas/completion/routes/page.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/as_visits.py → list_thumb.list_thumb_url | foms/areas/completion/service/as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → files.file_download_url | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → files.file_view_url | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/completion/service/rows.py → list_thumb.list_thumb_url | foms/areas/completion/service/rows.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/drawing_files.py → files.file_download_url | foms/areas/my_tasks/service/drawing_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/drawing_files.py → files.file_view_url | foms/areas/my_tasks/service/drawing_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/drawing_files.py → list_thumb.PDF_TILE_URL | foms/areas/my_tasks/service/drawing_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/drawing_files.py → list_thumb.is_pdf_key | foms/areas/my_tasks/service/drawing_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/drawing_files.py → list_thumb.mid_thumb_url | foms/areas/my_tasks/service/drawing_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/app_factory.py → storage_paths.UPLOAD_FOLDER | foms/platform/app_factory.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → attachments.attachments_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → files.files_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → share.regional_share_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → share.share_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → share.share_view_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/app_init.py → attachment_visibility.register_attachment_visibility_listener | foms/services/app_init.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → files.build_file_view_url | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/as_dashboard_display.py → list_thumb.mid_thumb_url | foms/services/as_dashboard_display.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_as_attachments.py → attachment_sort.attachment_sort_key | foms/services/channel_as_attachments.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_draft_push.py → storage.get_storage | foms/services/channel_draft_push.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_inbound.py → share_consult.handle_user_chat_message | foms/services/channel_inbound.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_installer_detail.py → list_thumb.mid_thumb_url | foms/services/construction/as_installer_detail.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_done.py → list_thumb.list_thumb_url | foms/services/construction/as_visit_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_drawings.py → attachment_sort.attachment_sort_key | foms/services/construction/as_visit_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_drawings.py → list_thumb.PDF_TILE_URL | foms/services/construction/as_visit_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_drawings.py → list_thumb.is_pdf_key | foms/services/construction/as_visit_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/as_visit_drawings.py → list_thumb.mid_thumb_url | foms/services/construction/as_visit_drawings.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/done_photos.py → list_thumb.list_thumb_url | foms/services/construction/done_photos.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → files.build_file_view_url | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → list_thumb.list_thumb_url | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → storage.get_storage | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_as_visits.py → list_thumb.list_thumb_url | foms/services/cs/completion_as_visits.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs/completion_work_days.py → list_thumb.list_thumb_url | foms/services/cs/completion_work_days.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/channel_read.py → share_consult.parse_consult_message | foms/services/cs_agent/channel_read.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/edit_detail.py → storage.get_storage | foms/services/cs_agent/edit_detail.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/photo_desc.py → storage.get_storage | foms/services/cs_agent/photo_desc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing/request_drawer_rows.py → list_thumb.list_thumb_url | foms/services/drawing/request_drawer_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_fix_requests_view.py → list_thumb.list_thumb_url | foms/services/drawing_fix_requests_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → attachment_sort.attachment_sort_key | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_as_rows.py → list_thumb.list_thumb_url | foms/services/drawing_workbench_as_rows.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_display.py → files.build_file_download_url | foms/services/drawing_workbench_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_display.py → files.build_file_view_url | foms/services/drawing_workbench_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_display.py → list_thumb.list_thumb_url | foms/services/drawing_workbench_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_display.py → list_thumb.mid_thumb_url | foms/services/drawing_workbench_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/drawing_workbench_display.py → order_attachment_permissions.can_delete_order_attachment | foms/services/drawing_workbench_display.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → routes.build_file_download_url | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → routes.build_file_view_url | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → list_thumb.list_thumb_url | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → list_thumb.list_thumb_url | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → list_thumb.mid_thumb_url | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → list_thumb.create_list_thumb | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → part_thumb.RESULT_MISSING | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → part_thumb.RESULT_STORE_FAILED | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → part_thumb.create_part_thumb | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → part_thumb.part_thumb_job_id | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → order_attachment_heic.convert_order_attachment_heic | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → storage.get_storage | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notices/images.py → storage.get_storage | foms/services/notices/images.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → share_consult._customer_name | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → share_consult.is_customer_message | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → share_consult.parse_consult_message | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_round_images.py → list_thumb.mid_thumb_url | foms/services/orders/as_round_images.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_upload_anchor.py → attachment_sort.attachment_sort_key | foms/services/orders/as_upload_anchor.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/as_upload_anchor.py → attachment_sort.next_attachment_sort_order | foms/services/orders/as_upload_anchor.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/blueprint_projection.py → files.build_file_view_url | foms/services/orders/blueprint_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/blueprint_projection.py → upload_authz.validate_upload_key | foms/services/orders/blueprint_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → calendar_month_photos.month_photo | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/delete_retention.py → order_storage_cleanup.storage_targets_for_orders | foms/services/orders/delete_retention.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_confirm_partial_view.py → list_thumb.list_thumb_url | foms/services/orders/drawing_confirm_partial_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_customer_send_view.py → share_consult.consult_template_id | foms/services/orders/drawing_customer_send_view.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_key_safety.py → list_thumb.list_thumb_source_key | foms/services/orders/drawing_key_safety.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_key_safety.py → upload_authz.ALLOWED_UPLOAD_SUBFOLDERS | foms/services/orders/drawing_key_safety.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_revision_files.py → list_thumb.list_thumb_url | foms/services/orders/drawing_revision_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/drawing_revision_files.py → upload_authz.validate_upload_key | foms/services/orders/drawing_revision_files.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/final_pen_save.py → storage.get_storage | foms/services/orders/final_pen_save.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → share_bundle_send.enqueue_auto_bundle_send | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share.py → share_bundle_send.error_label | foms/services/orders/regional_auto_share.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share_worker.py → share_bundle_send.TRIGGERS | foms/services/orders/regional_auto_share_worker.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share_worker.py → share_bundle_send.record_failure_after_rollback | foms/services/orders/regional_auto_share_worker.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/regional_auto_share_worker.py → share_bundle_send.send_bundle_alimtalk | foms/services/orders/regional_auto_share_worker.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/construction_calendar.py → calendar_month_photos.month_photo | foms/services/partners/construction_calendar.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_list_thumbs.py → list_thumb.LIST_THUMB_ROUTE_PREFIX | foms/services/partners/drawing_list_thumbs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/drawing_list_thumbs.py → list_thumb.is_list_thumb_source | foms/services/partners/drawing_list_thumbs.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/turn_board.py → list_thumb.LIST_THUMB_ROUTE_PREFIX | foms/services/partners/turn_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/turn_board.py → list_thumb.is_list_thumb_source | foms/services/partners/turn_board.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/as_sheet.py → list_thumb.list_thumb_url | foms/services/production/as_sheet.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/defect_board_read.py → list_thumb.list_thumb_url | foms/services/production/defect_board_read.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → cpu_offload.run_cpu | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → purge_policy.ATTACHMENT_PURGE_GRACE | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/drawing_note_write.py → storage.get_storage | foms/services/production/drawing_note_write.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/home_step_panel.py → list_thumb.mid_thumb_url | foms/services/production/home_step_panel.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → heic_convert.full_size_jpeg_if_heic | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → purge_policy.ATTACHMENT_PURGE_GRACE | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photo_write.py → storage.get_storage | foms/services/production/inspect_photo_write.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → list_thumb.list_thumb_source_key | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → list_thumb.list_thumb_url | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/inspect_photos.py → list_thumb.mid_thumb_url | foms/services/production/inspect_photos.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/remake_rows.py → list_thumb.list_thumb_url | foms/services/production/remake_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production/remake_rows.py → list_thumb.mid_thumb_url | foms/services/production/remake_rows.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_sheet_view.py → list_thumb.list_thumb_url | foms/services/production_sheet_view.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → list_thumb.list_thumb_url | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/__init__.py → storage.storage_dashboard_bp | foms/web/admin/__init__.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/admin/partners.py → storage.get_storage | foms/web/admin/partners.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → routes.build_file_view_url | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → attachment_sort.attachment_sort_key | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_installer_page.py → attachment_sort.attachment_sort_key | foms/web/cs/as_installer_page.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → files.build_file_view_url | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → upload_authz.category_upload_allowed | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/tablet_sheet.py → list_thumb.list_thumb_url | foms/web/drawing/tablet_sheet.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/drawing/workbench.py → list_thumb.list_thumb_url | foms/web/drawing/workbench.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → order_attachment_permissions.can_manage_order_attachments | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → routes.build_file_download_url | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → routes.build_file_view_url | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → list_thumb.list_thumb_url | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → list_thumb.mid_thumb_url | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → order_attachment_permissions.is_partner_original_key | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → upload_ticket._file_type | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → part_thumb.PART_THUMB_CACHE_CONTROL | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → part_thumb.PART_THUMB_LONG_EDGE | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → part_thumb.PART_THUMB_PREFIX | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → part_thumb.PART_THUMB_QUALITY | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → part_thumb.part_thumb_key | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → part_thumb.render_part_thumb | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → part_thumb_schedule.part_thumb_worker_enabled | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → part_thumb_schedule.schedule_part_thumb | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/production/part_thumb.py → storage.get_storage | foms/web/production/part_thumb.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/cron/purge_cs_edit_photos.py → storage.get_storage | tools/cron/purge_cs_edit_photos.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/apply_delete_retention.py → order_storage_cleanup.delete_storage_targets | tools/ops/apply_delete_retention.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_legacy_attachments.py → legacy_attachment_audit.audit_legacy_attachments | tools/ops/audit_legacy_attachments.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_legacy_attachments.py → legacy_attachment_audit.to_exact_csv | tools/ops/audit_legacy_attachments.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/audit_legacy_attachments.py → legacy_attachment_audit.to_quarantine_csv | tools/ops/audit_legacy_attachments.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → share_bundle_send.AUTO_EFFECT_TYPE | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → storage_delete_handler.handle_storage_delete | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → upload_cleanup.run_upload_expiry_scan_once | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/completion.py → storage | tools/qa/fixtures/completion.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/drawing_final_pen.py → storage | tools/qa/fixtures/drawing_final_pen.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/my_tasks.py → storage | tools/qa/fixtures/my_tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (208)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/foms_search.py → templates/partials/shared/foms_search_results_partial.html | foms/api/foms_search.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/fragment.py → templates/partials/shared/foms_order_detail_fragment.html | foms/api/fragment.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/asset_urls.py → static/js/orders/erp-share.js | foms/services/asset_urls.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_measure_message.py → static/js/orders/erp-order-shared.js | foms/services/channel_measure_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/partials/shared/erp_mobile_queue_card_v2.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/partials/shared/erp_mobile_shell.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/partials/shared/layout_head.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/partials/shared/layout_nav.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/partials/shared/layout_scripts.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/partials/shared/mobile_queue_pager.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/balance_payment_method.py → static/js/orders/erp-order-shared.js | foms/services/orders/balance_payment_method.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/orders.py → static/js/orders/erp-order-shared.js | foms/services/partners/orders.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/components/foms-inspect-viewer.css → static/js/common/inspect-photo-viewer.js | static/css/components/foms-inspect-viewer.css | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/brain/brain-dom.js → templates/partials/shared/csrf_bootstrap.html | static/js/brain/brain-dom.js | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/foms/tablet-measure-form.js → static/js/orders/erp-order-shared.js | static/js/foms/tablet-measure-form.js | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/partner/partner-as-receive.js → templates/partials/shared/csrf_bootstrap.html | static/js/partner/partner-as-receive.js | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/partner/partner-portal.js → templates/partials/shared/csrf_bootstrap.html | static/js/partner/partner-portal.js | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/partner/partner-upload-shrink.js → static/js/runtime/upload-progress.js | static/js/partner/partner-upload-shrink.js | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/settlement/channel.js → templates/partials/shared/csrf_bootstrap.html | static/js/settlement/channel.js | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/settlement/operations.js → static/js/orders/erp-order-shared.js | static/js/settlement/operations.js | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/admin.html → templates/partials/shared/foms_font_scale_control.html | templates/admin/admin.html | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/layout.html → templates/partials/shared/layout_flash.html | templates/admin/layout.html | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/layout.html → templates/partials/shared/layout_head.html | templates/admin/layout.html | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/layout.html → templates/partials/shared/layout_nav.html | templates/admin/layout.html | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/admin/layout.html → templates/partials/shared/layout_scripts.html | templates/admin/layout.html | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/layout.html → templates/partials/shared/layout_flash.html | templates/auth/layout.html | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/layout.html → templates/partials/shared/layout_head.html | templates/auth/layout.html | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/layout.html → templates/partials/shared/layout_nav.html | templates/auth/layout.html | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/auth/layout.html → templates/partials/shared/layout_scripts.html | templates/auth/layout.html | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/brain/ds/layout.html → templates/partials/shared/csrf_bootstrap.html | templates/brain/ds/layout.html | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/channel/wam_error.html → templates/partials/shared/css_bundles/erp-pro.html | templates/channel/wam_error.html | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/completion/body.html → templates/partials/shared/erp_mobile_shell.html | templates/completion/body.html | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/completion/body.html → templates/partials/shared/erp_sub_nav.html | templates/completion/body.html | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/layout.html → templates/partials/shared/layout_flash.html | templates/construction/layout.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/layout.html → templates/partials/shared/layout_head.html | templates/construction/layout.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/layout.html → templates/partials/shared/layout_nav.html | templates/construction/layout.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/layout.html → templates/partials/shared/layout_scripts.html | templates/construction/layout.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → static/js/common/inspect-photo-open.js | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → static/js/common/inspect-photo-viewer.js | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → static/js/foms/attachment-preview-modal-bridge.js | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → templates/partials/shared/erp_mobile_shell.html | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → templates/partials/shared/erp_sub_nav.html | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → templates/partials/shared/foms_font_scale_control.html | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → templates/partials/shared/foms_reason_sheet.html | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → templates/partials/shared/mobile_surface_omitted_marker.html | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/dashboard_body.html → templates/partials/shared/wide_surface_omitted_marker.html | templates/construction/partials/dashboard_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/mobile_queue.html → templates/partials/shared/erp_mobile_queue_card_v2.html | templates/construction/partials/mobile_queue.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/mobile_queue.html → templates/partials/shared/mobile_queue_pager.html | templates/construction/partials/mobile_queue.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/mobile_site_card.html → static/js/common/inspect-photo-open.js | templates/construction/partials/mobile_site_card.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/modals.html → templates/partials/shared/foms_attachment_preview_modal.html | templates/construction/partials/modals.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/construction/partials/tablet_first_body.html → templates/partials/shared/foms_font_scale_control.html | templates/construction/partials/tablet_first_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/cs_agent_send.html → templates/partials/shared/csrf_bootstrap.html | templates/cs/cs_agent_send.html | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/cs_agent_send.html → templates/partials/shared/css_bundles/erp-pro.html | templates/cs/cs_agent_send.html | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/layout.html → templates/partials/shared/layout_flash.html | templates/cs/layout.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/layout.html → templates/partials/shared/layout_head.html | templates/cs/layout.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/layout.html → templates/partials/shared/layout_nav.html | templates/cs/layout.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/layout.html → templates/partials/shared/layout_scripts.html | templates/cs/layout.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → templates/partials/shared/erp_mobile_shell.html | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → templates/partials/shared/erp_sub_nav.html | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → templates/partials/shared/foms_font_scale_control.html | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → templates/partials/shared/foms_reason_sheet.html | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → templates/partials/shared/mobile_queue_pager.html | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → templates/partials/shared/mobile_surface_omitted_marker.html | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_dashboard_body.html → templates/partials/shared/wide_surface_omitted_marker.html | templates/cs/partials/as_dashboard_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_installer_body.html → templates/partials/shared/erp_mobile_shell.html | templates/cs/partials/as_installer_body.html | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/as_reintake_sheet.html → static/js/runtime/upload-progress.js | templates/cs/partials/as_reintake_sheet.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/completion_dashboard_body.html → templates/partials/shared/erp_mobile_shell.html | templates/cs/partials/completion_dashboard_body.html | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/completion_dashboard_body.html → templates/partials/shared/erp_sub_nav.html | templates/cs/partials/completion_dashboard_body.html | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/partner_statements_body.html → templates/partials/shared/erp_mobile_shell.html | templates/cs/partials/partner_statements_body.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/partner_statements_body.html → templates/partials/shared/erp_sub_nav.html | templates/cs/partials/partner_statements_body.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/partner_statements_body.html → templates/partials/shared/foms_font_scale_control.html | templates/cs/partials/partner_statements_body.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/settlement_dashboard_body.html → templates/partials/shared/erp_mobile_shell.html | templates/cs/partials/settlement_dashboard_body.html | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/settlement_dashboard_body.html → templates/partials/shared/erp_sub_nav.html | templates/cs/partials/settlement_dashboard_body.html | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/tablet_as_compare_body.html → templates/partials/shared/foms_density_toggle.html | templates/cs/partials/tablet_as_compare_body.html | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partials/tablet_completion_grid_body.html → templates/partials/shared/foms_density_toggle.html | templates/cs/partials/tablet_completion_grid_body.html | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/layout.html → templates/partials/shared/layout_flash.html | templates/drawing/layout.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/layout.html → templates/partials/shared/layout_head.html | templates/drawing/layout.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/layout.html → templates/partials/shared/layout_nav.html | templates/drawing/layout.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/layout.html → templates/partials/shared/layout_scripts.html | templates/drawing/layout.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_customer_send_modals.html → templates/partials/shared/urgent_call.html | templates/drawing/partials/workbench_customer_send_modals.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_dashboard_body.html → templates/partials/shared/erp_mobile_shell.html | templates/drawing/partials/workbench_dashboard_body.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_dashboard_body.html → templates/partials/shared/erp_sub_nav.html | templates/drawing/partials/workbench_dashboard_body.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_dashboard_body.html → templates/partials/shared/foms_font_scale_control.html | templates/drawing/partials/workbench_dashboard_body.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_dashboard_body.html → templates/partials/shared/mobile_surface_omitted_marker.html | templates/drawing/partials/workbench_dashboard_body.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_dashboard_body.html → templates/partials/shared/wide_surface_omitted_marker.html | templates/drawing/partials/workbench_dashboard_body.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_detail_body.html → templates/partials/shared/erp_sub_nav.html | templates/drawing/partials/workbench_detail_body.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_mobile_handoff.html → templates/partials/shared/erp_mobile_shell.html | templates/drawing/partials/workbench_mobile_handoff.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_mobile_queue.html → templates/partials/shared/mobile_queue_pager.html | templates/drawing/partials/workbench_mobile_queue.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/wizard.html → templates/partials/shared/csrf_bootstrap.html | templates/drawing/wizard.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/installer_pay/my_statement.html → templates/partials/shared/erp_mobile_shell.html | templates/installer_pay/my_statement.html | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/installer_pay/my_statement.html → templates/partials/shared/erp_sub_nav.html | templates/installer_pay/my_statement.html | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/layout.html → templates/partials/shared/layout_flash.html | templates/measurement/layout.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/layout.html → templates/partials/shared/layout_head.html | templates/measurement/layout.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/layout.html → templates/partials/shared/layout_nav.html | templates/measurement/layout.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/layout.html → templates/partials/shared/layout_scripts.html | templates/measurement/layout.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/map_view.html → templates/partials/shared/csrf_bootstrap.html | templates/measurement/map_view.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/metropolitan_dashboard.html → templates/partials/shared/foms_reason_sheet.html | templates/measurement/metropolitan_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/metropolitan_dashboard.html → templates/partials/shared/status_select_options.html | templates/measurement/metropolitan_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_main.html → templates/partials/shared/erp_mobile_shell.html | templates/measurement/partials/dashboard_main.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_main.html → templates/partials/shared/erp_sub_nav.html | templates/measurement/partials/dashboard_main.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_main.html → templates/partials/shared/foms_attachment_preview_modal.html | templates/measurement/partials/dashboard_main.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_main.html → templates/partials/shared/foms_font_scale_control.html | templates/measurement/partials/dashboard_main.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_main.html → templates/partials/shared/mobile_surface_omitted_marker.html | templates/measurement/partials/dashboard_main.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_main.html → templates/partials/shared/wide_surface_omitted_marker.html | templates/measurement/partials/dashboard_main.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/mobile_list.html → templates/partials/shared/erp_mobile_queue_card_v2.html | templates/measurement/partials/mobile_list.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → static/js/runtime/save-image.js | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → templates/partials/shared/foms_font_scale_control.html | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → templates/partials/shared/foms_reason_sheet.html | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/regional_dashboard.html → templates/partials/shared/status_select_options.html | templates/measurement/regional_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/self_measurement_dashboard.html → templates/partials/shared/foms_font_scale_control.html | templates/measurement/self_measurement_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/self_measurement_dashboard.html → templates/partials/shared/foms_reason_sheet.html | templates/measurement/self_measurement_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/self_measurement_dashboard.html → templates/partials/shared/status_select_options.html | templates/measurement/self_measurement_dashboard.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/notices/list.html → templates/partials/shared/erp_mobile_shell.html | templates/notices/list.html | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/add_order.html → templates/partials/shared/foms_attachment_preview_modal.html | templates/orders/add_order.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/edit_order.html → templates/partials/shared/erp_mobile_shell.html | templates/orders/edit_order.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/index.html → templates/partials/shared/foms_font_scale_control.html | templates/orders/index.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/layout.html → templates/partials/shared/layout_flash.html | templates/orders/layout.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/layout.html → templates/partials/shared/layout_head.html | templates/orders/layout.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/layout.html → templates/partials/shared/layout_nav.html | templates/orders/layout.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/layout.html → templates/partials/shared/layout_scripts.html | templates/orders/layout.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/mobile_order_detail.html → static/js/foms/attachment-preview-zoom.js | templates/orders/mobile_order_detail.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/mobile_order_detail.html → static/js/foms/mobile-detail-attachments.js | templates/orders/mobile_order_detail.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/mobile_order_detail.html → templates/partials/shared/erp_mobile_shell.html | templates/orders/mobile_order_detail.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → templates/partials/shared/erp_mobile_shell.html | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → templates/partials/shared/erp_sub_nav.html | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → templates/partials/shared/foms_font_scale_control.html | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → templates/partials/shared/foms_reason_sheet.html | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → templates/partials/shared/foms_split_shell.html | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → templates/partials/shared/mobile_surface_omitted_marker.html | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_main.html → templates/partials/shared/wide_surface_omitted_marker.html | templates/orders/partials/dashboard_main.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_mobile_queue_sections.html → templates/partials/shared/erp_mobile_queue_card_v2.html | templates/orders/partials/dashboard_mobile_queue_sections.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/dashboard_modals.html → templates/partials/shared/foms_attachment_preview_modal.html | templates/orders/partials/dashboard_modals.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/edit_order_body.html → templates/partials/shared/foms_attachment_preview_modal.html | templates/orders/partials/edit_order_body.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/orders/erp-share.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/foms/attachment-preview-zoom.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-order-shared.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-share.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → templates/partials/shared/foms_reason_sheet.html | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_tab.html → templates/orders/partials/erp_share_modal.html | templates/orders/partials/erp_order_tab.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_tab_mobile.html → templates/orders/partials/erp_share_modal.html | templates/orders/partials/erp_order_tab_mobile.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/history_dashboard_body.html → templates/partials/shared/erp_mobile_queue_card_v2.html | templates/orders/partials/history_dashboard_body.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/history_dashboard_body.html → templates/partials/shared/erp_mobile_shell.html | templates/orders/partials/history_dashboard_body.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/history_dashboard_body.html → templates/partials/shared/erp_sub_nav.html | templates/orders/partials/history_dashboard_body.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/history_dashboard_body.html → templates/partials/shared/foms_density_toggle.html | templates/orders/partials/history_dashboard_body.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/history_dashboard_body.html → templates/partials/shared/foms_font_scale_control.html | templates/orders/partials/history_dashboard_body.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/history_dashboard_body.html → templates/partials/shared/mobile_queue_pager.html | templates/orders/partials/history_dashboard_body.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_detail_mobile_v2.html → templates/partials/shared/foms_attachment_preview_modal.html | templates/orders/partials/order_detail_mobile_v2.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/order_detail_mobile_v2.html → templates/partials/shared/foms_reason_sheet.html | templates/orders/partials/order_detail_mobile_v2.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/tablet_dashboard_topbar.html → templates/partials/shared/foms_density_toggle.html | templates/orders/partials/tablet_dashboard_topbar.html | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/share_estimate_view.html → static/css/orders/foms-share-contract.css | templates/orders/share_estimate_view.html | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/share_estimate_view.html → static/css/orders/foms-share-view.css | templates/orders/share_estimate_view.html | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/share_estimate_view.html → static/js/orders/share-contract.js | templates/orders/share_estimate_view.html | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/trash.html → templates/partials/shared/foms_font_scale_control.html | templates/orders/trash.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/css/foms/photo-capture.css | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/foms/attachment-preview-zoom.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/foms/erp-attachment-preview-open.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/foms/photo-capture.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → templates/partials/shared/alpine_layout.html | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → templates/partials/shared/foms_alpine_toast.html | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → templates/partials/shared/foms_attachment_preview_modal.html | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/measurement-entry.html → static/js/runtime/save-image.js | templates/partials/shared/js_chains/measurement-entry.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/js_chains/shipment-entry.html → static/js/runtime/save-image.js | templates/partials/shared/js_chains/shipment-entry.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/home.html → static/css/components/foms-lightbox.css | templates/partner/home.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/home.html → static/js/foms/lightbox.js | templates/partner/home.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/layout.html → static/js/runtime/upload-progress.js | templates/partner/layout.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/layout.html → templates/partials/shared/csrf_bootstrap.html | templates/partner/layout.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/layout.html → templates/partials/shared/css_bundles/erp-pro.html | templates/partner/layout.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/layout.html → templates/partials/shared/css_bundles/foms-mobile-surfaces.html | templates/partner/layout.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/order_detail.html → static/css/components/foms-lightbox.css | templates/partner/order_detail.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/order_detail.html → static/js/foms/lightbox.js | templates/partner/order_detail.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/layout.html → templates/partials/shared/layout_flash.html | templates/production/layout.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/layout.html → templates/partials/shared/layout_head.html | templates/production/layout.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/layout.html → templates/partials/shared/layout_nav.html | templates/production/layout.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/layout.html → templates/partials/shared/layout_scripts.html | templates/production/layout.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/materials.html → templates/partials/shared/erp_mobile_shell.html | templates/production/materials.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/materials_stats.html → templates/partials/shared/erp_mobile_shell.html | templates/production/materials_stats.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_body.html → templates/partials/shared/erp_mobile_shell.html | templates/production/partials/home_body.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_body.html → templates/partials/shared/foms_font_scale_control.html | templates/production/partials/home_body.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_body.html → templates/partials/shared/foms_reason_sheet.html | templates/production/partials/home_body.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_body.html → templates/partials/shared/wide_surface_omitted_marker.html | templates/production/partials/home_body.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_pc_subnav.html → templates/partials/shared/erp_sub_nav.html | templates/production/partials/home_pc_subnav.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/partials/home_scripts.html → static/js/common/inspect-photo-viewer.js | templates/production/partials/home_scripts.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/sheet.html → templates/partials/shared/erp_mobile_shell.html | templates/production/sheet.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/production/sheet.html → templates/partials/shared/foms_reason_sheet.html | templates/production/sheet.html | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/sales_commission/my_commission.html → templates/partials/shared/erp_mobile_shell.html | templates/sales_commission/my_commission.html | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/sales_commission/my_commission.html → templates/partials/shared/erp_sub_nav.html | templates/sales_commission/my_commission.html | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/settlement/body.html → templates/partials/shared/erp_mobile_shell.html | templates/settlement/body.html | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/settlement/body.html → templates/partials/shared/erp_sub_nav.html | templates/settlement/body.html | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/layout.html → templates/partials/shared/layout_flash.html | templates/shipment/layout.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/layout.html → templates/partials/shared/layout_head.html | templates/shipment/layout.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/layout.html → templates/partials/shared/layout_nav.html | templates/shipment/layout.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/layout.html → templates/partials/shared/layout_scripts.html | templates/shipment/layout.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → static/js/common/inspect-photo-open.js | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → static/js/common/inspect-photo-viewer.js | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → templates/partials/shared/erp_mobile_shell.html | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → templates/partials/shared/erp_sub_nav.html | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → templates/partials/shared/foms_attachment_preview_modal.html | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → templates/partials/shared/foms_density_toggle.html | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → templates/partials/shared/foms_font_scale_control.html | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → templates/partials/shared/foms_reason_sheet.html | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → templates/partials/shared/mobile_surface_omitted_marker.html | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/dashboard_main.html → templates/partials/shared/wide_surface_omitted_marker.html | templates/shipment/partials/dashboard_main.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/shipment/partials/shipment_phone_sheet.html → static/js/common/inspect-photo-open.js | templates/shipment/partials/shipment_phone_sheet.html | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/wdcalculator/layout.html → templates/partials/shared/layout_flash.html | templates/wdcalculator/layout.html | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/wdcalculator/layout.html → templates/partials/shared/layout_head.html | templates/wdcalculator/layout.html | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/wdcalculator/layout.html → templates/partials/shared/layout_nav.html | templates/wdcalculator/layout.html | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/wdcalculator/layout.html → templates/partials/shared/layout_scripts.html | templates/wdcalculator/layout.html | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/wdcalculator/partials/wdcalculator_body.html → templates/partials/shared/foms_font_scale_control.html | templates/wdcalculator/partials/wdcalculator_body.html | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## JS 듣는 움직임 (80)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| inspect-photo-open.js click | static/js/common/inspect-photo-open.js:7 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| inspect-photo-viewer.js click | static/js/common/inspect-photo-viewer.js:20, static/js/common/inspect-photo-viewer.js:68, static/js/common/inspect-photo-viewer.js:99 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| inspect-photo-viewer.js scroll | static/js/common/inspect-photo-viewer.js:95 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| inspect-photo-viewer.js keydown | static/js/common/inspect-photo-viewer.js:101 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| inspect-photo-viewer.js resize | static/js/common/inspect-photo-viewer.js:102 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js keydown | static/js/foms/attachment-preview-zoom.js:173, static/js/foms/attachment-preview-zoom.js:306 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js focusin | static/js/foms/attachment-preview-zoom.js:174 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js click | static/js/foms/attachment-preview-zoom.js:288 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js dblclick | static/js/foms/attachment-preview-zoom.js:313 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js wheel | static/js/foms/attachment-preview-zoom.js:325 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js touchstart | static/js/foms/attachment-preview-zoom.js:338 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js touchmove | static/js/foms/attachment-preview-zoom.js:351 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js touchend | static/js/foms/attachment-preview-zoom.js:368 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js pointerdown | static/js/foms/attachment-preview-zoom.js:404 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js pointermove | static/js/foms/attachment-preview-zoom.js:427 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js pointerup | static/js/foms/attachment-preview-zoom.js:451 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js pointercancel | static/js/foms/attachment-preview-zoom.js:452 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js show.bs.modal | static/js/foms/attachment-preview-zoom.js:460 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js hide.bs.modal | static/js/foms/attachment-preview-zoom.js:470 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js hidden.bs.modal | static/js/foms/attachment-preview-zoom.js:475 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp-attachment-preview-open.js keydown | static/js/foms/erp-attachment-preview-open.js:190, static/js/foms/erp-attachment-preview-open.js:238 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp-attachment-preview-open.js click | static/js/foms/erp-attachment-preview-open.js:195, static/js/foms/erp-attachment-preview-open.js:237 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp-attachment-preview-open.js DOMContentLoaded | static/js/foms/erp-attachment-preview-open.js:256 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp-attachment-preview-open.js htmx:afterSwap | static/js/foms/erp-attachment-preview-open.js:262 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp-attachment-preview-open.js foms:main-content-swapped | static/js/foms/erp-attachment-preview-open.js:265 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js click | static/js/foms/lightbox.js:26, static/js/foms/lightbox.js:55, static/js/foms/lightbox.js:58, static/js/foms/lightbox.js:61, static/js/foms/lightbox.js:64, static/js/foms/lightbox.js:68 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js keydown | static/js/foms/lightbox.js:73 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js wheel | static/js/foms/lightbox.js:159 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js touchstart | static/js/foms/lightbox.js:178, static/js/foms/lightbox.js:228 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js touchmove | static/js/foms/lightbox.js:190 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js touchend | static/js/foms/lightbox.js:210, static/js/foms/lightbox.js:231 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js mousedown | static/js/foms/lightbox.js:214 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js mousemove | static/js/foms/lightbox.js:215 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js mouseup | static/js/foms/lightbox.js:216 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js dblclick | static/js/foms/lightbox.js:217 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js DOMContentLoaded | static/js/foms/lightbox.js:293 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js htmx:afterSwap | static/js/foms/lightbox.js:297 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile-detail-attachments.js click | static/js/foms/mobile-detail-attachments.js:78, static/js/foms/mobile-detail-attachments.js:131, static/js/foms/mobile-detail-attachments.js:141 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| mobile-detail-attachments.js DOMContentLoaded | static/js/foms/mobile-detail-attachments.js:158 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| mobile-detail-attachments.js htmx:afterSwap | static/js/foms/mobile-detail-attachments.js:164 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| mobile-detail-attachments.js foms:main-content-swapped | static/js/foms/mobile-detail-attachments.js:167 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| photo-capture.js click | static/js/foms/photo-capture.js:73, static/js/foms/photo-capture.js:81 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| photo-capture.js change | static/js/foms/photo-capture.js:84 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| photo-capture.js shown.bs.modal | static/js/foms/photo-capture.js:109 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| photo-capture.js DOMContentLoaded | static/js/foms/photo-capture.js:145 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp-dashboard-attachments.js click | static/js/orders/dashboard/erp-dashboard-attachments.js:218 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js beforeunload | static/js/orders/erp-order-shared.js:891 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js change | static/js/orders/erp-order-shared.js:1105, static/js/orders/erp-order-shared.js:1121, static/js/orders/erp-order-shared.js:1426, static/js/orders/erp-order-shared.js:1716, static/js/orders/erp-order-shared.js:2038, static/js/orders/erp-order-shared.js:2262, static/js/orders/erp-order-shared.js:2313, static/js/orders/erp-order-shared.js:2353, static/js/orders/erp-order-shared.js:3024, static/js/orders/erp-order-shared.js:3665, static/js/orders/erp-order-shared.js:3670, static/js/orders/erp-order-shared.js:3672, static/js/orders/erp-order-shared.js:3691, static/js/orders/erp-order-shared.js:3708, static/js/orders/erp-order-shared.js:3718, static/js/orders/erp-order-shared.js:3732, static/js/orders/erp-order-shared.js:3848, static/js/orders/erp-order-shared.js:3851, static/js/orders/erp-order-shared.js:3975, static/js/orders/erp-order-shared.js:4034, static/js/orders/erp-order-shared.js:4369, static/js/orders/erp-order-shared.js:6437, static/js/orders/erp-order-shared.js:6451, static/js/orders/erp-order-shared.js:6456 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js click | static/js/orders/erp-order-shared.js:1111, static/js/orders/erp-order-shared.js:2076, static/js/orders/erp-order-shared.js:2083, static/js/orders/erp-order-shared.js:2092, static/js/orders/erp-order-shared.js:2125, static/js/orders/erp-order-shared.js:2143, static/js/orders/erp-order-shared.js:3784, static/js/orders/erp-order-shared.js:3797, static/js/orders/erp-order-shared.js:3807, static/js/orders/erp-order-shared.js:3824, static/js/orders/erp-order-shared.js:3866, static/js/orders/erp-order-shared.js:3893, static/js/orders/erp-order-shared.js:3894, static/js/orders/erp-order-shared.js:3941, static/js/orders/erp-order-shared.js:4047, static/js/orders/erp-order-shared.js:4055, static/js/orders/erp-order-shared.js:4074, static/js/orders/erp-order-shared.js:4095, static/js/orders/erp-order-shared.js:4130, static/js/orders/erp-order-shared.js:4379, static/js/orders/erp-order-shared.js:5555, static/js/orders/erp-order-shared.js:5660, static/js/orders/erp-order-shared.js:5666, static/js/orders/erp-order-shared.js:5701, static/js/orders/erp-order-shared.js:6059, static/js/orders/erp-order-shared.js:6223, static/js/orders/erp-order-shared.js:6429, static/js/orders/erp-order-shared.js:6433, static/js/orders/erp-order-shared.js:6448, static/js/orders/erp-order-shared.js:6462, static/js/orders/erp-order-shared.js:6463, static/js/orders/erp-order-shared.js:6465, static/js/orders/erp-order-shared.js:6468, static/js/orders/erp-order-shared.js:6471, static/js/orders/erp-order-shared.js:6474, static/js/orders/erp-order-shared.js:6480 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js keydown | static/js/orders/erp-order-shared.js:1403, static/js/orders/erp-order-shared.js:3827, static/js/orders/erp-order-shared.js:6109, static/js/orders/erp-order-shared.js:6224 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js beforeinput | static/js/orders/erp-order-shared.js:1407 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js input | static/js/orders/erp-order-shared.js:1411, static/js/orders/erp-order-shared.js:1715, static/js/orders/erp-order-shared.js:2039, static/js/orders/erp-order-shared.js:2146, static/js/orders/erp-order-shared.js:2273, static/js/orders/erp-order-shared.js:3671, static/js/orders/erp-order-shared.js:3846, static/js/orders/erp-order-shared.js:4368, static/js/orders/erp-order-shared.js:6438 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js paste | static/js/orders/erp-order-shared.js:2049, static/js/orders/erp-order-shared.js:2100, static/js/orders/erp-order-shared.js:5674, static/js/orders/erp-order-shared.js:5700 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js DOMContentLoaded | static/js/orders/erp-order-shared.js:3584, static/js/orders/erp-order-shared.js:6791 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js hidden.bs.modal | static/js/orders/erp-order-shared.js:3820, static/js/orders/erp-order-shared.js:4119 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js blur | static/js/orders/erp-order-shared.js:3847, static/js/orders/erp-order-shared.js:5693 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js pointerdown | static/js/orders/erp-order-shared.js:3890 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js shown.bs.collapse | static/js/orders/erp-order-shared.js:3935 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js shown.bs.modal | static/js/orders/erp-order-shared.js:4114, static/js/orders/erp-order-shared.js:5655 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js shown.bs.tab | static/js/orders/erp-order-shared.js:4415, static/js/orders/erp-order-shared.js:6742 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js mousedown | static/js/orders/erp-order-shared.js:5659 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js focus | static/js/orders/erp-order-shared.js:5692 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js focusin | static/js/orders/erp-order-shared.js:5706 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js focusout | static/js/orders/erp-order-shared.js:5710 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js visibilitychange | static/js/orders/erp-order-shared.js:6701 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js foms:main-content-swapped | static/js/orders/erp-order-shared.js:6797 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-share.js click | static/js/orders/erp-share.js:654 |  | frontend/share/contract-page.ts, frontend/share/drawing-page.ts 등 3곳 | 화면 share_screens |
| share-contract.js load | static/js/orders/share-contract.js:120 |  | frontend/share/contract-capture.ts | 시험 contract-page.test |
| share-contract.js error | static/js/orders/share-contract.js:121, static/js/orders/share-contract.js:394 |  | frontend/share/contract-capture.ts, frontend/share/contract-page.ts 등 3곳 | 화면 share_screens |
| share-contract.js click | static/js/orders/share-contract.js:404 |  | frontend/share/contract-page.ts, frontend/share/drawing-page.ts 등 3곳 | 화면 share_screens |
| share-contract.js resize | static/js/orders/share-contract.js:436 |  | frontend/share/contract-page.ts | 화면 share_screens |
| share-contract.js DOMContentLoaded | static/js/orders/share-contract.js:440 |  | frontend/share/contract-page.ts, frontend/share/drawing-page.ts | 시험 contract-page.test |
| share-view.js error | static/js/orders/share-view.js:31 |  | frontend/share/contract-capture.ts, frontend/share/contract-page.ts 등 3곳 | 화면 share_screens |
| share-view.js click | static/js/orders/share-view.js:52, static/js/orders/share-view.js:116, static/js/orders/share-view.js:149 |  | frontend/share/contract-page.ts, frontend/share/drawing-page.ts 등 3곳 | 화면 share_screens |
| share-view.js pageshow | static/js/orders/share-view.js:68 |  | frontend/share/drawing-page.ts | 화면 share_screens |
| share-view.js DOMContentLoaded | static/js/orders/share-view.js:163 |  | frontend/share/contract-page.ts, frontend/share/drawing-page.ts | 시험 drawing-page.test |
| upload-progress.js progress | static/js/runtime/upload-progress.js:18 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| upload-progress.js load | static/js/runtime/upload-progress.js:25 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| upload-progress.js error | static/js/runtime/upload-progress.js:42 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| upload-progress.js timeout | static/js/runtime/upload-progress.js:46 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |

## JS 누르는 자리 (29)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| inspect-photo-open.js [data-insp-at] | static/js/common/inspect-photo-open.js:8 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| inspect-photo-open.js [data-insp-photos] | static/js/common/inspect-photo-open.js:8 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| attachment-preview-zoom.js .modal | static/js/foms/attachment-preview-zoom.js:275 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp-order-shared.js [data-erp-no-drawing-label] | static/js/orders/erp-order-shared.js:1795 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js .erp-spec-row | static/js/orders/erp-order-shared.js:2055, static/js/orders/erp-order-shared.js:2093, static/js/orders/erp-order-shared.js:2637 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js .erp-mobile-time-inline | static/js/orders/erp-order-shared.js:2242, static/js/orders/erp-order-shared.js:2248, static/js/orders/erp-order-shared.js:2253, static/js/orders/erp-order-shared.js:2264, static/js/orders/erp-order-shared.js:2269, static/js/orders/erp-order-shared.js:2291, static/js/orders/erp-order-shared.js:2298, static/js/orders/erp-order-shared.js:2304, static/js/orders/erp-order-shared.js:2315, static/js/orders/erp-order-shared.js:2320 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js .form-check | static/js/orders/erp-order-shared.js:3016 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js .erp-order-mobile-form | static/js/orders/erp-order-shared.js:3905 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js .erp-mobile-secnav-chip | static/js/orders/erp-order-shared.js:3942 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js .erp-item-row | static/js/orders/erp-order-shared.js:4799, static/js/orders/erp-order-shared.js:5602 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js [data-erp-attachment-paste-zone] | static/js/orders/erp-order-shared.js:5470 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js textarea,input,button,a,select,[data-bs-dismiss],[role="button"] | static/js/orders/erp-order-shared.js:5669 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js button,a,input,select,textarea | static/js/orders/erp-order-shared.js:5703 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js [data-erp-measure-day-close] | static/js/orders/erp-order-shared.js:6061 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js .card[data-order-id] | static/js/orders/erp-order-shared.js:6271 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-share.js .erp-share-open-btn:not([data-tmf-share-open]) | static/js/orders/erp-share.js:657 |  | frontend/share/send-modal.ts | 시험 send-modal.test |
| erp-share.js .erp-share-sms-self-btn | static/js/orders/erp-share.js:662 |  | frontend/share/send-modal.ts | 누르기 share_all |
| erp-share.js #erp-share-create-btn | static/js/orders/erp-share.js:668 |  | frontend/share/send-modal.ts (erp-share-create-btn) | 누르기 share_all |
| erp-share.js #erp-share-copy-btn | static/js/orders/erp-share.js:673 |  | frontend/share/send-modal.ts (erp-share-copy-btn) | 누르기 share_all |
| erp-share.js #erp-share-kakao-btn | static/js/orders/erp-share.js:678 |  | frontend/share/send-modal.ts (erp-share-kakao-btn) | 누르기 share_all |
| erp-share.js #erp-share-sms-btn | static/js/orders/erp-share.js:683 |  | frontend/share/send-modal.ts (erp-share-sms-btn) | 누르기 share_all |
| erp-share.js #erp-share-alimtalk-btn | static/js/orders/erp-share.js:688 |  | frontend/share/send-modal.ts (erp-share-alimtalk-btn) | 누르기 share_all |
| erp-share.js .erp-share-alimtalk-quick-btn | static/js/orders/erp-share.js:693 |  | frontend/share/send-modal.ts | 누르기 share_all |
| erp-share.js [data-share-history] | static/js/orders/erp-share.js:699 |  | frontend/share/send-modal.ts | 시험 send-modal.test |
| erp-share.js [data-share-history-open] | static/js/orders/erp-share.js:705 |  | frontend/share/send-modal.ts | 시험 send-modal.test |
| erp-share.js [data-share-revoke] | static/js/orders/erp-share.js:713 |  | frontend/share/send-modal.ts | 시험 send-modal.test |
| share-contract.js [data-share-copy] | static/js/orders/share-contract.js:405 |  | frontend/share/contract-page.ts | 누르기 share_all, 화면 share_screens |
| share-contract.js [data-share-contract-save] | static/js/orders/share-contract.js:411 |  | frontend/share/contract-page.ts | 누르기 share_all, 화면 share_screens |
| share-contract.js [data-share-print] | static/js/orders/share-contract.js:417 |  | frontend/share/contract-page.ts | 누르기 share_all, 화면 share_screens |

## 화면 요소 (235)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| inspect-photo-viewer.js <button> class= | static/js/common/inspect-photo-viewer.js:17 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| inspect-photo-viewer.js <div> aria-label=검수 사진 크게 보기 검수 사진 크게 보기 | static/js/common/inspect-photo-viewer.js:78 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| inspect-photo-viewer.js <span> aria-label=검수 사진 검수 사진 | static/js/common/inspect-photo-viewer.js:82 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp-attachment-preview-open.js <a> href= + escapeHtml(downloadUrl) + ' + ' | static/js/foms/erp-attachment-preview-open.js:111 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js <button> aria-label=닫기 &times; | static/js/foms/lightbox.js:39 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js <button> aria-label=이전 &lsaquo; | static/js/foms/lightbox.js:40 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js <button> aria-label=다음 &rsaquo; | static/js/foms/lightbox.js:41 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js <button> data-action=rotate ↻ | static/js/foms/lightbox.js:44 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js <a> data-action=download ↓ | static/js/foms/lightbox.js:45 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js <div> data-foms-lightbox-gallery | static/js/foms/lightbox.js:270 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp-dashboard-attachments.js <a> href=${escapeHtml(viewUrl)} 파일 열기 | static/js/orders/dashboard/erp-dashboard-attachments.js:187 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-dashboard-attachments.js <button> data-role=${escapeHtml(role)} | static/js/orders/dashboard/erp-dashboard-attachments.js:245 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <textarea> data-erp=${name} ${escapedValue} | static/js/orders/erp-order-shared.js:1748 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <textarea> data-erp=${field} ${v} | static/js/orders/erp-order-shared.js:1757 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <textarea> data-erp=spec_width ${w} | static/js/orders/erp-order-shared.js:1862 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <input> data-erp=spec_width `; const specDField = isMobileForm ? ` | static/js/orders/erp-order-shared.js:1863 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <textarea> data-erp=spec_depth ${d} | static/js/orders/erp-order-shared.js:1865 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <input> data-erp=spec_depth `; const specHField = isMobileForm ? ` | static/js/orders/erp-order-shared.js:1866 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <textarea> data-erp=spec_height ${h} | static/js/orders/erp-order-shared.js:1868 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <input> data-erp=spec_height `; return ` | static/js/orders/erp-order-shared.js:1869 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=btn btn-sm btn-outline-secondary erp-remove-spec-row-btn | static/js/orders/erp-order-shared.js:1874 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=erp-item-head-toggle | static/js/orders/erp-order-shared.js:1927 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=btn btn-sm btn-outline-danger erp-remove-item-btn | static/js/orders/erp-order-shared.js:1932, static/js/orders/erp-order-shared.js:1938 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <input> data-erp=${key} `; const itemScheduleFieldsHtml = isMobi | static/js/orders/erp-order-shared.js:1945 | type=text | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <textarea> data-erp=product_name ${escapeHtml(productName)} | static/js/orders/erp-order-shared.js:1966 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <input> data-erp=product_name `; // 도면 없음(운임 · 철거비 · 외부 시공처럼 도면이 필요 없는 | static/js/orders/erp-order-shared.js:1967 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <input> data-erp=no_drawing `; const productNameHeadHtml = isMobileF | static/js/orders/erp-order-shared.js:1969 | type=checkbox | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=btn btn-sm btn-outline-primary mt-1 erp-add-spec-row-btn | static/js/orders/erp-order-shared.js:1989 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <input> data-erp=price | static/js/orders/erp-order-shared.js:1994 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <textarea> data-erp=extra_input ${escapeHtml(extraInput)} | static/js/orders/erp-order-shared.js:1999 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <input> data-foms-no-capture | static/js/orders/erp-order-shared.js:2008 | type=file onchange=erpUploadItemAttachmentsPromptless(this) | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=btn btn-sm btn-outline-primary | static/js/orders/erp-order-shared.js:2009 | type=button onclick=this.previousElementSibling.click() | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <form> class= 조상이 없어 같은 // name이 문서 전체로 스코프되고, 파싱 중 두 | static/js/orders/erp-order-shared.js:3978 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> data-erp-attachment-id=${escapeHtml(String(a.id))} ${erpBuildAttachmentMediaTile(a)} | static/js/orders/erp-order-shared.js:4552 | type=button onclick=erpOpenAttachmentPreview('${a.id}') | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> data-dw-remove-one 빼기 | static/js/orders/erp-order-shared.js:4564, static/js/orders/erp-order-shared.js:4992 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=btn btn-light border p-0 ${name} | static/js/orders/erp-order-shared.js:4869, static/js/orders/erp-order-shared.js:4874 | type=button onclick=erpOpenAttachmentPreview('${a.id}') | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <img> class= ` : ` | static/js/orders/erp-order-shared.js:4872 | onclick=erpOpenAttachmentPreview('${a.id}') | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=btn btn-sm btn-outline-secondary 공통으로 이동 | static/js/orders/erp-order-shared.js:4881 | type=button onclick=erpLinkAttachmentToItem('${a.id}', '') | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=btn btn-sm btn-outline-danger 삭제(공통 첨부에서도 제거) | static/js/orders/erp-order-shared.js:4886 | type=button onclick=erpDeleteAttachment('${a.id}') | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <img> class=img-fluid rounded ` : ` | static/js/orders/erp-order-shared.js:4955 | onclick=erpOpenAttachmentPreview('${a.id}') | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <select> class=form-select form-select-sm ${erpBuildAttachmentItemOptions(a.item_i | static/js/orders/erp-order-shared.js:4975 | onchange=erpLinkAttachmentToItem('${a.id}', this.value) | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=btn btn-outline-secondary 미리보기 | static/js/orders/erp-order-shared.js:4983 | type=button onclick=erpOpenAttachmentPreview('${a.id}') | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <a> href=${downloadUrl} 다운로드 | static/js/orders/erp-order-shared.js:4987 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=btn btn-outline-danger 삭제 | static/js/orders/erp-order-shared.js:4996 | type=button onclick=erpDeleteAttachment('${a.id}') | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <a> href=${downloadUrl} | static/js/orders/erp-order-shared.js:5204 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> data-idx=${idx} 삭제 | static/js/orders/erp-order-shared.js:5550 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> data-erp-measure-day-close=1 닫기 | static/js/orders/erp-order-shared.js:6054 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <div> class=erp-scheduler-panel-row '; html += ' | static/js/orders/erp-order-shared.js:6142 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <span> data-erp-as-main-names | static/js/orders/erp-order-shared.js:550 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <div> data-erp-workers-lock 품목마다 다르게 정한 주문이에요. 출고표에서 고쳐 주세요 | static/js/orders/erp-order-shared.js:581 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <input> class= | static/js/orders/erp-order-shared.js:1411, static/js/orders/erp-order-shared.js:1715, static/js/orders/erp-order-shared.js:2039, static/js/orders/erp-order-shared.js:2063, static/js/orders/erp-order-shared.js:2122, static/js/orders/erp-order-shared.js:2146, static/js/orders/erp-order-shared.js:2273, static/js/orders/erp-order-shared.js:3671, static/js/orders/erp-order-shared.js:3725, static/js/orders/erp-order-shared.js:3741, static/js/orders/erp-order-shared.js:3846, static/js/orders/erp-order-shared.js:4368, static/js/orders/erp-order-shared.js:6438 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js <button> class=list-group-item list-group-item-action | static/js/orders/erp-order-shared.js:3776 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-share.js <button> data-share-revoke= + item.share_id + 회수 | static/js/orders/erp-share.js:134 | type=button | frontend/share/send-list.ts, frontend/share/send-modal.ts | 시험 send-modal.test |
| erp-share.js <button> data-share-history= + item.share_id + 고객이 본 내용 | static/js/orders/erp-share.js:139 | type=button | frontend/share/send-list.ts, frontend/share/send-modal.ts | 시험 send-modal.test |
| erp-share.js <button> data-share-history-open= + row.snapshot_id + 그때 화면 보기 | static/js/orders/erp-share.js:169 | type=button | frontend/share/send-list.ts, frontend/share/send-modal.ts | 시험 send-modal.test |
| erp-share.js <form> class= 조상이 없어 같은 name 이 문서 전체 * 한 묶음이 되고, 파싱 중 | static/js/orders/erp-share.js:621 |  | 없앰: 옛 설명글에 적힌 글자라 화면에 나오지 않음 | 코드를 읽어 확인 |
| share-contract.js <a> class= ` 의 href 로 지원하지 않아(WebKit 216918) 클릭해도 아 | static/js/orders/share-contract.js:158 |  | 없앰: 옛 설명글에 적힌 글자라 화면에 나오지 않음 | 코드를 읽어 확인 |
| share-contract.js <a> class= 로 저장이 실제로 되는 환경인가. */ function downloadS | static/js/orders/share-contract.js:194 |  | 없앰: 옛 설명글에 적힌 글자라 화면에 나오지 않음 | 코드를 읽어 확인 |
| share-contract.js <a> class= | static/js/orders/share-contract.js:196 |  | frontend/share/contract-save.ts (createElement) | 시험 contract-page.test |
| share-contract.js <a> class= 만드는 중… | static/js/orders/share-contract.js:224 |  | frontend/share/contract-save.ts (createElement) | 시험 contract-page.test |
| share-contract.js <textarea> class= | static/js/orders/share-contract.js:303 |  | frontend/share/contract-page.ts (createElement) | 시험 contract-page.test |
| share-view.js <a> class= 저장도 시도한다. */ (function () { 'use strict' | static/js/orders/share-view.js:13 |  | 없앰: 옛 설명글에 적힌 글자라 화면에 나오지 않음 | 코드를 읽어 확인 |
| share-view.js <button> class= 의 **형제**라 지금 배선에서는 lightbox 로 이벤트가 // 새지 | static/js/orders/share-view.js:144 |  | 없앰: 옛 설명글에 적힌 글자라 화면에 나오지 않음 | 코드를 읽어 확인 |
| share-view.js <a> data-share-sheet-label | static/js/orders/share-view.js:104 |  | frontend/share/drawing-page.ts | 화면 share_screens |
| save-image.js <a> class= | static/js/runtime/save-image.js:30 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| storage_dashboard.html <a> href={{ url_for('order_pages.add_order') }} | templates/admin/storage_dashboard.html:33 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| storage_dashboard.html <form> action={{ url_for('storage_dashboard.storage_dashboard') }} | templates/admin/storage_dashboard.html:43 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| storage_dashboard.html <input> name=search_query | templates/admin/storage_dashboard.html:44 | type=text | 뺌: 주문 몫 | 그 구역에서 확인 |
| storage_dashboard.html <button> class=btn btn-primary | templates/admin/storage_dashboard.html:45 | type=submit | 뺌: 주문 몫 | 그 구역에서 확인 |
| storage_dashboard.html <a> href=/?is_cabinet=true | templates/admin/storage_dashboard.html:58, templates/admin/storage_dashboard.html:134, templates/admin/storage_dashboard.html:221 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| storage_dashboard.html <textarea> data-order-id={{ order.id }} {{ order.regional_memo or '' }} | templates/admin/storage_dashboard.html:80, templates/admin/storage_dashboard.html:159, templates/admin/storage_dashboard.html:243 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| storage_dashboard.html <button> class=btn btn-sm btn-outline-info 도면 보기 | templates/admin/storage_dashboard.html:88, templates/admin/storage_dashboard.html:167, templates/admin/storage_dashboard.html:251 | onclick=openBlueprintViewer({{ order.id }}) | 뺌: 주문 몫 | 그 구역에서 확인 |
| storage_dashboard.html <select> data-order-id={{ order.id }} | templates/admin/storage_dashboard.html:97, templates/admin/storage_dashboard.html:185, templates/admin/storage_dashboard.html:260 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| storage_dashboard.html <input> data-order-id={{ order.id }} | templates/admin/storage_dashboard.html:105, templates/admin/storage_dashboard.html:177, templates/admin/storage_dashboard.html:193, templates/admin/storage_dashboard.html:268 | type=date | 뺌: 주문 몫 | 그 구역에서 확인 |
| storage_dashboard.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id, return_to='storage_dashboard') }} 수정 | templates/admin/storage_dashboard.html:110, templates/admin/storage_dashboard.html:198, templates/admin/storage_dashboard.html:273 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp_share_modal.html <button> data-bs-dismiss=modal 닫기 | templates/orders/partials/erp_share_modal.html:12, templates/orders/partials/erp_share_modal.html:67 | type=button | templates/share/send_modal.html | 누르기 share_all |
| erp_share_modal.html <input> id=erp-share-kind-drawing | templates/orders/partials/erp_share_modal.html:19 | type=radio | templates/share/send_modal.html | 누르기 share_all |
| erp_share_modal.html <input> id=erp-share-kind-estimate | templates/orders/partials/erp_share_modal.html:24 | type=radio | templates/share/send_modal.html | 누르기 share_all |
| erp_share_modal.html <button> id=erp-share-create-btn | templates/orders/partials/erp_share_modal.html:29 | type=button | templates/share/send_modal.html | 누르기 share_all |
| erp_share_modal.html <input> id=erp-share-url | templates/orders/partials/erp_share_modal.html:34 | type=text | templates/share/send_modal.html | 누르기 share_all |
| erp_share_modal.html <button> id=erp-share-copy-btn 공유 주소를 클립보드에 복사합니다 | templates/orders/partials/erp_share_modal.html:38 | type=button | templates/share/send_modal.html | 누르기 share_all |
| erp_share_modal.html <button> id=erp-share-kakao-btn 카카오톡으로 열람 링크를 공유합니다 | templates/orders/partials/erp_share_modal.html:42 | type=button | templates/share/send_modal.html | 누르기 share_all |
| erp_share_modal.html <button> id=erp-share-sms-btn 고객 휴대폰으로 열람 링크를 문자(LMS)로 보냅니다 | templates/orders/partials/erp_share_modal.html:46 | type=button | templates/share/send_modal.html | 누르기 share_all |
| erp_share_modal.html <button> id=erp-share-alimtalk-btn 고객 휴대폰으로 알림톡을 보냅니다 (실패 시 자동으로 문자 대체발송) | templates/orders/partials/erp_share_modal.html:51 | type=button | templates/share/send_modal.html | 누르기 share_all |
| erp_mobile_bottom_nav.html <a> data-foms-nav-id={{ item.id }} | templates/partials/shared/erp_mobile_bottom_nav.html:3 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_bottom_nav.html <a> href={{ url_for('wdcalculator.wdcalculator') }} aria-label=가구 견적 계산기 가구 견적 계산기 | templates/partials/shared/erp_mobile_bottom_nav.html:14 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_bottom_nav.html <button> data-bs-toggle=offcanvas 더보기 메뉴 | templates/partials/shared/erp_mobile_bottom_nav.html:21 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <button> data-bs-dismiss=offcanvas 닫기 | templates/partials/shared/erp_mobile_menu_drawer.html:11 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <a> href={{ item.href }} | templates/partials/shared/erp_mobile_menu_drawer.html:17 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <a> href={{ url_for('admin.naver_ingest_triage') }} | templates/partials/shared/erp_mobile_menu_drawer.html:30 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <a> href={{ url_for('admin.naver_ingest_triage', tab='all') }} | templates/partials/shared/erp_mobile_menu_drawer.html:41 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <a> data-foms-dayoff-open | templates/partials/shared/erp_mobile_menu_drawer.html:50 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <a> href={{ url_for('auth.profile') }} | templates/partials/shared/erp_mobile_menu_drawer.html:60 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <a> href={{ url_for('notices_web.notice_list') }} | templates/partials/shared/erp_mobile_menu_drawer.html:64 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <a> data-foms-nav-brain | templates/partials/shared/erp_mobile_menu_drawer.html:70 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <a> href={{ url_for('admin.admin') }} | templates/partials/shared/erp_mobile_menu_drawer.html:75 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <form> action={{ url_for('auth.switch_back') }} | templates/partials/shared/erp_mobile_menu_drawer.html:80 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <input> name=csrf_token | templates/partials/shared/erp_mobile_menu_drawer.html:81, templates/partials/shared/erp_mobile_menu_drawer.html:88 | type=hidden | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <button> class=erp-mobile-menu-drawer__account-link | templates/partials/shared/erp_mobile_menu_drawer.html:82 | type=submit | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <form> action={{ url_for('auth.logout') }} | templates/partials/shared/erp_mobile_menu_drawer.html:87 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_menu_drawer.html <button> class=erp-mobile-menu-drawer__account-link erp-mobile-menu-drawer__account-link--danger | templates/partials/shared/erp_mobile_menu_drawer.html:89 | type=submit | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_order_timeline_sheet.html <button> data-bs-dismiss=offcanvas {{ T('닫기') if T is defined else '닫기' }} | templates/partials/shared/erp_mobile_order_timeline_sheet.html:9 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> href={{ url_for('erp_production_page.erp_production_home', tab='defects') }} 불량 | templates/partials/shared/erp_mobile_queue_card_v2.html:48 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> data-graft-slot={{ order.id }} | templates/partials/shared/erp_mobile_queue_card_v2.html:73 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <button> data-foms-tl-open={{ order.id }} 주문 진행 타임라인 열기 | templates/partials/shared/erp_mobile_queue_card_v2.html:79 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <span> data-foms-erp-attachment-preview-more=+{{ _more_n }} +{{ _more_n }} | templates/partials/shared/erp_mobile_queue_card_v2.html:141, templates/partials/shared/erp_mobile_queue_card_v2.html:169 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> data-queue-card-map-link {{ order.address }} | templates/partials/shared/erp_mobile_queue_card_v2.html:187 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> data-queue-card-call-link {{ order.phone }} | templates/partials/shared/erp_mobile_queue_card_v2.html:196 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> data-queue-card-call-link {{ (order¦manager_label) or '-' }} | templates/partials/shared/erp_mobile_queue_card_v2.html:223 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> href={{ order.risk_cta.href }} aria-label={{ order.risk_cta.label }} {{ order.risk_cta.label }} | templates/partials/shared/erp_mobile_queue_card_v2.html:269 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <button> data-order-id={{ order.id }} | templates/partials/shared/erp_mobile_queue_card_v2.html:283 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <button> data-order-id={{ order.id }} {{ quest.approve_label }} | templates/partials/shared/erp_mobile_queue_card_v2.html:294 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> href={{ detail_href }}#foms-detail-quest aria-label={{ quest.approve_label }} {{ quest.approve_label }} | templates/partials/shared/erp_mobile_queue_card_v2.html:305 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=order.id) }} aria-label={{ order.board_state.link_label if board_drawing_open else '도면 창구 열기' }} {{ order.board_state.link_label if board | templates/partials/shared/erp_mobile_queue_card_v2.html:312 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <button> data-order-id={{ order.id }} {{ quest.retransition_label }} | templates/partials/shared/erp_mobile_queue_card_v2.html:323 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> href={{ detail_href }} 상세 | templates/partials/shared/erp_mobile_queue_card_v2.html:339 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id, open='erp-order', return_to=edit_return_to) }}{{ url_for('order_edit.edit_order', order_id=order.id, open='erp-order') }} aria-label={{ edit_label }} {{ edit_label }} | templates/partials/shared/erp_mobile_queue_card_v2.html:346 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html <a> href=tel:{{ safe_phone }} 전화 | templates/partials/shared/erp_mobile_queue_card_v2.html:353 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_shell_header.html <button> data-foms-shell-back 뒤로 가기 | templates/partials/shared/erp_mobile_shell_header.html:9 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_shell_header.html <button> data-bs-toggle=offcanvas ERP 메뉴 열기 | templates/partials/shared/erp_mobile_shell_header.html:18 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_shell_header.html <button> data-foms-partner-open 협력사 주문 필터 | templates/partials/shared/erp_mobile_shell_header.html:33 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_shell_header.html <button> data-foms-urgent-open 긴급 호출 | templates/partials/shared/erp_mobile_shell_header.html:45 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_shell_header.html <a> data-foms-mytasks-toggle 내 작업만 보기 | templates/partials/shared/erp_mobile_shell_header.html:55 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_shell_header.html <button> data-foms-search-open 통합 검색 | templates/partials/shared/erp_mobile_shell_header.html:66 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_shell_header.html <button> data-foms-notif-open 알림 | templates/partials/shared/erp_mobile_shell_header.html:73 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_shell_header.html <button> data-foms-more-open 더보기 | templates/partials/shared/erp_mobile_shell_header.html:86 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_sub_nav.html <a> data-foms-erp-fast-tab=1 | templates/partials/shared/erp_sub_nav.html:9, templates/partials/shared/erp_sub_nav.html:22, templates/partials/shared/erp_sub_nav.html:30, templates/partials/shared/erp_sub_nav.html:54, templates/partials/shared/erp_sub_nav.html:62 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_sub_nav.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_dashboard') }} | templates/partials/shared/erp_sub_nav.html:38 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_sub_nav.html <a> href={{ production_nav_href() }} | templates/partials/shared/erp_sub_nav.html:47 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_sub_nav.html <a> href={{ url_for('erp_construction_page.erp_construction_dashboard') }} | templates/partials/shared/erp_sub_nav.html:70 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_sub_nav.html <a> href={{ url_for('erp_completion_page.erp_completion_dashboard') }} | templates/partials/shared/erp_sub_nav.html:77 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_sub_nav.html <a> href={{ url_for('erp_settlement_page.erp_settlement_dashboard') }} | templates/partials/shared/erp_sub_nav.html:86 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_sub_nav.html <a> href={{ url_for('erp_partner_statements_page.erp_partner_statements') }} | templates/partials/shared/erp_sub_nav.html:94 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_sub_nav.html <a> href={{ url_for('erp_history.history_dashboard') }} | templates/partials/shared/erp_sub_nav.html:101 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_attachment_preview_modal.html <button> data-bs-dismiss=modal 닫기 | templates/partials/shared/foms_attachment_preview_modal.html:7 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_attachment_preview_modal.html <select> id=erp-attachment-preview-item-select 첨부 제품 연결 | templates/partials/shared/foms_attachment_preview_modal.html:13 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_attachment_preview_modal.html <button> id=erp-attachment-preview-unlink 공통 첨부로 이동 | templates/partials/shared/foms_attachment_preview_modal.html:14 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_attachment_preview_modal.html <a> id=erp-attachment-preview-download 다운로드 | templates/partials/shared/foms_attachment_preview_modal.html:18 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_attachment_preview_modal.html <button> id=erp-attachment-preview-delete 삭제 | templates/partials/shared/foms_attachment_preview_modal.html:22 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_attachment_preview_modal.html <button> data-bs-dismiss=modal | templates/partials/shared/foms_attachment_preview_modal.html:26 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_density_toggle.html <button> data-density=40 40 | templates/partials/shared/foms_density_toggle.html:9 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_density_toggle.html <button> data-density=48 48 | templates/partials/shared/foms_density_toggle.html:10 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_density_toggle.html <button> data-density=56 56 | templates/partials/shared/foms_density_toggle.html:11 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_font_scale_control.html <button> data-foms-fs-step=-1 − | templates/partials/shared/foms_font_scale_control.html:6 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_font_scale_control.html <button> data-foms-fs-reset 100% | templates/partials/shared/foms_font_scale_control.html:7 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_font_scale_control.html <button> data-foms-fs-step=1 + | templates/partials/shared/foms_font_scale_control.html:8 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_master_list.html <a> data-foms-master-card | templates/partials/shared/foms_master_list.html:8 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_reason_sheet.html <button> data-foms-reason-close {{ T('닫기') }} | templates/partials/shared/foms_reason_sheet.html:17 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_reason_sheet.html <textarea> data-foms-reason-detail | templates/partials/shared/foms_reason_sheet.html:34 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_reason_sheet.html <button> data-foms-reason-close {{ T('닫기') if prod_lang() == 'en' else ' | templates/partials/shared/foms_reason_sheet.html:44 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_reason_sheet.html <button> data-foms-reason-submit {{ T('확인') }} | templates/partials/shared/foms_reason_sheet.html:47 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <dialog> id=foms-search-overlay | templates/partials/shared/foms_search_overlay.html:2 |  | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <button> data-foms-search-close 닫기 | templates/partials/shared/foms_search_overlay.html:4 | type=button | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <input> id=foms-search-input | templates/partials/shared/foms_search_overlay.html:9 | type=search | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <input> id=foms-search-group | templates/partials/shared/foms_search_overlay.html:25 | type=hidden | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <button> data-foms-search-clear 지우기 | templates/partials/shared/foms_search_overlay.html:27 | type=button | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <button> data-group=all 전체 | templates/partials/shared/foms_search_overlay.html:33 | type=button | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <button> data-group=customer 고객 | templates/partials/shared/foms_search_overlay.html:34 | type=button | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <button> data-group=order 주문 | templates/partials/shared/foms_search_overlay.html:35 | type=button | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <button> data-group=drawing 도면 | templates/partials/shared/foms_search_overlay.html:36 | type=button | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_overlay.html <button> data-foms-qr-scan-open | templates/partials/shared/foms_search_overlay.html:41 | type=button | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_results_partial.html <a> data-search-result | templates/partials/shared/foms_search_results_partial.html:5 |  | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_search_results_partial.html <a> data-foms-erp-no-shell=1 | templates/partials/shared/foms_search_results_partial.html:53 |  | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| foms_side_tab.html <a> href={{ item.href }} {{ item.label }} | templates/partials/shared/foms_side_tab.html:5 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_tablet_rail.html <a> data-foms-rail-match={{ item.match }} {{ item.label }} | templates/partials/shared/foms_tablet_rail.html:29 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_tablet_rail.html <a> data-graft-badge=tablet 회사 지식 | templates/partials/shared/foms_tablet_rail.html:46 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_tablet_rail.html <button> data-foms-notif-open 알림 | templates/partials/shared/foms_tablet_rail.html:53 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_tablet_rail.html <a> href={{ url_for('auth.profile') }} aria-label=내 정보 {{ (current_user.name or '?')[:2] }} | templates/partials/shared/foms_tablet_rail.html:69 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_theme_toggle.html <button> data-foms-theme-option=light 라이트 | templates/partials/shared/foms_theme_toggle.html:4 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_theme_toggle.html <button> data-foms-theme-option=dark 다크 | templates/partials/shared/foms_theme_toggle.html:7 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_theme_toggle.html <button> data-foms-theme-option=system 시스템 | templates/partials/shared/foms_theme_toggle.html:10 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_ui_zoom_control.html <button> data-foms-ui-zoom-step=-1 − | templates/partials/shared/foms_ui_zoom_control.html:7 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_ui_zoom_control.html <button> data-foms-ui-zoom-reset 100% | templates/partials/shared/foms_ui_zoom_control.html:8 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_ui_zoom_control.html <button> data-foms-ui-zoom-step=1 + | templates/partials/shared/foms_ui_zoom_control.html:9 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_flash.html <button> data-bs-dismiss=alert Close | templates/partials/shared/layout_flash.html:9 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href=#main-content 본문 바로가기 | templates/partials/shared/layout_nav.html:2 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <button> data-foms-urgent-open 긴급 호출 | templates/partials/shared/layout_nav.html:13 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <button> id=global-mine-only-btn 내 할 일만 보기 토글 | templates/partials/shared/layout_nav.html:22 | onclick=toggleGlobalMineOnly() | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <button> id=global-partner-filter-btn 협력사 주문 필터: {{ partner_menu.label }} | templates/partials/shared/layout_nav.html:32 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> data-foms-erp-no-shell {{ choice.name }} | templates/partials/shared/layout_nav.html:41 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('brain_web.index', tab='inbox') }} aria-label=회사 지식 승인 대기 회사 지식 승인 대기 | templates/partials/shared/layout_nav.html:52 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <button> id=global-notification-btn 알림 | templates/partials/shared/layout_nav.html:55 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <button> id=userDropdown | templates/partials/shared/layout_nav.html:76 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('auth.profile') }} | templates/partials/shared/layout_nav.html:81 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('admin.change_logs') }} | templates/partials/shared/layout_nav.html:84 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('notices_web.notice_list') }} | templates/partials/shared/layout_nav.html:87 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> data-foms-nav-brain | templates/partials/shared/layout_nav.html:93 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <form> action={{ url_for('auth.switch_back') }} | templates/partials/shared/layout_nav.html:98 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <input> name=csrf_token | templates/partials/shared/layout_nav.html:99, templates/partials/shared/layout_nav.html:143, templates/partials/shared/layout_nav.html:155 | type=hidden | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <button> class=dropdown-item | templates/partials/shared/layout_nav.html:100, templates/partials/shared/layout_nav.html:156 | type=submit | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('auth.user_list') }} | templates/partials/shared/layout_nav.html:109 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('admin.security_logs') }} | templates/partials/shared/layout_nav.html:112 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('admin.file_access_logs') }} | templates/partials/shared/layout_nav.html:115 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('admin.alimtalk_failures') }} | templates/partials/shared/layout_nav.html:118 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('admin.sent_unregistered_drafts') }} | templates/partials/shared/layout_nav.html:121 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('admin.naver_ingest_triage') }} | templates/partials/shared/layout_nav.html:129 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <form> action={{ url_for('auth.switch_user', target_user_id=u.id) }} | templates/partials/shared/layout_nav.html:142 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <button> class=dropdown-item {{ u.name }} ({{ u.username }}) | templates/partials/shared/layout_nav.html:144 | type=submit | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <form> action={{ url_for('auth.logout') }} | templates/partials/shared/layout_nav.html:154 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('auth.login') }} 로그인 | templates/partials/shared/layout_nav.html:165 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('auth.register') }} 회원가입 | templates/partials/shared/layout_nav.html:166 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <button> data-bs-toggle=collapse | templates/partials/shared/layout_nav.html:175 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ item.url }} | templates/partials/shared/layout_nav.html:199 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('admin.admin') }} | templates/partials/shared/layout_nav.html:205 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('erp_dashboard.erp_dashboard') }} | templates/partials/shared/layout_nav.html:215 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_nav.html <a> href={{ url_for('wdcalculator.wdcalculator') }} | templates/partials/shared/layout_nav.html:220 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_scripts.html <button> data-bs-dismiss=modal Close | templates/partials/shared/layout_scripts.html:14 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_scripts.html <button> id=blueprint-download-btn | templates/partials/shared/layout_scripts.html:23 | type=button onclick=downloadBlueprint() | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_scripts.html <button> data-bs-dismiss=modal | templates/partials/shared/layout_scripts.html:27 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_scripts.html <a> id=global-viewer-download 다운로드 | templates/partials/shared/layout_scripts.html:38 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_scripts.html <button> id=global-viewer-close 닫기 | templates/partials/shared/layout_scripts.html:42 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_scripts.html <button> id=global-viewer-prev 이전 | templates/partials/shared/layout_scripts.html:45 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| layout_scripts.html <button> id=global-viewer-next 다음 | templates/partials/shared/layout_scripts.html:48 | type=button | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href={{ base_url }}?{{ _qp }}page={{ page - 1 if page > 1 else 1 }} aria-label=이전 페이지 ‹ | templates/partials/shared/mobile_queue_pager.html:24 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href={{ base_url }}?{{ _qp }}page=1 1 | templates/partials/shared/mobile_queue_pager.html:28 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href={{ base_url }}?{{ _qp }}page={{ p }} {{ p }} | templates/partials/shared/mobile_queue_pager.html:32 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href={{ base_url }}?{{ _qp }}page={{ total_pages }} {{ total_pages }} | templates/partials/shared/mobile_queue_pager.html:37 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href={{ base_url }}?{{ _qp }}page={{ page + 1 if page < total_pages else total_pages }} aria-label=다음 페이지 › | templates/partials/shared/mobile_queue_pager.html:39 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href=?{{ _relative_page_query(page - 1 if page > 1 else 1) }} aria-label=이전 페이지 ‹ | templates/partials/shared/mobile_queue_pager.html:51 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href=?{{ _relative_page_query(1) }} 1 | templates/partials/shared/mobile_queue_pager.html:55 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href=?{{ _relative_page_query(p) }} {{ p }} | templates/partials/shared/mobile_queue_pager.html:59 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href=?{{ _relative_page_query(total_pages) }} {{ total_pages }} | templates/partials/shared/mobile_queue_pager.html:64 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile_queue_pager.html <a> href=?{{ _relative_page_query(page + 1 if page < total_pages else total_pages) }} aria-label=다음 페이지 › | templates/partials/shared/mobile_queue_pager.html:66 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| status_select_options.html <button> data-order-id={{ order_id }} 이 주문을 완료 상태로 변경합니다 | templates/partials/shared/status_select_options.html:56, templates/partials/shared/status_select_options.html:65 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| status_select_options.html <button> data-order-id={{ order_id }} {{ cta.blocked_reason }} | templates/partials/shared/status_select_options.html:73, templates/partials/shared/status_select_options.html:141 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| status_select_options.html <a> href={{ cta.blocked_href }} {{ cta.blocked_link_label¦default('승인하러 | templates/partials/shared/status_select_options.html:80 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| status_select_options.html <button> data-order-id={{ order_id }} AS를 완료 처리합니다 (AS 대시보드 완료 탭으로 이동) | templates/partials/shared/status_select_options.html:100 | type=button | 뺌: 주문 몫 | 그 구역에서 확인 |
| status_select_options.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=order_id) }} 이 주문의 도면 작업실로 이동합니다 | templates/partials/shared/status_select_options.html:157 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| urgent_call.html <button> data-bs-dismiss=modal 닫기 | templates/partials/shared/urgent_call.html:11 | type=button | 뺌: 알림 몫 | 그 구역에서 확인 |
| urgent_call.html <button> data-foms-urgent-order-clear 주문 빼기 | templates/partials/shared/urgent_call.html:18 | type=button | 뺌: 알림 몫 | 그 구역에서 확인 |
| urgent_call.html <button> data-foms-urgent-order-add | templates/partials/shared/urgent_call.html:22 | type=button | 뺌: 알림 몫 | 그 구역에서 확인 |
| urgent_call.html <input> data-foms-urgent-order-q 주문 찾기 | templates/partials/shared/urgent_call.html:28 | type=search | 뺌: 알림 몫 | 그 구역에서 확인 |
| urgent_call.html <button> data-foms-urgent-sound-test 긴급 사이렌 소리 켜기·시험 | templates/partials/shared/urgent_call.html:38 | type=button | 뺌: 알림 몫 | 그 구역에서 확인 |
| urgent_call.html <textarea> id=foms-urgent-message | templates/partials/shared/urgent_call.html:41 |  | 뺌: 알림 몫 | 그 구역에서 확인 |
| urgent_call.html <button> data-foms-urgent-send 받을 사람을 골라 주세요 | templates/partials/shared/urgent_call.html:46 | type=button | 뺌: 알림 몫 | 그 구역에서 확인 |

## JS 붙이는 표지 (35)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| erp-attachment-preview-open.js data-foms-erp-attachment-preview-bound | static/js/foms/erp-attachment-preview-open.js:181, static/js/foms/erp-attachment-preview-open.js:219 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js data-foms-lightbox-gallery | static/js/foms/lightbox.js:272 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| lightbox.js data-foms-lightbox-src | static/js/foms/lightbox.js:274 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| mobile-detail-attachments.js data-foms-attachment-preview-bound | static/js/foms/mobile-detail-attachments.js:77 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| mobile-detail-attachments.js data-foms-mobile-attach-panel-bound | static/js/foms/mobile-detail-attachments.js:127 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-dashboard-attachments.js data-focus-key | static/js/orders/dashboard/erp-dashboard-attachments.js:195 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-as-owners | static/js/orders/erp-order-shared.js:539 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-as-main-names | static/js/orders/erp-order-shared.js:551 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-as-history | static/js/orders/erp-order-shared.js:564 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-workers-lock | static/js/orders/erp-order-shared.js:583 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-as-display | static/js/orders/erp-order-shared.js:753 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-order-id | static/js/orders/erp-order-shared.js:859 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-confirmed | static/js/orders/erp-order-shared.js:275 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-bound | static/js/orders/erp-order-shared.js:1100, static/js/orders/erp-order-shared.js:2261, static/js/orders/erp-order-shared.js:2312 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-amount-bound | static/js/orders/erp-order-shared.js:1355 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-items-subtotal | static/js/orders/erp-order-shared.js:1477, static/js/orders/erp-order-shared.js:1562 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-open | static/js/orders/erp-order-shared.js:1518 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-item-index | static/js/orders/erp-order-shared.js:1609, static/js/orders/erp-order-shared.js:1805 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-autosize-bound | static/js/orders/erp-order-shared.js:1714 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-item-uid | static/js/orders/erp-order-shared.js:1808 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-spec-paste-bound | static/js/orders/erp-order-shared.js:2048 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-time-options-built | static/js/orders/erp-order-shared.js:2226 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-urgent-bound | static/js/orders/erp-order-shared.js:2352 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-original-html | static/js/orders/erp-order-shared.js:2887 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-as-drawing-bound | static/js/orders/erp-order-shared.js:3023 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-default-placeholder | static/js/orders/erp-order-shared.js:3278 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-secnav-bound | static/js/orders/erp-order-shared.js:3901 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-as-receive-bound | static/js/orders/erp-order-shared.js:4073 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-as-reregister-bound | static/js/orders/erp-order-shared.js:4094 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-as-active | static/js/orders/erp-order-shared.js:4304 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-free-input-text-bound | static/js/orders/erp-order-shared.js:4367 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-ready | static/js/orders/erp-order-shared.js:6311 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js data-erp-order-mounted | static/js/orders/erp-order-shared.js:6359 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| share-contract.js data-share-copy-busy | static/js/orders/share-contract.js:353 |  | frontend/share/contract-page.ts | 시험 contract-page.test |
| share-view.js data-share-sheet-label | static/js/orders/share-view.js:114 |  | frontend/share/drawing-page.ts | 화면 share_screens |

## JS 부르는 주소 (35)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| erp-dashboard-attachments.js /api/orders/${orderId}/attachments?include_superseded=1 | static/js/orders/dashboard/erp-dashboard-attachments.js:12 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-dashboard-attachments.js /api/orders/${orderId}/attachments | static/js/orders/dashboard/erp-dashboard-attachments.js:13 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-dashboard-attachments.js /api/files/view/${f.key} | static/js/orders/dashboard/erp-dashboard-attachments.js:180, static/js/orders/dashboard/erp-dashboard-attachments.js:204, static/js/orders/dashboard/erp-dashboard-attachments.js:205 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-dashboard-attachments.js /api/files/view/${key} | static/js/orders/dashboard/erp-dashboard-attachments.js:234 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/orders/erp/draft | static/js/orders/erp-order-shared.js:807, static/js/orders/erp-order-shared.js:1444 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /edit/ | static/js/orders/erp-order-shared.js:834 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/orders/${targetId}/payment-confirm | static/js/orders/erp-order-shared.js:1068, static/js/orders/erp-order-shared.js:3635 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/orders/${ORDER_ID}/structured | static/js/orders/erp-order-shared.js:2375 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/orders/${orderId}/structured | static/js/orders/erp-order-shared.js:2438 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /erp/dashboard | static/js/orders/erp-order-shared.js:2922, static/js/orders/erp-order-shared.js:2955, static/js/orders/erp-order-shared.js:3563, static/js/orders/erp-order-shared.js:3567, static/js/orders/erp-order-shared.js:3570 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /erp/measurement | static/js/orders/erp-order-shared.js:2922 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /add | static/js/orders/erp-order-shared.js:2931, static/js/orders/erp-order-shared.js:2933, static/js/orders/erp-order-shared.js:2937 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/erp/shipment-settings | static/js/orders/erp-order-shared.js:3147 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/orders/${targetId}/structured | static/js/orders/erp-order-shared.js:3459, static/js/orders/erp-order-shared.js:3484 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/address/search?${qs.toString | static/js/orders/erp-order-shared.js:3767 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/orders/${targetId}/as/register | static/js/orders/erp-order-shared.js:4192 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/orders/${targetId}/attachments | static/js/orders/erp-order-shared.js:4288 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/orders/${ORDER_ID}/attachments/${attachmentId} | static/js/orders/erp-order-shared.js:4480, static/js/orders/erp-order-shared.js:5720 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/orders/${ORDER_ID}/attachments | static/js/orders/erp-order-shared.js:5049 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/files/view/${storagePath} | static/js/orders/erp-order-shared.js:5125 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/files/download/${storagePath} | static/js/orders/erp-order-shared.js:5126 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/erp/measurement/summary | static/js/orders/erp-order-shared.js:6119 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /erp/dashboard/construction-day-counts?month= | static/js/orders/erp-order-shared.js:6383 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js /api/channel/push-manual | static/js/orders/erp-order-shared.js:6627 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-share.js /api/share/history/ | static/js/orders/erp-share.js:186, static/js/orders/erp-share.js:709 |  | frontend/share/send-list.ts, frontend/share/send-modal.ts | 답 share_read |
| erp-share.js /api/share/list/ | static/js/orders/erp-share.js:228 |  | frontend/share/send-list.ts | 답 share_read, 답 share_write |
| erp-share.js /api/share/create/ | static/js/orders/erp-share.js:275, static/js/orders/erp-share.js:464, static/js/orders/erp-share.js:529 |  | frontend/share/send-create.ts, frontend/share/send-message.ts | 답 share_write |
| erp-share.js /api/share/send-sms/ | static/js/orders/erp-share.js:404 |  | frontend/share/send-message.ts (send-) | 답 share_write |
| erp-share.js /api/share/send-alimtalk/ | static/js/orders/erp-share.js:540, static/js/orders/erp-share.js:576 |  | frontend/share/send-message.ts (send-) | 답 share_write |
| erp-share.js /api/share/revoke/ | static/js/orders/erp-share.js:601 |  | frontend/share/send-list.ts | 답 share_write |
| erp-share.js /page | static/js/orders/erp-share.js:710 |  | frontend/share/send-modal.ts | 시험 send-modal.test |
| save-image.js /api/files/image-handoff?name= | static/js/runtime/save-image.js:41 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| upload-progress.js /api/upload/session/batch | static/js/runtime/upload-progress.js:399 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| upload-progress.js /api/orders/ | static/js/runtime/upload-progress.js:464, static/js/runtime/upload-progress.js:472, static/js/runtime/upload-progress.js:515, static/js/runtime/upload-progress.js:574 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| upload-progress.js /api/upload/session | static/js/runtime/upload-progress.js:491 |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |

## JS 내보내는 신호 (3)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| erp-order-shared.js foms:erp-structured-loaded | static/js/orders/erp-order-shared.js:2413 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-order-shared.js foms:change-reason-required | static/js/orders/erp-order-shared.js:3535 |  | 뺌: 주문 몫 | 그 구역에서 확인 |
| erp-share.js foms:share-trace-update | static/js/orders/erp-share.js:510 |  | frontend/share/send-message.ts (share-trace-update) | 시험 send-message.test |

## JS 기억해 두는 값 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| erp-order-shared.js foms:reload-order-list-after-erp-save | static/js/orders/erp-order-shared.js:2982 |  | 뺌: 주문 몫 | 그 구역에서 확인 |

## 화면이 넘기는 주소 (8)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| erp_share_modal.html data-share-logo-url | templates/orders/partials/erp_share_modal.html | {{ url_for('static', filename='images/lahom-logo.png', _external=True) }} | templates/share/send_modal.html | 누르기 share_all |
| erp_mobile_queue_card_v2.html data-foms-erp-attachment-view-url | templates/partials/shared/erp_mobile_queue_card_v2.html | {{ url }} | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_queue_card_v2.html data-foms-erp-attachment-download-url | templates/partials/shared/erp_mobile_queue_card_v2.html | {{ url }} | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| erp_mobile_shell_header.html data-foms-shell-back-href | templates/partials/shared/erp_mobile_shell_header.html | {{ mobile_shell_back_href }} | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_master_list.html data-detail-href | templates/partials/shared/foms_master_list.html | {{ card.detail_href }} | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| foms_search_overlay.html data-search-history-url | templates/partials/shared/foms_search_overlay.html | {{ url_for('erp_history.history_dashboard') }} | 뺌: 현황판 · 검색 몫 | 그 구역에서 확인 |
| erp-dashboard-entry.html data-urls | templates/partials/shared/js_chains/erp-dashboard-entry.html | {{ asset_url('js/orders/order-detail-fragment.js') }} {{ asset_url('js/orders/dashboard/erp-dashboard-core.js') }} {{ asset_url('js/orders/dashboard/erp-dashboard-gateway.js') }} {{ asset_url('js/orders/dashboard/erp-dashboard-attachments.js') }} {{ asset_url('js/orders/dashboard/erp-dashboard-drawing.js') }} {{ asset_url('js/orders/dashboard/erp-dashboard-quest.js') }} {{ asset_url('js/orders/dashboard/erp-dashboard-detail-dom.js') }} {{ asset_url('js/orders/dashboard-notifications.js') }} {# 태블릿 벌크 선택(프레임 12) — long-press 선택 모드 + contextual bar. 코호트(coarse landscape)에서만 활성(파일 내부 게이트), 비-태블릿은 리스너 early-return. 동적 주입 = 렌더 비차단(async=false, perf G1). 싱글턴 가드로 스왑 재kick 흡수. #} {{ asset_url('js/foms/tablet-bulk-select.js') }} | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| status_select_options.html data-complete-endpoint | templates/partials/shared/status_select_options.html | {{ cta.endpoint }} | 뺌: 주문 몫 | 그 구역에서 확인 |

## 설정 (20)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| USE_DIRECT_UPLOAD | foms/api/files/blueprint.py |  | 없앰: 첨부 주소는 이 값을 읽지 않음. 화면에 넘기는 값은 context_processors.py 가 따로 읽음 | 코드를 읽어 확인 |
| FOMS_CPU_OFFLOAD | foms/services/files/cpu_offload.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| REDIS_URL | foms/services/image_handoff.py |  | 뺌: 새 코드도 옛 image_handoff.py 가 연 연결을 함께 씀 | 옛 코드를 지울 때 옮긴다 |
| ORDER_ATTACHMENT_THUMBNAIL_WORKERS | foms/services/order_attachment_thumbnail.py |  | 뺌: 새 코드도 옛 order_attachment_thumbnail.py 의 일꾼 줄을 함께 씀 | 옛 코드를 지울 때 옮긴다 |
| FOMS_SHARE_TOKEN_DAYS | foms/services/order_share.py |  | foms/areas/share/service/token.py (FOMS_SHARE_TOKEN_DAYS) | 시험으로 확인 |
| R2_ACCOUNT_ID | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| R2_ACCESS_KEY_ID | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| R2_SECRET_ACCESS_KEY | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| R2_BUCKET_NAME | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| R2_ENDPOINT | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| AWS_ACCESS_KEY_ID | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| AWS_SECRET_ACCESS_KEY | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| S3_BUCKET_NAME | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| AWS_REGION | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| R2_CONNECT_TIMEOUT | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| R2_READ_TIMEOUT | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| UPLOAD_FOLDER | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| FOMS_ALLOW_LOCAL_STORAGE | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| STORAGE_TYPE | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |
| STORAGE_PUBLIC | foms/services/storage.py |  | 뺌: 공용 틀 · 로그인 몫 | 그 구역에서 확인 |

## DB 칸 (107)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/files/legacy_attachment_audit.py, foms/services/order_attachment_heic.py, foms/services/order_storage_cleanup.py, foms/services/orders/share_bundle_send.py, foms/services/orders/share_send_variables.py, foms/services/orders/upload_ticket.py, foms/services/share_consult.py, foms/services/storage_delete_handler.py, foms/web/admin/storage.py |  | foms/areas/attachments/queries/upload.py, foms/areas/attachments/routes/common.py 등 11곳 | 답 attachments_local, 답 attachments_read |
| order_attachments.id | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/files/legacy_attachment_audit.py, foms/services/order_attachment_heic.py, foms/services/order_attachment_thumbnail.py, foms/services/order_storage_cleanup.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/queries/upload.py, foms/areas/attachments/routes/common.py 등 7곳 | 답 attachments_local, 답 attachments_write |
| order_attachments.order_id | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/attachment_sort.py, foms/services/files/legacy_attachment_audit.py, foms/services/order_attachment_heic.py, foms/services/order_draft_attachments.py, foms/services/order_storage_cleanup.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/routes/direct_upload.py, foms/areas/attachments/routes/edit.py 등 10곳 | 답 attachments_local, 답 attachments_read |
| order_attachments.filename | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/order_draft_attachments.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/listing.py, foms/areas/attachments/service/upload.py 등 3곳 | 답 attachments_local, 답 attachments_read |
| order_attachments.file_type | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/search.py, foms/services/order_attachment_heic.py, foms/services/order_draft_attachments.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/listing.py, foms/areas/attachments/service/upload.py 등 3곳 | 답 attachments_local, 답 attachments_read |
| order_attachments.category | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/attachment_sort.py, foms/services/order_attachment_heic.py, foms/services/order_draft_attachments.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/schemas/sort.py, foms/areas/attachments/service/edit.py 등 6곳 | 답 attachments_local, 답 attachments_read |
| order_attachments.item_index | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/search.py, foms/services/order_draft_attachments.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/listing.py, foms/areas/attachments/service/upload.py 등 3곳 | 답 attachments_local, 답 attachments_read |
| order_attachments.as_log_id | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/services/attachment_sort.py |  | foms/areas/attachments/schemas/sort.py, foms/areas/attachments/service/edit.py 등 3곳 | 답 attachments_local, 답 attachments_write |
| order_attachments.sort_order | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/services/attachment_sort.py |  | foms/areas/attachments/schemas/sort.py, foms/areas/attachments/service/upload.py | 답 attachments_local, 답 attachments_write |
| order_attachments.as_kind | foms/api/files/direct_upload.py, foms/api/files/order_routes.py |  | foms/areas/attachments/service/upload.py | 답 attachments_local, 답 attachments_write |
| order_attachments.file_size | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/search.py, foms/services/order_attachment_heic.py, foms/services/order_draft_attachments.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload.py, foms/areas/attachments/service/upload_ticket.py | 답 attachments_local, 답 attachments_write |
| order_attachments.storage_key | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/order_draft_attachments.py, foms/services/order_storage_cleanup.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/queries/upload.py, foms/areas/attachments/service/order_cleanup.py 등 5곳 | 답 attachments_local, 답 attachments_write |
| order_attachments.thumbnail_key | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/routes.py, foms/api/files/search.py, foms/services/files/legacy_attachment_audit.py, foms/services/order_attachment_heic.py, foms/services/order_attachment_thumbnail.py, foms/services/order_draft_attachments.py, foms/services/order_storage_cleanup.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/order_cleanup.py, foms/areas/attachments/service/upload_ticket.py 등 3곳 | 답 files_local, 답 files_read |
| order_attachments.user_id | foms/api/files/direct_upload.py, foms/api/files/order_routes.py, foms/api/files/routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/order_draft_attachments.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload.py, foms/areas/attachments/service/upload_ticket.py | 답 attachments_local, 답 attachments_write |
| domain_side_effect_outbox.id | foms/api/files/order_routes.py, foms/services/orders/share_bundle_send.py, foms/services/storage_delete_handler.py |  | foms/areas/share/service/bundle_send.py | 시험 test_share_new_send |
| domain_side_effect_outbox.source_domain | foms/api/files/order_routes.py, foms/services/orders/share_bundle_send.py, foms/services/storage_delete_handler.py |  | foms/areas/attachments/service/purge.py, foms/areas/attachments/service/storage_delete.py 등 3곳 | 답 attachments_write, 답 share_write |
| domain_side_effect_outbox.effect_type | foms/api/files/order_routes.py, foms/services/orders/share_bundle_send.py |  | foms/areas/attachments/service/purge.py, foms/areas/share/service/bundle_send.py | 답 attachments_write |
| domain_side_effect_outbox.payload | foms/api/files/order_routes.py, foms/services/orders/share_bundle_send.py, foms/services/storage_delete_handler.py |  | foms/areas/attachments/service/purge.py, foms/areas/attachments/service/storage_delete.py 등 4곳 | 답 attachments_write, 답 share_write |
| domain_side_effect_outbox.dedupe_key | foms/api/files/order_routes.py, foms/services/orders/share_bundle_send.py |  | foms/areas/attachments/service/purge.py, foms/areas/share/service/bundle_send.py | 답 attachments_write |
| domain_side_effect_outbox.status | foms/api/files/order_routes.py, foms/services/orders/share_bundle_send.py |  | foms/areas/share/service/bundle_send.py | 답 attachments_write, 답 share_write |
| domain_side_effect_outbox.available_at | foms/api/files/order_routes.py |  | foms/areas/attachments/service/purge.py | 답 attachments_write |
| domain_side_effect_outbox.created_at | foms/api/files/order_routes.py |  | 없앰: 옛 코드도 이 칸을 읽지 않음(주문 기록의 created_at 을 잘못 읽은 줄) | 코드를 읽어 확인 |
| orders.status | foms/api/files/order_routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/orders/share_bundle_send.py, foms/web/admin/storage.py |  | foms/areas/attachments/service/listing.py | 답 attachments_read |
| orders.deleted_at | foms/api/files/order_routes.py, foms/api/files/routes.py, foms/api/files/search.py, foms/services/order_attachment_heic.py |  | foms/areas/attachments/service/listing.py | 답 attachments_read |
| orders.created_at | foms/api/files/order_routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/events.py, foms/areas/attachments/service/heic.py 등 7곳 | 답 attachments_local, 답 attachments_read |
| orders.structured_data | foms/api/files/order_routes.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/order_storage_cleanup.py, foms/services/orders/share_bundle_send.py, foms/services/orders/share_send_variables.py, foms/services/share_consult.py, foms/services/storage_delete_handler.py |  | foms/areas/attachments/service/order_cleanup.py | 시험 test_attachments_new_cleanup |
| order_attachments.created_at | foms/api/files/order_routes.py, foms/api/files/search.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/listing.py | 답 attachments_local, 답 attachments_read |
| order_attachments.deleted_at | foms/api/files/order_routes.py, foms/api/files/routes.py, foms/api/files/search.py, foms/services/attachment_visibility.py, foms/services/order_attachment_heic.py |  | foms/areas/files/service/access.py | 답 files_local, 답 files_read |
| order_attachments.deleted_by_user_id | foms/api/files/order_routes.py |  | foms/areas/attachments/service/remove.py | 답 attachments_local, 답 attachments_write |
| order_events.id | foms/api/files/order_routes.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/orders/share_bundle_send.py, foms/services/share_consult.py, foms/web/admin/storage.py |  | foms/areas/attachments/service/purge.py, foms/areas/share/service/consult.py 등 5곳 | 답 attachments_write |
| order_events.order_id | foms/api/files/order_routes.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/orders/share_bundle_send.py, foms/services/share_consult.py, foms/web/admin/storage.py |  | foms/areas/attachments/service/events.py, foms/areas/attachments/service/heic.py 등 9곳 | 답 attachments_local, 답 attachments_write |
| order_events.event_type | foms/api/files/order_routes.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/orders/share_bundle_send.py, foms/services/share_consult.py, foms/web/admin/storage.py |  | foms/areas/attachments/service/events.py, foms/areas/attachments/service/heic.py 등 9곳 | 답 attachments_local, 답 attachments_write |
| order_events.payload | foms/api/files/order_routes.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/orders/share_bundle_send.py, foms/services/share_consult.py, foms/web/admin/storage.py |  | foms/areas/attachments/service/events.py, foms/areas/attachments/service/heic.py 등 7곳 | 답 attachments_local, 답 attachments_write |
| order_events.created_by_user_id | foms/api/files/order_routes.py, foms/api/share.py, foms/services/order_attachment_heic.py, foms/services/orders/share_bundle_send.py, foms/web/admin/storage.py |  | foms/areas/attachments/service/events.py, foms/areas/attachments/service/heic.py 등 5곳 | 답 attachments_local, 답 attachments_write |
| order_events.created_at | foms/api/files/order_routes.py, foms/api/share.py, foms/services/order_attachment_heic.py |  | foms/areas/attachments/service/events.py, foms/areas/attachments/service/heic.py 등 3곳 | 답 attachments_local, 답 attachments_write |
| production_inspect_photos.id | foms/api/files/routes.py |  | foms/areas/files/service/access.py | 답 files_read |
| production_inspect_photos.order_id | foms/api/files/routes.py |  | foms/areas/files/service/access.py | 답 files_read |
| production_inspect_photos.storage_key | foms/api/files/routes.py |  | foms/areas/files/service/access.py | 답 files_read |
| production_inspect_photos.deleted_at | foms/api/files/routes.py |  | foms/areas/files/service/access.py | 답 files_read |
| orders.customer_name | foms/api/share.py, foms/services/share_consult.py, foms/web/admin/storage.py |  | foms/areas/share/service/consult.py, foms/areas/share/service/customer_target.py 등 3곳 | 답 share_read |
| order_share_snapshots.id | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/queries/history.py, foms/areas/share/routes/staff.py | 답 share_local, 답 share_read |
| order_share_snapshots.share_token_id | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/queries/history.py, foms/areas/share/service/history.py | 답 share_local, 답 share_read |
| order_share_snapshots.order_id | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/service/history.py | 답 share_local, 답 share_read |
| order_share_snapshots.kind | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/service/history.py | 답 share_local, 답 share_read |
| order_share_snapshots.content_hash | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/service/history.py | 답 share_local, 답 share_read |
| order_share_snapshots.snapshot | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/service/history.py | 답 share_local, 답 share_read |
| order_share_snapshots.source | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/service/history.py | 답 share_local, 답 share_read |
| order_share_snapshots.first_viewed_at | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/service/history.py | 답 share_local, 답 share_read |
| order_share_snapshots.last_viewed_at | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/service/history.py | 답 share_local, 답 share_read |
| order_share_snapshots.view_count | foms/api/share.py, foms/services/order_share_history.py |  | foms/areas/share/service/history.py | 답 share_local, 답 share_read |
| order_share_tokens.id | foms/api/share.py, foms/services/share_consult.py |  | foms/areas/share/routes/staff.py, foms/areas/share/service/consult.py | 답 share_read, 답 share_write |
| order_share_tokens.order_id | foms/api/share.py, foms/services/order_share.py, foms/services/share_consult.py |  | foms/areas/share/routes/staff.py, foms/areas/share/service/token.py | 답 share_read, 답 share_write |
| order_share_tokens.kind | foms/api/share.py, foms/services/order_share.py |  | foms/areas/share/service/token.py | 답 share_write |
| order_share_tokens.token_hash | foms/api/share.py, foms/services/order_share.py |  | foms/areas/share/queries/token.py, foms/areas/share/service/token.py | 답 share_local, 답 share_read |
| order_share_tokens.created_by_user_id | foms/api/share.py, foms/services/order_share.py |  | foms/areas/share/service/token.py | 답 share_write |
| order_share_tokens.expires_at | foms/api/share.py, foms/services/order_share.py |  | foms/areas/share/service/token.py | 답 share_write |
| order_share_tokens.revoked_at | foms/api/share.py, foms/services/order_share.py, foms/services/share_consult.py |  | foms/areas/share/service/consult.py | 시험 test_share_new_send |
| order_share_tokens.created_at | foms/api/share.py |  | foms/areas/share/routes/staff.py | 답 share_read, 답 share_write |
| order_share_tokens.view_count | foms/api/share.py, foms/services/order_share.py |  | foms/areas/share/queries/token.py, foms/areas/share/routes/staff.py | 답 share_local, 답 share_read |
| order_share_tokens.last_viewed_at | foms/api/share.py, foms/services/order_share.py |  | foms/areas/share/queries/token.py, foms/areas/share/routes/staff.py | 답 share_local, 답 share_read |
| order_share_tokens.snapshot | foms/api/share.py, foms/services/order_share.py, foms/services/share_consult.py |  | foms/areas/share/service/token.py | 답 share_write |
| users.id | foms/services/order_attachment_permissions.py, foms/services/orders/share_send_variables.py |  | foms/areas/attachments/service/permissions.py, foms/areas/share/service/send_variables.py | 답 attachments_read, 답 attachments_write |
| users.username | foms/services/order_attachment_permissions.py |  | foms/areas/attachments/service/permissions.py | 답 attachments_read, 답 attachments_write |
| users.name | foms/services/order_attachment_permissions.py, foms/services/orders/share_send_variables.py |  | foms/areas/attachments/service/permissions.py, foms/areas/share/service/send_variables.py | 답 attachments_read, 답 attachments_write |
| drawing_wizard_pending.id | foms/services/order_storage_cleanup.py |  | foms/areas/attachments/service/order_cleanup.py | 시험 test_attachments_new_cleanup |
| drawing_wizard_pending.order_id | foms/services/order_storage_cleanup.py |  | foms/areas/attachments/service/order_cleanup.py | 시험 test_attachments_new_cleanup |
| drawing_wizard_pending.object_key | foms/services/order_storage_cleanup.py |  | foms/areas/attachments/service/order_cleanup.py | 시험 test_attachments_new_cleanup |
| orders.blueprint_image_url | foms/services/order_storage_cleanup.py |  | foms/areas/attachments/service/order_cleanup.py | 시험 test_attachments_new_cleanup |
| upload_drafts.id | foms/services/order_storage_cleanup.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py, foms/areas/attachments/service/order_cleanup.py | 시험 test_attachments_new_cleanup |
| upload_drafts.order_id | foms/services/order_storage_cleanup.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/order_cleanup.py | 시험 test_attachments_new_cleanup |
| upload_drafts.object_keys | foms/services/order_storage_cleanup.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/order_cleanup.py | 시험 test_attachments_new_cleanup |
| upload_tickets.id | foms/services/order_storage_cleanup.py, foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.order_id | foms/services/order_storage_cleanup.py, foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/order_cleanup.py, foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_cleanup, 시험 test_attachments_new_upload_ticket |
| upload_tickets.object_key | foms/services/order_storage_cleanup.py, foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/order_cleanup.py, foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_cleanup, 시험 test_attachments_new_upload_ticket |
| domain_side_effect_outbox.completed_at | foms/services/orders/share_bundle_send.py |  | foms/areas/share/service/bundle_send.py | 답 share_write |
| orders.manager_name | foms/services/orders/share_send_variables.py, foms/services/share_consult.py |  | foms/areas/share/service/consult.py, foms/areas/share/service/send_variables.py | 답 share_write |
| users.is_active | foms/services/orders/share_send_variables.py |  | foms/areas/share/service/send_variables.py | 답 share_write |
| users.sender_phone | foms/services/orders/share_send_variables.py |  | foms/areas/share/service/send_variables.py | 답 share_write |
| orders.mutation_version | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| order_attachments.item_id | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| order_item_identities.id | foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py, foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_cleanup, 시험 test_attachments_new_upload_ticket |
| order_item_identities.order_id | foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py, foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_cleanup, 시험 test_attachments_new_upload_ticket |
| order_item_identities.item_index | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| order_item_identities.is_active | foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py | 시험 test_attachments_new_cleanup |
| order_item_identities.created_at | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.category | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.item_id | foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py, foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_cleanup, 시험 test_attachments_new_upload_ticket |
| upload_tickets.item_index | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.filename | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.file_type | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.file_size | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.state | foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py, foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_cleanup, 시험 test_attachments_new_upload_ticket |
| upload_tickets.issued_by | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.row_version | foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.created_at | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| upload_tickets.expires_at | foms/services/orders/upload_ticket.py, foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py, foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_cleanup, 시험 test_attachments_new_upload_ticket |
| upload_tickets.completed_at | foms/services/orders/upload_ticket.py |  | foms/areas/attachments/service/upload_ticket.py | 시험 test_attachments_new_upload_ticket |
| domain_side_effect_outbox.wizard_pending_id | foms/services/storage_delete_handler.py |  | foms/areas/attachments/service/storage_delete.py | 시험 test_attachments_new_cleanup |
| upload_drafts.state | foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py | 시험 test_attachments_new_cleanup |
| upload_drafts.row_version | foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py | 시험 test_attachments_new_cleanup |
| upload_drafts.expires_at | foms/services/upload_cleanup.py |  | foms/areas/attachments/service/expiry.py | 시험 test_attachments_new_cleanup |
| orders.phone | foms/web/admin/storage.py |  | 뺌: 수납장 현황 화면은 이 구역에서 옮기지 않음 | 옛 화면 그대로 |
| orders.address | foms/web/admin/storage.py |  | 뺌: 수납장 현황 화면은 이 구역에서 옮기지 않음 | 옛 화면 그대로 |
| orders.product | foms/web/admin/storage.py |  | 뺌: 수납장 현황 화면은 이 구역에서 옮기지 않음 | 옛 화면 그대로 |
| orders.notes | foms/web/admin/storage.py |  | 뺌: 수납장 현황 화면은 이 구역에서 옮기지 않음 | 옛 화면 그대로 |
| orders.is_cabinet | foms/web/admin/storage.py |  | 뺌: 수납장 현황 화면은 이 구역에서 옮기지 않음 | 옛 화면 그대로 |
| orders.cabinet_status | foms/web/admin/storage.py |  | 뺌: 수납장 현황 화면은 이 구역에서 옮기지 않음 | 옛 화면 그대로 |
