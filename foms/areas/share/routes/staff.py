"""직원이 공유 링크를 만들고 · 목록과 열람 기록을 보고 · 회수하는 주소."""

from __future__ import annotations

from flask import render_template, request, session, url_for

from foms.areas.share.routes.common import _SHARE_ROLES, _envelope, _share_hidden_from_user
from foms.areas.share.service.customer_target import _error_page
from foms.areas.share.service.send_text import share_link_message
from foms.core.auth import log_access, login_required, role_required
from foms.core.clock import format_datetime_kst
from foms.core.db import db_session
from foms.services import kakao_alimtalk as ka, order_share as share_service, order_share_history as share_history
from foms.services.audit_message_display import describe_order_action
from foms.services.auth.partner_scope import is_partner_order
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderShareSnapshot, OrderShareToken


@login_required
@role_required(_SHARE_ROLES)
def api_share_create(order_id: int):
    """공유 링크 발급 — 토큰 원문은 이 응답에서 **1회만** 노출된다(해시-온리 저장).

    body ``{'kind': 'drawing'}``. Stage-1 은 drawing 만 허용 — 'estimate' 는 T6
    해금까지 400. URL 은 서버가 조립한다(자사 도메인, 단축 금지).

    Args:
        order_id: 대상 주문 id (URL).

    Returns:
        ``data = {'share_id', 'kind', 'token', 'url', 'expires_at'}``.
    """
    kind = (request.get_json(silent=True) or {}).get('kind') or 'drawing'
    if kind not in share_service.SHARE_KINDS:
        return _envelope(None, 'unknown_kind', 400)

    order = (
        db_session.query(Order)
        .filter(Order.id == order_id, Order.active_filter())
        .one_or_none()
    )
    if order is None:
        return _envelope(None, 'order_not_found', 404)

    snapshot = None
    if kind in share_service.SNAPSHOT_KINDS:
        # D6: 발송 시점 동결 — 스냅샷 없는 견적 링크는 존재하지 않는다.
        try:
            snapshot = share_service.build_estimate_snapshot(order)
        except share_service.SnapshotTooLargeError as exc:
            return _envelope(None, str(exc), 400)

    actor_user_id = session.get('user_id')
    row, token = share_service.create_share_token(
        db_session, order.id, kind, created_by_user_id=actor_user_id,
        snapshot=snapshot)
    db_session.commit()

    url = url_for('share_view.view_shared_order', token=token, _external=True)
    expires_iso = row.expires_at.isoformat()
    brand = ka.resolve_brand(order.structured_data or {})
    context = order_audit_context(order)
    # 감사에는 토큰 원문·URL 을 남기지 않는다(감사 원장에 bearer 자격 축적 금지).
    log_access(
        describe_order_action(order_id=order.id, action='SHARE_LINK_CREATED',
                              note=kind, **context),
        actor_user_id,
        action='SHARE_LINK_CREATED', target_type='order', target_id=int(order.id),
        detail={'share_id': row.id, 'kind': kind, 'expires_at': expires_iso, **context},
    )
    partner_order = is_partner_order(order)
    return _envelope({
        'share_id': row.id,
        'kind': kind,
        'token': token,
        'url': url,
        'expires_at': expires_iso,
        # 영업 본인 휴대폰 문자앱으로 바로 보내기(모바일)용 — 서버가 조립한 본문과
        # 정규화된 수신번호. 화면값 조립을 막아 알림톡 문구와 어긋나지 않게 한다.
        # 협력사 주문은 고객 번호·문자 본문을 내려주지 않는다(직원 휴대폰 문자앱 경로도 닫는다).
        'to_phone': '' if partner_order else (ka.extract_valid_phone(order.structured_data or {}) or ''),
        'sms_text': '' if partner_order else share_link_message(order, kind=kind, url=url, brand=brand),
    }, None)


@login_required
@role_required(_SHARE_ROLES)
def api_share_list(order_id: int):
    """주문의 발급 이력(메타만) — URL·토큰·해시는 절대 포함하지 않는다.

    해시-온리 저장이라 과거 링크의 URL 재표시는 원천 불가하다(플랜 §1) — UI 는
    "회수 후 재발급" 을 유도한다. 최신순 20건.

    Args:
        order_id: 대상 주문 id (URL).

    Returns:
        ``data = {'items': [{share_id, kind, status, created_at, expires_at,
        view_count, last_viewed_at}]}``. status = active|expired|revoked.
    """
    rows = (
        db_session.query(OrderShareToken)
        .filter(OrderShareToken.order_id == order_id)
        .order_by(OrderShareToken.id.desc())
        .limit(20)
        .all()
    )
    now = share_service.now_utc_naive()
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
    return _envelope({'items': items}, None)


