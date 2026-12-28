"""주문 카드 한 줄 · 표시 도구 · 지나온 길을 옮긴 새 코드가 옛 코드와 같은 답을 내는지 견준다."""

from __future__ import annotations

import copy
import dataclasses
import datetime
import itertools
import json
import logging
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event

from foms.areas.order_rules.schemas import document as new_document
from foms.areas.order_rules.service import card_rows as new_rows
from foms.areas.order_rules.service import display_utils as new_utils
from foms.areas.order_rules.service import timeline as new_timeline
from foms.services import erp_mobile_order_display as old_rows
from foms.services import order_display_utils as old_utils
from foms.services import order_timeline_v3 as old_timeline
from models import Order, OrderAttachment, OrderEvent, User
from tests.postgres._helpers import pg_session
from tests.support.new_names import find

NUMBERS = itertools.count(810_001)
PEOPLE = itertools.count(815_001)
START = datetime.datetime(2026, 12, 16, 9, 0)


def tried(call: Any, *args: Any, **kwargs: Any) -> Any:
    """답이나 오류를 견줄 수 있는 모양으로 돌려준다."""
    try:
        return call(*args, **kwargs)
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error).__name__, str(error)


def as_text(value: Any) -> str:
    """칸 차례까지 견주도록 글로 바꾼다."""
    if dataclasses.is_dataclass(value):
        value = dataclasses.asdict(value)
    return json.dumps(value, ensure_ascii=False, default=repr)


@pytest.mark.parametrize("value", [
    None, "", 0, 7, {}, {"a": 1}, "{", "[1, 2]", "3", '"글"', "null", b'{"color": "w"}',
    '{"option_type": "direct", "details": {"color": "흰색", "handle": "", "product_name": "장", "x": 1}}',
    '{"option_type": "direct", "details": {}}', '{"option_type": "direct", "details": 5}',
    '{"option_type": "direct", "details": null}', '{"option_type": "direct", "details": ["흰색"]}', '{"option_type": "direct", "details": "흰색"}',
    '{"option_type": "direct", "color": "흰"}', '{"option_type": "online", "online_options_summary": "a\\nb"}',
    '{"option_type": "online", "online_options_summary": ""}',
    '{"option_type": "online", "online_options_summary": 3}', '{"option_type": "online"}',
    '{"quote": "견", "color": "", "z": 1}', '{"color": ""}', '{"색상": "흰", "손잡이": "", "z": 2}', '{"색상": ""}',
    '{"z": 1, "y": "a", "w": [1], "v": 1.5}', '{"w": []}', "{}",
])
def test_display_utils(value: Any, caplog: pytest.LogCaptureFixture) -> None:
    for name, home in (("_ensure_dict", new_document), ("format_options_for_display", new_utils)):
        before = tried(getattr(old_utils, name), copy.deepcopy(value))
        after = tried(find(home, name), copy.deepcopy(value))
        assert after == before and type(after) is type(before), (name, value)
    # 목록이 줄마다 부른다. 저장된 글의 모양이 어떻든 오류로 남기지 않는다
    assert not isinstance(value, str) or not [row for row in caplog.records if row.levelno >= logging.ERROR]


def happened(to: Any, hour: int, who: Any, kind: str = "STAGE_CHANGED", **payload: Any) -> SimpleNamespace:
    at = None if hour < 0 else START + datetime.timedelta(hours=hour)
    return SimpleNamespace(event_type=kind, payload={"to": to, **payload}, created_at=at, created_by_user_id=who)


