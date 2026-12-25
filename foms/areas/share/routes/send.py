"""공유 링크를 문자와 알림톡으로 보내는 주소."""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from flask import request, session, url_for
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.share.routes.common import _SHARE_ROLES, _envelope, _share_hidden_from_user
from foms.areas.share.service.send_text import _send_sms_with_fallback
from foms.areas.share.service.send_variables import (
    _SMS_BUCKET_SECONDS,
    _both_template_id,
    _issue_pair_tokens,
    _resolve_sender,
    _share_alimtalk_variables,
    _share_both_variables,
    _share_consult_variables,
)
from foms.core.auth import log_access, login_required, role_required
from foms.core.clock import now_utc_naive
from foms.core.db import db_session
from foms.core.jobs import enqueue_side_effect
from foms.core.order_doc import lock_order_row
from foms.services import kakao_alimtalk as ka, order_share as share_service, share_consult
from foms.services.audit_message_display import describe_order_action
from foms.services.auth.partner_scope import is_partner_order
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_customer_send import resolve_send_phone, send_event_tags, share_doc_label
from models import Order, OrderEvent, OrderShareToken

logger = logging.getLogger("foms.api.share")


@login_required
@role_required(_SHARE_ROLES)
def api_share_send_sms(share_id: int):
    """공유 링크 문자 발송(LMS) — 발급 직후 화면에서만 가능(D2·플랜 §1).

    body ``{'token': <원문>}``. 서버는 재해시가 저장 해시와 일치할 때만 URL 을
    조립한다(클라 본문·URL 불신). 멱등 = **발송 전 앵커 선점 insert**: OrderEvent+
    outbox 행을 벤더 호출 전에 commit, ``(effect_type, dedupe_key)`` UNIQUE 로 5초
    버킷 중복을 DB 가 차단(IntegrityError→409). 발신 = 3단 우선순위
    (:func:`_resolve_sender` — 담당자 개인번호 → 브랜드 대표번호 → 구
    ``SOLAPI_SENDER_PHONE``), 브랜드 대표번호 벤더 실패 시 백업번호 1회 재시도
    (:func:`_send_sms_with_fallback`).

    Args:
        share_id: 대상 공유 row id (URL).

    Returns:
        성공/벤더 실패 모두 200 + ``data={'sent', 'error'}``. 중복 409,
        토큰 불일치 400, 죽은 링크 410, 미설정 503.
    """
    row = db_session.get(OrderShareToken, share_id)
    if row is None or _share_hidden_from_user(row):
        return _envelope(None, 'share_not_found', 404)

    body = request.get_json(silent=True) or {}
    body = body if isinstance(body, dict) else {}
    token = str(body.get('token') or '')
    if not token or share_service.hash_token(token) != row.token_hash:
        # 해시-온리 저장 — 원문 없이는 URL 재구성 불가. 목록의 과거 항목은 재발급 유도.
        return _envelope(None, 'token_mismatch', 400)

    _, code = share_service.verify_token(db_session, token)
    if code != share_service.VERIFY_OK:
        # 만료·회수 링크의 문자 발송 금지(죽은 링크 문자 차단 — 플랜 T8 계약).
        return _envelope(None, f'share_{code}', 410)

    order = (
        db_session.query(Order)
        .filter(Order.id == row.order_id, Order.active_filter())
        .one_or_none()
    )
    if order is None:
        return _envelope(None, 'order_not_found', 404)
    # PARTNER-02: 협력사 주문 고객에게는 우리가 보내지 않는다(협력사가 따로 연락 — 2026-10-08 결정).
    if is_partner_order(order):
        return _envelope(None, ka.PARTNER_ORDER_REASON, 409)

    # 보내기 창 '번호 바꾸기'(Q5-②): 본문 to_phone 은 이번 발송에만 쓰고 원문은 저장하지 않는다.
    to_phone, phone_override, phone_err = resolve_send_phone(order.structured_data, body)
    if phone_err:
        return _envelope(None, phone_err, 400)

    actor_user_id = session.get('user_id')
    brand = ka.resolve_brand(order.structured_data or {})
    from_phone, sender_source = _resolve_sender(order, brand)
    if not from_phone:
        return _envelope(None, 'not_configured', 503)

    kind_label = share_doc_label(order.structured_data, row.kind)
    url = url_for('share_view.view_shared_order', token=token, _external=True)
    text = (
        f'안녕하세요. 요청하신 {kind_label} 열람 링크를 보내드립니다.\n'
        f'{url}\n'
        f'링크는 {share_service.token_days()}일간 유효합니다.'
    )

    # --- 선점 insert (벤더 호출 전 commit — check-then-act 레이스 봉쇄) ---
    bucket = int(time.time()) // _SMS_BUCKET_SECONDS
    event = OrderEvent(
        order_id=order.id,
        event_type='SHARE_SMS',
        # 회차 표지(round_at·round·source_screen) — 도면 탭 상태 줄이 이번 회차 발송을 가른다.
        payload={'share_id': row.id, 'kind': row.kind, 'status': 'in_flight',
                 'sent_by': actor_user_id, **send_event_tags(order.structured_data, body),
                 **({'to_phone_override': True} if phone_override else {})},
        created_by_user_id=actor_user_id,
    )
    try:
        db_session.add(event)
        db_session.flush()
        outbox_row = enqueue_side_effect(
            db_session,
            source_domain='ORDER_EVENT',
            source_id=event.id,
            effect_type='SHARE_SMS',
            # 계약: 토큰 원문은 payload 에 절대 격납하지 않는다(bearer). URL 재구성이
            # 불가하므로 이 효과는 동기 전용이다 — 향후 워커는 이 행을 재발송하지 말고,
            # 소비 시 반드시 토큰 유효성(만료·회수)을 재검증해야 한다.
            payload={'share_id': row.id, 'order_id': order.id, 'sync_only': True},
            dedupe_key=f'share_sms:{row.id}:{bucket}',
        )
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        return _envelope(None, 'duplicate_send', 409)

    # --- 동기 발송 (WORKER_OFF — 알림톡 T0.decision 계승) ---
    error, attempts = _send_sms_with_fallback(
        row.id, to_phone=to_phone, text=text,
        from_phone=from_phone, sender_source=sender_source, brand=brand)

    # 앵커 결과 기록 + outbox 종결(동기 전용 — 워커 재소비 방지, 성공·실패 무관 DONE).
    event.payload = {**(event.payload or {}), 'status': 'sent' if error is None else 'failed',
                     'error': error, 'attempts': attempts}
    flag_modified(event, 'payload')
    outbox_row.status = 'DONE'
    outbox_row.completed_at = now_utc_naive()
    # 발송 흔적(화면 칩) — 알림톡 경로와 같은 레코드를 채널만 달리해 남긴다. sd 를 통째로
    # 되쓰므로 바로 앞에서 행을 잠근다(도면 전달·수정요청과 겹치는 lost update 방지, §4.6).
    lock_order_row(db_session, order.id)
    last_share = ka.record_share_history(
        db_session, order, kind=row.kind, channel='sms',
        share_id=row.id, error=error, sent_by=actor_user_id)
    db_session.commit()

    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action='SHARE_SMS_SENT',
                              note=None if error is None else f'실패: {error}', **context),
        actor_user_id,
        action='SHARE_SMS_SENT', target_type='order', target_id=int(order.id),
        detail={'share_id': row.id, 'kind': row.kind, 'sent': error is None,
                'error': error, 'to': ka._mask_phone(to_phone),
                **({'to_phone_override': True} if phone_override else {}),
                'sender_source': attempts[-1]['source'] if attempts else None, **context},
    )
    return _envelope({'sent': error is None, 'error': error, 'last_share': last_share}, error)


