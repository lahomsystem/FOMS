"""AS 기사 주소들이 함께 쓰는 실패 응답."""

from __future__ import annotations

from typing import Any

from flask import jsonify

from foms.api.cs.as_orders import _as_error_response, _load_active_order
from models import Order


def fail(message: str, status: int) -> Any:
    """실패 응답 — ``error`` 가 정본이고 옛 AS API 와 맞추려 ``message`` 에도 같은 글을 싣는다."""
    return jsonify({"success": False, "data": None, "error": message, "message": message}), status


def save_failed(db: Any, exc: Exception) -> Any:
    """저장하다 난 예외를 응답으로 바꾼다 — 계약 위반 409, 그 밖 500(다른 AS 주소와 같은 매핑)."""
    resp, status = _as_error_response(db, exc)
    body = resp.get_json() or {}
    return fail(str(body.get("message") or "저장하지 못했습니다."), status)


def load_order(db: Any, order_id: int) -> tuple[Order | None, Any]:
    """(주문, None). 주문이 없거나 지워졌으면 (None, 404 응답)."""
    order, err = _load_active_order(db, order_id)
    if err:
        return None, fail("주문을 찾을 수 없습니다.", 404)
    return order, None
