"""임시 저장을 만들고 저절로 저장하고 버리는 주소."""

import copy
import datetime

from flask import jsonify, request
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_save.queries.draft_session import _create_session_draft
from foms.areas.order_save.schemas.save import ERP_DRAFT_EVENT_VIA, ORDER_DRAFT_DISCARDED_EVENT, logger
from foms.areas.order_save.service.draft_cookie import current_draft_id, forget_draft, use_draft
from foms.areas.order_save.service.draft_session import (
    _apply_autosave_columns,
    _coerce_draft_order_id,
    _coerce_draft_token,
    _find_draft_to_offer,
    _find_existing_draft_by_token,
    _lock_draft_token_if_supported,
    _lock_my_draft,
    _resolve_draft_for_autosave,
    _resolve_session_draft,
    _structured_has_meaningful_content,
)
from foms.areas.order_save.service.save_events import _emit_draft_created_event, _event_actor_user_id
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.platform.db_lock_timeout import SAVE_FAILED_MESSAGE, is_lock_wait_timeout, lock_wait_timeout_payload
from foms.services.datetime_kst import now_kst, now_utc_naive
from foms.services.erp_order_flags import is_erp_order_draft
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.order_draft_service import format_updated_at
from foms.services.orders.drawing_factory import strip_client_factory_state
from foms.services.orders.estimate_defaults import (
    ERP_DRAFT_PLACEHOLDER_CUSTOMER,
    ERP_DRAFT_PLACEHOLDER_PHONE,
    ERP_DRAFT_PLACEHOLDER_PRODUCT,
)
from foms.services.shipment.packing_factory import strip_client_packing_state
from foms.web.auth import role_required
from models import Order, OrderEvent


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_erp_create_draft():
    """ERP '새 주문' 화면용 draft 주문 생성. order_id를 먼저 확보."""
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        draft_token = _coerce_draft_token(
            payload.get('draft_token') or request.headers.get('X-ERP-Draft-Token')
        )
        _lock_draft_token_if_supported(db, draft_token)

        order = _resolve_session_draft(db, draft_token, _coerce_draft_order_id(payload.get('order_id')))
        if order:
            return jsonify({
                'success': True, 'order_id': order.id, 'reused': True,
                'mutation_version': getattr(order, 'mutation_version', None),
            })

        now = now_kst()
        today = now.strftime('%Y-%m-%d')
        time_str = now.strftime('%H:%M')
        structured = {
            'workflow': {'stage': 'RECEIVED', 'stage_updated_at': now_utc_naive().isoformat()},
            'flags': {'urgent': False},
            'assignments': {},
            'schedule': {},
            'meta': {'draft': True, 'created_via': 'ADD_ORDER'},
        }
        if draft_token:
            structured['meta']['draft_token'] = draft_token

        order = Order(
            received_date=today,
            received_time=time_str,
            customer_name=ERP_DRAFT_PLACEHOLDER_CUSTOMER,
            phone=ERP_DRAFT_PLACEHOLDER_PHONE,
            address='-',
            product=ERP_DRAFT_PLACEHOLDER_PRODUCT,
            options=None,
            notes=None,
            status='DRAFT',
            is_erp_order=True,
            raw_order_text='',
            structured_data=structured,
            structured_schema_version=1,
            structured_confidence=None,
            structured_updated_at=now,
        )
        db.add(order)
        db.flush()
        sync_erp_flat_columns(order, structured)
        # draft 생성 감사(ORDER_DRAFT_CREATED): 같은 트랜잭션 동승 — 생성이 롤백되면 함께 사라진다.
        _emit_draft_created_event(db, order.id, structured['meta']['created_via'])
        db.commit()
        # P1-2: 초안(status=DRAFT·meta.draft)은 어느 대시보드에도 없다 — 7 family 기준 쿼리가
        # 모두 Order.active_filter/dashboard_active_filter 로 초안을 뺀다. 그래서 생성만으로는
        # 비울 캐시가 없다. 탭에 나타나는 순간은 초안 승격이고, 그 무효화는 승격 경로 몫이다.
        db.refresh(order)

        use_draft(order.id)
        return jsonify({
            'success': True, 'order_id': order.id, 'reused': False,
            'mutation_version': getattr(order, 'mutation_version', None),
        })
    except Exception as e:
        try:
            db.rollback()
        except Exception as rb_err:
            logger.warning("draft create: rollback failed: %s", rb_err, exc_info=True)
        if is_lock_wait_timeout(e):
            logger.warning("[ERP_ORDER] draft create lock wait timeout: %s", e, exc_info=True)
            return jsonify(lock_wait_timeout_payload()), 503
        logger.exception("[ERP_ORDER] draft create error")
        return jsonify({'success': False, 'message': SAVE_FAILED_MESSAGE}), 500


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_erp_draft_autosave():
    """ERP '새 주문' 자동저장. 부분 입력을 draft에 보존하되 승격하지 않는다.

    PUT /orders/<id>/structured(=명시 저장/승격 경로)와 달리 필수값 검증,
    단계 전환, 이벤트 기록, side-effect, geocode를 일절 수행하지 않는다.
    meta.draft=True를 강제 유지해 대시보드에 노출되지 않게 한다.

    Body: {draft_token, order_id, structured_data, received_date, received_time, notes,
           is_self_measurement, is_regional, construction_type}
    Returns: {success, order_id|null, updated_at}
        order_id=null은 "내용이 미약해 서버 draft 미생성(로컬만 저장)" 신호.
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        draft_token = _coerce_draft_token(
            payload.get('draft_token') or request.headers.get('X-ERP-Draft-Token')
        )
        structured_data = payload.get('structured_data')
        if structured_data is not None and not isinstance(structured_data, dict):
            return jsonify({'success': False, 'message': 'structured_data는 JSON 객체여야 합니다.'}), 400

        _lock_draft_token_if_supported(db, draft_token)
        order, already_promoted = _resolve_draft_for_autosave(
            db, draft_token, _coerce_draft_order_id(payload.get('order_id')))
        if already_promoted:
            # 명시 저장이 먼저 커밋됨 → 자동저장은 no-op(draft 부활·중복 행 방지).
            return jsonify({
                'success': True,
                'order_id': None,
                'updated_at': None,
                'skipped': 'already_promoted',
            })
        if order is None:
            # 기존 draft가 없으면 의미 있는 내용이 있을 때만 생성(빈 draft row 폭증 방지).
            if not _structured_has_meaningful_content(structured_data, payload.get('notes') or ''):
                return jsonify({'success': True, 'order_id': None, 'updated_at': None})
            order = _create_session_draft(db, draft_token)

        now = datetime.datetime.now()

        # 데이터 유실 방어(defense-in-depth): 무의미한(빈) 자동저장이 이미 내용이 있는
        # draft를 덮어쓰지 못하게 한다. 클라이언트가 ORDER_ID>0 경로에서 빈 폼을 전송해도
        # 기존 작성분을 보존. 전체를 비우려면 사용자가 '버리기'를 눌러야 한다.
        existing_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        new_meaningful = _structured_has_meaningful_content(structured_data, payload.get('notes') or '')
        existing_meaningful = _structured_has_meaningful_content(existing_sd, order.notes or '')
        if not new_meaningful and existing_meaningful:
            return jsonify({
                'success': True,
                'order_id': order.id,
                'updated_at': format_updated_at(order.structured_updated_at) if order.structured_updated_at else None,
                'skipped': 'no_downgrade',
            })

        if structured_data is not None:
            sd = copy.deepcopy(structured_data)
            # 서버 소유 공장 칸(장의 공장 · 공장 완료 표지)은 초안에 못 심는다 — 승격(PUT) 잠금이 저장된 값을 넘겨 살아남는다
            # (설계서 2026-11-23 §6-3 · §4-14). 출고 패킹(shipment.packing)도 패킹 API 만 쓴다(2026-11-24).
            strip_client_factory_state(sd)
            strip_client_packing_state(sd)
            meta = sd.get('meta') if isinstance(sd.get('meta'), dict) else {}
            meta['draft'] = True
            meta.setdefault('created_via', 'ADD_ORDER_AUTOSAVE')
            if draft_token:
                meta['draft_token'] = draft_token
            meta['autosaved_at'] = now.isoformat()
            sd['meta'] = meta
            order.structured_data = sd
            flag_modified(order, 'structured_data')
            sync_erp_flat_columns(order, sd)

        _apply_autosave_columns(order, payload)
        order.status = 'DRAFT'
        order.structured_updated_at = now
        db.commit()
        return jsonify({
            'success': True,
            'order_id': order.id,
            'updated_at': format_updated_at(now),
            # 자동저장이 처음 만든 초안도 첫 명시 저장이 If-Match 를 싣도록 번호를 돌려준다.
            'mutation_version': getattr(order, 'mutation_version', None),
        })
    except Exception as e:
        try:
            db.rollback()
        except Exception as rb_err:
            logger.warning("draft autosave: rollback failed: %s", rb_err, exc_info=True)
        if is_lock_wait_timeout(e):
            logger.warning("[ERP_ORDER] draft autosave lock wait timeout: %s", e, exc_info=True)
            return jsonify(lock_wait_timeout_payload()), 503
        logger.exception("[ERP_ORDER] draft autosave error")
        return jsonify({'success': False, 'message': SAVE_FAILED_MESSAGE}), 500


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_erp_get_draft():
    """복원 배너용: 현재 세션 draft 존재/내용 여부를 반환(생성하지 않음).

    Returns: {success, draft: null | {order_id, has_content, updated_at}}
    """
    db = get_db()
    try:
        order = _find_draft_to_offer(db)
        if order is None:
            return jsonify({'success': True, 'draft': None})
        updated = order.structured_updated_at
        # updated_at_ms: epoch ms(UTC 기준). 클라이언트 상대시간 계산은 문자열 파싱 대신
        # 이 값을 써야 서버(UTC)·브라우저(KST) 시차로 "9시간 전" 오표시가 안 난다.
        updated_ms = None
        if updated is not None:
            try:
                updated_ms = int(updated.timestamp() * 1000)
            except Exception:
                updated_ms = None
        return jsonify({
            'success': True,
            'draft': {
                'order_id': order.id,
                # 화면이 브라우저에 남은 작업본과 견주어, 같은 글의 사본이면 따로 묻지 않는다.
                'draft_token': ((order.structured_data or {}).get('meta') or {}).get('draft_token'),
                'has_content': True,
                'updated_at': format_updated_at(updated) if updated else None,
                'updated_at_ms': updated_ms,
            },
        })
    except Exception as e:
        logger.warning("[ERP_ORDER] draft get error: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': str(e)}), 500


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_erp_discard_draft():
    """복원 배너 '버리기': 안내한 draft를 소프트 삭제하고 세션에서 분리한다. 번호가 없으면 지금 쓰는 draft다.

    Body: {draft_token, order_id}
    Returns: {success}
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        draft_token = _coerce_draft_token(
            payload.get('draft_token') or request.headers.get('X-ERP-Draft-Token')
        )
        asked_id = _coerce_draft_order_id(payload.get('order_id'))
        order_id = asked_id or current_draft_id()
        order = _lock_my_draft(db, order_id)
        if order is None and not asked_id:  # 번호로 가리킨 초안이 없다고 표식으로 찾으면 지금 쓰는 초안을 지운다
            order = _find_existing_draft_by_token(db, draft_token)
        if order is not None and is_erp_order_draft(order):
            order.status = 'DELETED'
            # 정리 크론(tools/cron/cleanup_order_drafts.py)과 같은 모양 — 휴지통이 "초안이었다"를
            # 알아보고 복원을 막는다(draft_guard). 비워 두면 '원래 상태: 알 수 없음' 이었다.
            order.original_status = 'DRAFT'
            # deleted_at 정본 규약 = naive UTC 고정폭(soft_delete._DELETED_AT_FORMAT).
            # 이전 ISO(T 포함 컨테이너 로컬)는 문자열 desc 정렬과 읽는 쪽 해석을 둘 다 어긋냈다.
            order.deleted_at = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')
            db.add(OrderEvent(
                order_id=order.id,
                event_type=ORDER_DRAFT_DISCARDED_EVENT,
                payload={'via': ERP_DRAFT_EVENT_VIA},
                created_by_user_id=_event_actor_user_id(),
            ))
            db.commit()
        forget_draft(order_id)
        return jsonify({'success': True})
    except Exception as e:
        try:
            db.rollback()
        except Exception as rb_err:
            logger.warning("draft discard: rollback failed: %s", rb_err, exc_info=True)
        logger.warning("[ERP_ORDER] draft discard error: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': str(e)}), 500
