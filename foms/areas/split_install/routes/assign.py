"""분할시공 주문의 차수를 읽고, 그날 시공할 도면을 고르는 주소."""

from __future__ import annotations

from typing import Any, Optional

from flask import Response, request

from foms.areas.drawing_item_pick.service.pick import PickError, refresh_boards
from foms.areas.drawing_item_pick.service.tags import can_pick
from foms.areas.split_install.service.assign import assign_drawings, read_ask
from foms.areas.split_install.service.screen import order_screen
from foms.core.answers import done, refused
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.core.order_doc import RevisionError
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Order

Answer = Response | tuple[Response, int]
_NOT_FOUND = "주문을 찾을 수 없습니다."
_CHANGED = "그사이 주문이 바뀌었습니다. 다시 골라 주세요."


def _find(db: Any, order_id: int) -> Optional[Order]:
    return db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()


@login_required
def show(order_id: int) -> Answer:
    """차수와 도면. 분할시공이 아닌 주문이면 내용이 비었다."""
    order, user = _find(get_db(), order_id), current_user()
    if order is None or not user_can_read_order(user, order):
        return refused(_NOT_FOUND, 404)
    return done(order_screen(order, user))


@login_required
def assign(order_id: int) -> Answer:
    """그날 시공할 도면을 잇는다. 화면이 보던 판 번호와 다르면 거절한다."""
    db, user = get_db(), current_user()
    order = _find(db, order_id)
    if order is None:
        return refused(_NOT_FOUND, 404)
    if not can_pick(user, order):
        return refused("이 주문의 도면을 고를 수 없습니다.", 403)
    version = (request.headers.get("If-Match") or "").strip().strip('"')
    try:
        step = assign_drawings(db, order_id, user, read_ask(request.get_json(silent=True)),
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
    return done({**(order_screen(db.get(Order, order_id), user) or {}), **step})
