"""주문 문서에서 칸 하나만 고쳐 저장한다. 잠그기 → 살피기 → 쓰기 → 내역 남기기 → 저장 뒤 일의 차례로 돈다."""

from __future__ import annotations

import copy
import datetime
from collections.abc import Callable
from typing import Any, NamedTuple, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.core.order_doc import lock_order_row
from foms.areas.order_rules.service.diff import diff_structured
from foms.areas.order_rules.service.field_change_writer import record_field_changes
from foms.areas.order_rules.service.inline_patch import apply_field_patch, is_critical_field
from foms.areas.order_rules.service.readers import (
    first_product_name_from_structured_data as _first_product_name_from_structured_data,
)
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns
from foms.areas.order_save.schemas.save import logger
from foms.areas.order_save.service.flat_columns import field_affects_totals
from foms.areas.order_save.service.form_projection import recompute_totals
from foms.areas.order_save.service.save_events import (
    diff_detail,
    emit_drawing_order_change_if_needed,
    emit_production_change_if_needed,
    new_change_set_id,
    record_structured_events,
    save_note,
)
from foms.core.alimtalk import maybe_send_measure_alimtalk
from foms.core.auth import log_access
from foms.core.cache import invalidate_dashboard_families_for_order_save, order_dashboard_cache_axes
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.error_logging import words_for_screen
from foms.services.feature_flags import env_bool
from foms.services.integrations.naver_commerce.auto_assign import (
    auto_assign_sales_owner_from_manager,
)
from foms.services.notifications.drawing_order_change import finalize_drawing_order_change_alert
from foms.services.notifications.production_change import finalize_production_change_alert
from foms.services.order_draft_service import format_updated_at, parse_updated_at
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.change_reason import is_reason_required
from foms.services.orders.item_no_drawing import keep_item_no_drawing

Answer = tuple[dict[str, Any], int]

_NOT_SAVED = '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.'


class PatchCaller(NamedTuple):
    """누가 무엇을 보냈는지. 주소가 요청에서 읽어 넘긴다."""

    user_id: Any
    username: Any
    if_match: Any
    #: 본문은 주문을 잠근 뒤에 읽는다.
    read_payload: Callable[[], Any]


class _Before(NamedTuple):
    """고치기 전에 적어 둔 값. 알림과 캐시 비우기가 앞뒤를 견줄 때 쓴다."""

    cache_axes: Any
    sd: dict
    notes: Any
    is_regional: Any
    construction_type: Any


class _Alerts(NamedTuple):
    """커밋한 뒤에 마무리할 알림."""

    drawing: Any
    drawing_created: Any
    production: Any
    production_created: Any


def patch_order_fields(order_id: int, caller: PatchCaller) -> Answer:
    """칸 하나를 고쳐 저장하고 ``(본문, 상태 번호)`` 를 준다. 머리글 ``X-If-Match`` 가 오면 그 사이에 남이 저장했는지 본다."""
    if not env_bool('FOMS_INLINE_EDIT_ENABLED'):
        return {'success': False, 'error': 'INLINE_DISABLED'}, 403

    db = get_db()
    try:
        return _patch(db, order_id, caller)
    except ValueError as exc:
        db.rollback()
        return {'success': False, 'error': words_for_screen(exc, _NOT_SAVED, 'structured-patch')}, 400
    except Exception as e:  # noqa: BLE001 — 어디서 실패하든 되감고, 화면이 읽는 500 답을 준다
        db.rollback()
        logger.exception("[ERP_ORDER] structured PATCH 오류: %s", e)
        return {'success': False, 'message': _NOT_SAVED}, 500


def _patch(db: Any, order_id: int, caller: PatchCaller) -> Answer:
    # 처음 읽을 때부터 줄을 잠근다. 아래에서 문서를 통째로 되쓰므로, 잠그지 않고 읽으면 그 사이에
    # 커밋된 도면 전달 · 수정 요청 내역을 옛 문서로 덮는다. X-If-Match 는 도면 쪽 쓰기를 알아채지 못한다.
    order = lock_order_row(db, order_id)
    if not order or order.status == 'DELETED' or order.deleted_at is not None:
        return {'success': False, 'message': '주문을 찾을 수 없습니다.'}, 404

    payload = caller.read_payload() or {}
    field = str(payload.get('field') or '').strip()
    value = payload.get('value')
    if not field:
        return {'success': False, 'error': 'MISSING_FIELD'}, 400
    conflict = _saved_by_someone_else(order, caller.if_match)
    if conflict is not None:
        return conflict, 409

    cache_axes_before = order_dashboard_cache_axes(order)
    old_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    before = _Before(
        cache_axes=cache_axes_before,
        sd=old_sd,
        notes=getattr(order, 'notes', None),
        is_regional=getattr(order, 'is_regional', None),
        construction_type=getattr(order, 'construction_type', None),
    )
    structured_data = _patched_document(order, old_sd, field, value)
    now = datetime.datetime.now()
    alerts = _write_document(db, order, before, structured_data, caller, now)
    change_set, reason_required = _write_history(db, order, order_id, field, old_sd, structured_data, caller.user_id)
    db.commit()

    _finish_patch(db, order, order_id, before.cache_axes, alerts)
    return {
        'success': True,
        'structured_updated_at': format_updated_at(now),
        'critical': is_critical_field(field),
        # 바꾼 까닭은 저장을 막지 않는다. 저장한 뒤에 화면이 이 값을 보고 묻는다.
        'change_reason_required': reason_required,
        'change_set': change_set,
    }, 200


