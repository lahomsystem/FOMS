"""컨펌 전 도면 한 장 [빼기] 화면 계약(설계서 2026-12-08) — 단추가 어디에 달리고 어디에는 안 달리는지."""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
BODY = ROOT / "templates/drawing/partials/workbench_detail_body.html"


def _macro_source() -> str:
    text = BODY.read_text(encoding="utf-8")
    match = re.search(r"\{% macro render_gateway_file_gallery.*?\{%- endmacro %\}", text, re.S)
    assert match
    return "{% from 'drawing_base/item_pick.html' import item_tag %}" + match.group(0)


def _render(app, removable: bool, group: str = "current_1") -> str:
    env = app.jinja_env
    tpl = env.from_string(_macro_source() + "{{ render_gateway_file_gallery(files, group, none, removable) }}")
    files = [{"key": "drawings/a.png", "filename": "a.png"}, {"key": "drawings/b.png", "filename": "b.png"}]
    order = SimpleNamespace(id=7, mutation_version=3)
    return tpl.render(files=files, group=group, removable=removable, order=order)


def test_작업실_현재_도면_카드에만_빼기_단추가_달린다(app) -> None:
    with app.test_request_context("/"):
        html = _render(app, True)
    assert html.count("data-dw-remove-one") == 2
    assert 'data-order-id="7"' in html and 'data-key="drawings/a.png"' in html
    assert 'data-mutation-version="3"' in html


def test_허용되지_않으면_단추가_없다(app) -> None:
    with app.test_request_context("/"):
        assert "data-dw-remove-one" not in _render(app, False)


def test_작업실은_현재_도면_목록만_단추를_켜고_창_스크립트를_싣는다() -> None:
    text = BODY.read_text(encoding="utf-8")
    assert "'current_' ~ order.id, sheet_factory, can_remove_drawing_file|default(false), tags=item_tags)" in text
    assert "js/foms/drawing-remove-one.js" in text


def test_주문_화면은_깃발을_data로_받고_지금_도면_카드에만_단추를_그린다() -> None:
    for name in ("erp_order_tab.html", "erp_order_tab_mobile.html"):
        src = (ROOT / "templates/orders/partials" / name).read_text(encoding="utf-8")
        assert "data-can-remove-drawing-file" in src
    assert "drawing-remove-one.js" in (ROOT / "templates/orders/partials/erp_order_js.html").read_text(encoding="utf-8")
    shared = (ROOT / "static/js/orders/erp-order-shared.js").read_text(encoding="utf-8")
    assert "function erpCanRemoveDrawingAttachment" in shared
    assert "a.drawing_final_rank" in shared and "data-dw-remove-one" in shared


def test_창은_이유가_빈칸이면_빼기가_막히고_서버_문구를_그대로_보인다() -> None:
    js = (ROOT / "static/js/foms/drawing-remove-one.js").read_text(encoding="utf-8")
    assert "data-dw-remove-submit disabled" in js
    assert "data.success" in js and "data.error" in js
    assert "/drawing/files/remove" in js
    assert "style=" not in js
