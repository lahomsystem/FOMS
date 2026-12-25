# 기능 목록: 현황판 · 검색

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (14)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /erp/dashboard | foms/web/orders/dashboard.py:268 | 저장 · 표 order_assignments, order_attachments, order_drafts, order_freelancer_links, order_schedule_dates, orders, production_defects, production_runs, system_settings, users |  |  |
| GET /erp/dashboard/tablet-sheet/<int:order_id> | foms/web/orders/dashboard.py:703 | 저장 · 표 order_assignments, order_attachments, order_freelancer_links, orders, production_runs, users |  |  |
| GET /erp/dashboard/ | foms/web/orders/dashboard.py:760 |  |  |  |
| GET /erp/dashboard/field-ops | foms/web/orders/dashboard.py:767 | 표 order_freelancer_links, order_schedule_dates, orders, production_defects, system_settings |  |  |
| GET /erp/dashboard/field-calendar | foms/web/orders/dashboard.py:815 | 저장 · 표 order_freelancer_links, order_schedule_dates, orders, system_settings |  |  |
| GET /erp/dashboard/construction-day-counts | foms/web/orders/dashboard.py:855 | 표 order_freelancer_links, order_schedule_dates, orders, system_settings |  |  |
| GET /erp/dashboard/calendar-colors | foms/web/orders/dashboard.py:871 | 표 system_settings |  |  |
| POST /erp/dashboard/calendar-colors | foms/web/orders/dashboard.py:883 | 저장 · 표 security_logs, system_settings, users |  |  |
| GET /erp/orders/<int:order_id>/mobile | foms/web/orders/dashboard.py:920 | 저장 · 표 order_assignments, order_attachments, order_events, orders, production_runs, users |  |  |
| GET /erp/orders/<int:order_id>/label | foms/web/orders/dashboard.py:979 | 표 orders |  |  |
| GET /erp/history/ | foms/web/orders/history.py:171 | 저장 · 표 order_attachments, order_events, order_freelancer_links, order_schedule_dates, orders, production_runs, system_settings, users |  |  |
| GET /erp/history/tablet-sheet/<int:order_id> | foms/web/orders/history.py:393 | 표 order_attachments, orders | 뺌: 줄을 누르면 옆에 뜨는 태블릿 주문 보기 창 | 빼기로 하심(2026-12-25) |
| GET /api/foms/search | foms/api/foms_search.py:19 | 표 order_freelancer_links, orders, system_settings |  |  |
| GET /api/foms/search/fragment | foms/api/foms_search.py:42 | 표 order_freelancer_links, orders, system_settings |  |  |

## 뒤에서 도는 일 (15)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| release_interrupted_evals.main | tools/ops/release_interrupted_evals.py:69 | 닿는 파일 foms/services/jobs/queue.py |  |  |
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/jobs/queue.py |  |  |
| auto_advance_production.main | tools/cron/auto_advance_production.py:157 | 닿는 파일 foms/services/phone_search.py |  |  |
| tasks.create_part_thumb_for_key | foms/services/jobs/tasks.py:164 | 닿는 파일 foms/services/jobs/queue.py |  |  |
| tasks.convert_heic_attachment | foms/services/jobs/tasks.py:184 | 닿는 파일 foms/services/common/dashboard_cache.py, foms/services/jobs/queue.py |  |  |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/jobs/queue.py |  |  |
| tasks.run_naver_fulfillment_task | foms/services/jobs/tasks.py:411 | 닿는 파일 foms/services/jobs/queue.py |  |  |
| tasks.run_naver_refresh_task | foms/services/jobs/tasks.py:524 | 닿는 파일 foms/services/jobs/queue.py |  |  |
| tasks.run_naver_backfill_task | foms/services/jobs/tasks.py:566 | 닿는 파일 foms/services/phone_search.py |  |  |
| tasks.run_naver_order_sync_task | foms/services/jobs/tasks.py:607 | 닿는 파일 foms/services/jobs/queue.py, foms/services/phone_search.py |  |  |
| push_sender.enqueue_push_for_notification | foms/services/notifications/push_sender.py:834 | 닿는 파일 foms/services/jobs/queue.py |  |  |
| evals_run.judge_past | foms/services/ai_staff/evals_run.py:135 | 닿는 파일 foms/services/common/business_calendar.py |  |  |
| evals_run.judge_risk | foms/services/ai_staff/evals_run.py:157 | 닿는 파일 foms/services/common/business_calendar.py |  |  |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/services/common/business_calendar.py, foms/services/common/dashboard_cache.py |  |  |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/services/common/business_calendar.py, foms/services/common/dashboard_cache.py |  |  |

