# 기능 목록: 견적 계산기

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (31)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /wdcalculator | foms/api/wdcalculator/blueprint.py:482 | |  |  |
| GET /wdcalculator/product-settings | foms/api/wdcalculator/blueprint.py:499 | |  |  |
| GET /api/wdcalculator/products | foms/api/wdcalculator/blueprint.py:571 | |  |  |
| POST /api/wdcalculator/products | foms/api/wdcalculator/blueprint.py:578 | 저장 · 표 security_logs |  |  |
| DELETE /api/wdcalculator/products/<int:product_id> | foms/api/wdcalculator/blueprint.py:603 | 저장 · 표 security_logs |  |  |
| GET /api/wdcalculator/additional-options/categories | foms/api/wdcalculator/blueprint.py:617 | |  |  |
| POST /api/wdcalculator/additional-options/categories | foms/api/wdcalculator/blueprint.py:624 | 저장 · 표 security_logs |  |  |
| DELETE /api/wdcalculator/additional-options/categories/<int:category_id> | foms/api/wdcalculator/blueprint.py:695 | 저장 · 표 security_logs |  |  |
| POST /api/wdcalculator/additional-options/categories/<int:category_id>/options | foms/api/wdcalculator/blueprint.py:709 | 저장 · 표 security_logs |  |  |
| DELETE /api/wdcalculator/additional-options/categories/<int:category_id>/options/<int:option_id> | foms/api/wdcalculator/blueprint.py:749 | 저장 · 표 security_logs |  |  |
| GET /api/wdcalculator/notes/categories | foms/api/wdcalculator/blueprint.py:767 | |  |  |
| POST /api/wdcalculator/notes/categories | foms/api/wdcalculator/blueprint.py:774 | 저장 · 표 security_logs |  |  |
| DELETE /api/wdcalculator/notes/categories/<int:category_id> | foms/api/wdcalculator/blueprint.py:810 | 저장 · 표 security_logs |  |  |
| POST /api/wdcalculator/notes/categories/<int:category_id>/options | foms/api/wdcalculator/blueprint.py:824 | 저장 · 표 security_logs |  |  |
| DELETE /api/wdcalculator/notes/categories/<int:category_id>/options/<int:option_id> | foms/api/wdcalculator/blueprint.py:857 | 저장 · 표 security_logs |  |  |
| GET /api/wdcalculator/spec-field-presets | foms/api/wdcalculator/blueprint.py:894 | |  |  |
| POST /api/wdcalculator/spec-field-presets | foms/api/wdcalculator/blueprint.py:901 | 저장 · 표 security_logs |  |  |
| DELETE /api/wdcalculator/spec-field-presets/<field>/<int:preset_id> | foms/api/wdcalculator/blueprint.py:954 | 저장 · 표 security_logs |  |  |
| POST /api/wdcalculator/save-estimate | foms/api/wdcalculator/blueprint.py:973 | 저장 · 표 order_events, order_freelancer_links, orders, security_logs, system_settings |  |  |
| GET /api/wdcalculator/search-estimates | foms/api/wdcalculator/blueprint.py:1108 | 표 order_freelancer_links, system_settings |  |  |
| DELETE/GET /api/wdcalculator/estimate/<int:estimate_id> | foms/api/wdcalculator/blueprint.py:1132 | 저장 · 표 order_events, order_freelancer_links, orders, security_logs, system_settings |  |  |
| POST /api/wdcalculator/match-order | foms/api/wdcalculator/blueprint.py:1163 | 저장 · 표 order_events, order_freelancer_links, orders, security_logs, system_settings |  |  |
| POST /api/wdcalculator/unmatch-order | foms/api/wdcalculator/blueprint.py:1239 | 저장 · 표 order_events, order_freelancer_links, orders, security_logs, system_settings |  |  |
| GET /api/wdcalculator/order-estimates/<int:order_id> | foms/api/wdcalculator/blueprint.py:1306 | 표 orders |  |  |
| GET /api/wdcalculator/search-orders | foms/api/wdcalculator/blueprint.py:1337 | 표 order_freelancer_links, orders, system_settings |  |  |
| GET /api/orders/<int:order_id>/estimate-preview | foms/api/erp_estimates.py:203 | 저장 · 표 orders |  |  |
| POST /api/orders/<int:order_id>/estimates | foms/api/erp_estimates.py:228 | 저장 · 표 order_assignments, order_estimates, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| GET /api/orders/<int:order_id>/estimates | foms/api/erp_estimates.py:280 | 표 order_estimates, orders |  |  |
| GET /api/estimates/<int:estimate_id> | foms/api/erp_estimates.py:308 | 표 order_estimates, orders |  |  |
| PUT /api/estimates/<int:estimate_id> | foms/api/erp_estimates.py:333 | 저장 · 표 order_assignments, order_estimates, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |
| DELETE /api/estimates/<int:estimate_id> | foms/api/erp_estimates.py:388 | 저장 · 표 order_assignments, order_estimates, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users |  |  |

## 뒤에서 도는 일 (5)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/estimate_service.py, foms/services/orders/estimate_defaults.py |  |  |
| tasks.process_channeltalk_inbound | foms/services/jobs/tasks.py:230 | 닿는 파일 foms/services/estimate_service.py, foms/services/orders/estimate_defaults.py |  |  |
| tasks.run_brain_change_request_task | foms/services/jobs/tasks.py:696 | 닿는 파일 foms/services/wdcalculator/catalog.py, foms/services/wdcalculator/pricing.py |  |  |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/services/wdcalculator/catalog.py, foms/services/wdcalculator/pricing.py |  |  |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/services/wdcalculator/catalog.py, foms/services/wdcalculator/pricing.py |  |  |

## 빌려 쓰는 곳 (77)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/admin/cs_agent.py → catalog.read_catalog | foms/api/admin/cs_agent.py | 상담 AI · AI 직원 |  |  |
| foms/api/erp_order_draft.py → estimate_service._parse_money_amount | foms/api/erp_order_draft.py | 주문 |  |  |
| foms/api/erp_order_draft.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_CUSTOMER | foms/api/erp_order_draft.py | 주문 |  |  |
| foms/api/erp_order_draft.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PHONE | foms/api/erp_order_draft.py | 주문 |  |  |
| foms/api/erp_order_draft.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PRODUCT | foms/api/erp_order_draft.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_CUSTOMER | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PHONE | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/api/erp_orders_structured.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PRODUCT | foms/api/erp_orders_structured.py | 주문 |  |  |
| foms/core/money.py → estimate_service._balance_after_payments | foms/core/money.py | 공용 틀 · 로그인 |  |  |
| foms/core/money.py → estimate_service._overpaid_after_payments | foms/core/money.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → erp_estimates.erp_estimates_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → wdcalculator.wdcalculator_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/services/brain/catalog_plan.py → pricing.product_brand | foms/services/brain/catalog_plan.py | 회사 지식 |  |  |
| foms/services/brain/external.py → catalog.Catalog | foms/services/brain/external.py | 회사 지식 |  |  |
| foms/services/brain/external.py → catalog.read_catalog | foms/services/brain/external.py | 회사 지식 |  |  |
| foms/services/brain/external.py → pricing.find_product | foms/services/brain/external.py | 회사 지식 |  |  |
| foms/services/channel_measure_message.py → estimate_service._extract_free_input_text | foms/services/channel_measure_message.py | 채널톡 |  |  |
| foms/services/construction_dashboard_display.py → estimate_service.build_measurement_manager_phone_map | foms/services/construction_dashboard_display.py | 시공 |  |  |
| foms/services/cs_agent/quote_brain.py → catalog.Catalog | foms/services/cs_agent/quote_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/quote_calc.py → catalog.Catalog | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_calc.py → pricing.BRAND_HAUD | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_calc.py → pricing.PRICING_TYPES | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_calc.py → pricing.find_product | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_calc.py → pricing.option_rows | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_check.py → catalog.Catalog | foms/services/cs_agent/quote_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_check.py → catalog.read_catalog | foms/services/cs_agent/quote_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_rules.py → pricing.compute_estimate | foms/services/cs_agent/quote_rules.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_rules.py → pricing.js_number | foms/services/cs_agent/quote_rules.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_rules.py → pricing.won | foms/services/cs_agent/quote_rules.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_step.py → catalog.Catalog | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_step.py → catalog.read_catalog | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/erp_display.py → estimate_service._extract_discount_amount | foms/services/erp_display.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_display.py → estimate_service._extract_free_input_amount | foms/services/erp_display.py | 공용 틀 · 로그인 |  |  |
| foms/services/erp_mobile_order_display.py → estimate_service._balance_after_payments | foms/services/erp_mobile_order_display.py | 주문 |  |  |
| foms/services/erp_mobile_order_display.py → estimate_service._extract_deposit_amount | foms/services/erp_mobile_order_display.py | 주문 |  |  |
| foms/services/erp_mobile_order_display.py → estimate_service._extract_discount_amount | foms/services/erp_mobile_order_display.py | 주문 |  |  |
| foms/services/erp_mobile_order_display.py → estimate_service._extract_free_input_amount | foms/services/erp_mobile_order_display.py | 주문 |  |  |
| foms/services/erp_mobile_order_display.py → estimate_service._overpaid_after_payments | foms/services/erp_mobile_order_display.py | 주문 |  |  |
| foms/services/erp_mobile_order_display.py → estimate_service.build_measurement_manager_phone_map | foms/services/erp_mobile_order_display.py | 주문 |  |  |
| foms/services/erp_mobile_order_display.py → estimate_service.resolve_manager_phone_from_map | foms/services/erp_mobile_order_display.py | 주문 |  |  |
| foms/services/erp_mobile_order_display.py → estimate_service.resolve_manager_phone_from_measurement_settings | foms/services/erp_mobile_order_display.py | 주문 |  |  |
| foms/services/order_payment_sync.py → estimate_service._extract_discount_amount | foms/services/order_payment_sync.py | 주문 |  |  |
| foms/services/order_payment_sync.py → estimate_service._extract_free_input_amount | foms/services/order_payment_sync.py | 주문 |  |  |
| foms/services/order_payment_sync.py → estimate_service._extract_free_input_text | foms/services/order_payment_sync.py | 주문 |  |  |
| foms/services/order_share.py → estimate_service.extract_estimate_data_from_order | foms/services/order_share.py | 파일 · 공유 링크 |  |  |
| foms/services/order_share.py → estimate_defaults.resolve_estimate_company_info | foms/services/order_share.py | 파일 · 공유 링크 |  |  |
| foms/services/order_share.py → estimate_defaults.resolve_estimate_payment_info | foms/services/order_share.py | 파일 · 공유 링크 |  |  |
| foms/services/orders/audit_wdc_link_cleanup.py → audit_estimate_order_links._pos_int | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 |  |  |
| foms/services/orders/audit_wdc_link_cleanup.py → audit_estimate_order_links.audit_estimate_order_links | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 |  |  |
| foms/services/orders/audit_wdc_link_cleanup.py → estimate_order_link_runtime.TOPOLOGY_SAME | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 |  |  |
| foms/services/orders/audit_wdc_link_cleanup.py → estimate_order_link_runtime.TOPOLOGY_SEPARATE | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 |  |  |
| foms/services/orders/audit_wdc_link_cleanup.py → estimate_order_link_runtime.resolve_rollout | foms/services/orders/audit_wdc_link_cleanup.py | 관리자 · 기록 |  |  |
| foms/services/orders/balance_due.py → estimate_service._extract_discount_amount | foms/services/orders/balance_due.py | 주문 |  |  |
| foms/services/orders/balance_due.py → estimate_service._extract_free_input_amount | foms/services/orders/balance_due.py | 주문 |  |  |
| foms/services/orders/dashboard_dto.py → estimate_service.build_measurement_manager_phone_map | foms/services/orders/dashboard_dto.py | 현황판 · 검색 |  |  |
| foms/services/orders/structured_form_projection.py → estimate_service._extract_discount_amount | foms/services/orders/structured_form_projection.py | 주문 |  |  |
| foms/services/orders/structured_form_projection.py → estimate_service._extract_free_input_amount | foms/services/orders/structured_form_projection.py | 주문 |  |  |
| foms/services/production_dashboard_display.py → estimate_service.build_measurement_manager_phone_map | foms/services/production_dashboard_display.py | 생산 |  |  |
| foms/services/sales_commission/calc.py → estimate_service._extract_discount_amount | foms/services/sales_commission/calc.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/calc.py → estimate_service._extract_free_input_amount | foms/services/sales_commission/calc.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/statement_detail.py → estimate_service._extract_discount_amount | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/statement_detail.py → estimate_service._extract_free_input_amount | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/statement_detail.py → estimate_service._extract_free_input_text | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 |  |  |
| foms/services/sales_commission/statement_detail.py → estimate_service._format_spec_rows | foms/services/sales_commission/statement_detail.py | 수당 · 시공비 |  |  |
| foms/services/settlement_aggregation.py → estimate_service._balance_after_payments | foms/services/settlement_aggregation.py | 정산 |  |  |
| foms/services/settlement_aggregation.py → estimate_service._overpaid_after_payments | foms/services/settlement_aggregation.py | 정산 |  |  |
| foms/services/settlement_rows.py → estimate_service._balance_after_payments | foms/services/settlement_rows.py | 정산 |  |  |
| foms/services/settlement_rows.py → estimate_service._overpaid_after_payments | foms/services/settlement_rows.py | 정산 |  |  |
| foms/web/cs/completion_dashboard.py → estimate_service._balance_after_payments | foms/web/cs/completion_dashboard.py | 완료 |  |  |
| foms/web/cs/completion_dashboard.py → estimate_service._overpaid_after_payments | foms/web/cs/completion_dashboard.py | 완료 |  |  |
| foms/web/orders/history.py → estimate_service._balance_after_payments | foms/web/orders/history.py | 현황판 · 검색 |  |  |
| foms/web/orders/history.py → estimate_service._overpaid_after_payments | foms/web/orders/history.py | 현황판 · 검색 |  |  |
| foms/web/orders/listing.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_CUSTOMER | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/orders/listing.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PHONE | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/orders/listing.py → estimate_defaults.ERP_DRAFT_PLACEHOLDER_PRODUCT | foms/web/orders/listing.py | 주문 |  |  |
| foms/web/partner/__init__.py → blueprint.load_products | foms/web/partner/__init__.py | 협력사 |  |  |
| foms/web/shipment/phone_sheet.py → estimate_service.build_measurement_manager_phone_map | foms/web/shipment/phone_sheet.py | 출고 |  |  |

