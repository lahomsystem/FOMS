"""정산 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.settlement.routes import channel, ledger, page, products, summary, sync

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **channel.NEW_VIEWS,
    **ledger.NEW_VIEWS,
    **page.NEW_VIEWS,
    **products.NEW_VIEWS,
    **summary.NEW_VIEWS,
    **sync.NEW_VIEWS,
}
