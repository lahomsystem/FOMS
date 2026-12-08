"""컨펌 전 도면 한 장 [빼기] — 휴대폰 주문 화면(작은 그림 칸) 계약(설계서 2026-12-08)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / "static/js/orders/erp-order-shared.js"


def _tile_source() -> str:
    text = SHARED.read_text(encoding="utf-8")
    match = re.search(r"function erpBuildAttachmentTile\(.*?\n\}\n", text, re.S)
    assert match
    return match.group(0)


def test_휴대폰_작은_그림_칸도_같은_판정으로_빼기_단추를_그린다() -> None:
    src = _tile_source()
    assert "erpCanRemoveDrawingAttachment(a)" in src
    for attr in ("data-dw-remove-one", 'data-order-id="${ORDER_ID}"', 'data-key="', 'data-filename="'):
        assert attr in src


def test_빼기_단추는_미리보기_타일_단추_밖에_있다() -> None:
    src = _tile_source()
    tile_end = src.index("</button>`;")
    assert src.index("data-dw-remove-one") > tile_end
    assert "text-nowrap" in src


def test_휴대폰_주문_화면은_창_스크립트와_깃발_칸을_갖는다() -> None:
    mobile = (ROOT / "templates/orders/partials/erp_order_tab_mobile.html").read_text(encoding="utf-8")
    assert "data-can-remove-drawing-file" in mobile
    js = (ROOT / "templates/orders/partials/erp_order_js.html").read_text(encoding="utf-8")
    assert "js/foms/drawing-remove-one.js" in js


def test_단추_모양은_erp_pro_css_클래스로만_준다() -> None:
    css = (ROOT / "static/css/foundation/erp-pro.css").read_text(encoding="utf-8")
    assert ".erp-attachment-tile-cell .erp-attachment-tile-remove" in css
    assert "min-height: 36px" in css
    assert "style=" not in _tile_source()
