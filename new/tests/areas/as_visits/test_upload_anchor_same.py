"""AS 사진을 접수 줄로 옮기는 새 함수와 사진을 올릴 때 잡는 잠금이 옛 것과 같은지 본다."""

from __future__ import annotations

import copy
from functools import partial
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.exc import OperationalError

from db import db_session
from foms.areas.as_visits.service import upload_anchor
from foms.services.orders import as_upload_anchor as old_anchor
from models import Order, OrderAttachment
from tests.areas.as_visits.register_pair import Side, Step, add_order, add_people, add_photo, compare, new_run


@pytest.fixture
def people(app):
    """사진을 올리는 사람들."""
    return add_people()


@pytest.fixture
def both(app, people, monkeypatch, caplog):
    """두 코드를 견주는 함수."""
    return partial(compare, app, monkeypatch, caplog, people["office"])


def line(name: str, kind: str = "reception", **more: Any) -> dict[str, Any]:
    """AS 기록 한 줄."""
    return {"id": name, "type": kind, "text": name, "ts": "2026-04-01T00:00:00", "by": "홍길동", **more}


def parked(name: str, **more: Any) -> dict[str, Any]:
    """사진만 먼저 올린 자리."""
    return line(name, "memo", as_upload_park=True, **more)


def move(name: str, log: Any, *given: Any, **named: Any) -> Step:
    """사진을 옮기고 저장한다. 고친 주문 문서도 답에 넣는다."""
    def step(side: Side) -> tuple[int, Any]:
        module = upload_anchor if side.run is new_run else old_anchor
        with side.app.app_context():
            order = db_session.get(Order, 1)
            sd = {"shipment": {"as_log": copy.deepcopy(log)}}
            middle = (sd,) if name.startswith("promote") else ()
            moved = getattr(module, name)(db_session, order, *middle, *given, **named)
            db_session.commit()
            return 200, [moved, sd]

    return step


def photos(left: Any) -> list[tuple[str | None, int | None]]:
    """사진마다 붙은 줄과 차례."""
    return [(row["as_log_id"], row["sort_order"]) for row in left.rows["order_attachments"]]


promote = partial(move, "promote_parked_as_attachments", deleted_by="이영희")


@pytest.mark.parametrize(("log", "target", "moved"), [
    ([parked("p"), line("r")], "r", 3), ([parked("p"), line("r")], " r ", 3), ([parked("p"), line("r")], "", 0),
    ([parked("p"), line("r")], None, 0), ([parked("p"), line("r")], "없는 줄", 0), ([line("r")], "r", 0), ("글", "r", 0),
    ([parked("p", round=1), line("r", round=2)], "r", 0), ([parked("p"), line("r", round=1)], "r", 3),
    ([parked("p", round=2), parked("q", round=1), line("r", round=2)], "r", 3),
    ([parked("p"), parked("q"), line("r")], "r", 4), ([parked("p", deleted=True), line("r")], "r", 0),
    ([parked("p"), line("r", deleted=True)], "r", 0), ([parked(""), parked("p"), "글", line("r")], "r", 3),
    ([line("p", "memo", as_upload_park="예"), line("r")], "r", 0), ([parked("p"), line("r", round=0)], "r", 3),
    # 같은 번호가 둘이면 앞의 것이 속한 회차를 본다.
    ([parked("p", round=2), line("r", round=2), line("r", round=1)], "r", 3),
])
def test_promote(both, people, log, target, moved):
    add_order()
    add_order()
    for order in (3, 1, 2):
        add_photo(people["office"], "p", order)
    add_photo(people["installer"], "q", 1)
    add_photo(people["office"], "r", 5)
    add_photo(people["office"], None)
    for column, value in (("category", "measurement"), ("order_id", 2)):
        other = db_session.get(OrderAttachment, add_photo(people["office"], "p", 4))
        setattr(other, column, value)
    db_session.commit()
    left = both(promote(log, target))
    assert left.answers[-1][1][0] == moved
    if moved:
        assert photos(left)[0] == ("r", 5 + moved) and photos(left)[1] == ("r", 6)


