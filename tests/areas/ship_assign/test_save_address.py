"""출고 칸 저장 주소: 스위치를 켠 새 코드가 옛 코드와 똑같이 답하고 똑같이 적는다."""

from __future__ import annotations

import json
from itertools import groupby
from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from db import db_session, engine
from foms.api.shipment import settings as old_view
from foms.areas.ship_assign.routes import update as new_view
from foms.areas.ship_assign.service import save_order, save_request
from foms.services.common import dashboard_cache
from foms.services.orders import revision
from models import Notification, Order, SystemSetting, User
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
            # 시험 클라이언트는 json= 으로 받은 칸을 이름 차례로 바꿔 보내므로, 적은 차례 그대로 보낸다.
            return [answer(client.post(f"/api/erp/shipment/update/{order_id}", content_type="application/json",
                                       data=body if isinstance(body, str) else json.dumps(body),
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


def test_칸을_보낸_차례만_다르면_같은_요청이다(both) -> None:
    key = {"Idempotency-Key": "same-key-2"}
    answers = both(add_order, [({"site_extra": ["메모"], "construction_time": "오후"}, key),
                               ({"construction_time": "오후", "site_extra": ["메모"]}, key)])
    assert [status for status, _, _ in answers] == [200, 200]


def test_감사_기록은_저장과_함께_적힌다(both, monkeypatch) -> None:
    """감사 기록이 혼자 먼저 저장하면 뒤에서 실패해도 되감을 수 없다."""
    calls: list[tuple] = []
    for module in (old_view, save_order):
        monkeypatch.setattr(module, "log_access", lambda *args, **more: calls.append((args, more)))
    both(add_order, [({"site_extra": ["메모"], "construction_time": "오후"}, {})])
    assert len(calls) == 2 and calls[0] == calls[1] and calls[1][1]["auto_commit"] is False


@pytest.mark.parametrize("many", [True, False])
def test_옛_문서가_특이해도_저장된다(both, many) -> None:
    """열 명이 넘게 적힌 옛 주문과 문서가 비어 있는 주문."""
    def seed() -> int:
        order_id = add_order(workers=SIX + FIVE)
        if not many:
            db_session.get(Order, order_id).structured_data = None
            db_session.commit()
        return order_id

    assert _one(both(seed, [({"construction_time": "오후"}, {})]))[0] == 200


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
    ({"item_workers": {U1: SIX, U2: FIVE[:4], U3: SIX}}, 200),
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
    (_MAIN, {"construction_workers": [OURS_2], "as_seq": {"date": DAY, "n": 1}}, 400),
    (_MAIN, {"construction_workers": [OURS_2], "site_extra": ["메모"]}, 400),
    (_MAIN, {"construction_workers": [OURS_2], "construction_time": "오후"}, 400),
    (_MAIN, {}, 200),
])
def test_본_시공자_줄(both, shipment, body, status) -> None:
    answers = both(lambda: add_order(workers=["가짜AS기사"], status="AS_RECEIVED", **shipment), [({**body, "main_row": True}, {})])
    assert _one(answers)[0] == status


@pytest.mark.parametrize("shipment, main_row, drivers", [({}, False, 1), (_MAIN, False, 1), (_MAIN, True, 0)])
def test_AS_를_받은_뒤_바꾼_시공자는_맡은_기사로_적힌다(both, shipment, main_row, drivers) -> None:
    """본 시공자를 고칠 때는 AS 기사로 적지 않는다. 답에는 고친 쪽 칸의 이름이 온다."""
    cycle = {"cycle_id": "c1", "received_date": "2026-12-10", "transitions": [{"to": "RECEIVED", "at": "2026-12-10T00:00:00"}]}
    document = {"items": [item(U1), item(U2)], "schedule": {"construction": {"date": "2026-12-01"}},
                "shipment": {"construction_workers": ["가짜AS기사"], **shipment},
                "as_lifecycle": {"current_cycle_id": "c1", "cycles": [cycle]}}
    body = {"construction_workers": ["가짜새일꾼"], **({"main_row": True} if main_row else {})}
    status, text = _one(both(lambda: add_order(status="AS_RECEIVED", document=document), [(body, {})]))
    assert status == 200 and json.loads(text)["data"]["construction_workers"] == ["가짜새일꾼"]
    assignees = db_session.query(Order).one().structured_data["as_lifecycle"]["cycles"][0].get("assignees", [])
    assert [one["by"] for one in assignees if one["names"] == ["가짜새일꾼"]] == [EDITOR] * drivers


@pytest.mark.parametrize("marks", [{}, {"separate_items": [U2]}], ids=["표시없음", "별도표시"])
def test_나누지_않은_주문을_품목마다_나누면_별도_시공자는_남는다(both, marks: dict) -> None:
    """별도 시공으로 표시한 품목이 있으면, 처음 나눌 때 별도 시공자를 그 품목으로 옮긴다."""
    document = {"items": [item(U1), item(U2)], "schedule": {"construction": {"date": DAY}},
                "shipment": {"construction_workers": [OURS, OUTSOURCE], **marks}}
    status, text = _one(both(lambda: add_order(document=document), [({"item_workers": {U1: [OURS_2]}}, {})]))
    assert status == 200
    assert json.loads(text)["data"]["item_workers"][U2] == ([OUTSOURCE] if marks else [OURS, OUTSOURCE])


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


def test_본_시공자를_바꿔도_묶인_AS_는_그대로다(both, client) -> None:
    def seed() -> int:
        ship_id = _linked_as(client)
        order = db_session.get(Order, ship_id)
        order.structured_data = {**order.structured_data, "shipment": {**order.structured_data["shipment"], **_MAIN}}
        db_session.commit()
        return ship_id

    assert _one(both(seed, [({"construction_workers": ["가짜새일꾼"], "main_row": True}, {})]))[0] == 200


@pytest.fixture()
def break_after_save():
    """``break_after_save(글자)``: 저장을 커밋한 바로 뒤, 그 글자가 든 첫 SQL 한 번이 실패한다."""
    listeners: list[tuple[str, Any]] = []
    broken: list[str] = []

    def start(words: str) -> list[str]:
        step = {"now": "기다림"}

        def on_sql(_conn, _cursor, statement, parameters, _context, _many) -> None:
            if "SHIPMENT_SETTINGS_UPDATED" in repr(parameters):
                step["now"] = "저장함"
            elif step["now"] == "커밋함" and words in statement:
                step["now"] = "기다림"
                broken.append(statement)
                raise RuntimeError("일부러 낸 실패")

        def on_commit(_conn) -> None:
            if step["now"] == "저장함":
                step["now"] = "커밋함"

        listeners.extend([("before_cursor_execute", on_sql), ("commit", on_commit)])
        for name, listener in listeners:
            event.listen(engine, name, listener)
        return broken

    yield start
    for name, listener in listeners:
        event.remove(engine, name, listener)


def test_묶인_AS_를_못_맞춰도_저장은_남는다(both, client, break_after_save) -> None:
    broken = break_after_save("FROM orders")
    assert _one(both(lambda: _linked_as(client), [({"construction_workers": [OURS]}, {})], two_orders=True))[0] == 200
    assert len(broken) == 2


def test_상차지_알림을_못_적어도_저장은_남는다(both, break_after_save) -> None:
    def seed() -> int:
        add_user(OURS, team="CONSTRUCTION")
        return add_order(workers=[OURS])

    broken = break_after_save("INSERT INTO notifications")
    status, text = _one(both(seed, [({"item_load": {U1: 2}}, {})]))
    assert status == 200 and json.loads(text)["data"]["load_notified"] == [] and len(broken) == 2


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


@pytest.mark.parametrize("body, status", [({"construction_time": "오후", "settings_version": 999}, 409), ({"item_load": {U1: 3}}, 422)])
def test_거절한_저장은_그_자리에서_되감는다(both, monkeypatch, body, status) -> None:
    rolled: list[int] = []
    real = Session.rollback

    def counted(self: Session) -> None:
        rolled.append(1)
        real(self)

    monkeypatch.setattr(Session, "rollback", counted)
    counts: list[int] = []

    def seed() -> int:
        counts.append(len(rolled))
        return add_order()

    assert _one(both(seed, [(body, {})]))[0] == status
    before_old, before_new = counts
    assert before_new - before_old == len(rolled) - before_new > 0


@pytest.mark.parametrize("name", ["  가짜 출고 ", ""])
def test_바꾼_사람_이름은_앞뒤_빈칸을_떼고_적는다(both, name) -> None:
    def seed() -> int:
        order_id = add_order()
        db_session.query(User).filter_by(username=EDITOR).update({"name": name})
        db_session.commit()
        add_user(OURS, team="CONSTRUCTION")
        return order_id

    status, text = _one(both(seed, [({"item_load": {U1: 2}}, {})]))
    assert status == 200 and json.loads(text)["data"]["load_notified"] == [OURS]
    assert [row.created_by_name for row in db_session.query(Notification)] == [name.strip() or None]


def test_요청_열쇠_앞뒤_빈칸은_뗀다(both) -> None:
    body = {"item_load": {U1: 2}}
    answers = both(add_order, [(body, {"Idempotency-Key": key}) for key in ("k-9", "  k-9  ")])
    assert json.loads(answers[0][2])["data"]["mutation_receipt"] == json.loads(answers[1][2])["data"]["mutation_receipt"]


def test_캐시를_못_비워도_저장은_끝난다(both, monkeypatch) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("일부러 낸 실패")

    monkeypatch.setattr(dashboard_cache, "invalidate_order_dashboard_families", broken)
    assert _one(both(add_order, [({"construction_workers": [OURS_2]}, {})]))[0] == 200


def test_본문이_목록이면_500(both) -> None:
    assert _one(both(add_order, [(["목록"], {})]))[0] == 500


@pytest.mark.parametrize("body", ["", "null", "{깨진 글"])
def test_본문을_못_읽으면_빈_저장으로_본다(both, body) -> None:
    assert _one(both(add_order, [(body, {})]))[0] == 200


def test_설정이_없어도_저장된다(both) -> None:
    def seed() -> int:
        db_session.query(SystemSetting).delete()
        db_session.commit()
        return add_order()

    assert _one(both(seed, [({"item_workers": {U1: [OURS, OUTSOURCE]}}, {})]))[0] == 200
