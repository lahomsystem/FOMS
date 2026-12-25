"""연결 반영에서 앞서 보는 것 — 양 끝 읽기 · 사람 없는 길의 막기 · 더하기 제약 · 지금 줄 잠그기(쓰기는 :mod:`.apply`)."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.knowledge.service.items.constants import AUTO_LINK_HELD_ENDS, SCOPE_ALL, link_allowed
from foms.areas.knowledge.service.items.errors import BrainConflictError, BrainPermissionError, BrainTargetError
from foms.areas.knowledge.service.items.external import require_refs
from foms.areas.knowledge.service.items.store import current_link, current_object
from foms.areas.knowledge.service.propose.link_rules import check_link_rules
from foms.areas.knowledge.service.propose.proposals import link_target_type
from foms.areas.knowledge.service.propose.quality import check_link_limit
from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject

__all__ = ["check_adding", "linked_ends", "locked_link", "refuse_auto_ends"]


def linked_ends(session: Any, change: BrainChange, *, adding: bool, lock: bool,
                held_kind: bool) -> tuple[BrainObject, str]:
    """(시작 항목, 끝 유형). 끝이 없거나 더하기인데 허용 짝이 아니면 대상 오류 — 빼기는 허용 짝을 보지 않는다.

    ``held_kind`` 는 사람 없이 잇는데 정한 종류 밖이라는 뜻이다 — 옵션 → 묶음만 받고 나머지는 권한 오류다."""
    source = current_object(session, change.link_from, lock=lock)
    to_type = link_target_type(session, change.link_to)
    if source is None or to_type is None or (adding and not link_allowed(source.item_type, change.link_kind, to_type)):
        raise BrainTargetError(f"허용하지 않는 링크 짝이거나 끝이 없다: {change.link_kind}")
    if held_kind and (source.item_type, to_type) != ("option", "option"):
        raise BrainPermissionError("바로 반영은 옵션을 묶음에 잇는 것만 정한 종류 밖에서 받는다")
    return source, to_type


def refuse_auto_ends(types: tuple[str, str], visibilities: Iterable[Optional[str]], *, lane: bool) -> None:
    """사람 없이 잇는 길이 받지 않는 양 끝(좁은 보기 범위 · 붙드는 유형)이면 권한 오류."""
    if any(v not in (None, SCOPE_ALL) for v in visibilities):
        raise BrainPermissionError("바로 반영은 모두가 보는 지식끼리만 잇는다")
    held_ends = AUTO_LINK_HELD_ENDS | {"price_rule"} if lane else AUTO_LINK_HELD_ENDS  # 자동 길은 가격 규칙도 막는다(이중)
    if set(types) & held_ends:
        raise BrainPermissionError("바로 반영은 사장님 결정 · 기준 답에 잇지 않는다 — 사람이 잇는다")


def check_adding(session: Any, change: BrainChange, source: BrainObject, to_type: str, day: datetime.date) -> None:
    """더하기만 — 바깥 정본 자리가 지금도 있나 · 연결 개수 최대(7.7 · D105) · 링크 제약(7.8)."""
    require_refs(session, [change.link_to])
    # 같은 연결의 새 판(연결 다시 보기 '그대로 두기')은 자기 자신을 세지 않는다 — '최대 1' 종류가 막히지 않게
    if current_link(session, change.link_kind, change.link_from, change.link_to) is None:
        check_link_limit(session, source, change.link_kind, day)
    check_link_rules(session, source, change.link_kind, change.link_to, to_type, day)


def locked_link(session: Any, change: BrainChange) -> Optional[BrainLink]:
    """지금 연결 줄을 잠가 읽는다(없으면 ``None``). 잠금을 기다리는 사이 새 판이 들어왔을 수 있어 없으면 한 번 더 읽는다.

    기준 판이 지금 판과 다르면 충돌 오류."""
    identity = (change.link_kind, change.link_from, change.link_to)
    link = current_link(session, *identity, lock=True)
    if link is None:
        link = current_link(session, *identity, lock=True)
    version = link.version if link is not None else None
    if version != change.base_version:
        raise BrainConflictError(version)
    return link
