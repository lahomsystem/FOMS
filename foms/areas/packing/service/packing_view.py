"""패킹 목록 창에 보낼 자료를 만든다."""

from __future__ import annotations

import re
from typing import Any

from foms.areas.packing.queries.packing_access import packing_factories, single_factory_can_check
from foms.areas.packing.queries.packing_factory import factory_payload, is_factory_layout, stored_packing
from foms.areas.packing.queries.packing_items import day_rows, derive_packing_items
from foms.areas.packing.schemas.packing_factory import LAYOUT_FACTORY
from foms.services.shipment_dashboard_helpers import visible_items_for_dates

_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def order_payload(sd: dict[str, Any], user: Any) -> dict[str, Any]:
    """주문 문서에서 목록 창 자료를 만든다. 저장한 패킹이 없으면 품목에서 기본 줄을 만들어 보인다."""
    if is_factory_layout(sd):
        return factory_payload(sd, packing_factories(user))
    packing = stored_packing(sd)
    items = packing["items"] if packing else derive_packing_items(sd)
    # 줄 목록이 깨진 문서도 출발 보고 칸은 그대로 보인다
    shipment = sd.get("shipment")
    raw = shipment.get("packing") if isinstance(shipment, dict) else None
    departed = raw if isinstance(raw, dict) else {}
    return {
        **_counts(items),
        "persisted": packing is not None,
        "departed_at": departed.get("departed_at"),
        "departed_by_name": departed.get("departed_by_name"),
        "can_check": single_factory_can_check(user),
    }


def resent_payload(sd: dict[str, Any], user: Any) -> dict[str, Any]:
    """같은 열쇠로 다시 온 저장에 줄 자료. 한 번 저장한 요청이라 그 뒤 패킹이 지워졌어도 저장한 것으로 알린다."""
    data = order_payload(sd, user)
    return data if data.get("layout") == LAYOUT_FACTORY else {**data, "persisted": True}


def for_day(order: Any, data: dict[str, Any], day: str) -> dict[str, Any]:
    """날짜를 주면 그날 시공하는 품목의 줄과 숫자만 남긴다. 공장 꼴은 도면 장마다 한 줄이라 줄이지 않는다."""
    rows = data.get("items")
    if not _DAY.match(day) or not isinstance(rows, list) or data.get("layout") == LAYOUT_FACTORY:
        return data
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    kept = day_rows(sd, rows, visible_items_for_dates(order, target_date=day))
    if len(kept) == len(rows):
        return data
    return {**data, **_counts(kept)}


def _counts(items: list[Any]) -> dict[str, Any]:
    lines = [line for line in items if isinstance(line, dict)]
    return {
        "items": items,
        "checked_count": sum(1 for line in lines if line.get("checked")),
        "issues_count": sum(1 for line in lines if line.get("issue")),
        "total": len(items),
    }
