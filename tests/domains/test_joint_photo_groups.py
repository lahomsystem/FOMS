"""공동 시공 사진: 기사가 고른 제품을 남기고, 완료 탭이 시공자마다 묶는다."""
from __future__ import annotations

import copy

import pytest

from db import db_session
from foms.services.construction.photo_products import Uploader, group_photos, in_group_order, photo_products
from models import Order
from tests.domains.test_construction_gate_api import _attachment, _construction_order, _login

A, B, C = "a" * 36, "b" * 36, "c" * 36


def _doc(**shipment) -> dict:
    items = [{"uid": A, "product_name": "안방장"}, {"uid": B, "product_name": "신발장"}, {"uid": C, "product_name": "거실장"}]
    return {
        "workflow": {"stage": "CONSTRUCTION"}, "items": items,
        "shipment": {"construction_workers": ["송기사", "우기사"],
                     "item_workers": {A: ["송기사"], B: ["우기사"], C: ["송기사", "우기사"]}, **shipment},
    }


class _Me:
    name = "우기사"
    username = "woo"


def test_내가_맡은_제품이_먼저_나온다():
    rows = photo_products(_doc(), _Me())
    assert [(row["name"], row["mine"]) for row in rows] == [("신발장", True), ("거실장", True), ("안방장", False)]


@pytest.mark.parametrize("item_workers", [{}, {A: ["송기사"], B: ["송기사"], C: ["송기사"]}])
def test_제품을_나눠_맡지_않은_주문에는_제품_칸이_없다(item_workers):
    assert photo_products(_doc(item_workers=item_workers), _Me()) == []


def test_고른_제품의_시공자에게_묶고_안_고른_사진은_올린_사람에게_묶는다():
    doc = _doc()
    doc["construction"] = {"photo_items": {"1": A, "2": "shared", "6": C, "7": "없어진제품"}}
    people = {10: Uploader("우기사", "woo", True), 20: Uploader("고사무", "go", False), 30: Uploader("도움기사", "help", True)}
    groups = group_photos(doc, [(1, 10), (2, 10), (3, 10), (4, 20), (5, 30), (6, 10), (7, 10), (8, None)], people)
    assert [(g["kind"], g["name"], g["note"], g["photo_ids"]) for g in groups] == [
        ("worker", "송기사", "안방장", [1]),
        ("worker", "우기사", "신발장", [3, 7]),
        ("worker", "송기사 · 우기사", "거실장", [6]),
        ("other", "도움기사", "", [5]),
        ("other", "올린 사람 모름", "", [8]),
        ("shared", "여러 제품이 함께 나온 사진", "우기사 님이 올림", [2]),
        ("office", "사무실", "고사무 님이 올림", [4]),
    ]
    rows = in_group_order([{"id": n} for n in (99, 1, 2, 3, 4, 5, 6, 7, 8)], groups)
    assert [row["id"] for row in rows] == [1, 3, 7, 6, 5, 8, 2, 4, 99]


def test_함께_맡은_제품은_누가_올려도_두_사람_이름의_칸에_묶는다():
    doc = _doc(item_workers={A: ["송기사", "우기사"], B: ["우기사", "송기사"], C: ["민기사"]})
    doc["construction"] = {"photo_items": {"1": A, "2": B}}
    helper = {30: Uploader("도움기사", "help", True), 10: Uploader("우기사", "woo", True)}
    rows = [(g["name"], g["people"], g["note"], g["photo_ids"]) for g in group_photos(doc, [(1, 30), (2, 30)], helper)]
    assert rows == [("민기사", ["민기사"], "거실장", []), ("송기사 · 우기사", ["송기사", "우기사"], "안방장 · 신발장", [1, 2])]
    # 제품을 고르지 않고 올렸어도, 함께 맡은 제품만 있는 사람의 사진은 두 사람 칸에 넣는다. 먼저 있던 사진과는 올린 차례로 섞는다.
    loose = group_photos({**doc, "construction": {}}, [(3, 10)], helper)
    assert [(g["name"], g["note"], g["photo_ids"]) for g in loose] == [
        ("민기사", "거실장", []), ("송기사 · 우기사", "안방장 · 신발장 · 우기사 님이 올림", [3])]
    mixed = group_photos(doc, [(3, 10), (1, 30)], helper)
    assert [(g["name"], g["note"], g["photo_ids"]) for g in mixed][1] == ("송기사 · 우기사", "안방장 · 신발장", [3, 1])


def test_함께_맡은_묶음이_둘이면_제품을_모르는_사진은_올린_사람_칸에_둔다():
    doc = _doc(item_workers={A: ["송기사", "우기사"], B: ["우기사", "민기사"], C: ["송기사", "우기사"]})
    groups = group_photos(doc, [(1, 10)], CREW)
    assert [(g["name"], g["photo_ids"]) for g in groups] == [("우기사", [1])]


CREW = {10: Uploader("우기사", "woo", True), 20: Uploader("송기사", "song", True), 30: Uploader("고사무", "go", False)}


