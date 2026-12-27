"""패킹 목록을 읽고 저장하는 주소."""

from __future__ import annotations

import logging
from typing import Any, Mapping, Optional

from flask import Response, jsonify, request, session

from foms.areas.packing.queries.packing_access import can_view_packing
from foms.areas.packing.schemas.packing_access import PACKING_DENIED_MESSAGE
from foms.areas.packing.service.packing_factory import PackingRefusal
from foms.areas.packing.service.packing_request import BadPackingRequest, read_request
from foms.areas.packing.service.packing_save import (
    PACKING_WRITE_POLICY_ID,
    NothingChanged,
    NotReadyToDepart,
    save_packing,
    send_once,
)
from foms.areas.packing.service.packing_view import for_day, order_payload, resent_payload
from foms.core.auth import get_user_by_id
from foms.core.db import get_db
from foms.core.order_doc import RevisionError
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from models import Order

logger = logging.getLogger(__name__)

Answer = Response | tuple[Response, int]


def _refuse(error: str, status: int, **extra: Any) -> Answer:
    return jsonify({"success": False, "error": error, **extra}), status


def _day() -> str:
    return str(request.args.get("date") or "")


def _find_order(order_id: int) -> Optional[Order]:
    return get_db().query(Order).filter(Order.id == order_id, Order.active_filter()).first()


def _doc(order: Order) -> dict[str, Any]:
    return order.structured_data if isinstance(order.structured_data, dict) else {}


def packing_get(order_id: int) -> Answer:
    """패킹 목록을 읽는다. 체크할 수 없는 팀도 볼 수 있는 사람이면 연다."""
    user = get_user_by_id(session.get("user_id"))
    if not user:
        return _refuse("로그인이 필요합니다.", 401)
    if not can_view_packing(user):
        return _refuse(PACKING_DENIED_MESSAGE, 403)
    order = _find_order(order_id)
    if not order:
        return _refuse("주문을 찾을 수 없습니다.", 404)
    return jsonify({"success": True, "data": for_day(order, order_payload(_doc(order), user), _day())})


def packing_save(order_id: int) -> Answer:
    """체크, 누락 신고, 줄 더하기, 상차 완료, 출발 보고를 저장한다.

    본문은 `{updates?, add?, departed?, loaded?}` 다. `If-Match` 를 보내면 그 버전일 때만 쓰고,
    `Idempotency-Key` 가 같은 요청은 한 번만 쓴다.
    """
    user = get_user_by_id(session.get("user_id"))
    decision = evaluate_policy(POLICY_REGISTRY[PACKING_WRITE_POLICY_ID], user)
    if not decision.allowed:
        return _refuse(decision.reason, decision.status, data=None, message=decision.reason, code=decision.code)
    try:
        wanted = read_request(request.get_json(silent=True) or {})
    except BadPackingRequest as bad:
        return _refuse(bad.message, 400, **({} if bad.data is None else {"data": bad.data}))
    order = _find_order(order_id)
    if not order:
        return _refuse("주문을 찾을 수 없습니다.", 404)
    try:
        expected_versions = _expected_versions(order_id)
    except ValueError:
        return _refuse("If-Match 형식이 올바르지 않습니다.", 400)
    once = send_once(order_id, wanted, (request.headers.get("Idempotency-Key") or "").strip() or None)
    db = get_db()
    try:
        outcome, data = save_packing(db, order, user, wanted, expected_versions=expected_versions, once=once)
        db.commit()
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌린 뒤 화면이 읽을 수 있는 답으로 바꾼다.
        # failopen: intentional: 뜻밖의 오류는 _failed 가 기록한다
        db.rollback()
        return _failed(exc)
    if outcome.replayed:
        data = resent_payload(_doc(db.query(Order).filter(Order.id == order_id).first()), user)
    answer = jsonify({"success": True, "data": {**for_day(order, data, _day()),
                                                "mutation_receipt": outcome.read_receipt_id}})
    answer.headers.update(outcome.headers)
    return answer


def _expected_versions(order_id: int) -> Optional[Mapping[int, int]]:
    raw = (request.headers.get("If-Match") or "").strip().strip('"')
    return {order_id: int(raw)} if raw else None


def _failed(exc: Exception) -> Answer:
    """저장하다 난 오류를 답으로 바꾼다."""
    if isinstance(exc, NothingChanged):
        answer = jsonify({"success": True, "data": {**exc.data, "mutation_receipt": None}})
        answer.headers["Cache-Control"] = "no-store"
        return answer
    if isinstance(exc, NotReadyToDepart):
        return _refuse(str(exc), 400)
    if isinstance(exc, PackingRefusal):
        return _refuse(exc.message, exc.status, data={"code": exc.code, **exc.extra}, code=exc.code)
    if isinstance(exc, RevisionError):
        return _refuse(str(exc), exc.status_code, code=exc.error_code)
    logger.error("[SHIPMENT_PACKING] save error: %s", exc, exc_info=exc)
    return _refuse(str(exc), 500)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment.api_shipment_packing_get": packing_get,
    "erp_shipment.api_shipment_packing_save": packing_save,
}
