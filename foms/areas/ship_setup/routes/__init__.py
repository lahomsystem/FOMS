"""출고 설정 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.ship_setup.routes import logos, settings

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**logos.NEW_VIEWS, **settings.NEW_VIEWS}
