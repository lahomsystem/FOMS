"""채널톡이 보낸 요청인지 서명과 시각으로 가린다."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import Response, jsonify, request

from foms.areas.channel_inbound.service.signing import verify_channel_signature, verify_channel_webhook_token
from foms.core.settings import env_text

logger = logging.getLogger("foms.services.channel_security")

#: 거절할 때 내보낼 답과 상태 번호.
Refusal = tuple[Response, int]

_DEFAULT_WINDOW_SECONDS = 300
#: 채널톡 시계가 우리보다 이만큼까지 앞서는 것은 봐준다(밀리초).
_CLOCK_AHEAD_MS = 60000


def require_channel_signature(view: Callable[..., Any]) -> Callable[..., Any]:
    """채널톡이 보낸 것이 아니거나 너무 오래된 요청은 ``view`` 를 부르지 않고 거절한다.

    받기를 꺼 두었으면(``CHANNEL_INBOUND_ENABLED=false``) 서명도 보지 않고 없는 주소처럼 404 로 답한다.
    """

    @wraps(view)
    def checked(*args: Any, **kwargs: Any) -> Any:
        if env_text("CHANNEL_INBOUND_ENABLED").lower() == "false":
            return jsonify({"error": "not_found"}), 404
        return _refuse_sender() or _refuse_time() or view(*args, **kwargs)

    return checked


def _refuse_sender() -> Refusal | None:
    """서명이나 토큰이 맞으면 None, 틀리거나 없으면 거절할 답."""
    signature = request.headers.get("x-signature", "")
    query_token = request.args.get("token", "")
    if signature:
        if verify_channel_signature(request.get_data(), signature):
            return None
        logger.warning("[ChannelSecurity] Invalid x-signature")
        return _unauthorized("Invalid signature")
    if query_token:
        # 채널톡의 '채널 설정 > 웹훅'은 서명 없이 주소 끝에 ?token= 만 붙여 보낸다
        if verify_channel_webhook_token(query_token):
            return None
        logger.warning("[ChannelSecurity] Invalid webhook token")
        return _unauthorized("Invalid token")
    logger.warning("[ChannelSecurity] Missing x-signature header")
    return _unauthorized("Missing x-signature")


def _unauthorized(message: str) -> Refusal:
    return jsonify({"error": "unauthorized", "message": message}), 401


def _refuse_time() -> Refusal | None:
    """글이 쓰인 시각이 받아 줄 시간 안이면 None. 시각이 적혀 있지 않은 글도 받는다."""
    payload = request.get_json(silent=True) or {}
    written_ms = payload.get("entity", {}).get("createdAt")
    if not written_ms or not isinstance(written_ms, (int, float)):
        return None
    late_ms = time.time() * 1000 - written_ms
    if -_CLOCK_AHEAD_MS <= late_ms <= _window_ms():
        return None
    logger.warning("[ChannelSecurity] Stale payload or Replay attack detected. Diff: %.1f ms", late_ms)
    return jsonify({"error": "forbidden", "message": "Payload timestamp out of valid window"}), 403


def _window_ms() -> int:
    """쓰인 지 얼마까지 된 글을 받을지(밀리초)."""
    seconds = int(env_text("CHANNEL_REPLAY_WINDOW_SECONDS", str(_DEFAULT_WINDOW_SECONDS)))
    return (seconds if seconds > 0 else _DEFAULT_WINDOW_SECONDS) * 1000
