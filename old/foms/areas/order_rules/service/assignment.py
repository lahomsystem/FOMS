"""주문의 담당을 정하고 푼다."""

from __future__ import annotations

import datetime
from typing import Iterable, List, Optional, Sequence

from sqlalchemy.orm import Session

from foms.areas.order_rules.queries.assignment import active_query
from foms.areas.order_rules.service.mutation import MutationResult, execute_order_mutation
from foms.areas.order_rules.service.policy import team_has_capability
from foms.services.datetime_kst import now_utc_naive
from models import ORDER_ASSIGNMENT_DOMAINS, OrderAssignment, OrderEvent, User

# 오류는 본체가 하나여야 옛 코드의 except 로도 잡힌다. 그래서 옛 모듈의 클래스를 불러 쓴다.
from foms.services.orders.assignment import (
    AssignmentError as AssignmentError,
    AssignmentNotActiveError,
    AssignmentValidationError,
)

MAX_ASSIGNEES = 20
MIN_ASSIGNEES = 1
REASON_MAX = 500


# --------------------------------------------------------------------------- #
# 내부 helper
# --------------------------------------------------------------------------- #
def _validate_domain(domain: str) -> str:
    """domain 이 SALES|DRAWING|CONSTRUCTION 인지 검증."""
    if domain not in ORDER_ASSIGNMENT_DOMAINS:
        raise AssignmentValidationError(f"unknown domain {domain!r}.")
    return domain


def _clean_reason(reason: Optional[str], *, required: bool) -> Optional[str]:
    """reason 을 trim; required 면 1..500 강제, 아니면 있을 때만 상한 검증."""
    if reason is None or not reason.strip():
        if required:
            raise AssignmentValidationError("reason is required (1..500 chars).")
        return None
    trimmed = reason.strip()
    if len(trimmed) > REASON_MAX:
        raise AssignmentValidationError(f"reason exceeds {REASON_MAX} chars.")
    return trimmed


def resolve_assignee_ids(
    session: Session, user_ids: Iterable[int], *, min_n: int = MIN_ASSIGNEES,
    max_n: int = MAX_ASSIGNEES,
) -> List[int]:
    """ID picker resolve: 중복 없는 active user 1..N 임을 검증하고 정규화한다.

    Args:
        session: DB 세션.
        user_ids: 지정 대상 user_id 목록.
        min_n: 허용 최소 인원(기본 1).
        max_n: 허용 최대 인원(기본 20).

    Returns:
        정규화된 user_id 목록(입력 순서 보존).

    Raises:
        AssignmentValidationError: 개수 범위 밖·중복·존재하지 않거나 inactive 한 target.
    """
    try:
        ids = [int(u) for u in user_ids]
    except (TypeError, ValueError) as exc:
        raise AssignmentValidationError("assignee ids must be integers.") from exc
    if len(set(ids)) != len(ids):
        raise AssignmentValidationError("duplicate assignee ids.")
    if not (min_n <= len(ids) <= max_n):
        raise AssignmentValidationError(
            f"assignee count {len(ids)} out of range [{min_n}, {max_n}]."
        )
    active = {
        u.id
        for u in session.query(User).filter(User.id.in_(ids)).all()
        if u.is_active
    }
    missing = [i for i in ids if i not in active]
    if missing:
        raise AssignmentValidationError(f"unknown or inactive assignee ids: {missing}.")
    return ids


def _emit_event(
    session: Session, order_id: int, event_type: str, actor_user_id: int, payload: dict,
    now: datetime.datetime,
) -> None:
    """배정 command 당 OrderEvent 한 행 append."""
    session.add(
        OrderEvent(
            order_id=order_id,
            event_type=event_type,
            payload=payload,
            created_by_user_id=actor_user_id,
            created_at=now,
        )
    )


def _replace_active(
    session: Session, order_id: int, domain: str, target_ids: Sequence[int], *,
    actor_user_id: int, add_source: str, reason: Optional[str], now: datetime.datetime,
) -> None:
    """domain active 배정을 target_ids 로 replace: 빠진 row release + 추가 row assign.

    이미 배정된 user 는 그대로 두어 source/assigned_at 이력을 보존한다. release 는 hard
    delete 하지 않고 active=false + released_* 로 이력을 남긴다(한 tx).
    """
    current = {row.user_id: row for row in active_query(session, order_id, domain).all()}
    target = set(target_ids)
    for uid, row in current.items():
        if uid not in target:
            row.active = False
            row.released_at = now
            row.released_by_user_id = actor_user_id
            row.release_reason = reason or "REPLACED"
    for uid in target_ids:
        if uid not in current:
            session.add(
                OrderAssignment(
                    order_id=order_id, domain=domain, user_id=uid, source=add_source,
                    active=True, assigned_at=now, assigned_by_user_id=actor_user_id,
                )
            )


