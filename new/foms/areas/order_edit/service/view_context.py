"""고치기 화면에 그릴 값을 모은다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_edit.queries.view_context import build_order_creator
from foms.areas.order_edit.service.bootstrap import build_erp_order_bootstrap
from foms.areas.order_edit.service.edit_form import parse_order_options
from foms.areas.order_rules.service.display_fields import apply_erp_display_fields
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.policy import POLICY_REGISTRY, evaluate_policy
from foms.core.db import get_db
from foms.services.as_dashboard_display import build_schedule_link_drift
from foms.services.measurement.drawing_transfer_cta import build_drawing_transfer_ctas
from foms.services.order_payment_history import last_deposit_changes
from foms.services.orders.drawing_confirm_partial_view import (
    build_confirm_result_view,
    build_ok_scope,
)
from foms.services.orders.drawing_remove_one import can_remove_drawing_before_confirm
from models import Order


def build_order_edit_get_context(order: Order, user: Any | None = None) -> dict[str, Any]:
    """고치기 화면을 열 때 템플릿에 넘길 값.

    Args:
        order: 주문.
        user: 화면을 연 사람.

    Returns:
        `render_template` 에 그대로 넘기는 dict.
    """
    is_erp = is_erp_order_record(order)
    if is_erp:
        # 폼은 주문 칸의 값을 그대로 채운다. 칸에 옛 값이 남아 있으면 그 값이 다시 저장되므로 문서의 값으로 맞춘다.
        apply_erp_display_fields(order)
    option_type, online_options, direct_options = parse_order_options(order)
    db = get_db()
    return {
        "order": order,
        "option_type": option_type,
        "online_options": online_options,
        "direct_options": direct_options,
        "erp_bootstrap": build_erp_order_bootstrap(order, user=user) if is_erp else None,
        "erp_order_active": is_erp,
        "order_creator": build_order_creator(db, order.id),
        # 예약금을 마지막으로 고친 사람과 때. 예약금 칸 아래에 보인다.
        "deposit_last_change": last_deposit_changes(db, [int(order.id)]).get(int(order.id)) if is_erp else None,
        "as_schedule_drift": build_schedule_link_drift(getattr(order, "structured_data", None), db, viewer=user),
        # "실측 끝 · 도면 넘기기" 단추. 현황 화면의 "도면 단계로 넘기기"와 같은 기준으로 보인다.
        "measure_done_cta": (
            build_drawing_transfer_ctas(db, [order], user).get(order.id) if is_erp and user is not None else None
        ),
        **_item_cancel_context(order, user),
        # 고객이 확인하기 전에 도면 한 장을 빼는 단추. 도면 작업실과 같은 기준으로 보인다.
        "can_remove_drawing_file": bool(is_erp and can_remove_drawing_before_confirm(user, order)),
    }


def _item_cancel_context(order: Order, user: Any | None) -> dict[str, Any]:
    """고객이 도면을 확인한 뒤 제품을 취소하는 창이 읽는 값. 도면 작업실과 같은 기준으로 정한다."""
    sd = getattr(order, "structured_data", None) if is_erp_order_record(order) else None
    if not isinstance(sd, dict) or sd.get("drawing_status") != "CONFIRMED":
        return {"confirm_result": {}, "ok_scope": {}, "can_cancel_items": False}
    return {
        "confirm_result": build_confirm_result_view(sd),
        "ok_scope": build_ok_scope(sd),
        "can_cancel_items": bool(user is not None and evaluate_policy(POLICY_REGISTRY["ITEM_CANCEL"], user).allowed),
    }
