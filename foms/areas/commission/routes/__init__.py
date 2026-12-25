from __future__ import annotations

from foms.areas.commission.routes import (
    api,
    page,
)

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **api.NEW_VIEWS,
    **page.NEW_VIEWS,
}
