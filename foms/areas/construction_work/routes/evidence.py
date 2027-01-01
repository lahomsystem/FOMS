"""시공 사진 · 서명을 증빙에 올리고 빼는 주소."""

from collections.abc import Callable
from typing import Any

from flask import jsonify, request, session

from foms.areas.construction_work.routes.common import Answer, with_order
from foms.areas.construction_work.service.evidence import (
    Photo,
    PhotoRefused,
    add_photo,
    read_photo,
    remove_photo,
)
from foms.core.auth import login_required
from foms.core.order_doc import lock_order_row
from foms.services.erp_permissions import erp_construction_edit_required
from models import Order

Change = Callable[[Any, Order, Photo, Any], dict[str, Any]]


@login_required
@erp_construction_edit_required
def api_construction_evidence(order_id: int) -> Answer:
    """올려 둔 시공 첨부를 증빙(시공 전 · 시공 뒤 · 서명)으로 잇는다."""
    return _change(order_id, ("before", "after", "signature"), add_photo,
                   failed="사진과 서명을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", log_as="construction-evidence")


@login_required
@erp_construction_edit_required
def api_construction_evidence_remove(order_id: int) -> Answer:
    """증빙에서 시공 전 · 시공 뒤 사진 하나를 뺀다."""
    return _change(order_id, ("before", "after"), remove_photo,
                   failed="사진을 빼지 못했습니다. 잠시 뒤 다시 해 주세요.", log_as="construction evidence remove")


def _change(order_id: int, kinds: tuple[str, ...], change: Change, *, failed: str, log_as: str) -> Answer:
    """주문을 잠그고 증빙을 고쳐 저장한다. 바뀐 증빙 묶음을 답으로 돌려준다."""

    def step(db: Any, order: Order) -> Answer:
        try:
            photo = read_photo(request.get_json(silent=True) or {}, kinds)
            evidence = change(db, order, photo, session.get("user_id"))
        except PhotoRefused as refused:
            return jsonify(refused.body), 400
        db.commit()
        return jsonify({"success": True, "data": evidence})

    # 잠그고 읽어야 그사이 다른 사람이 저장한 '시공 끝' 표시와 이력을 덮어쓰지 않는다.
    return with_order(order_id, step, failed=failed, log_as=log_as, find=lock_order_row,
                      missing="주문을 찾을 수 없습니다.", key="error")


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_construction.api_construction_evidence": api_construction_evidence,
    "erp_orders_construction.api_construction_evidence_remove": api_construction_evidence_remove,
}