def _families(order_id: int) -> dict:
    """주문을 고치는 함수가 돌려줄, 비울 캐시 묶음."""
    return {order_id: ["ORDERS_INDEX", f"ORDER_DETAIL:{order_id}"]}


def _run_on_order(
    session: Session, order_id: int, mutation, expected_version: Optional[int], **request,
) -> MutationResult:
    """주문 한 건을 고친다. 판 번호를 받았을 때만 그 번호가 맞는지 확인한다."""
    versions = None if expected_version is None else {order_id: expected_version}
    return execute_order_mutation(
        session, order_ids=[order_id], expected_versions=versions, mutation=mutation, **request,
    )


# --------------------------------------------------------------------------- #
# commands (전부 execute_order_mutation 재사용)
# --------------------------------------------------------------------------- #
def set_sales_assignee(
    session: Session, *, actor_user_id: int, order_id: int, user_id: int,
    reason: Optional[str] = None, scope_hash: str, request_hash: str,
    expected_version: Optional[int] = None, idempotency_key: Optional[str] = None,
    now: Optional[datetime.datetime] = None,
) -> MutationResult:
    """SALES owner 1명 지정/교체 (event SALES_ASSIGNEE_SET).

    기존 owner 와 다른 사람으로 교체할 때는 reason 1..500 이 필수다(생성 시 불필요).
    SALES partial unique 가 주문당 active owner 1명을 DB 레벨에서 강제한다.
    """
    ts = now or now_utc_naive()
    resolve_assignee_ids(session, [user_id], min_n=1, max_n=1)

    def _mut(sess: Session, orders):
        order = orders[0]
        current = {r.user_id for r in active_query(sess, order.id, "SALES").all()}
        replacing = bool(current) and current != {user_id}
        clean = _clean_reason(reason, required=replacing)
        _replace_active(
            sess, order.id, "SALES", [user_id], actor_user_id=actor_user_id,
            add_source="TEAM_REPLACE" if current else "INITIAL_OWNER",
            reason=clean, now=ts,
        )
        _emit_event(sess, order.id, "SALES_ASSIGNEE_SET", actor_user_id,
                    {"user_id": user_id, "reason": clean}, ts)
        return _families(order.id)

    return _run_on_order(
        session, order_id, _mut, expected_version, policy_id="SET_SALES_ASSIGNEE", actor_user_id=actor_user_id,
        scope_hash=scope_hash, request_hash=request_hash, idempotency_key=idempotency_key, now=ts,
    )


def replace_sales_owner_in_tx(
    session: Session, *, order_id: int, user_id: int, actor_user_id: int,
    reason: Optional[str], source: str = "TEAM_REPLACE",
    now: Optional[datetime.datetime] = None,
) -> None:
    """**이미 주문을 고치는 중일 때** 영업 담당을 바꾼다(이벤트는 남기고 판 번호는 올리지 않는다).

    :func:`set_sales_assignee` 와 같은 기록(배정 줄 바꾸기와 ``SALES_ASSIGNEE_SET``)을 남기지만
    :func:`execute_order_mutation` 을 부르지 않는다. 주문 줄을 이미 잠그고 판 번호도 올린 뒤 덧붙여 부르는 자리에서만
    쓴다. 거기서 또 부르면 같은 주문을 두 번 잠그고, 저장 한 번에 판 번호가 두 번 올라 화면이 든 번호가 바로
    옛것이 된다.

    부르는 쪽이 할 일: 이 세션에서 주문 줄을 잠가 두기, 커밋하기, 쓰는 중인 직원인지 확인하기. 사람이 직접
    지정할 때는 :func:`set_sales_assignee` 를 쓴다.

    :param session: 열린 세션.
    :param order_id: 주문 번호.
    :param user_id: 새 영업 담당의 번호.
    :param actor_user_id: 바꾼 사람의 번호.
    :param reason: 바꾼 까닭(1~500자). 기록에 남는다.
    :param source: ``OrderAssignment.source`` 값.
    :param now: 시각(시험에서 정한다).
    """
    ts = now or now_utc_naive()
    clean = _clean_reason(reason, required=False)
    _replace_active(session, order_id, "SALES", [user_id], actor_user_id=actor_user_id,
                    add_source=source, reason=clean, now=ts)
    _emit_event(session, order_id, "SALES_ASSIGNEE_SET", actor_user_id,
                {"user_id": user_id, "reason": clean}, ts)


