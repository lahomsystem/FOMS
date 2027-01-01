"""단계를 건너뛰어 바꾸는 주소(한 건 · 여러 건)."""

from __future__ import annotations

from typing import Any

from flask import current_app, jsonify, request, session

from foms.areas.order_stage.service.override import NOT_CHANGED, Reply, bulk_stage_override_response, stage_override_response
from foms.core.auth import login_required
from foms.core.db import get_db


def _read_payload() -> Any:
    """요청 본문. JSON 이 아니면 None."""
    return request.get_json(silent=True)


def _respond(reply: Reply) -> Any:
    """서비스의 답을 응답으로 바꾼다."""
    body, *status_and_headers = reply
    return (jsonify(body), *status_and_headers)


@login_required
def api_bulk_stage_override():
    """고른 주문 여러 건의 단계를 되돌리거나 건너뛴다. 사유와 confirm 이 있어야 하고 관리자 · 매니저만 된다."""
    return _respond(
        bulk_stage_override_response(get_db(), user_id=session.get("user_id"), read_payload=_read_payload)
    )


@login_required
def api_order_stage_override(order_id: int):
    """주문 한 건의 단계를 되돌리거나 건너뛴다. 사유와 confirm 이 있어야 하고 관리자 · 매니저만 된다."""
    db = get_db()
    try:
        return _respond(stage_override_response(
            db, order_id, user_id=session.get("user_id"), read_payload=_read_payload,
            if_match=request.headers.get("If-Match"),
        ))
    except Exception as exc:  # noqa: BLE001 — 무엇이 나든 되감고 기록한 뒤 500 으로 답한다
        db.rollback()
        current_app.logger.error("stage_override 실패: %s", exc, exc_info=True)
        return jsonify({"success": False, "error": NOT_CHANGED}), 500
