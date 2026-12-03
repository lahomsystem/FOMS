"""실측 단계 주문의 "실측 전" 줄 — 생산 첫 화면 날짜 장의 '도면 · 컨펌 기다림' 칸에만 선다(사장님 2026-11-29 답 61).

사장님 물음("11월 30일 출고는 10 건인데, 생산은 9건인 이유?"): 출고 화면(``foms/web/shipment/dashboard.py``)은 시공일이 잡힌
실측 단계 주문도 센다. 생산 첫 화면은 실측 단계가 단계 밖이라(``production_home_read_model.PRODUCTION_HOME_STAGE_CODES``)
그 주문을 몰랐다. 답 = "도면 기다림 칸에 "실측 전"" — 장 아래 작은 칸에 어느 주문인지(이름 · 번호) 보이는 줄로 넣는다.

- 읽기: 첫 화면 쿼리 하나에 같이 실린다(``build_production_home`` 의 ``stats['pre_orders']`` — 쿼리 수 그대로).
- 서는 곳: 그날 장(내일 ~ 오늘 + ``STRIP_DAYS``)뿐 — 지난 7일 · 그 뒤 · 지난 출고일 · 출고일 없음 장에는 안 선다. 출고일은 생산 행과
  같은 :func:`~foms.services.production.ship_dates.ship_fields`(시공일 전부 · 지방 상차 · 협력사 희망일 — 출고 화면과 같은 날).
- 상차일(오늘 · 지난 날)에 놓여 줄이 그날 장에 안 서는 지방 주문도 시공일 장의 '시공만' 알림 줄(``production_home_days``)은 선다 —
  알림 줄이 이 행에서 만들어지므로 행은 만들고, 줄 자체는 ``production_home_days`` 가 그날 장에만 놓는다(2026-12-01 답 102).
- 세기: 그 장의 ``출고 N건`` · 띠 숫자 · 도면 x/n 에 같이 센다(출고 화면 숫자와 같아지게). '만들 것' 에는 안 센다.
- 안 생기는 것: 카드 · 단추 · 작업 시트 링크(줄은 링크가 아니다 — ``home_pre``) · 행 목록 · 탭 숫자 · 바뀐 것 · 찾기 · 내 공정.

순수 함수(쿼리 0). import 는 한 방향(이 모듈 → ``production_home_read_model``).
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.production.drawing_arrival import deadline_fields, drawing_deadline, drawing_people
from foms.services.production.separate_rows import attach_separate, current_sep_map
from foms.services.production.ship_dates import SHIP_LOAD, loading_day, pane_key, placed_days, ship_fields
from foms.services.production_dashboard_display import _production_first_item, _production_product_label
from foms.services.production_home_read_model import _by_parts, _load_mark, production_home_day

#: 줄의 단계 글 · 막힌 까닭 글(사장님 답 61 글자 그대로).
PRE_MEASURE_LABEL = '실측 전'


def _on_day_pane(days: Iterable[datetime.date], today: datetime.date) -> bool:
    """놓을 날 가운데 그날 장(날 열쇠 'YYYY-MM-DD')이 하나라도 있나."""
    return any(pane_key(day, today) == day.isoformat() for day in placed_days(days, today))


def pre_measure_row(order: Any, today: datetime.date) -> dict[str, Any] | None:
    """실측 단계 주문 하나 → 기다림 칸 줄 행. 칸 이름은 첫 화면 기다림 행과 같다.

    줄도 그날 장에 안 서고 '시공만' 알림 줄(``build_only_days``)을 설 그날 장도 없으면 None. 알림 줄만 설 행(지방 상차일이 오늘 ·
    지난 날)도 돌려준다 — 줄을 어느 장에 놓을지는 ``production_home_days`` 가 정한다(그날 장만).
    """
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    ship = ship_fields(order, today)
    if not (_on_day_pane(ship['ship_days'], today) or _on_day_pane(ship['build_only_days'], today)):
        return None
    parties = sd.get('parties') if isinstance(sd.get('parties'), dict) else {}
    customer = parties.get('customer') if isinstance(parties.get('customer'), dict) else {}
    orderer = parties.get('orderer') if isinstance(parties.get('orderer'), dict) else {}
    row: dict[str, Any] = {
        'id': order.id, 'structured_data': sd, 'home_pre': True,
        'customer_name': str(customer.get('name') or getattr(order, 'customer_name', '') or '').strip() or '-',
        'manager_name': manager_label_from_parties(parties) or '-',
        'orderer_name': str(orderer.get('name') or '').strip() or None,
        'v3_product_label': _production_product_label(_production_first_item(sd)[1]) or '품목 없음',
        'home_view': 'wait', 'home_stage': PRE_MEASURE_LABEL, 'home_stage_sub': '영업', 'home_steps': [],
        'has_changes': False, 'home_alerts': [], 'change_line': '', 'drawing_label': '도면 없음',
        'construction_date': getattr(order, 'erp_construction_date', None),
    }
    row.update(ship)
    load = loading_day(getattr(order, 'shipping_scheduled_date', None)) if (row['ship_mark'] or {}).get('k') == SHIP_LOAD else None
    if load is not None:  # 지방 상차 표 — 생산 행과 같은 글(남은 날은 상차일로)
        row['ship_mark'] = _load_mark(row['ship_mark'], load, row['build_day'], today)
    head = production_home_day(row['build_day'], today)
    row.update(day_label=head['label'], day_sub=head['sub'], day_is_today=head['is_today'],
               day_key=row['ship_due'].isoformat() if row['ship_due'] else 'none', by_parts=_by_parts(row))
    row.update(deadline_fields(drawing_deadline(row['ship_due']) if row['ship_due'] else None, today))
    row['dw_blocker'] = {'key': 'measure', 'label': PRE_MEASURE_LABEL, 'none': False}
    row['dw_people'] = drawing_people(sd, row['manager_name'])
    return row


def pre_measure_rows(orders: Iterable[Any], today: datetime.date) -> list[dict[str, Any]]:
    """실측 단계 주문들 → 그날 장에 설 "실측 전" 줄 행(주문 번호 순).

    별도 시공 칸(``separate_rows.attach_separate`` — 첫 화면 행과 같은 판정, 쿼리 0 · 설정은 요청 캐시)도 단다: 그 장의 날에 별도면 '별도'로
    세고, 외주 시공 주문(``sep_out``)은 기다림 칸 대신 그 시공일 장의 외주 알림 줄로 선다(설계서 2026-12-03-separate-install-count §9.3).
    """
    ordered = sorted(orders, key=lambda o: int(o.id))
    rows = [row for row in (pre_measure_row(order, today) for order in ordered) if row is not None]
    if rows:
        attach_separate(rows, {order.id: order for order in ordered}, current_sep_map())
    return rows


__all__ = ['PRE_MEASURE_LABEL', 'pre_measure_row', 'pre_measure_rows']
