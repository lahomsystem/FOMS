"""도면 표시 줄과 지금 회차를 주문별로 읽는다."""

from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy.orm import object_session

from foms.areas.production_base.service import mark_crew
from models import ProductionPartMark, ProductionRun


def order_marks(db: Any, order_id: int) -> list[ProductionPartMark]:
    """한 주문의 표시 줄을 모두 읽는다(네 공정, 교체된 옛 도면 포함)."""
    return db.query(ProductionPartMark).filter(ProductionPartMark.order_id == int(order_id)).all()


def attached_order_marks(order: Any) -> list[ProductionPartMark]:
    """주문이 붙어 있는 세션으로 그 주문의 표시 줄을 읽는다. 세션을 따로 받지 않는 판정 함수가 쓴다.

    아직 저장 안 한 주문은 빈 목록이다.

    Raises:
        RuntimeError: 저장된 주문이 세션에서 떨어져 있을 때. 빈 목록을 주면 카드 판정이 조용히 건너뛰어진다.
    """
    if getattr(order, "id", None) is None:
        return []
    session = object_session(order)
    if session is None:
        raise RuntimeError(f"order {order.id} is detached — cannot read production part marks")
    return order_marks(session, order.id)


def marks_by_order(db: Any, order_ids: Iterable[int]) -> dict[int, list[ProductionPartMark]]:
    """주문들의 표시 줄을 쿼리 한 번으로 읽어 주문마다 묶는다. 넘긴 id 는 줄이 없어도 빈 목록으로 들어 있다."""
    ids = sorted({int(i) for i in order_ids})
    out: dict[int, list[ProductionPartMark]] = {i: [] for i in ids}
    if not ids:
        return out
    for row in db.query(ProductionPartMark).filter(ProductionPartMark.order_id.in_(ids)).all():
        out.setdefault(int(row.order_id), []).append(row)
    return out


def orders_with_current_run(db: Any, order_ids: Iterable[int]) -> set[int]:
    """그중 지금 생산 회차(``is_current``)가 있는 주문 id. 회차가 없는 생산 단계 주문은 제작대기다."""
    ids = sorted({int(i) for i in order_ids})
    if not ids:
        return set()
    rows = (db.query(ProductionRun.order_id)
            .filter(ProductionRun.order_id.in_(ids), ProductionRun.is_current.is_(True)).all())
    return {int(order_id) for (order_id,) in rows}


def my_old_claims(db: Any, user_id: int, parts: Iterable[str], order_ids: Iterable[int],
                  before: Any) -> list[ProductionPartMark]:
    """밤을 넘긴 내 작업을 읽는다. 작업 필요 줄에서 내 몫이 아직 남았고 내가 ``before``(오늘 한국 0시의 UTC naive) 전에 시작한 줄이다.

    같이 작업하는 사람은 JSON 칸에 있고 PostgreSQL 의 ``@>`` 는 SQLite 로 도는 시험에서 못 쓴다. 그래서 SQL 은 주문 · 공정 · 상태로만
    거르고 사람은 여기서 거른다. 지금 확정 도면인지는 부르는 쪽이 거른다.
    """
    ids = sorted({int(i) for i in order_ids})
    keys = sorted({str(p) for p in parts})
    if not ids or not keys:
        return []
    rows = (db.query(ProductionPartMark)
            .filter(ProductionPartMark.order_id.in_(ids), ProductionPartMark.part.in_(keys),
                    ProductionPartMark.state == "NEED")
            .all())
    return [row for row in rows if _held_since(row, int(user_id), before)]


def _held_since(row: Any, user_id: int, before: Any) -> bool:
    """그 줄에서 내 몫이 아직 작업 중이고 내가 ``before`` 전에 시작했는지."""
    item = mark_crew.find(mark_crew.crew_of(row), user_id)
    if item is None or mark_crew.is_done(item):
        return False
    started = mark_crew.from_iso(item.get("at"))
    return started is not None and started < before
