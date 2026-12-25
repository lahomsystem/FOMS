"""생산 첫 화면의 행에 '별도 시공' 표를 달고, 제작을 시작하지 않은 외주 시공 주문을 골라낸다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.queries.production_read_model import (
    fetch_production_current_run_ids,
)
from foms.areas.production_base.queries.separate_rows import (
    outsource_view,
    doc_of,
    has_workers,
    stored_sep_map,
)
from foms.areas.production_base.schemas.ship_dates import SHIP_WISH
from foms.areas.production_base.service.ship_dates import SHIP_LOAD, order_ship_dates
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.areas.production_base.schemas.request_dates import all_construction_dates
from foms.services.shipment.item_workers import has_empty_item
from foms.services.shipment.separate_install import (
    SeparateView,
    judge,
    judge_order,
    names_hit,
    separate_map,
)


def current_sep_map() -> dict[str, str]:
    """출고 설정의 '별도 시공' 이름표 ``{정규화한 이름: 'partner' | 'outsource'}``.

    설정은 요청 안에서 캐시된다. 요청 밖에서는 :func:`stored_sep_map` 을 쓴다.
    """
    return separate_map(load_erp_shipment_settings())


def is_outsource_sd(sd: Any, ship_kind: Any, sep_map: dict[str, str]) -> bool:
    """외주 시공 주문인지. 시공자가 모두 외주일 때만 참이고, 상차일에 놓인 지방 주문은 아니다. DB 는 읽지 않는다.

    Args:
        sd: 주문의 ``structured_data``. 읽기만 한다.
        ship_kind: 주문의 출고일 종류('상차' · '시공' · '희망일' · '').
        sep_map: :func:`current_sep_map` 의 결과. 비어 있으면 늘 False 다.
    """
    if ship_kind == SHIP_LOAD or not names_hit(sd, sep_map):
        return False
    # 품목마다 시공자를 나눈 주문에 시공자가 빈 품목이 있으면 외주로 보지 않는다. 이름을 합친 목록만 보면 빈 품목을 놓친다.
    if has_empty_item(sd):
        return False
    view = judge(sd, regional=False, loading_date=None, stage_code=None, day=None, items=[], sep_map=sep_map)
    return outsource_view(view)


def is_outsource_order(order: Any, sep_map: dict[str, str]) -> bool:
    """외주 시공 주문인지 주문으로 바로 판정한다. 출고일 종류를 구해 :func:`is_outsource_sd` 에 넘긴다.

    Args:
        order: 주문이나, ``structured_data`` · ``is_regional`` · ``shipping_scheduled_date`` · ``partner_org_id`` ·
            ``erp_stage_code`` 만 읽은 행.
        sep_map: '별도 시공' 이름표.
    """
    if not names_hit(doc_of(order), sep_map):
        return False
    ship = order_ship_dates(order)
    return is_outsource_sd(doc_of(order), ship[0][1] if ship else '', sep_map)


def day_views(order: Any, ship_kind: Any, ship_days: list[datetime.date],
              sep_map: dict[str, str]) -> dict[datetime.date, SeparateView]:
    """날마다의 별도 시공 판정 ``{날: SeparateView}``. 출고 화면이 그 주문을 세는 날과 같아야 한다.

    날은 시공일 전부이고, 시공일이 없는 협력사 주문은 희망일이다. 별도 시공 이름이 없고 상차일에 놓인 지방 주문도 아니면 판정할
    것이 없어 빈 사전을 준다.

    Args:
        order: 주문. 이미 읽은 칸만 쓴다.
        ship_kind: 행의 ``ship_kind``('시공' · '상차' · '희망일' · '').
        ship_days: 행의 ``ship_days``.
        sep_map: :func:`current_sep_map` 의 결과.
    """
    if ship_kind != SHIP_LOAD and not names_hit(doc_of(order), sep_map):
        return {}
    days = [datetime.date.fromisoformat(day) for day in all_construction_dates(doc_of(order))]
    if not days and ship_kind == SHIP_WISH:
        days = list(ship_days[:1])
    return {day: judge_order(order, day, sep_map) for day in days}


def sep_on(row: dict[str, Any], day: Optional[datetime.date]) -> Optional[dict[str, Any]]:
    """그날 별도 시공이면 ``{'badges': [{'k': 종류, 'w': 배지 글}], 'who': 별도 시공 이름}``, 아니면 None.

    배지 글은 한국어('지방 상차' · '협력사 시공' · '외주 시공')이고, 다른 말로 옮기는 일은 템플릿의 ``T()`` 가 한다.
    """
    view = (row.get('sep_days') or {}).get(day) if day is not None else None
    if view is None or not view.separate:
        return None
    return {'badges': [{'k': kind, 'w': label} for kind, label in view.badges], 'who': ' · '.join(view.separate_names)}


def attach_separate(rows: Iterable[dict[str, Any]], by_id: dict[Any, Any], sep_map: dict[str, str]) -> None:
    """행마다 별도 시공 값을 바로 단다. ``sep_days`` 는 날마다의 판정, ``sep_out`` 은 외주 시공 주문인지, ``sep`` 은 출고일의 표다.

    같은 행을 다른 날짜 칸에도 보일 때는 ``production_home_days._pane_row`` 가 그날에 맞춰 ``sep`` 을 다시 단다.
    """
    for row in rows:
        order = by_id.get(row.get('id'))
        if order is None:
            continue
        kind = row.get('ship_kind')
        row['sep_days'] = day_views(order, kind, list(row.get('ship_days') or []), sep_map)
        row['sep_out'] = is_outsource_sd(doc_of(order), kind, sep_map)
        row['sep'] = sep_on(row, row.get('ship_due'))


def split_separate(rows: list[dict[str, Any]], by_id: dict[Any, Any],
                   out: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """첫 화면 행에 별도 시공 값을 달고, 제작을 시작하지 않은 외주 시공 주문은 뺀다. 남은 행은 들어온 순서 그대로다.

    뺀 행은 ``out`` 에 담긴다. ``production_home_days`` 가 그 시공일 칸에 알림 줄로 보여 준다. 이미 시작한 외주 주문은 남기고
    배지만 단다.

    Args:
        rows: ``build_production_home`` 이 만든 행. ``ship_*`` 와 ``home_has_run`` 이 이미 달려 있어야 한다.
        by_id: 주문 id → 주문.
        out: 뺀 행을 담을 목록. 없으면 버린다.
    """
    if not rows:
        return rows
    attach_separate(rows, by_id, current_sep_map())
    keep: list[dict[str, Any]] = []
    for row in rows:
        if row.get('sep_out') and not row.get('home_has_run'):
            if out is not None:
                out.append(row)
            continue
        keep.append(row)
    return keep


def drop_unmade_outsource(db: Any, orders: list[Any]) -> list[Any]:
    """취소된 주문에서 제작을 시작하지 않은 외주 시공 주문을 뺀다. 남은 주문은 들어온 순서 그대로다.

    만들지 않은 주문에 "만들던 것은 멈춰 주세요"가 뜨지 않게 한다. 이미 시작한 주문은 멈춰야 하므로 남긴다. 외주 시공 주문이
    있을 때만 지금 회차를 한 번 읽는다.
    """
    named = [order for order in orders if has_workers(doc_of(order))]
    if not named:
        return orders
    sep_map = current_sep_map()
    outs = [order for order in named if is_outsource_order(order, sep_map)]
    if not outs:
        return orders
    started = fetch_production_current_run_ids(db, outs)
    gone = {order.id for order in outs if order.id not in started}
    return [order for order in orders if order.id not in gone]


def unmade_outsource(db: Any, order: Any) -> bool:
    """제작을 시작하지 않은 외주 시공 주문인지. 요청 밖에서 도는 현장 알람 '시공일 바뀜'이 쓴다.

    요청 캐시가 없으므로 저장된 설정을 :func:`stored_sep_map` 으로 읽는다. 시공자가 없으면 DB 를 읽지 않는다.
    """
    if not has_workers(doc_of(order)) or not is_outsource_order(order, stored_sep_map(db)):
        return False
    return int(order.id) not in fetch_production_current_run_ids(db, [order])
