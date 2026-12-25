"""태블릿 옆 창의 주소."""

from flask import abort, g, make_response, redirect, render_template, request, url_for

from foms.areas.board.service.rows import build_orders_row_dtos
from foms.areas.board.service.summary import compute_orders_attachment_assignee_maps
from foms.core.auth import login_required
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
from models import Order


def _graft_sheet_proposal(db, user, order) -> dict | None:
    """태블릿 상세 'AI 제안' 상자 값(접목판 판 ③ — 설계서 docs/specs/2026-11-14-foms-graft_SPEC.md 6절).

    태블릿 칸 스위치(``cell_tablet`` — 할 일 스위치까지 같이 본다)가 켜진 사람에게만, 이 주문의 가장 새 열린 제안 하나
    (:func:`open_for_orders` — 질의 하나, 볼 수 없는 제안은 질의 단계에서 빠진다). [승인] 여부 · 손님 알림톡 줄은 :func:`graft_quick_view`.
    글은 미리 보기의 '승인하면' 값과 손님 알림톡 한 줄뿐(시공 팀 · 인원 글 없음 — D211). 넣을 값 · 사유가 필요하면 [고쳐서]만.
    알림톡 보내기 할 일은 '승인하면' 값('1건 보냄')만 홀로 보이면 이미 보낸 것처럼 읽혀(승인 대기 카드는 '보낸 적 없음 →
    1건 보냄'으로 앞뒤가 있다) 상자에서는 '승인하면 1건 보내요'로 쓴다(점검 2차 w4-12).

    Args:
        db: DB 세션.
        user: 로그인 사용자.
        order: 상세를 여는 주문.

    Returns:
        ``tablet_sheet_ai_proposal.html`` 값 또는 ``None``(스위치 꺼짐 · 열린 제안 없음 — 상자를 안 그린다).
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
    """태블릿 가로 컨트롤타워 사이드 시트 목업 fragment (읽기 요약 + 액션).

    tablet-side-sheet.js 가 그리드 행의 data-foms-sheet-url 로 이 URL을 시트 본문에 로드한다
    (edit fragment 대체). 요약 데이터는 대시보드 그리드와 동일한 표시 DTO
    (build_orders_row_dtos)로 단건 파생 — 생산 단계일 때만 run 조회 1회. 파이프라인은 시트
    크롬(JS)이 행 data-stage 로 렌더하므로 이 fragment 는 포함하지 않는다.

    Args:
        order_id: 주문 PK.

    Returns:
        HTML fragment 응답(no-store, X-FOMS-Fragment). 최상위 문서 내비게이션(주소창/새 탭)은
        정본 edit 페이지로 302(비스타일 partial 노출 방지 — fragment.py 전례).
    """
    if request.headers.get("Sec-Fetch-Dest") == "document":
        if not can_edit_erp(getattr(g, 'current_user', None)):
            # 편집 권한이 없는 팀(생산 등)은 edit 페이지로 보내도 다시 막힌다 — 모바일 상세로(설계서 F7 ②, 11-09).
            return redirect(url_for('erp_dashboard.erp_order_mobile_detail', order_id=order_id))
        return redirect(url_for('order_edit.edit_order', order_id=order_id, open='erp-order'))

    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()
    if order is None:
        abort(404)

    current_user = getattr(g, 'current_user', None)
    if is_erp_order_record(order) and not can_edit_erp(current_user):
        abort(403)

    sd = _ensure_dict(order.structured_data)
    page_sds = {order.id: sd}
    _maps = compute_orders_attachment_assignee_maps(db, [order], page_sds)
    att_counts = {int(k): int(v) for k, v in (_maps.get("att_counts") or {}).items()}
    user_map = {int(k): str(v) for k, v in (_maps.get("user_map") or {}).items()}
    rows = build_orders_row_dtos([order], page_sds, att_counts, user_map, current_user,
                                 production_run_ids=production_run_ids_for(db, [order], page_sds))
    row = rows[0]
    row["attachment_preview_items"] = batch_resolve_queue_attachment_preview_items(
        db, [order.id]
    ).get(order.id, [])

    body = render_template(
        'orders/partials/tablet_dashboard_sheet.html',
        o=row,
        team_labels=TEAM_LABELS,
        can_edit_erp=can_edit_erp(current_user),
        graft_proposal=_graft_sheet_proposal(db, current_user, order),
    )
    response = make_response(body)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-FOMS-Fragment"] = "1"
    return response


NEW_VIEWS = {
    "erp_dashboard.erp_dashboard_tablet_sheet": erp_dashboard_tablet_sheet,
}
