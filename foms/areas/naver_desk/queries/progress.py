"""여러 집의 발주확인 진행을 셀 상품주문 줄을 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import distinct

from foms.areas.naver.service.grouping import group_key_expression
from models import ExternalOrderLink


def household_keys(db: Any, link_ids: list[int]) -> list[str]:
    """고른 줄이 속한 집들의 묶음 열쇠."""
    return [row[0] for row in
            db.query(distinct(group_key_expression())).filter(ExternalOrderLink.id.in_(link_ids)).all()]


def links_of_households(db: Any, keys: list[str]) -> list[ExternalOrderLink]:
    """묶음 열쇠가 같은 상품주문 줄을 번호 차례로 모두 읽는다."""
    group_key = group_key_expression()
    return (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER", group_key.in_(keys))  # perf-ok: 묶음 키로 한꺼번에 읽음
        .order_by(ExternalOrderLink.id)
        .all()
    )
