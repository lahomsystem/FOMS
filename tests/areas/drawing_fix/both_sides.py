"""옛 함수와 새 함수를 똑같은 DB 에서 한 번씩 돌리고, 겉으로 드러난 것을 모두 견주는 준비물.

옛 함수를 돌리기 전의 DB 를 통째로 떠 두었다가 새 함수를 돌리기 전에 그대로 되돌린다. 그래서 주문 번호와 새로 생기는 줄의 번호까지 같다.
견주는 것은 답(또는 멈춘 까닭) · 모든 표의 줄 · DB 에 물은 차례와 커밋 · 되감기 · 내보낸 알림 · 캐시 비우기 · 남긴 로그다.
폰 알림과 실시간 알림은 옛 이름과 새 이름을 모두 가로채 바깥으로 나가지 않는다.
"""

from __future__ import annotations

import datetime
import itertools
import json
import logging
import threading
import uuid
from types import ModuleType
from typing import Any, Callable, Iterable

from flask import g
from sqlalchemy import event
from sqlalchemy.exc import SQLAlchemyError

import foms.api.drawing.erp_orders_drawing_fix as old_fix
import foms.api.drawing.erp_orders_drawing_fix_read as old_read
import foms.api.drawing.erp_orders_sheet_factory as old_factory
import foms.areas.drawing_fix.routes.fix as new_fix_routes
import foms.areas.drawing_fix.routes.read as new_read
import foms.areas.drawing_fix.routes.sheet_factory as new_factory_routes
import foms.areas.drawing_fix.service.fix as new_fix
import foms.areas.drawing_fix.service.hotfix_factory as new_hotfix
import foms.areas.drawing_fix.service.marks as new_marks
import foms.areas.drawing_fix.service.requests as new_requests
import foms.areas.drawing_fix.service.sheet_factory as new_factory
import foms.areas.drawing_fix.service.transfer as new_transfer
import foms.services.orders.drawing_fix_marks as old_marks
import foms.services.orders.drawing_fix_requests as old_requests
import foms.services.orders.drawing_fix_transfer as old_transfer
import foms.services.orders.drawing_hotfix_factory as old_hotfix
from db import Base, db_session, engine
from foms.services.production import floor_alarm
from models import Order, User
from tests.support.drawing_new_names import found_names
from tests.support.graft_char import fresh_tick

MODULES = (old_fix, old_read, old_factory, old_marks, old_requests, old_transfer, old_hotfix, new_fix_routes, new_fix, new_read,
           new_factory_routes, new_factory, new_marks, new_requests, new_transfer, new_hotfix)
NOW = datetime.datetime(2026, 11, 28, 3, 0, 0, 123456)

#: 앞선 시험이 돌려놓지 않은 DB 연결을 파이썬이 거둘 때 나는 알림. 언제 거두는지는 견주는 요청과 상관이 없다.
NOT_OURS = "foms.platform.db_leak_trace"

Call = Callable[[], Any]


def _tables() -> dict[str, list[dict[str, Any]]]:
    """모든 표의 줄."""
    with engine.begin() as conn:
        return {table.name: [dict(row) for row in conn.execute(table.select()).mappings()] for table in Base.metadata.sorted_tables}


def _put_back(tables: dict[str, list[dict[str, Any]]]) -> None:
    """떠 둔 모습으로 DB 를 되돌린다."""
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
        for table in Base.metadata.sorted_tables:
            if tables[table.name]:
                conn.execute(table.insert(), tables[table.name])


def _text(value: Any) -> str:
    """칸의 차례까지 견주려고 글로 바꾼다. DB 가 찍은 때는 있는지만 본다."""
    return json.dumps(value, ensure_ascii=False, default=lambda v: "<때>" if isinstance(v, datetime.datetime) else repr(v))


