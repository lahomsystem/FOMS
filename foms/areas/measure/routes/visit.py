"""실측 '다녀옴' 표시를 켜고 끄는 주소."""

from __future__ import annotations

import logging
from typing import Any

from flask import jsonify, request, session

from foms.areas.measure.routes.headers import read_expected_versions, read_idempotency_key, with_headers
from foms.areas.measure.schemas.visit_marks import normalize_visit_date
from foms.areas.measure.service.visits import (
    MEASUREMENT_VISIT_POLICY_ID,
    VisitMark,
    VisitNotSavedError,
    mark_visit,
)
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.revision import RevisionError
from models import Order

__all__ = ["NEW_VIEWS"]

logger = logging.getLogger(__name__)

_ERR_DATE = "실측일 형식이 올바르지 않습니다 (YYYY-MM-DD)."
_ERR_DONE = "체크 값(done)은 true 또는 false 여야 합니다."
_ERR_NOT_FOUND = "주문을 찾을 수 없습니다."
_ERR_IF_MATCH = "If-Match 형식이 올바르지 않습니다."
_ERR_SERVER = "실측 체크 저장 중 오류가 발생했습니다."


def _fail(error: str, status: int, **extra: Any):
    payload: dict = {"success": False, "data": None, "error": error}
    payload.update(extra)
    return jsonify(payload), status


def _by_name(user: Any) -> str:
    return getattr(user, "name", None) or session.get("username") or "SYSTEM"


@login_required
def measurement_visit_response(order_id: int) -> Any:
    """그 날짜에 다녀왔다고 적거나 지운다. 이미 그 상태면 ``changed`` 가 거짓이다."""
    db = get_db()
    user = current_user()
    decision = evaluate_policy(POLICY_REGISTRY[MEASUREMENT_VISIT_POLICY_ID], user)
    if not decision.allowed:
        return _fail(decision.reason, decision.status, message=decision.reason, code=decision.code)

    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    date_iso = normalize_visit_date(body.get("date"))
    if not date_iso:
        return _fail(_ERR_DATE, 400)
    done = body.get("done")
    if not isinstance(done, bool):
        return _fail(_ERR_DONE, 400)
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        return _fail(_ERR_NOT_FOUND, 404)
    try:
        expected_versions = read_expected_versions(order_id)
    except ValueError:
        return _fail(_ERR_IF_MATCH, 400)

    mark = VisitMark(
        order_id=order_id, date_iso=date_iso, done=done,
        user_id=session.get("user_id") or getattr(user, "id", None), by_name=_by_name(user),
        expected_versions=expected_versions, idempotency_key=read_idempotency_key(),
    )
    try:
        saved = mark_visit(db, order, mark)
    except RevisionError as error:
        return _fail(str(error), error.status_code, code=error.error_code)
    except VisitNotSavedError:
        logger.exception("[ORDERS] measurement-visit 저장 오류 order_id=%s", order_id)
        return _fail(_ERR_SERVER, 500)
    return with_headers(jsonify({"success": True, "data": saved.data, "error": None}), saved.headers)


NEW_VIEWS = {"orders.api_order_measurement_visit": measurement_visit_response}
