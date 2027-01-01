"""
ERP 주문 도면 담당자 지정/확정 API. (Phase 4-5e)
erp.py에서 분리: assign-draftsman, batch-assign-draftsman, confirm-drawing-receipt.
"""
import copy
from functools import wraps
from foms.services.auth.partner_scope import awaiting_partner_approval
from foms.services.error_logging import log_handled_exception

from flask import Blueprint, request, jsonify, session

from sqlalchemy.orm.attributes import flag_modified
from werkzeug.exceptions import HTTPException

from db import get_db
from models import Order, User, OrderEvent
from foms.web.auth import login_required, get_user_by_id, log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.erp_display import _ensure_dict
from foms.services.erp_policy import can_modify_domain
from foms.services.erp_permissions import can_edit_erp
from foms.services.drawing.receipt_authz import can_confirm_drawing_receipt, is_drawing_team_user
from foms.services.orders.drawing_confirm_partial import PartialConfirmError, plan_partial_confirm
from foms.services.orders.drawing_receipt_command import (
    advance_receipt_stage,
    receipt_transition_error,
    record_drawing_receipt,
)
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.revision import RevisionError, lock_order_row
from foms.services.orders.state_axes import read_main_stage
from foms.services.orders.drawing_assignee_write import apply_drawing_assignees
from foms.services.orders.admin_override import (
    admin_override_error, log_admin_override_denied,
    record_admin_override_event, resolve_admin_override)
from foms.api.notifications import invalidate_badge_cache_for_user_ids
from foms.services.notifications.drawing_customer_confirmed import (
    apply_drawing_customer_confirmed_alert,
    finalize_drawing_customer_confirmed_alert,
)
from foms.services.partners.notify import notify_partner_drawing_ready
from foms.services.storage import get_storage  # noqa: F401  # 시험이 소스 글과 모듈 속성으로 확인한다

erp_orders_draftsman_bp = Blueprint(
    'erp_orders_draftsman',
    __name__,
    url_prefix='/api/orders',
)



def _audit_draftsman_assign(order, assignee_user_ids, actor_user_id, *, bulk: bool = False) -> None:
    """도면 담당자 배정 1건을 구조화 감사로 남긴다.

    라우트가 뒤에서 ``db.commit()`` 하므로 같은 트랜잭션에 싣는다(``auto_commit=False``).

    :param order: 대상 :class:`~models.Order`.
    :param assignee_user_ids: 배정된 담당자 user id 목록.
    :param actor_user_id: 배정을 한 사람의 user id.
    :param bulk: 일괄 배정 여부(문장·detail 에 표시).
    """
    context = order_audit_context(order)
    ids = [int(uid) for uid in (assignee_user_ids or [])]
    log_access(
        describe_order_action(
            order_id=order.id, action="DRAFTSMAN_ASSIGNED",
            note=(f"{len(ids)}명 배정" + (" (일괄)" if bulk else "")), **context,
        ),
        actor_user_id,
        auto_commit=False,
        action="DRAFTSMAN_ASSIGNED", target_type="order", target_id=int(order.id),
        detail={"assignee_user_ids": ids, "bulk": bool(bulk), **context},
    )


def _customer_confirmed_alert_rows(db, order, next_stage, actor) -> list:
    """확정 뒤 단계가 고객컨펌(CONFIRM)일 때만 도면팀 알림 줄을 만든다. 실패해도 확정은 그대로(빈 목록).

    생산 이후 재확정처럼 단계가 CONFIRM 이 아니면 도면팀이 할 일이 없으므로 보내지 않는다. 협력사 주문은 협력사가
    "이대로 만들어 주세요"를 누를 때 보낸다.

    :param db: 요청 세션(커밋은 호출자).
    :param order: 확정한 주문.
    :param next_stage: 확정 뒤 단계 코드.
    :param actor: 누른 사람(:class:`~models.User`).
    :return: 만든 :class:`~models.Notification` 줄 목록.
    """
    if str(next_stage or '').strip().upper() != 'CONFIRM' or awaiting_partner_approval(order, order.structured_data):
        return []
    try:
        with db.begin_nested():  # 알림 줄이 DB 오류로 깨져도 확정 쪽 쓰기는 살린다
            return apply_drawing_customer_confirmed_alert(
                db, order, actor_user_id=actor.id, actor_name=actor.name or '')
    except Exception:  # noqa: BLE001 - 알림 실패가 확정을 막으면 안 된다
        log_handled_exception("confirm-drawing-receipt customer-confirmed alert rows")
        return []


