# 기능 목록: 네이버

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (40)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /admin/naver-ingest | foms/web/admin/naver_ingest.py:1469 | 저장 · 표 security_logs, users | foms/areas/naver_desk/routes/page.py (naver_ingest_dashboard) |  |
| GET /admin/naver-ingest/triage | foms/web/admin/naver_ingest.py:1997 | 저장 · 표 external_order_links, order_assignments, order_events, order_freelancer_links, order_schedule_dates, orders, security_logs, system_settings, users | foms/areas/naver_desk/routes/page.py (naver_ingest_triage) |  |
| GET /admin/naver-ingest/triage/pane | foms/web/admin/naver_ingest.py:2673 | 저장 · 표 external_order_links, order_events, orders, security_logs, system_settings, users | foms/areas/naver_desk/routes/workbench.py (naver_ingest_triage_pane) |  |
| GET /admin/naver-ingest/triage/detail | foms/web/admin/naver_ingest.py:2708 | 저장 · 표 external_order_links, order_events, orders, security_logs, users | foms/areas/naver_desk/routes/page.py (naver_ingest_triage_detail) |  |
| GET /admin/naver-ingest/triage/pending-count | foms/web/admin/naver_ingest.py:2754 | 저장 · 표 external_order_links, orders, security_logs, users | foms/areas/naver_desk/routes/counts.py (naver_ingest_triage_pending_count) |  |
| GET /admin/naver-ingest/triage/fulfillment-state | foms/web/admin/naver_ingest.py:2784 | 저장 · 표 external_order_links, orders, security_logs, users | foms/areas/naver_desk/routes/counts.py (naver_ingest_fulfillment_state) |  |
| GET /admin/naver-ingest/triage/fulfillment-progress | foms/web/admin/naver_ingest.py:2822 | 저장 · 표 external_order_links, security_logs, users | foms/areas/naver_desk/routes/counts.py (naver_ingest_fulfillment_progress) |  |
| POST /admin/naver-ingest/<int:link_id>/create-order | foms/web/admin/naver_ingest.py:5068 | 대기열 order_address_geocode, side_effect · 저장 · 표 domain_side_effect_outbox, external_order_links, order_assignments, order_events, order_item_identities, orders, security_logs, users | foms/areas/naver_act/routes/create.py (naver_ingest_create_order) |  |
| POST /admin/naver-ingest/<int:link_id>/refresh | foms/web/admin/naver_ingest.py:5123 | 대기열 naver_refresh · 저장 · 표 external_order_links, orders, security_logs, users | foms/areas/naver_act/routes/refresh.py (naver_ingest_refresh) |  |
| POST /admin/naver-ingest/refresh-all | foms/web/admin/naver_ingest.py:5182 | 대기열 naver_refresh · 저장 · 표 external_order_links, security_logs, users | foms/areas/naver_act/routes/refresh_all.py (naver_ingest_refresh_all) |  |
| GET /admin/naver-ingest/triage/refresh-progress | foms/web/admin/naver_ingest.py:5262 | 저장 · 표 external_order_links, security_logs, users | foms/areas/naver_act/routes/refresh_all.py (naver_ingest_refresh_progress) |  |
| GET /admin/naver-ingest/triage/refresh-running | foms/web/admin/naver_ingest.py:5325 | 저장 · 표 external_order_links, security_logs, users | foms/areas/naver_act/routes/refresh_all.py (naver_ingest_refresh_running) |  |
| POST /admin/naver-ingest/origin-cleanup/refresh | foms/web/admin/naver_ingest.py:5356 | 대기열 naver_refresh · 저장 · 표 external_order_links, orders, security_logs, users | foms/areas/naver_act/routes/refresh.py (naver_ingest_origin_cleanup_refresh) |  |
| POST /admin/naver-ingest/<int:link_id>/fulfillment | foms/web/admin/naver_ingest.py:5421 | 대기열 naver_fulfillment · 저장 · 표 external_order_links, orders, security_logs, users | foms/areas/naver_act/routes/fulfill.py (naver_ingest_fulfillment) |  |
| GET /admin/naver-ingest/bulk-dispatch/state | foms/web/admin/naver_ingest.py:5472 | 저장 · 표 external_order_links, order_schedule_dates, orders, security_logs, system_settings, users | foms/areas/naver_act/routes/bulk_dispatch.py (naver_ingest_bulk_dispatch_state) |  |
| POST /admin/naver-ingest/bulk-dispatch | foms/web/admin/naver_ingest.py:5499 | 대기열 naver_fulfillment · 저장 · 표 external_order_links, order_schedule_dates, orders, security_logs, users | foms/areas/naver_act/routes/bulk_dispatch.py (naver_ingest_bulk_dispatch) |  |
| POST /admin/naver-ingest/ghost/<int:order_id>/discard | foms/web/admin/naver_ingest.py:5568 | 저장 · 표 external_order_links, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/naver_act/routes/ghost.py (naver_ingest_ghost_discard) |  |
| POST /admin/naver-ingest/ghost/<int:order_id>/repay-expected | foms/web/admin/naver_ingest.py:5664 | 저장 · 표 external_order_links, orders, security_logs, users | foms/areas/naver_act/routes/ghost.py (naver_ingest_ghost_repay_expected) |  |
| POST /admin/naver-ingest/ghost/<int:order_id>/repay-settled | foms/web/admin/naver_ingest.py:5750 | 저장 · 표 orders, security_logs, users | foms/areas/naver_act/routes/ghost.py (naver_ingest_ghost_repay_settled) |  |
| POST /admin/naver-ingest/<int:link_id>/cancel | foms/web/admin/naver_ingest.py:5817 | 대기열 naver_cancel · 저장 · 표 external_order_links, orders, security_logs, users | foms/areas/naver_act/routes/claims.py (naver_ingest_cancel) |  |
| POST /admin/naver-ingest/<int:link_id>/return | foms/web/admin/naver_ingest.py:5886 | 대기열 naver_return · 저장 · 표 external_order_links, orders, security_logs, users | foms/areas/naver_act/routes/claims.py (naver_ingest_return) |  |
| POST /admin/naver-ingest/reject-templates | foms/web/admin/naver_ingest.py:5970 | 저장 · 표 security_logs, system_settings, users | foms/areas/naver/routes/admin.py (naver_ingest_save_reject_templates) |  |
| POST /admin/naver-ingest/<int:link_id>/return-reject | foms/web/admin/naver_ingest.py:6032 | 대기열 naver_return_reject · 저장 · 표 external_order_links, order_events, orders, security_logs, users | foms/areas/naver_act/routes/claims.py (naver_ingest_return_reject) |  |
| POST /admin/naver-ingest/<int:link_id>/cancel-approve | foms/web/admin/naver_ingest.py:6216 | 대기열 naver_cancel_approve, naver_return_approve · 저장 · 표 external_order_links, order_events, orders, security_logs, users | foms/areas/naver_act/routes/approve.py (naver_ingest_cancel_approve) |  |
| POST /admin/naver-ingest/<int:link_id>/return-approve | foms/web/admin/naver_ingest.py:6240 | 대기열 naver_cancel_approve, naver_return_approve · 저장 · 표 external_order_links, order_events, orders, security_logs, users | foms/areas/naver_act/routes/approve.py (naver_ingest_return_approve) |  |
| POST /admin/naver-ingest/<int:link_id>/fulfillment-clear | foms/web/admin/naver_ingest.py:6261 | 저장 · 표 external_order_links, security_logs, users | foms/areas/naver_act/routes/fulfill.py (naver_ingest_fulfillment_clear) |  |
| GET /admin/naver-ingest/<int:link_id>/order-search | foms/web/admin/naver_ingest.py:6353 | 저장 · 표 external_order_links, order_events, orders, security_logs, users | foms/areas/naver_desk/routes/lookups.py (naver_ingest_order_search) |  |
| GET /admin/naver-ingest/<int:link_id>/claim-plan | foms/web/admin/naver_ingest.py:6388 | 저장 · 표 external_order_links, security_logs, users | foms/areas/naver_desk/routes/lookups.py (naver_ingest_claim_plan) |  |
| POST /admin/naver-ingest/<int:link_id>/attach | foms/web/admin/naver_ingest.py:6434 | 저장 · 표 external_order_links, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/naver_act/routes/attach.py (naver_ingest_attach_order) |  |
| POST /admin/naver-ingest/<int:link_id>/reconcile | foms/web/admin/naver_ingest.py:6507 | 저장 · 표 external_order_links, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/naver_act/routes/attach.py (naver_ingest_repay_reconcile) |  |
| POST /admin/naver-ingest/<int:link_id>/detach | foms/web/admin/naver_ingest.py:6652 | 저장 · 표 external_order_links, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/naver_act/routes/attach.py (naver_ingest_detach_order) |  |
| POST /admin/naver-ingest/<int:link_id>/review | foms/web/admin/naver_ingest.py:6742 | 저장 · 표 external_order_links, security_logs, users | foms/areas/naver_act/routes/create.py (naver_ingest_mark_reviewed) |  |
| POST /admin/naver-ingest/<int:link_id>/dock-state | foms/web/admin/naver_ingest.py:6772 | 저장 · 표 external_order_links, security_logs, users | foms/areas/naver_dock/routes/dock.py (naver_ingest_dock_state) |  |
| POST /admin/naver-ingest/<int:order_id>/assignee | foms/web/admin/naver_ingest.py:6854 | 저장 · 표 order_assignments, order_events, order_mutation_read_resources, order_mutation_receipts, orders, security_logs, users | foms/areas/naver_act/routes/create.py (naver_ingest_set_assignee) |  |
| GET /admin/naver-ingest/<int:link_id>/snapshot | foms/web/admin/naver_ingest.py:6912 | 저장 · 표 external_order_links, security_logs, users | foms/areas/naver/routes/run.py (naver_ingest_snapshot) |  |
| POST /admin/naver-ingest/run | foms/web/admin/naver_ingest.py:6947 | 대기열 naver_order_sync · 저장 · 표 security_logs, system_settings, users | foms/areas/naver/routes/run.py (naver_ingest_run_now) |  |
| GET /admin/naver-ingest/run-state | foms/web/admin/naver_ingest.py:7025 | 저장 · 표 security_logs, system_settings, users | foms/areas/naver/routes/run.py (naver_ingest_run_state) |  |
| POST /admin/naver-ingest/backfill | foms/web/admin/naver_ingest.py:7057 | 대기열 naver_backfill · 저장 · 표 security_logs, system_settings, users | foms/areas/naver/routes/backfill.py (naver_ingest_backfill) |  |
| GET /admin/naver-ingest/backfill-state | foms/web/admin/naver_ingest.py:7146 | 저장 · 표 security_logs, system_settings, users | foms/areas/naver/routes/backfill.py (naver_ingest_backfill_state) |  |
| POST /admin/naver-ingest/app-expiry | foms/web/admin/naver_ingest.py:7178 | 저장 · 표 security_logs, system_settings, users | foms/areas/naver/routes/backfill.py (naver_ingest_set_app_expiry) |  |

