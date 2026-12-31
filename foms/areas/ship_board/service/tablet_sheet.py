"""출고 옆 창(PC · 태블릿 · 휴대폰)에 보일 값을 만든다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from foms.areas.ship_assign.service.change_alerts import collect_shipment_change_alerts
from foms.areas.ship_assign.service.item_load import item_load_lines, load_places
from foms.areas.ship_assign.service.load_view import day_load_lines
from foms.areas.ship_assign.service.order_days import (
    get_order_construction_date,
    normalize_worker_name,
    is_as_order,
    order_spec_units,
    visible_items_for_dates,
)
from foms.areas.ship_assign.service.separate_install import (
    KIND_LABELS,
    as_row_view,
    judge_order,
    row_names_sd,
    separate_map,
)
from foms.areas.ship_board.service.phone_sheet import (
    sheet_site_extra,
    phone_assign_view,
    phone_sheet_context,
)
from foms.areas.ship_board.service.rows import (
    attach_shipment_row_kinds,
    shipment_item_factory,
    shipment_load_text,
)
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.erp_display import (
    _ensure_dict,
    apply_erp_display_fields_to_orders,
    get_today_kst,
)
from foms.services.erp_permissions import can_edit_erp, can_edit_shipment
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.orders.as_content_text import (
    current_as_content_text as shipment_as_content_text,
)
from foms.services.orders.schedule_row_kind import row_is_as


@dataclass(frozen=True)
class SheetDay:
    """옆 창이 보여 줄 주문의 하루."""

    order: Any
    user: Any
    sd: dict[str, Any]         # 창을 열 때 읽은 주문 문서. 뒤에 order 의 문서가 새 사본으로 바뀌어도 이 값을 쓴다
    face: str | None           # 주소의 face 값: 'pc' · 'phone', 태블릿은 None
    target_date: str           # 'YYYY-MM-DD', 시공일이 없으면 ''
    is_as: bool                # 그날이 AS 방문 줄인가
    workers: list[str]
    items: list
    units: float
    settings: dict[str, Any]
    sep_map: dict[str, str]
    separate: Any              # 그날 별도 시공 판정

    @property
    def on_phone(self) -> bool:
        return self.face == 'phone'

    @property
    def separate_units(self) -> float:
        """별도 시공 이름뿐인 품목의 자수."""
        return self.separate.separate_units if self.separate.split_units else 0.0


def edits_orders(user: Any) -> bool:
    """주문을 고치고 시공일 변경을 확인할 수 있는 사람인가. 시공팀은 확인 저장이 거절되므로 뺀다."""
    return bool(can_edit_erp(user)) and getattr(user, 'team', None) != 'CONSTRUCTION'


def _attach_change_alerts(db, order: Any, user: Any) -> None:
    """시공일 변경 알림을 주문에 붙인다. 목록 배지와 같은 함수로 판정해 둘이 어긋나지 않는다."""
    order.shipment_change_alerts = (
        (collect_shipment_change_alerts(db, [order], getattr(user, 'id', None)).get(order.id) or {})
        .get('alerts') or []
    )


def _target_date(order: Any, asked: str) -> str:
    """보여 줄 날. 주소에 날짜 꼴로 오면 그날, 아니면 주문의 첫 시공일."""
    first_day = (get_order_construction_date(order) or '').split(',')[0].strip()
    return asked if len(asked) == 10 and asked[4] == '-' and asked[7] == '-' else first_day


def _day_workers(order: Any) -> list[str]:
    """그날 시공자. 시공 줄은 본 시공자, AS 줄은 지금 시공자 칸에서 읽는다."""
    names = (row_names_sd(order).get('shipment') or {}).get('construction_workers') or []
    return [str(w).strip() for w in names if str(w or '').strip()]


def open_sheet_day(db, order: Any, user: Any, *, face: str | None, asked_date: str) -> SheetDay:
    """주문에 화면용 값을 붙이고, 보여 줄 날의 품목 · 자수 · 별도 시공 판정을 모은다."""
    order.structured_data = _ensure_dict(order.structured_data)
    apply_erp_display_fields_to_orders([order])
    _attach_change_alerts(db, order, user)
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    target_date = _target_date(order, asked_date)
    day = target_date or None
    attach_shipment_row_kinds([order], target_date=day)
    workers = _day_workers(order)
    items = visible_items_for_dates(order, target_date=day)
    units = order_spec_units(order, target_date=day)
    settings = load_erp_shipment_settings()
    sep_map = separate_map(settings)
    is_as = row_is_as(order)
    separate = judge_order(order, day, sep_map, items=items, as_row=is_as)
    if face == 'phone' and is_as:
        separate = as_row_view(separate)  # 휴대폰 목록의 AS 줄처럼 종류 배지만 남긴다
    return SheetDay(order=order, user=user, sd=sd, face=face, target_date=target_date, is_as=is_as, workers=workers,
                    items=items, units=units, settings=settings, sep_map=sep_map, separate=separate)


def _units_texts(day: SheetDay) -> dict[str, str]:
    """품목 칸 머리의 자수 글. 별도 시공 품목이 있으면 우리 몫과 별도 몫을 나눠 적는다."""
    separate = day.separate_units
    return {
        'units': f"{day.units:.1f}",
        'units_note': (f"(우리 {day.units - separate:.1f} · 별도 {separate:.1f})"
                       if separate > 0 and not day.is_as else ''),
        'our_units': f"{max(day.units - separate, 0.0):.1f}" if separate > 0 else '',
    }


def _item_workers(day: SheetDay) -> list | None:
    """품목마다 시공자가 갈린 주문의 ``[(이름, 별도 종류, 배지 글)]``. 갈리지 않았으면 None."""
    names_by_item = day.separate.item_names
    if not day.separate.split or day.is_as or len(names_by_item) != len(day.items):
        return None
    kinds = [[day.sep_map.get(normalize_worker_name(name), '') for name in names] for names in names_by_item]
    return [[(name, kind, KIND_LABELS.get(kind, '')) for name, kind in zip(names, row)]
            for names, row in zip(names_by_item, kinds)]


def _phone_part(db, day: SheetDay, link: Callable[..., str]) -> dict[str, Any] | None:
    """휴대폰 창에만 있는 값. 다른 기기면 None."""
    if not day.on_phone:
        return None
    return phone_sheet_context(
        db, day.order, day.user, target_date=day.target_date, settings=day.settings, sheet_sep=day.separate,
        is_as=day.is_as, today=get_today_kst(), items=day.items, can_edit_order=edits_orders(day.user), link=link,
    )


def _load_part(day: SheetDay) -> dict[str, Any]:
    """상차 칸. 상차지와 품목 참조를 주문에도 붙인다. AS 줄이나 제품 없는 주문은 빈 목록이다."""
    order = day.order
    places = [] if day.is_as else load_places(order)
    refs = [line['ref'] for line in item_load_lines(order)] if places else []
    order.load_places, order.load_refs = places, refs
    # 품목은 객체가 같은지로 맞춘다. 앞에서 주문 문서가 새 사본으로 바뀌었을 수 있어 지금 사본에서 다시 고른다.
    order.shipment_visible_items = visible_items_for_dates(order, target_date=day.target_date or None)
    return {
        'load_places': places,
        'load_refs': refs,
        'load_lines': day_load_lines(order),
        'load_edit': bool(can_edit_shipment(day.user)) and not is_list_freelancer(day.user),
        'load_size': 'pc' if day.face == 'pc' else 'tab',
    }


def _document_part(day: SheetDay) -> dict[str, Any]:
    """주문 문서에서 읽는 시간 · 메모 · AS 내용."""
    shipment = day.sd.get('shipment') or {}
    plan = _ensure_dict(_ensure_dict(day.sd.get('schedule')).get('construction'))
    has_as_info = is_as_order(day.order)
    return {
        'construction_time': str(shipment.get('construction_time') or ''),
        'plan_time': str(plan.get('time') or '').strip(),
        'site_memo': ' / '.join(sheet_site_extra(shipment)),
        'construction_note': str(_ensure_dict(day.sd.get('notes')).get('construction_note') or '').strip(),
        'has_as_info': has_as_info,
        # 상태만 AS 로 바꾼 주문은 AS 탭에 없다. 그 기록 주소를 부르면 404 다.
        'in_as_tab': day.order.as_axis_status is not None,
        'as_content': shipment_as_content_text(day.sd) if has_as_info else '',
    }


def _first_phone_digits(phone: Any) -> str:
    """전화 걸기 링크에 넣을 첫 번호의 숫자. 번호 여럿이 '/' 나 ',' 로 이어져 있을 수 있다."""
    return ''.join(ch for ch in str(phone or '').replace(',', '/').split('/')[0] if ch.isdigit())


def sheet_context(db, day: SheetDay, link: Callable[..., str]) -> dict[str, Any]:
    """옆 창 템플릿에 넘길 값. ``link`` 는 endpoint 이름과 값을 받아 주소를 만드는 함수다."""
    order, user = day.order, day.user
    phone = _phone_part(db, day, link)
    return {
        'phone': phone,
        **_load_part(day),
        'phone_assign': (phone_assign_view(order, day.items, day.separate, day.sep_map, user, is_as=day.is_as)
                         if day.on_phone else None),
        'order': order,
        'customer_name': order.customer_name or '-',
        **_units_texts(day),
        'item_workers': _item_workers(day),
        'phone_digits': _first_phone_digits(order.phone),
        'items': day.items,
        'workers': day.workers,
        **_document_part(day),
        'construction_date': day.target_date,
        'is_as': day.is_as,
        'sheet_can_ack': edits_orders(user),
        'can_edit_shipment': can_edit_shipment(user),
        'load_text': shipment_load_text(day.sd, order),
        'item_factory': shipment_item_factory(order, day.sd, day.items),
    }
