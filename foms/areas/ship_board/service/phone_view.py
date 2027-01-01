"""휴대폰 출고 화면에 보일 것을 모은다."""

from __future__ import annotations

import datetime
from typing import Any, Callable, Iterable, Optional

from sqlalchemy import case, or_
from sqlalchemy.orm import load_only

from foms.areas.ship_assign.service.order_days import shipment_as_visit_condition
from foms.areas.ship_board.service.day_sheet import build_tablet_day_sheet
from foms.areas.ship_board.service.phone_rows import (
    SEARCH_LIMIT,
    day_label,
    day_view,
    mine_days,
    not_my_day,
    search_days,
)
from foms.areas.ship_board.service.phone_scope import VIEW_ALL, VIEW_MINE, PhoneScope
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.erp_shipment_settings import normalize_separate_installers
from foms.services.shipment.packing_factory import packing_glance
from foms.services.shipment.search_list import undated_pairs
from models import Order, OrderScheduleDate


def search_pairs(scoped_query: Any, *, today: datetime.date, columns: tuple, limit: int = SEARCH_LIMIT) -> list[tuple]:
    """검색어에 맞는 (주문, 날짜) 짝 — 가까운 날부터 ``limit`` 짝. 나갈 날이 없는 주문은 맨 뒤에 온다.

    가까운 날 = 오늘 이후(오늘 포함) 이른 날부터, 그다음 지난날 늦은 날부터 — 지금 폰 검색이 고르던 "가장 가까운 하루"
    (``pick_shipment_search_focus_date``)와 같은 차례. 같은 날 시공 · AS 방문이 겹친 주문은 한 짝.

    Args:
        scoped_query: 출고 범위 · 검색어 · 협력사 · 프리랜서 조건까지 건 ``db.query(Order)``.
        today: KST 오늘.
        columns: 줄이 읽는 주문 칸(라우트 ``SHIPMENT_ROW_COLUMNS``) — ``structured_data`` 와 같이 한 번에 싣는다.
        limit: 짝 상한.

    Returns:
        ``[(Order, 'YYYY-MM-DD')]`` 가까운 날부터. 나갈 날이 없으면 날짜가 ``''`` 다.
    """
    today_iso = today.isoformat()
    sub = (
        scoped_query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
        .filter(
            or_(shipment_as_visit_condition(OrderScheduleDate.kind),
                OrderScheduleDate.kind == 'construction'),
        )
        .with_entities(OrderScheduleDate.order_id.label('oid'), OrderScheduleDate.date.label('day'))
        .distinct()
        .subquery()
    )
    past = case((sub.c.day < today_iso, 1), else_=0)
    upcoming = case((sub.c.day >= today_iso, sub.c.day), else_=None)
    query = (
        scoped_query.session.query(Order, sub.c.day)
        .join(sub, Order.id == sub.c.oid)
        .options(load_only(*columns, Order.structured_data))
        .order_by(past.asc(), upcoming.asc(), sub.c.day.desc(), Order.id.asc())
        .limit(limit)
    )
    pairs = [(order, str(day)) for order, day in query.all()]
    return pairs + undated_pairs(scoped_query, columns=columns, limit=limit - len(pairs))


def _packing_split_any(orders: list) -> bool:
    """공장 꼴 패킹 단추가 하나라도 있나 — 있으면 패킹 공장 준비물 조각을 싣는다(지금 카드 화면과 같은 조건)."""
    return any(packing_glance(getattr(o, 'structured_data', None)) for o in orders)


def _item_factory_any(orders: Iterable[Any]) -> bool:
    """제품 줄 공장 칩이 하나라도 있나 — 있으면 공장 칩 모양 파일을 싣는다(2공장 주문이 있는 날만, 쿼리 0)."""
    return any(getattr(o, 'shipment_item_factory', None) for o in orders)


