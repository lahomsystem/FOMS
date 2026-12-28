"""바꾼 까닭을 가리고 적고 세는 새 함수가 옛 함수와 같은 답 · 같은 줄 · 같은 SQL 차례를 내는지 견준다."""

from __future__ import annotations

import datetime
import itertools
import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask
from sqlalchemy import event

from db import db_session, engine
from foms.areas.order_changes.service import reasons as new
from foms.services.orders import change_reason as old
from foms.services.orders import structured_diff as diff
from models import OrderChangeReason, OrderFieldChange, SecurityLog

ORDER, OTHER = 1_020_001, 1_020_002
ADMIN, STAFF = 920_001, 920_002
NOW = datetime.datetime(2026, 3, 4, 5, 6, 7)
HOUR = datetime.timedelta(hours=1)
#: 행을 넣을 때 DB 쪽에서 그때그때 찍는 시각
_STAMP = re.compile(r"datetime\.datetime\([^)]*\)|\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(\.\d+)?")


def _paths() -> list[str]:
    """규칙마다 걸리는 경로 하나씩과, 아무 데도 안 걸리는 경로."""
    groups = (diff.CONSTRUCTION_SCHEDULE_TEMPLATES, diff.AMOUNT_PATH_TEMPLATES, diff.STAGE_TEMPLATES)
    found = [path for group in groups for path in sorted(group)]
    found += [diff.SENSITIVE_ITEM_TEMPLATE, "items.0.color", "notes", "", "  "]
    return [path.replace("*", "3") for path in found]


def test_reason_required_is_same() -> None:
    values = [None, "", "  ", "0", "100", "1,000,000", 1_000_000, 1_049_999, "1050000", "모름", True]
    changes: list[Any] = [None, {}, {"path": None}]
    for path, before, after, op in itertools.product(_paths(), values, values, ("set", "add", "remove", None)):
        changes.append({"path": path, "before": before, "after": after, "op": op})
    stages = [None, "", "  ", "measure", "MEASURE", "모르는 단계", *sorted(diff.CONFIRMED_STAGES),
              *[code.lower() for code in sorted(diff.CONFIRMED_STAGES)[:1]]]
    answers = set()
    for change, stage in itertools.product(changes, stages):
        expected = old.is_reason_required([change], stage=stage)
        assert new.is_reason_required([change], stage=stage) is expected, (change, stage)
        answers.add(expected)
    assert answers == {True, False}


@pytest.mark.parametrize("changes", [None, [], [None, {}]])
def test_reason_required_without_changes(changes: Any) -> None:
    assert new.is_reason_required(changes) is old.is_reason_required(changes) is False


def test_reason_required_stops_at_the_first_hit() -> None:
    hit = {"path": sorted(diff.STAGE_TEMPLATES)[0], "before": "A", "after": "B", "op": "set"}
    quiet = {"path": "notes", "before": "a", "after": "b", "op": "set"}
    for module in (old, new):
        rest = iter([quiet, hit, quiet])
        assert module.is_reason_required(rest) is True
        assert list(rest) == [quiet], module.__name__


def _wipe() -> None:
    db_session.remove()
    for table in (OrderFieldChange, OrderChangeReason):
        db_session.query(table).filter(table.order_id.in_([ORDER, OTHER])).delete()
    db_session.query(SecurityLog).filter(SecurityLog.user_id.is_(None), SecurityLog.message == "g2b").delete()
    db_session.commit()
    db_session.remove()


def _change(set_id: str, **more: Any) -> OrderFieldChange:
    values = {"order_id": ORDER, "actor_user_id": STAFF, "created_at": NOW - HOUR, **more}
    return OrderFieldChange(change_set_id=set_id, path="notes", path_template="notes",
                            before_value="1", after_value="2", op="set", **values)


def _seed() -> None:
    _wipe()
    why = {"order_id": ORDER, "actor_user_id": ADMIN, "created_at": NOW - HOUR}
    rows: list[Any] = [
        _change("g2b-fresh"), _change("g2b-fresh"),
        _change("g2b-late", created_at=NOW - 25 * HOUR), _change("g2b-late"),
        _change("g2b-edge", created_at=NOW - 24 * HOUR),
        _change("g2b-other", order_id=OTHER), _change("g2b-mixed"), _change("g2b-mixed", order_id=OTHER),
        _change("g2b-two"), _change("g2b-two", actor_user_id=ADMIN),
        _change("g2b-done"), _change("", actor_user_id=None),
        OrderChangeReason(change_set_id="g2b-done", reason_code="other", reason_note="까닭", **why),
        OrderChangeReason(change_set_id="g2b-a", reason_code="customer_request", reason_note=None, **why),
        OrderChangeReason(change_set_id="g2b-old", reason_code="customer_request", reason_note=None,
                          **{**why, "created_at": NOW - datetime.timedelta(days=9)}),
        OrderChangeReason(change_set_id="g2b-odd", reason_code="옛 코드", reason_note=None, **why),
    ]
    for asked, when in ((True, HOUR), (True, 2 * HOUR), (True, HOUR * 24 * 9), (False, HOUR)):
        rows.append(SecurityLog(message="g2b", action="ORDER_STRUCTURED_SAVED", timestamp=NOW - when,
                                detail={"reason_required": asked}))
    rows.append(SecurityLog(message="g2b", action="USER_UPDATE", timestamp=NOW - HOUR, detail={"reason_required": True}))
    db_session.add_all(rows)
    db_session.commit()
    db_session.remove()


