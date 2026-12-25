"""바꾼 까닭을 고르고 적고 세는 주소."""

from flask import jsonify, request, session

from foms.areas.order_changes.service.reasons import (
    REASON_CODES,
    REASON_OTHER,
    ReasonAttachError,
    attach_reason,
    reason_label,
    reason_stats,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.error_logging import log_handled_exception
from foms.services.orders.audit_order_context import order_audit_context
from foms.web.auth import role_required
from foms.web.auth.routes import log_access
from models import Order, User


@login_required
@role_required(['ADMIN'])
def api_change_reason_stats():
    """최근 N일 사유 분포와 미입력(우회) 건수를 돌려준다 (ORDER-REASON-00).

    목록형 사유를 택한 이유가 "입력 오류 정정이 이번 달 몇 건"을 묻기 위해서였다. 함께
    돌려주는 ``skipped`` 는 **물었는데 안 붙은 저장** 수다 — 규칙이 과하거나 화면이 불편하면
    이 값이 먼저 커진다.

    :return: ``{'success': True, 'data': {...}}`` (:func:`~foms.services.orders.change_reason.reason_stats`).
    """
    try:
        days = max(1, min(request.args.get('days', 30, type=int) or 30, 365))
        return jsonify({'success': True, 'data': reason_stats(get_db(), days=days)})
    except Exception as e:
        log_handled_exception()
        return jsonify({'success': False, 'error': str(e)}), 500


@login_required
def api_change_reason_codes():
    """사유 목록을 화면에 내려준다 (ORDER-REASON-00).

    목록을 JS 에 복사해 두면 서버·클라 2벌이 되고, 코드가 하나 늘 때 화면만 옛 목록을 보인다.
    화면은 처음 사유를 물을 때 한 번만 부른다(정적 상수라 캐시해도 된다).

    :return: ``{'success': True, 'data': {'codes': [{'code','label','note_required'}]}}``.
    """
    return jsonify({'success': True, 'data': {'codes': [
        {'code': code, 'label': reason_label(code), 'note_required': code == REASON_OTHER}
        for code in REASON_CODES
    ]}})


@login_required
def api_set_order_change_reason(order_id: int):
    """저장 1회(change set)에 **변경 사유**를 붙인다 (ORDER-REASON-00).

    저장 자체는 이미 성공했다 — 사유는 저장을 막지 않는다(막으면 사유 때문에 주문 저장이
    실패한다). 화면은 저장 응답의 ``change_reason_required``·``change_set`` 을 보고 이
    엔드포인트를 부른다(PC=모달, 인라인=배너).

    거절 규칙과 근거는 :func:`~foms.services.orders.change_reason.attach_reason` 에 있다
    (남의 주문·기간 만료·타인 저장·중복 첨부).

    :param order_id: 대상 주문 id.
    :return: ``{'success': True, 'data': {'reason': {...}}}``.
    """
    try:
        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'error': '주문을 찾을 수 없습니다.'}), 404

        user = db.query(User).filter(User.id == session.get('user_id')).first()
        if not user:
            return jsonify({'success': False, 'error': '사용자를 찾을 수 없습니다.'}), 401

        payload = request.get_json(silent=True) or {}
        try:
            reason = attach_reason(
                db,
                order_id=order_id,
                change_set_id=str(payload.get('change_set') or ''),
                code=payload.get('code'),
                note=payload.get('note'),
                actor_user_id=user.id,
                is_admin=(user.role == 'ADMIN'),
            )
        except ValueError as invalid:
            return jsonify({'success': False, 'error': str(invalid)}), 400
        except ReasonAttachError as refused:
            return jsonify({'success': False, 'error': str(refused)}), refused.status

        log_access(
            describe_order_action(
                order_id=order_id,
                action='ORDER_CHANGE_REASON_SET',
                note=reason_label(reason.reason_code),
                **order_audit_context(order),
            ),
            user.id,
            auto_commit=False,
            action='ORDER_CHANGE_REASON_SET', target_type='order', target_id=int(order_id),
            detail={
                'change_set': reason.change_set_id,
                'reason_code': reason.reason_code,
                # 메모는 사람이 쓴 짧은 문장이라 그대로 싣는다(컬럼 상한 200자).
                'reason_note': reason.reason_note,
            },
        )
        db.commit()

        return jsonify({'success': True, 'data': {'reason': {
            'code': reason.reason_code,
            'label': reason_label(reason.reason_code),
            'note': reason.reason_note,
        }}})
    except Exception as e:
        log_handled_exception()
        return jsonify({'success': False, 'error': str(e)}), 500