def _where_they_part(old: list[str], new: list[str]) -> str:
    """두 자취가 처음 갈라진 곳과 그 바로 앞 두 걸음."""
    at = next((n for n, (left, right) in enumerate(zip(old, new)) if left != right), min(len(old), len(new)))
    return "\n".join([f"{at + 1}번째 걸음부터 다르다(옛것 {len(old)} · 새것 {len(new)})", *(f"  같음 {step[:300]}" for step in old[max(0, at - 2):at]),
                      *(f"  옛것 {step[:600]}" for step in old[at:at + 3]), *(f"  새것 {step[:600]}" for step in new[at:at + 3])])


class _LogKeeper(logging.Handler):
    """남긴 로그를 차례대로 적는다. 로그를 낸 파일 이름은 옛것과 새것이 다를 수밖에 없어 뺀다."""

    def __init__(self, trace: list[Any]) -> None:
        super().__init__(logging.WARNING)
        self.trace, self.owner = trace, threading.get_ident()

    def emit(self, record: logging.LogRecord) -> None:
        """글과 함께 붙은 예외의 이름을 적는다. 앞선 시험이 남긴 스레드의 로그는 뺀다."""
        if record.thread != self.owner or record.name == NOT_OURS:
            return
        error = record.exc_info[0].__name__ if record.exc_info and record.exc_info[0] else None
        self.trace.append(["log", record.levelname, record.getMessage(), error])


