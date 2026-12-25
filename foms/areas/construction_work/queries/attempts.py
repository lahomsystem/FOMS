"""지금 열려 있는 시공 방문 기록을 DB 에서 찾는다."""

from typing import Any, Optional

from models import OrderConstructionAttempt


# --------------------------------------------------------------------------- #
# construction attempt 헬퍼(OrderConstructionAttempt DB registry)
# --------------------------------------------------------------------------- #
def _current_attempt(db: Any, order_id: int) -> Optional[OrderConstructionAttempt]:
    """주문의 current(is_current) construction attempt(없으면 None)."""
    return (
        db.query(OrderConstructionAttempt)
        .filter(
            OrderConstructionAttempt.order_id == order_id,
            OrderConstructionAttempt.is_current.is_(True),
        )
        .first()
    )
