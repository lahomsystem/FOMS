"""part_screen.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.areas.production_base.service.order_card import row_files
from foms.areas.production_base.service.part_holders import attach_part_holders
from models import ProductionPartMark


def drawn_order_ids(rows: Iterable[dict[str, Any]]) -> list[int]:
    """표시 줄을 읽을 주문 id(화면 순서) — 카드가 있는 주문: 확정 도면이 1장 이상이거나, 0장인 생산 단계 줄(주문 카드 ``@order`` —
    :func:`~foms.services.production.order_card.row_files`). 같은 ``order_id IN`` 한 번에 id 만 더 든다 — 도면 있는 줄이 있으면 쿼리 +0,
    0장 생산 줄만 있는 화면은 0 → 1(칸 아래 이름 · '남은 공정' [끝] 자리가 옆 줄과 상관없이 같게, 2026-11-28 결정)."""
    return [int(r["id"]) for r in rows if row_files(r)]


def read_screen_marks(db: Any, rows: list[dict[str, Any]], today: datetime.date,
                      more: Iterable[dict[str, Any]] = ()) -> list[Any]:
    """그리는 줄의 표시 줄을 한 번 읽고 칸 아래 이름을 단다. 읽은 줄을 돌려준다(파트 판이 다시 쓴다).

    Args:
        db: 세션.
        rows: 칸 아래 이름을 달 첫 화면 행(생산 줄만 단다).
        today: KST 오늘.
        more: 같은 한 번에 표시 줄만 더 읽을 행(이름은 안 단다 — 태블릿 위 탭 숫자 · '내 공정' · '작업 중', 2026-11-28 흐름).

    Returns:
        읽은 ``ProductionPartMark`` 줄 목록(도면 있는 주문이 없으면 빈 목록 · 쿼리 0).
    """
    ids = list(dict.fromkeys(drawn_order_ids(r for r in [*rows, *more] if r.get("home_view") == "prod")))
    marks = db.query(ProductionPartMark).filter(ProductionPartMark.order_id.in_(ids)).all() if ids else []
    by_order: dict[int, list[Any]] = {}
    for mark in marks:
        by_order.setdefault(int(mark.order_id), []).append(mark)
    attach_part_holders(rows, by_order, today)
    return marks
