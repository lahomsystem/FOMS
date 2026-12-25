"""영업 수수료 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE = {
    # adjust
    "compute_adjustments": (
        "foms.services.sales_commission.adjust:compute_adjustments",
        "foms.areas.commission.service.adjust:compute_adjustments",
    ),
    # calc
    "calc": ("foms.services.sales_commission.calc", "foms.areas.commission.service.calc"),
    # closing
    "ClosingError": (
        "foms.services.sales_commission.closing:ClosingError",
        "foms.areas.commission.service.closing:ClosingError",
    ),
    "cancel_closing": (
        "foms.services.sales_commission.closing:cancel_closing",
        "foms.areas.commission.service.closing:cancel_closing",
    ),
    "close_month": (
        "foms.services.sales_commission.closing:close_month",
        "foms.areas.commission.service.closing:close_month",
    ),
    "closing": ("foms.services.sales_commission.closing", "foms.areas.commission.service.closing"),
    "closing_for_month": (
        "foms.services.sales_commission.closing:closing_for_month",
        "foms.areas.commission.service.closing:closing_for_month",
    ),
    "list_closings": (
        "foms.services.sales_commission.closing:list_closings",
        "foms.areas.commission.service.closing:list_closings",
    ),
    "mark_paid": (
        "foms.services.sales_commission.closing:mark_paid",
        "foms.areas.commission.service.closing:mark_paid",
    ),
    "preview_closing": (
        "foms.services.sales_commission.closing:preview_closing",
        "foms.areas.commission.service.closing:preview_closing",
    ),
    # deduction_notify
    "deduction_notify": (
        "foms.services.sales_commission.deduction_notify",
        "foms.areas.commission.service.deduction_notify",
    ),
    # export
    "HEADERS": ("foms.services.sales_commission.export:HEADERS", "foms.areas.commission.service.export:HEADERS"),
    "build_closing_csv": (
        "foms.services.sales_commission.export:build_closing_csv",
        "foms.areas.commission.service.export:build_closing_csv",
    ),
    "export_filename": (
        "foms.services.sales_commission.export:export_filename",
        "foms.areas.commission.service.export:export_filename",
    ),
    # read_model
    "COMMISSION_SD_SPEC": (
        "foms.services.sales_commission.read_model:COMMISSION_SD_SPEC",
        "foms.areas.commission.service.read_model:COMMISSION_SD_SPEC",
    ),
    "closed_order_ids": (
        "foms.services.sales_commission.read_model:closed_order_ids",
        "foms.areas.commission.queries.rows:closed_order_ids",
    ),
    "commission_row_for_order": (
        "foms.services.sales_commission.read_model:commission_row_for_order",
        "foms.areas.commission.service.read_model:commission_row_for_order",
    ),
    "commission_rows": (
        "foms.services.sales_commission.read_model:commission_rows",
        "foms.areas.commission.service.read_model:commission_rows",
    ),
    # sales_commission
    "my_page": ("foms.web.sales_commission", "foms.areas.commission.routes.page"),
}

_PATCHES: dict[str, tuple[str, str]] = {}

_FILES: dict[str, tuple[str, str]] = {
    # templates · static 아래 경로
    "SETTINGS_SCRIPT": ("js/admin/sales-freelancers.js", "dist/commission-settings.js"),
    "MY_TEMPLATE": ("sales_commission/my_commission.html", "commission/my.html"),
    "MY_SCRIPT": ("js/sales_commission/my-commission-drawings.js", "dist/commission-my.js"),
    "MY_STYLE": ("css/contexts/sales_commission/my-commission.css", "dist/commission-my.css"),
    "TAB_SCRIPT": ("js/settlement/commission.js", "dist/commission.js"),
    "TAB_STYLE": ("css/settlement/settlement-commission.css", "dist/commission.css"),
}

_TABLE = AreaPaths("commission", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """시험이 바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
