"""채널톡이 새 글을 알려 오는 주소."""

from flask import jsonify, request

from foms.areas.channel_inbound.routes.signature import require_channel_signature
from foms.areas.channel_inbound.service.accept import accept_webhook
from foms.areas.channel_inbound.service.receive import receive_webhook


@require_channel_signature
def handle_webhook():
    """CT-E: token 검증 뒤 acceptance transaction 으로 수용(2xx 는 receipt/job 커밋 뒤에만).

    ``receive_webhook`` (canonical inbound 파이프라인)을 acceptance 후 best-effort
    downstream dispatch 로 넘긴다 — durable job row 는 이미 커밋됐으므로 dispatch 실패가
    2xx 를 취소하지 않는다(부분 수용 0).
    """

    raw_body = request.get_data()
    payload = request.get_json(silent=True)
    status_code, response_data = accept_webhook(payload, raw_body, dispatch=receive_webhook)
    return jsonify(response_data), status_code
