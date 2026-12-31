from __future__ import annotations

from foms.areas.crew_pay.routes import (
    branch,
    closing,
    entries,
    export,
    inquiries,
    manual,
    my_page,
    read,
    settings,
    ticks,
    year,
)

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **branch.NEW_VIEWS,
    **closing.NEW_VIEWS,
    **entries.NEW_VIEWS,
    **export.NEW_VIEWS,
    **inquiries.NEW_VIEWS,
    **manual.NEW_VIEWS,
    **my_page.NEW_VIEWS,
    **read.NEW_VIEWS,
    **settings.NEW_VIEWS,
    **ticks.NEW_VIEWS,
    **year.NEW_VIEWS,
}
