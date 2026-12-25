"""시공 작업자 명부와 배정 명령: 새 함수가 옛 함수와 똑같이 읽고 적고 거절한다."""

from __future__ import annotations

from dataclasses import FrozenInstanceError, asdict, is_dataclass
from datetime import datetime
from types import SimpleNamespace
from typing import Any, Callable

import pytest
from sqlalchemy import event

from db import db_session
from foms.areas.ship_assign.service import crew_assignments as new_assignments
from foms.areas.ship_assign.service import crew_workers as new_workers
from foms.services.crew import assignments as old_assignments
from foms.services.crew import workers as old_workers
from models import InstallationWorker, OrderInstallationAssignment, User
from tests.areas.ship_assign.both_ways import first_differences, run_once
from tests.areas.ship_assign.seeds import add_order, add_user

LATER = datetime(2026, 12, 20, 1, 2, 3)
MISSING = 999


def _commands(workers: Any, assignments: Any) -> SimpleNamespace:
    """두 모듈의 공개 함수를 한 이름표로 묶는다."""
    return SimpleNamespace(**{name: getattr(module, name) for module in (workers, assignments)
                              for name in module.__all__ if callable(getattr(module, name))})


OLD, NEW = _commands(old_workers, old_assignments), _commands(new_workers, new_assignments)


def _plain(value: Any) -> Any:
    """옛 · 새 모듈의 답을 견줄 수 있는 값으로 푼다. 사전은 열쇠 차례까지 견준다."""
    if isinstance(value, (InstallationWorker, OrderInstallationAssignment)):
        return [(c.name, getattr(value, c.name)) for c in value.__table__.columns]
    if is_dataclass(value):
        return [(key, list(part.items()) if isinstance(part, dict) else part) for key, part in asdict(value).items()]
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
    """작업자 셋(하나는 비활성) · 사용자 둘(하나는 비활성) · 주문 하나. 첫 작업자만 배정돼 있다."""
    boss, gone = add_user("가짜담당"), add_user("가짜퇴사")
    db_session.query(User).filter_by(id=gone).update({"is_active": False})
    a, b, off = _worker("ext-a", "나시공"), _worker("ext-b", "가시공"), _worker("ext-off", "다시공", active=False)
    order = add_order()
    db_session.add(OrderInstallationAssignment(order_id=order, worker_id=a, status="ACTIVE", assigned_at=datetime(2026, 12, 1)))
    db_session.commit()
    return SimpleNamespace(boss=boss, gone=gone, a=a, b=b, off=off, order=order)


@pytest.fixture()
def both(app, monkeypatch):
    """명령들을 옛 모듈과 새 모듈로 돌려 같은지 보고, 새 답들을 준다."""
    def compare(*calls: Callable[[Any, Any], Any], seed: Callable[[], Any] = _seed) -> list[Any]:
        def act(commands: Any):
            return lambda planted: [_tried(lambda call=call: call(commands, planted)) for call in calls]

        with app.app_context():
            _, old = run_once(monkeypatch, seed, act(OLD))
            got, new = run_once(monkeypatch, seed, act(NEW))
        assert first_differences(old, new) == []
        return got

    return compare


def _kinds(answers: list[Any]) -> list[str]:
    return [answer[0] if isinstance(answer, tuple) else "됨" for answer in answers]


def test_작업자를_만든다(both) -> None:
    got = both(
        lambda c, s: c.create_worker(db_session, external_worker_id=" ext-n ", display_name=" 라시공 ", phone=" 010 ", user_id=s.boss),
        lambda c, s: c.create_worker(db_session, external_worker_id="ext-m", display_name="마시공", phone="  ", now=LATER),
        lambda c, s: c.create_worker(db_session, external_worker_id="e" * 64, display_name="이" * 120, phone="0" * 40),
        lambda c, s: c.create_worker(db_session, external_worker_id="ext-a", display_name="겹침"),
        lambda c, s: c.create_worker(db_session, external_worker_id="ext-z", display_name="가", user_id=MISSING),
        lambda c, s: c.create_worker(db_session, external_worker_id="ext-z", display_name="가", user_id=s.gone),
        *[lambda c, s, bad=bad: c.create_worker(db_session, **{"external_worker_id": "ext-z", "display_name": "가", **bad})
          for bad in ({"external_worker_id": None}, {"external_worker_id": " "}, {"external_worker_id": "e" * 65},
                      {"display_name": ""}, {"display_name": "이" * 121}, {"phone": "0" * 41})],
    )
    assert _kinds(got) == ["됨", "됨", "됨", "DuplicateExternalWorkerIdError", "LinkedUserInvalidError", "LinkedUserInvalidError",
                           *["CrewValidationError"] * 6]


