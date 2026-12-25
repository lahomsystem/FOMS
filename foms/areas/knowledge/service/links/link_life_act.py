"""연결 다시 보기 정하기 — 그대로 두기 · 닫기."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Optional

from foms.areas.knowledge.service.inbox.review_rules import clamp_ms
from foms.areas.knowledge.service.items.constants import (
    LINK_CLOSE_ACTION,
    LINK_KEEP_ACTION,
    LINK_RECHECK_ANSWERS,
    OP_LINK_ADD,
    OP_LINK_REMOVE,
)
from foms.areas.knowledge.service.items.errors import (
    BrainConflictError,
    BrainLinkKeepError,
    BrainOpenProposalError,
    BrainPermissionError,
    BrainShapeError,
    BrainTargetError,
)
from foms.areas.knowledge.service.items.scope import viewer_of
from foms.areas.knowledge.service.items.store import current_link, kst_day
from foms.areas.knowledge.service.links.link_life import DONE_CLOSE, DONE_KEEP, open_links, recheck_rows
from foms.areas.knowledge.service.links.merge_apply import link_values
from foms.areas.knowledge.service.propose.apply import apply_change
from foms.areas.knowledge.service.propose.proposals import Proposer, propose_link
from foms.services.datetime_kst import now_utc_naive

REASON_KEEP = "연결 다시 보기 — 그대로 두기"
REASON_CLOSE = "연결 다시 보기 — 닫기"
EVIDENCE_HEAD = "link_recheck:"


def _kept_values(link: Any, today: datetime.date) -> dict[str, Any]:
    """지금 연결 값 그대로 + payload 칸 확인 날(사본 자리 연결이 이미 쓰는 칸 이름)."""
    values = link_values(link)
    payload = copy.deepcopy(values.get("payload") or {})
    payload["checked_at"] = today.isoformat()
    values["payload"] = payload
    return values


def _locked_link(session: Any, kind: str, from_key: str, to_key: str) -> Any:
    """지금 연결을 잠가 읽는다 — 기다리는 사이 앞 세션이 새 판을 넣었으면 한 번 더 읽는다."""
    return current_link(session, kind, from_key, to_key, lock=True) or current_link(session, kind, from_key, to_key, lock=True)


def decide_link(session: Any, *, actor: Any, kind: str, from_key: str, to_key: str, version: Any, answer: str,
                view_ms: Any = None, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """다시 볼 연결 한 줄을 정한다(모듈 설명) — ``{"answer", "version", "release", "message"}``.

    Raises:
        BrainPermissionError: 관리자가 아니거나 볼 수 없는 연결(호출자가 404).
        BrainShapeError: 답이 그대로 두기 · 닫기가 아니다.
        BrainTargetError: 다시 볼 줄이 아니다 · 은퇴 줄을 그대로 두려 했다.
        BrainConflictError: 화면의 연결 판이 지금 판과 다르다.
        BrainOpenProposalError: 그 연결에 열린 제안이 있다.
        BrainLinkKeepError: 지금 규칙으로는 그대로 둘 수 없다(닫아야 한다).
    """
    now = now or now_utc_naive()
    viewer = viewer_of(actor)
    if not viewer.is_admin or viewer.user_id is None:
        raise BrainPermissionError("연결 다시 보기는 사장님(ADMIN)만 한다")
    if answer not in LINK_RECHECK_ANSWERS:
        raise BrainShapeError([f"answer: {' / '.join(LINK_RECHECK_ANSWERS)} 가운데 하나여야 한다"])
    today = kst_day(now)
    link = _locked_link(session, kind, from_key, to_key)
    if link is None or link.version != version:
        raise BrainConflictError(link.version if link is not None else None)
    rows = recheck_rows(session, viewer, today=today, only=(kind, from_key, to_key))
    if not rows:
        raise BrainTargetError("다시 볼 연결이 아니다")
    row = rows[0]
    if answer == "keep" and row["close_only"]:
        raise BrainTargetError("은퇴한 지식의 연결은 닫기만 한다")
    if open_links(session, [(kind, from_key, to_key)]):
        raise BrainOpenProposalError("그 연결에 열린 제안이 있다 — 제안함에서 먼저 결정한다")
    ms = clamp_ms(view_ms)
    detail = {"recheck": 1, "link": 1, **({"ms": ms} if ms is not None else {})}
    action = LINK_KEEP_ACTION if answer == "keep" else LINK_CLOSE_ACTION
    common = {"kind": kind, "from_key": from_key, "to_key": to_key, "proposer": Proposer.user(viewer.user_id),
              "base_version": link.version, "evidence": [f"{EVIDENCE_HEAD}{row['reason']}"], "now": now,
              "action": action, "allow_rejected": True}  # 관리자가 지금 정한다 — 앞 거절에 막히지 않는다
    try:
        with session.begin_nested():  # 제안 줄도 같이 되돌린다(막히면 열린 제안이 남지 않게)
            if answer == "keep":
                made = propose_link(session, op=OP_LINK_ADD, reason=REASON_KEEP, values=_kept_values(link, today),
                                    **common)
            else:
                made = propose_link(session, op=OP_LINK_REMOVE, reason=REASON_CLOSE, **common)
            result = apply_change(session, made.id, actor=actor, now=now, detail=detail, action=action)
    except (BrainTargetError, BrainShapeError) as exc:
        if answer == "close" or isinstance(exc, BrainOpenProposalError):
            raise
        raise BrainLinkKeepError("지금 규칙으로 둘 수 없는 연결이다 — 닫는다") from None
    return {"answer": answer, "version": result.version, "release": result.release_no,
            "message": DONE_KEEP if answer == "keep" else DONE_CLOSE}
