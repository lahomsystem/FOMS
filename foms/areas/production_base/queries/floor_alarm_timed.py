"""floor_alarm_timed.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any


def _customer(order: Any) -> str:
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name") or getattr(order, "customer_name", None)
    return str(name or "").strip()
