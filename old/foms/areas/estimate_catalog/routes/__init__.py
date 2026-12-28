"""단가표 주소를 모은다."""
from __future__ import annotations

from foms.areas.estimate_catalog.routes import notes, options, page, presets, products

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**notes.NEW_VIEWS, **options.NEW_VIEWS, **page.NEW_VIEWS, **presets.NEW_VIEWS, **products.NEW_VIEWS}
