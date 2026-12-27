"""AS 단추 하나를 처리할 때 부르는 쪽이 함께 넘기는 값."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, NamedTuple, NotRequired, TypedDict


class Step(NamedTuple):
    """AS 단추 하나. 기록에 적는 이름과 정책, 사건 이름, 이 단추를 누를 수 있는 상태다."""

    command: str
    policy_id: str
    event_type: str
    allow: Any


class StepRequest(TypedDict):
    """어느 단추든 받는 값. ``cycle_id`` 를 주면 지금 건의 번호와 같아야 한다."""

    scope_hash: str
    request_hash: str
    idempotency_key: NotRequired[str | None]
    cycle_id: NotRequired[str | None]


class HookedRequest(StepRequest):
    """같은 저장에 다른 기록을 얹거나(``sd_hook``), 건 기록이 없는 옛 주문도 받는(``legacy_bridge``) 단추."""

    sd_hook: NotRequired[Callable[[dict[str, Any]], None] | None]
    legacy_bridge: NotRequired[bool]


class VersionedRequest(StepRequest):
    """그사이 다른 사람이 고쳤으면 거절하는 단추. ``expected_version`` 이 주문의 판 번호와 다르면 409 다."""

    expected_version: NotRequired[int | None]


class FullRequest(HookedRequest, VersionedRequest):
    """위의 것을 모두 받는 단추."""
