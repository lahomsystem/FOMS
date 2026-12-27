"""제작 단계 주소가 함께 쓰는 답."""

from __future__ import annotations

import logging
from typing import Any

from flask import Response, jsonify

from foms.areas.production_base.service.part_mark_gates import GateRefusal
from foms.core.order_doc import RevisionError

logger = logging.getLogger(__name__)

Answer = tuple[Response, int]


def ok(data: dict[str, Any]) -> Response:
    """성공 답."""
    return jsonify({"success": True, "data": data})


def refused(status: int, message: str) -> Answer:
    """요청을 받지 않은 답. ``message`` 는 화면에 그대로 보인다."""
    return jsonify({"success": False, "error": message}), status


def order_not_found() -> Answer:
    """주문이 없거나 지워졌을 때의 답."""
    return refused(404, "주문을 찾을 수 없어요.")


def refused_with_message(status: int, message: str) -> Answer:
    """요청을 받지 않은 답. 글을 ``message`` 에서 읽는 화면에 쓴다."""
    return jsonify({"success": False, "message": message}), status


def refused_with_code(status: int, code: str, message: str) -> Answer:
    """요청을 받지 않은 답. 화면은 ``data.code`` 로 까닭을 가리고 ``message`` 를 그대로 보인다."""
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def write_failed(exc: Exception) -> Answer:
    """저장하다 막히거나 오류가 났을 때의 답. 되돌리기(rollback)는 부른 쪽이 먼저 한다."""
    if isinstance(exc, RevisionError):
        return jsonify({"success": False, "error": str(exc), "code": exc.error_code}), exc.status_code
    if isinstance(exc, GateRefusal):
        return jsonify(exc.gate.body()), exc.gate.status
    logger.warning("제작 단계를 저장하다 오류가 났다", exc_info=exc)
    return refused(500, str(exc))
