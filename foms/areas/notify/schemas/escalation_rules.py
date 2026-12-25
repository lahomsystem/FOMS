"""급한 알림을 언제 누구에게 다시 알릴지 정한 값."""

from __future__ import annotations

import os
from typing import List

_TARGETS_META_KEY = "escalation_target_user_ids"

# 에스컬레이션에서 제외할 알림 유형(기본값). 담당자 1인이 ack 할 수 있는 알림이 아니라
# 관리자 전원에게 같은 내용이 뿌려지는 브로드캐스트 성격이면, 미ack 상태가 정상이라
# 에스컬레이션 사슬이 (원본 수 × 관리자 수) 로 증식하기만 한다.
_DEFAULT_EXEMPT_TYPES = ("NAVER_ORDER_CLAIMED",)
_FLOOR_ALARM_PREFIX = "PRODUCTION_FLOOR_"  # foms/services/production/floor_alarm_text.py ``PREFIX`` 와 같은 글(시험이 고정)
_FLOOR_ALARM_LIKE = _FLOOR_ALARM_PREFIX.replace("_", chr(92) + "_") + "%"  # 밑줄은 LIKE 와일드카드라 풀어 쓴다


def _stage_minutes() -> int:
    """단계별 대기 분(기본 5분). env ``FOMS_ESCALATION_MINUTES`` 로 override."""
    raw = (os.environ.get("FOMS_ESCALATION_MINUTES", "") or "").strip()
    try:
        value = int(raw) if raw else 5
    except (TypeError, ValueError):
        value = 5
    return value if value >= 1 else 5


def _exempt_types() -> List[str]:
    """에스컬레이션 대상에서 제외할 notification_type 목록.

    env ``FOMS_ESCALATION_EXEMPT_TYPES`` (쉼표 구분) 로 override. 빈 문자열을 주면
    제외 없이 전 유형을 에스컬레이션한다.

    :return: 대문자 정규화된 유형 목록
    """
    raw = os.environ.get("FOMS_ESCALATION_EXEMPT_TYPES")
    if raw is None:
        return [t.upper() for t in _DEFAULT_EXEMPT_TYPES]
    return [t.strip().upper() for t in raw.split(",") if t.strip()]
