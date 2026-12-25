"""도면 담당 지정과 수령 확인의 주소."""

import copy
import logging

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.exceptions import HTTPException

from foms.areas.drawing_handoff.queries.draftsman import _audit_draftsman_assign
from foms.areas.drawing_handoff.service.assignee_write import apply_drawing_assignees
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_ORDERS,
    invalidate_dashboard_families,
)
from foms.services.erp_display import _ensure_dict
from foms.services.erp_policy import can_modify_domain
from foms.services.error_logging import log_handled_exception
from models import Order, OrderEvent, User

logger = logging.getLogger(__name__)


@login_required
def api_orders_batch_assign_draftsman():
    """여러 주문에 도면 담당자 일괄 지정"""
    db = None
    try:
        data = request.get_json() or {}
        order_ids = data.get('order_ids', [])
        user_ids = data.get('user_ids', [])

        if not order_ids:
            return jsonify({'success': False, 'message': '주문을 선택해주세요.'}), 400
        if not user_ids:
            return jsonify({'success': False, 'message': '담당자를 선택해주세요.'}), 400

        db = get_db()

        user_id = session.get('user_id')
        current_user = get_user_by_id(user_id)
        if not current_user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        team_code = (current_user.team or '').strip()
        if current_user.role != 'ADMIN' and team_code != 'DRAWING':
            return jsonify({'success': False, 'message': '도면 담당자 지정 권한이 없습니다. (관리자/도면팀만 가능)'}), 403

        assigned_users = db.query(User).filter(User.id.in_(user_ids), User.is_active == True).all()  # perf-ok: request-scoped id.in_ batch
        non_drawing = [u for u in assigned_users if (u.team or '').strip() != 'DRAWING']
        if non_drawing:
            names = ', '.join([u.name for u in non_drawing])
            return jsonify({
                'success': False,
                'message': f'도면 담당자는 도면팀 소속만 지정할 수 있습니다. (도면팀이 아닌 사용자: {names})'
            }), 400
        if len(assigned_users) != len(user_ids):
            return jsonify({'success': False, 'message': '일부 사용자를 찾을 수 없거나 비활성 계정입니다.'}), 400

        assignee_names = ", ".join([u.name for u in assigned_users])

        orders = db.query(Order).filter(Order.id.in_(order_ids)).all()  # perf-ok: request-scoped id.in_ batch
        if len(orders) != len(order_ids):
            return jsonify({'success': False, 'message': '일부 주문을 찾을 수 없습니다.'}), 400

        success_count = 0
        failed_orders = []

        for order in orders:
            try:
                s_data: dict = _ensure_dict(order.structured_data)

                apply_drawing_assignees(
                    s_data, assigned_users, user_ids=user_ids,
                    actor_name=current_user.name if current_user else 'Unknown',
                    note=f'도면 담당자 일괄 지정: {assignee_names}',
                )

                order.structured_data = copy.deepcopy(s_data)
                flag_modified(order, "structured_data")

                event_payload = {
                    'domain': 'DRAWING_DOMAIN',
                    'action': 'DRAWING_ASSIGNEE_SET',
                    'target': 'assignments.drawing_assignee_user_ids',
                    'after': assignee_names,
                    'after_ids': user_ids,
                    'assignee_names': [u.name for u in assigned_users],
                    'assignee_user_ids': user_ids,
                    'change_method': 'BATCH_API',
                    'source_screen': 'drawing_workbench_dashboard',
                    'reason': '도면 담당자 일괄 지정',
                }
                drawing_event = OrderEvent(
                    order_id=order.id,
                    event_type='DRAWING_ASSIGNEE_SET',
                    payload=event_payload,
                    created_by_user_id=user_id
                )
                db.add(drawing_event)
                _audit_draftsman_assign(order, user_ids, user_id, bulk=True)
                success_count += 1

            except Exception as e:  # noqa: BLE001 — 한 건이 막혀도 나머지는 이어 간다
                logger.warning('도면 담당 일괄 지정에서 한 건이 막힘', exc_info=True)
                failed_orders.append(f"#{order.id}: {str(e)}")
                continue

        db.commit()
        # 도메인-스코프: 도면 담당자 일괄 지정은 workflow.stage 무변경(assignments만)
        # → 도면 대시보드/워크벤치와 주문 목록만 무효화.
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)

        message = f'{success_count}건의 주문에 담당자가 지정되었습니다: {assignee_names}'
        if failed_orders:
            message += f' (실패: {len(failed_orders)}건)'

        return jsonify({
            'success': True,
            'message': message,
            'success_count': success_count,
            'failed_count': len(failed_orders),
            'failed_orders': failed_orders
        })

    except Exception as e:  # noqa: BLE001 — 무엇이 나도 되감고 500 으로 답한다
        if db:
            db.rollback()
        log_handled_exception()
        return jsonify({'success': False, 'message': str(e)}), 500


