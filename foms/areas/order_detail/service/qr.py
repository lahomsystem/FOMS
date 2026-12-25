"""주문 상세로 가는 QR 그림을 만든다."""

from __future__ import annotations

import io
import logging
from collections.abc import Callable
from typing import Any, Optional

import segno

from foms.areas.order_detail.queries.qr import order_exists

logger = logging.getLogger("foms.api.orders.qr")


def order_qr_svg(db: Any, order_id: int, url_of: Callable[[int], str]) -> Optional[bytes]:
    """주문 화면 주소를 담은 QR 그림(SVG). 주문이 없으면 None."""
    if not order_exists(db, order_id):
        return None
    qr = segno.make(url_of(order_id), error="m")
    buffer = io.BytesIO()
    qr.save(buffer, kind="svg", scale=6, border=2, dark="#111111")
    return buffer.getvalue()
