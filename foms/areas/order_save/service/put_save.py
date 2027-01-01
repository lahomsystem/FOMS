"""주문 문서를 통째로 저장한다. 살피기 → 주문 줄을 잠그고 쓰기 → 내역 남기기 → 저장 뒤 일의 차례로 돈다."""

from __future__ import annotations

import copy
import hashlib
import json
import time
from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.diff import diff_structured
from foms.areas.order_rules.service.diff_values import DiffResult
from foms.areas.order_rules.service.field_change_writer import record_field_changes
from foms.areas.order_rules.service.item_uid import ensure_item_uids
from foms.areas.order_rules.service.manager_names import normalize_manager_party
from foms.areas.order_rules.service.mutation import (
    PreconditionRequiredError,
    RevisionConflictError,
    RevisionError,
    execute_order_mutation,
)
from foms.areas.order_rules.service.order_flags import (
    is_erp_draft_structured_data,
    is_erp_order_draft,
)
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns
from foms.areas.order_save.queries.put import find_order, latest_version
from foms.areas.order_save.queries.save_events import read_actor_name
from foms.areas.order_save.schemas.put import PutAnswer, PutCaller, PutForm, SaveNotes
from foms.areas.order_save.schemas.save import STRUCTURED_PUT_POLICY_ID, logger
from foms.areas.order_save.service.flat_columns import (
    flat_flag_changes,
    normalize_happy_call,
    restore_locked_factory2,
)
from foms.areas.order_save.service.form_projection import project_structured_form
from foms.areas.order_save.service.item_removal_guard import guard_confirmed_item_removal
from foms.areas.order_save.service.preserve import (
    preserve_operational_structured_state,
    preserve_or_normalize_construction_workers,
)
from foms.areas.order_save.service.put_after import finish_save
from foms.areas.order_save.service.put_check import check_form, read_form
from foms.areas.order_save.service.put_guards import (
    guard_payment_confirmation,
    guard_schedule_link_ref,
)
from foms.areas.order_save.service.save_events import (
    apply_structured_side_effects,
    diff_detail,
    emit_drawing_order_change_if_needed,
    emit_production_change_if_needed,
    finalize_draft_state,
    new_change_set_id,
    record_structured_events,
    save_note,
    sync_identity_flat_columns,
)
from foms.core.auth import log_access
from foms.core.cache import order_dashboard_cache_axes
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.geocode_helpers import extract_address_from_structured_data
from foms.services.integrations.naver_commerce.auto_assign import (
    auto_assign_sales_owner_from_manager,
)
from foms.services.order_geocode import reset_order_geocode_on_address_change
from foms.services.order_hold.scope import drop_gone_items
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.change_reason import is_reason_required
from foms.services.orders.drawing_confirm_partial import preserve_item_cancel_state
from foms.services.orders.item_no_drawing import keep_item_no_drawing
from foms.services.shipment.item_workers import normalize_item_workers, order_names
from models import Order


def save_order_document(order_id: int, caller: PutCaller) -> PutAnswer:
    """주문 문서를 통째로 저장하고 ``(본문, 상태 번호, 머리글)`` 을 준다."""
    start_time = time.perf_counter()
    db = get_db()
    try:
        return _save(db, order_id, caller, start_time)
    except Exception as e:  # noqa: BLE001 — 어디서 실패하든 되감고, 화면이 읽는 500 답을 준다
        db.rollback()
        logger.exception("[ERP_ORDER] structured PUT 오류: %s", e)
        return {'success': False, 'message': '주문을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.'}, 500, {}


