"""출고 칸 저장 주소: 스위치를 켠 새 코드가 옛 코드와 똑같이 답하고 똑같이 적는다."""

from __future__ import annotations

import json
from itertools import groupby
from typing import Any

import pytest

from db import db_session
from foms.api.shipment import settings as old_view
from foms.areas.ship_assign.routes import update as new_view
from foms.areas.ship_assign.service import save_request
from foms.services.common import dashboard_cache
from foms.services.orders import revision
from models import Order, SystemSetting
from tests.areas.ship_assign.both_ways import (
    answer,
    first_differences,
    run_once,
)
from tests.areas.ship_assign.seeds import (
    DAY,
    OURS,
    OURS_2,
    OUTSOURCE,
    U1,
    U2,
    U3,
    add_order,
    add_settings,
    add_user,
    item,
)
from tests.domains.test_shipment_as_recommendations import (
    _apply,
    _make_as_order_with_cycle,
)

EDITOR = "가짜출고담당"
# 이름 끝의 숫자는 떼고 저장하므로 글자로 가른다.
SIX = [f"가짜일꾼{c}" for c in "가나다라마바"]
FIVE = [f"가짜도움{c}" for c in "가나다라마"]


def _settle_two_orders(text: str) -> str:
    """주문 둘을 한꺼번에 저장할 때 날짜 맞추는 훅이 읽는 차례만 맞춘다.

    훅이 집합을 돌며 읽으므로, 옛 코드끼리 견줘도 어느 주문을 먼저 읽을지 매번 다르다.
    """
    text = text.replace("orders.id IN (?, ?)', '(2, 1)')", "orders.id IN (?, ?)', '(1, 2)')")
    lines: list[str] = []
    for is_date_read, run in groupby(text.split("\n"), key=lambda line: line.startswith("('sql', 'SELECT order_schedule_dates")):
        lines += sorted(run) if is_date_read else run
    return "\n".join(lines)


@pytest.fixture()
def both(client, monkeypatch, modes):
    """``both(씨앗, 요청들)`` 을 옛 코드와 새 코드로 돌려 같은지 보고, 새 코드가 준 답들을 준다."""
    new_calls: list[int] = []
    real_gate = new_view.shipment_edit_gate

    def gate():
        new_calls.append(1)
        return real_gate()

    monkeypatch.setattr(new_view, "shipment_edit_gate", gate)

    def compare(seed, requests: list, *, login: str | None = EDITOR, role: str = "STAFF", team: str | None = "SHIPMENT",
                reaches_view: bool = True, two_orders: bool = False) -> list[tuple]:
        def planted() -> tuple[int, int | None]:
            add_settings()
            user_id = add_user(login, role=role, team=team) if login else None
            return seed(), user_id

        def act(ids: tuple[int, int | None]) -> list[tuple]:
            order_id, user_id = ids
            with client.session_transaction() as sess:
                sess.clear()
                if user_id:
                    sess.update(user_id=user_id, username=login, role=role)
            return [answer(client.post(f"/api/erp/shipment/update/{order_id}", json=body,
                                       headers={"X-Requested-With": "XMLHttpRequest", **headers}))
                    for body, headers in requests]

        modes["ship_assign"] = "old"
        _, old = run_once(monkeypatch, planted, act)
        assert not new_calls
        modes["ship_assign"] = "all"
        answers, new = run_once(monkeypatch, planted, act)
        assert len(new_calls) == (len(requests) if reaches_view else 0)
        if two_orders:
            old, new = _settle_two_orders(old), _settle_two_orders(new)
        assert first_differences(old, new) == []
        return answers

    return compare


def _one(answers: list[tuple]) -> tuple[int, str]:
    (status, _headers, text), = answers
    return status, text


@pytest.mark.parametrize("login, role, team, status, reaches_view", [
    (None, "STAFF", None, 302, False),
    ("가짜시공", "STAFF", "CONSTRUCTION", 403, False),
    ("가짜시공장", "ADMIN", "CONSTRUCTION", 403, True),
    ("가짜영업", "STAFF", "SALES", 403, False),
    ("가짜구경", "VIEWER", "SHIPMENT", 403, False),
    ("가짜관리", "ADMIN", None, 200, True),
    ("가짜상담", "STAFF", "CS", 200, True),
    ("가짜출고", "MANAGER", "SHIPMENT", 200, True),
])
def test_권한(both, login, role, team, status, reaches_view) -> None:
    answers = both(add_order, [({"construction_time": "오후"}, {})], login=login, role=role, team=team,
                   reaches_view=reaches_view)
    assert _one(answers)[0] == status


@pytest.mark.parametrize("body", [{"item_load": {U1: 2}}, {"construction_time": "오후"}])
def test_프리랜서는_상차지만_못_바꾼다(both, monkeypatch, body) -> None:
    for module in (old_view, save_request):
        monkeypatch.setattr(module, "is_list_freelancer", lambda _user: True)
    assert _one(both(add_order, [(body, {})]))[0] == (403 if "item_load" in body else 200)