Both = Callable[[Callable[[Any], Any]], Any]


@pytest.fixture
def both(app: Flask, monkeypatch: pytest.MonkeyPatch) -> Iterator[Both]:
    """같은 자료에서 옛 모듈과 새 모듈로 같은 일을 하고, 답 · 남은 줄 · SQL 차례를 견준다."""
    for module in (old, new):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
    log: list[str] = []

    def sent(_conn: Any, _cursor: Any, sql: str, values: Any, _context: Any, _many: bool) -> None:
        log.append(f"{sql} {_STAMP.sub('<때>', repr(values))}")

    def run(work: Callable[[Any], Any]) -> Any:
        seen = []
        for module in (old, new):
            _seed()
            log.clear()
            event.listen(engine, "after_cursor_execute", sent)
            try:
                answer: Any = ("답", work(module))
                db_session.flush()
            except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
                answer = (type(error).__name__, str(error), getattr(error, "status", None))
            finally:
                event.remove(engine, "after_cursor_execute", sent)
            db_session.commit()
            saved = [
                (row.change_set_id, row.order_id, row.reason_code, row.reason_note, row.actor_user_id)
                for row in db_session.query(OrderChangeReason)
                .filter(OrderChangeReason.order_id.in_([ORDER, OTHER]))
                .order_by(OrderChangeReason.change_set_id)
            ]
            db_session.remove()
            seen.append((answer, saved, list(log)))
        assert seen[1] == seen[0]
        return seen[0]

    yield run
    _wipe()


def _attach(set_id: str, **more: Any) -> Callable[[Any], Any]:
    asked = {"order_id": ORDER, "change_set_id": set_id, "code": "other", "note": " 메모 ", "actor_user_id": STAFF, **more}

    def work(module: Any) -> Any:
        row = module.attach_reason(db_session, **asked)
        return (row.change_set_id, row.order_id, row.reason_code, row.reason_note, row.actor_user_id)

    return work


@pytest.mark.parametrize(("set_id", "more", "status"), [
    ("g2b-fresh", {}, None),
    ("g2b-fresh", {"order_id": str(ORDER), "code": "site_condition", "note": None}, None),
    ("g2b-edge", {}, None),
    ("g2b-two", {"is_admin": True}, None),
    ("g2b-fresh", {"code": "없는 코드"}, None),
    ("g2b-fresh", {"note": "  "}, None),
    ("g2b-none", {}, 404),
    (None, {"actor_user_id": None}, None),
    ("g2b-other", {}, 404),
    ("g2b-mixed", {}, 404),
    ("g2b-two", {}, 403),
    ("g2b-fresh", {"actor_user_id": ADMIN}, 403),
    ("g2b-late", {}, 410),
    ("g2b-done", {}, 409),
    ("g2b-done", {"actor_user_id": ADMIN}, 403),
])
def test_attach_reason_is_same(both: Both, set_id: str | None, more: dict[str, Any], status: int | None) -> None:
    answer = both(_attach(set_id, **more))[0]
    if status is not None:
        assert answer[2] == status


@pytest.mark.parametrize("ids", [[], [None, ""], ["g2b-done", "g2b-odd", "g2b-done", "g2b-none", None]])
def test_reasons_for_change_sets_is_same(both: Both, ids: list[Any]) -> None:
    both(lambda module: module.reasons_for_change_sets(db_session, iter(ids)))


@pytest.mark.parametrize("days", [30, 1, 0, -3, "7"])
def test_reason_stats_is_same(both: Both, days: Any) -> None:
    answer = both(lambda module: module.reason_stats(db_session, days=days))[0]
    assert answer[0] == "답"
    assert answer[1]["attached"] > 0 and answer[1]["required"] > 0



def test_reason_stats_with_nothing_counted_is_same(both: Both, monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (old, new):
        monkeypatch.setattr(module, "now_utc_naive", lambda: datetime.datetime(2099, 1, 1))
    answer = both(lambda module: module.reason_stats(db_session))[0]
    assert (answer[1]["attached"], answer[1]["required"], answer[1]["skipped"]) == (0, 0, 0)


def test_log_name_is_same() -> None:
    assert new.logger.name == old.logger.name