def test_작업자를_고친다(both) -> None:
    got = both(
        lambda c, s: c.update_worker(db_session, s.a, display_name=" 새이름 ", phone="010", user_id=s.boss),
        lambda c, s: c.update_worker(db_session, s.a, now=LATER),
        lambda c, s: c.update_worker(db_session, s.a, phone=None, user_id=None),
        lambda c, s: c.update_worker(db_session, s.a, display_name=" "),
        lambda c, s: c.update_worker(db_session, s.a, phone="0" * 41),
        lambda c, s: c.update_worker(db_session, s.a, user_id=s.gone),
        lambda c, s: c.update_worker(db_session, MISSING, display_name="가"),
    )
    assert _kinds(got) == ["됨"] * 3 + ["CrewValidationError"] * 2 + ["LinkedUserInvalidError", "WorkerNotFoundError"]


def test_작업자를_비활성으로_바꾼다(both) -> None:
    got = both(
        lambda c, s: c.deactivate_worker(db_session, s.a),
        lambda c, s: c.deactivate_worker(db_session, s.b, now=LATER),
        lambda c, s: c.deactivate_worker(db_session, s.b),
        lambda c, s: c.deactivate_worker(db_session, MISSING),
        lambda c, s: c.release_worker(db_session, order_id=s.order, worker_id=s.a, reason="끝"),
        lambda c, s: c.deactivate_worker(db_session, s.a),
    )
    assert _kinds(got) == ["WorkerInUseError", "됨", "됨", "WorkerNotFoundError", "됨", "됨"]


def test_작업자를_읽는다(both) -> None:
    names, one, off, missing = both(
        lambda c, s: c.list_active_workers(db_session), lambda c, s: c.get_worker(db_session, s.a),
        lambda c, s: c.get_worker(db_session, s.off), lambda c, s: c.get_worker(db_session, MISSING))
    assert [w["display_name"] for w in names] == ["가시공", "나시공"]
    assert (one["display_name"], off["display_name"], missing[0]) == ("나시공", "다시공", "WorkerNotFoundError")


def test_배정하고_뗀다(both) -> None:
    def release(worker: str, reason: Any, order: int | None = None):
        return lambda c, s: c.release_worker(db_session, order_id=order or s.order, worker_id=getattr(s, worker), reason=reason,
                                             actor_user_id=s.boss, now=LATER)

    got = both(
        lambda c, s: c.assign_worker(db_session, order_id=s.order, worker_id=s.b, actor_user_id=s.boss),
        lambda c, s: c.assign_worker(db_session, order_id=s.order, worker_id=s.b),
        lambda c, s: c.assign_worker(db_session, order_id=s.order, worker_id=s.off),
        lambda c, s: c.assign_worker(db_session, order_id=s.order, worker_id=MISSING),
        lambda c, s: c.assign_worker(db_session, order_id=MISSING, worker_id=s.b),
        lambda c, s: c.active_worker_ids(db_session, s.order),
        release("a", " "), release("a", None), release("a", "가" * 501), release("a", "끝", MISSING),
        release("a", " " + "가" * 500), release("a", "또"),
        lambda c, s: c.active_worker_ids(db_session, s.order), lambda c, s: c.assignment_history(db_session, s.order),
        lambda c, s: c.assignment_history(db_session, MISSING),
    )
    assert _kinds(got) == ["됨", "WorkerAlreadyAssignedError", "InactiveWorkerError", "InactiveWorkerError", "CrewValidationError", "됨",
                           *["CrewValidationError"] * 4, "됨", "AssignmentNotActiveError", "됨", "됨", "됨"]
    assert [row["status"] for row in got[13]] == ["RELEASED", "ACTIVE"] and got[14] == []


def test_배정을_통째로_바꾼다(both) -> None:
    def replace(pick: Callable[[Any], list], order: int | None = None, **more: Any):
        return lambda c, s: c.replace_workers(db_session, order_id=order or s.order, worker_ids=pick(s), **more)

    got = both(
        replace(lambda s: [s.a, str(s.b)], actor_user_id=1, now=LATER), replace(lambda s: [s.b], actor_user_id=1, now=LATER),
        replace(lambda s: [s.b, s.b]), replace(lambda s: [s.off]), replace(lambda s: list(range(1, 22))),
        replace(lambda s: [s.b], reason="가" * 501), replace(lambda s: [s.b], MISSING),
        replace(lambda s: [], reason=" 모두 뗌 "), lambda c, s: c.assignment_history(db_session, s.order))
    assert _kinds(got) == ["됨", "됨", "CrewValidationError", "InactiveWorkerError", "AssignmentCapExceededError",
                           "CrewValidationError", "CrewValidationError", "됨", "됨"]
    assert [row["release_reason"] for row in got[8]] == ["REPLACED", "모두 뗌"]