@pytest.mark.parametrize("sd,status,name,received", [
    ({}, None, None, None),
    ({"workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": " 가짜 "}},
      "schedule": {"measurement": {"date": "1"}, "construction": {"date": "2"}, "received": {"date": "d"}},
      "drawing_transfer_history": [{}, {}]}, "AS", "열", "r"),
    ({"schedule": {"received": "글"}, "parties": []}, "COMPLETED", "가짜손님", "2026-12-01"),
    ({"schedule": {"received": {}}}, "DRAWING", "", "2026-12-02"),
])
def test_build_timeline(sd: dict, status: Any, name: Any, received: Any) -> None:
    order = SimpleNamespace(id=1, structured_data=sd, status=status, customer_name=name, received_date=received)
    events = [happened("MEASURE", 1, 1), happened("MEASURE", 2, 2), happened("DRAWING", -1, 2),
              happened("CS", 3, 9, "OTHER", axis="MAIN"), happened("x", 4, 1), happened("RECEIVED", -1, 1)]
    for rows in (events, [], [happened("RECEIVED", 5, 1)]):
        before = old_timeline.build_order_timeline(order, rows, {1: "하나", 2: "둘"})
        after = new_timeline.build_order_timeline(order, rows, {1: "하나", 2: "둘"})
        assert as_text(after) == as_text(before)


def attachment(order_id: int, minute: int, category: str, **fields: Any) -> OrderAttachment:
    values = {"filename": f"f{minute}.png", "file_type": "image", "storage_key": f"orders/{order_id}/f{minute}.png",
              "thumbnail_key": f"orders/{order_id}/thumb_f{minute}.png", "file_size": 1, "item_index": None}
    return OrderAttachment(id=next(NUMBERS), order_id=order_id, category=category,
                           created_at=START + datetime.timedelta(minutes=minute), **{**values, **fields})


def full_sd(order_id: int, writer_id: int, stage: str, items: int) -> dict:
    return {
        "workflow": {"stage": stage},
        "parties": {"customer": {"name": "가짜손님", "phone": "010-0"}, "manager": {"name": "가짜담당", "phone": "02"},
                    "orderer": {"name": "가짜발주"}, "buyer": {"name": "가짜주문", "phone": "031"}},
        "site": {"address_main": "가짜주소"},
        "schedule": {"measurement": {"date": "2026-12-17"}, "construction": {"date": "2026-12-18"},
                     "received": {"date": "2026-12-15"}},
        "items": [{"product_name": "장"}] * items + ["글"],
        "assignments": {"drawing_assignee_user_ids": [writer_id]},
        "drawing_current_files": [],
        "drawing_transfer_history": [{"action": "TRANSFER", "files": [{"key": f"orders/{order_id}/f1.png"}]}],
        "as_drawing": {"rounds": [{"round_id": "r1", "status": "TRANSFERRED",
                                   "files": [{"key": "as/가짜.png"}]}]},
    }


@pytest.fixture
def cards(pg_engine: Any) -> Any:
    """첨부 · 지난 일 · 교체된 옛 도면이 있는 주문 셋과 아무것도 없는 주문 하나."""
    db = pg_session(pg_engine)
    ids = [next(NUMBERS) for _ in range(4)]
    person = next(PEOPLE)
    writer = User(id=person, username=f"r7b{person}", password="x", role="ADMIN", name="지은이")
    db.add(writer)
    sds = [full_sd(ids[0], person, "MEASURE", 1), full_sd(ids[1], person, "CONSTRUCTION", 2),
           full_sd(ids[2], person, "PRODUCTION", 0), {}]
    for number, sd in zip(ids, sds):
        db.add(Order(id=number, received_date="2026-12-16", customer_name="가짜손님", phone="000", address="가짜주소",
                     product="장", structured_data=sd, manager_name="칸담당", measurement_completed=number == ids[0],
                     lat=37.5, lng=127.0))
    db.flush()
    rows = [attachment(ids[0], 1, "drawing"), attachment(ids[0], 2, "Drawing"),
            attachment(ids[0], 3, "measurement", item_index=0), attachment(ids[0], 4, "as", thumbnail_key=None),
            attachment(ids[1], 5, "construction"), attachment(ids[1], 6, "drawing", item_index=1),
            attachment(ids[1], 7, "measurement", item_index=0)]
    rows += [attachment(ids[2], 100 + i, "measurement") for i in range(52)]
    db.add_all(rows)
    for number, count in ((ids[0], 14), (ids[1], 2)):
        for minute in range(count):
            db.add(OrderEvent(id=next(NUMBERS), order_id=number, event_type="STAGE_CHANGED",
                              payload={"to": "MEASURE"}, created_by_user_id=person if minute % 2 else None,
                              created_at=START + datetime.timedelta(minutes=minute)))
    db.commit()
    try:
        yield db, ids, person
    finally:
        db.close()


