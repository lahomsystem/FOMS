"""고치던 주문의 임시 저장을 찾고 잠그고 채운다."""

from typing import Any, Optional

from sqlalchemy import exists, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from foms.areas.order_save.queries.draft_session import _lock_draft_row
from foms.areas.order_save.schemas.save import (
    ORDER_DRAFT_CREATED_EVENT,
    _CUSTOMER_PLACEHOLDERS,
    _ERP_DRAFT_TOKEN_MAX_LENGTH,
    logger,
)
from foms.areas.order_save.service.draft_cookie import (
    current_draft_id,
    forget_draft,
    hold_current_draft,
    known_draft_ids,
    use_draft,
)
from foms.areas.order_save.service.save_events import _event_actor_user_id
from foms.services.erp_order_flags import is_erp_order_draft
from foms.services.orders.construction_type import normalize_regional_construction_type
from foms.services.orders.estimate_defaults import ERP_DRAFT_PLACEHOLDER_PHONE
from models import Order, OrderEvent


def _coerce_draft_token(value: Any) -> str:
    """Return a compact draft idempotency token from request data."""
    if not isinstance(value, str):
        return ''
    token = value.strip()
    if not token or len(token) > _ERP_DRAFT_TOKEN_MAX_LENGTH:
        return ''
    return token


def _coerce_draft_order_id(value: Any) -> int:
    """화면이 보낸 초안 번호를 양의 정수로 바꾼다. 번호가 아니면 0."""
    try:
        return max(int(value or 0), 0)
    except (TypeError, ValueError):
        return 0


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
    except Exception as e:
        logger.warning("draft token lock failed: %s", e, exc_info=True)


def _draft_created_by_me() -> Any:
    """지금 사용자가 만든 초안만 고르는 조건. 로그인한 사용자를 모르면 None."""
    actor_user_id = _event_actor_user_id()
    if actor_user_id is None:
        return None
    return exists().where(
        OrderEvent.order_id == Order.id,
        OrderEvent.event_type == ORDER_DRAFT_CREATED_EVENT,
        OrderEvent.created_by_user_id == actor_user_id,
    )


def _find_existing_draft_by_token(db: Session, draft_token: str) -> Optional[Order]:
    """Find a still-open draft created by the same browser-page token **and the current user**.

    T18 R6: 토큰은 브라우저가 보내는 값이라 남의 토큰을 실으면 남의 초안에 묶였다(세션 · 자동 저장 · 버리기).
    초안을 만든 기록(``ORDER_DRAFT_CREATED`` 작성자)이 지금 사용자인 초안만 찾는다 — 아니면 없는 것으로 보고
    부르는 쪽이 새 초안을 만든다.
    """
    created_by_me = _draft_created_by_me()
    if not draft_token or created_by_me is None:
        return None
    candidates = (
        db.query(Order)
        .filter(Order.status == 'DRAFT', Order.not_deleted_filter(), created_by_me)
        .order_by(Order.id.desc())
        .limit(50)
        .all()
    )
    for order in candidates:
        structured_data = order.structured_data if isinstance(order.structured_data, dict) else {}
        meta = structured_data.get('meta') if isinstance(structured_data.get('meta'), dict) else {}
        if meta.get('draft_token') == draft_token and is_erp_order_draft(order):
            return order
    return None


def _lock_my_draft(db: Session, order_id: int) -> Optional[Order]:
    """화면이 번호로 가리킨 초안을 잠가 돌려준다. 내가 쓰던 것이 아니면 None(이미 저장된 주문이면 그 주문)."""
    if not order_id:
        return None
    if order_id not in known_draft_ids():
        mine = _draft_created_by_me()
        if mine is None or db.query(Order.id).filter(Order.id == order_id, mine).first() is None:
            return None
    return _lock_draft_row(db, order_id)


