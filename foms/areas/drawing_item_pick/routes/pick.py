"""도면 한 장의 제품을 고르는 주소."""

from __future__ import annotations

import logging

from flask import Response, request

from foms.areas.drawing_item_pick.service.pick import PickError, pick_items, read_ask, refresh_boards
from foms.areas.drawing_item_pick.service.tags import can_pick
from foms.core.answers import done, refused
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.core.order_doc import RevisionError
from models import Order

logger = logging.getLogger(__name__)

_CHANGED = "그사이 주문이 바뀌었습니다. 화면을 새로 고친 뒤 다시 골라 주세요."


@login_required
def pick(order_id: int) -> Response | tuple[Response, int]:
    """도면이 어느 제품 것인지 적는다. 화면이 보던 판 번호와 다르면 거절한다."""
    db, user = get_db(), current_user()
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if order is None:
        return refused("주문을 찾을 수 없습니다.", 404)
    if not can_pick(user, order):
        return refused("이 주문의 도면 제품을 고를 수 없습니다.", 403)
    version = (request.headers.get("If-Match") or "").strip().strip('"')
    try:
        names = pick_items(db, order_id, user, read_ask(request.get_json(silent=True)),
                           version=int(version) if version.isdigit() else None)
        db.commit()
    except PickError as why:
        db.rollback()
        return refused(str(why), why.status)
    except RevisionError:
        db.rollback()
        return refused(_CHANGED, 409)
    except Exception:
        db.rollback()
        raise
    refresh_boards(db, order_id)
    return done({"items": names})
