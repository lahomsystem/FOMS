from __future__ import annotations

from foms.areas.alimtalk.routes import api, failures

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **api.NEW_VIEWS,
    **failures.NEW_VIEWS,
}
