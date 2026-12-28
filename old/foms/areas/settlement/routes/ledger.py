"""정산 공제를 넣고 취소하는 주소."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from flask import Response, jsonify, request
from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.service.deductions import (
    DeductionError,
    SavedDeduction,
    issue_deduction,
    void_deduction,
)
from foms.core.auth import current_user, is_accounting_or_admin
from foms.core.db import get_db
from foms.core.order_doc import RevisionError
from foms.services.error_logging import log_handled_exception
from foms.services.sales_commission.deduction_notify import notify_freelancer_deduction

if TYPE_CHECKING:
    from models import User

__all__ = ["NEW_VIEWS"]

_LOGIN_MESSAGE = "로그인이 필요합니다."
_CONFLICT_MESSAGE = "그사이 다른 사람이 이 주문을 저장했어요. 화면을 새로 고친 뒤 다시 해 주세요."

Answer = Response | tuple[Response, int]


def issue(order_id: int) -> Answer:
    """공제 한 건을 넣는다."""
    user = _signed_in_user()
    if user is None:
        return _refused(401, _LOGIN_MESSAGE)
    data = _request_body()

    def write(db: Session | scoped_session) -> SavedDeduction:
        if_match = request.headers.get("If-Match")
        return issue_deduction(db, order_id=order_id, actor=user, data=data, if_match=if_match)

    return _save(order_id, write, _issued, voided=False, failure="비용 청구를 저장하지 못했어요.")


def void(order_id: int, ded_id: str) -> Answer:
    """공제 한 건을 취소한다. 회계팀과 관리자만 할 수 있다."""
    user = _signed_in_user()
    if user is None:
        return _refused(401, _LOGIN_MESSAGE)
    if not is_accounting_or_admin(user) or user.partner_org_id is not None:
        return _refused(403, "회계팀과 관리자만 차감을 취소할 수 있어요.")
    reason = _request_body().get("reason")

    def write(db: Session | scoped_session) -> SavedDeduction:
        return void_deduction(
            db,
            order_id=order_id,
            deduction_id=ded_id,
            actor=user,
            reason=reason,
            if_match=request.headers.get("If-Match"),
        )

    return _save(order_id, write, _voided, voided=True, failure="차감을 취소하지 못했어요.")


def _save(
    order_id: int,
    write: Callable[[Session | scoped_session], SavedDeduction],
    answer: Callable[[SavedDeduction], dict[str, Any]],
    *,
    voided: bool,
    failure: str,
) -> Answer:
    """저장이 끝난 뒤에만 프리랜서에게 알린다. 저장하지 못하면 모두 되돌리고 까닭을 답한다."""
    db = get_db()
    try:
        saved = write(db)
        db.commit()
    except DeductionError as exc:
        db.rollback()
        return _refused(exc.status, exc.message)
    except RevisionError as exc:
        db.rollback()
        message = _CONFLICT_MESSAGE if exc.status_code == 409 else str(exc)
        return _refused(exc.status_code, message, exc.error_code)
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고, 화면이 읽을 수 있는 답으로 바꾼다.
        db.rollback()
        log_handled_exception(f"settlement deduction write order={order_id}")
        return _refused(500, failure)
    actor = _signed_in_user()
    actor_id = actor.id if actor is not None else None
    notify_freelancer_deduction(
        db, order_id, saved["deduction"], voided=voided, actor_user_id=actor_id
    )
    response = jsonify({"success": True, **answer(saved), "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response


def _issued(saved: SavedDeduction) -> dict[str, Any]:
    """화면마다 바깥 칸과 `data` 가운데 한쪽만 읽으므로 두 곳에 모두 담는다."""
    shown = {"deduction_id": saved["deduction"]["id"], "settlement": saved["settlement"]}
    return {
        "message": "비용 청구가 등록되었습니다.",
        **shown,
        "data": {**shown, "mutation_version": saved["mutation_version"]},
    }


def _voided(saved: SavedDeduction) -> dict[str, Any]:
    return {"data": saved}


def _signed_in_user() -> User | None:
    """로그인한 사람. 쓰지 않기로 한 계정은 로그인하지 않은 것으로 본다."""
    user = current_user()
    return None if user is None or user.is_active is False else user


def _request_body() -> dict[str, Any]:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def _refused(status: int, message: str, code: str | None = None) -> tuple[Response, int]:
    body = {"success": False, "data": None, "error": message, "message": message}
    if code:
        body["code"] = code
    return jsonify(body), status


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_completion.api_settlement_deduction_void": void,
    "erp_orders_completion.api_settlement_issue": issue,
}
