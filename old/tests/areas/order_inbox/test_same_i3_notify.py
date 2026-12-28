"""새 제안 폰 알림(받는 사람 · 알림 줄)을 옛 코드와 새 코드가 같게 만드는지 나란히 돌려 본다. 폰으로는 보내지 않는다."""

from __future__ import annotations

import datetime
import logging
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.areas.order_inbox.service import notify as new_notify
from foms.services.erp_actions import notify as old_notify
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.graft_flags import FLAGS
from models import Notification, NotificationUserState, Order, User
from tests.support.graft_switches import switches  # noqa: F401

SIDES = (old_notify, new_notify)
MANAGER = "홍길동"


@pytest.fixture(autouse=True)
def world(app: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """화면 · 할 일 · 폰 알림 스위치만 켠다."""
    for env in FLAGS.values():
        monkeypatch.delenv(f"{env}_ENABLED", raising=False)
        monkeypatch.delenv(f"{env}_COHORT", raising=False)
    for short in ("brain_ui", "actions"):
        monkeypatch.setenv(f"{FLAGS[short]}_ENABLED", "1")
        monkeypatch.setenv(f"{FLAGS[short]}_COHORT", "all")
    monkeypatch.setenv(f"{FLAGS['push']}_ENABLED", "1")
    monkeypatch.setattr(old_notify, "enqueue_push_for_notification", lambda *_a, **_k: {"enqueued": True})
    with app.test_request_context("/"):
        yield
        db_session.rollback()


def _user(role: str = "STAFF", team: str | None = "SALES", name: str = "김철수", active: bool = True) -> int:
    number = db_session.query(User).count() + 1
    row = User(username=f"i3_{number}", password="x", role=role, team=team, name=name, is_active=active)
    db_session.add(row)
    db_session.commit()
    return row.id


def _order(manager: str | None = None) -> int:
    doc: dict[str, Any] = {"workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": "이영희"}}}
    if manager:
        doc["parties"]["manager"] = {"name": manager}
    row = Order(received_date="2030-01-01", customer_name="이영희", phone="010-0000-0000", address="서울", product="장",
                status="PRODUCTION", is_erp_order=True, structured_data=doc, manager_name=manager)
    sync_erp_flat_columns(row, doc)
    db_session.add(row)
    db_session.commit()
    return row.id


def _proposal(order_id: int | None, action: str = "schedule_construction", by: str = "agent:schedule") -> Any:
    return SimpleNamespace(id=77, action=action, order_id=order_id, proposed_by=by)


def _cells(row: Any, *skipped: str) -> dict[str, Any]:
    """줄의 모든 칸. 번호와 때는 빼고, 때 칸은 비었는지만 본다."""
    found = {}
    for column in type(row).__table__.columns:
        if column.name in ("id", *skipped):
            continue
        value = getattr(row, column.name)
        found[column.name] = "<때>" if isinstance(value, datetime.datetime) else value
    return found


def _made(module: Any, proposal: Any) -> tuple[Any, ...]:
    """한쪽을 돌려 (받는 사람, 만든 수, 알림 줄, 상태 줄, 쌓인 번호 수, 앞서 쓴 줄이 남았나)를 적고 되감는다."""
    # 시험 DB 는 먼저 한 줄을 써 두어야 저장점 풀기가 진짜 커밋이 되지 않는다.
    opener = User(username="i3_opener", password="x", role="STAFF", name="홍길동", is_active=False)
    db_session.add(opener)
    db_session.flush()
    people = module.recipients(db_session, proposal)
    count = module.proposal_created(db_session, proposal)
    notes = db_session.query(Notification).order_by(Notification.id).all()
    order_of = {note.id: place for place, note in enumerate(notes)}
    states = db_session.query(NotificationUserState).order_by(NotificationUserState.notification_id,
                                                             NotificationUserState.user_id).all()
    pending = list(db_session.info.get(module.PENDING_KEY, []))
    assert pending == [note.id for note in notes]
    result = (people, count, [_cells(note) for note in notes],
              [(order_of[state.notification_id], _cells(state, "notification_id")) for state in states],
              len(pending), db_session.query(User).filter_by(username="i3_opener").count())
    db_session.rollback()
    assert db_session.query(Notification).count() == 0
    return result


def _same(proposal: Any) -> tuple[Any, ...]:
    old, new = (_made(module, proposal) for module in SIDES)
    assert new == old
    return old


