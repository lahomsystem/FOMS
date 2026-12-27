"""날짜 · 입금 맞추기의 새 코드가 옛 코드와 같은 줄 · 같은 기록 · 같은 오류를 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import itertools
import random
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
import sqlalchemy.orm
from flask import Flask
from flask import session as flask_session
from sqlalchemy import event
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.queries import payment_sync as new_payment_queries
from foms.areas.order_rules.service import (
    balance_due as new_balance,
)
from foms.areas.order_rules.service import (
    date_specs as new_specs,
)
from foms.areas.order_rules.service import (
    date_sync as new_date,
)
from foms.areas.order_rules.service import (
    payment_sync as new_payment,
)
from foms.services import order_date_sync as old_date
from foms.services import order_payment_sync as old_payment
from foms.services.notifications import measure_same_day, shipment_change
from foms.services.orders import balance_due as old_balance
from models import Order, OrderEvent, OrderScheduleDate

ORDER_IDS = itertools.count(740_001)
EVENTS = ("before_flush", "after_soft_rollback", "after_commit", "before_commit")
OURS = EVENTS[:3]
# 리스너가 걸렸는지는 클래스의 번호로 찾는다. 버린 클래스의 번호가 다시 쓰이지 않게 붙들어 둔다.
KEPT: list[Any] = []


def outcome(call: Callable[..., Any], *args: Any) -> Any:
    """답이나 오류를 견줄 수 있는 모양으로 돌려준다."""
    try:
        return "답", call(*args)
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error).__name__, str(error)


# ---------------------------------------------------------------- 날짜 모으기

DAY_TEXTS = [None, "", "  ", "2026-03-02", " 2026-03-02 , 2026-03-05", "2026-03-02,2026-03-02", "2026/03/05,,", "20260307",
             "2026-3-7", "미정", "미정,2026-03-09", "2026-03-02T09:00", 20260302, ["2026-03-02"], "2026-13-40"]
SCHEDULES = [None, {}, [], ["x"], "글자", 5]


def order_with(sd: Any, **columns: Any) -> Any:
    return SimpleNamespace(**{"id": 1, "is_erp_order": True, "measurement_date": None, "scheduled_date": None,
                              "structured_data": sd, **columns})


def both_specs(order: Any) -> Any:
    old = outcome(old_date.collect_order_schedule_date_specs, copy.deepcopy(order))
    assert outcome(new_specs.collect_order_schedule_date_specs, copy.deepcopy(order)) == old, order
    return old


@pytest.mark.parametrize("day", DAY_TEXTS, ids=str)
@pytest.mark.parametrize("erp", [True, False])
def test_each_place_a_date_can_be(day: Any, erp: bool) -> None:
    for sd in (
        None, [], "글자", {},
        {"schedule": {"measurement": {"date": day}}},
        {"schedule": {"construction": {"date": day}}},
        {"schedule": {"as_visit": {"date": day}}},
        {"items": [{"measurement_date": day, "construction_date": day}, "글자", None]},
    ):
        both_specs(order_with(sd, is_erp_order=erp))
        both_specs(order_with(sd, is_erp_order=erp, measurement_date=day, scheduled_date="2026-03-02"))
        both_specs(order_with(sd, is_erp_order=erp, measurement_date="2026-03-02", scheduled_date=day))


@pytest.mark.parametrize("part", SCHEDULES, ids=str)
def test_broken_documents(part: Any) -> None:
    for sd in ({"schedule": part}, {"items": part}, *({"schedule": {name: part}} for name in ("measurement", "as_visit", "construction"))):
        both_specs(order_with(sd, measurement_date="2026-03-02", scheduled_date="2026-03-03"))


def test_random_orders() -> None:
    pick = random.Random(4)
    kinds: set[Any] = set()
    texts = [day for day in DAY_TEXTS if day is None or isinstance(day, str)]
    for _ in range(3000):
        items = [{"measurement_date": pick.choice(DAY_TEXTS), "construction_date": pick.choice(DAY_TEXTS),
                  "cancel": pick.choice([None, None, {"reason": "변심"}])} for _ in range(pick.randrange(4))]
        sd = {"items": items, "schedule": {name: {"date": pick.choice(texts)} for name in ("measurement", "as_visit", "construction")}}
        status, rows = both_specs(order_with(sd, is_erp_order=pick.random() < 0.8, measurement_date=pick.choice(DAY_TEXTS),
                                             scheduled_date=pick.choice(DAY_TEXTS)))
        assert status == "답"
        kinds |= {(row["kind"], row["source"]) for row in rows}
    assert len(kinds) == 7


# ---------------------------------------------------------------- 저장할 때 도는 리스너


@pytest.fixture
def quiet_session() -> Iterator[None]:
    """앱이 모든 세션에 걸어 둔 리스너를 떼었다가, 시험이 끝나면 걸린 차례 그대로 되건다."""
    hung = [(name, listener) for name in EVENTS for listener in list(getattr(Session().dispatch, name))]
    for name, listener in hung:
        event.remove(Session, name, listener)
    yield
    for name, listener in hung:
        event.listen(Session, name, listener)


def counts(session_class: Any) -> list[int]:
    return [len(list(getattr(session_class().dispatch, name))) for name in OURS]


class Side:
    """옛 리스너나 새 리스너 하나만 걸린 자리."""

    def __init__(self, engine: Any, patch: pytest.MonkeyPatch, *, new: bool) -> None:
        self.engine, self.new = engine, new
        self.date, self.payment = (new_date, new_payment) if new else (old_date, old_payment)
        self.session_class = type("NewSession" if new else "OldSession", (Session,), {})
        KEPT.append(self.session_class)
        self.calls: list[Any] = []
        with patch.context() as during:
            if new:
                during.setattr(new_date, "Session", self.session_class)
                during.setattr(new_payment, "Session", self.session_class)
            else:
                during.setattr(sqlalchemy.orm, "Session", self.session_class)
                during.setattr(old_payment, "_LISTENERS_REGISTERED", False)
            for home, name in ((shipment_change, "register_shipment_change_alert_listener"),
                               (measure_same_day, "register_measure_same_day_listener"),
                               (old_date, "register_partner_construction_date_listener")):
                during.setattr(new_date if new else home, name, self.consumer(name))
            self.date.register_date_sync_listener()
            self.payment.register_payment_sync_listener()
            if new:
                self.date.register_date_sync_listener()
                assert self.calls[3:] == self.calls[:3]  # 알림 쪽은 부를 때마다 부르고, 거듭 거는 것은 저마다 막는다
                del self.calls[3:]
            self.payment.register_payment_sync_listener()
        patch.setattr(self.date, "invalidate_all_dashboard_slice_caches", lambda: self.calls.append("전부 비움"))
        patch.setattr(self.date, "invalidate_dashboard_families", lambda *names: self.calls.append(names))
        self.db = self.session_class(bind=engine)
        self.order = Order(id=next(ORDER_IDS), received_date="2026-03-01", customer_name="손님", phone="010-0000-0000",
                           address="서울", product="장", status="RECEIVED")

    def consumer(self, name: str) -> Callable[..., None]:
        return lambda *given: self.calls.append((name, [one is self.date.pending_construction_date_changes for one in given]))

    def write(self, **columns: Any) -> None:
        """주문 칸을 바꾸고 저장 문까지만 보낸다."""
        for name, value in columns.items():
            if getattr(self.order, name) == value:
                continue
            setattr(self.order, name, copy.deepcopy(value))
            if name == "structured_data":
                flag_modified(self.order, name)
        self.db.add(self.order)
        self.db.flush()

    def records(self) -> Any:
        """남은 일정 줄 · 이벤트 · 주문 칸 · 세션에 남은 값 · 부른 것."""
        number = self.order.id
        info = {key: value for key, value in self.db.info.items() if value}
        with Session(self.engine) as fresh:
            days = [(row.kind, row.date, row.source, row.item_index) for row in
                    fresh.query(OrderScheduleDate).filter_by(order_id=number).order_by(OrderScheduleDate.id)]
            events = [(row.event_type, row.payload, row.created_by_user_id) for row in
                      fresh.query(OrderEvent).filter_by(order_id=number).order_by(OrderEvent.id)]
            saved = fresh.get(Order, number)
            columns = saved and (saved.measurement_date, saved.scheduled_date, saved.payment_amount, saved.structured_data,
                                 (new_balance if self.new else old_balance).balance_due(saved.structured_data or {}))
        return days, events, columns, sorted(info), self.calls


@pytest.fixture
def sides(pg_engine: Any, quiet_session: None, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Side, Side]]:
    pair = Side(pg_engine, monkeypatch, new=False), Side(pg_engine, monkeypatch, new=True)
    yield pair
    for side in pair:
        side.db.close()


def run_both(sides: tuple[Side, Side], steps: Callable[[Side], Any]) -> Any:
    """같은 차례로 저장하고, 보낸 SQL 까지 같은지 본다. 옛 코드가 남긴 것을 돌려준다."""
    seen = []
    for side in sides:
        sent: list[str] = []

        def note(_c: Any, _cur: Any, statement: str, *_rest: Any, sent: list[str] = sent) -> None:
            sent.append(statement)

        event.listen(side.engine, "before_cursor_execute", note)
        try:
            answer = outcome(steps, side)
        finally:
            event.remove(side.engine, "before_cursor_execute", note)
        seen.append((answer, side.records(), sent))
    assert seen[1] == seen[0]
    assert seen[0][2]
    return seen[0][1]


def document(construction: str = "2026-03-10", measurement: str = "2026-03-02", *, draft: bool = False, **payment: Any) -> dict[str, Any]:
    return {
        "meta": {"draft": draft}, "workflow": {"stage": "RECEIVED"},
        "items": [{"product_name": "붙박이장", "price": 1_000_000, "construction_date": construction}],
        "schedule": {"measurement": {"date": measurement}, "construction": {"date": construction}, "as_visit": {"date": "2026-04-01"}},
        "payment": payment, "totals": {"deposit_amount": payment.get("deposit")},
    }


def saved(side: Side, sd: dict[str, Any], **columns: Any) -> None:
    side.write(is_erp_order=True, structured_data=sd, **columns)
    side.db.commit()


def test_new_order_then_changes(sides: tuple[Side, Side]) -> None:
    def steps(side: Side) -> None:
        saved(side, document(deposit=100_000), measurement_date="2026-03-02", scheduled_date="2026-03-10")
        saved(side, document("2026-03-12,2026-03-11", deposit=300_000, deposit_confirmed=True))
        saved(side, document("2026-03-12,2026-03-11", "2026-03-05", deposit=300_000, balance_confirmed=True))

    days, events, columns, left, calls = run_both(sides, steps)
    assert {row[0] for row in days} == {"measurement", "as_visit", "construction"}
    assert {row[0] for row in events} == {"CONSTRUCTION_DATE_CHANGED", "PAYMENT_CHANGED"}
    assert columns[4] == 0
    assert not [key for key in left if "construction" in key or "payment" in key or "dashcache" in key]
    assert "전부 비움" in calls and any(isinstance(call, tuple) and "register" not in call[0] for call in calls)
    assert [call[0] for call in calls[:3]] == ["register_shipment_change_alert_listener", "register_measure_same_day_listener",
                                               "register_partner_construction_date_listener"]
    assert calls[2][1] == [True]


def test_one_event_for_two_flushes_and_none_when_put_back(sides: tuple[Side, Side]) -> None:
    def twice(side: Side) -> None:
        saved(side, document(deposit=100_000))
        side.write(structured_data=document("2026-03-11", deposit=200_000))
        side.write(structured_data=document("2026-03-12", deposit=300_000))
        side.db.commit()

    _, first, columns, *_ = run_both(sides, twice)
    assert columns[4] == 700_000
    assert len(first) == len({row[0] + str(row[1].get("field")) for row in first})

    def put_back(side: Side) -> None:
        side.write(structured_data=document("2026-03-15", deposit=900_000))
        side.write(structured_data=document("2026-03-12", deposit=300_000))
        side.db.commit()

    assert run_both(sides, put_back)[1] == first


def test_rollback_forgets_everything(sides: tuple[Side, Side]) -> None:
    def steps(side: Side) -> list[str]:
        saved(side, document(deposit=100_000))
        side.write(structured_data=document("2026-03-20", deposit=500_000))
        before = sorted(key for key, value in side.db.info.items() if value)
        side.db.rollback()
        after = sorted(key for key, value in side.db.info.items() if value)
        saved(side, document("2026-03-21", deposit=600_000))
        return [*before, "되돌림", *after]

    events = run_both(sides, steps)[1]
    assert [row[1]["from"] for row in events if row[0] == "CONSTRUCTION_DATE_CHANGED"] == ["2026-03-10"]


def test_drafts_and_plain_orders(sides: tuple[Side, Side]) -> None:
    def steps(side: Side) -> None:
        saved(side, document(draft=True, deposit=1))
        saved(side, document("2026-03-11", draft=True, deposit=2))
        saved(side, document("2026-03-12", deposit=3))
        side.write(is_erp_order=False, scheduled_date="2026-03-30", measurement_date="2026-03-29,2026-03-29")
        side.db.commit()

    assert len([row for row in run_both(sides, steps)[0] if row[0] == "measurement"]) == 2


@pytest.mark.parametrize("moved", ["status", "deleted_at"])
def test_date_and_stage_moved_together(sides: tuple[Side, Side], moved: str) -> None:
    def steps(side: Side) -> None:
        saved(side, document())
        side.calls.clear()
        saved(side, document("2026-03-13"), **{moved: "DELETED" if moved == "status" else "2026-03-01"})

    assert run_both(sides, steps)[4]


def test_cache_trouble_does_not_break_the_save(
    sides: tuple[Side, Side], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken() -> None:
        raise RuntimeError("캐시가 멈춤")

    for side in sides:
        monkeypatch.setattr(side.date, "invalidate_all_dashboard_slice_caches", broken)
    run_both(sides, lambda side: saved(side, document()))
    notes = [(row.levelname, row.getMessage(), bool(row.exc_info)) for row in caplog.records if "DashCache" in row.getMessage()]
    assert len(notes) == 2 and notes[0] == notes[1]


def test_listeners_hang_only_once(sides: tuple[Side, Side]) -> None:
    old, new = sides
    # 날짜 하나 · 입금 하나. 새 자리는 등록을 두 번씩 불렀다.
    assert counts(new.session_class) == counts(old.session_class) == [2, 2, 2]
    assert counts(Session) == [0, 0, 0]


# ---------------------------------------------------------------- 저장한 사람 · 저장 전 문서 · 잔금


@pytest.mark.parametrize("user", [None, 7, "8", "글자", ""], ids=str)
def test_who_saved(user: Any) -> None:
    app = Flask(__name__)
    app.secret_key = "x"
    pairs = (
        (old_date._resolve_event_actor_and_source, new_date.event_actor_and_source),
        (old_payment._resolve_event_actor_and_source, new_payment._resolve_event_actor_and_source),
    )
    for old, new in pairs:
        assert new() == old() == (None, "system")
        with app.test_request_context("/orders/1"):
            flask_session["user_id"] = user
            answer = old()
            assert new() == answer
            assert answer == (int(user) if str(user or "").isdigit() else None, "/orders/1")


def test_saved_documents_read_in_one_query(sides: tuple[Side, Side]) -> None:
    old, new = sides
    for side in sides:
        saved(side, document(deposit=1))
    numbers = [old.order.id, new.order.id, 749_999]

    class Counted:
        times = 0

        def connection(self) -> Any:
            self.times += 1
            return new.db.connection()

    for asked, times in (([], 0), (numbers, 1), ([749_999], 1)):
        one, two = Counted(), Counted()
        answer = old_payment._load_committed_structured_data(one, asked)
        assert new_payment_queries.load_committed_structured_data(two, asked) == answer
        assert one.times == two.times == times
        assert len(answer) == (2 if len(asked) == 3 else 0)


def test_balance_is_counted_the_same() -> None:
    left = set()
    for deposit, paid, price in itertools.product([None, 0, "100,000", 1_000_000, 2_000_000], [None, True, False], [0, 1_000_000]):
        sd = document(deposit=deposit, balance_confirmed=paid)
        sd["items"][0]["price"] = price
        for name in ("balance_remaining", "balance_due"):
            answer = outcome(getattr(old_balance, name), copy.deepcopy(sd))
            assert outcome(getattr(new_balance, name), copy.deepcopy(sd)) == answer
            left.add(str(answer))
    assert len(left) > 2


def test_remake_days_are_read(sides: tuple[Side, Side]) -> None:
    sd = {**document(), "remake": {"current_cycle_id": "b", "cycles": [
        {"cycle_id": "a", "status": "CLOSED", "visit": {"date": "2026-05-01"}},
        {"cycle_id": "b", "status": "RECEIVED", "visit": {"date": "2026-05-02"}}]}}
    both_specs(order_with(sd))
    both_specs(order_with(sd, is_erp_order=False))
    days = run_both(sides, lambda side: saved(side, sd))[0]
    assert [row[:3] for row in days if row[0].startswith("remake")] == [
        ("remake_done", "2026-05-01", "structured_remake"), ("remake_visit", "2026-05-02", "structured_remake")]
