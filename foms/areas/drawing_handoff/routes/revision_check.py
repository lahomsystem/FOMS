"""도면 수정 요청의 주소."""

import copy

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.api.drawing.erp_orders_revision import logger
from foms.areas.drawing_base.service.order_change_alert import ack_drawing_order_change, order_change_ack_needed
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.services.erp_display import _ensure_dict
from foms.services.erp_policy import is_drawing_workbench_participant
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.revision import execute_single_order_write, lock_order_row
from foms.web.auth import get_user_by_id, log_access
from models import SecurityLog

DRAWING_REVISION_CHECK_POLICY_ID = 'DRAWING_REVISION_CHECK'
DRAWING_ORDER_CHANGE_ACK_POLICY_ID = 'DRAWING_ORDER_CHANGE_ACK'


@login_required
def api_order_request_revision_check(order_id):
    """도면 수정요청 반영 체크 토글 (요청사항 탭 체크리스트 저장)"""
    db = None
    try:
        data = request.get_json(silent=True) or {}
        request_at = str(data.get('request_at') or '').strip()
        by_user_id_raw = data.get('by_user_id')
        checked = bool(data.get('checked'))

        if not request_at:
            return jsonify({'success': False, 'message': '요청 식별값(request_at)이 필요합니다.'}), 400

        by_user_id = None
        try:
            if by_user_id_raw not in (None, ''):
                by_user_id = int(by_user_id_raw)
        except (TypeError, ValueError):
            by_user_id = None

        db = get_db()
        order = lock_order_row(db, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        s_data = copy.deepcopy(_ensure_dict(order.structured_data))
        current_user = get_user_by_id(session.get('user_id'))
        if not current_user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        if not is_drawing_workbench_participant(current_user, order):
            return jsonify({'success': False, 'message': '권한이 없습니다. (도면 담당자 또는 도면팀만 가능)'}), 403

        history = list(s_data.get('drawing_transfer_history', []) or [])
        if not history:
            return jsonify({'success': False, 'message': '도면 창구 이력이 없습니다.'}), 404

        matched_idx = -1
        for i in range(len(history) - 1, -1, -1):
            h = history[i]
            if not isinstance(h, dict):
                continue
            if (h.get('action') or '') != 'REQUEST_REVISION':
                continue
            at_val = str(h.get('at') or h.get('transferred_at') or '').strip()
            if at_val != request_at:
                continue
            if by_user_id is not None:
                try:
                    h_uid = int(h.get('by_user_id'))
                except (TypeError, ValueError):
                    h_uid = None
                if h_uid != by_user_id:
                    continue
            matched_idx = i
            break

        if matched_idx < 0:
            return jsonify({'success': False, 'message': '해당 수정 요청을 찾을 수 없습니다.'}), 404

        now_str = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')

        target = dict(history[matched_idx] or {})
        target['review_check'] = {
            'checked': checked,
            'checked_at': now_str if checked else None,
            'checked_by_user_id': session.get('user_id') if checked else None,
            'checked_by_name': (current_user.name if current_user else '') if checked else None,
        }
        history[matched_idx] = target
        s_data['drawing_transfer_history'] = history

        def _write_revision_check(locked):
            locked.structured_data = s_data
            flag_modified(locked, 'structured_data')

        execute_single_order_write(
            db, order_id=order_id, actor_user_id=current_user.id,
            policy_id=DRAWING_REVISION_CHECK_POLICY_ID, payload=data,
            write=_write_revision_check,
        )

        db.add(SecurityLog(
            user_id=session.get('user_id'),
            message=f"주문 #{order_id} 도면 수정요청 반영 체크 {'완료' if checked else '해제'}"
        ))
        db.commit()

        return jsonify({
            'success': True,
            'message': '요청 반영 체크가 저장되었습니다.' if checked else '요청 반영 체크가 해제되었습니다.'
        })
    except Exception as e:
        if db is not None:
            db.rollback()
        logger.exception("Request Revision Check Error: %s", e)
        return jsonify({'success': False, 'message': str(e)}), 500


@login_required
def api_ack_drawing_order_change(order_id):
    """도면 작업실 — ERP 주문 변경 배지/배너 확인(ack).

    도면 축(``drawing_transfer_history`` acked·pending 플래그) 쓰기라 다른 도면 라우트처럼
    첫 조회부터 행 잠금, 쓰기는 REV-00 엔진 콜백 안에서 한다(버전 +1). 바꿀 것이 없으면
    쓰지도 버전을 올리지도 않는다(리뷰 P3 — 예전엔 잠금 없이 읽고 통째로 되써 동시 수정요청을
    지웠고, 그 전에 연 폼이 409 를 받지 않았다).
    """

    db = get_db()
    try:
        order = lock_order_row(db, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not current_user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401
        if not is_drawing_workbench_participant(current_user, order) and current_user.role != 'ADMIN':
            return jsonify({'success': False, 'message': '도면 작업 참여자만 확인할 수 있습니다.'}), 403

        changed = False
        if order_change_ack_needed(order.structured_data):
            acked = {}

            def _write_ack(locked):
                acked['changed'] = ack_drawing_order_change(
                    db,
                    locked,
                    actor_user_id=session.get('user_id'),
                    actor_name=current_user.name or '',
                )

            execute_single_order_write(
                db, order_id=order_id, actor_user_id=current_user.id,
                policy_id=DRAWING_ORDER_CHANGE_ACK_POLICY_ID, payload={}, write=_write_ack,
            )
            changed = bool(acked.get('changed'))
        # 모바일 리본 한 줄이 '확인함 · 누가 언제'로 바뀌려면 이 두 값이 필요하다.
        # commit 뒤에는 속성이 만료되므로 커밋 전에 읽는다.
        acked_at_text = ''
        sd_after = order.structured_data if isinstance(order.structured_data, dict) else {}
        for entry in reversed(list(sd_after.get('drawing_transfer_history') or [])):
            if not isinstance(entry, dict):
                continue
            if entry.get('action') == 'ERP_ORDER_CHANGED' and entry.get('acked_at'):
                acked_at_text = format_datetime_kst(entry.get('acked_at'), '%m-%d %H:%M') or ''
                break
        if changed:
            ack_context = order_audit_context(order)
            log_access(
                describe_order_action(order_id=order_id, action="DRAWING_CHANGE_ACKNOWLEDGED",
                                      **ack_context),
                session.get('user_id'),
                auto_commit=False,
                action="DRAWING_CHANGE_ACKNOWLEDGED", target_type="order",
                target_id=int(order_id), detail=ack_context,
            )
            db.commit()
            from foms.services.common.dashboard_cache import (
                DASHBOARD_FAMILY_DRAWING,
                invalidate_dashboard_families,
            )
            invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING)
        else:
            db.rollback()
        return jsonify({
            'success': True,
            'acked': bool(changed),
            'acked_by_name': current_user.name or '',
            'acked_at': acked_at_text,
        })
    except Exception as e:
        db.rollback()
        logger.exception("ack drawing order-change failed: %s", e)
        return jsonify({'success': False, 'message': str(e)}), 500
