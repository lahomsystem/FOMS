"""실패한 연결 줄과 묶음 대표의 주문번호를 읽는다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver_desk.schemas.labels import QUEUE_LINK_FETCH_LIMIT
from models import ExternalOrderLink


def failed_links(db: Any) -> list[ExternalOrderLink]:
    """실패 사유가 적힌 연결 줄을 최근에 받아 온 순서로 준다.

    최근에 받아 온 줄을 먼저 읽고 나서 거르면, 예전에 받아 와 오늘 실패한 집이 읽는 범위 밖으로 밀려 화면에서 사라진다.
    그래서 처음부터 사유가 있는 줄만 찾는다.
    """
    reason_col = ExternalOrderLink.triage_state["fulfillment"]["last_error"].as_string()
    return (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER",
                reason_col.isnot(None), reason_col != "")
        .order_by(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc())
        .limit(QUEUE_LINK_FETCH_LIMIT)
        .all()
    )


def order_nos_of_links(db: Any, link_ids: list[int]) -> set[str]:
    """연결 줄 id 들의 네이버 주문번호. 앞뒤 빈칸은 떼고 빈 값은 뺀다."""
    if not link_ids:
        return set()
    found = (
        db.query(ExternalOrderLink.external_order_no)
        .filter(ExternalOrderLink.id.in_(link_ids))  # perf-ok: 이 쪽의 대표 연결 줄을 한꺼번에 읽음
        .all()
    )
    return {(row[0] or "").strip() for row in found if (row[0] or "").strip()}
