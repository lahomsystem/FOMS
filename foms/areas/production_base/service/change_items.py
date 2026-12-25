"""공장 바뀜과 도면 수정 이벤트를 '바뀐 것' 항목으로 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.change_tag import (
    factory_targets,
    fix_line_targets,
)
from foms.areas.production_base.service.factory_constants import factory_label
from foms.services.orders.drawing_fix import numbers_text
from foms.services.orders.drawing_fix_marks import FIX_STARTED_EVENT, FIX_STOPPED_EVENT
from foms.services.orders.drawing_fix_requests import REJECT_EVENT, reject_detail
from models import OrderEvent

#: 도면팀의 [수정 시작] · [수정 취소]와 공장 요청의 [요청 반려]에 붙이는 글.
DRAWING_FIX_LINE_LABELS: dict[str, str] = {FIX_STARTED_EVENT: "도면 수정 중", FIX_STOPPED_EVENT: "도면 수정 취소",
                                           REJECT_EVENT: "도면 수정 요청 반려"}


def _factory_change_item(event: OrderEvent) -> dict[str, Any] | None:
    """공장을 바꾼 이벤트 한 건 → '공장 바뀜' 항목("도면 2/2 1공장 → 2공장").

    생산에 내려간 도면(번호가 있는 줄)만 싣는다. 아직 안 보낸 도면만 옮겼으면 None.
    """
    payload = event.payload if isinstance(event.payload, dict) else {}
    rows = [r for r in payload.get("changes") or [] if isinstance(r, dict) and isinstance(r.get("index"), int)]
    if not rows:
        return None
    detail = ", ".join(
        f"도면 {r['index']}/{r.get('total') or r['index']} {factory_label(r.get('from'))} → {factory_label(r.get('to'))}"
        for r in rows
    )
    by_name = payload.get("by_name")
    return {
        "kind": "factory",
        "label": "공장 바뀜",
        "detail": detail,
        "by_id": event.created_by_user_id,
        "by_name": by_name.strip() if isinstance(by_name, str) else "",
        "targets": factory_targets(rows),  # 옮긴 도면(카드 표는 그 도면에만 붙인다)
    }


def _drawing_fix_item(event: OrderEvent, moved: dict[str, str] | None = None) -> dict[str, Any] | None:
    """도면 수정 시작 · 취소 · 요청 반려 한 건 → '바뀐 것' 항목. 그 밖의 이벤트와 번호 없는 줄은 None.

    ``targets`` 는 가리킨 도면과 그 도면을 이어받은 도면(``moved``)이다. 도면을 적지 않은 줄은 이 칸이 없고, 모든 도면에 붙는다.
    """
    label = DRAWING_FIX_LINE_LABELS.get(event.event_type)
    payload = event.payload if isinstance(event.payload, dict) else {}
    numbers = [n for n in payload.get("numbers") or [] if isinstance(n, int) and not isinstance(n, bool)]
    if label is None or not numbers:
        return None
    by_name = payload.get("by_name")
    targets = fix_line_targets(payload, moved)
    return {
        "kind": "drawing",
        "label": label,
        "detail": reject_detail(numbers, str(payload.get("note") or "").strip()) if event.event_type == REJECT_EVENT
        else f"도면 {numbers_text(numbers)}",
        "by_id": event.created_by_user_id,
        "by_name": by_name.strip() if isinstance(by_name, str) else "",
        **({"targets": targets} if targets else {}),
    }
