"""쉬려는 날에 잡힌 일정을 읽는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.areas.dayoff.queries.schedule import construction_rows_between, construction_rows_on
from foms.areas.ship_assign.service.item_workers import (
    ORDER_WORKERS_KEY,
    norm_name,
    order_names,
)

__all__ = ["worker_day_counts", "worker_work_dates"]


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
    for order_id, day, workers in construction_rows_on(db, wanted):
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
    rows = construction_rows_between(db, start.isoformat(), end.isoformat())
    return sorted({str(day) for _oid, day, workers in rows if me in _names_key(workers)})
