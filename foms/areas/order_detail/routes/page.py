"""휴대폰 주문 상세와 라벨 화면의 주소."""

from flask import abort, flash, g, redirect, render_template, request, url_for

from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.as_dashboard_display import build_schedule_link_drift
from foms.areas.order_rules.schemas.document import _ensure_dict
from foms.services.erp_mobile_order_display import build_mobile_queue_batch_context, build_mobile_queue_order_row
from foms.services.erp_order_deeplink import resolve_edit_return_back_endpoint
from foms.services.erp_permissions import can_edit_erp, can_view_order_amounts
from foms.services.order_timeline_v3 import load_order_timeline
from foms.services.orders.mobile_delete_guard import build_mobile_delete_context
from models import Order


@login_required
def erp_order_mobile_detail(order_id: int):
    """P1 mockup: 모바일 주문 상세 (/erp/orders/<id>/mobile)."""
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
    # 단건이라도 batch_ctx 없이는 ~5쿼리(첨부/미리보기/타임라인/담당자 단건조회) —
    # shipment/measurement/fragment.py 와 동일 배치 패턴.
    _batch_ctx = build_mobile_queue_batch_context(db, [order])
    order_row = build_mobile_queue_order_row(db, order, current_user, batch_ctx=_batch_ctx)
    can_edit_erp_flag = can_edit_erp(current_user)
    show_amounts = can_view_order_amounts(current_user)
    if not show_amounts:
        # 생산팀(D7): 금액 절·품목 금액을 값부터 빼서 보낸다(템플릿 가드와 함께 이중).
        order_row["amount_summary"] = None
        for _item in order_row.get("product_items") or []:
            _item["price_label"] = "-"
            _size = _item.get("size")
            _item["summary"] = _size if _size and _size != "-" else str(_item.get("title") or "")
    return_to = (request.args.get('return_to') or '').strip()
    back_endpoint = resolve_edit_return_back_endpoint(return_to)

    # AS 기준 일정 드리프트 배너(상세 최상단). 링크가 없으면 쿼리도 마크업도 없다.

    # MOBILE-DELETE-01: ⋯ 메뉴 노출은 서버 정책 게이트(ORDER_SOFT_DELETE)와 같은 값.
    mobile_delete = build_mobile_delete_context(order, current_user)

    return render_template(
        'orders/mobile_order_detail.html',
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
    """B4: 주문 QR 인쇄 라벨(고객명·주문번호·품목 1줄·QR). 새 탭 인쇄용."""
    db = get_db()
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.not_deleted_filter())
        .first()
    )
    if not order:
        abort(404)

    sd = _ensure_dict(order.structured_data) if order.structured_data else {}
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
        'orders/label.html',
        order=order,
        customer_name=customer_name,
        product_line=product_line,
    )
