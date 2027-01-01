"""휴대폰 출고 세부 창에서 분할시공 주문의 이번 차수와 다른 차수를 가른다. 조회하지 않는다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.split_install.service.view import SplitView, split_install
from foms.core.order_doc import read_doc
from foms.services.construction_dashboard_display import _preview_item_from_file_entry
from foms.services.orders.schedule_row_kind import row_is_as


def sheet_split(order: Any, day: str, *, is_office: bool) -> Optional[SplitView]:
    """세부 창이 보는 날의 차수. AS 방문 줄이거나 날을 모르면 ``None`` 이다."""
    return split_install(order, day, '이번 출고', is_office=is_office) if day and not row_is_as(order) else None


def round_change(alerts: Iterable[dict[str, str]], split: Optional[SplitView]) -> Optional[dict[str, str]]:
    """이번 차수의 날을 새로 만든 시공일 변경 ``{label, from_md, to_md}``. 그런 변경이 없으면 ``None`` 이다.

    날이 많아 ``외 n`` 으로 줄여 적은 변경은 어느 날이 새로 생겼는지 알 수 없어 고르지 않는다.
    """
    if split is None:
        return None
    day = split.now.label
    for alert in reversed(list(alerts)):
        before, after = (alert[side].split(', ') for side in ('from_md', 'to_md'))
        if day in after and day not in before and ' 외 ' not in alert['from_md']:
            moved = [one for one in before if one not in after]
            return {'label': f'{split.names} 시공일', 'from_md': ', '.join(moved or before), 'to_md': day}
    return None


def drawing_keys(order: Any) -> dict[str, str]:
    """지금 도면의 크게 보기 주소 → 도면 key. 도면 미리보기에는 key 가 없어 주소로 맞춘다."""
    files = [entry for entry in read_doc(order.structured_data).get('drawing_current_files') or [] if isinstance(entry, dict)]
    shown = ((_preview_item_from_file_entry(entry), entry.get('key')) for entry in files)
    return {item['view']: str(key) for item, key in shown if item and key}


def aside_views(order: Any, split: Optional[SplitView]) -> set[str]:
    """접어 둘 도면의 크게 보기 주소. 다른 차수 제품에만 이어진 도면이다."""
    return {view for view, key in drawing_keys(order).items() if key in split.elsewhere} if split else set()
