"""직원이 누르는 보내기 주소."""

from flask import g, jsonify, request

from foms.areas.channel_push.service.manual_push import run_manual_push
from foms.core.auth import login_required, role_required
from foms.core.db import get_db


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_channel_push_manual():
    """
    ERP Beta 수동 채널톡 푸쉬.

    push_kind에 따라 변환 텍스트 + 해당 분류 첨부파일만 채널톡 그룹으로 전송합니다.
        - measurement(영발 PUSH): 실측 첨부 → 영발 그룹(CHANNEL_GROUP_MEASUREMENT)
        - measure_room(실측 PUSH): 실측 첨부 → 실측 그룹(CHANNEL_GROUP_MEASURE_ROOM)
        - drawing(발주 PUSH): 도면 첨부 → 도면 그룹(229625)
        - as(AS PUSH): AS 첨부 → AS 그룹(230351)
        - drawing_room(도면방 PUSH): 현재 전달본 도면 → 도면방 그룹(CHANNEL_GROUP_DRAWING_ROOM),
          본문·첨부 모두 서버 조립

    Request JSON:
        order_id (int): 주문 ID
        text (str): 전송할 텍스트 (변환된 내용)
        push_kind (str): 'measurement'(기본) / 'measure_room' / 'drawing' / 'as' /
            'drawing_room'
        change_note (str, optional): 재전송 시 변경 내용 (1~500자, 필수)

    Returns:
        {success: bool, files_count: int, error: str}
    """
    payload = request.get_json(silent=True) or {}
    body, status = run_manual_push(get_db(), payload, getattr(g, "current_user", None))
    return jsonify(body), status