@pytest.mark.parametrize("body, headers, status", [
    ({"settings_version": 999}, {}, 409),
    ({"settings_version": "999"}, {}, 409),
    ({}, {"If-Match": '"999"'}, 409),
    ({"settings_version": 1}, {"If-Match": "999"}, 409),
    ({"settings_version": "숫자아님"}, {}, 200),
    ({"settings_version": None}, {}, 200),
    ({"settings_version": " "}, {}, 200),
])
def test_판_번호가_어긋나면_409(both, body, headers, status) -> None:
    answers = both(add_order, [({"construction_time": "오후", **body}, headers)])
    assert _one(answers)[0] == status


def test_판_번호가_맞으면_이어서_저장된다(both) -> None:
    answers = both(add_order, [({"construction_time": "오후", "settings_version": n}, {}) for n in (1, 2, 2)])
    assert [status for status, _, _ in answers] == [200, 200, 409]


def test_같은_요청을_두_번_보내면_한_번만_적고_알린다(both) -> None:
    def seed() -> int:
        add_user(OURS, team="CONSTRUCTION")
        add_user(OURS_2, team="CONSTRUCTION")
        return add_order()

    key = {"Idempotency-Key": "same-key-1"}
    same = {"construction_workers": [OURS, OURS_2], "item_load": {U1: 2}}
    first, again, other = both(seed, [(same, key), (same, key), ({"construction_time": "오후"}, key)])
    assert first[0] == again[0] == 200 and other[0] == 409
    told = [json.loads(text)["data"]["load_notified"] for _, _, text in (first, again)]
    assert told[0] and told[1] == []


@pytest.mark.parametrize("body, status", [
    ({"construction_workers": [OURS_2]}, 200),
    ({"construction_workers": [f" {OURS} ", OURS, {"name": OURS_2}, "", None]}, 200),
    ({"construction_workers": []}, 200),
    ({"construction_workers": None}, 200),
    ({"construction_workers": "글자"}, 200),
    ({"construction_workers": SIX + FIVE}, 200),
    ({"item_workers": {U1: [OURS_2], U2: [OUTSOURCE]}}, 200),
    ({"item_workers": {U1: []}}, 200),
    ({"item_workers": {U1: SIX + FIVE}}, 422),
    ({"item_workers": "글자"}, 200),
    ({"item_workers": {"idx:0": [OURS_2]}}, 200),
    ({"item_workers": {"없는참조": [OURS_2]}}, 200),
    ({"item_workers": {U1: [OURS, OUTSOURCE]}}, 422),
    ({"item_workers": {U1: SIX, U2: FIVE}}, 422),
    ({"item_workers": {U1: [OURS]}, "construction_workers": [OURS]}, 400),
])
def test_시공자(both, body, status) -> None:
    def seed() -> int:
        add_user(OURS_2, team="CONSTRUCTION")
        return add_order()

    assert _one(both(seed, [(body, {})]))[0] == status


def test_품목_칸을_쓰는_주문에_주문_칸으로_보내기(both) -> None:
    answers = both(lambda: add_order(workers=[OURS, OURS_2], item_workers={U1: [OURS], U2: [OURS_2]}),
                   [({"construction_workers": [OURS_2]}, {}), ({"site_extra": ["메모"]}, {})])
    assert [status for status, _, _ in answers] == [200, 200]


@pytest.mark.parametrize("load, status", [
    ({U1: 2}, 200), ({U1: 12, U2: "2"}, 200), ({U1: 1}, 200), ({}, 200), ({U1: None}, 422),
    ({U1: 3}, 422), ({U1: 0}, 422), ({U1: True}, 422), ({U2: 2, "idx:99": 2}, 422), ({"없는참조": 1}, 422),
    ([U1], 400), ("1", 400), (None, 400), (2, 400),
])
def test_상차지(both, load, status) -> None:
    def seed() -> int:
        add_user(OURS, team="CONSTRUCTION")
        return add_order()

    assert _one(both(seed, [({"item_load": load}, {})]))[0] == status


def test_상차지를_바꿨다가_되돌리면_알림도_따라간다(both) -> None:
    def seed() -> int:
        add_user(OURS, team="CONSTRUCTION")
        return add_order()

    answers = both(seed, [({"item_load": {U1: 2}}, {}), ({"item_load": {U2: 2}}, {}), ({"item_load": {U1: 1, U2: 1}}, {})])
    assert [status for status, _, _ in answers] == [200, 200, 200]


def test_번호_없는_옛_품목은_저장하며_번호를_단다(both) -> None:
    def seed() -> int:
        add_user(OURS, team="CONSTRUCTION")
        return add_order(items=[item(None, "4410"), item(None, "900")])

    answers = both(seed, [
        ({"item_workers": {"idx:1": [OURS_2]}, "item_load": {"idx:1": 2}}, {}),
        ({"item_load": {"idx:0": 2}}, {}),
    ])
    assert [status for status, _, _ in answers] == [200, 200] and "item_refs" in answers[0][2]


