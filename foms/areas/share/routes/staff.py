"""직원이 공유 링크를 만들고 · 목록과 열람 기록을 보고 · 회수하는 주소."""

from __future__ import annotations

from typing import Any

from flask import render_template, request, session, url_for

from foms.areas.share.queries.history import list_rows
from foms.areas.share.queries.token import revoke_token
from foms.areas.share.routes.common import SHARE_ROLES, envelope, error_page, share_hidden_from_user
from foms.areas.share.schemas.history import summarize
from foms.areas.share.schemas.token import SHARE_KINDS, SNAPSHOT_KINDS, SnapshotTooLargeError
from foms.areas.share.service.send_text import share_link_message
from foms.areas.share.service.snapshot import build_estimate_snapshot
from foms.areas.share.service.token import create_share_token
from foms.core.auth import log_access, login_required, role_required
from foms.core.clock import format_datetime_kst, now_utc_naive
from foms.core.db import db_session
from foms.services.audit_message_display import describe_order_action
from foms.services.auth.partner_scope import is_partner_order
from foms.services.kakao_alimtalk import extract_valid_phone, resolve_brand
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderShareSnapshot, OrderShareToken


@login_required
@role_required(SHARE_ROLES)
def api_share_create(order_id: int):
    """공유 링크를 만든다. 링크 열쇠는 이 답에서 한 번만 보여 주고 DB 에는 해시만 남긴다.

    body ``{'kind': 'drawing' | 'estimate' | 'bundle'}``. 비우면 도면 링크다.

    Args:
        order_id: 주문 번호(주소).

    Returns:
        ``data = {share_id, kind, token, url, expires_at, to_phone, sms_text}``.
    """
    kind = (request.get_json(silent=True) or {}).get('kind') or 'drawing'
    if kind not in SHARE_KINDS:
        return envelope(None, 'unknown_kind', 400)

    order = (
        db_session.query(Order)
        .filter(Order.id == order_id, Order.active_filter())
        .one_or_none()
    )
    if order is None:
        return envelope(None, 'order_not_found', 404)

    snapshot = None
    if kind in SNAPSHOT_KINDS:
        try:
            snapshot = build_estimate_snapshot(order)
        except SnapshotTooLargeError as exc:
            return envelope(None, str(exc), 400)

    row, token = create_share_token(
        db_session, order.id, kind, created_by_user_id=session.get('user_id'),
        snapshot=snapshot)
    db_session.commit()

    url = url_for('share_view.view_shared_order', token=token, _external=True)
    _log_created(order, row)
    return envelope({
        'share_id': row.id,
        'kind': kind,
        'token': token,
        'url': url,
        'expires_at': row.expires_at.isoformat(),
        **_own_phone_text(order, kind, url),
    }, None)


def _own_phone_text(order: Order, kind: str, url: str) -> dict[str, Any]:
    """직원이 자기 휴대폰 문자앱으로 바로 보낼 때 쓰는 받는 번호와 글.

    협력사 주문은 우리 직원이 고객에게 직접 보내지 않으므로 둘 다 비워 준다.
    """
    if is_partner_order(order):
        return {'to_phone': '', 'sms_text': ''}
    data = order.structured_data or {}
    return {
        'to_phone': extract_valid_phone(data) or '',
        'sms_text': share_link_message(order, kind=kind, url=url, brand=resolve_brand(data)),
    }


def _log_created(order: Order, row: OrderShareToken) -> None:
    """링크를 만든 일을 남긴다. 기록을 보는 사람이 링크를 열 수 없게 열쇠와 주소는 적지 않는다."""
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action='SHARE_LINK_CREATED',
                              note=row.kind, **context),
        session.get('user_id'),
        action='SHARE_LINK_CREATED', target_type='order', target_id=int(order.id),
        detail={'share_id': row.id, 'kind': row.kind, 'expires_at': row.expires_at.isoformat(), **context},
    )


@login_required
@role_required(SHARE_ROLES)
def api_share_list(order_id: int):
    """주문의 공유 링크 목록을 최신순 스무 개까지 준다.

    DB 에 해시만 있어 지난 링크의 주소는 다시 보여 줄 수 없다. 화면은 회수하고 새로 만들게 안내한다.

    Args:
        order_id: 주문 번호(주소).

    Returns:
        ``data = {'items': [{share_id, kind, status, created_at, expires_at,
        view_count, last_viewed_at}]}``. status 는 active · expired · revoked.
    """
    rows = (
        db_session.query(OrderShareToken)
        .filter(OrderShareToken.order_id == order_id)
        .order_by(OrderShareToken.id.desc())
        .limit(20)
        .all()
    )
    now = now_utc_naive()
    items = []
    for row in rows:
        if row.revoked_at is not None:
            status = 'revoked'
        elif row.expires_at <= now:
            status = 'expired'
        else:
            status = 'active'
        items.append({
            'share_id': row.id,
            'kind': row.kind,
            'status': status,
            'created_at': row.created_at.isoformat() if row.created_at else None,
            'expires_at': row.expires_at.isoformat() if row.expires_at else None,
            'view_count': row.view_count or 0,
            'last_viewed_at': row.last_viewed_at.isoformat() if row.last_viewed_at else None,
        })
    return envelope({'items': items}, None)


