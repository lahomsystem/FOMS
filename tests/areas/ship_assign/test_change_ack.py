"""시공일 변경 확인 주소: 스위치를 켠 새 코드가 옛 코드와 똑같이 답하고 똑같이 적는다."""

from __future__ import annotations

import json
from typing import Any

import pytest

from db import db_session
from foms.api.shipment import change_ack as old_view
from foms.areas.ship_assign.routes import change_ack as new_view
from models import Order, OrderEvent, OrderMutationReceipt, User
from tests.areas.ship_assign.both_ways import NOW, answer, first_differences, run_once
from tests.areas.ship_assign.seeds import add_change, add_order, add_user

CHECKER = "가짜출고담당"
KEY = {"Idempotency-Key": "ack-key-1"}


def _changed() -> int:
    """시공일이 두 번 바뀐 주문."""
    order_id = add_order()
    add_change(order_id, "2026-12-15", "2026-12-16", hours_ago=5)
    add_change(order_id, "2026-12-16", "2026-12-17", hours_ago=3)
    return order_id


@pytest.fixture()
def both(client, monkeypatch, modes):
    """``both(씨앗, 요청들)`` 을 옛 코드와 새 코드로 돌려 같은지 보고, 새 코드가 준 답을 준다."""
    new_calls: list[int] = []
    real_gate = new_view.shipment_edit_gate

    def gate():
        new_calls.append(1)
        return real_gate()

    monkeypatch.setattr(new_view, "shipment_edit_gate", gate)

    def compare(seed, requests: list, *, login: str | None = CHECKER, role: str = "STAFF", team: str | None = "SHIPMENT") -> list[tuple[int, dict]]:
        def planted() -> tuple[int, int | None]:
            user_id = add_user(login, role=role, team=team) if login else None
            return seed(), user_id

        def act(ids: tuple[int, int | None]) -> list[tuple]:
            order_id, user_id = ids
            with client.session_transaction() as sess:
                sess.clear()
                if user_id:
                    sess.update(user_id=user_id, username=login, role=role)
            return [answer(client.post(f"/api/orders/{order_id}/shipment/change-ack",
                                       headers={"X-Requested-With": "XMLHttpRequest", **headers}, **body))
                    for body, headers in requests]

        new_calls.clear()
        modes["ship_assign"] = "old"
        _, old = run_once(monkeypatch, planted, act)
        assert not new_calls
        modes["ship_assign"] = "all"
        answers, new = run_once(monkeypatch, planted, act)
        assert len(new_calls) == len(requests)
        assert first_differences(old, new) == []
        return [(status, json.loads(text) if text.startswith("{") else {}) for status, _, text in answers]

    return compare


def _saved() -> tuple[int, int]:
    """남은 (확인 기록 수, 영수증 수)."""
    acks = db_session.query(OrderEvent).filter_by(event_type="SHIPMENT_CHANGE_ACK").count()
    return acks, db_session.query(OrderMutationReceipt).count()


def test_확인하면_미확인이_모두_사라진다(both) -> None:
    (status, body), = both(_changed, [({}, {})])
    assert status == 200
    assert body["data"]["cleared"] == 2 and body["banner_count_hint"] == -1
    assert _saved() == (1, 0)


def test_확인할_것이_없어도_확인은_적힌다(both) -> None:
    (status, body), = both(add_order, [({}, {})])
    assert status == 200
    assert body["data"]["cleared"] == 0 and body["banner_count_hint"] == 0
    assert _saved() == (1, 0)


def test_처음_잡은_시공일은_미확인으로_세지_않는다(both) -> None:
    def seed() -> int:
        order_id = add_order()
        add_change(order_id, None, "2026-12-17", hours_ago=3)
        return order_id

    (_, body), = both(seed, [({}, {})])
    assert body["data"]["cleared"] == 0


def test_남이_확인한_것은_내_미확인을_지우지_않는다(both) -> None:
    def seed() -> int:
        order_id = _changed()
        add_change(order_id, None, None, hours_ago=1, ack_by=add_user("가짜동료"))
        return order_id

    (_, body), = both(seed, [({}, {})])
    assert body["data"]["cleared"] == 2


def test_열쇠_없이_두_번_누르면_두_번_적는다(both) -> None:
    first, again = both(_changed, [({}, {}), ({}, {})])
    assert (first[1]["data"]["cleared"], again[1]["data"]["cleared"]) == (2, 0)
    assert _saved() == (2, 0)


@pytest.mark.parametrize("first, again", [
    (({}, KEY), ({}, KEY)),
    (({"json": {"idempotency_key": "ack-key-1"}}, {}), ({"json": {"idempotency_key": " ack-key-1 "}}, {})),
    (({}, {"Idempotency-Key": "k" * 64}), ({}, {"Idempotency-Key": "k" * 70})),
    (({}, KEY), ({"json": {"idempotency_key": "본문열쇠"}}, KEY)),
    (({"json": {"memo": "가"}}, KEY), ({"json": {"memo": "나"}}, KEY)),
], ids=["헤더", "본문", "예순네_글자까지만", "헤더가_먼저", "내용이_달라도"])
def test_같은_열쇠로_두_번_오면_처음_답을_다시_준다(both, first, again) -> None:
    """내용이 달라도 거절하지 않고 처음 답을 준다. 옛 코드가 그렇다."""
    one, two = both(_changed, [first, again])
    assert one == two and one[1]["data"]["cleared"] == 2
    assert _saved() == (1, 1)


