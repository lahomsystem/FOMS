"""새 주문 화면 시험이 찾는 파일 이름과 글을 옛 자리와 새 자리로 적은 표(order_new 스위치를 따른다)."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths
from tests.support.order_edit_paths import SHEET_FILES

_SHEET_SOURCE = "frontend/order_new/add/order-sheet.ts"

_TABLE = AreaPaths("order_new", {}, {}, {
    **SHEET_FILES,
    "WIZARD_SAME_CUSTOMER_JS": ("js/foms/wizard-same-customer.js", "dist/order-new.js"),
    "ADD_PAGE_ORDER": (
        ("window.__ERP_PAYMENT_ICON_URLS", "js/orders/erp-order-shared.js", 'id="erp-order-config"',
         "var ERP_ORDER_ENABLED = _aoCfg ? safeJsonParse(_aoCfg.getAttribute('data-erp-order-enabled'), false) : false;",
         "window.__ERP_ORDER_DRAFT_MODE = true;"),
        ("dist/order-new-add.js", "dist/order-edit.js", 'id="erp-order-config"', 'data-erp-order-enabled="true"',
         'data-erp-order-draft-mode="true"'),
    ),
    # 옛 화면이 화면 글에 바로 적던 값을 새 화면은 이 파일이 둔다.
    "SHEET_SOURCE_NEEDLES": (
        (),
        ((_SHEET_SOURCE, "readFlag('data-erp-order-enabled', false)"),
         (_SHEET_SOURCE, "window.__ERP_ORDER_DRAFT_MODE = true;")),
    ),
    "OPEN_ORDER_TAB": (
        ("", "", ("openTarget === 'erp-order'",)),
        ("dist/order-new-add.js", _SHEET_SOURCE, ("get('open') !== 'erp-order'",)),
    ),
})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
