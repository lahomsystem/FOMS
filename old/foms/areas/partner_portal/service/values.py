"""주문 문서에서 값을 꺼낼 때 쓰는 작은 함수."""

from __future__ import annotations

from typing import Any


def as_dict(value: Any) -> dict[str, Any]:
    """묶음이면 그대로, 아니면 빈 묶음."""
    return value if isinstance(value, dict) else {}


def as_text(value: Any) -> str:
    """앞뒤 빈칸을 뗀 글. 값이 없으면 빈 글."""
    return str(value).strip() if value is not None else ""
