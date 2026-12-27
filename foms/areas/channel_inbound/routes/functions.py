"""채널톡 명령과 작은 창이 부르는 주소."""

from __future__ import annotations

import logging

from flask import current_app, jsonify, request

from foms.areas.channel_inbound.service.function_keys import (
    _configured_channel_id,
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

#: 존재 여부·PII 를 노출하지 않는 단일 generic 오류 문구(모든 provider-level 실패 공통).
_GENERIC_ERROR = "요청을 처리할 수 없습니다."

#: 실제 등록된 Function method → 정확한 param 스키마(accept-all/wildcard 금지, stale 금지).
#: provider fixture 와 method schema manifest 는 이 정본을 반영해야 하며, 미등록 method 는
#: deny 와 구분 불가한 generic 오류로 답한다(존재 여부 미노출).
REGISTERED_FUNCTION_METHODS: dict[str, dict[str, str]] = {
    "foms": {"text": "str"},
}


def _function_list() -> dict:
    """함수 목록 답(공식 꼴 ``{result: {functions, success, errorMessage}}``) — ``/foms`` 명령 + AI 초안 작은 창 함수."""
    functions = [{"name": "foms", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}},
                 *wam_functions.FUNCTION_SCHEMAS]
    return {"result": {"functions": functions, "success": True, "errorMessage": ""}}


def _generic_error_result() -> dict:
    """존재 여부·PII 를 노출하지 않는 generic provider 오류 봉투(``{error}``)."""
    return {"error": {"message": _GENERIC_ERROR}}


def handle_function():
    """ChannelTalk Function 요청을 검증하고 read-only provider 로 위임한다.

    보안 게이트 순서: (1) disable gate → 404(provider 미호출), (2) method gate → 405,
    (3) 서명 검증 → 401, (4) JSON 파싱 → 400, (5) signed context channel exact → 401,
    (6) caller exact 추출. 성공/거부/오류 모두 HTTP 200 provider 봉투(``{result|error}``)로
    답하며 Order 를 변경하지 않는다(read-only, PII/mutation 0).

    채널톡은 등록한 주소 뒤에 ``/v1`` 을 붙여 부른다(공식 SDK 약속) — 두 주소를 같은 처리로 받는다. 함수 목록 물음
    (``extension.core.function.getFunctions``)에 답하고, AI 초안 작은 창 함수(``cs.draft.*`` — 설계서 17.2.2)는
    :mod:`foms.services.cs_agent.wam_functions` 로 넘긴다.
    """
    # provider(도메인 로직)는 quick_actions 정본에서만 온다.

    if not function_enabled():
        return jsonify({"error": "not_found"}), 404
    if request.method != _OFFICIAL_METHOD:
        return jsonify({"error": "method_not_allowed"}), 405

    raw_body = request.get_data()
    if not verify_function_signature(raw_body, request.headers.get(_SIGNATURE_HEADER, "")):
        return jsonify({"error": "unauthorized"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "invalid_json"}), 400

    context = payload.get("context") or {}
    channel = context.get("channel") or {}
    if str(channel.get("id") or "") != _configured_channel_id():
        return jsonify({"error": "unauthorized"}), 401

    # caller exact: 서명된 context 의 manager caller 만 인증 주체로 채택한다.
    # params/미서명 필드에서 caller 를 추정하지 않는다(권한 상승 차단).
    caller = context.get("caller") or {}
    manager_id = caller.get("id") if caller.get("type") == "manager" else None

    method = payload.get("method")
    if method == _GET_FUNCTIONS:
        return jsonify(_function_list()), 200
    if method in wam_functions.METHODS:
        try:
            return jsonify(wam_functions.handle(method, payload.get("params"), manager_id, session=get_db(),
                                                secret_key=current_app.secret_key, now=now_kst())), 200
        except Exception:  # trust-boundary sanitizer — 원문 예외를 채널톡에 싣지 않는다
            logger.exception("[ChannelFunction] cs draft function failed")
            return jsonify(_generic_error_result()), 200
    if method not in REGISTERED_FUNCTION_METHODS:
        return jsonify(_generic_error_result()), 200

    params = payload.get("params") if isinstance(payload.get("params"), dict) else {}
    try:
        result = process_foms_command(params.get("text", ""), manager_id)
    except Exception:  # trust-boundary sanitizer: raw exception/stack 를 provider 에 미노출
        logger.exception("[ChannelFunction] provider call failed")
        return jsonify(_generic_error_result()), 200
    return jsonify(result), 200
