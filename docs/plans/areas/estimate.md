# 기능 목록: 견적 계산기

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (31)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /wdcalculator | foms/api/wdcalculator/blueprint.py:482 |  | foms/areas/estimate/routes/page.py (wdcalculator) | 답 estimate_read, 답 estimate_catalog_write |
| GET /wdcalculator/product-settings | foms/api/wdcalculator/blueprint.py:499 |  | foms/areas/estimate_catalog/routes/page.py (wdcalculator_product_settings) | 답 estimate_catalog_read, 답 estimate_catalog_write |
| GET /api/wdcalculator/products | foms/api/wdcalculator/blueprint.py:571 |  | foms/areas/estimate_catalog/routes/products.py (api_wdcalculator_get_products) | 답 estimate_catalog_read, 답 estimate_catalog_write |
| POST /api/wdcalculator/products | foms/api/wdcalculator/blueprint.py:578 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/products.py (api_wdcalculator_save_product) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| DELETE /api/wdcalculator/products/<int:product_id> | foms/api/wdcalculator/blueprint.py:603 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/products.py (api_wdcalculator_delete_product) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| GET /api/wdcalculator/additional-options/categories | foms/api/wdcalculator/blueprint.py:617 |  | foms/areas/estimate_catalog/routes/options.py (api_wdcalculator_get_categories) | 답 estimate_catalog_read, 답 estimate_catalog_write |
| POST /api/wdcalculator/additional-options/categories | foms/api/wdcalculator/blueprint.py:624 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/options.py (api_wdcalculator_save_category) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| DELETE /api/wdcalculator/additional-options/categories/<int:category_id> | foms/api/wdcalculator/blueprint.py:695 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/options.py (api_wdcalculator_delete_category) | 답 estimate_catalog_write |
| POST /api/wdcalculator/additional-options/categories/<int:category_id>/options | foms/api/wdcalculator/blueprint.py:709 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/options.py (api_wdcalculator_save_option) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| DELETE /api/wdcalculator/additional-options/categories/<int:category_id>/options/<int:option_id> | foms/api/wdcalculator/blueprint.py:749 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/options.py (api_wdcalculator_delete_option) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| GET /api/wdcalculator/notes/categories | foms/api/wdcalculator/blueprint.py:767 |  | foms/areas/estimate_catalog/routes/notes.py (api_wdcalculator_get_notes_categories) | 답 estimate_catalog_read, 답 estimate_catalog_write |
| POST /api/wdcalculator/notes/categories | foms/api/wdcalculator/blueprint.py:774 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/notes.py (api_wdcalculator_save_notes_category) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| DELETE /api/wdcalculator/notes/categories/<int:category_id> | foms/api/wdcalculator/blueprint.py:810 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/notes.py (api_wdcalculator_delete_notes_category) | 답 estimate_catalog_write |
| POST /api/wdcalculator/notes/categories/<int:category_id>/options | foms/api/wdcalculator/blueprint.py:824 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/notes.py (api_wdcalculator_save_notes_option) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| DELETE /api/wdcalculator/notes/categories/<int:category_id>/options/<int:option_id> | foms/api/wdcalculator/blueprint.py:857 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/notes.py (api_wdcalculator_delete_notes_option) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| GET /api/wdcalculator/spec-field-presets | foms/api/wdcalculator/blueprint.py:894 |  | foms/areas/estimate_catalog/routes/presets.py (api_wdcalculator_get_spec_field_presets) | 답 estimate_catalog_read, 답 estimate_catalog_write |
| POST /api/wdcalculator/spec-field-presets | foms/api/wdcalculator/blueprint.py:901 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/presets.py (api_wdcalculator_save_spec_field_preset) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| DELETE /api/wdcalculator/spec-field-presets/<field>/<int:preset_id> | foms/api/wdcalculator/blueprint.py:954 | 저장 · 표 security_logs | foms/areas/estimate_catalog/routes/presets.py (api_wdcalculator_delete_spec_field_preset) | 답 estimate_catalog_write, 누르기 estimate_catalog_pc |
| POST /api/wdcalculator/save-estimate | foms/api/wdcalculator/blueprint.py:973 | 저장 · 표 order_events, order_freelancer_links, orders, security_logs, system_settings | foms/areas/estimate/routes/saved.py (api_wdcalculator_save_estimate) | 답 estimate_write, 누르기 estimate_embedded |
| GET /api/wdcalculator/search-estimates | foms/api/wdcalculator/blueprint.py:1108 | 표 order_freelancer_links, system_settings | foms/areas/estimate/routes/saved.py (api_wdcalculator_search_estimates) | 답 estimate_read, 답 estimate_write |
| DELETE/GET /api/wdcalculator/estimate/<int:estimate_id> | foms/api/wdcalculator/blueprint.py:1132 | 저장 · 표 order_events, order_freelancer_links, orders, security_logs, system_settings | foms/areas/estimate/routes/saved.py (api_wdcalculator_estimate) | 답 estimate_read, 답 estimate_write |
| POST /api/wdcalculator/match-order | foms/api/wdcalculator/blueprint.py:1163 | 저장 · 표 order_events, order_freelancer_links, orders, security_logs, system_settings | foms/areas/estimate/routes/order_link.py (api_wdcalculator_match_order) | 답 estimate_write, 누르기 estimate_link |
| POST /api/wdcalculator/unmatch-order | foms/api/wdcalculator/blueprint.py:1239 | 저장 · 표 order_events, order_freelancer_links, orders, security_logs, system_settings | foms/areas/estimate/routes/order_link.py (api_wdcalculator_unmatch_order) | 답 estimate_write |
| GET /api/wdcalculator/order-estimates/<int:order_id> | foms/api/wdcalculator/blueprint.py:1306 | 표 orders | foms/areas/estimate/routes/order_link.py (api_wdcalculator_get_order_estimates) | 답 estimate_read, 답 estimate_write |
| GET /api/wdcalculator/search-orders | foms/api/wdcalculator/blueprint.py:1337 | 표 order_freelancer_links, orders, system_settings | foms/areas/estimate/routes/order_link.py (api_wdcalculator_search_orders) | 답 estimate_read, 누르기 estimate_link |
| GET /api/orders/<int:order_id>/estimate-preview | foms/api/erp_estimates.py:203 | 저장 · 표 orders | foms/areas/order_estimate/routes/preview.py (get_estimate_preview) | 답 order_estimate_read |
| POST /api/orders/<int:order_id>/estimates | foms/api/erp_estimates.py:228 | 저장 · 표 order_assignments, order_estimates, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| GET /api/orders/<int:order_id>/estimates | foms/api/erp_estimates.py:280 | 표 order_estimates, orders | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| GET /api/estimates/<int:estimate_id> | foms/api/erp_estimates.py:308 | 표 order_estimates, orders | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| PUT /api/estimates/<int:estimate_id> | foms/api/erp_estimates.py:333 | 저장 · 표 order_assignments, order_estimates, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| DELETE /api/estimates/<int:estimate_id> | foms/api/erp_estimates.py:388 | 저장 · 표 order_assignments, order_estimates, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |

## 뒤에서 도는 일 (5)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/estimate_service.py, foms/services/orders/estimate_defaults.py | 뺌: 이 구역의 몫이 아님(워커가 부르는 다른 구역의 일) | 옛 자리 그대로 |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/estimate_service.py, foms/services/orders/estimate_defaults.py | 뺌: 이 구역의 몫이 아님(워커가 부르는 다른 구역의 일) | 옛 자리 그대로 |
| tasks.run_brain_change_request_task | foms/services/jobs/tasks.py:696 | 닿는 파일 foms/services/wdcalculator/catalog.py, foms/services/wdcalculator/pricing.py | 뺌: 이 구역의 몫이 아님(워커가 부르는 다른 구역의 일) | 옛 자리 그대로 |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/services/wdcalculator/catalog.py, foms/services/wdcalculator/pricing.py | 뺌: 이 구역의 몫이 아님(워커가 부르는 다른 구역의 일) | 옛 자리 그대로 |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/services/wdcalculator/catalog.py, foms/services/wdcalculator/pricing.py | 뺌: 이 구역의 몫이 아님(워커가 부르는 다른 구역의 일) | 옛 자리 그대로 |

