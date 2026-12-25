"""주문 목록에서 여러 건을 한꺼번에 처리하는 주소."""

from flask import flash, redirect, request, session, url_for

from foms.areas.order_list.service.bulk import Chosen, run_bulk
from foms.core.auth import login_required, role_required
from foms.services.request_utils import get_preserved_filter_args


@login_required
@role_required(['ADMIN', 'MANAGER'])
def bulk_action():
    """고른 주문을 한꺼번에 지우거나 복사하거나 상태를 바꾸고 보던 목록으로 돌아간다."""
    action = request.form.get('action')
    order_ids = request.form.getlist('selected_order')
    if not order_ids:
        notes = [('작업할 주문을 선택해주세요.', 'warning')]
    elif not action:
        notes = [('수행할 작업을 선택해주세요.', 'warning')]
    else:
        notes = run_bulk(Chosen(action, order_ids, request.form, session.get('user_id')))
    for message, kind in notes:
        flash(message, kind)
    return redirect(url_for('order_pages.index', **get_preserved_filter_args(request.args)))
