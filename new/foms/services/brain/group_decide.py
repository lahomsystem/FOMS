"""제안함 묶음 결정 — 묶음 한 번에 '맞습니다' 승인하고, 틀린 줄만 거절한다(설계 글 2026-12-08 일 3 '묶음').

화면이 보낸 카드 번호들이 **서버가 다시 센 묶음 하나 안에** 있어야 한다(:func:`.inbox_groups.build_groups` 와 같은 함수 — 화면이 묶음을
꾸며 보낼 수 없다). 아니면 :class:`.errors.BrainGroupError`(422). 줄마다 저장점을 따로 열어, 한 줄이 막혀도 나머지는 그대로 간다.

- 틀림 표시가 없는 줄 → 기존 승인 길(:func:`.decide.apply_decision`) — 권한 · 보기 범위 · 기준 판 · 반영 동작을 줄마다 다시 본다.
- 틀림 표시가 있는 줄 → 기존 거절 길(:func:`.decide.reject_decision`), 까닭 칩 ``other`` · 한 줄 :data:`WRONG_NOTE`.
- 묶음 보는 시간은 줄 수로 나눠(``ms_share``) 줄마다 감사 줄에 남긴다 — 한꺼번에 승인과 같은 방식. 감사 줄의 ``group`` 칸에 묶음 번호를
  남겨 어느 묶음에서 나온 결정인지 찾는다. 되돌리기: 승인한 줄은 :func:`.group_undo.undo_group` 이 그 묶음 번호로 찾아 하루 안에 되돌리고, 거절한 줄은
  :func:`.decide.reopen_decision` 으로 줄마다 되돌린다.

커밋은 호출자 몫이다.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange
from foms.services.brain.decide import _locked, apply_decision, reject_decision
from foms.services.brain.errors import BrainError, BrainGroupError, BrainShapeError
from foms.services.brain.inbox import inbox
from foms.services.brain.inbox_groups import GROUP_MAX
from foms.services.brain.review_rules import clamp_ms, confirm_value
from foms.services.brain.scope import viewer_of
from foms.services.datetime_kst import now_utc_naive

__all__ = ["WRONG_NOTE", "decide_group"]

#: 묶음에서 틀리다고 표시한 줄의 거절 한 줄.
WRONG_NOTE = "묶음에서 틀림 표시"


def _int_list(value: Any, name: str) -> list[int]:
    if not isinstance(value, (list, tuple)) or not all(isinstance(i, int) and not isinstance(i, bool) for i in value):
        raise BrainShapeError([f"{name}: 제안 번호 목록이어야 한다"])
    return list(dict.fromkeys(value))


def _find_group(session: Any, actor: Any, ids: list[int], now: datetime.datetime) -> dict[str, Any]:
    """서버가 다시 센 묶음 가운데 ``ids`` 를 모두 품은 것 — 없으면 422."""
    groups = inbox(session, viewer_of(actor), now=now).get("groups") or []
    for group in groups:
        if set(ids) <= set(group["ids"]):
            return group
    raise BrainGroupError("한 묶음 안의 카드가 아니다")


def decide_group(session: Any, actor: Any, ids: Any, wrong: Any = None, seen_ms: Any = None, *,
                 now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """묶음 결정 — ``{"group", "applied", "rejected", "failed", "count"}``.

    ``applied`` 는 ``{"id", "version", "release"}``, ``rejected`` 는 ``{"id", "code"}``, ``failed`` 는 막힌 줄 ``{"id", "code"}``
    (서비스 오류 코드). ``ids`` 는 묶음 한 개 안의 카드 번호(묶음 전체가 아니어도 받는다), ``wrong`` 은 그 가운데 틀리다고 표시한 번호.

    Raises:
        BrainShapeError(꼴) · BrainPermissionError(결정할 수 없음 · 볼 수 없음 — 호출자가 404) · BrainGroupError(묶음이 아님 — 422).
    """
    now = now or now_utc_naive()
    ids = _int_list(ids, "ids")
    wrong_ids = _int_list(wrong if wrong is not None else [], "wrong")
    if not ids or len(ids) > GROUP_MAX:
        raise BrainShapeError([f"ids: 제안 번호 1 ~ {GROUP_MAX}개여야 한다"])
    for change_id in ids:  # 권한 · 보기 범위부터(볼 수 없는 카드는 묶음 여부도 새지 않게 같은 404)
        _locked(session, change_id, actor)
    if not set(wrong_ids) <= set(ids):
        raise BrainGroupError("틀림 표시는 고른 카드 안에서만 할 수 있다")
    group = _find_group(session, actor, ids, now)
    total = clamp_ms(seen_ms)
    share = max(1, round(total / len(ids))) if total is not None else None
    applied: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    for change_id in ids:
        try:
            with session.begin_nested():
                if change_id in wrong_ids:
                    reject_decision(session, change_id, actor=actor, code="other", view_ms=share, now=now,
                                    note=WRONG_NOTE, group=group["id"])
                    rejected.append({"id": change_id, "code": "other"})
                    continue
                row = session.execute(select(BrainChange.op, BrainChange.fields, BrainChange.item_type,
                                             BrainChange.base_version).where(BrainChange.id == change_id)).one()
                field, value = confirm_value(row.op, row.fields, row.item_type)
                result = apply_decision(session, change_id, actor=actor, base_version=row.base_version,
                                        confirm={"field": field, "value": value}, now=now, bulk=True, ms_share=share,
                                        group=group["id"])
                applied.append({"id": change_id, "version": result.version, "release": result.release_no})
        except BrainError as exc:
            failed.append({"id": change_id, "code": exc.code})
    return {"group": group["id"], "applied": applied, "rejected": rejected, "failed": failed, "count": len(ids)}
