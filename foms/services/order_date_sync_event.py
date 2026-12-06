"""주문 날짜 동기화 함수를 옛 경로(`foms.services.order_date_sync_event`)에서도 쓰게 하는 연결 모듈."""

from __future__ import annotations

from foms.services.order_date_sync import sync_order_dates

__all__ = ["sync_order_dates"]
