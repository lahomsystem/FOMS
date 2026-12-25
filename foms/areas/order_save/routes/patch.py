"""주문 문서의 몇 칸만 고치는 주소."""

import copy
import datetime

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_save.schemas.save import logger
from foms.areas.order_save.service.flat_columns import _field_affects_totals
from foms.areas.order_save.service.form_projection import recompute_totals
from foms.areas.order_save.service.save_events import (
    _diff_detail,
    _emit_drawing_order_change_if_needed,
    _emit_production_change_if_needed,
    _new_change_set_id,
    _record_structured_events,
    _save_note,
)
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.common.dashboard_cache import (
    invalidate_dashboard_families_for_order_save,
    order_dashboard_cache_axes,
)
from foms.services.erp_inline_patch import apply_field_patch, is_critical_field
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.feature_flags import env_bool
from foms.services.integrations.naver_commerce.auto_assign import auto_assign_sales_owner_from_manager
from foms.services.kakao_alimtalk import maybe_send_measure_alimtalk
from foms.services.notifications.drawing_order_change import finalize_drawing_order_change_alert
from foms.services.notifications.production_change import finalize_production_change_alert
from foms.services.order_draft_service import format_updated_at, parse_updated_at
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.change_reason import is_reason_required
from foms.services.orders.item_no_drawing import keep_item_no_drawing
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.revision import lock_order_row
from foms.services.orders.structured_data_readers import (
    first_product_name_from_structured_data as _first_product_name_from_structured_data,
)
from foms.services.orders.structured_diff import diff_structured


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_patch_order_structured_fields(order_id: int):
    """Inline-edit partial patch with X-If-Match on structured_updated_at (P1-04)."""
    if not env_bool('FOMS_INLINE_EDIT_ENABLED'):
        return jsonify({'success': False, 'error': 'INLINE_DISABLED'}), 403

    db = get_db()
    try:
        # 첫 조회부터 행 잠금 — 아래에서 structured_data 를 통째로 되쓰므로, 잠금 없이 읽으면 그사이
        # 커밋된 도면 전달·수정요청 이력을 옛 dict 로 덮는다. X-If-Match(structured_updated_at)는
        # 도면 쓰기가 올리지 않아 이 경합을 못 막는다(도면 탭 번호 저장, 설계서 2026-09-29 Q5-②).
        order = lock_order_row(db, order_id)
        if not order or order.status == 'DELETED' or order.deleted_at is not None:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        payload = request.get_json(silent=True) or {}
        field = str(payload.get('field') or '').strip()
        value = payload.get('value')
        if not field:
            return jsonify({'success': False, 'error': 'MISSING_FIELD'}), 400

        if_match = request.headers.get('X-If-Match')
        current_updated = getattr(order, 'structured_updated_at', None)
        if if_match and current_updated is not None:
            expected = parse_updated_at(if_match)
            if expected is not None:
                stored = current_updated.replace(microsecond=0)
                if stored != expected.replace(microsecond=0):
                    return jsonify({
                        'success': False,
                        'error': 'CONFLICT',
                        'current': {
                            'structured_updated_at': format_updated_at(current_updated),
                        },
                    }), 409

        # P1-2: 대시보드 캐시 무효화 범위 판정용 저장 전 스냅샷(잠근 행, 수정 전).
        cache_axes_before = order_dashboard_cache_axes(order)
        old_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        old_notes = getattr(order, 'notes', None)
        old_is_regional = getattr(order, 'is_regional', None)
        old_construction_type = getattr(order, 'construction_type', None)
        structured_data = apply_field_patch(old_sd, field, value)
        # 품목 "도면 없음"은 도면 확정 뒤 잠긴다 — 인라인 옆길로도 못 바꾸게 옛 값을 지킨다(설계서 2026-12-16 (B)).
        keep_item_no_drawing(old_sd, structured_data)
        # 금액 소스를 고쳤으면 파생값도 그 자리에서 다시 센다. 폼 전체저장(PUT)은
        # project_structured_form 안에서 이미 이걸 한다 — 인라인만 빠져 있었다.
        if _field_affects_totals(field):
            recompute_totals(structured_data)

        if field == 'site.address_full':
            flat_addr = str(value or '').strip()
            if flat_addr:
                setattr(order, 'address', flat_addr)
        if field == 'parties.customer.phone':
            setattr(order, 'phone', str(value or '').strip())
        if field == 'parties.customer.name':
            setattr(order, 'customer_name', str(value or '').strip())
        if field.endswith('.product_name'):
            prod = _first_product_name_from_structured_data(structured_data)
            if prod:
                setattr(order, 'product', prod)

        now = datetime.datetime.now()
        _record_structured_events(db, order, old_sd, structured_data, session.get('user_id'))
        drawing_notif, drawing_notif_created = _emit_drawing_order_change_if_needed(
            db,
            order,
            old_sd,
            structured_data,
            old_notes=old_notes,
            new_notes=getattr(order, 'notes', None),
            old_is_regional=old_is_regional,
            new_is_regional=getattr(order, 'is_regional', None),
            old_construction_type=old_construction_type,
            new_construction_type=getattr(order, 'construction_type', None),
            session_user_id=session.get('user_id'),
            session_username=session.get('username'),
        )
        prod_notif, prod_notif_created = _emit_production_change_if_needed(
            db, order, old_sd, structured_data,
            session_user_id=session.get('user_id'), session_username=session.get('username'),
        )
        order.structured_data = copy.deepcopy(structured_data)
        flag_modified(order, 'structured_data')
        sync_erp_flat_columns(order, structured_data)
        setattr(order, 'structured_updated_at', now)
        # 인라인 수정으로 주문담당자를 채운 경우도 같은 자동 배정을 태운다(PUT 과 동일 계약).
        auto_assign_sales_owner_from_manager(
            db, order_id=order.id, structured_data=structured_data,
            actor_user_id=session.get('user_id'),
        )
        patch_context = order_audit_context(order)
        # ORDER-DIFF-00: 경로만 남기던 인라인 로그에 이전값→새값을 채운다.
        # ORDER-DIFF-01: 원장에는 전량을 싣는다(상한은 화면용 detail 에만 건다).
        patch_diff = diff_structured(old_sd, structured_data, max_changes=-1)
        patch_change_set = _new_change_set_id()
        # ORDER-REASON-00: 판정은 서버가 사후에 한다(클라 사전 판정은 경로 목록이 2벌이 된다).
        # 인라인은 blur 자동저장이라 모달을 띄우지 않는다 — 화면은 응답을 보고 배너를 띄운다.
        patch_reason_required = is_reason_required(
            patch_diff.changes,
            stage=((structured_data.get('workflow') or {}).get('stage')
                   if isinstance(structured_data, dict) else None),
        )
        record_field_changes(
            db, patch_diff.changes,
            order_id=int(order_id),
            actor_user_id=session.get('user_id'),
            change_set_id=patch_change_set,
        )
        log_access(
            describe_order_action(order_id=order_id, action='ORDER_STRUCTURED_SAVED',
                                  note=_save_note('인라인 수정', patch_diff), **patch_context),
            session.get('user_id'),
            auto_commit=False,
            action='ORDER_STRUCTURED_SAVED', target_type='order', target_id=int(order_id),
            detail={
                'mode': 'inline',
                'field': field,
                **_diff_detail(patch_diff, patch_change_set, patch_reason_required),
                **patch_context,
            },
        )
        db.commit()

        # P1-2: 인라인 수정은 엔진(MUT-CACHE-01 리스너) 밖이라 여기서 직접 비운다. 범위는 저장
        # 전/후 비교로 정한다 — 단계·status·초안이 바뀌거나 단계를 모르면 broad, 아니면 orders +
        # 단계 family + 날짜 창 + 숫자판 단계 범위 + 검색/담당 필드(dashboard_families_for_order_save).
        invalidate_dashboard_families_for_order_save(
            cache_axes_before, order_dashboard_cache_axes(order)
        )
        finalize_drawing_order_change_alert(db, drawing_notif, created_new=drawing_notif_created)
        try:
            finalize_production_change_alert(db, prod_notif, created_new=prod_notif_created)
        except Exception as e:
            logger.warning("[ERP_ORDER] production change finalize failed: %s", e, exc_info=True)

        # 실측 예약 알림톡 자동 발송 — 커밋 성공 이후에만. 자격 판정·멱등은 서비스가
        # 담당하고 내부에서 모든 예외를 흡수한다(저장 트랜잭션 비차단 계약).
        maybe_send_measure_alimtalk(order_id)

        return jsonify({
            'success': True,
            'structured_updated_at': format_updated_at(now),
            'critical': is_critical_field(field),
            # ORDER-REASON-00: 사유는 저장을 막지 않는다 — 저장 성공 뒤에 붙인다.
            'change_reason_required': patch_reason_required,
            'change_set': patch_change_set,
        }), 200
    except ValueError as exc:
        db.rollback()
        return jsonify({'success': False, 'error': str(exc)}), 400
    except Exception as e:
        db.rollback()
        logger.exception("[ERP_ORDER] structured PATCH 오류: %s", e)
        return jsonify({'success': False, 'message': str(e)}), 500
