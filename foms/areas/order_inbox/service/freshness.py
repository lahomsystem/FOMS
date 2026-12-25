"""제안이 아직 쓸 만한지 가린다."""

from __future__ import annotations

import datetime
from typing import Any, Mapping

from foms.areas.order_inbox.queries.freshness import locked_expired, locked_with_order
from foms.areas.order_inbox.service.registry import dedupe_key
from foms.areas.order_inbox.service import preview as fns
from foms.services.erp_actions.registry import STATUS_EXPIRED, STATUS_SUPERSEDED

PROPOSAL_DAYS = 7
_KST = datetime.timedelta(hours=9)

#: 기간이 지난 제안을 승인할 때의 말(밤 정리 전이라도 실행하지 않는다).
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


def is_stale(row: Any, order: Any) -> bool:
    """겹침 열쇠 상황이 있는 할 일인데 지금 주문의 상황으로 만든 열쇠가 제안의 열쇠와 다르면 참(실측 일정 · 시공일이 바뀜)."""
    current = fns.scope(row.action, order)
    if current is None or row.order_id is None:
        return False
    return dedupe_key(row.action, int(row.order_id), dict(row.params or {}), current) != row.dedupe_key


def close(session: Any, now: datetime.datetime) -> int:
    """기간이 지난 열린 · 실패한 제안 → ``expired``, 낡은 것 → ``superseded``. 바꾼 줄 수(커밋은 부르는 쪽).

    낡음 판정은 상황 함수가 있는 할 일의 열린 · 실패한 제안만 읽는다.
    """
    due = locked_expired(session, now)
    for row in due:
        row.status = STATUS_EXPIRED
    session.flush()
    scoped = [name for name, item in fns.FUNCTIONS.items() if item.scope is not None]
    stale = [row for row, order in locked_with_order(session, scoped) if is_stale(row, order)]
    for row in stale:
        row.status = STATUS_SUPERSEDED
    session.flush()
    return len(due) + len(stale)