def set_construction_assignees(
    session: Session, *, actor_user_id: int, order_id: int, user_ids: Sequence[int],
    reason: Optional[str] = None, now: Optional[datetime.datetime] = None,
    expected_version: Optional[int] = None, **request,
) -> MutationResult:
    """시공 담당을 활성 사용자 1..20 명으로 바꾼다 (event CONSTRUCTION_ASSIGNMENTS_REPLACED).

    시공 담당 권한은 이 배정만 보고 판단한다. ``request`` 는 :func:`set_sales_assignee` 와 같은
    요청 표시(``scope_hash`` · ``request_hash`` · ``idempotency_key``)다.
    """
    ts = now or now_utc_naive()
    target_ids = resolve_assignee_ids(session, user_ids)
    clean = _clean_reason(reason, required=False)

    def _mut(sess: Session, orders):
        order = orders[0]
        _replace_active(sess, order.id, "CONSTRUCTION", target_ids, actor_user_id=actor_user_id,
                        add_source="TEAM_REPLACE", reason=clean, now=ts)
        _emit_event(sess, order.id, "CONSTRUCTION_ASSIGNMENTS_REPLACED", actor_user_id,
                    {"user_ids": target_ids, "reason": clean}, ts)
        return _families(order.id)

    return _run_on_order(
        session, order_id, _mut, expected_version, policy_id="SET_CONSTRUCTION_ASSIGNEES",
        actor_user_id=actor_user_id, now=ts, **request,
    )


def release_assignment(
    session: Session, *, actor_user_id: int, order_id: int, domain: str, user_id: int,
    reason: str, scope_hash: str, request_hash: str,
    expected_version: Optional[int] = None, idempotency_key: Optional[str] = None,
    now: Optional[datetime.datetime] = None,
) -> MutationResult:
    """배정 하나를 푼다(이벤트 ASSIGNMENT_RELEASED).

    줄을 지우지 않고 active=false 와 released_* 를 적어 이력을 남긴다. 그만둔 직원의 배정도 풀 수 있다(직원이 아니라
    배정 줄을 본다). 살아 있는 배정이 없으면 :class:`AssignmentNotActiveError`(409). 까닭은 1~500자로 꼭 적는다.
    풀 자격이 있는지는 부르는 쪽이 :func:`can_release_assignment` 로 본다.
    """
    ts = now or now_utc_naive()
    _validate_domain(domain)
    clean = _clean_reason(reason, required=True)

    def _mut(sess: Session, orders):
        order = orders[0]
        row = (
            active_query(sess, order.id, domain)
            .filter(OrderAssignment.user_id == user_id)
            .one_or_none()
        )
        if row is None:
            raise AssignmentNotActiveError(order.id, domain, user_id)
        row.active = False
        row.released_at = ts
        row.released_by_user_id = actor_user_id
        row.release_reason = clean
        _emit_event(sess, order.id, "ASSIGNMENT_RELEASED", actor_user_id,
                    {"domain": domain, "user_id": user_id, "reason": clean}, ts)
        return _families(order.id)

    return _run_on_order(
        session, order_id, _mut, expected_version, policy_id="RELEASE_ASSIGNMENT", actor_user_id=actor_user_id,
        scope_hash=scope_hash, request_hash=request_hash, idempotency_key=idempotency_key, now=ts,
    )


# --------------------------------------------------------------------------- #
# 사람 번호로만 보는 권한 판단. 막는 일은 부르는 쪽이 한다.
# --------------------------------------------------------------------------- #
def active_assignee_ids(session: Session, order_id: int, domain: str) -> List[int]:
    """이 주문의 그 일에 지금 배정된 사람들의 번호(작은 번호부터).

    권한은 주문에 적힌 이름이 아니라 이것으로만 본다.
    """
    _validate_domain(domain)
    rows = active_query(session, order_id, domain).with_entities(OrderAssignment.user_id)
    return sorted(uid for (uid,) in rows)


def is_assignee(session: Session, order_id: int, domain: str, user_id: int) -> bool:
    """user 가 주문·domain 의 현재 active 배정 대상인가(ID-row 기반)."""
    return user_id in active_assignee_ids(session, order_id, domain)


def can_release_assignment(
    assignment: OrderAssignment, *, actor_user_id: int, actor_role: str,
    actor_team: Optional[str],
) -> bool:
    """배정을 풀 자격이 있는지 배정 줄로 본다. 주문에 적힌 이름은 쓰지 않는다.

    * ADMIN · MANAGER: 모두 풀 수 있다.
    * ``source=SELF_CLAIM``: 스스로 맡은 그 사람만 푼다.
    * ``source=TEAM_REPLACE|INITIAL_OWNER|BACKFILL``: STAFF 는 팀으로 본다. DRAWING 은 DRAWING 팀,
      CONSTRUCTION 은 CS · SALES · CONSTRUCTION 팀, SALES 는 CS · SALES 팀.

    답만 하고 막지는 않는다.
    """
    if actor_role in ("ADMIN", "MANAGER"):
        return True
    if actor_role != "STAFF":
        return False
    if assignment.source == "SELF_CLAIM":
        return assignment.user_id == actor_user_id
    team = (actor_team or "").strip()
    if assignment.domain == "DRAWING":
        return team == "DRAWING"
    if assignment.domain == "CONSTRUCTION":
        return team_has_capability(team, ("CS", "SALES", "CONSTRUCTION"))
    if assignment.domain == "SALES":
        return team_has_capability(team, ("CS", "SALES"))
    return False
