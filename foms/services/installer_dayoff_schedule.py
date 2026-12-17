"""휴무 신청이 보는 시공 일정 — 그날 이 기사님 시공이 몇 곳 잡혔나 · 내 시공 날(설계서 2026-12-17-installer-dayoff-and-notices §1).

주문 → 날짜는 출고 대시보드와 같은 일정 표(``order_schedule_dates`` 의 ``construction`` 줄), 주문 → 사람은 출고 화면과 같은
주문 시공자 칸(:func:`~foms.services.shipment.item_workers.order_names` — 품목 시공자를 합친 목록)이다. 주문 자료를 통째로
싣지 않고 시공자 칸(JSON 칸 하나)만 읽는다(:mod:`foms.services.shipment.separate_day_counts` 와 같은 길). 부를 때마다 쿼리 한 번.
"""
from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.services.shipment.item_workers import ORDER_WORKERS_KEY, norm_name, order_names
from models import Order, OrderScheduleDate

__all__ = ["worker_day_counts", "worker_work_dates"]

#: 주문 시공자 칸 — 주문 자료를 통째로 싣지 않고 이 칸만 읽는다.
_WORKERS = Order.structured_data["shipment"][ORDER_WORKERS_KEY]


def _construction_rows(db: Any, *conds: Any) -> list[tuple[Any, Any, Any]]:
    """살아 있는 ERP 주문의 시공 일정 줄 ``(주문 번호, 날짜, 시공자 칸)`` — 쿼리 한 번."""
    return (
        db.query(Order.id, OrderScheduleDate.date, _WORKERS)
        .join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
        .filter(Order.active_filter(), Order.is_erp_order.is_(True),
                OrderScheduleDate.kind == "construction", *conds)
        .all()
    )


def _names_key(workers: Any) -> set[str]:
    """시공자 칸 값 → 견줄 열쇠 묶음(:func:`order_names` 와 같은 읽기 규칙)."""
    return {norm_name(n) for n in order_names({"shipment": {ORDER_WORKERS_KEY: workers}})}


def worker_day_counts(db: Any, dates: Iterable[str]) -> dict[str, dict[str, int]]:
    """날짜마다 기사님별 잡힌 시공 주문 수.

    Args:
        db: 세션.
        dates: 'YYYY-MM-DD' 목록(신청한 날만 — 범위를 넓히지 않는다).

    Returns:
        ``{날짜: {견줄 이름: 주문 수}}``. 시공이 없는 날은 열쇠가 없다.
    """
    wanted = sorted({str(d) for d in dates if d})
    if not wanted:
        return {}
    seen: set[tuple[int, str]] = set()
    out: dict[str, dict[str, int]] = {}
    for order_id, day, workers in _construction_rows(db, OrderScheduleDate.date.in_(wanted)):
        key = (int(order_id), str(day))
        if key in seen:  # 한 주문이 그날 줄을 여러 개 가져도 한 곳으로 센다.
            continue
        seen.add(key)
        per_day = out.setdefault(str(day), {})
        for name in _names_key(workers):
            per_day[name] = per_day.get(name, 0) + 1
    return out


def worker_work_dates(db: Any, worker_name: str, start: datetime.date, end: datetime.date) -> list[str]:
    """이 기사님 시공이 잡힌 날(``start`` ~ ``end``, 양끝 포함), 날짜 차례.

    Args:
        db: 세션.
        worker_name: 출고 설정 시공자 이름.
        start: 첫날.
        end: 끝날.

    Returns:
        'YYYY-MM-DD' 목록(중복 없음).
    """
    me = norm_name(worker_name)
    if not me or end < start:
        return []
    rows = _construction_rows(db, OrderScheduleDate.date >= start.isoformat(),
                              OrderScheduleDate.date <= end.isoformat())
    return sorted({str(day) for _oid, day, workers in rows if me in _names_key(workers)})
