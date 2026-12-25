"""시각에 맞춰 보내는 알람에 적을 고객 이름."""

from __future__ import annotations

from typing import Any


def _customer(order: Any) -> str:
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name") or getattr(order, "customer_name", None)
    return str(name or "").strip()
