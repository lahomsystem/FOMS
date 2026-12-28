"""채널톡이 새 글을 알려 오는 주소."""

from __future__ import annotations

from flask import Response, jsonify, request

from foms.areas.channel_inbound.routes.signature import require_channel_signature
from foms.areas.channel_inbound.service.accept import accept_webhook
from foms.areas.channel_inbound.service.receive import receive_webhook


@require_channel_signature
def handle_webhook() -> tuple[Response, int]:
    """받았다고 적어 둔 뒤에 답한다. 그다음 일이 안 되어도 받은 것은 남아 있으니 성공으로 답한다."""
    raw_body = request.get_data()
    payload = request.get_json(silent=True)
    status_code, answer = accept_webhook(payload, raw_body, dispatch=receive_webhook)
    return jsonify(answer), status_code
