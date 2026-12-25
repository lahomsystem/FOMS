"""방문 없이 AS 를 끝낸다."""

from __future__ import annotations

import datetime
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from foms.areas.as_visits.service.cycle_steps import complete_as_cycle
from foms.areas.as_visits.service.log import append_system_log
from foms.areas.as_visits.service.no_visit_policy import NOT_OPEN_MESSAGE, NO_VISIT_KEY
from foms.areas.as_visits.service.status import AS_IN_PROGRESS, AS_RECEIVED, current_cycle, cycle_status
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_cycle_service import ASCycleError
from foms.services.orders.revision import MutationResult

#: 사유 길이 한도(API 가 400 으로 먼저 거른다).
NO_VISIT_REASON_MAX = 500

#: 완료 메모 · 타임라인 줄의 머리말.
NO_VISIT_LABEL = "방문 없이 종료"


def no_visit_text(reason: str) -> str:
    """완료 메모 · 타임라인 줄에 쓰는 글 — ``방문 없이 종료 — <사유>``."""
    return f"{NO_VISIT_LABEL} — {reason}"


def close_as_without_visit(
    session: Session, *, order_id: int, actor_user_id: int, reason: str,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    expected_version: Optional[int] = None,
) -> MutationResult:
    """현재 AS 건(접수 · 진행 중)을 방문 없이 완료로 닫고 ``no_visit`` 표식을 남긴다.

    Args:
        session: 호출자 세션(commit 은 호출자 몫).
        order_id: 대상 주문. actor_user_id: 닫은 사람.
        reason: 사유(앞뒤 공백 뺀 1~500자). cycle_id: 지정하면 현재 건과 같아야 한다.

    Raises:
        ASCycleError: 사유가 비었거나 길 때 · 현재 건이 접수 · 진행 중이 아닐 때 · 건 번호가 어긋날 때.
    """
    now = now or now_utc_naive()
    text = str(reason or "").strip()
    if not text:
        raise ASCycleError("종료 사유를 적어 주세요.")
    if len(text) > NO_VISIT_REASON_MAX:
        raise ASCycleError(f"종료 사유는 {NO_VISIT_REASON_MAX}자까지 적을 수 있어요.")

    def _hook(sd: Dict[str, Any]) -> None:
        cycle = current_cycle(sd)
        if cycle is None or cycle_status(cycle) not in (AS_RECEIVED, AS_IN_PROGRESS):
            raise ASCycleError(NOT_OPEN_MESSAGE)
        cycle[NO_VISIT_KEY] = {"reason": text, "at": now.isoformat(), "by": actor_user_id}
        append_system_log(sd, text=no_visit_text(text))

    return complete_as_cycle(
        session, order_id=order_id, actor_user_id=actor_user_id, note=no_visit_text(text),
        cycle_id=cycle_id, scope_hash=scope_hash, request_hash=request_hash, now=now,
        idempotency_key=idempotency_key, allow_from=(AS_RECEIVED, AS_IN_PROGRESS),
        expected_version=expected_version, sd_hook=_hook, legacy_bridge=True,
    )


__all__ = ["NO_VISIT_LABEL", "NO_VISIT_REASON_MAX", "close_as_without_visit", "no_visit_text"]