## 빌려 쓰는 화면 파일 (20)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/share.py → templates/orders/share_estimate_view.html | foms/api/share.py | 파일 · 공유 링크 |  |  |
| static/js/foms/wizard.js → static/js/orders/estimate-preview.js | static/js/foms/wizard.js | 도면 |  |  |
| static/js/foms/wizard.js → static/js/wdcalculator/spec-width-eval.js | static/js/foms/wizard.js | 도면 |  |  |
| templates/cs/partner_option_fill.html → static/css/wdcalculator/category-picker.css | templates/cs/partner_option_fill.html | 협력사 |  |  |
| templates/cs/partner_option_fill.html → static/css/wdcalculator/multi-add-picker.css | templates/cs/partner_option_fill.html | 협력사 |  |  |
| templates/cs/partner_statement_edit.html → static/css/wdcalculator/category-picker.css | templates/cs/partner_statement_edit.html | 협력사 |  |  |
| templates/cs/partner_statement_edit.html → static/css/wdcalculator/multi-add-picker.css | templates/cs/partner_statement_edit.html | 협력사 |  |  |
| templates/drawing/partials/workbench_detail_body.html → static/css/wdcalculator/multi-add-picker.css | templates/drawing/partials/workbench_detail_body.html | 도면 |  |  |
| templates/orders/partials/edit_order_body.html → templates/orders/partials/estimate_pane.html | templates/orders/partials/edit_order_body.html | 주문 |  |  |
| templates/orders/partials/erp_order_js.html → static/css/wdcalculator/category-picker.css | templates/orders/partials/erp_order_js.html | 주문 |  |  |
| templates/orders/partials/erp_order_js.html → static/css/wdcalculator/multi-add-picker.css | templates/orders/partials/erp_order_js.html | 주문 |  |  |
| templates/orders/partials/erp_order_js.html → static/js/orders/estimate-preview.js | templates/orders/partials/erp_order_js.html | 주문 |  |  |
| templates/orders/partials/erp_order_js.html → static/js/orders/estimate-table-columns.js | templates/orders/partials/erp_order_js.html | 주문 |  |  |
| templates/orders/partials/erp_order_tab.html → templates/orders/partials/estimate_pane.html | templates/orders/partials/erp_order_tab.html | 주문 |  |  |
| templates/orders/share_bundle_view.html → templates/orders/partials/share_estimate_body.html | templates/orders/share_bundle_view.html | 파일 · 공유 링크 |  |  |
| templates/orders/wizard/wizard_shell.html → static/js/wdcalculator/spec-width-eval.js | templates/orders/wizard/wizard_shell.html | 도면 |  |  |
| templates/partner/new_order.html → static/css/wdcalculator/category-picker.css | templates/partner/new_order.html | 협력사 |  |  |
| templates/partner/new_order.html → static/css/wdcalculator/multi-add-picker.css | templates/partner/new_order.html | 협력사 |  |  |
| templates/partner/order_detail.html → static/css/wdcalculator/category-picker.css | templates/partner/order_detail.html | 협력사 |  |  |
| templates/partner/order_detail.html → static/css/wdcalculator/multi-add-picker.css | templates/partner/order_detail.html | 협력사 |  |  |