def _written_on_another_page(order: Order, draft_token: str) -> bool:
    """다른 화면(지난번에 연 새 주문 화면)에서 쓰던 내용이 든 초안인가. 표식은 화면을 열 때마다 새로 짓는다."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    written_by = (sd.get('meta') or {}).get('draft_token')
    return bool(draft_token) and written_by != draft_token and _structured_has_meaningful_content(sd, order.notes or '')


def _resolve_draft_for_autosave(
    db: Session, draft_token: str = '', order_id: int = 0,
) -> tuple[Optional[Order], bool]:
    """자동저장용 draft 해석. ``(draft, promoted)`` 를 돌려준다.

    ``promoted=True`` 는 "이 화면의 draft 가 방금 명시 저장으로 승격됐다"는 뜻이다.
    이 경우 자동저장은 아무것도 쓰지 않는다 — 되살리면 주문이 사라지고(draft 부활),
    새 draft 를 만들면 보이지 않는 중복 행이 쌓인다.

    Args:
        db: 활성 세션.
        draft_token: 브라우저 페이지 토큰(선택).
        order_id: 화면이 쓰고 있는 초안 번호(선택).

    Returns:
        (열려 있는 draft Order 또는 None, 승격 감지 여부).
    """
    asked_id = order_id if _lock_my_draft(db, order_id) else current_draft_id()
    if asked_id:
        order = _lock_draft_row(db, asked_id)
        if order is not None and not is_erp_order_draft(order):
            forget_draft(asked_id)
            return None, True
    return _resolve_session_draft(db, draft_token, order_id), False


def _resolve_session_draft(db: Session, draft_token: str = '', order_id: int = 0) -> Optional[Order]:
    """이 화면이 이어서 쓸 초안을 돌려준다. 없으면 None(만들지 않는다).

    화면이 번호를 보내면 그 초안이다. 번호가 없으면 이 브라우저가 쓰던 초안인데, 지난번 화면에서 쓰던 내용이 들어
    있으면 넘겨주지 않고 기다리게 둔다. 안내에 답하지 않고 다른 손님 주문을 쓸 때 먼저 쓰던 글이 덮이지 않게 한다.

    Args:
        db: Active SQLAlchemy session.
        draft_token: Browser-page idempotency token (optional).
        order_id: 화면이 쓰고 있는 초안 번호(선택).
    """
    asked = _lock_my_draft(db, order_id)
    if asked is not None and is_erp_order_draft(asked):
        use_draft(asked.id)
        return asked
    if current_draft_id():
        order = _lock_draft_row(db, current_draft_id())
        if order is None or not is_erp_order_draft(order):
            forget_draft(current_draft_id())
        elif _written_on_another_page(order, draft_token):
            hold_current_draft()
        else:
            return order
    token_order = _find_existing_draft_by_token(db, draft_token)
    if token_order:
        locked = _lock_draft_row(db, token_order.id)
        if locked and is_erp_order_draft(locked):
            use_draft(locked.id)
            return locked
    return None


def _find_draft_to_offer(db: Session) -> Optional[Order]:
    """'저장하지 않은 작성 내용' 안내에 올릴 초안. 지금 쓰는 것부터 보고, 내용이 있는 첫 초안을 고른다."""
    ids = known_draft_ids()
    if not ids:
        return None
    rows = {row.id: row for row in db.query(Order).filter(Order.id.in_(ids), Order.not_deleted_filter())}
    for order_id in ids:
        order = rows.get(order_id)
        if order is None or not is_erp_order_draft(order):
            forget_draft(order_id)
            continue
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        if _structured_has_meaningful_content(sd, order.notes or ''):
            return order
    return None


def _structured_has_meaningful_content(
    structured_data: Any, received_notes: str = ''
) -> bool:
    """Decide whether a draft has real content worth persisting server-side.

    Guards against spawning DRAFT Order rows for forms abandoned after a single
    keystroke. localStorage still mirrors those locally; only meaningful drafts
    reach the DB (and cross-device restore).

    Args:
        structured_data: Partial structured payload from the form.
        received_notes: Free-text notes field value.

    Returns:
        True when a customer/site/product/payment/estimate/notes signal is present.
    """
    if (received_notes or '').strip():
        return True
    if not isinstance(structured_data, dict):
        return False
    if _structured_has_payment_content(structured_data):
        return True
    if _structured_has_estimate_preview_content(structured_data):
        return True
    customer = (((structured_data.get('parties') or {}).get('customer')) or {})
    name = (customer.get('name') or '').strip()
    phone = (customer.get('phone') or '').strip()
    if name and name not in _CUSTOMER_PLACEHOLDERS:
        return True
    if phone and phone != ERP_DRAFT_PLACEHOLDER_PHONE:
        return True
    site = structured_data.get('site') or {}
    addr = (site.get('address_full') or site.get('address_main') or '').strip()
    if addr and addr != '-':
        return True
    for item in (structured_data.get('items') or []):
        if not isinstance(item, dict):
            continue
        # 사용자가 실제로 채우는 필드만 신호로 본다. color/handle/misc/option_detail/
        # internal은 기본값 '상담'이라, 포함하면 빈 폼도 '내용 있음'으로 오판 → 빈 draft가
        # 기존 draft를 덮어써 데이터 유실. product_name/spec/price만 본다.
        for key in ('product_name', 'spec', 'price'):
            if str(item.get(key) or '').strip():
                return True
    return False


def _autosave_coerce_amount(value: Any) -> int:
    if value is None:
        return 0
    if isinstance(value, dict):
        return _autosave_coerce_amount(
            value.get('amount') or value.get('raw') or value.get('value') or 0
        )
    if isinstance(value, (int, float)):
        return int(value) if value > 0 else 0
    digits = ''.join(ch for ch in str(value or '') if ch.isdigit())
    return int(digits) if digits else 0


def _autosave_text_value(value: Any) -> str:
    if value is None:
        return ''
    if isinstance(value, dict):
        return _autosave_text_value(
            value.get('value') or value.get('raw') or value.get('text') or ''
        )
    return str(value or '').strip()


def _structured_has_payment_content(structured_data: dict) -> bool:
    payment = structured_data.get('payment') if isinstance(structured_data.get('payment'), dict) else {}
    legacy = structured_data.get('payments') if isinstance(structured_data.get('payments'), dict) else {}
    totals = structured_data.get('totals') if isinstance(structured_data.get('totals'), dict) else {}

    if _autosave_coerce_amount(
        payment.get('deposit') or legacy.get('deposit') or totals.get('deposit_amount')
    ) > 0:
        return True
    if _autosave_coerce_amount(payment.get('discount') or totals.get('discount_amount')) > 0:
        return True
    if _autosave_text_value(payment.get('free_input') or legacy.get('free_input')):
        return True
    if _autosave_text_value(payment.get('cash_receipt') or legacy.get('cash_receipt')):
        return True
    if _autosave_text_value(payment.get('balance_note')):
        return True
    return False


def _structured_has_estimate_preview_content(structured_data: dict) -> bool:
    preview = structured_data.get('estimate_preview')
    if not isinstance(preview, dict):
        return False
    rows = preview.get('manual_rows') or []
    if not isinstance(rows, list):
        return False
    meaningful_keys = ('product_name', 'spec', 'color', 'quantity', 'amount')
    for row in rows:
        if not isinstance(row, dict):
            continue
        if any(str(row.get(key) or '').strip() for key in meaningful_keys):
            return True
    return False


def _apply_autosave_columns(order: Order, payload: dict) -> None:
    """Leniently mirror flat draft columns from an autosave payload (no validation)."""
    received_date = payload.get('received_date')
    received_time = payload.get('received_time')
    notes = payload.get('notes')
    if isinstance(received_date, str) and received_date.strip():
        order.received_date = received_date.strip()
    if isinstance(received_time, str):
        order.received_time = received_time.strip() or None
    if notes is not None:
        order.notes = (notes if isinstance(notes, str) else str(notes or '')) or None
    if payload.get('is_self_measurement') is not None:
        order.is_self_measurement = bool(payload.get('is_self_measurement'))
    # is_regional/construction_type: 자동저장은 검증/차단하지 않는다. 미선택 협력사 등
    # 불완전 상태도 그대로 보존하고, 승격(명시 저장) 시점에 PUT /structured가 검증한다.
    if payload.get('is_regional') is not None:
        order.is_regional = bool(payload.get('is_regional'))
    ctype = payload.get('construction_type')
    if isinstance(ctype, str):
        normalized = normalize_regional_construction_type(ctype)
        order.construction_type = normalized or None
