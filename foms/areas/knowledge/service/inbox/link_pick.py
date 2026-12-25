"""⑥ 규칙 잇기 · 다시 보기 카드 고르기 한 번에 저장."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.knowledge.service.inbox.card_evidence import link_choices, pickable
from foms.areas.knowledge.service.inbox.decide import (
    PICK_OTHER_ACTION,
    _locked_open,
    _timing,
    apply_decision,
    expire_ai_proposals,
    reject_decision,
)
from foms.areas.knowledge.service.inbox.reject_notes import clean_line, keep_decision
from foms.areas.knowledge.service.items.constants import CHANGE_EXPIRED, OP_LINK_ADD, OP_LINK_REMOVE, RECHECK_ACTION
from foms.areas.knowledge.service.items.errors import BrainPermissionError, BrainShapeError
from foms.areas.knowledge.service.items.scope import viewer_of
from foms.areas.knowledge.service.items.store import current_object, kst_day
from foms.areas.knowledge.service.propose.apply import apply_change
from foms.areas.knowledge.service.propose.proposals import Proposer, propose_link
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog

__all__ = ["CHILD_ACTION", "LINK_PICKS", "PICKS", "RECHECK_KEEP", "RECHECK_PICKS", "pick"]
LINK_PICKS: tuple[str, ...] = ("this", "other", "both")
RECHECK_PICKS: tuple[str, ...] = ("keep", "drop", "other")
PICKS: tuple[str, ...] = ("this", "other", "both", "keep", "drop")

#: 다시 보기 '맞아요'로 닫은 카드의 결정 동작 · 고르기로 같이 넣은 연결의 액션 이름.
RECHECK_KEEP, CHILD_ACTION = "recheck_keep", "link_pick"
REASON_PICK = "사장님이 카드에서 고른 곳"


def _card(session: Any, change_id: Any, actor: Any, pick: str) -> Any:
    """잠근 열린 카드 — ⑥ 연결 더하기 · 다시 보기 카드 · 능력 질문 정리 ② 연결 카드(:func:`.card_evidence.pickable`)만, 고른 것이
    그 카드에 맞아야."""
    change = _locked_open(session, change_id, actor)
    recheck = change.action == RECHECK_ACTION
    if not pickable(change) or change.op != (OP_LINK_REMOVE if recheck else OP_LINK_ADD):
        raise BrainShapeError(["pick: 규칙 잇기 · 다시 보기 카드만 고른다"])
    if pick not in (RECHECK_PICKS if recheck else LINK_PICKS):
        raise BrainShapeError([f"pick: {' / '.join(RECHECK_PICKS if recheck else LINK_PICKS)} 가운데 하나여야 한다"])
    return change


def _chosen(session: Any, change: Any, to: Any, now: datetime.datetime) -> str:
    """고른 끝 — 카드에 보인 고를 곳(같은 함수로 다시 센 것) 안이어야 한다."""
    keys = {c["key"] for c in link_choices(session, change, current_object(session, change.link_from), kst_day(now))}
    if not isinstance(to, str) or to not in keys:
        raise BrainShapeError(["to: 카드에 보인 고를 곳이 아니다"])
    return to


def _add(session: Any, change: Any, to: str, actor: Any, now: datetime.datetime, when: Optional[str]) -> int:
    """고른 끝으로 사람 연결 제안 → 곧바로 반영(관리자가 그 카드에서 방금 정했다 — 앞 거절에 막히지 않는다)."""
    made = propose_link(session, op=OP_LINK_ADD, kind=change.link_kind, from_key=change.link_from, to_key=to,
                        reason=f"{REASON_PICK} — 제안 {change.id}", proposer=Proposer.user(int(viewer_of(actor).user_id)),
                        values={"payload": {"when": when}} if when else None, now=now, action=CHILD_ACTION,
                        allow_rejected=True)
    apply_change(session, made.id, actor=actor, now=now, action=CHILD_ACTION, detail={"pick_of": change.id})
    return int(made.id)


def _with_when(session: Any, change: Any, when: str) -> None:
    """'둘 다' 한 줄을 처음 제안의 연결 payload 칸에 얹는다(처음 값은 ``proposed`` — 고쳐 넣기와 같은 꼴)."""
    fields = copy.deepcopy(change.fields or {})
    entry = fields.get("payload") or {"before": None, "after": None}
    entry.setdefault("proposed", copy.deepcopy(entry.get("after")))
    entry["after"] = {**(entry.get("after") or {}), "when": when}
    fields["payload"] = entry
    change.fields = fields
    flag_modified(change, "fields")
    session.flush()  # 승인이 제안을 DB 에서 다시 읽는다(populate_existing)


def _keep(session: Any, change: Any, actor: Any, view_ms: Any, note: Optional[str], now: datetime.datetime) -> None:
    """다시 보기 '맞아요' — 연결은 그대로, 카드는 기간 끝남(결정한 사람 = 누른 관리자) + 감사 한 줄(숫자 · 코드만)."""
    actor_id = int(viewer_of(actor).user_id)
    change.status, change.decided_by, change.decided_at, change.decided_action = CHANGE_EXPIRED, actor_id, now, RECHECK_KEEP
    keep_decision(change, pick="keep", note=note)
    detail = {"action": RECHECK_KEEP, **_timing(change, view_ms, now, "keep", noted=note is not None)}
    session.add(SecurityLog(user_id=actor_id, action="BRAIN_KEEP", target_type="brain_change", target_id=change.id,
                            timestamp=now, message=f"BRAIN_KEEP change={change.id} op={change.op} key={change.item_key} "
                                                   + " ".join(f"{k}={v}" for k, v in detail.items()), detail=detail))
    session.flush()


def pick(session: Any, change_id: Any, *, actor: Any, pick: str, to: Any = None, when: Any = None, note: Any = None,
         base_version: Any = None, view_ms: Any = None, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """고르기 한 번(모듈 설명) — ``{"change_id", "pick", "added"?}``.

    Raises:
        BrainPermissionError(관리자 아님 · 볼 수 없음) · BrainShapeError(카드 · 고른 것 · 끝 · 한 줄 꼴) · BrainGateError(한 줄
        가림 · 한자) · BrainTargetError · BrainConflictError(연결이 그 뒤 바뀜) · 반영 동작의 오류.
    """
    now = now or now_utc_naive()
    if not viewer_of(actor).is_admin:
        raise BrainPermissionError("사장님(ADMIN)만 정한다 — 규칙 잇기 · 다시 보기")
    if pick not in PICKS:
        raise BrainShapeError([f"pick: {' / '.join(PICKS)} 가운데 하나여야 한다"])
    line, cond = clean_line(note, "note"), clean_line(when, "when") if pick == "both" else None
    expire_ai_proposals(session, now=now)
    added = None
    with session.begin_nested():
        change = _card(session, change_id, actor, pick)
        target = _chosen(session, change, to, now) if pick in ("other", "both") else None
        if change.action == RECHECK_ACTION and pick == "keep":
            _keep(session, change, actor, view_ms, line, now)
        elif change.action == RECHECK_ACTION:
            if line is None and pick == "drop":
                raise BrainShapeError(["note: 빼기는 왜 틀렸는지 한 줄을 꼭 적는다"])
            apply_decision(session, change.id, actor=actor, base_version=base_version, view_ms=view_ms, now=now,
                           pick=pick, noted=line is not None, via_pick=True)
            added = _add(session, change, target, actor, now, None) if target else None
            keep_decision(change, pick=pick, note=line, to=target)
        elif pick == "other":
            added = _add(session, change, target, actor, now, None)
            closed = reject_decision(session, change.id, actor=actor, code="other", view_ms=view_ms, now=now, note=line,
                                     pick="other")
            closed.decided_action = PICK_OTHER_ACTION
            keep_decision(closed, pick="other", note=line, to=target)
        else:
            if cond:
                _with_when(session, change, cond)
            apply_decision(session, change.id, actor=actor, base_version=base_version, view_ms=view_ms, now=now, pick=pick)
            if pick == "both":
                added = _add(session, change, target, actor, now, cond)
                keep_decision(change, pick="both", to=target, when=cond)
        session.flush()
    return {"change_id": int(change.id), "pick": pick, **({"added": added} if added else {})}
