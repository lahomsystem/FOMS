"""도면 작업판에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from models import Order, OrderAttachment, User


def find_detail_order(db: Any, order_id: int) -> Order | None:
    """화면에 보일 주문. 지운 주문과 ERP 주문이 아닌 것은 없는 것으로 본다."""
    return db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True)).first()


def teams_by_user_id(db: Any, user_ids: list[int]) -> dict[int, str | None]:
    """사람 번호 → 팀. 한 번에 읽는다."""
    return dict(db.query(User.id, User.team).filter(User.id.in_(user_ids)).all()) if user_ids else {}


def users_by_id(db: Any, user_ids: list[int]) -> dict[int, User]:
    """사람 번호 → 사람. 한 번에 읽는다."""
    return {user.id: user for user in db.query(User).filter(User.id.in_(user_ids)).all()} if user_ids else {}


def load_common_measure_photos(db, order_id, product_items):
    """도면 상세 전용: 공통 실측 이미지(항목에 매핑되지 않은 첨부) 수집 — 쿼리 1번."""
    common_measure_photos = []
    for att in db.query(OrderAttachment).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.category.in_(['measurement', 'measure_photo', 'photo'])
    ).order_by(OrderAttachment.created_at.desc()).all():
        item_index_raw = getattr(att, 'item_index', None)
        try:
            item_index = int(item_index_raw) if item_index_raw is not None else None
            if item_index is not None and item_index < 0:
                item_index = None
        except (TypeError, ValueError):
            item_index = None
        if item_index is None or item_index < 0 or item_index >= len(product_items):
            common_measure_photos.append({
                'filename': att.filename,
                'view_url': f'/api/files/view/{att.storage_key}',
                'download_url': f'/api/files/download/{att.storage_key}',
                'key': att.storage_key,
                'item_index': item_index,
            })
    return common_measure_photos
