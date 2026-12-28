"""Construction type helpers shared by ERP regional order flows."""

from __future__ import annotations

from typing import Any


REGIONAL_CONSTRUCTION_TYPES = frozenset({"하우드 시공", "협력사 시공"})


def normalize_regional_construction_type(value: Any) -> str:
    """Normalize regional construction type labels to dashboard filter values."""
    raw = str(value or "").strip()
    aliases = {
        "하우드": "하우드 시공",
        "협력사": "협력사 시공",
    }
    normalized = aliases.get(raw, raw)
    return normalized if normalized in REGIONAL_CONSTRUCTION_TYPES else ""


#: 상차일을 주문 화면 · 채널톡 PUSH 에 보이는 지방주문 구분(2026-12-14 사장님 지시: 협력사만).
PARTNER_CONSTRUCTION_TYPE = "협력사 시공"


def partner_load_date(order: Any) -> str:
    """협력사 지방주문의 상차일(``Order.shipping_scheduled_date``)을 돌려준다.

    지방 대시보드의 상차 예정일 칸과 같은 컬럼이다. 지방주문이 아니거나 구분이 협력사가
    아니면 빈 문자열이다(하우드 지방주문은 상차일을 PUSH 글에 싣지 않는다).

    Args:
        order: ``is_regional`` · ``construction_type`` · ``shipping_scheduled_date`` 를 가진 주문.

    Returns:
        ``YYYY-MM-DD`` 글 또는 빈 문자열.
    """
    if not getattr(order, "is_regional", False):
        return ""
    if normalize_regional_construction_type(getattr(order, "construction_type", None)) != PARTNER_CONSTRUCTION_TYPE:
        return ""
    return str(getattr(order, "shipping_scheduled_date", None) or "").strip()
