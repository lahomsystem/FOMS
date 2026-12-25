"""방문일 잡기 · 출발 · 완료 · 다시 열기."""

from __future__ import annotations

import datetime
from typing import Any, Callable, Dict, Optional

from sqlalchemy.orm import Session

from foms.areas.as_visits.service.assignees import seal_assignees
from foms.areas.as_visits.service.cycle_rules import (
    POLICY_AS_CLEAR_COMPLETED_DATE,
    POLICY_AS_COMPLETE,
    POLICY_AS_REOPEN,
    POLICY_AS_SCHEDULE,
    POLICY_AS_START,
    POLICY_AS_UNSCHEDULE,
    _MAX_DESCRIPTION,
    _MAX_NOTE,
    _MAX_REASON,
    _append_transition,
    _apply_visit_projection,
    _optional_visit_time,
    _require_iso_date,
    _require_open_cycle,
    _require_text,
    _today_str,
    _user_name,
)
from foms.areas.as_visits.service.cycle_run import _run_as_command, _seal_billing_snapshot
from foms.areas.as_visits.service.status import AS_COMPLETED, AS_IN_PROGRESS, AS_RECEIVED, cycle_status
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.construction_finish_service import close_main_flow
from foms.services.orders.revision import MutationResult
from foms.services.orders.state_axes import read_main_stage
from models import Order, User


def schedule_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, visit_date: str,
    visit_time: Optional[str] = None, cycle_id: Optional[str] = None,
    scope_hash: str, request_hash: str, now: Optional[datetime.datetime] = None,
    idempotency_key: Optional[str] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """AS_SCHEDULE: current RECEIVED/IN_PROGRESS cycle 에 방문일/시각을 기록한다(상태 불변)."""
    now = now or now_utc_naive()
    date_str = _require_iso_date(visit_date, field="방문일")
    time_str = _optional_visit_time(visit_time)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_RECEIVED, AS_IN_PROGRESS))
        status = cycle_status(cycle)
        _append_transition(cycle, command="AS_SCHEDULE", from_status=status, to_status=status,
                            payload={"visit_date": date_str, "visit_time": time_str},
                            actor_user_id=actor_user_id, now=now)
        _apply_visit_projection(sd, order, date_str, time_str)
        return {"command": "AS_SCHEDULE", "cycle_id": cycle.get("cycle_id"),
                "visit_date": date_str, "visit_time": time_str}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_SCHEDULE,
        event_type="AS_SCHEDULED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
        sd_hook=sd_hook, legacy_bridge=legacy_bridge,
    )


def unschedule_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, reason: str,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """AS_UNSCHEDULE: current cycle 방문 날짜/시각을 명시적 transition 으로 clear 한다(상태 불변)."""
    now = now or now_utc_naive()
    reason_str = _require_text(reason, field="사유", min_len=1, max_len=_MAX_REASON)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_RECEIVED, AS_IN_PROGRESS))
        status = cycle_status(cycle)
        _append_transition(cycle, command="AS_UNSCHEDULE", from_status=status, to_status=status,
                            payload={"visit_date": None, "visit_time": None, "reason": reason_str},
                            actor_user_id=actor_user_id, now=now)
        _apply_visit_projection(sd, order, None, None)
        return {"command": "AS_UNSCHEDULE", "cycle_id": cycle.get("cycle_id"), "reason": reason_str}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_UNSCHEDULE,
        event_type="AS_UNSCHEDULED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
        sd_hook=sd_hook, legacy_bridge=legacy_bridge,
    )


def start_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, reason: str, description: str,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    expected_version: Optional[int] = None,
) -> MutationResult:
    """AS_START: current RECEIVED cycle 을 IN_PROGRESS 로 전이한다(사유/설명 기록).

    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다(불일치면 409).
    """
    now = now or now_utc_naive()
    reason_str = _require_text(reason, field="사유", min_len=1, max_len=_MAX_REASON)
    desc_str = _require_text(description, field="설명", min_len=1, max_len=_MAX_DESCRIPTION)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_RECEIVED,))
        _append_transition(cycle, command="AS_START", from_status=AS_RECEIVED,
                            to_status=AS_IN_PROGRESS,
                            payload={"reason": reason_str, "description": desc_str},
                            actor_user_id=actor_user_id, now=now)
        return {"command": "AS_START", "cycle_id": cycle.get("cycle_id"), "to": AS_IN_PROGRESS}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_START,
        expected_version=expected_version,
        event_type="AS_STARTED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
    )