class BothSides:
    """옛 쪽과 새 쪽을 돌려 견준다. ``trace`` 에는 지금 돌리는 쪽이 한 일이 차례대로 쌓인다."""

    def __init__(self, app: Any, monkeypatch: Any) -> None:
        self.app, self.patch = app, monkeypatch
        self.trace: list[Any] = []
        self.fail_commit = False
        self.rounds = itertools.count(1)
        monkeypatch.setenv("FOMS_PRODUCTION_FLOOR_ALARM", "on")
        monkeypatch.setattr(floor_alarm, "_clock", lambda: (NOW, NOW.date()))
        monkeypatch.setattr(floor_alarm, "_badge_hook", lambda uids: self.trace.append(["badge", sorted(uids)]))
        self.everywhere("now_utc_naive", lambda: NOW)
        for module in (floor_alarm, *MODULES):
            self._spy(module, "emit_erp_notification_to_users")
            self._spy(module, "enqueue_push_for_notification")
            self._spy(module, "invalidate_badge_cache_for_user_ids")
            self._spy(module, "invalidate_order_dashboard_families")
            self._spy(module, "lock_order_row", go_on=True)
        self._spy(floor_alarm, "note", go_on=True)
        self._spy(floor_alarm, "flush", go_on=True)

    def _spy(self, module: ModuleType, name: str, *, go_on: bool = False) -> None:
        """부른 값을 적는다. ``go_on`` 이면 진짜 함수까지 부르고, 아니면 거기서 멈춘다."""
        real = getattr(module, name, None)
        if real is None:
            return

        def spy(*args: Any, **kwargs: Any) -> Any:
            """넘어온 값을 적는다. 세션은 물건마다 글이 달라 빼고, 주문과 사람은 번호로 적는다."""
            shown = [["id", a.id] if hasattr(a, "id") else sorted(a) if isinstance(a, set) else a
                     for a in args if not hasattr(a, "commit")]
            self.trace.append([name, shown, {k: v for k, v in kwargs.items() if k != "db"}])
            return real(*args, **kwargs) if go_on else None

        self.patch.setattr(module, name, spy)

    def everywhere(self, name: str, value: Any) -> None:
        """그 이름을 쓰는 옛 · 새 모듈을 모두 바꿔 끼운다."""
        found = [(module, called) for module in MODULES for called in found_names(module, name)]
        assert found, name
        for module, called in found:
            self.patch.setattr(module, called, value)

    def broken(self, name: str, error: Exception) -> None:
        """그 이름을 부르면 넘어지게 한다."""
        def crash(*args: Any, **kwargs: Any) -> Any:
            """정한 예외를 낸다."""
            raise error

        self.everywhere(name, crash)

    def _observe(self, call: Call, first_uuid: int) -> dict[str, Any]:
        """한쪽을 돌리고 드러난 것을 모은다."""
        db_session.remove()
        count = itertools.count(first_uuid)
        self.patch.setattr(uuid, "uuid4", lambda: uuid.UUID(int=next(count)))  # 두 쪽에 같은 번호가 나오게
        self.trace = trace = []
        session, keeper = db_session(), _LogKeeper(trace)

        def on_sql(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
            if threading.get_ident() == keeper.owner:  # 앞선 시험이 남긴 스레드가 물은 것은 이 요청이 한 일이 아니다
                trace.append(["sql", " ".join(statement.split())])

        def on_commit(current: Any) -> None:
            if current.in_nested_transaction():  # 안쪽 구간만 닫는 것이라 아직 저장되지 않았다
                trace.append("savepoint")
                return
            trace.append("commit")
            if self.fail_commit:
                raise SQLAlchemyError("커밋하다 넘어짐")

        def on_rollback(_session: Any) -> None:
            trace.append("rollback")

        listeners = ((engine, "before_cursor_execute", on_sql), (session, "before_commit", on_commit),
                     (session, "after_rollback", on_rollback))
        for target, name, listener in listeners:
            event.listen(target, name, listener)
        logging.getLogger().addHandler(keeper)
        fresh_tick()  # 밑그림과 시각이 같으면 고친 때가 저장문에서 빠진다
        try:
            answer = call()
        except Exception as stop:  # noqa: BLE001 — 멈추는 것까지 같아야 한다
            answer = ["멈춤", type(stop).__name__, str(stop), getattr(stop, "code", None)]
        finally:
            logging.getLogger().removeHandler(keeper)
            for target, name, listener in listeners:
                event.remove(target, name, listener)
        db_session.remove()
        return {"answer": _text(answer), "trace": [_text(step) for step in trace],
                "tables": {name: _text(rows) for name, rows in _tables().items()}}

    def compare(self, old: Call, new: Call) -> dict[str, Any]:
        """같은 DB 에서 옛것과 새것을 돌려 모두 같은지 본다. 옛 쪽에서 드러난 것을 돌려준다."""
        before, first_uuid = _tables(), next(self.rounds) * 1000  # 거듭 견줘도 앞에서 쓴 번호와 겹치지 않게
        want = self._observe(old, first_uuid)
        _put_back(before)
        got = self._observe(new, first_uuid)
        assert got["answer"] == want["answer"]
        assert got["trace"] == want["trace"], _where_they_part(want["trace"], got["trace"])
        for name, rows in want["tables"].items():
            assert got["tables"][name] == rows, name
        return {"answer": json.loads(want["answer"]), "trace": [json.loads(step) for step in want["trace"]],
                "tables": {name: json.loads(rows) for name, rows in want["tables"].items()}}

    def views(self, old: Callable[..., Any], new: Callable[..., Any], who: int | None, sends: Iterable[dict[str, Any]],
              *args: Any) -> dict[str, Any]:
        """두 view 에 같은 사람이 같은 요청을 차례로 보낸다. ``answer`` 는 요청마다 ``[상태, 본문, 저장 금지 머리글]``."""
        sends = list(sends)

        def run(view: Callable[..., Any]) -> list[Any]:
            """요청마다 새로 로그인한 것처럼 사람을 다시 읽어 view 를 부른다."""
            out = []
            for send in sends:
                with self.app.test_request_context("/", **send):
                    g.current_user = db_session.get(User, who) if who else None
                    answer = self.app.make_response(view(*args))
                    out.append([answer.status_code, answer.get_json(), answer.headers.get("Cache-Control")])
            return out

        return self.compare(lambda: run(old), lambda: run(new))


def change_order(oid: int, **columns: Any) -> None:
    """주문의 칸을 바꿔 저장한다."""
    order = db_session.get(Order, oid)
    order.customer_name = "CLAUDE-TEST-고객"
    for name, value in columns.items():
        setattr(order, name, value)
    db_session.commit()


def names_in(seen: dict[str, Any]) -> list[str]:
    """한 일의 이름만 차례대로. DB 에 물은 것은 뺀다."""
    names = [step if isinstance(step, str) else step[0] for step in seen["trace"]]
    return [name for name in names if name != "sql"]
