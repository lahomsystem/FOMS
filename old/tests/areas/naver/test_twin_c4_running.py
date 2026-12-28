"""모두 다시 읽기가 돌고 있는지 알려 주는 값을 옛 코드와 견준다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from models import (
    SecurityLog,
    User,
)
from tests.areas.naver.test_twin_c4 import ASKED, HERE, _ago, _house, _user
from tests.support.naver_twin import DB


def _ask(seconds: float, queued: Any, user: User | None = None, action: str = ASKED) -> None:
    detail = queued if not isinstance(queued, int) else {"queued": queued}
    db_session.add(SecurityLog(timestamp=_ago(seconds), user_id=user.id if user else None, message="보기", action=action, detail=detail))
    db_session.flush()


def _running(twin: Any) -> Any:
    db_session.commit()
    return twin.same("claim_watch:running_refresh_all", DB, now=HERE).result


def test_running_request_is_shown(twin):
    _house("A1", ("PAYED", None, 10))
    _house("A2", ("PAYED", None, 200))
    _ask(200, 9)
    _ask(100, 3, _user("boss", "ADMIN"))
    _ask(20, 5, action="다른 일")
    _ask(-30, 7)
    assert _running(twin) == {"actor": "보기 boss", "started_at": _ago(100).isoformat(), "elapsed_seconds": 100,
                              "total": 3, "done": 1, "pending": 2, "eta": "약 1분 안"}


@pytest.mark.parametrize("seconds, queued, shown", [
    (300, 3, True), (301, 3, False), (100, 1, False), (100, 2, True), (100, 0, False), (100, -4, False),
    (100, {"queued": "글자"}, False), (100, {"queued": "4"}, True), (100, {}, False), (100, ["깨짐"], False), (100, None, False),
])
def test_when_a_request_counts_as_running(twin, seconds, queued, shown):
    _house("A1", ("PAYED", None, 10))
    _ask(seconds, queued)
    result = _running(twin)
    assert (result is not None) is shown and (not shown or result["actor"] == "")


def test_no_request_and_unknown_actor(twin):
    assert _running(twin) is None
    assert twin.same("claim_watch:_actor_name", DB, None).result == ""
    assert twin.same("claim_watch:_actor_name", DB, 987654).result == ""