@login_required
def api_order_assign_draftsman(order_id):
    """도면 담당자 지정 — 요청 본문 · 세션 사용자를 읽어 본체 :func:`assign_draftsman_from_payload` 에 넘긴다(D206).

    본문 읽기는 떼어 내기 전 본체의 첫 줄(``try`` 안)이었다 — JSON 이 아닌 · 깨진 본문은 그때처럼 500 으로 바꾼다
    (``get_json`` 의 실패는 모두 ``HTTPException`` 이다).
    """
    try:
        data = request.get_json() or {}
    except HTTPException as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    return assign_draftsman_from_payload(order_id, data, session.get('user_id'))


def assign_draftsman_from_payload(order_id, data, user_id):
    """도면 담당자 지정 (다수 가능)

    지금 길(:func:`api_order_assign_draftsman`)과 승인 대기 실행기(``foms/api/erp_action_runners.py``)가 같은
    본체를 부른다. 떼어 낼 때 바꾼 것은 요청 본문과 세션 사용자 번호를
    인자로 받은 것뿐이다 — 판정 · 순서 · 글 · 로그 · 커밋 자리는 그대로다. 로그인(장식자)과 앞 문지기(주문 정책
    가드)는 부르는 쪽 몫이다.

    Args:
        order_id: 대상 주문 번호.
        data: 요청 본문 dict(``user_ids`` · ``emergency_override`` · ``override_reason``).
        user_id: 지정하는 사용자 번호(지금 길은 ``session['user_id']``).

    Returns:
        Flask 답(지금 길이 그대로 돌려준다).
    """
    try:
        user_ids = data.get('user_ids', [])
        emergency_override = data.get('emergency_override', False)
        override_reason = str(data.get('override_reason', '') or '').strip()

        if not user_ids:
            return jsonify({'success': False, 'message': '담당자를 선택해주세요.'}), 400

        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        current_user = get_user_by_id(user_id)
        if not current_user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        team_code = (current_user.team or '').strip()
        can_assign_drawing_assignee = (
            current_user.role == 'ADMIN'
            or team_code == 'DRAWING'
            or can_modify_domain(current_user, order, 'DRAWING_DOMAIN', emergency_override, override_reason)
        )
        if not can_assign_drawing_assignee:
            msg = '도면 담당자 지정 권한이 없습니다. (관리자/도면팀/지정 도면담당자만 가능)'
            if current_user.role == 'MANAGER':
                msg += ' (긴급 오버라이드가 필요합니다.)'
            return jsonify({'success': False, 'message': msg}), 403

        assigned_users = db.query(User).filter(User.id.in_(user_ids), User.is_active == True).all()  # perf-ok: request-scoped id.in_ batch
        non_drawing = [u for u in assigned_users if (u.team or '').strip() != 'DRAWING']
        if non_drawing:
            names = ', '.join([u.name for u in non_drawing])
            return jsonify({
                'success': False,
                'message': f'도면 담당자는 도면팀 소속만 지정할 수 있습니다. (도면팀이 아닌 사용자: {names})'
            }), 400
        if len(assigned_users) != len(user_ids):
            return jsonify({'success': False, 'message': '일부 사용자를 찾을 수 없거나 비활성 계정입니다.'}), 400


        s_data: dict = _ensure_dict(order.structured_data)
        before = apply_drawing_assignees(
            s_data, assigned_users, user_ids=user_ids,
            actor_name=current_user.name if current_user else 'Unknown',
            note=f"도면 담당자 지정: {', '.join([u.name for u in assigned_users])}",
        )
        old_names = before['old_names']
        old_ids = before['old_ids']
        names = before['names']

        order.structured_data = copy.deepcopy(s_data)
        flag_modified(order, "structured_data")

        event_payload = {
            'domain': 'DRAWING_DOMAIN',
            'action': 'DRAWING_ASSIGNEE_SET',
            'target': 'assignments.drawing_assignee_user_ids',
            'before': ', '.join(old_names) if old_names else 'None',
            'after': names,
            'before_ids': old_ids,
            'after_ids': user_ids,
            'assignee_names': [u.name for u in assigned_users],
            'assignee_user_ids': user_ids,
            'change_method': 'API',
            'source_screen': 'erp_drawing_dashboard',
            'reason': '도면 담당자 지정',
            'is_override': emergency_override,
            'override_reason': override_reason if emergency_override else None,
        }
        drawing_event = OrderEvent(
            order_id=order_id,
            event_type='DRAWING_ASSIGNEE_SET',
            payload=event_payload,
            created_by_user_id=user_id
        )
        db.add(drawing_event)
        _audit_draftsman_assign(order, user_ids, user_id)
        db.commit()
        # 도메인-스코프: 도면 담당자 단건 지정도 stage 무변경 → 도면·주문 목록만.
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)

        return jsonify({'success': True, 'message': f'도면 담당자가 지정되었습니다: {names}'})

    except Exception as e:  # noqa: BLE001 — 무엇이 나도 500 으로 답한다
        logger.warning('도면 담당 지정 실패', exc_info=True)
        return jsonify({'success': False, 'message': str(e)}), 500
