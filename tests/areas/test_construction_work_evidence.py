"""시공 사진 · 서명을 올리고 빼는 일이 옛 코드와 새 코드에서 똑같다."""
from __future__ import annotations

import uuid
from functools import partial
from typing import Any

import pytest

from db import db_session
from models import Order, OrderAttachment, OrderConstructionAttempt
from tests.support.construction_work_compare import Ask, Both, ask_about_order, make_order, split_items
from tests.support.order_test_helpers import make_construction_attachment
from tests.support.users import make_user

ADDED, REMOVED = "CONSTRUCTION_EVIDENCE_ADDED", "CONSTRUCTION_EVIDENCE_REMOVED"


@pytest.fixture
def ask(app: Any, monkeypatch: Any) -> Any:
    """두 코드에 묻고 똑같은지 확인한다."""
    return partial(ask_about_order, app, monkeypatch)


@pytest.fixture
def order(app: Any) -> Order:
    """앞 저장에서 남은 칸이 있는 시공 단계 주문."""
    return make_order("CONSTRUCTION", "CONSTRUCTION", {"construction": {"note": "그대로 둘 값"}})


@pytest.fixture
def photo(order: Order) -> int:
    """이 주문에 올려 둔 시공 첨부의 번호."""
    return make_construction_attachment(order.id, "after.jpg")


def _add(kind: Any, attachment_id: Any) -> Ask:
    return Ask("evidence", {"kind": kind, "attachment_id": attachment_id})


def _remove(kind: Any, attachment_id: Any) -> Ask:
    return _add(kind, attachment_id)._replace(method="DELETE")


def _statuses(both: Both) -> list[int]:
    return [status for status, _body in both.old.replies]


def _events(both: Both) -> list[str]:
    return [row["event_type"] for row in both.old.rows["order_events"]]


def _doc(both: Both) -> dict[str, Any]:
    return both.old.rows["orders"][0]["structured_data"]


def test_add_each_kind(ask: Any, order: Order, photo: int) -> None:
    both = ask([_add(kind, photo) for kind in ("before", "after", "signature")], order=order)
    assert _statuses(both) == [200, 200, 200]
    assert _events(both) == [ADDED] * 3
    construction = _doc(both)["construction"]
    assert construction["note"] == "그대로 둘 값"
    assert construction["evidence"]["after"] == [photo]
    assert construction["evidence"]["signature_att_id"] == photo


def test_add_same_photo_twice(ask: Any, order: Order, photo: int) -> None:
    both = ask([_add(" after ", str(photo)), _add("after", photo)], order=order)
    assert _doc(both)["construction"]["evidence"]["after"] == [photo]
    assert _events(both) == [ADDED, ADDED]


def test_remove(ask: Any, order: Order, photo: int) -> None:
    both = ask([_add("after", photo), _add("before", photo), _remove("after", photo), _remove("after", photo)],
               order=order)
    assert _statuses(both) == [200] * 4
    assert _events(both) == [ADDED, ADDED, REMOVED]  # 없던 사진을 빼면 적지 않는다
    evidence = _doc(both)["construction"]["evidence"]
    assert (evidence["before"], evidence["after"]) == ([photo], [])


def test_remove_from_an_order_without_evidence(ask: Any, order: Order) -> None:
    both = ask([_remove("before", 7)], order=order)
    assert _statuses(both) == [200]
    assert _doc(both)["construction"] == {"note": "그대로 둘 값"}


@pytest.mark.parametrize("method", ["POST", "DELETE"])
@pytest.mark.parametrize("body", [
    {}, {"kind": None, "attachment_id": 1}, {"kind": "옆", "attachment_id": 1}, {"kind": "after"},
    {"kind": "after", "attachment_id": "글"}, {"kind": "signature", "attachment_id": "글"},
])
def test_wrong_body(ask: Any, order: Order, method: str, body: dict[str, Any]) -> None:
    assert _statuses(ask([Ask("evidence", body, method=method)], order=order)) == [400]


@pytest.mark.parametrize("body", [["목록"], {"kind": 3, "attachment_id": 1}])
@pytest.mark.parametrize("method", ["POST", "DELETE"])
def test_broken_body(ask: Any, order: Order, method: str, body: Any) -> None:
    assert _statuses(ask([Ask("evidence", body, method=method)], order=order)) == [500]


def test_not_a_photo_of_this_order(ask: Any, order: Order, photo: int) -> None:
    others = make_construction_attachment(make_order("CONSTRUCTION", "CONSTRUCTION", {}).id, "other.jpg")
    drawing = db_session.get(OrderAttachment, make_construction_attachment(order.id, "drawing.jpg"))
    drawing.category = "drawing"
    db_session.commit()
    both = ask([_add("after", others), _add("after", drawing.id), _add("after", 987654)], order=order)
    assert _statuses(both) == [400, 400, 400]
    assert _events(both) == []


def test_photo_of_an_earlier_visit(ask: Any, order: Order, photo: int, monkeypatch: Any) -> None:
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "1")
    items = split_items(str(uuid.uuid4()), str(uuid.uuid4()))
    order.structured_data = {**order.structured_data, **items}
    db_session.add(OrderConstructionAttempt(id="earlier", order_id=order.id, status="COMPLETED", is_current=False,
                                            evidence={"before": [], "after": [photo]}))
    db_session.commit()
    both = ask([_add("after", photo)], order=order)
    assert _statuses(both) == [400]
    assert both.old.replies[0][1]["code"] == "PREVIOUS_VISIT_PHOTO"


@pytest.mark.parametrize("method", ["POST", "DELETE"])
@pytest.mark.parametrize("gone", [{"order_id": 987654}, {"deleted": True}])
def test_no_order(ask: Any, method: str, gone: dict[str, Any]) -> None:
    assert _statuses(ask([_add("after", 1)._replace(method=method)], **gone)) == [404]


@pytest.mark.parametrize("method", ["POST", "DELETE"])
def test_not_allowed(ask: Any, order: Order, photo: int, method: str) -> None:
    maker = make_user("maker", role="STAFF", team="PRODUCTION")
    assert _statuses(ask([_add("after", photo)._replace(method=method)], order=order, user=maker)) == [403]


@pytest.mark.parametrize("fail_commit", [1, 2])
def test_save_error(ask: Any, order: Order, photo: int, fail_commit: int) -> None:
    """저장이 안 되면 오류로 답하고 되돌린다. 1 은 올릴 때, 2 는 뺄 때다."""
    both = ask([_add("after", photo), _remove("after", photo), _add("before", photo)], order=order,
               fail_commit=fail_commit)
    assert _statuses(both)[fail_commit - 1] == 500
    assert _statuses(both)[2] == 200
    assert "되돌림" in both.old.steps