def _day_part(rows: list, *, worker_settings: list, settings: dict, day: Optional[str]) -> dict[str, Any]:
    """하루 출고표 몫 — 라우트가 칸을 붙인 줄로 하루치 출고표 묶음을 만들어 화면 묶음으로 편다(쿼리 0)."""
    # 이름판 '별도 시공' 묶음 — PC · 태블릿처럼 별도 상자 이름을 넘겨야
    # 폰 세부 창 이름판에도 별도 이름이 sep 표식과 함께 실린다(빠지면 폰에서 별도 시공을 고를 수 없다).
    sheet = build_tablet_day_sheet(rows, worker_settings, day, as_technicians=settings.get('as_technicians'),
                                   separate=True,
                                   separate_installers=normalize_separate_installers(settings.get('separate_installers')))
    part = day_view(sheet)
    part['people'] = sheet['people']  # 폰 세부 창 이름판([시공자 고르기])이 읽는다 — 하루치 출고표와 같은 값(쿼리 0)
    return part


def _settings_people(worker_settings: list, separate_installers: list | None = None) -> list[dict[str, Any]]:
    """하루 출고표가 아닌 화면('내 주문' · 검색)의 이름판 사람 목록 — 설정 시공자를 건수 없이 싣고, 맨 끝에 별도 시공
    이름을 종류 표식(sep)과 함께 싣는다(이미 읽은 값, 쿼리 0)."""
    out = []
    seen = set()
    for i, w in enumerate(worker_settings or []):
        name = str((w or {}).get('name') or '').strip()
        if name:
            cap = (w or {}).get('capacity')
            seen.add(name)
            out.append({'name': name, 'count': 0, 'units': 0, 'capacity': float(cap) if cap is not None else None,
                        'over': False, 'off': False, 'color_index': i % 10 + 1, 'in_settings': True})
    for entry in normalize_separate_installers(separate_installers):
        name = entry['name']
        if name in seen:
            out = [p for p in out if p['name'] != name]
        seen.add(name)
        out.append({'name': name, 'count': 0, 'units': 0, 'capacity': None, 'over': False, 'off': False,
                    'color_index': len(out) % 10 + 1, 'in_settings': True, 'sep': entry['kind']})
    return out


def _phone_rows(ship_phone: dict[str, Any]) -> list[dict[str, Any]]:
    """화면에 그릴 줄 사전 전부(날짜 묶음 · 하루 출고표 묶음)."""
    rows = [r for d in ship_phone.get('days') or [] for r in d.get('rows') or []]
    return rows + [r for g in (ship_phone.get('day') or {}).get('groups') or [] for r in g.get('rows') or []]


def _with_split(ship_phone: dict[str, Any]) -> dict[str, Any]:
    """분할시공 주문이 화면에 있는지 적는다. 있을 때만 그 모양과 단추 파일을 싣는다."""
    return {**ship_phone, 'split': any(row.get('split') for row in _phone_rows(ship_phone))}


def hide_balance(ship_phone: dict[str, Any]) -> dict[str, Any]:
    """잔금 표기를 볼 수 없는 사람(시공 기사님 · 프리랜서)의 줄에서 '잔금 완료'를 뺀다."""
    for row in _phone_rows(ship_phone):
        row['paid'] = None
    return ship_phone


def hide_outsource(ship_phone: dict[str, Any]) -> dict[str, Any]:
    """시공 기사님 화면 목록 줄에서 외주 시공 표시를 뺀다 — '외주 시공' 배지 · '외주 …' 이름. 세부 창 · 출고 담당 화면은 그대로 둔다. 줄 사전을 그 자리에서 고친다."""
    for row in _phone_rows(ship_phone):
        row['badges'] = [b for b in row.get('badges') or [] if b[0] != 'outsource']
        row['outsource'] = []
    return ship_phone


def _search_part(pairs: list[tuple], *, preload: Callable[[list], None], mine_user: Any, today: datetime.date,
                 sep_map: dict, known: Any) -> dict[str, Any]:
    """검색 결과 화면. 짝이 상한까지 찼는지는 내 것만 남기기 전에 본다."""
    capped = len(pairs) >= SEARCH_LIMIT
    if mine_user is not None:
        pairs = [(o, d) for o, d in pairs
                 if is_order_related_to_user(o, mine_user) and not not_my_day(o, d, mine_user, sep_map)]
    orders = list({id(o): o for o, _d in pairs}.values())
    preload(orders)
    return {'mode': 'search', 'capped': capped, 'days': search_days(pairs, today=today, sep_map=sep_map, known=known),
            'packing_split': _packing_split_any(orders), 'item_factory': _item_factory_any(orders)}


