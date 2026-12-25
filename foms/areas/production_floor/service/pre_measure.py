"""실측 단계 주문의 "실측 전" 줄. 날짜 장의 '도면 · 컨펌 기다림' 칸에 선다.

출고 화면은 시공일이 잡힌 실측 단계 주문도 센다. 생산 화면의 출고 숫자가 그것과 같아지도록 이 줄도 센다('만들 것'에는 안 센다).
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.areas.production_base.service.drawing_arrival import (
    deadline_fields,
    drawing_deadline,
    drawing_people,
)
from foms.areas.production_base.service.production_dashboard_display import (
    _production_first_item,
    _production_product_label,
)
from foms.areas.production_base.service.production_home_read_model import _by_parts
from foms.areas.production_base.service.separate_rows import (
    attach_separate,
    current_sep_map,
)
from foms.areas.production_base.service.ship_dates import (
    pane_key,
    placed_days,
    ship_fields,
)
from foms.areas.production_floor.service.ship_row import (
    customer_label,
    dict_in,
    put_ship_day,
)
from foms.services.orders.manager_names import manager_label_from_parties

#: 줄의 단계 글 · 막힌 까닭 글.
PRE_MEASURE_LABEL = '실측 전'


def _on_day_pane(days: Iterable[datetime.date], today: datetime.date) -> bool:
    """놓을 날 가운데 그날 장(날 열쇠 'YYYY-MM-DD')이 하나라도 있나."""
    return any(pane_key(day, today) == day.isoformat() for day in placed_days(days, today))


def pre_measure_row(order: Any, today: datetime.date) -> dict[str, Any] | None:
    """실측 단계 주문 하나 → 기다림 칸 줄. 칸 이름은 첫 화면 기다림 줄과 같다.

    이 줄도 '시공만' 알림 줄(``build_only_days``)도 설 그날 장이 없으면 None. 알림 줄만 서는 주문(지방 상차일이 오늘이거나 지난 날)도
    돌려준다. 어느 장에 놓을지는 ``production_home_days`` 가 정한다.
    """
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    ship = ship_fields(order, today)
    if not (_on_day_pane(ship['ship_days'], today) or _on_day_pane(ship['build_only_days'], today)):
        return None
    parties = dict_in(sd, 'parties')
    row: dict[str, Any] = {
        'id': order.id, 'structured_data': sd, 'home_pre': True,
        'customer_name': customer_label(order, parties),
        'manager_name': manager_label_from_parties(parties) or '-',
        'orderer_name': str(dict_in(parties, 'orderer').get('name') or '').strip() or None,
        'v3_product_label': _production_product_label(_production_first_item(sd)[1]) or '품목 없음',
        'home_view': 'wait', 'home_stage': PRE_MEASURE_LABEL, 'home_stage_sub': '영업', 'home_steps': [],
        'has_changes': False, 'home_alerts': [], 'change_line': '', 'drawing_label': '도면 없음',
        'construction_date': getattr(order, 'erp_construction_date', None),
    }
    put_ship_day(row, order, ship, today)
    row.update(day_key=row['ship_due'].isoformat() if row['ship_due'] else 'none', by_parts=_by_parts(row))
    row.update(deadline_fields(drawing_deadline(row['ship_due']) if row['ship_due'] else None, today))
    row['dw_blocker'] = {'key': 'measure', 'label': PRE_MEASURE_LABEL, 'none': False}
    row['dw_people'] = drawing_people(sd, row['manager_name'])
    return row


def pre_measure_rows(orders: Iterable[Any], today: datetime.date) -> list[dict[str, Any]]:
    """실측 단계 주문들 → 그날 장에 설 "실측 전" 줄(주문 번호 순).

    별도 시공 칸도 첫 화면 줄과 같은 판정으로 단다. 별도 시공인 날은 '별도'로 세고, 외주 시공 주문(``sep_out``)은 기다림 칸 대신
    그 시공일 장의 외주 알림 줄로 선다.
    """
    ordered = sorted(orders, key=lambda o: int(o.id))
    rows = [row for row in (pre_measure_row(order, today) for order in ordered) if row is not None]
    if rows:
        attach_separate(rows, {order.id: order for order in ordered}, current_sep_map())
    return rows
