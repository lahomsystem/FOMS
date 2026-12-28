"""전화와 주소로 같은 고객의 열린 주문을 찾는다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import and_, or_, select

from foms.services.common.address_query import same_unit_address, unit_address_key
from foms.services.phone_search import split_phone_pieces
from models import Order, OrderScheduleDate

#: 완료 단계(옛 한글 값 · 따옴표가 붙은 옛 값 포함 — :meth:`models.Order.dashboard_active_filter` 와 같은 묶음).
#: 단계 칸이 빈 옛 주문은 상태 칸이 이 값이면 완료다.
DONE_STAGE_CODES = (
    "COMPLETED", "AS_COMPLETED", '"COMPLETED"', '"AS_COMPLETED"', "완료", "AS완료", '"완료"', '"AS완료"',
)

#: 전화번호 하나로 찾을 때 읽는 주문 수의 상한.
_PHONE_SCAN_CAP = 50

#: 주소 축이 읽는 줄 상한 — 도로명 포함 검색이라 같은 길의 다른 집이 섞여 들어온다.
_ADDRESS_SCAN_CAP = 200

_COLUMNS = (
    Order.id,
    Order.erp_stage_code,
    Order.status,
    Order.customer_name,
    Order.address,
    Order.erp_phone_digits,
)


def read_open_orders(exclude_order_id: Optional[int], scope_clause: Any):
    """진행 중 주문 고르기(칸만) — 전화 · 주소 조건과 상한은 부르는 쪽이 더한다."""
    stmt = select(*_COLUMNS).where(
        Order.active_filter(),
        Order.is_erp_order.is_(True),
        or_(
            Order.erp_stage_code.notin_(DONE_STAGE_CODES),
            and_(
                Order.erp_stage_code.is_(None),
                or_(Order.status.is_(None), Order.status.notin_(DONE_STAGE_CODES)),
            ),
        ),
    )
    if exclude_order_id:
        stmt = stmt.where(Order.id != int(exclude_order_id))
    if scope_clause is not None:
        stmt = stmt.where(scope_clause)
    return stmt.order_by(Order.id.desc())


def orders_by_phone(db: Any, base: Any, phones: tuple[str, ...]) -> list[Any]:
    """그 번호가 든 진행 중 주문(새 주문 먼저). 포함 검색 뒤 번호 조각이 정확히 같은 줄만 남긴다."""
    found: list[Any] = []
    for piece in phones:
        rows = db.execute(
            base.where(Order.erp_phone_digits.contains(piece))  # perf-ok: ix_orders_erp_phone_digits_trgm
            .limit(_PHONE_SCAN_CAP)
        ).all()
        found.extend(row for row in rows if piece in split_phone_pieces(row.erp_phone_digits))
    return found


def orders_by_address(db: Any, base: Any, address: Any) -> list[Any]:
    """같은 집의 진행 중 주문. 호수가 없거나 적힌 시 · 구가 다른 주소는 남의 집으로 본다."""
    key = unit_address_key(address)
    if key is None or not same_unit_address(address, address):  # 자기와 견주면 호수가 있는지만 남는다
        return []
    rows = db.execute(
        base.where(Order.address.contains(key[0]))  # perf-ok: ix_orders_address_trgm
        .limit(_ADDRESS_SCAN_CAP)
    ).all()
    return [row for row in rows if same_unit_address(address, row.address)]


def construction_dates(db: Any, order_ids: list[int]) -> dict[int, list[str]]:
    """주문별 시공일 전부(날짜순 · 겹침 없이). 납작 칸은 첫 날짜만 담아 이틀 시공을 한 날로 보여 준다."""
    if not order_ids:
        return {}
    rows = db.execute(
        select(OrderScheduleDate.order_id, OrderScheduleDate.date).where(
            OrderScheduleDate.order_id.in_(order_ids),
            OrderScheduleDate.kind == "construction",
        )
    ).all()
    dates: dict[int, set[str]] = {}
    for order_id, date in rows:
        if date:
            dates.setdefault(int(order_id), set()).add(str(date))
    return {order_id: sorted(values) for order_id, values in dates.items()}