def _mine_part(rows: list, pending: Iterable[tuple], *, date_range: tuple[str, str], today: datetime.date,
               sep_map: dict, known: Any, mine_user: Any) -> dict[str, Any]:
    """'내 주문' 화면. 시공일 없는 협력사 주문(``pending``)도 희망일 줄로 편다."""
    mine = mine_days(rows, pending, date_from=date_range[0], date_to=date_range[1], today=today,
                     sep_map=sep_map, known=known, user=mine_user)
    return {'mode': 'mine', 'days': mine['days'],
            'mine': {key: mine[key] for key in ('count', 'late', 'load_plan', 'load_notices')},
            'packing_split': _packing_split_any(rows),
            'item_factory': _item_factory_any([*rows, *(o for o, _d in pending)])}


def _day_screen_part(rows: list, *, worker_settings: list, settings: dict, day: Optional[str]) -> dict[str, Any]:
    """하루 출고표 화면. 기간 보기면 ``day`` 가 None 이고 기간 전체가 한 표다."""
    part = _day_part(rows, worker_settings=worker_settings, settings=settings, day=day)
    return {'day': part, 'people': part['people'], 'packing_split': _packing_split_any(rows),
            'item_factory': _item_factory_any(rows)}


def build_ship_phone(*, rows: list, search_q: str, selected_date: str, date_range: Optional[tuple[str, str]],
                     today: datetime.date, worker_settings: list, settings: dict, sep_map: dict, known: Any,
                     search: Optional[Callable[[], list[tuple]]] = None,
                     preload: Optional[Callable[[list], None]] = None, mine_user: Any = None,
                     scope: Optional[PhoneScope] = None, pending: Iterable[tuple] = ()) -> dict[str, Any]:
    """폰 출고 화면 자료. 검색어가 있으면 검색 결과, 아니면 '내 주문' 이나 하루 출고표를 만든다.

    Args:
        rows: 라우트가 고른 그날(기간) 줄 — 그날 품목 · 줄 종류 · 별도 판정 · 준비 배지가 붙은 것.
        search_q: 검색어.
        selected_date: 보는 날('YYYY-MM-DD').
        date_range: 기간 보기 (시작, 끝). '내 주문' 화면이면 라우트가 정한 2주(오늘 ~ 패널 끝).
        today: KST 오늘.
        worker_settings: 출고 설정 시공자(묶음 차례).
        settings: 출고 설정(AS 기사 · 별도 시공 이름).
        sep_map: 별도 시공 상자 지도.
        known: 설정이 아는 이름.
        search: 검색 짝을 고르는 함수(쿼리 한 번) — 검색어가 있을 때만 부른다.
        preload: 검색 결과 주문에 일정 줄을 한꺼번에 싣는 함수(AS 주문만).
        mine_user: '내 작업만'일 때 사람. 아니면 None.
        scope: '내 주문 | 전체' 범위. None 이면 '전체'만(탭 없음).
        pending: 기간 줄 가운데 시공일 없는 협력사 주문의 (주문, 희망일).

    Returns:
        템플릿 ``ship_phone``. ``mode`` 는 'day' · 'mine' · 'search' 이고 ``mine`` 은 '내 주문' 화면의 탭 숫자다.
    """
    scope = scope or PhoneScope(view=VIEW_ALL, tabs=False, mine_only=mine_user is not None)
    out: dict[str, Any] = {'mode': 'day', 'day': None, 'days': [], 'capped': False, 'tabs': scope.tabs,
                           'view': scope.view, 'keep': dict(scope.keep), 'mine': None,
                           'label': day_label(selected_date, today), 'range': date_range, 'packing_split': False, 'item_factory': False,
                           'people': _settings_people(worker_settings, settings.get('separate_installers'))}
    if search_q and search and preload is not None:
        return _with_split(out | _search_part(search(), preload=preload, mine_user=mine_user, today=today, sep_map=sep_map,
                                              known=known))
    if scope.view == VIEW_MINE and date_range:
        return _with_split(out | _mine_part(rows, pending, date_range=date_range, today=today, sep_map=sep_map, known=known,
                                            mine_user=mine_user))
    return _with_split(out | _day_screen_part(rows, worker_settings=worker_settings, settings=settings,
                                              day=None if date_range else selected_date))


__all__ = ['build_ship_phone', 'hide_balance', 'hide_outsource', 'search_pairs']
