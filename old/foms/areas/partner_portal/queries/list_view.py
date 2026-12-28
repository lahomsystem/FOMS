"""협력사 주문 목록의 줄 세우기와 꾸미기 — DB 읽고 쓰기."""

from __future__ import annotations

from models import Order


def _drawing_times(db, ids: list[int]) -> dict[int, str]:
    """주문별 마지막 도면 전달 시각(UTC 문자열). 회사 주문 몇 건이라 칸 하나만 꺼낸다."""
    if not ids:
        return {}
    expr = Order.structured_data["last_drawing_transfer"]["transferred_at"].as_string()
    return {r[0]: str(r[1]) for r in db.query(Order.id, expr).filter(Order.id.in_(ids)).all() if r[1]}
