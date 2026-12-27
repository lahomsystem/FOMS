"""한 집의 상품주문 줄을 읽는다."""

from __future__ import annotations

from typing import Any

from models import ExternalOrderLink


def links_by_id(db: Any, link_ids: list[int]) -> dict[int, ExternalOrderLink]:
    """연결 줄을 ``{id: 연결 줄}`` 로 준다. 없는 번호는 빠진다."""
    return {
        row.id: row
        for row in db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id.in_(link_ids))  # perf-ok: 한 집(많아야 십수 건)을 한꺼번에 읽음
        .all()
    }
