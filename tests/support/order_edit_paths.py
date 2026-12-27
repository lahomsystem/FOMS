"""주문서 화면 시험이 찾는 파일 이름과 글을 옛 자리와 새 자리로 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths, FilePlace

_BUNDLE = "dist/order-edit.js"
_STYLE = "dist/order-edit.css"
_SRC = "frontend/order_edit"


def _js(name: str) -> FilePlace:
    """주문서 옛 스크립트 하나가 새 화면에서는 주문서 묶음에 들어간다."""
    return (f"js/orders/{name}.js", _BUNDLE)


def _css(name: str) -> FilePlace:
    return (f"css/orders/{name}.css", _STYLE)


#: 주문 수정 화면과 새 주문 화면이 함께 쓰는 주문서의 이름들
SHEET_FILES: dict[str, FilePlace] = {
    "SHARED_JS": _js("erp-order-shared"),
    "AUTOSAVE_JS": _js("erp-order-autosave"),
    "SAME_CUSTOMER_JS": _js("erp-same-customer-notice"),
    "WDC_SPLIT_JS": _js("erp-wdc-split"),
    "WDC_SPLIT_CSS": _css("erp-wdc-split"),
    # 주문서가 꼭 실어야 하는 파일. 하나라도 빠지면 화면에서 그 일이 아무 말 없이 안 된다.
    "FORM_ASSETS": (
        ("js/orders/erp-channel-push-confirm.js", "js/cs/as-push-confirm.js", "js/orders/erp-order-shared.js",
         "js/cs/as-attachment-order.js", "js/orders/erp-alimtalk-send.js", "js/orders/erp-alimtalk-trace.js",
         "js/orders/erp-share.js", "css/orders/erp-share.css", "js/foms/foms-reason-sheet.js",
         "css/orders/erp-channel-push.css", "css/orders/erp-items-master-detail.css",
         "js/orders/erp-items-master-detail.js", "js/orders/estimate-preview.js"),
        (_BUNDLE, "js/cs/as-push-confirm.js", "js/cs/as-attachment-order.js", "js/orders/erp-alimtalk-send.js",
         "js/orders/erp-alimtalk-trace.js", "js/orders/erp-share.js", "css/orders/erp-share.css",
         "js/foms/foms-reason-sheet.js", _STYLE),
    ),
    # 화면에 적히는 순서. 단계 옮기기 스크립트는 order_stage 스위치를 따라 따로 끼운다(아래 form_order).
    # 단계 옮기기 스크립트 (앞에 나올 글, 뒤에 나올 글). 그 스크립트는 order_stage 스위치를 따라 사이에 끼운다.
    "FORM_ORDER": (
        (("window.__ERP_PAYMENT_ICON_URLS", "js/orders/erp-channel-push-confirm.js", "js/cs/as-push-confirm.js",
          "js/orders/erp-order-shared.js"),
         ("js/runtime/column-resizer.js", "js/orders/estimate-preview.js", "js/orders/estimate-table-columns.js")),
        (("js/cs/as-push-confirm.js", "js/runtime/column-resizer.js", _BUNDLE), ()),
    ),
    # 결제 아이콘 주소를 화면이 건네는 글
    "PAY_ICONS": ("window.__ERP_PAYMENT_ICON_URLS", "data-pay-icon-deposit-confirmed="),
    # 새 화면에서는 한 묶음 안에서 부르는 순서가 옛 스크립트를 싣던 순서를 대신한다.
    "MAIN_CALLS": (
        (),
        ("startPushConfirm(", "startErpOrderShared(", "startEstimatePreview(", "startEstimateColumns("),
    ),
    "ESTIMATE_SOURCES": (
        ("static/js/orders/estimate-preview.js",),
        (f"{_SRC}/estimate/html2canvas.ts", f"{_SRC}/estimate/mobile-preview.ts", f"{_SRC}/estimate/words.ts"),
    ),
    "ESTIMATE_NEEDLES": (
        ("html2canvas.min.js", "document.createElement('script')",
         "navigator.share({ files: [file], title: filename })", "navigator.canShare({ files: [file] })",
         "function _estimateImageToFile(", "err.name === 'AbortError'",
         "_setupEstimatePreviewSaveBtn(dataUrl, opts.filename)"),
        ("html2canvas.min.js", "document.createElement('script')",
         "navigator.share({ files: [file], title: filename })", "navigator.canShare({ files: [file] })",
         "function estimateImageToFile(", "?.name === 'AbortError'", "setupPhotoSaveButton(dataUrl, filename)"),
    ),
}

_TABLE = AreaPaths("order_edit", {}, {}, {
    **SHEET_FILES,
    "AS_DRAWING_JS": _js("erp-as-drawing-panel"),
    "MEASURE_DONE_JS": _js("erp-measure-done"),
    "CONSTRUCTION_ONLY_JS": _js("erp-construction-only"),
    "CONSTRUCTION_DONE_JS": _js("erp-item-construction-done"),
    "DRIFT_BANNER_JS": ("js/orders/as-drift-banner.js", "dist/order-edit-as-drift.js"),
    "EDIT_EMBEDDED_CSS": _css("erp-edit-embedded"),
    "DRIFT_BANNER_PARTIAL": ("templates/orders/partials/as_drift_banner.html",
                             "templates/order_edit/panels/as_drift_banner.html"),
    "SEND_TRACE_ASSETS": (("css/orders/erp-send-trace.css", "js/orders/erp-send-trace.js"), (_STYLE, _BUNDLE)),
    "EDIT_PAGE_ORDER": (
        ('id="erp-order-config"', "window.__ERP_PAYMENT_ICON_URLS", "js/orders/erp-order-shared.js",
         "window.__ERP_ORDER_DRAFT_MODE = false;"),
        ('id="erp-order-config"', 'data-erp-order-draft-mode="false"', "data-pay-icon-deposit-confirmed=", _BUNDLE),
    ),
    # 새 화면이 결제 아이콘 주소를 내놓는 자리(옛 화면은 화면 글에 바로 적었다)
    "PAGE_VALUES_NEEDLE": (
        ("static/js/orders/erp-order-shared.js", "__ERP_PAYMENT_ICON_URLS"),
        (f"{_SRC}/shared/page-values.ts", "offer('__ERP_PAYMENT_ICON_URLS'"),
    ),
    # ?open= 탭 열기: (화면에 있어야 할 글, 글을 찾을 파일 — 빈 글자면 화면에서 찾는다, 찾을 글)
    "OPEN_ORDER_TAB": (
        ("", "", ("openTarget !== 'erp-order'", "bootstrap.Tab.getOrCreateInstance(btn).show()")),
        (_BUNDLE, f"{_SRC}/page/open-tab.ts", ("target !== 'erp-order'", "tabs.getOrCreateInstance(button).show()")),
    ),
    "OPEN_ESTIMATE_TAB": (
        ("", "", ("openTarget === 'erp-estimate'",)),
        (_BUNDLE, f"{_SRC}/page/open-tab.ts", ("target !== 'erp-estimate'",)),
    ),
})

# 단계 옮기기 두 스크립트는 새 주문서 템플릿이 order_stage 스위치를 보고 고른다.
_STAGE = AreaPaths("order_stage", {}, {}, {
    "STAGE_JS": ("js/orders/erp-stage-override.js", "dist/order-stage.js"),
    "ADMIN_OVERRIDE_JS": ("js/foms/foms-admin-override.js", "dist/order-stage-admin-ask.js"),
})

_DETAIL = AreaPaths("order_detail", {}, {}, {"IS_NEW": ("", "새 상세")})


def stage_script(screen: Any, name: str) -> str:
    """옛 주문서 템플릿은 늘 옛 스크립트를 싣는다. 새 주문서일 때만 order_stage 스위치를 본다."""
    new_sheet = screen.SHARED_JS == _BUNDLE
    return _STAGE.get(name) if new_sheet else _STAGE.files[name][0]


def detail_admin_ask() -> str:
    """휴대폰 주문 상세가 싣는, 관리자가 억지로 넘길 때 다시 묻는 스크립트. 새 상세일 때만 order_stage 스위치를 본다."""
    names = _STAGE.files["ADMIN_OVERRIDE_JS"]
    return _STAGE.get("ADMIN_OVERRIDE_JS") if _DETAIL.get("IS_NEW") else names[0]


def form_order(screen: Any) -> tuple[str, ...]:
    """주문서 화면에 차례대로 나와야 하는 글."""
    before, after = screen.FORM_ORDER
    return (*before, stage_script(screen, "STAGE_JS"), *after)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
