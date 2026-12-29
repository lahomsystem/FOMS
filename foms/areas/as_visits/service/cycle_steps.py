"""방문일 잡기 · 출발 · 완료 · 다시 열기."""

from __future__ import annotations

import datetime
from typing import Any, Callable, Dict, Optional, Unpack

from sqlalchemy.orm import Session

from foms.areas.as_visits.schemas.steps import FullRequest, HookedRequest, Step, VersionedRequest
from foms.areas.as_visits.service.assignees import seal_assignees
from foms.areas.as_visits.service.cycle_rules import (
    POLICY_AS_CLEAR_COMPLETED_DATE,
    POLICY_AS_COMPLETE,
    POLICY_AS_REOPEN,
    POLICY_AS_SCHEDULE,
    POLICY_AS_START,
    POLICY_AS_UNSCHEDULE,
    MAX_DESCRIPTION,
    MAX_NOTE,
    MAX_REASON,
    append_transition,
    apply_visit_projection,
    optional_visit_time,
    require_iso_date,
    require_open_cycle,
    require_text,
    today_str,
    staff_name,
)
from foms.areas.as_visits.service.cycle_run import run_as_command, seal_billing_snapshot
from foms.areas.as_visits.service.status import AS_COMPLETED, AS_IN_PROGRESS, AS_RECEIVED, cycle_status
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_hold.gate import pass_hold_on_as_end
from foms.services.orders.construction_finish_service import close_main_flow
from foms.services.orders.revision import MutationResult
from foms.services.orders.state_axes import read_main_stage
from models import Order, User


#: 접수했거나 진행 중인 건.
_OPEN = (AS_RECEIVED, AS_IN_PROGRESS)

#: 지금 건의 기록에 옮겨 간 상태를 적는 함수. ``to`` 를 주지 않으면 상태는 그대로다.
_Note = Callable[..., None]


def _run_step(
    session: Session, step: Step, change: Callable[[Dict[str, Any], Order, Dict[str, Any], _Note], Dict[str, Any]], *,
    order_id: int, actor_user_id: int, now: Optional[datetime.datetime], cycle_id: Optional[str] = None, **request: Any,
) -> MutationResult:
    """지금 건이 이 단추를 누를 수 있는 상태인지 보고 ``change`` 를 적용해 저장한다.

    Args:
        session: 부르는 쪽의 세션(커밋은 부르는 쪽이 한다).
        step: 누른 단추.
        change: ``(주문 문서, 주문, 지금 건, 기록하는 함수)`` 를 받아 고치고, 답에 더할 값을 돌려준다.
        request: :func:`run_as_command` 에 그대로 넘기는 값.
    """
    now = now or now_utc_naive()

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = require_open_cycle(sd, cycle_id, allow=step.allow)

        def note(payload: Dict[str, Any], to: Optional[str] = None) -> None:
            status = cycle_status(cycle)
            append_transition(cycle, command=step.command, from_status=status, to_status=to or status,
                               payload=payload, actor_user_id=actor_user_id, now=now)

        extra = change(sd, order, cycle, note)
        return {"command": step.command, "cycle_id": cycle.get("cycle_id"), **extra}

    return run_as_command(session, order_id=order_id, actor_user_id=actor_user_id, policy_id=step.policy_id,
                           event_type=step.event_type, apply=_apply, now=now, **request)


def schedule_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, visit_date: str, visit_time: Optional[str] = None,
    now: Optional[datetime.datetime] = None, **request: Unpack[HookedRequest],
) -> MutationResult:
    """AS_SCHEDULE: current RECEIVED/IN_PROGRESS cycle 에 방문일/시각을 기록한다(상태 불변)."""
    date_str = require_iso_date(visit_date, field="방문일")
    time_str = optional_visit_time(visit_time)

    def _change(sd: Dict[str, Any], order: Order, _cycle: Dict[str, Any], note: _Note) -> Dict[str, Any]:
        note({"visit_date": date_str, "visit_time": time_str})
        apply_visit_projection(sd, order, date_str, time_str)
        return {"visit_date": date_str, "visit_time": time_str}

    step = Step("AS_SCHEDULE", POLICY_AS_SCHEDULE, "AS_SCHEDULED", _OPEN)
    return _run_step(session, step, _change, order_id=order_id, actor_user_id=actor_user_id, now=now, **request)


