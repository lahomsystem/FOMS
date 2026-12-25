"""도면 준비물 — 마법사 저장 값이 든 주문.

칸의 차례까지 브라우저가 보내는 차례(`static/js/drawing/wizard.js` 의 `serializeSheet`)와 같게 만들어 저장 API 로 넣는다.
옛 틀은 회전 · 표 칸 너비 · 그림 이름표가 없던 때의 모양이고, 새 틀은 지금 화면이 저장하는 모양이다.
"""
from __future__ import annotations

from typing import Any

from tools.qa.fixtures.drawing_desk import FIRST, SALES, DrawingDesk, item_uid, sheet_png

CHECKS = ("d_site", "d_double", "d_order", "p_prod", "p_glass", "p_light", "p_handle", "p_etc")
LAYOUT = {"cols": [123, 211, 310, 399, 728, 820, 1227, 1330], "addr": 89, "rows": [924, 949, 974], "top": 899}
PHOTO_SIZE = (640, 480)
#: 첫 글자부터 `v<판>:<지문>` 꼴이어야 임시본에 남는다.
SIGNATURE = "v2:a1b2c3"


def old_form(name: str, page: str = "-") -> dict[str, Any]:
    """옛 틀의 표 — 표 칸 너비와 글자 크기가 없다."""
    return {"construction_date": "12월 28일", "customer_name": name, "phone": "0000-0000", "address": "서울 어딘가 1",
            "product_name": "붙박이장", "color": "화이트", "site_spec": "", "spec_w300": "", "handle": "푸시", "drawer": "",
            "misc": "", "sales_manager": SALES, "manager_phone": "-", "logo": "haud", "drew": "시험도면", "page_no": page,
            "checks": {key: key == "d_site" for key in CHECKS}}


def new_form(name: str, page: str = "-") -> dict[str, Any]:
    """지금 틀의 표 — 확인 칸 뒤에 표 칸 너비와 글자 크기가 온다."""
    return {**old_form(name, page), "layout": LAYOUT, "cell_font": 16}


def old_sheet(name: str, photo: str) -> dict[str, Any]:
    """옛 틀 한 장."""
    return {"id": "s-old", "name": "도면 1", "form": old_form(name), "objects": [
        {"id": "o-photo", "type": "image", "x": 60, "y": 90, "w": 420, "h": 315, "key": photo, "natural_w": 640,
         "natural_h": 480},
        {"id": "o-word", "type": "text", "x": 620, "y": 120, "w": 300, "text": "[SR] 40 / 40", "size": 20,
         "color": "#000000", "bold": False, "align": "left"}]}


def new_sheet(name: str, photo: str) -> dict[str, Any]:
    """새 틀 한 장 — 그림 이름표 · 여러 색 글자 · 도형 · 펜 · 자재표 계산 · 검수 메모."""
    objects = [
        {"id": "n-photo", "type": "image", "x": 60, "y": 90, "w": 420, "h": 315, "key": photo, "natural_w": 640,
         "natural_h": 480, "rotation": 0,
         "part": {"label": "정면·내부", "src": "user", "ai": "정면·도어", "conf": 0.612, "head": "h1", "arr": [60, 90, 420, 315]}},
        {"id": "n-word", "type": "text", "x": 620, "y": 52, "w": 260, "text": "[EP]\n양쪽 18", "size": 20,
         "color": "#000000", "bold": True, "align": "left", "rotation": 0,
         "runs": [{"t": "[EP]\n", "c": "#000000", "b": True}, {"t": "양쪽 18", "c": "#e03131", "b": False}]},
        {"id": "n-box", "type": "rect", "x": 640, "y": 200, "w": 200, "h": 120, "stroke": "#e03131", "strokeWidth": 2,
         "rotation": 0},
        {"id": "n-arrow", "type": "arrow", "points": [640, 420, 820, 420], "stroke": "#000000", "strokeWidth": 2,
         "rotation": 0, "locked": True},
        {"id": "n-pen", "type": "pen", "points": [700, 500, 720, 520, 760, 510], "stroke": "#1971c2", "strokeWidth": 8,
         "rotation": 0, "opacity": 0.4}]
    return {"id": "s-new", "name": "붙박이장", "form": new_form(name, "1"), "objects": objects, "product_index": 0,
            "presets_seeded": True,
            "calc": {"in": {"line": "mold", "W": 3000, "H": 2300, "mods": [{"w": 1000, "doors": 2}]},
                     "out": "[DOOR] 497 x 2200 2장", "rules": "r1", "mode": "shadow"},
            "review": {"off": ["unsorted"], "seen": ["head:color", "unsorted"]}}


