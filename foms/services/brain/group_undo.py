"""제안함 묶음 승인 되돌리기 — 묶음으로 한꺼번에 승인한 연결 줄을 도로 빼고 그 제안을 다시 연다(설계 글 2026-12-08 일 3 '묶음').

:func:`.group_decide.decide_group` 은 승인한 줄의 감사 줄(``BRAIN_APPLY``)에 묶음 번호(``group``)를 남긴다. 이 모듈은 그 줄로 묶음의
승인 줄만 찾아 되돌린다 — 거절한 줄은 건드리지 않는다(거절은 :func:`.decide.reopen_decision` 으로 줄마다 되돌린다).

- 되돌리는 사람은 그 묶음을 승인한 사람이거나 사장님(ADMIN). 시간은 기존 길과 같은 :data:`.decide.REOPEN_WINDOW`(하루).
- 줄마다 저장점을 따로 연다. 한 줄이 막혀도(그 뒤에 연결이 또 바뀜 · 하루가 지남 · 볼 수 없음) 나머지는 그대로 가고, 막힌 줄은
  서비스 오류 코드와 함께 ``blocked`` 로 돌려준다.
- 한 줄의 되돌리기 = 연결 빼기 제안(사람 제안, 이름 :data:`UNDO_ACTION`) → 반영 동작 → 승인했던 제안을 다시 열린 상태로.
  정본(연결)은 반영 동작 한 곳으로만 바뀐다. 다시 열린 제안은 승인 대기에 다시 나타나 다시 승인할 수 있다.

커밋은 호출자 몫이다.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange
from foms.services.brain.apply import apply_change
from foms.services.brain.constants import CHANGE_APPLIED, CHANGE_OPEN, OP_LINK_ADD, OP_LINK_REMOVE
from foms.services.brain.decide import REOPEN_WINDOW, _locked
from foms.services.brain.errors import BrainError, BrainPermissionError, BrainShapeError, BrainTargetError
from foms.services.brain.proposals import Proposer, propose_link
from foms.services.brain.reject_notes import drop_decision
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog

__all__ = ["REASON_UNDO", "UNDO_ACTION", "undo_group"]

#: 되돌리며 만드는 연결 빼기 제안의 이름(``decided_action``) · 사유.
UNDO_ACTION = "group_undo"
REASON_UNDO = "묶음 승인 되돌리기 — 그 묶음으로 넣은 연결을 뺌"
#: 감사 줄의 시각과 제안의 결정 시각이 같은 결정인지 볼 때 허용하는 어긋남(같은 호출에서 적으므로 사실상 같다).
_SAME_MOMENT = datetime.timedelta(seconds=1)


def _approved_rows(session: Any, group: str, now: datetime.datetime) -> list[Any]:
    """묶음 번호가 적힌 승인 감사 줄 — 하루 안의 것만, 제안마다 가장 늦은 한 줄."""
    rows = session.execute(select(SecurityLog.user_id, SecurityLog.target_id, SecurityLog.timestamp, SecurityLog.detail).where(
        SecurityLog.action == "BRAIN_APPLY", SecurityLog.target_type == "brain_change",
        SecurityLog.timestamp >= now - REOPEN_WINDOW).order_by(SecurityLog.timestamp, SecurityLog.id)).all()
    latest = {row.target_id: row for row in rows if isinstance(row.detail, dict) and row.detail.get("group") == group}
    return sorted(latest.values(), key=lambda row: row.target_id)


def _undo_line(session: Any, actor: Any, row: Any, group: str, now: datetime.datetime) -> int:
    """승인 줄 하나를 되돌린다 — 뺀 연결의 빼기 제안 번호. 막히면 :class:`.errors.BrainError`(저장점 밖에서 받는다)."""
    change = _locked(session, row.target_id, actor)  # 권한 · 보기 범위는 결정과 같다
    if (change.status != CHANGE_APPLIED or change.op != OP_LINK_ADD or change.decided_by != row.user_id
            or change.decided_at is None or abs(change.decided_at - row.timestamp) > _SAME_MOMENT):
        raise BrainTargetError("이 묶음으로 승인한 상태가 아니다")
    if now - change.decided_at > REOPEN_WINDOW:
        raise BrainTargetError("승인한 지 하루가 지났다")
    link = current_link(session, change.link_kind, change.link_from, change.link_to)
    if link is None or link.change_id != change.id:
        raise BrainTargetError("그 뒤에 또 바뀐 연결이다 — 회사 지식에서 직접 뺀다")
    actor_id = int(viewer_of(actor).user_id or 0)
    made = propose_link(session, op=OP_LINK_REMOVE, kind=change.link_kind, from_key=change.link_from, to_key=change.link_to,
                        base_version=link.version, reason=REASON_UNDO, proposer=Proposer.user(actor_id), now=now,
                        action=UNDO_ACTION, allow_rejected=True)
    apply_change(session, made.id, actor=actor, now=now, action=UNDO_ACTION)  # 묶음 번호는 여기 안 단다(승인 줄 찾기에 섞인다)
    change.status = CHANGE_OPEN  # 승인 대기에 다시 올린다 — 승인했던 흔적(판 · 반영 차수 · 결정자)을 비운다
    change.decided_by = change.decided_at = change.decided_action = None
    change.result_version = change.release_no = None
    drop_decision(change)
    session.add(SecurityLog(user_id=actor_id, action="BRAIN_GROUP_UNDO", target_type="brain_change", target_id=change.id,
                            timestamp=now, message=f"BRAIN_GROUP_UNDO change={change.id} key={change.item_key} group={group}",
                            detail={"group": group, "removed_by": made.id}))
    session.flush()
    return int(made.id)


def undo_group(session: Any, actor: Any, group: Any, *, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """묶음 승인 되돌리기 — ``{"group", "undone", "blocked", "count"}``.

    ``undone`` 은 되돌린 줄 ``{"id", "removed_by"}``, ``blocked`` 는 막힌 줄 ``{"id", "code"}``(서비스 오류 코드), ``count`` 는 이
    묶음의 승인 줄 수. 거절한 줄은 세지 않고 건드리지 않는다.

    Raises:
        BrainShapeError(묶음 번호 꼴) · BrainTargetError(하루 안에 승인한 줄이 없음) · BrainPermissionError(승인한 사람도
        사장님도 아님 — 호출자가 404).
    """
    now = now or now_utc_naive()
    if not isinstance(group, str) or not group.strip() or len(group) > 64:
        raise BrainShapeError(["group: 묶음 번호여야 한다"])
    viewer = viewer_of(actor)
    if not viewer.internal or viewer.user_id is None:
        raise BrainPermissionError("묶음 되돌리기는 사내 로그인 사용자만 한다")
    rows = _approved_rows(session, group.strip(), now)
    if not rows:
        raise BrainTargetError("하루 안에 승인한 묶음이 아니다")
    if not viewer.is_admin and any(row.user_id != viewer.user_id for row in rows):
        raise BrainPermissionError("내가 승인한 묶음이 아니다")
    undone: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    for row in rows:
        try:
            with session.begin_nested():
                removed = _undo_line(session, actor, row, group.strip(), now)
            undone.append({"id": int(row.target_id), "removed_by": removed})
        except BrainError as exc:
            blocked.append({"id": int(row.target_id), "code": exc.code})
    return {"group": group.strip(), "undone": undone, "blocked": blocked, "count": len(rows)}
