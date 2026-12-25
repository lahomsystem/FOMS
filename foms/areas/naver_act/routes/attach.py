"""네이버 주문을 우리 주문에 붙이고 떼는 주소."""

from __future__ import annotations

from typing import Any

from flask import Response, session, url_for
from sqlalchemy.orm import Session

from foms.areas.naver_act.routes.replies import (
    answers_refusal,
    asked,
    asked_order_id,
    asked_text,
    need_workbench,
    viewer_is_admin,
)
from foms.areas.naver_act.service.links import attach_order, detach_order, made_its_order, undo_order_creation
from foms.areas.naver_act.service.reconcile import reconcile_repay
from foms.core.answers import done
from foms.core.auth import login_required, role_required
from foms.core.db import get_db

__all__ = ["NEW_VIEWS"]


def _done_with_order(data: dict[str, Any]) -> Response:
    """잘 끝났다는 답에 그 주문을 여는 주소를 더한다."""
    return done({**data, "edit_url": url_for("order_edit.edit_order", order_id=data["order_id"], open="erp-order")})


def _asked_code(payload: dict[str, Any], name: str) -> str:
    return str(payload.get(name) or "").strip().upper()


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@answers_refusal
def naver_ingest_attach_order(link_id: int):
    """추가 결제나 다시 결제한 네이버 주문을 새 주문으로 만들지 않고 있던 주문에 붙인다."""
    payload = asked()
    order_id = asked_order_id(payload, "붙일 주문을 지정하세요.")
    return _done_with_order(attach_order(get_db(), link_id=link_id, order_id=order_id,
                                         relation=_asked_code(payload, "relation"), user_id=session.get("user_id")))


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@answers_refusal
def naver_ingest_repay_reconcile(link_id: int):
    """다시 결제한 네이버 주문을 정리한다. 있던 주문에 붙이거나(``SUCCEED``) 휴지통에 보낸다(``DISCARD``)."""
    need_workbench("이 화면에서는 정리를 할 수 없습니다.")
    payload = asked()
    order_id = asked_order_id(payload, "정리할 주문을 지정하세요.")
    return _done_with_order(reconcile_repay(
        get_db(), link_id=link_id, order_id=order_id, relation=_asked_code(payload, "relation"),
        fork=_asked_code(payload, "fork"), reason=asked_text(payload, "reason", 500),
        user_id=session.get("user_id"), is_admin=viewer_is_admin()))


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@answers_refusal
def naver_ingest_detach_order(link_id: int):
    """붙인 것을 되돌린다. 새 주문을 만든 줄이면 그 주문을 휴지통에 보내고 막 모은 때로 되돌린다."""
    db = get_db()
    if made_its_order(db, link_id):
        return _undo_created_order_response(db, link_id)
    return done(detach_order(db, link_id=link_id, user_id=session.get("user_id")))


def _undo_created_order_response(db: Session, link_id: int) -> Response:
    """새로 만든 주문을 되돌리고 답을 만든다."""
    return done(undo_order_creation(db, link_id=link_id, note=asked_text(asked(), "reason", 500),
                                    user_id=session.get("user_id"), is_admin=viewer_is_admin()))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_attach_order": naver_ingest_attach_order,
    "admin.naver_ingest_repay_reconcile": naver_ingest_repay_reconcile,
    "admin.naver_ingest_detach_order": naver_ingest_detach_order,
}
