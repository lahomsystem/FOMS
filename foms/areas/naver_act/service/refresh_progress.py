"""모두 다시 읽기가 어디까지 갔는지 센다."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from foms.areas.naver.service.refresh_all import refreshed_household_counts
from foms.areas.naver_act.queries.order_numbers import order_numbers_of_links
from foms.areas.naver_desk.service.state import PROGRESS_LINK_ID_LIMIT


def refresh_progress(session: Session, link_ids: list[int], since: datetime) -> dict[str, int]:
    """고른 집 가운데 ``since`` 뒤에 다시 읽힌 집을 센다. 한도를 넘는 번호는 버린다.

    상품주문은 저마다 다시 읽은 시각이 다르다. 대표 하나만 보지 않고 집 전체를 본다.
    """
    order_nos = order_numbers_of_links(session, link_ids[:PROGRESS_LINK_ID_LIMIT])
    finished, total = refreshed_household_counts(session, since, order_nos=order_nos)
    return {"total": total, "done": finished, "pending": total - finished}
