"""기록 창과 카드 펼침 조각의 주소."""

from __future__ import annotations

from typing import Any

from flask import abort, g, render_template, request

from foms.areas.as_board.queries.attachments import _as_attachments_by_log_id
from foms.areas.as_board.queries.page_orders import find_board_order
from foms.areas.as_board.service.round_chart import build_as_round_chart_view
from foms.areas.as_board.service.rows import apply_as_dashboard_row_display_fields
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_permissions import can_edit_erp


def _open_order(order_id: int) -> tuple[Any, Any]:
    """(표시 값과 회차 차트를 채운 주문, 보는 사람). AS 가 없거나 지운 주문이면 404.

    회차 차트는 주문 하나를 펼칠 때만 만든다. 목록에서 만들면 줄마다 첨부를 읽게 된다.
    """
    db = get_db()
    order = find_board_order(db, order_id)
    if order is None:
        abort(404)
    current_user = getattr(g, 'current_user', None)
    # 작은 그림은 펼친 화면에 없으므로 찾지 않는다(mobile_v2_active=False).
    apply_as_dashboard_row_display_fields([order], db, mobile_v2_active=False, viewer=current_user)
    order.as_round_chart_view = build_as_round_chart_view(
        order.structured_data,
        attachments_by_log_id=_as_attachments_by_log_id(db, order.id),
    )
    return order, current_user


@login_required
def erp_as_card_detail(order_id: int):
    """폰 카드를 펼칠 때 받는 조각(시공자와 회차 차트).

    PC 기록 창과 같은 매크로로 그려서, 기록 더하기와 영업/전달 단추가 두 화면에서 똑같이 움직인다.

    Args:
        order_id: 주문 번호.

    Returns:
        조각 HTML. AS 가 없거나 지운 주문이면 404.
    """
    order, current_user = _open_order(order_id)
    return render_template(
        'as_board/card_detail.html',
        r=order,
        can_edit_erp=can_edit_erp(current_user),
    )


@login_required
def erp_as_timeline(order_id: int):
    """PC 기록 창에 끼우는 회차 차트 조각.

    ``?readonly=1`` 이면 고칠 수 있는 사람에게도 읽기만 되게 그린다. 지도 카드에서 펼친 기록은 보기만 하는 자리라
    기록 더하기 · 판정 · 수정 단추를 내지 않는다. 저장을 막는 일은 저장 API 의 권한이 한다.

    Args:
        order_id: 주문 번호.

    Returns:
        조각 HTML. AS 가 없거나 지운 주문이면 404.
    """
    order, current_user = _open_order(order_id)
    readonly = request.args.get('readonly') == '1'
    return render_template(
        'as_board/timeline.html',
        r=order,
        can_edit_erp=False if readonly else can_edit_erp(current_user),
    )
