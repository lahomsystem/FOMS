"""재제작 구역의 주소."""

from __future__ import annotations

from foms.areas.remake.routes import remake

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**remake.NEW_VIEWS}
