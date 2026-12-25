"""이번 방문에 시공할 제품 목록의 주소."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request, session

from foms.areas.construction_work.service.item_visit import _ERR_DATE, _ERR_NOT_FOUND, _fail, _is_gone
from foms.core.db import get_db
from foms.services.construction.my_drawings import my_item_refs
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.feature_flags import is_item_construction_done_enabled
from foms.services.measurement.visit_check import normalize_visit_date
from foms.services.orders.construction_visit import done_entries
from foms.services.orders.item_construction_done import is_split_order, remaining_summary, visit_candidates
from models import Order, User


def _mine_only(order: Order, items: list[dict[str, Any]], day_iso: str) -> list[dict[str, Any]]:
    """시공팀은 그날 내가 시공자인 제품만(사장님 2026-12-14 "오늘 끝낸 제품도 본인 건만 나오게").

    품목 시공자를 안 나눈 주문 · 이름이 안 맞는 계정은 그날 내 품목이 0개라 전부 그대로 둔다(목록이 비지 않게).
    """
    user = get_db().get(User, session.get("user_id")) if session.get("user_id") else None
    if getattr(user, "team", None) != "CONSTRUCTION":
        return items
    mine = my_item_refs(order, user, day_iso)
    return [it for it in items if it["ref"] in mine] if mine else items


# --------------------------------------------------------------------------- #
# GET 오늘 끝낸 제품 목록
# --------------------------------------------------------------------------- #
@erp_construction_edit_required  # 로그인 없으면 401 · 시공 권한(can_act_construction) 없으면 403
def api_construction_visit_items(order_id):
    """[시공 완료] 창의 "오늘 끝낸 제품" 체크 목록. 스위치가 꺼졌거나 나눠 시공이 아니면 빈 목록."""
    raw_date = request.args.get("date")
    day_iso = normalize_visit_date(raw_date) if raw_date else get_today_kst().isoformat()
    if day_iso is None:
        return _fail(_ERR_DATE, 400)
    order = get_db().get(Order, order_id)
    if _is_gone(order):
        return _fail(_ERR_NOT_FOUND, 404)

    sd = _ensure_dict(order.structured_data)
    enabled = is_item_construction_done_enabled()
    split = enabled and is_split_order(sd)
    data = {
        "enabled": enabled,
        "split": split,
        "date": day_iso,
        "items": _mine_only(order, visit_candidates(sd, day_iso), day_iso) if split else [],
        "done": done_entries(sd) if split else [],
        "remaining_summary": remaining_summary(sd) if split else "",
    }
    return jsonify({"success": True, "data": data, "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_construction.api_construction_visit_items": api_construction_visit_items,
}
