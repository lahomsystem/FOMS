"""제안이 아직 쓸 만한지 가린다."""

from __future__ import annotations

import datetime
from typing import Any, Mapping

PROPOSAL_DAYS = 7
_KST = datetime.timedelta(hours=9)

#: 기간이 지난 제안을 승인할 때의 말(F-13 — 밤 정리 전이라도 실행하지 않는다).
EXPIRED_REASON = "기한이 지난 제안입니다. 화면을 새로고침해 주세요."

_STALE_REASONS = {"send_measure_alimtalk": "제안이 만들어진 뒤 실측 일정이 바뀌어 이 제안을 닫았습니다.",
                  "send_construction_alimtalk": "제안이 만들어진 뒤 시공일이 바뀌어 이 제안을 닫았습니다."}


def expiry(now: datetime.datetime, params: Mapping[str, Any], *ends: Any) -> datetime.datetime:
    """기간 끝(UTC naive) — 7일 뒤와 날짜들(넣을 값 ``date`` · ``ends``)이 끝나는 때(한국 자정) 가운데 가장 이른 때.

    Args:
        now: 만든 때(UTC naive). params: 넣을 값(``date`` 가 있으면 그 날). ends: 'YYYY-MM-DD'(못 읽는 값 · ``None`` 은 뺀다).
    """
    limit = now + datetime.timedelta(days=PROPOSAL_DAYS)
    for value in (params.get("date"), *ends):
        try:
            day = datetime.date.fromisoformat(str(value or ""))
        except ValueError:
            continue
        limit = min(limit, datetime.datetime.combine(day + datetime.timedelta(days=1), datetime.time()) - _KST)
    return limit


def stale_reason(action: str) -> str:
    """낡은 제안을 승인할 때의 말."""
    return _STALE_REASONS.get(action, "제안이 만들어진 뒤 주문 내용이 바뀌어 이 제안을 닫았습니다.")