def complete_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, note: str = "",
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    completed_date: Optional[str] = None, allow_from: Any = (AS_IN_PROGRESS,),
    expected_version: Optional[int] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """AS_COMPLETE: current cycle 을 COMPLETED 로 종결한다(완료 메모·완료일).

    ``allow_from`` 은 종결을 허용하는 출발 상태다. 기본값은 ``/as/complete`` 라우트 계약인
    IN_PROGRESS 전용이고, AS 대시보드 완료 버튼(``field_update`` as_completed_date 브리지)은
    RECEIVED cycle 을 곧바로 종결하는 실제 동선이라 ``(RECEIVED, IN_PROGRESS)`` 를 넘긴다.
    ``completed_date`` 는 사용자가 고른 완료일(``YYYY-MM-DD``); 생략하면 오늘(KST)이다.
    완료일과 그 시점 비용(``as_billing``) 판정은 cycle 스냅샷으로 봉인한다.
    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다(불일치면 409).
    """
    now = now or now_utc_naive()
    note_str = _require_text(note, field="완료 메모", min_len=0, max_len=_MAX_NOTE)
    done_date = _require_iso_date(completed_date, field="완료일") if completed_date else None

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=allow_from)
        done = done_date or _today_str()
        _append_transition(cycle, command="AS_COMPLETE", from_status=cycle_status(cycle),
                            to_status=AS_COMPLETED,
                            payload={"note": note_str, "completed_date": done},
                            actor_user_id=actor_user_id, now=now)
        # 완료일·비용 판정을 cycle 에 봉인한다 — 컬럼 1칸(as_completed_date)과 1슬롯
        # (shipment.as_billing)은 다음 건이 열리면 덮여 지난 건 복원이 불가능하다.
        cycle["completed_date"] = done
        _seal_billing_snapshot(sd, cycle)
        seal_assignees(sd, cycle, at=now.isoformat(), by_id=actor_user_id, by=_user_name(session, actor_user_id))
        order.as_completed_date = done
        return {"command": "AS_COMPLETE", "cycle_id": cycle.get("cycle_id"), "to": AS_COMPLETED}

    result = _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_COMPLETE,
        expected_version=expected_version,
        event_type="AS_COMPLETED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
        sd_hook=sd_hook, legacy_bridge=legacy_bridge,
    )
    if not result.replayed:
        close_cs_left_after_as(session, order_id=order_id, actor_user_id=actor_user_id)
    return result


#: AS 가 끝나 옛 CS 주문을 완료로 넘길 때 진행 기록 글.
AS_CLOSE_CS_NOTE = "AS 완료 -> 최종 완료(CS 단계 정리)"


def close_cs_left_after_as(session: Session, *, order_id: int, actor_user_id: int) -> bool:
    """AS 가 끝났는데 본 흐름이 CS 에 남은 주문을 완료로 넘긴다(2026-12-14 질문 창 답 "AS가 끝나면 넘김").

    CS 단계가 없어진 뒤에도 옛 규칙으로 CS 에 남은 주문 정리용이다. 시공 단계 주문은 건드리지 않는다(시공이 안
    끝났다). 보류 중이면 넘기지 않는다. 같은 거래(커밋은 호출자 몫)에서 CS 완료와 같은 차수 닫기 · 기록을 남긴다.

    Args:
        session: AS 완료와 같은 세션.
        order_id: 대상 주문.
        actor_user_id: AS 를 끝낸 사람.

    Returns:
        완료로 넘겼으면 True.
    """
    order = session.get(Order, order_id)
    if order is None or read_main_stage(order) != "CS":
        return False
    actor = session.get(User, actor_user_id) if actor_user_id is not None else None
    return close_main_flow(session, order, actor_user=actor, actor_user_id=actor_user_id, note=AS_CLOSE_CS_NOTE)


def reopen_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, reason: str,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    expected_version: Optional[int] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """AS_REOPEN: 오완료된 current COMPLETED cycle 을 **같은 cycle** 로 RECEIVED 로 되돌린다.

    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다(불일치면 409).
    """
    now = now or now_utc_naive()
    reason_str = _require_text(reason, field="사유", min_len=1, max_len=_MAX_REASON)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_COMPLETED,))
        _append_transition(cycle, command="AS_REOPEN", from_status=AS_COMPLETED,
                            to_status=AS_RECEIVED, payload={"reason": reason_str},
                            actor_user_id=actor_user_id, now=now)
        # 다시 진행 중인 건이므로 완료일 스냅샷도 걷는다(남기면 "완료된 지난 건"으로 읽힌다).
        # 비용 스냅샷도 같은 근거로 걷는다 — 그 건의 **최종** 판정이 다시 미정으로 돌아간
        # 것이므로, 남기면 _seal_billing_snapshot 이 조기반환해 재완료 뒤에도 첫 완료
        # 시점 값에 영구히 고정된다(재완료 사이의 판정 변경이 통째로 사라짐).
        cycle.pop("completed_date", None)
        cycle.pop("installer_done_log_id", None)  # 기사 완료 표시도 함께 푼다(as_installer_done)
        cycle.pop("billing_snapshot", None)
        cycle.pop("no_visit", None)  # 방문 없이 종료 표식도 푼다 — 남기면 다시 연 건이 시공비에서 계속 빠진다
        order.as_completed_date = None
        return {"command": "AS_REOPEN", "cycle_id": cycle.get("cycle_id"), "to": AS_RECEIVED}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_REOPEN,
        expected_version=expected_version,
        event_type="AS_REOPENED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
        sd_hook=sd_hook, legacy_bridge=legacy_bridge,
    )


def clear_as_completed_date(
    session: Session, *, order_id: int, actor_user_id: int,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """열린 RECEIVED/IN_PROGRESS cycle 에 남은 ``as_completed_date`` 만 제거한다(상태 불변).

    reopen 은 COMPLETED→RECEIVED 전이라, 이미 접수 상태인데 완료일만 남은 드리프트를
    고치지 못한다. AS 대시보드 완료일 삭제가 그 드리프트에서 409 가 되지 않게 한다.
    """
    now = now or now_utc_naive()

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_RECEIVED, AS_IN_PROGRESS))
        order.as_completed_date = None
        return {"command": "AS_CLEAR_COMPLETED_DATE", "cycle_id": cycle.get("cycle_id"),
                "to": cycle_status(cycle)}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id,
        policy_id=POLICY_AS_CLEAR_COMPLETED_DATE, event_type="AS_COMPLETED_DATE_CLEARED",
        apply=_apply, scope_hash=scope_hash, request_hash=request_hash,
        idempotency_key=idempotency_key, now=now, sd_hook=sd_hook,
        legacy_bridge=legacy_bridge,
    )
