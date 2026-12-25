"""지방 · 자가실측 · 수도권 주문판의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.regional.routes import metro, page, share, status

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**page.NEW_VIEWS, **metro.NEW_VIEWS, **status.NEW_VIEWS, **share.NEW_VIEWS}
