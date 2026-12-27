"""주문 카드의 첨부 · 상세 · 표시를 옮긴 새 코드가 옛 코드와 같은 답을 내는지 견준다."""

from __future__ import annotations

import copy
import datetime
import itertools
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event

from foms.areas.order_rules.service import card_attachments as new_files
from foms.areas.order_rules.service import card_badges as new_badges
from foms.areas.order_rules.service import card_detail as new_detail
from foms.services import erp_mobile_order_display as old
from models import Order, OrderAttachment, OrderEvent, User
from tests.postgres._helpers import pg_session
from tests.support.new_names import find

NUMBERS = itertools.count(780_001)
START = datetime.datetime(2026, 12, 16, 9, 0)


def tried(call: Any, *args: Any, **kwargs: Any) -> Any:
    """답이나 오류를 견줄 수 있는 모양으로 돌려준다."""
    try:
        return call(*args, **kwargs)
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error).__name__, str(error)


def assert_same(name: str, new: Any, *args: Any, **kwargs: Any) -> Any:
    before = tried(getattr(old, name), *copy.deepcopy(args), **copy.deepcopy(kwargs))
    after = tried(find(new, name), *copy.deepcopy(args), **copy.deepcopy(kwargs))
    assert after == before, (name, args, kwargs)
    return before


def attachment(order_id: int, minute: int, category: str, **fields: Any) -> OrderAttachment:
    values = {"filename": f"f{minute}.png", "file_type": "image", "storage_key": f"orders/{order_id}/f{minute}.png",
              "thumbnail_key": f"orders/{order_id}/thumb_f{minute}.png", "file_size": 1, "item_index": None}
    return OrderAttachment(id=next(NUMBERS), order_id=order_id, category=category,
                           created_at=START + datetime.timedelta(minutes=minute), **{**values, **fields})


@pytest.fixture
def cards(pg_engine: Any) -> Any:
    """첨부 · 지난 일 · 교체된 옛 도면이 있는 주문 둘과 아무것도 없는 주문 하나."""
    db = pg_session(pg_engine)
    ids = [next(NUMBERS) for _ in range(3)]
    old_key = f"orders/{ids[0]}/f1.png"
    sd = {"drawing_current_files": [], "drawing_transfer_history": [
        {"action": "TRANSFER", "files": [{"key": old_key}]}]}
    for number in ids:
        db.add(Order(id=number, received_date="2026-12-16", customer_name="가짜손님", phone="000", address="가짜주소",
                     product="장", structured_data=sd if number == ids[0] else {}))
    writer = User(id=next(NUMBERS), username=f"r7a{ids[0]}", password="x", role="STAFF", name="지은이")
    db.add(writer)
    db.flush()
    rows = [attachment(ids[0], 1, "drawing"), attachment(ids[0], 2, "Drawing"),
            attachment(ids[0], 3, "measurement", item_index=0), attachment(ids[0], 4, "as", thumbnail_key=None),
            attachment(ids[0], 5, "construction", file_type="file", filename="a.pdf"),
            attachment(ids[0], 6, "production", filename="", file_type="image"),
            attachment(ids[0], 7, "measurement", storage_key="", thumbnail_key=None),
            attachment(ids[1], 8, "measurement"), attachment(ids[1], 9, "drawing", item_index=3)]
    db.add_all(rows)
    for minute in range(14):
        db.add(OrderEvent(id=next(NUMBERS), order_id=ids[0], event_type="STAGE_CHANGED", payload={"to": "MEASURE"},
                          created_by_user_id=writer.id if minute % 2 else None,
                          created_at=START + datetime.timedelta(minutes=minute)))
    db.commit()
    try:
        yield db, ids, sd
    finally:
        db.close()


def sql_of(engine: Any, db: Any, call: Any, *args: Any, **kwargs: Any) -> tuple[Any, list[str]]:
    sent: list[str] = []

    def keep(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any) -> None:
        sent.append(f"{statement} {parameters}")

    db.rollback()
    db.expunge_all()
    event.listen(engine, "before_cursor_execute", keep)
    try:
        return tried(call, db, *args, **kwargs), sent
    finally:
        event.remove(engine, "before_cursor_execute", keep)


def same_reads(engine: Any, db: Any, name: str, new: Any, *args: Any, **kwargs: Any) -> Any:
    before = sql_of(engine, db, getattr(old, name), *args, **kwargs)
    after = sql_of(engine, db, find(new, name), *args, **kwargs)
    assert after == before, (name, args, kwargs)
    return before


def test_attachment_reads(cards: Any, pg_engine: Any) -> None:
    db, ids, sd = cards
    events, _ = same_reads(pg_engine, db, "mobile_timeline_events", new_files, ids[0])
    assert len(events) == 12
    same_reads(pg_engine, db, "mobile_timeline_events", new_files, ids[0], limit=3)
    name = "batch_resolve_queue_attachment_preview_items"
    for kwargs in ({}, {"limit_per_order": 2}, {"categories": frozenset({"drawing"})},
                   {"categories": frozenset({"as", "drawing"}), "limit_per_order": 1},
                   {"structured_data_by_order": {ids[0]: {}}}):
        answer, sent = same_reads(pg_engine, db, name, new_files, ids, **kwargs)
        assert answer[ids[0]]
        assert len(sent) <= 2  # 주문이 몇 건이든 첨부 한 번, 모자란 문서 한 번
    same_reads(pg_engine, db, name, new_files, [])
    for order_id, kwargs in itertools.product(ids, ({}, {"limit": 2}, {"structured_data": {}})):
        same_reads(pg_engine, db, "mobile_attachment_items", new_detail, order_id, **kwargs)
    assert same_reads(pg_engine, db, "mobile_attachment_items", new_detail, ids[0])[0]
    for order_id in ids:
        same_reads(pg_engine, db, "_attachment_count", new_badges, order_id)
        same_reads(pg_engine, db, "_single_attachment_count", new_badges, order_id, sd)
    assert same_reads(pg_engine, db, "_single_attachment_count", new_badges, ids[0], sd)[0] == 6


