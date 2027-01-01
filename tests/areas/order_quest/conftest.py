"""승인 시험이 함께 쓰는 준비물. 같은 이야기를 옛 코드와 새 코드로 차례로 돌려 견준다."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask, jsonify, make_response
from sqlalchemy import event, text

from db import db_session, engine
from foms.api import quest as old
from foms.areas.order_quest.service import approve as new
from foms.core.area import one_job
from foms.services.common import dashboard_cache
from models import Base, Order, User
from tests.support.confirm_seed import SeedActor, seed_user
from tests.support.graft_char import fresh_tick

FIRST_ORDER = 840_001
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_WHEN = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?|datetime\.datetime\([^)]*\)")


def plain(value: Any) -> str:
    """돌릴 때마다 달라지는 때와 임의 번호만 지운 글자."""
    return _WHEN.sub("<때>", _UUID.sub("<임의 번호>", repr(value)))


class Desk:
    """빈 DB 에 자료를 심고 승인을 누르는 자리. 옛 코드와 새 코드가 같은 번호의 주문 · 사람을 쓴다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch) -> None:
        self.app, self.is_new, self.patch = app, is_new, patch
        self.next_order = FIRST_ORDER
        self.log: list[str] = []
        self.handed: list[list[int]] = []
        self.emptied: list[Any] = []
        patch.setattr(new if is_new else old, "finalize_handed_alert" if is_new else "_finalize_handed_alert", lambda _db, rows: self.handed.append([r.target_user_id for r in rows]))
        patch.setattr(dashboard_cache, "invalidate_all_dashboard_slice_caches", lambda *a, **k: self.emptied.append("모두"))
        patch.setattr(dashboard_cache, "invalidate_dashboard_families", lambda *a, **k: self.emptied.append((a, k)))

    def user(self, name: str, team: str | None = "CS", role: str = "STAFF") -> SeedActor:
        return seed_user(name, team=team, role=role)

    def order(self, stage: str | None, *quests: dict[str, Any], sales: SeedActor | None = None,
              columns: dict[str, Any] | None = None, workflow: dict[str, Any] | None = None, **doc: Any) -> int:
        number, self.next_order = self.next_order, self.next_order + 1
        body = {"workflow": {"stage": stage, **(workflow or {})}, "quests": list(quests),
                "assignments": {"sales_assignee_user_ids": [sales.id]} if sales else {}, **doc}
        values = {"received_date": "2026-01-01", "customer_name": "손님", "phone": "010-0000-0000", "address": "서울",
                  "product": "장", "status": stage or "RECEIVED", "is_erp_order": True, "erp_stage_code": stage,
                  "structured_data": body, **(columns or {})}
        db_session.add(Order(id=number, **values))
        db_session.commit()
        return number

    def press(self, order_id: int, actor: Any, body: dict[str, Any] | None = None, key: str | None = None) -> tuple[dict[str, Any], int]:
        """승인을 한 번 누르고 ``(본문, 상태 번호)`` 를 돌려준다. 그 사이에 나간 SQL 과 커밋 자리도 적어 둔다."""
        db_session.remove()
        code = new.approve_quest_from_payload if self.is_new else old.approve_quest_from_payload
        user_id, name = (actor.id, actor.username) if actor else (999_999, None)
        with self.app.test_request_context(f"/api/orders/{order_id}/quest/approve", method="POST"), one_job(), _Watch(self.log):
            answer = code(order_id, body or {}, user_id, name, idempotency_header=key)
            # 새 코드의 답은 주소가 하듯 JSON 으로 만든 뒤에 견준다
            response = make_response(jsonify(answer[0]), answer[1]) if self.is_new else make_response(answer)
        self.log.append(f"끝나고 남은 것 {plain(list(db_session.new))}" if db_session.new else "남은 것 없음")
        db_session.commit()  # 요청이 끝날 때 남아 있는 줄(거절 기록)까지 견준다
        return response.get_json(), response.status_code

    def saved(self, order_id: int) -> Order:
        db_session.expire_all()
        return db_session.get(Order, order_id)

    def rows(self) -> dict[str, list[str]]:
        """모든 표의 모든 줄."""
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables if table is not User.__table__}
        return {name: rows for name, rows in found.items() if rows}


class _Watch:
    """안에서 나간 SQL 과 커밋 · 되돌리기를 차례대로 적는다. ``words`` 는 SQL 에 넣은 값을 글자로 바꾼다."""

    def __init__(self, log: list[str], words: Callable[[Any], str] = plain) -> None:
        self.hooks = [
            ("after_cursor_execute", lambda _c, _cur, statement, values, _ctx, _many: log.append(f"{statement} {words(values)}")),
            ("commit", lambda _c: log.append("커밋")),
            ("rollback", lambda _c: log.append("되돌리기")),
        ]

    def __enter__(self) -> None:
        fresh_tick()
        for name, hook in self.hooks:
            event.listen(engine, name, hook)

    def __exit__(self, *_error: object) -> None:
        for name, hook in self.hooks:
            event.remove(engine, name, hook)


def _empty_tables(names: set[str]) -> None:
    """앞에서 심은 자료를 지워 다음 판이 같은 번호로 시작하게 한다(메모리 DB)."""
    assert str(engine.url).startswith("sqlite") and "memory" in str(engine.url)
    db_session.remove()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name in names:
                conn.execute(table.delete())
        if conn.execute(text("SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'")).first():
            conn.execute(text("DELETE FROM sqlite_sequence"))


@pytest.fixture
def both(app: Flask) -> Iterator[Callable[[Callable[[Desk], Any]], tuple[Any, dict[str, list[str]]]]]:
    """이야기를 옛 코드 · 새 코드로 돌려 답 · 모든 표의 줄 · SQL 차례 · 커밋 자리가 같은지 본다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]]]:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch)
                answers = story(desk)
            seen.append((answers, desk.rows(), desk.handed, desk.emptied, desk.log))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert plain(now) == plain(was)
        return seen[1][0], seen[1][1]

    yield run
