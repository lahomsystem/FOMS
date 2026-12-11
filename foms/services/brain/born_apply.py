"""딸린 연결 반영 — 만들기 하나를 반영한 바로 뒤, 같은 저장점에서 딸린 연결을 넣는다(설계서 2026-12-11 born-links 5절 1단계).

:func:`run_born` 은 :func:`.apply.apply_change` 가 만들기 반영(:func:`.apply._apply_object`) 바로 뒤에 부른다.

1. **제 연결**: 방금 만든 항목의 근거 줄(``link:`` · ``link_to:`` — :mod:`.born_links`)마다 연결 더하기 제안을 만들어 곧바로 반영한다
   (묶음 카드 자식과 같은 길 — :func:`.bundle_apply.run_bundle`). 묶음 · 결정 기록 카드는 제 연결을 :mod:`.bundle_apply` 가
   넣으므로 여기서는 건너뛴다(겹쳐 넣지 않는다).
2. **기다리던 연결**: 이 항목이 늦게 생겨 아직 못 넣은 연결 — 최근 반영된 다른 만들기 제안의 줄이 이 키를 가리키는데 연결이 아직
   없으면 넣는다(:func:`.born_links.waiting`). 묶음 · 결정 기록 카드가 만든 항목은 이 훑기를 하지 않는다(그 카드가 제 연결을 넣는다 —
   상대를 묶음 카드로 만들어 못 넣은 줄은 밤 쓸기가 다시 넣는다).

이미 있는 연결은 건너뛴다(여러 번 돌려도 겹치지 않는다). 끝이 아직 없는 연결은 기다린다(실패가 아니다). 단 **꼭 있어야 하는 연결**
(:data:`.born_links.MANDATORY` — 제 줄만)의 끝이 아직 없으면 열린 만들기 제안이 있든 없든 이 만들기 승인을 막는다("이어질 대상을 먼저 승인").
꼭 있어야 하는 연결이 그 밖 까닭으로 못 들어가도 오류를 내 만들기를 저장점째 되돌린다(제안은 열린 채). 그 밖 연결이 못 들어가면
만들기는 두고 센다. 사람 없이 반영하는 길(:class:`.apply.AutoLearn`)에서 정한 종류 밖 · 막은 끝 유형은 직접 넣지 않고 열린 연결 카드로
남긴다(예외 하나: 옵션 → 묶음 ``broader`` — :func:`.born_links.group_broader`). 사람이 승인한 만들기는 줄을 그대로 넣는다(허용 짝 ·
연결 규칙은 반영이 그대로 본다) — 단 AI 가 붙인 줄(``@ai``)은 사람이 승인해도 사람 없는 길로 넣어 'AI 가 배운 것'에서 되돌릴 수 있고,
거기서 막히면 카드 없이 버린다.

**되살리지 않는다**(설계서 8절 1 · 2): 기다리던 줄과 밤 쓸기(``fresh=False``)는 같은 연결이 앞서 있었거나(닫힌 것 포함) 거절 · 되돌린
이력이 있으면 다시 넣지 않고(:func:`.born_links.revived`), 열린 같은 제안이 있으면 카드를 또 만들지 않는다. 커밋은 호출자 몫이다.
"""

from __future__ import annotations

import datetime
import logging
from dataclasses import dataclass
from typing import Any, Optional

from foms.persistence.brain.models import BrainChange
from foms.services.brain.born_links import (
    AI_PROPOSER, BORN_ACTION, BORN_CHILD, BORN_OF, BornLine, has_open_create, mandatory, parse, revived, waiting,
)
from foms.services.brain.constants import BUNDLE_ACTIONS, MERGE_ACTION, OP_CREATE, OP_LINK_ADD
from foms.services.brain.errors import BrainError, BrainPermissionError, BrainTargetError
from foms.services.brain.proposals import IMPORT_PROPOSER, Proposer, link_target_type, propose_link
from foms.services.brain.store import current_link, current_object

__all__ = ["Born", "run_born"]

_log = logging.getLogger(__name__)
REASON = "새 항목에 딸린 연결 — 만들기 제안이 함께 실은 연결"


@dataclass
class Born:
    """딸린 연결 반영 셈 — 넣음 · 기다림(끝이 아직 없음) · 카드로 남김 · 못 넣어 버림 · 이미 있음 · 되살리지 않고 건너뜀."""

    linked: int = 0
    waiting: int = 0
    cards: int = 0
    dropped: int = 0
    existed: int = 0
    skipped: int = 0

    def detail(self) -> dict[str, int]:
        """감사 줄에 더할 0 아닌 셈(짧은 이름)."""
        names = {"born": self.linked, "born_wait": self.waiting, "born_card": self.cards,
                 "born_drop": self.dropped, "born_has": self.existed, "born_skip": self.skipped}
        return {name: count for name, count in names.items() if count}


