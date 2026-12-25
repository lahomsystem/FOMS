"""주문 견적서 주소를 모은다."""
from __future__ import annotations

from foms.areas.order_estimate.routes import preview

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**preview.NEW_VIEWS}