def unschedule_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, reason: str,
    now: Optional[datetime.datetime] = None, **request: Unpack[HookedRequest],
) -> MutationResult:
    """AS_UNSCHEDULE: current cycle 방문 날짜/시각을 명시적 transition 으로 clear 한다(상태 불변)."""
    reason_str = require_text(reason, field="사유", min_len=1, max_len=MAX_REASON)

    def _change(sd: Dict[str, Any], order: Order, _cycle: Dict[str, Any], note: _Note) -> Dict[str, Any]:
        note({"visit_date": None, "visit_time": None, "reason": reason_str})
        apply_visit_projection(sd, order, None, None)
        return {"reason": reason_str}

    step = Step("AS_UNSCHEDULE", POLICY_AS_UNSCHEDULE, "AS_UNSCHEDULED", _OPEN)
    return _run_step(session, step, _change, order_id=order_id, actor_user_id=actor_user_id, now=now, **request)


def start_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, reason: str, description: str,
    now: Optional[datetime.datetime] = None, **request: Unpack[VersionedRequest],
) -> MutationResult:
    """AS_START: current RECEIVED cycle 을 IN_PROGRESS 로 전이한다(사유/설명 기록).

    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다(불일치면 409).
    """
    reason_str = require_text(reason, field="사유", min_len=1, max_len=MAX_REASON)
    desc_str = require_text(description, field="설명", min_len=1, max_len=MAX_DESCRIPTION)

    def _change(_sd: Dict[str, Any], _order: Order, _cycle: Dict[str, Any], note: _Note) -> Dict[str, Any]:
        note({"reason": reason_str, "description": desc_str}, to=AS_IN_PROGRESS)
        return {"to": AS_IN_PROGRESS}

    step = Step("AS_START", POLICY_AS_START, "AS_STARTED", (AS_RECEIVED,))
    return _run_step(session, step, _change, order_id=order_id, actor_user_id=actor_user_id, now=now, **request)


def complete_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, note: str = "",
    completed_date: Optional[str] = None, allow_from: Any = (AS_IN_PROGRESS,),
    now: Optional[datetime.datetime] = None, **request: Unpack[FullRequest],
) -> MutationResult:
    """AS_COMPLETE: current cycle 을 COMPLETED 로 종결한다(완료 메모·완료일).

    ``allow_from`` 은 종결을 허용하는 출발 상태다. 기본값은 ``/as/complete`` 라우트 계약인
    IN_PROGRESS 전용이고, AS 대시보드 완료 버튼(``field_update`` as_completed_date 브리지)은
    RECEIVED cycle 을 곧바로 종결하는 실제 동선이라 ``(RECEIVED, IN_PROGRESS)`` 를 넘긴다.
    ``completed_date`` 는 사용자가 고른 완료일(``YYYY-MM-DD``); 생략하면 오늘(KST)이다.
    완료일과 그 시점 비용(``as_billing``) 판정은 cycle 스냅샷으로 봉인한다.
    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다(불일치면 409).
    보류한 주문이 AS 와 함께 끝나면 먼저 묻는다(``HoldStop``).
    """
    now = now or now_utc_naive()
    note_str = require_text(note, field="완료 메모", min_len=0, max_len=MAX_NOTE)
    done_date = require_iso_date(completed_date, field="완료일") if completed_date else None

    def _change(sd: Dict[str, Any], order: Order, cycle: Dict[str, Any], write: _Note) -> Dict[str, Any]:
        done = done_date or today_str()
        write({"note": note_str, "completed_date": done}, to=AS_COMPLETED)
        # 완료일·비용 판정을 cycle 에 봉인한다 — 컬럼 1칸(as_completed_date)과 1슬롯
        # (shipment.as_billing)은 다음 건이 열리면 덮여 지난 건 복원이 불가능하다.
        cycle["completed_date"] = done
        seal_billing_snapshot(sd, cycle)
        seal_assignees(sd, cycle, at=now.isoformat(), by_id=actor_user_id, by=staff_name(session, actor_user_id))
        order.as_completed_date = done
        return {"to": AS_COMPLETED}

    step = Step("AS_COMPLETE", POLICY_AS_COMPLETE, "AS_COMPLETED", allow_from)
    result = _run_step(session, step, _change, order_id=order_id, actor_user_id=actor_user_id, now=now,
                       before=lambda sess, order: pass_hold_on_as_end(sess, order, actor_user_id), **request)
    if not result.replayed:
        close_cs_left_after_as(session, order_id=order_id, actor_user_id=actor_user_id)
    return result


