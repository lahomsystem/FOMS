"""주문 한 건의 일정과 준비 상태를 읽는 작은 규칙."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, distinct, false, func, or_

from foms.areas.board.queries.tower import _SELF_MEASURE_DONE_SQL
from foms.services.erp_display import _erp_get_stage, manager_display_name
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from foms.services.orders.balance_due import balance_due
from foms.services.orders.erp_policy_constants import STAGE_NAME_TO_CODE
from foms.services.orders.glance_rules import INSTALL_READY_CODES, man_label
from foms.services.partners.schedule_request import (
    partner_request_on,
    pending_request_counts,
)
from foms.services.shipment_dashboard_helpers import shipment_as_visit_condition
from models import Order, OrderScheduleDate

DOW_KR = ["월", "화", "수", "목", "금", "토", "일"]
_DONE_CODES = ("COMPLETED", "AS_COMPLETED")


def _sched_any(kind: str, dates: list[str]):
    """order_schedule_dates(kind)가 dates 중 하나에 걸리는 주문 EXISTS 술어.

    Args:
        kind: 일정 종류('measurement'|'construction' 등).
        dates: 'YYYY-MM-DD' 문자열 목록.

    Returns:
        SQLAlchemy EXISTS 술어(복수 일정 주문도 각 날짜에 모두 걸린다).
    """
    return Order.schedule_dates.any(
        and_(OrderScheduleDate.kind == kind, OrderScheduleDate.date.in_(list(dates)))
    )


def _construction_on(dates: list[str]):
    """시공 술어: 우리 시공일 + 확정 대기 협력사 희망 시공일(시공은 우리가 한다 — 사용자 결정 2026-10-28)."""
    return or_(_sched_any('construction', dates), partner_request_on(dates))


def _measure_on(dates: list[str]):
    """실측일 술어: 복수 일정 포함 + 자가실측 4체크 완료 주문 제외.

    Args:
        dates: 'YYYY-MM-DD' 문자열 목록.

    Returns:
        SQLAlchemy 술어(실측 대시보드 패널 카운트와 동일 모집단).
    """
    return and_(_sched_any('measurement', dates), ~_SELF_MEASURE_DONE_SQL)


def _measure_assigned(order: Any, sd: dict) -> bool:
    """실측 담당이 배정됐는지 (영업 배정 user_ids 또는 담당자명)."""
    assignments = sd.get("assignments") or {}
    if assignments.get("sales_assignee_user_ids"):
        return True
    manager = manager_display_name(sd.get("parties")) or getattr(order, "manager_name", None)
    return bool(str(manager or "").strip())


def _stage_code_of(order: Any, sd: dict) -> str:
    code = getattr(order, "erp_stage_code", None)
    if code:
        return str(code)
    stage = _erp_get_stage(order, sd)
    return STAGE_NAME_TO_CODE.get(stage, stage or "")


def _cust_name(order: Any, sd: dict) -> str:
    return ((sd.get("parties") or {}).get("customer") or {}).get("name") or f"#{order.id}"


def _measure_readiness(order: Any, sd: dict) -> tuple[str, str]:
    """실측 칩: 담당이 없을 때만 '담당 미배정'. 배정됐으면 칩 없음(빈 라벨) — 전 행 '준비완료'는 정보가 없다."""
    if _measure_assigned(order, sd):
        return ("ok", "")
    return ("warn", "담당 미배정")


def _construction_readiness(order: Any, sd: dict, *, day_offset: int = 0) -> tuple[str, str]:
    """시공 칩 — 할 일이 있을 때만 붙인다.

    Args:
        order: Order.
        sd: structured_data.
        day_offset: 시공일 − 오늘(일). 지난 날(<0)은 칩 없음. 출고 전 단계(설치 단계 미도달)는
            오늘·내일(0·1)만 '출고 전'(위험) — 먼 날짜의 출고 전은 정상 진행이다. [잔금 확인]한 주문에는 잔금 칩을 붙이지 않는다.

    Returns:
        (상태, 라벨). 출고된 주문에 잔금이 남았으면 ('warn', '잔금 48만'). 할 일 없으면 ('ok', '').
    """
    if day_offset < 0:
        return ("ok", "")
    if _stage_code_of(order, sd) not in INSTALL_READY_CODES:
        return ("risk", "출고 전") if day_offset <= 1 else ("ok", "")
    balance = balance_due(sd)
    if balance > 0:
        return ("warn", f"잔금 {man_label(balance)}")
    return ("ok", "")


def _day_counts(base: Any, date_strs: list[str]) -> tuple[dict, dict, dict]:
    """날짜별 (실측, 시공, AS 방문) 주문 수. 복수 일정 주문은 각 날짜에 모두 잡힌다.

    order_schedule_dates 조인 집계 — 실측 대시보드 패널·출고 대시보드와 같은 모집단.
    시공 수에는 확정 대기 협력사 희망 시공일(:func:`_construction_on`)도 더한다.

    Args:
        base: 타워 base 쿼리.
        date_strs: 'YYYY-MM-DD' 목록.

    Returns:
        ({날짜: 실측 수}, {날짜: 시공 수}, {날짜: AS 수}).
    """
    if not date_strs:
        return {}, {}, {}

    def _count_by(*conds):
        return dict(
            base.join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
            .filter(OrderScheduleDate.date.in_(date_strs), *conds)
            .with_entities(OrderScheduleDate.date, func.count(distinct(Order.id)))
            .group_by(OrderScheduleDate.date)
            .all()
        )

    meas_by = _count_by(OrderScheduleDate.kind == 'measurement', ~_SELF_MEASURE_DONE_SQL)
    cons_by = _count_by(OrderScheduleDate.kind == 'construction')
    for day, n in pending_request_counts(base, date_strs).items():
        cons_by[day] = int(cons_by.get(day, 0) or 0) + n
    as_by = _count_by(shipment_as_visit_condition(OrderScheduleDate.kind))
    return meas_by, cons_by, as_by


def _unshipped_construction_by(base: Any, date_strs: list[str]) -> dict:
    """날짜별 '출고 전' 시공 수 — 시공 일정은 있는데 단계가 시공 준비 완료 전인 주문."""
    if not date_strs:
        return {}
    return dict(
        base.join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
        .filter(
            OrderScheduleDate.kind == 'construction',
            OrderScheduleDate.date.in_(date_strs),
            or_(Order.erp_stage_code.is_(None), Order.erp_stage_code.notin_(INSTALL_READY_CODES)),
        )
        .with_entities(OrderScheduleDate.date, func.count(distinct(Order.id)))
        .group_by(OrderScheduleDate.date)
        .all()
    )


def _pill_label(won: int | None) -> str:
    """달력 칸 출고가 알약용 짧은 글 — 1억 이상은 '1.23억'(폭 40px 폰 칸에서 '1억 2,300만' 이 넘친다)."""
    if won and won >= 100_000_000:
        return f"{won / 100_000_000:.2f}".rstrip("0").rstrip(".") + "억"
    return man_label(won)


def _as_visit_order_ids_for_date(base: Any, date_iso: str) -> list[int]:
    rows = (
        base.join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
        .filter(
            shipment_as_visit_condition(OrderScheduleDate.kind),
            OrderScheduleDate.date == date_iso,
        )
        .with_entities(distinct(Order.id))
        .all()
    )
    return [int(r[0]) for r in rows]


def _today_total(base: Any, today_iso: str) -> int:
    """오늘 실측/시공/AS 약속 전체 건수 (표시 limit과 무관한 정확 카운트, 복수 일정 포함)."""
    as_ids = _as_visit_order_ids_for_date(base, today_iso)
    return int(
        base.filter(
            or_(
                _measure_on([today_iso]),
                _construction_on([today_iso]),
                Order.id.in_(as_ids) if as_ids else false(),
            )
        ).count()
        or 0
    )


def _inbound_count(base: Any) -> int:
    """신규 접수 대기 = ERP 단계 RECEIVED (큐 링크 stage=주문접수와 동일 기준)."""
    return int(base.filter(Order.erp_stage_code.in_(["RECEIVED"])).count() or 0)


def _mine_open_count(base: Any, current_user: Any, *, base_is_mine: bool = False) -> int:
    if not current_user:
        return 0
    conds = build_mine_sql_filter(current_user)
    if not conds:
        return 0
    # 단계 조건까지 먼저 붙인 범위를 갈래에 넣는다(HYBRID, 결과는 OR 과 같다)
    scoped = base.filter(or_(Order.erp_stage_code.is_(None), Order.erp_stage_code.notin_(_DONE_CODES)))
    if base_is_mine:
        # base 가 이미 _apply_mine_only 로 내 담당만이다. 같은 mine 절을 또 걸면 범위(첫 mine 절 포함)가
        # 갈래마다 복제돼 ADMIN(all 범위 16갈래)에서 4.4초가 걸렸다(2026-10-20 스테이징 실측, 결과는 같다).
        return int(scoped.count() or 0)
    return int(scoped.filter(mine_membership_clause(conds, scope_conds=[scoped.whereclause])).count() or 0)


def _apply_mine_only(base: Any, current_user: Any) -> Any:
    """내작업 토글 ON: 타워 base를 현재 사용자 담당분으로 축소."""
    if not current_user:
        return base
    conds = build_mine_sql_filter(current_user)
    if not conds:
        return base
    mine = base.filter(mine_membership_clause(conds, scope_conds=[base.whereclause]))
    # 타워는 이 base 로 질의 18개를 낸다. mine 절(도면 문서 전체 ILIKE 갈래 포함)을 매번 다시 풀면
    # ADMIN 에서 mine 끔 대비 계산이 약 0.5초 늘었다(2026-10-21 스테이징) — 주문 번호를 한 번만 구한다.
    ids = [row[0] for row in mine.with_entities(Order.id).all()]
    return base.filter(Order.id.in_(ids)) if ids else base.filter(false())
