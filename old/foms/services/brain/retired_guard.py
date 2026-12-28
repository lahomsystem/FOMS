"""은퇴한 항목 막이 — 은퇴(AI 에게 안 닿는) 항목에는 글 고침 · 연결 더하기 제안을 받지 않는다.

- 대상 항목의 지금 줄(``superseded_at`` 없음)이 ``retired`` 면 :class:`.errors.BrainRetiredError`. 합쳐서 은퇴한 항목이면 합친 곳
  키를 말에 싣는다 — 은퇴 변경의 까닭 글 '<키> 에 합침'에서 뽑고, 없으면 합치기 카드 자식 제안의 근거(``merge_of:<카드 번호>``)가
  가리키는 카드의 남긴 항목 키를 쓴다. 둘 다 모르면 기본 말.
- 되살리는 길(판 되돌리기 — ``rollback_of`` 가 있는 제안 · 합치기 되돌리기), 문서 옮기기(``import``)와 연결 끊기(``link_remove``)는 막지 않는다.
  이 막이는 :func:`.proposals.propose_update` · :func:`.proposals.propose_link` 안에서 불리므로 사람 화면 · 자동 학습 · 계획
  실행기가 같은 길로 막힌다.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.brain.constants import CHANGE_APPLIED, KEY_RE, OP_RETIRE, STATUS_RETIRED
from foms.services.brain.errors import BrainRetiredError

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
