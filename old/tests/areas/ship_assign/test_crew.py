"""주문에 시공 작업자를 붙이고 떼기: 새 함수가 옛 함수와 똑같이 읽고 적고 거절한다."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Any, Callable

import pytest
from sqlalchemy import event

from db import db_session
from foms.areas.ship_assign.service import crew_assignments as new_assignments
from foms.services.crew import assignments as old_assignments
from foms.services.crew import workers as old_workers
from models import InstallationWorker, OrderInstallationAssignment
from tests.areas.ship_assign.both_ways import first_differences, run_once
from tests.areas.ship_assign.seeds import add_order

LATER = datetime(2026, 12, 20, 1, 2, 3)
MISSING = 999


def _plain(value: Any) -> Any:
    """옛 · 새 모듈의 답을 견줄 수 있는 값으로 푼다."""
    if isinstance(value, (InstallationWorker, OrderInstallationAssignment)):
        return [(c.name, getattr(value, c.name)) for c in value.__table__.columns]
    return [_plain(one) for one in value] if isinstance(value, list) else value


def _tried(call: Callable[[], Any]) -> Any:
    """명령 하나의 답. 거절이면 (종류 · 글 · 번호 · 상태 · 붙은 값)을 주고 되감는다."""
    try:
        out = _plain(call())
        db_session.commit()
        return out
    except RuntimeError as error:
        db_session.rollback()
        return type(error).__name__, str(error), error.error_code, error.status_code, sorted(vars(error).items())


def _worker(ext: str, name: str, *, active: bool = True) -> int:
    row = InstallationWorker(external_worker_id=ext, display_name=name, is_active=active)
    db_session.add(row)
    db_session.commit()
    return row.id


def _seed() -> SimpleNamespace:
    """작업자 셋(하나는 비활성) · 주문 하나. 첫 작업자만 배정돼 있다."""
    a, b, off = _worker("ext-a", "나시공"), _worker("ext-b", "가시공"), _worker("ext-off", "다시공", active=False)
    order = add_order()
    db_session.add(OrderInstallationAssignment(order_id=order, worker_id=a, status="ACTIVE", assigned_at=datetime(2026, 12, 1)))
    db_session.commit()
    return SimpleNamespace(a=a, b=b, off=off, order=order)


@pytest.fixture()
def both(app, monkeypatch):
    """명령들을 옛 모듈과 새 모듈로 돌려 같은지 보고, 새 답들을 준다."""
    def compare(*calls: Callable[[Any, Any], Any], seed: Callable[[], Any] = _seed) -> list[Any]:
        def act(commands: Any):
            return lambda planted: [_tried(lambda call=call: call(commands, planted)) for call in calls]

        with app.app_context():
            _, old = run_once(monkeypatch, seed, act(old_assignments))
            got, new = run_once(monkeypatch, seed, act(new_assignments))
        assert first_differences(old, new) == []
        return got

    return compare


def _kinds(answers: list[Any]) -> list[str]:
    return [answer[0] if isinstance(answer, tuple) else "됨" for answer in answers]


def test_배정을_통째로_바꾼다(both) -> None:
    def replace(pick: Callable[[Any], list], order: int | None = None, **more: Any):
        return lambda c, s: c.replace_workers(db_session, order_id=order or s.order, worker_ids=pick(s), **more)

    got = both(
        replace(lambda s: [s.a, str(s.b)], actor_user_id=1, now=LATER), replace(lambda s: [s.b], actor_user_id=1, now=LATER),
        replace(lambda s: [s.b, s.b]), replace(lambda s: [s.off]), replace(lambda s: [MISSING]), replace(lambda s: list(range(1, 22))),
        replace(lambda s: [s.b], reason="가" * 501), replace(lambda s: [s.b], MISSING),
        replace(lambda s: [], reason=" 모두 뗌 "), lambda c, s: c.active_worker_ids(db_session, s.order), _history)
    assert _kinds(got) == ["됨", "됨", "CrewValidationError", "InactiveWorkerError", "InactiveWorkerError", "AssignmentCapExceededError",
                           "CrewValidationError", "CrewValidationError", "됨", "됨", "됨"]
    assert got[9] == [] and [dict(row)["release_reason"] for row in got[10]] == ["REPLACED", "모두 뗌"]


def _history(_commands: Any, seeded: SimpleNamespace) -> list[OrderInstallationAssignment]:
    """뗀 것까지 모두. 두 모듈이 DB 에 똑같이 적었는지 본다."""
    rows = db_session.query(OrderInstallationAssignment).filter_by(order_id=seeded.order)
    return rows.order_by(OrderInstallationAssignment.id).all()


def test_한_주문에는_스무_명까지만_배정한다(both) -> None:
    def seed() -> SimpleNamespace:
        return SimpleNamespace(ids=[_worker(f"ext-{n}", f"시공{n}") for n in range(21)], order=add_order())

    got = both(lambda c, s: c.replace_workers(db_session, order_id=s.order, worker_ids=s.ids),
               lambda c, s: c.replace_workers(db_session, order_id=s.order, worker_ids=s.ids[1:]),
               lambda c, s: c.replace_workers(db_session, order_id=s.order, worker_ids=[s.ids[7], s.ids[1]]),
               lambda c, s: c.active_worker_ids(db_session, s.order), seed=seed)
    assert _kinds(got) == ["AssignmentCapExceededError", "됨", "됨", "됨"] and got[3] == [2, 8]


def test_바꾼_것을_바로_DB_로_보낸다(both) -> None:
    """부르는 쪽이 저장하기 전에 번호를 쓰고 부딪힘도 그 자리에서 알게 한다. 주문 줄은 잠그고 읽는다."""
    def sent(c: Any, s: Any) -> tuple[bool, bool]:
        session, locks = db_session(), []

        def watch(state: Any) -> None:
            locks.append(state.is_select and state.statement._for_update_arg is not None)

        event.listen(session, "do_orm_execute", watch)
        c.replace_workers(session, order_id=s.order, worker_ids=[s.b])
        event.remove(session, "do_orm_execute", watch)
        return bool(session.new or session.dirty), any(locks)

    assert both(sent) == [(False, True)]


def test_상수와_오류_종류가_옛것과_같다() -> None:
    def shape(value: Any) -> Any:
        return (value.error_code, value.status_code) if isinstance(value, type) else value

    old = {**vars(old_workers), **vars(old_assignments)}
    for name in ("CrewError", "CrewValidationError", "AssignmentCapExceededError", "InactiveWorkerError",
                 "MAX_INSTALLATION_WORKERS", "REASON_MAX"):
        assert shape(old[name]) == shape(getattr(new_assignments, name))
