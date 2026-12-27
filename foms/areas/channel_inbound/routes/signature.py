"""채널톡이 보낸 요청인지 서명과 시각으로 가린다."""

from __future__ import annotations

import logging
import os
import time
from functools import wraps

from flask import jsonify, request

from foms.areas.channel_inbound.service.signing import verify_channel_signature, verify_channel_webhook_token

logger = logging.getLogger("foms.services.channel_security")


def require_channel_signature(f):
    """Reject ChannelTalk requests that fail signature or replay checks."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        # disabled → 404 provider-first: flag 가 명시적으로 false 면 서명 검증/provider 를
        # 호출하지 않고 blueprint 가 없는 것처럼 404 로 닫는다(존재 여부 미노출).
        if os.environ.get("CHANNEL_INBOUND_ENABLED", "true").strip().lower() == "false":
            return jsonify({"error": "not_found"}), 404

        signature = request.headers.get("x-signature", "")
        query_token = request.args.get("token", "")
        if signature:
            raw_body = request.get_data()
            if not verify_channel_signature(raw_body, signature):
                logger.warning("[ChannelSecurity] Invalid x-signature")
                return jsonify({"error": "unauthorized", "message": "Invalid signature"}), 401
        elif query_token:
            # 채널 설정 > 웹훅은 서명 헤더 없이 ``?token=<웹훅 토큰>`` 만 붙여 보낸다
            # (2026-10-20 스테이징 실측: ChannelBot 요청에 x-signature 없음).
            if not verify_channel_webhook_token(query_token):
                logger.warning("[ChannelSecurity] Invalid webhook token")
                return jsonify({"error": "unauthorized", "message": "Invalid token"}), 401
        else:
            logger.warning("[ChannelSecurity] Missing x-signature header")
            return jsonify({"error": "unauthorized", "message": "Missing x-signature"}), 401

        payload = request.get_json(silent=True) or {}
        created_at_ms = payload.get("entity", {}).get("createdAt")
        if created_at_ms and isinstance(created_at_ms, (int, float)):
            now_ms = time.time() * 1000
            diff_ms = now_ms - created_at_ms
            window_secs = int(os.environ.get("CHANNEL_REPLAY_WINDOW_SECONDS", 300))
            if window_secs <= 0:
                window_secs = 300
            window_ms = window_secs * 1000
            if diff_ms > window_ms or diff_ms < -60000:
                logger.warning(
                    "[ChannelSecurity] Stale payload or Replay attack detected. Diff: %.1f ms",
                    diff_ms,
                )
                return (
                    jsonify(
                        {
                            "error": "forbidden",
                            "message": "Payload timestamp out of valid window",
                        }
                    ),
                    403,
                )

        return f(*args, **kwargs)

    return decorated_function
