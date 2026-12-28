"""품목 줄 읽기 · 품목 uid · 문서 견주기를 옮긴 새 코드가 옛 코드와 같은 답을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import datetime
import itertools
import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event

from foms.areas.order_rules.queries import product_items as new_one
from foms.areas.order_rules.service import diff as new_diff
from foms.areas.order_rules.service import item_uid as new_uid
from foms.areas.order_rules.service import product_items as new_many
from foms.services import erp_product_items as old_items
from foms.services.orders import structured_diff as old_diff
from foms.services.orders import structured_item_uid as old_uid
from foms.services.shipment.item_load import item_load_map
from models import Order, OrderAttachment
from tests.postgres._helpers import pg_session

ORDER_IDS = itertools.count(750_001)

DOCUMENTS: tuple[Any, ...] = (
    {"items": [{"width": "1", "spec_depth": "2", "height": "", "spec_height": "3"}, "글자", {"spec_width": "9", "depth": "4"}]},
    {"products": {"product_name": "하나뿐인 장"}},
    {"items": [], "product_items": [{"product_name": "셋째 칸"}]},
    '{"items": [{"product_name": "글자로 저장"}]}',
    "깨진 글{",
    None,
    {},
)

# (품목 자리, 갈래). 만든 차례대로 시각이 늦어진다.
ATTACHMENTS = ((0, "measurement"), (None, "photo"), (-1, "measure_photo"), (1, "measure_photo"), (99, "photo"),
               (0, "drawing"), (0, "photo"), (1, "as"))


def _make_orders(db: Any) -> list[Order]:
    orders = [
        Order(id=next(ORDER_IDS), received_date="2026-01-01", customer_name="손님", phone="010-0000-0000", address="서울",
              product="장", structured_data=copy.deepcopy(document))
        for document in DOCUMENTS
    ]
    db.add_all(orders)
    db.flush()
    start = datetime.datetime(2026, 1, 1, 9, 0)
    for order in orders[:-1]:
        for n, (index, category) in enumerate(ATTACHMENTS):
            db.add(OrderAttachment(order_id=order.id, filename=f"{n}.jpg", file_type="image", category=category,
                                   item_index=index, storage_key=f"k/{order.id}/{n}", created_at=start + datetime.timedelta(minutes=n)))
    db.commit()
    return orders


def _run(db: Any, call: Any) -> tuple[Any, list[str]]:
    """부른 답과 그동안 나간 SQL 글을 함께 돌려준다."""
    sent: list[str] = []

    def keep(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any) -> None:
        sent.append(f"{statement} {parameters}")

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", keep)
    try:
        return call(), sent
    finally:
        event.remove(engine, "before_cursor_execute", keep)


def test_product_items_on_rows(pg_engine: Any) -> None:
    db = pg_session(pg_engine)
    try:
        orders = _make_orders(db)
        for order in [*orders, None]:
            if order is not None:
                db.refresh(order)
            before = _run(db, lambda: old_items.build_product_items_for_order(db, order))
            after = _run(db, lambda: new_one.build_product_items_for_order(db, order))
            assert after == before
        seen = []
        for code in (old_items, new_many):
            for order in orders:
                db.refresh(order)
            _answer, sent = _run(db, lambda code=code: code.build_product_items_for_orders(db, orders))
            seen.append(([order.product_items for order in orders], sent))
        assert seen[0] == seen[1]
        first = seen[1][0][0]
        assert [p["filename"] for p in first[0]["measurement_images"]] == ["6.jpg", "0.jpg"]
        assert [p["filename"] for p in first[1]["measurement_images"]] == ["3.jpg"]
    finally:
        db.close()


class _Rows:
    """첨부를 돌려주기만 하는 가짜 DB(표에는 못 넣는 품목 자리 값을 시험한다)."""

    def __init__(self, rows: list[Any]) -> None:
        self.rows = rows

    def query(self, *_what: Any) -> "_Rows":
        return self

    def filter(self, *_what: Any) -> "_Rows":
        return self

    def order_by(self, *_what: Any) -> "_Rows":
        return self

    def all(self) -> list[Any]:
        return self.rows


def _fake_rows(order_id: int | None) -> list[Any]:
    values = ("0", "글자", [], -3, None, 0, 1, 2)
    return [SimpleNamespace(order_id=order_id, filename=f"{n}.jpg", storage_key=f"s{n}", item_index=value)
            for n, value in enumerate(values)] + [SimpleNamespace(order_id=order_id, filename="x", storage_key="x")]


@pytest.mark.parametrize("ids", [(1, 2), (1, None), (None, 0), ()])
def test_product_items_without_numbers(ids: tuple[Any, ...]) -> None:
    def orders() -> list[Any]:
        return [SimpleNamespace(id=number, structured_data={"items": [{"n": 1}, {"n": 2}]}) for number in ids] + (
            [SimpleNamespace(structured_data={"items": [{}]})] if ids else [])

    seen = []
    for code in (old_items, new_many):
        rows = orders()
        code.build_product_items_for_orders(_Rows(_fake_rows(1)), rows)
        seen.append([getattr(order, "product_items", "없음") for order in rows])
    assert seen[0] == seen[1]
    for order in orders():
        assert (new_one.build_product_items_for_order(_Rows(_fake_rows(1)), order)
                == old_items.build_product_items_for_order(_Rows(_fake_rows(1)), order))


A, B, C, D = (str(uuid.UUID(int=n)) for n in (1, 2, 3, 4))


def _items(*uids: Any) -> dict[str, Any]:
    return {"items": [{"product_name": f"장{n}", **({"uid": uid} if uid else {})} for n, uid in enumerate(uids)]}


@pytest.mark.parametrize(("old", "new"), [
    (_items(A, B), _items(None, A, B)),
    (_items(A, B), _items(B, B, None)),
    (_items(A, B), _items(C, None)),
    (_items(A, None, C), _items(None, None, None, None)),
    (_items(A, B), _items(None, A)),
    (_items(), _items("짧음", D)),
    (None, _items(A)),
    (_items(A), _items()),
    (_items(A), "글"),
])
def test_item_uids(monkeypatch: pytest.MonkeyPatch, old: Any, new: Any) -> None:
    seen = []
    for code in (old_uid, new_uid):
        fresh = itertools.count(100)
        monkeypatch.setattr(uuid, "uuid4", lambda fresh=fresh: uuid.UUID(int=next(fresh)))
        document = copy.deepcopy(new)
        seen.append((code.ensure_item_uids(old, document), repr(document)))
    assert seen[0] == seen[1]


def _loaded(uids: tuple[Any, ...], loads: tuple[int, ...]) -> dict[str, Any]:
    """품목마다 상차지를 적어 둔 문서."""
    document = _items(*uids)
    refs = list(item_load_map(document))
    document["shipment"] = {"item_load": dict(zip(refs, loads))}
    return document


@pytest.mark.parametrize(("old", "new"), [
    (_loaded((A, B), (1, 1)), _loaded((C, A, B), (1, 2, 12))),
    (_loaded((None, None), (1, 2)), _loaded((A, B, C), (2, 2, 1))),
    (_loaded((A, B), (2, 1)), _items(A, B)),
    (_items(A), _items(A)),
    ({"payment": {"deposit": "1,000"}, "flags": {"factory2": True}}, {"payment": {"deposit": 2000}}),
])
def test_differences(old: Any, new: Any) -> None:
    before = old_diff.diff_structured(old, new)
    after = new_diff.diff_structured(old, new)
    assert repr(tuple(after)) == repr(tuple(before))


def test_load_change_is_listed() -> None:
    changes = new_diff.diff_structured(_loaded((A, B), (1, 1)), _loaded((A, B), (1, 2))).changes
    assert [change["path"] for change in changes] == ["items.1.load"]