@login_required
@role_required(SHARE_ROLES)
def api_share_history(share_id: int):
    """고객이 언제 얼마짜리 계약서를 봤는지 목록으로 준다.

    같은 링크도 주문이 바뀌면 다른 금액을 보여 주므로 내용이 바뀔 때마다 한 줄씩 남아 있다.
    같은 내용을 다시 본 것은 ``view_count`` 로 센다. 계약서 전체는 답이 커지므로 싣지 않는다.

    Args:
        share_id: 공유 번호(주소).

    Returns:
        ``data = {'items': [{snapshot_id, content_hash, source, first_viewed_at,
        last_viewed_at, view_count, summary}]}`` 최신순 쉰 개.
    """
    token = db_session.get(OrderShareToken, share_id)
    if token is not None and share_hidden_from_user(token):
        return envelope({'items': []}, None)  # 없는 링크와 같은 답
    rows = list_rows(db_session, share_id)
    items = [{
        'snapshot_id': int(row.id),
        'content_hash': row.content_hash,
        'source': row.source,
        'first_viewed_at': row.first_viewed_at.isoformat() if row.first_viewed_at else None,
        'last_viewed_at': row.last_viewed_at.isoformat() if row.last_viewed_at else None,
        'view_count': row.view_count or 0,
        'summary': summarize(row.snapshot),
    } for row in rows]
    return envelope({'items': items}, None)


@login_required
@role_required(SHARE_ROLES)
def api_share_history_page(snapshot_id: int):
    """남겨 둔 계약서를 고객이 본 화면 그대로 그린다.

    증거로 쓰는 화면이라 고객 화면과 같은 템플릿을 쓴다. 화면은 이 주소를 새 탭으로 연다.

    Args:
        snapshot_id: 열람 기록 번호(주소).

    Returns:
        200 계약서 화면, 404 없음.
    """
    row = (
        db_session.query(OrderShareSnapshot)
        .filter(OrderShareSnapshot.id == snapshot_id)
        .one_or_none()
    )
    if (row is None or not isinstance(row.snapshot, dict) or not row.snapshot
            or share_hidden_from_user(row)):
        return error_page('요청하신 기록을 찾을 수 없습니다.', 404)

    viewed_at = format_datetime_kst(row.first_viewed_at, '%Y-%m-%d %H:%M') or ''
    log_access(
        f'고객 열람 계약서 기록 조회 (주문 {row.order_id}, {viewed_at})',
        session.get('user_id'),
        action='SHARE_HISTORY_VIEWED', target_type='order', target_id=int(row.order_id),
        detail={'snapshot_id': int(row.id), 'share_id': int(row.share_token_id),
                'kind': row.kind, 'source': row.source, 'viewed_at': viewed_at},
    )
    return render_template(
        'orders/share_estimate_view.html',
        snap=row.snapshot,
        # 이 값이 있을 때만 템플릿이 열람 기록 머리줄을 그린다. 고객 화면은 넘기지 않는다.
        history_meta={
            'viewed_at': viewed_at,
            'last_viewed_at': format_datetime_kst(row.last_viewed_at, '%Y-%m-%d %H:%M') or '',
            'view_count': row.view_count or 0,
            'source': row.source,
            'order_id': int(row.order_id),
        },
    )


@login_required
@role_required(SHARE_ROLES)
def api_share_revoke(share_id: int):
    """공유 링크를 회수한다. 그때부터 고객은 열 수 없고, 다시 불러도 200 이다.

    지운 주문의 링크도 회수할 수 있다.

    Args:
        share_id: 공유 번호(주소).

    Returns:
        ``data = {'share_id', 'revoked_at'}``.
    """
    row = db_session.get(OrderShareToken, share_id)
    if row is None or share_hidden_from_user(row):
        return envelope(None, 'share_not_found', 404)

    revoke_token(row)
    db_session.commit()

    actor_user_id = session.get('user_id')
    order = db_session.get(Order, row.order_id)
    context = order_audit_context(order) if order is not None else {}
    log_access(
        describe_order_action(order_id=row.order_id, action='SHARE_LINK_REVOKED',
                              note=row.kind, **context),
        actor_user_id,
        action='SHARE_LINK_REVOKED', target_type='order', target_id=int(row.order_id),
        detail={'share_id': row.id, 'kind': row.kind,
                'revoked_at': row.revoked_at.isoformat(), **context},
    )
    return envelope({'share_id': row.id, 'revoked_at': row.revoked_at.isoformat()}, None)


NEW_VIEWS = {
    "share_api.api_share_create": api_share_create,
    "share_api.api_share_list": api_share_list,
    "share_api.api_share_history": api_share_history,
    "share_api.api_share_history_page": api_share_history_page,
    "share_api.api_share_revoke": api_share_revoke,
}
