"""현황판 위쪽 숫자와 첨부 수, 담당 직원 이름을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, Iterable, NamedTuple

from sqlalchemy import case, func, or_

from foms.services.erp_policy import STAGE_SQL_FILTER_MAP
from models import Order, OrderAttachment, User


class AlertConditions(NamedTuple):
    """알림마다 그 알림이 붙는 주문을 고르는 SQL 조건."""

    measurement_d4: Any
    construction_d3: Any
    production_d2: Any
    imminent: Any
    drawing_overdue: Any


def count_orders_by_stage(stats_query, alerts: AlertConditions) -> list[Any]:
    """단계마다 주문 수와 알림이 붙은 주문 수를 센다. 해당하는 주문이 없으면 0이다."""
    stage = _stage_label()
    return (
        stats_query
        .with_entities(
            stage.label('bucket'),
            func.count(Order.id).label('cnt'),
            _count_where(Order.erp_urgent == True).label('urgent_cnt'),  # is_(True) 는 다른 SQL 이 된다.
            _count_where(alerts.measurement_d4).label('measurement_d4_cnt'),
            _count_where(alerts.construction_d3).label('construction_d3_cnt'),
            _count_where(alerts.production_d2).label('production_d2_cnt'),
            _count_where(alerts.imminent).label('imminent_cnt'),
            _count_where(alerts.drawing_overdue).label('overdue_cnt'),
        )
        .group_by(stage)
        .all()
    )


def _stage_label() -> Any:
    """단계 코드를 화면의 단계 이름으로 바꾸는 SQL. 단계가 비어 있으면 주문접수로 센다."""
    return case(
        (Order.erp_stage_code.is_(None), '주문접수'),
        *(
            # 표의 값은 JSON 글에서 찾으려고 따옴표까지 적은 것이라, 칸과 견줄 때는 따옴표를 뗀다.
            (Order.erp_stage_code.in_([code.strip('"') for code in codes]), label)
            for label, codes in STAGE_SQL_FILTER_MAP.items()
        ),
        else_='기타',
    )


def _count_where(condition: Any) -> Any:
    return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)


def count_orders_on_day(stats_query, day: str) -> int:
    """그날 실측이나 시공이 있는 주문을 센다."""
    return stats_query.filter(
        or_(
            Order.erp_measurement_date == day,
            Order.erp_construction_date == day,
        )
    ).count()


def count_attachments(db, order_ids: list[int]) -> dict[int, int]:
    """주문 번호 -> 첨부 수. 첨부가 없는 주문은 빠진다."""
    rows = (
        db.query(OrderAttachment.order_id, func.count(OrderAttachment.id).label('cnt'))
        .filter(OrderAttachment.order_id.in_(order_ids))
        .group_by(OrderAttachment.order_id)
        .all()
    )
    return {row.order_id: row.cnt for row in rows}


def read_user_names(db, user_ids: Iterable[int]) -> dict[int, str]:
    """직원 번호 -> 이름. 이름이 빈 직원은 뺀다."""
    users = db.query(User).filter(User.id.in_(user_ids)).all()  # perf-ok: 한 쪽에 보이는 주문의 담당자만 읽는다.
    return {user.id: user.name for user in users if user.name}
