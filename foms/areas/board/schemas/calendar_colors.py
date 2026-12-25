"""달력 금액 색 설정의 이름 · 기본값 · 오류."""

from __future__ import annotations

from typing import Any

CALENDAR_COLORS_KEY = "mobile_calendar_amount_colors"

#: 저장된 값이 없을 때 쓰는 기준(사용자 예시 2026-10-14: 2,500만 노랑 · 3,000만 분홍).
DEFAULT_COLORS: dict[str, Any] = {"enabled": True, "yellow_from": 2500, "pink_from": 3000}

#: 입력 상한(만 원) — 10억. 하루 시공 출고가가 이를 넘는 일은 없다.
MAX_MAN = 100_000


class CalendarColorsError(Exception):
    """기준을 저장할 수 없는 입력 — 사유를 사람에게 그대로 보여준다."""


class CalendarColorsConflict(CalendarColorsError):
    """다른 사람이 먼저 저장했다(낙관적 잠금 충돌)."""

    def __init__(self, message: str, *, current_version: int) -> None:
        super().__init__(message)
        self.current_version = int(current_version)
