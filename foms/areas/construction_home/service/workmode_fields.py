"""태블릿 작업 화면 한 줄에 보일 제품 이름과 규격 글을 만든다."""

from __future__ import annotations

import logging
from typing import Any

from foms.services.erp_mobile_order_display import product_subtitle_from_sd
from foms.services.production_dashboard_display import _production_first_item, _production_spec_display

logger = logging.getLogger(__name__)


def workmode_display_fields(structured_data: dict[str, Any]) -> tuple[str, str]:
    """줄에 보일 제품 이름과 규격(첫 품목의 가로×깊이×높이)을 준다. 만들지 못한 것은 빈 글이다."""
    try:
        label = product_subtitle_from_sd(structured_data) or ""
    except Exception:  # noqa: BLE001 — 품목이 이상한 집 하나 때문에 목록이 멈추지 않게 이름만 비운다.
        logger.warning("작업 화면 줄의 제품 이름을 만들지 못했습니다.", exc_info=True)
        label = ""
    try:
        first_item, _ = _production_first_item(structured_data)
        spec = _production_spec_display(first_item)
    except Exception:  # noqa: BLE001 — 품목이 이상한 집 하나 때문에 목록이 멈추지 않게 규격만 비운다.
        logger.warning("작업 화면 줄의 규격을 만들지 못했습니다.", exc_info=True)
        spec = ""
    return label, spec