def _save(db: Any, order_id: int, caller: PutCaller, start_time: float) -> PutAnswer:
    order = find_order(db, order_id)
    query_time = (time.perf_counter() - start_time) * 1000
    logger.info(f"save latency - query_order: {query_time:.1f}ms")
    if not order:
        return {'success': False, 'message': '주문을 찾을 수 없습니다.'}, 404, {}
    form = read_form(caller.read_payload() or {})
    refusal = check_form(order, order_id, form, caller)
    if refusal is not None:
        return refusal[0], refusal[1], {}
    notes = SaveNotes()
    try:
        outcome = _lock_and_write(db, order_id, form, caller, notes)
        reason_required, change_set = _write_history(db, order, order_id, form, caller, notes)
    except RevisionError as error:
        db.rollback()
        body, status = _refused_by_version(db, order_id, form, error)
        return body, status, {}
    final_version = finish_save(db, order, order_id, form, caller, notes, outcome, start_time)
    return {
        'success': True,
        'draft_cleared': notes.draft_cleared,
        'mutation_receipt': outcome.read_receipt_id,
        'mutation_version': final_version,
        # 저장은 이미 끝났다. 화면은 이 두 값으로 바꾼 까닭을 붙인다.
        'change_reason_required': reason_required,
        'change_set': change_set,
    }, 200, outcome.headers


def _refused_by_version(db: Any, order_id: int, form: PutForm, error: RevisionError) -> tuple[dict[str, Any], int]:
    """판 번호 때문에 저장하지 못했을 때의 답. 되감은 뒤에 부른다."""
    if isinstance(error, RevisionConflictError):
        # 둘이 함께 고치다 부딪히는 것은 흔한 일이라 오류가 아닌 보통 기록으로 남긴다.
        logger.info(
            "[ERP_ORDER] structured PUT version conflict: order=%s expected=%s current=%s",
            order_id, form.expected_versions, error.current_versions,
        )
        current = error.current_versions.get(order_id)
        return {
            'success': False,
            'error': 'VERSION_CONFLICT',
            'code': error.error_code,
            'message': '다른 사용자가 이 주문을 먼저 수정했습니다.',
            'current': {'mutation_version': current},
            'data': {'mutation_version': current},
        }, 409
    if isinstance(error, PreconditionRequiredError):
        logger.warning("[ERP_ORDER] structured PUT If-Match 누락: %s", error)
        latest = latest_version(db, order_id)
        return {
            'success': False,
            'error': 'IF_MATCH_REQUIRED',
            'code': error.error_code,
            'message': '최신 주문 상태를 다시 불러온 뒤 저장해주세요.',
            'current': {'mutation_version': latest},
            'data': {'mutation_version': latest},
        }, 428
    return {'success': False, 'message': str(error), 'code': error.error_code}, error.status_code


