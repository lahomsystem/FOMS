"""도면 담당 지정과 수령 확인의 주소."""

from functools import wraps

from flask import jsonify, request, session

from foms.areas.drawing_base.service.confirm_partial import PartialConfirmError, plan_partial_confirm
from foms.areas.drawing_base.service.receipt_authz import can_confirm_drawing_receipt, is_drawing_team_user
from foms.areas.drawing_confirm.service.receipt import (
    _customer_confirmed_alert_rows,
    _finalize_customer_confirmed_alert,
)
from foms.areas.drawing_confirm.service.receipt_command import (
    advance_receipt_stage,
    receipt_transition_error,
    record_drawing_receipt,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import can_edit_erp
from foms.services.error_logging import log_handled_exception
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.revision import RevisionError, lock_order_row
from foms.services.orders.state_axes import read_main_stage
from foms.services.partners.notify import notify_partner_drawing_ready
from foms.web.auth import get_user_by_id


def receipt_edit_required(f):
    """고객컨펌 완료의 문 — ERP 수정 권한에 도면팀을 더한다(12-21 사장님). 팀 목록을 넓히면 주문 수정 전체가 열린다."""
    @wraps(f)
    def wrapped(*args, **kwargs):
        user = get_user_by_id(session.get('user_id'))
        if not (user and (can_edit_erp(user) or is_drawing_team_user(user))):
            return jsonify({'success': False, 'message': '고객컨펌 완료 권한이 없습니다. (관리자, 영업, CS, 도면팀만 할 수 있습니다)'}), 403
        return f(*args, **kwargs)
    return wrapped


@login_required
@receipt_edit_required
def api_order_confirm_drawing_receipt(order_id):
    """고객컨펌 완료 (영업/담당자) -> 다음 단계(고객컨펌 등)로 자동 이동"""
    db = None
    try:
        data = request.get_json(silent=True) or {}
        emergency_override = data.get('emergency_override', False)
        override_reason = str(data.get('override_reason', '') or '').strip()

        db = get_db()
        order = lock_order_row(db, order_id)  # 첫 조회부터 행 잠금(2a-1②)
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        s_data: dict = _ensure_dict(order.structured_data)

        current_user = get_user_by_id(session.get('user_id'))
        if not current_user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 문구 대신 정확한 오답을 받는다.
        # admin_override(업무 게이트 축)와 emergency_override(권한 소유 축)는 서로 독립이다.
        admin_err = admin_override_error(current_user, data)
        if admin_err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=admin_err[0].get_json().get('code'),
                route='erp_orders_draftsman.api_order_confirm_drawing_receipt',
                user=current_user)
            return admin_err
        admin_override = resolve_admin_override(current_user, data)
        punched: list = []

        # 상태 정합성 가드: 전달된 도면(확정 대기)에서만 고객컨펌 완료 가능.
        # 관리자가 admin_override 를 켜면 이 전제만 건너뛴다.
        if s_data.get('drawing_status') != 'TRANSFERRED':
            if admin_override is None:
                return jsonify({
                    'success': False,
                    'message': '전달된 도면(확정 대기 상태)에서만 고객컨펌 완료를 기록할 수 있습니다.'
                }), 400
            punched.append('DRAWING_STATUS')

        can_confirm_receipt = can_confirm_drawing_receipt(
            db, order, current_user, s_data,
            emergency_override=emergency_override, override_reason=override_reason,
        )

        if not can_confirm_receipt:
            msg = '고객컨펌 완료는 지정된 영업 담당자나 도면팀만 할 수 있습니다.'
            if current_user.role == 'MANAGER':
                msg += ' (긴급 오버라이드가 필요합니다.)'
            return jsonify({'success': False, 'message': msg}), 403

        # DRAWING-PARTIAL-CONFIRM: 최종 생산 도면·취소 품목 검증은 무엇이든 바꾸기 전에 한다.
        # 두 입력이 없으면 plan 은 None — 기존 확정과 똑같다.
        try:
            partial_plan = plan_partial_confirm(
                s_data, data.get('final_drawing_keys'), data.get('cancel_items'))
        except PartialConfirmError as exc:
            return jsonify({'success': False, 'code': exc.code, 'message': str(exc)}), 400

        old_drawing_status = s_data.get('drawing_status', 'UNKNOWN')
        old_stage = read_main_stage(order)

        # 단계 전이는 STATE-CORE 엔진이 소유한다 — 라우트는 workflow.stage·order.status 를
        # 직접 쓰지 않는다. 도면 축 확정(현재본 확정, 파일 삭제 없음)은 전이가 성공한 **뒤에만** 한다.
        try:
            stage_moved = advance_receipt_stage(
                db, order, actor_user_id=current_user.id, body=data)
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            code, status = receipt_transition_error(exc)
            return jsonify({'success': False, 'code': code, 'message': str(exc)}), status

        next_stage = record_drawing_receipt(
            db, order, actor_user_id=current_user.id, actor_name=current_user.name,
            old_drawing_status=old_drawing_status, old_stage=old_stage, stage_moved=stage_moved,
            body=data, partial_plan=partial_plan, emergency_override=emergency_override,
            override_reason=override_reason)

        if admin_override is not None and punched:
            record_admin_override_event(
                db, order, override=admin_override, gates=punched,
                route='erp_orders_draftsman.api_order_confirm_drawing_receipt',
                axis='DRAWING', from_value=str(old_drawing_status or ''),
                to_value='CONFIRMED')

        # 단계가 고객컨펌에 머물면 도면팀이 최종 도면을 올려 직접 생산으로 넘긴다 — 확정과 같은 트랜잭션에 알림 줄을 만든다.
        confirmed_alerts = _customer_confirmed_alert_rows(db, order, next_stage, current_user)

        db.commit()
        _finalize_customer_confirmed_alert(db, confirmed_alerts)
        notify_partner_drawing_ready(db, order)  # PARTNER-FOMS 6: 협력사 주문이면 협력사 직원 웹 푸시
        # P1-2: 바뀌는 것은 도면 상태(CONFIRMED)·현재 도면 목록(drawing_current_files)·단계
        # DRAWING→CONFIRM 이다. 단계 전이는 transition_order → execute_order_mutation 이라
        # MUT-CACHE-01 리스너가 떠난/도착한 단계 family 를 비운다. 도면 상태는 도면 큐 소속,
        # 현재 도면 목록은 orders·시공·생산 첨부 개수의 '교체된 옛 도면 빼기'
        # (discount_superseded_drawing_rows)가 읽는다 — 수정요청(invalidate_after_drawing_revision)
        # 과 같은 범위다. 실측·출고·이력 캐시는 이 값들을 담지 않는다. 단계를 모르면 broad.
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_CONSTRUCTION,
            DASHBOARD_FAMILY_DRAWING,
            DASHBOARD_FAMILY_PRODUCTION,
            invalidate_order_dashboard_families,
        )

        invalidate_order_dashboard_families(
            order,
            extra=(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION, DASHBOARD_FAMILY_CONSTRUCTION),
        )

        return jsonify({
            'success': True,
            'message': ('고객컨펌 완료로 기록했습니다. 다음 단계로 이동합니다.' if stage_moved
                        else '고객컨펌 완료로 기록했습니다. 단계는 그대로 유지됩니다.'),
            'new_stage': next_stage,
            'stage_moved': stage_moved,
        })

    except Exception as e:
        log_handled_exception("confirm-drawing-receipt")
        if db is not None:
            db.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