class Broken:
    """읽으려 하면 실패하는 세션."""

    identity_map: dict[Any, Any] = {}

    def query(self, *_args: Any) -> Any:
        raise RuntimeError("끊김")


def test_read_failures() -> None:
    for name, new, args in (("mobile_timeline_events", new_files, (1,)),
                            ("batch_resolve_queue_attachment_preview_items", new_files, ([1],)),
                            ("mobile_attachment_items", new_detail, (1,)),
                            ("_attachment_count", new_badges, (1,)),
                            ("_single_attachment_count", new_badges, (1, {}))):
        kwargs = {"structured_data": {}} if name == "mobile_attachment_items" else {}
        assert find(new, name)(Broken(), *args, **kwargs) == getattr(old, name)(Broken(), *args, **kwargs)


def test_discount_failure_keeps_count(cards: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    db, ids, sd = cards

    def boom(*_args: Any) -> Any:
        raise RuntimeError("빼기 실패")

    monkeypatch.setattr(old, "discount_superseded_drawing_rows", boom)
    monkeypatch.setattr(new_badges, "discount_superseded_drawing_rows", boom)
    assert new_badges.single_attachment_count(db, ids[0], sd) == old._single_attachment_count(db, ids[0], sd) == 7


PRICES = [None, "", 0, 1200000, "1200000.7", "협의", "nan"]
ITEMS = [
    {}, {"items": None}, {"items": "글"}, {"items": [1, "x"]},
    {"items": [{"name": "하나", "spec_width": "10", "width": 20, "price": 5000}]},
    {"items": [{}, "x", {"product_name": "둘", "규격": " 큰것 ", "interior": "안", "option": "옵", "install_notes": "비고"},
               {"standard": "표준", "extra_input": "  ", "internal": "내", "color": "흰", "handle": "손", "misc": "기타",
                "option_detail": "상세", "cancelled": True}] + [{"spec": "s"}] * 9},
] + [{"items": [{"price": price}]} for price in PRICES]
FILES = [None, [], [{"item_index": 0, "category": "as"}, {"item_index": None, "category": "drawing"},
                    {"item_index": "x"}, {"item_index": 7, "category": "딴것"}]]


def test_product_items() -> None:
    for sd, files, kwargs in itertools.product(ITEMS, FILES, ({}, {"limit": 1})):
        assert_same("mobile_product_items", new_detail, sd, files, **kwargs)


BALANCES = [None, "", 0, -5, 700000, "-1,229,000", "1,229,000원", " -12 ", "미정", "-미정", [1]]


def amount_documents() -> Any:
    for value in BALANCES:
        yield {"totals": {"final_amount": value}}
        yield {"totals": {"balance_amount": value}}
        yield {"pricing": {"balance": value}}
        yield {"totals": {"balance": value}, "balance": value}
        yield {"balance": value}
        yield {"contract_amount": value}
        yield {"pricing": {"contract_total": value, "deposit": value}}
        yield {"totals": {"deposit": value}, "pricing": {"total": value}}
    for price, deposit, discount, free in itertools.product(
            (None, 0, 100000), (None, 0, 50000, 300000), (None, 10000), (None, 7000)):
        yield {"items": [{"price": price}], "totals": {"deposit_amount": deposit},
               "pricing": {"deposit_amount": deposit, "discount_amount": discount, "free_input_amount": free}}
        yield {"items": [{"price": price}], "payment": {"deposit": deposit, "discount": discount, "free_input": free}}
    yield {"totals": "x", "pricing": "y"}
    yield {"contract_amount": float("inf")}


def test_amount_summary() -> None:
    for sd in amount_documents():
        assert_same("mobile_amount_summary", new_detail, sd)


def test_badges_and_phone(monkeypatch: pytest.MonkeyPatch) -> None:
    stages = [None, "", "CS", "실측", "주문접수", "고객컨펌", "MEASURE", "DRAWING", "COMPLETED", "없는 단계"]
    for stage in stages:
        for name in ("stage_badge_modifier", "stage_badge_label", "_normalize_queue_stage_code"):
            assert_same(name, new_badges, stage)
    attachment_like = SimpleNamespace(storage_key="a/b.png", thumbnail_key="a/t.png", file_type="image",
                                      filename="b.png", category="as")
    for name in ("_attachment_small_url", "_queue_preview_item_from_attachment"):
        assert_same(name, new_files, attachment_like)
    for parties, manager_name in itertools.product(
            (None, "글", {}, {"manager": "이름"}, {"manager": 3}, {"manager": {"name": "갑", "phone": " 1 "}}),
            ("", "-", "을")):
        assert_same("resolve_manager_phone_for_queue", new_badges, parties, manager_name=manager_name,
                    order=SimpleNamespace(manager_name="병"), manager_phone_map={"갑": "010", "을": "011"})
