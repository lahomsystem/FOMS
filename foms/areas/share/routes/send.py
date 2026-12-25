"""공유 링크를 문자와 알림톡으로 보내는 주소."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

from flask import request, session, url_for

from foms.areas.share.queries.send import active_order
from foms.areas.share.queries.token import verify_token
from foms.areas.share.routes.common import SHARE_ROLES, envelope, share_hidden_from_user
from foms.areas.share.schemas.token import VERIFY_OK, SnapshotTooLargeError, hash_token
from foms.areas.share.service.alimtalk_form import (
    AlimtalkContent,
    AlimtalkForm,
    choose_form,
    dispatch,
    fill_form,
    result_fields,
)
from foms.areas.share.service.send_record import claim_send, finish_send
from foms.areas.share.service.send_text import send_sms_with_fallback
from foms.areas.share.service.send_variables import resolve_sender
from foms.areas.share.service.token import token_days
from foms.core.auth import log_access, login_required, role_required
from foms.core.db import db_session
from foms.services import kakao_alimtalk as ka
from foms.services.audit_message_display import describe_order_action
from foms.services.auth.partner_scope import is_partner_order
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_customer_send import resolve_send_phone, send_event_tags, share_doc_label
from models import Order, OrderEvent, OrderShareToken

logger = logging.getLogger("foms.api.share")


@dataclass(frozen=True)
class _Target:
    """확인을 모두 지난 보낼 링크와 받는 사람."""

    row: OrderShareToken
    order: Order
    token: str
    body: dict[str, Any]
    to_phone: str
    override_tag: dict[str, bool]


def _refusal(row: Optional[OrderShareToken], token: str) -> Any:
    """보낼 수 없는 링크면 그 답, 보내도 되면 ``None``."""
    if row is None or share_hidden_from_user(row):
        return envelope(None, 'share_not_found', 404)
    if not token or hash_token(token) != row.token_hash:
        # 열쇠 원문은 저장하지 않는다. 원문이 없으면 주소를 만들 수 없으니 새로 만들게 한다.
        return envelope(None, 'token_mismatch', 400)
    _, code = verify_token(db_session, token)
    if code != VERIFY_OK:
        return envelope(None, f'share_{code}', 410)
    return None


def _send_target(share_id: int) -> tuple[Optional[_Target], Any]:
    """링크 · 주문 · 받는 번호를 차례로 확인한다.

    Returns:
        ``(보낼 것, None)`` 또는 ``(None, 거절하는 답)``.
    """
    row = db_session.get(OrderShareToken, share_id)
    body = request.get_json(silent=True) or {}
    body = body if isinstance(body, dict) else {}
    token = str(body.get('token') or '')
    refused = _refusal(row, token)
    if refused is not None:
        return None, refused
    order = active_order(db_session, row.order_id)
    if order is None:
        return None, envelope(None, 'order_not_found', 404)
    # 협력사 주문의 고객에게는 협력사가 따로 연락한다.
    if is_partner_order(order):
        return None, envelope(None, ka.PARTNER_ORDER_REASON, 409)
    # 창에서 바꾼 번호는 이번에만 쓰고 저장하지 않는다. 바꿨다는 표시만 남긴다.
    to_phone, phone_override, phone_err = resolve_send_phone(order.structured_data, body)
    if phone_err:
        return None, envelope(None, phone_err, 400)
    tag = {'to_phone_override': True} if phone_override else {}
    return _Target(row, order, token, body, to_phone, tag), None


def _new_event(target: _Target, event_type: str, **tags: Any) -> OrderEvent:
    """보내기 전에 넣을 이벤트. 도면 회차 표시도 담아 도면 탭이 이번 회차에 보냈는지 가른다."""
    actor_user_id = session.get('user_id')
    order = target.order
    return OrderEvent(
        order_id=order.id,
        event_type=event_type,
        payload={'share_id': target.row.id, 'kind': target.row.kind, 'status': 'in_flight',
                 'sent_by': actor_user_id, **send_event_tags(order.structured_data, target.body),
                 **tags, **target.override_tag},
        created_by_user_id=actor_user_id,
    )


def _answer(target: _Target, action: str, error: Optional[str], last_share: Any, **detail: Any) -> Any:
    """감사 기록을 남기고 화면에 줄 답을 만든다."""
    order, row = target.order, target.row
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action=action,
                              note=None if error is None else f'실패: {error}', **context),
        session.get('user_id'),
        action=action, target_type='order', target_id=int(order.id),
        detail={'share_id': row.id, 'kind': row.kind, 'sent': error is None,
                'error': error, 'to': ka._mask_phone(target.to_phone),
                **target.override_tag, **detail, **context},
    )
    return envelope({'sent': error is None, 'error': error, 'last_share': last_share}, error)


def _sms_text(target: _Target) -> str:
    """문자 본문."""
    kind_label = share_doc_label(target.order.structured_data, target.row.kind)
    url = url_for('share_view.view_shared_order', token=target.token, _external=True)
    return (
        f'안녕하세요. 요청하신 {kind_label} 열람 링크를 보내드립니다.\n'
        f'{url}\n'
        f'링크는 {token_days()}일간 유효합니다.'
    )


@login_required
@role_required(SHARE_ROLES)
def api_share_send_sms(share_id: int):
    """공유 링크를 문자로 보낸다. 링크를 만든 바로 그 화면에서만 보낼 수 있다.

    body 는 ``{'token': <원문>}``. 화면이 준 본문이나 주소는 믿지 않고, 열쇠가 맞을 때만
    서버가 주소를 만든다. 보내는 번호는 :func:`resolve_sender` 가 정하고, 브랜드 대표번호로
    보내다 실패하면 예비 번호로 한 번 더 보낸다.

    Args:
        share_id: 공유 링크 줄 번호.

    Returns:
        보냈든 실패했든 200 과 ``{'sent', 'error', 'last_share'}``. 방금 보냈으면 409,
        열쇠가 다르면 400, 닫힌 링크면 410, 설정이 없으면 503.
    """
    target, refused = _send_target(share_id)
    if target is None:
        return refused
    order, row = target.order, target.row
    brand = ka.resolve_brand(order.structured_data or {})
    from_phone, sender_source = resolve_sender(order, brand)
    if not from_phone:
        return envelope(None, 'not_configured', 503)

    text = _sms_text(target)
    event = _new_event(target, 'SHARE_SMS')
    outbox_row = claim_send(db_session, event)
    if outbox_row is None:
        return envelope(None, 'duplicate_send', 409)
    error, attempts = send_sms_with_fallback(
        row.id, to_phone=target.to_phone, text=text,
        from_phone=from_phone, sender_source=sender_source, brand=brand)
    last_share = finish_send(db_session, order, event, outbox_row, channel='sms',
                             error=error, result={'attempts': attempts})
    return _answer(target, 'SHARE_SMS_SENT', error, last_share,
                   sender_source=attempts[-1]['source'] if attempts else None)


@login_required
@role_required(SHARE_ROLES)
def api_share_send_alimtalk(share_id: int):
    """공유 링크를 알림톡으로 보낸다. 링크를 만든 바로 그 화면에서만 보낼 수 있다.

    body 는 ``{'token': <원문>}``. ``consult`` 가 거짓이면 '상담 먼저' 서식을 쓰지 않고,
    ``split`` 이 참이면 상담에서 도면과 계약서를 따로 보낸다. 알림톡이 안 가면 업체가
    :func:`resolve_sender` 가 정한 번호로 문자를 대신 보낸다.

    Args:
        share_id: 공유 링크 줄 번호.

    Returns:
        :func:`api_share_send_sms` 와 같다. 계약서 사본이 너무 크면 400.
    """
    target, refused = _send_target(share_id)
    if target is None:
        return refused
    form = choose_form(target.order, target.row.kind,
                       allow_consult=target.body.get('consult') is not False)
    if form is None:
        return envelope(None, 'not_configured', 503)
    try:
        content = fill_form(db_session, form, target.order, kind=target.row.kind,
                            token=target.token, split=bool(target.body.get('split')))
    except SnapshotTooLargeError:
        db_session.rollback()
        return envelope(None, 'snapshot_too_large', 400)
    event = _new_event(target, 'SHARE_ALIMTALK', **content.pair_ids, **content.consult_tags)
    outbox_row = claim_send(db_session, event)
    if outbox_row is None:
        return envelope(None, 'duplicate_send', 409)

    error, message_id = _dispatch_logged(target, form, content)
    last_share = finish_send(db_session, target.order, event, outbox_row, channel='alimtalk',
                             error=error, result=result_fields(form, event, message_id))
    return _answer(target, 'SHARE_ALIMTALK_SENT', error, last_share, template=form.name,
                   sender_source=form.sender_source, **content.pair_ids)


def _dispatch_logged(target: _Target, form: AlimtalkForm,
                     content: AlimtalkContent) -> tuple[Optional[str], Optional[str]]:
    """알림톡을 보내고 ``(오류 이름, 메시지 번호)`` 를 돌려준다."""
    try:
        return None, dispatch(form, content, target.to_phone)
    except Exception as exc:  # noqa: BLE001 — 업체 · 통신 실패는 종류를 가려 화면에 알린다
        error = ka._classify_error(exc)
        logger.warning('공유 알림톡 발송 실패: share_id=%s source=%s error=%s (%s)',
                       target.row.id, form.sender_source, error, exc)
        return error, None


NEW_VIEWS = {
    "share_api.api_share_send_sms": api_share_send_sms,
    "share_api.api_share_send_alimtalk": api_share_send_alimtalk,
}
