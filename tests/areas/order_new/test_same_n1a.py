"""새 주문 만들기 · 초안 바꾸기 · 초안 첨부 옮기기를 옛 코드와 나란히 돌려 같은지 본다."""

from __future__ import annotations

import datetime
import itertools
import json
import logging
import re
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event

from foms.api import erp_order_draft as old_wizard
from foms.areas.order_new.queries import draft_payload as new_queries
from foms.areas.order_new.service import create as new_create
from foms.areas.order_new.service import draft_attachments as new_files
from foms.areas.order_new.service import draft_payload as new_payload
from foms.services import order_draft_attachments as old_files
from foms.services.orders import order_create as old_create
from models import (
    DomainSideEffectOutbox,
    Order,
    OrderAssignment,
    OrderAttachment,
    OrderEvent,
    OrderItemIdentity,
    User,
)
from tests.postgres._helpers import pg_session
from tests.support.new_names import find

NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)


def dumped(value: Any) -> str:
    """칸 차례까지 견주도록 정렬하지 않고 글자로 만든다."""
    return json.dumps(value, ensure_ascii=False, default=repr)


def outcome(run: Any) -> Any:
    """답이나 오류를 견줄 수 있는 모양으로 돌려준다."""
    try:
        return ("ok", dumped(run()))
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return ("error", type(error).__name__, str(error))


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (old_wizard, new_payload):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)


FULL_ITEM = {
    "product_name": " 붙박이장 ", "internal": "내부", "color": " 흰색", "option_detail": "선반", "handle": "손잡이", "misc": "기타",
    "price": "1,200,000원", "measurement_date": "2026-02-01", "construction_date": "2026-02-10", "extra_input": "더",
    "spec_rows": [{"spec_width": "1000 ", "spec_depth": 600, "spec_height": None}, "틀린 줄", {}],
    "attachments": [{"tmp_key": "order-drafts/1/k/a.jpg", "filename": "a.jpg"}],
}
FULL = {
    "customer_name": " 가상손님 ", "phone": "010-0000-0000", "address": " 서울시 어딘가 ", "orderer": " 발주처 ", "deposit": "300,000",
    "items": [FULL_ITEM, "틀린 품목", {"product_name": "수납장", "price": 500000, "spec_rows": "x", "attachments": "x"}, {}],
    "schedule": {
        "measurement_date": "2026-02-01", "measurement_time": " 10:00 ", "construction_date": "2026-02-10",
        "construction_time": "오후", "load_date": "2026-02-09", "sales_manager": " 영업 ", "construction_manager": "시공",
        "notes": " 메모 ",
    },
    "flags": {"regional_order": True, "regional_construction_type": "하우드", "factory2": 1, "urgent": True, "urgent_reason": " 급함 "},
}
PAYLOADS = [
    {},
    FULL,
    {**FULL, "flags": {"regional_order": False, "urgent": False, "urgent_reason": "남은 값"}},
    {**FULL, "flags": None, "orderer": "", "schedule": {"measurement_time": "10", "construction_time": "11", "load_date": "2026-01-01"}},
    {**FULL, "schedule": {"measurement_date": "틀린 날짜", "construction_date": "  ", "load_date": " "}},
    {**FULL, "schedule": {"measurement_date": "2026-02-01", "measurement_time": "", "construction_date": "2026-02-02"}},
    {"deposit": "900000", "items": [{"price": ""}], "schedule": "x", "flags": {}},
    {"deposit": "900000", "items": [{"price": "100000"}]},
    {"items": "x", "deposit": "없음", "schedule": {"sales_manager": "담당"}},
    {"schedule": {"load_date": "2026-03-01"}, "flags": {"regional_order": True}},
    {"schedule": {"load_date": "2026-03-01"}, "flags": {"factory2": True}},
    {"flags": "글자"},
]