## 빌려 쓰는 곳 (268)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/channel/channel_integration.py → queue.get_rq_runtime_status | foms/api/channel/channel_integration.py | 채널톡 |  |  |
| foms/api/cs/as_orders.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → dashboard_cache.DASHBOARD_FAMILY_SHIPMENT | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → dashboard_cache.invalidate_all_dashboard_slice_caches | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → dashboard_cache.invalidate_dashboard_families | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/dashboard.py → erp_dashboard_search.erp_order_dashboard_search_predicate | foms/api/cs/dashboard.py | 완료 |  |  |
| foms/api/cs/dashboard.py → erp_dashboard_search.search_query_tokens | foms/api/cs/dashboard.py | 완료 |  |  |
| foms/api/cs/dashboard.py → foms_unified_search.is_chosung_query | foms/api/cs/dashboard.py | 완료 |  |  |
| foms/api/cs/settlement_channel.py → queue.SETTLE_ENQUEUE_QUEUED | foms/api/cs/settlement_channel.py | 정산 |  |  |
| foms/api/cs/settlement_channel.py → queue._SETTLE_SYNC_JOB_ID | foms/api/cs/settlement_channel.py | 정산 |  |  |
| foms/api/cs/settlement_channel.py → queue.enqueue_naver_settle_sync | foms/api/cs/settlement_channel.py | 정산 |  |  |
| foms/api/drawing/as_drawing.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/drawing/as_drawing.py | 도면 |  |  |
| foms/api/drawing/as_drawing.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/drawing/as_drawing.py | 도면 |  |  |
| foms/api/drawing/as_drawing.py → dashboard_cache.invalidate_dashboard_families | foms/api/drawing/as_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_draftsman.py → dashboard_cache.DASHBOARD_FAMILY_CONSTRUCTION | foms/api/drawing/erp_orders_draftsman.py | 도면 |  |  |
| foms/api/drawing/erp_orders_draftsman.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/drawing/erp_orders_draftsman.py | 도면 |  |  |
| foms/api/drawing/erp_orders_draftsman.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/drawing/erp_orders_draftsman.py | 도면 |  |  |
| foms/api/drawing/erp_orders_draftsman.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/api/drawing/erp_orders_draftsman.py | 도면 |  |  |
| foms/api/drawing/erp_orders_draftsman.py → dashboard_cache.invalidate_dashboard_families | foms/api/drawing/erp_orders_draftsman.py | 도면 |  |  |
| foms/api/drawing/erp_orders_draftsman.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/drawing/erp_orders_draftsman.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → dashboard_cache.DASHBOARD_FAMILY_CONSTRUCTION | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing.py → dashboard_cache.invalidate_dashboard_families | foms/api/drawing/erp_orders_drawing.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing_fix.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/drawing/erp_orders_drawing_fix.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing_fix.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/api/drawing/erp_orders_drawing_fix.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing_fix.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/drawing/erp_orders_drawing_fix.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing_remove.py → dashboard_cache.DASHBOARD_FAMILY_CONSTRUCTION | foms/api/drawing/erp_orders_drawing_remove.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing_remove.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/drawing/erp_orders_drawing_remove.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing_remove.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/api/drawing/erp_orders_drawing_remove.py | 도면 |  |  |
| foms/api/drawing/erp_orders_drawing_remove.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/drawing/erp_orders_drawing_remove.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → dashboard_cache.DASHBOARD_FAMILY_CONSTRUCTION | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/erp_orders_revision.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/drawing/erp_orders_revision.py | 도면 |  |  |
| foms/api/drawing/erp_orders_revision.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/drawing/erp_orders_revision.py | 도면 |  |  |
| foms/api/drawing/erp_orders_revision.py → dashboard_cache.invalidate_dashboard_families | foms/api/drawing/erp_orders_revision.py | 도면 |  |  |
| foms/api/drawing/erp_orders_sheet_factory.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/drawing/erp_orders_sheet_factory.py | 도면 |  |  |
| foms/api/drawing/erp_orders_sheet_factory.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/api/drawing/erp_orders_sheet_factory.py | 도면 |  |  |
| foms/api/drawing/erp_orders_sheet_factory.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/drawing/erp_orders_sheet_factory.py | 도면 |  |  |
| foms/api/drawing/wizard.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/drawing/wizard.py | 도면 |  |  |
| foms/api/drawing/wizard.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/drawing/wizard.py | 도면 |  |  |
| foms/api/drawing/wizard.py → dashboard_cache.invalidate_dashboard_families | foms/api/drawing/wizard.py | 도면 |  |  |
| foms/api/erp_map.py → queue.enqueue_geocode_order_address | foms/api/erp_map.py | 실측 |  |  |
| foms/api/erp_orders_structured.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → dashboard_cache.invalidate_dashboard_families | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → dashboard_cache.invalidate_dashboard_families_for_order_save | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → dashboard_cache.order_dashboard_cache_axes | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → queue.enqueue_geocode_order_address | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/files/direct_upload.py → dashboard_cache.ATTACHMENT_DASHBOARD_FAMILIES | foms/api/files/direct_upload.py | 파일 · 공유 링크 |  |  |
| foms/api/files/direct_upload.py → dashboard_cache.invalidate_dashboard_families | foms/api/files/direct_upload.py | 파일 · 공유 링크 |  |  |
| foms/api/files/order_routes.py → dashboard_cache.ATTACHMENT_DASHBOARD_FAMILIES | foms/api/files/order_routes.py | 파일 · 공유 링크 |  |  |
| foms/api/files/order_routes.py → dashboard_cache.invalidate_dashboard_families | foms/api/files/order_routes.py | 파일 · 공유 링크 |  |  |
| foms/api/foms_rum.py → dashboard_cache.get_dashboard_redis | foms/api/foms_rum.py | 관리자 · 기록 |  |  |
| foms/api/measurement/__init__.py → queue.enqueue_geocode_order_address | foms/api/measurement/__init__.py | 실측 |  |  |
| foms/api/measurement/map.py → queue.enqueue_geocode_order_address | foms/api/measurement/map.py | 실측 |  |  |
| foms/api/measurement/routes.py → business_calendar.get_holidays_kr | foms/api/measurement/routes.py | 실측 |  |  |
| foms/api/notifications/push.py → queue.get_rq_runtime_status | foms/api/notifications/push.py | 알림 |  |  |
| foms/api/orders/__init__.py → calendar.calendar_orders_response | foms/api/orders/__init__.py | 주문 |  |  |
| foms/api/orders/__init__.py → queue.enqueue_geocode_order_address | foms/api/orders/__init__.py | 주문 |  |  |
| foms/api/orders/call_log.py → dashboard_cache.DASHBOARD_FAMILY_MEASUREMENT | foms/api/orders/call_log.py | 주문 |  |  |
| foms/api/orders/call_log.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/orders/call_log.py | 주문 |  |  |
| foms/api/orders/call_log.py → dashboard_cache.invalidate_dashboard_families | foms/api/orders/call_log.py | 주문 |  |  |
| foms/api/orders/copy.py → dashboard_cache.invalidate_all_dashboard_slice_caches | foms/api/orders/copy.py | 주문 |  |  |
| foms/api/orders/field_update.py → dashboard_cache.DASHBOARD_FAMILY_CONSTRUCTION | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → dashboard_cache.DASHBOARD_FAMILY_HISTORY | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → dashboard_cache.DASHBOARD_FAMILY_MEASUREMENT | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → dashboard_cache.DASHBOARD_FAMILY_SHIPMENT | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → dashboard_cache.invalidate_all_dashboard_slice_caches | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/measurement_visit.py → dashboard_cache.DASHBOARD_FAMILY_MEASUREMENT | foms/api/orders/measurement_visit.py | 실측 |  |  |
| foms/api/orders/measurement_visit.py → dashboard_cache.invalidate_dashboard_families | foms/api/orders/measurement_visit.py | 실측 |  |  |
| foms/api/orders/mobile_delete.py → dashboard_cache.invalidate_dashboard_caches_after_delete_transition | foms/api/orders/mobile_delete.py | 주문 |  |  |
| foms/api/partner/__init__.py → dashboard_cache.ATTACHMENT_DASHBOARD_FAMILIES | foms/api/partner/__init__.py | 협력사 |  |  |
| foms/api/partner/__init__.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/partner/__init__.py | 협력사 |  |  |
| foms/api/partner/__init__.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/partner/__init__.py | 협력사 |  |  |
| foms/api/partner/__init__.py → dashboard_cache.invalidate_dashboard_families | foms/api/partner/__init__.py | 협력사 |  |  |
| foms/api/partner/__init__.py → queue.enqueue_geocode_order_address | foms/api/partner/__init__.py | 협력사 |  |  |
| foms/api/partner/as_intake.py → dashboard_cache.ATTACHMENT_DASHBOARD_FAMILIES | foms/api/partner/as_intake.py | 협력사 |  |  |
| foms/api/partner/as_intake.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/partner/as_intake.py | 협력사 |  |  |
| foms/api/partner/as_intake.py → dashboard_cache.invalidate_dashboard_families | foms/api/partner/as_intake.py | 협력사 |  |  |
| foms/api/partner/channel_push.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/api/partner/channel_push.py | 협력사 |  |  |
| foms/api/partner/channel_push.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/partner/channel_push.py | 협력사 |  |  |
| foms/api/partner/channel_push.py → dashboard_cache.invalidate_dashboard_families | foms/api/partner/channel_push.py | 협력사 |  |  |
| foms/api/partner/order_delete.py → dashboard_cache.invalidate_dashboard_caches_after_delete_transition | foms/api/partner/order_delete.py | 협력사 |  |  |
| foms/api/production/as_done.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/api/production/as_done.py | 생산 |  |  |
| foms/api/production/as_done.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/production/as_done.py | 생산 |  |  |
| foms/api/production/date_done.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/api/production/date_done.py | 생산 |  |  |
| foms/api/production/date_done.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/production/date_done.py | 생산 |  |  |
| foms/api/production/drawing_notes.py → dashboard_cache.ATTACHMENT_DASHBOARD_FAMILIES | foms/api/production/drawing_notes.py | 도면 |  |  |
| foms/api/production/drawing_notes.py → dashboard_cache.invalidate_dashboard_families | foms/api/production/drawing_notes.py | 도면 |  |  |
| foms/api/production/factory_done.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/api/production/factory_done.py | 생산 |  |  |
| foms/api/production/factory_done.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/production/factory_done.py | 생산 |  |  |
| foms/api/production/inspect_photos.py → dashboard_cache.ATTACHMENT_DASHBOARD_FAMILIES | foms/api/production/inspect_photos.py | 생산 |  |  |
| foms/api/production/inspect_photos.py → dashboard_cache.invalidate_dashboard_families | foms/api/production/inspect_photos.py | 생산 |  |  |
| foms/api/quest.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/quest.py | 도면 |  |  |
| foms/api/quest.py → dashboard_cache.invalidate_all_dashboard_slice_caches | foms/api/quest.py | 도면 |  |  |
| foms/api/quest.py → dashboard_cache.invalidate_dashboard_families | foms/api/quest.py | 도면 |  |  |
| foms/api/remake.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/remake.py | 생산 |  |  |
| foms/api/shipment/change_ack.py → dashboard_cache.DASHBOARD_FAMILY_SHIPMENT | foms/api/shipment/change_ack.py | 출고 |  |  |
| foms/api/shipment/change_ack.py → dashboard_cache.invalidate_dashboard_families | foms/api/shipment/change_ack.py | 출고 |  |  |
| foms/api/shipment/dayoff.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/shipment/dayoff.py | 출고 |  |  |
| foms/api/shipment/dayoff.py → dashboard_cache.DASHBOARD_FAMILY_SHIPMENT | foms/api/shipment/dayoff.py | 출고 |  |  |
| foms/api/shipment/dayoff.py → dashboard_cache.invalidate_dashboard_families | foms/api/shipment/dayoff.py | 출고 |  |  |
| foms/api/shipment/settings.py → dashboard_cache.DASHBOARD_FAMILY_ORDERS | foms/api/shipment/settings.py | 출고 |  |  |
| foms/api/shipment/settings.py → dashboard_cache.DASHBOARD_FAMILY_SHIPMENT | foms/api/shipment/settings.py | 출고 |  |  |
| foms/api/shipment/settings.py → dashboard_cache.invalidate_dashboard_families | foms/api/shipment/settings.py | 출고 |  |  |
| foms/api/shipment/settings.py → dashboard_cache.invalidate_order_dashboard_families | foms/api/shipment/settings.py | 출고 |  |  |
| foms/api/shipment/ship_map.py → queue.enqueue_geocode_order_address | foms/api/shipment/ship_map.py | 출고 |  |  |
| foms/areas/completion/queries.py → erp_dashboard_search.erp_order_dashboard_search_predicate | foms/areas/completion/queries.py | 완료 |  |  |
| foms/areas/completion/service/search.py → erp_dashboard_search.search_query_tokens | foms/areas/completion/service/search.py | 완료 |  |  |
| foms/areas/completion/service/search.py → foms_unified_search._matches_phone | foms/areas/completion/service/search.py | 완료 |  |  |
| foms/areas/completion/service/search.py → foms_unified_search._order_customer_name | foms/areas/completion/service/search.py | 완료 |  |  |
| foms/areas/completion/service/search.py → foms_unified_search._order_phone | foms/areas/completion/service/search.py | 완료 |  |  |
| foms/areas/completion/service/search.py → foms_unified_search.is_chosung_query | foms/areas/completion/service/search.py | 완료 |  |  |
| foms/areas/completion/service/search.py → foms_unified_search.matches_query | foms/areas/completion/service/search.py | 완료 |  |  |
| foms/core/jobs.py → queue.SETTLE_ENQUEUE_QUEUED | foms/core/jobs.py | 공용 틀 · 로그인 |  |  |
| foms/core/jobs.py → queue._SETTLE_SYNC_JOB_ID | foms/core/jobs.py | 공용 틀 · 로그인 |  |  |
| foms/core/jobs.py → queue.enqueue_naver_settle_sync | foms/core/jobs.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → foms_search.foms_search_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/services/ai_staff/evals.py → queue.get_rq_queue | foms/services/ai_staff/evals.py | 상담 AI · AI 직원 |  |  |
| foms/services/app_init.py → dashboard_cache.register_dashboard_cache_invalidation_listener | foms/services/app_init.py | 공용 틀 · 로그인 |  |  |
| foms/services/brain/change_request_store.py → queue.get_rq_queue | foms/services/brain/change_request_store.py | 회사 지식 |  |  |
| foms/services/channel_inbound.py → queue.enqueue_channeltalk_inbound | foms/services/channel_inbound.py | 채널톡 |  |  |
| foms/services/common/fragment_revalidation.py → dashboard_cache.get_dashboard_redis | foms/services/common/fragment_revalidation.py | 공용 틀 · 로그인 |  |  |
| foms/services/common/table_version_counter.py → dashboard_cache.get_dashboard_redis | foms/services/common/table_version_counter.py | 공용 틀 · 로그인 |  |  |
| foms/services/construction/phone_home.py → business_calendar.get_holidays_kr | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → business_calendar.get_holidays_kr | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction_read_model.py → erp_dashboard_search.erp_order_dashboard_search_predicate | foms/services/construction_read_model.py | 시공 |  |  |
| foms/services/construction_read_model.py → erp_dashboard_search.search_query_tokens | foms/services/construction_read_model.py | 시공 |  |  |
| foms/services/cs/completion_chosung_scan.py → foms_unified_search._matches_phone | foms/services/cs/completion_chosung_scan.py | 완료 |  |  |
| foms/services/cs/completion_chosung_scan.py → foms_unified_search._order_customer_name | foms/services/cs/completion_chosung_scan.py | 완료 |  |  |
| foms/services/cs/completion_chosung_scan.py → foms_unified_search._order_phone | foms/services/cs/completion_chosung_scan.py | 완료 |  |  |
| foms/services/cs/completion_chosung_scan.py → foms_unified_search.matches_query | foms/services/cs/completion_chosung_scan.py | 완료 |  |  |
| foms/services/cs_agent/checks_dates.py → business_calendar.add_business_days | foms/services/cs_agent/checks_dates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/checks_dates.py → business_calendar.get_holidays_kr | foms/services/cs_agent/checks_dates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → business_calendar.is_business_day | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/loop.py → business_calendar.is_business_day | foms/services/cs_agent/loop.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/metrics.py → business_calendar.is_business_day | foms/services/cs_agent/metrics.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/order_find.py → phone_search.split_phone_pieces | foms/services/cs_agent/order_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/read_budget.py → dashboard_cache.get_dashboard_redis | foms/services/cs_agent/read_budget.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/realtime.py → business_calendar.is_business_day | foms/services/cs_agent/realtime.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/schedule_block.py → business_calendar.add_business_days | foms/services/cs_agent/schedule_block.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/schedule_block.py → business_calendar.get_holidays_kr | foms/services/cs_agent/schedule_block.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/schedule_block.py → calendar_company_load.remaining_units_by_day | foms/services/cs_agent/schedule_block.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/state.py → business_calendar.is_business_day | foms/services/cs_agent/state.py | 상담 AI · AI 직원 |  |  |
| foms/services/drawing/as_search.py → erp_dashboard_search.search_query_tokens | foms/services/drawing/as_search.py | 도면 |  |  |
| foms/services/drawing/as_search.py → erp_dashboard_search.visible_order_search_clause | foms/services/drawing/as_search.py | 도면 |  |  |
| foms/services/drawing/request_drawer_rows.py → business_calendar.business_days_until | foms/services/drawing/request_drawer_rows.py | 도면 |  |  |
| foms/services/erp_actions/runners.py → dashboard_cache.invalidate_all_dashboard_slice_caches | foms/services/erp_actions/runners.py | 주문 |  |  |
| foms/services/erp_display.py → business_calendar.business_days_until | foms/services/erp_display.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_permissions.py → erp_search_text_column.adaptable_scope_conds | foms/services/erp_permissions.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_sync_columns.py → phone_search.normalize_phone_digits | foms/services/erp_sync_columns.py | 주문 |  |  |
| foms/services/files/list_thumb_schedule.py → queue.LIST_THUMB_ENQUEUE_QUEUED | foms/services/files/list_thumb_schedule.py | 파일 · 공유 링크 |  |  |
| foms/services/files/list_thumb_schedule.py → queue.LIST_THUMB_ENQUEUE_UNAVAILABLE | foms/services/files/list_thumb_schedule.py | 파일 · 공유 링크 |  |  |
| foms/services/files/list_thumb_schedule.py → queue.enqueue_list_thumb_generation | foms/services/files/list_thumb_schedule.py | 파일 · 공유 링크 |  |  |
| foms/services/files/part_thumb_schedule.py → queue.LIST_THUMB_ENQUEUE_QUEUED | foms/services/files/part_thumb_schedule.py | 파일 · 공유 링크 |  |  |
| foms/services/files/part_thumb_schedule.py → queue.LIST_THUMB_ENQUEUE_UNAVAILABLE | foms/services/files/part_thumb_schedule.py | 파일 · 공유 링크 |  |  |
| foms/services/files/part_thumb_schedule.py → queue.enqueue_part_thumb_generation | foms/services/files/part_thumb_schedule.py | 파일 · 공유 링크 |  |  |
| foms/services/integrations/naver_commerce/auto_dispatch.py → business_calendar.is_business_day | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 |  |  |
| foms/services/integrations/naver_commerce/auto_dispatch.py → queue.enqueue_naver_fulfillment | foms/services/integrations/naver_commerce/auto_dispatch.py | 네이버 |  |  |
| foms/services/integrations/naver_commerce/bulk_dispatch.py → phone_search.normalize_phone_digits | foms/services/integrations/naver_commerce/bulk_dispatch.py | 네이버 |  |  |
| foms/services/integrations/naver_commerce/ghost_orders.py → phone_search.normalize_phone_digits | foms/services/integrations/naver_commerce/ghost_orders.py | 네이버 |  |  |
| foms/services/integrations/naver_commerce/order_candidates.py → erp_dashboard_search.erp_order_dashboard_search_predicate | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 |  |  |
| foms/services/integrations/naver_commerce/order_candidates.py → phone_search.normalize_phone_digits | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 |  |  |
| foms/services/integrations/naver_commerce/triage_count.py → dashboard_cache.get_dashboard_redis | foms/services/integrations/naver_commerce/triage_count.py | 네이버 |  |  |
| foms/services/jobs/tasks.py → queue.enqueue_naver_refresh | foms/services/jobs/tasks.py | 주문 |  |  |
| foms/services/jobs/tasks.py → queue.release_part_thumb_lock | foms/services/jobs/tasks.py | 주문 |  |  |
| foms/services/measurement_read_model.py → business_calendar.get_holidays_kr | foms/services/measurement_read_model.py | 실측 |  |  |
| foms/services/measurement_undated.py → erp_dashboard_search.erp_measurement_main_search_predicate | foms/services/measurement_undated.py | 실측 |  |  |
| foms/services/notifications/drawing_deadline_alert.py → business_calendar.is_business_day | foms/services/notifications/drawing_deadline_alert.py | 도면 |  |  |
| foms/services/notifications/drawing_deadline_plan.py → business_calendar.business_days_between | foms/services/notifications/drawing_deadline_plan.py | 도면 |  |  |
| foms/services/notifications/push_sender.py → queue.get_rq_queue | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/notifications/push_sender.py → queue.get_rq_runtime_status | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/order_attachment_heic.py → dashboard_cache.ATTACHMENT_DASHBOARD_FAMILIES | foms/services/order_attachment_heic.py | 파일 · 공유 링크 |  |  |
| foms/services/order_attachment_heic.py → dashboard_cache.invalidate_dashboard_families | foms/services/order_attachment_heic.py | 파일 · 공유 링크 |  |  |
| foms/services/order_attachment_heic.py → queue.enqueue_heic_conversion | foms/services/order_attachment_heic.py | 파일 · 공유 링크 |  |  |
| foms/services/order_attachment_thumbnail.py → queue.enqueue_thumbnail_generation | foms/services/order_attachment_thumbnail.py | 파일 · 공유 링크 |  |  |
| foms/services/order_date_sync.py → dashboard_cache.ALL_DASHBOARD_FAMILIES | foms/services/order_date_sync.py | 주문 |  |  |
| foms/services/order_date_sync.py → dashboard_cache.dashboard_families_for_schedule_change | foms/services/order_date_sync.py | 주문 |  |  |
| foms/services/order_date_sync.py → dashboard_cache.invalidate_all_dashboard_slice_caches | foms/services/order_date_sync.py | 주문 |  |  |
| foms/services/order_date_sync.py → dashboard_cache.invalidate_dashboard_families | foms/services/order_date_sync.py | 주문 |  |  |
| foms/services/orders/drawing_gate_followups.py → dashboard_cache.ATTACHMENT_DASHBOARD_FAMILIES | foms/services/orders/drawing_gate_followups.py | 도면 |  |  |
| foms/services/orders/drawing_gate_followups.py → dashboard_cache.DASHBOARD_FAMILY_CONSTRUCTION | foms/services/orders/drawing_gate_followups.py | 도면 |  |  |
| foms/services/orders/drawing_gate_followups.py → dashboard_cache.DASHBOARD_FAMILY_DRAWING | foms/services/orders/drawing_gate_followups.py | 도면 |  |  |
| foms/services/orders/drawing_gate_followups.py → dashboard_cache.DASHBOARD_FAMILY_PRODUCTION | foms/services/orders/drawing_gate_followups.py | 도면 |  |  |
| foms/services/orders/drawing_gate_followups.py → dashboard_cache.invalidate_dashboard_families | foms/services/orders/drawing_gate_followups.py | 도면 |  |  |
| foms/services/orders/drawing_gate_followups.py → dashboard_cache.invalidate_order_dashboard_families | foms/services/orders/drawing_gate_followups.py | 도면 |  |  |
| foms/services/orders/erp_flat_audit.py → phone_search.normalize_phone_digits | foms/services/orders/erp_flat_audit.py | 관리자 · 기록 |  |  |
| foms/services/orders/erp_policy_tasks.py → business_calendar.add_business_days | foms/services/orders/erp_policy_tasks.py | 주문 |  |  |
| foms/services/orders/erp_policy_tasks.py → business_calendar.business_days_until | foms/services/orders/erp_policy_tasks.py | 주문 |  |  |
| foms/services/orders/glance_rules.py → business_calendar.business_days_until | foms/services/orders/glance_rules.py | 주문 |  |  |
| foms/services/orders/open_order_lookup.py → phone_search.normalize_phone_digits | foms/services/orders/open_order_lookup.py | 도면 |  |  |
| foms/services/orders/open_order_lookup.py → phone_search.split_phone_pieces | foms/services/orders/open_order_lookup.py | 도면 |  |  |
| foms/services/orders/revision.py → dashboard_cache.MUTATION_CACHE_INTENT_KEY | foms/services/orders/revision.py | 주문 |  |  |
| foms/services/partners/construction_calendar.py → business_calendar.get_holidays_kr | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/construction_calendar.py → dashboard_control_tower._construction_amounts | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/construction_calendar.py → dashboard_control_tower._month_first | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/construction_calendar.py → dashboard_control_tower._month_gap | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/construction_calendar.py → dashboard_control_tower._pill_label | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/construction_calendar.py → dashboard_control_tower._shift_month | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/construction_calendar.py → dashboard_control_tower._weather_legend | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/construction_calendar.py → dashboard_control_tower._weather_window | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/shipment_board.py → business_calendar.get_holidays_kr | foms/services/partners/shipment_board.py | 협력사 |  |  |
| foms/services/production/drawing_arrival.py → business_calendar.add_business_days | foms/services/production/drawing_arrival.py | 도면 |  |  |
| foms/services/production/late_rule.py → business_calendar.business_days_between | foms/services/production/late_rule.py | 생산 |  |  |
| foms/services/rum_aggregate.py → dashboard_cache.get_dashboard_redis | foms/services/rum_aggregate.py | 관리자 · 기록 |  |  |
| foms/services/shipment_as_recommendation_cache.py → dashboard_cache.get_dashboard_redis | foms/services/shipment_as_recommendation_cache.py | 출고 |  |  |
| foms/web/admin/naver_ingest.py → queue.enqueue_naver_backfill | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/admin/naver_ingest.py → queue.enqueue_naver_cancel | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/admin/naver_ingest.py → queue.enqueue_naver_cancel_approve | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/admin/naver_ingest.py → queue.enqueue_naver_fulfillment | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/admin/naver_ingest.py → queue.enqueue_naver_order_sync | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/admin/naver_ingest.py → queue.enqueue_naver_refresh | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/admin/naver_ingest.py → queue.enqueue_naver_return | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/admin/naver_ingest.py → queue.enqueue_naver_return_approve | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/admin/naver_ingest.py → queue.enqueue_naver_return_reject | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/admin/naver_ingest.py → queue.get_rq_runtime_status | foms/web/admin/naver_ingest.py | 네이버 |  |  |
| foms/web/construction/dashboard.py → dashboard_cache.KEY_VERSION | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/construction/dashboard.py → dashboard_cache.TTL_ATTACHMENT_COUNT_MAP | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/construction/dashboard.py → dashboard_cache.TTL_SUMMARY_COUNTS | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/construction/dashboard.py → dashboard_cache.build_dashboard_cache_key | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/construction/dashboard.py → dashboard_cache.format_slice_observations | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/construction/dashboard.py → dashboard_cache.get_or_compute_dashboard_slice | foms/web/construction/dashboard.py | 시공 |  |  |
| foms/web/drawing/workbench.py → dashboard_cache.KEY_VERSION | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench.py → dashboard_cache.TTL_PANEL_ROWS | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench.py → dashboard_cache.build_dashboard_cache_key | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench.py → dashboard_cache.get_or_compute_dashboard_slice | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench.py → erp_dashboard_search.search_query_tokens | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench.py → erp_dashboard_search.visible_order_search_clause | foms/web/drawing/workbench.py | 도면 |  |  |
| foms/web/drawing/workbench_board.py → business_calendar.is_business_day | foms/web/drawing/workbench_board.py | 도면 |  |  |
| foms/web/measurement/dashboard.py → dashboard_cache.TTL_PANEL_ROWS | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/measurement/dashboard.py → dashboard_cache.TTL_PAYLOAD_ASSEMBLY | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/measurement/dashboard.py → dashboard_cache.build_dashboard_cache_key | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/measurement/dashboard.py → dashboard_cache.format_slice_observations | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/measurement/dashboard.py → dashboard_cache.get_or_compute_dashboard_slice | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/measurement/dashboard.py → erp_dashboard_search.LEGACY_DASHBOARD_ORDER_LIMIT | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/measurement/dashboard.py → erp_dashboard_search.apply_legacy_dashboard_search_filter | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/measurement/dashboard.py → erp_dashboard_search.erp_measurement_main_search_predicate | foms/web/measurement/dashboard.py | 실측 |  |  |
| foms/web/orders/__init__.py → dashboard.STAGE_LABELS | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/__init__.py → dashboard._ensure_dict | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/__init__.py → dashboard._erp_alerts | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/__init__.py → dashboard._erp_get_stage | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/__init__.py → dashboard._erp_has_media | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/__init__.py → dashboard.erp_dashboard | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/__init__.py → dashboard.erp_dashboard_bp | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/__init__.py → dashboard.recommend_owner_team | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/__init__.py → history.erp_history_bp | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/__init__.py → history.history_dashboard | foms/web/orders/__init__.py | 주문 |  |  |
| foms/web/orders/edit.py → dashboard_cache.invalidate_dashboard_caches_after_delete_transition | foms/web/orders/edit.py | 주문 |  |  |
| foms/web/orders/edit.py → queue.enqueue_geocode_order_address | foms/web/orders/edit.py | 주문 |  |  |
| foms/web/orders/listing.py → dashboard_cache.invalidate_dashboard_caches_after_delete_transition | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/orders/listing.py → erp_dashboard_search.erp_order_dashboard_search_predicate | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/orders/listing.py → queue.enqueue_geocode_order_address | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/orders/trash.py → dashboard_cache.invalidate_dashboard_caches_after_delete_transition | foms/web/orders/trash.py | 주문 |  |  |
| foms/web/shipment/dashboard.py → business_calendar.get_holidays_kr | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → dashboard_cache.TTL_PANEL_ROWS | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → dashboard_cache.build_dashboard_cache_key | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → dashboard_cache.get_or_compute_dashboard_slice | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → erp_dashboard_search.SHIPMENT_SEARCH_FOCUS_SCHEDULE_HALF_RANGE_DAYS | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/dashboard.py → erp_dashboard_search.erp_order_dashboard_search_predicate | foms/web/shipment/dashboard.py | 출고 |  |  |
| foms/web/shipment/phone_view.py → erp_dashboard_search.SHIPMENT_SEARCH_FOCUS_SCHEDULE_HALF_RANGE_DAYS | foms/web/shipment/phone_view.py | 출고 |  |  |
| tools/ops/backfill_deleted_at_core.py → dashboard_cache.invalidate_dashboard_caches_after_delete_transition | tools/ops/backfill_deleted_at_core.py | 공용 틀 · 로그인 |  |  |
| tools/ops/backfill_geocode_missing.py → queue.enqueue_geocode_order_address | tools/ops/backfill_geocode_missing.py | 실측 |  |  |
| tools/ops/drawing_deadline_alert_preview.py → business_calendar.is_business_day | tools/ops/drawing_deadline_alert_preview.py | 도면 |  |  |
| tools/qa/fixtures/compare_probe.py → queue.enqueue_geocode_order_address | tools/qa/fixtures/compare_probe.py | 공용 틀 · 로그인 |  |  |

