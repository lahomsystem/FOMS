"""도면마다 제품을 보여 주고, 비었거나 틀리면 그 자리에서 고른다.

음성 대조: 제품이 하나뿐인 주문과 끝난 주문에는 아무것도 적지 않고, 고르지 않은 도면의 제품은 그대로다.
"""

from __future__ import annotations

import re
from typing import Any

import pytest

from db import db_session
from foms.services.production.date_groups import split_day_items
from models import Order, OrderEvent, SecurityLog
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401  team = 시험 준비물
    key,
    login,
    make_order,
    make_user,
    sd_of,
    team,
)

U1, U2, U3 = (f"00000000-0000-4000-8000-{n:012d}" for n in (1, 2, 3))
ITEMS = [{"uid": u, "product_name": n, "quantity": 1} for u, n in ((U1, "냉장고장"), (U2, "홈바장"), (U3, "파우더장"))]


def _order(stage: str = "PRODUCTION", products: int = 3, **extra: Any) -> int:
    """도면 세 장 가운데 1번만 제품을 아는 주문."""
    oid = make_order(3, stage=stage, extra={
        "items": [dict(item) for item in ITEMS[:products]], "schedule": {"construction": {"date": "2026-12-28"}}, **extra})
    order = db_session.get(Order, oid)
    doc = dict(order.structured_data)
    rows = [{k: v for k, v in f.items() if k != "sheet_id"} for f in doc["drawing_current_files"]]
    doc["drawing_current_files"] = [{**rows[0], "item_uids": [U1]}, *rows[1:]]
    order.structured_data = doc
    db_session.commit()
    return oid


def _pick(client: Any, oid: int, name: str = "s1", items: Any = (U2,), **headers: str) -> tuple[int, dict[str, Any]]:
    answer = client.post(f"/api/orders/{oid}/drawing/files/item", headers=headers,
                         json={"key": key(oid, name), "items": list(items)})
    return answer.status_code, answer.get_json()


def _uids(oid: int) -> list[Any]:
    return [f.get("item_uids") for f in sd_of(oid)["drawing_current_files"]]


def _tags(client: Any, oid: int) -> list[tuple[str, str]]:
    """화면에 적힌 제품과, 누를 수 있는 것인지."""
    page = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)
    return re.findall(r'<(button|span)[^>]*class="dip-tag[^>]*>([^<]*)<', page)


def test_the_screen_names_the_item_and_marks_the_unknown_ones(client, team):
    oid = _order()
    login(client, team.drawer)
    tags = _tags(client, oid)
    assert {text for _tag, text in tags} == {"냉장고장", "제품 미정"}
    assert [text for tag, text in tags if tag == "button"][:3] == ["냉장고장", "제품 미정", "제품 미정"]


@pytest.mark.parametrize("stage, products", [("PRODUCTION", 1), ("COMPLETED", 3)])
def test_nothing_is_written_when_there_is_nothing_to_choose_or_the_order_is_over(client, team, stage, products):
    oid = _order(stage, products)
    login(client, team.drawer)
    assert _tags(client, oid) == []


def test_picking_writes_only_that_drawing_and_keeps_a_record(client, team):
    oid = _order()
    login(client, team.drawer)
    status, body = _pick(client, oid, items=(U3, U2, U2))
    assert (status, body["data"]) == (200, {"items": ["홈바장", "파우더장"]})
    assert _uids(oid) == [[U1], [U3, U2], None]
    event = db_session.query(OrderEvent).filter_by(order_id=oid, event_type="DRAWING_ITEM_PICKED").one()
    assert (event.payload["items"], event.payload["before"], event.created_by_user_id) == (["홈바장", "파우더장"], [], team.drawer.id)
    log = db_session.query(SecurityLog).filter_by(action="DRAWING_ITEM_PICKED").order_by(SecurityLog.id.desc()).first()
    assert "도면의 제품 고름" in log.message and "도면 2 · 홈바장, 파우더장" in log.message


def test_a_wrong_item_can_be_changed(client, team):
    oid = _order()
    login(client, team.sales)
    assert _pick(client, oid, "s0", (U2,))[0] == 200
    assert _uids(oid) == [[U2], None, None]


def test_after_picking_the_drawings_split_by_the_day_of_each_item(client, team):
    """제품마다 시공일이 다른 주문이면 고른 도면이 그 제품의 날로 간다."""
    items = [{**ITEMS[0], "construction_date": "2027-01-06"}, *ITEMS[1:]]
    oid = _order(items=items)
    login(client, team.drawer)
    assert _pick(client, oid)[0] == 200
    order = db_session.get(Order, oid)
    assert set(split_day_items(order, sd_of(oid))) == {"2026-12-28", "2027-01-06"}


@pytest.mark.parametrize("name, items, status, words", [
    ("s1", (), 400, "골라 주세요"),
    ("s1", ("idx:9",), 409, "제품이 바뀌었습니다"),
    ("gone", (U1,), 409, "도면이 바뀌었습니다"),
])
def test_a_wrong_ask_changes_nothing(client, team, name, items, status, words):
    oid = _order()
    login(client, team.drawer)
    got, body = _pick(client, oid, name, items)
    assert got == status and words in body["error"]
    assert _uids(oid) == [[U1], None, None]


def test_an_order_with_one_item_has_nothing_to_choose(client, team):
    oid = _order(products=1)
    login(client, team.drawer)
    assert _pick(client, oid, items=(U1,))[0] == 409


def test_a_stale_screen_is_refused(client, team):
    oid = _order()
    login(client, team.drawer)
    version = db_session.get(Order, oid).mutation_version
    assert _pick(client, oid, **{"If-Match": str(version)})[0] == 200
    status, body = _pick(client, oid, items=(U3,), **{"If-Match": str(version)})
    assert status == 409 and "새로 고친" in body["error"]
    assert _uids(oid)[1] == [U2]


def test_only_the_drawing_and_sales_teams_and_managers_can_pick(client, team):
    oid = _order()
    login(client, make_user("박생산", team="PRODUCTION"))
    assert _pick(client, oid)[0] == 403
    assert {tag for tag, _text in _tags(client, oid)} <= {"span"}
    login(client, team.admin)
    assert _pick(client, oid)[0] == 200


def test_a_deleted_order_is_not_found(client, team):
    login(client, team.admin)
    assert _pick(client, 999999)[0] == 404
