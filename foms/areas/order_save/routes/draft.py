"""임시 저장을 만들고 저절로 저장하고 버리는 주소."""

from flask import jsonify, request

from foms.areas.order_rules.service.order_flags import is_erp_order_draft
from foms.areas.order_save.schemas.save import (
    ERP_DRAFT_EVENT_VIA,
    ORDER_DRAFT_DISCARDED_EVENT,
    logger,
)
from foms.areas.order_save.service.draft_cookie import current_draft_id, forget_draft
from foms.areas.order_save.service.draft_session import (
    autosave_draft,
    coerce_draft_order_id,
    coerce_draft_token,
    draft_offer,
    find_existing_draft_by_token,
    lock_my_draft,
    open_new_draft,
)
from foms.areas.order_save.service.save_events import event_actor_user_id
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.platform.db_lock_timeout import (
    SAVE_FAILED_MESSAGE,
    is_lock_wait_timeout,
    lock_wait_timeout_payload,
)
from foms.services.datetime_kst import now_utc_naive
from models import OrderEvent


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_erp_create_draft():
    """ERP '새 주문' 화면용 draft 주문 생성. order_id를 먼저 확보."""
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        draft_token = coerce_draft_token(
            payload.get('draft_token') or request.headers.get('X-ERP-Draft-Token')
        )
        body, status = open_new_draft(db, draft_token, payload)
        return jsonify(body), status
    except Exception as e:  # noqa: BLE001 — 어떤 실패든 되돌리고 화면에 JSON 으로 답한다
        try:
            db.rollback()
        except Exception as rb_err:  # noqa: BLE001 — 되돌리기가 실패해도 처음 실패를 답한다
            logger.warning("draft create: rollback failed: %s", rb_err, exc_info=True)
        if is_lock_wait_timeout(e):
            logger.warning("[ERP_ORDER] draft create lock wait timeout: %s", e, exc_info=True)
            return jsonify(lock_wait_timeout_payload()), 503
        logger.exception("[ERP_ORDER] draft create error")
        return jsonify({'success': False, 'message': SAVE_FAILED_MESSAGE}), 500


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_erp_draft_autosave():
    """새 주문을 쓰는 동안 저절로 저장한다. 덜 채운 내용도 초안에 담아 두고, 정식 주문으로 바꾸지는 않는다.

    저장 단추(``PUT /orders/<id>/structured``)와 달리 필수 칸 검사 · 단계 바꾸기 · 이벤트 기록 · 뒷일 예약 ·
    좌표 찾기를 하지 않는다. ``meta.draft`` 를 늘 True 로 두어 대시보드에 나오지 않게 한다.

    Body: {draft_token, order_id, structured_data, received_date, received_time, notes,
           is_self_measurement, is_regional, construction_type}
    Returns: {success, order_id|null, updated_at}
        order_id 가 null 이면 적은 것이 너무 적어 서버에 초안을 만들지 않았다는 뜻이다(브라우저에만 저장).
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        draft_token = coerce_draft_token(
            payload.get('draft_token') or request.headers.get('X-ERP-Draft-Token')
        )
        body, status = autosave_draft(db, draft_token, payload)
        return jsonify(body), status
    except Exception as e:  # noqa: BLE001 — 어떤 실패든 되돌리고 화면에 JSON 으로 답한다
        try:
            db.rollback()
        except Exception as rb_err:  # noqa: BLE001 — 되돌리기가 실패해도 처음 실패를 답한다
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
        body, status = draft_offer(db)
        return jsonify(body), status
    except Exception as e:  # noqa: BLE001 — 복원 안내가 실패해도 화면은 JSON 답을 받는다
        logger.warning("[ERP_ORDER] draft get error: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': '임시 저장한 주문을 확인하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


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
        draft_token = coerce_draft_token(
            payload.get('draft_token') or request.headers.get('X-ERP-Draft-Token')
        )
        asked_id = coerce_draft_order_id(payload.get('order_id'))
        order_id = asked_id or current_draft_id()
        order = lock_my_draft(db, order_id)
        if order is None and not asked_id:  # 번호로 가리킨 초안이 없다고 표식으로 찾으면 지금 쓰는 초안을 지운다
            order = find_existing_draft_by_token(db, draft_token)
        if order is not None and is_erp_order_draft(order):
            order.status = 'DELETED'
            # 정리 크론(tools/cron/cleanup_order_drafts.py)과 같은 모양 — 휴지통이 "초안이었다"를
            # 알아보고 복원을 막는다(draft_guard). 비워 두면 '원래 상태: 알 수 없음' 이었다.
            order.original_status = 'DRAFT'
            # 지운 때는 시간대 없는 UTC 를 이 꼴로 적는다(soft_delete._DELETED_AT_FORMAT 과 같다).
            # 다른 꼴이 섞이면 글자로 하는 최신순 정렬과 읽는 쪽 해석이 모두 어긋난다.
            order.deleted_at = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')
            db.add(OrderEvent(
                order_id=order.id,
                event_type=ORDER_DRAFT_DISCARDED_EVENT,
                payload={'via': ERP_DRAFT_EVENT_VIA},
                created_by_user_id=event_actor_user_id(),
            ))
            db.commit()
        forget_draft(order_id)
        return jsonify({'success': True})
    except Exception as e:  # noqa: BLE001 — 어떤 실패든 되돌리고 화면에 JSON 으로 답한다
        try:
            db.rollback()
        except Exception as rb_err:  # noqa: BLE001 — 되돌리기가 실패해도 처음 실패를 답한다
            logger.warning("draft discard: rollback failed: %s", rb_err, exc_info=True)
        logger.warning("[ERP_ORDER] draft discard error: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': '임시 저장한 주문을 버리지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