def _put(session: Any, owner: BrainChange, line: BornLine, start: str, end: str, *, must: bool, actor: Any,
         actor_id: int, now: datetime.datetime, auto: Any, host: Any, born: Born, fresh: bool) -> None:
    """연결 하나(시작 → 끝)를 제안하고 반영한다(모듈 설명). ``must`` 인 연결이 못 들어가면 오류를 그대로 낸다.

    ``fresh`` 는 방금 반영한 만들기의 제 줄(그 승인이 곧 이 연결의 승인이다)이다 — 아니면(기다리던 줄 · 밤 쓸기) 앞서 있었거나 거절 ·
    되돌린 이력이 있는 연결은 되살리지 않는다. 사람 없는 길에서 카드로 남기게 될 때 열린 같은 제안이 이미 있으면 또 만들지 않는다."""
    if current_object(session, start) is None or link_target_type(session, end) is None:
        if must and fresh:  # 꼭 있어야 하는 연결의 끝이 지금 없으면 열린 카드가 있든 없든 막는다(대상 카드가 거절돼도 외톨이가 안 남게)
            if has_open_create(session, end):  # 이어질 대상이 아직 승인 전이다 — 그것부터
                raise BrainTargetError(f"이어질 대상('{end}')을 먼저 승인해 주세요")
            if not line.ai:  # AI 가 붙인 줄은 아래에서 꼭 있어야 하는 연결로 안 친다(막히면 버린다)
                raise BrainTargetError(f"이어질 대상('{end}')이 지금 없습니다. 먼저 만들어 승인해 주세요")
        born.waiting += 1  # 끝이 아직 없다 — 그 항목을 만들 때 :func:`.born_links.waiting` 이 넣는다
        return
    if current_link(session, line.kind, start, end) is not None:
        born.existed += 1
        return
    past = revived(session, line.kind, start, end)
    if past is not None and (not fresh or (past == "open" and auto is not None)):
        born.skipped += 1
        return
    ai = line.ai  # AI 가 붙인 줄 — 사람이 승인한 만들기여도 사람 없는 길로(막히면 카드 없이 버린다)
    walker = auto if auto is not None else host.AutoLearn(actor_id) if ai else None
    # 사람 없는 길은 만든 이 이름 그대로(그 길을 받는 제안한 이) · 관문(글 · 근거 · 평가)은 만들기 때 이미 지났다 — 에이전트 표시를 끈다
    proposer = Proposer(AI_PROPOSER if ai else owner.proposed_by) if walker is not None else Proposer.user(actor_id)
    must = must and not ai
    try:
        made = propose_link(session, op=OP_LINK_ADD, kind=line.kind, from_key=start, to_key=end, reason=REASON,
                            proposer=proposer, evidence=[f"{BORN_OF}{owner.id}"], now=now, action=BORN_ACTION,
                            allow_rejected=walker is None and fresh)
    except BrainError:
        if must:
            raise
        born.dropped += 1
        return
    try:
        with session.begin_nested():
            host.apply_change(session, made.id, actor=actor, now=now, action=BORN_CHILD, auto=walker)
    except BrainPermissionError:
        if must:
            raise
        if ai:  # AI 줄은 사람이 안 본 줄이다 — 막히면 카드로 남기지 않고 버린다
            session.delete(made)
            session.flush()
            born.dropped += 1
        else:
            born.cards += 1  # 사람이 볼 열린 연결 카드로 남긴다
    except BrainError:
        if must:
            raise
        session.delete(made)  # 같은 까닭으로 다시 못 들어갈 제안은 남기지 않는다
        session.flush()
        born.dropped += 1
    else:
        born.linked += 1


def run_born(session: Any, change: BrainChange, actor: Any, *, actor_id: int, now: datetime.datetime,
             as_import: bool, auto: Any, host: Any, fresh: bool = True) -> Born:
    """방금 반영한 만들기 제안 ``change`` 의 딸린 연결을 넣는다(모듈 설명). ``host`` 는 :mod:`.apply`(고리 끊기).
    ``fresh`` 는 방금 승인한 만들기다(밤 쓸기가 다시 돌릴 때는 ``False`` — 제 줄도 되살리지 않는다).

    Raises:
        BrainError · 꼭 있어야 하는 연결이 못 들어갔을 때(부르는 저장점이 만들기도 되돌린다)."""
    born = Born()
    # 옮기기 · 계획 스크립트(import) 만들기도 딸린 줄을 넣는다 — 승인 뒤 스크립트를 다시 돌리지 않게(설계서 2026-12-11 차례 2)
    if change.op != OP_CREATE or change.action == MERGE_ACTION or change.rollback_of_version is not None:
        return born
    if change.action in BUNDLE_ACTIONS:  # 묶음 · 결정 기록 카드는 제 연결을 :mod:`.bundle_apply` 가 넣는다 — 기다리던 줄도 훑지 않는다
        return born
    key = change.item_key
    for line in parse(change.evidence):
        start, end = line.ends(key)
        _put(session, change, line, start, end, must=mandatory(change.item_type, line.kind, line.direction),
             actor=actor, actor_id=actor_id, now=now, auto=auto, host=host, born=born, fresh=fresh)
    for other, line in waiting(session, key, now):
        start, end = line.ends(other.item_key)
        _put(session, other, line, start, end, must=False, actor=actor, actor_id=actor_id, now=now, auto=auto,
             host=host, born=born, fresh=False)
    if born.dropped or born.cards:
        _log.info("딸린 연결: key=%s 넣음=%s 카드=%s 버림=%s", key, born.linked, born.cards, born.dropped)
    return born
