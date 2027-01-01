"""임시 저장 주소를 나눈 새 코드가 옛 코드와 같은 답 · 같은 줄 · 같은 SQL 차례 · 같은 세션을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import datetime
import inspect
import re
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from flask import Flask, make_response, session
from sqlalchemy.exc import DBAPIError

from db import db_session, engine
from foms.api import erp_orders_structured as old
from foms.areas.order_save.queries import draft_session as new_queries
from foms.areas.order_save.routes import draft as new_routes
from foms.areas.order_save.service import draft_session as new
from models import Base, Order, User
from tests.areas.order_quest.conftest import _empty_tables, _Watch, plain
from tests.support.confirm_seed import seed_user
from tests.support.new_names import name_in

FIRST_ORDER = 900_001
NOW = datetime.datetime(2030, 5, 10, 9, 30)
_MS = re.compile(r"('updated_at_ms': )\d{12,}")
FILLED = {"parties": {"customer": {"name": "손님", "phone": "010-0000-0001"}}, "site": {"address_full": "서울 어딘가"},
          "items": [{"product_name": "붙박이장", "price": "1000"}]}


class Desk:
    """한쪽 코드로 주소를 누르는 자리. 브라우저 세션은 누를 때마다 이어 들고 간다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch) -> None:
        self.app, self.is_new, self.patch = app, is_new, patch
        self.cookie: dict[str, Any] = {}
        self.log: list[str] = []
        self.user_id = seed_user("draft_a", team="CS", role="STAFF").id
        self.next_order = FIRST_ORDER
        for module in (old, new):
            patch.setattr(module, "now_kst", lambda: NOW)

    def mine(self, old_name: str, value: Any, new_module: Any = new) -> None:
        """이번에 도는 쪽의 이름 하나를 바꿔 끼운다."""
        module = new_module if self.is_new else old
        self.patch.setattr(module, name_in(module, old_name), value)

    def press(self, name: str, body: Any = None, headers: dict[str, str] | None = None) -> tuple[Any, int]:
        db_session.remove()
        view = inspect.unwrap(getattr(new_routes if self.is_new else old, name))
        with self.app.test_request_context("/draft", method="POST", json=body, headers=headers or {}), _Watch(self.log):
            session.update(copy.deepcopy(self.cookie))
            session.setdefault("user_id", self.user_id)
            response = make_response(view())
            self.cookie = copy.deepcopy(dict(session))
        self.log.append(f"끝나고 남은 것 {len(db_session.new)}")
        db_session.commit()
        return response.get_json(), response.status_code

    def create(self, body: Any = None, **kwargs: Any) -> tuple[Any, int]:
        return self.press("api_erp_create_draft", body if body is not None else {}, **kwargs)

    def save(self, body: Any, **kwargs: Any) -> tuple[Any, int]:
        return self.press("api_erp_draft_autosave", body, **kwargs)

    def offer(self) -> tuple[Any, int]:
        return self.press("api_erp_get_draft")

    def discard(self, body: Any) -> tuple[Any, int]:
        return self.press("api_erp_discard_draft", body)

    def seed(self, **columns: Any) -> int:
        """이미 있는 초안 한 줄을 심는다."""
        number, self.next_order = self.next_order, self.next_order + 1
        values = {"received_date": "2030-05-01", "customer_name": "손님", "phone": "010-0000-0000", "address": "-",
                  "product": "장", "status": "DRAFT", "is_erp_order": True,
                  "structured_data": {"meta": {"draft": True, "draft_token": "seed"}, **FILLED}, **columns}
        db_session.add(Order(id=number, **values))
        db_session.commit()
        return number

    def rows(self) -> dict[str, list[str]]:
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables if table is not User.__table__}
        return {name: rows for name, rows in found.items() if rows}


Both = Callable[[Callable[[Desk], Any]], tuple[Any, dict[str, list[str]]]]


