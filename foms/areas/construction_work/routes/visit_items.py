"""이번 방문에 시공할 제품 목록의 주소."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request, session

from foms.areas.construction_work.routes.common import Answer, answer
from foms.areas.construction_work.service.requests import is_gone
from foms.areas.construction_work.service.visit_parts import ERR_DATE, ERR_NOT_FOUND, refuse
from foms.core.clock import get_today_kst
from foms.core.db import get_db
from foms.core.order_doc import read_doc
from foms.services.construction.my_drawings import my_item_refs
from foms.services.construction.photo_products import photo_products
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.feature_flags import is_item_construction_done_enabled
from foms.services.measurement.visit_check import normalize_visit_date
from foms.services.orders.construction_visit import done_entries
from foms.services.orders.item_construction_done import is_split_order, remaining_summary, visit_candidates
from models import Order, User


def _mine_only(order: Order, items: list[dict[str, Any]], day_iso: str) -> list[dict[str, Any]]:
    """시공팀에게는 그날 자기가 시공하는 제품만 보여 준다.

    제품마다 시공자를 나누지 않은 주문이거나 계정 이름이 달라 자기 제품이 하나도 없으면, 목록이 비지 않게 모두 보여 준다.
    """
    user = get_db().get(User, session.get("user_id")) if session.get("user_id") else None
    if getattr(user, "team", None) != "CONSTRUCTION":
        return items
    mine = my_item_refs(order, user, day_iso)
    return [it for it in items if it["ref"] in mine] if mine else items


@erp_construction_edit_required  # 로그인 없으면 401 · 시공 권한(can_act_construction) 없으면 403
def api_construction_visit_items(order_id: int) -> Answer:
    """[시공 완료] 창에서 고르는 "오늘 끝낸 제품" 목록. 기능을 껐거나 나눠 시공하는 주문이 아니면 비어 있다."""
    raw_date = request.args.get("date")
    day_iso = normalize_visit_date(raw_date) if raw_date else get_today_kst().isoformat()
    if day_iso is None:
        return answer(refuse(ERR_DATE, 400))
    order = get_db().get(Order, order_id)
    if is_gone(order):
        return answer(refuse(ERR_NOT_FOUND, 404))

    sd = read_doc(order.structured_data)
    enabled = is_item_construction_done_enabled()
    split = enabled and is_split_order(sd)
    data = {
        "enabled": enabled,
        "split": split,
        "date": day_iso,
        "items": _mine_only(order, visit_candidates(sd, day_iso), day_iso) if split else [],
        "done": done_entries(sd) if split else [],
        "remaining_summary": remaining_summary(sd) if split else "",
        "photo_products": photo_products(sd, get_db().get(User, session.get("user_id"))),
    }
    return jsonify({"success": True, "data": data, "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_construction.api_construction_visit_items": api_construction_visit_items,
}
