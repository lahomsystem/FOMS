"""시공일 옮기기 · 저장 · 시공 메모를 손본 새 코드가 옛 코드와 같은 답 · SQL · 남는 줄을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import datetime
import itertools
import re
from typing import Any

import pytest
from sqlalchemy import event

from foms.areas.order_rules.service import construction_note as new_note
from foms.areas.order_rules.service import construction_schedule as new_sched
from foms.services.datetime_kst import get_today_kst
from foms.services.orders import construction_note as old_note
from foms.services.orders import construction_schedule as old_sched
from models import (
    Notification,
    Order,
    OrderEvent,
    OrderFieldChange,
    OrderMutationReceipt,
    User,
)
from tests.postgres._helpers import pg_session

ORDER_IDS = itertools.count(790_001)
USER_NOS = itertools.count(1)
FLAG = "FOMS_ITEM_CONSTRUCTION_DONE_ENABLED"
UUID = r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}"


def _day(offset: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=offset)).isoformat()


A, B, C, PAST, NEW = _day(3), _day(10), _day(20), _day(-5), _day(30)


def _doc(order_days: Any, item_days: tuple = (), stage: str = "PRODUCTION", **more: Any) -> dict:
    items = []
    for index, day in enumerate(item_days):
        item = {"product_name": f"제품{index}"}
        if day is not None:
            item["construction_date"] = day
        items.append(item)
    return {"workflow": {"stage": stage}, "parties": {"customer": {"name": "손님", "phone": "010-0000-0000"}},
            "site": {"address_full": "서울", "address_main": "서울"}, "items": items,
            "schedule": {"construction": {"date": order_days, "time": "오전"}}, "shipment": {}, **more}


SPLIT = _doc(f"{A}, {B}", (A, B, None, f"{A}, {B}"))
DOCS = [
    {}, {"schedule": "글"}, {"schedule": {"construction": 3}}, _doc(""), _doc(A, (A,)), _doc(A, (A, C)),
    SPLIT, _doc(f"{B}, {A}", (A, B)), _doc(f"{PAST}, {B}", (PAST, B)), _doc(f"{A}, {B}", (B, C, "아무 글")),
    _doc(f"{A} , {B}", (A, B)),
]


def _outcome(call: Any) -> Any:
    try:
        return "답", call()
    except Exception as error:  # noqa: BLE001 — 어떤 오류든 옛것과 같은지 견준다
        return type(error).__name__, str(error)


# --- 옮기기(DB 없이) -----------------------------------------------------------------


@pytest.mark.parametrize("flag", ["1", "0"])
def test_move_functions(monkeypatch: Any, flag: str) -> None:
    monkeypatch.setenv(FLAG, flag)
    froms = (None, "", "  ", A, B, C, PAST, "글", f" {B} ")
    tos = (A, B, C, NEW, "", "글")
    seen = set()
    for doc, from_date, to_date, today in itertools.product(DOCS, froms, tos, (None, get_today_kst() + datetime.timedelta(5))):
        got = []
        for code in (old_sched, new_sched):
            sd = copy.deepcopy(doc)
            answer = _outcome(lambda: code.move_construction_date(sd, from_date=from_date, to_date=to_date, today=today))
            got.append((answer, repr(sd)))
        assert got[0] == got[1], (doc, from_date, to_date, today)
        seen.add(got[1][0][0] if got[1][0][0] != "답" else bool(got[1][0][1]))
    assert seen == {True, False, "ScheduleInputError"}
    for doc, value in itertools.product(DOCS, (NEW, A, "", None, f"{A}, {NEW}", "글")):
        for name in ("move_first_date_for_field", "reschedule_text_after_fail"):
            got = []
            for code in (old_sched, new_sched):
                sd = copy.deepcopy(doc)
                got.append((_outcome(lambda: getattr(code, name)(sd, value)), repr(sd)))
            assert got[0] == got[1], (name, doc, value)


# --- 저장 ---------------------------------------------------------------------------


def _order(db: Any, sd: dict) -> int:
    order = Order(id=next(ORDER_IDS), received_date="2026-01-01", customer_name="손님", phone="010-0000-0000",
                  address="서울", product="장", is_erp_order=True, notes="메모",
                  erp_construction_date=str((sd.get("schedule") or {}).get("construction", {}).get("date") or "").split(",")[0].strip(),
                  erp_stage_code=(sd.get("workflow") or {}).get("stage"), structured_data=copy.deepcopy(sd))
    db.add(order)
    db.commit()
    return order.id


@pytest.fixture
def world(pg_engine: Any, monkeypatch: Any) -> Any:
    db = pg_session(pg_engine)
    n = next(USER_NOS)
    user = User(username=f"r9a_{n}", password="x", name=f"담당 r9a {n}", role="ADMIN", is_active=True)
    db.add(user)
    db.commit()
    said: list = []
    for module in (old_sched, new_sched, old_note, new_note):
        monkeypatch.setattr(module, "log_handled_exception", said.append)
    sqls: list = []

    def _sql(conn: Any, cursor: Any, statement: str, *rest: Any) -> None:
        sqls.append(statement)

    event.listen(pg_engine, "before_cursor_execute", _sql)
    try:
        yield db, user.id, sqls, said
    finally:
        event.remove(pg_engine, "before_cursor_execute", _sql)
        db.close()


def _spy(monkeypatch: Any, modes: str) -> list:
    """알림 함수를 바꿔 끼워 받은 값을 적는다. ``modes`` 가 'raise' 면 실패하게 한다."""
    calls: list = []

    def _fake(name: str) -> Any:
        def _call(db: Any, order: Any, *args: Any, **kwargs: Any) -> Any:
            if name.startswith("finalize"):
                calls.append((name, order, sorted(kwargs.items())))
            else:
                calls.append((name, copy.deepcopy(args), sorted(kwargs.items())))
            if modes == "raise":
                raise RuntimeError("알림 실패")
            return f"{name} 알림", True

        return _call

    for module in (old_sched, new_sched, old_note, new_note):
        for name in ("apply_drawing_order_change_alert", "apply_production_change_alert",
                     "finalize_drawing_order_change_alert", "finalize_production_change_alert"):
            if hasattr(module, name):
                monkeypatch.setattr(module, name, _fake(name))
    return calls


def _steady(value: Any, order_id: int) -> str:
    """도면팀 알림이 문서에 적는 시각 · 번호처럼 부를 때마다 달라지는 것을 지운다."""
    text = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?(\+\d\d:\d\d)?", "시각", repr(value))
    return re.sub(UUID, "번호", text).replace(str(order_id), "#")


def _left(db: Any, order_id: int) -> list:
    db.expire_all()
    order = db.get(Order, order_id)
    ledger = db.query(OrderFieldChange).filter_by(order_id=order_id).order_by(OrderFieldChange.id).all()
    skip = {"id", "order_id", "change_set_id", "changed_at", "created_at"}
    events = db.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.id).all()
    notes = db.query(Notification).filter_by(order_id=order_id).order_by(Notification.id).all()
    receipts = db.query(OrderMutationReceipt).order_by(OrderMutationReceipt.id).all()
    return [
        _steady(order.structured_data, order_id), order.erp_construction_date, order.erp_stage_code, order.mutation_version,
        order.structured_updated_at is None,
        _steady([{c.name: getattr(row, c.name) for c in OrderFieldChange.__table__.columns if c.name not in skip} for row in ledger], order_id),
        len({row.change_set_id for row in ledger}),
        [(e.event_type, e.payload, e.created_by_user_id) for e in events],
        [(row.notification_type, row.title, row.message.replace(str(order_id), "#")) for row in notes],
        [r.policy_id for r in receipts if str(order_id) in r.resulting_versions],
    ]


def _plain(result: Any) -> Any:
    """결과 객체를 칸 차례대로. 알림 줄은 번호가 달라 있는지만 본다."""
    if result is None or not hasattr(result, "__dataclass_fields__"):
        return result
    values = {name: getattr(result, name) for name in result.__dataclass_fields__}
    assert re.fullmatch(UUID, values.pop("change_set_id"))
    values["notifications"] = [
        (kind, notif if isinstance(notif, str) else notif is None, created)
        for kind, notif, created in values["notifications"]
    ]
    return type(result).__name__, list(values.items())


def _run(world: Any, calls: list, modules: tuple, sd: dict, act: Any) -> list:
    """옛 코드와 새 코드에 같은 주문을 하나씩 주고 답 · SQL · 알림 인자 · 남은 줄을 견준다."""
    db, user_id, sqls, said = world
    seen = []
    for code in modules:
        order_id = _order(db, sd)
        db.expire_all()
        order, user = db.get(Order, order_id), db.get(User, user_id)
        for log in (sqls, said, calls):
            log.clear()
        try:
            answer = act(code, db, order, user)
            db.commit()
            statements = list(sqls)
            answer = ("답", _plain(answer))
        except Exception as error:  # noqa: BLE001 — 어떤 오류든 옛것과 같은지 견준다
            statements = list(sqls)
            db.rollback()
            answer = (type(error).__name__, str(error))
        args = re.sub(UUID, "번호", repr(calls)).replace(str(order_id), "#")
        seen.append([answer, statements, args, list(said), _left(db, order_id)])
    for old, new in zip(*seen):
        assert old == new
    return seen[1]


SAVES = [
    (SPLIT, {"date": NEW, "time": "오후", "from_date": B}),
    (SPLIT, {"date": NEW, "time": "오후"}),
    (SPLIT, {"date": A, "time": "종일", "from_date": B}),
    (SPLIT, {"date": A, "time": "종일"}),
    (SPLIT, {"date": B, "time": "", "from_date": B}),
    (SPLIT, {"date": NEW, "time": "", "from_date": C}),
    (SPLIT, {"date": "", "time": ""}),
    # 제품 칸에만 있는 날을 옮긴다 — 주문 칸 글은 그대로여도 생산팀 알림은 간다
    (_doc(f"{A}, {B}", (B, C)), {"date": NEW, "time": "", "from_date": C}),
    (_doc(A, (A,)), {"date": NEW, "time": "오후", "keep_existing_time": True}),
    (_doc(A, (A,), "DRAWING"), {"date": A, "time": "오전"}),
    (_doc("", (), "DRAWING"), {"date": NEW, "time": "오후", "keep_existing_time": True}),
    ({}, {"date": NEW, "time": ""}),
]


@pytest.mark.parametrize("flag", ["1", "0"])
@pytest.mark.parametrize("alerts", ["real", "ok", "raise"])
def test_write_schedule(world: Any, monkeypatch: Any, flag: str, alerts: str) -> None:
    monkeypatch.setenv(FLAG, flag)
    calls = [] if alerts == "real" else _spy(monkeypatch, alerts)

    def _finish(code: Any, db: Any, result: Any) -> None:
        if alerts != "real":
            code.finalize_schedule_notifications(db, result)

    for sd, asked in SAVES:
        def _act(code: Any, db: Any, order: Any, user: Any, _asked: dict = asked) -> Any:
            result = code.write_construction_schedule(db, order, user, **_asked)
            _finish(code, db, result)
            return result

        answer, _statements, args, said, _rows = _run(world, calls, (old_sched, new_sched), sd, _act)
        if alerts == "raise" and answer[0] == "답":
            assert said[0] == "construction schedule drawing alert"
        if alerts == "ok" and answer[0] == "답":
            assert "apply_drawing" in args


@pytest.mark.parametrize("sd", [_doc("", stage="MEASURE"), _doc(A, (A,)), _doc("", stage="CONSTRUCTION"), SPLIT])
def test_partner_confirm_and_revert(world: Any, monkeypatch: Any, sd: dict) -> None:
    calls = _spy(monkeypatch, "ok")
    sd = {**sd, "partner_intake": {"requested_construction": {"date": NEW}}}
    _run(world, calls, (old_sched, new_sched), sd,
         lambda code, db, order, user: code.confirm_partner_request(db, order, user, date=NEW, time="오후"))
    _run(world, calls, (old_sched, new_sched), sd,
         lambda code, db, order, user: code.revert_to_partner_request(db, order, user))


# --- 시공 메모 -----------------------------------------------------------------------


@pytest.mark.parametrize("alerts", ["real", "ok", "raise"])
def test_add_note(world: Any, monkeypatch: Any, alerts: str) -> None:
    calls = [] if alerts == "real" else _spy(monkeypatch, alerts)
    cases = [
        (_doc(A), "사다리차 필요"), (_doc(A, notes={"construction_note": "첫 줄\n"}), " 둘째   줄 "),
        (_doc(A, notes="글 한 칸"), "더할 줄"), (_doc(A), "  "), (_doc(A, stage="DRAWING", notes={"other": 1}), "한 줄"),
    ]
    for sd, line in cases:
        def _act(code: Any, db: Any, order: Any, user: Any, _line: str = line) -> Any:
            result = code.add_construction_note(db, order, user, line=_line)
            if alerts != "real":
                code.finalize_note_notifications(db, result)
            return result

        answer, _statements, args, said, rows = _run(world, calls, (old_note, new_note), sd, _act)
        if answer[0] == "답":
            assert rows[-1] == ["CONSTRUCTION_NOTE_ADD"]
            if alerts == "raise":
                assert said[0] == "construction note drawing alert"
            if alerts == "ok":
                assert "apply_drawing" in args
