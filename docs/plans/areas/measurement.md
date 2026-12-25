# 기능 목록: 실측

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (16)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /erp/measurement | foms/web/measurement/dashboard.py:289 | 저장 · 표 external_order_links, notifications, order_assignments, order_attachments, order_events, order_freelancer_links, order_schedule_dates, orders, production_runs, system_settings, users | foms/areas/measure/routes/page.py (erp_measurement_dashboard) |  |
| GET /api/address/search | foms/api/address.py:83 | 바깥 foms/api/address.py | 뺌: 공용 틀 몫. 새 지도도 이 주소를 그대로 부른다 | 옛 주소와 코드가 그대로 맡고, 새 화면도 그것을 부른다 |
| GET /api/erp/measurement/summary | foms/api/measurement/routes.py:257 | 표 order_freelancer_links, order_schedule_dates, orders, system_settings | foms/areas/measure/routes/api.py (api_erp_measurement_summary) |  |
| POST /api/erp/measurement/update/<int:order_id> | foms/api/measurement/routes.py:407 | 대기열 order_address_geocode, side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/measure/routes/api.py (api_erp_measurement_update) |  |
| GET /api/erp/measurement/undated | foms/api/measurement/routes.py:534 | 표 order_freelancer_links, orders, system_settings | foms/areas/measure/routes/api.py (api_erp_measurement_undated) |  |
| GET /map_view | foms/api/erp_map.py:333 |  | foms/areas/site_map/routes/page.py (map_view) |  |
| GET /api/map_data | foms/api/erp_map.py:430 | 대기열 geocode_order_address · 바깥 common/address_converter.py · 저장 · 표 order_freelancer_links, order_schedule_dates, orders, system_settings | foms/areas/site_map/routes/data.py (api_map_data) |  |
| GET /erp/api/users | foms/api/erp_map.py:529 | 표 users | 뺌: 공용 틀 몫. 도면 · 완료 화면이 쓴다 | 실측 화면은 쓰지 않는다 |
| GET /api/generate_map | foms/api/erp_map.py:546 | 대기열 geocode_order_address · 바깥 common/address_converter.py · 저장 · 표 order_freelancer_links, order_schedule_dates, orders, system_settings | foms/areas/site_map/routes/fallback.py (api_generate_map) |  |
| GET /api/calculate_route | foms/api/erp_map.py:661 | 바깥 common/address_converter.py | foms/areas/site_map/routes/data.py (api_calculate_route) |  |
| POST /api/orders/<int:order_id>/update_address | foms/api/erp_map.py:685 | 대기열 order_address_geocode, side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/site_map/routes/address.py (api_update_order_address) |  |
| GET /regional_dashboard | foms/web/measurement/dashboard.py:752 | 표 order_assignments, order_events, orders, users | foms/areas/regional/routes/page.py (regional_dashboard) |  |
| GET /metropolitan_dashboard | foms/web/measurement/dashboard.py:909 | 표 orders | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| GET /self_measurement_dashboard | foms/web/measurement/dashboard.py:1109 | 표 order_assignments, orders | foms/areas/regional/routes/page.py (self_measurement_dashboard) |  |
| POST /api/regional-share/<int:order_id>/send | foms/api/regional_share.py:60 | 대기열 side_effect · 저장 · 표 domain_side_effect_outbox, order_events, order_share_tokens, orders, security_logs, users | foms/areas/regional/routes/share.py (regional_share_send) |  |
| POST /api/regional-share/<int:order_id>/dismiss | foms/api/regional_share.py:109 | 저장 · 표 order_events, orders, security_logs | foms/areas/regional/routes/share.py (regional_share_dismiss) |  |

## 뒤에서 도는 일 (7)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/common/address_converter.py, foms/services/common/address_query.py, foms/services/common/geocode_config.py, foms/services/geocode_delivery_handler.py, foms/services/geocode_helpers.py, foms/services/measurement_manager_colors.py, foms/services/notifications/measure_same_day.py, foms/services/notifications/measure_same_day_delivery.py, foms/services/notifications/measure_same_day_payload.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_auto_share_worker.py | 뺌: 워커와 예약 작업은 옛 자리에서 돈다 | 옛 함수가 그대로 남아 돈다 |
| installer_pay_distances.main | tools/cron/installer_pay_distances.py:79 | 닿는 파일 foms/services/common/address_converter.py, foms/services/common/address_query.py, foms/services/common/geocode_config.py, foms/services/geocode_helpers.py | 뺌: 워커와 예약 작업은 옛 자리에서 돈다 | 옛 함수가 그대로 남아 돈다 |
| tasks.geocode_order_address | foms/services/jobs/tasks.py:196 | 닿는 파일 foms/services/common/address_converter.py, foms/services/common/address_query.py, foms/services/common/geocode_config.py, foms/services/geocode_helpers.py | 뺌: 워커와 예약 작업은 옛 자리에서 돈다 | 옛 함수가 그대로 남아 돈다 |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/measurement_manager_colors.py, foms/services/notifications/regional_missing_alert.py | 뺌: 워커와 예약 작업은 옛 자리에서 돈다 | 옛 함수가 그대로 남아 돈다 |
| tasks.run_naver_refresh_task | foms/services/jobs/tasks.py:524 | 닿는 파일 foms/services/measurement_dates.py, foms/services/orders/measure_progress.py | 뺌: 워커와 예약 작업은 옛 자리에서 돈다 | 옛 함수가 그대로 남아 돈다 |
| tasks.run_naver_backfill_task | foms/services/jobs/tasks.py:566 | 닿는 파일 foms/services/measurement_dates.py, foms/services/orders/measure_progress.py | 뺌: 워커와 예약 작업은 옛 자리에서 돈다 | 옛 함수가 그대로 남아 돈다 |
| tasks.run_naver_order_sync_task | foms/services/jobs/tasks.py:607 | 닿는 파일 foms/services/measurement_dates.py, foms/services/orders/measure_progress.py | 뺌: 워커와 예약 작업은 옛 자리에서 돈다 | 옛 함수가 그대로 남아 돈다 |

