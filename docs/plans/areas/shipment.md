# 기능 목록: 출고

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (22)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /erp/shipment | foms/web/shipment/dashboard.py:433 | 저장 · 표 order_events, order_field_changes, order_freelancer_links, order_schedule_dates, orders, partner_orgs, partner_payments, partner_statements, production_inspect_photos, system_settings, users |  |  |
| GET /erp/shipment/tablet-sheet/<int:order_id> | foms/web/shipment/dashboard.py:1059 | 저장 · 표 order_attachments, order_events, order_freelancer_links, orders, partner_payments, partner_statements, production_inspect_photos, production_part_marks, production_runs, system_settings, users |  |  |
| GET /erp/shipment-settings | foms/api/shipment/settings.py:98 | 저장 · 표 security_logs, system_settings, users |  |  |
| GET /api/erp/shipment-settings | foms/api/shipment/settings.py:122 | 저장 · 표 system_settings |  |  |
| POST /api/erp/shipment-settings | foms/api/shipment/settings.py:130 | 저장 · 표 order_assignments, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/erp/shipment/update/<int:order_id> | foms/api/shipment/settings.py:285 | 대기열 push_for_notification · 실시간 · 저장 · 표 notification_events, notification_user_states, notifications, order_assignments, order_events, order_field_changes, order_freelancer_links, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, system_settings, users |  |  |
| POST /api/erp/shipment/as-recommendations | foms/api/shipment/recommendations.py:516 | 바깥 common/address_converter.py · 저장 · 표 installation_workers, orders, security_logs, users |  |  |
| POST /api/erp/shipment/as-recommendations/prewarm | foms/api/shipment/recommendations.py:568 | 바깥 common/address_converter.py · 저장 · 표 installation_workers, orders, security_logs, users |  |  |
| POST /api/erp/shipment/as-recommendations/apply | foms/api/shipment/recommendations.py:675 | 저장 · 표 installation_workers, order_assignments, order_events, order_field_changes, order_installation_assignments, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| POST /api/erp/shipment/as-recommendations/cancel | foms/api/shipment/recommendations.py:718 | 저장 · 표 installation_workers, order_assignments, order_events, order_field_changes, order_installation_assignments, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| POST /api/orders/<int:order_id>/shipment/change-ack | foms/api/shipment/change_ack.py:210 | 저장 · 표 order_assignments, order_events, order_mutation_receipts, orders, security_logs, users |  |  |
| GET /api/erp/orderer-logos | foms/api/shipment/orderer_logos.py:46 | 표 system_settings |  |  |
| POST /api/erp/orderer-logos | foms/api/shipment/orderer_logos.py:52 | 바깥 storage.py · 저장 · 표 order_assignments, security_logs, system_settings, users |  |  |
| POST /api/erp/orderer-logos/<logo_id> | foms/api/shipment/orderer_logos.py:69 | 바깥 storage.py · 저장 · 표 order_assignments, security_logs, system_settings, users |  |  |
| DELETE /api/erp/orderer-logos/<logo_id> | foms/api/shipment/orderer_logos.py:88 | 저장 · 표 order_assignments, security_logs, system_settings, users |  |  |
| GET /api/erp/orderer-logos/<logo_id>/image | foms/api/shipment/orderer_logos.py:104 | 바깥 storage.py · 표 system_settings |  |  |
| GET /api/construction/dayoff | foms/api/construction/dayoff.py:47 | 저장 · 표 installer_dayoff_requests, order_schedule_dates, orders |  |  |
| POST /api/construction/dayoff | foms/api/construction/dayoff.py:59 | 저장 · 표 installer_dayoff_requests, security_logs, users |  |  |
| POST /api/construction/dayoff/<int:request_id>/cancel | foms/api/construction/dayoff.py:83 | 저장 · 표 installer_dayoff_requests, security_logs |  |  |
| GET /api/shipment/dayoff | foms/api/shipment/dayoff.py:85 | 저장 · 표 installer_dayoff_requests, order_assignments, order_schedule_dates, orders |  |  |
| POST /api/shipment/dayoff/<int:request_id>/approve | foms/api/shipment/dayoff.py:125 | 저장 · 표 installer_dayoff_requests, order_assignments, security_logs, system_settings |  |  |
| POST /api/shipment/dayoff/<int:request_id>/reject | foms/api/shipment/dayoff.py:131 | 저장 · 표 installer_dayoff_requests, order_assignments, security_logs, system_settings |  |  |

## 뒤에서 도는 일 (3)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/erp_shipment_settings.py, foms/services/shipment_reference.py | 뺌: 이 구역의 몫이 아님(뒤에서 도는 일은 옛 이름으로 설정을 읽는다) | 옛 자리 그대로 |
| installer_pay_distances.main | tools/cron/installer_pay_distances.py:79 | 닿는 파일 foms/services/shipment_dashboard_helpers.py | 뺌: 이 구역의 몫이 아님(수당 · 시공비 구역으로 넘긴다) | 옛 자리 그대로 |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/erp_shipment_settings.py, foms/services/shipment_reference.py | 뺌: 이 구역의 몫이 아님(뒤에서 도는 일은 옛 이름으로 설정을 읽는다) | 옛 자리 그대로 |

## 빌려 쓰는 곳 (198)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/cs/as_orders.py → as_recommendation.ASRecommendationError | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → as_recommendation_commit.apply_as_recommendation_and_commit | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → as_recommendation_commit.cancel_or_detach_as_recommendation_and_commit | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → as_recommendation_commit.detach_as_recommendation_and_commit | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → as_recommendation_commit.has_as_recommendation_snapshot | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → item_workers.clean_names | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → item_workers.order_names | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → item_workers.pop_item_workers | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → main_installers.main_names | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/cs/as_orders.py → shipment_as_recommendation_cache.invalidate_shipment_as_recommendation_cache | foms/api/cs/as_orders.py | AS |  |  |
| foms/api/drawing/erp_orders_item_cancel.py → item_workers.normalize_item_workers | foms/api/drawing/erp_orders_item_cancel.py | 도면 |  |  |
| foms/api/drawing/wizard.py → orderer_logos.load_entries | foms/api/drawing/wizard.py | 도면 |  |  |
| foms/api/drawing/wizard.py → orderer_logos.logo_options | foms/api/drawing/wizard.py | 도면 |  |  |
| foms/api/erp_map.py → ship_map.shipment_map_data_response | foms/api/erp_map.py | 실측 |  |  |
| foms/api/erp_orders_structured.py → item_workers.ITEM_WORKERS_KEY | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → item_workers.is_split | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → item_workers.normalize_item_workers | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → item_workers.order_names | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → main_installers.MAIN_INSTALLERS_KEY | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → main_installers.MAIN_ITEM_WORKERS_KEY | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → main_installers.MAIN_UNTIL_KEY | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → main_installers.keep_main_on_change | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → shipment_change_alerts._dates_to_md | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/orders/field_update.py → erp_shipment_settings.load_erp_shipment_settings | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → item_workers.apply_order_workers | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → item_workers.is_split | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → item_workers.order_names | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → main_installers.keep_main_on_change | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → separate_install.separate_map | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → shipment_as_recommendation_cache.invalidate_shipment_as_recommendation_cache | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/field_update.py → shipment_change_alerts._dates_to_md | foms/api/orders/field_update.py | 주문 |  |  |
| foms/api/orders/nearby.py → schedule_recommendations.compute_construction_nearby_fallback_payload | foms/api/orders/nearby.py | 주문 |  |  |
| foms/api/orders/nearby.py → schedule_recommendations.compute_construction_nearby_success_payload | foms/api/orders/nearby.py | 주문 |  |  |
| foms/api/orders/nearby.py → schedule_recommendations.compute_nearby_success_payload | foms/api/orders/nearby.py | 주문 |  |  |
| foms/api/orders/nearby.py → schedule_recommendations.load_construction_nearby_valid_items | foms/api/orders/nearby.py | 주문 |  |  |
| foms/api/orders/nearby.py → schedule_recommendations.load_measurement_nearby_valid_items | foms/api/orders/nearby.py | 주문 |  |  |
| foms/api/orders/nearby.py → schedule_recommendations.resolve_nearby_start_coordinates | foms/api/orders/nearby.py | 주문 |  |  |
| foms/api/shipment/packing.py → settings.erp_shipment_bp | foms/api/shipment/packing.py | 생산 |  |  |
| foms/api/shipment/packing.py → shipment.packing_factory | foms/api/shipment/packing.py | 생산 |  |  |
| foms/api/shipment/packing.py → shipment_dashboard_helpers.visible_items_for_dates | foms/api/shipment/packing.py | 생산 |  |  |
| foms/api/shipment/partner_request.py → settings.erp_shipment_bp | foms/api/shipment/partner_request.py | 협력사 |  |  |
| foms/areas/completion/service/feed.py → main_installers.has_main | foms/areas/completion/service/feed.py | 완료 |  |  |
| foms/areas/completion/service/feed.py → main_installers.main_applies | foms/areas/completion/service/feed.py | 완료 |  |  |
| foms/areas/completion/service/feed.py → main_installers.main_names | foms/areas/completion/service/feed.py | 완료 |  |  |
| foms/areas/my_tasks/service/days.py → shipment_dashboard_helpers.is_sales_delivery_order | foms/areas/my_tasks/service/days.py | 주문 |  |  |
| foms/areas/my_tasks/service/days.py → shipment_read_model.as_row_days | foms/areas/my_tasks/service/days.py | 주문 |  |  |
| foms/areas/my_tasks/service/undated.py → shipment_dashboard_helpers.is_sales_delivery_order | foms/areas/my_tasks/service/undated.py | 주문 |  |  |
| foms/platform/blueprints.py → dayoff.installer_dayoff_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → shipment.erp_shipment_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → dayoff.shipment_dayoff_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → shipment.erp_shipment_page_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/services/as_dashboard_display.py → main_installers.main_names | foms/services/as_dashboard_display.py | AS |  |  |
| foms/services/common/dashboard_cache.py → shipment_as_recommendation_cache.invalidate_shipment_as_recommendation_cache | foms/services/common/dashboard_cache.py | 현황판 · 검색 |  |  |
| foms/services/construction/as_installer_detail.py → main_installers.main_names | foms/services/construction/as_installer_detail.py | 시공 |  |  |
| foms/services/construction/day_absent.py → erp_shipment_settings.current_separate_map | foms/services/construction/day_absent.py | 시공 |  |  |
| foms/services/construction/day_absent.py → phone_rows.day_worker_names | foms/services/construction/day_absent.py | 시공 |  |  |
| foms/services/construction/day_absent.py → phone_rows.not_my_day | foms/services/construction/day_absent.py | 시공 |  |  |
| foms/services/construction/day_absent.py → shipment_dashboard_helpers._normalize_worker_name | foms/services/construction/day_absent.py | 시공 |  |  |
| foms/services/construction/my_drawings.py → erp_shipment_settings.current_separate_map | foms/services/construction/my_drawings.py | 도면 |  |  |
| foms/services/construction/my_drawings.py → item_workers.day_item_names | foms/services/construction/my_drawings.py | 도면 |  |  |
| foms/services/construction/my_drawings.py → item_workers.norm_name | foms/services/construction/my_drawings.py | 도면 |  |  |
| foms/services/construction/my_drawings.py → shipment_dashboard_helpers.visible_items_for_dates | foms/services/construction/my_drawings.py | 도면 |  |  |
| foms/services/construction/phone_home.py → erp_shipment_settings.current_separate_map | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/phone_home.py → item_workers.split_outsource | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/phone_home.py → phone_rows.day_worker_names | foms/services/construction/phone_home.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → erp_shipment_settings.normalize_erp_shipment_workers | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → load_line.load_split_by_item | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → main_installers.MAIN_INSTALLERS_KEY | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → tablet_day_sheet.build_tablet_day_sheet | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → shipment_dashboard_helpers._normalize_worker_name | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → shipment_dashboard_helpers.visible_items_for_dates | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/construction/tablet_first.py → shipment_dashboard_helpers.visible_spec_units | foms/services/construction/tablet_first.py | 시공 |  |  |
| foms/services/context_processors.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/context_processors.py | 공용 틀 · 로그인 |  |  |
| foms/services/context_processors.py → erp_shipment_settings.orderer_select_options | foms/services/context_processors.py | 공용 틀 · 로그인 |  |  |
| foms/services/cs/completion_feed.py → main_installers.has_main | foms/services/cs/completion_feed.py | 완료 |  |  |
| foms/services/cs/completion_feed.py → main_installers.main_applies | foms/services/cs/completion_feed.py | 완료 |  |  |
| foms/services/cs/completion_feed.py → main_installers.main_names | foms/services/cs/completion_feed.py | 완료 |  |  |
| foms/services/drawing_wizard_defaults.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/drawing_wizard_defaults.py | 도면 |  |  |
| foms/services/drawing_wizard_defaults.py → shipment.orderer_logos | foms/services/drawing_wizard_defaults.py | 도면 |  |  |
| foms/services/erp_actions/runners.py → shipment_as_recommendation_cache.invalidate_shipment_as_recommendation_cache | foms/services/erp_actions/runners.py | 주문 |  |  |
| foms/services/estimate_service.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/estimate_service.py | 견적 계산기 |  |  |
| foms/services/installer_pay/distance.py → shipment_dashboard_helpers.shipment_dashboard_order_scope | foms/services/installer_pay/distance.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/month_view.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/installer_pay/month_view.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/month_view.py → item_workers.clean_names | foms/services/installer_pay/month_view.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/month_view.py → item_workers.order_names | foms/services/installer_pay/month_view.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/month_view.py → separate_install.separate_map | foms/services/installer_pay/month_view.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/month_view.py → shipment_dashboard_helpers.shipment_dashboard_order_scope | foms/services/installer_pay/month_view.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/order_input.py → item_workers.clean_names | foms/services/installer_pay/order_input.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/order_input.py → item_workers.day_item_names | foms/services/installer_pay/order_input.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/order_input.py → item_workers.order_names | foms/services/installer_pay/order_input.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/order_input.py → item_workers.stored_map | foms/services/installer_pay/order_input.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/order_input.py → main_installers.has_main | foms/services/installer_pay/order_input.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/order_input.py → main_installers.main_applies | foms/services/installer_pay/order_input.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/order_input.py → main_installers.main_names | foms/services/installer_pay/order_input.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/order_input.py → main_installers.main_view | foms/services/installer_pay/order_input.py | 수당 · 시공비 |  |  |
| foms/services/installer_pay/order_input.py → shipment_dashboard_helpers.is_sales_delivery_sd | foms/services/installer_pay/order_input.py | 수당 · 시공비 |  |  |
| foms/services/map_snapshot.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/map_snapshot.py | 실측 |  |  |
| foms/services/notifications/date_change.py → shipment_change_alerts._split_date_tokens | foms/services/notifications/date_change.py | 알림 |  |  |
| foms/services/notifications/installer_notices.py → item_workers.clean_names | foms/services/notifications/installer_notices.py | 시공 |  |  |
| foms/services/notifications/installer_notices.py → item_workers.norm_name | foms/services/notifications/installer_notices.py | 시공 |  |  |
| foms/services/notifications/installer_notices.py → item_workers.order_names | foms/services/notifications/installer_notices.py | 시공 |  |  |
| foms/services/notifications/link_target.py → link_target_shipment.CONSTRUCTION_TEAM | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → link_target_shipment.SHIPMENT_URL | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → link_target_shipment.add_focus | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → link_target_shipment.fact_date | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → link_target_shipment.load_change_url | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → link_target_shipment.recipient_team | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → link_target_shipment.remake_board_url | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → link_target_shipment.shipment_url | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → link_target_shipment.wish_url | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/order_date_sync.py → shipment_change.register_shipment_change_alert_listener | foms/services/order_date_sync.py | 주문 |  |  |
| foms/services/order_draft_blank.py → erp_shipment_settings.orderer_select_options | foms/services/order_draft_blank.py | 주문 |  |  |
| foms/services/orders/as_assignees.py → item_workers.clean_names | foms/services/orders/as_assignees.py | AS |  |  |
| foms/services/orders/as_assignees.py → item_workers.norm_name | foms/services/orders/as_assignees.py | AS |  |  |
| foms/services/orders/as_assignees.py → main_installers.MAIN_INSTALLERS_KEY | foms/services/orders/as_assignees.py | AS |  |  |
| foms/services/orders/as_assignees.py → main_installers.built_by_last_register | foms/services/orders/as_assignees.py | AS |  |  |
| foms/services/orders/as_assignees.py → main_installers.has_main | foms/services/orders/as_assignees.py | AS |  |  |
| foms/services/orders/as_cycle_cancel.py → item_workers.ITEM_WORKERS_KEY | foms/services/orders/as_cycle_cancel.py | AS |  |  |
| foms/services/orders/as_cycle_cancel.py → item_workers.normalize_item_workers | foms/services/orders/as_cycle_cancel.py | AS |  |  |
| foms/services/orders/as_cycle_cancel.py → main_installers.WROTE_MAIN_KEY | foms/services/orders/as_cycle_cancel.py | AS |  |  |
| foms/services/orders/as_cycle_cancel.py → main_installers.forget_main | foms/services/orders/as_cycle_cancel.py | AS |  |  |
| foms/services/orders/as_cycle_service.py → item_workers.ITEM_WORKERS_KEY | foms/services/orders/as_cycle_service.py | AS |  |  |
| foms/services/orders/as_cycle_service.py → item_workers.clean_names | foms/services/orders/as_cycle_service.py | AS |  |  |
| foms/services/orders/as_cycle_service.py → item_workers.pop_item_workers | foms/services/orders/as_cycle_service.py | AS |  |  |
| foms/services/orders/as_cycle_service.py → main_installers.WROTE_MAIN_KEY | foms/services/orders/as_cycle_service.py | AS |  |  |
| foms/services/orders/as_cycle_service.py → main_installers.remember_main | foms/services/orders/as_cycle_service.py | AS |  |  |
| foms/services/orders/calendar_company_load.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/calendar_company_load.py → erp_shipment_settings.normalize_erp_shipment_workers | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/calendar_company_load.py → separate_install.judge_order | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/calendar_company_load.py → separate_install.separate_map | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/calendar_company_load.py → shipment_dashboard_helpers._normalize_worker_name | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/calendar_company_load.py → shipment_dashboard_helpers.shipment_dashboard_order_scope | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/calendar_company_load.py → shipment_read_model.compute_shipment_derived_template_payloads | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/calendar_company_load.py → shipment_read_model.compute_shipment_panel_aggregates | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/calendar_company_load.py → shipment_read_model.our_spec_units | foms/services/orders/calendar_company_load.py | 현황판 · 검색 |  |  |
| foms/services/orders/construction_schedule.py → shipment_change_alerts._dates_to_md | foms/services/orders/construction_schedule.py | 시공 |  |  |
| foms/services/orders/dashboard_control_tower.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_control_tower.py → separate_day_counts.construction_counts_ours | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_control_tower.py → separate_install.separate_map | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_control_tower.py → shipment_dashboard_helpers.shipment_as_visit_condition | foms/services/orders/dashboard_control_tower.py | 현황판 · 검색 |  |  |
| foms/services/orders/dashboard_read_model.py → shipment_dashboard_helpers.shipment_as_visit_condition | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 |  |  |
| foms/services/orders/drawing_receipt_command.py → item_workers.normalize_item_workers | foms/services/orders/drawing_receipt_command.py | 도면 |  |  |
| foms/services/orders/order_as_owner_view.py → main_installers.has_main | foms/services/orders/order_as_owner_view.py | AS |  |  |
| foms/services/orders/order_as_owner_view.py → main_installers.main_names | foms/services/orders/order_as_owner_view.py | AS |  |  |
| foms/services/orders/remake_service.py → item_workers.ITEM_WORKERS_KEY | foms/services/orders/remake_service.py | 생산 |  |  |
| foms/services/orders/remake_service.py → item_workers.clean_names | foms/services/orders/remake_service.py | 생산 |  |  |
| foms/services/orders/remake_service.py → item_workers.pop_item_workers | foms/services/orders/remake_service.py | 생산 |  |  |
| foms/services/orders/remake_service.py → main_installers.remember_main | foms/services/orders/remake_service.py | 생산 |  |  |
| foms/services/orders/sales_delivery_map.py → schedule_recommendations.get_order_display_address | foms/services/orders/sales_delivery_map.py | 주문 |  |  |
| foms/services/orders/sales_delivery_map.py → schedule_recommendations.get_order_display_customer_name | foms/services/orders/sales_delivery_map.py | 주문 |  |  |
| foms/services/orders/sales_delivery_staff.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/orders/sales_delivery_staff.py | 주문 |  |  |
| foms/services/orders/share_send_variables.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/orders/share_send_variables.py | 파일 · 공유 링크 |  |  |
| foms/services/orders/structured_diff.py → item_load.load_label | foms/services/orders/structured_diff.py | 주문 |  |  |
| foms/services/orders/structured_diff.py → item_load.loads_by_position | foms/services/orders/structured_diff.py | 주문 |  |  |
| foms/services/partners/construction_calendar.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/construction_calendar.py → separate_day_counts.construction_counts_ours | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/construction_calendar.py → separate_install.separate_map | foms/services/partners/construction_calendar.py | 협력사 |  |  |
| foms/services/partners/request_board.py → shipment_dashboard_helpers.order_spec_units | foms/services/partners/request_board.py | 협력사 |  |  |
| foms/services/partners/shipment_board.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/partners/shipment_board.py | 협력사 |  |  |
| foms/services/partners/shipment_board.py → erp_shipment_settings.normalize_erp_shipment_workers | foms/services/partners/shipment_board.py | 협력사 |  |  |
| foms/services/partners/shipment_board.py → tablet_day_sheet.build_tablet_day_sheet | foms/services/partners/shipment_board.py | 협력사 |  |  |
| foms/services/partners/shipment_board.py → shipment_dashboard_display.attach_shipment_row_kinds | foms/services/partners/shipment_board.py | 협력사 |  |  |
| foms/services/partners/shipment_board.py → shipment_dashboard_display.drop_sales_delivery_as_rows | foms/services/partners/shipment_board.py | 협력사 |  |  |
| foms/services/partners/shipment_board.py → shipment_dashboard_display.sort_shipment_rows | foms/services/partners/shipment_board.py | 협력사 |  |  |
| foms/services/partners/shipment_board.py → shipment_dashboard_helpers.shipment_as_visit_condition | foms/services/partners/shipment_board.py | 협력사 |  |  |
| foms/services/partners/shipment_board.py → shipment_dashboard_helpers.visible_items_for_dates | foms/services/partners/shipment_board.py | 협력사 |  |  |
| foms/services/partners/statements.py → shipment_dashboard_helpers._get_order_construction_date | foms/services/partners/statements.py | 협력사 |  |  |
| foms/services/production/as_nodate_rows.py → shipment_dashboard_helpers.extract_all_construction_dates | foms/services/production/as_nodate_rows.py | 생산 |  |  |
| foms/services/production/as_nodate_rows.py → shipment_dashboard_helpers.extract_as_visit_dates | foms/services/production/as_nodate_rows.py | 생산 |  |  |
| foms/services/production/as_nodate_rows.py → shipment_dashboard_helpers.is_sales_delivery_order | foms/services/production/as_nodate_rows.py | 생산 |  |  |
| foms/services/production/as_nodate_rows.py → shipment_read_model.shipment_kind_days | foms/services/production/as_nodate_rows.py | 생산 |  |  |
| foms/services/production/as_sheet.py → shipment_dashboard_helpers.extract_all_construction_dates | foms/services/production/as_sheet.py | 생산 |  |  |
| foms/services/production/as_sheet.py → shipment_dashboard_helpers.extract_as_visit_dates | foms/services/production/as_sheet.py | 생산 |  |  |
| foms/services/production/as_sheet.py → shipment_read_model.as_row_days | foms/services/production/as_sheet.py | 생산 |  |  |
| foms/services/production/revisit_rows.py → separate_install.judge_order | foms/services/production/revisit_rows.py | 생산 |  |  |
| foms/services/production/revisit_rows.py → shipment_dashboard_helpers.extract_all_construction_dates | foms/services/production/revisit_rows.py | 생산 |  |  |
| foms/services/production/revisit_rows.py → shipment_dashboard_helpers.extract_as_visit_dates | foms/services/production/revisit_rows.py | 생산 |  |  |
| foms/services/production/revisit_rows.py → shipment_dashboard_helpers.visible_items_for_dates | foms/services/production/revisit_rows.py | 생산 |  |  |
| foms/services/production/revisit_rows.py → shipment_read_model.as_row_days | foms/services/production/revisit_rows.py | 생산 |  |  |
| foms/services/production/separate_rows.py → erp_shipment_settings.ERP_SHIPMENT_SETTINGS_KEY | foms/services/production/separate_rows.py | 생산 |  |  |
| foms/services/production/separate_rows.py → erp_shipment_settings.load_erp_shipment_settings | foms/services/production/separate_rows.py | 생산 |  |  |
| foms/services/production/separate_rows.py → item_workers.has_empty_item | foms/services/production/separate_rows.py | 생산 |  |  |
| foms/services/production/separate_rows.py → separate_install.SeparateView | foms/services/production/separate_rows.py | 생산 |  |  |
| foms/services/production/separate_rows.py → separate_install.judge | foms/services/production/separate_rows.py | 생산 |  |  |
| foms/services/production/separate_rows.py → separate_install.judge_order | foms/services/production/separate_rows.py | 생산 |  |  |
| foms/services/production/separate_rows.py → separate_install.names_hit | foms/services/production/separate_rows.py | 생산 |  |  |
| foms/services/production/separate_rows.py → separate_install.separate_map | foms/services/production/separate_rows.py | 생산 |  |  |
| foms/services/production_change_alerts.py → shipment_change_alerts._dates_to_md | foms/services/production_change_alerts.py | 생산 |  |  |
| foms/services/shipment/packing_factory.py → item_load.item_load_map | foms/services/shipment/packing_factory.py | 생산 |  |  |
| foms/services/shipment/packing_items.py → erp_shipment_settings.current_separate_map | foms/services/shipment/packing_items.py | 생산 |  |  |
| foms/services/shipment/packing_items.py → item_workers.outsource_refs | foms/services/shipment/packing_items.py | 생산 |  |  |
| foms/services/shipment/packing_load.py → item_load.item_load_map | foms/services/shipment/packing_load.py | 생산 |  |  |
| foms/web/drawing/tablet_sheet.py → orderer_logos.LOGO_KEY_PREFIX | foms/web/drawing/tablet_sheet.py | 도면 |  |  |
| foms/web/drawing/tablet_sheet.py → orderer_logos.load_entries | foms/web/drawing/tablet_sheet.py | 도면 |  |  |
| foms/web/measurement/dashboard.py → erp_shipment_settings.load_erp_shipment_settings | foms/web/measurement/dashboard.py | 실측 |  |  |
| tools/qa/compare_server.py → erp_shipment_settings.load_erp_shipment_settings | tools/qa/compare_server.py | 공용 틀 · 로그인 |  |  |
| tools/qa/fixtures/installer_dayoff.py → erp_shipment_settings.ERP_SHIPMENT_SETTINGS_KEY | tools/qa/fixtures/installer_dayoff.py | 출고 |  |  |