## 뒤에서 도는 일 (5)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| tasks.run_naver_fulfillment_task | foms/services/jobs/tasks.py:411 | 닿는 파일 foms/services/integrations/naver_commerce/client.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/mapping.py | foms/services/jobs/tasks.py (run_naver_fulfillment_task) |  |
| tasks.run_naver_refresh_task | foms/services/jobs/tasks.py:524 | 닿는 파일 foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/client.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/grouping.py, foms/services/integrations/naver_commerce/link_mirror.py, foms/services/integrations/naver_commerce/mapping.py | foms/services/jobs/tasks.py (run_naver_refresh_task) |  |
| tasks.run_naver_backfill_task | foms/services/jobs/tasks.py:566 | 닿는 파일 foms/services/integrations/naver_commerce/backfill.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/client.py, foms/services/integrations/naver_commerce/grouping.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/link_mirror.py, foms/services/integrations/naver_commerce/mapping.py, foms/services/integrations/naver_commerce/order_candidates.py | foms/services/jobs/tasks.py (run_naver_backfill_task) |  |
| tasks.run_naver_order_sync_task | foms/services/jobs/tasks.py:607 | 닿는 파일 foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/client.py, foms/services/integrations/naver_commerce/grouping.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/link_mirror.py, foms/services/integrations/naver_commerce/mapping.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/watermark.py | foms/services/jobs/tasks.py (run_naver_order_sync_task) |  |
| tasks.run_naver_settle_sync_task | foms/services/jobs/tasks.py:646 | 닿는 파일 foms/services/integrations/naver_commerce/client.py, foms/services/integrations/naver_commerce/settle_sync.py, foms/services/integrations/naver_commerce/settle_sync_lock.py | foms/services/jobs/tasks.py (run_naver_settle_sync_task) |  |

## 빌려 쓰는 곳 (76)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/cs/settlement_channel.py → settle_sync.default_sync_window | foms/api/cs/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/erp_orders_structured.py → auto_assign.auto_assign_sales_owner_from_manager | foms/api/erp_orders_structured.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → constants.ACTOR_USERNAME | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/api/notifications/__init__.py → constants.OWNER_USERNAME | foms/api/notifications/__init__.py | 알림 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/queries/channel.py → settle_enums.NEGATIVE_SETTLE_TYPES | foms/areas/settlement/queries/channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → settle_enums.BANK_TYPES | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → settle_enums.COMMISSION_TYPES | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → settle_enums.PAY_MEANS_TYPES | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → settle_enums.PERIOD_TYPES | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → settle_enums.PRODUCT_ORDER_TYPES | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → settle_enums.SETTLE_METHOD_TYPES | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → settle_enums.SETTLE_TYPES | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → settle_enums.VAT_DETAIL_TYPES | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/columns.py → settle_enums.VAT_STATUSES | foms/areas/settlement/service/channel/columns.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/dashboard.py → settle_enums.BANK_TYPES | foms/areas/settlement/service/channel/dashboard.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/dashboard.py → settle_enums.COMMISSION_TYPES | foms/areas/settlement/service/channel/dashboard.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/dashboard.py → settle_enums.SETTLE_METHOD_TYPES | foms/areas/settlement/service/channel/dashboard.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/dashboard.py → settle_enums.label | foms/areas/settlement/service/channel/dashboard.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/export.py → settle_enums.label | foms/areas/settlement/service/channel/export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/channel/ledger.py → settle_enums.label | foms/areas/settlement/service/channel/ledger.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/areas/settlement/service/sync.py → settle_sync.default_sync_window | foms/areas/settlement/service/sync.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/context_processors.py → triage_count.get_triage_pending_count | foms/services/context_processors.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → naver_commerce.fulfillment | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → backfill.run_backfill | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → claim_watch.refresh_household | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → client.NaverCommerceClient | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → fulfillment.FulfillmentError | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → ingest.run_sweep | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/jobs/tasks.py → settle_sync.run_settle_sync | foms/services/jobs/tasks.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/notifications/drawing_deadline_plan.py → constants.OWNER_USERNAME | foms/services/notifications/drawing_deadline_plan.py | 도면 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_dto.py → constants.SOURCE_MARKER | foms/services/orders/dashboard_dto.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → constants.OWNER_USERNAME | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/orders/dashboard_read_model.py → constants.SOURCE_MARKER | foms/services/orders/dashboard_read_model.py | 현황판 · 검색 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.BANK_TYPES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.COMMISSION_TYPES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.NEGATIVE_SETTLE_TYPES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.PAY_MEANS_TYPES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.PERIOD_TYPES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.PRODUCT_ORDER_TYPES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.SETTLE_METHOD_TYPES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.SETTLE_TYPES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.VAT_DETAIL_TYPES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.VAT_STATUSES | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel.py → settle_enums.label | foms/services/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.BANK_TYPES | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.COMMISSION_TYPES | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.PAY_MEANS_TYPES | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.PERIOD_TYPES | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.PRODUCT_ORDER_TYPES | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.SETTLE_METHOD_TYPES | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.SETTLE_TYPES | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.VAT_DETAIL_TYPES | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.VAT_STATUSES | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/settlement_channel_export.py → settle_enums.label | foms/services/settlement_channel_export.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → bulk_dispatch.build_preview | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/measurement/dashboard.py → constants.SOURCE_MARKER | foms/web/measurement/dashboard.py | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → constants.LINKED_MARKER_KEY | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → constants.SOURCE_MARKER | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/edit.py → dock.build_dock_payload | foms/web/orders/edit.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/web/orders/listing.py → constants.SOURCE_MARKER | foms/web/orders/listing.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_link_match_keys.py → constants.CHANNEL | tools/ops/backfill_link_match_keys.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/backfill_link_match_keys.py → ingest._match_key_values | tools/ops/backfill_link_match_keys.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_naver_repay_origin_alive.py → order_candidates.origin_facts | tools/ops/check_naver_repay_origin_alive.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/check_worker_redeploy_safe.py → claim_watch.running_refresh_all | tools/ops/check_worker_redeploy_safe.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/restore_naver_lost_contacts.py → mapping.build_structured_data | tools/ops/restore_naver_lost_contacts.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/ops/split_orderer_buyer_axis.py → constants.DEFAULT_ORDERER_NAME | tools/ops/split_orderer_buyer_axis.py | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/naver_ingest.py → naver_commerce.watermark | tools/qa/fixtures/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/naver_ingest.py → ingest.ingest_detail | tools/qa/fixtures/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/naver_ingest.py → promotion.attach_link_to_order | tools/qa/fixtures/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/naver_ingest.py → promotion.promote_link_to_order | tools/qa/fixtures/naver_ingest.py | 네이버 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → naver_commerce.settle_enums | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → naver_commerce.settle_sync | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → settle_enums.BANK_TYPES | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → settle_sync.SETTING_KEY | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → settle_sync.VAT_DAILY_FIELDS | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| tools/qa/fixtures/settlement_channel.py → settle_sync.build_row | tools/qa/fixtures/settlement_channel.py | 정산 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 빌려 쓰는 화면 파일 (10)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/services/common/template_warm.py → templates/admin/naver_workbench.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/admin/partials/naver_workbench_pane.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| foms/services/common/template_warm.py → templates/measurement/partials/naver_dispatch_strip.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| static/css/foundation/foms-tablet-measurement.css → templates/measurement/partials/naver_dispatch_strip.html | static/css/foundation/foms-tablet-measurement.css | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/measurement/partials/dashboard_main.html → templates/measurement/partials/naver_dispatch_strip.html | templates/measurement/partials/dashboard_main.html | 실측 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/edit_order_body.html → templates/orders/partials/naver_origin_dock.html | templates/orders/partials/edit_order_body.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/orders/erp-naver-coupon.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/css/orders/erp-naver-dock.css | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-naver-coupon.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |
| templates/orders/partials/erp_order_js.html → static/js/orders/erp-naver-dock.js | templates/orders/partials/erp_order_js.html | 주문 | 옛 자리 그대로(옛 코드를 지울 때 새 service 로 돌린다) | 쓰는 쪽과 옛 자리가 그대로 이어져 있음 |

