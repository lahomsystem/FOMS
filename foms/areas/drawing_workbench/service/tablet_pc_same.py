"""태블릿에서 PC 화면 쓰기의 규칙."""

from __future__ import annotations

from typing import Any

from foms.areas.drawing_workbench.service.drawing_people import is_drawing_desk_user
from foms.services.feature_flags import env_bool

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
    return enabled() and is_drawing_desk_user(user)
