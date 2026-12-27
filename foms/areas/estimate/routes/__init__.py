"""견적 계산기 주소를 모은다."""
from __future__ import annotations

from foms.areas.estimate.routes import order_link, page, saved

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**order_link.NEW_VIEWS, **page.NEW_VIEWS, **saved.NEW_VIEWS}
