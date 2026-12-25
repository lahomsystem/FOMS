"""고치던 주문의 임시 저장을 찾고 잠그고 채운다 — DB 를 읽고 쓰는 곳."""

from typing import Optional

from sqlalchemy.orm import Session

from foms.areas.order_save.service.draft_cookie import use_draft
from foms.areas.order_save.service.save_events import _emit_draft_created_event
from foms.services.datetime_kst import now_kst, now_utc_naive
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.estimate_defaults import (
    ERP_DRAFT_PLACEHOLDER_CUSTOMER,
    ERP_DRAFT_PLACEHOLDER_PHONE,
    ERP_DRAFT_PLACEHOLDER_PRODUCT,
)
from models import Order


def _lock_draft_row(db: Session, order_id: int) -> Optional[Order]:
    """``FOR UPDATE`` 로 잠근 최신 행을 돌려준다(자동저장이 승격을 되돌리지 못하게).

    명시 저장(PUT structured)은 REV-00 mutation core 가 같은 행을 ``FOR UPDATE`` 로
    잡고 draft 를 승격한다. 자동저장이 잠금 없이 미리 읽은 draft 스냅샷을 그대로 쓰면,
    승격 커밋 직후에 ``meta.draft=True`` 를 되살려 주문이 대시보드에서 사라진다
    (production 실사고). 같은 잠금을 태워 승격 완료를 관측한 뒤 재판정한다.

    Args:
        db: 활성 세션.
        order_id: 대상 주문 id.

    Returns:
        잠긴 최신 Order(없으면 None). identity map 의 stale 값은 populate_existing 로 갱신.
    """
    return (
        db.query(Order)
        .filter(Order.id == order_id, Order.not_deleted_filter())
        .populate_existing()
        .with_for_update()
        .first()
    )


def _create_session_draft(db: Session, draft_token: str = '') -> Order:
    """Create a new ERP draft Order and bind it to the session.

    Mirrors :func:`api_erp_create_draft` so autosave can establish a draft
    without a separate round-trip. Keeps ``status='DRAFT'`` / ``meta.draft=True``.

    Args:
        db: Active SQLAlchemy session.
        draft_token: Browser-page idempotency token (optional).

    Returns:
        The newly created draft Order (already flushed/committed).
    """
    now = now_kst()
    structured = {
        'workflow': {'stage': 'RECEIVED', 'stage_updated_at': now_utc_naive().isoformat()},
        'flags': {'urgent': False},
        'assignments': {},
        'schedule': {},
        'meta': {'draft': True, 'created_via': 'ADD_ORDER_AUTOSAVE'},
    }
    if draft_token:
        structured['meta']['draft_token'] = draft_token
    order = Order(
        received_date=now.strftime('%Y-%m-%d'),
        received_time=now.strftime('%H:%M'),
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
    # 자동저장이 만든 draft 도 '생성'이다 — POST /orders/erp/draft 와 같은 1건을 남긴다.
    _emit_draft_created_event(db, order.id, structured['meta']['created_via'])
    db.commit()
    db.refresh(order)
    use_draft(order.id)
    return order
