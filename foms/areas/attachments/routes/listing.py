"""주문의 첨부 목록을 주는 주소."""

from __future__ import annotations

from flask import jsonify, request

from foms.areas.attachments.routes.common import find_order, refused, signed_in_user
from foms.areas.attachments.schemas.categories import normalize_attachment_category, parse_attachment_item_index
from foms.areas.attachments.service.listing import ListFilters, list_attachments
from foms.areas.attachments.service.permissions import can_manage_order_attachments
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from foms.services.orders.as_round_images import as_round_images

_TRUTHY = ("1", "true", "yes", "on")


def _asked_for(name: str) -> bool:
    """주소 뒤에 그 이름을 켜서 보냈는지."""
    return (request.args.get(name) or "").strip().lower() in _TRUTHY


def _read_filters(*, with_deleted: bool) -> tuple[ListFilters | None, str | None]:
    """목록에서 고를 것을 읽는다. ``(고를 것, 오류 문구)`` 가운데 하나만 채운다."""
    category = None
    raw_category = request.args.get("category")
    if raw_category:
        category = normalize_attachment_category(raw_category)
        if not category:
            return None, "유효하지 않은 첨부 카테고리입니다."
    raw_item_index = request.args.get("item_index")
    ok, item_index, error = parse_attachment_item_index(raw_item_index)
    if not ok:
        return None, error
    return ListFilters(
        category=category, has_item=raw_item_index is not None, item_index=item_index,
        with_deleted=with_deleted, with_superseded=_asked_for("include_superseded"),
    ), None


@login_required
def api_order_attachments_list(order_id):
    """주문의 첨부 목록.

    지운 첨부(``include_deleted=1``)는 첨부를 관리하는 사람만 볼 수 있다. 바뀌기 전 도면
    (``include_superseded=1``)은 목록을 볼 수 있는 사람이면 누구나 볼 수 있다.
    """
    try:
        db = get_db()
        order = find_order(db, order_id)
        if not order:
            return refused("주문을 찾을 수 없습니다.", 404)

        user = signed_in_user()
        with_deleted = _asked_for("include_deleted")
        if with_deleted and not can_manage_order_attachments(user, order):
            return refused("삭제된 첨부를 조회할 권한이 없습니다.", 403)
        filters, error = _read_filters(with_deleted=with_deleted)
        if filters is None:
            return refused(error, 400)

        items = list_attachments(db, order, user, filters)
        # 도면팀이 보낸 AS 도면은 첨부가 아니라서 따로 싣는다.
        return jsonify({"success": True, "attachments": items,
                        "as_rounds": as_round_images(order.structured_data, user)})
    except Exception:  # noqa: BLE001 — 어떤 오류든 화면이 읽는 꼴로 답한다
        log_handled_exception()
        return refused("첨부 파일을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


NEW_VIEWS = {"attachments.api_order_attachments_list": api_order_attachments_list}
