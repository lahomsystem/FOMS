"""채널톡 명령과 작은 창이 부르는 주소."""

from __future__ import annotations

import logging
from typing import Any

from flask import Response, current_app, jsonify, request

from foms.areas.channel_inbound.service.function_keys import (
    configured_channel_id,
    function_enabled,
    verify_function_signature,
)
from foms.areas.channel_inbound.service.quick_actions import process_foms_command
from foms.core.clock import now_kst
from foms.core.db import get_db
from foms.services.cs_agent import wam_functions

logger = logging.getLogger("foms.api.channel.channel_functions")
_SIGNATURE_HEADER = "x-signature"
_GET_FUNCTIONS = "extension.core.function.getFunctions"
_OFFICIAL_METHOD = "PUT"

#: 무엇이 틀렸는지 알려 주지 않는 오류 글. 까닭이 달라도 답은 똑같다.
_GENERIC_ERROR = "요청을 처리할 수 없습니다."

#: 받아 주는 명령과 그 명령이 받는 값. 여기 없는 명령에는 오류로만 답한다.
REGISTERED_FUNCTION_METHODS: dict[str, dict[str, str]] = {
    "foms": {"text": "str"},
}


def _function_list() -> dict[str, Any]:
    """채널톡이 물어보는 명령 목록: ``/foms`` 명령과 AI 초안 작은 창이 쓰는 것."""
    functions = [{"name": "foms", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}},
                 *wam_functions.FUNCTION_SCHEMAS]
    return {"result": {"functions": functions, "success": True, "errorMessage": ""}}


def _generic_error_result() -> dict[str, Any]:
    return {"error": {"message": _GENERIC_ERROR}}


def handle_function() -> tuple[Response, int]:
    """채널톡이 보낸 것인지 차례로 확인하고 명령에 답한다. 주문은 읽기만 하고 고치지 않는다.

    채널톡은 등록한 주소 뒤에 ``/v1`` 을 붙여 부르기도 해서 두 주소가 모두 여기로 온다.
    확인을 마친 뒤에는 되든 안 되든 200 으로 답하고, 안 된 것은 본문의 ``error`` 로 알린다.
    """
    if not function_enabled():
        return jsonify({"error": "not_found"}), 404
    if request.method != _OFFICIAL_METHOD:
        return jsonify({"error": "method_not_allowed"}), 405
    if not verify_function_signature(request.get_data(), request.headers.get(_SIGNATURE_HEADER, "")):
        return jsonify({"error": "unauthorized"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "invalid_json"}), 400

    context = payload.get("context") or {}
    channel = context.get("channel") or {}
    if str(channel.get("id") or "") != configured_channel_id():
        return jsonify({"error": "unauthorized"}), 401

    # 누가 불렀는지는 서명된 자리에 적힌 매니저만 믿는다. 명령에 딸려 온 값에서 짐작하지 않는다
    caller = context.get("caller") or {}
    manager_id = caller.get("id") if caller.get("type") == "manager" else None
    return _answer(payload, manager_id), 200


def _answer(payload: dict[str, Any], manager_id: str | None) -> Response:
    """확인을 마친 명령을 알맞은 곳에 넘기고 그 답을 돌려준다."""
    method = payload.get("method")
    if method == _GET_FUNCTIONS:
        return jsonify(_function_list())
    if method in wam_functions.METHODS:
        return _answer_draft_window(method, payload.get("params"), manager_id)
    if method not in REGISTERED_FUNCTION_METHODS:
        return jsonify(_generic_error_result())

    params = payload.get("params") if isinstance(payload.get("params"), dict) else {}
    try:
        result = process_foms_command(params.get("text", ""), manager_id)
    except Exception:  # noqa: BLE001 — 오류 내용이 채널톡에 보이지 않게 여기서 막고 기록만 남긴다
        logger.exception("[ChannelFunction] provider call failed")
        result = _generic_error_result()
    return jsonify(result)


def _answer_draft_window(method: str, params: Any, manager_id: str | None) -> Response:
    """AI 초안 작은 창이 부른 것을 AI 초안 쪽에 넘긴다."""
    try:
        return jsonify(wam_functions.handle(method, params, manager_id, session=get_db(),
                                            secret_key=current_app.secret_key, now=now_kst()))
    except Exception:  # noqa: BLE001 — 오류 내용이 채널톡에 보이지 않게 여기서 막고 기록만 남긴다
        logger.exception("[ChannelFunction] cs draft function failed")
        return jsonify(_generic_error_result())