## 화면 요소 (184)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| naver-workbench.js <dialog> class= 의 close 는 버블하지 않는다 — 캡처로 받는다(Esc·닫기 버튼·바 | static/js/admin/naver-workbench.js:230 |  | frontend/naver_desk/main.ts (dialog) |  |
| naver-workbench.js <dialog> class= 가 열린 채면 Bootstrap 모달이 inert 밑에 뜬다 — 시트부터 | static/js/admin/naver-workbench.js:1448 |  | frontend/naver_desk/phone/layer.ts (closeSheet) |  |
| naver-workbench.js <dialog> class= .showModal: 바깥 inert · Esc 닫힘 · Tab 이 시트 | static/js/admin/naver-workbench.js:1671 |  | frontend/naver_desk/phone/sheets.ts (showModal) |  |
| naver-workbench.js <dialog> class= .showModal() 이라 바깥은 조작이 막히고(inert) Esc 는 | static/js/admin/naver-workbench.js:1909 |  | frontend/naver_desk/phone/sheets.ts (showModal) |  |
| naver-workbench.js <input> class= | static/js/admin/naver-workbench.js:219 |  | frontend/naver_desk/main.ts (input) |  |
| naver-workbench.js <button> data-proxy-for | static/js/admin/naver-workbench.js:1817 |  | templates/naver_desk/workbench.html, frontend/naver_desk/phone/more.ts 등 3곳 |  |
| naver-workbench.js <a> class=btn btn-sm btn-outline-primary 주문 # | static/js/admin/naver-workbench.js:4178, static/js/admin/naver-workbench.js:4641 |  | frontend/naver_desk/act/plan_result.ts, templates/naver_desk/pane/actions.html 등 13곳 |  |
| naver-workbench.js <button> class=btn btn-sm btn-outline-secondary wb-plan-close ms-2 닫기 | static/js/admin/naver-workbench.js:4192 |  | frontend/naver_desk/act/plan_result.ts |  |
| naver-workbench.js <button> class=btn btn-sm btn-outline-secondary wb-reject-fill | static/js/admin/naver-workbench.js:4288 |  | frontend/naver_desk/act/return_reject.ts, templates/naver_desk/pane/modal_reject.html |  |
| naver-workbench.js <button> class=btn btn-sm btn-link wb-reject-drop × | static/js/admin/naver-workbench.js:4296 |  | frontend/naver_desk/act/return_reject.ts, templates/naver_desk/pane/modal_reject.html |  |
| erp-naver-coupon.js <button> class=erp-coupon-line__btn | static/js/orders/erp-naver-coupon.js:80 |  | frontend/naver_dock/coupon.ts |  |
| erp-naver-dock.js <div> data-naver-dock-row | static/js/orders/erp-naver-dock.js:208 |  | frontend/naver_dock/panel/row.ts |  |
| erp-naver-dock.js <input> data-naver-dock-check 반영 표시 | static/js/orders/erp-naver-dock.js:212 |  | frontend/naver_dock/panel/row.ts |  |
| erp-naver-dock.js <button> data-naver-dock-copy | static/js/orders/erp-naver-dock.js:239 |  | frontend/naver_dock/panel/info.ts, frontend/naver_dock/panel/row.ts 등 3곳 |  |
| erp-naver-dock.js <select> data-naver-dock-assign | static/js/orders/erp-naver-dock.js:247 |  | frontend/naver_dock/panel/row.ts |  |
| erp-naver-dock.js <button> data-naver-dock-copy 📋 | static/js/orders/erp-naver-dock.js:357 |  | frontend/naver_dock/panel/info.ts, frontend/naver_dock/panel/row.ts 등 3곳 |  |
| erp-naver-dock.js <button> data-naver-dock-copy 📋 복사 | static/js/orders/erp-naver-dock.js:367 |  | frontend/naver_dock/panel/info.ts, frontend/naver_dock/panel/row.ts 등 3곳 |  |
| erp-naver-dock.js <button> data-naver-dock-copy ⤵ | static/js/orders/erp-naver-dock.js:491 |  | frontend/naver_dock/panel/row.ts, frontend/naver_dock/panel/width.ts 등 3곳 |  |
| erp-naver-dock.js <a> class=naver-dock-wb 워크벤치에서 열기 ↗ | static/js/orders/erp-naver-dock.js:564 |  | frontend/naver_dock/panel/panel.ts |  |
| erp-naver-dock.js <button> data-naver-dock-fill-all=1 ⤵ 전부 넣기 | static/js/orders/erp-naver-dock.js:573 |  | frontend/naver_dock/panel/panel.ts |  |
| erp-naver-dock.js <button> data-naver-dock-close=1 닫기 | static/js/orders/erp-naver-dock.js:586 |  | frontend/naver_dock/panel/panel.ts |  |
| erp-naver-dock.js <button> data-naver-dock-done=1 확인 완료 | static/js/orders/erp-naver-dock.js:645 |  | frontend/naver_dock/panel/panel.ts |  |
| naver_workbench.html <a> href={{ url_for('erp_dashboard.erp_dashboard') }} aria-label=ERP 대시보드로 돌아가기 ERP 대시보드로 돌아가기 | templates/admin/naver_workbench.html:43 |  | templates/naver_desk/list/head.html |  |
| naver_workbench.html <button> data-bs-toggle=collapse 전체 메뉴 | templates/admin/naver_workbench.html:60 | type=button | templates/naver_desk/list/head.html |  |
| naver_workbench.html <a> data-tab=work 처리 | templates/admin/naver_workbench.html:69 |  | templates/naver_desk/list/head.html |  |
| naver_workbench.html <a> data-tab=all 이력 | templates/admin/naver_workbench.html:78 |  | templates/naver_desk/list/head.html |  |
| naver_workbench.html <button> id=wb-refresh-all-running 다시 읽는 중 — {{ refresh_running.total }}주문 | templates/admin/naver_workbench.html:118 | type=button | templates/naver_desk/list/head.html |  |
| naver_workbench.html <button> id=wb-refresh-all-idle 방금 다 읽었습니다 | templates/admin/naver_workbench.html:131 | type=button | templates/naver_desk/list/head.html |  |
| naver_workbench.html <button> id=wb-refresh-all 다시 읽기 | templates/admin/naver_workbench.html:141 | type=button | templates/naver_desk/list/head.html |  |
| naver_workbench.html <button> id=wb-fs-down − | templates/admin/naver_workbench.html:153 | type=button | templates/naver_desk/list/head.html |  |
| naver_workbench.html <button> id=wb-fs-up + | templates/admin/naver_workbench.html:156 | type=button | templates/naver_desk/list/head.html |  |
| naver_workbench.html <button> id=wb-alerts-toggle | templates/admin/naver_workbench.html:200 | type=button | templates/naver_desk/workbench.html |  |
| naver_workbench.html <summary> class=wb-ghost__head | templates/admin/naver_workbench.html:210, templates/admin/naver_workbench.html:340, templates/admin/naver_workbench.html:405, templates/admin/naver_workbench.html:498 |  | templates/naver_desk/list/bulk_dispatch.html, templates/naver_desk/list/ghosts.html 등 4곳 |  |
| naver_workbench.html <a> href={{ url_for('order_edit.edit_order', order_id=row.order_id, open='erp-order') }} #{{ row.order_id }} | templates/admin/naver_workbench.html:225, templates/admin/naver_workbench.html:355, templates/admin/naver_workbench.html:423, templates/admin/naver_workbench.html:1564 |  | templates/naver_desk/list/ghosts.html (order_edit) |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='work', link_id=cand.link_id) }} {{ cand.external_order_no }} | templates/admin/naver_workbench.html:258 |  | templates/naver_desk/list/ghosts.html (external_order_no) |  |
| naver_workbench.html <button> data-order-id={{ row.order_id }} 표시 풀기 | templates/admin/naver_workbench.html:274 | type=button | templates/naver_desk/list/ghosts.html, templates/naver_desk/list/origin_cleanup.html 등 7곳 |  |
| naver_workbench.html <button> data-order-id={{ row.order_id }} 받음 처리 | templates/admin/naver_workbench.html:279 | type=button | templates/naver_desk/list/ghosts.html, templates/naver_desk/list/origin_cleanup.html 등 7곳 |  |
| naver_workbench.html <button> data-order-id={{ row.order_id }} 휴지통으로 보내기 | templates/admin/naver_workbench.html:289 | type=button | templates/naver_desk/list/ghosts.html, templates/naver_desk/list/origin_cleanup.html 등 7곳 |  |
| naver_workbench.html <button> data-order-id={{ row.order_id }} 재결제 예정 | templates/admin/naver_workbench.html:300, templates/admin/naver_workbench.html:317 | type=button | templates/naver_desk/list/ghosts.html, templates/naver_desk/list/origin_cleanup.html 등 7곳 |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='work', link_id=row.lead_link_id) }} 열어서 승인하기 | templates/admin/naver_workbench.html:309 |  | templates/naver_desk/list/ghosts.html (lead_link_id) |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='work', link_id=row.lead_link_id) }} 열어서 확인하기 | templates/admin/naver_workbench.html:379 |  | templates/naver_desk/list/partial_claims.html (lead_link_id) |  |
| naver_workbench.html <button> id=wb-origin-refresh-all 전부 다시 읽기 | templates/admin/naver_workbench.html:411 | type=button | templates/naver_desk/list/origin_cleanup.html |  |
| naver_workbench.html <button> data-link-id={{ row.link_id }} {{ '반품 접수' if row.dispatched else '취소' } | templates/admin/naver_workbench.html:451 | type=button | templates/naver_desk/workbench.html, frontend/naver_desk/act/origin.ts 등 21곳 |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='work', link_id=row.link_id) }} 옛 주문 열기 → | templates/admin/naver_workbench.html:469 |  | templates/naver_desk/list/origin_cleanup.html (link_id) |  |
| naver_workbench.html <button> data-naver-bulk-dispatch-run 오늘 {{ bulk_dispatch.eligible }}집 발송처리 | templates/admin/naver_workbench.html:530 | type=button | templates/naver_desk/list/bulk_dispatch.html, templates/naver_act/dispatch_strip.html |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='work', link_id=row.link_id) }} {{ row.order_no }} · 상품주문 {{ row.links } | templates/admin/naver_workbench.html:552 |  | templates/naver_desk/list/bulk_dispatch.html (order_no) |  |
| naver_workbench.html <a> href={{ url_for('order_edit.edit_order', order_id=row.order_id, open='erp-order') }} #{{ row.order_id }} {{ row.customer }} | templates/admin/naver_workbench.html:554, templates/admin/naver_workbench.html:598, templates/admin/naver_workbench.html:612 |  | templates/naver_desk/list/bulk_dispatch.html (customer) |  |
| naver_workbench.html <a> href={{ url_for('order_edit.edit_order', order_id=oid, open='erp-order') }} #{{ oid }} | templates/admin/naver_workbench.html:645 |  | templates/naver_desk/list/bulk_dispatch.html (oid) |  |
| naver_workbench.html <button> data-naver-dispatch-retry={{ row.link_id }} 이 집 다시 보내기 | templates/admin/naver_workbench.html:680 | type=button | frontend/naver_act/rows.ts, templates/naver_act/dispatch_strip.html 등 3곳 |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='work', link_id=row.link_id) }} 집 열기 → | templates/admin/naver_workbench.html:699 |  | templates/naver_desk/list/bulk_dispatch.html (link_id) |  |
| naver_workbench.html <button> data-link-id={{ row.link_id }} 확인함 | templates/admin/naver_workbench.html:739 | type=button | templates/naver_desk/workbench.html, frontend/naver_desk/act/origin.ts 등 21곳 |  |
| naver_workbench.html <button> id=wb-retry-failed 실패한 {{ retryable¦length }}주문만 다시 시도 | templates/admin/naver_workbench.html:756 | type=button | templates/naver_desk/list/failures.html |  |
| naver_workbench.html <a> data-filter={{ key }} {{ label }} | templates/admin/naver_workbench.html:802 |  | templates/naver_desk/list/history.html, templates/naver_desk/list/work_filters.html |  |
| naver_workbench.html <a> data-sort={{ key }} {{ hint }} | templates/admin/naver_workbench.html:819 |  | templates/naver_desk/list/work_filters.html |  |
| naver_workbench.html <input> id=wb-find 이 목록에서 찾기 | templates/admin/naver_workbench.html:830 | type=search | templates/naver_desk/list/work_filters.html, frontend/naver_desk/list/events.ts 등 3곳 |  |
| naver_workbench.html <button> id=wb-bulk-submit | templates/admin/naver_workbench.html:847 | type=button | templates/naver_desk/list/work_filters.html |  |
| naver_workbench.html <button> id=wb-bulk-clear 고른 것 모두 풀기 | templates/admin/naver_workbench.html:851 | type=button | templates/naver_desk/list/work_filters.html |  |
| naver_workbench.html <input> id=wb-pick-all | templates/admin/naver_workbench.html:876 | type=checkbox | frontend/naver_desk/list/events.ts, templates/naver_desk/list/queue.html |  |
| naver_workbench.html <input> data-group-id={{ group.id }} {{ group.customer_name }} 선택 | templates/admin/naver_workbench.html:923 | type=checkbox | templates/naver_desk/list/queue.html |  |
| naver_workbench.html <a> data-find={{ (group.customer_name ~ ' ' ~ (group.external_order_no or '') ~ ' ' ~ (group.product or '') ~ ' ' ~ ('주문 ' ~ group.order_id if group.order_id else ''))¦lower }} | templates/admin/naver_workbench.html:935 |  | templates/naver_desk/list/history_rows.html, templates/naver_desk/list/queue.html |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='all') }} 이력 보기 | templates/admin/naver_workbench.html:993 |  | templates/naver_desk/list/queue.html (naver_ingest_triage) |  |
| naver_workbench.html <button> id=wb-refresh-all-phone 네이버에서 목록 전체 다시 읽기 · {{ refresh_all.count | templates/admin/naver_workbench.html:1008 | type=button | templates/naver_desk/list/queue.html |  |
| naver_workbench.html <button> id=wb-totop 목록 맨 위로 | templates/admin/naver_workbench.html:1014 | type=button | templates/naver_desk/list/queue.html |  |
| naver_workbench.html <button> id=wb-pane-back 목록으로 돌아가기 | templates/admin/naver_workbench.html:1031 | type=button | templates/naver_desk/workbench.html |  |
| naver_workbench.html <button> id=wb-layer-prev 이전 주문 | templates/admin/naver_workbench.html:1041 | type=button | templates/naver_desk/workbench.html |  |
| naver_workbench.html <button> id=wb-layer-next 다음 주문 | templates/admin/naver_workbench.html:1045 | type=button | templates/naver_desk/workbench.html |  |
| naver_workbench.html <button> id=wb-layer-primary | templates/admin/naver_workbench.html:1056 | type=button | templates/naver_desk/workbench.html |  |
| naver_workbench.html <button> id=wb-more-open 더보기 | templates/admin/naver_workbench.html:1057 | type=button | templates/naver_desk/workbench.html |  |
| naver_workbench.html <dialog> id=wb-more | templates/admin/naver_workbench.html:1062 |  | templates/naver_desk/workbench.html |  |
| naver_workbench.html <button> id=wb-more-close 닫기 | templates/admin/naver_workbench.html:1067 | type=button | templates/naver_desk/workbench.html |  |
| naver_workbench.html <button> id=wb-more-dismiss 닫기 | templates/admin/naver_workbench.html:1074 | type=button | templates/naver_desk/workbench.html |  |
| naver_workbench.html <button> data-bs-dismiss=modal 닫기 | templates/admin/naver_workbench.html:1089, templates/admin/naver_workbench.html:1679, templates/admin/naver_workbench.html:1710, templates/admin/naver_workbench.html:1778, templates/admin/naver_workbench.html:1784 | type=button | templates/naver_desk/workbench.html, templates/naver_desk/list/origin_modals.html 등 10곳 |  |
| naver_workbench.html <button> data-bs-dismiss=modal 그만두기 | templates/admin/naver_workbench.html:1114, templates/admin/naver_workbench.html:1698, templates/admin/naver_workbench.html:1747 | type=button | templates/naver_desk/workbench.html, templates/naver_desk/list/origin_modals.html 등 10곳 |  |
| naver_workbench.html <button> id=wb-bulk-confirm 보내기 | templates/admin/naver_workbench.html:1115 | type=button | templates/naver_desk/workbench.html |  |
| naver_workbench.html <button> id=wb-asheet-open 관리 | templates/admin/naver_workbench.html:1155 | type=button | templates/naver_desk/list/ingest_status.html |  |
| naver_workbench.html <dialog> id=wb-asheet | templates/admin/naver_workbench.html:1158 |  | frontend/naver_desk/phone/sheets.ts, templates/naver_desk/list/ingest_status.html |  |
| naver_workbench.html <button> id=wb-asheet-close 닫기 | templates/admin/naver_workbench.html:1163 | type=button | templates/naver_desk/list/ingest_status.html |  |
| naver_workbench.html <button> id=wb-asheet-dismiss 닫기 | templates/admin/naver_workbench.html:1169 | type=button | templates/naver_desk/list/ingest_status.html |  |
| naver_workbench.html <button> id=wb-expiry-edit {{ '수정' if ingest_status.expiry.expires_ | templates/admin/naver_workbench.html:1204 | type=button | templates/naver_desk/list/ingest_status.html |  |
| naver_workbench.html <input> id=wb-expiry-input 커머스API 인증 만료일 | templates/admin/naver_workbench.html:1228 | type=date | templates/naver_desk/list/ingest_status.html, frontend/naver_desk/list/events.ts |  |
| naver_workbench.html <button> id=wb-run-now | templates/admin/naver_workbench.html:1236 | type=button | templates/naver_desk/list/ingest_status.html |  |
| naver_workbench.html <input> id=wb-backfill-from 소급 수집 시작일 | templates/admin/naver_workbench.html:1252 | type=date | templates/naver_desk/list/ingest_status.html |  |
| naver_workbench.html <input> id=wb-backfill-to 소급 수집 종료일 | templates/admin/naver_workbench.html:1256 | type=date | templates/naver_desk/list/ingest_status.html |  |
| naver_workbench.html <button> id=wb-backfill-run | templates/admin/naver_workbench.html:1264 | type=button | templates/naver_desk/list/ingest_status.html |  |
| naver_workbench.html <button> id=wb-hsheet-open | templates/admin/naver_workbench.html:1354 | type=button | templates/naver_desk/list/history.html |  |
| naver_workbench.html <dialog> id=wb-hsheet | templates/admin/naver_workbench.html:1361 |  | frontend/naver_desk/list/events.ts, frontend/naver_desk/phone/sheets.ts 등 3곳 |  |
| naver_workbench.html <button> id=wb-hsheet-close 닫기 | templates/admin/naver_workbench.html:1366 | type=button | templates/naver_desk/list/history.html |  |
| naver_workbench.html <a> href={{ f.href }} | templates/admin/naver_workbench.html:1375 |  | templates/naver_desk/list/history.html (wb-hsheet__opt) |  |
| naver_workbench.html <a> href={{ f.href }} {{ f.label }} {{ (f.n ~ '주문') if f.n is | templates/admin/naver_workbench.html:1391 |  | templates/naver_desk/list/history.html (wb-chip) |  |
| naver_workbench.html <form> action={{ url_for('admin.naver_ingest_triage') }} | templates/admin/naver_workbench.html:1401 |  | templates/naver_desk/list/history.html (wb-find) |  |
| naver_workbench.html <input> name=tab | templates/admin/naver_workbench.html:1405 | type=hidden | templates/naver_desk/list/history.html |  |
| naver_workbench.html <input> name=status | templates/admin/naver_workbench.html:1406 | type=hidden | templates/naver_desk/list/history.html |  |
| naver_workbench.html <input> name=place | templates/admin/naver_workbench.html:1407 | type=hidden | templates/naver_desk/list/history.html |  |
| naver_workbench.html <input> name=dispatch | templates/admin/naver_workbench.html:1408 | type=hidden | templates/naver_desk/list/history.html |  |
| naver_workbench.html <input> name=rel | templates/admin/naver_workbench.html:1409 | type=hidden | templates/naver_desk/list/history.html |  |
| naver_workbench.html <input> name=mine | templates/admin/naver_workbench.html:1410 | type=hidden | templates/naver_desk/list/history.html |  |
| naver_workbench.html <input> id=wb-find 이력 전체에서 찾기 | templates/admin/naver_workbench.html:1412 | type=search | templates/naver_desk/list/history.html, frontend/naver_desk/list/events.ts 등 3곳 |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='all', status=h_status, place=h_place, dispatch=h_dispatch, rel=h_rel, mine=h_mine) }} aria-label=찾기 지우기 찾기 지우기 | templates/admin/naver_workbench.html:1419 |  | templates/naver_desk/list/history.html, templates/naver_desk/list/history_rows.html |  |
| naver_workbench.html <a> href={{ url_for('order_edit.edit_order', order_id=row.related_order_id, open='erp-order') }} #{{ row.related_order_id }} | templates/admin/naver_workbench.html:1510 |  | templates/naver_desk/list/history_rows.html (related_order_id) |  |
| naver_workbench.html <a> data-detail-id={{ row.id }} 원본 보기 | templates/admin/naver_workbench.html:1589 |  | templates/naver_desk/list/history_rows.html |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='work', link_id=row.pending_link_id or row.id) }} | templates/admin/naver_workbench.html:1604 |  | templates/naver_desk/list/history_rows.html (pending_link_id) |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='all', status=h_status, place=h_place, dispatch=h_dispatch, rel=h_rel, mine=h_mine) }} 찾기 지우기 | templates/admin/naver_workbench.html:1618 |  | templates/naver_desk/list/history.html (wb-find__clear) |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='all', status=p_status, place=p_place, dispatch=p_dispatch, rel=p_rel, q=p_q, mine=p_mine, page=history.page - 1) }} 이전 | templates/admin/naver_workbench.html:1644 |  | templates/naver_desk/list/history.html (p_status) |  |
| naver_workbench.html <a> href={{ url_for('admin.naver_ingest_triage', tab='all', status=p_status, place=p_place, dispatch=p_dispatch, rel=p_rel, q=p_q, mine=p_mine, page=history.page + 1) }} 다음 | templates/admin/naver_workbench.html:1649 |  | templates/naver_desk/list/history.html (p_status) |  |
| naver_workbench.html <select> id=wb-origin-cancel-reason | templates/admin/naver_workbench.html:1687 |  | templates/naver_desk/list/origin_modals.html |  |
| naver_workbench.html <textarea> id=wb-origin-cancel-detail | templates/admin/naver_workbench.html:1694 |  | templates/naver_desk/list/origin_modals.html |  |
| naver_workbench.html <button> id=wb-origin-cancel-confirm 취소 보내기 | templates/admin/naver_workbench.html:1699 | type=button | templates/naver_desk/list/origin_modals.html |  |
| naver_workbench.html <select> id=wb-origin-return-reason | templates/admin/naver_workbench.html:1721 |  | templates/naver_desk/list/origin_modals.html |  |
| naver_workbench.html <input> id=wb-origin-return-approve | templates/admin/naver_workbench.html:1732 | type=checkbox | templates/naver_desk/list/origin_modals.html |  |
| naver_workbench.html <textarea> id=wb-origin-return-detail | templates/admin/naver_workbench.html:1743 |  | templates/naver_desk/list/origin_modals.html |  |
| naver_workbench.html <button> id=wb-origin-return-confirm 반품 접수 보내기 | templates/admin/naver_workbench.html:1748 | type=button | templates/naver_desk/list/origin_modals.html |  |
| naver_workbench.html <dialog> id=wb-ask | templates/admin/naver_workbench.html:1758 |  | frontend/naver_desk/phone/sheets.ts, templates/naver_desk/list/windows.html |  |
| naver_workbench.html <button> id=wb-ask-go | templates/admin/naver_workbench.html:1767 | type=button | templates/naver_desk/list/windows.html |  |
| naver_workbench.html <button> id=wb-ask-cancel 그만두기 | templates/admin/naver_workbench.html:1768 | type=button | templates/naver_desk/list/windows.html |  |
| naver_workbench_detail.html <a> href={{ detail.edit_url }} ERP 주문 #{{ detail.order_id }} 열기 | templates/admin/partials/naver_workbench_detail.html:249 |  | templates/naver_desk/pane/detail.html (edit_url) |  |
| naver_workbench_detail.html <a> href={{ detail.seller_center_url }} 판매자센터 | templates/admin/partials/naver_workbench_detail.html:252 |  | templates/naver_desk/pane/detail.html (seller_center_url) |  |
| naver_workbench_pane.html <button> id=wb-create + 주문 만들기 | templates/admin/partials/naver_workbench_pane.html:385 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <a> href={{ selected.edit_url }} ERP 규격 입력 | templates/admin/partials/naver_workbench_pane.html:392 |  | templates/naver_desk/pane/actions.html (edit_url) |  |
| naver_workbench_pane.html <button> id=wb-confirm 발주확인 | templates/admin/partials/naver_workbench_pane.html:398 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <button> id=wb-dispatch 발송처리 | templates/admin/partials/naver_workbench_pane.html:411 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <button> id=wb-cancel 취소처리 | templates/admin/partials/naver_workbench_pane.html:431 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <button> id=wb-return 반품 접수 | templates/admin/partials/naver_workbench_pane.html:449 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <button> id=wb-return-reject 반품 거부 {{ return_rejectable_count }}건 | templates/admin/partials/naver_workbench_pane.html:463 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <button> id=wb-cancel-approve 네이버 취소 승인 — 환불 확정 {{ cancel_approvable_c | templates/admin/partials/naver_workbench_pane.html:475 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <button> id=wb-return-approve-btn 네이버 반품 승인 — 환불 확정 {{ return_approvable_c | templates/admin/partials/naver_workbench_pane.html:486 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <button> id=wb-refresh 다시 읽기 | templates/admin/partials/naver_workbench_pane.html:528 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <button> id=wb-review-done 확인 완료 — 큐에서 빼기 | templates/admin/partials/naver_workbench_pane.html:535 | type=button | templates/naver_desk/pane/actions.html |  |
| naver_workbench_pane.html <input> id=wb-pane-discard-reason | templates/admin/partials/naver_workbench_pane.html:605 | type=text | templates/naver_desk/pane/discard.html |  |
| naver_workbench_pane.html <button> id=wb-ghost-repay-settled 되돌리기 | templates/admin/partials/naver_workbench_pane.html:627 | type=button | templates/naver_desk/pane/discard.html |  |
| naver_workbench_pane.html <button> id=wb-ghost-repay-expected {{ '표시 풀기' if ghost_discard.repay_expect | templates/admin/partials/naver_workbench_pane.html:639 | type=button | templates/naver_desk/pane/discard.html |  |
| naver_workbench_pane.html <button> id=wb-ghost-repay-settled 받음 처리 | templates/admin/partials/naver_workbench_pane.html:644 | type=button | templates/naver_desk/pane/discard.html |  |
| naver_workbench_pane.html <button> id=wb-pane-ghost-discard 이 ERP 주문을 휴지통으로 | templates/admin/partials/naver_workbench_pane.html:651 | type=button | templates/naver_desk/pane/discard.html |  |
| naver_workbench_pane.html <a> href={{ url_for('admin.naver_ingest_triage', tab='work', link_id=ghost_discard.repay_candidates[0].link_id) }} 정리 계획 열기 | templates/admin/partials/naver_workbench_pane.html:667 |  | templates/naver_desk/pane/discard.html (repay_candidates) |  |
| naver_workbench_pane.html <summary> class=wb-mno__sum | templates/admin/partials/naver_workbench_pane.html:923 |  | templates/naver_desk/pane/members.html |  |
| naver_workbench_pane.html <a> href={{ selected.edit_url }} #{{ selected.order_id }} | templates/admin/partials/naver_workbench_pane.html:1057 |  | templates/naver_desk/pane/body.html (edit_url) |  |
| naver_workbench_pane.html <button> id=wb-detach 되돌리기 | templates/admin/partials/naver_workbench_pane.html:1060 | type=button | templates/naver_desk/pane/body.html |  |
| naver_workbench_pane.html <a> href={{ selected.seller_center_url }} 네이버 판매자센터 열기 ↗ | templates/admin/partials/naver_workbench_pane.html:1092, templates/admin/partials/naver_workbench_pane.html:1470 |  | templates/naver_desk/pane/origin.html (seller_center_url), templates/naver_desk/pane/plans.html (seller_center_url) |  |
| naver_workbench_pane.html <a> href={{ row.pane_url }} 원 주문 열기 → | templates/admin/partials/naver_workbench_pane.html:1133 |  | templates/naver_desk/pane/origin.html (pane_url) |  |
| naver_workbench_pane.html <button> data-link-id={{ row.link_id }} 옛 주문 다시 읽고 열기 → | templates/admin/partials/naver_workbench_pane.html:1135 | type=button | templates/naver_desk/pane/actions.html, templates/naver_desk/pane/body.html 등 21곳 |  |
| naver_workbench_pane.html <a> href={{ row.pane_url }} 옛 주문 열기 → | templates/admin/partials/naver_workbench_pane.html:1139 |  | templates/naver_desk/pane/origin.html (pane_url) |  |
| naver_workbench_pane.html <a> href={{ url_for('order_edit.edit_order', order_id=cand.order_id, open='erp-order') }} #{{ cand.order_id }} | templates/admin/partials/naver_workbench_pane.html:1189, templates/admin/partials/naver_workbench_pane.html:1626 |  | templates/naver_desk/pane/candidates.html (cand) |  |
| naver_workbench_pane.html <button> data-link-id={{ selected.link_id }} {{ '재결제로 정리' if rel == 'REPAY' else '추가결 | templates/admin/partials/naver_workbench_pane.html:1319 | type=button | templates/naver_desk/pane/actions.html, templates/naver_desk/pane/body.html 등 21곳 |  |
| naver_workbench_pane.html <button> aria-label=닫기 닫기 | templates/admin/partials/naver_workbench_pane.html:1350 | type=button | templates/naver_desk/pane/modal_approve.html, templates/naver_desk/pane/modal_cancel.html 등 16곳 |  |
| naver_workbench_pane.html <input> name=wb-fork-{{ cand.order_id }} | templates/admin/partials/naver_workbench_pane.html:1393, templates/admin/partials/naver_workbench_pane.html:1417 | type=radio | templates/naver_desk/pane/plans.html |  |
| naver_workbench_pane.html <input> class=form-control form-control-sm wb-plan-reason | templates/admin/partials/naver_workbench_pane.html:1440 | type=text | templates/naver_desk/pane/plans.html |  |
| naver_workbench_pane.html <button> data-kind=cancel 네이버 취소 승인 — 환불 확정 {{ g.targets¦length }} | templates/admin/partials/naver_workbench_pane.html:1511 | type=button | templates/naver_desk/pane/modal_plan_approve.html, templates/naver_desk/pane/plans.html 등 3곳 |  |
| naver_workbench_pane.html <button> data-kind=return 네이버 반품 승인 — 환불 확정 {{ g.targets¦length }} | templates/admin/partials/naver_workbench_pane.html:1529 | type=button | templates/naver_desk/pane/modal_plan_approve.html, templates/naver_desk/pane/plans.html 등 3곳 |  |
| naver_workbench_pane.html <button> data-link-id={{ selected.link_id }} 정리 실행 | templates/admin/partials/naver_workbench_pane.html:1548 | type=button | templates/naver_desk/pane/actions.html, templates/naver_desk/pane/body.html 등 21곳 |  |
| naver_workbench_pane.html <button> class=btn btn-outline-secondary btn-sm wb-plan-close 그만두기 | templates/admin/partials/naver_workbench_pane.html:1552 | type=button | templates/naver_desk/pane/plans.html, frontend/naver_desk/act/plan_result.ts |  |
| naver_workbench_pane.html <input> id=wb-seek-q | templates/admin/partials/naver_workbench_pane.html:1590 | type=search | templates/naver_desk/pane/relation.html, frontend/naver_desk/list/events.ts |  |
| naver_workbench_pane.html <button> id=wb-seek-run 찾기 | templates/admin/partials/naver_workbench_pane.html:1594 | type=button | templates/naver_desk/pane/relation.html |  |
| naver_workbench_pane.html <button> id=wb-detach 주문 만들기 되돌리기 | templates/admin/partials/naver_workbench_pane.html:1618 | type=button | templates/naver_desk/pane/body.html |  |
| naver_workbench_pane.html <button> data-bs-dismiss=modal 닫기 | templates/admin/partials/naver_workbench_pane.html:1652, templates/admin/partials/naver_workbench_pane.html:1695, templates/admin/partials/naver_workbench_pane.html:1740, templates/admin/partials/naver_workbench_pane.html:1823, templates/admin/partials/naver_workbench_pane.html:1936, templates/admin/partials/naver_workbench_pane.html:2084, templates/admin/partials/naver_workbench_pane.html:2132, templates/admin/partials/naver_workbench_pane.html:2177, templates/admin/partials/naver_workbench_pane.html:2279, templates/admin/partials/naver_workbench_pane.html:2349 | type=button | templates/naver_desk/pane/modal_approve.html, templates/naver_desk/pane/modal_cancel.html 등 10곳 |  |
| naver_workbench_pane.html <button> data-bs-dismiss=modal 그만두기 | templates/admin/partials/naver_workbench_pane.html:1679, templates/admin/partials/naver_workbench_pane.html:1723, templates/admin/partials/naver_workbench_pane.html:1806, templates/admin/partials/naver_workbench_pane.html:1918, templates/admin/partials/naver_workbench_pane.html:2063, templates/admin/partials/naver_workbench_pane.html:2115, templates/admin/partials/naver_workbench_pane.html:2160, templates/admin/partials/naver_workbench_pane.html:2247, templates/admin/partials/naver_workbench_pane.html:2326, templates/admin/partials/naver_workbench_pane.html:2395 | type=button | templates/naver_desk/pane/modal_approve.html, templates/naver_desk/pane/modal_cancel.html 등 10곳 |  |
| naver_workbench_pane.html <button> id=wb-create-order 주문 만들기 | templates/admin/partials/naver_workbench_pane.html:1680 | type=button | templates/naver_desk/pane/modal_create.html |  |
| naver_workbench_pane.html <button> id=wb-confirm-submit 발주확인 보내기 | templates/admin/partials/naver_workbench_pane.html:1724 | type=button | templates/naver_desk/pane/modal_create.html |  |
| naver_workbench_pane.html <button> id=wb-dispatch-confirm 발송처리 보내기 | templates/admin/partials/naver_workbench_pane.html:1807 | type=button | templates/naver_desk/pane/modal_dispatch.html |  |
| naver_workbench_pane.html <input> id=wb-cancel-po-{{ row.link_id }} | templates/admin/partials/naver_workbench_pane.html:1846 | type=checkbox | templates/naver_desk/pane/modal_cancel.html (wb-scope-pick) |  |
| naver_workbench_pane.html <select> id=wb-cancel-reason | templates/admin/partials/naver_workbench_pane.html:1891 |  | templates/naver_desk/pane/modal_cancel.html |  |
| naver_workbench_pane.html <textarea> id=wb-cancel-detail | templates/admin/partials/naver_workbench_pane.html:1899 |  | templates/naver_desk/pane/modal_cancel.html |  |
| naver_workbench_pane.html <button> id=wb-cancel-confirm 취소 보내기 | templates/admin/partials/naver_workbench_pane.html:1921 | type=button | templates/naver_desk/pane/modal_cancel.html |  |
| naver_workbench_pane.html <input> id=wb-return-po-{{ row.link_id }} | templates/admin/partials/naver_workbench_pane.html:1953 | type=checkbox | templates/naver_desk/pane/modal_return.html (wb-scope-pick) |  |
| naver_workbench_pane.html <select> id=wb-return-reason | templates/admin/partials/naver_workbench_pane.html:2018 |  | templates/naver_desk/pane/modal_return.html |  |
| naver_workbench_pane.html <input> id=wb-return-approve | templates/admin/partials/naver_workbench_pane.html:2029 | type=checkbox | templates/naver_desk/pane/modal_return.html |  |
| naver_workbench_pane.html <textarea> id=wb-return-detail | templates/admin/partials/naver_workbench_pane.html:2040 |  | templates/naver_desk/pane/modal_return.html |  |
| naver_workbench_pane.html <button> id=wb-return-confirm 반품 접수 보내기 | templates/admin/partials/naver_workbench_pane.html:2064 | type=button | templates/naver_desk/pane/modal_return.html |  |
| naver_workbench_pane.html <button> id=wb-cancel-approve-confirm 네이버로 취소 승인 보내기 | templates/admin/partials/naver_workbench_pane.html:2116 | type=button | templates/naver_desk/pane/modal_approve.html |  |
| naver_workbench_pane.html <button> id=wb-return-approve-confirm 네이버로 반품 승인 보내기 | templates/admin/partials/naver_workbench_pane.html:2161 | type=button | templates/naver_desk/pane/modal_approve.html |  |
| naver_workbench_pane.html <button> data-text={{ fill.text }} {{ fill.label }} | templates/admin/partials/naver_workbench_pane.html:2207 | type=button | templates/naver_desk/pane/modal_reject.html, frontend/naver_desk/act/return_reject.ts |  |
| naver_workbench_pane.html <button> data-label={{ fill.label }} × | templates/admin/partials/naver_workbench_pane.html:2211 | type=button | templates/naver_desk/pane/modal_reject.html, frontend/naver_desk/act/return_reject.ts 등 4곳 |  |
| naver_workbench_pane.html <textarea> id=wb-reject-reason | templates/admin/partials/naver_workbench_pane.html:2221 |  | templates/naver_desk/pane/modal_reject.html, frontend/naver_desk/list/events.ts |  |
| naver_workbench_pane.html <input> id=wb-reject-name | templates/admin/partials/naver_workbench_pane.html:2232 | type=text | templates/naver_desk/pane/modal_reject.html |  |
| naver_workbench_pane.html <button> id=wb-reject-save 이 문장 저장 | templates/admin/partials/naver_workbench_pane.html:2235 | type=button | templates/naver_desk/pane/modal_reject.html |  |
| naver_workbench_pane.html <button> id=wb-reject-confirm 반품 거부 보내기 | templates/admin/partials/naver_workbench_pane.html:2248 | type=button | templates/naver_desk/pane/modal_reject.html |  |
| naver_workbench_pane.html <button> data-kind=cancel 네이버로 취소 승인 보내기 | templates/admin/partials/naver_workbench_pane.html:2329 | type=button | templates/naver_desk/pane/modal_plan_approve.html, templates/naver_desk/pane/plans.html 등 3곳 |  |
| naver_workbench_pane.html <button> data-kind=return 네이버로 반품 승인 보내기 | templates/admin/partials/naver_workbench_pane.html:2398 | type=button | templates/naver_desk/pane/modal_plan_approve.html, templates/naver_desk/pane/plans.html 등 3곳 |  |
| naver_workbench_seek.html <a> href={{ url_for('order_edit.edit_order', order_id=row.order_id, open='erp-order') }} #{{ row.order_id }} | templates/admin/partials/naver_workbench_seek.html:43 |  | templates/naver_desk/pane/seek.html (order_edit) |  |
| naver_workbench_seek.html <button> data-link-id={{ seek_link_id }} {{ '재결제로 붙이기' if rel == 'REPAY' else '추가 | templates/admin/partials/naver_workbench_seek.html:155 | type=button | templates/naver_desk/pane/seek.html, templates/naver_desk/workbench.html 등 21곳 |  |
| naver_dispatch_strip.html <summary> class=fw-semibold | templates/measurement/partials/naver_dispatch_strip.html:31 |  | templates/naver_act/dispatch_strip.html, templates/naver_act/dispatch_strip_head.html 등 20곳 |  |
| naver_dispatch_strip.html <a> href={{ url_for('order_edit.edit_order', order_id=row.order_id, open='erp-order') }} #{{ row.order_id }} {{ row.customer }} | templates/measurement/partials/naver_dispatch_strip.html:81, templates/measurement/partials/naver_dispatch_strip.html:123, templates/measurement/partials/naver_dispatch_strip.html:138 |  | templates/naver_act/dispatch_strip_notices.html (customer) |  |
| naver_dispatch_strip.html <button> data-naver-bulk-dispatch-run | templates/measurement/partials/naver_dispatch_strip.html:159 | type=button | templates/naver_act/dispatch_strip.html, templates/naver_desk/list/bulk_dispatch.html |  |
| naver_dispatch_strip.html <a> href={{ url_for('order_edit.edit_order', order_id=oid, open='erp-order') }} #{{ oid }} | templates/measurement/partials/naver_dispatch_strip.html:184 |  | templates/naver_act/dispatch_strip.html (oid) |  |
| naver_dispatch_strip.html <button> data-naver-dispatch-retry={{ row.link_id }} 이 집 다시 보내기 | templates/measurement/partials/naver_dispatch_strip.html:216 | type=button | templates/naver_act/dispatch_strip.html, templates/naver_desk/list/bulk_dispatch.html 등 3곳 |  |
| naver_origin_dock.html <button> id=erpNaverDockFab 네이버 원본 열기 | templates/orders/partials/naver_origin_dock.html:15 | type=button | templates/naver_dock/origin.html |  |

## JS 듣는 움직임 (19)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| naver-workbench.js click | static/js/admin/naver-workbench.js:214 |  | frontend/naver_act/main.ts, frontend/naver_desk/main.ts 등 4곳 |  |
| naver-workbench.js change | static/js/admin/naver-workbench.js:215, static/js/admin/naver-workbench.js:244 |  | frontend/naver_desk/main.ts, frontend/naver_dock/events.ts 등 3곳 |  |
| naver-workbench.js keydown | static/js/admin/naver-workbench.js:217 |  | frontend/naver_desk/main.ts, frontend/naver_dock/events.ts |  |
| naver-workbench.js input | static/js/admin/naver-workbench.js:219 |  | frontend/naver_desk/main.ts, frontend/naver_dock/fill/chips.ts 등 3곳 |  |
| naver-workbench.js show.bs.modal | static/js/admin/naver-workbench.js:222 |  | frontend/naver_desk/main.ts |  |
| naver-workbench.js popstate | static/js/admin/naver-workbench.js:223 |  | frontend/naver_desk/main.ts |  |
| naver-workbench.js scroll | static/js/admin/naver-workbench.js:225, static/js/admin/naver-workbench.js:227 |  | frontend/naver_desk/main.ts |  |
| naver-workbench.js shown.bs.collapse | static/js/admin/naver-workbench.js:229 |  | frontend/naver_desk/main.ts |  |
| naver-workbench.js close | static/js/admin/naver-workbench.js:231, static/js/admin/naver-workbench.js:232 |  | frontend/naver_desk/list/rows.ts, frontend/naver_desk/main.ts 등 3곳 |  |
| naver-workbench.js hidden.bs.modal | static/js/admin/naver-workbench.js:234, static/js/admin/naver-workbench.js:2824 |  | frontend/naver_desk/lib/modals.ts, frontend/naver_desk/main.ts |  |
| naver-workbench.js resize | static/js/admin/naver-workbench.js:250 |  | frontend/naver_desk/main.ts |  |
| naver-workbench.js DOMContentLoaded | static/js/admin/naver-workbench.js:252, static/js/admin/naver-workbench.js:256 |  | frontend/naver_desk/main.ts |  |
| erp-naver-coupon.js click | static/js/orders/erp-naver-coupon.js:90, static/js/orders/erp-naver-coupon.js:91 |  | frontend/naver_dock/coupon.ts, frontend/naver_act/main.ts 등 4곳 |  |
| erp-naver-coupon.js DOMContentLoaded | static/js/orders/erp-naver-coupon.js:95 |  | frontend/naver_desk/main.ts |  |
| erp-naver-dock.js focusin | static/js/orders/erp-naver-dock.js:1141 |  | frontend/naver_dock/events.ts |  |
| erp-naver-dock.js click | static/js/orders/erp-naver-dock.js:1165 |  | frontend/naver_dock/coupon.ts, frontend/naver_dock/events.ts 등 4곳 |  |
| erp-naver-dock.js change | static/js/orders/erp-naver-dock.js:1253 |  | frontend/naver_dock/events.ts, frontend/naver_dock/fill/chips.ts 등 3곳 |  |
| erp-naver-dock.js keydown | static/js/orders/erp-naver-dock.js:1288 |  | frontend/naver_dock/events.ts, frontend/naver_desk/main.ts |  |
| erp-naver-dock.js DOMContentLoaded | static/js/orders/erp-naver-dock.js:1353 |  | frontend/naver_desk/main.ts |  |

## JS 누르는 자리 (28)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| naver-workbench.js [data-ghost-order-id] | static/js/admin/naver-workbench.js:656 |  | frontend/naver_desk/act/ghost.ts |  |
| naver-workbench.js .layout-header, .layout-global-nav, .dropdown-menu | static/js/admin/naver-workbench.js:1039 |  | frontend/naver_desk/chrome/chips.ts |  |
| naver-workbench.js .modal, .modal-backdrop, .toast-container, .wb-ask | static/js/admin/naver-workbench.js:1216 |  | frontend/naver_desk/phone/layer.ts (toast-container) |  |
| naver-workbench.js #wb-pane .wb-acts | static/js/admin/naver-workbench.js:1406 |  | frontend/naver_desk/phone/primary.ts (wb-acts) |  |
| naver-workbench.js dialog | static/js/admin/naver-workbench.js:1444, static/js/admin/naver-workbench.js:1604 |  | frontend/naver_desk/phone/primary.ts (dialog) |  |
| naver-workbench.js #wb-asheet | static/js/admin/naver-workbench.js:1529 |  | frontend/naver_desk/phone/ask.ts (wb-asheet) |  |
| naver-workbench.js .wb-ingest__cell | static/js/admin/naver-workbench.js:1535 |  | frontend/naver_desk/phone/ask.ts |  |
| naver-workbench.js .wb-hsheet__close, .wb-hsheet__dismiss | static/js/admin/naver-workbench.js:1606 |  | frontend/naver_desk/phone/sheets.ts |  |
| naver-workbench.js input.wb-pick | static/js/admin/naver-workbench.js:1992, static/js/admin/naver-workbench.js:2110 |  | frontend/naver_desk/list/events.ts, frontend/naver_desk/list/find.ts 등 3곳 |  |
| naver-workbench.js button | static/js/admin/naver-workbench.js:1998 |  | frontend/naver_desk/list/events.ts (button) |  |
| naver-workbench.js .wb-plan | static/js/admin/naver-workbench.js:2069, static/js/admin/naver-workbench.js:2144, static/js/admin/naver-workbench.js:4036 |  | frontend/naver_desk/act/reconcile.ts, frontend/naver_desk/list/events.ts |  |
| naver-workbench.js a.wb-hist-detail | static/js/admin/naver-workbench.js:2088 |  | frontend/naver_desk/list/events.ts |  |
| naver-workbench.js a.wb-row | static/js/admin/naver-workbench.js:2095 |  | frontend/naver_desk/list/events.ts, frontend/naver_desk/list/find.ts 등 7곳 |  |
| naver-workbench.js [data-wb-scope] | static/js/admin/naver-workbench.js:2117 |  | frontend/naver_desk/list/events.ts |  |
| naver-workbench.js .modal | static/js/admin/naver-workbench.js:4504 |  | frontend/naver_desk/act/claims.ts (modal) |  |
| erp-naver-coupon.js .erp-coupon-row | static/js/orders/erp-naver-coupon.js:77 |  | frontend/naver_dock/coupon.ts |  |
| erp-naver-dock.js .erp-item-row | static/js/orders/erp-naver-dock.js:1142 |  | frontend/naver_dock/events.ts, frontend/naver_dock/fill/items.ts |  |
| erp-naver-dock.js [data-naver-dock-fill-all] | static/js/orders/erp-naver-dock.js:1166 |  | frontend/naver_dock/events.ts |  |
| erp-naver-dock.js .erp-naver-dock-mount | static/js/orders/erp-naver-dock.js:1171 |  | frontend/naver_dock/events.ts, frontend/naver_dock/panel/status.ts |  |
| erp-naver-dock.js [data-naver-dock-copy] | static/js/orders/erp-naver-dock.js:1192 |  | frontend/naver_dock/events.ts |  |
| erp-naver-dock.js [data-naver-dock-row] | static/js/orders/erp-naver-dock.js:1213 |  | frontend/naver_dock/events.ts, frontend/naver_dock/panel/status.ts |  |
| erp-naver-dock.js input, select, button, a, label, textarea | static/js/orders/erp-naver-dock.js:1214 |  | frontend/naver_dock/events.ts (textarea) |  |
| erp-naver-dock.js #erpNaverDockFab | static/js/orders/erp-naver-dock.js:1224 |  | frontend/naver_dock/events.ts (erpNaverDockFab) |  |
| erp-naver-dock.js [data-naver-dock-open] | static/js/orders/erp-naver-dock.js:1224 |  | frontend/naver_dock/events.ts |  |
| erp-naver-dock.js [data-naver-dock-close] | static/js/orders/erp-naver-dock.js:1225 |  | frontend/naver_dock/events.ts |  |
| erp-naver-dock.js [data-naver-dock-done] | static/js/orders/erp-naver-dock.js:1226 |  | frontend/naver_dock/events.ts, frontend/naver_dock/panel/status.ts |  |
| erp-naver-dock.js [data-naver-dock-check] | static/js/orders/erp-naver-dock.js:1255 |  | frontend/naver_dock/events.ts, frontend/naver_dock/panel/status.ts 등 3곳 |  |
| erp-naver-dock.js [data-naver-dock-assign] | static/js/orders/erp-naver-dock.js:1272 |  | frontend/naver_dock/events.ts, frontend/naver_dock/save.ts |  |

## JS 부르는 주소 (14)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| naver-workbench.js /admin/naver-ingest/triage/pane | static/js/admin/naver-workbench.js:27 |  | frontend/naver_desk/pane/load.ts |  |
| naver-workbench.js /admin/naver-ingest/triage/detail | static/js/admin/naver-workbench.js:30 |  | frontend/naver_desk/pane/load.ts |  |
| naver-workbench.js /admin/naver-ingest/ | static/js/admin/naver-workbench.js:32 |  | frontend/naver_act/watch.ts, frontend/naver_desk/act/bulk.ts 등 9곳 |  |
| naver-workbench.js /admin/naver-ingest/triage/fulfillment-state | static/js/admin/naver-workbench.js:35 |  | frontend/naver_desk/pane/watch.ts |  |
| naver-workbench.js /admin/naver-ingest/triage/fulfillment-progress | static/js/admin/naver-workbench.js:45 |  | frontend/naver_desk/act/bulk.ts |  |
| naver-workbench.js /admin/naver-ingest/triage/refresh-progress | static/js/admin/naver-workbench.js:50 |  | frontend/naver_desk/manage/refresh_all.ts |  |
| naver-workbench.js /admin/naver-ingest/triage/refresh-running | static/js/admin/naver-workbench.js:51 |  | frontend/naver_desk/manage/refresh_all.ts |  |
| naver-workbench.js /admin/naver-ingest/backfill | static/js/admin/naver-workbench.js:57 |  | frontend/naver_desk/manage/backfill.ts |  |
| naver-workbench.js /admin/naver-ingest/backfill-state | static/js/admin/naver-workbench.js:58 |  | frontend/naver_desk/manage/backfill.ts |  |
| naver-workbench.js /admin/naver-ingest/run-state | static/js/admin/naver-workbench.js:64 |  | frontend/naver_desk/manage/run_now.ts |  |
| naver-workbench.js /order-search?q= | static/js/admin/naver-workbench.js:4551 |  | frontend/naver_desk/act/seek.ts |  |
| naver-workbench.js /admin/naver-ingest/run | static/js/admin/naver-workbench.js:4730 |  | frontend/naver_desk/manage/run_now.ts |  |
| naver-workbench.js /admin/naver-ingest/app-expiry | static/js/admin/naver-workbench.js:4982 |  | frontend/naver_desk/manage/backfill.ts |  |
| erp-naver-dock.js /admin/naver-ingest/ | static/js/orders/erp-naver-dock.js:730, static/js/orders/erp-naver-dock.js:1234 |  | frontend/naver_dock/save.ts, frontend/naver_act/watch.ts 등 9곳 |  |

## JS 붙이는 표지 (19)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| naver-workbench.js data-wb-inert | static/js/admin/naver-workbench.js:1220 |  | frontend/naver_desk/phone/layer.ts |  |
| naver-workbench.js data-link-id | static/js/admin/naver-workbench.js:1355, static/js/admin/naver-workbench.js:3545 |  | templates/naver_desk/workbench.html, frontend/naver_desk/act/origin.ts 등 21곳 |  |
| naver-workbench.js data-proxy-for | static/js/admin/naver-workbench.js:1426, static/js/admin/naver-workbench.js:1820 |  | templates/naver_desk/workbench.html, frontend/naver_desk/phone/more.ts 등 3곳 |  |
| naver-workbench.js data-row-kind | static/js/admin/naver-workbench.js:2634 |  | frontend/naver_desk/list/rows.ts, templates/naver_desk/list/queue.html 등 3곳 |  |
| naver-workbench.js data-auto | static/js/admin/naver-workbench.js:3246, static/js/admin/naver-workbench.js:3253 |  | frontend/naver_desk/act/claim_plan.ts, templates/naver_desk/pane/modal_cancel.html 등 3곳 |  |
| naver-workbench.js data-relation | static/js/admin/naver-workbench.js:3980 |  | frontend/naver_desk/act/reconcile.ts, templates/naver_desk/pane/candidates.html 등 3곳 |  |
| naver-workbench.js data-done | static/js/admin/naver-workbench.js:4122 |  | frontend/naver_desk/act/plan_result.ts, templates/naver_desk/list/head.html |  |
| naver-workbench.js data-text | static/js/admin/naver-workbench.js:4291 |  | frontend/naver_desk/act/return_reject.ts, templates/naver_desk/pane/modal_reject.html |  |
| naver-workbench.js data-label | static/js/admin/naver-workbench.js:4292, static/js/admin/naver-workbench.js:4299 |  | frontend/naver_desk/act/return_reject.ts, templates/naver_desk/list/ghosts.html 등 4곳 |  |
| naver-workbench.js data-version | static/js/admin/naver-workbench.js:4307 |  | frontend/naver_desk/act/return_reject.ts, templates/naver_desk/pane/modal_reject.html |  |
| erp-naver-coupon.js data-coupon-bound | static/js/orders/erp-naver-coupon.js:63 |  | frontend/naver_dock/coupon.ts |  |
| erp-naver-dock.js data-naver-dock-row | static/js/orders/erp-naver-dock.js:210 |  | frontend/naver_dock/panel/row.ts |  |
| erp-naver-dock.js data-naver-dock-check | static/js/orders/erp-naver-dock.js:216 |  | frontend/naver_dock/panel/row.ts |  |
| erp-naver-dock.js data-naver-dock-copy | static/js/orders/erp-naver-dock.js:242, static/js/orders/erp-naver-dock.js:359, static/js/orders/erp-naver-dock.js:369, static/js/orders/erp-naver-dock.js:493 |  | frontend/naver_dock/panel/info.ts, frontend/naver_dock/panel/row.ts 등 3곳 |  |
| erp-naver-dock.js data-naver-dock-target | static/js/orders/erp-naver-dock.js:243, static/js/orders/erp-naver-dock.js:495 |  | frontend/naver_dock/panel/row.ts, frontend/naver_dock/panel/width.ts |  |
| erp-naver-dock.js data-naver-dock-assign | static/js/orders/erp-naver-dock.js:249 |  | frontend/naver_dock/panel/row.ts |  |
| erp-naver-dock.js data-naver-dock-fill-all | static/js/orders/erp-naver-dock.js:576 |  | frontend/naver_dock/panel/panel.ts |  |
| erp-naver-dock.js data-naver-dock-close | static/js/orders/erp-naver-dock.js:588 |  | frontend/naver_dock/panel/panel.ts |  |
| erp-naver-dock.js data-naver-dock-done | static/js/orders/erp-naver-dock.js:647 |  | frontend/naver_dock/panel/panel.ts |  |

## 화면이 넘기는 주소 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| naver_workbench_pane.html data-pane-url | templates/admin/partials/naver_workbench_pane.html | {{ row.pane_url }} | templates/naver_desk/pane/origin.html |  |

## 설정 (5)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| FOMS_NAVER_AUTO_DISPATCH_ENABLED | foms/services/integrations/naver_commerce/auto_dispatch.py |  | foms/areas/naver/service/auto_dispatch_state.py (FOMS_NAVER_AUTO_DISPATCH_ENABLED) |  |
| FOMS_NAVER_AUTO_DISPATCH_AT | foms/services/integrations/naver_commerce/bulk_dispatch.py |  | foms/areas/naver/service/dispatch_preview.py (FOMS_NAVER_AUTO_DISPATCH_AT) |  |
| REDIS_URL | foms/services/integrations/naver_commerce/client.py |  | foms/areas/naver/service/client_base.py (get_dashboard_redis) |  |
| NAVER_COMMERCE_CLIENT_ID | foms/services/integrations/naver_commerce/client.py |  | foms/areas/naver/service/client.py (NAVER_COMMERCE_CLIENT_ID) |  |
| NAVER_COMMERCE_CLIENT_SECRET | foms/services/integrations/naver_commerce/client.py |  | foms/areas/naver/service/client.py (NAVER_COMMERCE_CLIENT_SECRET) |  |

## DB 칸 (130)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| users.id | foms/services/integrations/naver_commerce/accounts.py, foms/services/integrations/naver_commerce/auto_assign.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/claim_watch.py, foms/areas/naver/queries/holdbox.py 등 3곳 |  |
| users.username | foms/services/integrations/naver_commerce/accounts.py, foms/services/integrations/naver_commerce/auto_assign.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/queries/holdbox.py, foms/areas/naver/service/accounts.py |  |
| users.team | foms/services/integrations/naver_commerce/accounts.py |  | foms/areas/naver/service/accounts.py |  |
| users.is_active | foms/services/integrations/naver_commerce/accounts.py, foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_assign.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/queries/admins.py, foms/areas/naver/queries/claim_watch.py 등 3곳 |  |
| notifications.order_id | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/app_expiry.py |  |
| notifications.notification_type | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/app_expiry.py, foms/areas/naver/service/auto_dispatch.py |  |
| notifications.target_type | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/app_expiry.py, foms/areas/naver/service/auto_dispatch.py 등 3곳 |  |
| notifications.target_role | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/app_expiry.py, foms/areas/naver/service/auto_dispatch.py 등 3곳 |  |
| notifications.is_urgent | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/app_expiry.py, foms/areas/naver/service/auto_dispatch.py |  |
| notifications.title | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/app_expiry.py, foms/areas/naver/service/auto_dispatch.py |  |
| notifications.message | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/app_expiry.py, foms/areas/naver/service/auto_dispatch.py |  |
| notifications.facts | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/app_expiry.py, foms/areas/naver/service/auto_dispatch.py |  |
| notifications.created_at | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/app_expiry.py, foms/areas/naver/service/auto_dispatch.py |  |
| system_settings.setting_key | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/backfill.py, foms/services/integrations/naver_commerce/reject_templates.py, foms/services/integrations/naver_commerce/settle_sync.py, foms/services/integrations/naver_commerce/watermark.py |  | foms/core/settings.py, foms/services/sales_commission/settings.py |  |
| system_settings.setting_value | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/backfill.py, foms/services/integrations/naver_commerce/reject_templates.py, foms/services/integrations/naver_commerce/settle_sync.py, foms/services/integrations/naver_commerce/watermark.py |  | foms/core/settings.py |  |
| system_settings.description | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/backfill.py, foms/services/integrations/naver_commerce/reject_templates.py, foms/services/integrations/naver_commerce/settle_sync.py, foms/services/integrations/naver_commerce/watermark.py |  | foms/core/settings.py |  |
| system_settings.version | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/backfill.py, foms/services/integrations/naver_commerce/reject_templates.py, foms/services/integrations/naver_commerce/settle_sync.py, foms/services/integrations/naver_commerce/watermark.py |  | foms/core/settings.py |  |
| users.role | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/queries/admins.py |  |
| users.created_at | foms/services/integrations/naver_commerce/app_expiry.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/refresh_all.py |  |
| order_assignments.id | foms/services/integrations/naver_commerce/auto_assign.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/claim_watch.py, foms/areas/naver/queries/holdbox.py 등 3곳 |  |
| order_assignments.order_id | foms/services/integrations/naver_commerce/auto_assign.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/claim_watch.py, foms/areas/naver/queries/holdbox.py 등 3곳 |  |
| order_assignments.domain | foms/services/integrations/naver_commerce/auto_assign.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/claim_watch.py, foms/areas/naver/queries/holdbox.py 등 3곳 |  |
| order_assignments.user_id | foms/services/integrations/naver_commerce/auto_assign.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/holdbox.py, foms/areas/naver_desk/queries/history_scope.py |  |
| order_assignments.active | foms/services/integrations/naver_commerce/auto_assign.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/claim_watch.py, foms/areas/naver/queries/holdbox.py 등 3곳 |  |
| users.name | foms/services/integrations/naver_commerce/auto_assign.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/queries/holdbox.py, foms/areas/naver/queries/refresh_all.py |  |
| security_logs.user_id | foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/queries/refresh_all.py, foms/areas/naver/service/auto_dispatch.py |  |
| security_logs.message | foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/auto_dispatch.py |  |
| security_logs.action | foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/queries/refresh_all.py, foms/areas/naver/service/auto_dispatch.py |  |
| security_logs.target_type | foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/auto_dispatch.py |  |
| security_logs.detail | foms/services/integrations/naver_commerce/auto_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/queries/refresh_all.py, foms/areas/naver/service/auto_dispatch.py |  |
| external_order_links.id | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/dock.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/grouping.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/services/integrations/naver_commerce/settle_sync.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/household_links.py, foms/areas/naver/queries/order_links.py 등 23곳 |  |
| external_order_links.channel | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/dock.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/services/integrations/naver_commerce/settle_sync.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/claim_watch.py, foms/areas/naver/queries/collected_links.py 등 23곳 |  |
| external_order_links.order_id | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/dock.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/services/integrations/naver_commerce/settle_sync.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/dispatch_candidates.py, foms/areas/naver/queries/order_links.py 등 15곳 |  |
| external_order_links.external_order_no | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/dock.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/grouping.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/household_links.py, foms/areas/naver/queries/order_links.py 등 18곳 |  |
| external_order_links.raw_snapshot | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/dock.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/order_links.py, foms/areas/naver/queries/refresh_all.py 등 9곳 |  |
| external_order_links.sync_status | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/promotion.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/service/order_discard.py, foms/areas/naver/service/promotion.py 등 7곳 |  |
| external_order_links.failure_reason | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/promotion.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/routes/run.py, foms/areas/naver/service/attach.py 등 6곳 |  |
| external_order_links.relation | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/dock.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/order_links.py, foms/areas/naver/service/order_discard.py 등 5곳 |  |
| external_order_links.place_order_status | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/ingest.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/service/ingest_feed.py, foms/areas/naver_desk/queries/counts.py 등 5곳 |  |
| external_order_links.recipient_name | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/ingest.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/unlinked_matches.py, foms/areas/naver_desk/queries/history_scope.py |  |
| external_order_links.recipient_phone_digits | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/ingest.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/unlinked_matches.py, foms/areas/naver_desk/queries/history_scope.py |  |
| external_order_links.orderer_phone_digits | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/ingest.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/unlinked_matches.py, foms/areas/naver_desk/queries/history_scope.py |  |
| external_order_links.triage_state | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/dock.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/order_links.py, foms/areas/naver/queries/refresh_all.py 등 6곳 |  |
| external_order_links.created_at | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/order_links.py, foms/areas/naver/queries/refresh_all.py 등 9곳 |  |
| orders.id | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/services/integrations/naver_commerce/repay_reconcile.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/attach_candidates.py, foms/areas/naver/queries/dispatch_candidates.py 등 13곳 |  |
| orders.received_date | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py |  | foms/areas/naver/queries/dispatch_candidates.py |  |
| orders.customer_name | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/attach_candidates.py, foms/areas/naver/queries/dispatch_candidates.py 등 5곳 |  |
| orders.phone | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/unlinked_matches.py, foms/areas/naver_desk/queries/history_scope.py |  |
| orders.created_at | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver/queries/attach_candidates.py |  |
| orders.measurement_completed | foms/services/integrations/naver_commerce/bulk_dispatch.py |  | foms/areas/naver/service/dispatch_targets.py |  |
| orders.structured_data | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/services/integrations/naver_commerce/repay_reconcile.py |  | foms/areas/naver/queries/dispatch_candidates.py |  |
| orders.erp_phone_digits | foms/services/integrations/naver_commerce/bulk_dispatch.py, foms/services/integrations/naver_commerce/order_candidates.py |  | foms/areas/naver/queries/attach_candidates.py, foms/areas/naver/queries/unlinked_matches.py |  |
| order_schedule_dates.id | foms/services/integrations/naver_commerce/bulk_dispatch.py |  | foms/areas/naver/service/dispatch_targets.py |  |
| order_schedule_dates.order_id | foms/services/integrations/naver_commerce/bulk_dispatch.py |  | foms/areas/naver/service/dispatch_targets.py |  |
| order_schedule_dates.kind | foms/services/integrations/naver_commerce/bulk_dispatch.py |  | foms/areas/naver/service/dispatch_targets.py |  |
| order_schedule_dates.date | foms/services/integrations/naver_commerce/bulk_dispatch.py |  | foms/areas/naver/service/dispatch_targets.py |  |
| external_order_links.external_id | foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/dock.py, foms/services/integrations/naver_commerce/fulfillment.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/services/integrations/naver_commerce/settle_sync.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/claim_watch.py, foms/areas/naver/queries/collected_links.py 등 8곳 |  |
| external_order_links.group_key | foms/services/integrations/naver_commerce/claim_watch.py, foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/grouping.py, foms/services/integrations/naver_commerce/ingest.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/order_links.py, foms/areas/naver/service/grouping.py 등 7곳 |  |
| external_order_links.product_order_status | foms/services/integrations/naver_commerce/claim_watch.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver/queries/refresh_all.py, foms/areas/naver_desk/queries/list_snapshot.py |  |
| notifications.id | foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/claim_notify.py |  |
| notifications.target_user_id | foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/service/claim_notify.py |  |
| security_logs.id | foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/queries/refresh_all.py |  |
| security_logs.timestamp | foms/services/integrations/naver_commerce/claim_watch.py |  | foms/areas/naver/queries/refresh_all.py |  |
| external_order_links.reviewed_at | foms/services/integrations/naver_commerce/dock.py, foms/services/integrations/naver_commerce/ingest.py, foms/web/admin/naver_ingest.py, foms/web/admin/naver_list_snapshot.py |  | foms/areas/naver_desk/queries/links.py, foms/areas/naver_desk/queries/list_snapshot.py 등 3곳 |  |
| external_order_links.claim_status | foms/services/integrations/naver_commerce/ghost_orders.py |  | foms/areas/naver/service/ghost_orders.py |  |
| external_order_links.claim_type | foms/services/integrations/naver_commerce/ghost_orders.py |  | foms/areas/naver/service/ghost_orders.py |  |
| external_order_links.payment_amount | foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py |  | foms/areas/naver/service/ghost_orders.py |  |
| orders.options | foms/services/integrations/naver_commerce/ghost_orders.py |  | foms/areas/naver/service/ghost_orders.py |  |
| orders.status | foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py, foms/services/integrations/naver_commerce/promotion.py, foms/services/integrations/naver_commerce/repay_reconcile.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver_desk/queries/counts.py |  |
| orders.manager_name | foms/services/integrations/naver_commerce/ghost_orders.py |  | foms/areas/naver/service/ghost_orders.py |  |
| orders.payment_amount | foms/services/integrations/naver_commerce/ghost_orders.py, foms/services/integrations/naver_commerce/order_candidates.py |  | foms/areas/naver/service/ghost_orders.py, foms/areas/naver/service/order_candidates.py |  |
| orders.address | foms/services/integrations/naver_commerce/order_candidates.py |  | foms/areas/naver/queries/attach_candidates.py |  |
| orders.product | foms/services/integrations/naver_commerce/order_candidates.py |  | foms/areas/naver/service/order_candidates.py |  |
| orders.deleted_at | foms/services/integrations/naver_commerce/promotion.py, foms/services/integrations/naver_commerce/repay_reconcile.py, foms/web/admin/naver_ingest.py |  | foms/areas/naver_desk/queries/counts.py |  |
| orders.is_erp_order | foms/services/integrations/naver_commerce/promotion.py |  | foms/services/erp_dashboard_search.py, foms/services/orders/open_order_lookup.py 등 3곳 |  |
| naver_settle_case.id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_case.channel | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_case.search_date | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_case.settle_basis_date | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_case.settle_expect_date | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_case.order_id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_case.synced_at | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_case.sync_run_id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_commission.id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_commission.channel | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_commission.search_date | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_commission.settle_basis_date | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_commission.settle_expect_date | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_commission.synced_at | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_commission.sync_run_id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_daily.id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_daily.channel | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_daily.settle_expect_date | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_settle_daily.synced_at | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_daily.sync_run_id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_settle_sync_runs.id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py |  |
| naver_settle_sync_runs.channel | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_settle_sync_runs.started_at | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_settle_sync_runs.finished_at | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_settle_sync_runs.status | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_settle_sync_runs.trigger | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_settle_sync_runs.actor_user_id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_settle_sync_runs.scope | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_settle_sync_runs.stats | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_settle_sync_runs.error | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_settle_sync_runs.dry_run | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_sync.py |  |
| naver_vat_case.id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_vat_case.channel | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_vat_case.settle_basis_date | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_vat_case.order_id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_vat_case.status | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_vat_case.synced_at | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_vat_case.sync_run_id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_vat_daily.id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_vat_daily.channel | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_vat_daily.settle_basis_date | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/service/settle_parts.py |  |
| naver_vat_daily.synced_at | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| naver_vat_daily.sync_run_id | foms/services/integrations/naver_commerce/settle_sync.py |  | foms/areas/naver/queries/settle.py (sync_run_id) |  |
| external_order_links.reviewed_by_user_id | foms/web/admin/naver_ingest.py |  | foms/areas/naver_act/routes/create.py (reviewed_by_user_id) |  |
| order_events.id | foms/web/admin/naver_ingest.py |  | foms/areas/naver_act/service/claim_send.py |  |
| order_events.order_id | foms/web/admin/naver_ingest.py |  | foms/areas/naver_act/service/claim_send.py, foms/areas/naver_act/service/links.py |  |
| order_events.event_type | foms/web/admin/naver_ingest.py |  | foms/areas/naver_act/service/claim_send.py, foms/areas/naver_act/service/links.py |  |
| order_events.payload | foms/web/admin/naver_ingest.py |  | foms/areas/naver_act/service/claim_send.py, foms/areas/naver_act/service/links.py |  |
| order_events.created_by_user_id | foms/web/admin/naver_ingest.py |  | foms/areas/naver_act/service/claim_send.py, foms/areas/naver_act/service/links.py |  |
| order_events.created_at | foms/web/admin/naver_ingest.py |  | foms/services/order_payment_history.py, foms/services/orders/assignment.py 등 4곳 |  |
| order_freelancer_links.id | foms/web/admin/naver_ingest.py |  | foms/areas/naver_desk/queries/history_scope.py |  |
| order_freelancer_links.order_id | foms/web/admin/naver_ingest.py |  | foms/areas/naver_desk/queries/history_scope.py |  |
| order_freelancer_links.user_id | foms/web/admin/naver_ingest.py |  | foms/areas/naver_desk/queries/history_scope.py |  |
| order_freelancer_links.relation | foms/web/admin/naver_ingest.py |  | foms/areas/naver_desk/queries/history_scope.py (OrderFreelancerLink) |  |
| order_freelancer_links.created_at | foms/web/admin/naver_ingest.py |  | foms/areas/naver_desk/queries/history_scope.py (OrderFreelancerLink) |  |
