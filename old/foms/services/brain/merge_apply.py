"""합치기 카드 반영 · 되돌리기(설계 글 ``docs/specs/2026-11-29-brain-merge-card_SPEC.md`` 2절 · 6절).

**반영**(:func:`run_merge`) — 반영 동작(:func:`.apply.apply_change`)이 고르는 곳에서 부른다(합치기 카드 = 액션 이름
:data:`.constants.MERGE_ACTION`). 그 반영 동작의 **저장점 하나 안에서**: 권한(사장님만) → 남길 지식 + 은퇴할 지식을 키 이름 차례로
잠그고 판 확인 → 다시 보는 막기(:func:`.merge_plan.merge_problems` · 남길 글의 숫자) → 은퇴(자식 제안 → 곧바로 반영) → 연결
옮기기(:func:`.merge_plan.plan_moves` 차례 그대로 — 빼기 → 더하기) → 남길 지식 고침. 하나라도 막히면 모두 되돌아가고 카드는
열린 채 남는다. 남길 지식을 마지막에 쓰는 까닭: 지식 문서 다시 쓰기가 '이 반영 밖 차이'를 막아서, 반영마다 그 몫만 달라야 한다.

**되돌리기**(:func:`undo_merge`) — 사장님만. 한 저장점에서 더한 연결 빼기 → 뺀 연결 다시 더하기(닫힌 판 값 그대로) → 은퇴한
지식 · 남길 지식을 앞 판으로. 그 뒤에 또 바뀐 지식 · 연결이 있으면 통째로 막는다. 카드 줄은 ``merge_undone`` 으로 남긴다.

이 모듈은 반영 동작 모듈을 불러오지 않는다 — 부르는 쪽이 그 모듈(``host``)을 넘긴다(늦은 import 없이 고리를 끊는 꼴 —
:mod:`foms.services.cs_agent.handoff_learning` 의 ``_SELF`` 와 같다). 자식 제안은 모두 사람 제안(``user:<사장님>``)이고 근거에
``merge_of:<카드 번호>`` 를 단다 — 새 칸 없이 한 묶음으로 찾는다(같은 결정 시각 · 닫은 액션 :data:`CHILD_ACTION`).
커밋은 호출자 몫이다.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain.constants import (
    CHANGE_APPLIED, MERGE_ACTION, OP_LINK_ADD, OP_LINK_REMOVE, OP_RETIRE,
)
from foms.services.brain.errors import (
    BrainConflictError, BrainGateError, BrainMergeBlockedError, BrainPermissionError, BrainTargetError,
)
from foms.services.brain.merge_plan import MERGE_OF, MOVE, STAY, merge_problems, numbers_ok, plan_moves, retire_refs
from foms.services.brain.proposals import Proposer, after_values, propose_link, propose_retire, propose_rollback
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import LINK_FIELDS, current_link, current_object, kst_day, object_version, values_of
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog

#: 자식 제안을 닫은 액션 이름 · 만든 액션 이름 · 되돌리기 이름 · 되돌린 카드에 남기는 이름(:mod:`.actions`).
CHILD_ACTION, RETIRE_ACTION, LINK_ACTION = "merge", "merge_retire", "merge_link"
UNDO_ACTION, UNDONE = "merge_undo", "merge_undone"
REASON, REASON_UNDO = "합치기 카드 승인 — 은퇴 · 연결 옮기기", "합치기 되돌리기 — 앞 모습으로"
UNDO_REF = "merge_undo:"
CHANGED_AFTER = "그 뒤에 또 바뀐 지식이다 — 회사 지식에서 직접 고친다"


def link_values(link: Any) -> dict[str, Any]:
    """연결 줄의 값 칸(빈 칸 뺌 — 옮기기 · 다시 더하기는 값 그대로)."""
    return {name: value for name, value in values_of(link, LINK_FIELDS).items() if value is not None}


def _child(session: Any, host: Any, made: BrainChange, actor: Any, now: datetime.datetime, action: str) -> None:
    """자식 제안 하나를 곧바로 반영 동작으로 넣는다(판 줄 · 하루 판 · 감사 줄 · 지식 문서 다시 쓰기 · 기준 판 바뀜 그대로)."""
    host.apply_change(session, made.id, actor=actor, now=now, action=action)


def run_merge(session: Any, change: BrainChange, actor: Any, *, now: datetime.datetime, as_import: bool,
              auto: Any, host: Any) -> tuple[int, Optional[int], int]:
    """합치기 카드 반영(모듈 설명) — ``_apply_object`` 와 같은 꼴 (사람 id, 남길 지식 새 판, 판 번호).

    Raises:
        BrainPermissionError · BrainConflictError · BrainMergeBlockedError · BrainGateError(숫자) · 자식 반영의 오류.
    """
    if as_import or auto is not None:
        raise BrainPermissionError("합치기는 사장님이 승인해서만 넣는다 — 옮기기 · 바로 반영은 받지 않는다")
    refs = retire_refs(change.evidence)
    locked = {key: host._locked_current(session, key) for key in sorted({change.item_key, *(k for k, _v in refs)})}
    keep, retired = locked[change.item_key], [locked[key] for key, _v in refs]
    seen = [row.visibility for row in locked.values() if row is not None]
    actor_id = host.check_permission(actor, op=change.op, layer=change.layer, types=[change.item_type],
                                     visibilities=seen, merge=True)
    for row, version in [(keep, change.base_version), *((locked[key], v) for key, v in refs)]:
        if row is None or row.version != version:
            raise BrainConflictError(row.version if row is not None else None)
    codes = merge_problems(keep, retired)
    if codes:
        raise BrainMergeBlockedError(codes)
    if not numbers_ok(after_values(change.fields).get("text", keep.text), [keep, *retired]):
        raise BrainGateError(["numbers"])  # 고쳐서 승인으로 들어온 새 숫자(4절 6)
    common = {"reason": REASON, "proposer": Proposer.user(actor_id), "evidence": [f"{MERGE_OF}{change.id}"],
              "now": now, "allow_rejected": True}
    for row in retired:
        made = propose_retire(session, key=row.item_key, base_version=row.version, action=RETIRE_ACTION, **common)
        _child(session, host, made, actor, now, CHILD_ACTION)
    for move in plan_moves(session, keep, retired, kst_day(now)):
        if move.verdict == STAY:
            continue
        link = move.link
        made = propose_link(session, op=OP_LINK_REMOVE, kind=link.kind, from_key=link.from_key, to_key=link.to_key,
                            base_version=link.version, action=LINK_ACTION, **common)
        _child(session, host, made, actor, now, CHILD_ACTION)
        if move.verdict == MOVE:
            kind, start, end = move.new
            made = propose_link(session, op=OP_LINK_ADD, kind=kind, from_key=start, to_key=end,
                                values=link_values(link), action=LINK_ACTION, **common)
            _child(session, host, made, actor, now, CHILD_ACTION)
    return host._apply_object(session, change, actor, now=now, as_import=False)


# ── 되돌리기 ─────────────────────────────────────────────────────────────
def children(session: Any, card: BrainChange) -> list[BrainChange]:
    """그 카드가 넣은 자식 제안(같은 결정 시각 · 닫은 액션 ``merge`` · 근거 ``merge_of:<번호>``) — 넣은 차례."""
    rows = session.execute(select(BrainChange).where(
        BrainChange.status == CHANGE_APPLIED, BrainChange.decided_at == card.decided_at,
        BrainChange.decided_action == CHILD_ACTION).order_by(BrainChange.id)).scalars().all()
    return [row for row in rows if f"{MERGE_OF}{card.id}" in (row.evidence or [])]


def _untouched(session: Any, card: BrainChange, kids: list[BrainChange]) -> None:
    """남길 지식 · 은퇴한 지식 · 더한 연결이 그 뒤 또 바뀌었거나 뺀 연결이 다시 생겼으면 통째로 막는다."""
    now_keep = current_object(session, card.item_key)
    ok = now_keep is not None and now_keep.change_id == card.id
    for kid in kids:
        if kid.op == OP_RETIRE:
            row = current_object(session, kid.item_key)
            ok = ok and row is not None and row.change_id == kid.id
        elif kid.op in (OP_LINK_ADD, OP_LINK_REMOVE):
            link = current_link(session, kid.link_kind, kid.link_from, kid.link_to)
            ok = ok and ((link is not None and link.change_id == kid.id) if kid.op == OP_LINK_ADD else link is None)
    if not ok:
        raise BrainTargetError(CHANGED_AFTER)


def _closed_link(session: Any, kid: BrainChange) -> Optional[BrainLink]:
    """뺀 연결의 닫힌 판 줄(뺀 제안의 기준 판)."""
    return session.execute(select(BrainLink).where(
        BrainLink.kind == kid.link_kind, BrainLink.from_key == kid.link_from, BrainLink.to_key == kid.link_to,
        BrainLink.version == kid.base_version)).scalar_one_or_none()


def _undo_steps(session: Any, host: Any, card: BrainChange, kids: list[BrainChange], actor: Any,
                common: dict[str, Any], now: datetime.datetime) -> int:
    """되돌리기 차례(모듈 설명) — 넣은 수."""
    steps = 0
    for kid in (k for k in kids if k.op == OP_LINK_ADD):
        link = current_link(session, kid.link_kind, kid.link_from, kid.link_to)
        made = propose_link(session, op=OP_LINK_REMOVE, kind=kid.link_kind, from_key=kid.link_from,
                            to_key=kid.link_to, base_version=link.version, allow_rejected=True, **common)
        _child(session, host, made, actor, now, UNDO_ACTION)
        steps += 1
    for kid in (k for k in kids if k.op == OP_LINK_REMOVE):
        row = _closed_link(session, kid)
        if row is None:
            raise BrainTargetError(CHANGED_AFTER)
        made = propose_link(session, op=OP_LINK_ADD, kind=row.kind, from_key=row.from_key, to_key=row.to_key,
                            values=link_values(row), allow_rejected=True, allow_retired=True, **common)
        _child(session, host, made, actor, now, UNDO_ACTION)
        steps += 1
    targets = [(kid.item_key, kid.base_version) for kid in kids if kid.op == OP_RETIRE]
    for key, version in [*targets, (card.item_key, card.base_version)]:
        made = _rollback(session, key, int(version), common)
        if made is not None:
            _child(session, host, made, actor, now, UNDO_ACTION)
            steps += 1
    return steps


def _rollback(session: Any, key: str, version: int, common: dict[str, Any]) -> Optional[BrainChange]:
    """그 지식을 앞 판 값으로 되돌리는 제안 — 앞 판과 지금 값이 같으면 ``None``(바꿀 칸이 없다)."""
    current, old = current_object(session, key), object_version(session, key, version)
    if current is None or old is None:
        raise BrainTargetError(CHANGED_AFTER)
    if values_of(old) == values_of(current):
        return None
    return propose_rollback(session, key=key, to_version=version, reason=common["reason"],
                            proposer=common["proposer"], now=common["now"], action=UNDO_ACTION)


def undo_merge(session: Any, change_id: Any, *, actor: Any, now: Optional[datetime.datetime] = None,
               host: Any) -> dict[str, Any]:
    """반영된 합치기 카드 하나를 한 묶음으로 되돌린다(사장님만 — 모듈 설명). ``{"change_id", "steps"}``.

    Raises:
        BrainPermissionError · BrainTargetError(카드 아님 · 그 뒤 바뀜) · 자식 반영의 오류.
    """
    now = now or now_utc_naive()
    viewer = viewer_of(actor)
    if not viewer.internal or viewer.user_id is None or not viewer.is_admin:
        raise BrainPermissionError("합치기 되돌리기는 사장님(ADMIN)만 한다")
    try:
        number = int(change_id)
    except (TypeError, ValueError):
        raise BrainTargetError("제안 번호가 아니다") from None
    card = session.execute(select(BrainChange).where(BrainChange.id == number).with_for_update()).scalar_one_or_none()
    if (card is None or card.status != CHANGE_APPLIED or card.action != MERGE_ACTION
            or card.decided_action == UNDONE):
        raise BrainTargetError("되돌릴 합치기 카드가 아니다")
    kids = children(session, card)
    _untouched(session, card, kids)
    common = {"reason": REASON_UNDO, "proposer": Proposer.user(viewer.user_id), "now": now,
              "evidence": [f"{UNDO_REF}{card.id}"], "action": UNDO_ACTION}
    with session.begin_nested():
        steps = _undo_steps(session, host, card, kids, actor, common, now)
    card.decided_action, card.decided_by = UNDONE, viewer.user_id
    session.add(SecurityLog(user_id=viewer.user_id, action="BRAIN_MERGE_UNDO", target_type="brain_change",
                            target_id=card.id, timestamp=now,
                            message=f"BRAIN_MERGE_UNDO change={card.id} key={card.item_key} steps={steps}",
                            detail={"steps": steps, "children": len(kids)}))
    session.flush()
    return {"change_id": card.id, "steps": steps}