@login_required
@role_required(_SHARE_ROLES)
def api_share_history(share_id: int):
    """공유 계약서 링크의 **고객 열람 이력** 목록 (SHARE-HIST-00).

    계약서가 라이브 반영이라 같은 링크가 시점마다 다른 금액을 보여준다. 이 목록이
    "고객이 언제 얼마짜리 계약서를 봤나"를 답한다. 내용이 바뀐 순간마다 1행이며,
    같은 내용 재열람은 ``view_count`` 로 접힌다.

    **스냅샷 원문은 싣지 않는다** — 목록 응답이 행마다 64KB 까지 부풀 수 있다.
    원문은 ``/history/<snapshot_id>/page`` 가 그 시점 화면 그대로 렌더한다.

    Args:
        share_id: 공유 토큰 id (URL).

    Returns:
        ``data = {'items': [{snapshot_id, content_hash, source, first_viewed_at,
        last_viewed_at, view_count, summary}]}`` 최신순 50건.
    """
    token = db_session.get(OrderShareToken, share_id)
    if token is not None and _share_hidden_from_user(token):
        return _envelope({'items': []}, None)  # 없는 링크와 같은 답
    rows = share_history.list_rows(db_session, share_id)
    items = [{
        'snapshot_id': int(row.id),
        'content_hash': row.content_hash,
        'source': row.source,
        'first_viewed_at': row.first_viewed_at.isoformat() if row.first_viewed_at else None,
        'last_viewed_at': row.last_viewed_at.isoformat() if row.last_viewed_at else None,
        'view_count': row.view_count or 0,
        'summary': share_history.summarize(row.snapshot),
    } for row in rows]
    return _envelope({'items': items}, None)


@login_required
@role_required(_SHARE_ROLES)
def api_share_history_page(snapshot_id: int):
    """저장된 시점의 계약서를 **고객이 본 그 화면 그대로** 렌더한다 (SHARE-HIST-00).

    증거로 쓰려면 같은 파셜·같은 CSS 여야 하므로 사본을 만들지 않고 고객 템플릿
    (``share_estimate_view.html``)을 재사용한다. ERP 는 이 주소를 **새 탭**으로 연다 —
    ERP 셸에 공유 전용 CSS 를 끌어들이지 않아 스타일 오염이 0 이다.

    ``/api`` 접두어 아래 HTML 페이지가 되는 어색함은 감수한 것이다: 새 블루프린트·새
    디렉토리는 네임스페이스 닫힌집합 게이트를 건드리는데, 이 페이지는 공유 열람 기능의
    부속이라 그만한 값이 없다(스펙 §6).

    Args:
        snapshot_id: 열람 원장 행 id (URL).

    Returns:
        200 계약서 페이지, 404 없음.
    """
    row = (
        db_session.query(OrderShareSnapshot)
        .filter(OrderShareSnapshot.id == snapshot_id)
        .one_or_none()
    )
    if (row is None or not isinstance(row.snapshot, dict) or not row.snapshot
            or _share_hidden_from_user(row)):
        return _error_page('요청하신 기록을 찾을 수 없습니다.', 404)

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
        # 고객 경로는 이 변수를 넘기지 않는다 — 템플릿이 정의 여부로 분기한다.
        history_meta={
            'viewed_at': viewed_at,
            'last_viewed_at': format_datetime_kst(row.last_viewed_at, '%Y-%m-%d %H:%M') or '',
            'view_count': row.view_count or 0,
            'source': row.source,
            'order_id': int(row.order_id),
        },
    )


@login_required
@role_required(_SHARE_ROLES)
def api_share_revoke(share_id: int):
    """공유 링크 회수 — 즉시 열람 차단(410). 멱등(재호출도 200).

    주문이 삭제됐어도 회수는 허용한다(잔존 링크를 죽이는 안전 방향 조작).

    Args:
        share_id: 대상 공유 row id (URL).

    Returns:
        ``data = {'share_id', 'revoked_at'}``.
    """
    row = db_session.get(OrderShareToken, share_id)
    if row is None or _share_hidden_from_user(row):
        return _envelope(None, 'share_not_found', 404)

    share_service.revoke_token(row)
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
    return _envelope({'share_id': row.id, 'revoked_at': row.revoked_at.isoformat()}, None)


NEW_VIEWS = {
    "share_api.api_share_create": api_share_create,
    "share_api.api_share_list": api_share_list,
    "share_api.api_share_history": api_share_history,
    "share_api.api_share_history_page": api_share_history_page,
    "share_api.api_share_revoke": api_share_revoke,
}
