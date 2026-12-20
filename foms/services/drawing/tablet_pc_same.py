"""도면팀 태블릿 = PC 화면 스위치와 대상 판정(설계서 2026-12-19 §12).

켜져 있고 대상(도면팀 · 관리자)이면 도면 작업실 목록 · 상세 바깥 칸에 ``dw-pc-same`` 표식이 붙고,
태블릿 전용 모양(사진 카드 목록 · 왼쪽 띠 · 키운 단추)이 물러나 PC 화면 그대로 보인다.
영업 · 다른 팀 · 스위치 꺼짐은 지금 모양 그대로다.
"""

from __future__ import annotations

from typing import Any

from foms.services.feature_flags import env_bool
from foms.services.orders.erp_policy_permissions import is_drawing_team_member

SWITCH_ENV = "FOMS_DRAWING_TABLET_PC"
MARKER_CLASS = "dw-pc-same"


def enabled() -> bool:
    """스위치가 켜졌는지 — 읽는 곳은 여기 하나(환경 변수 ``FOMS_DRAWING_TABLET_PC``, 없거나 ``off`` = 꺼짐).

    Returns:
        켜졌으면 True.
    """
    return env_bool(SWITCH_ENV, False)


def applies(user: Any) -> bool:
    """이 사용자에게 도면 화면을 PC 모양으로 보여 줄지.

    Args:
        user: 사용자 객체(None 허용).

    Returns:
        스위치 켜짐 + (활성 · 사내 관리자 또는 도면팀 사람)이면 True.
    """
    if not enabled() or not user:
        return False
    if getattr(user, "is_active", None) is False or getattr(user, "partner_org_id", None) is not None:
        return False
    if str(getattr(user, "role", None) or "").strip().upper() == "ADMIN":
        return True
    return is_drawing_team_member(user)
