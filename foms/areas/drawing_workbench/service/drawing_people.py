"""도면 작업실을 제 일터로 쓰는 사람을 가린다."""

from __future__ import annotations

from typing import Any

from foms.services.orders.erp_policy_permissions import is_drawing_team_member


def is_drawing_desk_user(user: Any) -> bool:
    """관리자이거나 도면팀 사람인지. 협력사 계정과 쉬는 계정은 아니다. DB 는 읽지 않는다.

    Args:
        user: 사용자 객체(None 허용).
    """
    if not user:
        return False
    if getattr(user, "is_active", None) is False or getattr(user, "partner_org_id", None) is not None:
        return False
    if str(getattr(user, "role", None) or "").strip().upper() == "ADMIN":
        return True
    return is_drawing_team_member(user)
