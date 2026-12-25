"""급한 알림을 언제 누구에게 다시 알릴지 정한 값."""

from __future__ import annotations

import os
from typing import List

from foms.core.settings import env_text

_TARGETS_META_KEY = "escalation_target_user_ids"

# 다시 알리지 않을 알림 종류(기본값). 관리자 모두에게 같은 내용으로 가는 알림은 아무도 확인을 누르지 않는 것이 보통이라,
# 다시 알리면 (알림 수 × 관리자 수)만큼 불어나기만 한다.
_DEFAULT_EXEMPT_TYPES = ("NAVER_ORDER_CLAIMED",)
_FLOOR_ALARM_PREFIX = "PRODUCTION_FLOOR_"  # foms/services/production/floor_alarm_text.py 의 ``PREFIX`` 와 같아야 한다(시험이 맞춰 본다)
_FLOOR_ALARM_LIKE = _FLOOR_ALARM_PREFIX.replace("_", chr(92) + "_") + "%"  # LIKE 에서 밑줄은 아무 글자나 뜻하므로 앞에 역슬래시를 붙인다


def _stage_minutes() -> int:
    """다음 단계로 넘어가기까지 기다리는 분(기본 5분). 환경변수 ``FOMS_ESCALATION_MINUTES`` 로 바꾼다."""
    raw = env_text("FOMS_ESCALATION_MINUTES")
    try:
        value = int(raw) if raw else 5
    except (TypeError, ValueError):
        value = 5
    return value if value >= 1 else 5


def _exempt_types() -> List[str]:
    """다시 알리지 않을 알림 종류(대문자).

    환경변수 ``FOMS_ESCALATION_EXEMPT_TYPES`` 에 쉼표로 이어 적으면 그 값을 쓴다. 빈 글로 두면 빼는 것 없이 모두 다시 알린다.
    """
    raw = os.environ.get("FOMS_ESCALATION_EXEMPT_TYPES")  # noqa: FOMS1 — 값이 없을 때와 빈 글일 때를 갈라야 하는데 env_text 는 둘을 같게 본다
    if raw is None:
        return [t.upper() for t in _DEFAULT_EXEMPT_TYPES]
    return [t.strip().upper() for t in raw.split(",") if t.strip()]