def _finalize_customer_confirmed_alert(db, notifications) -> None:
    """커밋 뒤 푸시 · 배지 · 실시간. 실패해도 확정 결과는 그대로."""
    if not notifications:
        return
    try:
        finalize_drawing_customer_confirmed_alert(
            db, notifications, invalidate_badges=invalidate_badge_cache_for_user_ids)
    except Exception:  # noqa: BLE001
        log_handled_exception("confirm-drawing-receipt customer-confirmed alert finalize")


@erp_orders_draftsman_bp.route('/batch-assign-draftsman', methods=['POST'])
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

        # 잠그고 읽는다. 전달이나 고객컨펌이 저장되는 사이에 읽은 옛 문서를 되쓰면 그 저장이 사라진다.
        orders = (db.query(Order).filter(Order.id.in_(order_ids)).order_by(Order.id)  # perf-ok: request-scoped id.in_ batch
                  .populate_existing().with_for_update().all())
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

            except Exception:
                log_handled_exception("batch-assign-draftsman")
                failed_orders.append(f"#{order.id}: 도면 담당자를 지정하지 못했습니다.")
                continue

        db.commit()
        # 도메인-스코프: 도면 담당자 일괄 지정은 workflow.stage 무변경(assignments만)
        # → 도면 대시보드/워크벤치와 주문 목록만 무효화.
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_DRAWING,
            DASHBOARD_FAMILY_ORDERS,
            invalidate_dashboard_families,
        )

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

    except Exception:
        if db:
            db.rollback()
        log_handled_exception()
        return jsonify({'success': False, 'message': '도면 담당자를 지정하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@erp_orders_draftsman_bp.route('/<int:order_id>/assign-draftsman', methods=['POST'])
@login_required
def api_order_assign_draftsman(order_id):
    """도면 담당자 지정 — 요청 본문 · 세션 사용자를 읽어 본체 :func:`assign_draftsman_from_payload` 에 넘긴다(D206).

    본문 읽기는 떼어 내기 전 본체의 첫 줄(``try`` 안)이었다 — JSON 이 아닌 · 깨진 본문은 그때처럼 500 으로 바꾼다
    (``get_json`` 의 실패는 모두 ``HTTPException`` 이다).
    """
    try:
        data = request.get_json() or {}
    except HTTPException:
        log_handled_exception("assign-draftsman")
        return jsonify({'success': False, 'message': '도면 담당자를 지정하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
    return assign_draftsman_from_payload(order_id, data, session.get('user_id'))


def assign_draftsman_from_payload(order_id, data, user_id):
    """도면 담당자 지정 (다수 가능)

    지금 길(:func:`api_order_assign_draftsman`)과 승인 대기 실행기(``foms/api/erp_action_runners.py``)가 같은
    본체를 부른다(설계서 2026-11-14-foms-graft 3.12). 떼어 낼 때 바꾼 것은 요청 본문과 세션 사용자 번호를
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
        order = lock_order_row(db, order_id)  # 저장하는 중인 전달 · 고객컨펌을 기다렸다가 그 뒤의 문서를 읽는다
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
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_DRAWING,
            DASHBOARD_FAMILY_ORDERS,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)

        return jsonify({'success': True, 'message': f'도면 담당자가 지정되었습니다: {names}'})

    except Exception:
        log_handled_exception("assign-draftsman")
        return jsonify({'success': False, 'message': '도면 담당자를 지정하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


def receipt_edit_required(f):
    """고객컨펌 완료의 문 — ERP 수정 권한에 도면팀을 더한다(12-21 사장님). 팀 목록을 넓히면 주문 수정 전체가 열린다."""
    @wraps(f)
    def wrapped(*args, **kwargs):
        user = get_user_by_id(session.get('user_id'))
        if not (user and (can_edit_erp(user) or is_drawing_team_user(user))):
            return jsonify({'success': False, 'message': '고객컨펌 완료 권한이 없습니다. (관리자, 영업, CS, 도면팀만 할 수 있습니다)'}), 403
        return f(*args, **kwargs)
    return wrapped


@erp_orders_draftsman_bp.route('/<int:order_id>/confirm-drawing-receipt', methods=['POST'])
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

    except Exception:
        log_handled_exception("confirm-drawing-receipt")
        if db is not None:
            db.rollback()
        return jsonify({'success': False, 'message': '고객컨펌 완료를 기록하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
