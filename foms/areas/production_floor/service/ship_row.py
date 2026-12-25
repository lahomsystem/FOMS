"""날짜 장에 서는 주문 줄의 이름 칸과 출고일 칸. '실측 전' 줄과 '취소' 줄이 함께 쓴다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.home_day import production_home_day
from foms.areas.production_base.service.production_home_read_model import _load_mark
from foms.areas.production_base.service.ship_dates import SHIP_LOAD, loading_day


def dict_in(doc: dict[str, Any], key: str) -> dict[str, Any]:
    """``doc[key]`` 가 사전이면 그대로, 아니면 빈 사전."""
    value = doc.get(key)
    return value if isinstance(value, dict) else {}


def customer_label(order: Any, parties: dict[str, Any]) -> str:
    """줄에 적을 손님 이름. 주문서에 없으면 주문 칸의 이름, 그것도 없으면 '-'."""
    return str(dict_in(parties, 'customer').get('name') or getattr(order, 'customer_name', '') or '').strip() or '-'


def put_ship_day(row: dict[str, Any], order: Any, ship: dict[str, Any], today: datetime.date) -> None:
    """``row`` 에 출고일 칸(``ship``)과 시공일 표를 채운다. 지방 상차 표의 글은 생산 줄과 같고, 남은 날은 상차일까지 센다."""
    row.update(ship)
    load = loading_day(getattr(order, 'shipping_scheduled_date', None)) if (row['ship_mark'] or {}).get('k') == SHIP_LOAD else None
    if load is not None:
        row['ship_mark'] = _load_mark(row['ship_mark'], load, row['build_day'], today)
    head = production_home_day(row['build_day'], today)
    row.update(day_label=head['label'], day_sub=head['sub'], day_is_today=head['is_today'])