@pytest.mark.parametrize("body", [
    {"construction_time": "오후 2시"},
    {"construction_time": ""},
    {"construction_time": None},
    {"site_extra": ["앞마당", {"text": "사다리차", "color": "red"}, {"text": " "}]},
    {"site_extra": []},
    {"site_extra": "글자"},
    {"모르는칸": 1},
    {},
])
def test_시간과_현장_메모(both, body) -> None:
    assert _one(both(add_order, [(body, {})]))[0] == 200


@pytest.mark.parametrize("bodies", [
    [{"as_note": " 문짝\r\n가져가기 "}, {"as_note": ""}],
    [{"as_note": "가" * 5000}],
    [{"as_note": None}],
    [{"as_seq": {"date": DAY, "n": 3}}, {"as_seq": None}],
    [{"as_seq": {"date": DAY, "n": "글자"}}],
    [{"as_seq": {"date": "", "n": 1}}],
    [{"as_note": "같이", "as_seq": {"date": DAY, "n": "2"}, "construction_workers": [OURS_2]}],
])
def test_AS_메모와_순서(both, bodies) -> None:
    answers = both(lambda: add_order(status="AS_RECEIVED"), [(body, {}) for body in bodies])
    assert {status for status, _, _ in answers} == {200}


_MAIN = {"main_installers": [OURS, OURS_2], "main_installers_until": DAY}


@pytest.mark.parametrize("shipment, body, status", [
    (_MAIN, {"construction_workers": ["가짜새일꾼"]}, 200),
    (_MAIN, {"construction_workers": []}, 422),
    ({}, {"construction_workers": [OURS_2]}, 422),
    ({**_MAIN, "main_item_workers": {U1: [OURS], U2: [OURS], U3: [OURS_2]}}, {"item_workers": {U3: ["가짜새일꾼"]}}, 200),
    (_MAIN, {"construction_workers": [OURS_2], "item_load": {U1: 2}}, 400),
    (_MAIN, {"construction_workers": [OURS_2], "as_note": "메모"}, 400),
    (_MAIN, {}, 200),
])
def test_본_시공자_줄(both, shipment, body, status) -> None:
    answers = both(lambda: add_order(workers=["가짜AS기사"], status="AS_RECEIVED", **shipment), [({**body, "main_row": True}, {})])
    assert _one(answers)[0] == status


def _linked_as(client) -> int:
    """AS 하나를 묶어 둔 출고 주문."""
    actor = add_user("가짜묶는이", team="CS")
    ship_id = add_order(workers=[], days=("2026-12-16",))
    as_id = _make_as_order_with_cycle(actor)
    with client.session_transaction() as sess:
        sess.clear()
        sess.update(user_id=actor, username="가짜묶는이", role="STAFF")
    _apply(client, ship_id, as_id)
    return ship_id


def test_묶인_AS_의_시공자도_같이_바뀐다(both, client) -> None:
    both(lambda: _linked_as(client), [({"construction_workers": [OURS]}, {}), ({"item_workers": {U1: [OURS_2]}}, {})], two_orders=True)
    as_order = db_session.query(Order).filter_by(status="AS_RECEIVED").one()
    assert as_order.structured_data["shipment"]["construction_workers"]


@pytest.mark.parametrize("columns", [{"status": "DELETED"}, None])
def test_없는_주문은_404(both, columns) -> None:
    def seed() -> int:
        order_id = add_order()
        if columns is None:
            return order_id + 100
        db_session.query(Order).filter_by(id=order_id).update(columns)
        db_session.commit()
        return order_id

    assert _one(both(seed, [({"construction_time": "오후"}, {})]))[0] == 404


def test_저장하다_난_모르는_실패는_되감고_500(both, monkeypatch) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("일부러 낸 실패")

    monkeypatch.setattr(revision, "_lookup_receipt", broken)
    status, text = _one(both(add_order, [({"construction_time": "오후"}, {"Idempotency-Key": "k1"})]))
    assert status == 500 and "message" in text


def test_캐시를_못_비워도_저장은_끝난다(both, monkeypatch) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("일부러 낸 실패")

    monkeypatch.setattr(dashboard_cache, "invalidate_order_dashboard_families", broken)
    assert _one(both(add_order, [({"construction_workers": [OURS_2]}, {})]))[0] == 200


def test_본문이_목록이면_500(both) -> None:
    assert _one(both(add_order, [(["목록"], {})]))[0] == 500


def test_설정이_없어도_저장된다(both) -> None:
    def seed() -> int:
        db_session.query(SystemSetting).delete()
        db_session.commit()
        return add_order()

    assert _one(both(seed, [({"item_workers": {U1: [OURS, OUTSOURCE]}}, {})]))[0] == 200