@login_required
@role_required(_SHARE_ROLES)
def api_share_send_alimtalk(share_id: int):
    """공유 링크 알림톡 발송 — 발급 직후 화면에서만 가능(send-sms 와 대칭).

    body ``{'token': <원문>}`` 재해시 검증 후 심사 승인 템플릿
    (``SOLAPI_TEMPLATE_SHARE_ID_{brand}``)으로 발송한다. ``kind='bundle'`` 이고 통합
    템플릿(``SOLAPI_TEMPLATE_SHARE_BOTH_ID_{brand}``)이 등록돼 있으면 도면·계약서 링크를
    그 자리에서 발급해 **버튼 2개** 템플릿으로 내보낸다(승인 전후 전환이 env 하나). 발신번호는 T8.1 3단
    우선순위(:func:`_resolve_sender`) — Solapi 가 알림톡 실패 시 이 번호로 SMS
    대체발송(failover)한다(담당자 번호 발신 요구). 멱등 = 선점 insert +
    ``share_alimtalk:{share_id}:{bucket}`` UNIQUE(409).

    Args:
        share_id: 대상 공유 row id (URL).

    Returns:
        성공/벤더 실패 모두 200 + ``data={'sent', 'error'}``. 중복 409,
        토큰 불일치 400, 죽은 링크 410, 미설정 503.
    """
    row = db_session.get(OrderShareToken, share_id)
    if row is None or _share_hidden_from_user(row):
        return _envelope(None, 'share_not_found', 404)

    body = request.get_json(silent=True) or {}
    body = body if isinstance(body, dict) else {}
    token = str(body.get('token') or '')
    if not token or share_service.hash_token(token) != row.token_hash:
        return _envelope(None, 'token_mismatch', 400)

    _, code = share_service.verify_token(db_session, token)
    if code != share_service.VERIFY_OK:
        return _envelope(None, f'share_{code}', 410)

    order = (
        db_session.query(Order)
        .filter(Order.id == row.order_id, Order.active_filter())
        .one_or_none()
    )
    if order is None:
        return _envelope(None, 'order_not_found', 404)
    # PARTNER-02: 협력사 주문 고객에게는 우리가 보내지 않는다(협력사가 따로 연락 — 2026-10-08 결정).
    if is_partner_order(order):
        return _envelope(None, ka.PARTNER_ORDER_REASON, 409)

    # 보내기 창 '번호 바꾸기'(Q5-②): 본문 to_phone 은 이번 발송에만 쓰고 원문은 저장하지 않는다.
    to_phone, phone_override, phone_err = resolve_send_phone(order.structured_data, body)
    if phone_err:
        return _envelope(None, phone_err, 400)

    actor_user_id = session.get('user_id')
    brand = ka.resolve_brand(order.structured_data or {})
    pf_id = ka._env(f'SOLAPI_PF_ID_{brand}')
    # bundle 은 통합 템플릿(버튼 2개)이 승인·등록돼 있으면 그쪽으로 나간다. env 가 없으면
    # 지금처럼 링크 1개(통합 열람 페이지)로 나간다 — 승인 전후 전환이 env 하나다.
    # '상담 먼저': 링크 없는 알림톡 + [문서 받기] 버튼. 고객이 누르면 채널톡 상담에서 링크를 보낸다
    # (설계서 2026-10-20). 버튼 2개 템플릿과 같은 env 스위치 — 템플릿 env 가 있으면 이쪽이 우선이고,
    # body ``consult: false`` 로만 옛 경로를 고를 수 있다. ``split`` = 도면·계약서를 따로따로 보낼지.
    use_consult = (bool(share_consult.consult_template_id(brand))
                   and body.get('consult') is not False)
    use_both = (not use_consult) and row.kind == 'bundle' and bool(_both_template_id(brand))
    if use_consult:
        template_id = share_consult.consult_template_id(brand)
    elif use_both:
        template_id = _both_template_id(brand)
    else:
        template_id = ka._env(f'SOLAPI_TEMPLATE_SHARE_ID_{brand}')
    from_phone, sender_source = _resolve_sender(order, brand)
    if not (pf_id and template_id and from_phone):
        return _envelope(None, 'not_configured', 503)

    pair_ids: dict[str, int] = {}
    consult_tags: dict[str, Any] = {}
    if use_consult:
        code = share_consult.new_code()
        variables = _share_consult_variables(order, kind=row.kind, code=code, brand=brand)
        consult_tags = {'consult': share_consult.build_consult_record(
            order_id=order.id, code=code, kind=row.kind, split=bool(body.get('split')))}
    elif use_both:
        try:
            drawing_row, drawing_token, estimate_row, estimate_token = _issue_pair_tokens(order)
        except share_service.SnapshotTooLargeError:
            db_session.rollback()
            return _envelope(None, 'snapshot_too_large', 400)
        variables = _share_both_variables(order, drawing_token=drawing_token,
                                          estimate_token=estimate_token, brand=brand)
        pair_ids = {'drawing_share_id': drawing_row.id, 'estimate_share_id': estimate_row.id}
    else:
        variables = _share_alimtalk_variables(order, kind=row.kind, token=token, brand=brand)

    # --- 선점 insert (send-sms 와 동일 계약 — 벤더 호출 전 commit) ---
    bucket = int(time.time()) // _SMS_BUCKET_SECONDS
    event = OrderEvent(
        order_id=order.id,
        event_type='SHARE_ALIMTALK',
        # 회차 표지 + 고객이 실제로 받는 짝 링크 id(통합 템플릿) — 도면 탭 상태 줄이 짝을 짓는다.
        payload={'share_id': row.id, 'kind': row.kind, 'status': 'in_flight',
                 'sent_by': actor_user_id, **send_event_tags(order.structured_data, body),
                 **pair_ids, **consult_tags,
                 **({'to_phone_override': True} if phone_override else {})},
        created_by_user_id=actor_user_id,
    )
    try:
        db_session.add(event)
        db_session.flush()
        outbox_row = enqueue_side_effect(
            db_session,
            source_domain='ORDER_EVENT',
            source_id=event.id,
            effect_type='SHARE_ALIMTALK',
            # 토큰 원문 미격납(bearer) — 동기 전용, 워커 재발송 금지(send-sms 계약 동일).
            payload={'share_id': row.id, 'order_id': order.id, 'sync_only': True},
            dedupe_key=f'share_alimtalk:{row.id}:{bucket}',
        )
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        return _envelope(None, 'duplicate_send', 409)

    # --- 동기 발송 — 알림톡 실패 시 Solapi failover 가 from_ 번호로 SMS 대체발송 ---
    error: Optional[str] = None
    message_id: Optional[str] = None
    try:
        # 상담 먼저 템플릿은 링크가 없어 문자 대체발송이 쓸모없다 — 끈다(설계서 Q4). 대신 워커가
        # 이 message id 로 카톡 결과를 물어 실패면 링크 문자를 보낸다(설계서 2026-10-21).
        message_id = ka._solapi_send(to=to_phone, from_=from_phone, pf_id=pf_id,
                                     template_id=template_id, variables=variables,
                                     **({'disable_sms': True} if use_consult else {}))
    except Exception as exc:  # 벤더/네트워크 실패 분류 — 조용한 실패 금지
        error = ka._classify_error(exc)
        logger.warning('공유 알림톡 발송 실패: share_id=%s source=%s error=%s (%s)',
                       row.id, sender_source, error, exc)

    event.payload = {**(event.payload or {}), 'status': 'sent' if error is None else 'failed',
                     'error': error, 'sender_source': sender_source}
    if use_consult and message_id:
        event.payload['consult'] = {**event.payload['consult'], 'message_id': message_id}
    flag_modified(event, 'payload')
    outbox_row.status = 'DONE'
    outbox_row.completed_at = now_utc_naive()
    # 발송 흔적(화면 칩) — sd 쓰기는 정본 소유 모듈이 한다(REV-99 writer 분류는 파일 단위).
    # sd 를 통째로 되쓰므로 바로 앞에서 행을 잠근다(§4.6).
    lock_order_row(db_session, order.id)
    last_share = ka.record_share_history(
        db_session, order, kind=row.kind, channel='alimtalk',
        share_id=row.id, error=error, sent_by=actor_user_id)
    db_session.commit()

    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action='SHARE_ALIMTALK_SENT',
                              note=None if error is None else f'실패: {error}', **context),
        actor_user_id,
        action='SHARE_ALIMTALK_SENT', target_type='order', target_id=int(order.id),
        detail={'share_id': row.id, 'kind': row.kind, 'sent': error is None,
                'error': error, 'to': ka._mask_phone(to_phone),
                **({'to_phone_override': True} if phone_override else {}),
                'template': ('share_consult' if use_consult
                             else 'share_both' if use_both else 'share'),
                'sender_source': sender_source, **pair_ids, **context},
    )
    return _envelope({'sent': error is None, 'error': error, 'last_share': last_share}, error)


NEW_VIEWS = {
    "share_api.api_share_send_sms": api_share_send_sms,
    "share_api.api_share_send_alimtalk": api_share_send_alimtalk,
}
