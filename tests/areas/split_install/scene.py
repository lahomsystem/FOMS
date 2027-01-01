"""분할시공 주문 한 건: 제품 셋과 도면 셋. 냉장고장만 뒷날 시공한다."""

from __future__ import annotations

from typing import Any, Optional

from db import db_session
from foms.services.orders.drawing_fix import fix_ident
from models import Order, ProductionInspectPhoto
from tests.support.drawing_fix_transfer_seed import key, make_order

FRIDGE, BAR, POWDER, HANGER = (f"00000000-0000-4000-8000-{n:012d}" for n in (1, 2, 3, 4))
FIRST, SECOND = "2026-12-28", "2027-01-06"


def split_order(stage: str = "PRODUCTION", *, linked: bool = True, done: tuple[str, ...] = (), hanger: bool = False,
                days: Optional[dict[str, str]] = None, **extra: Any) -> int:
    """``done`` 은 시공 끝 표시가 있는 제품, ``days`` 는 제품마다 따로 정한 시공일이다."""
    days = {FRIDGE: SECOND} if days is None else days
    named = [(FRIDGE, "냉장고장"), (BAR, "홈바장"), (POWDER, "파우더장")] + ([(HANGER, "시스템행거")] if hanger else [])
    items = [{"uid": uid, "product_name": name, "quantity": 1, "construction_date": days.get(uid, ""),
              **({"no_drawing": True} if uid == HANGER else {})} for uid, name in named]
    oid = make_order(3, stage=stage, extra={
        "items": items, "schedule": {"construction": {"date": FIRST}},
        "item_construction_done": {uid: {"date": FIRST, "at": f"{FIRST}T18:00:00+09:00", "source": "visit"} for uid in done}, **extra})
    order = db_session.get(Order, oid)
    doc = dict(order.structured_data)
    doc["drawing_current_files"] = [
        {**{k: v for k, v in row.items() if k != "sheet_id"}, **({"item_uids": [uid]} if linked else {})}
        for row, uid in zip(doc["drawing_current_files"], (FRIDGE, BAR, POWDER), strict=True)]
    order.structured_data = doc
    db_session.commit()
    return oid


def order_of(oid: int) -> Order:
    return db_session.get(Order, oid)


def drawing(oid: int, number: int) -> str:
    """``number`` 번 도면의 key."""
    return key(oid, f"s{number - 1}")


def inspect_photo(oid: int, number: int, name: str) -> None:
    """``number`` 번 도면의 공장 검수 사진 한 장."""
    entry = order_of(oid).structured_data["drawing_current_files"][number - 1]
    db_session.add(ProductionInspectPhoto(order_id=oid, drawing_ident=fix_ident(entry), drawing_key=entry["key"], factory=1, file_size=1,
                                          storage_key=f"orders/{oid}/inspect/{name}.jpg", filename=f"{name}.jpg", created_by_name="검수가짜"))
    db_session.commit()
