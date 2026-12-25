"""제안함 묶음 결정 — 묶음 한 번에 '맞습니다' 승인하고, 틀린 줄만 거절한다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import select

from foms.areas.knowledge.service.inbox.decide import _locked, apply_decision, reject_decision
from foms.areas.knowledge.service.inbox.inbox import inbox
from foms.areas.knowledge.service.inbox.inbox_groups import GROUP_MAX
from foms.areas.knowledge.service.inbox.review_rules import clamp_ms, confirm_value
from foms.areas.knowledge.service.items.errors import BrainError, BrainGroupError, BrainShapeError
from foms.areas.knowledge.service.items.scope import viewer_of
from foms.persistence.brain.models import BrainChange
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
    common = {"actor": actor, "now": now, "group": group["id"]}
    done: dict[str, list[dict[str, Any]]] = {"applied": [], "rejected": [], "failed": []}
    for change_id in ids:
        try:
            with session.begin_nested():
                name, line = _decide_one(session, change_id, change_id in wrong_ids, share, common)
        except BrainError as exc:
            name, line = "failed", {"id": change_id, "code": exc.code}
        done[name].append(line)
    return {"group": group["id"], **done, "count": len(ids)}


def _decide_one(session: Any, change_id: int, wrong: bool, share: Optional[int],
                common: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """묶음 안 카드 하나를 거절하거나 승인한다 — (담을 칸, 줄). 승인의 확인 값은 카드에 적힌 그대로 넣는다."""
    if wrong:
        reject_decision(session, change_id, code="other", view_ms=share, note=WRONG_NOTE, **common)
        return "rejected", {"id": change_id, "code": "other"}
    row = session.execute(select(BrainChange.op, BrainChange.fields, BrainChange.item_type,
                                 BrainChange.base_version).where(BrainChange.id == change_id)).one()
    field, value = confirm_value(row.op, row.fields, row.item_type)
    result = apply_decision(session, change_id, base_version=row.base_version, confirm={"field": field, "value": value},
                            bulk=True, ms_share=share, **common)
    return "applied", {"id": change_id, "version": result.version, "release": result.release_no}