@pytest.mark.parametrize("data", PAYLOADS)
def test_payload_to_structured(data: dict[str, Any]) -> None:
    old = outcome(lambda: old_wizard._draft_payload_to_structured(data))
    assert outcome(lambda: new_payload.draft_payload_to_structured(data)) == old


def test_draft_list_row() -> None:
    for data in PAYLOADS[:-1]:
        row = SimpleNamespace(
            draft_key="k", step=2, updated_at=NOW, expires_at=NOW + datetime.timedelta(days=3),
            payload={"data": data}, send_history={"alimtalk": {"sent": True}},
        )
        assert dumped(new_payload.draft_list_row(row)) == dumped(old_wizard._draft_list_row(row))


KEY_PAYLOADS = [
    None, {}, {"data": None}, {"data": {"items": "x"}},
    {"data": {"items": ["x", {"attachments": "x"}, {"attachments": [
        "x", {}, {"tmp_key": " order-drafts/1/k/a.jpg "}, {"tmp_key": "order-drafts/2/k/b.jpg"}]},
        {"attachments": [{"tmp_key": "order-drafts/1/k/c.jpg"}]}]}},
]


@pytest.mark.parametrize("payload", KEY_PAYLOADS)
def test_attachment_keys_and_cleanup(payload: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    prefix = "order-drafts/1/k/"
    assert new_payload._draft_attachment_tmp_keys(payload, prefix) == old_wizard._draft_attachment_tmp_keys(payload, prefix)
    seen: list[list[Any]] = []
    for module in (old_wizard, new_payload):
        calls: list[Any] = []
        monkeypatch.setattr(module, "enqueue_side_effect", lambda db, _calls=calls, **kw: _calls.append(dumped(kw)))
        row = SimpleNamespace(id=7, order_id=None, payload=payload)
        calls.append(find(module, "_enqueue_draft_attachment_cleanup")(None, 1, "k", row))
        seen.append(calls)
    assert seen[0] == seen[1]


class FakeStorage:
    """부른 차례와 인자를 적는 가짜 저장소."""

    def __init__(self, kind: str, folder: str | None, broken: str | None) -> None:
        self.storage_type, self.upload_folder, self.broken, self.calls = kind, folder, broken, []

    def object_exists(self, key: str) -> bool:
        self.calls.append(("object_exists", key))
        if self.broken and key.endswith(self.broken):
            raise OSError("저장소 실패")
        return "missing" not in key

    def get_file_type(self, filename: str) -> str:
        self.calls.append(("get_file_type", filename))
        return {"jpg": "image", "mp4": "video"}.get(filename.rsplit(".", 1)[-1], "file")


def _ref(name: str, filename: str | None = None, owner: int = 1) -> dict[str, str]:
    return {"tmp_key": f" order-drafts/{owner}/k/{name} ", "filename": f" {filename or name}"}


FILE_ITEMS = [
    "x", {"attachments": None},
    {"attachments": ["x", {}, {"tmp_key": "order-drafts/1/k/a.jpg"}, {"filename": "a.jpg"}, _ref("a.jpg"), _ref("b.jpg", owner=2),
                     {"tmp_key": "order-drafts/1/../2/c.jpg", "filename": "c.jpg"}]},
    {"attachments": [_ref("missing.jpg"), _ref("d.txt"), _ref("e.mp4"), _ref("not-on-disk.jpg")]},
    {"attachments": [_ref("boom.jpg"), _ref("f.jpg")]},
]


@pytest.mark.parametrize("kind,has_folder,broken,items,user_id", [
    ("local", True, None, FILE_ITEMS, 1), ("local", False, None, FILE_ITEMS, 1), ("r2", True, None, FILE_ITEMS, 1),
    ("local", True, "boom.jpg", FILE_ITEMS, 1), ("r2", False, None, FILE_ITEMS, None), ("r2", False, None, [], 1),
    ("r2", False, None, None, 1),
])
def test_promote_attachments(
    kind: str, has_folder: bool, broken: str | None, items: Any, user_id: int | None,
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    (tmp_path / "order-drafts/1/k").mkdir(parents=True)
    for name, size in (("a.jpg", 3), ("e.mp4", 5)):
        (tmp_path / "order-drafts/1/k" / name).write_bytes(b"x" * size)
    seen = []
    for module in (old_files, new_files):
        storage = FakeStorage(kind, str(tmp_path) if has_folder else None, broken)
        monkeypatch.setattr(old_files, "get_storage", lambda _s=storage: _s)
        monkeypatch.setattr("foms.services.storage.get_storage", lambda _s=storage: _s)
        added: list[Any] = []
        db = SimpleNamespace(add=added.append)
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            result = outcome(lambda: module.promote_draft_attachments(db, order_id=9, items=items, user_id=user_id))
        rows = [{c.name: getattr(row, c.name) for c in OrderAttachment.__table__.columns} for row in added]
        seen.append((result, dumped(rows), storage.calls, [r.getMessage() for r in caplog.records]))
    assert seen[0] == seen[1]
    if kind == "local" and has_folder and not broken:
        assert '"file_size": 3' in seen[0][1] and '"file_size": 5' in seen[0][1]


ORDER_IDS = itertools.count(850_001)
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{32}")


def _columns(row: Any, skip: set[str]) -> dict[str, Any]:
    return {c.key: getattr(row, c.key) for c in type(row).__mapper__.column_attrs if c.key not in skip}


def _without_today(text: str) -> str:
    """시험이 고정하지 않는 오늘 시각(할 일 만든 때 · 자동 이벤트)을 지운다. 고정한 NOW 는 그대로 남는다."""
    days = {datetime.datetime.now(), datetime.datetime.now(datetime.UTC), datetime.datetime.now() + datetime.timedelta(hours=9)}
    for day in days:
        text = re.sub(rf"{day:%Y-%m-%d}[T ][0-9:.+]+", "<오늘>", text)
        text = re.sub(rf"datetime\.datetime\({day.year}, {day.month}, {day.day}, [0-9, ]+\)", "<오늘>", text)
    return text


def _make_order(engine: Any, module: Any, name: str, structured: Any, *, erp: bool, address: Any, now: Any) -> Any:
    """새 손님 주문 하나를 만들고, 그때 남은 줄과 SQL 을 번호를 지운 글자로 돌려준다."""
    db = pg_session(engine)
    order_id = next(ORDER_IDS)
    users = [User(id=order_id * 10 + i, username=f"same_n1a_{name}_{order_id}_{i}", password="x", name="작업자", role="STAFF", is_active=True) for i in range(2)]
    db.add_all(users)
    db.commit()
    actor, owner = users[0].id, users[1].id
    fields = {"id": order_id, "received_date": "2026-01-01", "customer_name": "손님", "phone": "010-0000-0000",
              "address": address, "product": "장", "status": "RECEIVED"}
    last_outbox = max((row.id for row in db.query(DomainSideEffectOutbox.id)), default=0)
    db.commit()
    statements: list[str] = []
    commits: list[int] = []

    def note(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", note)
    event.listen(db, "after_commit", lambda _s: commits.append(1))
    try:
        result = outcome(lambda: module.create_order(
            db, actor_user_id=actor, owner_user_id=owner, order_fields=fields,
            structured_data=structured, is_erp_order=erp, now=now,
        ).id == order_id)
    finally:
        event.remove(engine, "before_cursor_execute", note)
    rows: list[Any] = []
    if result[0] == "ok":
        for model, column in ((Order, Order.id), (OrderAssignment, OrderAssignment.order_id), (OrderEvent, OrderEvent.order_id),
                              (OrderItemIdentity, OrderItemIdentity.order_id)):
            for row in db.query(model).filter(column == order_id).order_by(*model.__table__.primary_key.columns) if model is not OrderItemIdentity else db.query(model).filter(column == order_id).order_by(model.item_index):
                skip = {"created_at", "updated_at", "next_attempt_at"} if now is None else set()
                if model is Order:
                    skip |= {"created_at"}  # 모델 기본값이 서버 시각을 넣는다
                elif model is OrderItemIdentity:
                    skip |= {"id", "item_uid", "created_at"}
                elif model is not Order:
                    skip |= {"id"}
                rows.append((model.__name__, _columns(row, skip)))
        event_ids = [row.id for row in db.query(OrderEvent.id).filter(OrderEvent.order_id == order_id)]
        for row in db.query(DomainSideEffectOutbox).filter(DomainSideEffectOutbox.id > last_outbox).order_by(DomainSideEffectOutbox.id):
            assert row.order_event_id in event_ids
            shown = _columns(row, {"id", "order_event_id", "created_at", "updated_at", "next_attempt_at", "available_at"})
            for key in ("dedupe_key", "provider_idempotency_key"):
                shown[key] = re.sub(rf"(?<![0-9]){row.order_event_id}(?![0-9])", "<이벤트>", str(shown[key]))
            rows.append(("outbox", shown))
    db.rollback()
    left = db.query(Order).filter(Order.id == order_id).count()
    db.close()
    text = dumped(rows)
    for number, label in ((order_id, "<주문>"), (actor, "<만든 사람>"), (owner, "<담당>")):
        text = re.sub(rf"(?<![0-9a-f-]){number}(?![0-9a-f-])", label, text)
    return result, UUID.sub("<uuid>", _without_today(text)), statements, len(commits), left


STRUCTURED = [
    None,
    {},
    {"items": [{"product_name": "장", "price": "1000"}, "x", {"product_name": "농"}], "payment": {"deposit": 100}},
    {"source": "PARTNER", "parties": {"orderer": {"name": "협력사"}}, "workflow": {"stage": " RECEIVED "}},
    {"workflow": {"stage": "  ", "stage_updated_at": "2025-01-01T00:00:00"}, "quests": "x", "items": "x"},
    {"workflow": {"stage": "MEASURE"}, "quests": [{"stage": "MEASURE", "n": 1}], "flags": {"urgent": True}},
    {"workflow": {"stage": "없는 단계"}, "quests": ["x"], "production": {"factory_done": True},
     "shipment": {"packing": {"a": 1}}, "drawing_factory": "x", "schedule": {"measurement": {"date": "틀림"}}},
]


@pytest.mark.parametrize("structured", STRUCTURED)
@pytest.mark.parametrize("erp,address", [(True, "서울"), (False, "-")])
def test_create_order(pg_engine: Any, structured: Any, erp: bool, address: str) -> None:
    before = dumped(structured)
    old = _make_order(pg_engine, old_create, "old", structured, erp=erp, address=address, now=NOW)
    new = _make_order(pg_engine, new_create, "new", structured, erp=erp, address=address, now=NOW)
    assert new == old
    assert old[0][0] == "ok" and old[3] == 0 and old[4] == 0
    assert dumped(structured) == before


@pytest.mark.parametrize("address", ["", "  ", "부산"])
def test_create_order_address_and_clock(pg_engine: Any, address: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (old_create, new_create):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
    old = _make_order(pg_engine, old_create, "old", {"items": []}, erp=True, address=address, now=None)
    new = _make_order(pg_engine, new_create, "new", {"items": []}, erp=True, address=address, now=None)
    assert new == old
    assert ('"outbox"' in old[1]) == (address == "부산")


def test_resubmit_lookup_uses_same_event_name() -> None:
    assert new_queries.CREATED_EVENT == old_create.CREATED_EVENT == new_create.CREATED_EVENT


def test_one_create_error_class() -> None:
    """주문 만들기 오류는 본체가 하나라서 옛 코드의 except 로도 잡힌다."""
    from foms.areas.order_new.service import page_form

    assert page_form.OrderCreateError is old_create.OrderCreateError
    assert new_create.OwnerPolicyError is old_create.OwnerPolicyError