@pytest.mark.parametrize("key", ["", "   "])
def test_빈_열쇠는_없는_것과_같다(both, key) -> None:
    both(_changed, [({"json": {"idempotency_key": key}}, {})] * 2)
    assert _saved() == (2, 0)


def test_다른_열쇠면_따로_적는다(both) -> None:
    both(_changed, [({}, KEY), ({}, {"Idempotency-Key": "ack-key-2"})])
    assert _saved() == (2, 2)


def test_영수증이_부딪히면_되감고_0건으로_답한다(both, monkeypatch) -> None:
    """읽을 때는 없던 영수증이 적을 때 있는 경우. 읽히지 않는 모양의 영수증을 미리 넣어 만든다."""
    def seed() -> int:
        order_id = _changed()
        db_session.add(OrderMutationReceipt(
            read_receipt_id="00000000-0000-4000-8000-0000000000ff", actor_user_id=db_session.query(User.id).filter_by(username=CHECKER).scalar(), policy_id="SHIPMENT_CHANGE_ACK",
            idempotency_key="ack-key-1", scope_hash="0", request_hash="0", response_status=200, response_body=["모양이 다름"],
            resulting_versions={}, read_expires_at=NOW, expires_at=NOW))
        db_session.commit()
        return order_id

    usable: list[bool] = []
    real = new_view._write_ack

    def watched(db: Any, *args: Any) -> Any:
        out = real(db, *args)
        usable.append(db.is_active)
        return out

    monkeypatch.setattr(new_view, "_write_ack", watched)
    (status, body), = both(seed, [({}, KEY)])
    assert status == 200 and usable == [True]
    assert body["data"]["cleared"] == 0 and body["banner_count_hint"] == 0
    assert _saved() == (0, 1)


@pytest.mark.parametrize("body", [{"data": "깨진 글{", "content_type": "application/json"}, {"json": None}, {"json": []}])
def test_본문을_못_읽으면_빈_본문으로_본다(both, body) -> None:
    (status, _), = both(_changed, [(body, KEY)])
    assert status == 200


def test_본문이_글자_목록이면_처리되지_않은_실패다(both, app) -> None:
    app.config["PROPAGATE_EXCEPTIONS"] = False
    (status, _), = both(_changed, [({"json": ["목록"]}, {})])
    assert status == 500 and _saved() == (0, 0)


def test_없는_주문은_404_이고_지운_주문은_확인된다(both) -> None:
    def deleted() -> int:
        order_id = _changed()
        db_session.query(Order).filter_by(id=order_id).update({"status": "DELETED"})
        db_session.commit()
        return order_id

    (missing, body), = both(lambda: _changed() + 100, [({}, KEY)])
    assert missing == 404 and body["error"] == body["message"] == "주문을 찾을 수 없습니다."
    assert _saved() == (0, 0)
    (status, _), = both(deleted, [({}, {})])
    assert status == 200


@pytest.mark.parametrize("login, role, team, status", [
    (None, "STAFF", None, 401),
    ("가짜시공", "STAFF", "CONSTRUCTION", 403),
    ("가짜시공장", "ADMIN", "CONSTRUCTION", 403),
    ("가짜도면", "STAFF", "DRAWING", 403),
    ("가짜구경", "VIEWER", "SHIPMENT", 403),
    ("가짜관리", "ADMIN", None, 200),
    ("가짜상담", "STAFF", "CS", 200),
    ("가짜영업", "STAFF", "SALES", 403),
])
def test_권한(both, login, role, team, status) -> None:
    (got, _), = both(_changed, [({}, {})], login=login, role=role, team=team)
    assert got == status
    assert _saved()[0] == (1 if status == 200 else 0)


def test_적다가_모르는_실패가_나면_되감고_500(both, monkeypatch) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("일부러 낸 실패")

    for module in (old_view, new_view):
        monkeypatch.setattr(module, "log_access", broken)
    (status, body), = both(_changed, [({}, KEY)])
    assert status == 500 and "일부러 낸 실패" not in json.dumps(body, ensure_ascii=False)
    assert _saved() == (0, 0)


def test_감사_기록은_확인과_함께_저장된다(both, monkeypatch) -> None:
    """감사 기록이 혼자 먼저 저장하면 뒤에서 실패해도 되감을 수 없다."""
    calls: list[tuple] = []
    for module in (old_view, new_view):
        monkeypatch.setattr(module, "log_access", lambda *args, **more: calls.append((args, more)))
    both(_changed, [({}, {})])
    assert len(calls) == 2 and calls[0] == calls[1] and calls[1][1]["auto_commit"] is False


def test_캐시를_못_비워도_확인은_끝난다(both, monkeypatch) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("일부러 낸 실패")

    for module in (old_view, new_view):
        monkeypatch.setattr(module, "invalidate_dashboard_families", broken)
    (status, _), = both(_changed, [({}, {})])
    assert status == 200 and _saved() == (1, 0)
