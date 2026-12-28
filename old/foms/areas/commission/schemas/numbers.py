"""저장된 값을 정수로 읽는다."""

from __future__ import annotations

from typing import Any


def as_int(value: Any) -> int | None:
    """정수로 읽을 수 있으면 정수, 아니면 None(bool 은 거부)."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
