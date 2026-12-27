"""출고 배정 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.ship_assign.routes import change_ack, update

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**change_ack.NEW_VIEWS, **update.NEW_VIEWS}
