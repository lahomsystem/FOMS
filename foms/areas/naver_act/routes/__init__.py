"""네이버 처리 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.naver_act.routes import approve, attach, bulk_dispatch, claims, create, fulfill, ghost, refresh, refresh_all

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **approve.NEW_VIEWS,
    **attach.NEW_VIEWS,
    **bulk_dispatch.NEW_VIEWS,
    **claims.NEW_VIEWS,
    **create.NEW_VIEWS,
    **fulfill.NEW_VIEWS,
    **ghost.NEW_VIEWS,
    **refresh.NEW_VIEWS,
    **refresh_all.NEW_VIEWS,
}
