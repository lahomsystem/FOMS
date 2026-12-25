"""수납장 현황 화면과 칸을 고치는 주소."""

from flask import render_template, request
from sqlalchemy import String, func, or_

from foms.areas.order_lookup.service.storage import update_storage_field_response
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.orders.status_constants import CABINET_STATUS, STATUS
from models import Order


@login_required
def storage_dashboard():
    """수납장 대시보드"""
    db = get_db()
    search_query = request.args.get('search_query', '').strip()

    base_query = db.query(Order).filter(
        Order.is_cabinet == True,
        Order.active_filter()
    )

    if search_query:
        search_term = f"%{search_query}%"
        id_conditions = []
        try:
            search_id = int(search_query)
            id_conditions.append(Order.id == search_id)
        except ValueError:
            id_conditions.append(func.cast(Order.id, String).ilike(search_term))  # perf-ok: bounded id search admin/cold path

        base_query = base_query.filter(
            or_(
                Order.customer_name.ilike(search_term),  # perf-ok: ix_orders_customer_name_trgm
                Order.phone.ilike(search_term),  # perf-ok: ix_orders_phone_trgm
                Order.address.ilike(search_term),  # perf-ok: ix_orders_address_trgm
                Order.product.ilike(search_term),  # perf-ok: ix_orders_product_trgm
                Order.notes.ilike(search_term),  # perf-ok: ix_orders_structured_data_text_trgm
                *id_conditions
            )
        )

    all_cabinet_orders = base_query.order_by(Order.id.desc()).all()

    # 카테고리 분류: 접수(RECEIVED), 제작중(IN_PRODUCTION), 발송(SHIPPED)
    received_orders = [o for o in all_cabinet_orders if (o.cabinet_status or 'RECEIVED') == 'RECEIVED']
    in_production_orders = [o for o in all_cabinet_orders if o.cabinet_status == 'IN_PRODUCTION']
    shipped_orders = [o for o in all_cabinet_orders if o.cabinet_status == 'SHIPPED']

    return render_template('admin/storage_dashboard.html',
                           received_orders=received_orders,
                           in_production_orders=in_production_orders,
                           shipped_orders=shipped_orders,
                           search_query=search_query,
                           CABINET_STATUS=CABINET_STATUS,
                           STATUS=STATUS)


@login_required
def update_storage_field(order_id: int):
    """수납장 typed field 저장 route. 권한은 handler in-handler 정책이 enforce 한다."""
    return update_storage_field_response(order_id)
