"""시공일이 바뀔 때 협력사에 알리는 리스너가 옛 코드와 새 코드에서 같게 도는지 본다. 알림 보내기는 가짜다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.areas.partner_portal.service import notify_listeners as new_listeners
from foms.services.partners import notify_listeners as old_listeners
from foms.services.partners.schedule_request import FROM_WISH_KEY
from models import Order
from tests.areas.partner_portal.routes_kit import boom, order_of
from tests.security.partner_fixtures import world  # noqa: F401
from tests.support.naver_twin import DB, Twin

_PUSH = "foms.services.notifications.push_sender:enqueue_push_for_notification"


def _set_reader(monkeypatch: Any, reader: Any) -> None:
    monkeypatch.setattr(old_listeners, "_pending_reader", reader)
    monkeypatch.setattr(new_listeners._registration, "pending_reader", reader)


def _run(module: Any, monkeypatch: Any, reader: Any) -> Any:
    def run(session: Any, remove_id: int | None = None) -> list[tuple[str, int]]:
        if remove_id:
            session.delete(session.get(Order, remove_id))
        # 전역 리스너가 준비 단계의 커밋에서 먼저 알림을 만들면 중복 막기에 걸려 아무것도 견주지 못한다.
        _set_reader(monkeypatch, reader)
        try:
            module._before_commit(session)
        finally:
            _set_reader(monkeypatch, None)
        kept = sorted((str(k), len(v)) for k, v in session.info.items() if "partner_construction" in str(k))
        module._after_commit(session)
        return kept

    return run


CASES = {
    "set": {"from": "", "to": "2026-10-02"},
    "moved": {"from": "2026-10-01", "to": "2026-10-02"},
    "cleared": {"from": "2026-10-01", "to": ""},
    "nothing": {"from": "", "to": ""},
    "wish_filled": {"from": "", "to": "2026-10-02"},
    "wish_emptied": {"from": "2026-10-01", "to": ""},
}
#: 사례마다 만들어져야 하는 알림 수(협력사 직원 둘). 적지 않은 사례는 하나도 없어야 한다.
ROWS = {"set": 2, "moved": 2, "cleared": 2, "push_fails": 2}


def _prepare(case: str, order_id: int) -> None:
    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    if case == "ours":
        order.partner_org_id = None
    if case == "wish_filled":
        order.erp_stage_code = "COMPLETED"
        sd["partner_intake"] = {**(sd.get("partner_intake") or {}), "requested_construction": {"date": "2026-10-02"}}
    if case == "wish_emptied":
        sd["schedule"] = {"construction": {FROM_WISH_KEY: "2026-10-01"}}
    order.structured_data = sd
    db_session.commit()


@pytest.mark.parametrize("case", sorted(CASES) + ["no_change", "no_reader", "missing_order", "ours", "deleted",
                                                  "reader_fails", "push_fails"])
def test_listener(app, world, monkeypatch, case):
    order_id = order_of(app, world, "confirm")
    _set_reader(monkeypatch, None)
    _prepare(case, order_id)
    change = CASES.get(case, CASES["set"])
    target = 999999 if case == "missing_order" else order_id
    reader = None if case == "no_reader" else (lambda _session: {} if case == "no_change" else {target: change})
    if case == "reader_fails":
        reader = boom(RuntimeError("끊김"))
    twin = Twin(db_session, app)
    if case == "push_fails":
        twin.swap(_PUSH, boom(RuntimeError("끊김")))
    remove = order_id if case == "deleted" else None
    sides = (_run(old_listeners, monkeypatch, reader), _run(new_listeners, monkeypatch, reader))
    seen = twin.same(sides, DB, remove)
    assert sum(count for _key, count in seen.result) == ROWS.get(case, 0)


def test_nothing_to_read_with(monkeypatch):
    """읽는 함수가 아직 없으면 오류 없이 그냥 돌아온다."""
    _set_reader(monkeypatch, None)
    for module in (old_listeners, new_listeners):
        assert module._apply_pending(db_session()) is None


def test_reads_after_flush(monkeypatch):
    """방금 바뀐 시공일까지 보려면 먼저 DB 에 내려보내고 읽어야 한다."""
    for module in (old_listeners, new_listeners):
        did: list[str] = []
        session = SimpleNamespace(flush=lambda did=did: did.append("내려보냄"), info={})
        _set_reader(monkeypatch, lambda _session, did=did: did.append("읽음"))
        module._apply_pending(session)
        assert did == ["내려보냄", "읽음"]


class _Events:
    """``sqlalchemy.event`` 대신 끼워 무엇을 달았는지만 적는다."""

    def __init__(self) -> None:
        self.seen: list[tuple[str, str]] = []
        self.forgotten: list[Any] = []

    def listen(self, _target: Any, name: str, listener: Any) -> None:
        self.seen.append((name, listener.__name__))
        if name == "after_soft_rollback":
            session = type("Session", (), {"info": {"partner_construction_date_notification_ids": {1}}})()
            listener(session, None)
            self.forgotten.append(dict(session.info))


def test_register_once(monkeypatch):
    old_events, new_events = _Events(), _Events()
    monkeypatch.setattr(old_listeners, "event", old_events)
    monkeypatch.setattr(new_listeners, "event", new_events)
    monkeypatch.setattr(old_listeners, "_LISTENERS_REGISTERED", False)
    monkeypatch.setattr(old_listeners, "_pending_reader", None)
    monkeypatch.setattr(new_listeners, "_registration", new_listeners._Registration())
    assert new_listeners._registration.listening is False
    assert new_listeners._registration.pending_reader is None
    first, second = (lambda _s: {}), (lambda _s: {1: {}})
    for module in (old_listeners, new_listeners):
        module.register_partner_construction_date_listener(first)
        module.register_partner_construction_date_listener(second)
    assert new_events.seen == old_events.seen and len(new_events.seen) == 3
    assert new_events.forgotten == old_events.forgotten == [{}]
    assert old_listeners._pending_reader is new_listeners._registration.pending_reader is second
