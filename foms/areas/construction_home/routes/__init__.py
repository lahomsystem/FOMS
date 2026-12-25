"""시공 화면의 주소."""

from __future__ import annotations

from foms.areas.construction_home.routes import page

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**page.NEW_VIEWS}
