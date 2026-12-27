"""휴대폰 주문 상세와 라벨 화면의 주소."""

from flask import abort, flash, g, redirect, render_template, request, url_for

from foms.areas.order_rules.service.card_rows import (
    build_mobile_queue_batch_context,
    build_mobile_queue_order_row,
)
from foms.areas.order_rules.service.deeplink import resolve_edit_return_back_endpoint
from foms.areas.order_rules.service.display_utils import ensure_dict
from foms.areas.order_rules.service.timeline import load_order_timeline
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.as_dashboard_display import build_schedule_link_drift
from foms.services.erp_permissions import can_edit_erp, can_view_order_amounts
from foms.services.orders.mobile_delete_guard import build_mobile_delete_context
from models import Order


@login_required
def erp_order_mobile_detail(order_id: int):
    """휴대폰 주문 상세 화면."""
    db = get_db()
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.is_erp_order.is_(True), Order.not_deleted_filter())
        .first()
    )
    if not order:
        flash('주문을 찾을 수 없습니다.', 'warning')
        return redirect(url_for('erp_dashboard.erp_dashboard'))

    current_user = getattr(g, 'current_user', None)
    # 한 건이라도 묶어 읽는다. 그러지 않으면 첨부 · 미리보기 · 담당자를 하나씩 따로 읽는다.
    _batch_ctx = build_mobile_queue_batch_context(db, [order])
    order_row = build_mobile_queue_order_row(db, order, current_user, batch_ctx=_batch_ctx)
    can_edit_erp_flag = can_edit_erp(current_user)
    show_amounts = can_view_order_amounts(current_user)
    if not show_amounts:
        # 금액을 볼 수 없는 사람에게는 값부터 빼서 보낸다. 템플릿에서도 한 번 더 가린다.
        order_row["amount_summary"] = None
        for _item in order_row.get("product_items") or []:
            _item["price_label"] = "-"
            _size = _item.get("size")
            _item["summary"] = _size if _size and _size != "-" else str(_item.get("title") or "")
    return_to = (request.args.get('return_to') or '').strip()
    back_endpoint = resolve_edit_return_back_endpoint(return_to)

    # 화면 맨 위의 AS 일정 어긋남 알림은 연결된 AS 가 없으면 읽지도 그리지도 않는다.
    # 더 보기 메뉴를 보일지는 서버가 삭제를 허락하는 기준과 같은 값으로 정한다.
    mobile_delete = build_mobile_delete_context(order, current_user)

    return render_template(
        'order_detail/mobile_order_detail.html',
        order=order_row,
        mobile_delete=mobile_delete,
        mobile_shell_more=mobile_delete['can'],
        timeline=load_order_timeline(db, order),
        as_schedule_drift=build_schedule_link_drift(order.structured_data, db, viewer=current_user),
        can_edit_erp=can_edit_erp_flag,
        show_amounts=show_amounts,
        erp_sub_nav_active='dashboard',
        mobile_shell_title='주문 상세',
        mobile_shell_show_back=True,
        mobile_shell_back_href=url_for(back_endpoint),
    )


@login_required
def erp_order_label(order_id: int):
    """새 탭에서 인쇄하는 QR 라벨(고객 이름 · 주문 번호 · 품목 한 줄 · QR)."""
    db = get_db()
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.not_deleted_filter())
        .first()
    )
    if not order:
        abort(404)

    sd = ensure_dict(order.structured_data) if order.structured_data else {}
    customer_name = (
        ((sd.get('parties') or {}).get('customer') or {}).get('name')
        or order.customer_name
        or '-'
    )
    items = sd.get('items') if isinstance(sd.get('items'), list) else []
    first_item = items[0] if items else {}
    product_line = (
        first_item.get('product_name') or first_item.get('name') or order.product or '-'
    )
    if len(items) > 1:
        product_line = f"{product_line} 외 {len(items) - 1}개"

    return render_template(
        'order_detail/label.html',
        order=order,
        customer_name=customer_name,
        product_line=product_line,
    )
