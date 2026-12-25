"""시공팀 묶음 머리의 건수 · 자수 · 남은 자리를 셈한다."""

from sqlalchemy.orm import load_only

from foms.areas.ship_assign.service.order_days import (
    _normalize_worker_name,
    order_spec_units,
    visible_spec_units,
)
from foms.areas.ship_assign.service.separate_install import names_sd, row_names_sd
from foms.areas.ship_board.queries.panel import _shipment_dashboard_order_scope
from foms.areas.ship_board.service.page_parts import _elsewhere_text
from models import Order, OrderScheduleDate


def _compute_shipment_team_group_meta(rows: list, worker_settings: list, sheet: dict | None = None) -> dict:
    """PC 표 그룹 행(tr.shipment-grp-row)용 시공팀별 집계(자수 합계·건수·capacity·잔여). 추가 쿼리 없음.

    이미 정렬·로드된 ``rows``와 ``worker_settings``만 사용한다. 그룹 키는 각 행의 첫
    유효 시공자(raw trim) — ``sort_shipment_rows``/템플릿 파스텔 인덱스와 동일 키다.
    capacity 는 정규화 이름 매칭으로 찾고, 잔여 = capacity − 그룹 자수합(현재 뷰 기준).
    설정에 없는 팀(임의 입력)·미배정('')은 capacity/remaining 을 None 으로 둔다.
    줄에 별도 시공 판정(``r.shipment_separate``)이 붙어 있으면(설계서 2026-12-03-separate-install-count §7 7번 줄):
    별도 줄은 팀 묶음에서 빼고(맨 끝 '별도 시공' 묶음 머리는 하루치 출고표 묶음 값을 쓴다), 같이 든 주문의 키는 첫
    **우리** 이름 · 자수는 우리 품목 자수만.

    제품별 시공자(설계서 2026-12-04-per-item-installer §8.1 · 답 5 · 답 8): 하루치 출고표(``sheet``)를 넘기면 사람 묶음의 합계 ·
    건수 · 잔여는 **그 사람 몫**(이름판 숫자와 같은 값 — ``sheet['people']``)이고, 다른 묶음에 선 그 사람 주문은
    ``other`` "1건은 ○○ 묶음에"로 붙는다. '미배정' 묶음은 지금처럼 그 묶음 줄 기준(§8.7).

    Args:
        rows: 그리드와 동일한 정렬된 Order 리스트.
        worker_settings: normalize_erp_shipment_workers 결과.
        sheet: build_tablet_day_sheet 결과(없으면 줄 합 — 지금 셈).

    Returns:
        {group_key: {'units': '12.5', 'count': 3,
                     'capacity': '40.0'|None, 'remaining': '27.5'|None, 'other': '1건은 ○○ 묶음에'|''}}.
        group_key 는 raw trim 시공자 문자열('' = 미배정).
    """
    cap_by_norm = {
        _normalize_worker_name(w['name']): float(w.get('capacity') or 0)
        for w in worker_settings if w.get('name')
    }
    acc: dict[str, dict] = {}
    for r in rows:
        view = getattr(r, 'shipment_separate', None)
        if view is not None and view.separate:
            continue
        workers = (row_names_sd(r).get('shipment') or {}).get('construction_workers') or []  # 시공 줄은 본 시공자
        key = ''
        for w in workers:
            s = str(w or '').strip()
            if s:
                key = s
                break
        if view is not None and view.our_names:
            key = view.our_names[0]
        units = visible_spec_units(r)
        slot = acc.setdefault(key, {'units': 0.0, 'count': 0})
        slot['units'] += max(units - view.separate_units, 0.0) if view is not None else units
        slot['count'] += 1
    people = {_normalize_worker_name(p['name']): p for p in (sheet or {}).get('people') or []}
    other = {_normalize_worker_name(g['key']): g.get('elsewhere') for g in (sheet or {}).get('groups') or [] if g.get('key')}
    meta: dict[str, dict] = {}
    for key, slot in acc.items():
        norm = _normalize_worker_name(key)
        person = people.get(norm) if key else None
        units, count = (float(person['units']), int(person['count'])) if person else (slot['units'], slot['count'])
        cap = cap_by_norm.get(norm)
        entry: dict = {
            'units': f"{units:.1f}",
            'count': count,
            'capacity': None,
            'remaining': None,
            'other': _elsewhere_text(other.get(norm)) if key else '',
        }
        if cap is not None:
            entry['capacity'] = f"{cap:.1f}"
            entry['remaining'] = f"{cap - units:.1f}"
        meta[key] = entry
    return meta


def compute_team_remaining_units_for_date(db, target_date: str | None, worker_settings: list) -> dict[str, float]:
    """target_date의 시공팀별 잔여 자수(capacity - 사용)를 계산한다.

    대시보드 잔여 패널과 동일 정의(잔여 = 팀 capacity - 사용 자수). 사용 자수는 해당
    날짜의 시공 주문(OrderScheduleDate.kind=='construction') 중 그 팀이 배정된 주문의
    자수 합이다. target_date의 주문을 1회 조회한다(N+1 없음).
    여러 명이 간 주문은 자수를 그 주문의 유효 시공자 수(중복 제거, 설정에 없는 이름 포함)로 나눠 각자에게서 뺀다(D25).

    Args:
        db: SQLAlchemy 세션.
        target_date: 'YYYY-MM-DD' 시공일 문자열. None이면 각 팀 잔여=capacity.
        worker_settings: normalize_erp_shipment_workers 결과 리스트.

    Returns:
        {팀명: 잔여 자수(float)}.
    """
    remaining: dict[str, float] = {
        w['name']: float(w.get('capacity') or 0)
        for w in worker_settings if w.get('name')
    }
    if not target_date:
        return remaining
    name_by_norm = {
        _normalize_worker_name(w['name']): w['name']
        for w in worker_settings if w.get('name')
    }
    orders_on_date = (
        db.query(Order)
        .filter(Order.active_filter())
        .filter(_shipment_dashboard_order_scope())
        .join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
        .filter(
            OrderScheduleDate.kind == 'construction',
            OrderScheduleDate.date == target_date,
        )
        # DISTINCT ON (orders.id): 조인 중복만 제거하고 64KB JSONB(structured_data)를
        # dedup 키에서 배제. Postgres는 DISTINCT ON 선두 컬럼이 ORDER BY 선두와
        # 일치해야 하므로 order_by(Order.id)를 명시(집계 전용이라 순서 무관).
        .order_by(Order.id)
        .distinct(Order.id)
        # scheduled_date: order_spec_units → _get_order_construction_date 폴백 경로가
        # 읽는다. load_only에서 빠지면 주문마다 deferred 컬럼 lazy load(N+1)가 난다.
        .options(load_only(Order.id, Order.structured_data, Order.is_erp_order, Order.scheduled_date))
        .all()
    )
    for o in orders_on_date:
        # 시공 일정 줄 = 시공 줄 — AS 를 받은 주문은 본 시공자 칸(설계서 2026-12-15-as-main-installer-and-as-pay §2.3).
        sd = names_sd(o.structured_data, False, target_date)  # 다시 시공하는 새 시공일이면 지금 시공자 칸
        workers = (sd.get('shipment') or {}).get('construction_workers') or []
        norms = list(dict.fromkeys(n for n in (_normalize_worker_name(w) for w in workers) if n))
        if not norms:
            continue
        share = order_spec_units(o, target_date=target_date) / len(norms)
        for norm in norms:
            if norm in name_by_norm:
                remaining[name_by_norm[norm]] -= share
    return remaining
