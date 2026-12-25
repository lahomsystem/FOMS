"""주문 문서를 통째로 저장하는 주소."""

import copy
import datetime
import hashlib
import json
import time
from typing import Any, List, Mapping, Optional

from flask import g, jsonify, request, session
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_save.queries.save_events import _actor_name
from foms.areas.order_save.schemas.save import STRUCTURED_PUT_POLICY_ID, logger
from foms.areas.order_save.service.flat_columns import (
    _ISO_DATE_RE,
    _denied_flag_paths,
    _flat_flag_changes,
    _normalize_happy_call,
    _restore_locked_factory2,
)
from foms.areas.order_save.service.form_projection import project_structured_form
from foms.areas.order_save.service.item_removal_guard import guard_confirmed_item_removal
from foms.areas.order_save.service.preserve import (
    _missing_required_structured_fields,
    _preserve_operational_structured_state,
    _preserve_or_normalize_construction_workers,
    _should_auto_advance_to_measure,
    _should_auto_regress_to_received,
    _structured_measurement_date,
)
from foms.areas.order_save.service.put_guards import guard_payment_confirmation, guard_schedule_link_ref
from foms.areas.order_save.service.save_events import (
    _apply_structured_side_effects,
    _diff_detail,
    _emit_drawing_order_change_if_needed,
    _emit_production_change_if_needed,
    _finalize_draft_state,
    _new_change_set_id,
    _record_structured_events,
    _save_note,
    _sync_identity_flat_columns,
)
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import get_db
from foms.areas.order_save.routes.if_match import if_match_enforced
from foms.services.audit_message_display import describe_order_action
from foms.services.audit_writer import record_access_denied
from foms.services.common.dashboard_cache import (
    invalidate_dashboard_families_for_order_save,
    order_dashboard_cache_axes,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_order_flags import is_erp_draft_structured_data, is_erp_order_draft
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.geocode_helpers import extract_address_from_structured_data
from foms.services.integrations.naver_commerce.auto_assign import auto_assign_sales_owner_from_manager
from foms.services.jobs.queue import enqueue_geocode_order_address
from foms.services.kakao_alimtalk import maybe_send_measure_alimtalk
from foms.services.notifications.drawing_order_change import finalize_drawing_order_change_alert
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.notifications.production_change import finalize_production_change_alert
from foms.services.order_geocode import reset_order_geocode_on_address_change
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.change_reason import is_reason_required
from foms.services.orders.construction_type import normalize_regional_construction_type
from foms.services.orders.drawing_confirm_partial import preserve_item_cancel_state
from foms.services.orders.item_no_drawing import keep_item_no_drawing
from foms.services.orders.manager_names import normalize_manager_party
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.order_flag_permissions import can_toggle_factory2_flag, can_toggle_order_flags
from foms.services.orders.revision import (
    PreconditionRequiredError,
    RevisionConflictError,
    RevisionError,
    execute_order_mutation,
)
from foms.services.orders.structured_diff import DiffResult, diff_structured
from foms.services.orders.structured_item_uid import ensure_item_uids
from foms.services.shipment.item_workers import normalize_item_workers, order_names
from models import Order


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_put_order_structured(order_id):
    """구조화 데이터 저장(전사 공용).

    DATA-01: 저장은 REV-00 :func:`execute_order_mutation` 을 경유해 If-Match
    (mutation_version) 낙관 잠금 · ``FOR UPDATE`` 직렬화 · version bump · idempotency
    receipt 를 **한 transaction** 에 원자화한다(stale tab · PG race 방어). 폼 payload 는
    :func:`project_structured_form`(partial allowlist · provenance lock · server pricing)
    으로 정본화한다 — 클라이언트가 보낸 ``totals`` 및 provenance(raw/schema/confidence)는
    신뢰하지 않는다.

    optional 헤더: ``If-Match``(현재 mutation_version) · ``Idempotency-Key``(재요청 replay).
    """
    start_time = time.perf_counter()
    db = get_db()
    try:
        order = db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()
        query_time = (time.perf_counter() - start_time) * 1000
        logger.info(f"save latency - query_order: {query_time:.1f}ms")

        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        payload = request.get_json(silent=True) or {}
        structured_data = payload.get('structured_data')
        raw_order_text = payload.get('raw_order_text')
        schema_version = payload.get('structured_schema_version', 1)
        confidence = payload.get('structured_confidence')
        received_date = payload.get('received_date')
        received_time = payload.get('received_time')
        notes = payload.get('notes')
        is_self_measurement = payload.get('is_self_measurement')
        is_regional = payload.get('is_regional')
        construction_type = payload.get('construction_type')
        # 협력사 지방주문 상차일(키가 없으면 그대로 둔다 — 화면은 협력사일 때만 싣는다).
        # 빈 글은 지우기다. 지방 대시보드 상차 예정일과 같은 컬럼이라 두 화면이 한 값을 본다.
        shipping_scheduled_date = payload.get('shipping_scheduled_date')
        if shipping_scheduled_date is not None:
            shipping_scheduled_date = str(shipping_scheduled_date).strip()
            if shipping_scheduled_date and not _ISO_DATE_RE.match(shipping_scheduled_date):
                return jsonify({'success': False, 'message': '상차일 형식이 올바르지 않습니다(YYYY-MM-DD).'}), 400
        # ORDER-FLAG-01: 라홈시스템 계약·지방주문은 CS(라홈팀/하우드팀)·관리자만 바꾼다.
        # 거부(403)가 아니라 **무시**다 — 이 PUT 은 저장 버튼 말고도 견적 미리보기·알림톡
        # 발송이 함께 태우므로, 403 으로 만들면 무권한 사용자의 정상 저장 전체가 막힌다.
        # 지방주문 구분(construction_type)은 체크박스와 한 몸이라 함께 잠근다 — 여기만
        # 열어두면 is_regional 을 떨어뜨린 뒤 아래 검증이 400 을 낸다.
        # 라홈시스템은 영업도 바꿀 수 있어 판정을 따로 둔다(2026-10-01).
        flags_editable = can_toggle_order_flags(getattr(g, 'current_user', None))
        factory2_editable = can_toggle_factory2_flag(getattr(g, 'current_user', None))
        if not flags_editable or not factory2_editable:
            denied_flag_paths = _denied_flag_paths(
                order,
                payload,
                regional_locked=not flags_editable,
                factory2_locked=not factory2_editable,
            )
            if not flags_editable:
                is_regional = None
                construction_type = None
            if denied_flag_paths:
                record_access_denied(
                    f"권한 없는 주문 플래그 변경 시도(주문 {order_id}): {', '.join(denied_flag_paths)}",
                    user_id=session.get('user_id'),
                    ip=request.remote_addr,
                    endpoint=request.endpoint,
                    action='order-flag:ORDER_FLAG_FORBIDDEN',
                    structured_action='ACCESS_DENIED',
                    detail={
                        'endpoint': request.endpoint,
                        'reason': 'ORDER_FLAG_FORBIDDEN',
                        'order_id': int(order_id),
                        'paths': denied_flag_paths,
                    },
                )
        now = datetime.datetime.now()
        # 폼이 고른 단계. _pin_form_stage_to_server 가 곧 서버값으로 덮으므로 여기서 보관한다
        # (실측일 없는 지방주문/자가실측의 실측 단계 이동 판정에만 쓰인다).
        _wf_in = (structured_data or {}).get('workflow') if isinstance(structured_data, dict) else None
        requested_stage = str((_wf_in or {}).get('stage') or '').strip() if isinstance(_wf_in, dict) else ''
        had_measurement_date = bool(_structured_measurement_date(
            order.structured_data if isinstance(order.structured_data, dict) else {}
        ))

        if structured_data is not None and not isinstance(structured_data, dict):
            return jsonify({'success': False, 'message': 'structured_data는 JSON 객체여야 합니다.'}), 400
        # 요청 검증(락 전, 400 경로): 필수값 누락은 write 전에 거부한다.
        if structured_data is not None:
            _missing = _missing_required_structured_fields(structured_data)
            if _missing:
                logger.warning(f"[ERP_ORDER] 필수값 누락 저장 차단 order_id={order_id}: {_missing}")
                return jsonify({
                    'success': False,
                    'message': f"필수 항목을 입력해주세요: {', '.join(_missing)}"
                }), 400

        # 지방주문/시공구분 검증(락 전, 400 경로): 원본과 동일 semantics — 검증 실패 시 DB 무접근.
        # 적용 지시는 regional_set 으로 캡처해 락 안에서 setattr 한다.
        #   None            → 미변경
        #   (bool, ct|None) → is_regional·construction_type 동시 설정
        #   ('__ct_only__', ct|None) → construction_type 만 설정
        regional_set: Optional[tuple] = None
        if is_regional is not None:
            is_regional_flag = bool(is_regional)
            normalized_construction_type = normalize_regional_construction_type(construction_type)
            if str(construction_type or '').strip() and not normalized_construction_type:
                return jsonify({
                    'success': False,
                    'message': '지방주문 구분은 하우드 또는 협력사만 가능합니다.',
                }), 400
            if is_regional_flag and not normalized_construction_type:
                return jsonify({
                    'success': False,
                    'message': '지방주문 구분(하우드/협력사)을 선택해주세요.',
                }), 400
            regional_set = (is_regional_flag, normalized_construction_type if is_regional_flag else None)
        elif construction_type is not None:
            normalized_construction_type = normalize_regional_construction_type(construction_type)
            if str(construction_type or '').strip() and not normalized_construction_type:
                return jsonify({
                    'success': False,
                    'message': '지방주문 구분은 하우드 또는 협력사만 가능합니다.',
                }), 400
            if not getattr(order, 'is_regional', False) and normalized_construction_type:
                return jsonify({
                    'success': False,
                    'message': '비지방 주문에는 지방주문 구분을 저장할 수 없습니다.',
                }), 400
            if getattr(order, 'is_regional', False) and not normalized_construction_type:
                return jsonify({
                    'success': False,
                    'message': '지방주문 구분(하우드/협력사)을 선택해주세요.',
                }), 400
            regional_set = ('__ct_only__', normalized_construction_type or None)

        # optional If-Match(mutation_version) 낙관 잠금 — 형식 오류는 삼키지 않고 400.
        if_match_raw = (request.headers.get('If-Match') or '').strip().strip('"')
        expected_versions: Optional[Mapping[int, int]] = None
        if if_match_raw:
            try:
                expected_versions = {order_id: int(if_match_raw)}
            except ValueError:
                return jsonify({'success': False, 'message': 'If-Match 형식이 올바르지 않습니다.'}), 400
        else:
            # 스위치를 켜기 전에 "막힐 저장이 있는지" 세려는 기록(본문 · 개인 정보는 싣지 않는다).
            logger.info(
                "[IF-MATCH-MISSING] order=%s user=%s ua=%s",
                order_id, session.get('user_id'), (request.headers.get('User-Agent') or '')[:60],
            )
        idempotency_key = (request.headers.get('Idempotency-Key') or '').strip() or None

        actor_user_id = session.get('user_id')
        scope_hash = hashlib.sha256(f"{STRUCTURED_PUT_POLICY_ID}:{order_id}".encode()).hexdigest()
        request_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode()
        ).hexdigest()

        # mutation 안에서 채워 커밋 후 사용할 값(캐시 무효화·알림 finalize·geocode enqueue).
        captured: dict = {
            'draft_cleared': False,
            'address_changed': False,
            # ORDER-DIFF-00: 감사용 변경 비교는 락 안에서만 만들 수 있다(저장 후엔 이전값이 없다).
            'diff': None,
            # ORDER-FLAG-01: structured 밖(평면 컬럼) 변경 — diff 와 같은 change_set 에 실린다.
            'flat_changes': [],
            'drawing_notif': None,
            'drawing_notif_created': False,
            'prod_notif': None,
            'prod_notif_created': False,
            # P1-2: 저장 전 캐시 축 스냅샷. replay(같은 키 재요청)면 _mutate 가 안 돌아 None → broad.
            'cache_axes_before': None,
            # 시공자 칸(저장 전 · 뒤 이름) — 커밋 뒤 새로 넣은 기사님에게만 배정 푸시. replay 면 None 이라 안 보낸다.
            'installer_names': None,
        }

        def _mutate(sess: Session, orders: List[Order]) -> Mapping[int, List[str]]:
            """FOR UPDATE 락 아래에서 폼 저장 전체(컬럼·structured projection·side-effect)."""
            o = orders[0]
            # P1-2: 대시보드 캐시 무효화 범위 판정용 저장 전 스냅샷(잠근 행, 수정 전).
            captured['cache_axes_before'] = order_dashboard_cache_axes(o)
            _sd_raw: Any = o.structured_data
            old_sd = _sd_raw if isinstance(_sd_raw, dict) else {}
            # ORDER-DIFF-00: 아래 보존/projection 단계가 old_sd 를 참조하며 값을 옮기므로,
            # 감사 비교 기준은 그 전에 떠 둔 사본이어야 한다(비교가 자기 자신과의 비교가 되면 안 된다).
            audit_old_sd = copy.deepcopy(old_sd)
            old_notes = getattr(o, 'notes', None)
            old_is_regional = getattr(o, 'is_regional', None)
            old_construction_type = getattr(o, 'construction_type', None)
            # AUDIT-GAP-01: 평면 컬럼 원장 비교의 기준값 — 아래 setattr 보다 **먼저** 떠야 한다.
            old_flat_values: dict[str, Any] = {
                'is_regional': old_is_regional,
                'construction_type': old_construction_type,
                'is_self_measurement': getattr(o, 'is_self_measurement', None),
                'received_date': getattr(o, 'received_date', None),
                'received_time': getattr(o, 'received_time', None),
                'notes': old_notes,
                'shipping_scheduled_date': getattr(o, 'shipping_scheduled_date', None),
            }

            # provenance(raw_order_text): 폼의 빈 문자열이 원본 파싱 텍스트를 지우지 못하게 한다.
            # 실제 내용이 있고 기존이 비어 있을 때만 설정(client overwrite 금지 — DATA-01).
            if raw_order_text is not None and str(raw_order_text).strip():
                if not (getattr(o, 'raw_order_text', None) or '').strip():
                    setattr(o, 'raw_order_text', raw_order_text)
            if is_self_measurement is not None:
                setattr(o, 'is_self_measurement', bool(is_self_measurement))
            if regional_set is not None:
                _flag, _ct = regional_set
                if _flag == '__ct_only__':
                    setattr(o, 'construction_type', _ct)
                else:
                    setattr(o, 'is_regional', _flag)
                    setattr(o, 'construction_type', _ct)
            if received_date is not None and isinstance(received_date, str) and received_date.strip():
                setattr(o, 'received_date', received_date.strip())
            if received_time is not None and isinstance(received_time, str):
                setattr(o, 'received_time', received_time.strip() or None)
            if notes is not None:
                setattr(o, 'notes', (notes if isinstance(notes, str) else str(notes or '')) or None)
            if shipping_scheduled_date is not None:
                setattr(o, 'shipping_scheduled_date', shipping_scheduled_date or None)

            if structured_data is not None:
                if not structured_data.get('workflow'):
                    structured_data['workflow'] = {}
                if not structured_data.get('flags'):
                    structured_data['flags'] = {}
                _normalize_happy_call(structured_data['flags'])
                if not factory2_editable:
                    _restore_locked_factory2(old_sd, structured_data)
                if not structured_data.get('assignments'):
                    structured_data['assignments'] = {}
                _preserve_operational_structured_state(old_sd, structured_data)
                _preserve_or_normalize_construction_workers(old_sd, structured_data, actor=_actor_name(db, session.get('user_id'), session.get('username')))
                normalize_manager_party(structured_data)
                # DATA-01 정본 projection: partial allowlist · provenance lock · server pricing.
                project_structured_form(old_sd, structured_data)
                # T18 R4 · R1: 결제 확인 칸은 결제 확인 API 소유(첫 등록만 누가 · 언제를 서버가 찍어 받는다),
                # AS 기준 일정 링크는 지금 사용자가 읽을 수 있는 주문만(structured_put_guards).
                put_user = getattr(g, 'current_user', None)
                guard_payment_confirmation(
                    old_sd, structured_data,
                    draft=is_erp_order_draft(o) or is_erp_draft_structured_data(old_sd), user=put_user,
                    actor_name=str(getattr(put_user, 'name', None) or session.get('username') or 'SYSTEM'),
                    now_iso=now_utc_naive().isoformat(),
                )
                guard_schedule_link_ref(sess, old_sd, structured_data, put_user)

                # STATE-FORM-01: 폼 저장은 단계를 바꾸지 않는다. workflow.stage 는
                # _pin_form_stage_to_server 가 이미 서버값으로 고정했고, 단계 전이는
                # 명시적 stage-override(STATE-CORE transition) 경로 전용이다.
                # 실측일 지정 자동 전진·실측일 삭제 자동 복귀도 여기서 쓰지 않고,
                # 커밋 뒤 canonical 엔진이 맡는다.

                t0 = time.perf_counter()
                _record_structured_events(sess, o, old_sd, structured_data, session.get('user_id'))
                _apply_structured_side_effects(sess, o.id, structured_data)
                side_effect_time = (time.perf_counter() - t0) * 1000
                logger.info(f"save latency - side_effects: {side_effect_time:.1f}ms")

                captured['draft_cleared'] = _finalize_draft_state(o, structured_data, now, old_sd)

                drawing_notif, drawing_notif_created = _emit_drawing_order_change_if_needed(
                    sess,
                    o,
                    old_sd,
                    structured_data,
                    old_notes=old_notes,
                    new_notes=getattr(o, 'notes', None),
                    old_is_regional=old_is_regional,
                    new_is_regional=getattr(o, 'is_regional', None),
                    old_construction_type=old_construction_type,
                    new_construction_type=getattr(o, 'construction_type', None),
                    session_user_id=session.get('user_id'),
                    session_username=session.get('username'),
                )
                prod_notif, prod_notif_created = _emit_production_change_if_needed(
                    sess, o, old_sd, structured_data,
                    session_user_id=session.get('user_id'), session_username=session.get('username'),
                )
                captured['drawing_notif'] = drawing_notif
                captured['drawing_notif_created'] = drawing_notif_created
                captured['prod_notif'] = prod_notif
                captured['prod_notif_created'] = prod_notif_created

                # ORDER-DIFF-00: 보존·projection 까지 끝난 최종본과 비교해야 실제로 저장된
                # 변경만 남는다(중간 상태로 비교하면 서버가 되돌린 값까지 변경으로 찍힌다).
                # ORDER-ITEM-UID: 품목 식별자를 **비교 직전에** 보장한다. 클라이언트가 uid 를
                # 빠뜨렸어도 위치로 물려받으므로 저장 한 번이 "전 품목 재생성"으로 기록되지 않는다.
                ensure_item_uids(audit_old_sd, structured_data)
                # DRAWING-PARTIAL-CONFIRM: 품목 취소·견적 수정 표시는 서버 소유 — 폼이 몰라서
                # 빠뜨린 것을 uid 로 되살린다(uid 보장 뒤여야 짝이 맞는다).
                preserve_item_cancel_state(old_sd, structured_data)
                # 확정 뒤 제품 줄을 폼으로 지우면 거부(422) — 빼기는 '확정 뒤 제품 취소'만(2026-12-04).
                guard_confirmed_item_removal(old_sd, structured_data)
                # 품목 "도면 없음": 도면 확정 뒤에는 폼이 뭘 보내든 옛 값, 키를 모르는 입력 길은 옛 값 유지(uid 보장 뒤 · 비교 앞).
                keep_item_no_drawing(old_sd, structured_data)
                # 제품별 시공자(설계서 2026-12-04-per-item-installer §5.4 · §5.5): 나눈 주문에서 품목이 바뀌었으면(추가 · 삭제)
                # 품목 칸을 맞춘다 — 더한 품목은 빈 칸(§2.3-7), 지운 품목은 빠지고 합친 목록을 다시 만든다. uid 보장 뒤 · 비교 앞.
                normalize_item_workers(structured_data)

                # ORDER-DIFF-01: 상한 없이 계산한다 — 원장에는 전량, 화면 detail 에만 상한.
                captured['diff'] = diff_structured(audit_old_sd, structured_data, max_changes=-1)

                captured['installer_names'] = (order_names(old_sd), order_names(structured_data))
                o.structured_data = copy.deepcopy(structured_data)
                flag_modified(o, 'structured_data')
                sync_erp_flat_columns(o, structured_data)
                # 신원 컬럼(customer_name·phone)은 sync_erp_flat_columns 의 계약 밖이라
                # 여기서 따로 맞춘다. 안 맞추면 이 경로의 저장만 flat 을 옛 값으로 남긴다.
                _sync_identity_flat_columns(o, structured_data)

                # 수집 주문 담당자 자동 배정: 보류함이 owner 인 채로 주문담당자만 적히면
                # 취소 알림이 담당자에게 안 간다(claim_watch 는 SALES owner 로 보낸다).
                # 이미 락 안이라 REV-00 mutation 을 새로 열지 않는 in-tx 경로를 쓴다.
                auto_assign_sales_owner_from_manager(
                    sess, order_id=o.id, structured_data=structured_data,
                    actor_user_id=actor_user_id,
                )

            # provenance(schema/confidence 컬럼): 기존 값이 있으면 클라이언트 값으로 덮지 않는다.
            if getattr(o, 'structured_schema_version', None) is None:
                setattr(o, 'structured_schema_version', int(schema_version) if schema_version else 1)
            if not getattr(o, 'structured_confidence', None):
                setattr(
                    o,
                    'structured_confidence',
                    confidence or (structured_data.get('confidence') if isinstance(structured_data, dict) else None),
                )
            setattr(o, 'structured_updated_at', now)

            # ERP structured 저장은 자동 ChannelTalk 푸시하지 않는다(수동 푸쉬만).
            if structured_data is not None:
                old_addr = (extract_address_from_structured_data(old_sd) or '').strip()
                new_addr = (extract_address_from_structured_data(structured_data) or '').strip()
                if old_addr != new_addr:
                    captured['address_changed'] = True
                    reset_order_geocode_on_address_change(o, new_addr)

            # ORDER-FLAG-01 · AUDIT-GAP-01: 평면 컬럼 변경도 같은 change_set 에 싣는다 —
            # structured 밖이라 diff_structured 가 못 본다. structured_data 가 없는 요청에서도
            # 남긴다(접수일·접수시간·주문비고만 고치는 저장이 실제로 있다).
            captured['flat_changes'] = _flat_flag_changes(o, old_flat_values)

            return {o.id: [f"ORDER_DETAIL:{o.id}", "ORDERS_INDEX"]}

        try:
            outcome = execute_order_mutation(
                db,
                actor_user_id=actor_user_id,
                policy_id=STRUCTURED_PUT_POLICY_ID,
                order_ids=[order_id],
                expected_versions=expected_versions,
                require_if_match=if_match_enforced(),
                idempotency_key=idempotency_key,
                scope_hash=scope_hash,
                request_hash=request_hash,
                mutation=_mutate,
            )
            put_context = order_audit_context(order)
            put_diff = captured['diff'] or DiffResult([], 0, 0)
            # ORDER-FLAG-01: 지방주문·시공구분은 평면 컬럼이라 structured diff 밖에 있다.
            # 같은 change_set 에 합쳐 원장·감사 detail·저장 요약이 한 벌로 보이게 한다.
            put_flat_changes = captured.get('flat_changes') or []
            if put_flat_changes:
                put_diff = DiffResult(
                    list(put_diff.changes) + list(put_flat_changes),
                    put_diff.total + len(put_flat_changes),
                    put_diff.truncated,
                )
            put_change_set = _new_change_set_id()
            # ORDER-REASON-00: 금액·일정·단계가 바뀐 저장이면 화면이 저장 성공 뒤에 사유를
            # 묻는다. 판정은 여기(서버)에만 있고, 응답으로 내려보낸다.
            put_reason_required = is_reason_required(
                put_diff.changes,
                stage=((structured_data.get('workflow') or {}).get('stage')
                       if isinstance(structured_data, dict) else None),
            )
            # 원장 행은 저장과 같은 트랜잭션에 실린다(아래 db.commit() 이 함께 커밋한다).
            record_field_changes(
                db, put_diff.changes,
                order_id=int(order_id),
                actor_user_id=actor_user_id,
                change_set_id=put_change_set,
            )
            log_access(
                describe_order_action(order_id=order_id, action='ORDER_STRUCTURED_SAVED',
                                      note=_save_note('전체 저장', put_diff), **put_context),
                actor_user_id,
                auto_commit=False,
                action='ORDER_STRUCTURED_SAVED', target_type='order', target_id=int(order_id),
                detail={
                    'mode': 'full',
                    **_diff_detail(put_diff, put_change_set, put_reason_required),
                    **put_context,
                },
            )
            db.commit()
        except RevisionConflictError as conflict:
            # 동시편집 충돌은 정상 운영 흐름이므로 exception 이 아니라 info 로 남긴다.
            # 클라이언트는 409 + current.mutation_version 으로 덮어쓰기 여부를 사용자에게 묻는다.
            db.rollback()
            logger.info(
                "[ERP_ORDER] structured PUT version conflict: order=%s expected=%s current=%s",
                order_id, expected_versions, conflict.current_versions,
            )
            return jsonify({
                'success': False,
                'error': 'VERSION_CONFLICT',
                # STATE-FORM 기존 계약(code) 유지 — error/current 는 추가 필드다.
                'code': conflict.error_code,
                'message': '다른 사용자가 이 주문을 먼저 수정했습니다.',
                'current': {'mutation_version': conflict.current_versions.get(order_id)},
                'data': {'mutation_version': conflict.current_versions.get(order_id)},
            }), 409
        except PreconditionRequiredError as precondition:
            db.rollback()
            logger.warning("[ERP_ORDER] structured PUT If-Match 누락: %s", precondition)
            latest_version = db.query(Order.mutation_version).filter(Order.id == order_id).scalar()
            return jsonify({
                'success': False,
                'error': 'IF_MATCH_REQUIRED',
                'code': precondition.error_code,
                'message': '최신 주문 상태를 다시 불러온 뒤 저장해주세요.',
                'current': {'mutation_version': latest_version},
                'data': {'mutation_version': latest_version},
            }), 428
        except RevisionError as rev:
            db.rollback()
            return jsonify(
                {'success': False, 'message': str(rev), 'code': rev.error_code}
            ), rev.status_code

        # 실측일 지정 → MEASURE 전진, 실측일 삭제 → RECEIVED 복귀.
        # 폼 트랜잭션 밖에서 별도 전이로 수행해야 STAGE_CHANGED·outbox·receipt 가 다른
        # 전이와 같은 경로로 남는다. 전이 실패는 폼 저장을 되돌리지 않는다(저장은 이미 성공).
        auto_stage_error = None
        auto_target = None
        if _should_auto_advance_to_measure(order, requested_stage):
            auto_target = 'MEASURE'
            auto_body = {'auto': 'MEASUREMENT_DATE_SET', 'order_id': order_id}
        elif _should_auto_regress_to_received(order, had_measurement_date):
            auto_target = 'RECEIVED'
            auto_body = {'auto': 'MEASUREMENT_DATE_CLEARED', 'order_id': order_id}
        if auto_target is not None:
            from foms.api.orders.status import apply_canonical_main_stage

            auto_stage_error = apply_canonical_main_stage(
                db,
                order,
                auto_target,
                actor_user_id=actor_user_id,
                body=auto_body,
                idempotency_key=None,
            )
            if auto_stage_error is None:
                db.commit()
            else:
                logger.warning(
                    "[ERP_ORDER] 실측일 자동 단계 이동 실패: order=%s to=%s status=%s",
                    order_id, auto_target, auto_stage_error[1],
                )

        # P1-2: 폼 저장은 단계를 바꾸지 않는다(STATE-FORM-01 — 실측일 자동 전진·복귀는 위의 별도
        # 전이가 MUT-CACHE-01 리스너로 비운다). 그래서 7 family 를 다 비우던 broad 대신, 이 주문의
        # 바뀐 값이 실제로 담길 수 있는 family 만 비운다(단계 family + 날짜 창 + 숫자판 단계 범위 +
        # 검색/담당 필드, 판정 dashboard_cache.dashboard_families_for_order_save). 저장 전
        # 스냅샷이 없으면(replay) broad 다.
        invalidate_dashboard_families_for_order_save(
            captured['cache_axes_before'], order_dashboard_cache_axes(order)
        )
        finalize_drawing_order_change_alert(
            db, captured['drawing_notif'], created_new=captured['drawing_notif_created']
        )
        try:
            finalize_production_change_alert(
                db, captured['prod_notif'], created_new=captured['prod_notif_created']
            )
        except Exception as e:
            logger.warning("[ERP_ORDER] production change finalize failed: %s", e, exc_info=True)
        commit_time = (time.perf_counter() - start_time) * 1000
        logger.info(f"save latency - main_commit: {commit_time:.1f}ms")

        if captured['address_changed']:
            enqueue_geocode_order_address(order_id)

        # 주문 화면 시공자 칸에 새로 넣은 시공팀 기사님에게 배정 알림(설계서 2026-12-17 §2 — 커밋 뒤, 실패해도 저장은 그대로).
        if captured['installer_names']:
            notify_installer_assigned(db, order, added_names(*captured['installer_names']), actor_user_id=actor_user_id)

        # 실측 예약 알림톡 자동 발송 — 커밋 성공 이후에만. 자격 판정·멱등은 서비스가
        # 담당하고 내부에서 모든 예외를 흡수한다(저장 트랜잭션 비차단 계약).
        maybe_send_measure_alimtalk(order_id)

        total_time = (time.perf_counter() - start_time) * 1000
        logger.info(f"save latency - TOTAL: {total_time:.1f}ms")
        _resources = outcome.body.get('resources') or [{}]
        # 자동 단계전진이 붙었으면 version 이 한 번 더 올라간다 — 폼 저장 시점 값을 돌려주면
        # 다음 저장이 무조건 409(stale If-Match)가 된다. 실제 최종 version 을 돌려준다.
        final_version = _resources[0].get('resulting_version')
        if auto_stage_error is None and getattr(order, 'mutation_version', None) is not None:
            final_version = order.mutation_version
        resp = jsonify({
            'success': True,
            'draft_cleared': captured['draft_cleared'],
            'mutation_receipt': outcome.read_receipt_id,
            'mutation_version': final_version,
            # ORDER-REASON-00: 저장은 이미 성공했다. 화면은 이 두 값으로 사유를 붙인다.
            'change_reason_required': put_reason_required,
            'change_set': put_change_set,
        })
        for header, value in outcome.headers.items():
            resp.headers[header] = value
        return resp
    except Exception as e:
        db.rollback()
        logger.exception("[ERP_ORDER] structured PUT 오류: %s", e)
        return jsonify({'success': False, 'message': str(e)}), 500
