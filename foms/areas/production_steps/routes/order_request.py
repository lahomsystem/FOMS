"""주문 하나의 제작 단계를 바꾸는 주소가 함께 쓰는 차례. 주문을 찾고, 일을 시키고, 저장하고, 답한다."""

from __future__ import annotations

from typing import Any, Callable

from flask import Response, jsonify, request, session

from foms.areas.production_steps.routes.answers import Answer
from foms.areas.production_steps.service.order_request import OrderRequest, Refused
from foms.core.auth import get_user_by_id
from foms.core.db import get_db
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    resolve_admin_override,
)
from foms.core.order_doc import lock_order_row
from foms.services.orders.state_axes import read_main_stage
from foms.services.error_logging import log_handled_exception
from models import Order


def answer_order_request(
    order_id: int, *, route: str, lock: bool,
    read: Callable[[dict[str, Any]], dict[str, Any]],
    work: Callable[..., Any],
    answer: Callable[[OrderRequest, Any], dict[str, Any]],
) -> Response | Answer:
    """요청 하나를 처리한다. 거절과 오류의 글은 답의 ``message`` 에 싣는다.

    Args:
        order_id: 바꿀 주문.
        route: 관리자 강제 진행 기록에 적을 주소 이름.
        lock: 주문을 처음 읽을 때부터 잠글지.
        read: 요청 본문에서 ``work`` 에 넘길 값을 꺼낸다.
        work: 할 일. 거절할 때는 ``Refused`` 를 던진다.
        answer: 저장한 뒤에 부른다. ``work`` 가 준 값으로 답을 만든다.
    """
    db = get_db()
    try:
        order = lock_order_row(db, order_id) if lock else db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404
        body = request.get_json(silent=True) or {}
        values = read(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        denied = admin_override_error(user, body)
        if denied is not None:
            log_admin_override_denied(db, order_id=order_id, gate=denied[0].get_json().get("code"), route=route, user=user)
            return denied
        req = OrderRequest(db=db, order=order, order_id=order_id, body=body, user=user, user_id=user_id,
                           override=resolve_admin_override(user, body), route=route, from_stage=read_main_stage(order))
        result = work(req, **values)
        db.commit()
        return jsonify(answer(req, result))
    except Refused as refusal:
        if refusal.undo:
            db.rollback()
        return jsonify(refusal.body), refusal.status
    except Exception:  # noqa: BLE001 — 어떤 오류든 화면이 읽을 수 있는 답으로 바꾼다.
        log_handled_exception("제작 단계 요청")
        db.rollback()
        return jsonify({"success": False, "message": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500