## 빌려 쓰는 화면 파일 (20)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/services/common/template_warm.py → templates/shipment/partials/dashboard_main.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 |  |  |
| foms/services/common/template_warm.py → templates/shipment/partials/tablet_ship_grid.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 |  |  |
| foms/web/measurement/dashboard.py → static/js/measurement/regional-shipping-export.js | foms/web/measurement/dashboard.py | 실측 |  |  |
| static/css/components/foms-tablet-day-strip.css → static/js/shipment/tablet-ship-datebar.js | static/css/components/foms-tablet-day-strip.css | 공용 틀 · 로그인 |  |  |
| static/css/contexts/construction/tablet-first.css → static/js/shipment/tablet-ship-datebar.js | static/css/contexts/construction/tablet-first.css | 시공 |  |  |
| static/css/contexts/production/home.css → static/css/contexts/shipment/separate-install.css | static/css/contexts/production/home.css | 생산 |  |  |
| static/css/foundation/foms-tablet-landscape.css → templates/shipment/partials/tablet_sheet.html | static/css/foundation/foms-tablet-landscape.css | 공용 틀 · 로그인 |  |  |
| static/js/common/foms-schedule-map.js → static/js/shipment/shipment-dashboard.js | static/js/common/foms-schedule-map.js | 공용 틀 · 로그인 |  |  |
| static/js/cs/as-dashboard-columns.js → static/js/shipment/dashboard-columns.js | static/js/cs/as-dashboard-columns.js | AS |  |  |
| static/js/settlement/commission-edit.js → static/js/shipment/shipment-dashboard.js | static/js/settlement/commission-edit.js | 수당 · 시공비 |  |  |
| templates/construction/partials/dashboard_body.html → static/js/shipment/tablet-ship-datebar.js | templates/construction/partials/dashboard_body.html | 시공 |  |  |
| templates/construction/partials/tablet_first_body.html → static/js/shipment/tablet-ship-datebar.js | templates/construction/partials/tablet_first_body.html | 시공 |  |  |
| templates/construction/partials/tablet_first_body.html → templates/partials/shared/css_bundles/foms-load-split.html | templates/construction/partials/tablet_first_body.html | 시공 |  |  |
| templates/measurement/regional_dashboard.html → static/js/measurement/regional-shipping-export.js | templates/measurement/regional_dashboard.html | 실측 |  |  |
| templates/orders/partials/dashboard_mobile_tower.html → templates/shipment/partials/dayoff_admin_home_bar.html | templates/orders/partials/dashboard_mobile_tower.html | 현황판 · 검색 |  |  |
| templates/partials/shared/css_bundles/foms-mobile-surfaces.html → static/css/components/foms-shipment-mobile.css | templates/partials/shared/css_bundles/foms-mobile-surfaces.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/foms_app_shell.html → static/css/components/foms-dayoff.css | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/foms_app_shell.html → static/js/construction/dayoff-mine.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 |  |  |
| templates/partials/shared/foms_app_shell.html → static/js/construction/dayoff-sheet.js | templates/partials/shared/foms_app_shell.html | 파일 · 공유 링크 |  |  |
| templates/shipment/partials/partner_request_drop_button.html → static/js/shipment/tablet-prb-drop.js | templates/shipment/partials/partner_request_drop_button.html | 협력사 |  |  |