def sql_of(engine: Any, db: Any, call: Any) -> tuple[str, list[str]]:
    sent: list[str] = []

    def keep(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any) -> None:
        sent.append(f"{statement} {parameters}")

    db.rollback()
    db.expunge_all()
    event.listen(engine, "before_cursor_execute", keep)
    try:
        return as_text(tried(call, db)), sent
    finally:
        event.remove(engine, "before_cursor_execute", keep)


def same(engine: Any, db: Any, before_call: Any, after_call: Any) -> str:
    sql_of(engine, db, before_call)  # 처음 한 번만 읽는 설정을 미리 채운다
    before = sql_of(engine, db, before_call)
    after = sql_of(engine, db, after_call)
    assert after == before
    assert before[1], "SQL 이 하나도 없으면 견준 것이 아니다"
    return before[0]


def test_batch_parts(pg_engine: Any, cards: Any) -> None:
    db, ids, _ = cards
    calls = [
        ("_batch_attachment_counts", (ids,), {}),
        ("_batch_attachment_counts", (ids,), {"categories": frozenset({"drawing", "as"})}),
        ("_batch_mobile_attachment_items", (ids,), {}),
        ("_batch_mobile_attachment_items", (ids + [ids[-1] + 900],), {"limit_per_order": 2}),
        ("_batch_mobile_timeline_events", (ids,), {}),
        ("_batch_mobile_timeline_events", (ids,), {"limit_per_order": 3}),
    ]
    for name, args, kwargs in calls:
        answer = same(pg_engine, db, lambda s: getattr(old_rows, name)(s, *args, **kwargs),
                      lambda s: getattr(new_rows, name)(s, *args, **kwargs))
        assert not answer.startswith('["'), (name, answer)
    listed = lambda s: s.query(Order).filter(Order.id.in_(ids)).order_by(Order.id).all()
    same(pg_engine, db, lambda s: old_rows.drawing_attachment_counts(s, listed(s)),
         lambda s: new_rows.drawing_attachment_counts(s, listed(s)))
    for drawing_only in (False, True):
        answer = same(
            pg_engine, db,
            lambda s: old_rows.build_mobile_queue_batch_context(s, listed(s), drawing_preview_only=drawing_only),
            lambda s: new_rows.build_mobile_queue_batch_context(s, listed(s), drawing_preview_only=drawing_only),
        )
        assert '"timeline_by_order"' in answer


def test_broken_reads() -> None:
    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("끊김")

    db = SimpleNamespace(query=broken)
    for name in ("_batch_attachment_counts", "_batch_mobile_attachment_items", "_batch_mobile_timeline_events"):
        for ids in ([1, 2], []):
            before = tried(getattr(old_rows, name), db, ids)
            after = tried(getattr(new_rows, name), db, ids)
            assert after == before and isinstance(after, dict), (name, ids)


@pytest.mark.parametrize("which", [0, 1, 2, 3])
@pytest.mark.parametrize("batch", [None, False, True])
def test_one_row(pg_engine: Any, cards: Any, which: int, batch: Any) -> None:
    db, ids, person = cards

    def row(module: Any, session: Any) -> Any:
        viewer = session.get(User, person) if which != 2 else None
        order = session.get(Order, ids[which])
        context = None
        if batch is not None:
            context = module.build_mobile_queue_batch_context(session, [order], drawing_preview_only=batch)
        return module.build_mobile_queue_order_row(session, order, viewer, batch_ctx=context)

    answer = same(pg_engine, db, lambda s: row(old_rows, s), lambda s: row(new_rows, s))
    assert answer.startswith('{"id"'), answer
    if which == 0:
        assert '"as_rounds"' in answer and '"board_state"' in answer


def test_timeline_reads(pg_engine: Any, cards: Any) -> None:
    db, ids, _ = cards
    for number in (ids[0], ids[3]):
        same(pg_engine, db, lambda s: old_timeline.load_order_timeline(s, s.get(Order, number)),
             lambda s: new_timeline.load_order_timeline(s, s.get(Order, number)))
