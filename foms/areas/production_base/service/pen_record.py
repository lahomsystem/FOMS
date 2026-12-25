"""펜 자국 녹화를 두고 읽는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.part_constants import (
    account_pen_first,
    account_pen_write,
)
from foms.areas.production_base.service.write_access import can_write_production
from foms.services.feature_flags import env_bool

SWITCH_ENV = "FOMS_PRODUCTION_PEN_RECORD"


def enabled() -> bool:
    """펜 기록 스위치가 켜졌는지 — 읽는 곳은 여기 하나(환경 변수 ``FOMS_PRODUCTION_PEN_RECORD``, 없거나 ``off`` = 꺼짐).

    Returns:
        켜졌으면 True.
    """
    return env_bool(SWITCH_ENV, False)


def can_write(user: Any) -> bool:
    """도면에 펜 기록을 쓰고 고칠 수 있는지(쓰기 문 — 단추를 그릴지 · 저장 API 가 받을지 둘 다 이것을 본다).

    Args:
        user: 사용자 객체(None 허용). ``role`` · ``team`` · ``partner_org_id`` · ``is_active`` · ``production_pen_write`` 를 읽는다.

    Returns:
        스위치 켜짐 + 생산 쓰기 권한 + '펜 기록 쓰기' 칸 켜짐이면 True.
    """
    return enabled() and can_write_production(user) and account_pen_write(user)


def sees_note_first(user: Any) -> bool:
    """기록이 있는 도면을 열면 생산 기록이 먼저 보이는지('생산 기록 먼저 보기' 칸).

    Args:
        user: 사용자 객체(None 허용). ``role`` · ``team`` · ``production_pen_first`` 를 읽는다.

    Returns:
        스위치 켜짐 + 칸 켜짐(생산팀 · 관리자)이면 True. 그 밖은 원본이 먼저.
    """
    return enabled() and account_pen_first(user)


__all__ = ["SWITCH_ENV", "can_write", "enabled", "sees_note_first"]