#: AS 가 끝나 옛 CS 주문을 완료로 넘길 때 진행 기록 글.
AS_CLOSE_CS_NOTE = "AS 완료 -> 최종 완료(CS 단계 정리)"


def close_cs_left_after_as(session: Session, *, order_id: int, actor_user_id: int) -> bool:
    """AS 가 끝났는데 본 흐름이 CS 에 남은 주문을 완료로 넘긴다.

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
    now: Optional[datetime.datetime] = None, **request: Unpack[FullRequest],
) -> MutationResult:
    """AS_REOPEN: 오완료된 current COMPLETED cycle 을 **같은 cycle** 로 RECEIVED 로 되돌린다.

    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다(불일치면 409).
    """
    reason_str = require_text(reason, field="사유", min_len=1, max_len=MAX_REASON)

    def _change(_sd: Dict[str, Any], order: Order, cycle: Dict[str, Any], note: _Note) -> Dict[str, Any]:
        note({"reason": reason_str}, to=AS_RECEIVED)
        # 다시 진행 중인 건이므로 완료일 스냅샷도 걷는다(남기면 "완료된 지난 건"으로 읽힌다).
        # 비용 스냅샷도 같은 근거로 걷는다 — 그 건의 **최종** 판정이 다시 미정으로 돌아간
        # 것이므로, 남기면 seal_billing_snapshot 이 조기반환해 재완료 뒤에도 첫 완료
        # 시점 값에 영구히 고정된다(재완료 사이의 판정 변경이 통째로 사라짐).
        cycle.pop("completed_date", None)
        cycle.pop("installer_done_log_id", None)  # 기사 완료 표시도 함께 푼다(as_installer_done)
        cycle.pop("billing_snapshot", None)
        cycle.pop("no_visit", None)  # 방문 없이 종료 표식도 푼다 — 남기면 다시 연 건이 시공비에서 계속 빠진다
        order.as_completed_date = None
        return {"to": AS_RECEIVED}

    step = Step("AS_REOPEN", POLICY_AS_REOPEN, "AS_REOPENED", (AS_COMPLETED,))
    return _run_step(session, step, _change, order_id=order_id, actor_user_id=actor_user_id, now=now, **request)


def clear_as_completed_date(
    session: Session, *, order_id: int, actor_user_id: int,
    now: Optional[datetime.datetime] = None, **request: Unpack[HookedRequest],
) -> MutationResult:
    """열린 RECEIVED/IN_PROGRESS cycle 에 남은 ``as_completed_date`` 만 제거한다(상태 불변).

    reopen 은 COMPLETED→RECEIVED 전이라, 이미 접수 상태인데 완료일만 남은 드리프트를
    고치지 못한다. AS 대시보드 완료일 삭제가 그 드리프트에서 409 가 되지 않게 한다.
    """
    def _change(_sd: Dict[str, Any], order: Order, cycle: Dict[str, Any], _note: _Note) -> Dict[str, Any]:
        order.as_completed_date = None
        return {"to": cycle_status(cycle)}

    step = Step("AS_CLEAR_COMPLETED_DATE", POLICY_AS_CLEAR_COMPLETED_DATE, "AS_COMPLETED_DATE_CLEARED", _OPEN)
    return _run_step(session, step, _change, order_id=order_id, actor_user_id=actor_user_id, now=now, **request)
