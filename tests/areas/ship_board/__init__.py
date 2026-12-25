"""출고 일정판 시험 — 옛 코드와 새 코드에 같은 값을 넣어 견준다."""

from __future__ import annotations

from typing import Any


def in_order(value: Any) -> Any:
    """사전을 ``(열쇠, 값)`` 목록으로 바꾼다. 견줄 때 값뿐 아니라 열쇠 차례도 같은지 본다."""
    if isinstance(value, dict):
        return [(key, in_order(inner)) for key, inner in value.items()]
    if isinstance(value, list):
        return [in_order(inner) for inner in value]
    return value
