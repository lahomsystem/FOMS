"""공지 한 건을 누가 받는지 가리고 받는 사람 글을 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.notice_board.queries.audience import _org_names, audience_pool
from foms.areas.notice_board.schemas.audience import (
    PARTNER_ONLY_LABEL,
    PARTNER_WITH_STAFF_LABEL,
    _short_team,
    notice_org_ids,
    notice_team_codes,
    user_matches,
)
from models import Notice, User


def recipients(db, notice: Any, pool: Optional[dict[str, Any]] = None) -> list[User]:
    """지금 이 공지를 받는 사람(본사 먼저, 그다음 협력사). ``pool`` 을 주면 다시 읽지 않는다."""
    pool = pool or audience_pool(db)
    staff = [u for u in pool["staff"] if user_matches(notice, u, True)]
    partner = [u for u in pool["partner"] if user_matches(notice, u, True)]
    return staff + partner


def audience_label(notice: Any, org_names: Optional[dict[int, str]] = None) -> str:
    """받는 쪽 이름 — "본사 전체" · "본사: 영업 · 도면" · "협력사 전체" · "협력사: 라운즈", 둘이면 " + " 로 잇는다.

    Args:
        notice: :class:`models.Notice`.
        org_names: 협력사 id → 이름(없으면 세션에서 읽는다 — 세션이 없으면 ``협력사 #id``).
    """
    parts: list[str] = []
    if bool(getattr(notice, "audience_staff_all", False)):
        parts.append("본사 전체")
    else:
        teams = notice_team_codes(notice)
        if teams:
            parts.append("본사: " + " · ".join(_short_team(t) for t in teams))
    if bool(getattr(notice, "audience_partner_all", False)):
        parts.append("협력사 전체")
    else:
        ids = notice_org_ids(notice)
        if ids:
            if org_names is None:
                org_names = _names_from_session(notice, ids)
            parts.append("협력사: " + " · ".join(org_names.get(i) or f"협력사 #{i}" for i in ids))
    return " + ".join(parts) if parts else "받는 사람 없음"


def viewer_audience_label(notice: Any, viewer: Any, org_names: Optional[dict[int, str]] = None) -> str:
    """보는 사람에게 맞춘 받는 쪽 이름.

    본사 직원은 :func:`audience_label` 그대로(전체 라벨). 협력사 직원은 중립 문구만 — 본사와 같이 받은 공지면
    ``본사 · 협력사 공지``, 협력사만 받은 공지면 ``협력사 공지``. 다른 협력사 이름 · 본사 팀 이름을 싣지 않는다.
    """
    if getattr(viewer, "partner_org_id", None) is None:
        return audience_label(notice, org_names)
    staff_side = bool(getattr(notice, "audience_staff_all", False)) or bool(notice_team_codes(notice))
    return PARTNER_WITH_STAFF_LABEL if staff_side else PARTNER_ONLY_LABEL


def _names_from_session(notice: Any, ids: list[int]) -> dict[int, str]:
    from sqlalchemy.orm import object_session

    session = object_session(notice) if isinstance(notice, Notice) else None
    if session is None:
        return {}
    return _org_names(session, ids)