bind = partial(move, "bind_reception_attachments", None)


@pytest.mark.parametrize(("ids", "moved"), [
    ([3, 1, 2], 2), ([2, 1, 1], 2), ([], 0), (None, 0), ("1", 0), ({"1": 1}, 0), ([True, "2", 2.0, None], 0), ([5, 6, 7, 99], 0),
    ([*range(1000, 1099), 1], 1), ([*range(1000, 1100), 1], 0),
])
def test_bind(both, people, ids, moved):
    add_order()
    add_order()
    office = people["office"]
    add_photo(office, "old", 1)
    add_photo(office, None)
    add_photo(office, "r", 4)
    add_photo(office, "old", 3)
    add_photo(people["installer"], "old", 2)
    db_session.get(OrderAttachment, add_photo(office, "old", 4)).category = "measurement"
    db_session.commit()
    db_session.get(OrderAttachment, add_photo(office, "old", 5)).order_id = 2
    db_session.commit()
    left = both(bind("r", ids, user_id=office))
    assert left.answers[-1][1][0] == moved
    if ids == [2, 1, 1]:
        assert photos(left)[:2] == [("r", 6), ("r", 5)]


@pytest.mark.parametrize(("target", "user"), [("", 1), (None, 1), (" r ", 1), ("r", None), ("r", 99)])
def test_bind_needs_target_and_person(both, people, target, user):
    add_order()
    add_photo(people["office"], "old", 1)
    both(bind(target, [1], user_id=user))


@pytest.mark.parametrize(("source", "target", "moved"), [
    ("a", "b", 2), (" a ", " b ", 2), ("a", "a", 0), ("a", " a", 0), ("", "b", 0), (None, "b", 0), ("a", "", 0), ("a", None, 0)])
def test_carry_over(both, people, source, target, moved):
    add_order()
    add_order()
    for name, order in (("a", 2), ("a", 1), ("b", 7)):
        add_photo(people["office"], name, order)
    for column, value in (("category", "measurement"), ("order_id", 2)):
        setattr(db_session.get(OrderAttachment, add_photo(people["office"], "a", 9)), column, value)
        db_session.commit()
    left = both(move("carry_over_reception_attachments", None, source, target))
    assert left.answers[-1][1][0] == moved
    if moved:
        assert photos(left)[:3] == [("b", 9), ("b", 8), ("b", 7)]


class Bank:
    """잠금 문장을 받아 적는 가짜 세션."""

    def __init__(self, kind: str | None, fails: Exception | None = None) -> None:
        self.kind, self.fails, self.asked = kind, fails, []

    def get_bind(self) -> Any:
        """어떤 DB 인지."""
        return SimpleNamespace(dialect=SimpleNamespace(name=self.kind)) if self.kind else None

    def execute(self, sentence: Any, values: dict[str, Any]) -> None:
        """받은 문장을 적고, 정해 둔 오류를 낸다."""
        self.asked.append((str(sentence), values))
        if self.fails:
            raise self.fails


@pytest.mark.parametrize("order_id", [7, "7", "일곱"])
@pytest.mark.parametrize("fails", [None, OperationalError("SELECT", {}, Exception("57014")), ValueError("이상함")])
@pytest.mark.parametrize("kind", ["postgresql", "sqlite", None])
def test_lock(caplog, kind, fails, order_id):
    seen = []
    for module in (old_anchor, upload_anchor):
        caplog.clear()
        bank = Bank(kind, fails)
        try:
            raised = module.lock_as_upload_anchor(bank, order_id)
        except OperationalError as err:
            raised = str(err)
        logs = [(one.name, one.levelname, one.getMessage(), bool(one.exc_info)) for one in caplog.records]
        seen.append((bank.asked, raised, logs))
    assert seen[0] == seen[1]
    asked, raised, logs = seen[1]
    works = kind == "postgresql" and order_id != "일곱"
    assert asked == ([("SELECT pg_advisory_xact_lock(hashtext(:k))", {"k": "as-upload-anchor:7"})] if works else [])
    assert bool(raised) == (works and isinstance(fails, OperationalError))


