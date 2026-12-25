"""작업실 목록을 견줄 때 쓰는 지어낸 주문들."""

from __future__ import annotations

import itertools
from typing import Any

from db import db_session
from models import Order, PartnerOrg
from tests.areas.drawing_workbench.board_sides import changed_order
from tests.areas.drawing_workbench.drawer_world import as_round, factory, revision, text_at

FILES = [{"key": f"orders/1/drawing/{n}.png", "filename": f"{n}.png", "sheet_id": f"s-{n}"} for n in (1, 2)]
WIZARD = {"sheets": [{"id": "s-1", "objects": [{"type": "rect"}]}], "pending": {"s-1": {"key": "a.png"}}}
CHANGES = [{"label": "제품 추가", "from": "", "to": "신발장 " + "아주 긴 이름" * 20}, {"label": "색상", "from": "흰색", "to": "검정"},
           {"label": "주소", "from": "옛 주소", "to": "새 주소"}]
_NUMBERS = itertools.count(1)


def sent(by: Any, sec: float, **more: Any) -> dict[str, Any]:
    """도면을 전달한 기록."""
    return {"action": "TRANSFER", "transferred_at": text_at(sec), "by_user_id": by.id, "by_user_name": by.name, "files": FILES, **more}


def scenes(staff: Any) -> dict[str, tuple[int | None, Any, dict[str, Any]]]:
    """이름 → (시공일까지 남은 날, 도면 담당, 주문을 만드는 값)."""
    me, other, sales = staff.me, staff.other, staff.sales
    confirmed = {"drawing_status": "CONFIRMED", "drawing_current_files": FILES}
    partner = PartnerOrg(name=f"CLAUDE-TEST-협력사-{next(_NUMBERS)}")
    db_session.add(partner)
    db_session.commit()
    ours = {"partner_org_id": partner.id}
    return {
        "담당 없음": (15, None, {}),
        "내 작업": (20, me, {}),
        "지남": (-4, me, {}),
        "오늘": (0, other, {}),
        "사흘 뒤": (3, other, {}),
        "그려 둠": (None, None, {"drawing_wizard": WIZARD}),
        "수정 요청": (8, other, {"drawing_status": "RETURNED", "drawing_current_files": FILES, "drawing_transfer_history": [
            sent(other, 1), revision(sales, 2, target_drawing_number="2", source="CUSTOMER")]}),
        "공장 요청": (9, me, {"drawing_status": "RETURNED", "drawing_fix": {"requests": [factory("r1", staff.maker, 10)]}}),
        "전달함": (6, me, {"stage": "CONFIRM", "drawing_status": "TRANSFERRED", "drawing_current_files": FILES,
                         "drawing_transfer_history": [sent(me, 1), revision(sales, 2), sent(me, 3)]}),
        "확정": (30, me, confirmed),
        "최종 기다림": (12, me, {**confirmed, "stage": "CONFIRM"}),
        "넘길 준비": (13, me, {**confirmed, "stage": "CONFIRM", "drawing_transfer_history": [sent(me, 1, final_upload=True)]}),
        "협력사 확정": (14, me, {**confirmed, "stage": "CONFIRM", "columns": ours}),
        "협력사 희망": (None, None, {"columns": ours, "partner_intake": {"requested_construction": {"date": "2026-03-20"}}}),
        "AS": (-30, me, {"stage": "COMPLETED", "as_drawing_status": "WAITING", "columns": {"as_axis_status": "OPEN"},
                         "as_drawing": {"current_round_id": "a1", "rounds": [as_round("a1", "WAITING", sales, 20)]}}),
        "생산": (10, me, {**confirmed, "stage": "PRODUCTION"}),
        "생산 요청": (11, me, {**confirmed, "stage": "PRODUCTION", "drawing_fix": {"requests": [factory("r2", staff.maker, 5, targets=["sheet:s-1"])]}}),
        "완료": (-40, me, {**confirmed, "stage": "COMPLETED"}),
        "바뀐 주문": (16, me, {"drawing_status": "TRANSFERRED", "drawing_transfer_history": [
            sent(me, 1), {"action": "ERP_ORDER_CHANGED", "at": text_at(5), "note": "{\"옛\": 1}", "changes": CHANGES}]}),
    }


def make(staff: Any, name: str) -> int:
    """이름에 맞는 주문 하나를 만든다."""
    return made(name, *scenes(staff)[name], staff=staff)


def made(name: str, due_in: int | None, holder: Any, pieces: dict[str, Any], *, staff: Any) -> int:
    """고객 이름에 장면 이름을 적은 주문. 시공일과 영업 담당도 문서에 적는다."""
    manager = staff.sales.name if name != "담당 없음" else ""
    pieces = {"parties": {"customer": {"name": f"CLAUDE-TEST-{name}"}, "manager": {"name": manager}}, **pieces}
    if holder:
        pieces.setdefault("drawing_assignees", [{"id": holder.id, "name": holder.name}])
    columns = {"customer_name": f"CLAUDE-TEST-{name}", "manager_name": manager, **pieces.pop("columns", {})}
    number = changed_order(due_in, holder, columns=columns, **pieces)
    return _with_schedule(number)


def _with_schedule(number: int) -> int:
    row = db_session.get(Order, number)
    if not isinstance(row.structured_data, dict):
        return number
    row.structured_data = {**row.structured_data, "schedule": {"construction": {"date": row.erp_construction_date}},
                           "items": [{"product_name": "붙박이장"}, {"product_name": "신발장"}]}
    db_session.commit()
    return number


def make_all(staff: Any) -> dict[int, str]:
    """모든 장면의 주문. 번호로 이름을 찾는다."""
    return {made(name, *scene, staff=staff): name for name, scene in scenes(staff).items()}
