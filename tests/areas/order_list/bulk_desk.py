"""한꺼번에 바꾸기와 복사 시험의 준비물. 같은 이야기를 옛 코드와 새 코드로 차례로 돌려 견준다."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from flask import Flask
from sqlalchemy import event, text
from sqlalchemy.dialects import postgresql

from db import db_session, engine
from foms.api.orders import copy as old_copy
from foms.api.orders import copy_orders as old_copy_orders
from foms.areas.order_list.routes import bulk as new_bulk
from foms.areas.order_list.routes import copy as new_copy
from foms.services.common import dashboard_cache
from foms.web.orders import listing as old_bulk
from models import Base, Order, User

FIRST_ORDER, FIRST_USER = 1_150_001, 1_050_001
ADMIN, SALES, STAFF, GONE_SALES = FIRST_USER, FIRST_USER + 1, FIRST_USER + 2, FIRST_USER + 3
Story = Callable[["Desk"], Any]
_UUID = re.compile(r"[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}")
_WHEN = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?([+]\d\d:\d\d)?|datetime\.datetime\([^)]*\)|'\d\d:\d\d'")


def plain(value: Any) -> str:
    """돌릴 때마다 달라지는 때와 임의 번호만 지운 글자."""
    return _WHEN.sub("<때>", _UUID.sub("<임의 번호>", repr(value)))


class Desk:
    """주문을 심고 단추를 누르는 자리. 옛 코드와 새 코드가 같은 번호의 주문 · 사람을 쓴다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
        self.app, self.is_new, self.patch, self.caplog = app, is_new, patch, caplog
        self.next_order = FIRST_ORDER
        self.happened: list[Any] = []
        patch.setitem(app.view_functions, "order_pages.bulk_action", (new_bulk if is_new else old_bulk).bulk_action)
        patch.setitem(app.view_functions, "orders.copy_orders", new_copy.copy_orders if is_new else old_copy_orders)
        self.when_emptying(lambda: None)
        people = ((ADMIN, "ADMIN", "CS", True), (SALES, "STAFF", "SALES", True), (STAFF, "STAFF", "CS", True),
                  (GONE_SALES, "STAFF", "SALES", False))
        for number, role, team, active in people:
            db_session.add(User(id=number, username=f"l1b-{number}", password="x", role=role, team=team, name="김철수", is_active=active))
        db_session.commit()

    def when_emptying(self, action: Callable[[], Any]) -> None:
        """담아 둔 자료를 비우라는 부름을 적고 ``action`` 을 한다."""
        def note(name: str) -> Callable[..., None]:
            def emptied(*given: Any, **named: Any) -> None:
                self.happened.append((name, given, named))
                action()
            return emptied

        for name in ("invalidate_dashboard_caches_after_delete_transition", "invalidate_all_dashboard_slice_caches"):
            self.patch.setattr(dashboard_cache, name, note(name))
        # 옛 복사 주소는 이름을 제 모듈로 가져다 쓴다
        self.patch.setattr(old_copy, "invalidate_all_dashboard_slice_caches", note("invalidate_all_dashboard_slice_caches"))

    def order(self, document: dict[str, Any] | None = None, **columns: Any) -> int:
        number, self.next_order = self.next_order, self.next_order + 1
        values = {"received_date": "2026-01-01", "customer_name": "홍길동", "phone": "010-0000-0000", "address": "서울",
                  "product": "장", "status": "RECEIVED", "is_erp_order": document is not None,
                  "structured_data": document, "payment_amount": 1000, **columns}
        db_session.add(Order(id=number, **values))
        db_session.commit()
        return number

    def bulk(self, action: str | None, *order_ids: Any, user_id: int = ADMIN, query: str = "", **form: str) -> list[Any]:
        """고른 주문에 일을 시키고 화면에 뜬 글을 돌려준다."""
        sent: dict[str, Any] = {"selected_order": [str(one) for one in order_ids], **form}
        if action is not None:
            sent["action"] = action
        answer, notes = self._send("/bulk_action" + query, user_id, data=sent)
        self.happened.append(("간 곳", answer.status_code, answer.headers.get("Location")))
        return notes

    def copy(self, body: Any = None, user_id: int = SALES, **sent: Any) -> tuple[int, Any]:
        """복사 주소를 부르고 (상태 번호, 본문)을 돌려준다."""
        answer, notes = self._send("/api/orders/copy", user_id, **(sent or {"json": body}))
        self.happened.append((answer.get_data(as_text=True), answer.content_type, notes))
        return answer.status_code, answer.get_json(silent=True)

    def _send(self, address: str, user_id: int, **sent: Any) -> tuple[Any, list[Any]]:
        db_session.remove()
        client = self.app.test_client()
        with client.session_transaction() as kept:
            kept["user_id"] = user_id
        self.caplog.clear()
        with self.caplog.at_level(logging.WARNING), _watching(self.happened):
            answer = client.post(address, **sent)
        self.happened.append([(one.name, one.levelname, one.getMessage(), bool(one.exc_info)) for one in self.caplog.records])
        with client.session_transaction() as kept:
            return answer, [tuple(note) for note in kept.get("_flashes", [])]

    def saved(self, order_id: int) -> Order:
        db_session.expire_all()
        return db_session.get(Order, order_id)


