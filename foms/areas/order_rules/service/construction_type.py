"""시공 종류의 이름."""

from __future__ import annotations

from typing import Any

REGIONAL_CONSTRUCTION_TYPES = frozenset({"하우드 시공", "협력사 시공"})


def normalize_regional_construction_type(value: Any) -> str:
    """지방 시공 구분 글을 대시보드 거르기 값으로 맞춘다."""
    raw = str(value or "").strip()
    aliases = {
        "하우드": "하우드 시공",
        "협력사": "협력사 시공",
    }
    normalized = aliases.get(raw, raw)
    return normalized if normalized in REGIONAL_CONSTRUCTION_TYPES else ""


#: 상차일을 주문 화면 · 채널톡 PUSH 에 보이는 지방주문 구분(협력사만).
PARTNER_CONSTRUCTION_TYPE = "협력사 시공"


def partner_load_date(order: Any) -> str:
    """협력사 지방 주문의 상차일(``Order.shipping_scheduled_date``).

    지방 대시보드의 상차 예정일과 같은 칸이다. 지방 주문이 아니거나 구분이 협력사가 아니면 빈 글이다. 우리 회사 지방
    주문은 알림 글에 상차일을 넣지 않는다.

    :param order: 주문.
    :return: ``YYYY-MM-DD`` 글 또는 빈 글.
    """
    if not getattr(order, "is_regional", False):
        return ""
    if normalize_regional_construction_type(getattr(order, "construction_type", None)) != PARTNER_CONSTRUCTION_TYPE:
        return ""
    return str(getattr(order, "shipping_scheduled_date", None) or "").strip()