## 화면 요소 (239)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dayoff-mine.js <button> data-fdo-cancel= + D.esc(r.id) + 취소 | static/js/construction/dayoff-mine.js:42 | type=button |  |  |
| dayoff-mine.js <button> data-fdo-new ＋ 휴무 신청하기 | static/js/construction/dayoff-mine.js:67 | type=button |  |  |
| dayoff-mine.js <button> data-fdo-back ‹ | static/js/construction/dayoff-mine.js:76 | type=button |  |  |
| dayoff-mine.js <div> data-fdo-layer=mine | static/js/construction/dayoff-mine.js:72 |  |  |  |
| dayoff-sheet.js <button> data-fdo-mon=-1 ‹ | static/js/construction/dayoff-sheet.js:102 | type=button |  |  |
| dayoff-sheet.js <button> data-fdo-mon=1 › | static/js/construction/dayoff-sheet.js:103 | type=button |  |  |
| dayoff-sheet.js <input> data-fdo-memo ' + ' | static/js/construction/dayoff-sheet.js:109 | type=text |  |  |
| dayoff-sheet.js <button> data-fdo-go 휴무 신청하기 | static/js/construction/dayoff-sheet.js:111 | type=button |  |  |
| dayoff-sheet.js <button> data-fdo-d= + key + ' + d + (tag ? ' | static/js/construction/dayoff-sheet.js:162 | type=button |  |  |
| dayoff-sheet.js <button> data-fdo-mine 내 휴무 › | static/js/construction/dayoff-sheet.js:222 | type=button |  |  |
| dayoff-sheet.js <div> data-fdo-toast | static/js/construction/dayoff-sheet.js:64 |  |  |  |
| dayoff-sheet.js <div> data-fdo-layer=sheet | static/js/construction/dayoff-sheet.js:216 |  |  |  |
| dayoff-admin-views.js <button> data-fdo-reject= + id + 안 됨 | static/js/shipment/dayoff-admin-views.js:75, static/js/shipment/dayoff-admin-views.js:78 | type=button |  |  |
| dayoff-admin-views.js <button> data-fdo-approve= + id + 받아 주기 | static/js/shipment/dayoff-admin-views.js:76, static/js/shipment/dayoff-admin-views.js:79 | type=button |  |  |
| dayoff-admin-views.js <button> data-fdo-past 지난 신청 보기 › | static/js/shipment/dayoff-admin-views.js:97, static/js/shipment/dayoff-admin-views.js:132 | type=button |  |  |
| dayoff-admin-views.js <button> data-fdo-pop-close ✕ | static/js/shipment/dayoff-admin-views.js:111 | type=button |  |  |
| dayoff-admin-views.js <a> href= + esc(settingsUrl) + 지난 신청 · 기사님별 달력은 출고 설정 › 시공자 › | static/js/shipment/dayoff-admin-views.js:114 |  |  |  |
| dayoff-admin-views.js <input> data-fdo-reason ' + ' | static/js/shipment/dayoff-admin-views.js:150 | type=text |  |  |
| dayoff-admin-views.js <button> data-fdo-chip 그날 시공이 많습니다 | static/js/shipment/dayoff-admin-views.js:151 | type=button |  |  |
| dayoff-admin-views.js <button> data-fdo-chip 이미 쉬는 기사님이 많습니다 | static/js/shipment/dayoff-admin-views.js:152 | type=button |  |  |
| dayoff-admin-views.js <button> data-fdo-send-reject= + esc(r.id) + 안 됨으로 보내기 | static/js/shipment/dayoff-admin-views.js:153 | type=button |  |  |
| dayoff-admin.js <button> data-fdo-admin-back ‹ | static/js/shipment/dayoff-admin.js:142 | type=button |  |  |
| dayoff-admin.js <div> data-fdo-admin-toast | static/js/shipment/dayoff-admin.js:44 |  |  |  |
| dayoff-admin.js <span> data-fdo-wait-cnt | static/js/shipment/dayoff-admin.js:120 |  |  |  |
| dayoff-admin.js <div> data-fdo-layer=admin-list | static/js/shipment/dayoff-admin.js:138 |  |  |  |
| dayoff-admin.js <div> data-fdo-pop 휴무 신청 | static/js/shipment/dayoff-admin.js:154 |  |  |  |
| dayoff-admin.js <div> data-fdo-layer=admin-reject | static/js/shipment/dayoff-admin.js:170 |  |  |  |
| image-export.js <div> class=foms-alpine-toast 이미지를 만들고 있습니다. 잠시만 기다려 주세요. | static/js/shipment/image-export.js:757 |  |  |  |
| orderer-logos.js <input> class= | static/js/shipment/orderer-logos.js:49 |  | frontend/ship_setup/logos.ts (input) | tests/frontend/ship_setup/logos.test.ts |
| orderer-logos.js <li> data-ol-id | static/js/shipment/orderer-logos.js:62 |  |  |  |
| orderer-logos.js <input> aria-label=발주사 이름 발주사 이름 | static/js/shipment/orderer-logos.js:68 |  |  |  |
| orderer-logos.js <button> class=btn btn-sm btn-outline-danger 지우기 | static/js/shipment/orderer-logos.js:78 |  |  |  |
| pc-ship-sheet.js <a> class=foms-pc-ship-drawer__open 주문 열기 | static/js/shipment/pc-ship-sheet.js:43 |  |  |  |
| pc-ship-sheet.js <button> data-pc-ship-close 닫기 | static/js/shipment/pc-ship-sheet.js:46 |  |  |  |
| pc-ship-sheet.js <button> class=foms-pc-ship-drawer__retry 다시 시도 | static/js/shipment/pc-ship-sheet.js:62 |  |  |  |
| pc-ship-sheet.js <button> class= | static/js/shipment/pc-ship-sheet.js:114 |  | frontend/ship_board/side-sheet/for-pc.ts (button) | tests/frontend/ship_board/side-sheet |
| phone-ship-sheet.js <button> class=ship-ph-btn 다시 불러오기 | static/js/shipment/phone-ship-sheet.js:38 |  |  |  |
| phone-ship-sheet.js <button> class= | static/js/shipment/phone-ship-sheet.js:137 |  | frontend/ship_board/phone/sheet.ts (submitByButton) | tests/frontend/ship_board/phone |
| ship-item-workers.js <button> data-ship-worker-cell | static/js/shipment/ship-item-workers.js:127 | type=button |  |  |
| ship-item-workers.js <button> data-iw-chk= + k + ' + ' | static/js/shipment/ship-item-workers.js:140 | type=button |  |  |
| ship-item-workers.js <div> aria-label=넣을 품목 넣을 품목 | static/js/shipment/ship-item-workers.js:163 |  |  |  |
| shipment-as-note.js <button> data-as-note-close ✕ | static/js/shipment/shipment-as-note.js:54 | type=button |  |  |
| shipment-as-note.js <textarea> aria-label=AS 내용 AS 내용 | static/js/shipment/shipment-as-note.js:55 |  |  |  |
| shipment-as-note.js <button> data-as-note-save 저장 | static/js/shipment/shipment-as-note.js:57 | type=button |  |  |
| shipment-as-note.js <button> data-as-note-pick | static/js/shipment/shipment-as-note.js:73 |  |  |  |
| shipment-change-alert.js <button> class= | static/js/shipment/shipment-change-alert.js:286 |  | 뺌: 화면 요소가 아니라 옛 파일의 설명글 | 옛 자리 그대로 |
| shipment-dashboard.js <button> class=btn btn-sm btn-outline-danger line-remove-btn &times; | static/js/shipment/shipment-dashboard.js:504, static/js/shipment/shipment-dashboard.js:832 | type=button |  |  |
| shipment-dashboard.js <input> data-key=erp_shipment_site_extra ' + ' | static/js/shipment/shipment-dashboard.js:506, static/js/shipment/shipment-dashboard.js:834 | type=text |  |  |
| shipment-dashboard.js <select> class=form-select form-select-sm site-extra-color ' + ' | static/js/shipment/shipment-dashboard.js:507, static/js/shipment/shipment-dashboard.js:835 |  |  |  |
| shipment-dashboard.js <button> data-order-id= + orderId + 저장된 주소 불러오기 | static/js/shipment/shipment-dashboard.js:509, static/js/shipment/shipment-dashboard.js:837 | type=button |  |  |
| shipment-dashboard.js <button> class=btn btn-sm btn-outline-danger btn-remove-site-extra &times; | static/js/shipment/shipment-dashboard.js:510, static/js/shipment/shipment-dashboard.js:838 | type=button |  |  |
| shipment-dashboard.js <input> data-order-id= + orderId + ' + ' | static/js/shipment/shipment-dashboard.js:685 | type=text |  |  |
| shipment-dashboard.js <button> class=btn btn-sm btn-outline-secondary shipment-btn-load-saved-text-row 저장된 값 불러오기 | static/js/shipment/shipment-dashboard.js:692 | type=button |  |  |
| shipment-dashboard.js <button> class=btn btn-sm btn-outline-danger btn-remove-shipment-text-row &times; | static/js/shipment/shipment-dashboard.js:693 | type=button |  |  |
| shipment-dashboard.js <button> data-shipment-order-id= + escHtml(t.order_id) + 삭제 | static/js/shipment/shipment-dashboard.js:1037 | type=button |  |  |
| shipment-dashboard.js <button> data-bs-toggle=collapse '; html += ' | static/js/shipment/shipment-dashboard.js:1052 | type=button |  |  |
| shipment-dashboard.js <button> data-shipment-order-id= + escHtml(t.order_id) + '; html += (r.linked_from_shipment_order | static/js/shipment/shipment-dashboard.js:1096 | type=button |  |  |
| shipment-dashboard.js <button> data-ref-lat= + escHtml(targetLat) + | static/js/shipment/shipment-dashboard.js:1102 | type=button |  |  |
| shipment-dashboard.js <a> class=dropdown-item | static/js/shipment/shipment-dashboard.js:286 |  |  |  |
| tablet-ship-assign-sep.js <button> data-ship-name= + esc(nameOf(p)) + | static/js/shipment/tablet-ship-assign-sep.js:54 | type=button |  |  |
| tablet-ship-assign-sep.js <div> data-ship-our-head | static/js/shipment/tablet-ship-assign-sep.js:92 |  |  |  |
| tablet-ship-assign-sep.js <div> data-ship-sep-group | static/js/shipment/tablet-ship-assign-sep.js:98 |  |  |  |
| tablet-ship-assign.js <button> data-ship-name= + esc(p.name) + | static/js/shipment/tablet-ship-assign.js:63 | type=button |  |  |
| tablet-ship-assign.js <button> data-ship-act=close ✕ | static/js/shipment/tablet-ship-assign.js:188 | type=button |  |  |
| tablet-ship-assign.js <input> aria-label=직접 쓰기 직접 쓰기 | static/js/shipment/tablet-ship-assign.js:191 | type=text |  |  |
| tablet-ship-assign.js <button> data-ship-act=add 넣기 | static/js/shipment/tablet-ship-assign.js:192 | type=button |  |  |
| tablet-ship-assign.js <button> data-ship-act=write 직접 쓰기 | static/js/shipment/tablet-ship-assign.js:193 | type=button |  |  |
| tablet-ship-assign.js <button> data-ship-act=clear 비우기 | static/js/shipment/tablet-ship-assign.js:194 | type=button |  |  |
| tablet-ship-assign.js <div> aria-label=시공자 고르기 시공자 고르기 | static/js/shipment/tablet-ship-assign.js:180 |  |  |  |
| tablet-ship-datebar.js <a> href=?date=… 라 누르면 셸(erp-shell.js 의 a[href] 가로채기)이 조각 | static/js/shipment/tablet-ship-datebar.js:4 |  | 뺌: 화면 요소가 아니라 옛 파일의 설명글 | 옛 자리 그대로 |
| tablet-ship-expand.js <button> class= ) 한 번 더 누르면 접는다(close(false) 가 처음 HTML 을 | static/js/shipment/tablet-ship-expand.js:3 |  | 뺌: 화면 요소가 아니라 옛 파일의 설명글 | 옛 자리 그대로 |
| tablet-ship-expand.js <button> data-ship-collapse 제품 줄 접기 | static/js/shipment/tablet-ship-expand.js:27 |  |  |  |
| tablet-ship-sheet.js <button> data-ship-as-log-state=loading 다시 불러오기 | static/js/shipment/tablet-ship-sheet.js:73 |  |  |  |
| dashboard_main.html <button> data-fdo-admin-open | templates/shipment/partials/dashboard_main.html:38 | type=button |  |  |
| dashboard_main.html <button> id=btn-reset-column-widths 컬럼 폭을 기본값으로 초기화 | templates/shipment/partials/dashboard_main.html:43 |  |  |  |
| dashboard_main.html <button> id=btn-export-image | templates/shipment/partials/dashboard_main.html:47 |  |  |  |
| dashboard_main.html <a> id=btn-export-xlsx 지금 보는 날짜의 출고 목록을 엑셀로 저장 | templates/shipment/partials/dashboard_main.html:52 |  |  |  |
| dashboard_main.html <a> href={{ url_for('erp_shipment.erp_shipment_settings') }} | templates/shipment/partials/dashboard_main.html:58, templates/shipment/partials/dashboard_main.html:406 |  | templates/ship_board/head_pc.html (erp_shipment_settings), templates/ship_board/spare_strip.html (erp_shipment_settings) | tests/areas/ship_board/test_page_html.py |
| dashboard_main.html <button> data-ship-days-nav=-1 &#9664; | templates/shipment/partials/dashboard_main.html:108 | type=button |  |  |
| dashboard_main.html <a> data-ship-day={{ selected_date }} {{ selected_date }} | templates/shipment/partials/dashboard_main.html:111 |  |  |  |
| dashboard_main.html <a> data-ship-day={{ d.date }} {{ d.date }} {{ _ship_wdn[d.weekday] }}요 | templates/shipment/partials/dashboard_main.html:114 |  |  |  |
| dashboard_main.html <button> data-ship-days-nav=1 &#9654; | templates/shipment/partials/dashboard_main.html:117 | type=button |  |  |
| dashboard_main.html <button> data-ship-search-toggle 검색 열기 | templates/shipment/partials/dashboard_main.html:129 | type=button |  |  |
| dashboard_main.html <form> id=foms-ship-pcbar-filter 출고 검색 | templates/shipment/partials/dashboard_main.html:130 |  |  |  |
| dashboard_main.html <input> name=q aria-label=검색 검색 | templates/shipment/partials/dashboard_main.html:131 | type=search |  |  |
| dashboard_main.html <button> aria-label=조회 조회 | templates/shipment/partials/dashboard_main.html:132 | type=submit |  |  |
| dashboard_main.html <button> data-ship-map-open | templates/shipment/partials/dashboard_main.html:136, templates/shipment/partials/dashboard_main.html:191 | type=button |  |  |
| dashboard_main.html <button> data-as-seq-fast AS 를 시공 시간 빠른 순으로 | templates/shipment/partials/dashboard_main.html:139, templates/shipment/partials/dashboard_main.html:194 | type=button |  |  |
| dashboard_main.html <button> data-shipment-as-recommend-open 현재 표시된 출고 건 기준 인근 AS 일정 추천 | templates/shipment/partials/dashboard_main.html:142 | type=button |  |  |
| dashboard_main.html <button> data-ship-more-toggle 더보기 &#9662; | templates/shipment/partials/dashboard_main.html:148 | type=button |  |  |
| dashboard_main.html <input> id=foms-ship-pcbar-date 기준 날짜 | templates/shipment/partials/dashboard_main.html:152 | type=date |  |  |
| dashboard_main.html <button> class=foms-ship-more__go 열기 | templates/shipment/partials/dashboard_main.html:153 | type=submit |  |  |
| dashboard_main.html <button> data-ship-cap-toggle 날짜별 남은 자수 | templates/shipment/partials/dashboard_main.html:158 | type=button |  |  |
| dashboard_main.html <button> class=foms-ship-more__item js-shipment-export-trigger 오늘 출고표를 그림으로 내려받기 | templates/shipment/partials/dashboard_main.html:166 | type=button |  |  |
| dashboard_main.html <form> class=erp-pro-filter-form erp-pro-filter-form--inline-mobile | templates/shipment/partials/dashboard_main.html:176 |  |  |  |
| dashboard_main.html <input> name=q | templates/shipment/partials/dashboard_main.html:179 | type=text |  |  |
| dashboard_main.html <input> name=date | templates/shipment/partials/dashboard_main.html:183 | type=date |  |  |
| dashboard_main.html <button> class=erp-pro-btn erp-pro-btn--primary | templates/shipment/partials/dashboard_main.html:186 | type=submit |  |  |
| dashboard_main.html <button> id=shipment-as-recommend-btn 현재 표시된 출고 건 기준 인근 AS 일정 추천 | templates/shipment/partials/dashboard_main.html:197 | type=button |  |  |
| dashboard_main.html <button> data-bs-dismiss=modal Close | templates/shipment/partials/dashboard_main.html:212, templates/shipment/partials/dashboard_main.html:240 | type=button |  |  |
| dashboard_main.html <button> data-bs-dismiss=modal 닫기 | templates/shipment/partials/dashboard_main.html:228 | type=button |  |  |
| dashboard_main.html <a> href={{ url_for('erp_shipment_page.erp_shipment_dashboard', date=today_date, q=search_q or '') }} | templates/shipment/partials/dashboard_main.html:287 |  | templates/ship_board/body.html (erp-shipment-mobile-summary__action) | tests/areas/ship_board/test_page_html.py |
| dashboard_main.html <button> class=erp-shipment-mobile-summary__action erp-shipment-mobile-summary__action--secondary js-shipment-export-trigger | templates/shipment/partials/dashboard_main.html:291 | type=button |  |  |
| dashboard_main.html <a> href={{ url_for('erp_shipment_page.erp_shipment_dashboard') }} 초기화 | templates/shipment/partials/dashboard_main.html:304 |  | templates/ship_board/days_left.html (erp_shipment_dashboard) | tests/areas/ship_board/test_page_html.py |
| dashboard_main.html <a> href={{ url_for('erp_shipment_page.erp_shipment_dashboard', date=today_date, q=search_q or '') }} 오늘 | templates/shipment/partials/dashboard_main.html:306 |  | templates/ship_board/days_left.html (today_date) | tests/areas/ship_board/test_page_html.py |
| dashboard_main.html <a> id=date-{{ item.date }} | templates/shipment/partials/dashboard_main.html:316 |  | templates/ship_board/days_left.html (date-) | tests/areas/ship_board/test_page_html.py |
| dashboard_main.html <a> href={{ url_for('erp_shipment_page.erp_shipment_dashboard', date=item.date, q=search_q or '') }}#date-{{ item.date }} | templates/shipment/partials/dashboard_main.html:395 |  | templates/ship_board/days_left.html (search_q), templates/ship_board/spare_strip.html (search_q) | tests/areas/ship_board/test_page_html.py |
| dashboard_main.html <button> aria-label=컬럼 크기 조절 컬럼 크기 조절 | templates/shipment/partials/dashboard_main.html:451, templates/shipment/partials/dashboard_main.html:452, templates/shipment/partials/dashboard_main.html:453, templates/shipment/partials/dashboard_main.html:454, templates/shipment/partials/dashboard_main.html:455, templates/shipment/partials/dashboard_main.html:456, templates/shipment/partials/dashboard_main.html:457, templates/shipment/partials/dashboard_main.html:458, templates/shipment/partials/dashboard_main.html:459, templates/shipment/partials/dashboard_main.html:460, templates/shipment/partials/dashboard_main.html:461, templates/shipment/partials/dashboard_main.html:462 |  |  |  |
| dashboard_main.html <a> href={{ url_for('order_edit.edit_order', order_id=r.id, return_to='erp_shipment_dashboard') }}?open=erp-order 주문 상세 | templates/shipment/partials/dashboard_main.html:628 |  | templates/ship_board/pc_row_customer.html (edit_order) | tests/areas/ship_board/test_pc_table_html.py |
| dashboard_main.html <button> data-shipment-order-id={{ r.shipment_as_recommendation_link.shipment_order_id }} 추천 취소 | templates/shipment/partials/dashboard_main.html:632 | type=button |  |  |
| dashboard_main.html <button> data-as-note-open {{ r.as_note_text or '입력' }} | templates/shipment/partials/dashboard_main.html:669 | type=button |  |  |
| dashboard_main.html <button> data-as-seq-move=-1 ▲ | templates/shipment/partials/dashboard_main.html:693 | type=button |  |  |
| dashboard_main.html <button> data-as-seq-move=1 ▼ | templates/shipment/partials/dashboard_main.html:693 | type=button |  |  |
| dashboard_main.html <button> class=btn btn-sm btn-outline-danger line-remove-btn &times; | templates/shipment/partials/dashboard_main.html:741 | type=button |  |  |
| dashboard_main.html <input> data-key=erp_shipment_site_extra | templates/shipment/partials/dashboard_main.html:744 | type=text |  |  |
| dashboard_main.html <select> class=form-select form-select-sm site-extra-color 글자색 | templates/shipment/partials/dashboard_main.html:748 |  |  |  |
| dashboard_main.html <button> class=btn btn-sm btn-outline-danger btn-remove-site-extra &times; | templates/shipment/partials/dashboard_main.html:759 | type=button |  |  |
| dashboard_main.html <button> data-order-id={{ r.id }} + | templates/shipment/partials/dashboard_main.html:767, templates/shipment/partials/dashboard_main.html:820, templates/shipment/partials/dashboard_main.html:856 | type=button |  |  |
| dashboard_main.html <input> data-order-id={{ r.id }} | templates/shipment/partials/dashboard_main.html:784, templates/shipment/partials/dashboard_main.html:807, templates/shipment/partials/dashboard_main.html:843 | type=text |  |  |
| dashboard_main.html <button> class=btn btn-sm btn-outline-secondary shipment-btn-load-saved-text-row 저장된 값 불러오기 | templates/shipment/partials/dashboard_main.html:787 | type=button |  |  |
| dashboard_main.html <button> class=btn btn-sm btn-outline-danger btn-remove-shipment-text-row &times; | templates/shipment/partials/dashboard_main.html:789, templates/shipment/partials/dashboard_main.html:812, templates/shipment/partials/dashboard_main.html:848 | type=button |  |  |
| dashboard_main.html <button> class=btn btn-sm btn-outline-secondary shipment-btn-load-saved-text-row 저장된 도면담당자 불러오기 | templates/shipment/partials/dashboard_main.html:810 | type=button |  |  |
| dashboard_main.html <button> class=btn btn-sm btn-outline-secondary shipment-btn-load-saved-text-row 저장된 시공자 불러오기 | templates/shipment/partials/dashboard_main.html:846 | type=button |  |  |
| dashboard_main.html <button> data-ship-worker-cell 시공자 고르기 — 지금 {{ _wk_names¦join(', ') }} | templates/shipment/partials/dashboard_main.html:872 | type=button |  |  |
| dayoff_admin_home_bar.html <button> data-fdo-admin-bar | templates/shipment/partials/dayoff_admin_home_bar.html:7 | type=button |  |  |
| item_load_cells.html <button> data-load-pick {{ load_icon(_px) }}{{ p }} | templates/shipment/partials/item_load_cells.html:18 | type=button |  |  |
| item_load_cells.html <button> data-load-both 두 곳에서 나눠 싣기 | templates/shipment/partials/item_load_cells.html:24 | type=button |  |  |
| item_load_cells.html <button> data-load-all {{ load_icon(_px) }}{{ p }} | templates/shipment/partials/item_load_cells.html:30 | type=button |  |  |
| item_worker_cells.html <button> data-ship-worker-cell {{- iw_inner(ln, can_assign, view, same_ | templates/shipment/partials/item_worker_cells.html:20 | type=button |  |  |
| orderer_logos_tab.html <form> data-ol-add | templates/shipment/partials/orderer_logos_tab.html:10 |  |  |  |
| orderer_logos_tab.html <input> name=name aria-label=새 발주사 이름 새 발주사 이름 | templates/shipment/partials/orderer_logos_tab.html:11 | type=text |  |  |
| orderer_logos_tab.html <input> name=file aria-label=로고 그림 로고 그림 | templates/shipment/partials/orderer_logos_tab.html:12 | type=file |  |  |
| orderer_logos_tab.html <button> class=btn btn-sm btn-outline-success | templates/shipment/partials/orderer_logos_tab.html:13 | type=submit |  |  |
| settings_body.html <a> href={{ url_for('erp_shipment_page.erp_shipment_dashboard') }} | templates/shipment/partials/settings_body.html:5 |  | templates/ship_setup/body.html (erp_shipment_dashboard) | tests/areas/ship_setup/test_page_html.py |
| settings_body.html <button> id=tab-basic 기본 설정 | templates/shipment/partials/settings_body.html:16 | type=button |  |  |
| settings_body.html <button> id=tab-workers 시공자 | templates/shipment/partials/settings_body.html:19 | type=button |  |  |
| settings_body.html <button> id=tab-orderer-logos 발주사 로고 | templates/shipment/partials/settings_body.html:22 | type=button |  |  |
| settings_body.html <input> data-key=construction_time | templates/shipment/partials/settings_body.html:35 | type=text |  |  |
| settings_body.html <button> class=btn btn-sm btn-outline-danger btn-remove-setting &times; | templates/shipment/partials/settings_body.html:36, templates/shipment/partials/settings_body.html:54, templates/shipment/partials/settings_body.html:72, templates/shipment/partials/settings_body.html:88, templates/shipment/partials/settings_body.html:106, templates/shipment/partials/settings_body.html:142, templates/shipment/partials/settings_body.html:174, templates/shipment/partials/settings_body.html:199, templates/shipment/partials/settings_body.html:336, templates/shipment/partials/settings_body.html:351, templates/shipment/partials/settings_body.html:370, templates/shipment/partials/settings_body.html:376, templates/shipment/partials/settings_body.html:383 | type=button |  |  |
| settings_body.html <button> data-key=construction_time | templates/shipment/partials/settings_body.html:40 | type=button |  |  |
| settings_body.html <input> data-key=drawing_manager | templates/shipment/partials/settings_body.html:51 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-dm-en | templates/shipment/partials/settings_body.html:52 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-dm-phone | templates/shipment/partials/settings_body.html:53 | type=text |  |  |
| settings_body.html <button> data-key=drawing_manager | templates/shipment/partials/settings_body.html:58 | type=button |  |  |
| settings_body.html <input> data-key=measurement_manager | templates/shipment/partials/settings_body.html:69 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-mm-phone | templates/shipment/partials/settings_body.html:70 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-mm-sort 정렬순서 (숫자가 작을수록 위) | templates/shipment/partials/settings_body.html:71 | type=number |  |  |
| settings_body.html <button> data-key=measurement_manager | templates/shipment/partials/settings_body.html:76 | type=button |  |  |
| settings_body.html <input> data-key=site_extra | templates/shipment/partials/settings_body.html:87 | type=text |  |  |
| settings_body.html <button> data-key=site_extra | templates/shipment/partials/settings_body.html:92 | type=button |  |  |
| settings_body.html <input> data-key=orderer_options | templates/shipment/partials/settings_body.html:105 | type=text |  |  |
| settings_body.html <button> data-key=orderer_options | templates/shipment/partials/settings_body.html:110 | type=button |  |  |
| settings_body.html <input> data-key=construction_workers | templates/shipment/partials/settings_body.html:140 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-worker-capacity | templates/shipment/partials/settings_body.html:141 | type=number |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-worker-phone | templates/shipment/partials/settings_body.html:144 | type=text |  |  |
| settings_body.html <input> class=setting-worker-off-dates | templates/shipment/partials/settings_body.html:145 | type=hidden |  |  |
| settings_body.html <button> class=worker-cal-nav btn-cal-prev &lsaquo; | templates/shipment/partials/settings_body.html:148, templates/shipment/partials/settings_body.html:357 | type=button |  |  |
| settings_body.html <button> class=worker-cal-nav btn-cal-next &rsaquo; | templates/shipment/partials/settings_body.html:150, templates/shipment/partials/settings_body.html:359 | type=button |  |  |
| settings_body.html <button> data-key=construction_workers | templates/shipment/partials/settings_body.html:160 | type=button |  |  |
| settings_body.html <input> data-key=as_technicians | templates/shipment/partials/settings_body.html:173 | type=text |  |  |
| settings_body.html <button> data-key=as_technicians | templates/shipment/partials/settings_body.html:178 | type=button |  |  |
| settings_body.html <input> data-key=separate_installers 별도 시공 이름 | templates/shipment/partials/settings_body.html:193 | type=text |  |  |
| settings_body.html <input> name=sep-kind-{{ loop.index }} 협력사 지방 시공 | templates/shipment/partials/settings_body.html:196 | type=radio |  |  |
| settings_body.html <input> name=sep-kind-{{ loop.index }} 외주 시공 | templates/shipment/partials/settings_body.html:197 | type=radio |  |  |
| settings_body.html <button> data-key=separate_installers | templates/shipment/partials/settings_body.html:203 | type=button |  |  |
| settings_body.html <button> id=btn-save-settings | templates/shipment/partials/settings_body.html:215 | type=button |  |  |
| settings_body.html <input> data-key=separate_installers ' + ' | templates/shipment/partials/settings_body.html:331 | type=text |  |  |
| settings_body.html <input> name= + group + 협력사 지방 시공 | templates/shipment/partials/settings_body.html:333 | type=radio |  |  |
| settings_body.html <input> name= + group + 외주 시공 | templates/shipment/partials/settings_body.html:334 | type=radio |  |  |
| settings_body.html <input> data-key=construction_workers ' + ' | templates/shipment/partials/settings_body.html:349 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-worker-capacity ' + ' | templates/shipment/partials/settings_body.html:350 | type=number |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-worker-phone ' + ' | templates/shipment/partials/settings_body.html:353 | type=text |  |  |
| settings_body.html <input> class=setting-worker-off-dates ' + ' | templates/shipment/partials/settings_body.html:354 | type=hidden |  |  |
| settings_body.html <input> data-key=measurement_manager ' + ' | templates/shipment/partials/settings_body.html:367 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-mm-phone ' + ' | templates/shipment/partials/settings_body.html:368 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-mm-sort ' + ' | templates/shipment/partials/settings_body.html:369 | type=number |  |  |
| settings_body.html <input> data-key=drawing_manager ' + ' | templates/shipment/partials/settings_body.html:373 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-dm-en ' + ' | templates/shipment/partials/settings_body.html:374 | type=text |  |  |
| settings_body.html <input> class=form-control form-control-sm setting-dm-phone ' + ' | templates/shipment/partials/settings_body.html:375 | type=text |  |  |
| settings_body.html <input> data-key= + key + ' + ' | templates/shipment/partials/settings_body.html:382 | type=text |  |  |
| shipment_change_macros.html <button> data-order-id={{ order_id }} 확인 | templates/shipment/partials/shipment_change_macros.html:43 | type=button |  |  |
| shipment_change_macros.html <a> data-shipment-change-chip 목록에서 이 주문으로 이동 | templates/shipment/partials/shipment_change_macros.html:60 |  |  |  |
| shipment_mobile_edit_sheet.html <button> data-bs-dismiss=offcanvas 닫기 | templates/shipment/partials/shipment_mobile_edit_sheet.html:10 | type=button |  |  |
| shipment_mobile_edit_sheet.html <form> data-shipment-mobile-edit-form | templates/shipment/partials/shipment_mobile_edit_sheet.html:13 |  |  |  |
| shipment_mobile_edit_sheet.html <input> name=order_id | templates/shipment/partials/shipment_mobile_edit_sheet.html:14 | type=hidden |  |  |
| shipment_mobile_edit_sheet.html <input> name=construction_time | templates/shipment/partials/shipment_mobile_edit_sheet.html:17 |  |  |  |
| shipment_mobile_edit_sheet.html <input> name=drawing_managers | templates/shipment/partials/shipment_mobile_edit_sheet.html:21 |  |  |  |
| shipment_mobile_edit_sheet.html <input> name=construction_workers | templates/shipment/partials/shipment_mobile_edit_sheet.html:25 |  |  |  |
| shipment_mobile_edit_sheet.html <textarea> name=site_extra | templates/shipment/partials/shipment_mobile_edit_sheet.html:31 |  |  |  |
| shipment_mobile_edit_sheet.html <button> data-shipment-mobile-edit-submit 저장 | templates/shipment/partials/shipment_mobile_edit_sheet.html:34 | type=submit |  |  |
| shipment_phone.html <button> data-fdo-admin-bar | templates/shipment/partials/shipment_phone.html:13 | type=button |  |  |
| shipment_phone_day.html <a> href={{ url_for('erp_shipment_page.erp_shipment_dashboard', date=today_date, **_keep) }} 오늘 | templates/shipment/partials/shipment_phone_day.html:13 |  | templates/ship_board/phone_day.html (erp_shipment_dashboard) | tests/areas/ship_board/test_phone_html.py |
| shipment_phone_day.html <a> href={{ url_for('erp_shipment_page.erp_shipment_dashboard', date=d.date, **_keep) }} aria-label={{ d.date[5:7]¦int }}/{{ d.date[8:10]¦int }} {{ _wdn[d.weekday] }} 오늘 출고 {{ d.count }}건 AS {{ d.as_count }}건 별도 {{ d.separate_count }}건 {{ d.date[5:7]¦int }}/{{ d.date[8:10]¦in | templates/shipment/partials/shipment_phone_day.html:17 |  | templates/ship_board/phone_day.html (erp_shipment_dashboard) | tests/areas/ship_board/test_phone_html.py |
| shipment_phone_day.html <form> data-ship-ph-other | templates/shipment/partials/shipment_phone_day.html:19 |  |  |  |
| shipment_phone_day.html <input> name={{ _k }} | templates/shipment/partials/shipment_phone_day.html:20 | type=hidden | templates/ship_board/phone_day.html (hidden) | tests/areas/ship_board/test_phone_html.py |
| shipment_phone_day.html <input> data-ship-ph-other-date 다른 날 고르기 | templates/shipment/partials/shipment_phone_day.html:21 | type=date |  |  |
| shipment_phone_head.html <form> action={{ url_for('erp_shipment_page.erp_shipment_dashboard') }} aria-label=출고 찾기 출고 찾기 | templates/shipment/partials/shipment_phone_head.html:16 |  |  |  |
| shipment_phone_head.html <input> name={{ _k }} | templates/shipment/partials/shipment_phone_head.html:17 | type=hidden | templates/ship_board/phone_head.html (hidden) | tests/areas/ship_board/test_phone_html.py |
| shipment_phone_head.html <input> name=q aria-label=찾을 말 찾을 말 | templates/shipment/partials/shipment_phone_head.html:19 | type=search |  |  |
| shipment_phone_head.html <a> href={{ _back_href }} aria-label=찾기 닫기 찾기 닫기 | templates/shipment/partials/shipment_phone_head.html:20 |  |  |  |
| shipment_phone_head.html <button> data-shipment-as-recommend-open AS추천 | templates/shipment/partials/shipment_phone_head.html:23 | type=button |  |  |
| shipment_phone_head.html <button> aria-label=출고표 그림으로 저장 저장 | templates/shipment/partials/shipment_phone_head.html:24 | type=button | templates/ship_board/phone_head.html (js-shipment-export-trigger) | tests/areas/ship_board/test_phone_html.py |
| shipment_phone_head.html <a> href={{ url_for('order_pages.add_order', open='erp-order', wizard=1) }} aria-label=주문 생성 주문 생성 | templates/shipment/partials/shipment_phone_head.html:26 |  |  |  |
| shipment_phone_head.html <a> href={{ url_for('erp_shipment_page.erp_shipment_dashboard', ship_view='mine', q=_q) }} | templates/shipment/partials/shipment_phone_head.html:31 |  | templates/ship_board/phone_head.html (ship_view) | tests/areas/ship_board/test_phone_html.py |
| shipment_phone_head.html <a> href={{ url_for('erp_shipment_page.erp_shipment_dashboard', ship_view='all', date=(selected_date if (_sp.view == 'all' and not search_q) else none), q=_q) }} 전체 | templates/shipment/partials/shipment_phone_head.html:32 |  | templates/ship_board/phone_head.html (ship_view) | tests/areas/ship_board/test_phone_html.py |
| shipment_phone_mine.html <input> name=date | templates/shipment/partials/shipment_phone_mine.html:9 | type=hidden |  |  |
| shipment_phone_rows.html <button> data-ship-ph-row={{ r.id }} | templates/shipment/partials/shipment_phone_rows.html:27, templates/shipment/partials/shipment_phone_rows.html:35 | type=button |  |  |
| shipment_phone_sheet.html <button> data-foms-tl-open={{ order.id }} 주문 진행 타임라인 열기 | templates/shipment/partials/shipment_phone_sheet.html:25 | type=button |  |  |
| shipment_phone_sheet.html <button> data-ship-ph-close 닫기 | templates/shipment/partials/shipment_phone_sheet.html:26 | type=button |  |  |
| shipment_phone_sheet.html <a> href=tel:{{ phone_digits }} 전화 걸기 | templates/shipment/partials/shipment_phone_sheet.html:38 |  |  |  |
| shipment_phone_sheet.html <a> href=https://map.kakao.com/?q={{ _addr¦urlencode }} 지도 | templates/shipment/partials/shipment_phone_sheet.html:39 |  |  |  |
| shipment_phone_sheet.html <a> href=tel:{{ _p.manager_tel }} {{ _p.manager }} | templates/shipment/partials/shipment_phone_sheet.html:51 |  |  |  |
| shipment_phone_sheet.html <a> href=tel:{{ _p.drawing_tels[_dn] }} {{ _dn }} | templates/shipment/partials/shipment_phone_sheet.html:53 |  |  |  |
| shipment_phone_sheet.html <a> href=tel:{{ _p.worker_tels[_wn] }} {{ _wn }} | templates/shipment/partials/shipment_phone_sheet.html:55 |  |  |  |
| shipment_phone_sheet.html <button> data-ship-worker-cell {{ ln.names¦join(', ') if ln.names else | templates/shipment/partials/shipment_phone_sheet.html:65 | type=button |  |  |
| shipment_phone_sheet.html <button> data-ship-worker-cell {{ '시공자 바꾸기' if _wk_names else '시공자 고르기' | templates/shipment/partials/shipment_phone_sheet.html:69 | type=button |  |  |
| shipment_phone_sheet.html <button> data-insp-at={{ _at.n }} 검수 사진 {{ _at.n + 1 }} 크게 보기 | templates/shipment/partials/shipment_phone_sheet.html:85 | type=button |  |  |
| shipment_phone_sheet.html <button> data-load-save 저장 | templates/shipment/partials/shipment_phone_sheet.html:124 | type=button |  |  |
| shipment_phone_sheet.html <a> href={{ _p.todo.href }} {{ _p.todo.label }} | templates/shipment/partials/shipment_phone_sheet.html:140 |  | templates/ship_board/phone_sheet.html (todo) | tests/areas/ship_board/test_phone_sheet_html.py |
| shipment_phone_sheet.html <button> data-foms-pf-triggerdata-foms-packing-trigger | templates/shipment/partials/shipment_phone_sheet.html:144 | type=button | templates/ship_board/phone_sheet.html (data-foms-packing-trigger) | tests/areas/ship_board/test_phone_sheet_html.py |
| shipment_phone_sheet.html <button> data-ship-ph-drawings={{ url_for('erp_shipment_page.erp_shipment_tablet_sheet', order_id=order.id, face='phone', part='drawings', date=_p.date or None) }} 도면 {{ _p.drawing_count }}장 | templates/shipment/partials/shipment_phone_sheet.html:146 | type=button |  |  |
| shipment_phone_sheet.html <a> href={{ url_for('erp_dashboard.erp_order_label', order_id=order.id) }} QR 라벨 | templates/shipment/partials/shipment_phone_sheet.html:149 |  | templates/ship_board/phone_sheet.html (erp_order_label) | tests/areas/ship_board/test_phone_sheet_html.py |
| shipment_phone_sheet.html <button> data-shipment-order-id={{ _p.rec_link.shipment_order_id }} 추천 취소 | templates/shipment/partials/shipment_phone_sheet.html:152 | type=button |  |  |
| shipment_phone_sheet.html <a> href={{ _p.detail_href }} 주문 열기 | templates/shipment/partials/shipment_phone_sheet.html:159 |  | templates/ship_board/phone_sheet.html (detail_href) | tests/areas/ship_board/test_phone_sheet_html.py |
| shipment_phone_sheet.html <a> href={{ _p.edit_href }} 주문 수정 | templates/shipment/partials/shipment_phone_sheet.html:161 |  | templates/ship_board/phone_sheet.html (edit_href) | tests/areas/ship_board/test_phone_sheet_html.py |
| shipment_phone_sheet.html <button> data-shipment-mobile-edit-trigger 출고 정보 수정 | templates/shipment/partials/shipment_phone_sheet.html:164 | type=button |  |  |
| tablet_sheet.html <a> href=tel:{{ phone_digits }} 전화 걸기 | templates/shipment/partials/tablet_sheet.html:30 |  |  |  |
| tablet_sheet.html <a> href=https://map.kakao.com/?q={{ _addr¦urlencode }} 지도 | templates/shipment/partials/tablet_sheet.html:35 |  |  |  |
| tablet_sheet.html <a> data-foms-erp-no-shell=1 AS 탭에서 열기 | templates/shipment/partials/tablet_sheet.html:56 |  |  |  |
| tablet_sheet.html <button> data-tablet-time-chip 오전 8시 | templates/shipment/partials/tablet_sheet.html:131 | type=button |  |  |
| tablet_sheet.html <button> data-tablet-time-chip 오후 1시 | templates/shipment/partials/tablet_sheet.html:132 | type=button |  |  |
| tablet_sheet.html <button> data-tablet-time-custom-trigger 직접 | templates/shipment/partials/tablet_sheet.html:133 | type=button |  |  |
| tablet_sheet.html <input> data-tablet-assign-time 시공 시간 | templates/shipment/partials/tablet_sheet.html:135 | type=text |  |  |
| tablet_sheet.html <input> data-tablet-assign-memo 현장 메모 | templates/shipment/partials/tablet_sheet.html:143 | type=text |  |  |
| tablet_sheet.html <button> data-tablet-sheet-action=sheet-cancel {{ '취소' if _sheet_edit else '닫기' }} | templates/shipment/partials/tablet_sheet.html:155 | type=button |  |  |
| tablet_sheet.html <button> data-tablet-sheet-action=shipment-save 저장 | templates/shipment/partials/tablet_sheet.html:157 | type=button |  |  |
| tablet_ship_grid.html <button> data-ship-expand {{ product_text }} — 제품별로 보기 | templates/shipment/partials/tablet_ship_grid.html:114 | type=button |  |  |
| tablet_ship_grid.html <button> data-ship-worker-cell 시공자 고르기 — 지금 {{ _names¦join(', ') }} | templates/shipment/partials/tablet_ship_grid.html:159 | type=button |  |  |
| tablet_ship_grid.html <button> data-shipment-as-recommend-open ＋ 날짜 없는 AS — 이 날에 넣기 | templates/shipment/partials/tablet_ship_grid.html:182 | type=button |  |  |

## JS 듣는 움직임 (76)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dayoff-mine.js click | static/js/construction/dayoff-mine.js:144 |  |  |  |
| dayoff-mine.js pageshow | static/js/construction/dayoff-mine.js:166 |  |  |  |
| dayoff-mine.js DOMContentLoaded | static/js/construction/dayoff-mine.js:169 |  | frontend/dayoff/worker/start.ts (startWorkerDayoff) | tests/frontend/dayoff/worker |
| dayoff-sheet.js click | static/js/construction/dayoff-sheet.js:230 |  |  |  |
| dayoff-sheet.js keydown | static/js/construction/dayoff-sheet.js:250 |  |  |  |
| regional-shipping-export.js click | static/js/measurement/regional-shipping-export.js:520 |  |  |  |
| regional-shipping-export.js DOMContentLoaded | static/js/measurement/regional-shipping-export.js:580 |  | 뺌: 이 구역의 몫이 아님(실측 구역으로 넘긴다) | 옛 자리 그대로 |
| dashboard-columns.js mousedown | static/js/shipment/dashboard-columns.js:88 |  |  |  |
| dashboard-columns.js mousemove | static/js/shipment/dashboard-columns.js:131 |  |  |  |
| dashboard-columns.js mouseup | static/js/shipment/dashboard-columns.js:132 |  |  |  |
| dashboard-columns.js click | static/js/shipment/dashboard-columns.js:140 |  |  |  |
| dashboard-columns.js DOMContentLoaded | static/js/shipment/dashboard-columns.js:166 |  | frontend/ship_board/main.ts (startScreen) | tests/frontend/ship_board/order.test.ts |
| dashboard-columns.js foms:erp-shell-fragment-swapped | static/js/shipment/dashboard-columns.js:172 |  |  |  |
| dashboard-columns.js foms:ship-pc-table-loaded | static/js/shipment/dashboard-columns.js:174 |  |  |  |
| dayoff-admin.js click | static/js/shipment/dayoff-admin.js:208 |  |  |  |
| dayoff-admin.js keydown | static/js/shipment/dayoff-admin.js:233 |  |  |  |
| dayoff-admin.js DOMContentLoaded | static/js/shipment/dayoff-admin.js:256 |  | frontend/dayoff/admin/start.ts (startAdminDayoff) | tests/frontend/dayoff/admin |
| dayoff-admin.js load | static/js/shipment/dayoff-admin.js:259 |  |  |  |
| image-export.js click | static/js/shipment/image-export.js:770 |  |  |  |
| image-export.js DOMContentLoaded | static/js/shipment/image-export.js:832 |  | frontend/ship_board/main.ts (startScreen) | tests/frontend/ship_board/order.test.ts |
| image-export.js foms:erp-shell-fragment-swapped | static/js/shipment/image-export.js:838 |  |  |  |
| orderer-logos.js change | static/js/shipment/orderer-logos.js:53, static/js/shipment/orderer-logos.js:74 |  |  |  |
| orderer-logos.js click | static/js/shipment/orderer-logos.js:80 |  |  |  |
| orderer-logos.js submit | static/js/shipment/orderer-logos.js:124 |  |  |  |
| pc-ship-sheet.js click | static/js/shipment/pc-ship-sheet.js:64, static/js/shipment/pc-ship-sheet.js:116, static/js/shipment/pc-ship-sheet.js:227 |  |  |  |
| pc-ship-sheet.js keydown | static/js/shipment/pc-ship-sheet.js:243 |  |  |  |
| pc-ship-sheet.js foms:erp-shell-fragment-swapped | static/js/shipment/pc-ship-sheet.js:257 |  |  |  |
| phone-ship-sheet.js click | static/js/shipment/phone-ship-sheet.js:42, static/js/shipment/phone-ship-sheet.js:183 |  |  |  |
| phone-ship-sheet.js change | static/js/shipment/phone-ship-sheet.js:193 |  |  |  |
| phone-ship-sheet.js keydown | static/js/shipment/phone-ship-sheet.js:198 |  |  |  |
| phone-ship-sheet.js touchstart | static/js/shipment/phone-ship-sheet.js:212 |  |  |  |
| phone-ship-sheet.js touchmove | static/js/shipment/phone-ship-sheet.js:224 |  |  |  |
| phone-ship-sheet.js touchend | static/js/shipment/phone-ship-sheet.js:249 |  |  |  |
| phone-ship-sheet.js touchcancel | static/js/shipment/phone-ship-sheet.js:250 |  |  |  |
| phone-ship-sheet.js foms:ship-phone-edit-saved | static/js/shipment/phone-ship-sheet.js:253 |  |  |  |
| phone-ship-sheet.js hidden.bs.offcanvas | static/js/shipment/phone-ship-sheet.js:258 |  |  |  |
| phone-ship-sheet.js foms:erp-shell-fragment-swapped | static/js/shipment/phone-ship-sheet.js:261 |  |  |  |
| phone-ship-sheet.js DOMContentLoaded | static/js/shipment/phone-ship-sheet.js:267 |  | frontend/ship_board/main.ts (startScreen) | tests/frontend/ship_board/order.test.ts |
| ship-item-load-both.js click | static/js/shipment/ship-item-load-both.js:30 |  |  |  |
| ship-item-load.js foms:ship-refs-changed | static/js/shipment/ship-item-load.js:266 |  | frontend/ship_board/item-workers/refs-event.ts (CHANGED) | tests/frontend/ship_board/item-load |
| ship-item-load.js foms:ship-load-saved | static/js/shipment/ship-item-load.js:272 |  | 없앰: 저장한 뒤 새 코드는 함수를 바로 부른다(신호를 주고받던 두 파일이 한 묶음이 됨) | tests/frontend/ship_board/item-load |
| ship-item-load.js click | static/js/shipment/ship-item-load.js:274 |  |  |  |
| ship-item-workers.js foms:ship-refs-changed | static/js/shipment/ship-item-workers.js:257 |  | frontend/ship_board/item-workers/refs-event.ts (CHANGED) | tests/frontend/ship_board/item-workers |
| shipment-as-note.js click | static/js/shipment/shipment-as-note.js:193 |  |  |  |
| shipment-as-note.js keydown | static/js/shipment/shipment-as-note.js:213 |  |  |  |
| shipment-change-alert.js click | static/js/shipment/shipment-change-alert.js:271 |  |  |  |
| shipment-change-alert.js foms:erp-shell-fragment-swapped | static/js/shipment/shipment-change-alert.js:290, static/js/shipment/shipment-change-alert.js:291 |  |  |  |
| shipment-dashboard.js blur | static/js/shipment/shipment-dashboard.js:243, static/js/shipment/shipment-dashboard.js:433, static/js/shipment/shipment-dashboard.js:515, static/js/shipment/shipment-dashboard.js:794, static/js/shipment/shipment-dashboard.js:843 |  |  |  |
| shipment-dashboard.js mousedown | static/js/shipment/shipment-dashboard.js:274, static/js/shipment/shipment-dashboard.js:311, static/js/shipment/shipment-dashboard.js:721 |  |  |  |
| shipment-dashboard.js click | static/js/shipment/shipment-dashboard.js:299, static/js/shipment/shipment-dashboard.js:388, static/js/shipment/shipment-dashboard.js:417, static/js/shipment/shipment-dashboard.js:449, static/js/shipment/shipment-dashboard.js:474, static/js/shipment/shipment-dashboard.js:496, static/js/shipment/shipment-dashboard.js:514, static/js/shipment/shipment-dashboard.js:525, static/js/shipment/shipment-dashboard.js:532, static/js/shipment/shipment-dashboard.js:543, static/js/shipment/shipment-dashboard.js:548, static/js/shipment/shipment-dashboard.js:717, static/js/shipment/shipment-dashboard.js:736, static/js/shipment/shipment-dashboard.js:820, static/js/shipment/shipment-dashboard.js:859, static/js/shipment/shipment-dashboard.js:860, static/js/shipment/shipment-dashboard.js:871, static/js/shipment/shipment-dashboard.js:1256, static/js/shipment/shipment-dashboard.js:1457 |  |  |  |
| shipment-dashboard.js change | static/js/shipment/shipment-dashboard.js:465, static/js/shipment/shipment-dashboard.js:526, static/js/shipment/shipment-dashboard.js:852 |  |  |  |
| shipment-dashboard.js foms:main-content-swapped | static/js/shipment/shipment-dashboard.js:815, static/js/shipment/shipment-dashboard.js:1369 |  |  |  |
| shipment-entry.js DOMContentLoaded | static/js/shipment/shipment-entry.js:90 |  | frontend/ship_board/main.ts (startScreen) | tests/frontend/ship_board/order.test.ts |
| shipment-entry.js foms:erp-shell-fragment-swapped | static/js/shipment/shipment-entry.js:97 |  |  |  |
| shipment-focus-mark.js click | static/js/shipment/shipment-focus-mark.js:55 |  |  |  |
| tablet-prb-drop.js click | static/js/shipment/tablet-prb-drop.js:41 |  |  |  |
| tablet-prb-drop.js keydown | static/js/shipment/tablet-prb-drop.js:48 |  |  |  |
| tablet-prb-drop.js resize | static/js/shipment/tablet-prb-drop.js:51 |  |  |  |
| tablet-prb-drop.js foms:erp-shell-fragment-swapped | static/js/shipment/tablet-prb-drop.js:53 |  |  |  |
| tablet-ship-assign.js click | static/js/shipment/tablet-ship-assign.js:250 |  |  |  |
| tablet-ship-assign.js keydown | static/js/shipment/tablet-ship-assign.js:274 |  |  |  |
| tablet-ship-assign.js scroll | static/js/shipment/tablet-ship-assign.js:285 |  |  |  |
| tablet-ship-assign.js resize | static/js/shipment/tablet-ship-assign.js:288 |  |  |  |
| tablet-ship-assign.js foms:erp-shell-fragment-swapped | static/js/shipment/tablet-ship-assign.js:291 |  |  |  |
| tablet-ship-capstrip.js click | static/js/shipment/tablet-ship-capstrip.js:38 |  |  |  |
| tablet-ship-capstrip.js foms:erp-shell-fragment-swapped | static/js/shipment/tablet-ship-capstrip.js:47 |  |  |  |
| tablet-ship-capstrip.js foms:main-content-swapped | static/js/shipment/tablet-ship-capstrip.js:48 |  |  |  |
| tablet-ship-datebar.js click | static/js/shipment/tablet-ship-datebar.js:61 |  |  |  |
| tablet-ship-datebar.js keydown | static/js/shipment/tablet-ship-datebar.js:84 |  |  |  |
| tablet-ship-datebar.js scroll | static/js/shipment/tablet-ship-datebar.js:94 |  |  |  |
| tablet-ship-datebar.js foms:erp-shell-fragment-swapped | static/js/shipment/tablet-ship-datebar.js:104 |  |  |  |
| tablet-ship-datebar.js foms:main-content-swapped | static/js/shipment/tablet-ship-datebar.js:105 |  |  |  |
| tablet-ship-datebar.js resize | static/js/shipment/tablet-ship-datebar.js:106 |  |  |  |
| tablet-ship-expand.js click | static/js/shipment/tablet-ship-expand.js:38 |  |  |  |
| tablet-ship-sheet.js click | static/js/shipment/tablet-ship-sheet.js:25, static/js/shipment/tablet-ship-sheet.js:38, static/js/shipment/tablet-ship-sheet.js:77 |  |  |  |
| tablet-ship-sheet.js foms:erp-shell-fragment-swapped | static/js/shipment/tablet-ship-sheet.js:110 |  |  |  |

## JS 누르는 자리 (104)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dayoff-mine.js [data-foms-dayoff-open] | static/js/construction/dayoff-mine.js:147 |  |  |  |
| dayoff-mine.js [data-fdo-layer="mine"] | static/js/construction/dayoff-mine.js:156 |  |  |  |
| dayoff-mine.js [data-fdo-cancel] | static/js/construction/dayoff-mine.js:157 |  |  |  |
| dayoff-mine.js [data-fdo-new] | static/js/construction/dayoff-mine.js:159 |  |  |  |
| dayoff-mine.js [data-fdo-back] | static/js/construction/dayoff-mine.js:160 |  |  |  |
| dayoff-sheet.js [data-fdo-layer="sheet"] | static/js/construction/dayoff-sheet.js:232 |  |  |  |
| dayoff-sheet.js [data-fdo-d] | static/js/construction/dayoff-sheet.js:233 |  |  |  |
| dayoff-sheet.js [data-fdo-mon] | static/js/construction/dayoff-sheet.js:235 |  |  |  |
| dayoff-sheet.js [data-fdo-go] | static/js/construction/dayoff-sheet.js:244 |  |  |  |
| dayoff-sheet.js [data-fdo-mine] | static/js/construction/dayoff-sheet.js:246 |  |  |  |
| dayoff-sheet.js [data-fdo-close] | static/js/construction/dayoff-sheet.js:247 |  |  |  |
| regional-shipping-export.js .shipping-alert-card | static/js/measurement/regional-shipping-export.js:517 |  | 뺌: 이 구역의 몫이 아님(실측 구역으로 넘긴다) | 옛 자리 그대로 |
| dashboard-columns.js th | static/js/shipment/dashboard-columns.js:101 |  | frontend/ship_board/board/columns.ts (closest) | tests/frontend/ship_board/board |
| dayoff-admin.js [data-fdo-layer] | static/js/shipment/dayoff-admin.js:190, static/js/shipment/dayoff-admin.js:218, static/js/shipment/dayoff-admin.js:230 |  |  |  |
| dayoff-admin.js [data-fdo-admin-bar] | static/js/shipment/dayoff-admin.js:212 |  |  |  |
| dayoff-admin.js [data-fdo-admin-open] | static/js/shipment/dayoff-admin.js:213 |  |  |  |
| dayoff-admin.js [data-fdo-pop-close] | static/js/shipment/dayoff-admin.js:214 |  |  |  |
| dayoff-admin.js [data-fdo-admin-back] | static/js/shipment/dayoff-admin.js:215 |  |  |  |
| dayoff-admin.js [data-fdo-reject-close] | static/js/shipment/dayoff-admin.js:216 |  |  |  |
| dayoff-admin.js [data-fdo-chip] | static/js/shipment/dayoff-admin.js:217 |  |  |  |
| dayoff-admin.js [data-fdo-send-reject] | static/js/shipment/dayoff-admin.js:222 |  |  |  |
| dayoff-admin.js [data-fdo-pop],[data-fdo-layer="admin-list"],[data-fdo-admin-settings] | static/js/shipment/dayoff-admin.js:223 |  | frontend/dayoff/admin/start.ts (DECIDE_PLACES) | tests/frontend/dayoff/admin |
| dayoff-admin.js [data-fdo-approve] | static/js/shipment/dayoff-admin.js:225 |  |  |  |
| dayoff-admin.js [data-fdo-reject] | static/js/shipment/dayoff-admin.js:226 |  |  |  |
| dayoff-admin.js [data-fdo-past] | static/js/shipment/dayoff-admin.js:227 |  |  |  |
| pc-ship-sheet.js [data-pc-ship-close], [data-tablet-sheet-action="sheet-cancel"] | static/js/shipment/pc-ship-sheet.js:232 |  |  |  |
| pc-ship-sheet.js [data-tablet-sheet-action="shipment-save"] | static/js/shipment/pc-ship-sheet.js:233 |  |  |  |
| pc-ship-sheet.js tr.shipment-row, .foms-ship-names, .modal, .dropdown-menu | static/js/shipment/pc-ship-sheet.js:238 |  | frontend/ship_board/side-sheet/sheet.ts (KEEPS_OPEN) | tests/frontend/ship_board/side-sheet |
| pc-ship-sheet.js input, textarea, select, [contenteditable="true"] | static/js/shipment/pc-ship-sheet.js:248 |  |  |  |
| phone-ship-sheet.js .ship-ph-sheet | static/js/shipment/phone-ship-sheet.js:106 |  |  |  |
| phone-ship-sheet.js [data-ship-ph-row] | static/js/shipment/phone-ship-sheet.js:186 |  |  |  |
| phone-ship-sheet.js [data-ship-ph-close] | static/js/shipment/phone-ship-sheet.js:188 |  |  |  |
| phone-ship-sheet.js [data-ship-ph-drawings] | static/js/shipment/phone-ship-sheet.js:189 |  |  |  |
| phone-ship-sheet.js [data-ship-ph-other-date] | static/js/shipment/phone-ship-sheet.js:194 |  |  |  |
| phone-ship-sheet.js [data-ship-ph-drawer] | static/js/shipment/phone-ship-sheet.js:216 |  |  |  |
| phone-ship-sheet.js input, textarea, select | static/js/shipment/phone-ship-sheet.js:219 |  | frontend/ship_board/phone/drag.ts (closest) | tests/frontend/ship_board/phone |
| phone-ship-sheet.js .ship-ph-sheet__scroll | static/js/shipment/phone-ship-sheet.js:220 |  |  |  |
| ship-item-load-both.js [data-load-both] | static/js/shipment/ship-item-load-both.js:31 |  |  |  |
| ship-item-load.js [data-load-mode] | static/js/shipment/ship-item-load.js:26, static/js/shipment/ship-item-load.js:31, static/js/shipment/ship-item-load.js:38 |  |  |  |
| ship-item-load.js [data-load-size] | static/js/shipment/ship-item-load.js:28 |  |  |  |
| ship-item-load.js [data-order-id] | static/js/shipment/ship-item-load.js:31 |  |  |  |
| ship-item-load.js [data-version] | static/js/shipment/ship-item-load.js:44 |  |  |  |
| ship-item-load.js .ship-load | static/js/shipment/ship-item-load.js:80, static/js/shipment/ship-item-load.js:186 |  |  |  |
| ship-item-load.js .ship-ph-sheet | static/js/shipment/ship-item-load.js:229 |  |  |  |
| ship-item-load.js [data-load-pick], [data-load-all], [data-load-save] | static/js/shipment/ship-item-load.js:275 |  | frontend/ship_board/item-load/pick.ts (data-load-save) | tests/frontend/ship_board/item-load |
| ship-item-workers.js [data-items] | static/js/shipment/ship-item-workers.js:35 |  |  |  |
| ship-item-workers.js .foms-tablet-shipgrid-wrap | static/js/shipment/ship-item-workers.js:106, static/js/shipment/ship-item-workers.js:119 |  |  |  |
| ship-item-workers.js tr | static/js/shipment/ship-item-workers.js:120 |  | frontend/ship_board/item-workers/panel.ts (closest) | tests/frontend/ship_board/item-workers |
| ship-item-workers.js [data-order-id] | static/js/shipment/ship-item-workers.js:186, static/js/shipment/ship-item-workers.js:267 |  |  |  |
| shipment-as-note.js tr.shipment-row | static/js/shipment/shipment-as-note.js:151 |  |  |  |
| shipment-as-note.js [data-as-note-open] | static/js/shipment/shipment-as-note.js:197 |  |  |  |
| shipment-as-note.js [data-as-note-close] | static/js/shipment/shipment-as-note.js:198 |  |  |  |
| shipment-as-note.js [data-as-note-save] | static/js/shipment/shipment-as-note.js:199 |  |  |  |
| shipment-as-note.js [data-as-note-pick] | static/js/shipment/shipment-as-note.js:200 |  |  |  |
| shipment-as-note.js [data-as-seq-move] | static/js/shipment/shipment-as-note.js:208 |  |  |  |
| shipment-as-note.js [data-as-seq-fast] | static/js/shipment/shipment-as-note.js:209 |  |  |  |
| shipment-as-note.js [data-ship-map-open] | static/js/shipment/shipment-as-note.js:210 |  |  |  |
| shipment-change-alert.js #shipment-dashboard-table, #foms-tablet-ship-grid | static/js/shipment/shipment-change-alert.js:182 |  | frontend/ship_board/change-alert/jump.ts (shipment-dashboard-table) | tests/frontend/ship_board/change-alert |
| shipment-dashboard.js button | static/js/shipment/shipment-dashboard.js:389 |  | frontend/ship_board/board/add-buttons.ts (closest) | tests/frontend/ship_board/board |
| shipment-dashboard.js input | static/js/shipment/shipment-dashboard.js:389 |  | frontend/ship_board/board/add-buttons.ts (closest) | tests/frontend/ship_board/board |
| shipment-dashboard.js select | static/js/shipment/shipment-dashboard.js:389 |  | frontend/ship_board/board/add-buttons.ts (closest) | tests/frontend/ship_board/board |
| shipment-dashboard.js li | static/js/shipment/shipment-dashboard.js:418, static/js/shipment/shipment-dashboard.js:428, static/js/shipment/shipment-dashboard.js:450, static/js/shipment/shipment-dashboard.js:460, static/js/shipment/shipment-dashboard.js:477, static/js/shipment/shipment-dashboard.js:511, static/js/shipment/shipment-dashboard.js:549 |  | frontend/ship_board/board/text-cells.ts (ROW), frontend/ship_board/board/site-extra.ts (closest) | tests/frontend/ship_board/board |
| shipment-dashboard.js ul | static/js/shipment/shipment-dashboard.js:498, static/js/shipment/shipment-dashboard.js:824 |  | frontend/ship_board/board/text-cells.ts (LIST), frontend/ship_board/board/site-extra.ts (closest) | tests/frontend/ship_board/board |
| shipment-dashboard.js .shipment-edit-list[data-order-id][data-field] | static/js/shipment/shipment-dashboard.js:558 |  |  |  |
| shipment-dashboard.js .shipment-text-row | static/js/shipment/shipment-dashboard.js:702, static/js/shipment/shipment-dashboard.js:724, static/js/shipment/shipment-dashboard.js:739, static/js/shipment/shipment-dashboard.js:769, static/js/shipment/shipment-dashboard.js:797 |  |  |  |
| shipment-dashboard.js .btn-remove-shipment-text-row, .shipment-btn-load-saved-text-row | static/js/shipment/shipment-dashboard.js:722 |  |  |  |
| shipment-dashboard.js .shipment-text-row .shipment-text-view | static/js/shipment/shipment-dashboard.js:737 |  |  |  |
| shipment-dashboard.js .btn-add-shipment-text-row | static/js/shipment/shipment-dashboard.js:752 |  |  |  |
| shipment-dashboard.js .actions-on-hover | static/js/shipment/shipment-dashboard.js:759 |  |  |  |
| shipment-dashboard.js .btn-remove-shipment-text-row | static/js/shipment/shipment-dashboard.js:766 |  |  |  |
| shipment-dashboard.js .shipment-btn-load-saved-text-row | static/js/shipment/shipment-dashboard.js:784 |  |  |  |
| shipment-dashboard.js .shipment-text-input | static/js/shipment/shipment-dashboard.js:795 |  |  |  |
| shipment-dashboard.js #shipment-as-recommend-btn, [data-shipment-as-recommend-open] | static/js/shipment/shipment-dashboard.js:1257 |  | frontend/ship_board/recommend/window.ts (shipment-as-recommend-btn) | tests/frontend/ship_board/recommend |
| shipment-dashboard.js .js-shipment-as-rec-cancel | static/js/shipment/shipment-dashboard.js:1265 |  |  |  |
| shipment-dashboard.js #shipmentAsRecommendModal | static/js/shipment/shipment-dashboard.js:1283 |  | frontend/ship_board/recommend/window.ts (shipmentAsRecommendModal) | tests/frontend/ship_board/recommend |
| shipment-dashboard.js .js-shipment-as-rec-map | static/js/shipment/shipment-dashboard.js:1286 |  |  |  |
| shipment-dashboard.js .js-shipment-as-rec-apply | static/js/shipment/shipment-dashboard.js:1314 |  |  |  |
| shipment-dashboard.js .js-asrec-card | static/js/shipment/shipment-dashboard.js:1317 |  |  |  |
| tablet-prb-drop.js [data-prb-drop-toggle] | static/js/shipment/tablet-prb-drop.js:44 |  |  |  |
| tablet-prb-drop.js [data-prb-drop-scrim], [data-prb-drop-close] | static/js/shipment/tablet-prb-drop.js:45 |  |  |  |
| tablet-ship-assign.js [data-version] | static/js/shipment/tablet-ship-assign.js:108 |  |  |  |
| tablet-ship-assign.js [data-ship-main-row] | static/js/shipment/tablet-ship-assign.js:110 |  |  |  |
| tablet-ship-assign.js [data-order-id] | static/js/shipment/tablet-ship-assign.js:112 |  |  |  |
| tablet-ship-assign.js [data-ship-people] | static/js/shipment/tablet-ship-assign.js:172 |  |  |  |
| tablet-ship-assign.js [data-items] | static/js/shipment/tablet-ship-assign.js:179 |  |  |  |
| tablet-ship-assign.js [data-ship-pay] | static/js/shipment/tablet-ship-assign.js:179 |  |  |  |
| tablet-ship-assign.js [data-ship-ph] | static/js/shipment/tablet-ship-assign.js:181 |  |  |  |
| tablet-ship-assign.js [data-ship-name] | static/js/shipment/tablet-ship-assign.js:227 |  |  |  |
| tablet-ship-assign.js [data-iw-chk] | static/js/shipment/tablet-ship-assign.js:232 |  |  |  |
| tablet-ship-assign.js [data-ship-act] | static/js/shipment/tablet-ship-assign.js:234 |  |  |  |
| tablet-ship-assign.js [data-ship-worker-cell] | static/js/shipment/tablet-ship-assign.js:257 |  |  |  |
| tablet-ship-capstrip.js [data-ship-cap-toggle] | static/js/shipment/tablet-ship-capstrip.js:39 |  |  |  |
| tablet-ship-datebar.js .foms-ship-days | static/js/shipment/tablet-ship-datebar.js:28, static/js/shipment/tablet-ship-datebar.js:66 |  |  |  |
| tablet-ship-datebar.js [data-ship-days-nav] | static/js/shipment/tablet-ship-datebar.js:64 |  |  |  |
| tablet-ship-datebar.js [data-ship-pop] | static/js/shipment/tablet-ship-datebar.js:71 |  |  |  |
| tablet-ship-datebar.js [data-ship-cap-toggle], .js-shipment-export-trigger | static/js/shipment/tablet-ship-datebar.js:77 |  |  |  |
| tablet-ship-expand.js [data-ship-people] | static/js/shipment/tablet-ship-expand.js:12 |  |  |  |
| tablet-ship-expand.js tr | static/js/shipment/tablet-ship-expand.js:22 |  | frontend/ship_board/tablet/expand.ts (closest) | tests/frontend/ship_board/tablet |
| tablet-ship-expand.js [data-ship-expand], [data-ship-collapse] | static/js/shipment/tablet-ship-expand.js:39 |  |  |  |
| tablet-ship-sheet.js .foms-tablet-shipgrid-wrap tr[data-foms-sheet-url] | static/js/shipment/tablet-ship-sheet.js:27 |  |  |  |
| tablet-ship-sheet.js .foms-ship-sheet | static/js/shipment/tablet-ship-sheet.js:40, static/js/shipment/tablet-ship-sheet.js:41 |  |  |  |
| tablet-ship-sheet.js [data-tablet-time-chip] | static/js/shipment/tablet-ship-sheet.js:43 |  |  |  |
| tablet-ship-sheet.js [data-tablet-time-custom-trigger] | static/js/shipment/tablet-ship-sheet.js:48 |  |  |  |
| tablet-ship-sheet.js .as-rchart-file | static/js/shipment/tablet-ship-sheet.js:54 |  |  |  |

## JS 부르는 주소 (15)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dayoff-mine.js /api/construction/dayoff | static/js/construction/dayoff-mine.js:9 |  |  |  |
| dayoff-sheet.js /api/construction/dayoff | static/js/construction/dayoff-sheet.js:11 |  |  |  |
| dayoff-admin.js /api/shipment/dayoff | static/js/shipment/dayoff-admin.js:10 |  |  |  |
| orderer-logos.js /api/erp/orderer-logos | static/js/shipment/orderer-logos.js:16 |  |  |  |
| pc-ship-sheet.js /api/erp/shipment/update/ | static/js/shipment/pc-ship-sheet.js:204 |  |  |  |
| ship-item-load.js /api/erp/shipment/update/ | static/js/shipment/ship-item-load.js:125 |  |  |  |
| shipment-as-note.js /api/erp/shipment/update/ | static/js/shipment/shipment-as-note.js:29 |  |  |  |
| shipment-change-alert.js /api/orders/ | static/js/shipment/shipment-change-alert.js:245 |  |  |  |
| shipment-dashboard.js /api/erp/shipment-settings | static/js/shipment/shipment-dashboard.js:229 |  |  |  |
| shipment-dashboard.js /api/erp/shipment/update/ | static/js/shipment/shipment-dashboard.js:332 |  |  |  |
| shipment-dashboard.js /api/erp/shipment/as-recommendations | static/js/shipment/shipment-dashboard.js:1171 |  |  |  |
| shipment-dashboard.js /api/erp/shipment/as-recommendations/apply | static/js/shipment/shipment-dashboard.js:1229 |  | frontend/ship_board/recommend/link.ts (apply) | tests/frontend/ship_board/recommend |
| shipment-dashboard.js /api/erp/shipment/as-recommendations/cancel | static/js/shipment/shipment-dashboard.js:1242 |  | frontend/ship_board/recommend/link.ts (cancel) | tests/frontend/ship_board/recommend |
| shipment-dashboard.js /api/erp/shipment/as-recommendations/prewarm | static/js/shipment/shipment-dashboard.js:1426 |  | frontend/ship_board/recommend/prewarm.ts (prewarm) | tests/frontend/ship_board/recommend |
| tablet-ship-assign.js /api/erp/shipment/update/ | static/js/shipment/tablet-ship-assign.js:112 |  |  |  |

## JS 붙이는 표지 (37)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| dayoff-mine.js data-fdo-layer | static/js/construction/dayoff-mine.js:74 |  |  |  |
| dayoff-sheet.js data-fdo-toast | static/js/construction/dayoff-sheet.js:66 |  |  |  |
| dayoff-sheet.js data-fdo-layer | static/js/construction/dayoff-sheet.js:218 |  |  |  |
| dashboard-columns.js data-ship-resize-bound | static/js/shipment/dashboard-columns.js:85 |  | 없앰: 두 번 거는 것을 표지 대신 기억(WeakSet)으로 막는다. frontend/ship_board/board/columns.ts (wireOnce) | tests/frontend/ship_board/board |
| dashboard-columns.js data-foms-ship-reset-bound | static/js/shipment/dashboard-columns.js:139 |  | 없앰: 두 번 거는 것을 표지 대신 기억(WeakSet)으로 막는다. frontend/ship_board/board/columns.ts (wireOnce) | tests/frontend/ship_board/board |
| dayoff-admin.js data-fdo-admin-toast | static/js/shipment/dayoff-admin.js:46 |  |  |  |
| dayoff-admin.js data-fdo-wait-cnt | static/js/shipment/dayoff-admin.js:121 |  |  |  |
| dayoff-admin.js data-fdo-layer | static/js/shipment/dayoff-admin.js:140, static/js/shipment/dayoff-admin.js:172 |  |  |  |
| dayoff-admin.js data-fdo-pop | static/js/shipment/dayoff-admin.js:156 |  |  |  |
| dayoff-admin.js data-fdo-settings-url | static/js/shipment/dayoff-admin.js:159 |  |  |  |
| image-export.js data-foms-export-bound | static/js/shipment/image-export.js:768 |  |  |  |
| orderer-logos.js data-ol-id | static/js/shipment/orderer-logos.js:63 |  |  |  |
| pc-ship-sheet.js data-pc-ship-close | static/js/shipment/pc-ship-sheet.js:48 |  |  |  |
| phone-ship-sheet.js data-loaded | static/js/shipment/phone-ship-sheet.js:124 |  |  |  |
| ship-item-load.js data-load-ref | static/js/shipment/ship-item-load.js:96, static/js/shipment/ship-item-load.js:269 |  |  |  |
| ship-item-load.js data-load-refs | static/js/shipment/ship-item-load.js:101, static/js/shipment/ship-item-load.js:270 |  |  |  |
| ship-item-load.js data-version | static/js/shipment/ship-item-load.js:106 |  |  |  |
| ship-item-load.js data-load-places | static/js/shipment/ship-item-load.js:107 |  |  |  |
| ship-item-load.js data-load-n | static/js/shipment/ship-item-load.js:108 |  |  |  |
| ship-item-load.js data-load-orig | static/js/shipment/ship-item-load.js:157 |  |  |  |
| ship-item-workers.js data-workers | static/js/shipment/ship-item-workers.js:94 |  |  |  |
| ship-item-workers.js data-items | static/js/shipment/ship-item-workers.js:105, static/js/shipment/ship-item-workers.js:247 |  |  |  |
| ship-item-workers.js data-item-ref | static/js/shipment/ship-item-workers.js:245 |  |  |  |
| ship-item-workers.js data-version | static/js/shipment/ship-item-workers.js:268 |  |  |  |
| shipment-as-note.js data-as-note-pick | static/js/shipment/shipment-as-note.js:76 |  |  |  |
| shipment-as-note.js data-as-note-text | static/js/shipment/shipment-as-note.js:106 |  |  |  |
| shipment-as-note.js data-text | static/js/shipment/shipment-as-note.js:85 |  |  |  |
| shipment-dashboard.js data-worker-bg-color | static/js/shipment/shipment-dashboard.js:205 |  |  |  |
| shipment-dashboard.js data-time-tone | static/js/shipment/shipment-dashboard.js:607, static/js/shipment/shipment-dashboard.js:616 |  |  |  |
| shipment-dashboard.js data-color | static/js/shipment/shipment-dashboard.js:467, static/js/shipment/shipment-dashboard.js:502, static/js/shipment/shipment-dashboard.js:528, static/js/shipment/shipment-dashboard.js:829, static/js/shipment/shipment-dashboard.js:854 |  |  |  |
| shipment-dashboard.js data-skip-blur-save | static/js/shipment/shipment-dashboard.js:728, static/js/shipment/shipment-dashboard.js:801 |  |  |  |
| tablet-ship-assign-sep.js data-ship-our-head | static/js/shipment/tablet-ship-assign-sep.js:93 |  |  |  |
| tablet-ship-assign-sep.js data-ship-sep-group | static/js/shipment/tablet-ship-assign-sep.js:99 |  |  |  |
| tablet-ship-assign.js data-workers | static/js/shipment/tablet-ship-assign.js:72 |  |  |  |
| tablet-ship-expand.js data-ship-collapse | static/js/shipment/tablet-ship-expand.js:31 |  |  |  |
| tablet-ship-sheet.js data-foms-sheet-url | static/js/shipment/tablet-ship-sheet.js:34 |  |  |  |
| tablet-ship-sheet.js data-ship-as-log-state | static/js/shipment/tablet-ship-sheet.js:84, static/js/shipment/tablet-ship-sheet.js:101, static/js/shipment/tablet-ship-sheet.js:105 |  |  |  |

## JS 내보내는 신호 (5)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| image-export.js foms:ship-pc-table-loaded | static/js/shipment/image-export.js:744 |  | frontend/ship_board/image-export/late-table.ts (TABLE_LOADED) | tests/frontend/ship_board/image-export |
| ship-item-load.js foms:ship-refs-changed | static/js/shipment/ship-item-load.js:136 |  | frontend/ship_board/item-workers/refs-event.ts (CHANGED) | tests/frontend/ship_board/item-load |
| ship-item-load.js foms:ship-load-saved | static/js/shipment/ship-item-load.js:137 |  | 없앰: 저장한 뒤 새 코드는 함수를 바로 부른다(신호를 주고받던 두 파일이 한 묶음이 됨) | tests/frontend/ship_board/item-load |
| ship-item-workers.js foms:ship-refs-changed | static/js/shipment/ship-item-workers.js:270 |  | frontend/ship_board/item-workers/refs-event.ts (CHANGED) | tests/frontend/ship_board/item-workers |
| tablet-ship-assign.js foms:ship-phone-edit-saved | static/js/shipment/tablet-ship-assign.js:205 |  | frontend/ship_board/tablet/name-panel.ts (CustomEvent) | tests/frontend/ship_board/tablet |

## 화면이 넘기는 주소 (5)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| shipment-entry.html data-urls | templates/partials/shared/js_chains/shipment-entry.html | {{ asset_url('js/runtime/save-image.js') }} {{ asset_url('js/shipment/image-export.js') }} {{ asset_url('js/shipment/dashboard-columns.js') }} {# 생산 첫 화면(home_body.html) · 작업 시트(sheet.html)와 같은 파일 · 같은 주소 — 캐시 한 벌을 나눠 쓰고, 여러 화면에서 실려도 모듈 싱글턴(__FOMS_DOMAIN_SHEETS_BOUND)이 두 번째 실행을 막는다. #} {{ asset_url('js/foms/tablet-domain-sheets.js') }} {# 협력사 희망 시공일 2주 판(설계서 2026-11-04-shipment-partner-request-board). #} {{ asset_url('js/shipment/partner-request-board.js') }} {# 상차지 고르기 [1][2](PC · 태블릿 · 폰 시트 공용, 설계서 2026-12-07 ship-load) — 문서 위임 싱글턴. #} {{ asset_url('js/shipment/ship-item-load.js') }} {# 같은 줄 [두 곳 싣기](값 12) · 태블릿 제품명 펼치기 — ship-item-load.js 의 window.FomsShipLoad 를 나눠 쓴다(그 파일 300줄 래칫으로 뗐다). #} {{ asset_url('js/shipment/ship-item-load-both.js') }} {{ asset_url('js/shipment/tablet-ship-expand.js') }} {# 태블릿 가로 위 줄 [협력사 희망 N] — 같은 판을 위에서 내려오는 서랍으로 여닫기(§14.8) — 문서 위임 싱글턴. #} {{ asset_url('js/shipment/tablet-prb-drop.js') }} {# 이름판 '별도 시공' 묶음(설계서 2026-12-03-separate-install-count §8.1) — 아래 이름판이 부른다(그 파일 300줄 래칫으로 뗐다). #} {{ asset_url('js/shipment/tablet-ship-assign-sep.js') }} {# 이름판 품목마다 고르기 · 태블릿 접힌 줄 펼치기 · 판 자리 잡기(설계서 2026-12-04-per-item-installer §8.2 · §8.3) — 아래 이름판이 부른다. #} {{ asset_url('js/shipment/ship-item-workers.js') }} {# 태블릿 가로 하루치 출고표 시공자 칸 이름판(설계서 tablet-production-ui §14.3) — 문서 위임 싱글턴. #} {{ asset_url('js/shipment/tablet-ship-assign.js') }} {# 태블릿 가로 왼쪽 '날짜별 남은 자수' 띠 여닫기(열림 기억) — 문서 위임 싱글턴. #} {{ asset_url('js/shipment/tablet-ship-capstrip.js') }} {# 태블릿 가로 위 줄 날짜 버튼 띠 넘기기 · 돋보기 · [더보기] 여닫기(§14.10 P14-8) — 문서 위임 싱글턴. #} {{ asset_url('js/shipment/tablet-ship-datebar.js') }} {# 태블릿 가로 줄 누름 세부정보 서랍 보조(시간 단추 · AS 탭 기록 불러 붙이기, §14.3 P14-4) — 문서 위임 싱글턴. #} {{ asset_url('js/shipment/tablet-ship-sheet.js') }} {# PC(마우스) 표 줄 누름 세부 창(설계서 2026-11-23-pc-shipment-card-table §4.2) — 문서 위임 싱글턴. 시간 단추는 위 파일이 맡는다. 세부 창 품목 [별도 시공] 켜기(ship-sep-items.js)는 걷어냈다(제품별 시공자 §8.4). #} {{ asset_url('js/shipment/pc-ship-sheet.js') }} {# 폰 출고 새 화면(③ 하루 출고표) 줄 누름 세부 창 · [도면 n장] · [다른 날](설계서 2026-12-03-mobile-shipment-my-schedule §5) — 문서 위임 싱글턴. 폰 조각에만 [data-ship-ph] 가 있어 그 밖 화면에서는 하는 일이 없다. #} {{ asset_url('js/shipment/phone-ship-sheet.js') }} {# 출고 패킹 서랍(카드 [data-foms-packing-trigger]) — 예전엔 온전한 페이지(dashboard.html scripts 블록)만 실어 다른 탭에서 셸 스왑으로 들어오면 단추가 죽었다(2026-11-18). 시공 탭 '출발 전 자재 확인' (construction/partials/dashboard_body.html)과 같은 파일 · 같은 주소 — 둘 다 실려도 __FOMS_PACKING_BOUND 가 두 번째 실행을 막는다. #} {{ asset_url('js/shipment/foms-packing.js') }} | 없앰: 옛 스크립트를 차례로 부르던 목록. 새 코드는 묶음 하나로 싣는다. templates/ship_board/page.html | tests/areas/ship_board/test_page_same.py |
| dashboard_main.html data-fdo-settings-url | templates/shipment/partials/dashboard_main.html | {{ url_for('erp_shipment.erp_shipment_settings', tab='workers') }} |  |  |
| dashboard_main.html data-foms-sheet-url | templates/shipment/partials/dashboard_main.html | {{ url_for('erp_shipment_page.erp_shipment_tablet_sheet', order_id=r.id) }} |  |  |
| tablet_sheet.html data-ship-as-log-url | templates/shipment/partials/tablet_sheet.html | {{ url_for('erp_as_page.erp_as_timeline', order_id=order.id) }}?readonly=1 |  |  |
| tablet_ship_grid.html data-foms-sheet-url | templates/shipment/partials/tablet_ship_grid.html | {{ url_for('erp_shipment_page.erp_shipment_tablet_sheet', order_id=r.id) }} |  |  |

## DB 칸 (123)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/shipment/change_ack.py, foms/api/shipment/recommendations.py, foms/api/shipment/settings.py, foms/api/shipment/ship_map.py, foms/services/crew/assignments.py, foms/services/installer_dayoff_schedule.py, foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_change_items.py, foms/services/schedule_recommendations.py, foms/services/shipment/as_recommendation.py, foms/services/shipment/as_recommendation_commit.py, foms/services/shipment/as_recommendation_sync.py, foms/services/shipment/separate_day_counts.py, foms/services/shipment_as_recommendation_cache.py, foms/services/shipment_change_alerts.py, foms/web/shipment/dashboard.py, foms/web/shipment/phone_view.py |  |  |  |
| orders.status | foms/api/shipment/change_ack.py, foms/api/shipment/recommendations.py, foms/api/shipment/settings.py, foms/services/crew/assignments.py, foms/services/schedule_recommendations.py, foms/services/shipment/as_recommendation.py, foms/services/shipment_as_recommendation_cache.py, foms/services/shipment_dashboard_helpers.py, foms/web/shipment/dashboard.py |  |  |  |
| order_events.id | foms/api/shipment/change_ack.py, foms/api/shipment/settings.py, foms/services/shipment/as_recommendation.py, foms/services/shipment_change_alerts.py |  |  |  |
| order_events.order_id | foms/api/shipment/change_ack.py, foms/api/shipment/settings.py, foms/services/shipment/as_recommendation.py, foms/services/shipment_change_alerts.py |  |  |  |
| order_events.event_type | foms/api/shipment/change_ack.py, foms/api/shipment/settings.py, foms/services/shipment/as_recommendation.py, foms/services/shipment_change_alerts.py |  |  |  |
| order_events.payload | foms/api/shipment/change_ack.py, foms/api/shipment/settings.py, foms/services/shipment/as_recommendation.py, foms/services/shipment_change_alerts.py |  |  |  |
| order_events.created_by_user_id | foms/api/shipment/change_ack.py, foms/api/shipment/settings.py, foms/services/shipment/as_recommendation.py, foms/services/shipment_change_alerts.py |  |  |  |
| order_mutation_receipts.id | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.read_receipt_id | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.actor_user_id | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.policy_id | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.idempotency_key | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.scope_hash | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.request_hash | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.response_status | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.response_body | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.resulting_versions | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.read_expires_at | foms/api/shipment/change_ack.py |  |  |  |
| order_mutation_receipts.expires_at | foms/api/shipment/change_ack.py |  |  |  |
| installation_workers.id | foms/api/shipment/recommendations.py, foms/services/crew/assignments.py, foms/services/crew/workers.py, foms/services/shipment/as_recommendation.py |  |  |  |
| installation_workers.display_name | foms/api/shipment/recommendations.py, foms/services/crew/assignments.py, foms/services/crew/workers.py, foms/services/shipment/as_recommendation.py |  |  |  |
| orders.customer_name | foms/api/shipment/recommendations.py, foms/services/schedule_recommendations.py, foms/services/shipment_as_recommendation_cache.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.address | foms/api/shipment/recommendations.py, foms/services/schedule_recommendations.py, foms/services/shipment_as_recommendation_cache.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.options | foms/api/shipment/recommendations.py, foms/services/schedule_recommendations.py, foms/services/shipment_as_recommendation_cache.py, foms/web/shipment/dashboard.py, foms/web/shipment/phone_view.py |  |  |  |
| orders.deleted_at | foms/api/shipment/recommendations.py, foms/services/shipment/as_recommendation.py, foms/services/shipment_as_recommendation_cache.py |  |  |  |
| orders.scheduled_date | foms/api/shipment/recommendations.py, foms/services/schedule_recommendations.py, foms/services/shipment_dashboard_helpers.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.is_regional | foms/api/shipment/recommendations.py, foms/services/schedule_recommendations.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.shipping_scheduled_date | foms/api/shipment/recommendations.py, foms/services/schedule_recommendations.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.lat | foms/api/shipment/recommendations.py, foms/services/schedule_recommendations.py, foms/services/shipment_as_recommendation_cache.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.lng | foms/api/shipment/recommendations.py, foms/services/schedule_recommendations.py, foms/services/shipment_as_recommendation_cache.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.geocode_status | foms/api/shipment/recommendations.py, foms/api/shipment/ship_map.py, foms/services/schedule_recommendations.py, foms/services/shipment_as_recommendation_cache.py |  |  |  |
| orders.is_erp_order | foms/api/shipment/recommendations.py, foms/services/installer_dayoff_schedule.py, foms/services/schedule_recommendations.py, foms/services/shipment_as_recommendation_cache.py, foms/services/shipment_dashboard_helpers.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.structured_data | foms/api/shipment/recommendations.py, foms/api/shipment/settings.py, foms/api/shipment/ship_map.py, foms/services/crew/assignments.py, foms/services/installer_dayoff_schedule.py, foms/services/notifications/shipment_change_items.py, foms/services/schedule_recommendations.py, foms/services/shipment/as_recommendation.py, foms/services/shipment/as_recommendation_commit.py, foms/services/shipment/as_recommendation_sync.py, foms/services/shipment/separate_day_counts.py, foms/services/shipment_as_recommendation_cache.py, foms/services/shipment_dashboard_helpers.py, foms/web/shipment/dashboard.py, foms/web/shipment/phone_view.py |  |  |  |
| orders.erp_stage_code | foms/api/shipment/recommendations.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.structured_updated_at | foms/api/shipment/settings.py, foms/services/shipment_as_recommendation_cache.py |  |  |  |
| system_settings.setting_key | foms/api/shipment/settings.py, foms/services/erp_shipment_settings.py, foms/services/installer_dayoff.py, foms/services/shipment/orderer_logos.py, foms/services/shipment_reference.py |  |  |  |
| system_settings.version | foms/api/shipment/settings.py, foms/services/installer_dayoff.py, foms/services/shipment/orderer_logos.py, foms/services/shipment_reference.py |  |  |  |
| orders.geocoded_at | foms/api/shipment/ship_map.py |  | 뺌: 이 구역의 몫이 아님(지도 구역이 쓰는 ship_map.py 에 있는 칸) | 옛 자리 그대로 |
| order_schedule_dates.id | foms/api/shipment/ship_map.py, foms/services/installer_dayoff_schedule.py, foms/services/schedule_recommendations.py, foms/services/shipment/separate_day_counts.py, foms/web/shipment/dashboard.py, foms/web/shipment/phone_view.py |  |  |  |
| order_schedule_dates.order_id | foms/api/shipment/ship_map.py, foms/services/installer_dayoff_schedule.py, foms/services/schedule_recommendations.py, foms/services/shipment/separate_day_counts.py, foms/web/shipment/dashboard.py, foms/web/shipment/phone_view.py |  |  |  |
| order_schedule_dates.kind | foms/api/shipment/ship_map.py, foms/services/installer_dayoff_schedule.py, foms/services/schedule_recommendations.py, foms/services/shipment/separate_day_counts.py, foms/web/shipment/dashboard.py, foms/web/shipment/phone_view.py |  |  |  |
| order_schedule_dates.date | foms/api/shipment/ship_map.py, foms/services/installer_dayoff_schedule.py, foms/services/schedule_recommendations.py, foms/services/shipment/separate_day_counts.py, foms/web/shipment/dashboard.py, foms/web/shipment/phone_view.py |  |  |  |
| installation_workers.is_active | foms/services/crew/assignments.py, foms/services/crew/workers.py |  |  |  |
| order_installation_assignments.id | foms/services/crew/assignments.py, foms/services/crew/workers.py |  |  |  |
| order_installation_assignments.order_id | foms/services/crew/assignments.py |  |  |  |
| order_installation_assignments.worker_id | foms/services/crew/assignments.py, foms/services/crew/workers.py |  |  |  |
| order_installation_assignments.status | foms/services/crew/assignments.py, foms/services/crew/workers.py |  |  |  |
| order_installation_assignments.assigned_at | foms/services/crew/assignments.py |  |  |  |
| order_installation_assignments.assigned_by_user_id | foms/services/crew/assignments.py |  |  |  |
| order_installation_assignments.released_at | foms/services/crew/assignments.py |  |  |  |
| order_installation_assignments.released_by_user_id | foms/services/crew/assignments.py |  |  |  |
| order_installation_assignments.release_reason | foms/services/crew/assignments.py |  |  |  |
| installation_workers.external_worker_id | foms/services/crew/workers.py |  |  |  |
| installation_workers.phone | foms/services/crew/workers.py |  |  |  |
| installation_workers.user_id | foms/services/crew/workers.py |  |  |  |
| installation_workers.created_at | foms/services/crew/workers.py, foms/services/shipment/as_recommendation.py |  |  |  |
| installation_workers.updated_at | foms/services/crew/workers.py |  |  |  |
| installation_workers.deactivated_at | foms/services/crew/workers.py |  |  |  |
| users.id | foms/services/crew/workers.py, foms/services/installer_dayoff.py, foms/services/notifications/shipment_change.py |  |  |  |
| users.is_active | foms/services/crew/workers.py |  |  |  |
| users.created_at | foms/services/crew/workers.py, foms/services/installer_dayoff.py, foms/services/notifications/shipment_change.py |  |  |  |
| system_settings.setting_value | foms/services/erp_shipment_settings.py, foms/services/installer_dayoff.py, foms/services/shipment/orderer_logos.py, foms/services/shipment_reference.py |  |  |  |
| system_settings.description | foms/services/erp_shipment_settings.py, foms/services/shipment/orderer_logos.py, foms/services/shipment_reference.py |  |  |  |
| installer_dayoff_requests.id | foms/services/installer_dayoff.py |  |  |  |
| installer_dayoff_requests.user_id | foms/services/installer_dayoff.py |  |  |  |
| installer_dayoff_requests.worker_name | foms/services/installer_dayoff.py |  |  |  |
| installer_dayoff_requests.dates | foms/services/installer_dayoff.py |  |  |  |
| installer_dayoff_requests.memo | foms/services/installer_dayoff.py |  |  |  |
| installer_dayoff_requests.status | foms/services/installer_dayoff.py |  |  |  |
| installer_dayoff_requests.reject_reason | foms/services/installer_dayoff.py |  |  |  |
| installer_dayoff_requests.decided_by_user_id | foms/services/installer_dayoff.py |  |  |  |
| installer_dayoff_requests.decided_at | foms/services/installer_dayoff.py |  |  |  |
| installer_dayoff_requests.created_at | foms/services/installer_dayoff.py |  |  |  |
| security_logs.id | foms/services/installer_dayoff.py, foms/services/shipment/as_recommendation_commit.py, foms/services/shipment/as_recommendation_sync.py |  |  |  |
| security_logs.user_id | foms/services/installer_dayoff.py, foms/services/shipment/as_recommendation_commit.py, foms/services/shipment/as_recommendation_sync.py, foms/services/shipment_reference.py |  |  |  |
| security_logs.message | foms/services/installer_dayoff.py, foms/services/shipment/as_recommendation_commit.py, foms/services/shipment/as_recommendation_sync.py, foms/services/shipment_reference.py |  |  |  |
| users.name | foms/services/installer_dayoff.py |  |  |  |
| notifications.id | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| notifications.order_id | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| notifications.notification_type | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| notifications.target_type | foms/services/notifications/shipment_change.py |  |  |  |
| notifications.target_team | foms/services/notifications/shipment_change.py |  |  |  |
| notifications.target_manager_name | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| notifications.title | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| notifications.message | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| notifications.facts | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| notifications.created_by_user_id | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| notifications.created_by_name | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| notifications.created_at | foms/services/notifications/shipment_change.py, foms/services/notifications/shipment_load_change.py |  |  |  |
| orders.created_at | foms/services/notifications/shipment_change.py, foms/services/shipment/as_recommendation.py, foms/services/shipment_as_recommendation_cache.py, foms/services/shipment_change_alerts.py |  |  |  |
| notification_events.id | foms/services/notifications/shipment_load_change.py |  |  |  |
| notification_events.notification_id | foms/services/notifications/shipment_load_change.py |  |  |  |
| notification_events.actor_user_id | foms/services/notifications/shipment_load_change.py |  |  |  |
| notification_events.created_at | foms/services/notifications/shipment_load_change.py |  |  |  |
| notification_user_states.id | foms/services/notifications/shipment_load_change.py |  |  |  |
| notification_user_states.notification_id | foms/services/notifications/shipment_load_change.py |  |  |  |
| notification_user_states.user_id | foms/services/notifications/shipment_load_change.py |  |  |  |
| notification_user_states.created_at | foms/services/notifications/shipment_load_change.py |  |  |  |
| orders.measurement_time | foms/services/schedule_recommendations.py |  |  |  |
| orders.manager_name | foms/services/schedule_recommendations.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.is_self_measurement | foms/services/schedule_recommendations.py, foms/web/shipment/dashboard.py |  |  |  |
| orders.mutation_version | foms/services/shipment/as_recommendation.py, foms/services/shipment/as_recommendation_commit.py, foms/web/shipment/dashboard.py |  |  |  |
| order_events.created_at | foms/services/shipment/as_recommendation.py, foms/services/shipment_change_alerts.py |  |  |  |
| security_logs.detail | foms/services/shipment/as_recommendation_commit.py, foms/services/shipment/as_recommendation_sync.py |  |  |  |
| orders.notes | foms/services/shipment_as_recommendation_cache.py |  |  |  |
| system_setting_receipts.read_receipt_id | foms/services/shipment_reference.py |  |  |  |
| system_setting_receipts.actor_user_id | foms/services/shipment_reference.py |  |  |  |
| system_setting_receipts.setting_key | foms/services/shipment_reference.py |  |  |  |
| system_setting_receipts.policy_id | foms/services/shipment_reference.py |  |  |  |
| system_setting_receipts.idempotency_key | foms/services/shipment_reference.py |  |  |  |
| system_setting_receipts.request_hash | foms/services/shipment_reference.py |  |  |  |
| system_setting_receipts.response_status | foms/services/shipment_reference.py |  |  |  |
| system_setting_receipts.response_body | foms/services/shipment_reference.py |  |  |  |
| system_setting_receipts.resulting_version | foms/services/shipment_reference.py |  |  |  |
| system_setting_receipts.expires_at | foms/services/shipment_reference.py |  |  |  |
| orders.received_date | foms/web/shipment/dashboard.py |  |  |  |
| orders.phone | foms/web/shipment/dashboard.py |  |  |  |
| orders.product | foms/web/shipment/dashboard.py |  |  |  |
| orders.measurement_date | foms/web/shipment/dashboard.py |  |  |  |
| orders.as_received_date | foms/web/shipment/dashboard.py |  |  |  |
| orders.as_completed_date | foms/web/shipment/dashboard.py |  |  |  |
| orders.partner_org_id | foms/web/shipment/dashboard.py |  |  |  |
| orders.measurement_completed | foms/web/shipment/dashboard.py |  |  |  |