def _check(proposal: Any, expected: list[int]) -> tuple[Any, ...]:
    people, count, notes, _states, pending, _ = result = _same(proposal)
    assert people == expected
    assert count == pending == len(expected)
    assert [note["target_user_id"] for note in notes] == expected
    return result


def test_manager_who_can_settle_keeps_the_team_out() -> None:
    admin = _user("ADMIN", None)
    manager = _user(name=MANAGER)
    _user(team="SHIPMENT")
    made = _check(_proposal(_order(MANAGER)), [manager, admin])
    assert made[2][0]["created_by_name"] == "일정 AI" and len(made[3]) == 2


def test_manager_who_cannot_settle_brings_the_team() -> None:
    manager = _user(name=MANAGER)
    admin = _user("ADMIN", None)
    drawing = _user(team="DRAWING")
    _check(_proposal(_order(MANAGER), "assign_draftsman"), [manager, admin, drawing])


def test_no_manager_goes_to_admin_and_teams() -> None:
    sales, shipment = _user(), _user(team="SHIPMENT")
    _user(team="CS")
    _user(team="SHIPMENT", active=False)
    _user("VIEWER", "SHIPMENT")
    admin = _user("ADMIN", None)
    _check(_proposal(_order(), by="1"), [admin, sales, shipment])


def test_overlapping_person_appears_once() -> None:
    both = _user("ADMIN", "SALES", name=MANAGER)
    admin_in_team = _user("ADMIN", "SHIPMENT")
    _check(_proposal(_order(MANAGER)), [both, admin_in_team])
    shipment = _user(team="SHIPMENT")
    _check(_proposal(_order()), [both, admin_in_team, shipment])


def test_twenty_at_most_and_team_drops_first() -> None:
    team = [_user(team="SHIPMENT") for _ in range(new_notify.MAX_RECIPIENTS + 1)]
    admins = [_user("ADMIN", None) for _ in range(2)]
    _check(_proposal(_order()), admins + team[:18])


def test_nobody_to_tell() -> None:
    _user(team="DRAWING")
    _check(_proposal(_order()), [])


@pytest.mark.parametrize("missing", ["주문 번호 없음", "없는 주문", "없는 할 일", "할 일 이름 없음"])
def test_missing_order_or_action(missing: str) -> None:
    _user("ADMIN", None)
    order_id = _order()
    proposal = {"주문 번호 없음": _proposal(None), "없는 주문": _proposal(999_999),
                "없는 할 일": _proposal(order_id, "no_such_action"), "할 일 이름 없음": _proposal(order_id, None)}[missing]
    _check(proposal, [])


def test_push_switch_off(monkeypatch: pytest.MonkeyPatch) -> None:
    admin = _user("ADMIN", None)
    monkeypatch.delenv(f"{FLAGS['push']}_ENABLED")
    people, count, notes, states, pending, _ = _same(_proposal(_order()))
    assert (people, count, notes, states, pending) == ([admin], 0, [], [], 0)


def test_failure_rewinds_only_the_savepoint(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    """둘째 사람에서 넘어지면 첫 사람 줄까지 되감기고 0, 앞서 쓴 줄은 남고 기록이 한 줄 남는다."""
    admins = [_user("ADMIN", None), _user("ADMIN", None)]
    proposal = _proposal(_order())
    seen = []
    for module in SIDES:
        calls: list[int] = []
        real = module.fan_out_new_notification

        def broken(session: Any, note: Any, real: Any = real, calls: list[int] = calls) -> None:
            calls.append(1)
            if len(calls) > 1:
                raise RuntimeError("지어낸 실패")
            real(session, note)

        with monkeypatch.context() as during:
            during.setattr(module, "fan_out_new_notification", broken)
            caplog.clear()
            with caplog.at_level(logging.DEBUG, logger="foms.services.erp_actions.notify"):
                result = _made(module, proposal)
        lines = [(r.name, r.levelname, r.getMessage()) for r in caplog.records if r.name.endswith("erp_actions.notify")]
        seen.append((result, lines, len(calls)))
    assert seen[0] == seen[1]
    (people, count, notes, states, pending, kept), lines, calls_made = seen[0]
    assert (people, count, notes, states, pending, kept, calls_made) == (admins, 0, [], [], 0, 1, 2)
    assert [line[1] for line in lines] == ["WARNING"]
