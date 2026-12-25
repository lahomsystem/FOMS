"""네이버 관리자 실행 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.naver.routes import admin, backfill, run

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **admin.NEW_VIEWS,
    **backfill.NEW_VIEWS,
    **run.NEW_VIEWS,
}