@contextmanager
def _watching(log: list[Any]) -> Iterator[None]:
    """안에서 나간 SQL 과 커밋 · 되돌리기를 차례대로 적는다. 줄 잠금은 운영 DB 의 글로 바꿔야 보인다."""
    def on_sql(_conn: Any, _cursor: Any, statement: str, values: Any, *_rest: Any) -> None:
        if "area_switches" not in statement + repr(values):  # 몇 초마다 다시 읽는 구역 스위치라 아무 때나 끼어든다
            log.append(f"{statement} {plain(values)}")

    def on_read(state: Any) -> None:
        if "FOR UPDATE" in str(state.statement.compile(dialect=postgresql.dialect())):
            log.append(f"잠그며 읽음 {state.statement.compile(dialect=postgresql.dialect())}")

    hooks = [(engine, "after_cursor_execute", on_sql), (engine, "commit", lambda _c: log.append("커밋")),
             (engine, "rollback", lambda _c: log.append("되돌리기")), (db_session, "do_orm_execute", on_read),
             # 요청이 끝나 저절로 닫힌 것과 코드가 되돌린 것을 가른다
             (db_session, "after_rollback", lambda _s: log.append("코드가 되돌림"))]
    for target, name, hook in hooks:
        event.listen(target, name, hook)
    try:
        yield
    finally:
        for target, name, hook in hooks:
            event.remove(target, name, hook)


def rows_now(before: set[str]) -> dict[str, list[str]]:
    """처음에 비어 있던 표와 주문 표의 모든 줄."""
    db_session.remove()
    with engine.connect() as conn:
        found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
                 for table in Base.metadata.sorted_tables if table.name not in before}
    return {name: rows for name, rows in found.items() if rows}


def filled_tables() -> set[str]:
    """지금 줄이 있는 표."""
    with engine.connect() as conn:
        return {table.name for table in Base.metadata.sorted_tables if conn.execute(table.select().limit(1)).first()}


def empty_again(before: set[str]) -> None:
    """앞에서 심은 자료를 지워 다음 판이 같은 번호로 시작하게 한다(메모리 DB)."""
    assert str(engine.url).startswith("sqlite") and "memory" in str(engine.url)
    db_session.remove()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name not in before:
                conn.execute(table.delete())
        conn.execute(User.__table__.delete().where(User.id.between(FIRST_USER, GONE_SALES)))
        if conn.execute(text("SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'")).first():
            conn.execute(text("DELETE FROM sqlite_sequence"))


def run_both(app: Flask, caplog: pytest.LogCaptureFixture, story: Story) -> tuple[Any, dict[str, list[str]]]:
    """이야기를 옛 코드 · 새 코드로 돌려 답 · 줄 · SQL 차례 · 커밋 자리 · 기록이 같은지 보고, 새 코드의 답과 줄을 준다."""
    before = filled_tables()
    seen = []
    try:
        for is_new in (False, False, True):  # 첫 판은 처음에만 읽고 기억해 두는 것을 미리 읽힌다
            empty_again(before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch, caplog)
                answers = story(desk)
            seen.append((answers, rows_now(before), desk.happened))
    finally:
        empty_again(before)
    for was, now in zip(seen[1], seen[2], strict=True):
        assert plain(now) == plain(was)
    return seen[2][0], seen[2][1]