## 빌려 쓰는 화면 파일 (26)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/services/common/template_warm.py → templates/orders/partials/dashboard_grid.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 |  |  |
| foms/services/common/template_warm.py → templates/orders/partials/dashboard_mobile_filter_sheet.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 |  |  |
| foms/services/common/template_warm.py → templates/orders/partials/dashboard_mobile_tower.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 |  |  |
| foms/services/common/template_warm.py → templates/orders/partials/dashboard_mobile_v2_body.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 |  |  |
| foms/services/common/template_warm.py → templates/orders/partials/history_dashboard_body.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 |  |  |
| foms/services/common/template_warm.py → templates/orders/partials/tablet_workqueue_grid.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 |  |  |
| static/css/foundation/foms-shell.css → templates/orders/partials/dashboard_main.html | static/css/foundation/foms-shell.css | 공용 틀 · 로그인 |  |  |
| templates/measurement/regional_dashboard.html → templates/orders/partials/dashboard_grid.html | templates/measurement/regional_dashboard.html | 실측 |  |  |
| templates/orders/partials/edit_order_body.html → static/js/orders/order-change-history.js | templates/orders/partials/edit_order_body.html | 주문 |  |  |
| templates/orders/partials/erp_order_js.html → static/js/foms/offline-queue.js | templates/orders/partials/erp_order_js.html | 주문 |  |  |
| templates/orders/wizard/wizard_shell.html → static/js/foms/offline-queue.js | templates/orders/wizard/wizard_shell.html | 도면 |  |  |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/foundation/erp-pro/11-queue-family-mobile.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-queue-card-v2.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-search-overlay.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/contexts/orders/dashboard-control-tower.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/contexts/orders/dashboard-tower-weather.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/foms_app_shell.html → static/js/foms/mobile-queue-focus.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/foms_app_shell.html → static/js/foms/mobile-queue-scroll.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/foms_app_shell.html → static/js/foms/search.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/js_chains/erp-dashboard-entry.html → static/js/orders/dashboard/erp-dashboard-core.js | templates/partials/shared/js_chains/erp-dashboard-entry.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/js_chains/erp-dashboard-entry.html → static/js/orders/dashboard/erp-dashboard-detail-dom.js | templates/partials/shared/js_chains/erp-dashboard-entry.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/js_chains/erp-dashboard-entry.html → static/js/orders/dashboard/erp-dashboard-gateway.js | templates/partials/shared/js_chains/erp-dashboard-entry.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/js_chains/erp-dashboard-entry.html → static/js/orders/erp-dashboard-entry.js | templates/partials/shared/js_chains/erp-dashboard-entry.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/layout_head.html → templates/orders/partials/dashboard_styles.html | templates/partials/shared/layout_head.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/layout_scripts.html → static/js/foms/offline-queue.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/layout_scripts.html → static/js/orders/erp-dashboard-entry.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 |  |  |

