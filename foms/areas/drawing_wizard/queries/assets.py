"""도면 마법사에 가져올 실측 사진을 DB 에서 찾는다."""

from sqlalchemy.orm import Session

from foms.areas.drawing_wizard.queries.state import _MEASURE_PHOTO_CATEGORIES
from models import OrderAttachment


def measure_photo(db: Session, order_id: int, key: str) -> OrderAttachment | None:
    """그 주문의 실측 사진 가운데 저장 자리가 ``key`` 인 것. 다른 주문의 것이거나 실측 사진이 아니면 None."""
    return db.query(OrderAttachment).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.storage_key == key,
        OrderAttachment.category.in_(list(_MEASURE_PHOTO_CATEGORIES)),
    ).first()
