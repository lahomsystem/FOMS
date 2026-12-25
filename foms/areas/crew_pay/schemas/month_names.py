"""달 이름(`YYYY-MM`)의 꼴을 보고, 앞뒤로 옮기고 날과 견준다."""

from __future__ import annotations

import re
from typing import Any, Optional

WINDOW_MONTHS = 3
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def valid_month(month: Any) -> bool:
    """``YYYY-MM`` 꼴인가."""
    return isinstance(month, str) and bool(_MONTH_RE.match(month))


def shift_month(month: str, delta: int) -> str:
    """``'YYYY-MM'`` 을 ``delta`` 달 옮긴다."""
    index = int(month[:4]) * 12 + int(month[5:7]) - 1 + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def months_around(month: str) -> list[str]:
    """조정에 필요한 명세 달 — 앞 석 달(견줄 달)과, 그 달들의 조정이 들어갈 수 있는 뒤 석 달까지."""
    return [shift_month(month, d) for d in range(-WINDOW_MONTHS, WINDOW_MONTHS + 1)]


def in_month(day: Optional[str], month: str) -> bool:
    """날(``'YYYY-MM-DD'``)이 그 달인가. 날이 비어 있으면 아니다."""
    return bool(day) and str(day)[:7] == month
