"""도면에 펜 기록을 쓸 수 있는지, 생산 기록을 먼저 보일지 정한다."""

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
    """펜 기록 기능이 켜졌는지(환경 변수 ``FOMS_PRODUCTION_PEN_RECORD``). 이 변수는 여기서만 읽는다."""
    return env_bool(SWITCH_ENV, False)


def can_write(user: Any) -> bool:
    """도면에 펜 기록을 쓰고 고칠 수 있는지. 단추를 그릴 때와 저장 API 가 모두 이것을 본다."""
    return enabled() and can_write_production(user) and account_pen_write(user)


def sees_note_first(user: Any) -> bool:
    """기록이 있는 도면을 열 때 생산 기록을 원본보다 먼저 보일지."""
    return enabled() and account_pen_first(user)


__all__ = ["SWITCH_ENV", "can_write", "enabled", "sees_note_first"]
