"""'한 작업'이 어디까지인지 안다. 한 작업은 끝까지 옛 코드나 새 코드 한쪽으로만 가야 한다.

저장 하나가 앞은 옛 코드로, 뒤는 새 코드로 돌면 자료가 어긋난다. 그래서 처음 정한 쪽을 작업이 끝날 때까지 적어 둔다.
반대로 며칠씩 도는 워커가 한 번 정한 쪽을 계속 붙들면 스위치를 꺼도 되돌아오지 않는다. 끝은 이 차례로 본다.

1. 요청이 있으면 그 요청.
2. :func:`one_job` 으로 감쌌으면 그 묶음. 워커가 일감 하나를 꺼내 할 때 쓴다.
3. 앱 문맥이 있으면 그 문맥. 되풀이해 도는 일은 한 바퀴마다 문맥을 새로 연다.
4. 아무것도 없으면 이 스레드가 연 DB 트랜잭션이 모두 끝날 때. 감싸는 것을 잊은 곳에서도 저장 하나는 갈리지 않고,
   다음 저장부터는 바뀐 스위치를 따른다.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from threading import local
from weakref import WeakSet

from flask import g, has_app_context, has_request_context, request
from sqlalchemy import event
from sqlalchemy.orm import Session, SessionTransaction

__all__ = ["one_job", "sides", "sides_when_it_failed"]

_KEY = "foms.area_choice"


class _Job(local):
    """이 스레드가 요청 없이 하고 있는 일."""

    def __init__(self) -> None:
        self.wrapped = False
        self.sides: dict[str, bool] = {}
        self.ended: dict[str, bool] = {}  # 방금 끝난 일이 정했던 쪽
        self.since = 0.0
        self.saving: WeakSet[SessionTransaction] = WeakSet()  # 닫지 않고 버린 세션은 끝났다는 알림이 오지 않는다


_job = _Job()


def sides(idle_seconds: float) -> dict[str, bool]:
    """지금 하는 작업에서 이미 정한 쪽(구역 → 새 코드인가). 부르는 쪽이 여기에 적어 넣는다.

    Args:
        idle_seconds: 감싸지도 않고 DB 도 쓰지 않으면 끝을 알 길이 없다. 그때는 이만큼 지나면 끝난 것으로 본다.
    """
    if has_request_context():
        return request.environ.setdefault(_KEY, {})  # g 는 바깥 앱 문맥이 있으면 요청 여럿이 함께 쓴다
    if has_app_context() and not _job.wrapped:
        return g.setdefault(_KEY, {})
    now = time.monotonic()
    if not _job.wrapped and not _job.saving and now - _job.since >= idle_seconds:
        _job.sides, _job.since = {}, now
    return _job.sides


def sides_when_it_failed(idle_seconds: float) -> dict[str, bool]:
    """오류 기록을 남기는 지금, 그 오류를 낸 작업이 정한 쪽.

    요청 없이 도는 일은 저장을 되돌려 작업이 끝난 뒤에야 기록을 남기곤 한다. 그때는 방금 끝난 작업의 것을 돌려준다.
    """
    return sides(idle_seconds) or ({} if has_request_context() else _job.ended)


@contextmanager
def one_job(*, anew: bool = False) -> Iterator[None]:
    """감싼 동안을 한 작업으로 본다. 안에서 저장을 여러 번 해도 한쪽으로만 간다. 겹쳐 감싸면 바깥 것을 따른다.

    Args:
        anew: 겹쳐 감싸도 바깥 것을 따르지 않고 지금 스위치로 새로 정한다. 스위치를 막 되돌린 뒤에 할 일에 쓴다.
    """
    if _job.wrapped and not anew:
        yield
        return
    before = _job.sides, _job.wrapped
    _job.sides, _job.wrapped = {}, True
    try:
        yield
    finally:
        _job.ended = _job.sides or _job.ended
        _job.sides, _job.wrapped = before


@event.listens_for(Session, "after_transaction_create")
def _started(_session: Session, transaction: SessionTransaction) -> None:
    if transaction.parent is None:
        _job.saving.add(transaction)


@event.listens_for(Session, "after_transaction_end")
def _ended(_session: Session, transaction: SessionTransaction) -> None:
    _job.saving.discard(transaction)
    if not _job.wrapped and not _job.saving:
        _job.ended, _job.sides = _job.sides or _job.ended, {}
