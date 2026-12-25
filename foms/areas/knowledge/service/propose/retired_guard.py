"""은퇴한 항목 막이 — 은퇴 항목에는 글 고침 · 연결 더하기 제안을 받지 않는다."""

from __future__ import annotations

import re
from typing import Any, Optional

from sqlalchemy import select

from foms.areas.knowledge.service.items.constants import CHANGE_APPLIED, KEY_RE, OP_RETIRE, STATUS_RETIRED
from foms.areas.knowledge.service.items.errors import BrainRetiredError
from foms.persistence.brain.models import BrainChange, BrainObject

_MERGED_INTO = re.compile(r"(\S+)\s*에 합침")
_MERGE_OF = "merge_of:"


def merged_into(session: Any, key: str) -> Optional[str]:
    """그 키가 합쳐져 은퇴했으면 합친 곳 키(모르면 ``None``)."""
    retire = session.execute(select(BrainChange.reason, BrainChange.evidence).where(
        BrainChange.item_key == key, BrainChange.op == OP_RETIRE, BrainChange.status == CHANGE_APPLIED
    ).order_by(BrainChange.id.desc()).limit(1)).first()
    if retire is None:
        return None
    reason, evidence = retire
    found = _MERGED_INTO.search(reason or "")
    if found and KEY_RE.fullmatch(found.group(1)):
        return found.group(1)
    for ref in evidence or []:
        if isinstance(ref, str) and ref.startswith(_MERGE_OF) and ref[len(_MERGE_OF):].isdigit():
            card = session.get(BrainChange, int(ref[len(_MERGE_OF):]))
            if card is not None and card.item_key and card.item_key != key:
                return card.item_key
    return None


def require_not_retired(session: Any, current: Any) -> None:
    """지금 줄이 은퇴 상태면 :class:`.errors.BrainRetiredError`(합친 곳 키 · 이름 포함 — 화면에는 이름을 보인다). ``None`` · 살아 있는 줄은 그대로 지난다."""
    if current is not None and current.status == STATUS_RETIRED:
        target = merged_into(session, current.item_key)
        row = session.execute(select(BrainObject.name).where(BrainObject.item_key == target, BrainObject.superseded_at.is_(None))
                              ).first() if target else None
        raise BrainRetiredError(current.item_key, target, (row[0] if row else None) or None)
