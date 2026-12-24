"""시공 태블릿 workmode 카드용 경량 표시 필드 — ``construction_dashboard_display`` 에서 뗀 도우미(밖에서는 그 이름으로도 부른다)."""

from __future__ import annotations

from typing import Any

from foms.services.erp_mobile_order_display import product_subtitle_from_sd
from foms.services.production_dashboard_display import (
    _production_first_item,
    _production_spec_display,
)


def _workmode_display_fields(structured_data: dict[str, Any]) -> tuple[str, str]:
    """태블릿 workmode 카드용 경량 표시 필드(품목 라벨·규격) 파생. 실패 시 ''.

    기존 SSOT 헬퍼만 재사용한다(신규 쿼리 없음, 이미 로드된 structured_data에서만 파생):
    - 품목 라벨: ``product_subtitle_from_sd`` (모바일 큐 카드 subtitle SSOT)
    - 규격 표시: ``_production_spec_display`` (생산 대시보드 첫 항목 W×D×H SSOT)

    Args:
        structured_data: 주문 structured_data(JSONB) dict. 파생 실패는 ''로 완만히 강등.

    Returns:
        (workmode_product_label, workmode_spec_display) — 각 파생 실패 시 ''.
    """
    try:
        label = product_subtitle_from_sd(structured_data) or ""
    except Exception:
        label = ""
    try:
        first_item, _ = _production_first_item(structured_data)
        spec = _production_spec_display(first_item)
    except Exception:
        spec = ""
    return label, spec
