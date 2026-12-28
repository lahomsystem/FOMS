"""옛 자재 주소에 새 함수를 단다. 어느 쪽이 답할지는 구역 스위치가 정한다."""

from __future__ import annotations

from foms.areas.production_materials.routes import materials, materials_page

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {**materials.NEW_VIEWS, **materials_page.NEW_VIEWS}
