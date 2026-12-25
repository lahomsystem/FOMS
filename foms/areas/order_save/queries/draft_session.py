"""고치던 주문의 임시 저장을 찾고 잠그고 채운다 — DB 를 읽고 쓰는 곳."""

import datetime
from typing import Optional

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from foms.areas.order_save.schemas.save import logger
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


def _lock_draft_token_if_supported(db: Session, draft_token: str) -> None:
    """Serialize same-token draft creation on PostgreSQL."""
    if not draft_token:
        return
    try:
        bind = db.get_bind()
        dialect_name = getattr(getattr(bind, 'dialect', None), 'name', '')
        if dialect_name == 'postgresql':
            db.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
                {'lock_key': f'erp-draft:{draft_token}'},
            )
    except DBAPIError as e:
        # 잠금 대기가 상한(57014)에 끊기면 트랜잭션이 이미 망가졌다 — 삼키면 다음 쿼리가 엉뚱한 오류로 죽는다.
        logger.warning("draft token lock failed: %s", e, exc_info=True)
        raise
    except Exception as e:  # noqa: BLE001 — 잠금은 중복을 줄이는 장치라 못 잡아도 저장은 이어 간다
        logger.warning("draft token lock failed: %s", e, exc_info=True)


def _add_draft_order(db: Session, structured: dict, now: datetime.datetime) -> Order:
    """빈 ERP 초안 주문 한 줄을 넣고 번호를 받는다(커밋하지 않는다)."""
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
    return order
