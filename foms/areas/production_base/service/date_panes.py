"""생산 첫 화면의 주문 줄을 날짜 묶음마다 나눠 보여 줄 값을 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.production_base.service.date_groups import (
    DateGroup,
    date_done_map,
    groups_for_kind,
    key_day,
)
from foms.areas.production_base.service.materials_card import day_cell
from foms.areas.production_base.service.production_dashboard_display import (
    _production_material,
    _production_product_label,
    _production_spec_display,
)
from foms.areas.production_base.service.ship_dates import pane_key, pane_slots
from foms.services.orders.drawing_confirm_partial import item_ref

#: 날짜 완료 표시가 있는 묶음 줄의 단계 글. 생산 탭의 '제작 완료' 칸과 같은 말이다.
DATE_DONE_STAGE = '제작 완료'


def date_fields(sd: Any, ship_kind: Any) -> dict[str, Any]:
    """첫 화면 행에 실을 ``{date_groups, date_view}``. 날짜를 나눈 주문이 아니면 빈 dict."""
    groups = groups_for_kind(sd, ship_kind)  # 날짜 완료를 받는 쪽과 같은 판정
    if not groups:
        return {}
    done = date_done_map(sd, groups=groups)
    raw = sd.get('items') if isinstance(sd.get('items'), list) else []
    by_ref = {item_ref(raw, i): item for i, item in enumerate(raw) if isinstance(item, dict)}
    view: dict[str, dict[str, Any]] = {}
    for group in groups:
        items = [by_ref[ref] for ref in group.uids if ref in by_ref]
        first = items[0] if items else None
        view[group.day] = {'label': _production_product_label(items), 'spec': _production_spec_display(first),
                           'material': _production_material(first), 'done': done.get(group.day) is not None}
    return {'date_groups': groups, 'date_view': view}


def _groups(row: dict[str, Any]) -> list[DateGroup]:
    return list(row.get('date_groups') or ())


def group_on(row: dict[str, Any], day: Optional[datetime.date]) -> Optional[DateGroup]:
    """그날 묶음(나눈 줄이 아니거나 그날 묶음이 없으면 None)."""
    if day is None:
        return None
    iso = day.isoformat()
    return next((group for group in _groups(row) if group.day == iso), None)


def apply_group(copy: dict[str, Any], group: DateGroup) -> None:
    """줄 사본을 그날 묶음에 맞춘다 — 품목 글은 그날 제품만, 완료 표시가 있으면 '제작 완료' 칸으로."""
    view = (copy.get('date_view') or {}).get(group.day) or {}
    copy['date_group'] = {'day': group.day, 'uids': list(group.uids), 'keys': list(group.keys)}
    copy['v3_product_label'] = view.get('label', copy.get('v3_product_label'))
    copy['v3_spec_display'] = view.get('spec', copy.get('v3_spec_display'))
    copy['v3_material'] = view.get('material', copy.get('v3_material'))
    if not copy.get('is_as') and 'drawing_label' in copy:  # 도면 수도 그날 것만 센다
        copy['drawing_label'] = f"도면 {len(group.keys)}장" if group.keys else '도면 없음'
    if copy.get('mat'):  # 자재도 그날 도면만 센다
        copy['mat'] = day_cell(copy['mat'], group.day)
    if view.get('done') and copy.get('home_view') == 'prod':
        copy['home_view'] = 'done'
        copy['home_stage'] = DATE_DONE_STAGE


def key_slot(row: dict[str, Any], key: Any, today: datetime.date) -> tuple[str, Optional[datetime.date]]:
    """도면 카드가 놓일 자리 ``(열쇠, 날)``. 날짜를 나눈 줄이면 그 도면이 보이는 가장 이른 묶음 날, 아니면 줄이 놓인 첫 날."""
    groups = _groups(row)
    found = key_day(None, str(key), groups=groups) if groups and key is not None else None
    if found is None:
        return pane_slots(row, today)[0]
    day = datetime.date.fromisoformat(found)
    return pane_key(day, today), day