@pytest.fixture
def both(app: Flask) -> Iterator[Both]:
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]]]:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch)
                answers = story(desk)
                cookie = desk.cookie
            seen.append((_MS.sub(r"\1<때>", plain(answers)), desk.rows(), plain(cookie), desk.log))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert was == now
        return answers, seen[1][1]

    yield run


def _raise(error: BaseException) -> Callable[..., Any]:
    def boom(*_args: Any, **_kwargs: Any) -> Any:
        raise error
    return boom


def _lock_error(code: str) -> DBAPIError:
    return DBAPIError("SELECT 1", {}, SimpleNamespace(sqlstate=code, pgcode=code))


def test_create_then_reuse(both: Both) -> None:
    def story(desk: Desk) -> Any:
        first = desk.create({"draft_token": " t-1 "})
        again = desk.create({"draft_token": "t-1"})
        by_id = desk.create({"order_id": str(first[0]["order_id"])})
        desk.cookie.pop("erp_draft_order_id")
        by_token = desk.create(headers={"X-ERP-Draft-Token": "t-1"})
        plain_one = desk.create(headers={"X-ERP-Draft-Token": "x" * 200})
        return [first, again, by_id, by_token, plain_one]

    answers, rows = both(story)
    assert [body["reused"] for body, _ in answers][:4] == [False, True, True, True]
    assert rows["orders"] and any("'ADD_ORDER'" in line for line in rows["order_events"])


@pytest.mark.parametrize("name", ["api_erp_create_draft", "api_erp_draft_autosave"])
@pytest.mark.parametrize("error", [RuntimeError("터짐"), _lock_error("57014")])
@pytest.mark.parametrize("rollback_fails", [False, True])
def test_save_failure(both: Both, caplog: pytest.LogCaptureFixture, name: str, error: Exception,
                      rollback_fails: bool) -> None:
    def story(desk: Desk) -> Any:
        caplog.clear()
        desk.mine("_lock_draft_token_if_supported", _raise(error))
        if rollback_fails:
            desk.patch.setattr(db_session.session_factory.class_, "rollback", _raise(ValueError("못 되돌림")))
        answer = desk.press(name, {"draft_token": "t"})
        desk.patch.undo()
        return answer, [(r.name, r.levelname, r.getMessage()) for r in caplog.records]

    (answer, logged), _ = both(story)
    assert answer[1] == (503 if isinstance(error, DBAPIError) else 500)
    assert any("rollback failed" in line for _, _, line in logged) == rollback_fails


def test_autosave_refusals_and_empty(both: Both) -> None:
    def story(desk: Desk) -> Any:
        return [desk.save({"structured_data": [1]}), desk.save({}), desk.save({"structured_data": {}, "notes": " "}),
                desk.save([1]), desk.save({"notes": 5})]

    answers, rows = both(story)
    assert [status for _, status in answers] == [400, 200, 200, 500, 500]
    assert "orders" not in rows


def test_autosave_writes_the_draft(both: Both) -> None:
    def story(desk: Desk) -> Any:
        sent = {**FILLED, "meta": {"created_via": "화면"}, "shipment": {"packing": {"a": 1}},
                "items": [{"product_name": "장", "factory": "2", "factory_done": {"a": 1}}]}
        made = desk.save({"structured_data": sent, "draft_token": "t-1", "received_date": " 2030-05-02 ",
                          "received_time": " ", "notes": "메모", "is_self_measurement": 1, "is_regional": 0})
        more = desk.save({"structured_data": {**FILLED, "meta": "글"}})
        blank = desk.save({"structured_data": {}, "notes": ""})
        only_columns = desk.save({"notes": "메모만"})
        desk.cookie["erp_draft_order_id"] = desk.seed(status="RECEIVED")
        back_to_draft = desk.save({"structured_data": FILLED, "draft_token": "seed"})
        return [made, more, blank, only_columns, back_to_draft]

    answers, rows = both(story)
    assert "mutation_version" in answers[0][0] and len(rows["orders"]) == 2
    assert not any("'RECEIVED'" in row for row in rows["orders"])
    assert "'ADD_ORDER_AUTOSAVE'" in rows["order_events"][0]


