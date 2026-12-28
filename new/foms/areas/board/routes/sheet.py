"""태블릿 옆 창의 주소."""

from flask import abort, make_response, redirect, render_template, request, url_for

from foms.areas.board.queries.page import order_for_sheet
from foms.areas.board.service.page import with_number_keys
from foms.areas.board.service.rows import build_orders_row_dtos
from foms.areas.board.service.summary import compute_orders_attachment_assignee_maps
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.persistence.graft.models import ErpActionProposal
from foms.services import graft_flags
from foms.services.erp_actions.registry import ACTIONS as ERP_ACTIONS
from foms.services.erp_actions.registry import REJECT_CODES, REJECT_LABELS
from foms.services.erp_actions.views import NOTICE_HEAD, open_for_orders
from foms.services.erp_actions.views import quick_view as graft_quick_view
from foms.services.erp_display import _ensure_dict
from foms.services.erp_mobile_order_display import (
    batch_resolve_queue_attachment_preview_items,
)
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_permissions import can_edit_erp
from foms.services.orders.board_state_display import production_run_ids_for
from foms.services.orders.team_labels import TEAM_LABELS


def _graft_sheet_proposal(db, user, order) -> dict | None:
    """태블릿 옆 창의 'AI 제안' 상자에 넣을 값. 태블릿 칸 스위치가 켜진 사람에게만 보인다.

    보내는 할 일을 '1건 보냄'이라고만 적으면 이미 보낸 것처럼 읽힌다. 그래서 '승인하면 1건 보내요'로 고쳐 적는다.

    Returns:
        이 주문에서 가장 새로 나온 열린 제안의 값. 스위치가 꺼졌거나 제안이 없으면 `None` 이고 상자를 그리지 않는다.
    """
    if not graft_flags.enabled("cell_tablet", user):
        return None
    item = open_for_orders(db, user, [order.id]).get(order.id)
    row = db.get(ErpActionProposal, item["id"]) if item else None
    spec = ERP_ACTIONS.get(row.action) if row is not None else None
    if row is None or spec is None:
        return None

    first = (row.preview or [{}])[0] or {}
    quick = graft_quick_view(row, order)
    after = str(first.get("after") or "")
    if str(first.get("field") or "").startswith(NOTICE_HEAD) and after.endswith(" 보냄"):
        after = f"승인하면 {after[:-len(' 보냄')]} 보내요"
    return {
        "id": row.id, "label": item["label"], "agent_label": item["agent_label"], "after": after,
        "can_decide": bool(item["can_decide"]), "base_version": row.base_version,
        "needs_input": quick["needs_input"], "notice": quick["notice"],
        "order_href": f"/erp/orders/{order.id}",
        "inbox_href": url_for("brain_web.index", tab="inbox", proposal=row.id),
        "reject_codes": [(code, REJECT_LABELS[code]) for code in REJECT_CODES],
    }


@login_required
def erp_dashboard_tablet_sheet(order_id: int):
    """태블릿에서 주문 줄을 누르면 옆에 열리는 창의 내용. 진행 단계 띠는 창의 틀이 그리므로 여기에 없다.

    주소창이나 새 탭으로 바로 열면 꾸밈 없는 조각만 보이므로 제 화면으로 보낸다.
    """
    user = current_user()
    if request.headers.get("Sec-Fetch-Dest") == "document":
        return _to_full_page(order_id, can_edit_erp(user))

    db = get_db()
    order = order_for_sheet(db, order_id)
    if order is None:
        abort(404)
    if is_erp_order_record(order) and not can_edit_erp(user):
        abort(403)

    body = render_template(
        'board/sheet.html',
        o=_sheet_row(db, user, order),
        team_labels=TEAM_LABELS,
        can_edit_erp=can_edit_erp(user),
        graft_proposal=_graft_sheet_proposal(db, user, order),
    )
    response = make_response(body)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-FOMS-Fragment"] = "1"
    return response


def _to_full_page(order_id: int, can_edit: bool):
    """주문을 고칠 수 있으면 고치는 화면으로, 없으면 거기서 또 막히므로 주문 상세로 보낸다."""
    if can_edit:
        return redirect(url_for('order_edit.edit_order', order_id=order_id, open='erp-order'))
    return redirect(url_for('erp_dashboard.erp_order_mobile_detail', order_id=order_id))


def _sheet_row(db, user, order) -> dict:
    """현황판 목록의 줄과 같은 값에 미리 볼 사진을 더한다."""
    documents = {order.id: _ensure_dict(order.structured_data)}
    file_counts, names = with_number_keys(compute_orders_attachment_assignee_maps(db, [order], documents))
    row = build_orders_row_dtos([order], documents, file_counts, names, user,
                                production_run_ids=production_run_ids_for(db, [order], documents))[0]
    row["attachment_preview_items"] = batch_resolve_queue_attachment_preview_items(db, [order.id]).get(order.id, [])
    return row


NEW_VIEWS = {
    "erp_dashboard.erp_dashboard_tablet_sheet": erp_dashboard_tablet_sheet,
}
