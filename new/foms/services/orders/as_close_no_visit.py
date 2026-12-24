"""AS 방문 없이 종료 — 접수 · 진행 중인 AS 건을 방문하지 않고 완료로 닫는다.

AS 를 접수했지만 고객이 괜찮아졌거나 전화로 해결돼 방문 없이 끝나는 경우가 있다. 지금까지는 AS 화면에서 완료일만
적어 닫았는데, 방문일이 남아 설치 시공비 목록에 AS 줄이 생겼다. 이 명령은 그 건을 평소 완료와 같은 길
(``as_cycle_service.complete_as_cycle``)로 닫고, 건에 ``no_visit`` 표식을 남긴다.

* 현재 건이 **접수(RECEIVED)** 또는 **진행 중(IN_PROGRESS)** 일 때만. 이미 완료된 건은 409.
* 완료일은 오늘(KST), 완료 메모는 ``방문 없이 종료 — <사유>``. AS 타임라인에도 같은 글이 시스템 줄로 남는다.
* 방문일(``schedule.as_visit.date``)은 지우지 않는다 — 기록으로만 남는다. 설치 시공비 줄 · 운임 · 날 셈은 건의
  ``no_visit`` 표식을 보고 이 건을 뺀다(``installer_pay.as_cases``).
* ``cycle["no_visit"] = {"reason", "at", "by"}`` — 어느 건이 방문 없이 끝났는지 나중에 가려 볼 수 있다.

원자성 · 상태 글 재계산 · 이벤트는 다른 AS 명령과 같은 틀을 탄다. ``session.commit()`` 은 호출자 소유.
"""
from __future__ import annotations

import datetime
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_cycle_service import (
    AS_IN_PROGRESS,
    AS_RECEIVED,
    ASCycleError,
    complete_as_cycle,
    current_cycle,
    cycle_status,
)
from foms.services.orders.as_log import append_system_log
from foms.services.orders.as_no_visit_policy import NOT_OPEN_MESSAGE, NO_VISIT_KEY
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
