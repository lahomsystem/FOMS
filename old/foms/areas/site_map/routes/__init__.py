"""지도 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.site_map.routes import address, data, fallback, page

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**page.NEW_VIEWS, **data.NEW_VIEWS, **fallback.NEW_VIEWS, **address.NEW_VIEWS}