def test_autosave_keeps_written_draft_and_stops_after_promotion(both: Both) -> None:
    def story(desk: Desk) -> Any:
        written = desk.seed()
        desk.cookie["erp_draft_order_id"] = written
        kept = desk.save({"structured_data": {}})
        undated = desk.seed(structured_updated_at=None)
        desk.cookie["erp_draft_order_id"] = undated
        kept_undated = desk.save({"structured_data": {}})
        done = desk.seed(status="RECEIVED", structured_data={"meta": {"draft": False}})
        desk.cookie["erp_draft_order_id"] = done
        return [kept, kept_undated, desk.save({"structured_data": FILLED})]

    answers, _ = both(story)
    assert [body.get("skipped") for body, _ in answers] == ["no_downgrade", "no_downgrade", "already_promoted"]
    assert answers[1][0]["updated_at"] is None


def test_offer(both: Both) -> None:
    def story(desk: Desk) -> Any:
        nothing = desk.offer()
        desk.cookie["erp_draft_order_id"] = desk.seed(structured_updated_at=NOW)
        dated = desk.offer()
        desk.cookie["erp_draft_order_id"] = desk.seed(structured_updated_at=None, structured_data=None, notes="메모")
        undated = desk.offer()
        desk.cookie = {"erp_draft_order_id": desk.seed(structured_data={})}
        return [nothing, dated, undated, desk.offer()]

    answers, _ = both(story)
    assert [body["draft"] is None for body, _ in answers] == [True, False, False, True]
    assert answers[1][0]["draft"]["draft_token"] == "seed" and answers[1][0]["draft"]["updated_at_ms"]
    assert answers[2][0]["draft"]["updated_at_ms"] is None


def test_offer_with_broken_time_and_failure(both: Both) -> None:
    def story(desk: Desk) -> Any:
        broken = SimpleNamespace(timestamp=_raise(ValueError("x")), strftime=NOW.strftime, tzinfo=None,
                                 year=2030, month=5, day=10, hour=9, minute=30, second=0)
        order = SimpleNamespace(id=FIRST_ORDER, structured_updated_at=broken, structured_data={})
        desk.mine("format_updated_at", lambda _value: "그때")
        desk.mine("_find_draft_to_offer", lambda _db: order)
        shown = desk.offer()
        desk.mine("_find_draft_to_offer", _raise(RuntimeError("터짐")))
        return [shown, desk.offer()]

    answers, _ = both(story)
    assert answers[0][0]["draft"]["updated_at_ms"] is None
    assert answers[1] == ({"success": False, "message": "임시 저장한 주문을 확인하지 못했습니다. 잠시 뒤 다시 해 주세요."}, 500)


def test_discard_by_number_by_token_and_nothing(both: Both) -> None:
    def story(desk: Desk) -> Any:
        made = desk.create({"draft_token": "one"})
        gone = desk.discard({"order_id": made[0]["order_id"]})
        by_token = desk.create({"draft_token": "two"})
        desk.cookie.pop("erp_draft_order_id")
        found = desk.discard({"draft_token": "two"})
        placed = desk.seed(status="RECEIVED")
        return [made, gone, by_token, found, desk.discard({"order_id": placed}), desk.discard({"order_id": 1}),
                desk.discard({}), desk.offer()]

    answers, rows = both(story)
    assert [status for _, status in answers] == [200] * 8
    assert [row.count("'DELETED'") + row.count('"DELETED"') for row in rows["orders"]] == [1, 1, 0]
    assert sum("ORDER_DRAFT_DISCARDED" in row for row in rows["order_events"]) == 2


