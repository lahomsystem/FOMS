"""도면 상세 구역 시험이 부르거나 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

import re
from pathlib import Path
from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_PAGE = "foms.web.drawing.workbench"
_BLUEPRINT = "foms.services.orders.blueprint_projection"
_NEW = "foms.areas.drawing_detail"

_CODE = {
    "_build_handoff_files": (f"{_PAGE}:_build_handoff_files", f"{_NEW}.routes.detail_page:_build_handoff_files"),
    "_build_order_change_line": (f"{_PAGE}:_build_order_change_line", f"{_NEW}.service.detail_order_change:_build_order_change_line"),
    "build_customer_send_view": (f"{_PAGE}:build_customer_send_view", f"{_NEW}.service.detail_cards:build_customer_send_view"),
    **{name: (f"{_PAGE}:{name}", f"{_NEW}.service.detail_page:{name}")
       for name in ("_event_target_files", "_history_event_at_text", "_history_file_names", "_revision_reference_files", "_target_files_text")},
    **{name: (f"{_PAGE}:{name}", f"{_NEW}.service.detail_page:{name.lstrip('_')}")
       for name in ("_build_detail_history", "_build_handoff_thread")},
    **{name: (f"{_BLUEPRINT}:{name}", f"{_NEW}.service.blueprint:{name}")
       for name in ("clear_current_blueprint", "derive_object_key", "get_current_blueprint", "set_current_blueprint")},
    **{name: (f"{_BLUEPRINT}:{name}", f"{_NEW}.service.blueprint_backfill:{name}")
       for name in ("apply_blueprint_backfill", "classify_blueprint_scalar", "remove_backfill_projection", "verify_blueprint_coverage")},
}

_PATCHES = {
    "detail_render": (f"{_PAGE}:render_template", f"{_NEW}.routes.detail_page:render_template"),
    "detail_fix_progress": (f"{_PAGE}:fix_progress_view", f"{_NEW}.service.detail_cards:fix_progress_view"),
}

_OLD_BODY = "templates/drawing/partials/workbench_detail_body.html"
_LINKS = "css/contexts/drawing"
_FILES = {
    # 화면을 그릴 때 부르는 템플릿 이름. 바로 열 때 것과 갈아 끼울 때 것.
    "PAGE_TEMPLATES": (("drawing/workbench_detail.html", "drawing/workbench_detail_fragment.html"),
                       ("drawing_detail/workbench_detail.html", "drawing_detail/workbench_detail_fragment.html")),
    # 두 템플릿을 고르는 코드. 저장소 맨 위에서 본 경로.
    "DETAIL_ROUTE": ("foms/web/drawing/workbench.py", "foms/areas/drawing_detail/routes/detail_page.py"),
    # 저장소 맨 위에서 본 경로.
    "BODY": (_OLD_BODY, "templates/drawing_detail/workbench_detail_body.html"),
    # 화면에 싣는 파일. static 아래 경로.
    "HANDOVER_STYLE": (f"{_LINKS}/workbench-final-handover.css", "dist/drawing-base-workbench-final-handover.css"),
    "FIX_STYLE": (f"{_LINKS}/workbench-fix.css", "dist/drawing-base-workbench-fix.css"),
    "FACTORY_STYLE": (f"{_LINKS}/sheet-factory.css", "dist/drawing-base-sheet-factory.css"),
    "FACTORY_PICK_STYLE": (f"{_LINKS}/hotfix-factory-pick.css", "dist/drawing-base-hotfix-factory-pick.css"),
    "ITEM_LINK_STYLE": (f"{_LINKS}/drawing-item-link.css", "dist/drawing-detail-item-link.css"),
    **{name: (f"js/{old}.js", f"dist/{new}.js") for name, old, new in (
        ("HANDOFF_SCRIPT", "foms/drawing-handoff", "drawing-detail-handoff"),
        ("AS_SCRIPT", "drawing/workbench-as", "drawing-detail-as"),
        ("ORDER_CHANGE_SCRIPT", "drawing/order-change-banner", "drawing-detail-order-change"),
        ("FIX_PICKS_SCRIPT", "drawing/drawing-fix-picks", "drawing-base-fix-picks"),
        ("TRANSFER_FIX_SCRIPT", "drawing/workbench-transfer-fix", "drawing-detail-transfer-fix"),
        ("ITEM_LINK_SCRIPT", "drawing/drawing-item-link", "drawing-detail-item-link"),
        ("REMOVE_ONE_SCRIPT", "foms/drawing-remove-one", "drawing-base-items"),
        ("FACTORY_SCRIPT", "drawing/sheet-factory", "drawing-base-sheet-factory"),
        ("DETAIL_FACTORY_SCRIPT", "drawing/workbench-sheet-factory", "drawing-detail-sheet-factory"),
        ("FACTORY_PICK_SCRIPT", "drawing/hotfix-factory-pick", "drawing-base-hotfix-factory-pick"),
        ("ROOM_PUSH_SCRIPT", "drawing/as-room-push", "drawing-base-as-room-push"),
        ("REMAKE_SCRIPT", "drawing/workbench-remake", "drawing-detail-remake"),
        ("FIX_SCRIPT", "drawing/workbench-drawing-fix", "drawing-detail-fix"),
        ("FACTORY_REQUEST_SCRIPT", "drawing/workbench-factory-request", "drawing-detail-factory-request"),
        ("CANCEL_WARN_SCRIPT", "foms/drawing-cancel-warn-mobile", "drawing-detail-cancel-warn-mobile"),
        ("FINAL_PEN_SCRIPT", "drawing/foms-drawing-final-pen", "drawing-detail-final-pen"),
    )},
    "REMAKE_STYLE": (f"{_LINKS}/workbench-remake.css", "dist/drawing-base-workbench-remake.css"),
    # 교체 대상 그림 모양을 적은 원본 파일. 저장소 맨 위에서 본 경로.
    "ITEM_LINK_SOURCE": (f"static/{_LINKS}/drawing-item-link.css", "frontend/drawing_detail/css/item-link.css"),
    # 펜 최종 확인이 확대 · 기록 스크립트를 받는 자리. (파일, 그 안에 있어야 하는 글) 들.
    "PEN_ZOOM_LOAD": ((("templates/drawing/partials/workbench_final_pen.html", "data-js-zoom"),),
                      (("templates/drawing_detail/workbench_final_pen.html", "dist/drawing-detail-final-pen.js"),
                       ("frontend/drawing_detail/cards/final-pen-gestures.ts", "from './final-pen-zoom'"))),
    "PEN_NOTE_LOAD": ((("templates/drawing/partials/workbench_final_pen.html", "js/drawing/foms-drawing-final-pen-note.js"),
                       ("templates/drawing/partials/workbench_final_pen.html", "data-js-note")),
                      (("templates/drawing_detail/workbench_final_pen.html", "dist/drawing-detail-final-pen.js"),
                       ("frontend/drawing_detail/cards/final-pen.ts", "from './final-pen-note'"))),
}

# 고객에게 보내기 · 확인받음 · 제품 취소 · 수정 요청 고치기 · 긴급 호출. 맨 앞은 다른 창이 기대는 신호다.
_FILES["CUSTOMER_SCRIPTS"] = (
    tuple(f"js/foms/drawing-{name}.js" for name in ("customer-signal", "customer-send", "customer-send-self-sms", "customer-ok",
                                                    "item-cancel", "ok-scope", "revision-edit", "urgent-call-pc")),
    ("dist/drawing-base-customer.js", "dist/drawing-base-items.js"),
)
_FILES["REQUEST_DRAWER_FILES"] = (
    (f"{_LINKS}/workbench-request-drawer.css", "js/drawing/workbench-request-drawer.js", "js/drawing/workbench-request-drawer-live.js"),
    ("dist/drawing-base-workbench-request-drawer.css", "dist/drawing-base-request-drawer.js"),
)
# 화면을 막지 않고 싣는다는 표시. 모듈은 적지 않아도 늦게 돈다.
_FILES["SHARED_SCRIPT_WAITS"] = ("defer", 'type="module"')

_TABLE = AreaPaths("drawing_detail", _CODE, _PATCHES, _FILES)

_ROOT = Path(__file__).resolve().parents[2]
#: 본문에서 떼어 낸 조각을 부르는 줄. 옛 본문에는 한 파일에 들어 있다. 옛것도 따로 있던 작은 템플릿은 펼치지 않는다.
_PIECE = re.compile(r"\{%-?\s*include\s+'(drawing_detail/workbench_(?:handover_card|order_head|order_change|pending_files|basic_info|items|amounts"
                    r"|timeline|requests|compare|current_files|decision_bar|mobile_actions|transfer_modal|revision_modal|assign_modal)\.html)'\s*%\}")
#: 휴대폰 상세에서 떼어 낸 조각을 부르는 줄.
_PHONE_PIECE = re.compile(r"\{%-?\s*include\s+'(drawing_detail/workbench_mobile_(?:head|sheet|thread|action_bar|cancel_warn)\.html)'\s*%\}")
_MACROS = "templates/drawing_detail/file_macros.html"
#: 옛 본문 안에 적혀 있던 화면 스크립트.
_INLINE = re.compile(r"<script>\n  \(function \(\) \{.*?</script>\n", re.S)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def detail_body_text() -> str:
    """상세 본문 템플릿의 글. 새것은 떼어 낸 조각을 제자리에 펼치고 매크로를 맨 앞에 두며, 옛것은 안에 적힌 스크립트를 뺀다."""
    def read(name: str) -> str:
        path = _ROOT / "templates" / name
        return _PIECE.sub(lambda found: read(found[1]), path.read_text(encoding="utf-8")) if path.is_file() else ""

    body = _TABLE.get("BODY")
    macros = "" if body == _OLD_BODY else (_ROOT / _MACROS).read_text(encoding="utf-8")
    return macros + _INLINE.sub("", read(body.removeprefix("templates/")))


def piece_text(name: str) -> str:
    """상세의 작은 템플릿 글. 옛것은 한 파일이고, 새 휴대폰 상세는 떼어 낸 조각을 제자리에 펼친다."""
    if _TABLE.get("BODY") == _OLD_BODY:
        return (_ROOT / f"templates/drawing/partials/{name}.html").read_text(encoding="utf-8")

    def read(piece: str) -> str:
        return _PHONE_PIECE.sub(lambda found: read(found[1]), (_ROOT / "templates" / piece).read_text(encoding="utf-8"))

    return read(f"drawing_detail/{name}.html")


def pen_loads(kind: str) -> list[tuple[str, str]]:
    """``kind``(ZOOM · NOTE) 스크립트를 받는 자리 가운데 글이 없는 것. 다 있으면 빈 목록이다."""
    return [(path, needle) for path, needle in _TABLE.get(f"PEN_{kind}_LOAD")
            if needle not in (_ROOT / path).read_text(encoding="utf-8")]


def detail_style_text() -> str:
    """상세 화면에서만 쓰는 모양을 적은 글. 옛것은 본문 안의 ``<style>``, 새것은 나눈 CSS 를 차례대로 이은 것이다."""
    if _TABLE.get("BODY") == _OLD_BODY:
        text = (_ROOT / _OLD_BODY).read_text(encoding="utf-8")
        return text[text.index("<style>"):text.index("</style>")]
    entry = _ROOT / "frontend/drawing_detail/css/detail.css"
    return "\n".join((entry.parent / name).read_text(encoding="utf-8") for name in re.findall(r"@import '\./(.+?)'", entry.read_text(encoding="utf-8")))


def old_inline_script() -> str:
    """옛 본문 안에 적혀 있던 화면 스크립트의 글.

    새 스크립트(``frontend/drawing_detail/screen/``)는 글이 달라 글자로 견줄 수 없다. 같은 일을 하는지는
    ``tests/frontend/drawing_detail/`` 이 둘을 함께 돌려 본다.
    """
    found = _INLINE.search((_ROOT / _OLD_BODY).read_text(encoding="utf-8"))
    assert found
    return found[0]


def screen_script(page: str) -> str:
    """그려진 화면이 싣는 상세 스크립트의 글. 옛 화면은 안에 적혀 있고, 새 화면은 파일로 싣는지 본 뒤 옛 글을 준다."""
    if _TABLE.get("BODY") == _OLD_BODY:
        return page
    assert "dist/drawing-detail.js" in page
    return old_inline_script()