def test_한_주문에는_스무_명까지만_배정한다(both) -> None:
    def seed() -> SimpleNamespace:
        return SimpleNamespace(ids=[_worker(f"ext-{n}", f"시공{n}") for n in range(21)], order=add_order())

    got = both(lambda c, s: c.replace_workers(db_session, order_id=s.order, worker_ids=s.ids[:19]),
               lambda c, s: c.assign_worker(db_session, order_id=s.order, worker_id=s.ids[19]),
               lambda c, s: c.assign_worker(db_session, order_id=s.order, worker_id=s.ids[20]),
               lambda c, s: c.replace_workers(db_session, order_id=s.order, worker_ids=s.ids[1:]),
               lambda c, s: c.replace_workers(db_session, order_id=s.order, worker_ids=[s.ids[7], s.ids[1]]),
               lambda c, s: c.active_worker_ids(db_session, s.order), seed=seed)
    assert _kinds(got) == ["됨", "됨", "AssignmentCapExceededError", "됨", "됨", "됨"] and got[5] == [2, 8]


def test_명령은_적은_것을_바로_DB_로_보낸다(both) -> None:
    """부르는 쪽이 저장하기 전에 번호를 쓰고 부딪힘도 그 자리에서 알게 한다. 주문 줄은 잠그고 읽는다."""
    def sent(command: Callable[[Any, Any, Any], Any]):
        def call(c: Any, s: Any) -> tuple[bool, bool]:
            session, locks = db_session(), []
            def watch(state: Any) -> None:
                locks.append(state.is_select and state.statement._for_update_arg is not None)

            event.listen(session, "do_orm_execute", watch)
            command(c, session, s)
            event.remove(session, "do_orm_execute", watch)
            return bool(session.new or session.dirty), any(locks)
        return call

    got = both(sent(lambda c, db, s: c.assign_worker(db, order_id=s.order, worker_id=s.b)),
               sent(lambda c, db, s: c.release_worker(db, order_id=s.order, worker_id=s.a, reason="끝")),
               sent(lambda c, db, s: c.replace_workers(db, order_id=s.order, worker_ids=[])),
               sent(lambda c, db, s: c.update_worker(db, s.a, phone=None, display_name="새이름")),
               sent(lambda c, db, s: c.deactivate_worker(db, s.a)))
    assert got == [(False, True)] * 3 + [(False, False)] * 2


def test_상수와_오류_종류가_옛것과_같다() -> None:
    def shape(value: Any) -> Any:
        return (getattr(value, "error_code", None), getattr(value, "status_code", None)) if callable(value) else value

    for old, new in ((old_workers, new_workers), (old_assignments, new_assignments)):
        assert [shape(getattr(old, name)) for name in old.__all__] == [shape(getattr(new, name)) for name in old.__all__]
    with pytest.raises(FrozenInstanceError):
        new_assignments.FreeNameAudit({}, [], {}).matched = {}


def test_적힌_이름을_명부와_맞춰_본다(both) -> None:
    def seed() -> None:
        for ext, name, active in (("e1", "Kim", True), ("e2", " kim ", True), ("e3", "나시공", False), ("e4", "가시공", True), ("e5", " ", True)):
            _worker(ext, name, active=active)
        add_order(workers=["하시공", " KIM ", "kim", "", None])
        add_order(workers=["나시공", "가시공", "kim", 7])
        for document in (["목록"], {}, {"shipment": None}, {"shipment": {"construction_workers": "kim"}},
                         {"shipment": {"construction_workers": {"kim": 1}}}, {"shipment": {"construction_workers": []}}):
            add_order(document=document)

    (matched, unmatched, seen), = both(lambda c, _s: c.audit_free_names(db_session), seed=seed)
    # 이름이 같은 활성 작업자 둘 가운데 누가 잡히는지는 DB 가 준 차례를 따른다. 옛것과 같은 사람인지는 both 가 본다.
    assert [name for name, _ in matched[1]] == ["kim", "가시공"] and matched[1][0][1] in (1, 2)
    assert unmatched == ("unmatched", ["7", "나시공", "하시공"])
    assert seen == ("occurrences", [("하시공", [1]), ("kim", [1, 2]), ("나시공", [2]), ("가시공", [2]), ("7", [2])])


def test_적힌_이름이_없으면_빈_결과다(both) -> None:
    (matched, unmatched, seen), = both(lambda c, _s: c.audit_free_names(db_session), seed=lambda: None)
    assert (matched[1], unmatched[1], seen[1]) == ([], [], [])


def test_사람이_고른_짝만_배정한다(both) -> None:
    got = both(lambda c, s: c.apply_backfill(db_session, []),
               lambda c, s: c.apply_backfill(db_session, [(s.order, s.a), (s.order, s.b), (s.order, s.b)], actor_user_id=s.boss, now=LATER),
               lambda c, s: c.apply_backfill(db_session, [(s.order, s.off)]),
               lambda c, s: c.active_worker_ids(db_session, s.order))
    assert got[:2] == [0, 1] and got[2][0] == "InactiveWorkerError" and len(got[3]) == 2
