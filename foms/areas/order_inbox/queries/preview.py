"""제안을 받아들이면 무엇이 바뀌는지 미리 보인다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import object_session

from foms.core.db import db_session
from models import User


def _drawing_people(order: Any) -> list[dict[str, Any]]:
    """도면 담당으로 고를 사람 — 지정 본체가 받는 사람과 같은 잣대(켜진 계정 · 팀 DRAWING). 승인 창을 열 때만 읽는다."""
    session = (object_session(order) if order is not None else None) or db_session
    rows = (session.query(User.id, User.name, User.team)
            .filter(User.is_active == True, User.team.isnot(None)).all())  # noqa: E712 — 지정 본체와 같은 비교
    people = sorted((str(name or ""), int(uid)) for uid, name, team in rows if (team or "").strip() == "DRAWING")
    return [{"value": uid, "label": name} for name, uid in people]
