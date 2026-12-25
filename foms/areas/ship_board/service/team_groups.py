"""시공팀 묶음 머리의 건수 · 자수 · 남은 자리를 셈한다."""

from typing import Any

from foms.areas.ship_assign.service.order_days import (
    _normalize_worker_name,
    order_spec_units,
    visible_spec_units,
)
from foms.areas.ship_assign.service.separate_install import names_sd, row_names_sd
from foms.areas.ship_board.queries.panel import construction_orders_on
from foms.areas.ship_board.service.page_parts import _elsewhere_text


def _group_key(row: Any) -> str:
    """줄이 들어갈 묶음 이름. 별도 시공과 같이 든 주문은 첫 우리 이름, 그 밖은 첫 시공자, 아무도 없으면 ''."""
    view = getattr(row, 'shipment_separate', None)
    if view is not None and view.our_names:
        return view.our_names[0]
    workers = (row_names_sd(row).get('shipment') or {}).get('construction_workers') or []
    return next((name for name in (str(w or '').strip() for w in workers) if name), '')


def _group_sums(rows: list) -> dict[str, dict]:
    """묶음마다 줄의 자수와 건수를 더한다. 별도 시공 줄은 빼고, 같이 든 주문은 우리 품목 자수만 센다."""
    sums: dict[str, dict] = {}
    for row in rows:
        view = getattr(row, 'shipment_separate', None)
        if view is not None and view.separate:
            continue
        units = visible_spec_units(row)
        slot = sums.setdefault(_group_key(row), {'units': 0.0, 'count': 0})
        slot['units'] += max(units - view.separate_units, 0.0) if view is not None else units
        slot['count'] += 1
    return sums


def _group_entry(units: float, count: int, capacity: float | None, other: str) -> dict:
    """묶음 머리 하나에 보일 값. 설정에 없는 팀은 정원과 잔여가 None 이다."""
    return {
        'units': f"{units:.1f}",
        'count': count,
        'capacity': None if capacity is None else f"{capacity:.1f}",
        'remaining': None if capacity is None else f"{capacity - units:.1f}",
        'other': other,
    }


def _compute_shipment_team_group_meta(rows: list, worker_settings: list, sheet: dict | None = None) -> dict:
    """PC 표의 시공팀 묶음 머리마다 자수 합계 · 건수 · 정원 · 잔여를 낸다. 쿼리는 쓰지 않는다.

    하루치 출고표(``sheet``)를 넘기면 사람 묶음의 합계 · 건수 · 잔여는 이름판 숫자와 같은 그 사람 몫이고,
    다른 묶음에 선 그 사람 주문은 ``other`` 에 "1건은 ○○ 묶음에"로 적는다. 시공자가 없는 묶음은 늘 줄을 더한 값이다.

    Args:
        rows: 표와 같은 차례로 늘어선 주문.
        worker_settings: normalize_erp_shipment_workers 결과.
        sheet: build_tablet_day_sheet 결과. 없으면 줄을 더한 값을 쓴다.

    Returns:
        {묶음 이름: {'units': '12.5', 'count': 3, 'capacity': '40.0'|None, 'remaining': '27.5'|None, 'other': 글}}.
        묶음 이름 '' 은 시공자가 없는 묶음이다.
    """
    capacities = {
        _normalize_worker_name(w['name']): float(w.get('capacity') or 0)
        for w in worker_settings if w.get('name')
    }
    people = {_normalize_worker_name(p['name']): p for p in (sheet or {}).get('people') or []}
    other = {_normalize_worker_name(g['key']): g.get('elsewhere') for g in (sheet or {}).get('groups') or [] if g.get('key')}
    meta: dict[str, dict] = {}
    for key, slot in _group_sums(rows).items():
        norm = _normalize_worker_name(key)
        own = (people.get(norm) if key else None) or slot
        meta[key] = _group_entry(float(own['units']), int(own['count']), capacities.get(norm),
                                 _elsewhere_text(other.get(norm)) if key else '')
    return meta


def _worker_shares(order: Any, day: str) -> dict[str, float]:
    """그날 주문 하나의 자수를 시공자 수로 똑같이 나눈 몫. 같은 이름은 한 번만, 설정에 없는 이름도 센다."""
    # 시공 일정으로 읽은 주문이라 AS 를 받았어도 본 시공자 칸을 본다(다시 시공하는 날이면 지금 시공자 칸).
    workers = (names_sd(order.structured_data, False, day).get('shipment') or {}).get('construction_workers') or []
    names = list(dict.fromkeys(n for n in (_normalize_worker_name(w) for w in workers) if n))
    if not names:
        return {}
    return dict.fromkeys(names, order_spec_units(order, target_date=day) / len(names))


def compute_team_remaining_units_for_date(db, target_date: str | None, worker_settings: list) -> dict[str, float]:
    """그날 시공팀마다 남은 자수(정원 - 쓴 자수). 그날 주문은 한 번에 읽는다.

    Args:
        db: SQLAlchemy 세션.
        target_date: 'YYYY-MM-DD' 시공일. None 이면 남은 자수가 정원 그대로다.
        worker_settings: normalize_erp_shipment_workers 결과.

    Returns:
        {팀 이름: 남은 자수}.
    """
    named = [w for w in worker_settings if w.get('name')]
    remaining: dict[str, float] = {w['name']: float(w.get('capacity') or 0) for w in named}
    if not target_date:
        return remaining
    name_by_norm = {_normalize_worker_name(w['name']): w['name'] for w in named}
    for order in construction_orders_on(db, target_date):
        for norm, share in _worker_shares(order, target_date).items():
            if norm in name_by_norm:
                remaining[name_by_norm[norm]] -= share
    return remaining
