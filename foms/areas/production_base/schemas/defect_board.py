"""'불량' 목록을 보여 주는 기간."""

from __future__ import annotations

#: 보여 주는 날수 — 한국 시각 오늘 0시에서 13일 전 0시부터. 취소된 주문 칸(``production_change_alerts``)도 같은 값을 쓴다.
WINDOW_DAYS = 14