def second_sheet(name: str) -> dict[str, Any]:
    """새 틀의 둘째 장 — 글자 하나뿐이다."""
    return {"id": "s-two", "name": "신발장", "form": new_form(name, "2"), "objects": [
        {"id": "t-word", "type": "text", "x": 340, "y": 95, "w": 200, "text": "신발장", "size": 24, "color": "#000000",
         "bold": False, "align": "left", "rotation": 0}], "product_index": 1, "presets_seeded": True}


def save_sheets(desk: DrawingDesk, order_id: int, moment: str, sheets: list[dict], who: str = "drawing") -> None:
    """마법사 [저장]. 앞서 저장한 것이 있으면 그 때를 함께 보내야 받아 준다."""
    before = (desk.read(order_id).get("drawing_wizard") or {}).get("updated_at")
    desk.put(who, moment, f"/api/orders/{order_id}/drawing-wizard",
             {"state": {"v": 1, "sheets": sheets}, "base_updated_at": before, "auto": False})


def save_draft(desk: DrawingDesk, order_id: int, moment: str, sheet: dict, number: int) -> None:
    """[저장] 이 함께 올리는 장 그림. 보내기 전까지 임시본으로 남는다."""
    desk.upload("drawing", moment, f"/api/orders/{order_id}/drawing-wizard/sheet-png", sheet_png(number), "sheet.png",
                sheet_id=sheet["id"], sheet_name=sheet["name"], sig=SIGNATURE)


def _wizard_order(desk: DrawingDesk, name: str) -> tuple[int, str, str]:
    """제품이 둘인 마법사 주문과 사진 한 장. (번호, 손님 이름, 사진 key)"""
    order_id = desk.drawing_order(name, items=[{"uid": FIRST, "product_name": "붙박이장", "color": "화이트", "handle": "푸시"},
                                               {"uid": item_uid(2), "product_name": "신발장"}])
    photo = desk.put_file(f"orders/{order_id}/drawing_wizard/photo-1.png", sheet_png(2, PHOTO_SIZE))
    return order_id, f"CLAUDE-TEST-{name}", photo


def seed_wizard(desk: DrawingDesk) -> None:
    """옛 틀 · 새 틀 · 임시본이 있는 것 · 임시본을 보내 판이 남은 것."""
    order_id, name, photo = _wizard_order(desk, "마법사옛틀")
    save_sheets(desk, order_id, "2026-12-14T09:00", [old_sheet(name, photo)])

    order_id, name, photo = _wizard_order(desk, "마법사새틀")
    save_sheets(desk, order_id, "2026-12-14T09:10", [new_sheet(name, photo), second_sheet(name)])

    for label in ("마법사임시본", "마법사보냄"):
        order_id, name, photo = _wizard_order(desk, label)
        sheets = [new_sheet(name, photo), second_sheet(name)]
        save_sheets(desk, order_id, "2026-12-14T09:20", sheets)
        for number, sheet in enumerate(sheets, 1):
            save_draft(desk, order_id, f"2026-12-14T09:2{number}", sheet, number)
        if label == "마법사보냄":
            desk.act(order_id, "drawing", "2026-12-14T09:40", "drawing-wizard/transfer-pending", note="도면 두 장이에요")
            save_draft(desk, order_id, "2026-12-15T09:00", sheets[0], 3)
