"""첨부 치우기: 버려둔 올리기 · 완전히 지운 주문의 파일 · 줄 서 있던 파일 지우기를 옛 함수와 새 함수로 돌려 견준다."""
from __future__ import annotations

import datetime
import inspect
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

import foms.areas.attachments.service.expiry as new_expiry
import foms.areas.attachments.service.order_cleanup as new_order
import foms.areas.attachments.service.storage_delete as new_delete
import foms.services.order_storage_cleanup as old_order
import foms.services.storage_delete_handler as old_delete
import foms.services.upload_cleanup as old_expiry
from foms.core.db import hold_lock
from foms.services.orders.drawing_wizard_pending import DrawingWizardPendingError
from models import (
    Base, DomainSideEffectOutbox, DrawingWizardPending, Order, OrderAttachment, OrderEvent, OrderItemIdentity, UploadDraft, UploadTicket,
)

NOW = datetime.datetime(2026, 12, 16, 5, 0)
MINUTE = datetime.timedelta(minutes=1)
TABLES = (UploadTicket, UploadDraft, DomainSideEffectOutbox, DrawingWizardPending)


def _engine(tmp_path, name):
    engine = create_engine(f"sqlite:///{tmp_path / name}.db")
    Base.metadata.create_all(engine)
    return engine


def _rows(engine):
    with Session(engine) as db:
        return [[tuple(str(getattr(row, column.key)) for column in table.__table__.columns if column.key not in ("created_at", "updated_at"))
                 for row in db.query(table).order_by(table.id)] for table in TABLES]


def _order(db, **more):
    order = Order(received_date="2026-12-16", customer_name="홍길동", phone="010-0000-0000", address="서울", product="장", status="RECEIVED", **more)
    db.add(order)
    db.flush()
    return order


def _ticket(order, name, expires, **more):
    return UploadTicket(order_id=order.id, object_key=f"tickets/{name}.jpg", filename=f"{name}.jpg", file_type="image", expires_at=expires, **more)


def _left_behind(db):
    """기한이 지난 것 · 꼭 지금 끝나는 것 · 남은 것 · 이미 끝난 것 · 품목이 없어진 것."""
    order = _order(db)
    db.add_all([OrderItemIdentity(id=f"item-{on}", order_id=order.id, item_index=int(on), is_active=on) for on in (True, False)])
    db.flush()
    db.add_all([
        _ticket(order, "late", NOW - MINUTE), _ticket(order, "later", NOW - 2 * MINUTE), _ticket(order, "edge", NOW),
        _ticket(order, "live", NOW + MINUTE, item_id="item-True"), _ticket(order, "gone", NOW + MINUTE, item_id="item-False"),
        _ticket(order, "done", NOW - MINUTE, state="COMPLETED"),
        UploadDraft(order_id=order.id, kind="as_cycle", expires_at=NOW - MINUTE, object_keys=["drafts/1.jpg", "drafts/2.jpg"]),
        UploadDraft(order_id=order.id, kind="as_cycle", expires_at=NOW - 2 * MINUTE, object_keys=[]),
        UploadDraft(order_id=order.id, kind="as_cycle", expires_at=NOW - 2 * MINUTE, object_keys=None),
        UploadDraft(order_id=order.id, kind="as_cycle", expires_at=NOW, object_keys=["drafts/3.jpg"]),
        UploadDraft(order_id=order.id, kind="as_cycle", expires_at=NOW - MINUTE, state="CANCELLED", object_keys=["drafts/4.jpg"])])


@pytest.fixture
def pair(tmp_path):
    """옛 함수와 새 함수가 쓸, 처음 자료가 같은 DB 두 벌."""
    engines = [_engine(tmp_path, name) for name in ("old", "new")]
    yield engines
    for engine in engines:
        engine.dispose()


def _fill(pair, seed):
    for engine in pair:
        with Session(engine) as db:
            seed(db)
            db.commit()


def _scan_and_listen(module, engine, more):
    """한 번 치우고, 답과 DB 에 보낸 글을 돌려준다."""
    asked = []

    def hear(_conn, _cursor, statement, *_rest):
        asked.append(statement)

    event.listen(engine, "before_cursor_execute", hear)
    try:
        return module.run_upload_expiry_scan_once(engine, now_fn=lambda: NOW, **more), asked
    finally:
        event.remove(engine, "before_cursor_execute", hear)


def _scan(pair, **more):
    (old, old_asked), (new, new_asked) = (_scan_and_listen(module, engine, more) for module, engine in zip((old_expiry, new_expiry), pair))
    assert old == new
    assert old_asked == new_asked
    assert _rows(pair[0]) == _rows(pair[1])
    return new


