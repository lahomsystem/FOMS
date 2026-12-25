"""네이버 작업대 보기 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.naver_desk.routes import counts, lookups, page, workbench

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **counts.NEW_VIEWS,
    **lookups.NEW_VIEWS,
    **page.NEW_VIEWS,
    **workbench.NEW_VIEWS,
}
