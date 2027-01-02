"""AS 사진 자리를 만드는 길과 옛 출고 기록을 지우는 길에서, 좀처럼 지나지 않는 갈래를 옛 코드와 견준다."""

from __future__ import annotations

from functools import partial
from typing import Any

import pytest
from sqlalchemy.exc import OperationalError

from db import db_session
from foms.api.cs import as_orders as old_module
from foms.areas.as_visits.routes import answers, log, schedule_link
from models import Order, User
from tests.areas.as_visits.register_pair import Side, Step, add_order, add_people, compare, new_run


@pytest.fixture
def people(app):
    """사진을 올리는 사람들."""
    return add_people()


@pytest.fixture
def both(app, people, monkeypatch, caplog):
    """두 코드를 견주는 함수."""
    return partial(compare, app, monkeypatch, caplog, people["office"])


def press_anchor(order_id: int = 1, fails: Exception | None = None) -> Step:
    """사진 자리 주소를 누른다. ``fails`` 를 주면 자리를 만드는 함수가 그 오류를 낸다."""
    def step(side: Side) -> tuple[int, Any]:
        module = log if side.run is new_run else old_module
        if fails is not None:
            def broken(*_args: Any, **_kwargs: Any) -> str:
                raise fails

            side.patch.setattr(module, "ensure_as_upload_anchor_on_order", broken)
        answer = side.client.post(f"/api/orders/{order_id}/as/upload-anchor")
        return answer.status_code, answer.get_json()

    return step


@pytest.mark.parametrize(("order_id", "fails", "status"), [
    (99, None, 404),
    (1, ValueError("AS 첨부 위치를 만들지 못했습니다."), None),
    (1, OperationalError("SELECT", {}, Exception("연결이 끊겼습니다")), 500),
])
def test_anchor_refused(both, order_id, fails, status):
    add_order()
    left = both(press_anchor(order_id, fails))
    assert left.body["success"] is False
    if status:
        assert left.status == status


def ensure(module: Any, order_id: int, user_id: int) -> str:
    """사진 자리를 만드는 함수를 바로 부른다."""
    return module.ensure_as_upload_anchor_on_order(
        db_session, db_session.get(Order, order_id), db_session.get(User, user_id))


@pytest.mark.parametrize("kind", ["reception", "memo"])
def test_anchor_already_there(app, people, kind):
    row = {"id": "al_1", "type": kind, "text": "문짝", "as_upload_park": kind == "memo"}
    order = add_order(shipment={"as_log": [row]})
    with app.test_request_context():
        found = [ensure(module, order.id, people["office"]) for module in (old_module, answers)]
    assert found == ["al_1", "al_1"]


def test_anchor_not_made(app, people, monkeypatch):
    order = add_order()
    monkeypatch.setattr(old_module, "_run_sd_mutation", lambda *_a, **_k: None)
    monkeypatch.setattr(answers, "run_sd_mutation", lambda *_a, **_k: None)
    said = []
    with app.test_request_context():
        for module in (old_module, answers):
            with pytest.raises(ValueError) as caught:
                ensure(module, order.id, people["office"])
            said.append(str(caught.value))
    assert said[0] == said[1]


@pytest.mark.parametrize(("old_ref", "recorded"), [(2, False), (99, False)])
def test_nothing_to_detach(app, people, monkeypatch, old_ref, recorded):
    order = add_order()
    add_order()
    called: list[int] = []
    for module in (old_module, schedule_link):
        monkeypatch.setattr(module, "detach_as_recommendation_and_commit",
                            lambda *_a, **kw: called.append(kw["shipment_order_id"]))
    previous = {"ref_order_id": old_ref, "source": old_module.SOURCE_SHIPMENT}
    with app.test_request_context():
        for module in (old_module, schedule_link):
            module._detach_previous_shipment_link(db_session, order, previous, 3, people["office"])
    assert bool(called) is recorded
