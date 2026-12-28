"""체크리스트를 읽고 확인하는 주소."""

from __future__ import annotations

from typing import Any, Optional

from flask import Response, request

from foms.services.install_checklist.access import enabled
from foms.services.install_checklist.check import CheckRefused, set_check
from foms.services.install_checklist.views import desk_list
from foms.core.answers import done, refused
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.core.order_doc import read_doc
from foms.services.erp_permissions import erp_construction_edit_required
from models import Order

Answer = Response | tuple[Response, int]


def _open_order(db: Any, order_id: int) -> Optional[Order]:
    """지우지 않은 주문. 스위치를 껐으면 없는 것으로 친다."""
    order = db.get(Order, order_id) if enabled() else None
    return None if order is None or order.status == "DELETED" or order.deleted_at is not None else order


@login_required
def desk(order_id: int) -> Answer:
    """도면 마법사가 읽는, 기사님이 확인한 줄."""
    order = _open_order(get_db(), order_id)
    return done(desk_list(read_doc(order.structured_data))) if order else refused("주문을 찾을 수 없습니다.", 404)


@login_required
@erp_construction_edit_required
def check_row(order_id: int) -> Answer:
    """기사님이 한 줄을 확인하거나 취소한다. 켜고 끌 값을 그대로 받아, 두 번 눌려도 결과가 같다."""
    db = get_db()
    order = _open_order(db, order_id)
    if order is None:
        return refused("주문을 찾을 수 없습니다.", 404)
    body = request.get_json(silent=True)
    asked = body if isinstance(body, dict) else {}
    sheet_id, item_id, is_checked = (asked.get(key) for key in ("sheet_id", "item_id", "checked"))
    if not (isinstance(sheet_id, str) and isinstance(item_id, str) and isinstance(is_checked, bool)):
        return refused("확인할 내용을 찾지 못했습니다. 화면을 새로 고쳐 주세요.", 400)
    try:
        set_check(db, order, sheet_id, item_id, is_checked, current_user())
        db.commit()
    except CheckRefused as why:
        db.rollback()
        return refused(str(why), 409)
    except Exception:
        db.rollback()
        raise
    return done({"checked": is_checked})
