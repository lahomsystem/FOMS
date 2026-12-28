"""AS 저장 구역의 주소."""

from __future__ import annotations

from foms.areas.as_visits.routes import (
    billing,
    close_no_visit,
    fault,
    log,
    register,
    sales_delivery,
    schedule_link,
    visit,
)

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_as.api_as_register": register.api_as_register,
    "erp_orders_as.api_as_finish_ask": register.api_as_finish_ask,
    "erp_orders_as.api_as_schedule": visit.api_as_schedule,
    "erp_orders_as.api_as_start": visit.api_as_start,
    "erp_orders_as.api_as_complete": visit.api_as_complete,
    "erp_orders_as.api_as_reopen": visit.api_as_reopen,
    "erp_orders_as.api_as_cancel": visit.api_as_cancel,
    "erp_orders_as.api_as_billing": billing.api_as_billing,
    "erp_orders_as.api_as_upload_anchor": log.api_as_upload_anchor,
    "erp_orders_as.api_as_log_append": log.api_as_log_append,
    "erp_orders_as.api_as_verdict": log.api_as_verdict,
    "erp_orders_as.api_as_log_patch": log.api_as_log_patch,
    "erp_orders_as.api_as_log_delete": log.api_as_log_delete,
    "erp_orders_as.api_as_fault": fault.api_as_fault,
    "erp_orders_as.api_as_close_no_visit": close_no_visit.api_as_close_no_visit,
    "erp_orders_as.api_as_schedule_link": schedule_link.api_as_schedule_link,
    "erp_orders_as.api_as_sales_delivery": sales_delivery.api_as_sales_delivery,
}
