"""첨부 주소들이 함께 쓰는 것: 로그인한 사람, 주문과 첨부 찾기, 거절과 실패의 답."""

from __future__ import annotations

from typing import Any

from flask import Response, jsonify, session

from foms.areas.attachments.service.events import invalidate_attachment_caches
from foms.areas.attachments.service.shape import serialize_attachment
from foms.core.auth import get_user_by_id
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from models import Order, OrderAttachment


def signed_in_user_id() -> Any:
    """로그인한 사람의 번호."""
    return session.get("user_id")


def signed_in_user() -> Any:
    """로그인한 사람. 로그인하지 않았으면 None."""
    user_id = signed_in_user_id()
    return get_user_by_id(user_id) if user_id else None


def find_order(db: Any, order_id: int) -> Order | None:
    """주문 하나."""
    return db.query(Order).filter(Order.id == order_id).first()


def find_attachment(db: Any, order_id: int, attachment_id: int) -> OrderAttachment | None:
    """그 주문에 달린 첨부 하나. 지운 첨부와 다른 주문의 첨부는 찾지 않는다."""
    return (
        db.query(OrderAttachment)
        .filter(OrderAttachment.id == attachment_id, OrderAttachment.order_id == order_id)
        .first()
    )


def refused(message: str | None, status: int) -> tuple:
    """까닭을 적은 거절 답."""
    return jsonify({"success": False, "message": message}), status


def save_and_show(db: Any, attachment: OrderAttachment, order: Order | None, user: Any) -> Response:
    """고친 것을 저장하고 현황판 캐시를 비운 뒤, 고친 첨부를 답으로 준다."""
    db.commit()
    invalidate_attachment_caches()
    db.refresh(attachment)
    return jsonify({"success": True, "attachment": serialize_attachment(attachment, order=order, user=user)})


def undo_changes(note: str) -> None:
    """저장하다 만 것을 되돌린다. 되돌리기도 실패하면 ``note`` 를 붙여 기록만 남긴다."""
    db = get_db()
    try:
        db.rollback()
    except Exception:  # noqa: BLE001 — 되돌리기가 실패해도 처음 오류로 답해야 한다
        log_handled_exception(note)


def failed(error: Exception) -> tuple:
    """처리하다 난 오류를 기록하고 500 으로 답한다. except 안에서 부른다."""
    log_handled_exception()
    return refused(str(error), 500)