## JS 듣는 움직임 (31)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| history-mobile.js DOMContentLoaded | static/js/foms/history-mobile.js:31, static/js/orders/history-mobile.js:33 |  |  |  |
| history-mobile.js foms:erp-shell-fragment-swapped | static/js/foms/history-mobile.js:35, static/js/orders/history-mobile.js:37 |  |  |  |
| mobile-queue-focus.js DOMContentLoaded | static/js/foms/mobile-queue-focus.js:72 |  |  |  |
| mobile-queue-focus.js foms:main-content-swapped | static/js/foms/mobile-queue-focus.js:76 |  |  |  |
| mobile-queue-scroll.js DOMContentLoaded | static/js/foms/mobile-queue-scroll.js:103 |  |  |  |
| mobile-queue-scroll.js foms:main-content-swapped | static/js/foms/mobile-queue-scroll.js:107 |  |  |  |
| offline-queue.js online | static/js/foms/offline-queue.js:288 |  |  |  |
| offline-queue.js visibilitychange | static/js/foms/offline-queue.js:289 |  |  |  |
| offline-queue.js DOMContentLoaded | static/js/foms/offline-queue.js:294 |  |  |  |
| search.js DOMContentLoaded | static/js/foms/search.js:132 |  |  |  |
| search.js click | static/js/foms/search.js:280 |  |  |  |
| search.js input | static/js/foms/search.js:347 |  |  |  |
| search.js search | static/js/foms/search.js:355 |  |  |  |
| search.js keydown | static/js/foms/search.js:365 |  |  |  |
| search.js htmx:afterSwap | static/js/foms/search.js:397 |  |  |  |
| erp-dashboard-core.js click | static/js/orders/dashboard/erp-dashboard-core.js:90, static/js/orders/dashboard/erp-dashboard-core.js:108 |  |  |  |
| erp-dashboard-core.js mousedown | static/js/orders/dashboard/erp-dashboard-core.js:106 |  |  |  |
| erp-dashboard-core.js mousemove | static/js/orders/dashboard/erp-dashboard-core.js:113 |  |  |  |
| erp-dashboard-core.js mouseup | static/js/orders/dashboard/erp-dashboard-core.js:114 |  |  |  |
| erp-dashboard-detail-dom.js submit | static/js/orders/dashboard/erp-dashboard-detail-dom.js:585 |  |  |  |
| erp-dashboard-detail-dom.js show.bs.collapse | static/js/orders/dashboard/erp-dashboard-detail-dom.js:612 |  |  |  |
| erp-dashboard-detail-dom.js shown.bs.collapse | static/js/orders/dashboard/erp-dashboard-detail-dom.js:618 |  |  |  |
| erp-dashboard-detail-dom.js click | static/js/orders/dashboard/erp-dashboard-detail-dom.js:668, static/js/orders/dashboard/erp-dashboard-detail-dom.js:680, static/js/orders/dashboard/erp-dashboard-detail-dom.js:692, static/js/orders/dashboard/erp-dashboard-detail-dom.js:784, static/js/orders/dashboard/erp-dashboard-detail-dom.js:797, static/js/orders/dashboard/erp-dashboard-detail-dom.js:861 |  |  |  |
| erp-dashboard-detail-dom.js keydown | static/js/orders/dashboard/erp-dashboard-detail-dom.js:669, static/js/orders/dashboard/erp-dashboard-detail-dom.js:681 |  |  |  |
| erp-dashboard-detail-dom.js change | static/js/orders/dashboard/erp-dashboard-detail-dom.js:775, static/js/orders/dashboard/erp-dashboard-detail-dom.js:780, static/js/orders/dashboard/erp-dashboard-detail-dom.js:901 |  |  |  |
| erp-dashboard-detail-dom.js DOMContentLoaded | static/js/orders/dashboard/erp-dashboard-detail-dom.js:940 |  |  |  |
| erp-dashboard-detail-dom.js foms:erp-shell-fragment-swapped | static/js/orders/dashboard/erp-dashboard-detail-dom.js:947 |  |  |  |
| erp-dashboard-entry.js DOMContentLoaded | static/js/orders/erp-dashboard-entry.js:77 |  |  |  |
| erp-dashboard-entry.js foms:erp-shell-fragment-swapped | static/js/orders/erp-dashboard-entry.js:81 |  |  |  |
| order-change-history.js click | static/js/orders/order-change-history.js:134, static/js/orders/order-change-history.js:168, static/js/orders/order-change-history.js:172 |  |  |  |
| order-change-history.js shown.bs.tab | static/js/orders/order-change-history.js:260 |  |  |  |

## JS 붙이는 표지 (11)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| mobile-queue-scroll.js data-foms-scroll-bound | static/js/foms/mobile-queue-scroll.js:22 |  |  |  |
| mobile-queue-scroll.js data-next-page | static/js/foms/mobile-queue-scroll.js:64, static/js/foms/mobile-queue-scroll.js:72, static/js/foms/mobile-queue-scroll.js:76 |  |  |  |
| mobile-queue-scroll.js data-total-pages | static/js/foms/mobile-queue-scroll.js:65, static/js/foms/mobile-queue-scroll.js:77 |  |  |  |
| search.js data-foms-search-recent-term | static/js/foms/search.js:79 |  |  |  |
| erp-dashboard-detail-dom.js data-bound | static/js/orders/dashboard/erp-dashboard-detail-dom.js:796 |  |  |  |
| erp-dashboard-detail-dom.js data-prev-value | static/js/orders/dashboard/erp-dashboard-detail-dom.js:923, static/js/orders/dashboard/erp-dashboard-detail-dom.js:934 |  |  |  |
| erp-dashboard-detail-dom.js data-attach-phase | static/js/orders/dashboard/erp-dashboard-detail-dom.js:51, static/js/orders/dashboard/erp-dashboard-detail-dom.js:520, static/js/orders/dashboard/erp-dashboard-detail-dom.js:524 |  |  |  |
| erp-dashboard-detail-dom.js data-item-count | static/js/orders/dashboard/erp-dashboard-detail-dom.js:457 |  |  |  |
| erp-dashboard-detail-dom.js data-shell-loaded | static/js/orders/dashboard/erp-dashboard-detail-dom.js:519 |  |  |  |
| erp-dashboard-detail-dom.js data-loaded | static/js/orders/dashboard/erp-dashboard-detail-dom.js:523 |  |  |  |
| order-change-history.js data-role | static/js/orders/order-change-history.js:147 |  |  |  |

