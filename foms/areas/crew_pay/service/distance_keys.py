"""거리 재기에 함께 쓰는 순수 셈 — 본사 · 거점 좌표 지문과 날짜 범위."""

from __future__ import annotations

import hashlib
from datetime import date
from typing import Any, Optional

__all__ = ["month_window", "origin_key_for"]


def origin_key_for(lat: Any, lng: Any) -> Optional[str]:
    """본사 좌표 지문(64자). 소수 여섯 자리(약 10cm)로 맞춰 sha256 한다. 좌표가 없거나 깨졌으면 None.

    본사를 옮기면 지문이 바뀌어 거리 기억이 전부 새로 시작한다.
    """
    try:
        la, ln = float(lat), float(lng)
    except (TypeError, ValueError):
        return None
    if not (-90.0 <= la <= 90.0 and -180.0 <= ln <= 180.0):
        return None
    return hashlib.sha256(f"{la:.6f},{ln:.6f}".encode("utf-8")).hexdigest()


def month_window(today: date) -> tuple[str, str]:
    """지난달 1일 ~ 다음 달 말일(``YYYY-MM-DD`` 글, 양 끝 포함). 날짜 찾기 표의 날짜 칸이 글이라 글로 돌려준다."""
    y, m = today.year, today.month
    py, pm = (y - 1, 12) if m == 1 else (y, m - 1)
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    after_y, after_m = (ny + 1, 1) if nm == 12 else (ny, nm + 1)
    first = date(py, pm, 1)
    last = date.fromordinal(date(after_y, after_m, 1).toordinal() - 1)
    return first.isoformat(), last.isoformat()
