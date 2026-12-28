"""같은 씨앗에서 옛 코드와 새 코드를 한 번씩 돌려, 밖으로 드러난 일을 통째로 견준다.

견주는 것: 답(상태 · 머리글 · 글자) · SQL 문장과 값의 차례 · 커밋과 되감기 · 캐시 비움 · 폰 알림 · 로그 글 · 끝난 뒤 모든 표의 내용.
두 번 다 표를 비우고 같은 시각에서 시작하고, 새 uuid 와 난수는 부른 차례대로 매기므로 번호와 시각까지 같아야 한다.
"""

from __future__ import annotations

import itertools
import logging
import secrets
import uuid
from contextlib import contextmanager
from datetime import datetime
from itertools import zip_longest
from os.path import commonprefix
from typing import Any, Callable, Iterator

import time_machine
from sqlalchemy import DateTime, event, select

from db import db_session, engine
from foms.services.common import dashboard_cache
from foms.services.notifications import push_sender
from models import Base
from tests.conftest import _reset_database_to_fresh, _reset_db_derived_process_caches

#: 요청마다 다를 수밖에 없는 머리글(걸린 시간과 요청 번호).
_PER_REQUEST = {"Date", "Server-Timing", "X-FOMS-REQ-DIAG", "X-Request-ID"}
NOW = datetime(2026, 12, 16, 5, 0, 0)

Trace = list[Any]


class _LogTo(logging.Handler):
    """경고부터 받아 적는다. 모듈 이름은 옛것과 새것이 다르므로 글만 남긴다."""

    def __init__(self, trace: Trace) -> None:
        super().__init__(logging.WARNING)
        self._trace = trace

    def emit(self, record: logging.LogRecord) -> None:
        self._trace.append(("log", record.levelname, record.getMessage()))


@contextmanager
def recording(monkeypatch: Any) -> Iterator[Trace]:
    """안에서 일어난 SQL · 커밋 · 되감기 · 캐시 비움 · 폰 알림 · 경고를 일어난 차례로 적는다."""
    trace: Trace = []

    def on_sql(_conn, _cursor, statement, parameters, _context, _many) -> None:
        trace.append(("sql", statement, repr(parameters)))

    def on_commit(_conn) -> None:
        trace.append(("commit",))

    def on_rollback(_conn) -> None:
        trace.append(("rollback",))

    real_forget = dashboard_cache.invalidate_dashboard_family

    def forget(family: str) -> int:
        trace.append(("cache", family))
        return real_forget(family)

    def push(notification_id: Any, db: Any = None) -> dict:
        trace.append(("push", notification_id))
        return {}

    listeners = {"before_cursor_execute": on_sql, "commit": on_commit, "rollback": on_rollback}
    for name, listener in listeners.items():
        event.listen(engine, name, listener)
    handler = _LogTo(trace)
    logging.getLogger().addHandler(handler)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(dashboard_cache, "invalidate_dashboard_family", forget)
            patch.setattr(push_sender, "enqueue_push_for_notification", push)
            yield trace
    finally:
        logging.getLogger().removeHandler(handler)
        for name, listener in listeners.items():
            event.remove(engine, name, listener)


def answer(response: Any) -> tuple[int, list[tuple[str, str]], str]:
    """답의 상태 · 머리글 · 글자. 요청마다 다를 수밖에 없는 머리글은 뺀다."""
    headers = sorted(pair for pair in response.headers.items() if pair[0] not in _PER_REQUEST)
    return response.status_code, headers, response.get_data(as_text=True)


def _tables() -> dict[str, list[tuple]]:
    """모든 표의 내용. DB 서버가 스스로 넣는 시각만 뺀다(멈춘 시계를 따르지 않는다)."""
    db_session.remove()
    out: dict[str, list[tuple]] = {}
    with engine.connect() as conn:
        for table in Base.metadata.sorted_tables:
            columns = [c for c in table.columns if not (c.server_default is not None and isinstance(c.type, DateTime))]
            rows = conn.execute(select(*columns).order_by(*table.primary_key.columns)).all()
            if rows:
                out[table.name] = [tuple(row) for row in rows]
    return out


def _counted_uuids() -> Callable[[], uuid.UUID]:
    """부를 때마다 1 씩 커지는 번호. 두 번 돌려도 같은 차례에 같은 번호가 나온다."""
    numbers = itertools.count(1)
    return lambda: uuid.UUID(int=0xF << 124 | next(numbers))


def _counted_tokens() -> Callable[..., str]:
    """``secrets.token_hex`` 자리에 넣는 차례 번호. 길이는 부른 대로 지킨다."""
    numbers = itertools.count(1)
    return lambda nbytes=32: f"{next(numbers):0{nbytes * 2}x}"


def run_once(monkeypatch: Any, seed: Callable[[], Any], act: Callable[[Any], Any]) -> tuple[Any, str]:
    """표를 비우고 ``seed`` 뒤에 ``act(씨앗)`` 을 한 번 돌린다.

    Returns:
        ``(act 가 준 값, 일어난 일과 표의 내용을 적은 글)``.
    """
    _reset_database_to_fresh()
    _reset_db_derived_process_caches()
    dashboard_cache.reset_dashboard_cache_runtime_for_tests()
    with time_machine.travel(NOW, tick=False), monkeypatch.context() as patch:
        patch.setattr(uuid, "uuid4", _counted_uuids())
        patch.setattr(secrets, "token_hex", _counted_tokens())
        planted = seed()
        db_session.remove()
        with recording(monkeypatch) as trace:
            result = act(planted)
        return result, "\n".join(repr(line) for line in [result, *trace, *_tables().items()])


def first_differences(old: str, new: str, limit: int = 6) -> list[tuple[str, str]]:
    """옛것과 새것에서 처음으로 어긋난 줄들. 같으면 빈 목록."""
    pairs = zip_longest(old.split("\n"), new.split("\n"), fillvalue="(없음)")
    return [_around(a, b) for a, b in pairs if a != b][:limit]


def _around(old: str, new: str) -> tuple[str, str]:
    """긴 줄에서 갈라지는 자리 둘레만 남긴다."""
    at = len(commonprefix([old, new]))
    return old[max(at - 80, 0):at + 200], new[max(at - 80, 0):at + 200]