def _lock_and_write(db: Any, order_id: int, form: PutForm, caller: PutCaller, notes: SaveNotes) -> Any:
    """판 번호를 맞춰 보고 주문 줄을 잠근 채 쓴다. 같은 요청 열쇠가 다시 오면 쓰지 않고 앞의 답을 준다."""
    scope_hash = hashlib.sha256(f"{STRUCTURED_PUT_POLICY_ID}:{order_id}".encode()).hexdigest()
    request_hash = hashlib.sha256(
        json.dumps(form.payload, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()

    def mutate(sess: Session, orders: list[Order]) -> Mapping[int, list[str]]:
        return _write_locked_order(sess, db, orders[0], form, caller, notes)

    return execute_order_mutation(
        db,
        actor_user_id=caller.user_id,
        policy_id=STRUCTURED_PUT_POLICY_ID,
        order_ids=[order_id],
        expected_versions=form.expected_versions,
        require_if_match=caller.if_match_enforced(),
        idempotency_key=form.idempotency_key,
        scope_hash=scope_hash,
        request_hash=request_hash,
        mutation=mutate,
    )


def _write_history(
    db: Any, order: Any, order_id: int, form: PutForm, caller: PutCaller, notes: SaveNotes,
) -> tuple[bool, str]:
    """바뀐 칸의 내역과 감사 줄을 저장과 한 번에 커밋한다. 바꾼 까닭을 물어야 하는지와 묶음 번호를 준다."""
    put_context = order_audit_context(order)
    put_diff = notes.diff or DiffResult([], 0, 0)
    put_flat_changes = notes.flat_changes or []
    if put_flat_changes:
        put_diff = DiffResult(
            list(put_diff.changes) + list(put_flat_changes),
            put_diff.total + len(put_flat_changes),
            put_diff.truncated,
        )
    put_change_set = new_change_set_id()
    sd = form.structured_data
    # 금액 · 일정 · 단계가 바뀐 저장이면 화면이 저장 뒤에 까닭을 묻는다. 물을지는 서버만 정한다.
    put_reason_required = is_reason_required(
        put_diff.changes,
        stage=((sd.get('workflow') or {}).get('stage') if isinstance(sd, dict) else None),
    )
    record_field_changes(
        db, put_diff.changes,
        order_id=int(order_id),
        actor_user_id=caller.user_id,
        change_set_id=put_change_set,
    )
    log_access(
        describe_order_action(order_id=order_id, action='ORDER_STRUCTURED_SAVED',
                              note=save_note('전체 저장', put_diff), **put_context),
        caller.user_id,
        auto_commit=False,
        action='ORDER_STRUCTURED_SAVED', target_type='order', target_id=int(order_id),
        detail={
            'mode': 'full',
            **diff_detail(put_diff, put_change_set, put_reason_required),
            **put_context,
        },
    )
    db.commit()
    return put_reason_required, put_change_set


def _write_locked_order(
    sess: Session, db: Any, o: Order, form: PutForm, caller: PutCaller, notes: SaveNotes,
) -> Mapping[int, list[str]]:
    """잠근 주문 줄에 화면이 보낸 값을 쓴다. 비울 캐시 이름을 준다."""
    notes.cache_axes_before = order_dashboard_cache_axes(o)
    sd_raw: Any = o.structured_data
    old_sd = sd_raw if isinstance(sd_raw, dict) else {}
    # 아래에서 옛 문서의 값을 새 문서로 옮기므로, 비교에 쓸 옛 문서는 그 전에 떠 둔다.
    audit_old_sd = copy.deepcopy(old_sd)
    # 문서 밖 칸의 옛 값도 쓰기 전에 떠 둔다.
    old_flat_values: dict[str, Any] = {
        'is_regional': getattr(o, 'is_regional', None),
        'construction_type': getattr(o, 'construction_type', None),
        'is_self_measurement': getattr(o, 'is_self_measurement', None),
        'received_date': getattr(o, 'received_date', None),
        'received_time': getattr(o, 'received_time', None),
        'notes': getattr(o, 'notes', None),
        'shipping_scheduled_date': getattr(o, 'shipping_scheduled_date', None),
    }
    _write_flat_columns(o, form)
    if form.structured_data is not None:
        _write_document(sess, db, o, (old_sd, audit_old_sd, old_flat_values), form, caller, notes)
    _write_origin_columns(o, form)
    if form.structured_data is not None:
        old_addr = (extract_address_from_structured_data(old_sd) or '').strip()
        new_addr = (extract_address_from_structured_data(form.structured_data) or '').strip()
        if old_addr != new_addr:
            notes.address_changed = True
            reset_order_geocode_on_address_change(o, new_addr)
    # 문서가 없는 요청에서도 남긴다(접수일 · 접수시간 · 비고만 고치는 저장이 있다).
    notes.flat_changes = flat_flag_changes(o, old_flat_values)
    return {o.id: [f"ORDER_DETAIL:{o.id}", "ORDERS_INDEX"]}


def _write_flat_columns(o: Order, form: PutForm) -> None:
    """문서 밖 칸. 보내지 않은 칸은 그대로 둔다."""
    # 화면의 빈 글이 처음 받은 주문 글을 지우지 못하게, 비어 있을 때만 채운다.
    if form.raw_order_text is not None and str(form.raw_order_text).strip():
        if not (getattr(o, 'raw_order_text', None) or '').strip():
            setattr(o, 'raw_order_text', form.raw_order_text)
    if form.is_self_measurement is not None:
        setattr(o, 'is_self_measurement', bool(form.is_self_measurement))
    if form.regional_set is not None:
        flag, construction_type = form.regional_set
        if flag != '__ct_only__':
            setattr(o, 'is_regional', flag)
        setattr(o, 'construction_type', construction_type)
    _write_received_and_notes(o, form)


def _write_received_and_notes(o: Order, form: PutForm) -> None:
    received_date, received_time, notes = form.received_date, form.received_time, form.notes
    if received_date is not None and isinstance(received_date, str) and received_date.strip():
        setattr(o, 'received_date', received_date.strip())
    if received_time is not None and isinstance(received_time, str):
        setattr(o, 'received_time', received_time.strip() or None)
    if notes is not None:
        setattr(o, 'notes', (notes if isinstance(notes, str) else str(notes or '')) or None)
    if form.shipping_scheduled_date is not None:
        setattr(o, 'shipping_scheduled_date', form.shipping_scheduled_date or None)


def _write_origin_columns(o: Order, form: PutForm) -> None:
    """문서의 판 · 믿음 정도 칸. 이미 값이 있으면 화면 값으로 덮지 않는다."""
    sd = form.structured_data
    if getattr(o, 'structured_schema_version', None) is None:
        setattr(o, 'structured_schema_version', int(form.schema_version) if form.schema_version else 1)
    if not getattr(o, 'structured_confidence', None):
        setattr(
            o,
            'structured_confidence',
            form.confidence or (sd.get('confidence') if isinstance(sd, dict) else None),
        )
    setattr(o, 'structured_updated_at', form.now)


def _write_document(
    sess: Session, db: Any, o: Order, before: tuple[dict, dict, dict], form: PutForm, caller: PutCaller, notes: SaveNotes,
) -> None:
    """문서를 지키고 · 이벤트를 남기고 · 비교한 뒤 주문 줄에 쓴다. ``before`` 는 (옛 문서, 비교용 사본, 문서 밖 옛 값)."""
    old_sd, audit_old_sd, old_flat_values = before
    structured_data = form.structured_data
    _keep_server_owned(sess, db, o, old_sd, form, caller)
    # 화면 저장은 단계를 바꾸지 않는다. 실측일에 따른 단계 옮김은 커밋 뒤에 따로 한다.
    t0 = time.perf_counter()
    record_structured_events(sess, o, old_sd, structured_data, caller.user_id)
    apply_structured_side_effects(sess, o.id, structured_data)
    side_effect_time = (time.perf_counter() - t0) * 1000
    logger.info(f"save latency - side_effects: {side_effect_time:.1f}ms")
    notes.draft_cleared = finalize_draft_state(o, structured_data, form.now, old_sd)
    _raise_change_alerts(sess, o, old_sd, structured_data, old_flat_values, caller, notes)
    _settle_items(old_sd, audit_old_sd, structured_data)
    # 내역에는 바뀐 칸을 모두 남긴다. 줄이는 것은 화면에 보일 때만이다.
    notes.diff = diff_structured(audit_old_sd, structured_data, max_changes=-1)
    notes.installer_names = (order_names(old_sd), order_names(structured_data))
    o.structured_data = copy.deepcopy(structured_data)
    flag_modified(o, 'structured_data')
    sync_erp_flat_columns(o, structured_data)
    # 손님 이름 · 전화 칸은 위 함수가 맞추지 않아 따로 맞춘다.
    sync_identity_flat_columns(o, structured_data)
    # 담당자만 적힌 수집 주문은 여기서 영업 담당을 붙인다. 이미 잠근 안이라 새로 잠그지 않는 길을 쓴다.
    auto_assign_sales_owner_from_manager(
        sess, order_id=o.id, structured_data=structured_data,
        actor_user_id=caller.user_id,
    )


def _keep_server_owned(sess: Session, db: Any, o: Order, old_sd: dict, form: PutForm, caller: PutCaller) -> None:
    """화면이 바꾸면 안 되는 값을 옛 문서에서 되살리고, 금액은 서버가 다시 셈한다."""
    structured_data = form.structured_data
    if not structured_data.get('workflow'):
        structured_data['workflow'] = {}
    if not structured_data.get('flags'):
        structured_data['flags'] = {}
    normalize_happy_call(structured_data['flags'])
    if not form.factory2_editable:
        restore_locked_factory2(old_sd, structured_data)
    if not structured_data.get('assignments'):
        structured_data['assignments'] = {}
    preserve_operational_structured_state(old_sd, structured_data)
    preserve_or_normalize_construction_workers(
        old_sd, structured_data, actor=read_actor_name(db, caller.user_id, caller.username))
    normalize_manager_party(structured_data)
    project_structured_form(old_sd, structured_data)
    # 결제 확인 칸은 결제 확인 주소만 바꾼다. AS 기준 일정은 이 사람이 읽을 수 있는 주문에만 잇는다.
    put_user = caller.user
    guard_payment_confirmation(
        old_sd, structured_data,
        draft=is_erp_order_draft(o) or is_erp_draft_structured_data(old_sd), user=put_user,
        actor_name=str(getattr(put_user, 'name', None) or caller.username or 'SYSTEM'),
        now_iso=now_utc_naive().isoformat(),
    )
    guard_schedule_link_ref(sess, old_sd, structured_data, put_user)


def _raise_change_alerts(
    sess: Session, o: Order, old_sd: dict, structured_data: dict, old_flat_values: dict,
    caller: PutCaller, notes: SaveNotes,
) -> None:
    """도면 · 생산 쪽에 알릴 바뀜이 있으면 알림 줄을 만든다. 내보내는 것은 커밋 뒤다."""
    notes.drawing_notif, notes.drawing_notif_created = emit_drawing_order_change_if_needed(
        sess,
        o,
        old_sd,
        structured_data,
        old_notes=old_flat_values['notes'],
        new_notes=getattr(o, 'notes', None),
        old_is_regional=old_flat_values['is_regional'],
        new_is_regional=getattr(o, 'is_regional', None),
        old_construction_type=old_flat_values['construction_type'],
        new_construction_type=getattr(o, 'construction_type', None),
        session_user_id=caller.user_id,
        session_username=caller.username,
    )
    notes.prod_notif, notes.prod_notif_created = emit_production_change_if_needed(
        sess, o, old_sd, structured_data,
        session_user_id=caller.user_id, session_username=caller.username,
    )


def _settle_items(old_sd: dict, audit_old_sd: dict, structured_data: dict) -> None:
    """품목마다 서버가 지키는 값을 맞춘다. 품목 번호를 먼저 채워야 짝이 맞고, 비교는 이 뒤에 한다."""
    # 화면이 품목 번호를 빠뜨려도 자리로 물려받게 해, 저장 한 번이 모든 품목을 새로 만든 것으로 남지 않게 한다.
    ensure_item_uids(audit_old_sd, structured_data)
    # 품목 취소 · 견적 수정 표시는 화면이 몰라 빠뜨린 것을 되살린다.
    preserve_item_cancel_state(old_sd, structured_data)
    # 확정한 뒤에 제품 줄을 화면에서 지우면 거절한다.
    guard_confirmed_item_removal(old_sd, structured_data)
    # 품목의 '도면 없음'은 도면을 확정한 뒤에는 옛 값을 지킨다.
    keep_item_no_drawing(old_sd, structured_data)
    # 제품마다 시공자를 나눈 주문은 품목이 늘거나 줄면 시공자 칸도 맞춘다.
    normalize_item_workers(structured_data)
    # 지운 제품은 보류 목록에서도 뺀다.
    drop_gone_items(structured_data)
