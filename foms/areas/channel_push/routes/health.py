"""연결 상태와 보낸 기록을 보는 주소."""

import logging

from flask import g, jsonify, request

from foms.areas.channel_push.queries.delivery import get_delivery_metrics, get_queue_backlog, recent_delivery_logs
from foms.areas.channel_push.service.readiness import _evaluate_channel_readiness
from foms.core.auth import login_required, role_required
from foms.core.db import get_db

logger = logging.getLogger("foms.api.channel.channel_integration")


def _viewer_is_ops_admin() -> bool:
    """자세한 상태를 볼 수 있는 사람(ADMIN · MANAGER)인지 본다.

    로그인하지 않아도 부를 수 있는 주소라 ``login_required`` 를 달지 않고 여기서 가른다.
    ``g.current_user`` 는 요청마다 채워지고, 로그인하지 않았으면 ``None`` 이다.
    """
    user = getattr(g, 'current_user', None)
    return bool(user and getattr(user, 'role', None) in ('ADMIN', 'MANAGER'))


def _apply_no_store(resp, *, private: bool):
    """브라우저나 중간 서버가 이 답을 담아 두지 못하게 한다.

    로그아웃한 뒤 뒤로 가기를 눌러도 앞사람이 보던 상태가 나오면 안 된다. 로그인했는지에 따라
    답이 달라서 ``Vary: Cookie`` 도 붙인다.

    Args:
        resp: Flask 응답.
        private: 자세한 상태가 든 답이면 True.

    Returns:
        받은 응답에 머리글을 붙인 것.
    """
    resp.headers['Cache-Control'] = 'private, no-store' if private else 'no-store'
    resp.headers['Pragma'] = 'no-cache'
    resp.headers['Vary'] = 'Cookie'
    resp.headers.pop('ETag', None)
    resp.headers.pop('Last-Modified', None)
    return resp


def api_channel_health():
    """채널톡 연결 상태를 준다.

    로그인하지 않은 사람에게는 준비됐는지(``readiness``)만 준다. 어떤 열쇠가 있는지, 워커와 밀린 일이
    얼마나 되는지, 무슨 오류가 났는지는 ADMIN 과 MANAGER 만 본다.

    Returns:
        ``ready`` · ``degraded`` 는 200, ``fail`` 은 503.
    """
    payload, status = _evaluate_channel_readiness()
    if _viewer_is_ops_admin():
        return _apply_no_store(jsonify(payload), private=True), status
    return _apply_no_store(jsonify({'readiness': payload['readiness']}), private=False), status


@login_required
@role_required(['ADMIN', 'MANAGER'])
def api_channel_admin_delivery_status():
    """방으로 보낸 기록과 밀린 일의 수를 관리자에게 보여 준다. ``limit`` 을 적지 않으면 새것부터 50개다."""
    db = get_db()
    try:
        limit = request.args.get('limit', 50, type=int)
        result = [{
            'id': log.id,
            'event_key': log.event_key,
            'source_type': log.source_type,
            'source_id': log.source_id,
            'status': log.status,
            'retry_count': log.retry_count,
            'last_error': log.last_error,
            'created_at': log.created_at.isoformat() if log.created_at else None,
        } for log in recent_delivery_logs(db, limit)]
        return jsonify({
            'success': True,
            'metrics': get_delivery_metrics(db),
            'backlog_count': get_queue_backlog(db),
            'recent_logs': result
        })
    except Exception as e:  # noqa: BLE001 — 무엇이 고장 나도 기록하고 정한 글로 답한다
        logger.error("[ChannelAdmin] delivery_status 오류: %s", str(e), exc_info=True)
        return jsonify({'success': False, 'message': '채널톡 발송 현황을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
