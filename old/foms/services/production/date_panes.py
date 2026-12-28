"""날짜 나눔 주문을 생산 탭 날짜 장에 놓기 · 읽기(설계서 2026-12-17-split-date-production §8-1 · §8-4 · §13).

한 주문 안에서 시공일이 다른 제품이 있으면(:func:`~foms.services.production.date_groups.date_groups`) 생산 탭 날짜 탭에서
**묶음 날마다 따로 한 줄**로 선다. 그 줄은 그 날 제품만 품목 글에 쓰고, 도면 카드 판은 그 묶음 도면만 놓는다(``date_group`` —
:func:`~foms.services.production.date_groups.group_files`). 그 날 완료 표시가 살아 있으면 그 줄은 '제작 완료' 칸에 선다.

* 행에 싣는 것은 첫 화면 읽기 모델(``production_home_read_model``)이 한 번만 만든다: ``row['date_groups']``(묶음 목록) ·
  ``row['date_view']``(날마다 품목 글 · 규격 · 자재 · 완료 여부). **나눔 주문일 때만** 칸을 싣는다 — 나눔이 아닌 주문 · 스위치를
  끈 때는 행이 지금과 한 글자도 다르지 않다.
* 시공일로 놓인 주문만 나눈다(지방 상차일 · 협력사 희망일로 놓인 주문은 날이 하나라 지금 그대로).
* 오늘 · 지난 묶음은 지금 규칙대로 '지난 7일' 장으로 간다(사장님 "생산팀에는 내일것 부터 보이면 되지").

순수 계산 · 쿼리 0. ``ship_dates`` 는 이 모듈을 import 하지 않는다(거꾸로만 — 순환 막기).
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.services.orders.drawing_confirm_partial import item_ref
from foms.services.production.date_groups import DateGroup, date_done_map, groups_for_kind, key_day
from foms.services.production.materials_card import day_cell
from foms.services.production.ship_dates import pane_key, pane_slots
from foms.services.production_dashboard_display import (
    _production_material,
    _production_product_label,
    _production_spec_display,
)

#: 날짜 완료 표시가 살아 있는 묶음 줄의 단계 글(생산 탭 '제작 완료' 칸과 같은 말).
DATE_DONE_STAGE = '제작 완료'


def date_fields(sd: Any, ship_kind: Any) -> dict[str, Any]:
    """첫 화면 행에 실을 나눔 칸 ``{date_groups, date_view}`` — 나눔 주문이 아니면 빈 dict(행에 아무 칸도 안 더한다).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        ship_kind: 행의 출고일 종류(``ship_fields`` 의 ``ship_kind``) — 시공일로 놓인 주문만 나눈다.
    """
    groups = groups_for_kind(sd, ship_kind)  # 판정 한 곳 — 날짜 완료 API · 밤 넘김 · [제작 완료] 곁일과 같다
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
    """그 날 묶음(나눔 행이 아니거나 그 날 묶음이 없으면 None)."""
    if day is None:
        return None
    iso = day.isoformat()
    return next((group for group in _groups(row) if group.day == iso), None)


def apply_group(copy: dict[str, Any], group: DateGroup) -> None:
    """장마다 만든 줄 사본(``copy``)을 그 날 묶음으로 — 묶음 칸 · 품목 글(그 날 제품만) · 완료 표시면 '제작 완료' 칸."""
    view = (copy.get('date_view') or {}).get(group.day) or {}
    copy['date_group'] = {'day': group.day, 'uids': list(group.uids), 'keys': list(group.keys)}
    copy['v3_product_label'] = view.get('label', copy.get('v3_product_label'))
    copy['v3_spec_display'] = view.get('spec', copy.get('v3_spec_display'))
    copy['v3_material'] = view.get('material', copy.get('v3_material'))
    if not copy.get('is_as') and 'drawing_label' in copy:  # 도면 수도 그 날 몫만(주문 전체 수가 아니라)
        copy['drawing_label'] = f"도면 {len(group.keys)}장" if group.keys else '도면 없음'
    if copy.get('mat'):  # 자재 칸도 그 날 도면만 센다(사장님 2026-12-24)
        copy['mat'] = day_cell(copy['mat'], group.day)
    if view.get('done') and copy.get('home_view') == 'prod':
        copy['home_view'] = 'done'
        copy['home_stage'] = DATE_DONE_STAGE


def key_slot(row: dict[str, Any], key: Any, today: datetime.date) -> tuple[str, Optional[datetime.date]]:
    """도면 카드(``key``)가 서는 장 ``(열쇠, 날)`` — 나눔 행이면 그 도면이 보이는 가장 이른 묶음 날
    (:func:`~foms.services.production.date_groups.key_day`), 아니면 지금 값(행이 선 첫 장)."""
    groups = _groups(row)
    found = key_day(None, str(key), groups=groups) if groups and key is not None else None
    if found is None:
        return pane_slots(row, today)[0]
    day = datetime.date.fromisoformat(found)
    return pane_key(day, today), day


__all__ = ['DATE_DONE_STAGE', 'apply_group', 'date_fields', 'group_on', 'key_slot']
