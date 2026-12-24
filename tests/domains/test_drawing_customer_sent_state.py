"""고객 발송 상태 읽기(``drawing_customer_sent_state``) — 여러 주문 한 번에 읽기와 셈.

발송은 ``test_drawing_customer_send_status.py`` 와 같이 실제 공유 라우트로 만든다.
"""
from __future__ import annotations

import datetime
from contextlib import contextmanager

from sqlalchemy import event as sa_event

from db import db_session
from foms.services.orders.drawing_customer_send import drawing_round_info
from foms.services.orders.drawing_customer_sent_state import load_send_records, read_sent_state
from models import Order, OrderEvent, OrderShareToken
from tests.domains.test_drawing_customer_send_status import (
    _create,
    _events,
    _login,
    _mutate_sd,
    _order,
    _send,
    _transfer,
    _user,
    ata,  # noqa: F401 — fixture
)

T0 = datetime.datetime(2026, 9, 20, 3, 0, 0)


@contextmanager
def _selects():
    statements: list[str] = []

    def _count(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    engine = db_session.get_bind()
    sa_event.listen(engine, "before_cursor_execute", _count)
    try:
        yield statements
    finally:
        sa_event.remove(engine, "before_cursor_execute", _count)


def _state(oid, records, **kwargs):
    sd = db_session.get(Order, oid).structured_data
    return read_sent_state(sd, drawing_round_info(sd), *records[oid], **kwargs)


def _event_row(oid, minutes, **payload):
    return OrderEvent(order_id=oid, event_type="SHARE_ALIMTALK",
                      payload={"kind": "drawing", "status": "sent", **payload},
                      created_at=T0 + datetime.timedelta(minutes=minutes))


def _token_row(oid, minutes, *, views=0, user_id=None):
    at = T0 + datetime.timedelta(minutes=minutes)
    return OrderShareToken(order_id=oid, kind="drawing", token_hash=f"h-{oid}-{minutes}",
                           created_by_user_id=user_id, created_at=at,
                           expires_at=at + datetime.timedelta(days=30), view_count=views)


def _append_transfer(oid):
    later = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
    key = f"orders/{oid}/drawing_wizard/exports/v1.png"
    _mutate_sd(oid, lambda sd: sd["drawing_transfer_history"].append(_transfer(later, key)))


def _mixed_orders(client, ata_state) -> dict[str, int]:
    """보냄 · 실패 · 결과 모름 · 링크만 · 추가 전달 뒤 · 안 보냄 · 회수한 링크를 하나씩."""
    names = ("sent", "failed", "unsure", "link", "append", "none", "revoked")
    ids = {name: _order() for name in names}
    _send(client, ids["sent"])
    ata_state["raise"] = ValueError("invalid receiver phone")
    _send(client, ids["failed"])
    ata_state["raise"] = TimeoutError("timed out")
    _send(client, ids["unsure"])
    ata_state["raise"] = None
    _create(client, ids["link"])
    _send(client, ids["append"])
    _append_transfer(ids["append"])
    revoked = _create(client, ids["revoked"])
    assert client.post(f"/api/share/revoke/{revoked['share_id']}").status_code == 200
    assert len(_events(ids["sent"])) == 1
    return ids


def test_batch_read_matches_one_by_one(app, client, ata):  # noqa: F811
    _login(client, _user("ss_a"))
    ids = _mixed_orders(client, ata)
    db_session.expire_all()
    batch = load_send_records(db_session, ids.values())
    states = {name: _state(oid, batch) for name, oid in ids.items()}
    for name, oid in ids.items():
        single = load_send_records(db_session, [oid])
        assert batch[oid] == single[oid], name
        assert states[name] == _state(oid, single), name
        # 회차가 1 이상이면 whole_history 는 아무것도 바꾸지 않는다.
        assert states[name] == _state(oid, batch, whole_history=True), name
    assert {name: s.attempt_state for name, s in states.items()} == {
        "sent": "sent", "failed": "failed", "unsure": "unsure", "link": "", "append": "",
        "none": "", "revoked": "",
    }
    assert states["sent"].sent is not None and states["sent"].link_only_at is None
    assert states["failed"].sent is None and states["failed"].latest_attempt.error
    assert [name for name, s in states.items() if s.link_only_at is not None] == ["link"]
    assert [name for name, s in states.items() if s.earlier is not None] == ["append"]
    assert states["append"].sent is None
    assert isinstance(states["link"].link_only_at, datetime.datetime)
    assert states["link"].link_only_at.utcoffset() == datetime.timedelta(0)


def test_two_queries_for_one_or_twenty_orders(app):
    ids = [_order() for _ in range(20)]
    db_session.add_all([_event_row(oid, 1) for oid in ids[:-1]])
    db_session.add_all([_token_row(oid, 1) for oid in ids[:-1]])
    db_session.commit()
    db_session.expire_all()
    for chosen in (ids[:1], ids):
        with _selects() as statements:
            records = load_send_records(db_session, chosen)
        assert len(statements) == 2, statements
        assert sorted(records) == sorted(chosen)
    assert records[ids[-1]] == ([], [])
    with _selects() as statements:
        assert load_send_records(db_session, []) == {}
    assert statements == []


def test_old_records_beyond_limits_are_dropped(app):
    first, second = _order(), _order()
    for oid in (first, second):
        db_session.add_all([_event_row(oid, m) for m in range(35)])
        db_session.add_all([_token_row(oid, m) for m in range(55)])
    db_session.commit()
    for chosen in ([first], [first, second]):
        db_session.expire_all()
        records = load_send_records(db_session, chosen)
        for oid in chosen:
            events, tokens = records[oid]
            assert len(events) == 30 and len(tokens) == 50
            assert events[0].created_at == T0 + datetime.timedelta(minutes=34)
            assert events[-1].created_at == T0 + datetime.timedelta(minutes=5)
            assert tokens[0].created_at == T0 + datetime.timedelta(minutes=54)
            assert tokens[-1].created_at == T0 + datetime.timedelta(minutes=5)


def test_round_zero_order_reads_history_only_when_asked(app):
    staff = _user("ss_z")
    oid = _order(history=[])
    paired = _token_row(oid, 0, views=2, user_id=staff.id)
    loose = _token_row(oid, 30, views=1, user_id=staff.id)
    loose.last_viewed_at = T0 + datetime.timedelta(hours=1)
    db_session.add_all([paired, loose])
    db_session.flush()
    db_session.add(_event_row(oid, 1, share_id=paired.id))
    db_session.commit()
    records = load_send_records(db_session, [oid])

    closed = _state(oid, records)
    assert closed.sent is None and closed.latest_attempt is None and closed.attempt_state == ""
    assert closed.link_only_at is None and closed.views == 0 and closed.sends == ()

    opened = _state(oid, records, whole_history=True)
    assert opened.sent is not None and opened.attempt_state == "sent"
    assert opened.sent.at == (T0 + datetime.timedelta(minutes=1)).replace(tzinfo=datetime.timezone.utc)
    assert opened.link_only_at == (T0 + datetime.timedelta(minutes=30)).replace(tzinfo=datetime.timezone.utc)
    assert opened.views == 3 and opened.last_viewed is not None
