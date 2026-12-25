"""네이버 원본 상자 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.naver_dock.routes import dock

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **dock.NEW_VIEWS,
}