def test_discard_failure(both: Both) -> None:
    def story(desk: Desk) -> Any:
        desk.mine("_lock_my_draft", _raise(RuntimeError("터짐")), new_routes)
        return desk.discard({"order_id": desk.seed()})

    answer, _ = both(story)
    assert answer == ({"success": False, "message": "임시 저장한 주문을 버리지 못했습니다. 잠시 뒤 다시 해 주세요."}, 500)


@pytest.mark.parametrize("first_is_new", [False, True])
def test_one_side_picks_up_the_other_sides_draft(app: Flask, first_is_new: bool) -> None:
    """한쪽이 적은 세션과 주문을 다른 쪽이 이어 읽는다."""
    with pytest.MonkeyPatch.context() as patch:
        desk = Desk(app, first_is_new, patch)
        made, _ = desk.save({"structured_data": FILLED, "draft_token": "cross"})
        desk.is_new = not first_is_new
        offered, _ = desk.offer()
        saved, _ = desk.save({"structured_data": FILLED, "draft_token": "cross"})
        opened, _ = desk.create({"draft_token": "cross"})
    assert offered["draft"]["order_id"] == saved["order_id"] == opened["order_id"] == made["order_id"]
    assert opened["reused"] is True and desk.cookie["erp_draft_order_id"] == made["order_id"]


def _outcome(call: Callable[[], Any]) -> tuple[str, str]:
    try:
        return "답", repr(call())
    except Exception as error:  # noqa: BLE001 — 옛것과 새것이 같은 예외를 내는지 본다
        return type(error).__name__, str(error)


CONTENTS: list[Any] = [
    None, "글", [], {}, {"parties": None, "site": None, "items": None},
    {"payment": {"deposit": 1}}, {"estimate_preview": {"manual_rows": [{"spec": "a"}]}},
    {"parties": {"customer": {"name": "손님"}}}, {"parties": {"customer": {"name": " "}}},
    {"parties": {"customer": {"name": old.ERP_DRAFT_PLACEHOLDER_CUSTOMER}}},
    {"parties": {"customer": {"phone": "010-1"}}}, {"parties": {"customer": {"phone": old.ERP_DRAFT_PLACEHOLDER_PHONE}}},
    {"site": {"address_full": "서울"}}, {"site": {"address_main": "서울"}}, {"site": {"address_full": " - "}},
    {"items": ["글", {"color": "상담"}]}, {"items": [{"product_name": "장"}]}, {"items": [{"spec": "1"}]},
    {"items": [{"price": 0}]}, {"items": [{"price": 5}]},
    {"parties": [1]}, {"parties": {"customer": {"name": 3}}}, {"parties": {"customer": {"name": "손님", "phone": 3}}},
    {"site": [1]}, {"items": 3},
]


@pytest.mark.parametrize("notes", ["", None, " ", "메모", 5])
def test_meaningful_content(notes: Any) -> None:
    for doc in CONTENTS:
        assert _outcome(lambda: old._structured_has_meaningful_content(doc, notes)) == _outcome(
            lambda: new._structured_has_meaningful_content(doc, notes)), doc


@pytest.mark.parametrize("error", [None, RuntimeError("x"), _lock_error("57014")])
@pytest.mark.parametrize("dialect", ["postgresql", "sqlite"])
def test_token_lock(caplog: pytest.LogCaptureFixture, error: Exception | None, dialect: str) -> None:
    seen = []
    for lock in (old._lock_draft_token_if_supported, new_queries.lock_draft_token_if_supported):
        sent: list[str] = []
        bind = SimpleNamespace(dialect=SimpleNamespace(name=dialect))
        fail = _raise(error) if error else (lambda statement, values: sent.append(f"{statement} {values}"))
        fake = SimpleNamespace(get_bind=lambda: bind, execute=fail)
        caplog.clear()
        seen.append((_outcome(lambda: (lock(fake, ""), lock(fake, "t"))), sent, [r.getMessage() for r in caplog.records]))
    assert seen[0] == seen[1]