@pytest.mark.parametrize("workers, photos, expected", [
    # 한 명만 올림: 칸 하나에 모두의 이름, 누가 올렸는지는 옆에
    (["송기사", "우기사"], [(1, 10), (2, 10)], [("송기사 · 우기사", "우기사 님이 올림", [1, 2])]),
    # 모두 올림: 사람마다
    (["송기사", "우기사"], [(1, 10), (2, 20), (3, 10)], [("송기사", "", [2]), ("우기사", "", [1, 3])]),
    # 아무도 안 올림: '사진 없음' 칸도 하나
    (["송기사", "우기사"], [], [("송기사 · 우기사", "", [])]),
    # 사무실만 올림
    (["송기사", "우기사"], [(1, 30)], [("송기사 · 우기사", "", []), ("사무실", "고사무 님이 올림", [1])]),
    # 셋 가운데 둘만 올림: 사진은 올린 차례 그대로
    (["송기사", "우기사", "민기사"], [(1, 10), (2, 20), (3, 10)],
     [("송기사 · 우기사 · 민기사", "송기사 · 우기사 님이 올림", [1, 2, 3])]),
])
def test_제품을_나누지_않은_공동_시공은_안_올린_사람이_있으면_이름을_함께_적는다(workers, photos, expected):
    groups = group_photos(_doc(construction_workers=workers, item_workers={}), photos, CREW)
    assert [(g["name"], g["note"], g["photo_ids"]) for g in groups] == expected
    assert groups[0]["people"] == expected[0][0].split(" · ")


def test_나눈_것을_합친_집에서는_여러_제품_사진도_올린_사람의_것이다():
    doc = {**_doc(item_workers={}), "construction": {"photo_items": {"1": "shared", "2": A}}}
    groups = group_photos(doc, [(1, 10), (2, 10)], CREW)
    assert [(g["name"], g["photo_ids"]) for g in groups] == [("송기사 · 우기사", [1, 2])]


def test_혼자_맡은_제품의_사진이_없으면_그_사람_칸은_그대로_둔다():
    doc = _doc(item_workers={A: ["송기사"], B: ["우기사"], C: ["우기사"]})
    groups = group_photos(doc, [(1, 10)], CREW)
    assert [(g["name"], g["note"], g["photo_ids"]) for g in groups] == [("송기사", "안방장", []), ("우기사", "신발장 · 거실장", [1])]


def test_혼자_시공한_집은_묶지_않는다():
    assert group_photos(_doc(construction_workers=["송기사"], item_workers={}), [(1, 10)], {}) == []


def _joint_order() -> int:
    order_id = _construction_order()
    order = db_session.get(Order, order_id)
    order.structured_data = copy.deepcopy(_doc())
    db_session.commit()
    return order_id


def _photo_items(order_id: int):
    db_session.expire_all()
    return (db_session.get(Order, order_id).structured_data.get("construction") or {}).get("photo_items")


def _send(client, order_id: int, photo: int, method: str = "post", **more):
    body = {"kind": "after", "attachment_id": photo, **more}
    response = getattr(client, method)(f"/api/orders/{order_id}/construction/evidence", json=body)
    assert response.status_code == 200, response.get_json()
    return response.get_json()["data"]


def test_사진을_올린_제품을_남기고_지우면_함께_지운다(client, app):
    _login(client, suffix="joint")
    order_id = _joint_order()
    first, second, third = (_attachment(order_id, filename=f"after{n}.jpg") for n in range(3))
    _send(client, order_id, first, item_ref=A)
    _send(client, order_id, second, item_ref="shared")
    assert _send(client, order_id, third, item_ref="없는 제품")["after"] == [first, second, third]
    assert _photo_items(order_id) == {str(first): A, str(second): "shared"}

    products = client.get(f"/api/orders/{order_id}/construction/visit-items").get_json()["data"]["photo_products"]
    assert {row["name"]: row["photo_ids"] for row in products} == {"안방장": [first], "신발장": [], "거실장": []}

    _send(client, order_id, first, "delete")
    assert _photo_items(order_id) == {str(second): "shared"}


def test_제품을_안_고르면_아무것도_남기지_않는다(client, app):
    _login(client, suffix="plain")
    order_id = _joint_order()
    _send(client, order_id, _attachment(order_id, filename="after.jpg"))
    assert _photo_items(order_id) is None


def test_완료_탭은_공동_시공_사진을_묶음_차례로_준다(client, app):
    _login(client, team="CS", suffix="tab")
    order_id = _joint_order()
    first, second = (_attachment(order_id, filename=f"after{n}.jpg") for n in range(2))
    order = db_session.get(Order, order_id)
    doc = copy.deepcopy(order.structured_data)
    doc["workflow"]["stage"] = "COMPLETED"
    doc["construction"] = {"photo_items": {str(first): B, str(second): A}}
    order.structured_data, order.status, order.erp_stage_code = doc, "COMPLETED", "COMPLETED"
    db_session.commit()
    rows = client.get(f"/api/orders/completion?focus_order={order_id}").get_json()["orders"]
    row = next(row for row in rows if row["id"] == order_id)
    assert [(g["name"], g["photo_ids"]) for g in row["photo_groups"]] == [
        ("송기사", [second]), ("우기사", [first]), ("송기사 · 우기사", [])]
    assert [photo["id"] for photo in row["construction_photos"]] == [second, first]
