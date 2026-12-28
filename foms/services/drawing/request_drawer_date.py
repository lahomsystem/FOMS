"""요청 서랍 맨 위 '시공일 변경' 줄의 규칙."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from foms.services.notifications.type_catalog import DRAWING_DATE_CHANGED

_CHANGE = re.compile(r"시공일 (?P<before>.+?) → (?P<after>.+)$")


def _change_text(group: list[Mapping[str, Any]]) -> str:
    """처음 날짜에서 마지막 날짜까지를 한 줄로 적는다. 제자리로 돌아왔으면 마지막에 바뀐 것만 적는다."""
    latest, oldest = (_CHANGE.search(str(note.get("message") or "")) for note in (group[0], group[-1]))
    if latest is None or oldest is None:
        return str(group[0].get("message") or "")
    before = oldest["before"] if oldest["before"] != latest["after"] else latest["before"]
    return f"{before} → {latest['after']}"


def build_date_items(notes: Iterable[Mapping[str, Any]], orders: Mapping[int, Mapping[str, Any]],
                     row_of: Callable[..., dict[str, Any]], **view: Any) -> list[dict[str, Any]]:
    """[확인]을 누르지 않은 시공일 변경을 주문마다 한 줄로 만든다.

    Args:
        notes: 서랍 알림(새것부터). 시공일 변경이 아닌 것은 건너뛴다.
        orders: 주문 번호 → 조각(지워진 주문은 빠져 있다).
        row_of: 서랍 줄을 만드는 함수(``request_row``).
        view: ``row_of`` 에 그대로 넘길 값(``me_id`` · ``today`` · ``open_url_of``).
    """
    groups: dict[int, list[Mapping[str, Any]]] = {}
    for note in notes:
        is_put_away = note.get("archived_at") or note.get("dismissed_at")
        if note["type"] == DRAWING_DATE_CHANGED and note.get("order_id") in orders and not is_put_away:
            groups.setdefault(note["order_id"], []).append(note)
    items = []
    for order_id, group in groups.items():
        item = row_of(group[0], None, orders[order_id], group=group, **view)
        item.update(src="date", status="new", text=_change_text(group), open_url=f"/erp/drawing-workbench/{order_id}")
        items.append(item)
    return items
