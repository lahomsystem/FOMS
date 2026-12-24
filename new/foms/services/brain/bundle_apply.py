"""묶음 · 결정 기록 카드 반영 · 되돌리기(설계 글 ``docs/specs/2026-11-29-brain-cq-ruler_SPEC.md`` 3단계 2 · 5 — 합치기
:mod:`.merge_apply` 와 같은 꼴).

**반영**(:func:`run_bundle`) — 반영 동작(:func:`.apply.apply_change`)이 고르는 곳에서 부른다(액션 :data:`.constants.BUNDLE_ACTIONS`).
그 반영 동작의 **저장점 하나 안에서**: 권한(사장님만) → 이을 것을 다시 셈(:func:`.bundle_plan.bundle_plan` — 카드에 보인 것과 같은
함수) → 새 항목 만들기 → 이을 것마다 사람 연결 제안(액션 :data:`LINK_ACTION` · 근거 ``bundle_of:<카드 번호>``) → 곧바로 반영(닫은
액션 :data:`CHILD_ACTION`). 연결마다 반영 동작이 지금 규칙(허용 짝 · 고리 · 맞서는 짝 · 개수)을 한 번 더 본다 — 하나라도 막히면
모두 되돌아가고 카드는 열린 채 남는다. 못 잇는 것은 손대지 않는다.

**되돌리기**(:func:`undo_bundle`) — 사장님만. 만든 항목 지우기 한 번(지우기가 닿은 연결 — 이 카드의 자식 연결 — 을 함께 닫는다).
그 뒤에 항목이 또 바뀌었거나, 이 카드가 넣지 않은 연결이 그 항목에 닿았거나, 자식 연결이 바뀌었으면 통째로 막는다. 카드 줄은
:data:`UNDONE` 으로 남긴다. 이 모듈은 반영 동작 모듈을 불러오지 않는다(부르는 쪽이 ``host`` 로 넘긴다). 커밋은 호출자 몫이다.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import or_, select

from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain.bundle_plan import BUNDLE_OF, bundle_plan
from foms.services.brain.constants import BUNDLE_ACTIONS, CHANGE_APPLIED, OP_LINK_ADD
from foms.services.brain.errors import BrainPermissionError, BrainTargetError
from foms.services.brain.proposals import Proposer, after_values, propose_delete, propose_link
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link, current_object, is_current, kst_day
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog

__all__ = ["CHILD_ACTION", "LINK_ACTION", "UNDONE", "UNDO_ACTION", "children", "run_bundle", "undo_bundle", "undoable"]

#: 자식 연결 제안을 만든 · 닫은 액션 이름 · 되돌리기 이름 · 되돌린 카드에 남기는 이름(:mod:`.actions`).
LINK_ACTION, CHILD_ACTION = "bundle_link", "bundle"
UNDO_ACTION, UNDONE = "bundle_undo", "bundle_undone"
REASON, REASON_UNDO = "묶음 · 결정 기록 카드 승인 — 새 항목에 잇기", "묶음 · 결정 기록 카드 되돌리기 — 만든 항목 지우기"
UNDO_REF = "bundle_undo:"
CHANGED_AFTER = "그 뒤에 또 바뀐 지식이다 — 회사 지식에서 직접 고친다"


def run_bundle(session: Any, change: BrainChange, actor: Any, *, now: datetime.datetime, as_import: bool,
               auto: Any, host: Any) -> tuple[int, Optional[int], int]:
    """묶음 · 결정 기록 카드 반영(모듈 설명) — ``_apply_object`` 와 같은 꼴 (사람 id, 새 판, 판 번호).

    Raises:
        BrainPermissionError · 반영 동작(만들기 · 자식 연결)의 오류.
    """
    if as_import or auto is not None:
        raise BrainPermissionError("묶음 · 결정 기록은 사장님이 승인해서만 넣는다 — 옮기기 · 바로 반영은 받지 않는다")
    seen = [after_values(change.fields).get("visibility")]
    actor_id = host.check_permission(actor, op=change.op, layer=change.layer, types=[change.item_type],
                                     visibilities=seen, merge=True)
    plan = bundle_plan(session, change, kst_day(now))  # 새 항목을 만들기 전에 센다(카드에 보인 셈과 같은 때)
    result = host._apply_object(session, change, actor, now=now, as_import=False)
    for kind, start in plan.links:
        made = propose_link(session, op=OP_LINK_ADD, kind=kind, from_key=start, to_key=change.item_key, reason=REASON,
                            proposer=Proposer.user(actor_id), evidence=[f"{BUNDLE_OF}{change.id}"], now=now,
                            action=LINK_ACTION, allow_rejected=True)
        host.apply_change(session, made.id, actor=actor, now=now, action=CHILD_ACTION)
    return result


def children(session: Any, card: BrainChange) -> list[BrainChange]:
    """그 카드가 넣은 자식 연결 제안(같은 결정 시각 · 닫은 액션 ``bundle`` · 근거 ``bundle_of:<번호>``) — 넣은 차례."""
    rows = session.execute(select(BrainChange).where(
        BrainChange.status == CHANGE_APPLIED, BrainChange.decided_at == card.decided_at,
        BrainChange.decided_action == CHILD_ACTION).order_by(BrainChange.id)).scalars().all()
    return [row for row in rows if f"{BUNDLE_OF}{card.id}" in (row.evidence or [])]


def _untouched(session: Any, card: BrainChange, kids: list[BrainChange]) -> Any:
    """만든 항목이 그대로고, 닿은 지금 연결이 모두 이 카드의 자식이며 자식 연결이 그대로인가 — 아니면 통째로 막는다. 지금 줄."""
    item = current_object(session, card.item_key)
    ok = item is not None and item.change_id == card.id
    mine = {kid.id for kid in kids}
    touching = session.execute(select(BrainLink.change_id).where(
        is_current(BrainLink), or_(BrainLink.from_key == card.item_key, BrainLink.to_key == card.item_key))).scalars()
    ok = ok and all(change_id in mine for change_id in touching)
    for kid in kids:
        link = current_link(session, kid.link_kind, kid.link_from, kid.link_to)
        ok = ok and link is not None and link.change_id == kid.id
    if not ok:
        raise BrainTargetError(CHANGED_AFTER)
    return item


def undoable(session: Any, key: str) -> bool:
    """``key`` 항목이 묶음 · 결정 기록 카드가 만든 것이고 그 카드를 지금 되돌릴 수 있나(밤 쓸기가 그런 묶음에 연결을 덧붙여 되돌리기를 막지 않게)."""
    item = current_object(session, key)
    card = session.get(BrainChange, item.change_id) if item is not None and item.change_id is not None else None
    if (card is None or card.status != CHANGE_APPLIED or card.action not in BUNDLE_ACTIONS
            or card.decided_action == UNDONE):
        return False
    try:
        _untouched(session, card, children(session, card))
    except BrainTargetError:
        return False
    return True


def undo_bundle(session: Any, change_id: Any, *, actor: Any, now: Optional[datetime.datetime] = None,
                host: Any) -> dict[str, Any]:
    """반영된 묶음 · 결정 기록 카드 하나를 되돌린다(사장님만 — 모듈 설명). ``{"change_id", "links"}``.

    Raises:
        BrainPermissionError · BrainTargetError(카드 아님 · 그 뒤 바뀜) · 지우기 반영의 오류.
    """
    now = now or now_utc_naive()
    viewer = viewer_of(actor)
    if not viewer.internal or viewer.user_id is None or not viewer.is_admin:
        raise BrainPermissionError("묶음 · 결정 기록 되돌리기는 사장님(ADMIN)만 한다")
    try:
        number = int(change_id)
    except (TypeError, ValueError):
        raise BrainTargetError("제안 번호가 아니다") from None
    card = session.execute(select(BrainChange).where(BrainChange.id == number).with_for_update()).scalar_one_or_none()
    if (card is None or card.status != CHANGE_APPLIED or card.action not in BUNDLE_ACTIONS
            or card.decided_action == UNDONE):
        raise BrainTargetError("되돌릴 묶음 · 결정 기록 카드가 아니다")
    kids = children(session, card)
    item = _untouched(session, card, kids)
    with session.begin_nested():
        made = propose_delete(session, key=card.item_key, base_version=item.version, reason=REASON_UNDO,
                              proposer=Proposer.user(viewer.user_id), evidence=[f"{UNDO_REF}{card.id}"], now=now,
                              action=UNDO_ACTION)
        host.apply_change(session, made.id, actor=actor, now=now, action=UNDO_ACTION)
    card.decided_action, card.decided_by = UNDONE, viewer.user_id
    session.add(SecurityLog(user_id=viewer.user_id, action="BRAIN_BUNDLE_UNDO", target_type="brain_change",
                            target_id=card.id, timestamp=now,
                            message=f"BRAIN_BUNDLE_UNDO change={card.id} key={card.item_key} links={len(kids)}",
                            detail={"links": len(kids)}))
    session.flush()
    return {"change_id": card.id, "links": len(kids)}