def case(*ids: str, status: str = "RECEIVED") -> dict[str, Any]:
    """AS 건 여럿. 마지막 것이 지금 건이다."""
    return {"current_cycle_id": ids[-1], "cycles": [
        {"cycle_id": name, "transitions": [{"command": "AS_REGISTER", "to_status": status}]} for name in ids]}


PHOTOS = [{"as_log_id": log, "as_kind": kind} for log in ("r", "p", "q", "", None) for kind in ("photo", "drawing", None)]


@pytest.mark.parametrize("sd", [
    {}, {"shipment": None}, {"shipment": {"as_log": "글"}},
    {"as_lifecycle": case("c1"), "shipment": {"as_log": [line("r", cycle_id="c1"), parked("p", cycle_id="c1")]}},
    {"as_lifecycle": case("c1", status="COMPLETED"), "shipment": {"as_log": [line("r", cycle_id="c1")]}},
    {"as_lifecycle": case("c1"), "shipment": {"as_log": [parked("p"), parked("q", cycle_id="c0"), line("r", "memo")]}},
    {"as_lifecycle": case("c0", "c1"), "shipment": {"as_log": [parked("p"), parked("q", cycle_id="c1"), line("r")]}},
    {"as_lifecycle": case("c1"), "shipment": {"as_log": [line("", cycle_id="c1"), parked("p", cycle_id="c1")]}},
    {"shipment": {"as_log": [line("r"), parked("p")]}}, {"shipment": {"as_log": [parked("p"), line("", "reception")]}},
    {"shipment": {"as_log": [line("r", round=1), parked("p", round=2), line("q", "memo", round=2)]}},
    {"shipment": {"as_log": [line("r", round=1), line("q", round=2, deleted=True), parked("p", round=1)]}},
    # 해결하지 못한 방문이 있으면 다음 회차라, 앞 회차의 접수 줄은 보지 않는다.
    {"shipment": {"as_log": [line("r", round=1), line("v", "verdict", round=1, verdict="unresolved")]}},
    {"shipment": {"as_log": [line("v", "verdict", verdict="unresolved"), parked("p", round=2), line("r", round=1)]}},
])
def test_where_photos_belong(sd):
    seen = []
    for module in (old_anchor, upload_anchor):
        items = copy.deepcopy(PHOTOS)
        module.mark_reception_photos(sd, items)
        seen.append((items, module.peek_as_upload_anchor(sd)))
    assert seen[0] == seen[1]


def test_which_photo_was_sent_at_reception():
    items = copy.deepcopy(PHOTOS)
    upload_anchor.mark_reception_photos(
        {"as_lifecycle": case("c1"), "shipment": {"as_log": [line("r", cycle_id="c1"), parked("p", cycle_id="c1")]}}, items)
    assert [one["as_log_id"] for one in items if one["is_as_reception"]] == ["r", "r"]


@pytest.mark.parametrize("user", [None, SimpleNamespace(id=3, name="홍길동"), SimpleNamespace(id=3, name=None)])
def test_new_parked_line(monkeypatch, user):
    seen = []
    for module in (old_anchor, upload_anchor):
        sd: dict[str, Any] = {"shipment": {"as_log": [line("r")]}}
        name = module.append_as_upload_park(sd, user)
        added = sd["shipment"]["as_log"][-1]
        assert name == added.pop("id") and added.pop("ts")
        seen.append(sd)
    assert seen[0] == seen[1]
    assert seen[1]["shipment"]["as_log"][-1]["as_upload_park"] is True