@pytest.mark.parametrize("limit", [100, 2, 1])
def test_scan_expires_the_same_rows(pair, limit):
    _fill(pair, _left_behind)
    first = _scan(pair, limit=limit)
    assert first["tickets_expired"] == min(3, limit) and first["skipped"] == 0
    for _again in range(3):
        last = _scan(pair, limit=limit)
    assert last == {"skipped": 0, "tickets_expired": 0, "drafts_expired": 0, "storage_deletes": 0}
    assert len(_rows(pair[1])[2]) == 5


def test_scan_keeps_nothing_when_it_breaks_midway(pair, monkeypatch):
    _fill(pair, _left_behind)
    before = _rows(pair[1])

    def broken(*_args, **_more):
        raise RuntimeError("막힘")

    for module, engine in zip((old_expiry, new_expiry), pair):
        monkeypatch.setattr(module, "_claim_expired_drafts", broken)
        with pytest.raises(RuntimeError):
            module.run_upload_expiry_scan_once(engine, now_fn=lambda: NOW)
        assert _rows(engine) == before
    monkeypatch.undo()
    assert _scan(pair)["tickets_expired"] == 3  # 틀어진 뒤에도 잠금이 풀려 있다


def test_scan_steps_back_while_another_server_is_scanning(pair):
    _fill(pair, _left_behind)
    before = _rows(pair[1])
    with Session(pair[1]) as other, hold_lock(other, old_expiry._UPLOAD_EXPIRY_LOCK_KEY.removeprefix("foms:")) as held:
        assert held
        assert new_expiry.run_upload_expiry_scan_once(pair[1], now_fn=lambda: NOW) == {
            "skipped": 1, "tickets_expired": 0, "drafts_expired": 0, "storage_deletes": 0}
    assert _rows(pair[1]) == before


def test_scan_reads_the_same_number_at_once_and_knows_postgres():
    old, new = (inspect.signature(module.run_upload_expiry_scan_once).parameters["limit"].default for module in (old_expiry, new_expiry))
    assert old == new
    for name in ("postgresql", "sqlite"):
        engine = SimpleNamespace(dialect=SimpleNamespace(name=name))
        assert old_expiry._is_pg(engine) is new_expiry._is_pg(engine) is (name == "postgresql")


def _purged_orders(db):
    urls = ("/api/files/view/blueprints/bp.png", " /api/files/view//b/2.png ", "/api/files/view/../secret.png", "https://else.test/a.png", None)
    drawings = ({"drawing_current_files": [{"key": " old/1.pdf "}, "bad", {"key": "a/../b.pdf"}, {"key": None}, {}]}, None, {"drawing_current_files": None}, {}, {})
    for number, (url, data) in enumerate(zip(urls, drawings), 1):
        order = _order(db, blueprint_image_url=url, structured_data=data)
        for key, small in ((f"orders/{order.id}/a.jpg", f"small/{number}.jpg"), (f"else/{number}.jpg", None), (f"orders/{order.id}0/a.jpg", "")):
            db.add(OrderAttachment(order_id=order.id, filename="a.jpg", file_type="image", category="measurement", file_size=1,
                                   storage_key=key, thumbnail_key=small))
        db.add_all([_ticket(order, f"t{number}", NOW),
                    UploadDraft(order_id=order.id, kind="as_cycle", expires_at=NOW, object_keys=[f"drafts/{number}.jpg", 3, "", None]),
                    UploadDraft(order_id=order.id, kind="as_cycle", expires_at=NOW, object_keys=None),
                    DrawingWizardPending(order_id=order.id, object_key=f"exports/{number}.png", expires_at=NOW)])


@pytest.mark.parametrize("ids", [[], [1], [2], [3, 1, 3], ["4", 5], [99], [40, 3], [1, 2, 3, 4, 5]])
def test_the_same_files_are_picked_for_deletion(pair, ids):
    _fill(pair, _purged_orders)
    with Session(pair[0]) as old, Session(pair[1]) as new:
        picked = new_order.storage_targets_for_orders(new, ids)
        assert old_order.storage_targets_for_orders(old, ids) == picked
    assert picked["prefixes"] == [f"orders/{number}/" for number in sorted({int(one) for one in ids})]
    if ids == [1]:
        assert picked["keys"] == ["blueprints/bp.png", "drafts/1.jpg", "else/1.jpg", "exports/1.png", "old/1.pdf", "orders/10/a.jpg",
                                  "small/1.jpg", "tickets/t1.jpg"]


class _Bucket:
    """저장소 흉내. 지우라고 한 것을 차례대로 적는다."""

    def __init__(self, *, broken=(), refused=()):
        self.asked, self.broken, self.refused = [], broken, refused

    def delete_prefix(self, prefix):
        self.asked.append(prefix)
        if prefix in self.broken:
            raise OSError("막힘")
        return None if prefix in self.refused else 3

    def delete_file(self, key):
        self.asked.append(key)
        if key in self.broken:
            raise OSError("막힘")
        return key not in self.refused


