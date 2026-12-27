"""견적 그림을 방으로 보내는 주소."""

import logging
import traceback

from flask import g, jsonify, request

from foms.areas.channel_push.service.quote_image import push_quote_image
from foms.core.auth import login_required, role_required
from foms.core.db import get_db

logger = logging.getLogger("foms.api.channel.channel_integration")


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_channel_push_estimate():
    """
    견적 그림을 견적서 방으로 보낸다.

    견적서에는 화면에서만 고친 줄과 칸 너비가 들어 있어 서버가 똑같이 그릴 수 없다. 그래서 화면이 찍은
    PNG 를 받아 보관함에 넣고, 그 주소를 채널톡에 넘긴다.

    Request (multipart/form-data):
        order_id (int): 주문 번호
        image (file): 견적서 PNG
        change_note (str): 다시 보낼 때 무엇이 바뀌었는지 적은 글(1~500자). 처음 보낼 때는 쓰지 않는다.

    Returns:
        200 보냄 / 400 값이 잘못됨 / 404 주문이 없음 / 409 같은 것을 보내는 중 / 410 닫은 방 /
        502 보관함이나 채널톡이 실패함 / 503 채널톡 설정이 없음 / 500 그 밖의 오류.
    """
    db = get_db()
    try:
        order_id = request.form.get('order_id')
        change_note = (request.form.get('change_note') or '').strip()
        image = request.files.get('image')
        body, status = push_quote_image(db, order_id, change_note, image, getattr(g, "current_user", None))
        return jsonify(body), status

    except RuntimeError as e:
        err_msg = str(e)
        logger.error("[채널톡 견적서푸쉬] RuntimeError: %s", err_msg)
        return jsonify({'success': False, 'message': f'채널톡 API 오류: {err_msg}', 'error': err_msg}), 502

    except Exception as e:  # noqa: BLE001 — 무엇이 고장 나도 화면이 까닭을 보여 줄 수 있게 답한다
        err_msg = str(e)
        logger.error("[채널톡 견적서푸쉬] 예외: %s\n%s", err_msg, traceback.format_exc())
        return jsonify({'success': False, 'message': f'서버 오류: {err_msg}', 'error': err_msg}), 500