## 빌려 쓰는 곳 (77)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/admin/cs_agent.py → catalog.read_catalog | foms/api/admin/cs_agent.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → estimate_service._parse_money_amount | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_CUSTOMER | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PHONE | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_order_draft.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PRODUCT | foms/api/erp_order_draft.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_CUSTOMER | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PHONE | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PRODUCT | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/core/money.py → estimate_service._balance_after_payments | foms/core/money.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/core/money.py → estimate_service._overpaid_after_payments | foms/core/money.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → erp_estimates.erp_estimates_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/platform/blueprints.py → wdcalculator.wdcalculator_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/catalog_plan.py → pricing.product_brand | foms/services/brain/catalog_plan.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/external.py → catalog.Catalog | foms/services/brain/external.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/external.py → catalog.read_catalog | foms/services/brain/external.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/brain/external.py → pricing.find_product | foms/services/brain/external.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/channel_measure_message.py → estimate_service._extract_free_input_text | foms/services/channel_measure_message.py | 채널톡 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/construction_dashboard_display.py → estimate_service.build_measurement_manager_phone_map | foms/services/construction_dashboard_display.py | 시공 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_brain.py → catalog.Catalog | foms/services/cs_agent/quote_brain.py | 회사 지식 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_calc.py → catalog.Catalog | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_calc.py → pricing.BRAND_HAUD | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_calc.py → pricing.PRICING_TYPES | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_calc.py → pricing.find_product | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_calc.py → pricing.option_rows | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_check.py → catalog.Catalog | foms/services/cs_agent/quote_check.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_check.py → catalog.read_catalog | foms/services/cs_agent/quote_check.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_rules.py → pricing.compute_estimate | foms/services/cs_agent/quote_rules.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_rules.py → pricing.js_number | foms/services/cs_agent/quote_rules.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_rules.py → pricing.won | foms/services/cs_agent/quote_rules.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_step.py → catalog.Catalog | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/cs_agent/quote_step.py → catalog.read_catalog | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_display.py → estimate_service._extract_discount_amount | foms/services/erp_display.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_display.py → estimate_service._extract_free_input_amount | foms/services/erp_display.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → estimate_service._balance_after_payments | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → estimate_service._extract_deposit_amount | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → estimate_service._extract_discount_amount | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → estimate_service._extract_free_input_amount | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → estimate_service._overpaid_after_payments | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → estimate_service.build_measurement_manager_phone_map | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → estimate_service.resolve_manager_phone_from_map | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/erp_mobile_order_display.py → estimate_service.resolve_manager_phone_from_measurement_settings | foms/services/erp_mobile_order_display.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_sync.py → estimate_service._extract_discount_amount | foms/services/order_payment_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_sync.py → estimate_service._extract_free_input_amount | foms/services/order_payment_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_payment_sync.py → estimate_service._extract_free_input_text | foms/services/order_payment_sync.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_share.py → estimate_service.extract_estimate_data_from_order | foms/services/order_share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_share.py → estimate_defaults.resolve_estimate_company_info | foms/services/order_share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/order_share.py → estimate_defaults.resolve_estimate_payment_info | foms/services/order_share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_wdc_link_cleanup.py → audit_estimate_order_links._pos_int | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_wdc_link_cleanup.py → audit_estimate_order_links.audit_estimate_order_links | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_wdc_link_cleanup.py → estimate_order_link_runtime.TOPOLOGY_SAME | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_wdc_link_cleanup.py → estimate_order_link_runtime.TOPOLOGY_SEPARATE | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/audit_wdc_link_cleanup.py → estimate_order_link_runtime.resolve_rollout | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/balance_due.py → estimate_service._extract_discount_amount | foms/services/orders/balance_due.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/balance_due.py → estimate_service._extract_free_input_amount | foms/services/orders/balance_due.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → estimate_service.build_measurement_manager_phone_map | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/structured_form_projection.py → estimate_service._extract_discount_amount | foms/services/orders/structured_form_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/structured_form_projection.py → estimate_service._extract_free_input_amount | foms/services/orders/structured_form_projection.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/production_dashboard_display.py → estimate_service.build_measurement_manager_phone_map | foms/services/production_dashboard_display.py | 생산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/calc.py → estimate_service._extract_discount_amount | foms/services/sales_commission/calc.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/calc.py → estimate_service._extract_free_input_amount | foms/services/sales_commission/calc.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → estimate_service._extract_discount_amount | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → estimate_service._extract_free_input_amount | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → estimate_service._extract_free_input_text | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/sales_commission/statement_detail.py → estimate_service._format_spec_rows | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → estimate_service._balance_after_payments | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_aggregation.py → estimate_service._overpaid_after_payments | foms/services/settlement_aggregation.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → estimate_service._balance_after_payments | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_rows.py → estimate_service._overpaid_after_payments | foms/services/settlement_rows.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → estimate_service._balance_after_payments | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/cs/completion_dashboard.py → estimate_service._overpaid_after_payments | foms/web/cs/completion_dashboard.py | 완료 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → estimate_service._balance_after_payments | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/history.py → estimate_service._overpaid_after_payments | foms/web/orders/history.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_CUSTOMER | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PHONE | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PRODUCT | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/partner/__init__.py → blueprint.load_products | foms/web/partner/__init__.py | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/shipment/phone_sheet.py → estimate_service.build_measurement_manager_phone_map | foms/web/shipment/phone_sheet.py | 출고 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (20)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/share.py → templates/orders/share_estimate_view.html | foms/api/share.py | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/foms/wizard.js → static/js/orders/estimate-preview.js | static/js/foms/wizard.js | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/js/foms/wizard.js → static/js/wdcalculator/spec-width-eval.js | static/js/foms/wizard.js | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_option_fill.html → static/css/wdcalculator/category-picker.css | templates/cs/partner_option_fill.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_option_fill.html → static/css/wdcalculator/multi-add-picker.css | templates/cs/partner_option_fill.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_statement_edit.html → static/css/wdcalculator/category-picker.css | templates/cs/partner_statement_edit.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/cs/partner_statement_edit.html → static/css/wdcalculator/multi-add-picker.css | templates/cs/partner_statement_edit.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/drawing/partials/workbench_detail_body.html → static/css/wdcalculator/multi-add-picker.css | templates/drawing/partials/workbench_detail_body.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/edit_order_body.html → templates/orders/partials/estimate_pane.html | templates/orders/partials/edit_order_body.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/wdcalculator/category-picker.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/wdcalculator/multi-add-picker.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/estimate-preview.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/estimate-table-columns.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_tab.html → templates/orders/partials/estimate_pane.html | templates/orders/partials/erp_order_tab.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/share_bundle_view.html → templates/orders/partials/share_estimate_body.html | templates/orders/share_bundle_view.html | 파일 · 공유 링크 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/wizard/wizard_shell.html → static/js/wdcalculator/spec-width-eval.js | templates/orders/wizard/wizard_shell.html | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/new_order.html → static/css/wdcalculator/category-picker.css | templates/partner/new_order.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/new_order.html → static/css/wdcalculator/multi-add-picker.css | templates/partner/new_order.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/order_detail.html → static/css/wdcalculator/category-picker.css | templates/partner/order_detail.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/partner/order_detail.html → static/css/wdcalculator/multi-add-picker.css | templates/partner/order_detail.html | 협력사 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 화면 요소 (218)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js <tr> data-est-manual-id | static/js/orders/estimate-preview.js:807 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js <button> data-est-delete-manual-id 수동 행 삭제 | static/js/orders/estimate-preview.js:816 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js <button> data-est-add-after-index 수동 행 추가 | static/js/orders/estimate-preview.js:840 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js <input> class= | static/js/orders/estimate-preview.js:972 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js <a> class= | static/js/orders/estimate-preview.js:1471 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js <input> id | static/js/orders/estimate-preview.js:1514 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| category-picker.js <select> class= (.base-product-select / .category-option | static/js/wdcalculator/category-picker.js:7 |  | 없앰: 기능이 아니라 옛 코드의 주석이다 | tests/frontend/estimate/picker/category.test.ts |
| category-picker.js <select> class= 는 OS 피커라 카테고리 접기가 불가 → 커스텀 컴포넌트 필요. */ ( | static/js/wdcalculator/category-picker.js:13 |  | 없앰: 기능이 아니라 옛 코드의 주석이다 | tests/frontend/estimate/picker/category.test.ts |
| category-picker.js <input> class= | static/js/wdcalculator/category-picker.js:105 |  | 없앰: 기능이 아니다. 도구가 input 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate/picker/category.test.ts |
| category-picker.js <button> class=wd-cat-opt | static/js/wdcalculator/category-picker.js:118 |  | frontend/estimate/picker/category-panel.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| category-picker.js <div> class=wd-cat-panel | static/js/wdcalculator/category-picker.js:132 |  | frontend/estimate/picker/shell.ts (createShell), frontend/estimate/picker/category-panel.ts (openPanel) | tests/frontend/estimate/picker/category.test.ts |
| category-picker.js <button> aria-label=닫기 \u2715 | static/js/wdcalculator/category-picker.js:141 |  | frontend/estimate/picker/shell.ts (createShell) | tests/frontend/estimate/picker/category.test.ts |
| category-picker.js <button> class=wd-cat-group__head | static/js/wdcalculator/category-picker.js:261 |  | frontend/estimate/picker/shell.ts (createGroup) | tests/frontend/estimate/picker/category.test.ts |
| category-picker.js <button> data-wd-cat-title | static/js/wdcalculator/category-picker.js:380 |  | frontend/estimate/picker/category.ts | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <button> id=savedEstimatesCollapseBtn 접기 | static/js/wdcalculator/estimate-lifecycle.js:294 | type=button | 없앰: 늘 숨어 있어 한 번도 보이지 않았다 | 장면 estimate.py find_and_fix |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdSafe} | static/js/wdcalculator/estimate-lifecycle.js:510, static/js/wdcalculator/estimate-lifecycle.js:513 |  | frontend/estimate/list/card.ts, frontend/estimate/saved/order-match.ts 등 3곳 | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdStr} 이름 수정 | static/js/wdcalculator/estimate-lifecycle.js:957 |  | frontend/estimate/list/card.ts, frontend/estimate/saved/order-match.ts 등 3곳 | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdStr} 수정 | static/js/wdcalculator/estimate-lifecycle.js:960 |  | frontend/estimate/list/card.ts, frontend/estimate/saved/order-match.ts 등 3곳 | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdStr} 복사 | static/js/wdcalculator/estimate-lifecycle.js:963 |  | frontend/estimate/list/card.ts, frontend/estimate/saved/order-match.ts 등 3곳 | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdStr} 삭제 | static/js/wdcalculator/estimate-lifecycle.js:966 |  | frontend/estimate/list/card.ts, frontend/estimate/saved/order-match.ts 등 3곳 | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <button> data-bs-dismiss=modal | static/js/wdcalculator/estimate-lifecycle.js:3419 | type=button | frontend/estimate/saved/order-match.ts | 화면 estimate_screens, 화면 estimate_catalog_screens |
| estimate-lifecycle.js <button> data-estimate-id= + escapeHtml(estimateId) + ' + '\n | static/js/wdcalculator/estimate-lifecycle.js:3424 | type=button | frontend/estimate/list/card.ts, frontend/estimate/saved/order-match.ts 등 3곳 | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <button> class= | static/js/wdcalculator/estimate-lifecycle.js:30 |  | frontend/estimate/saved/sidebar-row.ts (iconButton) | tests/frontend/estimate/saved/saved.test.ts |
| estimate-lifecycle.js <div> data-estimate-id | static/js/wdcalculator/estimate-lifecycle.js:88 |  | frontend/estimate/list/card.ts, frontend/estimate/saved/order-match.ts 등 3곳 | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <div> data-id | static/js/wdcalculator/estimate-lifecycle.js:135 |  | frontend/estimate/saved/sidebar-row.ts | 장면 estimate_touch.py phone_find |
| estimate-lifecycle.js <button> id=resetEstimateBtn | static/js/wdcalculator/estimate-lifecycle.js:1679 |  | frontend/estimate/saved/open.ts | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <textarea> class=form-control wd-name-modal__input estimate-display-name-input | static/js/wdcalculator/estimate-lifecycle.js:2437 |  | frontend/estimate/list/rename.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| estimate-lifecycle.js <button> class=btn btn-outline-secondary estimate-display-name-cancel-btn 취소 | static/js/wdcalculator/estimate-lifecycle.js:2441 |  | frontend/estimate/list/rename.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| estimate-lifecycle.js <button> class=btn btn-primary estimate-display-name-save-btn 저장 | static/js/wdcalculator/estimate-lifecycle.js:2443 |  | frontend/estimate/list/rename.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| estimate-lifecycle.js <a> id=backToOrderBtn | static/js/wdcalculator/estimate-lifecycle.js:3265 |  | frontend/estimate/saved/from-url.ts | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js <input> class= | static/js/wdcalculator/estimate-lifecycle.js:3326 |  | 없앰: 기능이 아니다. 도구가 input 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate/list/list.test.ts |
| mobile-enhance.js <button> data-wd-back ‹ | static/js/wdcalculator/mobile-enhance.js:28 | type=button | frontend/estimate/phone/saved-sheet.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <button> data-wd-saved 🗂 | static/js/wdcalculator/mobile-enhance.js:31 | type=button | frontend/estimate/phone/saved-sheet.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <a> data-wd-settings ⚙ | static/js/wdcalculator/mobile-enhance.js:32 |  | frontend/estimate/phone/saved-sheet.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <button> data-wd-close ✕ | static/js/wdcalculator/mobile-enhance.js:60 | type=button | frontend/estimate/phone/saved-sheet.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <button> data-wd-eclose ✕ | static/js/wdcalculator/mobile-enhance.js:143 | type=button | frontend/estimate/phone/builder.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <summary> class= ⚙ 할인 · 배송 설정 | static/js/wdcalculator/mobile-enhance.js:200 |  | frontend/estimate/phone/builder.ts (settings) | 장면 estimate_touch.py phone_estimate |
| mobile-enhance.js <button> data-wd-save 💾 | static/js/wdcalculator/mobile-enhance.js:259 | type=button | frontend/estimate/phone/builder.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <button> data-wd-new ＋ 새 견적 만들기 | static/js/wdcalculator/mobile-enhance.js:260 | type=button | frontend/estimate/phone/builder.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <button> data-wd-edone 완료 | static/js/wdcalculator/mobile-enhance.js:264 | type=button | frontend/estimate/phone/builder.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <button> data-seg=select 불러오기 | static/js/wdcalculator/mobile-enhance.js:717 | type=button | frontend/estimate/phone/mode-switch.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <button> data-seg=input 직접 | static/js/wdcalculator/mobile-enhance.js:718 | type=button | frontend/estimate/phone/mode-switch.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <select> class= 는 데이터 소스로 유지(호스트 change 위임·계약 보존). 모바일에서 | static/js/wdcalculator/mobile-enhance.js:791 |  | 없앰: 기능이 아니라 옛 코드의 주석이다 | tests/frontend/estimate/phone/phone.test.ts |
| mobile-enhance.js <button> data-wd-selclose ✕ | static/js/wdcalculator/mobile-enhance.js:815 | type=button | frontend/estimate/phone/select-sheet.ts | tests/frontend/estimate/phone/phone.test.ts |
| mobile-enhance.js <div> data-esec | static/js/wdcalculator/mobile-enhance.js:164 |  | frontend/estimate/phone/builder.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <div> aria-label=방식 방식 | static/js/wdcalculator/mobile-enhance.js:558 |  | frontend/estimate/form/base-row-view.ts, frontend/estimate/phone/base-rows.ts 등 3곳 | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <button> class=wd-bc-summary | static/js/wdcalculator/mobile-enhance.js:592 |  | frontend/estimate/phone/base-rows.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js <input> class= | static/js/wdcalculator/mobile-enhance.js:699, static/js/wdcalculator/mobile-enhance.js:785 |  | 없앰: 기능이 아니다. 도구가 input 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate/phone/phone.test.ts |
| mobile-enhance.js <button> class=wd-selsheet__opt | static/js/wdcalculator/mobile-enhance.js:842 |  | frontend/estimate/phone/select-sheet.ts | tests/frontend/estimate/phone/phone.test.ts |
| multi-add-picker.js <input> class= | static/js/wdcalculator/multi-add-picker.js:194, static/js/wdcalculator/multi-add-picker.js:272, static/js/wdcalculator/multi-add-picker.js:447 |  | 없앰: 기능이 아니다. 도구가 input 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate/picker/multi-add.test.ts |
| multi-add-picker.js <div> class=wd-madd-panel | static/js/wdcalculator/multi-add-picker.js:248 |  | frontend/estimate/picker/shell.ts (createShell) | tests/frontend/estimate/picker/multi-add.test.ts |
| multi-add-picker.js <button> aria-label=닫기 ✕ | static/js/wdcalculator/multi-add-picker.js:257 |  | frontend/estimate/picker/shell.ts (createShell) | tests/frontend/estimate/picker/multi-add.test.ts |
| multi-add-picker.js <input> class=wd-madd-search-input | static/js/wdcalculator/multi-add-picker.js:268 |  | frontend/estimate/picker/multi-add-view.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| multi-add-picker.js <button> class=wd-madd-btn wd-madd-btn--ghost 직접입력 행 | static/js/wdcalculator/multi-add-picker.js:282 |  | frontend/estimate/picker/multi-add-view.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| multi-add-picker.js <button> class=wd-madd-btn wd-madd-btn--primary | static/js/wdcalculator/multi-add-picker.js:290 |  | frontend/estimate/picker/multi-add-view.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| multi-add-picker.js <label> data-search | static/js/wdcalculator/multi-add-picker.js:322 |  | frontend/estimate/picker/multi-add-view.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| multi-add-picker.js <input> class=wd-madd-opt__cb | static/js/wdcalculator/multi-add-picker.js:326 |  | frontend/estimate/picker/multi-add-view.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| multi-add-picker.js <button> class=wd-madd-group__head | static/js/wdcalculator/multi-add-picker.js:376 |  | frontend/estimate/picker/shell.ts (createGroup) | tests/frontend/estimate/picker/multi-add.test.ts |
| pricing-core.js <input> class= | static/js/wdcalculator/pricing-core.js:986, static/js/wdcalculator/pricing-core.js:1017 |  | 없앰: 기능이 아니다. 도구가 change 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate/money/coupon-shipping.test.ts |
| primary-form.js <button> data-note-index=${index} ${finalIsSelect ? | static/js/wdcalculator/primary-form.js:128 | type=button | frontend/estimate/form/note-row.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <select> data-note-index=${index} ${createNotesSelectOptions()} | static/js/wdcalculator/primary-form.js:131 |  | frontend/estimate/form/note-row.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <textarea> data-note-index=${index} | static/js/wdcalculator/primary-form.js:134 |  | frontend/estimate/form/note-row.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <button> data-note-index=${index} 삭제 | static/js/wdcalculator/primary-form.js:135 | type=button | frontend/estimate/form/note-row.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <select> aria-label=방식 \n | static/js/wdcalculator/primary-form.js:493 |  | frontend/estimate/form/base-row-view.ts (modeColumn) | tests/frontend/estimate/form/base-rows.test.ts |
| primary-form.js <button> data-mode=select 제품선택 | static/js/wdcalculator/primary-form.js:499 | type=button | frontend/estimate/form/base-row-view.ts, frontend/estimate/form/base-row-events.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <button> data-mode=manual 커스텀 | static/js/wdcalculator/primary-form.js:501 | type=button | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <button> data-mode=direct 직접 | static/js/wdcalculator/primary-form.js:503 | type=button | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <select> class=form-select form-select-sm base-product-select \n ' + getProductsOptionsHtml() + '\n | static/js/wdcalculator/primary-form.js:507 |  | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <input> class=form-control form-control-sm base-manual-name \n | static/js/wdcalculator/primary-form.js:511 | type=text | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <select> class=form-select form-select-sm base-manual-pricing-type \n | static/js/wdcalculator/primary-form.js:513 |  | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <input> class=form-control form-control-sm base-manual-price30 \n | static/js/wdcalculator/primary-form.js:519 | type=text | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <input> class=form-control form-control-sm base-manual-price1 \n | static/js/wdcalculator/primary-form.js:523 | type=text | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <input> class=form-control form-control-sm base-manual-price1m \n | static/js/wdcalculator/primary-form.js:527 | type=text | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <input> class=form-control form-control-sm base-width-input \n | static/js/wdcalculator/primary-form.js:531 | type=text | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <button> class=btn btn-sm btn-outline-danger base-remove-btn \n | static/js/wdcalculator/primary-form.js:533 | type=button | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <input> class=form-control form-control-sm base-additional-fee-name \n | static/js/wdcalculator/primary-form.js:537 | type=text | frontend/estimate/form/base-row-view.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| primary-form.js <input> class=form-control form-control-sm base-additional-fee-amount \n | static/js/wdcalculator/primary-form.js:539 | type=text | frontend/estimate/form/base-row-view.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| primary-form.js <button> class=btn btn-sm btn-outline-danger base-remove-fee-btn \n | static/js/wdcalculator/primary-form.js:541 | type=button | frontend/estimate/form/base-row-view.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| primary-form.js <button> class=btn btn-sm btn-outline-primary base-add-fee-btn \n | static/js/wdcalculator/primary-form.js:545 | type=button | frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js <input> class=form-control form-control-sm base-additional-fee-name ' + " | static/js/wdcalculator/primary-form.js:695 | type=text | frontend/estimate/form/base-row-view.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| primary-form.js <input> class=form-control form-control-sm base-additional-fee-amount ' + " | static/js/wdcalculator/primary-form.js:698 | type=text | frontend/estimate/form/base-row-view.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| primary-form.js <button> class=btn btn-sm btn-outline-danger base-remove-fee-btn ' + ' | static/js/wdcalculator/primary-form.js:701 | type=button | frontend/estimate/form/base-row-view.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| primary-form.js <button> data-toggle-direct-input \n | static/js/wdcalculator/primary-form.js:1069 | type=button | frontend/estimate/form/option-row.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| primary-form.js <select> data-category-option-select \n ' + getAllOptionsHtml() + '\n | static/js/wdcalculator/primary-form.js:1069 |  | frontend/estimate/form/option-row.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| primary-form.js <input> data-option-name \n | static/js/wdcalculator/primary-form.js:1071 | type=text | frontend/estimate/form/option-row.ts, frontend/estimate_catalog/notes-list.ts 등 3곳 | 누르기 estimate_embedded, 누르기 estimate_make |
| primary-form.js <input> data-option-price \n | static/js/wdcalculator/primary-form.js:1073 | type=text | frontend/estimate/form/option-row.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| primary-form.js <input> data-option-quantity \n | static/js/wdcalculator/primary-form.js:1075 | type=number | frontend/estimate/form/option-row.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| primary-form.js <button> class=btn btn-sm btn-outline-danger remove-option-btn w-100 \n | static/js/wdcalculator/primary-form.js:1077 | type=button | frontend/estimate/form/option-row.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| primary-form.js <div> id | static/js/wdcalculator/primary-form.js:121 |  | frontend/estimate/form/note-row.ts (drawNoteRow) | tests/frontend/estimate/form/notes-options.test.ts |
| primary-form.js <input> class= | static/js/wdcalculator/primary-form.js:188, static/js/wdcalculator/primary-form.js:870, static/js/wdcalculator/primary-form.js:1147, static/js/wdcalculator/primary-form.js:1165, static/js/wdcalculator/primary-form.js:1170, static/js/wdcalculator/primary-form.js:1173 |  | 없앰: 기능이 아니다. 도구가 input 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate/form/base-rows.test.ts |
| primary-form.js <select> class= | static/js/wdcalculator/primary-form.js:214, static/js/wdcalculator/primary-form.js:356 |  | 없앰: 기능이 아니다. 도구가 select 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate/form/notes-options.test.ts |
| product-missing.js <button> class=btn btn-sm btn-primary 계산기에 넣기 | static/js/wdcalculator/product-missing.js:39 |  | frontend/estimate_catalog/missing.ts | 누르기 estimate_address, 누르기 estimate_catalog_pc |
| product-settings-mobile.js <form> class= 을 bottom sheet로 relocate(노드 이동 → ID/subm | static/js/wdcalculator/product-settings-mobile.js:8 |  | 없앰: 기능이 아니라 옛 코드의 주석이다 | tests/frontend/estimate_catalog/phone.test.ts |
| product-settings-mobile.js <button> data-ps-back ‹ | static/js/wdcalculator/product-settings-mobile.js:70 | type=button | frontend/estimate_catalog/phone/phone.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js <a> data-ps-calc 🧮 | static/js/wdcalculator/product-settings-mobile.js:72 |  | frontend/estimate_catalog/phone/phone.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js <button> data-ps-add | static/js/wdcalculator/product-settings-mobile.js:88 | type=button | frontend/estimate_catalog/phone/phone.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js <button> data-ps-edit-product= + pr.id + ✏ | static/js/wdcalculator/product-settings-mobile.js:196 | type=button | frontend/estimate_catalog/phone/cards.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js <button> data-ps-del-product= + pr.id + 🗑 | static/js/wdcalculator/product-settings-mobile.js:197 | type=button | frontend/estimate_catalog/phone/cards.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js <button> data-ps-edit-option ✏ | static/js/wdcalculator/product-settings-mobile.js:243 | type=button | frontend/estimate_catalog/phone/cards.ts (listRow, groupCard) | 장면 estimate_catalog.py phone_tabs |
| product-settings-mobile.js <button> data-ps-del-option 🗑 | static/js/wdcalculator/product-settings-mobile.js:244 | type=button | frontend/estimate_catalog/phone/cards.ts (listRow, groupCard) | 장면 estimate_catalog.py phone_tabs |
| product-settings-mobile.js <button> data-ps-edit-note ✏ | static/js/wdcalculator/product-settings-mobile.js:304 | type=button | frontend/estimate_catalog/phone/cards.ts (listRow, groupCard) | 장면 estimate_catalog.py phone_tabs |
| product-settings-mobile.js <button> data-ps-del-note 🗑 | static/js/wdcalculator/product-settings-mobile.js:305 | type=button | frontend/estimate_catalog/phone/cards.ts (listRow, groupCard) | 장면 estimate_catalog.py phone_tabs |
| product-settings-mobile.js <form> class= 노드를 그대로 이동(ID·submit 핸들러 유지) ---- */ fun | static/js/wdcalculator/product-settings-mobile.js:336 |  | 없앰: 기능이 아니라 옛 코드의 주석이다 | tests/frontend/estimate_catalog/phone.test.ts |
| product-settings-mobile.js <button> data-ps-sheet-close ✕ | static/js/wdcalculator/product-settings-mobile.js:351 | type=button | frontend/estimate_catalog/phone/sheet.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js <button> data-ps-tab | static/js/wdcalculator/product-settings-mobile.js:92 |  | frontend/estimate_catalog/phone/phone.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js <div> data-ps-panel | static/js/wdcalculator/product-settings-mobile.js:133 |  | frontend/estimate_catalog/phone/cards.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js <div> data-ps-backdrop | static/js/wdcalculator/product-settings-mobile.js:340 |  | frontend/estimate_catalog/phone/sheet.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js <div> data-ps-sheet | static/js/wdcalculator/product-settings-mobile.js:344 |  | frontend/estimate_catalog/phone/sheet.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings.js <button> data-category-id=${category.id} 수정 | static/js/wdcalculator/product-settings.js:414 |  | frontend/estimate_catalog/notes-list.ts, templates/estimate_catalog/partials/notes.html 등 3곳 | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product-settings.js <button> data-category-id=${category.id} 삭제 | static/js/wdcalculator/product-settings.js:417 |  | frontend/estimate_catalog/notes-list.ts, templates/estimate_catalog/partials/notes.html 등 3곳 | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product-settings.js <input> class= | static/js/wdcalculator/product-settings.js:30 |  | 없앰: 기능이 아니다. 도구가 input 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate_catalog/products.test.ts |
| shared.js <input> class= | static/js/wdcalculator/shared.js:160 |  | 없앰: 기능이 아니다. 도구가 input 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate_catalog/products.test.ts |
| spec-presets-settings.js <button> aria-label=삭제 삭제 | static/js/wdcalculator/spec-presets-settings.js:60 | type=button | frontend/estimate_catalog/spec-presets.ts, frontend/estimate/form/base-row-view.ts 등 18곳 | 화면 estimate_catalog_screens, 누르기 estimate_address |
| tablet-skin.js <button> class=wdc2-topbar__search ' + ' | static/js/wdcalculator/tablet-skin.js:200 | type=button | frontend/estimate/tablet/frame.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> data-add=base ＋ 구성 추가 | static/js/wdcalculator/tablet-skin.js:221 | type=button | frontend/estimate/tablet/frame.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> data-add=mine ✎ CUSTOM 추가 | static/js/wdcalculator/tablet-skin.js:222 | type=button | frontend/estimate/tablet/frame.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> data-add=opt ＋ 옵션 추가 | static/js/wdcalculator/tablet-skin.js:230 | type=button | frontend/estimate/tablet/frame.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> data-add=note ＋ 비고 추가 | static/js/wdcalculator/tablet-skin.js:238 | type=button | frontend/estimate/tablet/frame.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> data-add-estimate 진행 견적에 추가 | static/js/wdcalculator/tablet-skin.js:275 | type=button | frontend/estimate/tablet/frame.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> data-reset 새 견적 | static/js/wdcalculator/tablet-skin.js:309 | type=button | frontend/estimate/tablet/frame.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> data-save 전체 저장 | static/js/wdcalculator/tablet-skin.js:310 | type=button | frontend/estimate/tablet/frame.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> aria-label=닫기 ✕ | static/js/wdcalculator/tablet-skin.js:338, static/js/wdcalculator/tablet-skin.js:352 | type=button | frontend/estimate/tablet/frame.ts (buildFrame), frontend/estimate/tablet/picker.ts (closePicker) | 장면 estimate_touch.py tablet_find |
| tablet-skin.js <input> class= | static/js/wdcalculator/tablet-skin.js:75, static/js/wdcalculator/tablet-skin.js:612, static/js/wdcalculator/tablet-skin.js:636, static/js/wdcalculator/tablet-skin.js:644, static/js/wdcalculator/tablet-skin.js:683, static/js/wdcalculator/tablet-skin.js:740, static/js/wdcalculator/tablet-skin.js:748, static/js/wdcalculator/tablet-skin.js:767, static/js/wdcalculator/tablet-skin.js:909, static/js/wdcalculator/tablet-skin.js:986, static/js/wdcalculator/tablet-skin.js:1255, static/js/wdcalculator/tablet-skin.js:1256 |  | 없앰: 기능이 아니다. 도구가 input 이름을 화면 요소로 잘못 읽었다 | tests/frontend/estimate/tablet/tablet.test.ts |
| tablet-skin.js <button> class=wdc2-sheetpicker__opt | static/js/wdcalculator/tablet-skin.js:372, static/js/wdcalculator/tablet-skin.js:475 |  | frontend/estimate/tablet/picker.ts | 누르기 estimate_tablet |
| tablet-skin.js <button> class=wdc2-psheet__tab is-active 선택 | static/js/wdcalculator/tablet-skin.js:459 |  | frontend/estimate/tablet/product-sheet.ts | 누르기 estimate_tablet |
| tablet-skin.js <button> class=wdc2-psheet__tab CUSTOM | static/js/wdcalculator/tablet-skin.js:462 |  | frontend/estimate/tablet/product-sheet.ts | 장면 estimate_touch.py tablet_by_hand |
| tablet-skin.js <button> class=wdc2-psheet__tab 직접입력 | static/js/wdcalculator/tablet-skin.js:465 |  | frontend/estimate/tablet/product-sheet.ts | 누르기 estimate_tablet |
| tablet-skin.js <input> class=wdc2-psheet__in | static/js/wdcalculator/tablet-skin.js:502, static/js/wdcalculator/tablet-skin.js:505 |  | frontend/estimate/tablet/product-sheet.ts | 누르기 estimate_tablet |
| tablet-skin.js <button> class=wdc2-psheet__addbtn 추가 | static/js/wdcalculator/tablet-skin.js:509 |  | frontend/estimate/tablet/product-sheet.ts | 누르기 estimate_tablet |
| tablet-skin.js <button> class=wdc2-ddrop | static/js/wdcalculator/tablet-skin.js:592 |  | frontend/estimate/tablet/base-row.ts | 누르기 estimate_tablet |
| tablet-skin.js <input> class=wdc2-dinput | static/js/wdcalculator/tablet-skin.js:607 |  | frontend/estimate/tablet/base-row.ts | 누르기 estimate_tablet |
| tablet-skin.js <input> class=wdc2-subfee__nm | static/js/wdcalculator/tablet-skin.js:632 |  | frontend/estimate/tablet/base-row.ts | 장면 estimate_touch.py tablet_by_hand |
| tablet-skin.js <input> class=wdc2-subfee__amt | static/js/wdcalculator/tablet-skin.js:639 |  | frontend/estimate/tablet/base-row.ts | 장면 estimate_touch.py tablet_by_hand |
| tablet-skin.js <button> aria-label=직접입력 삭제 ✕ | static/js/wdcalculator/tablet-skin.js:648 |  | frontend/estimate/tablet/base-row.ts (removeButton) | tests/frontend/estimate/tablet/tablet.test.ts |
| tablet-skin.js <button> class=wdc2-addfee__btn | static/js/wdcalculator/tablet-skin.js:663 |  | frontend/estimate/tablet/base-row.ts | 화면 estimate_screens, 누르기 estimate_tablet |
| tablet-skin.js <textarea> class=wdc2-win | static/js/wdcalculator/tablet-skin.js:679 |  | frontend/estimate/tablet/base-row.ts | 화면 estimate_screens, 누르기 estimate_tablet |
| tablet-skin.js <select> class=wdc2-modesel__select | static/js/wdcalculator/tablet-skin.js:710 |  | frontend/estimate/tablet/base-row.ts | 화면 estimate_screens, 누르기 estimate_tablet |
| tablet-skin.js <input> class=wdc2-directcell__nm | static/js/wdcalculator/tablet-skin.js:736 |  | frontend/estimate/tablet/base-row.ts | 누르기 estimate_tablet |
| tablet-skin.js <input> class=wdc2-directcell__amt | static/js/wdcalculator/tablet-skin.js:743 |  | frontend/estimate/tablet/base-row.ts | 누르기 estimate_tablet |
| tablet-skin.js <input> class=wdc2-dname | static/js/wdcalculator/tablet-skin.js:763 |  | frontend/estimate/tablet/base-row.ts | 누르기 estimate_tablet |
| tablet-skin.js <button> class=wdc2-prodbtn | static/js/wdcalculator/tablet-skin.js:775 |  | frontend/estimate/tablet/base-row.ts | 화면 estimate_screens, 누르기 estimate_tablet |
| tablet-skin.js <span> data-price-idx | static/js/wdcalculator/tablet-skin.js:787 |  | frontend/estimate/tablet/base-row.ts | 화면 estimate_screens, 누르기 estimate_tablet |
| tablet-skin.js <button> aria-label=구성 행 삭제 ✕ | static/js/wdcalculator/tablet-skin.js:793 |  | frontend/estimate/tablet/base-row.ts (removeButton) | tests/frontend/estimate/tablet/tablet.test.ts |
| tablet-skin.js <button> class=wdc2-obadge | static/js/wdcalculator/tablet-skin.js:860, static/js/wdcalculator/tablet-skin.js:955 |  | frontend/estimate/tablet/option-rows.ts | 화면 estimate_screens, 누르기 estimate_tablet |
| tablet-skin.js <input> class=wdc2-oamt | static/js/wdcalculator/tablet-skin.js:870, static/js/wdcalculator/tablet-skin.js:897 |  | frontend/estimate/tablet/option-rows.ts | 누르기 estimate_tablet |
| tablet-skin.js <button> class=wdc2-optbtn | static/js/wdcalculator/tablet-skin.js:872, static/js/wdcalculator/tablet-skin.js:966 |  | frontend/estimate/tablet/option-rows.ts | 화면 estimate_screens, 누르기 estimate_tablet |
| tablet-skin.js <input> class=wdc2-optname | static/js/wdcalculator/tablet-skin.js:893, static/js/wdcalculator/tablet-skin.js:982 |  | frontend/estimate/tablet/option-rows.ts | 누르기 estimate_tablet |
| tablet-skin.js <button> aria-label=옵션 삭제 ✕ | static/js/wdcalculator/tablet-skin.js:914 |  | frontend/estimate/tablet/option-rows.ts (removeButton) | tests/frontend/estimate/tablet/tablet.test.ts |
| tablet-skin.js <button> aria-label=비고 삭제 ✕ | static/js/wdcalculator/tablet-skin.js:992 |  | frontend/estimate/tablet/option-rows.ts (removeButton) | tests/frontend/estimate/tablet/tablet.test.ts |
| tablet-skin.js <button> aria-label=이름 수정 이름 수정 | static/js/wdcalculator/tablet-skin.js:1178 |  | frontend/estimate/tablet/cards.ts, frontend/estimate/list/card.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> class=wdc2-qcard__act 수정 | static/js/wdcalculator/tablet-skin.js:1215 |  | frontend/estimate/tablet/cards.ts | 화면 estimate_screens, 누르기 estimate_address |
| tablet-skin.js <button> class=wdc2-qcard__act wdc2-qcard__act--danger 삭제 | static/js/wdcalculator/tablet-skin.js:1222 |  | frontend/estimate/tablet/cards.ts | 화면 estimate_screens, 누르기 estimate_address |
| estimate_pane.html <button> id=btn-est-reset-column-widths 계약 내용 테이블 컬럼 폭을 기본값으로 초기화 | templates/orders/partials/estimate_pane.html:592 | type=button | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate_pane.html <button> id=btn-est-channel-push 견적서 채널톡 전송 | templates/orders/partials/estimate_pane.html:598 | type=button | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate_pane.html <button> id=btn-est-export 견적서 이미지 저장 | templates/orders/partials/estimate_pane.html:603 | type=button | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate_pane.html <div> id=est-mobile-preview 견적서 크게 보기 | templates/orders/partials/estimate_pane.html:622 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate_pane.html <button> data-bs-dismiss=modal 닫기 | templates/orders/partials/estimate_pane.html:803 | type=button | frontend/estimate/saved/order-match.ts | 화면 estimate_screens, 화면 estimate_catalog_screens |
| estimate_pane.html <button> id=btn-est-preview-save | templates/orders/partials/estimate_pane.html:813 | type=button | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate_pane.html <button> data-bs-dismiss=modal | templates/orders/partials/estimate_pane.html:816 | type=button | frontend/estimate/saved/order-match.ts | 화면 estimate_screens, 화면 estimate_catalog_screens |
| share_estimate_body.html <button> data-share-copy 복사 | templates/orders/partials/share_estimate_body.html:162 | type=button | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| share_estimate_body.html <button> data-share-contract-save | templates/orders/partials/share_estimate_body.html:218 | type=button | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| share_estimate_body.html <button> data-share-print 인쇄 | templates/orders/partials/share_estimate_body.html:222 | type=button | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| wdcalculator_body.html <button> id=refreshEstimatesBtn 새로고침 | templates/wdcalculator/partials/wdcalculator_body.html:13 |  | templates/estimate/partials/saved.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <button> id=wdEmbeddedSavedClose 닫기 | templates/wdcalculator/partials/wdcalculator_body.html:17 | type=button | templates/estimate/partials/saved.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <input> id=sidebarSearchInput 고객명, 금액(1,417,280), 제품명, 견적ID로 검색 | templates/wdcalculator/partials/wdcalculator_body.html:26 | type=text | templates/estimate/partials/saved.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <button> id=sidebarSearchBtn | templates/wdcalculator/partials/wdcalculator_body.html:27 | type=button | templates/estimate/partials/saved.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <button> id=wdEmbeddedSavedToggle | templates/wdcalculator/partials/wdcalculator_body.html:60 | type=button | templates/estimate/page.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <a> href={{ url_for('wdcalculator.wdcalculator_product_settings') }} | templates/wdcalculator/partials/wdcalculator_body.html:66 |  | templates/estimate/page.html (wdcalculator_product_settings) | 장면 estimate.py leaving |
| wdcalculator_body.html <input> id=customerName | templates/wdcalculator/partials/wdcalculator_body.html:85 | type=text | templates/estimate/partials/form.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <button> id=addBaseComponentBtn | templates/wdcalculator/partials/wdcalculator_body.html:95 | type=button | templates/estimate/partials/form.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <button> id=addOptionBtn | templates/wdcalculator/partials/wdcalculator_body.html:126 | type=button | templates/estimate/partials/form.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <button> id=btnAddNote | templates/wdcalculator/partials/wdcalculator_body.html:137 | type=button | templates/estimate/partials/form.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <button> id=addEstimateBtn | templates/wdcalculator/partials/wdcalculator_body.html:201 | type=button | templates/estimate/partials/result.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <button> id=saveEstimateBtn | templates/wdcalculator/partials/wdcalculator_body.html:204 | type=button | templates/estimate/partials/result.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <input> id=wdUnitPriceMetaToggle | templates/wdcalculator/partials/wdcalculator_body.html:219 | type=checkbox | templates/estimate/page.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <input> id=globalCouponValue | templates/wdcalculator/partials/wdcalculator_body.html:246 | type=text | templates/estimate/partials/discount.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <input> id=shippingCost | templates/wdcalculator/partials/wdcalculator_body.html:268 | type=text | templates/estimate/partials/discount.html | 화면 estimate_screens, 누르기 estimate_address |
| wdcalculator_body.html <input> id=shippingIncluded | templates/wdcalculator/partials/wdcalculator_body.html:275 | type=checkbox | templates/estimate/partials/discount.html | 화면 estimate_screens, 누르기 estimate_address |
| product_settings.html <a> href={{ url_for('wdcalculator.wdcalculator') }} | templates/wdcalculator/product_settings.html:142 |  | templates/estimate_catalog/page.html (wdcalculator) | 장면 estimate_catalog.py products |
| product_settings.html <form> id=productForm | templates/wdcalculator/product_settings.html:184 |  | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=productId | templates/wdcalculator/product_settings.html:185 | type=hidden | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=productName | templates/wdcalculator/product_settings.html:190 | type=text | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=productCategory | templates/wdcalculator/product_settings.html:194 | type=text | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <select> id=pricingType | templates/wdcalculator/product_settings.html:202 |  | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <select> id=productBrand | templates/wdcalculator/product_settings.html:214 |  | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <select> id=productQuoteRule | templates/wdcalculator/product_settings.html:223 |  | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=productQuoteMin | templates/wdcalculator/product_settings.html:237 | type=text | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=price1m | templates/wdcalculator/product_settings.html:246 | type=text | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=price30cm | templates/wdcalculator/product_settings.html:254 | type=text | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=price1cm | templates/wdcalculator/product_settings.html:258 | type=text | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <select> id=couponType | templates/wdcalculator/product_settings.html:266 |  | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=couponValue | templates/wdcalculator/product_settings.html:273 | type=text | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> class=btn btn-primary | templates/wdcalculator/product_settings.html:278 | type=submit | frontend/estimate/list/rename.ts, frontend/estimate_catalog/missing.ts 등 4곳 | 화면 estimate_screens, 화면 estimate_catalog_screens |
| product_settings.html <button> id=resetFormBtn | templates/wdcalculator/product_settings.html:281 | type=button | templates/estimate_catalog/partials/form.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> data-product-id={{ product.id }} 수정 | templates/wdcalculator/product_settings.html:353 |  | templates/estimate_catalog/partials/products.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> data-product-id={{ product.id }} 삭제 | templates/wdcalculator/product_settings.html:356 |  | templates/estimate_catalog/partials/products.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <form> id=additionalOptionForm | templates/wdcalculator/product_settings.html:396 |  | templates/estimate_catalog/partials/options.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=additionalOptionId | templates/wdcalculator/product_settings.html:397 | type=hidden | templates/estimate_catalog/partials/options.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=additionalOptionCategoryId | templates/wdcalculator/product_settings.html:398 | type=hidden | templates/estimate_catalog/partials/options.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=additionalOptionCategoryName | templates/wdcalculator/product_settings.html:403 | type=text | templates/estimate_catalog/partials/options.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=additionalOptionName | templates/wdcalculator/product_settings.html:408 | type=text | templates/estimate_catalog/partials/options.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=additionalOptionPrice | templates/wdcalculator/product_settings.html:413 | type=text | templates/estimate_catalog/partials/options.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> class=btn btn-success | templates/wdcalculator/product_settings.html:418 | type=submit | templates/estimate_catalog/partials/options.html | 화면 estimate_catalog_screens, 누르기 estimate_address |
| product_settings.html <button> id=resetAdditionalOptionFormBtn | templates/wdcalculator/product_settings.html:421 | type=button | templates/estimate_catalog/partials/options.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> data-category-id={{ category.id }} 수정 | templates/wdcalculator/product_settings.html:454, templates/wdcalculator/product_settings.html:559 |  | frontend/estimate_catalog/notes-list.ts, templates/estimate_catalog/partials/notes.html 등 3곳 | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> data-category-id={{ category.id }} 삭제 | templates/wdcalculator/product_settings.html:457, templates/wdcalculator/product_settings.html:562 |  | frontend/estimate_catalog/notes-list.ts, templates/estimate_catalog/partials/notes.html 등 3곳 | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <form> id=notesCategoryForm | templates/wdcalculator/product_settings.html:501 |  | templates/estimate_catalog/partials/notes.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=notesCategoryId | templates/wdcalculator/product_settings.html:502 | type=hidden | templates/estimate_catalog/partials/notes.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=notesCategoryCategoryId | templates/wdcalculator/product_settings.html:503 | type=hidden | templates/estimate_catalog/partials/notes.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=notesCategoryName | templates/wdcalculator/product_settings.html:508 | type=text | templates/estimate_catalog/partials/notes.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> id=notesOptionName | templates/wdcalculator/product_settings.html:513 | type=text | templates/estimate_catalog/partials/notes.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> class=btn btn-warning flex-grow-1 | templates/wdcalculator/product_settings.html:519 | type=submit | templates/estimate_catalog/partials/notes.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> id=resetNotesCategoryFormBtn | templates/wdcalculator/product_settings.html:522 | type=button | templates/estimate_catalog/partials/notes.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> aria-label=색상 프리셋 추가 색상 프리셋 추가 | templates/wdcalculator/product_settings.html:609 | type=text | templates/estimate_catalog/partials/presets.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> class=btn btn-outline-primary spec-preset-add-btn | templates/wdcalculator/product_settings.html:610, templates/wdcalculator/product_settings.html:618, templates/wdcalculator/product_settings.html:626 | type=button | templates/estimate_catalog/partials/presets.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> aria-label=손잡이 프리셋 추가 손잡이 프리셋 추가 | templates/wdcalculator/product_settings.html:617 | type=text | templates/estimate_catalog/partials/presets.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <input> aria-label=기타 프리셋 추가 기타 프리셋 추가 | templates/wdcalculator/product_settings.html:625 | type=text | templates/estimate_catalog/partials/presets.html | 화면 estimate_catalog_screens, 누르기 estimate_link |
| product_settings.html <button> data-bs-dismiss=toast Close | templates/wdcalculator/product_settings.html:642 | type=button | templates/estimate_catalog/page.html | 화면 estimate_catalog_screens, 누르기 estimate_link |

## JS 듣는 움직임 (65)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js load | static/js/orders/estimate-preview.js:405 |  | frontend/estimate/page/layout.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-preview.js error | static/js/orders/estimate-preview.js:406 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js click | static/js/orders/estimate-preview.js:639, static/js/orders/estimate-preview.js:679, static/js/orders/estimate-preview.js:959, static/js/orders/estimate-preview.js:1422, static/js/orders/estimate-preview.js:1431 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-preview.js keydown | static/js/orders/estimate-preview.js:682 |  | frontend/estimate/list/rename.ts, frontend/estimate/page/embedded.ts 등 9곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-preview.js change | static/js/orders/estimate-preview.js:696 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 24곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-preview.js input | static/js/orders/estimate-preview.js:972, static/js/orders/estimate-preview.js:1514 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/note-row.ts 등 18곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-preview.js shown.bs.tab | static/js/orders/estimate-preview.js:1526 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js DOMContentLoaded | static/js/orders/estimate-preview.js:1567 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-table-columns.js resize | static/js/orders/estimate-table-columns.js:177, static/js/orders/estimate-table-columns.js:324 |  | frontend/estimate/page/layout.ts, frontend/estimate/picker/category-panel.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-table-columns.js click | static/js/orders/estimate-table-columns.js:243 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-table-columns.js DOMContentLoaded | static/js/orders/estimate-table-columns.js:317 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| category-picker.js click | static/js/wdcalculator/category-picker.js:122, static/js/wdcalculator/category-picker.js:130, static/js/wdcalculator/category-picker.js:146, static/js/wdcalculator/category-picker.js:283, static/js/wdcalculator/category-picker.js:390 |  | frontend/estimate/picker/category-panel.ts, frontend/estimate/picker/category.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| category-picker.js resize | static/js/wdcalculator/category-picker.js:167 |  | frontend/estimate/picker/category-panel.ts, frontend/estimate/page/layout.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| category-picker.js keydown | static/js/wdcalculator/category-picker.js:173 |  | frontend/estimate/picker/category-panel.ts, frontend/estimate/picker/multi-add.ts 등 9곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| category-picker.js scroll | static/js/wdcalculator/category-picker.js:206 |  | frontend/estimate/picker/category-position.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| category-picker.js change | static/js/wdcalculator/category-picker.js:394 |  | frontend/estimate/picker/category-panel.ts, frontend/estimate/picker/category.ts 등 24곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| category-picker.js DOMContentLoaded | static/js/wdcalculator/category-picker.js:437 |  | frontend/estimate/picker/category.ts (startCategoryPicker) | tests/frontend/estimate/picker/category.test.ts |
| embedded-shell.js DOMContentLoaded | static/js/wdcalculator/embedded-shell.js:11 |  | frontend/estimate/page/embedded.ts (startEmbedded) | tests/frontend/estimate/page/embedded.test.ts |
| embedded-shell.js click | static/js/wdcalculator/embedded-shell.js:43, static/js/wdcalculator/embedded-shell.js:49, static/js/wdcalculator/embedded-shell.js:55, static/js/wdcalculator/embedded-shell.js:66 |  | frontend/estimate/page/embedded.ts, frontend/estimate/picker/shell.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| embedded-shell.js keydown | static/js/wdcalculator/embedded-shell.js:60 |  | frontend/estimate/page/embedded.ts, frontend/estimate/list/rename.ts 등 9곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js click | static/js/wdcalculator/estimate-lifecycle.js:173, static/js/wdcalculator/estimate-lifecycle.js:186, static/js/wdcalculator/estimate-lifecycle.js:298, static/js/wdcalculator/estimate-lifecycle.js:395, static/js/wdcalculator/estimate-lifecycle.js:410, static/js/wdcalculator/estimate-lifecycle.js:565, static/js/wdcalculator/estimate-lifecycle.js:607, static/js/wdcalculator/estimate-lifecycle.js:2016, static/js/wdcalculator/estimate-lifecycle.js:2229, static/js/wdcalculator/estimate-lifecycle.js:2249, static/js/wdcalculator/estimate-lifecycle.js:2466, static/js/wdcalculator/estimate-lifecycle.js:2472, static/js/wdcalculator/estimate-lifecycle.js:2478, static/js/wdcalculator/estimate-lifecycle.js:2633, static/js/wdcalculator/estimate-lifecycle.js:3465, static/js/wdcalculator/estimate-lifecycle.js:3546 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js keydown | static/js/wdcalculator/estimate-lifecycle.js:401, static/js/wdcalculator/estimate-lifecycle.js:2484 |  | frontend/estimate/list/rename.ts, frontend/estimate/page/embedded.ts 등 9곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js message | static/js/wdcalculator/estimate-lifecycle.js:3339 |  | frontend/estimate/saved/from-url.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| layout-sync-wiring.js resize | static/js/wdcalculator/layout-sync-wiring.js:25 |  | frontend/estimate/page/layout.ts, frontend/estimate/picker/category-panel.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| layout-sync-wiring.js load | static/js/wdcalculator/layout-sync-wiring.js:26 |  | frontend/estimate/page/layout.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js DOMContentLoaded | static/js/wdcalculator/mobile-enhance.js:14 |  | frontend/estimate/phone/phone.ts (startPhone) | tests/frontend/estimate/phone/phone.test.ts |
| mobile-enhance.js click | static/js/wdcalculator/mobile-enhance.js:35, static/js/wdcalculator/mobile-enhance.js:44, static/js/wdcalculator/mobile-enhance.js:66, static/js/wdcalculator/mobile-enhance.js:67, static/js/wdcalculator/mobile-enhance.js:71, static/js/wdcalculator/mobile-enhance.js:209, static/js/wdcalculator/mobile-enhance.js:266, static/js/wdcalculator/mobile-enhance.js:270, static/js/wdcalculator/mobile-enhance.js:275, static/js/wdcalculator/mobile-enhance.js:347, static/js/wdcalculator/mobile-enhance.js:601, static/js/wdcalculator/mobile-enhance.js:743, static/js/wdcalculator/mobile-enhance.js:819, static/js/wdcalculator/mobile-enhance.js:820, static/js/wdcalculator/mobile-enhance.js:846, static/js/wdcalculator/mobile-enhance.js:946 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js input | static/js/wdcalculator/mobile-enhance.js:699, static/js/wdcalculator/mobile-enhance.js:785 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/note-row.ts 등 18곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js change | static/js/wdcalculator/mobile-enhance.js:700, static/js/wdcalculator/mobile-enhance.js:754, static/js/wdcalculator/mobile-enhance.js:786, static/js/wdcalculator/mobile-enhance.js:978 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 24곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js mousedown | static/js/wdcalculator/mobile-enhance.js:862 |  | frontend/estimate/phone/select-sheet.ts | 누르기 estimate_link, 누르기 estimate_phone |
| mobile-enhance.js keydown | static/js/wdcalculator/mobile-enhance.js:869, static/js/wdcalculator/mobile-enhance.js:947 |  | frontend/estimate/list/rename.ts, frontend/estimate/page/embedded.ts 등 9곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| multi-add-picker.js input | static/js/wdcalculator/multi-add-picker.js:194, static/js/wdcalculator/multi-add-picker.js:272 |  | frontend/estimate/picker/multi-add-sync.ts, frontend/estimate/picker/multi-add-view.ts 등 18곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| multi-add-picker.js change | static/js/wdcalculator/multi-add-picker.js:195, static/js/wdcalculator/multi-add-picker.js:339 |  | frontend/estimate/picker/multi-add-sync.ts, frontend/estimate/picker/multi-add-view.ts 등 24곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| multi-add-picker.js click | static/js/wdcalculator/multi-add-picker.js:246, static/js/wdcalculator/multi-add-picker.js:262, static/js/wdcalculator/multi-add-picker.js:286, static/js/wdcalculator/multi-add-picker.js:293, static/js/wdcalculator/multi-add-picker.js:393 |  | frontend/estimate/picker/multi-add-view.ts, frontend/estimate/list/add.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| multi-add-picker.js keydown | static/js/wdcalculator/multi-add-picker.js:313 |  | frontend/estimate/picker/multi-add.ts, frontend/estimate/picker/category-panel.ts 등 9곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| multi-add-picker.js DOMContentLoaded | static/js/wdcalculator/multi-add-picker.js:523 |  | frontend/estimate/picker/multi-add.ts (startMultiAdd) | tests/frontend/estimate/picker/multi-add.test.ts |
| pricing-core.js input | static/js/wdcalculator/pricing-core.js:986, static/js/wdcalculator/pricing-core.js:1017 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/note-row.ts 등 18곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| pricing-core.js change | static/js/wdcalculator/pricing-core.js:991, static/js/wdcalculator/pricing-core.js:1003, static/js/wdcalculator/pricing-core.js:1030 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 24곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| pricing-core.js blur | static/js/wdcalculator/pricing-core.js:1041 |  | frontend/estimate/form/note-row.ts, frontend/estimate/money/coupon-shipping.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| primary-form.js click | static/js/wdcalculator/primary-form.js:160, static/js/wdcalculator/primary-form.js:169, static/js/wdcalculator/primary-form.js:350, static/js/wdcalculator/primary-form.js:866, static/js/wdcalculator/primary-form.js:869, static/js/wdcalculator/primary-form.js:1127, static/js/wdcalculator/primary-form.js:1176, static/js/wdcalculator/primary-form.js:1307, static/js/wdcalculator/primary-form.js:1345 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| primary-form.js change | static/js/wdcalculator/primary-form.js:178, static/js/wdcalculator/primary-form.js:871, static/js/wdcalculator/primary-form.js:1106, static/js/wdcalculator/primary-form.js:1510 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 24곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| primary-form.js input | static/js/wdcalculator/primary-form.js:188, static/js/wdcalculator/primary-form.js:870, static/js/wdcalculator/primary-form.js:1147, static/js/wdcalculator/primary-form.js:1165, static/js/wdcalculator/primary-form.js:1170, static/js/wdcalculator/primary-form.js:1173 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/note-row.ts 등 18곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| primary-form.js blur | static/js/wdcalculator/primary-form.js:195, static/js/wdcalculator/primary-form.js:1159 |  | frontend/estimate/form/note-row.ts, frontend/estimate/money/coupon-shipping.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| product-missing.js click | static/js/wdcalculator/product-missing.js:44 |  | frontend/estimate_catalog/missing.ts, frontend/estimate/form/base-row-events.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| product-missing.js DOMContentLoaded | static/js/wdcalculator/product-missing.js:67 |  | frontend/estimate_catalog/missing.ts (startMissing) | 장면 estimate_catalog.py refusals |
| product-settings-mobile.js DOMContentLoaded | static/js/wdcalculator/product-settings-mobile.js:17 |  | frontend/estimate_catalog/phone/phone.ts (startPhone) | tests/frontend/estimate_catalog/phone.test.ts |
| product-settings-mobile.js click | static/js/wdcalculator/product-settings-mobile.js:74, static/js/wdcalculator/product-settings-mobile.js:97, static/js/wdcalculator/product-settings-mobile.js:102, static/js/wdcalculator/product-settings-mobile.js:201, static/js/wdcalculator/product-settings-mobile.js:204, static/js/wdcalculator/product-settings-mobile.js:256, static/js/wdcalculator/product-settings-mobile.js:262, static/js/wdcalculator/product-settings-mobile.js:324, static/js/wdcalculator/product-settings-mobile.js:329, static/js/wdcalculator/product-settings-mobile.js:356, static/js/wdcalculator/product-settings-mobile.js:359 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| product-settings-mobile.js change | static/js/wdcalculator/product-settings-mobile.js:412 |  | frontend/estimate/tablet/product-sheet.ts, frontend/estimate_catalog/product-form.ts 등 24곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| product-settings.js DOMContentLoaded | static/js/wdcalculator/product-settings.js:4 |  | frontend/estimate_catalog/products.ts (startProducts) | tests/frontend/estimate_catalog/products.test.ts |
| product-settings.js input | static/js/wdcalculator/product-settings.js:30 |  | frontend/estimate/tablet/product-sheet.ts, frontend/estimate/form/base-row-events.ts 등 18곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| product-settings.js change | static/js/wdcalculator/product-settings.js:59, static/js/wdcalculator/product-settings.js:91 |  | frontend/estimate/tablet/product-sheet.ts, frontend/estimate_catalog/product-form.ts 등 24곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| product-settings.js submit | static/js/wdcalculator/product-settings.js:95, static/js/wdcalculator/product-settings.js:721, static/js/wdcalculator/product-settings.js:1121 |  | frontend/estimate_catalog/notes-form.ts, frontend/estimate_catalog/option-form.ts 등 3곳 | 누르기 estimate_catalog_pc, 누르기 estimate_catalog_phone |
| product-settings.js click | static/js/wdcalculator/product-settings.js:160, static/js/wdcalculator/product-settings.js:176, static/js/wdcalculator/product-settings.js:212, static/js/wdcalculator/product-settings.js:455, static/js/wdcalculator/product-settings.js:461, static/js/wdcalculator/product-settings.js:929, static/js/wdcalculator/product-settings.js:939, static/js/wdcalculator/product-settings.js:997, static/js/wdcalculator/product-settings.js:1345, static/js/wdcalculator/product-settings.js:1354 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-rows.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| shared.js input | static/js/wdcalculator/shared.js:160 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/note-row.ts 등 18곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| spec-presets-settings.js DOMContentLoaded | static/js/wdcalculator/spec-presets-settings.js:18 |  | frontend/estimate_catalog/spec-presets.ts (startSpecPresets) | tests/frontend/estimate_catalog/side-lists.test.ts |
| spec-presets-settings.js click | static/js/wdcalculator/spec-presets-settings.js:158 |  | frontend/estimate_catalog/spec-presets.ts, frontend/estimate/form/base-row-events.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| spec-presets-settings.js keydown | static/js/wdcalculator/spec-presets-settings.js:173 |  | frontend/estimate_catalog/spec-presets.ts, frontend/estimate/list/rename.ts 등 9곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| tablet-skin.js DOMContentLoaded | static/js/wdcalculator/tablet-skin.js:61 |  | frontend/estimate/tablet/tablet.ts (startTablet) | tests/frontend/estimate/tablet/tablet.test.ts |
| tablet-skin.js click | static/js/wdcalculator/tablet-skin.js:385, static/js/wdcalculator/tablet-skin.js:395, static/js/wdcalculator/tablet-skin.js:396, static/js/wdcalculator/tablet-skin.js:488, static/js/wdcalculator/tablet-skin.js:512, static/js/wdcalculator/tablet-skin.js:532, static/js/wdcalculator/tablet-skin.js:533, static/js/wdcalculator/tablet-skin.js:534, static/js/wdcalculator/tablet-skin.js:596, static/js/wdcalculator/tablet-skin.js:652, static/js/wdcalculator/tablet-skin.js:666, static/js/wdcalculator/tablet-skin.js:779, static/js/wdcalculator/tablet-skin.js:797, static/js/wdcalculator/tablet-skin.js:863, static/js/wdcalculator/tablet-skin.js:876, static/js/wdcalculator/tablet-skin.js:918, static/js/wdcalculator/tablet-skin.js:958, static/js/wdcalculator/tablet-skin.js:970, static/js/wdcalculator/tablet-skin.js:996, static/js/wdcalculator/tablet-skin.js:1017, static/js/wdcalculator/tablet-skin.js:1182, static/js/wdcalculator/tablet-skin.js:1218, static/js/wdcalculator/tablet-skin.js:1225, static/js/wdcalculator/tablet-skin.js:1264, static/js/wdcalculator/tablet-skin.js:1270, static/js/wdcalculator/tablet-skin.js:1276, static/js/wdcalculator/tablet-skin.js:1292, static/js/wdcalculator/tablet-skin.js:1296, static/js/wdcalculator/tablet-skin.js:1299 |  | frontend/estimate/tablet/parts.ts, frontend/estimate/tablet/picker.ts 등 37곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| tablet-skin.js input | static/js/wdcalculator/tablet-skin.js:612, static/js/wdcalculator/tablet-skin.js:636, static/js/wdcalculator/tablet-skin.js:644, static/js/wdcalculator/tablet-skin.js:683, static/js/wdcalculator/tablet-skin.js:740, static/js/wdcalculator/tablet-skin.js:748, static/js/wdcalculator/tablet-skin.js:767, static/js/wdcalculator/tablet-skin.js:897, static/js/wdcalculator/tablet-skin.js:909, static/js/wdcalculator/tablet-skin.js:986, static/js/wdcalculator/tablet-skin.js:1255, static/js/wdcalculator/tablet-skin.js:1256 |  | frontend/estimate/tablet/base-row.ts, frontend/estimate/tablet/parts.ts 등 18곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| tablet-skin.js keydown | static/js/wdcalculator/tablet-skin.js:688 |  | frontend/estimate/tablet/base-row.ts, frontend/estimate/list/rename.ts 등 9곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| tablet-skin.js change | static/js/wdcalculator/tablet-skin.js:722, static/js/wdcalculator/tablet-skin.js:1257, static/js/wdcalculator/tablet-skin.js:1260, static/js/wdcalculator/tablet-skin.js:1359 |  | frontend/estimate/tablet/base-row.ts, frontend/estimate/tablet/base-rows.ts 등 24곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| unsaved-exit-guard.js beforeunload | static/js/wdcalculator/unsaved-exit-guard.js:36 |  | frontend/estimate/page/layout.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| wdcalculator-entry.js load | static/js/wdcalculator/wdcalculator-entry.js:33 |  | frontend/estimate/page/layout.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| wdcalculator-entry.js error | static/js/wdcalculator/wdcalculator-entry.js:37 |  | 없앰: 조각 스크립트를 싣던 일. 새 화면은 묶음 하나만 싣는다 | 장면 estimate.py new_estimate |

## JS 누르는 자리 (48)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js [data-est-add-after-index] | static/js/orders/estimate-preview.js:960 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js [data-est-delete-manual-id] | static/js/orders/estimate-preview.js:966 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js [data-est-manual-field][data-est-manual-id] | static/js/orders/estimate-preview.js:974 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| embedded-shell.js .load-estimate-btn | static/js/wdcalculator/embedded-shell.js:67 |  | frontend/estimate/phone/saved-sheet.ts, frontend/estimate/saved/sidebar.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js .load-estimate-btn | static/js/wdcalculator/estimate-lifecycle.js:571 |  | frontend/estimate/phone/saved-sheet.ts, frontend/estimate/saved/sidebar.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js .card | static/js/wdcalculator/estimate-lifecycle.js:2420 |  | frontend/estimate/list/rename.ts (openRenameWindow) | tests/frontend/estimate/list/list.test.ts |
| estimate-lifecycle.js .edit-estimate-btn | static/js/wdcalculator/estimate-lifecycle.js:2577 |  | frontend/estimate/list/events.ts, frontend/estimate/tablet/cards.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js .edit-estimate-name-btn | static/js/wdcalculator/estimate-lifecycle.js:2585 |  | frontend/estimate/list/events.ts, frontend/estimate/phone/cart.ts 등 3곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js .copy-estimate-btn | static/js/wdcalculator/estimate-lifecycle.js:2607 |  | frontend/estimate/list/events.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js .delete-estimate-btn | static/js/wdcalculator/estimate-lifecycle.js:2615 |  | frontend/estimate/list/events.ts, frontend/estimate/phone/cart.ts 등 4곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js .card[data-estimate-id] | static/js/wdcalculator/estimate-lifecycle.js:2623 |  | frontend/estimate/list/events.ts (onClick) | tests/frontend/estimate/list/list.test.ts |
| estimate-lifecycle.js button | static/js/wdcalculator/estimate-lifecycle.js:2624 |  | frontend/estimate/list/events.ts (onClick) | tests/frontend/estimate/list/list.test.ts |
| estimate-lifecycle.js .match-order-btn | static/js/wdcalculator/estimate-lifecycle.js:3505 |  | frontend/estimate/saved/sidebar.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js .load-estimate-btn | static/js/wdcalculator/mobile-enhance.js:74 |  | frontend/estimate/phone/saved-sheet.ts, frontend/estimate/saved/sidebar.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js .saved-estimate-row | static/js/wdcalculator/mobile-enhance.js:76 |  | frontend/estimate/phone/saved-sheet.ts, frontend/estimate/saved/after-save.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js .mb-3 | static/js/wdcalculator/mobile-enhance.js:160, static/js/wdcalculator/mobile-enhance.js:496 |  | frontend/estimate/phone/builder.ts, frontend/estimate/phone/select-sheet.ts 등 4곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js .col-12 | static/js/wdcalculator/mobile-enhance.js:206, static/js/wdcalculator/mobile-enhance.js:207 |  | frontend/estimate/phone/builder.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js #estimatesListContainer > .row > [class*='col-'] | static/js/wdcalculator/mobile-enhance.js:235 |  | frontend/estimate/phone/editor.ts (moveEditorAfterCard) | 장면 estimate_touch.py phone_estimate |
| mobile-enhance.js .delete-estimate-btn | static/js/wdcalculator/mobile-enhance.js:350 |  | frontend/estimate/list/events.ts, frontend/estimate/phone/cart.ts 등 4곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js .edit-estimate-name-btn | static/js/wdcalculator/mobile-enhance.js:351 |  | frontend/estimate/list/events.ts, frontend/estimate/phone/cart.ts 등 3곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js .estimate-display-name-input | static/js/wdcalculator/mobile-enhance.js:352 |  | frontend/estimate/phone/cart.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| mobile-enhance.js .estimate-display-name-save-btn | static/js/wdcalculator/mobile-enhance.js:353 |  | frontend/estimate/list/rename.ts, frontend/estimate/phone/cart.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| mobile-enhance.js .estimate-display-name-cancel-btn | static/js/wdcalculator/mobile-enhance.js:354 |  | frontend/estimate/list/rename.ts, frontend/estimate/phone/cart.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| mobile-enhance.js .card[data-estimate-id] | static/js/wdcalculator/mobile-enhance.js:356 |  | frontend/estimate/phone/cart.ts (openCard) | 장면 estimate_touch.py phone_estimate |
| mobile-enhance.js [class*="col-"] | static/js/wdcalculator/mobile-enhance.js:553, static/js/wdcalculator/mobile-enhance.js:578 |  | frontend/estimate/phone/base-rows.ts (addToolbar) | tests/frontend/estimate/phone/phone.test.ts |
| mobile-enhance.js .mt-2 | static/js/wdcalculator/mobile-enhance.js:609 |  | frontend/estimate/phone/base-rows.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| mobile-enhance.js .wd-seg__btn | static/js/wdcalculator/mobile-enhance.js:744 |  | frontend/estimate/phone/mode-switch.ts | 누르기 estimate_phone, 누르기 estimate_catalog_phone |
| mobile-enhance.js .field, .mb-3, .col-md-5, .base-select-area, .base-component-row | static/js/wdcalculator/mobile-enhance.js:829 |  | frontend/estimate/phone/select-sheet.ts (LABEL_AREA) | tests/frontend/estimate/phone/phone.test.ts |
| mobile-enhance.js select | static/js/wdcalculator/mobile-enhance.js:863, static/js/wdcalculator/mobile-enhance.js:870 |  | frontend/estimate/phone/select-sheet.ts (openFor, startSelectSheet) | tests/frontend/estimate/phone/phone.test.ts |
| multi-add-picker.js #additionalOptionsContainer | static/js/wdcalculator/multi-add-picker.js:190 |  | frontend/estimate/picker/multi-add-sync.ts (LISTS) | tests/frontend/estimate/picker/multi-add.test.ts |
| multi-add-picker.js #notesContainer | static/js/wdcalculator/multi-add-picker.js:190 |  | frontend/estimate/picker/multi-add-sync.ts (LISTS) | tests/frontend/estimate/picker/multi-add.test.ts |
| primary-form.js .base-component-row | static/js/wdcalculator/primary-form.js:776, static/js/wdcalculator/primary-form.js:818, static/js/wdcalculator/primary-form.js:833 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-row-read.ts 등 5곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| primary-form.js .base-add-fee-btn | static/js/wdcalculator/primary-form.js:778 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/tablet/base-row.ts 등 3곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| primary-form.js .base-remove-fee-btn | static/js/wdcalculator/primary-form.js:788 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/tablet/base-row.ts | 누르기 estimate_make, 누르기 estimate_tablet |
| primary-form.js .base-additional-fee-item | static/js/wdcalculator/primary-form.js:789 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-row-read.ts 등 4곳 | 누르기 estimate_make, 누르기 estimate_tablet |
| primary-form.js .base-mode-btn | static/js/wdcalculator/primary-form.js:799 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-row-view.ts 등 3곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| primary-form.js .base-remove-btn | static/js/wdcalculator/primary-form.js:805 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/phone/base-rows.ts 등 3곳 | 누르기 estimate_address, 누르기 estimate_embedded |
| product-settings.js tr | static/js/wdcalculator/product-settings.js:217, static/js/wdcalculator/product-settings.js:1019 |  | frontend/estimate_catalog/products.ts (startProducts), frontend/estimate_catalog/options.ts (startOptions) | tests/frontend/estimate_catalog/products.test.ts, tests/frontend/estimate_catalog/options.test.ts |
| product-settings.js .table-responsive | static/js/wdcalculator/product-settings.js:334, static/js/wdcalculator/product-settings.js:435 |  | frontend/estimate_catalog/notes-list.ts (draw) | tests/frontend/estimate_catalog/notes.test.ts |
| product-settings.js .edit-notes-option-btn | static/js/wdcalculator/product-settings.js:1356 |  | frontend/estimate_catalog/notes.ts | 누르기 estimate_link, 누르기 estimate_catalog_pc |
| product-settings.js .delete-notes-option-btn | static/js/wdcalculator/product-settings.js:1460 |  | frontend/estimate_catalog/notes.ts | 누르기 estimate_link, 누르기 estimate_catalog_pc |
| spec-presets-settings.js .spec-preset-add-btn | static/js/wdcalculator/spec-presets-settings.js:159 |  | frontend/estimate_catalog/spec-presets.ts | 누르기 estimate_link, 누르기 estimate_catalog_pc |
| spec-presets-settings.js .spec-preset-group | static/js/wdcalculator/spec-presets-settings.js:161, static/js/wdcalculator/spec-presets-settings.js:168, static/js/wdcalculator/spec-presets-settings.js:178 |  | frontend/estimate_catalog/spec-presets.ts | 누르기 estimate_link, 누르기 estimate_catalog_pc |
| spec-presets-settings.js .spec-preset-del-btn | static/js/wdcalculator/spec-presets-settings.js:165 |  | frontend/estimate_catalog/spec-presets.ts | 누르기 estimate_link, 누르기 estimate_catalog_pc |
| spec-presets-settings.js .spec-preset-chip | static/js/wdcalculator/spec-presets-settings.js:167 |  | frontend/estimate_catalog/spec-presets.ts | 누르기 estimate_link, 누르기 estimate_catalog_pc |
| spec-presets-settings.js .spec-preset-input | static/js/wdcalculator/spec-presets-settings.js:175 |  | frontend/estimate_catalog/spec-presets.ts | 누르기 estimate_link, 누르기 estimate_catalog_pc |
| tablet-skin.js .wdcalculator-main-column | static/js/wdcalculator/tablet-skin.js:141 |  | frontend/estimate/tablet/frame.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| tablet-skin.js .wdc2-addrow__a | static/js/wdcalculator/tablet-skin.js:1018 |  | frontend/estimate/tablet/tablet.ts (listenToButtons), frontend/estimate/tablet/frame.ts (wdc2-addrow__a) | tests/frontend/estimate/tablet/tablet.test.ts |

## JS 부르는 주소 (20)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js /api/orders/ | static/js/orders/estimate-preview.js:1230 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js /api/channel/push-estimate | static/js/orders/estimate-preview.js:1358 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-lifecycle.js /api/wdcalculator/search-estimates?_t= | static/js/wdcalculator/estimate-lifecycle.js:219 |  | frontend/estimate/saved/sidebar.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| estimate-lifecycle.js /api/wdcalculator/estimate/ | static/js/wdcalculator/estimate-lifecycle.js:374, static/js/wdcalculator/estimate-lifecycle.js:3277 |  | frontend/estimate/saved/from-url.ts, frontend/estimate/saved/sidebar.ts | 누르기 estimate_address, 누르기 estimate_link |
| estimate-lifecycle.js /api/wdcalculator/search-estimates?customer_name= | static/js/wdcalculator/estimate-lifecycle.js:541, static/js/wdcalculator/estimate-lifecycle.js:580 |  | 없앰: 화면에 검색 단추와 결과 칸이 없어 한 번도 돌지 않았다 | 장면 estimate.py find_and_fix |
| estimate-lifecycle.js /api/wdcalculator/save-estimate | static/js/wdcalculator/estimate-lifecycle.js:1970 |  | frontend/estimate/saved/save.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| estimate-lifecycle.js /edit/ | static/js/wdcalculator/estimate-lifecycle.js:3268 |  | frontend/estimate/saved/from-url.ts | 누르기 estimate_address, 화면 estimate_screens |
| estimate-lifecycle.js /api/wdcalculator/match-order | static/js/wdcalculator/estimate-lifecycle.js:3475 |  | frontend/estimate/saved/order-match.ts | 누르기 estimate_link, 답 estimate_write |
| estimate-lifecycle.js /api/wdcalculator/search-orders?customer_name= | static/js/wdcalculator/estimate-lifecycle.js:3512 |  | frontend/estimate/saved/order-match.ts | 누르기 estimate_link, 답 estimate_read |
| mobile-enhance.js /erp/dashboard | static/js/wdcalculator/mobile-enhance.js:37 |  | frontend/estimate/phone/saved-sheet.ts | 누르기 estimate_address, 누르기 estimate_link |
| primary-form.js /api/wdcalculator/products | static/js/wdcalculator/primary-form.js:1411 |  | frontend/estimate/form/products.ts, frontend/estimate_catalog/products.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| product-settings.js /api/wdcalculator/products | static/js/wdcalculator/product-settings.js:136 |  | frontend/estimate/form/products.ts, frontend/estimate_catalog/products.ts | 누르기 estimate_address, 누르기 estimate_embedded |
| product-settings.js /api/wdcalculator/products/${productId} | static/js/wdcalculator/product-settings.js:242 |  | frontend/estimate_catalog/products.ts (PRODUCTS_URL) | tests/frontend/estimate_catalog/products.test.ts |
| product-settings.js /api/wdcalculator/notes/categories | static/js/wdcalculator/product-settings.js:279, static/js/wdcalculator/product-settings.js:1089, static/js/wdcalculator/product-settings.js:1171, static/js/wdcalculator/product-settings.js:1255, static/js/wdcalculator/product-settings.js:1295, static/js/wdcalculator/product-settings.js:1311 |  | frontend/estimate_catalog/notes-form.ts | 누르기 estimate_catalog_pc, 누르기 estimate_catalog_phone |
| product-settings.js /api/wdcalculator/notes/categories/${categoryId}/options/${optionId} | static/js/wdcalculator/product-settings.js:686 |  | frontend/estimate/picker/multi-add-commit.ts, frontend/estimate/picker/multi-add-model.ts 등 6곳 | 누르기 estimate_catalog_pc, 누르기 estimate_catalog_phone |
| product-settings.js /api/wdcalculator/additional-options/categories/${categoryId}/options | static/js/wdcalculator/product-settings.js:772, static/js/wdcalculator/product-settings.js:875 |  | frontend/estimate/picker/multi-add-commit.ts, frontend/estimate/picker/multi-add-model.ts 등 6곳 | 누르기 estimate_catalog_pc, 누르기 estimate_catalog_phone |
| product-settings.js /api/wdcalculator/additional-options/categories | static/js/wdcalculator/product-settings.js:804, static/js/wdcalculator/product-settings.js:903 |  | frontend/estimate_catalog/option-form.ts | 누르기 estimate_address, 누르기 estimate_catalog_pc |
| product-settings.js /api/wdcalculator/additional-options/categories/${categoryId}/options/${optionId} | static/js/wdcalculator/product-settings.js:1037 |  | frontend/estimate/picker/multi-add-commit.ts, frontend/estimate/picker/multi-add-model.ts 등 6곳 | 누르기 estimate_catalog_pc, 누르기 estimate_catalog_phone |
| product-settings.js /api/wdcalculator/notes/categories/${categoryId}/options | static/js/wdcalculator/product-settings.js:1068, static/js/wdcalculator/product-settings.js:1234 |  | frontend/estimate/picker/multi-add-commit.ts, frontend/estimate/picker/multi-add-model.ts 등 6곳 | 누르기 estimate_catalog_pc, 누르기 estimate_catalog_phone |
| spec-presets-settings.js /api/wdcalculator/spec-field-presets | static/js/wdcalculator/spec-presets-settings.js:14 |  | frontend/estimate_catalog/spec-presets.ts | 누르기 estimate_address, 누르기 estimate_catalog_pc |

## JS 붙이는 표지 (26)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js data-est-prev-loading | static/js/orders/estimate-preview.js:188 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js data-est-manual-field | static/js/orders/estimate-preview.js:793 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js data-est-manual-id | static/js/orders/estimate-preview.js:794, static/js/orders/estimate-preview.js:809 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js data-est-delete-manual-id | static/js/orders/estimate-preview.js:819 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js data-est-add-after-index | static/js/orders/estimate-preview.js:843 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js data-est-image-url | static/js/orders/estimate-preview.js:634 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js data-est-filename | static/js/orders/estimate-preview.js:635 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js data-est-save-bound | static/js/orders/estimate-preview.js:638 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| estimate-preview.js data-ch-push-bound | static/js/orders/estimate-preview.js:1421 |  | 뺌: 이 구역의 몫이 아님(주문 구역으로 넘긴다) | 옛 자리 그대로 |
| category-picker.js data-wd-cat-title | static/js/wdcalculator/category-picker.js:383 |  | frontend/estimate/picker/category.ts | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js data-estimate-id | static/js/wdcalculator/estimate-lifecycle.js:90, static/js/wdcalculator/estimate-lifecycle.js:150 |  | frontend/estimate/list/card.ts, frontend/estimate/saved/order-match.ts 등 3곳 | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js data-id | static/js/wdcalculator/estimate-lifecycle.js:143, static/js/wdcalculator/estimate-lifecycle.js:158 |  | frontend/estimate/saved/sidebar-row.ts | 화면 estimate_screens, 누르기 estimate_address |
| estimate-lifecycle.js data-customer-name | static/js/wdcalculator/estimate-lifecycle.js:151 |  | frontend/estimate/saved/sidebar-row.ts | 화면 estimate_screens, 누르기 estimate_address |
| mobile-enhance.js data-esec | static/js/wdcalculator/mobile-enhance.js:166 |  | frontend/estimate/phone/builder.ts | 화면 estimate_screens, 누르기 estimate_phone |
| mobile-enhance.js data-wd-disclosure-ready | static/js/wdcalculator/mobile-enhance.js:937 |  | frontend/estimate/phone/builder.ts | 화면 estimate_screens, 누르기 estimate_phone |
| multi-add-picker.js data-search | static/js/wdcalculator/multi-add-picker.js:324 |  | frontend/estimate/picker/multi-add-view.ts | 누르기 estimate_embedded, 누르기 estimate_make |
| primary-form.js data-note-index | static/js/wdcalculator/primary-form.js:124 |  | frontend/estimate/form/note-row.ts | 화면 estimate_screens, 누르기 estimate_address |
| primary-form.js data-mode | static/js/wdcalculator/primary-form.js:740 |  | frontend/estimate/form/base-row-events.ts, frontend/estimate/form/base-row-view.ts | 화면 estimate_screens, 누르기 estimate_address |
| product-missing.js data-name | static/js/wdcalculator/product-missing.js:43 |  | frontend/estimate_catalog/missing.ts | 누르기 estimate_catalog_pc |
| product-settings-mobile.js data-ps-tab | static/js/wdcalculator/product-settings-mobile.js:95 |  | frontend/estimate_catalog/phone/phone.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js data-ps-panel | static/js/wdcalculator/product-settings-mobile.js:135 |  | frontend/estimate_catalog/phone/cards.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js data-ps-backdrop | static/js/wdcalculator/product-settings-mobile.js:342 |  | frontend/estimate_catalog/phone/sheet.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| product-settings-mobile.js data-ps-sheet | static/js/wdcalculator/product-settings-mobile.js:346 |  | frontend/estimate_catalog/phone/sheet.ts | 화면 estimate_catalog_screens, 누르기 estimate_catalog_phone |
| tablet-skin.js data-price-idx | static/js/wdcalculator/tablet-skin.js:788 |  | frontend/estimate/tablet/base-row.ts | 화면 estimate_screens, 누르기 estimate_tablet |
| wdcalculator-entry.js data-wdcalculator-chunk | static/js/wdcalculator/wdcalculator-entry.js:32 |  | 없앰: 조각 스크립트를 싣던 일. 새 화면은 묶음 하나만 싣는다 | 장면 estimate.py new_estimate |
| wdcalculator-entry.js data-loaded | static/js/wdcalculator/wdcalculator-entry.js:34 |  | 없앰: 조각 스크립트를 싣던 일. 새 화면은 묶음 하나만 싣는다 | 장면 estimate.py new_estimate |

## JS 기억해 두는 값 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| product-settings-mobile.js wdpsMobileTab | static/js/wdcalculator/product-settings-mobile.js:33, static/js/wdcalculator/product-settings-mobile.js:110 |  | frontend/estimate_catalog/phone/tabs.ts (wdpsMobileTab, rememberedTab) | tests/frontend/estimate_catalog/phone.test.ts |

## JS 내보내는 신호 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| wdcalculator-entry.js wdcalculator:chunks-ready | static/js/wdcalculator/wdcalculator-entry.js:67 |  | 없앰: 조각 스크립트를 싣던 일. 새 화면은 묶음 하나만 싣는다 | 장면 estimate.py new_estimate |

## 화면이 넘기는 주소 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| product_settings.html data-url | templates/wdcalculator/product_settings.html | {{ url_for('cs_agent_admin_api.cs_agent_missing_products') }} | templates/estimate_catalog/page.html | 화면 estimate_catalog_screens, 누르기 estimate_link |

## DB 칸 (44)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/erp_estimates.py, foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  | foms/areas/estimate/queries/orders.py, foms/areas/order_estimate/routes/preview.py | 답 estimate_read, 답 estimate_write |
| orders.status | foms/api/erp_estimates.py, foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  | foms/areas/estimate/service/order_payload.py | 답 estimate_read, 누르기 estimate_link |
| orders.created_at | foms/api/erp_estimates.py, foms/api/wdcalculator/blueprint.py |  | foms/areas/estimate/queries/orders.py | 답 estimate_read, 누르기 estimate_link |
| orders.structured_data | foms/api/erp_estimates.py, foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  | foms/areas/estimate/queries/orders.py | 답 estimate_read, 누르기 estimate_link |
| order_estimates.id | foms/api/erp_estimates.py, foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.order_id | foms/api/erp_estimates.py, foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.estimate_number | foms/api/erp_estimates.py, foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.items | foms/api/erp_estimates.py, foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.total_amount | foms/api/erp_estimates.py, foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.payment_info | foms/api/erp_estimates.py, foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.status | foms/api/erp_estimates.py, foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.created_by_user_id | foms/api/erp_estimates.py, foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.created_at | foms/api/erp_estimates.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_events.id | foms/api/erp_estimates.py |  | foms/services/auth/freelancer_orders.py | 답 estimate_read, 답 estimate_write |
| order_events.order_id | foms/api/erp_estimates.py |  | foms/services/auth/freelancer_orders.py | 답 estimate_read, 답 estimate_write |
| order_events.event_type | foms/api/erp_estimates.py |  | foms/services/auth/freelancer_orders.py | 답 estimate_read, 답 estimate_write |
| order_events.payload | foms/api/erp_estimates.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_events.created_by_user_id | foms/api/erp_estimates.py |  | foms/services/auth/freelancer_orders.py | 답 estimate_read, 답 estimate_write |
| order_events.created_at | foms/api/erp_estimates.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| orders.received_date | foms/api/wdcalculator/blueprint.py |  | foms/areas/estimate/service/order_payload.py | 답 estimate_read, 누르기 estimate_link |
| orders.customer_name | foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  | foms/areas/estimate/queries/orders.py | 답 estimate_read, 누르기 estimate_link |
| orders.phone | foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  | foms/areas/estimate/service/order_payload.py, foms/areas/order_estimate/service/from_order.py | 답 estimate_read, 누르기 estimate_link |
| orders.address | foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  | foms/areas/estimate/service/order_payload.py, foms/areas/order_estimate/service/from_order.py | 답 estimate_read, 누르기 estimate_link |
| orders.product | foms/api/wdcalculator/blueprint.py |  | foms/areas/estimate/service/order_payload.py | 답 estimate_read, 누르기 estimate_link |
| orders.notes | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| orders.manager_name | foms/services/estimate_service.py |  | foms/areas/order_estimate/service/from_order.py | 답 order_estimate_read |
| order_estimates.customer_name | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.customer_phone | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.site_address | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.estimate_date | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.construction_date | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.manager_name | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.manager_phone | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.deposit_amount | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.balance_amount | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.notes | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| order_estimates.updated_at | foms/services/estimate_service.py |  | 뺌: 견적서를 따로 저장하는 기능(옮기지 않는다) | 빼기로 하심(2026-12-25) |
| estimate_order_links_v2.id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  | 뺌: 새 화면과 서버는 쓰지 않고 옛 연결 정리 도구만 쓰는 표 | 옛 자리 그대로 |
| estimate_order_links_v2.estimate_id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  | 뺌: 새 화면과 서버는 쓰지 않고 옛 연결 정리 도구만 쓰는 표 | 옛 자리 그대로 |
| estimate_order_links_v2.order_id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  | 뺌: 새 화면과 서버는 쓰지 않고 옛 연결 정리 도구만 쓰는 표 | 옛 자리 그대로 |
| estimate_order_links_v2.source_topology | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  | 뺌: 새 화면과 서버는 쓰지 않고 옛 연결 정리 도구만 쓰는 표 | 옛 자리 그대로 |
| estimate_order_links_v2.source_match_id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  | 뺌: 새 화면과 서버는 쓰지 않고 옛 연결 정리 도구만 쓰는 표 | 옛 자리 그대로 |
| estimate_order_links_v2.backfill_run_id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  | 뺌: 새 화면과 서버는 쓰지 않고 옛 연결 정리 도구만 쓰는 표 | 옛 자리 그대로 |
| estimate_order_links_v2.linked_at | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  | 뺌: 새 화면과 서버는 쓰지 않고 옛 연결 정리 도구만 쓰는 표 | 옛 자리 그대로 |