## JS 부르는 주소 (14)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| offline-queue.js /api/erp/order-draft | static/js/foms/offline-queue.js:19 |  |  |  |
| offline-queue.js /api/orders/erp/draft/autosave | static/js/foms/offline-queue.js:20 |  |  |  |
| search.js /erp/history/ | static/js/foms/search.js:191 |  |  |  |
| erp-dashboard-detail-dom.js /api/orders/${orderId}/detail-payload | static/js/orders/dashboard/erp-dashboard-detail-dom.js:28 |  |  |  |
| erp-dashboard-detail-dom.js /erp/drawing-workbench/${orderId}?tab=${encodeURIComponent | static/js/orders/dashboard/erp-dashboard-detail-dom.js:363, static/js/orders/dashboard/erp-dashboard-detail-dom.js:642 |  |  |  |
| erp-dashboard-detail-dom.js /erp/drawing-workbench/${orderId}?tab=requests | static/js/orders/dashboard/erp-dashboard-detail-dom.js:395 |  |  |  |
| erp-dashboard-detail-dom.js /api/bulk_update_order_status | static/js/orders/dashboard/erp-dashboard-detail-dom.js:809 |  |  |  |
| erp-dashboard-detail-dom.js /api/orders/copy | static/js/orders/dashboard/erp-dashboard-detail-dom.js:871 |  |  |  |
| erp-dashboard-detail-dom.js /edit/ | static/js/orders/dashboard/erp-dashboard-detail-dom.js:885 |  |  |  |
| erp-dashboard-detail-dom.js /api/update_order_field | static/js/orders/dashboard/erp-dashboard-detail-dom.js:915 |  |  |  |
| erp-dashboard-gateway.js /api/files/view/${f.key} | static/js/orders/dashboard/erp-dashboard-gateway.js:9 |  |  |  |
| erp-dashboard-gateway.js /api/files/thumb/${text}${query} | static/js/orders/dashboard/erp-dashboard-gateway.js:24 |  |  |  |
| erp-dashboard-gateway.js /api/files/download/${f.key} | static/js/orders/dashboard/erp-dashboard-gateway.js:28 |  |  |  |
| order-change-history.js /api/orders/ | static/js/orders/order-change-history.js:28 |  |  |  |

## 화면 요소 (171)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| search.js <button> data-foms-search-recent-term | static/js/foms/search.js:74 |  |  |  |
| search.js <input> class= | static/js/foms/search.js:167, static/js/foms/search.js:207, static/js/foms/search.js:347 |  |  |  |
| erp-dashboard-core.js <button> class=btn btn-sm ${activeCls} | static/js/orders/dashboard/erp-dashboard-core.js:287 | type=button onclick=selectAttachmentCategory('${key}') |  |  |
| erp-dashboard-core.js <img> class=img-fluid rounded ` : ` | static/js/orders/dashboard/erp-dashboard-core.js:327 | onclick=openAttachmentFromCategory('${__activeAttachmentCategory}', ${index}) |  |  |
| erp-dashboard-core.js <button> class=btn btn-outline-secondary 미리보기 | static/js/orders/dashboard/erp-dashboard-core.js:345 | type=button onclick=openAttachmentFromCategory('${__activeAttachmentCategory}', ${index}) |  |  |
| erp-dashboard-core.js <a> href=${downloadUrl} 다운로드 | static/js/orders/dashboard/erp-dashboard-core.js:349 |  |  |  |
| erp-dashboard-detail-dom.js <input> class=form-control form-control-sm 클릭하면 값이 복사됩니다. | static/js/orders/dashboard/erp-dashboard-detail-dom.js:178, static/js/orders/dashboard/erp-dashboard-detail-dom.js:182, static/js/orders/dashboard/erp-dashboard-detail-dom.js:186, static/js/orders/dashboard/erp-dashboard-detail-dom.js:190, static/js/orders/dashboard/erp-dashboard-detail-dom.js:194, static/js/orders/dashboard/erp-dashboard-detail-dom.js:198, static/js/orders/dashboard/erp-dashboard-detail-dom.js:202, static/js/orders/dashboard/erp-dashboard-detail-dom.js:206, static/js/orders/dashboard/erp-dashboard-detail-dom.js:210, static/js/orders/dashboard/erp-dashboard-detail-dom.js:214 |  |  |  |
| erp-dashboard-detail-dom.js <textarea> class=form-control form-control-sm ${escapeHtml(safeValue(item.extra_input) | static/js/orders/dashboard/erp-dashboard-detail-dom.js:218 |  |  |  |
| erp-dashboard-detail-dom.js <input> id=erp-deposit-amount-${orderId} | static/js/orders/dashboard/erp-dashboard-detail-dom.js:235 | type=text |  |  |
| erp-dashboard-detail-dom.js <button> class=btn btn-outline-primary btn-sm | static/js/orders/dashboard/erp-dashboard-detail-dom.js:336 | onclick=openDraftsmanAssignModal(' + orderId + ') |  |  |
| erp-dashboard-detail-dom.js <a> href=${workbenchUrl} | static/js/orders/dashboard/erp-dashboard-detail-dom.js:391 |  |  |  |
| erp-dashboard-detail-dom.js <a> href=/erp/drawing-workbench/${orderId}?tab=requests | static/js/orders/dashboard/erp-dashboard-detail-dom.js:395 |  |  |  |
| erp-dashboard-detail-dom.js <button> class=btn btn-warning | static/js/orders/dashboard/erp-dashboard-detail-dom.js:412 | onclick=openRevisionRequestModal(' + orderId + ') |  |  |
| erp-dashboard-detail-dom.js <input> name=alert_type | static/js/orders/dashboard/erp-dashboard-detail-dom.js:599 |  |  |  |
| order-change-history.js <summary> class=foms-change-set-fold__summary 최초 입력 | static/js/orders/order-change-history.js:102 |  |  |  |
| order-change-history.js <button> class=btn btn-sm btn-outline-secondary ms-2 되돌리기 | static/js/orders/order-change-history.js:130 |  |  |  |
| order-change-history.js <input> class=form-control form-control-sm | static/js/orders/order-change-history.js:149 |  |  |  |
| order-change-history.js <button> class=btn btn-sm btn-primary mt-1 me-1 되돌리기 실행 | static/js/orders/order-change-history.js:155 |  |  |  |
| order-change-history.js <button> class=btn btn-sm btn-outline-secondary mt-1 취소 | static/js/orders/order-change-history.js:160 |  |  |  |
| dashboard_filters.html <form> id=erp-filters-form | templates/orders/partials/dashboard_filters.html:2 |  |  |  |
| dashboard_filters.html <input> name=alert_type | templates/orders/partials/dashboard_filters.html:4 | type=hidden |  |  |
| dashboard_filters.html <input> name=q | templates/orders/partials/dashboard_filters.html:13 | type=text |  |  |
| dashboard_filters.html <button> aria-label=검색 검색 | templates/orders/partials/dashboard_filters.html:14 | type=submit |  |  |
| dashboard_filters.html <select> name=stage | templates/orders/partials/dashboard_filters.html:20 | onchange=this.form.submit() |  |  |
| dashboard_filters.html <select> name=team | templates/orders/partials/dashboard_filters.html:31 | onchange=this.form.submit() |  |  |
| dashboard_filters.html <input> id=f-urgent | templates/orders/partials/dashboard_filters.html:44 | type=checkbox onchange=this.form.submit() |  |  |
| dashboard_filters.html <input> id=f-has-alert | templates/orders/partials/dashboard_filters.html:48 | type=checkbox onchange=this.form.submit() |  |  |
| dashboard_filters.html <input> id=f-mine | templates/orders/partials/dashboard_filters.html:52 | type=checkbox onchange=this.form.submit() |  |  |
| dashboard_filters.html <a> href={{ url_for('erp_dashboard.erp_dashboard') }} | templates/orders/partials/dashboard_filters.html:58 |  |  |  |
| dashboard_grid.html <select> id=erp-grid-bulk-status | templates/orders/partials/dashboard_grid.html:23 |  |  |  |
| dashboard_grid.html <button> id=erp-grid-bulk-apply | templates/orders/partials/dashboard_grid.html:30 | type=button |  |  |
| dashboard_grid.html <button> id=erp-grid-copy-selected | templates/orders/partials/dashboard_grid.html:31 | type=button |  |  |
| dashboard_grid.html <button> id=erp-grid-reset-column-widths | templates/orders/partials/dashboard_grid.html:36 | type=button |  |  |
| dashboard_grid.html <input> id=erp-grid-select-all 전체 선택 | templates/orders/partials/dashboard_grid.html:55 | type=checkbox |  |  |
| dashboard_grid.html <input> data-order-id={{ o.id }} 주문 선택 | templates/orders/partials/dashboard_grid.html:75 | type=checkbox |  |  |
| dashboard_grid.html <a> href={{ url_for(bs.link_endpoint, **bs.link_params) }} {{ bs.link_label }} | templates/orders/partials/dashboard_grid.html:109 |  |  |  |
| dashboard_grid.html <a> data-graft-slot={{ o.id }} | templates/orders/partials/dashboard_grid.html:116, templates/orders/partials/dashboard_grid.html:152, templates/orders/partials/dashboard_grid.html:353 |  |  |  |
| dashboard_grid.html <button> data-order-id={{ o.id }} {{ o.current_quest.retransition_label }} | templates/orders/partials/dashboard_grid.html:125, templates/orders/partials/dashboard_grid.html:175 | type=button |  |  |
| dashboard_grid.html <button> data-bs-toggle=collapse | templates/orders/partials/dashboard_grid.html:135 | type=button |  |  |
| dashboard_grid.html <button> data-order-id={{ o.id }} | templates/orders/partials/dashboard_grid.html:201 |  |  |  |
| dashboard_grid.html <button> data-order-id={{ order_id_approve }} {{ o.current_quest.approve_label or '확인' | templates/orders/partials/dashboard_grid.html:227 |  |  |  |
| dashboard_grid.html <a> href={{ url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=o.id) }}?tab=timeline | templates/orders/partials/dashboard_grid.html:342 |  |  |  |
| dashboard_grid.html <input> data-order-id={{ o.id }} 실측일 변경 | templates/orders/partials/dashboard_grid.html:421 | type=date |  |  |
| dashboard_grid.html <input> data-order-id={{ o.id }} - | templates/orders/partials/dashboard_grid.html:428, templates/orders/partials/dashboard_grid.html:449 | type=date |  |  |
| dashboard_grid.html <input> data-order-id={{ o.id }} 시공일 변경 | templates/orders/partials/dashboard_grid.html:442 | type=date |  |  |
| dashboard_grid.html <a> href={{ url_for('order_edit.edit_order', order_id=order_id_detail) }}?open=erp-order 제품 상세정보 | templates/orders/partials/dashboard_grid.html:478 |  |  |  |
| dashboard_grid.html <button> data-bs-toggle=collapse 열기 | templates/orders/partials/dashboard_grid.html:488 | type=button |  |  |
| dashboard_grid.html <a> href={{ url_for('erp_dashboard.erp_dashboard', page=page-1, stage=filters.get('stage') or '', q=filters.get('q') or '', urgent=filters.get('urgent') or '', has_alert=filters.get('has_alert') or '', alert_type=filters.get('alert_type') or '', team=filters.get('team') or '', mine=filters.get('mine') or '', sort=filters.get('sort') or '', dir=filters.get('dir') or '') }} aria-label=Previous Previous | templates/orders/partials/dashboard_grid.html:519 |  |  |  |
| dashboard_grid.html <a> href={{ url_for('erp_dashboard.erp_dashboard', page=p, stage=filters.get('stage') or '', q=filters.get('q') or '', urgent=filters.get('urgent') or '', has_alert=filters.get('has_alert') or '', alert_type=filters.get('alert_type') or '', team=filters.get('team') or '', mine=filters.get('mine') or '', sort=filters.get('sort') or '', dir=filters.get('dir') or '') }} {{ p }} | templates/orders/partials/dashboard_grid.html:538 |  |  |  |
| dashboard_grid.html <a> href={{ url_for('erp_dashboard.erp_dashboard', page=page+1, stage=filters.get('stage') or '', q=filters.get('q') or '', urgent=filters.get('urgent') or '', has_alert=filters.get('has_alert') or '', alert_type=filters.get('alert_type') or '', team=filters.get('team') or '', mine=filters.get('mine') or '', sort=filters.get('sort') or '', dir=filters.get('dir') or '') }} aria-label=Next Next | templates/orders/partials/dashboard_grid.html:543 |  |  |  |
| dashboard_history_more.html <a> data-erp-history-more 전체 이력에 {{ history_more.count }}건 더 있어요 · | templates/orders/partials/dashboard_history_more.html:4 |  |  |  |
| dashboard_main.html <a> href={{ url_for('order_pages.add_order', open='erp-order') }} | templates/orders/partials/dashboard_main.html:46 |  |  |  |
| dashboard_main.html <a> href={{ url_for('order_pages.index') }} | templates/orders/partials/dashboard_main.html:51 |  |  |  |
| dashboard_main.html <div> data-alert-type=urgent | templates/orders/partials/dashboard_main.html:79 |  |  |  |
| dashboard_main.html <div> data-alert-type=measurement_d4 | templates/orders/partials/dashboard_main.html:90 |  |  |  |
| dashboard_main.html <div> data-alert-type=construction_d3 | templates/orders/partials/dashboard_main.html:101 |  |  |  |
| dashboard_main.html <div> data-alert-type=production_d2 | templates/orders/partials/dashboard_main.html:112 |  |  |  |
| dashboard_main.html <div> data-stage={{ step.label }} 클릭하면 '{{ step.label }}' 단계만 표시 | templates/orders/partials/dashboard_main.html:129 |  |  |  |
| dashboard_mobile_filter_sheet.html <button> data-bs-toggle=offcanvas | templates/orders/partials/dashboard_mobile_filter_sheet.html:42 | type=button |  |  |
| dashboard_mobile_filter_sheet.html <a> href={{ _base_url }}?{{ _dq_keep_qs }} | templates/orders/partials/dashboard_mobile_filter_sheet.html:58 |  |  |  |
| dashboard_mobile_filter_sheet.html <a> href={{ _base_url }}?stage={{ step.label¦urlencode }}&{{ _dq_keep_qs }} | templates/orders/partials/dashboard_mobile_filter_sheet.html:67 |  |  |  |
| dashboard_mobile_filter_sheet.html <button> data-bs-dismiss=offcanvas 닫기 | templates/orders/partials/dashboard_mobile_filter_sheet.html:86 | type=button |  |  |
| dashboard_mobile_filter_sheet.html <form> action={{ _base_url }} | templates/orders/partials/dashboard_mobile_filter_sheet.html:89 |  |  |  |
| dashboard_mobile_filter_sheet.html <input> name=view | templates/orders/partials/dashboard_mobile_filter_sheet.html:90 | type=hidden |  |  |
| dashboard_mobile_filter_sheet.html <input> id=erp-dashboard-mobile-filter-q | templates/orders/partials/dashboard_mobile_filter_sheet.html:93 | type=search |  |  |
| dashboard_mobile_filter_sheet.html <select> id=erp-dashboard-mobile-filter-stage | templates/orders/partials/dashboard_mobile_filter_sheet.html:104 |  |  |  |
| dashboard_mobile_filter_sheet.html <select> id=erp-dashboard-mobile-filter-team | templates/orders/partials/dashboard_mobile_filter_sheet.html:114 |  |  |  |
| dashboard_mobile_filter_sheet.html <select> id=erp-dashboard-mobile-filter-alert | templates/orders/partials/dashboard_mobile_filter_sheet.html:127 |  |  |  |
| dashboard_mobile_filter_sheet.html <select> id=erp-dashboard-mobile-filter-sort | templates/orders/partials/dashboard_mobile_filter_sheet.html:138 |  |  |  |
| dashboard_mobile_filter_sheet.html <input> name=today | templates/orders/partials/dashboard_mobile_filter_sheet.html:147 | type=checkbox |  |  |
| dashboard_mobile_filter_sheet.html <input> name=urgent | templates/orders/partials/dashboard_mobile_filter_sheet.html:151 | type=checkbox |  |  |
| dashboard_mobile_filter_sheet.html <input> name=has_alert | templates/orders/partials/dashboard_mobile_filter_sheet.html:155 | type=checkbox |  |  |
| dashboard_mobile_filter_sheet.html <a> href={{ _base_url }}?view=queue 초기화 | templates/orders/partials/dashboard_mobile_filter_sheet.html:161 |  |  |  |
| dashboard_mobile_filter_sheet.html <button> class=foms-btn foms-btn--primary 적용 | templates/orders/partials/dashboard_mobile_filter_sheet.html:162 | type=submit |  |  |
| dashboard_mobile_tower.html <button> data-foms-day-tile 오늘 목록 | templates/orders/partials/dashboard_mobile_tower.html:33 | type=button |  |  |
| dashboard_mobile_tower.html <button> data-foms-sheet-close 목록 닫기 | templates/orders/partials/dashboard_mobile_tower.html:42 | type=button |  |  |
| dashboard_mobile_tower.html <button> data-foms-day-step=-1 전날 | templates/orders/partials/dashboard_mobile_tower.html:47 | type=button |  |  |
| dashboard_mobile_tower.html <button> data-foms-day-step=1 다음날 | templates/orders/partials/dashboard_mobile_tower.html:57 | type=button |  |  |
| dashboard_mobile_tower.html <button> data-foms-sheet-close 닫기 | templates/orders/partials/dashboard_mobile_tower.html:60 | type=button |  |  |
| dashboard_mobile_tower.html <button> data-foms-day-tab=all 전체 | templates/orders/partials/dashboard_mobile_tower.html:65 | type=button |  |  |
| dashboard_mobile_tower.html <button> data-foms-day-tab=construction 시공 | templates/orders/partials/dashboard_mobile_tower.html:68 | type=button |  |  |
| dashboard_mobile_tower.html <button> data-foms-day-tab=measure 실측 | templates/orders/partials/dashboard_mobile_tower.html:71 | type=button |  |  |
| dashboard_mobile_tower.html <button> data-foms-day-tab=as AS | templates/orders/partials/dashboard_mobile_tower.html:74 | type=button |  |  |
| dashboard_mobile_tower.html <a> data-foms-day-queue 작업 목록에서 {{ ct.today_count }}건 보기 → | templates/orders/partials/dashboard_mobile_tower.html:82 |  |  |  |
| dashboard_mobile_tower.html <button> data-foms-colors-close 닫기 | templates/orders/partials/dashboard_mobile_tower.html:93 | type=button |  |  |
| dashboard_mobile_tower.html <form> data-foms-colors-form | templates/orders/partials/dashboard_mobile_tower.html:94 |  |  |  |
| dashboard_mobile_tower.html <input> name=yellow_from aria-label=노랑 기준 만원 노랑 기준 만원 | templates/orders/partials/dashboard_mobile_tower.html:101 | type=text |  |  |
| dashboard_mobile_tower.html <input> name=pink_from aria-label=분홍 기준 만원 분홍 기준 만원 | templates/orders/partials/dashboard_mobile_tower.html:107 | type=text |  |  |
| dashboard_mobile_tower.html <input> name=enabled | templates/orders/partials/dashboard_mobile_tower.html:113 | type=checkbox |  |  |
| dashboard_mobile_tower.html <button> class=foms-tower__colors-save 저장 | templates/orders/partials/dashboard_mobile_tower.html:116 | type=submit |  |  |
| dashboard_mobile_tower.html <a> href={{ url_for('erp_dashboard.erp_dashboard', view='queue', **g.filter) }} | templates/orders/partials/dashboard_mobile_tower.html:131 |  |  |  |
| dashboard_mobile_tower.html <a> href={{ url_for('erp_dashboard.erp_dashboard', mine='1', view='queue') }} | templates/orders/partials/dashboard_mobile_tower.html:150 |  |  |  |
| dashboard_mobile_tower.html <a> href={{ url_for('erp_dashboard.erp_dashboard', stage='주문접수', view='queue') }} | templates/orders/partials/dashboard_mobile_tower.html:154 |  |  |  |
| dashboard_mobile_tower.html <a> data-graft-tile | templates/orders/partials/dashboard_mobile_tower.html:161 |  |  |  |
| dashboard_mobile_tower.html <summary> class= 📊 단계별 주문 ({{ total_orders }}건) | templates/orders/partials/dashboard_mobile_tower.html:174 |  |  |  |
| dashboard_mobile_tower.html <a> href={{ url_for('erp_dashboard.erp_dashboard', stage=step.label, view='queue') }} | templates/orders/partials/dashboard_mobile_tower.html:177 |  |  |  |
| dashboard_mobile_tower.html <a> href={{ url_for('erp_dashboard.erp_dashboard', view='queue') }} 전체 작업 목록 열기 → | templates/orders/partials/dashboard_mobile_tower.html:188 |  |  |  |
| dashboard_mobile_tower.html <a> href={{ url_for('order_pages.add_order', open='erp-order', wizard=1) }} aria-label=주문 생성 주문 생성 | templates/orders/partials/dashboard_mobile_tower.html:193 |  |  |  |
| dashboard_mobile_tower_calendar.html <button> data-foms-cal-month={{ cal.prev or '' }} 지난달 | templates/orders/partials/dashboard_mobile_tower_calendar.html:14 | type=button |  |  |
| dashboard_mobile_tower_calendar.html <button> data-foms-cal-month={{ cal.next or '' }} 다음달 | templates/orders/partials/dashboard_mobile_tower_calendar.html:18 | type=button |  |  |
| dashboard_mobile_tower_calendar.html <button> data-foms-cal-month 이번 달 | templates/orders/partials/dashboard_mobile_tower_calendar.html:24 | type=button |  |  |
| dashboard_mobile_tower_calendar.html <button> data-foms-colors-open 칸 색 기준 | templates/orders/partials/dashboard_mobile_tower_calendar.html:27 | type=button |  |  |
| dashboard_mobile_tower_calendar.html <button> data-foms-day-tile {{ c.aria }} | templates/orders/partials/dashboard_mobile_tower_calendar.html:62 | type=button |  |  |
| dashboard_mobile_tower_field_list.html <a> href={{ url_for('erp_dashboard.erp_order_mobile_detail', order_id=row.id) }} | templates/orders/partials/dashboard_mobile_tower_field_list.html:20 |  |  |  |
| dashboard_mobile_tower_field_list.html <a> href=tel:{{ row.phone ¦ replace('-', '') ¦ replace(' ', '') }} aria-label={{ row.name }} 고객에게 전화 {{ row.name }} 고객에게 전화 | templates/orders/partials/dashboard_mobile_tower_field_list.html:38 |  |  |  |
| dashboard_mobile_v2_body.html <a> href={{ _base_url }}?view=queue 전체 | templates/orders/partials/dashboard_mobile_v2_body.html:63 |  |  |  |
| dashboard_mobile_v2_body.html <a> href={{ _base_url }}?view=queue&status=ON_HOLD 보류 | templates/orders/partials/dashboard_mobile_v2_body.html:65 |  |  |  |
| dashboard_mobile_v2_body.html <a> href={{ _base_url }}?view=queue&status=RECHECK 재확인 | templates/orders/partials/dashboard_mobile_v2_body.html:67 |  |  |  |
| dashboard_mobile_v2_body.html <button> data-foms-lastcall-filter 부재중 | templates/orders/partials/dashboard_mobile_v2_body.html:70 | type=button |  |  |
| dashboard_mobile_v2_body.html <a> href={{ _base_url }}?{{ _chip_params¦join('&') }}&page={{ page + 1 }} 더 보기 ({{ page }}/{{ total_pages }}) | templates/orders/partials/dashboard_mobile_v2_body.html:88 |  |  |  |
| dashboard_mobile_v2_body.html <a> href={{ risk_frame.back_href }} ← 위험 주문 | templates/orders/partials/dashboard_mobile_v2_body.html:100 |  |  |  |
| dashboard_mobile_v2_body.html <a> href={{ _base_url }}?view=queue 필터 초기화 | templates/orders/partials/dashboard_mobile_v2_body.html:107 |  |  |  |
| dashboard_mobile_v2_body.html <a> href={{ url_for('order_pages.add_order', open='erp-order', wizard=1) }} aria-label=주문 생성 주문 생성 | templates/orders/partials/dashboard_mobile_v2_body.html:111 |  |  |  |
| dashboard_modals.html <button> data-bs-dismiss=modal Close | templates/orders/partials/dashboard_modals.html:7, templates/orders/partials/dashboard_modals.html:31, templates/orders/partials/dashboard_modals.html:53 | type=button |  |  |
| dashboard_modals.html <button> data-bs-dismiss=modal | templates/orders/partials/dashboard_modals.html:14 | type=button |  |  |
| dashboard_modals.html <button> data-bs-dismiss=modal 취소 | templates/orders/partials/dashboard_modals.html:40, templates/orders/partials/dashboard_modals.html:90 | type=button |  |  |
| dashboard_modals.html <button> class=btn btn-primary 저장 | templates/orders/partials/dashboard_modals.html:41 | type=button onclick=saveDraftsmanAssignment() |  |  |
| dashboard_modals.html <button> id=drawing-revision-preview-expand | templates/orders/partials/dashboard_modals.html:68 | type=button |  |  |
| dashboard_modals.html <select> id=drawing-revision-target-key | templates/orders/partials/dashboard_modals.html:74 |  |  |  |
| dashboard_modals.html <textarea> id=drawing-revision-note | templates/orders/partials/dashboard_modals.html:81 |  |  |  |
| dashboard_modals.html <input> id=drawing-revision-files | templates/orders/partials/dashboard_modals.html:86 | type=file |  |  |
| dashboard_modals.html <button> class=btn btn-danger | templates/orders/partials/dashboard_modals.html:91 | type=button onclick=submitDrawingRevision() |  |  |
| history_dashboard_body.html <a> href={{ url_for('order_pages.index') }} | templates/orders/partials/history_dashboard_body.html:121 |  |  |  |
| history_dashboard_body.html <form> action={{ _history_base }} | templates/orders/partials/history_dashboard_body.html:144 |  |  |  |
| history_dashboard_body.html <input> name=from_search | templates/orders/partials/history_dashboard_body.html:145 | type=hidden |  |  |
| history_dashboard_body.html <input> name=q | templates/orders/partials/history_dashboard_body.html:151 | type=text |  |  |
| history_dashboard_body.html <select> name=stage | templates/orders/partials/history_dashboard_body.html:156 |  |  |  |
| history_dashboard_body.html <input> name=date_from | templates/orders/partials/history_dashboard_body.html:173 | type=date |  |  |
| history_dashboard_body.html <input> name=date_to | templates/orders/partials/history_dashboard_body.html:175 | type=date |  |  |
| history_dashboard_body.html <button> class=erp-pro-btn erp-pro-btn--primary w-100 | templates/orders/partials/history_dashboard_body.html:179 | type=submit |  |  |
| history_dashboard_body.html <i> data-order-id={{ o.id }} 주문 상세 보기 | templates/orders/partials/history_dashboard_body.html:237 |  |  |  |
| history_dashboard_body.html <a> href={{ url_for('order_edit.edit_order', order_id=o.id) }}?open=erp-order 상세보기 | templates/orders/partials/history_dashboard_body.html:251 |  |  |  |
| history_dashboard_body.html <a> href=?page={{ page - 1 }}&{{ _pager_prefix }} 이전 | templates/orders/partials/history_dashboard_body.html:274 |  |  |  |
| history_dashboard_body.html <a> href=?page={{ p }}&{{ _pager_prefix }} {{ p }} | templates/orders/partials/history_dashboard_body.html:281 |  |  |  |
| history_dashboard_body.html <a> href=?page={{ page + 1 }}&{{ _pager_prefix }} 다음 | templates/orders/partials/history_dashboard_body.html:285 |  |  |  |
| history_dashboard_body.html <a> href={{ url_for('order_pages.add_order', open='erp-order', wizard=1) }} aria-label=주문 생성 주문 생성 | templates/orders/partials/history_dashboard_body.html:343 |  |  |  |
| history_detail_content.html <input> class=form-control form-control-sm | templates/orders/partials/history_detail_content.html:18, templates/orders/partials/history_detail_content.html:22, templates/orders/partials/history_detail_content.html:26, templates/orders/partials/history_detail_content.html:30, templates/orders/partials/history_detail_content.html:34 |  |  |  |
| history_mobile_filters.html <form> action={{ _h_base }} | templates/orders/partials/history_mobile_filters.html:27, templates/orders/partials/history_mobile_filters.html:83 |  |  |  |
| history_mobile_filters.html <input> name=from_search | templates/orders/partials/history_mobile_filters.html:29, templates/orders/partials/history_mobile_filters.html:85 | type=hidden |  |  |
| history_mobile_filters.html <input> name=stage | templates/orders/partials/history_mobile_filters.html:32 | type=hidden |  |  |
| history_mobile_filters.html <input> name=date_from | templates/orders/partials/history_mobile_filters.html:35 | type=hidden |  |  |
| history_mobile_filters.html <input> name=date_to | templates/orders/partials/history_mobile_filters.html:38 | type=hidden |  |  |
| history_mobile_filters.html <input> id=erp-history-search-q | templates/orders/partials/history_mobile_filters.html:41 | type=text |  |  |
| history_mobile_filters.html <button> aria-label=검색 검색 | templates/orders/partials/history_mobile_filters.html:49 | type=submit |  |  |
| history_mobile_filters.html <button> data-bs-toggle=offcanvas | templates/orders/partials/history_mobile_filters.html:52 | type=button |  |  |
| history_mobile_filters.html <a> href={{ _h_base }}?{{ _h_keep_qs }} 전체 | templates/orders/partials/history_mobile_filters.html:64 |  |  |  |
| history_mobile_filters.html <a> href={{ _h_base }}?stage={{ code }}&{{ _h_keep_qs }} {{ label }} | templates/orders/partials/history_mobile_filters.html:66 |  |  |  |
| history_mobile_filters.html <button> data-bs-dismiss=offcanvas 닫기 | templates/orders/partials/history_mobile_filters.html:80 | type=button |  |  |
| history_mobile_filters.html <input> id=erp-history-mobile-search-drawer | templates/orders/partials/history_mobile_filters.html:89 | type=text |  |  |
| history_mobile_filters.html <select> id=erp-history-mobile-stage | templates/orders/partials/history_mobile_filters.html:99 |  |  |  |
| history_mobile_filters.html <input> id=erp-history-mobile-date-from | templates/orders/partials/history_mobile_filters.html:109 | type=date |  |  |
| history_mobile_filters.html <input> id=erp-history-mobile-date-to | templates/orders/partials/history_mobile_filters.html:116 | type=date |  |  |
| history_mobile_filters.html <a> href={{ _h_base }} 초기화 | templates/orders/partials/history_mobile_filters.html:125 |  |  |  |
| history_mobile_filters.html <button> class=btn btn-primary 적용 | templates/orders/partials/history_mobile_filters.html:126 | type=submit |  |  |
| history_tablet_sheet.html <a> href={{ url_for('order_edit.edit_order', order_id=o.id) }}?open=erp-order | templates/orders/partials/history_tablet_sheet.html:76 |  | 뺌: 줄을 누르면 옆에 뜨는 태블릿 주문 보기 창 | 빼기로 하심(2026-12-25) |
| tablet_dashboard_sheet.html <span> data-order-id={{ o.id }} 첨부 파일 미리보기 | templates/orders/partials/tablet_dashboard_sheet.html:63 |  |  |  |
| tablet_dashboard_sheet.html <a> href={{ url_for('order_edit.edit_order', order_id=o.id) }}?open=erp-order aria-label=첨부 추가 첨부 추가 | templates/orders/partials/tablet_dashboard_sheet.html:70 |  |  |  |
| tablet_dashboard_sheet.html <a> href=tel:{{ phone_digits }} aria-label=전화 전화 | templates/orders/partials/tablet_dashboard_sheet.html:84 |  |  |  |
| tablet_dashboard_sheet.html <a> href={{ url_for('order_edit.edit_order', order_id=o.id) }}?open=erp-order | templates/orders/partials/tablet_dashboard_sheet.html:89 |  |  |  |
| tablet_dashboard_sheet.html <a> href={{ url_for(bs.link_endpoint, **bs.link_params) }} {{ bs.link_label }} | templates/orders/partials/tablet_dashboard_sheet.html:93 |  |  |  |
| tablet_dashboard_sheet.html <button> class=foms-tsheet-foot__btn foms-tsheet-foot__btn--pri | templates/orders/partials/tablet_dashboard_sheet.html:95, templates/orders/partials/tablet_dashboard_sheet.html:97 | type=button |  |  |
| tablet_dashboard_sheet.html <button> data-order-id={{ o.id }} | templates/orders/partials/tablet_dashboard_sheet.html:102, templates/orders/partials/tablet_dashboard_sheet.html:109 | type=button |  |  |
| tablet_dashboard_sheet.html <button> class=foms-tsheet-foot__btn foms-tsheet-foot__btn--pri {{ q.approve_label or '확인' }} | templates/orders/partials/tablet_dashboard_sheet.html:105 | type=button |  |  |
| tablet_dashboard_sheet.html <button> class=foms-tsheet-foot__btn foms-tsheet-foot__btn--pri {{ (q.approve_label if q else '') or '확인 | templates/orders/partials/tablet_dashboard_sheet.html:112 | type=button |  |  |
| tablet_dashboard_topbar.html <a> href={{ url_for('erp_map.map_view') }} | templates/orders/partials/tablet_dashboard_topbar.html:27 |  |  |  |
| tablet_dashboard_topbar.html <a> href={{ url_for('order_pages.add_order', open='erp-order') }} | templates/orders/partials/tablet_dashboard_topbar.html:30 |  |  |  |
| tablet_workqueue_grid.html <input> data-order-id={{ o.id }} 주문 선택 | templates/orders/partials/tablet_workqueue_grid.html:51 | type=checkbox |  |  |
| tablet_workqueue_grid.html <a> data-graft-slot={{ o.id }} | templates/orders/partials/tablet_workqueue_grid.html:71 |  |  |  |
| tablet_workqueue_grid.html <a> href={{ url_for('erp_dashboard.erp_dashboard', page=page-1, stage=filters.get('stage') or '', q=filters.get('q') or '', urgent=filters.get('urgent') or '', has_alert=filters.get('has_alert') or '', alert_type=filters.get('alert_type') or '', team=filters.get('team') or '', mine=filters.get('mine') or '') }} aria-label=Previous Previous | templates/orders/partials/tablet_workqueue_grid.html:111 |  |  |  |
| tablet_workqueue_grid.html <a> href={{ url_for('erp_dashboard.erp_dashboard', page=p, stage=filters.get('stage') or '', q=filters.get('q') or '', urgent=filters.get('urgent') or '', has_alert=filters.get('has_alert') or '', alert_type=filters.get('alert_type') or '', team=filters.get('team') or '', mine=filters.get('mine') or '') }} {{ p }} | templates/orders/partials/tablet_workqueue_grid.html:130 |  |  |  |
| tablet_workqueue_grid.html <a> href={{ url_for('erp_dashboard.erp_dashboard', page=page+1, stage=filters.get('stage') or '', q=filters.get('q') or '', urgent=filters.get('urgent') or '', has_alert=filters.get('has_alert') or '', alert_type=filters.get('alert_type') or '', team=filters.get('team') or '', mine=filters.get('mine') or '') }} aria-label=Next Next | templates/orders/partials/tablet_workqueue_grid.html:135 |  |  |  |

## JS 누르는 자리 (15)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| search.js [data-foms-search-open] | static/js/foms/search.js:281 |  |  |  |
| search.js [data-foms-search-close] | static/js/foms/search.js:292 |  |  |  |
| search.js [data-foms-search-clear] | static/js/foms/search.js:298 |  |  |  |
| search.js .foms-search-overlay__tab | static/js/foms/search.js:314 |  |  |  |
| search.js [data-foms-search-recent-term] | static/js/foms/search.js:321 |  |  |  |
| search.js [data-search-history-fallback] | static/js/foms/search.js:333 |  |  |  |
| search.js [data-search-result] | static/js/foms/search.js:340 |  |  |  |
| erp-dashboard-detail-dom.js .drawing-target-card | static/js/orders/dashboard/erp-dashboard-detail-dom.js:693 |  |  |  |
| erp-dashboard-detail-dom.js .erp-btn-approve-team | static/js/orders/dashboard/erp-dashboard-detail-dom.js:703 |  |  |  |
| erp-dashboard-detail-dom.js .erp-btn-approve-assignee | static/js/orders/dashboard/erp-dashboard-detail-dom.js:714 |  |  |  |
| erp-dashboard-detail-dom.js .erp-btn-attachments-preview | static/js/orders/dashboard/erp-dashboard-detail-dom.js:723 |  |  |  |
| erp-dashboard-detail-dom.js tr | static/js/orders/dashboard/erp-dashboard-detail-dom.js:751 |  |  |  |
| erp-dashboard-detail-dom.js .erp-grid-order-check | static/js/orders/dashboard/erp-dashboard-detail-dom.js:785 |  |  |  |
| erp-dashboard-detail-dom.js a, button, select, textarea, label | static/js/orders/dashboard/erp-dashboard-detail-dom.js:786 |  |  |  |
| erp-dashboard-detail-dom.js td[data-label="경보"] | static/js/orders/dashboard/erp-dashboard-detail-dom.js:787 |  |  |  |

## 화면이 넘기는 주소 (6)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dashboard_grid.html data-foms-sheet-url | templates/orders/partials/dashboard_grid.html | {{ url_for('erp_dashboard.erp_dashboard_tablet_sheet', order_id=o.id) }} |  |  |
| dashboard_mobile_tower.html data-foms-cal-endpoint | templates/orders/partials/dashboard_mobile_tower.html | {{ url_for('erp_dashboard.erp_dashboard_field_calendar') }} |  |  |
| dashboard_mobile_tower.html data-foms-day-endpoint | templates/orders/partials/dashboard_mobile_tower.html | {{ url_for('erp_dashboard.erp_dashboard_field_ops') }} |  |  |
| dashboard_mobile_tower.html data-foms-colors-endpoint | templates/orders/partials/dashboard_mobile_tower.html | {{ url_for('erp_dashboard.erp_dashboard_calendar_colors_save') }} |  |  |
| history_dashboard_body.html data-foms-sheet-url | templates/orders/partials/history_dashboard_body.html | {{ url_for('erp_history.history_tablet_sheet', order_id=o.id) }} | 뺌: 줄을 누르면 옆에 뜨는 태블릿 주문 보기 창 | 빼기로 하심(2026-12-25) |
| tablet_workqueue_grid.html data-foms-sheet-url | templates/orders/partials/tablet_workqueue_grid.html | {{ url_for('erp_dashboard.erp_dashboard_tablet_sheet', order_id=o.id) }} |  |  |

## 설정 (3)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| REDIS_URL | foms/services/jobs/queue.py |  |  |  |
| CHANNEL_DESK_URL | foms/web/orders/dashboard.py |  |  |  |
| FOMS_TABLET_SPLIT_VIEW_ENABLED | foms/web/orders/dashboard.py |  |  |  |

## DB 칸 (64)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/orders/calendar.py, foms/services/erp_dashboard_search.py, foms/services/foms_unified_search.py, foms/services/history_read_model.py, foms/services/orders/calendar_company_load.py, foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py, foms/web/orders/dashboard.py, foms/web/orders/history.py |  |  |  |
| orders.received_date | foms/api/orders/calendar.py, foms/services/orders/dashboard_read_model.py |  |  |  |
| orders.customer_name | foms/api/orders/calendar.py, foms/services/erp_dashboard_search.py, foms/services/foms_unified_search.py, foms/web/orders/dashboard.py, foms/web/orders/history.py |  |  |  |
| orders.phone | foms/api/orders/calendar.py, foms/services/erp_dashboard_search.py, foms/services/foms_unified_search.py, foms/web/orders/history.py |  |  |  |
| orders.address | foms/api/orders/calendar.py, foms/services/erp_dashboard_search.py, foms/services/foms_unified_search.py, foms/web/orders/history.py |  |  |  |
| orders.product | foms/api/orders/calendar.py, foms/services/erp_dashboard_search.py, foms/services/foms_unified_search.py, foms/web/orders/dashboard.py |  |  |  |
| orders.options | foms/api/orders/calendar.py, foms/services/orders/calendar_company_load.py |  |  |  |
| orders.status | foms/api/orders/calendar.py, foms/services/foms_unified_search.py, foms/services/orders/dashboard_read_model.py, foms/web/orders/dashboard.py, foms/web/orders/history.py |  |  |  |
| orders.measurement_date | foms/api/orders/calendar.py, foms/services/foms_unified_search.py |  |  |  |
| orders.measurement_time | foms/api/orders/calendar.py |  |  |  |
| orders.completion_date | foms/api/orders/calendar.py |  |  |  |
| orders.scheduled_date | foms/api/orders/calendar.py |  |  |  |
| orders.as_received_date | foms/api/orders/calendar.py |  |  |  |
| orders.as_completed_date | foms/api/orders/calendar.py |  |  |  |
| orders.regional_memo | foms/api/orders/calendar.py |  |  |  |
| orders.lat | foms/api/orders/calendar.py |  |  |  |
| orders.lng | foms/api/orders/calendar.py |  |  |  |
| orders.geocode_status | foms/api/orders/calendar.py |  |  |  |
| orders.address_hash | foms/api/orders/calendar.py |  |  |  |
| orders.raw_order_text | foms/api/orders/calendar.py |  |  |  |
| order_schedule_dates.id | foms/api/orders/calendar.py, foms/services/orders/calendar_company_load.py, foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py |  |  |  |
| order_schedule_dates.order_id | foms/api/orders/calendar.py, foms/services/orders/calendar_company_load.py, foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py |  |  |  |
| order_schedule_dates.date | foms/api/orders/calendar.py, foms/services/orders/calendar_company_load.py, foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py |  |  |  |
| orders.manager_name | foms/services/erp_dashboard_search.py, foms/services/foms_unified_search.py, foms/web/orders/history.py |  |  |  |
| orders.partner_org_id | foms/services/erp_dashboard_search.py |  |  |  |
| orders.is_erp_order | foms/services/erp_dashboard_search.py, foms/services/foms_unified_search.py, foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py, foms/web/orders/dashboard.py |  |  |  |
| orders.structured_data | foms/services/erp_dashboard_search.py, foms/services/foms_unified_search.py, foms/services/orders/calendar_company_load.py, foms/services/orders/dashboard_control_tower.py, foms/web/orders/dashboard.py, foms/web/orders/history.py |  |  |  |
| orders.erp_phone_digits | foms/services/erp_dashboard_search.py, foms/services/foms_unified_search.py |  |  |  |
| orders.created_at | foms/services/foms_unified_search.py, foms/services/history_read_model.py, foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py, foms/web/orders/history.py |  |  |  |
| orders.blueprint_image_url | foms/services/foms_unified_search.py |  |  |  |
| orders.erp_stage_code | foms/services/foms_unified_search.py, foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py, foms/web/orders/history.py |  |  |  |
| system_settings.setting_key | foms/services/orders/calendar_amount_colors.py |  |  |  |
| system_settings.setting_value | foms/services/orders/calendar_amount_colors.py |  |  |  |
| system_settings.description | foms/services/orders/calendar_amount_colors.py |  |  |  |
| system_settings.version | foms/services/orders/calendar_amount_colors.py |  |  |  |
| order_schedule_dates.kind | foms/services/orders/calendar_company_load.py, foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py |  |  |  |
| orders.is_self_measurement | foms/services/orders/dashboard_control_tower.py |  |  |  |
| orders.regional_sales_order_upload | foms/services/orders/dashboard_control_tower.py |  |  |  |
| orders.regional_blueprint_sent | foms/services/orders/dashboard_control_tower.py |  |  |  |
| orders.regional_order_upload | foms/services/orders/dashboard_control_tower.py |  |  |  |
| orders.measurement_completed | foms/services/orders/dashboard_control_tower.py |  |  |  |
| orders.erp_construction_date | foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py, foms/web/orders/dashboard.py |  |  |  |
| orders.erp_stage_updated_at | foms/services/orders/dashboard_control_tower.py, foms/services/orders/dashboard_read_model.py, foms/web/orders/dashboard.py |  |  |  |
| orders.erp_measurement_date | foms/services/orders/dashboard_read_model.py, foms/web/orders/dashboard.py |  |  |  |
| orders.erp_urgent | foms/services/orders/dashboard_read_model.py |  |  |  |
| order_assignments.id | foms/services/orders/dashboard_read_model.py |  |  |  |
| order_assignments.order_id | foms/services/orders/dashboard_read_model.py |  |  |  |
| order_assignments.domain | foms/services/orders/dashboard_read_model.py |  |  |  |
| order_assignments.user_id | foms/services/orders/dashboard_read_model.py |  |  |  |
| order_assignments.active | foms/services/orders/dashboard_read_model.py |  |  |  |
| order_attachments.id | foms/services/orders/dashboard_read_model.py |  |  |  |
| order_attachments.order_id | foms/services/orders/dashboard_read_model.py |  |  |  |
| order_attachments.created_at | foms/services/orders/dashboard_read_model.py |  |  |  |
| order_attachments.user_id | foms/services/orders/dashboard_read_model.py |  |  |  |
| users.id | foms/services/orders/dashboard_read_model.py |  |  |  |
| users.username | foms/services/orders/dashboard_read_model.py |  |  |  |
| users.team | foms/services/orders/dashboard_read_model.py |  |  |  |
| users.created_at | foms/services/orders/dashboard_read_model.py |  |  |  |
| erp_action_proposals.id | foms/web/orders/dashboard.py |  |  |  |
| erp_action_proposals.action | foms/web/orders/dashboard.py |  |  |  |
| erp_action_proposals.order_id | foms/web/orders/dashboard.py |  |  |  |
| erp_action_proposals.preview | foms/web/orders/dashboard.py |  |  |  |
| erp_action_proposals.status | foms/web/orders/dashboard.py |  |  |  |
| erp_action_proposals.base_version | foms/web/orders/dashboard.py |  |  |  |
