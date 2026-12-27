"""연결 상태와 보낸 기록을 보는 주소."""

import logging

from flask import g, jsonify, request

from foms.areas.channel_push.queries.delivery import get_delivery_metrics, get_queue_backlog
from foms.areas.channel_push.service.readiness import _evaluate_channel_readiness
from foms.core.auth import login_required, role_required
from foms.core.db import get_db

logger = logging.getLogger("foms.api.channel.channel_integration")


def _viewer_is_ops_admin() -> bool:
    """현재 요청 사용자가 ops detail 열람 권한(ADMIN/MANAGER)인지 판정한다.

    ``g.current_user`` 는 ``app.before_request(_set_current_user)`` 가 모든 요청에
    대해 설정한다(무인증이면 ``None``). 따라서 ``login_required`` 데코레이터 없이도
    공개 라우트 안에서 인증/권한을 분기할 수 있다.

    Returns:
        bool: ADMIN 또는 MANAGER 세션이면 True, 그 외(무인증 포함) False.
    """
    user = getattr(g, 'current_user', None)
    return bool(user and getattr(user, 'role', None) in ('ADMIN', 'MANAGER'))


def _apply_no_store(resp, *, private: bool):
    """민감 detail 응답에 캐시 재사용 차단 헤더를 적용한다. (OPS-ROUTE-01)

    logout→Back 또는 공유 프록시가 이전 body(운영 metric)를 한 byte 도 재사용하지
    못하도록 ``no-store`` 와 함께 ETag/Last-Modified 검증자를 제거한다. 응답 본문이
    세션 인증 여부에 따라 달라지므로 ``Vary: Cookie`` 로 캐시 분리를 강제한다.

    Args:
        resp: Flask 응답 객체.
        private: True 면 ``private, no-store``(ADMIN detail), False 면 ``no-store``
            (무인증 공개 최소 응답).

    Returns:
        헤더가 적용된 동일 응답 객체.
    """
    resp.headers['Cache-Control'] = 'private, no-store' if private else 'no-store'
    resp.headers['Pragma'] = 'no-cache'
    resp.headers['Vary'] = 'Cookie'
    resp.headers.pop('ETag', None)
    resp.headers.pop('Last-Modified', None)
    return resp


def api_channel_health():
    """채널톡 연동 헬스체크. 무인증=coarse readiness 만, ADMIN/MANAGER 세션=운영 detail.

    OPS-ROUTE-01 / P0-18: 무인증 공개 응답에는 secret 존재 여부·worker/queue/delivery
    metric·raw exception/traceback 을 노출하지 않고 coarse ``readiness`` 만 반환한다.
    환경변수 존재·metric·flag_violations·error 를 포함한 운영 detail 은 ADMIN/MANAGER
    세션 뒤에서만 제공하며 ``private, no-store`` 로 캐시 재사용을 차단한다.

    machine detail(no-public-domain Railway ops service + random ≥32-byte bearer,
    ``Vary: Authorization``)의 프로덕션 배선은 배포 단계 산출물이다(모듈 상단 노트).

    Returns:
        (JSON, status): 무인증 → ``{"readiness": ...}``(no-store), ADMIN/MANAGER →
        전체 운영 detail(private, no-store). status 는 ready·degraded=200, fail=503.
    """
    payload, status = _evaluate_channel_readiness()
    if _viewer_is_ops_admin():
        return _apply_no_store(jsonify(payload), private=True), status
    return _apply_no_store(jsonify({'readiness': payload['readiness']}), private=False), status


@login_required
@role_required(['ADMIN', 'MANAGER'])
def api_channel_admin_delivery_status():
    """
    운영 조회용 Admin API (최근 실패 내역, backlog 확인)
    """
    db = get_db()
    
    try:
        from models import ChannelDeliveryLog
        limit = request.args.get('limit', 50, type=int)
        
        logs = db.query(ChannelDeliveryLog)\
            .order_by(ChannelDeliveryLog.id.desc())\
            .limit(limit)\
            .all()
            
        result = []
        for log in logs:
            result.append({
                'id': log.id,
                'event_key': log.event_key,
                'source_type': log.source_type,
                'source_id': log.source_id,
                'status': log.status,
                'retry_count': log.retry_count,
                'last_error': log.last_error,
                'created_at': log.created_at.isoformat() if log.created_at else None,
            })
            
        return jsonify({
            'success': True,
            'metrics': get_delivery_metrics(db),
            'backlog_count': get_queue_backlog(db),
            'recent_logs': result
        })
    except Exception as e:
        logger.error("[ChannelAdmin] delivery_status 오류: %s", str(e), exc_info=True)
        return jsonify({'success': False, 'message': str(e)}), 500
