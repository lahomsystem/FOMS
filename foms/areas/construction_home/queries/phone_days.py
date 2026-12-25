"""휴대폰 홈의 이번 주 건수와 다음 일 있는 날을 DB 에서 센다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, case, distinct, func, select, union_all

from foms.areas.construction_home.queries.tablet_days import _day_pairs
from foms.areas.construction_home.schemas.days import schedule_kinds
from foms.areas.construction_home.schemas.stages import CONSTRUCTION_DONE_STAGE_CODES
from foms.services.orders.remake_state import enabled as remake_enabled
from foms.services.orders.schedule_row_kind import kind_pair_case
from foms.services.partners.schedule_request import REQUEST_DATE_EXPR, partner_request_after
from models import Order, OrderScheduleDate


def count_week(db: Any, conds: list[Any], days: list[str]) -> dict[str, dict[str, int]]:
    """날짜마다 ``{'total', 'done'}`` — 쿼리 1번(구조 자료를 읽지 않는다).

    집 세기는 ``count_houses_by_date`` 와 같은 (주문, 날짜) 묶음이다. 끝남은 시공 줄(AS 방문 줄만인 집은 늘 남음)이고
    주문 단계가 완료 쪽일 때.
    """
    if not days:
        return {}
    pairs = _day_pairs(sorted(set(days)), with_kinds=True)
    done_id = case((and_(Order.erp_stage_code.in_(CONSTRUCTION_DONE_STAGE_CODES), pairs.c.has_cons == 1), Order.id))
    stmt = (
        select(pairs.c.day, func.count(distinct(Order.id)), func.count(distinct(done_id)))
        .select_from(pairs)
        .join(Order, Order.id == pairs.c.oid)
        .where(*conds)
        .group_by(pairs.c.day)
    )
    return {str(d): {"total": int(n), "done": int(k)} for d, n, k in db.execute(stmt).all()}


def find_next_day(db: Any, conds: list[Any], after: str) -> tuple[str | None, int]:
    """``after`` 뒤 집이 있는 가장 가까운 날과 그날 집 수 — 쿼리 1번. 없으면 ``(None, 0)``.

    일정 줄이 있는 날과 협력사 희망일(우리 시공일이 아직 없는 주문)을 한데 묶어 가장 가까운 날을 고른다."""
    dated = (
        select(OrderScheduleDate.date.label("day"), Order.id.label("oid"))
        .join(Order, Order.id == OrderScheduleDate.order_id)
        .where(OrderScheduleDate.kind.in_(schedule_kinds()), OrderScheduleDate.date > after,
               kind_pair_case(OrderScheduleDate.kind, Order, remake=remake_enabled()), *conds)
    )
    wish = select(REQUEST_DATE_EXPR.label("day"), Order.id.label("oid")).where(partner_request_after(after), *conds)
    both = union_all(dated, wish).subquery()
    stmt = (
        select(both.c.day, func.count(distinct(both.c.oid)))
        .group_by(both.c.day)
        .order_by(both.c.day.asc())
        .limit(1)
    )
    row = db.execute(stmt).first()
    return (str(row[0]), int(row[1])) if row else (None, 0)