## 화면 요소 (218)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js <tr> data-est-manual-id | static/js/orders/estimate-preview.js:807 |  |  |  |
| estimate-preview.js <button> data-est-delete-manual-id 수동 행 삭제 | static/js/orders/estimate-preview.js:816 |  |  |  |
| estimate-preview.js <button> data-est-add-after-index 수동 행 추가 | static/js/orders/estimate-preview.js:840 |  |  |  |
| estimate-preview.js <input> class= | static/js/orders/estimate-preview.js:972 |  |  |  |
| estimate-preview.js <a> class= | static/js/orders/estimate-preview.js:1471 |  |  |  |
| estimate-preview.js <input> id | static/js/orders/estimate-preview.js:1514 |  |  |  |
| category-picker.js <select> class= (.base-product-select / .category-option | static/js/wdcalculator/category-picker.js:7 |  |  |  |
| category-picker.js <select> class= 는 OS 피커라 카테고리 접기가 불가 → 커스텀 컴포넌트 필요. */ ( | static/js/wdcalculator/category-picker.js:13 |  |  |  |
| category-picker.js <input> class= | static/js/wdcalculator/category-picker.js:105 |  |  |  |
| category-picker.js <button> class=wd-cat-opt | static/js/wdcalculator/category-picker.js:118 |  |  |  |
| category-picker.js <div> class=wd-cat-panel | static/js/wdcalculator/category-picker.js:132 |  |  |  |
| category-picker.js <button> aria-label=닫기 \u2715 | static/js/wdcalculator/category-picker.js:141 |  |  |  |
| category-picker.js <button> class=wd-cat-group__head | static/js/wdcalculator/category-picker.js:261 |  |  |  |
| category-picker.js <button> data-wd-cat-title | static/js/wdcalculator/category-picker.js:380 |  |  |  |
| estimate-lifecycle.js <button> id=savedEstimatesCollapseBtn 접기 | static/js/wdcalculator/estimate-lifecycle.js:294 | type=button |  |  |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdSafe} | static/js/wdcalculator/estimate-lifecycle.js:510, static/js/wdcalculator/estimate-lifecycle.js:513 |  |  |  |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdStr} 이름 수정 | static/js/wdcalculator/estimate-lifecycle.js:957 |  |  |  |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdStr} 수정 | static/js/wdcalculator/estimate-lifecycle.js:960 |  |  |  |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdStr} 복사 | static/js/wdcalculator/estimate-lifecycle.js:963 |  |  |  |
| estimate-lifecycle.js <button> data-estimate-id=${estimateIdStr} 삭제 | static/js/wdcalculator/estimate-lifecycle.js:966 |  |  |  |
| estimate-lifecycle.js <button> data-bs-dismiss=modal | static/js/wdcalculator/estimate-lifecycle.js:3419 | type=button |  |  |
| estimate-lifecycle.js <button> data-estimate-id= + escapeHtml(estimateId) + ' + '\n | static/js/wdcalculator/estimate-lifecycle.js:3424 | type=button |  |  |
| estimate-lifecycle.js <button> class= | static/js/wdcalculator/estimate-lifecycle.js:30 |  |  |  |
| estimate-lifecycle.js <div> data-estimate-id | static/js/wdcalculator/estimate-lifecycle.js:88 |  |  |  |
| estimate-lifecycle.js <div> data-id | static/js/wdcalculator/estimate-lifecycle.js:135 |  |  |  |
| estimate-lifecycle.js <button> id=resetEstimateBtn | static/js/wdcalculator/estimate-lifecycle.js:1679 |  |  |  |
| estimate-lifecycle.js <textarea> class=form-control wd-name-modal__input estimate-display-name-input | static/js/wdcalculator/estimate-lifecycle.js:2437 |  |  |  |
| estimate-lifecycle.js <button> class=btn btn-outline-secondary estimate-display-name-cancel-btn 취소 | static/js/wdcalculator/estimate-lifecycle.js:2441 |  |  |  |
| estimate-lifecycle.js <button> class=btn btn-primary estimate-display-name-save-btn 저장 | static/js/wdcalculator/estimate-lifecycle.js:2443 |  |  |  |
| estimate-lifecycle.js <a> id=backToOrderBtn | static/js/wdcalculator/estimate-lifecycle.js:3265 |  |  |  |
| estimate-lifecycle.js <input> class= | static/js/wdcalculator/estimate-lifecycle.js:3326 |  |  |  |
| mobile-enhance.js <button> data-wd-back ‹ | static/js/wdcalculator/mobile-enhance.js:28 | type=button |  |  |
| mobile-enhance.js <button> data-wd-saved 🗂 | static/js/wdcalculator/mobile-enhance.js:31 | type=button |  |  |
| mobile-enhance.js <a> data-wd-settings ⚙ | static/js/wdcalculator/mobile-enhance.js:32 |  |  |  |
| mobile-enhance.js <button> data-wd-close ✕ | static/js/wdcalculator/mobile-enhance.js:60 | type=button |  |  |
| mobile-enhance.js <button> data-wd-eclose ✕ | static/js/wdcalculator/mobile-enhance.js:143 | type=button |  |  |
| mobile-enhance.js <summary> class= ⚙ 할인 · 배송 설정 | static/js/wdcalculator/mobile-enhance.js:200 |  |  |  |
| mobile-enhance.js <button> data-wd-save 💾 | static/js/wdcalculator/mobile-enhance.js:259 | type=button |  |  |
| mobile-enhance.js <button> data-wd-new ＋ 새 견적 만들기 | static/js/wdcalculator/mobile-enhance.js:260 | type=button |  |  |
| mobile-enhance.js <button> data-wd-edone 완료 | static/js/wdcalculator/mobile-enhance.js:264 | type=button |  |  |
| mobile-enhance.js <button> data-seg=select 불러오기 | static/js/wdcalculator/mobile-enhance.js:717 | type=button |  |  |
| mobile-enhance.js <button> data-seg=input 직접 | static/js/wdcalculator/mobile-enhance.js:718 | type=button |  |  |
| mobile-enhance.js <select> class= 는 데이터 소스로 유지(호스트 change 위임·계약 보존). 모바일에서 | static/js/wdcalculator/mobile-enhance.js:791 |  |  |  |
| mobile-enhance.js <button> data-wd-selclose ✕ | static/js/wdcalculator/mobile-enhance.js:815 | type=button |  |  |
| mobile-enhance.js <div> data-esec | static/js/wdcalculator/mobile-enhance.js:164 |  |  |  |
| mobile-enhance.js <div> aria-label=방식 방식 | static/js/wdcalculator/mobile-enhance.js:558 |  |  |  |
| mobile-enhance.js <button> class=wd-bc-summary | static/js/wdcalculator/mobile-enhance.js:592 |  |  |  |
| mobile-enhance.js <input> class= | static/js/wdcalculator/mobile-enhance.js:699, static/js/wdcalculator/mobile-enhance.js:785 |  |  |  |
| mobile-enhance.js <button> class=wd-selsheet__opt | static/js/wdcalculator/mobile-enhance.js:842 |  |  |  |
| multi-add-picker.js <input> class= | static/js/wdcalculator/multi-add-picker.js:194, static/js/wdcalculator/multi-add-picker.js:272, static/js/wdcalculator/multi-add-picker.js:447 |  |  |  |
| multi-add-picker.js <div> class=wd-madd-panel | static/js/wdcalculator/multi-add-picker.js:248 |  |  |  |
| multi-add-picker.js <button> aria-label=닫기 ✕ | static/js/wdcalculator/multi-add-picker.js:257 |  |  |  |
| multi-add-picker.js <input> class=wd-madd-search-input | static/js/wdcalculator/multi-add-picker.js:268 |  |  |  |
| multi-add-picker.js <button> class=wd-madd-btn wd-madd-btn--ghost 직접입력 행 | static/js/wdcalculator/multi-add-picker.js:282 |  |  |  |
| multi-add-picker.js <button> class=wd-madd-btn wd-madd-btn--primary | static/js/wdcalculator/multi-add-picker.js:290 |  |  |  |
| multi-add-picker.js <label> data-search | static/js/wdcalculator/multi-add-picker.js:322 |  |  |  |
| multi-add-picker.js <input> class=wd-madd-opt__cb | static/js/wdcalculator/multi-add-picker.js:326 |  |  |  |
| multi-add-picker.js <button> class=wd-madd-group__head | static/js/wdcalculator/multi-add-picker.js:376 |  |  |  |
| pricing-core.js <input> class= | static/js/wdcalculator/pricing-core.js:986, static/js/wdcalculator/pricing-core.js:1017 |  |  |  |
| primary-form.js <button> data-note-index=${index} ${finalIsSelect ? | static/js/wdcalculator/primary-form.js:128 | type=button |  |  |
| primary-form.js <select> data-note-index=${index} ${createNotesSelectOptions()} | static/js/wdcalculator/primary-form.js:131 |  |  |  |
| primary-form.js <textarea> data-note-index=${index} | static/js/wdcalculator/primary-form.js:134 |  |  |  |
| primary-form.js <button> data-note-index=${index} 삭제 | static/js/wdcalculator/primary-form.js:135 | type=button |  |  |
| primary-form.js <select> aria-label=방식 \n | static/js/wdcalculator/primary-form.js:493 |  |  |  |
| primary-form.js <button> data-mode=select 제품선택 | static/js/wdcalculator/primary-form.js:499 | type=button |  |  |
| primary-form.js <button> data-mode=manual 커스텀 | static/js/wdcalculator/primary-form.js:501 | type=button |  |  |
| primary-form.js <button> data-mode=direct 직접 | static/js/wdcalculator/primary-form.js:503 | type=button |  |  |
| primary-form.js <select> class=form-select form-select-sm base-product-select \n ' + getProductsOptionsHtml() + '\n | static/js/wdcalculator/primary-form.js:507 |  |  |  |
| primary-form.js <input> class=form-control form-control-sm base-manual-name \n | static/js/wdcalculator/primary-form.js:511 | type=text |  |  |
| primary-form.js <select> class=form-select form-select-sm base-manual-pricing-type \n | static/js/wdcalculator/primary-form.js:513 |  |  |  |
| primary-form.js <input> class=form-control form-control-sm base-manual-price30 \n | static/js/wdcalculator/primary-form.js:519 | type=text |  |  |
| primary-form.js <input> class=form-control form-control-sm base-manual-price1 \n | static/js/wdcalculator/primary-form.js:523 | type=text |  |  |
| primary-form.js <input> class=form-control form-control-sm base-manual-price1m \n | static/js/wdcalculator/primary-form.js:527 | type=text |  |  |
| primary-form.js <input> class=form-control form-control-sm base-width-input \n | static/js/wdcalculator/primary-form.js:531 | type=text |  |  |
| primary-form.js <button> class=btn btn-sm btn-outline-danger base-remove-btn \n | static/js/wdcalculator/primary-form.js:533 | type=button |  |  |
| primary-form.js <input> class=form-control form-control-sm base-additional-fee-name \n | static/js/wdcalculator/primary-form.js:537 | type=text |  |  |
| primary-form.js <input> class=form-control form-control-sm base-additional-fee-amount \n | static/js/wdcalculator/primary-form.js:539 | type=text |  |  |
| primary-form.js <button> class=btn btn-sm btn-outline-danger base-remove-fee-btn \n | static/js/wdcalculator/primary-form.js:541 | type=button |  |  |
| primary-form.js <button> class=btn btn-sm btn-outline-primary base-add-fee-btn \n | static/js/wdcalculator/primary-form.js:545 | type=button |  |  |
| primary-form.js <input> class=form-control form-control-sm base-additional-fee-name ' + " | static/js/wdcalculator/primary-form.js:695 | type=text |  |  |
| primary-form.js <input> class=form-control form-control-sm base-additional-fee-amount ' + " | static/js/wdcalculator/primary-form.js:698 | type=text |  |  |
| primary-form.js <button> class=btn btn-sm btn-outline-danger base-remove-fee-btn ' + ' | static/js/wdcalculator/primary-form.js:701 | type=button |  |  |
| primary-form.js <button> data-toggle-direct-input \n | static/js/wdcalculator/primary-form.js:1069 | type=button |  |  |
| primary-form.js <select> data-category-option-select \n ' + getAllOptionsHtml() + '\n | static/js/wdcalculator/primary-form.js:1069 |  |  |  |
| primary-form.js <input> data-option-name \n | static/js/wdcalculator/primary-form.js:1071 | type=text |  |  |
| primary-form.js <input> data-option-price \n | static/js/wdcalculator/primary-form.js:1073 | type=text |  |  |
| primary-form.js <input> data-option-quantity \n | static/js/wdcalculator/primary-form.js:1075 | type=number |  |  |
| primary-form.js <button> class=btn btn-sm btn-outline-danger remove-option-btn w-100 \n | static/js/wdcalculator/primary-form.js:1077 | type=button |  |  |
| primary-form.js <div> id | static/js/wdcalculator/primary-form.js:121 |  |  |  |
| primary-form.js <input> class= | static/js/wdcalculator/primary-form.js:188, static/js/wdcalculator/primary-form.js:870, static/js/wdcalculator/primary-form.js:1147, static/js/wdcalculator/primary-form.js:1165, static/js/wdcalculator/primary-form.js:1170, static/js/wdcalculator/primary-form.js:1173 |  |  |  |
| primary-form.js <select> class= | static/js/wdcalculator/primary-form.js:214, static/js/wdcalculator/primary-form.js:356 |  |  |  |
| product-missing.js <button> class=btn btn-sm btn-primary 계산기에 넣기 | static/js/wdcalculator/product-missing.js:39 |  |  |  |
| product-settings-mobile.js <form> class= 을 bottom sheet로 relocate(노드 이동 → ID/subm | static/js/wdcalculator/product-settings-mobile.js:8 |  |  |  |
| product-settings-mobile.js <button> data-ps-back ‹ | static/js/wdcalculator/product-settings-mobile.js:70 | type=button |  |  |
| product-settings-mobile.js <a> data-ps-calc 🧮 | static/js/wdcalculator/product-settings-mobile.js:72 |  |  |  |
| product-settings-mobile.js <button> data-ps-add | static/js/wdcalculator/product-settings-mobile.js:88 | type=button |  |  |
| product-settings-mobile.js <button> data-ps-edit-product= + pr.id + ✏ | static/js/wdcalculator/product-settings-mobile.js:196 | type=button |  |  |
| product-settings-mobile.js <button> data-ps-del-product= + pr.id + 🗑 | static/js/wdcalculator/product-settings-mobile.js:197 | type=button |  |  |
| product-settings-mobile.js <button> data-ps-edit-option ✏ | static/js/wdcalculator/product-settings-mobile.js:243 | type=button |  |  |
| product-settings-mobile.js <button> data-ps-del-option 🗑 | static/js/wdcalculator/product-settings-mobile.js:244 | type=button |  |  |
| product-settings-mobile.js <button> data-ps-edit-note ✏ | static/js/wdcalculator/product-settings-mobile.js:304 | type=button |  |  |
| product-settings-mobile.js <button> data-ps-del-note 🗑 | static/js/wdcalculator/product-settings-mobile.js:305 | type=button |  |  |
| product-settings-mobile.js <form> class= 노드를 그대로 이동(ID·submit 핸들러 유지) ---- */ fun | static/js/wdcalculator/product-settings-mobile.js:336 |  |  |  |
| product-settings-mobile.js <button> data-ps-sheet-close ✕ | static/js/wdcalculator/product-settings-mobile.js:351 | type=button |  |  |
| product-settings-mobile.js <button> data-ps-tab | static/js/wdcalculator/product-settings-mobile.js:92 |  |  |  |
| product-settings-mobile.js <div> data-ps-panel | static/js/wdcalculator/product-settings-mobile.js:133 |  |  |  |
| product-settings-mobile.js <div> data-ps-backdrop | static/js/wdcalculator/product-settings-mobile.js:340 |  |  |  |
| product-settings-mobile.js <div> data-ps-sheet | static/js/wdcalculator/product-settings-mobile.js:344 |  |  |  |
| product-settings.js <button> data-category-id=${category.id} 수정 | static/js/wdcalculator/product-settings.js:414 |  |  |  |
| product-settings.js <button> data-category-id=${category.id} 삭제 | static/js/wdcalculator/product-settings.js:417 |  |  |  |
| product-settings.js <input> class= | static/js/wdcalculator/product-settings.js:30 |  |  |  |
| shared.js <input> class= | static/js/wdcalculator/shared.js:160 |  |  |  |
| spec-presets-settings.js <button> aria-label=삭제 삭제 | static/js/wdcalculator/spec-presets-settings.js:60 | type=button |  |  |
| tablet-skin.js <button> class=wdc2-topbar__search ' + ' | static/js/wdcalculator/tablet-skin.js:200 | type=button |  |  |
| tablet-skin.js <button> data-add=base ＋ 구성 추가 | static/js/wdcalculator/tablet-skin.js:221 | type=button |  |  |
| tablet-skin.js <button> data-add=mine ✎ CUSTOM 추가 | static/js/wdcalculator/tablet-skin.js:222 | type=button |  |  |
| tablet-skin.js <button> data-add=opt ＋ 옵션 추가 | static/js/wdcalculator/tablet-skin.js:230 | type=button |  |  |
| tablet-skin.js <button> data-add=note ＋ 비고 추가 | static/js/wdcalculator/tablet-skin.js:238 | type=button |  |  |
| tablet-skin.js <button> data-add-estimate 진행 견적에 추가 | static/js/wdcalculator/tablet-skin.js:275 | type=button |  |  |
| tablet-skin.js <button> data-reset 새 견적 | static/js/wdcalculator/tablet-skin.js:309 | type=button |  |  |
| tablet-skin.js <button> data-save 전체 저장 | static/js/wdcalculator/tablet-skin.js:310 | type=button |  |  |
| tablet-skin.js <button> aria-label=닫기 ✕ | static/js/wdcalculator/tablet-skin.js:338, static/js/wdcalculator/tablet-skin.js:352 | type=button |  |  |
| tablet-skin.js <input> class= | static/js/wdcalculator/tablet-skin.js:75, static/js/wdcalculator/tablet-skin.js:612, static/js/wdcalculator/tablet-skin.js:636, static/js/wdcalculator/tablet-skin.js:644, static/js/wdcalculator/tablet-skin.js:683, static/js/wdcalculator/tablet-skin.js:740, static/js/wdcalculator/tablet-skin.js:748, static/js/wdcalculator/tablet-skin.js:767, static/js/wdcalculator/tablet-skin.js:909, static/js/wdcalculator/tablet-skin.js:986, static/js/wdcalculator/tablet-skin.js:1255, static/js/wdcalculator/tablet-skin.js:1256 |  |  |  |
| tablet-skin.js <button> class=wdc2-sheetpicker__opt | static/js/wdcalculator/tablet-skin.js:372, static/js/wdcalculator/tablet-skin.js:475 |  |  |  |
| tablet-skin.js <button> class=wdc2-psheet__tab is-active 선택 | static/js/wdcalculator/tablet-skin.js:459 |  |  |  |
| tablet-skin.js <button> class=wdc2-psheet__tab CUSTOM | static/js/wdcalculator/tablet-skin.js:462 |  |  |  |
| tablet-skin.js <button> class=wdc2-psheet__tab 직접입력 | static/js/wdcalculator/tablet-skin.js:465 |  |  |  |
| tablet-skin.js <input> class=wdc2-psheet__in | static/js/wdcalculator/tablet-skin.js:502, static/js/wdcalculator/tablet-skin.js:505 |  |  |  |
| tablet-skin.js <button> class=wdc2-psheet__addbtn 추가 | static/js/wdcalculator/tablet-skin.js:509 |  |  |  |
| tablet-skin.js <button> class=wdc2-ddrop | static/js/wdcalculator/tablet-skin.js:592 |  |  |  |
| tablet-skin.js <input> class=wdc2-dinput | static/js/wdcalculator/tablet-skin.js:607 |  |  |  |
| tablet-skin.js <input> class=wdc2-subfee__nm | static/js/wdcalculator/tablet-skin.js:632 |  |  |  |
| tablet-skin.js <input> class=wdc2-subfee__amt | static/js/wdcalculator/tablet-skin.js:639 |  |  |  |
| tablet-skin.js <button> aria-label=직접입력 삭제 ✕ | static/js/wdcalculator/tablet-skin.js:648 |  |  |  |
| tablet-skin.js <button> class=wdc2-addfee__btn | static/js/wdcalculator/tablet-skin.js:663 |  |  |  |
| tablet-skin.js <textarea> class=wdc2-win | static/js/wdcalculator/tablet-skin.js:679 |  |  |  |
| tablet-skin.js <select> class=wdc2-modesel__select | static/js/wdcalculator/tablet-skin.js:710 |  |  |  |
| tablet-skin.js <input> class=wdc2-directcell__nm | static/js/wdcalculator/tablet-skin.js:736 |  |  |  |
| tablet-skin.js <input> class=wdc2-directcell__amt | static/js/wdcalculator/tablet-skin.js:743 |  |  |  |
| tablet-skin.js <input> class=wdc2-dname | static/js/wdcalculator/tablet-skin.js:763 |  |  |  |
| tablet-skin.js <button> class=wdc2-prodbtn | static/js/wdcalculator/tablet-skin.js:775 |  |  |  |
| tablet-skin.js <span> data-price-idx | static/js/wdcalculator/tablet-skin.js:787 |  |  |  |
| tablet-skin.js <button> aria-label=구성 행 삭제 ✕ | static/js/wdcalculator/tablet-skin.js:793 |  |  |  |
| tablet-skin.js <button> class=wdc2-obadge | static/js/wdcalculator/tablet-skin.js:860, static/js/wdcalculator/tablet-skin.js:955 |  |  |  |
| tablet-skin.js <input> class=wdc2-oamt | static/js/wdcalculator/tablet-skin.js:870, static/js/wdcalculator/tablet-skin.js:897 |  |  |  |
| tablet-skin.js <button> class=wdc2-optbtn | static/js/wdcalculator/tablet-skin.js:872, static/js/wdcalculator/tablet-skin.js:966 |  |  |  |
| tablet-skin.js <input> class=wdc2-optname | static/js/wdcalculator/tablet-skin.js:893, static/js/wdcalculator/tablet-skin.js:982 |  |  |  |
| tablet-skin.js <button> aria-label=옵션 삭제 ✕ | static/js/wdcalculator/tablet-skin.js:914 |  |  |  |
| tablet-skin.js <button> aria-label=비고 삭제 ✕ | static/js/wdcalculator/tablet-skin.js:992 |  |  |  |
| tablet-skin.js <button> aria-label=이름 수정 이름 수정 | static/js/wdcalculator/tablet-skin.js:1178 |  |  |  |
| tablet-skin.js <button> class=wdc2-qcard__act 수정 | static/js/wdcalculator/tablet-skin.js:1215 |  |  |  |
| tablet-skin.js <button> class=wdc2-qcard__act wdc2-qcard__act--danger 삭제 | static/js/wdcalculator/tablet-skin.js:1222 |  |  |  |
| estimate_pane.html <button> id=btn-est-reset-column-widths 계약 내용 테이블 컬럼 폭을 기본값으로 초기화 | templates/orders/partials/estimate_pane.html:592 | type=button |  |  |
| estimate_pane.html <button> id=btn-est-channel-push 견적서 채널톡 전송 | templates/orders/partials/estimate_pane.html:598 | type=button |  |  |
| estimate_pane.html <button> id=btn-est-export 견적서 이미지 저장 | templates/orders/partials/estimate_pane.html:603 | type=button |  |  |
| estimate_pane.html <div> id=est-mobile-preview 견적서 크게 보기 | templates/orders/partials/estimate_pane.html:622 |  |  |  |
| estimate_pane.html <button> data-bs-dismiss=modal 닫기 | templates/orders/partials/estimate_pane.html:803 | type=button |  |  |
| estimate_pane.html <button> id=btn-est-preview-save | templates/orders/partials/estimate_pane.html:813 | type=button |  |  |
| estimate_pane.html <button> data-bs-dismiss=modal | templates/orders/partials/estimate_pane.html:816 | type=button |  |  |
| share_estimate_body.html <button> data-share-copy 복사 | templates/orders/partials/share_estimate_body.html:162 | type=button |  |  |
| share_estimate_body.html <button> data-share-contract-save | templates/orders/partials/share_estimate_body.html:218 | type=button |  |  |
| share_estimate_body.html <button> data-share-print 인쇄 | templates/orders/partials/share_estimate_body.html:222 | type=button |  |  |
| wdcalculator_body.html <button> id=refreshEstimatesBtn 새로고침 | templates/wdcalculator/partials/wdcalculator_body.html:13 |  |  |  |
| wdcalculator_body.html <button> id=wdEmbeddedSavedClose 닫기 | templates/wdcalculator/partials/wdcalculator_body.html:17 | type=button |  |  |
| wdcalculator_body.html <input> id=sidebarSearchInput 고객명, 금액(1,417,280), 제품명, 견적ID로 검색 | templates/wdcalculator/partials/wdcalculator_body.html:26 | type=text |  |  |
| wdcalculator_body.html <button> id=sidebarSearchBtn | templates/wdcalculator/partials/wdcalculator_body.html:27 | type=button |  |  |
| wdcalculator_body.html <button> id=wdEmbeddedSavedToggle | templates/wdcalculator/partials/wdcalculator_body.html:60 | type=button |  |  |
| wdcalculator_body.html <a> href={{ url_for('wdcalculator.wdcalculator_product_settings') }} | templates/wdcalculator/partials/wdcalculator_body.html:66 |  |  |  |
| wdcalculator_body.html <input> id=customerName | templates/wdcalculator/partials/wdcalculator_body.html:85 | type=text |  |  |
| wdcalculator_body.html <button> id=addBaseComponentBtn | templates/wdcalculator/partials/wdcalculator_body.html:95 | type=button |  |  |
| wdcalculator_body.html <button> id=addOptionBtn | templates/wdcalculator/partials/wdcalculator_body.html:126 | type=button |  |  |
| wdcalculator_body.html <button> id=btnAddNote | templates/wdcalculator/partials/wdcalculator_body.html:137 | type=button |  |  |
| wdcalculator_body.html <button> id=addEstimateBtn | templates/wdcalculator/partials/wdcalculator_body.html:201 | type=button |  |  |
| wdcalculator_body.html <button> id=saveEstimateBtn | templates/wdcalculator/partials/wdcalculator_body.html:204 | type=button |  |  |
| wdcalculator_body.html <input> id=wdUnitPriceMetaToggle | templates/wdcalculator/partials/wdcalculator_body.html:219 | type=checkbox |  |  |
| wdcalculator_body.html <input> id=globalCouponValue | templates/wdcalculator/partials/wdcalculator_body.html:246 | type=text |  |  |
| wdcalculator_body.html <input> id=shippingCost | templates/wdcalculator/partials/wdcalculator_body.html:268 | type=text |  |  |
| wdcalculator_body.html <input> id=shippingIncluded | templates/wdcalculator/partials/wdcalculator_body.html:275 | type=checkbox |  |  |
| product_settings.html <a> href={{ url_for('wdcalculator.wdcalculator') }} | templates/wdcalculator/product_settings.html:142 |  |  |  |
| product_settings.html <form> id=productForm | templates/wdcalculator/product_settings.html:184 |  |  |  |
| product_settings.html <input> id=productId | templates/wdcalculator/product_settings.html:185 | type=hidden |  |  |
| product_settings.html <input> id=productName | templates/wdcalculator/product_settings.html:190 | type=text |  |  |
| product_settings.html <input> id=productCategory | templates/wdcalculator/product_settings.html:194 | type=text |  |  |
| product_settings.html <select> id=pricingType | templates/wdcalculator/product_settings.html:202 |  |  |  |
| product_settings.html <select> id=productBrand | templates/wdcalculator/product_settings.html:214 |  |  |  |
| product_settings.html <select> id=productQuoteRule | templates/wdcalculator/product_settings.html:223 |  |  |  |
| product_settings.html <input> id=productQuoteMin | templates/wdcalculator/product_settings.html:237 | type=text |  |  |
| product_settings.html <input> id=price1m | templates/wdcalculator/product_settings.html:246 | type=text |  |  |
| product_settings.html <input> id=price30cm | templates/wdcalculator/product_settings.html:254 | type=text |  |  |
| product_settings.html <input> id=price1cm | templates/wdcalculator/product_settings.html:258 | type=text |  |  |
| product_settings.html <select> id=couponType | templates/wdcalculator/product_settings.html:266 |  |  |  |
| product_settings.html <input> id=couponValue | templates/wdcalculator/product_settings.html:273 | type=text |  |  |
| product_settings.html <button> class=btn btn-primary | templates/wdcalculator/product_settings.html:278 | type=submit |  |  |
| product_settings.html <button> id=resetFormBtn | templates/wdcalculator/product_settings.html:281 | type=button |  |  |
| product_settings.html <button> data-product-id={{ product.id }} 수정 | templates/wdcalculator/product_settings.html:353 |  |  |  |
| product_settings.html <button> data-product-id={{ product.id }} 삭제 | templates/wdcalculator/product_settings.html:356 |  |  |  |
| product_settings.html <form> id=additionalOptionForm | templates/wdcalculator/product_settings.html:396 |  |  |  |
| product_settings.html <input> id=additionalOptionId | templates/wdcalculator/product_settings.html:397 | type=hidden |  |  |
| product_settings.html <input> id=additionalOptionCategoryId | templates/wdcalculator/product_settings.html:398 | type=hidden |  |  |
| product_settings.html <input> id=additionalOptionCategoryName | templates/wdcalculator/product_settings.html:403 | type=text |  |  |
| product_settings.html <input> id=additionalOptionName | templates/wdcalculator/product_settings.html:408 | type=text |  |  |
| product_settings.html <input> id=additionalOptionPrice | templates/wdcalculator/product_settings.html:413 | type=text |  |  |
| product_settings.html <button> class=btn btn-success | templates/wdcalculator/product_settings.html:418 | type=submit |  |  |
| product_settings.html <button> id=resetAdditionalOptionFormBtn | templates/wdcalculator/product_settings.html:421 | type=button |  |  |
| product_settings.html <button> data-category-id={{ category.id }} 수정 | templates/wdcalculator/product_settings.html:454, templates/wdcalculator/product_settings.html:559 |  |  |  |
| product_settings.html <button> data-category-id={{ category.id }} 삭제 | templates/wdcalculator/product_settings.html:457, templates/wdcalculator/product_settings.html:562 |  |  |  |
| product_settings.html <form> id=notesCategoryForm | templates/wdcalculator/product_settings.html:501 |  |  |  |
| product_settings.html <input> id=notesCategoryId | templates/wdcalculator/product_settings.html:502 | type=hidden |  |  |
| product_settings.html <input> id=notesCategoryCategoryId | templates/wdcalculator/product_settings.html:503 | type=hidden |  |  |
| product_settings.html <input> id=notesCategoryName | templates/wdcalculator/product_settings.html:508 | type=text |  |  |
| product_settings.html <input> id=notesOptionName | templates/wdcalculator/product_settings.html:513 | type=text |  |  |
| product_settings.html <button> class=btn btn-warning flex-grow-1 | templates/wdcalculator/product_settings.html:519 | type=submit |  |  |
| product_settings.html <button> id=resetNotesCategoryFormBtn | templates/wdcalculator/product_settings.html:522 | type=button |  |  |
| product_settings.html <input> aria-label=색상 프리셋 추가 색상 프리셋 추가 | templates/wdcalculator/product_settings.html:609 | type=text |  |  |
| product_settings.html <button> class=btn btn-outline-primary spec-preset-add-btn | templates/wdcalculator/product_settings.html:610, templates/wdcalculator/product_settings.html:618, templates/wdcalculator/product_settings.html:626 | type=button |  |  |
| product_settings.html <input> aria-label=손잡이 프리셋 추가 손잡이 프리셋 추가 | templates/wdcalculator/product_settings.html:617 | type=text |  |  |
| product_settings.html <input> aria-label=기타 프리셋 추가 기타 프리셋 추가 | templates/wdcalculator/product_settings.html:625 | type=text |  |  |
| product_settings.html <button> data-bs-dismiss=toast Close | templates/wdcalculator/product_settings.html:642 | type=button |  |  |

## JS 듣는 움직임 (65)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js load | static/js/orders/estimate-preview.js:405 |  |  |  |
| estimate-preview.js error | static/js/orders/estimate-preview.js:406 |  |  |  |
| estimate-preview.js click | static/js/orders/estimate-preview.js:639, static/js/orders/estimate-preview.js:679, static/js/orders/estimate-preview.js:959, static/js/orders/estimate-preview.js:1422, static/js/orders/estimate-preview.js:1431 |  |  |  |
| estimate-preview.js keydown | static/js/orders/estimate-preview.js:682 |  |  |  |
| estimate-preview.js change | static/js/orders/estimate-preview.js:696 |  |  |  |
| estimate-preview.js input | static/js/orders/estimate-preview.js:972, static/js/orders/estimate-preview.js:1514 |  |  |  |
| estimate-preview.js shown.bs.tab | static/js/orders/estimate-preview.js:1526 |  |  |  |
| estimate-preview.js DOMContentLoaded | static/js/orders/estimate-preview.js:1567 |  |  |  |
| estimate-table-columns.js resize | static/js/orders/estimate-table-columns.js:177, static/js/orders/estimate-table-columns.js:324 |  |  |  |
| estimate-table-columns.js click | static/js/orders/estimate-table-columns.js:243 |  |  |  |
| estimate-table-columns.js DOMContentLoaded | static/js/orders/estimate-table-columns.js:317 |  |  |  |
| category-picker.js click | static/js/wdcalculator/category-picker.js:122, static/js/wdcalculator/category-picker.js:130, static/js/wdcalculator/category-picker.js:146, static/js/wdcalculator/category-picker.js:283, static/js/wdcalculator/category-picker.js:390 |  |  |  |
| category-picker.js resize | static/js/wdcalculator/category-picker.js:167 |  |  |  |
| category-picker.js keydown | static/js/wdcalculator/category-picker.js:173 |  |  |  |
| category-picker.js scroll | static/js/wdcalculator/category-picker.js:206 |  |  |  |
| category-picker.js change | static/js/wdcalculator/category-picker.js:394 |  |  |  |
| category-picker.js DOMContentLoaded | static/js/wdcalculator/category-picker.js:437 |  |  |  |
| embedded-shell.js DOMContentLoaded | static/js/wdcalculator/embedded-shell.js:11 |  |  |  |
| embedded-shell.js click | static/js/wdcalculator/embedded-shell.js:43, static/js/wdcalculator/embedded-shell.js:49, static/js/wdcalculator/embedded-shell.js:55, static/js/wdcalculator/embedded-shell.js:66 |  |  |  |
| embedded-shell.js keydown | static/js/wdcalculator/embedded-shell.js:60 |  |  |  |
| estimate-lifecycle.js click | static/js/wdcalculator/estimate-lifecycle.js:173, static/js/wdcalculator/estimate-lifecycle.js:186, static/js/wdcalculator/estimate-lifecycle.js:298, static/js/wdcalculator/estimate-lifecycle.js:395, static/js/wdcalculator/estimate-lifecycle.js:410, static/js/wdcalculator/estimate-lifecycle.js:565, static/js/wdcalculator/estimate-lifecycle.js:607, static/js/wdcalculator/estimate-lifecycle.js:2016, static/js/wdcalculator/estimate-lifecycle.js:2229, static/js/wdcalculator/estimate-lifecycle.js:2249, static/js/wdcalculator/estimate-lifecycle.js:2466, static/js/wdcalculator/estimate-lifecycle.js:2472, static/js/wdcalculator/estimate-lifecycle.js:2478, static/js/wdcalculator/estimate-lifecycle.js:2633, static/js/wdcalculator/estimate-lifecycle.js:3465, static/js/wdcalculator/estimate-lifecycle.js:3546 |  |  |  |
| estimate-lifecycle.js keydown | static/js/wdcalculator/estimate-lifecycle.js:401, static/js/wdcalculator/estimate-lifecycle.js:2484 |  |  |  |
| estimate-lifecycle.js message | static/js/wdcalculator/estimate-lifecycle.js:3339 |  |  |  |
| layout-sync-wiring.js resize | static/js/wdcalculator/layout-sync-wiring.js:25 |  |  |  |
| layout-sync-wiring.js load | static/js/wdcalculator/layout-sync-wiring.js:26 |  |  |  |
| mobile-enhance.js DOMContentLoaded | static/js/wdcalculator/mobile-enhance.js:14 |  |  |  |
| mobile-enhance.js click | static/js/wdcalculator/mobile-enhance.js:35, static/js/wdcalculator/mobile-enhance.js:44, static/js/wdcalculator/mobile-enhance.js:66, static/js/wdcalculator/mobile-enhance.js:67, static/js/wdcalculator/mobile-enhance.js:71, static/js/wdcalculator/mobile-enhance.js:209, static/js/wdcalculator/mobile-enhance.js:266, static/js/wdcalculator/mobile-enhance.js:270, static/js/wdcalculator/mobile-enhance.js:275, static/js/wdcalculator/mobile-enhance.js:347, static/js/wdcalculator/mobile-enhance.js:601, static/js/wdcalculator/mobile-enhance.js:743, static/js/wdcalculator/mobile-enhance.js:819, static/js/wdcalculator/mobile-enhance.js:820, static/js/wdcalculator/mobile-enhance.js:846, static/js/wdcalculator/mobile-enhance.js:946 |  |  |  |
| mobile-enhance.js input | static/js/wdcalculator/mobile-enhance.js:699, static/js/wdcalculator/mobile-enhance.js:785 |  |  |  |
| mobile-enhance.js change | static/js/wdcalculator/mobile-enhance.js:700, static/js/wdcalculator/mobile-enhance.js:754, static/js/wdcalculator/mobile-enhance.js:786, static/js/wdcalculator/mobile-enhance.js:978 |  |  |  |
| mobile-enhance.js mousedown | static/js/wdcalculator/mobile-enhance.js:862 |  |  |  |
| mobile-enhance.js keydown | static/js/wdcalculator/mobile-enhance.js:869, static/js/wdcalculator/mobile-enhance.js:947 |  |  |  |
| multi-add-picker.js input | static/js/wdcalculator/multi-add-picker.js:194, static/js/wdcalculator/multi-add-picker.js:272 |  |  |  |
| multi-add-picker.js change | static/js/wdcalculator/multi-add-picker.js:195, static/js/wdcalculator/multi-add-picker.js:339 |  |  |  |
| multi-add-picker.js click | static/js/wdcalculator/multi-add-picker.js:246, static/js/wdcalculator/multi-add-picker.js:262, static/js/wdcalculator/multi-add-picker.js:286, static/js/wdcalculator/multi-add-picker.js:293, static/js/wdcalculator/multi-add-picker.js:393 |  |  |  |
| multi-add-picker.js keydown | static/js/wdcalculator/multi-add-picker.js:313 |  |  |  |
| multi-add-picker.js DOMContentLoaded | static/js/wdcalculator/multi-add-picker.js:523 |  |  |  |
| pricing-core.js input | static/js/wdcalculator/pricing-core.js:986, static/js/wdcalculator/pricing-core.js:1017 |  |  |  |
| pricing-core.js change | static/js/wdcalculator/pricing-core.js:991, static/js/wdcalculator/pricing-core.js:1003, static/js/wdcalculator/pricing-core.js:1030 |  |  |  |
| pricing-core.js blur | static/js/wdcalculator/pricing-core.js:1041 |  |  |  |
| primary-form.js click | static/js/wdcalculator/primary-form.js:160, static/js/wdcalculator/primary-form.js:169, static/js/wdcalculator/primary-form.js:350, static/js/wdcalculator/primary-form.js:866, static/js/wdcalculator/primary-form.js:869, static/js/wdcalculator/primary-form.js:1127, static/js/wdcalculator/primary-form.js:1176, static/js/wdcalculator/primary-form.js:1307, static/js/wdcalculator/primary-form.js:1345 |  |  |  |
| primary-form.js change | static/js/wdcalculator/primary-form.js:178, static/js/wdcalculator/primary-form.js:871, static/js/wdcalculator/primary-form.js:1106, static/js/wdcalculator/primary-form.js:1510 |  |  |  |
| primary-form.js input | static/js/wdcalculator/primary-form.js:188, static/js/wdcalculator/primary-form.js:870, static/js/wdcalculator/primary-form.js:1147, static/js/wdcalculator/primary-form.js:1165, static/js/wdcalculator/primary-form.js:1170, static/js/wdcalculator/primary-form.js:1173 |  |  |  |
| primary-form.js blur | static/js/wdcalculator/primary-form.js:195, static/js/wdcalculator/primary-form.js:1159 |  |  |  |
| product-missing.js click | static/js/wdcalculator/product-missing.js:44 |  |  |  |
| product-missing.js DOMContentLoaded | static/js/wdcalculator/product-missing.js:67 |  |  |  |
| product-settings-mobile.js DOMContentLoaded | static/js/wdcalculator/product-settings-mobile.js:17 |  |  |  |
| product-settings-mobile.js click | static/js/wdcalculator/product-settings-mobile.js:74, static/js/wdcalculator/product-settings-mobile.js:97, static/js/wdcalculator/product-settings-mobile.js:102, static/js/wdcalculator/product-settings-mobile.js:201, static/js/wdcalculator/product-settings-mobile.js:204, static/js/wdcalculator/product-settings-mobile.js:256, static/js/wdcalculator/product-settings-mobile.js:262, static/js/wdcalculator/product-settings-mobile.js:324, static/js/wdcalculator/product-settings-mobile.js:329, static/js/wdcalculator/product-settings-mobile.js:356, static/js/wdcalculator/product-settings-mobile.js:359 |  |  |  |
| product-settings-mobile.js change | static/js/wdcalculator/product-settings-mobile.js:412 |  |  |  |
| product-settings.js DOMContentLoaded | static/js/wdcalculator/product-settings.js:4 |  |  |  |
| product-settings.js input | static/js/wdcalculator/product-settings.js:30 |  |  |  |
| product-settings.js change | static/js/wdcalculator/product-settings.js:59, static/js/wdcalculator/product-settings.js:91 |  |  |  |
| product-settings.js submit | static/js/wdcalculator/product-settings.js:95, static/js/wdcalculator/product-settings.js:721, static/js/wdcalculator/product-settings.js:1121 |  |  |  |
| product-settings.js click | static/js/wdcalculator/product-settings.js:160, static/js/wdcalculator/product-settings.js:176, static/js/wdcalculator/product-settings.js:212, static/js/wdcalculator/product-settings.js:455, static/js/wdcalculator/product-settings.js:461, static/js/wdcalculator/product-settings.js:929, static/js/wdcalculator/product-settings.js:939, static/js/wdcalculator/product-settings.js:997, static/js/wdcalculator/product-settings.js:1345, static/js/wdcalculator/product-settings.js:1354 |  |  |  |
| shared.js input | static/js/wdcalculator/shared.js:160 |  |  |  |
| spec-presets-settings.js DOMContentLoaded | static/js/wdcalculator/spec-presets-settings.js:18 |  |  |  |
| spec-presets-settings.js click | static/js/wdcalculator/spec-presets-settings.js:158 |  |  |  |
| spec-presets-settings.js keydown | static/js/wdcalculator/spec-presets-settings.js:173 |  |  |  |
| tablet-skin.js DOMContentLoaded | static/js/wdcalculator/tablet-skin.js:61 |  |  |  |
| tablet-skin.js click | static/js/wdcalculator/tablet-skin.js:385, static/js/wdcalculator/tablet-skin.js:395, static/js/wdcalculator/tablet-skin.js:396, static/js/wdcalculator/tablet-skin.js:488, static/js/wdcalculator/tablet-skin.js:512, static/js/wdcalculator/tablet-skin.js:532, static/js/wdcalculator/tablet-skin.js:533, static/js/wdcalculator/tablet-skin.js:534, static/js/wdcalculator/tablet-skin.js:596, static/js/wdcalculator/tablet-skin.js:652, static/js/wdcalculator/tablet-skin.js:666, static/js/wdcalculator/tablet-skin.js:779, static/js/wdcalculator/tablet-skin.js:797, static/js/wdcalculator/tablet-skin.js:863, static/js/wdcalculator/tablet-skin.js:876, static/js/wdcalculator/tablet-skin.js:918, static/js/wdcalculator/tablet-skin.js:958, static/js/wdcalculator/tablet-skin.js:970, static/js/wdcalculator/tablet-skin.js:996, static/js/wdcalculator/tablet-skin.js:1017, static/js/wdcalculator/tablet-skin.js:1182, static/js/wdcalculator/tablet-skin.js:1218, static/js/wdcalculator/tablet-skin.js:1225, static/js/wdcalculator/tablet-skin.js:1264, static/js/wdcalculator/tablet-skin.js:1270, static/js/wdcalculator/tablet-skin.js:1276, static/js/wdcalculator/tablet-skin.js:1292, static/js/wdcalculator/tablet-skin.js:1296, static/js/wdcalculator/tablet-skin.js:1299 |  |  |  |
| tablet-skin.js input | static/js/wdcalculator/tablet-skin.js:612, static/js/wdcalculator/tablet-skin.js:636, static/js/wdcalculator/tablet-skin.js:644, static/js/wdcalculator/tablet-skin.js:683, static/js/wdcalculator/tablet-skin.js:740, static/js/wdcalculator/tablet-skin.js:748, static/js/wdcalculator/tablet-skin.js:767, static/js/wdcalculator/tablet-skin.js:897, static/js/wdcalculator/tablet-skin.js:909, static/js/wdcalculator/tablet-skin.js:986, static/js/wdcalculator/tablet-skin.js:1255, static/js/wdcalculator/tablet-skin.js:1256 |  |  |  |
| tablet-skin.js keydown | static/js/wdcalculator/tablet-skin.js:688 |  |  |  |
| tablet-skin.js change | static/js/wdcalculator/tablet-skin.js:722, static/js/wdcalculator/tablet-skin.js:1257, static/js/wdcalculator/tablet-skin.js:1260, static/js/wdcalculator/tablet-skin.js:1359 |  |  |  |
| unsaved-exit-guard.js beforeunload | static/js/wdcalculator/unsaved-exit-guard.js:36 |  |  |  |
| wdcalculator-entry.js load | static/js/wdcalculator/wdcalculator-entry.js:33 |  |  |  |
| wdcalculator-entry.js error | static/js/wdcalculator/wdcalculator-entry.js:37 |  |  |  |

## JS 누르는 자리 (48)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js [data-est-add-after-index] | static/js/orders/estimate-preview.js:960 |  |  |  |
| estimate-preview.js [data-est-delete-manual-id] | static/js/orders/estimate-preview.js:966 |  |  |  |
| estimate-preview.js [data-est-manual-field][data-est-manual-id] | static/js/orders/estimate-preview.js:974 |  |  |  |
| embedded-shell.js .load-estimate-btn | static/js/wdcalculator/embedded-shell.js:67 |  |  |  |
| estimate-lifecycle.js .load-estimate-btn | static/js/wdcalculator/estimate-lifecycle.js:571 |  |  |  |
| estimate-lifecycle.js .card | static/js/wdcalculator/estimate-lifecycle.js:2420 |  |  |  |
| estimate-lifecycle.js .edit-estimate-btn | static/js/wdcalculator/estimate-lifecycle.js:2577 |  |  |  |
| estimate-lifecycle.js .edit-estimate-name-btn | static/js/wdcalculator/estimate-lifecycle.js:2585 |  |  |  |
| estimate-lifecycle.js .copy-estimate-btn | static/js/wdcalculator/estimate-lifecycle.js:2607 |  |  |  |
| estimate-lifecycle.js .delete-estimate-btn | static/js/wdcalculator/estimate-lifecycle.js:2615 |  |  |  |
| estimate-lifecycle.js .card[data-estimate-id] | static/js/wdcalculator/estimate-lifecycle.js:2623 |  |  |  |
| estimate-lifecycle.js button | static/js/wdcalculator/estimate-lifecycle.js:2624 |  |  |  |
| estimate-lifecycle.js .match-order-btn | static/js/wdcalculator/estimate-lifecycle.js:3505 |  |  |  |
| mobile-enhance.js .load-estimate-btn | static/js/wdcalculator/mobile-enhance.js:74 |  |  |  |
| mobile-enhance.js .saved-estimate-row | static/js/wdcalculator/mobile-enhance.js:76 |  |  |  |
| mobile-enhance.js .mb-3 | static/js/wdcalculator/mobile-enhance.js:160, static/js/wdcalculator/mobile-enhance.js:496 |  |  |  |
| mobile-enhance.js .col-12 | static/js/wdcalculator/mobile-enhance.js:206, static/js/wdcalculator/mobile-enhance.js:207 |  |  |  |
| mobile-enhance.js #estimatesListContainer > .row > [class*='col-'] | static/js/wdcalculator/mobile-enhance.js:235 |  |  |  |
| mobile-enhance.js .delete-estimate-btn | static/js/wdcalculator/mobile-enhance.js:350 |  |  |  |
| mobile-enhance.js .edit-estimate-name-btn | static/js/wdcalculator/mobile-enhance.js:351 |  |  |  |
| mobile-enhance.js .estimate-display-name-input | static/js/wdcalculator/mobile-enhance.js:352 |  |  |  |
| mobile-enhance.js .estimate-display-name-save-btn | static/js/wdcalculator/mobile-enhance.js:353 |  |  |  |
| mobile-enhance.js .estimate-display-name-cancel-btn | static/js/wdcalculator/mobile-enhance.js:354 |  |  |  |
| mobile-enhance.js .card[data-estimate-id] | static/js/wdcalculator/mobile-enhance.js:356 |  |  |  |
| mobile-enhance.js [class*="col-"] | static/js/wdcalculator/mobile-enhance.js:553, static/js/wdcalculator/mobile-enhance.js:578 |  |  |  |
| mobile-enhance.js .mt-2 | static/js/wdcalculator/mobile-enhance.js:609 |  |  |  |
| mobile-enhance.js .wd-seg__btn | static/js/wdcalculator/mobile-enhance.js:744 |  |  |  |
| mobile-enhance.js .field, .mb-3, .col-md-5, .base-select-area, .base-component-row | static/js/wdcalculator/mobile-enhance.js:829 |  |  |  |
| mobile-enhance.js select | static/js/wdcalculator/mobile-enhance.js:863, static/js/wdcalculator/mobile-enhance.js:870 |  |  |  |
| multi-add-picker.js #additionalOptionsContainer | static/js/wdcalculator/multi-add-picker.js:190 |  |  |  |
| multi-add-picker.js #notesContainer | static/js/wdcalculator/multi-add-picker.js:190 |  |  |  |
| primary-form.js .base-component-row | static/js/wdcalculator/primary-form.js:776, static/js/wdcalculator/primary-form.js:818, static/js/wdcalculator/primary-form.js:833 |  |  |  |
| primary-form.js .base-add-fee-btn | static/js/wdcalculator/primary-form.js:778 |  |  |  |
| primary-form.js .base-remove-fee-btn | static/js/wdcalculator/primary-form.js:788 |  |  |  |
| primary-form.js .base-additional-fee-item | static/js/wdcalculator/primary-form.js:789 |  |  |  |
| primary-form.js .base-mode-btn | static/js/wdcalculator/primary-form.js:799 |  |  |  |
| primary-form.js .base-remove-btn | static/js/wdcalculator/primary-form.js:805 |  |  |  |
| product-settings.js tr | static/js/wdcalculator/product-settings.js:217, static/js/wdcalculator/product-settings.js:1019 |  |  |  |
| product-settings.js .table-responsive | static/js/wdcalculator/product-settings.js:334, static/js/wdcalculator/product-settings.js:435 |  |  |  |
| product-settings.js .edit-notes-option-btn | static/js/wdcalculator/product-settings.js:1356 |  |  |  |
| product-settings.js .delete-notes-option-btn | static/js/wdcalculator/product-settings.js:1460 |  |  |  |
| spec-presets-settings.js .spec-preset-add-btn | static/js/wdcalculator/spec-presets-settings.js:159 |  |  |  |
| spec-presets-settings.js .spec-preset-group | static/js/wdcalculator/spec-presets-settings.js:161, static/js/wdcalculator/spec-presets-settings.js:168, static/js/wdcalculator/spec-presets-settings.js:178 |  |  |  |
| spec-presets-settings.js .spec-preset-del-btn | static/js/wdcalculator/spec-presets-settings.js:165 |  |  |  |
| spec-presets-settings.js .spec-preset-chip | static/js/wdcalculator/spec-presets-settings.js:167 |  |  |  |
| spec-presets-settings.js .spec-preset-input | static/js/wdcalculator/spec-presets-settings.js:175 |  |  |  |
| tablet-skin.js .wdcalculator-main-column | static/js/wdcalculator/tablet-skin.js:141 |  |  |  |
| tablet-skin.js .wdc2-addrow__a | static/js/wdcalculator/tablet-skin.js:1018 |  |  |  |

## JS 부르는 주소 (20)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js /api/orders/ | static/js/orders/estimate-preview.js:1230 |  |  |  |
| estimate-preview.js /api/channel/push-estimate | static/js/orders/estimate-preview.js:1358 |  |  |  |
| estimate-lifecycle.js /api/wdcalculator/search-estimates?_t= | static/js/wdcalculator/estimate-lifecycle.js:219 |  |  |  |
| estimate-lifecycle.js /api/wdcalculator/estimate/ | static/js/wdcalculator/estimate-lifecycle.js:374, static/js/wdcalculator/estimate-lifecycle.js:3277 |  |  |  |
| estimate-lifecycle.js /api/wdcalculator/search-estimates?customer_name= | static/js/wdcalculator/estimate-lifecycle.js:541, static/js/wdcalculator/estimate-lifecycle.js:580 |  |  |  |
| estimate-lifecycle.js /api/wdcalculator/save-estimate | static/js/wdcalculator/estimate-lifecycle.js:1970 |  |  |  |
| estimate-lifecycle.js /edit/ | static/js/wdcalculator/estimate-lifecycle.js:3268 |  |  |  |
| estimate-lifecycle.js /api/wdcalculator/match-order | static/js/wdcalculator/estimate-lifecycle.js:3475 |  |  |  |
| estimate-lifecycle.js /api/wdcalculator/search-orders?customer_name= | static/js/wdcalculator/estimate-lifecycle.js:3512 |  |  |  |
| mobile-enhance.js /erp/dashboard | static/js/wdcalculator/mobile-enhance.js:37 |  |  |  |
| primary-form.js /api/wdcalculator/products | static/js/wdcalculator/primary-form.js:1411 |  |  |  |
| product-settings.js /api/wdcalculator/products | static/js/wdcalculator/product-settings.js:136 |  |  |  |
| product-settings.js /api/wdcalculator/products/${productId} | static/js/wdcalculator/product-settings.js:242 |  |  |  |
| product-settings.js /api/wdcalculator/notes/categories | static/js/wdcalculator/product-settings.js:279, static/js/wdcalculator/product-settings.js:1089, static/js/wdcalculator/product-settings.js:1171, static/js/wdcalculator/product-settings.js:1255, static/js/wdcalculator/product-settings.js:1295, static/js/wdcalculator/product-settings.js:1311 |  |  |  |
| product-settings.js /api/wdcalculator/notes/categories/${categoryId}/options/${optionId} | static/js/wdcalculator/product-settings.js:686 |  |  |  |
| product-settings.js /api/wdcalculator/additional-options/categories/${categoryId}/options | static/js/wdcalculator/product-settings.js:772, static/js/wdcalculator/product-settings.js:875 |  |  |  |
| product-settings.js /api/wdcalculator/additional-options/categories | static/js/wdcalculator/product-settings.js:804, static/js/wdcalculator/product-settings.js:903 |  |  |  |
| product-settings.js /api/wdcalculator/additional-options/categories/${categoryId}/options/${optionId} | static/js/wdcalculator/product-settings.js:1037 |  |  |  |
| product-settings.js /api/wdcalculator/notes/categories/${categoryId}/options | static/js/wdcalculator/product-settings.js:1068, static/js/wdcalculator/product-settings.js:1234 |  |  |  |
| spec-presets-settings.js /api/wdcalculator/spec-field-presets | static/js/wdcalculator/spec-presets-settings.js:14 |  |  |  |

## JS 붙이는 표지 (26)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| estimate-preview.js data-est-prev-loading | static/js/orders/estimate-preview.js:188 |  |  |  |
| estimate-preview.js data-est-manual-field | static/js/orders/estimate-preview.js:793 |  |  |  |
| estimate-preview.js data-est-manual-id | static/js/orders/estimate-preview.js:794, static/js/orders/estimate-preview.js:809 |  |  |  |
| estimate-preview.js data-est-delete-manual-id | static/js/orders/estimate-preview.js:819 |  |  |  |
| estimate-preview.js data-est-add-after-index | static/js/orders/estimate-preview.js:843 |  |  |  |
| estimate-preview.js data-est-image-url | static/js/orders/estimate-preview.js:634 |  |  |  |
| estimate-preview.js data-est-filename | static/js/orders/estimate-preview.js:635 |  |  |  |
| estimate-preview.js data-est-save-bound | static/js/orders/estimate-preview.js:638 |  |  |  |
| estimate-preview.js data-ch-push-bound | static/js/orders/estimate-preview.js:1421 |  |  |  |
| category-picker.js data-wd-cat-title | static/js/wdcalculator/category-picker.js:383 |  |  |  |
| estimate-lifecycle.js data-estimate-id | static/js/wdcalculator/estimate-lifecycle.js:90, static/js/wdcalculator/estimate-lifecycle.js:150 |  |  |  |
| estimate-lifecycle.js data-id | static/js/wdcalculator/estimate-lifecycle.js:143, static/js/wdcalculator/estimate-lifecycle.js:158 |  |  |  |
| estimate-lifecycle.js data-customer-name | static/js/wdcalculator/estimate-lifecycle.js:151 |  |  |  |
| mobile-enhance.js data-esec | static/js/wdcalculator/mobile-enhance.js:166 |  |  |  |
| mobile-enhance.js data-wd-disclosure-ready | static/js/wdcalculator/mobile-enhance.js:937 |  |  |  |
| multi-add-picker.js data-search | static/js/wdcalculator/multi-add-picker.js:324 |  |  |  |
| primary-form.js data-note-index | static/js/wdcalculator/primary-form.js:124 |  |  |  |
| primary-form.js data-mode | static/js/wdcalculator/primary-form.js:740 |  |  |  |
| product-missing.js data-name | static/js/wdcalculator/product-missing.js:43 |  |  |  |
| product-settings-mobile.js data-ps-tab | static/js/wdcalculator/product-settings-mobile.js:95 |  |  |  |
| product-settings-mobile.js data-ps-panel | static/js/wdcalculator/product-settings-mobile.js:135 |  |  |  |
| product-settings-mobile.js data-ps-backdrop | static/js/wdcalculator/product-settings-mobile.js:342 |  |  |  |
| product-settings-mobile.js data-ps-sheet | static/js/wdcalculator/product-settings-mobile.js:346 |  |  |  |
| tablet-skin.js data-price-idx | static/js/wdcalculator/tablet-skin.js:788 |  |  |  |
| wdcalculator-entry.js data-wdcalculator-chunk | static/js/wdcalculator/wdcalculator-entry.js:32 |  |  |  |
| wdcalculator-entry.js data-loaded | static/js/wdcalculator/wdcalculator-entry.js:34 |  |  |  |

## JS 기억해 두는 값 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| product-settings-mobile.js wdpsMobileTab | static/js/wdcalculator/product-settings-mobile.js:33, static/js/wdcalculator/product-settings-mobile.js:110 |  |  |  |

## JS 내보내는 신호 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| wdcalculator-entry.js wdcalculator:chunks-ready | static/js/wdcalculator/wdcalculator-entry.js:67 |  |  |  |

## 화면이 넘기는 주소 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| product_settings.html data-url | templates/wdcalculator/product_settings.html | {{ url_for('cs_agent_admin_api.cs_agent_missing_products') }} |  |  |

## DB 칸 (44)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/erp_estimates.py, foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  |  |  |
| orders.status | foms/api/erp_estimates.py, foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  |  |  |
| orders.created_at | foms/api/erp_estimates.py, foms/api/wdcalculator/blueprint.py |  |  |  |
| orders.structured_data | foms/api/erp_estimates.py, foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  |  |  |
| order_estimates.id | foms/api/erp_estimates.py, foms/services/estimate_service.py |  |  |  |
| order_estimates.order_id | foms/api/erp_estimates.py, foms/services/estimate_service.py |  |  |  |
| order_estimates.estimate_number | foms/api/erp_estimates.py, foms/services/estimate_service.py |  |  |  |
| order_estimates.items | foms/api/erp_estimates.py, foms/services/estimate_service.py |  |  |  |
| order_estimates.total_amount | foms/api/erp_estimates.py, foms/services/estimate_service.py |  |  |  |
| order_estimates.payment_info | foms/api/erp_estimates.py, foms/services/estimate_service.py |  |  |  |
| order_estimates.status | foms/api/erp_estimates.py, foms/services/estimate_service.py |  |  |  |
| order_estimates.created_by_user_id | foms/api/erp_estimates.py, foms/services/estimate_service.py |  |  |  |
| order_estimates.created_at | foms/api/erp_estimates.py |  |  |  |
| order_events.id | foms/api/erp_estimates.py |  |  |  |
| order_events.order_id | foms/api/erp_estimates.py |  |  |  |
| order_events.event_type | foms/api/erp_estimates.py |  |  |  |
| order_events.payload | foms/api/erp_estimates.py |  |  |  |
| order_events.created_by_user_id | foms/api/erp_estimates.py |  |  |  |
| order_events.created_at | foms/api/erp_estimates.py |  |  |  |
| orders.received_date | foms/api/wdcalculator/blueprint.py |  |  |  |
| orders.customer_name | foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  |  |  |
| orders.phone | foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  |  |  |
| orders.address | foms/api/wdcalculator/blueprint.py, foms/services/estimate_service.py |  |  |  |
| orders.product | foms/api/wdcalculator/blueprint.py |  |  |  |
| orders.notes | foms/services/estimate_service.py |  |  |  |
| orders.manager_name | foms/services/estimate_service.py |  |  |  |
| order_estimates.customer_name | foms/services/estimate_service.py |  |  |  |
| order_estimates.customer_phone | foms/services/estimate_service.py |  |  |  |
| order_estimates.site_address | foms/services/estimate_service.py |  |  |  |
| order_estimates.estimate_date | foms/services/estimate_service.py |  |  |  |
| order_estimates.construction_date | foms/services/estimate_service.py |  |  |  |
| order_estimates.manager_name | foms/services/estimate_service.py |  |  |  |
| order_estimates.manager_phone | foms/services/estimate_service.py |  |  |  |
| order_estimates.deposit_amount | foms/services/estimate_service.py |  |  |  |
| order_estimates.balance_amount | foms/services/estimate_service.py |  |  |  |
| order_estimates.notes | foms/services/estimate_service.py |  |  |  |
| order_estimates.updated_at | foms/services/estimate_service.py |  |  |  |
| estimate_order_links_v2.id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  |  |  |
| estimate_order_links_v2.estimate_id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  |  |  |
| estimate_order_links_v2.order_id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  |  |  |
| estimate_order_links_v2.source_topology | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  |  |  |
| estimate_order_links_v2.source_match_id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  |  |  |
| estimate_order_links_v2.backfill_run_id | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  |  |  |
| estimate_order_links_v2.linked_at | foms/services/orders/backfill_estimate_order_links.py, foms/services/orders/estimate_order_link_runtime.py |  |  |  |
