"""태블릿 옆 창의 주소."""

from typing import Any

from flask import g, render_template, url_for

from foms.areas.drawing_workbench.queries.tablet_sheet import read_active_order
from foms.areas.drawing_workbench.service.tablet_sheet import tablet_sheet_fields
from foms.core.auth import login_required
from foms.core.db import get_db


@login_required
def erp_drawing_workbench_tablet_sheet(order_id: int) -> Any:
    """도면 카드를 누르면 옆에서 열리는 창의 HTML. 읽기만 하고 저장하지 않는다."""
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    order = read_active_order(db, order_id)
    if not order:
        return render_template('drawing_workbench/tablet_sheet_body.html', sheet_not_found=True, order_id=order_id)

    fields = tablet_sheet_fields(db, order, current_user)
    return render_template(
        'drawing_workbench/tablet_sheet_body.html',
        sheet_not_found=False,
        order_id=order.id,
        **fields,
        wizard_url=url_for('erp_drawing_workbench.erp_drawing_workbench_wizard', order_id=order.id),
        detail_url=url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=order.id) + '?tab=timeline',
    )