## 빌려 쓰는 곳 (78)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/construction/item_done.py → visit_check.normalize_visit_date | foms/api/construction/item_done.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_map.py → map._enqueue_missing_measurement_geocodes | foms/api/cs/as_map.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_map.py → map_generator.FOMSMapGenerator | foms/api/cs/as_map.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_map.py → map_snapshot.apply_as_map_display_fields | foms/api/cs/as_map.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_map.py → map_snapshot.build_as_incomplete_map_query | foms/api/cs/as_map.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/cs/as_map.py → map_snapshot.build_measurement_snapshot | foms/api/cs/as_map.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → geocode_helpers.extract_address_from_structured_data | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → order_geocode.reset_order_geocode_on_address_change | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → regional_auto_share.TRANSFER_UPLOAD_FIELD | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → regional_auto_share.after_drawing_upload | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/direct_upload.py → regional_auto_share.is_transfer_upload | foms/api/files/direct_upload.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → regional_auto_share.TRANSFER_UPLOAD_FIELD | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → regional_auto_share.after_drawing_upload | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/files/order_routes.py → regional_auto_share.is_transfer_upload | foms/api/files/order_routes.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/installer_pay/settings_api.py → address_converter.FOMSAddressConverter | foms/api/installer_pay/settings_api.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → measure_same_day.build_measure_same_day_payload | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → measurement_visit.measurement_visit_response | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → regional.update_regional_memo_response | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/__init__.py → regional.update_regional_status_response | foms/api/orders/__init__.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/orders/nearby.py → address_converter.FOMSAddressConverter | foms/api/orders/nearby.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/quest.py → regional_checklist.mark_checklist_flag | foms/api/quest.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/share.py → regional_share.regional_share_bp | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → address_converter.FOMSAddressConverter | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/shipment/recommendations.py → geocode_helpers.get_order_display_address | foms/api/shipment/recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/queries/mine.py → measurement_undated.measurement_undated_clause | foms/areas/my_tasks/queries/mine.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/my_tasks/service/undated.py → measurement_undated.is_measurement_undated | foms/areas/my_tasks/service/undated.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → address.address_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → erp_map.erp_map_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → measurement.erp_measurement_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → measurement.dashboards_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → measurement.erp_measurement_dashboard_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → measure_notice.measure_sent | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/ai_staff/sweeps.py → measurement_read_model.measurement_schedule_on_dates | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction/tablet_first_cells.py → address_query.strip_sido | foms/services/construction/tablet_first_cells.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → geocode_config.KAKAO_JS_API_KEY | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/construction_notice.py → measure_notice.md_weekday_label | foms/services/erp_actions/construction_notice.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_actions/preview.py → measure_notice.action_key | foms/services/erp_actions/preview.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_template_filters.py → measurement_time.measurement_glance_time_key | foms/services/erp_template_filters.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/estimate_service.py → measurement_manager_colors.normalize_measurement_manager_key | foms/services/estimate_service.py | 견적 계산기 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/distance.py → address_converter.FOMSAddressConverter | foms/services/installer_pay/distance.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/distance.py → geocode_helpers.STATUS_SUCCESS | foms/services/installer_pay/distance.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/distance.py → geocode_helpers.compute_address_hash | foms/services/installer_pay/distance.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/distance.py → geocode_helpers.extract_address_from_order | foms/services/installer_pay/distance.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/installer_pay/month_extras.py → geocode_helpers.extract_address_from_order | foms/services/installer_pay/month_extras.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/bulk_dispatch.py → measurement_read_model.apply_measurement_dashboard_order_scope | foms/services/integrations/naver_commerce/bulk_dispatch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/claim_watch.py → measure_progress.judge_measure_progress | foms/services/integrations/naver_commerce/claim_watch.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/ghost_orders.py → measure_progress.judge_measure_progress | foms/services/integrations/naver_commerce/ghost_orders.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/order_candidates.py → address_query.match_key | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/integrations/naver_commerce/order_candidates.py → address_query.unit_address_key | foms/services/integrations/naver_commerce/order_candidates.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → geocode_helpers.GEOCODE_OUTCOME_SKIPPED | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → geocode_helpers.apply_geocode_to_order | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_order_change.py → geocode_helpers.extract_address_from_structured_data | foms/services/notifications/drawing_order_change.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/haud_consult_alert.py → regional_missing_alert.eligible_recipient_ids | foms/services/notifications/haud_consult_alert.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/installer_notices.py → geocode_helpers.get_order_display_address | foms/services/notifications/installer_notices.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → measure_same_day_payload.measure_same_day_link | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → regional_missing_alert.NOTIFICATION_TYPE | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/link_target.py → regional_missing_orders.MISSING_ORDERS_URL | foms/services/notifications/link_target.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_date_sync.py → measure_same_day.detect_same_day_additions | foms/services/order_date_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_date_sync.py → measure_same_day.register_measure_same_day_listener | foms/services/order_date_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_control_tower.py → measurement_time.measurement_glance_time_key | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/open_order_lookup.py → address_query.same_unit_address | foms/services/orders/open_order_lookup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/open_order_lookup.py → address_query.unit_address_key | foms/services/orders/open_order_lookup.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/order_create.py → order_geocode_outbox.enqueue_order_address_geocode | foms/services/orders/order_create.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/partners/info_edit.py → order_geocode.reset_order_geocode_on_address_change | foms/services/partners/info_edit.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/schedule_recommendations.py → address_converter.FOMSAddressConverter | foms/services/schedule_recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/schedule_recommendations.py → geocode_helpers.get_order_display_address | foms/services/schedule_recommendations.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/shipment_as_recommendation_cache.py → geocode_helpers.get_order_display_address | foms/services/shipment_as_recommendation_cache.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/as_dashboard.py → geocode_config.KAKAO_JS_API_KEY | foms/web/cs/as_dashboard.py | AS | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → order_geocode.apply_erp_order_site_address_to_sd | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → order_geocode.clear_order_geocode_coords | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → order_geocode.reset_order_geocode_on_address_change | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → regional_missing_orders.MISSING_ORDERS_EDIT_RETURN_URL | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → regional_missing_orders.MISSING_ORDERS_RETURN_TO | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/dashboard.py → geocode_config.KAKAO_JS_API_KEY | foms/web/shipment/dashboard.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_geocode_missing.py → geocode_candidates.build_missing_geocode_query | tools/ops/backfill_geocode_missing.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → geocode_delivery_handler.handle_geocode | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → measure_same_day_delivery.handle_measure_same_day_alert | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/run_domain_side_effect_outbox.py → regional_auto_share_worker.handle_regional_auto_share | tools/ops/run_domain_side_effect_outbox.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (16)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/services/common/template_warm.py → templates/measurement/metropolitan_dashboard.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| foms/services/common/template_warm.py → templates/measurement/partials/dashboard_main.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/measurement/partials/mobile_list.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/measurement/regional_dashboard.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/measurement/self_measurement_dashboard.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/balance_payment_method.py → static/js/foms/tablet-measure-form.js | foms/services/orders/balance_payment_method.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/orders/share-contract.js → static/js/measurement/image-export.js | static/js/orders/share-contract.js | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/brain/ds/layout.html → static/js/measurement/map-urgent-bridge.js | templates/brain/ds/layout.html | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-measure-done.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/csrf_bootstrap.html → templates/measurement/map_view.html | templates/partials/shared/csrf_bootstrap.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/erp-pro.html → static/css/contexts/orders/erp-order-measurement-panel.css | templates/partials/shared/css_bundles/erp-pro.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/foundation/foms-tablet-measurement.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/tablet-measure-form.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/layout_scripts.html → static/js/foms/tablet-measurement.js | templates/partials/shared/layout_scripts.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/status_select_options.html → static/css/measurement/complete-order-btn.css | templates/partials/shared/status_select_options.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partials/shared/status_select_options.html → static/js/measurement/complete-order-btn.js | templates/partials/shared/status_select_options.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 화면 요소 (224)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| tablet-measure-form.js <input> data-tmf-field= + fieldKey + | static/js/foms/tablet-measure-form.js:592, static/js/foms/tablet-measure-form.js:669 | type=checkbox | frontend/measure_form/fields.ts, frontend/measure_form/item-cards.ts 등 4곳 |  |
| tablet-measure-form.js <textarea> data-tmf-field= + fieldKey + ' + escapeHtml(opts.note) + " | static/js/foms/tablet-measure-form.js:617 |  | frontend/measure_form/fields.ts, frontend/measure_form/item-cards.ts 등 4곳 |  |
| tablet-measure-form.js <select> data-tmf-field= + fieldKey + + escapeHtml(opts.title ¦¦ | static/js/foms/tablet-measure-form.js:649 |  | frontend/measure_form/fields.ts, frontend/measure_form/item-cards.ts 등 4곳 |  |
| tablet-measure-form.js <input> data-tmf-amount= + amountKey + 연락처 특이 | static/js/foms/tablet-measure-form.js:715 | type=text | frontend/measure_form/fields.ts |  |
| tablet-measure-form.js <button> data-tmf-item= + idx + ' + (idx + 1) + ". " + escapeHtml(name) | static/js/foms/tablet-measure-form.js:764 | type=button | frontend/measure_form/form-clicks.ts, frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <button> data-tmf-add-item ' + ' | static/js/foms/tablet-measure-form.js:777 | type=button | frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <button> data-tmf-del-spec-row= + rowIdx + 규격 행 삭제 | static/js/foms/tablet-measure-form.js:800 | type=button | frontend/measure_form/form-clicks.ts, frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <input> data-tmf-spec= + dim + ' + ' | static/js/foms/tablet-measure-form.js:812 | type=text | frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <button> data-tmf-add-spec-row ' + ' | static/js/foms/tablet-measure-form.js:852 | type=button | frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <input> data-tmf-itemfield= + field + | static/js/foms/tablet-measure-form.js:875 | type=text | frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <input> data-tmf-itemfield=price | static/js/foms/tablet-measure-form.js:891 | type=text | frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <input> data-tmf-upload=item | static/js/foms/tablet-measure-form.js:903 | type=file | frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <input> data-foms-no-capture | static/js/foms/tablet-measure-form.js:905, static/js/foms/tablet-measure-form.js:995 | type=file | frontend/measure_form/item-cards.ts, frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <button> data-tmf-del-item= + state.activeItem + | static/js/foms/tablet-measure-form.js:927 | type=button | frontend/measure_form/form-clicks.ts, frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <input> data-tmf-field=product_name | static/js/foms/tablet-measure-form.js:935 | type=text | frontend/measure_form/item-cards.ts, frontend/measure_form/order-edits.ts |  |
| tablet-measure-form.js <textarea> data-tmf-itemfield=extra_input ' + escapeHtml(String(item.extra_input ¦ | static/js/foms/tablet-measure-form.js:954 |  | frontend/measure_form/item-cards.ts |  |
| tablet-measure-form.js <select> data-tmf-photo-cat ' + ATTACHMENT_CATEGORY_OPTIONS.map(func | static/js/foms/tablet-measure-form.js:987 |  | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <input> data-tmf-upload=scene | static/js/foms/tablet-measure-form.js:993 | type=file | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <summary> class=foms-tmf__acc-summary | static/js/foms/tablet-measure-form.js:1024, static/js/foms/tablet-measure-form.js:1099 |  | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <input> data-tmf-field= + directKey + | static/js/foms/tablet-measure-form.js:1065 | type=text | frontend/measure_form/fields.ts, frontend/measure_form/item-cards.ts 등 4곳 |  |
| tablet-measure-form.js <input> data-tmf-field=urgent_reason | static/js/foms/tablet-measure-form.js:1115 | type=text | frontend/measure_form/order-cards.ts, frontend/measure_form/order-edits.ts |  |
| tablet-measure-form.js <select> data-tmf-field=orderer_select ' + ordererSelectOptions().map(function | static/js/foms/tablet-measure-form.js:1136 |  | frontend/measure_form/order-cards.ts, frontend/measure_form/order-edits.ts |  |
| tablet-measure-form.js <input> data-tmf-field=orderer | static/js/foms/tablet-measure-form.js:1145 | type=text | frontend/measure_form/order-cards.ts, frontend/measure_form/order-edits.ts |  |
| tablet-measure-form.js <button> data-tmf-gen-text ' + ' | static/js/foms/tablet-measure-form.js:1200 | type=button | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <button> data-tmf-copy-text ' + ' | static/js/foms/tablet-measure-form.js:1202 | type=button | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <button> data-tmf-push-measurement ' + ' | static/js/foms/tablet-measure-form.js:1204 | type=button | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <button> data-tmf-push-drawing ' + ' | static/js/foms/tablet-measure-form.js:1206 | type=button | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <button> data-tmf-alimtalk-send ' + ' | static/js/foms/tablet-measure-form.js:1208 | type=button | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <button> data-tmf-share-open ' + ' | static/js/foms/tablet-measure-form.js:1210 | type=button | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <textarea> data-tmf-conversion ' + // 렌더 시점 자동 생성 금지 — 사용자가 [변환 텍스트 생성] | static/js/foms/tablet-measure-form.js:1213 |  | frontend/measure_form/order-cards.ts |  |
| tablet-measure-form.js <a> href= + editHref + ERP 편집 열기 | static/js/foms/tablet-measure-form.js:1231 |  | frontend/measure_form/tabs.ts |  |
| tablet-measure-form.js <button> data-tmf-overwrite 내 입력으로 저장 | static/js/foms/tablet-measure-form.js:1254 | type=button | frontend/measure_form/tabs.ts |  |
| tablet-measure-form.js <button> data-tmf-refresh 최신 내용 불러오기 | static/js/foms/tablet-measure-form.js:1255 | type=button | frontend/measure_form/tabs.ts |  |
| tablet-measure-form.js <button> data-tmf-photo= + idx + ' + inner + " | static/js/foms/tablet-measure-form.js:1380 | type=button | frontend/measure_form/form-clicks.ts, frontend/measure_form/photos.ts |  |
| tablet-measure-form.js <input> class= | static/js/foms/tablet-measure-form.js:2528 |  | frontend/measure_form/form-edits.ts (input) |  |
| tablet-measurement.js <a> class= 라 여기서 가로채지 않는다(tel:/새 탭 정상 동작). var tabB | static/js/foms/tablet-measurement.js:277 |  | 없앰: 기능이 아니라 옛 설명글이 잡힌 줄 | 해당 없음 |
| tablet-measurement.js <input> class= | static/js/foms/tablet-measurement.js:316 |  | frontend/measure_form/list-search.ts (input) |  |
| dashboard.js <a> class=btn btn-sm btn-outline-primary - | static/js/measurement/dashboard.js:213 |  | frontend/measure/board/undated.ts, frontend/site_map/kakao/popup.ts 등 9곳 |  |
| dashboard.js <a> class=dropdown-item | static/js/measurement/dashboard.js:396 |  | frontend/measure/board/manager-picker.ts, frontend/site_map/page/manager-edit.ts |  |
| dashboard.js <button> data-manager-action=clear | static/js/measurement/dashboard.js:533 |  | frontend/measure/board/cell-edit.ts |  |
| dashboard.js <button> class=measurement-manager-editor__icon-btn | static/js/measurement/dashboard.js:563 |  | frontend/measure/board/cell-edit.ts |  |
| dashboard.js <input> class= | static/js/measurement/dashboard.js:587 |  | frontend/measure/board/cell-edit.ts (createElement) |  |
| dashboard.js <input> class=measurement-manager-editor__input | static/js/measurement/dashboard.js:607 |  | frontend/measure/board/cell-edit.ts |  |
| image-export.js <a> class= | static/js/measurement/image-export.js:381 |  | frontend/measure/export/save-sheet.ts (createElement) |  |
| image-export.js <div> data-meas-export-target=1 | static/js/measurement/image-export.js:401, static/js/measurement/image-export.js:444 |  | frontend/measure/export/capture.ts |  |
| image-save-sheet.js <a> class= 는 "파일" 앱으로 가고, 홈 화면 앱(PWA)에서는 아예 동작하지 않는 | static/js/measurement/image-save-sheet.js:9 |  | 없앰: 기능이 아니라 옛 설명글이 잡힌 줄 | 해당 없음 |
| image-save-sheet.js <a> class= (blob) 이 Download 폴더에 저장하고, * 갤러리의 "Down | static/js/measurement/image-save-sheet.js:10 |  | 없앰: 기능이 아니라 옛 설명글이 잡힌 줄 | 해당 없음 |
| image-save-sheet.js <a> class= | static/js/measurement/image-save-sheet.js:54 |  | frontend/measure/export/save-sheet.ts (createElement) |  |
| image-save-sheet.js <div> id | static/js/measurement/image-save-sheet.js:145 |  | frontend/measure/export/save-sheet.ts (foms-meas-save-sheet) |  |
| image-save-sheet.js <button> class=foms-meas-save-sheet__btn foms-meas-save-sheet__btn--primary | static/js/measurement/image-save-sheet.js:161 |  | frontend/measure/export/save-sheet.ts |  |
| image-save-sheet.js <button> class=foms-meas-save-sheet__btn 카카오톡 등으로 보내기 | static/js/measurement/image-save-sheet.js:169 |  | frontend/measure/export/save-sheet.ts |  |
| image-save-sheet.js <button> class=foms-meas-save-sheet__close 닫기 | static/js/measurement/image-save-sheet.js:183 |  | frontend/measure/export/save-sheet.ts |  |
| manual-rows.js <button> class=btn btn-sm btn-outline-danger measurement-manual-delete ' + ' | static/js/measurement/manual-rows.js:138 | type=button | frontend/measure/board/manual-row-element.ts |  |
| map-mobile-sheet.js <div> class=fmm-detail-backdrop | static/js/measurement/map-mobile-sheet.js:178 |  | frontend/site_map/phone-sheet/detail.ts |  |
| map-view-kakao.js <button> class=btn btn-sm btn-secondary foms-kmap-routecalc__reset 초기화 | static/js/measurement/map-view-kakao.js:267 | type=button | frontend/site_map/kakao/route-calc.ts |  |
| map-view-kakao.js <button> aria-label=닫기 &times; | static/js/measurement/map-view-kakao.js:485, static/js/measurement/map-view-kakao.js:531 | type=button | frontend/site_map/kakao/popup.ts (aria-label="닫기") |  |
| map-view-kakao.js <button> class=btn btn-sm btn-outline-danger foms-kmap-popup__route ' + routeCalcBtnLabel(m) + ' | static/js/measurement/map-view-kakao.js:489 | type=button | frontend/site_map/kakao/popup.ts |  |
| map-view-kakao.js <button> class=btn btn-sm btn-primary foms-kmap-popup__detail 주문 상세 보기 | static/js/measurement/map-view-kakao.js:490 | type=button | frontend/site_map/kakao/popup.ts |  |
| map-view-kakao.js <button> data-order-id= + escapeHtml(m.id) + 상세 | static/js/measurement/map-view-kakao.js:523 | type=button | frontend/site_map/kakao/popup.ts, frontend/site_map/page/order-list.ts 등 18곳 |  |
| map-view-kakao.js <button> class=btn btn-sm btn-outline-danger foms-kmap-popup__route ' + routeCalcBtnLabel(markersInGroup[0]) | static/js/measurement/map-view-kakao.js:539 | type=button | frontend/site_map/kakao/popup.ts |  |
| map-view-kakao.js <button> class=btn btn-sm btn-primary foms-kmap-popup__expand 펼쳐 보기 | static/js/measurement/map-view-kakao.js:540 | type=button | frontend/site_map/kakao/popup.ts |  |
| map-view-kakao.js <span> data-cluster-badge=1 x | static/js/measurement/map-view-kakao.js:685 |  | frontend/site_map/kakao/overlaps.ts |  |
| measurement-sales-delivery.js <span> data-meas-sd-done 전달 완료됨 | static/js/measurement/measurement-sales-delivery.js:26 |  | frontend/measure/board/sales-delivery.ts, templates/measure/delivery_cards.html |  |
| mobile-glance-sheet-parts.js <div> data-meas-sheet-ph-h 실측 사진 | static/js/measurement/mobile-glance-sheet-parts.js:24 |  | frontend/measure/glance/sheet-card.ts |  |
| map_view.html <input> id=date-filter | templates/measurement/map_view.html:1342 | type=date | templates/site_map/header.html |  |
| map_view.html <select> id=as-bucket-filter AS 분류로 좁히기 | templates/measurement/map_view.html:1348 |  | templates/site_map/header.html |  |
| map_view.html <select> id=as-avail-days-filter 가능 요일 | templates/measurement/map_view.html:1360 |  | templates/site_map/header.html |  |
| map_view.html <select> id=as-avail-time-filter 가능 시간대 | templates/measurement/map_view.html:1367 |  | templates/site_map/header.html |  |
| map_view.html <select> id=status-filter | templates/measurement/map_view.html:1378 |  | templates/site_map/header.html |  |
| map_view.html <input> id=manager-filter | templates/measurement/map_view.html:1398 | type=text | templates/site_map/header.html |  |
| map_view.html <button> id=map-filter-reset 필터 초기화 | templates/measurement/map_view.html:1399 | type=button onclick=resetMapFilters() | templates/site_map/header.html |  |
| map_view.html <button> aria-label=새로고침 새로고침 | templates/measurement/map_view.html:1404 | type=button onclick=loadMap() | templates/site_map/header.html, frontend/measure/board/undated.ts 등 5곳 |  |
| map_view.html <button> aria-label=닫기 닫기 | templates/measurement/map_view.html:1408 | type=button onclick=closeMap() | frontend/site_map/kakao/popup.ts, frontend/site_map/page/order-list.ts 등 11곳 |  |
| map_view.html <input> id=map-search-input 아파트명, 동네명, 건물명 등으로 주문 필터 | templates/measurement/map_view.html:1417 | type=text | templates/site_map/header.html |  |
| map_view.html <button> aria-label=검색 검색 | templates/measurement/map_view.html:1419 | type=button onclick=loadMap() | frontend/site_map/page/address-edit.ts, frontend/site_map/page/filters.ts 등 10곳 |  |
| map_view.html <button> data-bs-dismiss=alert 닫기 | templates/measurement/map_view.html:1446 | type=button onclick=clearGeocodePoll() | templates/site_map/address_modal.html, templates/site_map/page.html 등 5곳 |  |
| map_view.html <button> class=btn btn-sm btn-outline-secondary | templates/measurement/map_view.html:1477 | onclick=closeOrderDetail() | frontend/site_map/page/manager-edit.ts, frontend/site_map/page/order-list.ts 등 8곳 |  |
| map_view.html <button> data-bs-dismiss=modal Close | templates/measurement/map_view.html:1494 | type=button | templates/site_map/address_modal.html, templates/measure/undated.html |  |
| map_view.html <input> id=map-address-edit-order-id | templates/measurement/map_view.html:1497 | type=hidden | templates/site_map/address_modal.html |  |
| map_view.html <input> id=map-address-query | templates/measurement/map_view.html:1524 | type=text | templates/site_map/address_modal.html |  |
| map_view.html <button> id=map-address-search-btn | templates/measurement/map_view.html:1526 | type=button | templates/site_map/address_modal.html |  |
| map_view.html <input> id=map-address-detail | templates/measurement/map_view.html:1532 | type=text | templates/site_map/address_modal.html |  |
| map_view.html <button> id=map-address-apply-btn | templates/measurement/map_view.html:1539 |  | templates/site_map/address_modal.html |  |
| map_view.html <button> data-bs-dismiss=modal | templates/measurement/map_view.html:1542 |  | templates/site_map/address_modal.html, templates/measure/undated.html |  |
| map_view.html <button> class=btn btn-primary 다시 시도 | templates/measurement/map_view.html:1832 | onclick=loadMap() | frontend/site_map/page/manager-edit.ts, frontend/site_map/page/notices.ts 등 7곳 |  |
| map_view.html <button> class=btn btn-sm ${editBtnClass} btn-edit-address ${editBtnTitle} | templates/measurement/map_view.html:2224, templates/measurement/map_view.html:2308 | onclick=event.stopPropagation(); openAddressEdit(${order.id}, '${escapeForJsString(order.address ¦¦ '')}'); | frontend/site_map/kakao/popup.ts, frontend/site_map/kakao/route-calc.ts 등 24곳 |  |
| map_view.html <button> data-order-id=${order.id} 담당자 지정 | templates/measurement/map_view.html:2317 |  | frontend/site_map/kakao/popup.ts, frontend/site_map/page/order-list.ts 등 18곳 |  |
| map_view.html <div> data-order-id=${order.id} | templates/measurement/map_view.html:2322 | onclick=selectOrder(${order.id}) | frontend/site_map/kakao/popup.ts, frontend/site_map/page/order-list.ts 등 18곳 |  |
| metropolitan_dashboard.html <a> href={{ url_for('order_pages.add_order') }} | templates/measurement/metropolitan_dashboard.html:12 |  | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <form> action={{ url_for('dashboards.metropolitan_dashboard') }} | templates/measurement/metropolitan_dashboard.html:22 |  | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <input> name=search_query | templates/measurement/metropolitan_dashboard.html:23 | type=text | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <button> class=btn btn-primary | templates/measurement/metropolitan_dashboard.html:24 | type=submit | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <button> class=btn btn-sm btn-outline-info 도면 보기 | templates/measurement/metropolitan_dashboard.html:148, templates/measurement/metropolitan_dashboard.html:247, templates/measurement/metropolitan_dashboard.html:336, templates/measurement/metropolitan_dashboard.html:425, templates/measurement/metropolitan_dashboard.html:505, templates/measurement/metropolitan_dashboard.html:595, templates/measurement/metropolitan_dashboard.html:681, templates/measurement/metropolitan_dashboard.html:771 | onclick=openBlueprintViewer({{ order.id }}) | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <select> data-order-id={{ order.id }} {{ assignable_status_options(METRO_BOARD | templates/measurement/metropolitan_dashboard.html:161, templates/measurement/metropolitan_dashboard.html:260, templates/measurement/metropolitan_dashboard.html:349, templates/measurement/metropolitan_dashboard.html:438, templates/measurement/metropolitan_dashboard.html:518, templates/measurement/metropolitan_dashboard.html:608 |  | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <input> data-order-id={{ order.id }} | templates/measurement/metropolitan_dashboard.html:179, templates/measurement/metropolitan_dashboard.html:187, templates/measurement/metropolitan_dashboard.html:268, templates/measurement/metropolitan_dashboard.html:276, templates/measurement/metropolitan_dashboard.html:357, templates/measurement/metropolitan_dashboard.html:365, templates/measurement/metropolitan_dashboard.html:524, templates/measurement/metropolitan_dashboard.html:529, templates/measurement/metropolitan_dashboard.html:534, templates/measurement/metropolitan_dashboard.html:615 | type=text | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id, return_to='metropolitan_dashboard') }} 수정 | templates/measurement/metropolitan_dashboard.html:194, templates/measurement/metropolitan_dashboard.html:283, templates/measurement/metropolitan_dashboard.html:372, templates/measurement/metropolitan_dashboard.html:449, templates/measurement/metropolitan_dashboard.html:539, templates/measurement/metropolitan_dashboard.html:625, templates/measurement/metropolitan_dashboard.html:713, templates/measurement/metropolitan_dashboard.html:805 |  | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <a> href=/?region=metropolitan&status=AS_RECEIVED | templates/measurement/metropolitan_dashboard.html:474 |  | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <a> href=/?region=metropolitan&status=ON_HOLD | templates/measurement/metropolitan_dashboard.html:564 |  | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <a> href=/?region=metropolitan | templates/measurement/metropolitan_dashboard.html:650 |  | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <button> class=btn btn-sm btn-light | templates/measurement/metropolitan_dashboard.html:737 | onclick=toggleCompletedOrders() | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| metropolitan_dashboard.html <button> data-bs-dismiss=toast Close | templates/measurement/metropolitan_dashboard.html:834 | type=button | 뺌: 빼기로 하심(2026-12-25) | 옛 화면은 옛 코드가 계속 연다 |
| dashboard_main.html <a> href={{ url_for('order_pages.add_order', open='erp-order') }} | templates/measurement/partials/dashboard_main.html:30 |  | templates/measure/header.html (order_pages.add_order) |  |
| dashboard_main.html <button> id=btn-export-image | templates/measurement/partials/dashboard_main.html:34 | type=button | templates/measure/header.html |  |
| dashboard_main.html <a> href={{ url_for('erp_dashboard.erp_dashboard') }} | templates/measurement/partials/dashboard_main.html:38 |  | templates/measure/header.html (erp_dashboard.erp_dashboard) |  |
| dashboard_main.html <a> href={{ url_for('order_pages.add_order', open='erp-order', wizard=1) }} aria-label=주문 생성 주문 생성 | templates/measurement/partials/dashboard_main.html:58 |  | templates/measure/body.html, templates/measure/header.html |  |
| dashboard_main.html <form> class=erp-pro-filter-form erp-pro-filter-form--inline-mobile erp-measurement-desktop-filters | templates/measurement/partials/dashboard_main.html:83 |  | templates/measure/filters.html |  |
| dashboard_main.html <input> name=q | templates/measurement/partials/dashboard_main.html:86 | type=text | templates/measure/filters.html, templates/measure/phone_filters.html |  |
| dashboard_main.html <input> name=date | templates/measurement/partials/dashboard_main.html:90 | type=date | templates/measure/filters.html, templates/measure/phone_filters.html |  |
| dashboard_main.html <input> id=measurement-date-from | templates/measurement/partials/dashboard_main.html:95 | type=date | templates/measure/filters.html |  |
| dashboard_main.html <input> id=measurement-date-to | templates/measurement/partials/dashboard_main.html:97 | type=date | templates/measure/filters.html |  |
| dashboard_main.html <select> name=manager_filter | templates/measurement/partials/dashboard_main.html:102 |  | templates/measure/filters.html |  |
| dashboard_main.html <button> class=erp-pro-btn erp-pro-btn--primary | templates/measurement/partials/dashboard_main.html:110 | type=submit | templates/measure/delivery_cards.html, templates/measure/filters.html 등 5곳 |  |
| dashboard_main.html <a> href=/erp/measurement?date={{ selected_date }}&q={{ search_q ¦ urlencode }}&open_map=1 | templates/measurement/partials/dashboard_main.html:114 |  | frontend/site_map/page/load-map.ts |  |
| dashboard_main.html <button> id=btn-undated-measurement | templates/measurement/partials/dashboard_main.html:119 | type=button | templates/measure/filters.html |  |
| dashboard_main.html <a> href={{ url_for('erp_measurement_dashboard.erp_measurement_dashboard') }} 초기화 | templates/measurement/partials/dashboard_main.html:134 |  | templates/measure/days.html (초기화) |  |
| dashboard_main.html <a> href={{ url_for('erp_measurement_dashboard.erp_measurement_dashboard', date=today_date, q=search_q or '') }} 오늘 | templates/measurement/partials/dashboard_main.html:136 |  | templates/measure/days.html (오늘) |  |
| dashboard_main.html <a> id=date-{{ item.date }} | templates/measurement/partials/dashboard_main.html:145 |  | templates/measure/days.html (date-{{ item.date }}) |  |
| dashboard_main.html <button> id=btn-reset-measurement-column-widths 컬럼 폭을 기본값으로 초기화 | templates/measurement/partials/dashboard_main.html:779 | type=button | templates/measure/notes.html |  |
| dashboard_main.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id, return_to='erp_measurement_dashboard') }}?open=erp-order 주문 상세 | templates/measurement/partials/dashboard_main.html:858 |  | templates/measure/row.html (order_edit.edit_order) |  |
| dashboard_main.html <i> data-order-id={{ r.id }} 주문 상세 보기 | templates/measurement/partials/dashboard_main.html:899 |  | frontend/measure/board/manual-row-element.ts, frontend/measure_form/tabs.ts 등 18곳 |  |
| dashboard_main.html <input> class=form-control form-control-sm 클릭하면 값이 복사됩니다. | templates/measurement/partials/dashboard_main.html:1014, templates/measurement/partials/dashboard_main.html:1019, templates/measurement/partials/dashboard_main.html:1024, templates/measurement/partials/dashboard_main.html:1029, templates/measurement/partials/dashboard_main.html:1034, templates/measurement/partials/dashboard_main.html:1039, templates/measurement/partials/dashboard_main.html:1044, templates/measurement/partials/dashboard_main.html:1049, templates/measurement/partials/dashboard_main.html:1054, templates/measurement/partials/dashboard_main.html:1059 |  | templates/measure/detail_products.html, frontend/site_map/page/manager-edit.ts 등 9곳 |  |
| dashboard_main.html <textarea> class=form-control form-control-sm {{ item.get('extra_input') or '' }} | templates/measurement/partials/dashboard_main.html:1065 |  | templates/measure/detail_products.html, frontend/site_map/page/manager-edit.ts 등 9곳 |  |
| dashboard_main.html <input> id=erp-deposit-amount 숫자 입력 시 1,000단위 쉼표가 적용됩니다. | templates/measurement/partials/dashboard_main.html:1081 | type=text | templates/measure/detail_products.html |  |
| dashboard_main.html <input> id=erp-discount-amount 숫자 입력 시 1,000단위 쉼표가 적용됩니다. | templates/measurement/partials/dashboard_main.html:1090 | type=text | templates/measure/detail_products.html |  |
| dashboard_main.html <div> data-group-key=measure_detail_{{ r.id }}_item_{{ item_idx }} | templates/measurement/partials/dashboard_main.html:1109 | onclick=openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index)) | templates/measure/detail_products.html |  |
| dashboard_main.html <a> href={{ url_for('order_edit.edit_order', order_id=sd_item.order_id, return_to='erp_measurement_dashboard') }}?open=erp-order AS 주문 상세 | templates/measurement/partials/dashboard_main.html:1138 |  | templates/measure/delivery_rows.html (order_edit.edit_order) |  |
| dashboard_main.html <button> data-bs-dismiss=modal 닫기 | templates/measurement/partials/dashboard_main.html:1184, templates/measurement/partials/dashboard_main.html:1218 | type=button | templates/measure/undated.html, templates/site_map/address_modal.html |  |
| mobile_dates.html <a> data-measurement-date-chip={{ item.date }} | templates/measurement/partials/mobile_dates.html:25 |  | templates/measure/phone_days.html |  |
| mobile_filters.html <form> action={{ measurement_base_url }} | templates/measurement/partials/mobile_filters.html:10, templates/measurement/partials/mobile_filters.html:70 |  | templates/measure/phone_filters.html (action="{{ measurement_base_url }}") |  |
| mobile_filters.html <input> name=mine | templates/measurement/partials/mobile_filters.html:12 | type=hidden | templates/measure/phone_filters.html |  |
| mobile_filters.html <input> name=date_from | templates/measurement/partials/mobile_filters.html:16 | type=hidden | templates/measure/filters.html, templates/measure/phone_filters.html |  |
| mobile_filters.html <input> name=date_to | templates/measurement/partials/mobile_filters.html:17 | type=hidden | templates/measure/filters.html, templates/measure/phone_filters.html |  |
| mobile_filters.html <input> name=date | templates/measurement/partials/mobile_filters.html:19 | type=hidden | templates/measure/filters.html, templates/measure/phone_filters.html |  |
| mobile_filters.html <input> id=erp-measurement-mobile-search | templates/measurement/partials/mobile_filters.html:22 | type=text | templates/measure/phone_filters.html |  |
| mobile_filters.html <button> aria-label=검색 검색 | templates/measurement/partials/mobile_filters.html:29 | type=submit | frontend/site_map/page/filters.ts, templates/measure/filters.html 등 10곳 |  |
| mobile_filters.html <button> data-bs-toggle=offcanvas | templates/measurement/partials/mobile_filters.html:32 | type=button | templates/measure/phone_filters.html |  |
| mobile_filters.html <a> data-foms-erp-no-shell=1 모든 날짜에서 찾기 | templates/measurement/partials/mobile_filters.html:47 |  | templates/measure/phone_filters.html |  |
| mobile_filters.html <a> href={{ measurement_today_url }} | templates/measurement/partials/mobile_filters.html:52 |  | templates/measure/phone_filters.html (measurement_today_url) |  |
| mobile_filters.html <a> href={{ measurement_map_url }} | templates/measurement/partials/mobile_filters.html:55 |  | templates/measure/phone_filters.html (measurement_map_url) |  |
| mobile_filters.html <button> data-bs-dismiss=offcanvas 닫기 | templates/measurement/partials/mobile_filters.html:67 | type=button | templates/measure/phone_filters.html |  |
| mobile_filters.html <input> id=erp-measurement-mobile-search-drawer | templates/measurement/partials/mobile_filters.html:73 | type=text | templates/measure/phone_filters.html |  |
| mobile_filters.html <input> id=erp-measurement-mobile-date | templates/measurement/partials/mobile_filters.html:84 | type=date | templates/measure/phone_filters.html |  |
| mobile_filters.html <a> href={{ measurement_base_url }} 초기화 | templates/measurement/partials/mobile_filters.html:93 |  | templates/measure/phone_filters.html (초기화) |  |
| mobile_filters.html <button> class=erp-pro-btn erp-pro-btn--primary 적용 | templates/measurement/partials/mobile_filters.html:94 | type=submit | templates/measure/phone_filters.html, templates/measure/filters.html 등 5곳 |  |
| mobile_list.html <button> data-meas-export-image | templates/measurement/partials/mobile_list.html:31 | type=button | templates/measure/phone_list.html |  |
| mobile_list.html <button> id=meas-glance-tab-0 | templates/measurement/partials/mobile_list.html:36 | type=button | templates/measure/phone_list.html |  |
| mobile_list.html <button> id=meas-glance-tab-{{ loop.index }} | templates/measurement/partials/mobile_list.html:42 | type=button | templates/measure/phone_list.html (meas-glance-tab-) |  |
| mobile_list.html <button> data-meas-glance-all={{ 'open' if _gv_open.closed else 'close' }} | templates/measurement/partials/mobile_list.html:54 | type=button | templates/measure/phone_list.html, frontend/measure/glance/groups.ts |  |
| mobile_list.html <button> data-meas-glance-tog | templates/measurement/partials/mobile_list.html:63 | type=button | templates/measure/phone_list.html |  |
| mobile_list.html <a> data-queue-card-call-link {{ g.manager_name }} 담당에게 전화 | templates/measurement/partials/mobile_list.html:69 |  | templates/measure/phone_list.html |  |
| mobile_list.html <button> data-meas-visit-toggle={{ o.id }} {{ o.customer_name or '고객' }} 실측 체크 | templates/measurement/partials/mobile_list.html:76 | type=button | templates/measure/phone_list.html |  |
| mobile_list.html <a> data-meas-glance-go={{ o.id }} | templates/measurement/partials/mobile_list.html:77 |  | templates/measure/phone_list.html |  |
| mobile_list.html <a> href=tel:{{ _sdp }} | templates/measurement/partials/mobile_list.html:94 |  | frontend/measure_form/list.ts, templates/measure/phone_list.html |  |
| mobile_list.html <button> data-meas-sheet-step=-1 이전 고객 | templates/measurement/partials/mobile_list.html:113 | type=button | templates/measure/phone_list.html |  |
| mobile_list.html <button> data-meas-sheet-step=1 다음 고객 | templates/measurement/partials/mobile_list.html:114 | type=button | templates/measure/phone_list.html |  |
| mobile_list.html <button> data-meas-sheet-close 닫기 | templates/measurement/partials/mobile_list.html:115 | type=button | templates/measure/phone_list.html |  |
| mobile_list.html <button> data-meas-sheet-check | templates/measurement/partials/mobile_list.html:119 | type=button | templates/measure/phone_list.html |  |
| mobile_list.html <a> href={{ url_for('erp_measurement_dashboard.erp_measurement_dashboard', date=_mnext_ns.date) }} 다음 예정 · {{ _mnext_ns.date }} · {{ _mnext | templates/measurement/partials/mobile_list.html:135 |  | templates/measure/phone_list.html (다음 예정) |  |
| regional_missing_orders.html <summary> class=regional-missing__summary | templates/measurement/partials/regional_missing_orders.html:3 |  | templates/regional/missing.html |  |
| regional_missing_orders.html <a> href={{ url_for('order_edit.edit_order', order_id=missing_order.order_id, return_to=missing_orders_return_to, open='erp-order' if missing_order.is_erp_order else None) }} aria-label=#{{ missing_order.order_id }} 주문 확인 {{ 'ERP Order 열기' if missing_order.is_er | templates/measurement/partials/regional_missing_orders.html:23 |  | templates/regional/missing.html, frontend/regional/filter-pending.ts 등 57곳 |  |
| regional_share_status.html <button> data-mode=retry 다시 보내기 | templates/measurement/partials/regional_share_status.html:21 | type=button | templates/regional/share.html, frontend/regional/share-status.ts |  |
| regional_share_status.html <button> data-mode=ask 보낼까요? | templates/measurement/partials/regional_share_status.html:31 | type=button | frontend/regional/share-status.ts, templates/regional/share.html |  |
| regional_share_status.html <button> id=erpRshareNo 보내지 않음 | templates/measurement/partials/regional_share_status.html:54 | type=button | templates/regional/share.html |  |
| regional_share_status.html <button> id=erpRshareYes 보내기 | templates/measurement/partials/regional_share_status.html:55 | type=button | templates/regional/share.html |  |
| sales_delivery_cards.html <select> data-meas-sd-manager-select={{ sd_item.order_id }} 전달 담당 바꾸기 | templates/measurement/partials/sales_delivery_cards.html:26 |  | templates/measure/delivery_cards.html |  |
| sales_delivery_cards.html <button> data-meas-sd-deliver={{ sd_item.order_id }} 전달 완료 | templates/measurement/partials/sales_delivery_cards.html:41 | type=button | templates/measure/delivery_cards.html |  |
| tablet_split_body.html <input> data-foms-tablet-measure-search 실측 고객 검색 | templates/measurement/partials/tablet_split_body.html:27 | type=search | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-measure-bucket=all 전체 {{ (tablet_bucket_counts.all if table | templates/measurement/partials/tablet_split_body.html:32 | type=button | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-measure-bucket=today 오늘 {{ (tablet_bucket_counts.today if tab | templates/measurement/partials/tablet_split_body.html:34 | type=button | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-measure-bucket=week 주간 {{ (tablet_bucket_counts.week if tabl | templates/measurement/partials/tablet_split_body.html:36 | type=button | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-measure-bucket=undated 미확정 {{ (tablet_bucket_counts.undated if | templates/measurement/partials/tablet_split_body.html:38 | type=button | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-order-id={{ r.id }} | templates/measurement/partials/tablet_split_body.html:49 | type=button | templates/measure/tablet.html, frontend/measure/board/manual-row-element.ts 등 18곳 |  |
| tablet_split_body.html <a> href={{ url_for('erp_measurement_dashboard.erp_measurement_dashboard', date=selected_date, q=search_q or '', open_map=1) }} | templates/measurement/partials/tablet_split_body.html:112 |  | templates/measure/tablet.html (open_map=1) |  |
| tablet_split_body.html <a> data-foms-tablet-measure-context-call 고객에게 전화 | templates/measurement/partials/tablet_split_body.html:143 |  | templates/measure/tablet.html |  |
| tablet_split_body.html <a> data-foms-tablet-measure-context-nav 현장 내비게이션 | templates/measurement/partials/tablet_split_body.html:147 |  | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-foms-tmf-tab=order 주문 (ERP) | templates/measurement/partials/tablet_split_body.html:155 | type=button | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-foms-tmf-tab=calc 계산기 | templates/measurement/partials/tablet_split_body.html:156 | type=button | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-foms-tmf-tab=estimate 견적서 | templates/measurement/partials/tablet_split_body.html:157 | type=button | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-foms-tablet-measure-complete | templates/measurement/partials/tablet_split_body.html:170 | type=button | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-foms-tmf-draft | templates/measurement/partials/tablet_split_body.html:174 | type=button | templates/measure/tablet.html |  |
| tablet_split_body.html <button> data-foms-tablet-measure-save | templates/measurement/partials/tablet_split_body.html:178 | type=button | templates/measure/tablet.html |  |
| regional_dashboard.html <form> action={{ url_for('dashboards.regional_dashboard') }} | templates/measurement/regional_dashboard.html:386 |  | templates/regional/body.html (dashboards.regional_dashboard) |  |
| regional_dashboard.html <input> name=search_query aria-label=지방 주문 통합 검색 지방 주문 통합 검색 | templates/measurement/regional_dashboard.html:388 | type=text | templates/regional/body.html |  |
| regional_dashboard.html <a> href={{ url_for('dashboards.regional_dashboard') }} aria-label=검색 초기화 검색 초기화 | templates/measurement/regional_dashboard.html:390 |  | templates/regional/body.html |  |
| regional_dashboard.html <button> class=btn btn-primary flex-shrink-0 text-nowrap | templates/measurement/regional_dashboard.html:392 | type=submit | templates/regional/body.html |  |
| regional_dashboard.html <a> data-jump-target=section-shipping 상차 예정 알림으로 이동 | templates/measurement/regional_dashboard.html:405 |  | templates/regional/jumpbar.html |  |
| regional_dashboard.html <a> data-jump-target=section-pending 진행 중인 주문으로 이동 | templates/measurement/regional_dashboard.html:411 |  | templates/regional/jumpbar.html |  |
| regional_dashboard.html <a> data-jump-target=section-as AS 접수로 이동 | templates/measurement/regional_dashboard.html:417 |  | templates/regional/jumpbar.html |  |
| regional_dashboard.html <a> data-jump-target=section-scheduled 설치 예정으로 이동 | templates/measurement/regional_dashboard.html:423 |  | templates/regional/jumpbar.html |  |
| regional_dashboard.html <a> data-jump-target=section-completed 완료된 주문으로 이동 | templates/measurement/regional_dashboard.html:428 |  | templates/regional/jumpbar.html |  |
| regional_dashboard.html <button> id=btn-export-shipping-image 현재 보이는 상차 예정 목록을 이미지로 저장 | templates/measurement/regional_dashboard.html:480 | type=button | templates/regional/shipping.html |  |
| regional_dashboard.html <button> class=btn btn-sm btn-info | templates/measurement/regional_dashboard.html:483, templates/measurement/regional_dashboard.html:696, templates/measurement/regional_dashboard.html:969, templates/measurement/regional_dashboard.html:1149 | type=button onclick=toggleCompletedConstructionType('하우드 시공') | templates/regional/completed.html, templates/regional/pending.html 등 4곳 |  |
| regional_dashboard.html <button> class=btn btn-sm btn-warning | templates/measurement/regional_dashboard.html:486, templates/measurement/regional_dashboard.html:699, templates/measurement/regional_dashboard.html:972, templates/measurement/regional_dashboard.html:1152 | type=button onclick=toggleCompletedConstructionType('협력사 시공') | templates/regional/completed.html, templates/regional/pending.html 등 4곳 |  |
| regional_dashboard.html <button> class=btn btn-sm btn-secondary | templates/measurement/regional_dashboard.html:489, templates/measurement/regional_dashboard.html:702, templates/measurement/regional_dashboard.html:975, templates/measurement/regional_dashboard.html:1155 | type=button onclick=toggleCompletedConstructionType('all') | templates/regional/completed.html, templates/regional/pending.html 등 5곳 |  |
| regional_dashboard.html <textarea> data-order-id={{ order.id }} {{ order.regional_memo or '' }} | templates/measurement/regional_dashboard.html:520, templates/measurement/regional_dashboard.html:737, templates/measurement/regional_dashboard.html:1009, templates/measurement/regional_dashboard.html:1188 |  | frontend/regional/share-status.ts, templates/regional/as.html 등 18곳 |  |
| regional_dashboard.html <button> class=btn btn-sm btn-outline-info 도면 보기 | templates/measurement/regional_dashboard.html:540 | onclick=openBlueprintViewer({{ order.id }}) | templates/regional/self_cells.html, templates/regional/shipping_rows.html |  |
| regional_dashboard.html <input> data-order-id={{ order.id }} | templates/measurement/regional_dashboard.html:561, templates/measurement/regional_dashboard.html:573, templates/measurement/regional_dashboard.html:585, templates/measurement/regional_dashboard.html:597, templates/measurement/regional_dashboard.html:610, templates/measurement/regional_dashboard.html:622, templates/measurement/regional_dashboard.html:642, templates/measurement/regional_dashboard.html:649, templates/measurement/regional_dashboard.html:764, templates/measurement/regional_dashboard.html:773, templates/measurement/regional_dashboard.html:785, templates/measurement/regional_dashboard.html:797, templates/measurement/regional_dashboard.html:809, templates/measurement/regional_dashboard.html:822, templates/measurement/regional_dashboard.html:834, templates/measurement/regional_dashboard.html:854, templates/measurement/regional_dashboard.html:861, templates/measurement/regional_dashboard.html:937, templates/measurement/regional_dashboard.html:1029, templates/measurement/regional_dashboard.html:1041, templates/measurement/regional_dashboard.html:1053, templates/measurement/regional_dashboard.html:1065, templates/measurement/regional_dashboard.html:1078, templates/measurement/regional_dashboard.html:1090, templates/measurement/regional_dashboard.html:1110, templates/measurement/regional_dashboard.html:1115, templates/measurement/regional_dashboard.html:1212, templates/measurement/regional_dashboard.html:1254, templates/measurement/regional_dashboard.html:1261 | type=date | frontend/regional/share-status.ts, templates/regional/as.html 등 18곳 |  |
| regional_dashboard.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id, return_to='regional_dashboard') }} 수정 | templates/measurement/regional_dashboard.html:656, templates/measurement/regional_dashboard.html:868, templates/measurement/regional_dashboard.html:944, templates/measurement/regional_dashboard.html:1120, templates/measurement/regional_dashboard.html:1268 |  | templates/regional/pending.html (return_to='regional_dashboard') |  |
| regional_dashboard.html <button> class=btn btn-sm btn-success | templates/measurement/regional_dashboard.html:683 | type=button onclick=toggleMeasurementStatus('completed') | templates/regional/pending.html, templates/regional/shipping.html |  |
| regional_dashboard.html <button> class=btn btn-sm btn-danger | templates/measurement/regional_dashboard.html:686 | type=button onclick=toggleMeasurementStatus('pending') | templates/regional/pending.html |  |
| regional_dashboard.html <button> class=btn btn-sm btn-outline-secondary | templates/measurement/regional_dashboard.html:689 | type=button onclick=toggleMeasurementStatus('all') | templates/regional/missing.html, templates/regional/pending.html 등 8곳 |  |
| regional_dashboard.html <a> href=/?region=regional | templates/measurement/regional_dashboard.html:707 |  | templates/regional/pending.html |  |
| regional_dashboard.html <a> href={{ url_for('erp_as_page.erp_as_dashboard') }} | templates/measurement/regional_dashboard.html:900 |  | templates/regional/as.html (erp_as_page.erp_as_dashboard) |  |
| regional_dashboard.html <a> href=/?is_regional=true | templates/measurement/regional_dashboard.html:978 |  | templates/regional/scheduled.html |  |
| regional_dashboard.html <button> class=btn btn-sm btn-light | templates/measurement/regional_dashboard.html:1158 | onclick=toggleCompletedOrders() | templates/regional/as.html, templates/regional/completed.html 등 8곳 |  |
| regional_dashboard.html <button> data-bs-dismiss=toast Close | templates/measurement/regional_dashboard.html:1295 | type=button | templates/regional/body.html, templates/regional/self.html |  |
| self_measurement_dashboard.html <a> href={{ url_for('order_pages.add_order', is_self_measurement='true') }} | templates/measurement/self_measurement_dashboard.html:145 |  | templates/regional/self_body.html (order_pages.add_order) |  |
| self_measurement_dashboard.html <form> action={{ url_for('dashboards.self_measurement_dashboard') }} | templates/measurement/self_measurement_dashboard.html:155 |  | templates/regional/self_body.html (dashboards.self_measurement_dashboard) |  |
| self_measurement_dashboard.html <input> name=search_query | templates/measurement/self_measurement_dashboard.html:157 | type=text | templates/regional/self_body.html, templates/regional/body.html |  |
| self_measurement_dashboard.html <button> class=erp-pro-btn erp-pro-btn--primary | templates/measurement/self_measurement_dashboard.html:162 | type=submit | templates/regional/self_body.html, templates/measure/delivery_cards.html 등 5곳 |  |
| self_measurement_dashboard.html <a> href=/?is_self_measurement=true | templates/measurement/self_measurement_dashboard.html:211, templates/measurement/self_measurement_dashboard.html:382 |  | templates/regional/self_as.html, templates/regional/self_pending.html 등 3곳 |  |
| self_measurement_dashboard.html <button> data-section=pending 메모 1줄/전체 토글 | templates/measurement/self_measurement_dashboard.html:226 | type=button | templates/regional/self_cells.html (memo-toggle-btn) |  |
| self_measurement_dashboard.html <textarea> data-order-id={{ order.id }} {{ order.regional_memo or '' }} | templates/measurement/self_measurement_dashboard.html:246, templates/measurement/self_measurement_dashboard.html:417, templates/measurement/self_measurement_dashboard.html:589, templates/measurement/self_measurement_dashboard.html:713 |  | templates/regional/self_as.html, templates/regional/self_cells.html 등 18곳 |  |
| self_measurement_dashboard.html <button> class=btn btn-sm btn-outline-info 도면 보기 | templates/measurement/self_measurement_dashboard.html:262, templates/measurement/self_measurement_dashboard.html:433, templates/measurement/self_measurement_dashboard.html:605, templates/measurement/self_measurement_dashboard.html:729 | onclick=openBlueprintViewer({{ order.id }}) | templates/regional/self_cells.html, templates/regional/shipping_rows.html |  |
| self_measurement_dashboard.html <select> data-order-id={{ order.id }} {{ assignable_status_options(SELF_BOARD_ | templates/measurement/self_measurement_dashboard.html:275, templates/measurement/self_measurement_dashboard.html:446, templates/measurement/self_measurement_dashboard.html:618, templates/measurement/self_measurement_dashboard.html:742 |  | templates/regional/self_as.html, templates/regional/self_cells.html 등 18곳 |  |
| self_measurement_dashboard.html <input> data-order-id={{ order.id }} | templates/measurement/self_measurement_dashboard.html:286, templates/measurement/self_measurement_dashboard.html:298, templates/measurement/self_measurement_dashboard.html:310, templates/measurement/self_measurement_dashboard.html:322, templates/measurement/self_measurement_dashboard.html:336, templates/measurement/self_measurement_dashboard.html:458, templates/measurement/self_measurement_dashboard.html:470, templates/measurement/self_measurement_dashboard.html:482, templates/measurement/self_measurement_dashboard.html:494, templates/measurement/self_measurement_dashboard.html:508, templates/measurement/self_measurement_dashboard.html:633, templates/measurement/self_measurement_dashboard.html:640, templates/measurement/self_measurement_dashboard.html:769, templates/measurement/self_measurement_dashboard.html:776 | type=date | templates/regional/self_as.html, templates/regional/self_cells.html 등 18곳 |  |
| self_measurement_dashboard.html <textarea> data-order-id={{ order.id }} {{ (order¦manager_label) or '' }} | templates/measurement/self_measurement_dashboard.html:343, templates/measurement/self_measurement_dashboard.html:515, templates/measurement/self_measurement_dashboard.html:625, templates/measurement/self_measurement_dashboard.html:783 |  | templates/regional/self_as.html, templates/regional/self_cells.html 등 18곳 |  |
| self_measurement_dashboard.html <a> href={{ url_for('order_edit.edit_order', order_id=order.id, return_to='self_measurement_dashboard') }} 수정 | templates/measurement/self_measurement_dashboard.html:351, templates/measurement/self_measurement_dashboard.html:523, templates/measurement/self_measurement_dashboard.html:647, templates/measurement/self_measurement_dashboard.html:791 |  | templates/regional/self_cells.html (return_to='self_measurement_dashboard') |  |
| self_measurement_dashboard.html <button> data-section=scheduled 메모 1줄/전체 토글 | templates/measurement/self_measurement_dashboard.html:397 | type=button | templates/regional/self_cells.html (memo-toggle-btn) |  |
| self_measurement_dashboard.html <a> href=/?is_self_measurement=true&status=AS_RECEIVED | templates/measurement/self_measurement_dashboard.html:554 |  | templates/regional/self_as.html |  |
| self_measurement_dashboard.html <button> data-section=as 메모 1줄/전체 토글 | templates/measurement/self_measurement_dashboard.html:569 | type=button | templates/regional/self_cells.html (memo-toggle-btn) |  |
| self_measurement_dashboard.html <button> class=btn btn-sm btn-light | templates/measurement/self_measurement_dashboard.html:677 | onclick=toggleCompletedOrders() | templates/regional/self_as.html, templates/regional/self_completed.html 등 8곳 |  |
| self_measurement_dashboard.html <button> data-section=completed 메모 1줄/전체 토글 | templates/measurement/self_measurement_dashboard.html:692 | type=button | templates/regional/self_cells.html (memo-toggle-btn) |  |
| self_measurement_dashboard.html <button> data-bs-dismiss=toast Close | templates/measurement/self_measurement_dashboard.html:818 | type=button | templates/regional/self.html, templates/regional/body.html |  |

## JS 듣는 움직임 (72)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| tablet-measure-form.js input | static/js/foms/tablet-measure-form.js:2528 |  | frontend/measure_form/form-edits.ts, frontend/measure_form/list-search.ts 등 7곳 |  |
| tablet-measure-form.js change | static/js/foms/tablet-measure-form.js:2559 |  | frontend/measure_form/form-edits.ts, frontend/measure/board/period.ts 등 10곳 |  |
| tablet-measure-form.js click | static/js/foms/tablet-measure-form.js:2826 |  | frontend/measure_form/form-clicks.ts, frontend/measure_form/list-search.ts 등 35곳 |  |
| tablet-measure-form.js visibilitychange | static/js/foms/tablet-measure-form.js:2999 |  | frontend/measure_form/leave.ts |  |
| tablet-measure-form.js pagehide | static/js/foms/tablet-measure-form.js:3002 |  | frontend/measure_form/leave.ts |  |
| tablet-measurement.js click | static/js/foms/tablet-measurement.js:263 |  | frontend/measure/board/cell-edit.ts, frontend/measure/board/columns.ts 등 35곳 |  |
| tablet-measurement.js input | static/js/foms/tablet-measurement.js:316 |  | frontend/measure/board/cell-edit.ts, frontend/measure_form/form-edits.ts 등 7곳 |  |
| tablet-measurement.js keydown | static/js/foms/tablet-measurement.js:326 |  | frontend/measure/board/cell-edit.ts, frontend/measure/export/save-sheet.ts 등 11곳 |  |
| tablet-measurement.js foms:erp-shell-fragment-swapped | static/js/foms/tablet-measurement.js:356 |  | frontend/measure_form/leave.ts |  |
| complete-order-btn.js click | static/js/measurement/complete-order-btn.js:92 |  | frontend/regional/order-buttons.ts, frontend/site_map/page/order-detail.ts 등 35곳 |  |
| dashboard-columns.js resize | static/js/measurement/dashboard-columns.js:147, static/js/measurement/dashboard-columns.js:285 |  | frontend/measure/board/columns.ts, frontend/measure/board/manager-picker.ts 등 3곳 |  |
| dashboard-columns.js click | static/js/measurement/dashboard-columns.js:232 |  | frontend/measure/board/columns.ts, frontend/measure/board/cell-edit.ts 등 35곳 |  |
| dashboard-columns.js DOMContentLoaded | static/js/measurement/dashboard-columns.js:290 |  | frontend/measure/main.ts (startScreen) |  |
| dashboard-columns.js foms:erp-shell-fragment-swapped | static/js/measurement/dashboard-columns.js:296 |  | frontend/measure_form/leave.ts |  |
| dashboard.js click | static/js/measurement/dashboard.js:98, static/js/measurement/dashboard.js:281, static/js/measurement/dashboard.js:401, static/js/measurement/dashboard.js:524, static/js/measurement/dashboard.js:592 |  | frontend/measure/board/cell-edit.ts, frontend/measure/board/columns.ts 등 35곳 |  |
| dashboard.js resize | static/js/measurement/dashboard.js:419 |  | frontend/measure/board/columns.ts, frontend/measure/board/manager-picker.ts 등 3곳 |  |
| dashboard.js scroll | static/js/measurement/dashboard.js:420 |  | frontend/measure/board/manager-picker.ts |  |
| dashboard.js pointerdown | static/js/measurement/dashboard.js:421, static/js/measurement/dashboard.js:520 |  | frontend/measure/board/cell-edit.ts, frontend/measure/board/manager-picker.ts 등 6곳 |  |
| dashboard.js input | static/js/measurement/dashboard.js:587 |  | frontend/measure/board/cell-edit.ts, frontend/measure_form/form-edits.ts 등 7곳 |  |
| dashboard.js keydown | static/js/measurement/dashboard.js:645 |  | frontend/measure/board/cell-edit.ts, frontend/measure/export/save-sheet.ts 등 11곳 |  |
| dashboard.js blur | static/js/measurement/dashboard.js:657 |  | frontend/measure/board/cell-edit.ts, frontend/regional/inline-edit.ts 등 4곳 |  |
| dashboard.js DOMContentLoaded | static/js/measurement/dashboard.js:671 |  | frontend/measure/main.ts (startScreen) |  |
| dashboard.js foms:erp-shell-fragment-swapped | static/js/measurement/dashboard.js:677 |  | frontend/measure_form/leave.ts |  |
| image-export.js click | static/js/measurement/image-export.js:549, static/js/measurement/image-export.js:554 |  | frontend/measure/export/run.ts, frontend/measure/export/save-sheet.ts 등 35곳 |  |
| image-export.js DOMContentLoaded | static/js/measurement/image-export.js:561 |  | frontend/measure/main.ts (startScreen) |  |
| image-export.js foms:erp-shell-fragment-swapped | static/js/measurement/image-export.js:567 |  | frontend/measure_form/leave.ts |  |
| image-save-sheet.js click | static/js/measurement/image-save-sheet.js:164, static/js/measurement/image-save-sheet.js:171, static/js/measurement/image-save-sheet.js:185, static/js/measurement/image-save-sheet.js:194 |  | frontend/measure/export/save-sheet.ts, frontend/measure/glance/sheet.ts 등 35곳 |  |
| image-save-sheet.js keydown | static/js/measurement/image-save-sheet.js:206 |  | frontend/measure/export/save-sheet.ts, frontend/measure/glance/sheet.ts 등 11곳 |  |
| manual-rows.js click | static/js/measurement/manual-rows.js:282 |  | frontend/measure/board/manual-rows.ts, frontend/measure/board/cell-edit.ts 등 35곳 |  |
| manual-rows.js DOMContentLoaded | static/js/measurement/manual-rows.js:318 |  | frontend/measure/main.ts (startScreen) |  |
| manual-rows.js foms:erp-shell-fragment-swapped | static/js/measurement/manual-rows.js:324 |  | frontend/measure_form/leave.ts |  |
| map-mobile-sheet.js click | static/js/measurement/map-mobile-sheet.js:180, static/js/measurement/map-mobile-sheet.js:277 |  | frontend/site_map/phone-sheet/detail.ts, frontend/site_map/phone-sheet/drag.ts 등 35곳 |  |
| map-mobile-sheet.js pointerdown | static/js/measurement/map-mobile-sheet.js:271, static/js/measurement/map-mobile-sheet.js:272, static/js/measurement/map-mobile-sheet.js:293 |  | frontend/site_map/phone-sheet/drag.ts, frontend/site_map/phone-sheet/sheet.ts 등 6곳 |  |
| map-mobile-sheet.js pointermove | static/js/measurement/map-mobile-sheet.js:273 |  | frontend/site_map/phone-sheet/drag.ts |  |
| map-mobile-sheet.js pointerup | static/js/measurement/map-mobile-sheet.js:274, static/js/measurement/map-mobile-sheet.js:296 |  | frontend/site_map/phone-sheet/drag.ts, frontend/site_map/phone-sheet/sheet.ts 등 3곳 |  |
| map-mobile-sheet.js pointercancel | static/js/measurement/map-mobile-sheet.js:275 |  | frontend/site_map/phone-sheet/drag.ts, frontend/measure/glance/swipe.ts |  |
| map-mobile-sheet.js keydown | static/js/measurement/map-mobile-sheet.js:283, static/js/measurement/map-mobile-sheet.js:307 |  | frontend/site_map/phone-sheet/detail.ts, frontend/site_map/phone-sheet/drag.ts 등 11곳 |  |
| map-mobile-sheet.js popstate | static/js/measurement/map-mobile-sheet.js:314 |  | frontend/site_map/phone-sheet/detail.ts, frontend/measure/glance/sheet.ts |  |
| map-mobile-sheet.js change | static/js/measurement/map-mobile-sheet.js:322 |  | frontend/site_map/phone-sheet/sheet.ts, frontend/site_map/page/controls.ts 등 10곳 |  |
| map-urgent-bridge.js DOMContentLoaded | static/js/measurement/map-urgent-bridge.js:52 |  | frontend/site_map/main.ts (startScreen) |  |
| map-view-kakao.js click | static/js/measurement/map-view-kakao.js:269, static/js/measurement/map-view-kakao.js:492, static/js/measurement/map-view-kakao.js:493, static/js/measurement/map-view-kakao.js:499, static/js/measurement/map-view-kakao.js:542, static/js/measurement/map-view-kakao.js:547, static/js/measurement/map-view-kakao.js:570, static/js/measurement/map-view-kakao.js:575, static/js/measurement/map-view-kakao.js:822 |  | frontend/site_map/kakao/pill.ts, frontend/site_map/kakao/popup.ts 등 35곳 |  |
| measurement-entry.js DOMContentLoaded | static/js/measurement/measurement-entry.js:84 |  | frontend/measure/main.ts (startScreen) |  |
| measurement-entry.js foms:erp-shell-fragment-swapped | static/js/measurement/measurement-entry.js:91 |  | frontend/measure_form/leave.ts |  |
| measurement-sales-delivery.js change | static/js/measurement/measurement-sales-delivery.js:114 |  | frontend/measure/board/sales-delivery.ts, frontend/measure/board/period.ts 등 10곳 |  |
| measurement-sales-delivery.js click | static/js/measurement/measurement-sales-delivery.js:121 |  | frontend/measure/board/sales-delivery.ts, frontend/measure/board/cell-edit.ts 등 35곳 |  |
| mobile-glance-sheet.js click | static/js/measurement/mobile-glance-sheet.js:188 |  | frontend/measure/glance/sheet.ts, frontend/measure/export/save-sheet.ts 등 35곳 |  |
| mobile-glance-sheet.js foms:meas-glance:visit | static/js/measurement/mobile-glance-sheet.js:215 |  | frontend/measure/glance/sheet.ts, frontend/measure/glance/visit.ts |  |
| mobile-glance-sheet.js keydown | static/js/measurement/mobile-glance-sheet.js:220 |  | frontend/measure/glance/sheet.ts, frontend/measure/export/save-sheet.ts 등 11곳 |  |
| mobile-glance-sheet.js popstate | static/js/measurement/mobile-glance-sheet.js:227 |  | frontend/measure/glance/sheet.ts, frontend/site_map/phone-sheet/detail.ts |  |
| mobile-glance-sheet.js DOMContentLoaded | static/js/measurement/mobile-glance-sheet.js:283 |  | frontend/measure/main.ts (startScreen) |  |
| mobile-glance-sheet.js foms:erp-shell-fragment-swapped | static/js/measurement/mobile-glance-sheet.js:287 |  | frontend/measure_form/leave.ts |  |
| mobile-glance-tabs.js click | static/js/measurement/mobile-glance-tabs.js:182, static/js/measurement/mobile-glance-tabs.js:247 |  | frontend/measure/glance/tabs.ts, frontend/measure/glance/sheet.ts 등 35곳 |  |
| mobile-glance-tabs.js keydown | static/js/measurement/mobile-glance-tabs.js:208 |  | frontend/measure/glance/tabs.ts, frontend/measure/glance/sheet.ts 등 11곳 |  |
| mobile-glance-tabs.js pointerdown | static/js/measurement/mobile-glance-tabs.js:224 |  | frontend/measure/glance/swipe.ts, frontend/measure/board/cell-edit.ts 등 6곳 |  |
| mobile-glance-tabs.js pointercancel | static/js/measurement/mobile-glance-tabs.js:234 |  | frontend/measure/glance/swipe.ts, frontend/site_map/phone-sheet/drag.ts |  |
| mobile-glance-tabs.js pointerup | static/js/measurement/mobile-glance-tabs.js:235 |  | frontend/measure/glance/swipe.ts, frontend/site_map/phone-sheet/drag.ts 등 3곳 |  |
| mobile-glance-tabs.js foms:quest-approve:before-restore | static/js/measurement/mobile-glance-tabs.js:257 |  | frontend/measure/glance/reveal.ts |  |
| mobile-glance-tabs.js DOMContentLoaded | static/js/measurement/mobile-glance-tabs.js:270 |  | frontend/measure/main.ts (startScreen) |  |
| mobile-glance-tabs.js foms:erp-shell-fragment-swapped | static/js/measurement/mobile-glance-tabs.js:274 |  | frontend/measure_form/leave.ts |  |
| mobile-glance.js click | static/js/measurement/mobile-glance.js:156 |  | frontend/measure/glance/sheet.ts, frontend/measure/glance/swipe.ts 등 35곳 |  |
| mobile.js DOMContentLoaded | static/js/measurement/mobile.js:30 |  | frontend/measure/main.ts (startScreen) |  |
| mobile.js foms:erp-shell-fragment-swapped | static/js/measurement/mobile.js:36 |  | frontend/measure_form/leave.ts |  |
| regional-jumpbar.js resize | static/js/measurement/regional-jumpbar.js:51 |  | frontend/regional/jumpbar.ts, frontend/measure/board/columns.ts 등 3곳 |  |
| regional-jumpbar.js click | static/js/measurement/regional-jumpbar.js:111 |  | frontend/regional/jumpbar.ts, frontend/regional/blueprint-buttons.ts 등 35곳 |  |
| regional-jumpbar.js DOMContentLoaded | static/js/measurement/regional-jumpbar.js:126 |  | frontend/regional/main.ts (startScreen) |  |
| regional-mobile-cards.js click | static/js/measurement/regional-mobile-cards.js:89 |  | frontend/regional/phone-cards.ts, frontend/regional/blueprint-buttons.ts 등 35곳 |  |
| regional-mobile-cards.js change | static/js/measurement/regional-mobile-cards.js:90 |  | frontend/regional/phone-cards.ts, frontend/regional/date-edit.ts 등 10곳 |  |
| regional-mobile-cards.js DOMContentLoaded | static/js/measurement/regional-mobile-cards.js:94 |  | frontend/regional/main.ts (startScreen) |  |
| regional-share-status.js click | static/js/measurement/regional-share-status.js:101 |  | frontend/regional/share-status.ts, frontend/regional/blueprint-buttons.ts 등 35곳 |  |
| regional-share-status.js keydown | static/js/measurement/regional-share-status.js:114 |  | frontend/regional/share-status.ts, frontend/measure/board/cell-edit.ts 등 11곳 |  |
| erp-measure-done.js click | static/js/orders/erp-measure-done.js:133 |  | frontend/measure/board/cell-edit.ts, frontend/measure/board/columns.ts 등 35곳 |  |
| erp-measure-done.js DOMContentLoaded | static/js/orders/erp-measure-done.js:147 |  | 뺌: 주문 상세가 싣는 스크립트라 주문 구역 몫 | 옛 스크립트가 그대로 맡는다 |

## JS 누르는 자리 (54)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| tablet-measure-form.js [data-foms-tmf] | static/js/foms/tablet-measure-form.js:2524 |  | frontend/measure_form/form-clicks.ts, frontend/measure_form/list.ts 등 4곳 |  |
| tablet-measure-form.js [data-tmf-add-item] | static/js/foms/tablet-measure-form.js:2832 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-del-item] | static/js/foms/tablet-measure-form.js:2852 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-add-spec-row] | static/js/foms/tablet-measure-form.js:2871 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-del-spec-row] | static/js/foms/tablet-measure-form.js:2884 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-item] | static/js/foms/tablet-measure-form.js:2915 |  | frontend/measure_form/form-clicks.ts, frontend/measure_form/order-edits.ts |  |
| tablet-measure-form.js [data-tmf-photo] | static/js/foms/tablet-measure-form.js:2926 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-gen-text] | static/js/foms/tablet-measure-form.js:2933 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-copy-text] | static/js/foms/tablet-measure-form.js:2940 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-push-measurement] | static/js/foms/tablet-measure-form.js:2946 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-push-drawing] | static/js/foms/tablet-measure-form.js:2952 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-alimtalk-send] | static/js/foms/tablet-measure-form.js:2958 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-share-open] | static/js/foms/tablet-measure-form.js:2964 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-overwrite] | static/js/foms/tablet-measure-form.js:2971 |  | frontend/measure_form/form-clicks.ts |  |
| tablet-measure-form.js [data-tmf-refresh] | static/js/foms/tablet-measure-form.js:2986 |  | frontend/measure_form/form-clicks.ts |  |
| complete-order-btn.js .js-complete-order | static/js/measurement/complete-order-btn.js:94 |  | frontend/regional/order-buttons.ts |  |
| dashboard.js td.editable-cell | static/js/measurement/dashboard.js:593 |  | frontend/measure/board/cell-edit.ts |  |
| dashboard.js input, button, a | static/js/measurement/dashboard.js:595 |  | frontend/measure/board/cell-edit.ts (closest) |  |
| dashboard.js tr | static/js/measurement/dashboard.js:596 |  | frontend/measure/board/cell-edit.ts (tr.measurement-row) |  |
| image-export.js .foms-meas-export-host | static/js/measurement/image-export.js:468 |  | frontend/measure/export/capture.ts |  |
| manual-rows.js table | static/js/measurement/manual-rows.js:191 |  | frontend/measure/board/manual-rows.ts (getBoundingClientRect) |  |
| manual-rows.js .measurement-manual-delete | static/js/measurement/manual-rows.js:285 |  | frontend/measure/board/manual-rows.ts |  |
| manual-rows.js tr.measurement-row-manual | static/js/measurement/manual-rows.js:288 |  | frontend/measure/board/manual-rows.ts, frontend/measure/board/manager-rows.ts |  |
| manual-rows.js a, button, input, textarea, select, .measurement-chevron | static/js/measurement/manual-rows.js:297 |  | frontend/measure/board/manual-rows.ts, frontend/measure/board/dashboard.ts 등 3곳 |  |
| map-mobile-sheet.js .foms-kmap-popup, .foms-kmap-routecalc, .foms-kmap-pill, button, a, input, select | static/js/measurement/map-mobile-sheet.js:302 |  | frontend/site_map/phone-sheet/sheet.ts |  |
| measurement-sales-delivery.js .meas-sd-card | static/js/measurement/measurement-sales-delivery.js:44, static/js/measurement/measurement-sales-delivery.js:75 |  | frontend/measure/board/sales-delivery.ts |  |
| measurement-sales-delivery.js [data-meas-sd-manager-select] | static/js/measurement/measurement-sales-delivery.js:117 |  | frontend/measure/board/sales-delivery.ts |  |
| measurement-sales-delivery.js [data-meas-sd-deliver] | static/js/measurement/measurement-sales-delivery.js:124 |  | frontend/measure/board/sales-delivery.ts |  |
| mobile-glance-sheet.js [data-meas-glance-grp] | static/js/measurement/mobile-glance-sheet.js:35 |  | frontend/measure/glance/sheet-state.ts, frontend/measure/glance/groups.ts 등 5곳 |  |
| mobile-glance-sheet.js [data-meas-glance] | static/js/measurement/mobile-glance-sheet.js:41 |  | frontend/measure/glance/sheet-state.ts, frontend/measure/glance/sheet.ts 등 8곳 |  |
| mobile-glance-sheet.js [data-meas-glance-go] | static/js/measurement/mobile-glance-sheet.js:191 |  | frontend/measure/glance/sheet-state.ts, frontend/measure/glance/sheet.ts |  |
| mobile-glance-sheet.js [data-meas-sheet] | static/js/measurement/mobile-glance-sheet.js:198 |  | frontend/measure/glance/sheet-state.ts, frontend/measure/glance/sheet.ts |  |
| mobile-glance-sheet.js [data-meas-sheet-close] | static/js/measurement/mobile-glance-sheet.js:199 |  | frontend/measure/glance/sheet.ts |  |
| mobile-glance-sheet.js [data-meas-sheet-step] | static/js/measurement/mobile-glance-sheet.js:204 |  | frontend/measure/glance/sheet.ts |  |
| mobile-glance-sheet.js [data-meas-sheet-check] | static/js/measurement/mobile-glance-sheet.js:209 |  | frontend/measure/glance/sheet-card.ts, frontend/measure/glance/sheet.ts |  |
| mobile-glance-tabs.js [data-meas-glance-grp] | static/js/measurement/mobile-glance-tabs.js:145, static/js/measurement/mobile-glance-tabs.js:194 |  | frontend/measure/glance/tabs.ts, frontend/measure/glance/groups.ts 등 5곳 |  |
| mobile-glance-tabs.js [data-meas-glance] | static/js/measurement/mobile-glance-tabs.js:185, static/js/measurement/mobile-glance-tabs.js:211, static/js/measurement/mobile-glance-tabs.js:229 |  | frontend/measure/glance/tabs.ts, frontend/measure/glance/groups.ts 등 8곳 |  |
| mobile-glance-tabs.js [data-meas-glance-tab] | static/js/measurement/mobile-glance-tabs.js:187, static/js/measurement/mobile-glance-tabs.js:209 |  | frontend/measure/glance/tabs.ts, frontend/measure/glance/visit.ts |  |
| mobile-glance-tabs.js [data-meas-glance-tog] | static/js/measurement/mobile-glance-tabs.js:192 |  | frontend/measure/glance/tabs.ts, frontend/measure/glance/groups.ts |  |
| mobile-glance-tabs.js [data-meas-glance-all] | static/js/measurement/mobile-glance-tabs.js:200 |  | frontend/measure/glance/tabs.ts, frontend/measure/glance/groups.ts |  |
| mobile-glance-tabs.js [data-meas-glance-list] | static/js/measurement/mobile-glance-tabs.js:228, static/js/measurement/mobile-glance-tabs.js:250 |  | frontend/measure/glance/tabs.ts, frontend/measure/glance/swipe.ts |  |
| mobile-glance-tabs.js [data-meas-visit-toggle], .foms-meas-glance__call, a[href^="tel:"], input, select, textarea | static/js/measurement/mobile-glance-tabs.js:231 |  | frontend/measure/glance/swipe.ts |  |
| mobile-glance.js [data-meas-glance] | static/js/measurement/mobile-glance.js:78, static/js/measurement/mobile-glance.js:122 |  | frontend/measure/glance/groups.ts, frontend/measure/glance/sheet-state.ts 등 8곳 |  |
| mobile-glance.js a[href^="tel:"] | static/js/measurement/mobile-glance.js:160 |  | frontend/measure/glance/swipe.ts, frontend/measure/glance/visit.ts |  |
| mobile-glance.js [data-meas-visit-toggle] | static/js/measurement/mobile-glance.js:162 |  | frontend/measure/glance/sheet-state.ts, frontend/measure/glance/swipe.ts 등 3곳 |  |
| regional-mobile-cards.js table.regional-mcards > tbody > tr | static/js/measurement/regional-mobile-cards.js:65 |  | frontend/regional/phone-cards.ts |  |
| regional-mobile-cards.js input, textarea, select, button, a, label, .form-check | static/js/measurement/regional-mobile-cards.js:67 |  | frontend/regional/phone-cards.ts |  |
| regional-mobile-cards.js table.regional-mcards input[type="date"] | static/js/measurement/regional-mobile-cards.js:73 |  | frontend/regional/phone-cards.ts (table.regional-mcards input[type="date"]) |  |
| regional-mobile-cards.js tr | static/js/measurement/regional-mobile-cards.js:74 |  | frontend/regional/phone-cards.ts (closest('tr')) |  |
| regional-share-status.js .js-regional-share-open | static/js/measurement/regional-share-status.js:104 |  | frontend/regional/share-status.ts |  |
| regional-share-status.js #erpRshareYes | static/js/measurement/regional-share-status.js:110 |  | frontend/regional/share-status.ts (erpRshareYes) |  |
| regional-share-status.js #erpRshareNo | static/js/measurement/regional-share-status.js:111 |  | frontend/regional/share-status.ts (erpRshareNo) |  |
| erp-measure-done.js [data-erp-action-fold-toggle] | static/js/orders/erp-measure-done.js:136 |  | 뺌: 주문 상세가 싣는 스크립트라 주문 구역 몫 | 옛 스크립트가 그대로 맡는다 |
| erp-measure-done.js [data-erp-measure-done] | static/js/orders/erp-measure-done.js:142 |  | 뺌: 주문 상세가 싣는 스크립트라 주문 구역 몫 | 옛 스크립트가 그대로 맡는다 |

## JS 부르는 주소 (19)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| tablet-measure-form.js /api/orders/ | static/js/foms/tablet-measure-form.js:130, static/js/foms/tablet-measure-form.js:133, static/js/foms/tablet-measure-form.js:136, static/js/foms/tablet-measure-form.js:1715 |  | frontend/measure_form/complete.ts, frontend/measure_form/state.ts 등 7곳 |  |
| tablet-measure-form.js /edit/ | static/js/foms/tablet-measure-form.js:140 |  | frontend/measure_form/state.ts |  |
| tablet-measure-form.js /api/channel/push-manual | static/js/foms/tablet-measure-form.js:2049 |  | frontend/measure_form/send.ts |  |
| tablet-measure-form.js /api/kakao/alimtalk/send-manual/ | static/js/foms/tablet-measure-form.js:2130 |  | frontend/measure_form/send.ts |  |
| tablet-measure-form.js /api/kakao/alimtalk/preview/ | static/js/foms/tablet-measure-form.js:2198 |  | frontend/measure_form/send.ts |  |
| tablet-measure-form.js /api/share/send-sms/ | static/js/foms/tablet-measure-form.js:2271 |  | frontend/measure_form/share-link.ts |  |
| tablet-measure-form.js /api/share/create/ | static/js/foms/tablet-measure-form.js:2313 |  | frontend/measure_form/share-link.ts |  |
| complete-order-btn.js /api/update_order_field | static/js/measurement/complete-order-btn.js:30 |  | frontend/regional/order-buttons.ts, frontend/measure/board/cell-save.ts 등 4곳 |  |
| complete-order-btn.js /api/orders/ | static/js/measurement/complete-order-btn.js:33 |  | frontend/measure_form/complete.ts, frontend/regional/order-buttons.ts 등 7곳 |  |
| dashboard.js /api/erp/measurement/undated? | static/js/measurement/dashboard.js:255 |  | frontend/measure/board/undated.ts |  |
| dashboard.js /api/erp/shipment-settings | static/js/measurement/dashboard.js:295 |  | frontend/measure/board/managers.ts, frontend/site_map/page/controls.ts |  |
| dashboard.js /api/update_order_field | static/js/measurement/dashboard.js:437 |  | frontend/measure/board/cell-save.ts, frontend/regional/inline-edit.ts 등 4곳 |  |
| dashboard.js /api/erp/measurement/update/ | static/js/measurement/dashboard.js:442 |  | frontend/measure/board/cell-save.ts, frontend/site_map/page/manager-edit.ts |  |
| map-view-kakao.js /api/calculate_route? | static/js/measurement/map-view-kakao.js:334 |  | frontend/site_map/kakao/route-calc.ts |  |
| measurement-sales-delivery.js /api/orders/ | static/js/measurement/measurement-sales-delivery.js:51, static/js/measurement/measurement-sales-delivery.js:83 |  | frontend/measure/board/sales-delivery.ts, frontend/measure/glance/visit.ts 등 7곳 |  |
| mobile-glance.js /api/orders/ | static/js/measurement/mobile-glance.js:128 |  | frontend/measure/glance/visit.ts, frontend/measure/board/sales-delivery.ts 등 7곳 |  |
| regional-share-status.js /api/regional-share/ | static/js/measurement/regional-share-status.js:72 |  | frontend/regional/share-status.ts |  |
| erp-measure-done.js /api/orders/ | static/js/orders/erp-measure-done.js:33 |  | frontend/measure/board/sales-delivery.ts, frontend/measure/glance/visit.ts 등 7곳 |  |
| erp-measure-done.js /erp/dashboard | static/js/orders/erp-measure-done.js:54 |  | 뺌: 주문 상세가 싣는 스크립트라 주문 구역 몫 | 옛 스크립트가 그대로 맡는다 |

## JS 내보내는 신호 (3)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| tablet-measure-form.js foms:change-reason-required | static/js/foms/tablet-measure-form.js:1676 |  | frontend/measure_form/save.ts (foms:change-reason-required) |  |
| tablet-measure-form.js foms:alimtalk-trace-update | static/js/foms/tablet-measure-form.js:2123 |  | frontend/measure_form/send.ts (foms:alimtalk-trace-update) |  |
| mobile-glance.js foms:meas-glance:visit | static/js/measurement/mobile-glance.js:79 |  | frontend/measure/glance/visit.ts (meas-glance:visit) |  |

## JS 붙이는 표지 (22)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dashboard-columns.js data-bound | static/js/measurement/dashboard-columns.js:231 |  | 없앰: 두 번 거는 것을 막던 표시. 새 화면은 떠날 때 이벤트를 거둔다 | 너비 되돌리기는 frontend/measure/board/columns.ts 가 맡는다 |
| dashboard.js data-manager-action | static/js/measurement/dashboard.js:537 |  | frontend/measure/board/cell-edit.ts |  |
| dashboard.js data-manager | static/js/measurement/dashboard.js:450 |  | frontend/measure/board/cell-save.ts, frontend/measure/board/manager-rows.ts 등 5곳 |  |
| image-export.js data-meas-export-target | static/js/measurement/image-export.js:408, static/js/measurement/image-export.js:452 |  | frontend/measure/export/capture.ts |  |
| image-export.js data-foms-export-bound | static/js/measurement/image-export.js:548, static/js/measurement/image-export.js:553 |  | frontend/measure/export/run.ts |  |
| image-save-sheet.js data-tone | static/js/measurement/image-save-sheet.js:49 |  | frontend/measure/export/save-sheet.ts |  |
| manager-rows.js data-manager-bg-color | static/js/measurement/manager-rows.js:136 |  | frontend/measure/board/manager-rows.ts |  |
| manager-rows.js data-manager | static/js/measurement/manager-rows.js:140 |  | frontend/measure/board/manager-rows.ts, frontend/measure/board/cell-save.ts 등 5곳 |  |
| manual-rows.js data-after-anchor-order-id | static/js/measurement/manual-rows.js:101, static/js/measurement/manual-rows.js:122 |  | frontend/measure/board/manual-rows.ts, frontend/measure/board/manual-row-element.ts |  |
| manual-rows.js data-manual-row | static/js/measurement/manual-rows.js:115 |  | frontend/measure/board/manual-row-element.ts |  |
| manual-rows.js data-manual-id | static/js/measurement/manual-rows.js:116 |  | frontend/measure/board/manual-row-element.ts |  |
| manual-rows.js data-manual-seq | static/js/measurement/manual-rows.js:121 |  | frontend/measure/board/manual-row-element.ts |  |
| manual-rows.js data-is-erp | static/js/measurement/manual-rows.js:123 |  | frontend/measure/board/manual-row-element.ts, templates/measure/row.html |  |
| manual-rows.js data-order-id | static/js/measurement/manual-rows.js:124 |  | frontend/measure/board/manual-row-element.ts, templates/regional/shipping_rows.html 등 18곳 |  |
| manual-rows.js data-manager | static/js/measurement/manual-rows.js:125 |  | frontend/measure/board/manager-rows.ts, frontend/measure/board/manual-row-element.ts 등 5곳 |  |
| map-view-kakao.js data-cluster-badge | static/js/measurement/map-view-kakao.js:687 |  | frontend/site_map/kakao/overlaps.ts |  |
| measurement-sales-delivery.js data-meas-sd-done | static/js/measurement/measurement-sales-delivery.js:28 |  | frontend/measure/board/sales-delivery.ts, templates/measure/delivery_cards.html |  |
| measurement-sales-delivery.js data-meas-sd-manager-current | static/js/measurement/measurement-sales-delivery.js:101 |  | frontend/measure/board/sales-delivery.ts, templates/measure/delivery_cards.html |  |
| mobile-glance-sheet-parts.js data-meas-sheet-ph-h | static/js/measurement/mobile-glance-sheet-parts.js:26 |  | frontend/measure/glance/sheet-card.ts |  |
| mobile-glance-tabs.js data-meas-glance-all | static/js/measurement/mobile-glance-tabs.js:59 |  | frontend/measure/glance/groups.ts, templates/measure/phone_list.html |  |
| regional-mobile-cards.js data-mc-sum | static/js/measurement/regional-mobile-cards.js:45 |  | frontend/regional/phone-cards.ts |  |
| regional-mobile-cards.js data-label | static/js/measurement/regional-mobile-cards.js:52, static/js/measurement/regional-mobile-cards.js:56 |  | frontend/regional/phone-cards.ts, templates/regional/pending.html 등 8곳 |  |

## 화면이 넘기는 주소 (4)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dashboard_main.html data-view-url | templates/measurement/partials/dashboard_main.html | {{ photo.view_url }} | templates/measure/detail_products.html |  |
| dashboard_main.html data-download-url | templates/measurement/partials/dashboard_main.html | {{ photo.download_url }} | templates/measure/detail_products.html |  |
| tablet_split_body.html data-edit-url | templates/measurement/partials/tablet_split_body.html | {{ url_for('order_edit.edit_order', order_id=r.id, return_to='erp_measurement_dashboard') }}?open=erp-order | templates/measure/tablet.html |  |
| measurement-entry.html data-urls | templates/partials/shared/js_chains/measurement-entry.html | {{ asset_url('js/runtime/common_utils.js') }} {{ asset_url('js/measurement/manager-rows.js') }} {{ asset_url('js/measurement/dashboard.js') }} {{ asset_url('js/measurement/mobile.js') }} {{ asset_url('js/runtime/column-resizer.js') }} {{ asset_url('js/measurement/dashboard-columns.js') }} {{ asset_url('js/measurement/manual-rows.js') }} {{ asset_url('js/runtime/save-image.js') }} {{ asset_url('js/measurement/image-save-sheet.js') }} {{ asset_url('js/measurement/image-export-table.js') }} {{ asset_url('js/measurement/image-export.js') }} {{ asset_url('js/measurement/mobile-glance.js') }} {{ asset_url('js/measurement/mobile-glance-tabs.js') }} {{ asset_url('js/measurement/mobile-glance-sheet-parts.js') }} {{ asset_url('js/measurement/mobile-glance-sheet.js') }} | 없앰: 옛 스크립트 열다섯을 차례로 싣던 목록. 이제 dist/measure.js 하나다 | 해당 없음 |

## 설정 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| KAKAO_REST_API_KEY | foms/services/common/geocode_config.py, foms/services/geocode_delivery_handler.py |  | 뺌: 공용 틀이 회사 설정에서 읽는다 | 새 지도는 foms.core 를 부른다 |

## DB 칸 (92)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/erp_map.py, foms/api/measurement/routes.py, foms/api/orders/measurement_visit.py, foms/api/orders/regional.py, foms/api/regional_share.py, foms/services/geocode_delivery_handler.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/services/measurement_undated.py, foms/services/notifications/measure_same_day.py, foms/services/notifications/measure_same_day_delivery.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_auto_share_worker.py, foms/services/orders/regional_missing_orders.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/measure/queries/scope.py 등 14곳 |  |
| orders.received_date | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/services/measurement_undated.py |  | foms/areas/site_map/queries/map_orders.py |  |
| orders.customer_name | foms/api/erp_map.py, foms/api/measurement/routes.py, foms/services/map_snapshot.py, foms/services/measurement_undated.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_missing_orders.py |  | foms/areas/regional/queries/missing.py, foms/areas/site_map/queries/measure_orders.py |  |
| orders.phone | foms/api/erp_map.py, foms/api/measurement/routes.py, foms/services/map_snapshot.py, foms/services/measurement_undated.py |  | foms/areas/measure/service/field_update.py |  |
| orders.address | foms/api/erp_map.py, foms/api/measurement/routes.py, foms/services/geocode_candidates.py, foms/services/map_snapshot.py, foms/services/measurement_undated.py, foms/services/order_geocode.py, foms/services/orders/regional_missing_orders.py, foms/web/measurement/dashboard.py |  | foms/areas/regional/queries/missing.py, foms/areas/site_map/queries/measure_orders.py |  |
| orders.product | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/services/measurement_undated.py, foms/web/measurement/dashboard.py |  | foms/areas/regional/queries/orders.py |  |
| orders.notes | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/web/measurement/dashboard.py |  | foms/areas/regional/queries/orders.py |  |
| orders.status | foms/api/erp_map.py, foms/api/orders/measurement_visit.py, foms/api/orders/regional.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/services/measurement_undated.py, foms/services/orders/regional_missing_orders.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/measure/queries/scope.py 등 6곳 |  |
| orders.measurement_date | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/measure/queries/scope.py |  |
| orders.measurement_time | foms/api/erp_map.py, foms/api/measurement/routes.py, foms/services/map_snapshot.py |  | foms/areas/site_map/service/order_fields.py (measurement_time) |  |
| orders.completion_date | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/web/measurement/dashboard.py |  | foms/areas/site_map/service/snapshot.py (completion_date) |  |
| orders.manager_name | foms/api/erp_map.py, foms/api/measurement/routes.py, foms/services/map_snapshot.py, foms/web/measurement/dashboard.py |  | foms/areas/site_map/queries/measure_orders.py |  |
| orders.scheduled_date | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/web/measurement/dashboard.py |  | foms/areas/regional/service/boards.py |  |
| orders.as_received_date | foms/api/erp_map.py |  | foms/areas/site_map/queries/map_orders.py |  |
| orders.as_completed_date | foms/api/erp_map.py |  | foms/areas/site_map/queries/map_orders.py |  |
| orders.is_regional | foms/api/erp_map.py, foms/api/measurement/routes.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/services/measurement_undated.py, foms/services/orders/regional_missing_orders.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/measure/queries/scope.py 등 6곳 |  |
| orders.geocode_status | foms/api/erp_map.py, foms/services/geocode_candidates.py, foms/services/order_geocode.py |  | foms/services/order_geocode.py |  |
| orders.geocoded_at | foms/api/erp_map.py, foms/services/geocode_candidates.py |  | foms/areas/site_map/service/geocode_queue.py (geocoded_at) |  |
| orders.is_erp_order | foms/api/erp_map.py, foms/api/measurement/routes.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/services/orders/regional_missing_orders.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/regional/queries/missing.py 등 3곳 |  |
| orders.structured_data | foms/api/erp_map.py, foms/api/measurement/routes.py, foms/api/orders/measurement_visit.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/services/measurement_undated.py, foms/services/notifications/measure_same_day_delivery.py, foms/services/order_geocode.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_missing_orders.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/regional/queries/missing.py 등 3곳 |  |
| order_schedule_dates.id | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/measure/queries/scope.py 등 5곳 |  |
| order_schedule_dates.order_id | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/site_map/queries/map_orders.py 등 4곳 |  |
| order_schedule_dates.kind | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/measure/queries/scope.py 등 5곳 |  |
| order_schedule_dates.date | foms/api/erp_map.py, foms/services/map_snapshot.py, foms/services/measurement_read_model.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/measure/queries/scope.py 등 5곳 |  |
| users.id | foms/api/erp_map.py, foms/services/measurement/manager_color.py, foms/services/notifications/measure_same_day.py, foms/services/notifications/regional_missing_alert.py, foms/services/orders/regional_missing_orders.py |  | foms/areas/measure/queries/people.py |  |
| users.name | foms/api/erp_map.py, foms/services/measurement/manager_color.py, foms/services/notifications/regional_missing_alert.py, foms/services/orders/regional_missing_orders.py |  | foms/areas/measure/queries/people.py |  |
| users.team | foms/api/erp_map.py, foms/services/measurement/manager_color.py |  | foms/areas/measure/queries/people.py |  |
| users.is_active | foms/api/erp_map.py, foms/services/measurement/manager_color.py |  | foms/areas/measure/queries/people.py |  |
| orders.options | foms/api/measurement/routes.py, foms/services/measurement_read_model.py, foms/services/measurement_undated.py |  | foms/areas/measure/queries/board.py, foms/areas/measure/queries/scope.py 등 4곳 |  |
| orders.structured_updated_at | foms/api/measurement/routes.py |  | foms/areas/measure/service/field_update.py |  |
| order_events.id | foms/api/measurement/routes.py, foms/api/orders/measurement_visit.py, foms/api/orders/regional.py, foms/services/notifications/measure_same_day.py, foms/services/order_geocode_outbox.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_auto_share_worker.py, foms/services/orders/regional_checklist.py, foms/services/orders/regional_missing_orders.py |  | foms/areas/measure/service/field_update.py, foms/areas/measure/service/visits.py 등 5곳 |  |
| order_events.order_id | foms/api/measurement/routes.py, foms/api/orders/measurement_visit.py, foms/api/orders/regional.py, foms/services/notifications/measure_same_day.py, foms/services/order_geocode_outbox.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_auto_share_worker.py, foms/services/orders/regional_checklist.py, foms/services/orders/regional_missing_orders.py |  | foms/areas/measure/service/field_update.py, foms/areas/measure/service/visits.py 등 5곳 |  |
| order_events.event_type | foms/api/measurement/routes.py, foms/api/orders/measurement_visit.py, foms/api/orders/regional.py, foms/services/notifications/measure_same_day.py, foms/services/order_geocode_outbox.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_auto_share_worker.py, foms/services/orders/regional_checklist.py, foms/services/orders/regional_missing_orders.py |  | foms/areas/measure/service/field_update.py, foms/areas/measure/service/visits.py 등 5곳 |  |
| order_events.payload | foms/api/measurement/routes.py, foms/api/orders/measurement_visit.py, foms/api/orders/regional.py, foms/services/notifications/measure_same_day.py, foms/services/order_geocode_outbox.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_auto_share_worker.py, foms/services/orders/regional_checklist.py |  | foms/areas/measure/service/field_update.py, foms/areas/measure/service/visits.py 등 4곳 |  |
| order_events.created_by_user_id | foms/api/measurement/routes.py, foms/api/orders/measurement_visit.py, foms/api/orders/regional.py, foms/services/notifications/measure_same_day.py, foms/services/order_geocode_outbox.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_checklist.py |  | foms/areas/measure/service/field_update.py, foms/areas/measure/service/visits.py 등 4곳 |  |
| orders.mutation_version | foms/api/orders/measurement_visit.py |  | foms/areas/measure/service/visits.py |  |
| security_logs.id | foms/api/orders/measurement_visit.py |  | foms/areas/measure/service/visits.py |  |
| security_logs.user_id | foms/api/orders/measurement_visit.py |  | foms/areas/measure/service/visits.py |  |
| security_logs.message | foms/api/orders/measurement_visit.py |  | foms/areas/measure/service/visits.py |  |
| security_logs.action | foms/api/orders/measurement_visit.py |  | foms/areas/measure/service/visits.py |  |
| security_logs.target_type | foms/api/orders/measurement_visit.py |  | foms/areas/measure/service/visits.py |  |
| security_logs.target_id | foms/api/orders/measurement_visit.py |  | foms/areas/measure/service/visits.py |  |
| security_logs.detail | foms/api/orders/measurement_visit.py |  | foms/areas/measure/service/visits.py |  |
| orders.regional_memo | foms/api/orders/regional.py, foms/web/measurement/dashboard.py |  | foms/areas/regional/queries/orders.py |  |
| orders.lat | foms/services/geocode_candidates.py, foms/services/order_geocode.py |  | foms/services/order_geocode.py |  |
| orders.lng | foms/services/geocode_candidates.py, foms/services/order_geocode.py |  | foms/services/order_geocode.py |  |
| domain_side_effect_outbox.id | foms/services/geocode_delivery_handler.py, foms/services/notifications/measure_same_day.py, foms/services/notifications/measure_same_day_delivery.py, foms/services/order_geocode_outbox.py, foms/services/orders/regional_auto_share_worker.py |  | foms/services/order_geocode_outbox.py |  |
| domain_side_effect_outbox.source_domain | foms/services/geocode_delivery_handler.py, foms/services/notifications/measure_same_day.py, foms/services/order_geocode_outbox.py |  | foms/services/sidefx_outbox.py |  |
| notifications.order_id | foms/services/measurement/same_day_mark.py, foms/services/notifications/measure_same_day.py, foms/services/notifications/regional_missing_alert.py, foms/services/orders/regional_auto_share.py |  | foms/areas/measure/queries/people.py |  |
| notifications.notification_type | foms/services/measurement/same_day_mark.py, foms/services/notifications/measure_same_day.py, foms/services/notifications/regional_missing_alert.py, foms/services/orders/regional_auto_share.py |  | foms/areas/measure/queries/people.py |  |
| notifications.created_by_name | foms/services/measurement/same_day_mark.py, foms/services/notifications/measure_same_day.py, foms/services/notifications/regional_missing_alert.py |  | foms/areas/measure/queries/people.py |  |
| notifications.created_at | foms/services/measurement/same_day_mark.py, foms/services/notifications/measure_same_day.py, foms/services/orders/regional_auto_share.py |  | foms/areas/measure/queries/people.py |  |
| orders.is_self_measurement | foms/services/measurement_read_model.py, foms/services/measurement_undated.py, foms/web/measurement/dashboard.py |  | foms/areas/measure/queries/board.py, foms/areas/measure/queries/scope.py 등 3곳 |  |
| orders.regional_sales_order_upload | foms/services/measurement_read_model.py |  | foms/areas/measure/queries/board.py |  |
| orders.regional_blueprint_sent | foms/services/measurement_read_model.py |  | foms/areas/measure/queries/board.py |  |
| orders.regional_order_upload | foms/services/measurement_read_model.py |  | foms/areas/measure/queries/board.py |  |
| orders.measurement_completed | foms/services/measurement_read_model.py |  | foms/areas/measure/queries/board.py |  |
| orders.erp_measurement_date | foms/services/measurement_read_model.py |  | foms/areas/measure/queries/scope.py |  |
| orders.erp_stage_code | foms/services/measurement_undated.py |  | foms/areas/measure/queries/undated.py |  |
| domain_side_effect_outbox.effect_type | foms/services/notifications/measure_same_day.py, foms/services/order_geocode_outbox.py |  | foms/services/sidefx_outbox.py |  |
| domain_side_effect_outbox.payload | foms/services/notifications/measure_same_day.py, foms/services/notifications/measure_same_day_delivery.py, foms/services/order_geocode_outbox.py, foms/services/orders/regional_auto_share_worker.py |  | foms/services/sidefx_outbox.py |  |
| domain_side_effect_outbox.provider_idempotency_key | foms/services/notifications/measure_same_day.py |  | foms/services/sidefx_outbox.py |  |
| domain_side_effect_outbox.dedupe_key | foms/services/notifications/measure_same_day.py, foms/services/notifications/measure_same_day_delivery.py, foms/services/order_geocode_outbox.py |  | foms/services/sidefx_outbox.py |  |
| domain_side_effect_outbox.created_at | foms/services/notifications/measure_same_day.py |  | foms/services/sidefx_outbox.py |  |
| notifications.id | foms/services/notifications/measure_same_day.py, foms/services/notifications/regional_missing_alert.py, foms/services/orders/regional_auto_share.py |  | foms/areas/measure/queries/people.py |  |
| notifications.target_type | foms/services/notifications/measure_same_day.py, foms/services/notifications/regional_missing_alert.py, foms/services/orders/regional_auto_share.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notifications.target_team | foms/services/notifications/measure_same_day.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notifications.is_urgent | foms/services/notifications/measure_same_day.py, foms/services/orders/regional_auto_share.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notifications.title | foms/services/notifications/measure_same_day.py, foms/services/notifications/regional_missing_alert.py, foms/services/orders/regional_auto_share.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notifications.message | foms/services/notifications/measure_same_day.py, foms/services/notifications/regional_missing_alert.py, foms/services/orders/regional_auto_share.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notifications.created_by_user_id | foms/services/notifications/measure_same_day.py, foms/services/orders/regional_auto_share.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| orders.created_at | foms/services/notifications/measure_same_day.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_missing_orders.py, foms/web/measurement/dashboard.py |  | foms/areas/regional/queries/missing.py |  |
| order_events.created_at | foms/services/notifications/measure_same_day.py, foms/services/orders/regional_auto_share.py, foms/services/orders/regional_missing_orders.py |  | foms/areas/regional/queries/missing.py |  |
| users.created_at | foms/services/notifications/measure_same_day.py, foms/services/orders/regional_missing_orders.py |  | foms/areas/measure/queries/people.py, foms/areas/regional/service/missing.py |  |
| notifications.target_user_id | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notification_events.id | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notification_events.notification_id | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notification_events.user_state_id | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notification_events.recipient_user_id | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notification_events.event_type | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notification_user_states.id | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notification_user_states.notification_id | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notification_user_states.user_id | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notification_user_states.recipient_source | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| system_settings.setting_key | foms/services/notifications/regional_missing_alert.py |  | foms/services/erp_shipment_settings.py, foms/services/sales_commission/settings.py |  |
| system_settings.setting_value | foms/services/notifications/regional_missing_alert.py |  | foms/services/erp_shipment_settings.py |  |
| system_settings.description | foms/services/notifications/regional_missing_alert.py |  | foms/services/erp_shipment_settings.py |  |
| users.role | foms/services/notifications/regional_missing_alert.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notifications.target_role | foms/services/orders/regional_auto_share.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| notifications.facts | foms/services/orders/regional_auto_share.py |  | 뺌: 알림 · 공유 구역 몫(밤 작업과 워커) | 옛 자리에서 그대로 돈다 |
| orders.deleted_at | foms/services/orders/regional_missing_orders.py |  | foms/areas/regional/queries/missing.py |  |
| orders.shipping_scheduled_date | foms/web/measurement/dashboard.py |  | foms/areas/regional/service/boards.py |  |