def _saved_by_someone_else(order: Any, if_match: Any) -> Optional[dict[str, Any]]:
    """화면이 본 저장 시각과 지금 시각이 초까지 다르면 409 본문을 준다. 견줄 값이 없으면 넘어간다."""
    current_updated = getattr(order, 'structured_updated_at', None)
    if not if_match or current_updated is None:
        return None
    expected = parse_updated_at(if_match)
    if expected is None:
        return None
    if current_updated.replace(microsecond=0) == expected.replace(microsecond=0):
        return None
    return {
        'success': False,
        'error': 'CONFLICT',
        'current': {
            'structured_updated_at': format_updated_at(current_updated),
        },
    }


def _patched_document(order: Any, old_sd: dict, field: str, value: Any) -> dict:
    """칸 하나를 고친 새 문서를 만들고, 그 칸을 따라가는 주문 줄의 칸도 맞춘다."""
    structured_data = apply_field_patch(old_sd, field, value)
    # 품목의 '도면 없음' 은 도면을 확정하면 잠긴다. 이 길로도 못 바꾸게 옛 값을 지킨다.
    keep_item_no_drawing(old_sd, structured_data)
    # 금액의 바탕이 되는 칸을 고쳤으면 따라 나오는 값도 바로 다시 센다(통째 저장이 하는 것과 같다).
    if field_affects_totals(field):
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
    return structured_data


def _write_document(
    db: Any, order: Any, before: _Before, structured_data: dict, caller: PatchCaller, now: datetime.datetime,
) -> _Alerts:
    """바뀐 일을 이벤트 · 알림으로 남기고 새 문서를 주문 줄에 쓴다. 알림은 커밋 뒤에 마무리하도록 돌려준다."""
    record_structured_events(db, order, before.sd, structured_data, caller.user_id)
    drawing_notif, drawing_notif_created = emit_drawing_order_change_if_needed(
        db,
        order,
        before.sd,
        structured_data,
        old_notes=before.notes,
        new_notes=getattr(order, 'notes', None),
        old_is_regional=before.is_regional,
        new_is_regional=getattr(order, 'is_regional', None),
        old_construction_type=before.construction_type,
        new_construction_type=getattr(order, 'construction_type', None),
        session_user_id=caller.user_id,
        session_username=caller.username,
    )
    prod_notif, prod_notif_created = emit_production_change_if_needed(
        db, order, before.sd, structured_data,
        session_user_id=caller.user_id, session_username=caller.username,
    )
    order.structured_data = copy.deepcopy(structured_data)
    flag_modified(order, 'structured_data')
    sync_erp_flat_columns(order, structured_data)
    setattr(order, 'structured_updated_at', now)
    # 이 길로 주문 담당자를 채워도 통째 저장과 똑같이 영업 담당을 저절로 맡긴다.
    auto_assign_sales_owner_from_manager(
        db, order_id=order.id, structured_data=structured_data,
        actor_user_id=caller.user_id,
    )
    return _Alerts(drawing_notif, drawing_notif_created, prod_notif, prod_notif_created)


def _write_history(
    db: Any, order: Any, order_id: int, field: str, old_sd: dict, structured_data: dict, user_id: Any,
) -> tuple[str, bool]:
    """바뀐 칸의 옛 값 · 새 값을 변경 내역과 감사 기록에 남기고 ``(묶음 번호, 까닭을 물을지)`` 를 준다."""
    patch_context = order_audit_context(order)
    # 변경 내역에는 바뀐 칸을 모두 싣는다. 개수 한도는 감사 기록의 화면용 칸에만 건다.
    patch_diff = diff_structured(old_sd, structured_data, max_changes=-1)
    patch_change_set = new_change_set_id()
    # 까닭을 물을지는 저장한 뒤에 서버가 정한다. 이 길은 칸을 벗어날 때 저절로 저장하므로 창을 띄우지 않고,
    # 화면이 답을 보고 띠를 띄운다.
    patch_reason_required = is_reason_required(
        patch_diff.changes,
        stage=((structured_data.get('workflow') or {}).get('stage')
               if isinstance(structured_data, dict) else None),
    )
    record_field_changes(
        db, patch_diff.changes,
        order_id=int(order_id),
        actor_user_id=user_id,
        change_set_id=patch_change_set,
    )
    log_access(
        describe_order_action(order_id=order_id, action='ORDER_STRUCTURED_SAVED',
                              note=save_note('인라인 수정', patch_diff), **patch_context),
        user_id,
        auto_commit=False,
        action='ORDER_STRUCTURED_SAVED', target_type='order', target_id=int(order_id),
        detail={
            'mode': 'inline',
            'field': field,
            **diff_detail(patch_diff, patch_change_set, patch_reason_required),
            **patch_context,
        },
    )
    return patch_change_set, patch_reason_required


def _finish_patch(db: Any, order: Any, order_id: int, cache_axes_before: Any, alerts: _Alerts) -> None:
    """커밋한 뒤에 하는 일. 여기서 실패해도 저장은 되돌리지 않는다."""
    # 이 길은 저장 엔진을 거치지 않아 캐시를 여기서 바로 비운다. 저장 전 · 뒤를 견줘 이 주문이 담길 수 있는 묶음만 비운다.
    invalidate_dashboard_families_for_order_save(cache_axes_before, order_dashboard_cache_axes(order))
    finalize_drawing_order_change_alert(db, alerts.drawing, created_new=alerts.drawing_created)
    try:
        finalize_production_change_alert(db, alerts.production, created_new=alerts.production_created)
    except Exception as e:  # noqa: BLE001 — 알림이 실패해도 끝난 저장의 답은 그대로 준다
        logger.warning("[ERP_ORDER] production change finalize failed: %s", e, exc_info=True)

    # 실측 예약 알림톡은 커밋이 끝난 뒤에만 보낸다. 보낼지와 두 번 안 보내기는 부르는 함수가 맡고, 실패도 안에서 삼킨다.
    maybe_send_measure_alimtalk(order_id)