@pytest.mark.parametrize("targets", [{}, {"keys": None, "prefixes": None}, {"keys": ["a", "bad", "no", "b"], "prefixes": ["orders/1/", "orders/2/", "orders/3/"]}])
def test_deletion_goes_on_after_a_failure(monkeypatch, targets):
    seen = []
    for module in (old_order, new_order):
        bucket = _Bucket(broken=("bad", "orders/2/"), refused=("no", "orders/3/"))
        noted = []
        monkeypatch.setattr(module, "get_storage", lambda bucket=bucket: bucket)
        monkeypatch.setattr(module, "log_handled_exception", noted.append)
        seen.append((module.delete_storage_targets(targets), bucket.asked, noted))
    assert seen[0] == seen[1]
    if targets.get("keys"):
        assert seen[1][:2] == ((5, 3), ["orders/1/", "orders/2/", "orders/3/", "a", "bad", "no", "b"])
        assert len(seen[1][2]) == 2


def _outbox(db, domain, payload, **more):
    row = DomainSideEffectOutbox(source_domain=domain, effect_type="STORAGE_DELETE", payload=payload, status="PROCESSING", available_at=NOW, **more)
    db.add(row)
    db.flush()
    return row.id


def _waiting(db):
    """줄 서 있는 지우기들. 번호가 곧 차례다."""
    order = _order(db, structured_data={"drawing_current_files": [{"key": "d/used.pdf"}]})
    db.add(OrderAttachment(order_id=order.id, filename="a.jpg", file_type="image", category="measurement", file_size=1, storage_key="a/used.jpg"))
    event = OrderEvent(order_id=order.id, event_type="ATTACHMENT_DELETED", payload={})
    db.add(event)
    db.flush()
    for payload in ({"object_key": "d/used.pdf", "order_id": order.id}, {"object_key": " a/used.jpg ", "order_id": str(order.id)},
                    {"object_key": "a/free.jpg", "order_id": order.id}, {"object_key": "a/used.jpg", "order_id": 99},
                    {"object_key": "a/used.jpg", "order_id": None}, {"object_key": "  "}, {}):
        _outbox(db, "ORDER_EVENT", payload, order_event_id=event.id)
    ticket = _ticket(order, "t", NOW)
    db.add(ticket)
    db.flush()
    _outbox(db, "UPLOAD_TICKET", {"object_key": "a/used.jpg", "order_id": order.id}, upload_ticket_id=ticket.id)
    for number, state in enumerate(("DELETE_PENDING", "DELETED", "READY"), 1):
        db.add(DrawingWizardPending(id=number, order_id=order.id, object_key=f"exports/{state}.png", expires_at=NOW, state=state))
        db.flush()
        _outbox(db, "WIZARD_PENDING", {}, wizard_pending_id=number)
    for payload in ({"object_key": " a/spaced.jpg "}, {"object_key": "a/free.pdf"}, ["a/free.jpg"]):
        _outbox(db, "ORDER_EVENT", payload, order_event_id=event.id)
    _outbox(db, "WIZARD_PENDING", {}, wizard_pending_id=99)


def _handle(module, engine, number, bucket, monkeypatch):
    monkeypatch.setattr(module, "get_storage", lambda: bucket)
    with Session(engine) as db:
        try:
            module.handle_storage_delete(db.get(DomainSideEffectOutbox, number))
        except (module.StorageDeleteError, DrawingWizardPendingError) as error:
            db.rollback()
            return type(error).__name__, str(error), bucket.asked
        db.commit()
    return None, None, bucket.asked


@pytest.mark.parametrize("refused", [(), ("a/free.jpg", "a/used.jpg", "exports/DELETE_PENDING.png")])
def test_waiting_deletions_end_the_same(pair, monkeypatch, refused):
    _fill(pair, _waiting)
    asked = {}
    for number in range(1, 16):
        old, new = (_handle(module, engine, number, _Bucket(refused=refused), monkeypatch) for module, engine in zip((old_delete, new_delete), pair))
        assert old == new
        asked[number] = (new[0], len(new[2]) > 0)
    assert _rows(pair[0]) == _rows(pair[1])
    failed = "StorageDeleteError" if refused else None
    assert [asked[number] for number in (1, 2, 3, 4, 6, 7, 9, 10)] == [
        (None, False), (None, False), (failed, True), (failed, True), (None, False), (None, False), (failed, True), (None, False)]
    assert [asked[number][1] for number in (12, 13, 14, 15)] == [True, True, False, False]


def test_a_row_without_a_session_is_refused(pair):
    _fill(pair, _waiting)
    for module, engine in zip((old_delete, new_delete), pair):
        for number in (1, 9):
            with Session(engine) as db:
                row = db.get(DomainSideEffectOutbox, number)
                db.expunge(row)
            with pytest.raises(module.StorageDeleteError, match="not attached"):
                module.handle_storage_delete(row)
