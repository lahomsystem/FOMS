"""옆 창에 띄울 주문 고치기 조각의 주소."""

from __future__ import annotations

from typing import Any

from flask import abort, make_response, redirect, render_template, request, session, url_for

from foms.areas.order_edit.service.view_context import build_order_edit_get_context
from foms.areas.order_rules.service.card_rows import (
    build_mobile_queue_batch_context,
    build_mobile_queue_order_row,
)
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.core.auth import get_user_by_id, login_required, role_required
from foms.core.db import get_db
from foms.services.erp_permissions import can_edit_erp
from foms.services.feature_flags import (
    is_enabled_for_user,
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
)
from foms.services.request_utils import get_preserved_filter_args
from models import Order


def _is_top_level_document_request() -> bool:
    """브라우저가 주소를 바로 연 요청인지 본다(화면 스크립트가 조각을 받으러 온 것이 아니라).

    주소창 · 링크 · 새 탭으로 열면 ``Sec-Fetch-Dest: document`` 가 오고, ``fetch`` · XHR · htmx 는 ``empty`` 다.
    머리글이 없는 옛 브라우저는 조각을 받으러 온 것으로 본다.

    Returns:
        ``Sec-Fetch-Dest`` 가 정확히 ``"document"`` 일 때만 True.
    """
    return request.headers.get("Sec-Fetch-Dest") == "document"


def _order_edit_fragment_response(order_id: int) -> Any:
    """
    Render edit-order body HTML for tablet split HTMX swap.

    Args:
        order_id: Primary key of the order row.

    Returns:
        Flask response with HTML fragment and no-store cache headers.
    """
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()
    if order is None:
        abort(404)

    user = get_user_by_id(session.get("user_id"))
    if is_erp_order_record(order):
        if not can_edit_erp(user):
            abort(403)

    ctx = build_order_edit_get_context(order, user=user)
    ctx["preserved_args"] = get_preserved_filter_args(request.args)
    uid = session.get("user_id")
    mobile_v2 = is_mobile_v2_shell(resolve_shell_variant_cached(uid))
    # FOMS_V3_SHELL_COHORT 는 이름만 옛것이고, 지금은 휴대폰 새 화면을 쓰는 사람을 고르는 키다.
    # Railway 환경변수가 이 이름으로 걸려 있어 바꾸지 않는다.
    split_v2 = mobile_v2 and is_enabled_for_user(
        "FOMS_TABLET_SPLIT_VIEW_ENABLED",
        uid,
        cohort_key="FOMS_V3_SHELL_COHORT",
    )
    if split_v2:
        # 주문이 하나여도 묶어 읽는다. 그러지 않으면 첨부 · 미리보기 · 담당자를 하나씩 따로 읽는다.
        _batch_ctx = build_mobile_queue_batch_context(db, [order])
        ctx["mobile_order_row"] = build_mobile_queue_order_row(db, order, user, batch_ctx=_batch_ctx)
        template = "order_edit/order_detail_split_panel.html"
    else:
        template = "order_edit/foms_order_detail_fragment.html"
    body = render_template(
        template,
        **ctx,
    )
    response = make_response(body)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-FOMS-Fragment"] = "1"
    return response


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def order_edit_fragment(order_id: int) -> Any:
    """태블릿의 나눠 보기 오른쪽에 넣는 주문 고치기 본문 조각.

    이 주소를 새 탭이나 가운데 단추로 바로 열면 틀 없는 조각만 보이므로, 그런 요청은 온전한 주문 고치기
    화면으로 보낸다. ``open=erp-order`` 처럼 주소 뒤에 붙은 값은 그대로 넘긴다.

    Args:
        order_id: 주문 번호.

    Returns:
        바로 연 요청이면 주문 고치기 화면으로 보내는 302, 아니면 HTML 조각.
    """
    if _is_top_level_document_request():
        return redirect(
            url_for("order_edit.edit_order", order_id=order_id, **request.args.to_dict())
        )
    return _order_edit_fragment_response(order_id)
