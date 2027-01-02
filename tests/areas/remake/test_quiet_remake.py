"""재시공에서 드물게 지나가는 길도 옛 코드와 새 코드가 똑같이 움직이는지 견준다."""
from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest
from sqlalchemy import Column, String

import foms.api.remake as old_api
from db import db_session
from foms.areas.remake.queries import remake_service as new_rows
from foms.areas.remake.routes import remake as new_api
from foms.areas.remake.service import remake_board as new_board
from foms.areas.remake.service import remake_notice as new_notice
from foms.areas.remake.service import remake_service as new_svc
from foms.areas.remake.service import remake_state as new_rs
from foms.services.notifications import remake_notice as old_notice
from foms.services.orders import remake_service as old_svc
from foms.services.orders import remake_state as old_rs
from foms.services.shipment import remake_board as old_board
from tests.support.remake_paths import patch_target
from tests.support.remake_seed import (
    _REGISTER, _both_views, _call, _login, _masked, _order, _register, _reload,
)


@pytest.fixture(autouse=True)
def _remake_on(monkeypatch):
    monkeypatch.setenv(old_rs.FLAG, "true")
    assert old_rs.enabled() and new_rs.enabled()


class _Visits:
    """지금 방문 줄은 없고, 접수 때 닫은 방문 줄만 있는 저장소."""

    def __init__(self, attempt):
        self.attempt = attempt

    def query(self, _model):
        return self

    def filter(self, *_conditions):
        return self

    def first(self):
        return None

    def get(self, _model, _key):
        return self.attempt


@pytest.mark.parametrize("cycle", [
    {}, {"transitions": ["글자", {"command": "REMAKE_DECIDE", "payload": {"attempt_id": 5}}]},
    {"transitions": [{"command": "REMAKE_REGISTER"}]},
    {"transitions": [{"command": "REMAKE_REGISTER", "payload": {"attempt_id": 5}}]},
])
@pytest.mark.parametrize("evidence", [None, "글자", {"before": ["가짜"], "after": []}])
def test_reopen_visit_is_the_same(cycle, evidence) -> None:
    seen = []
    for reopen in (old_svc._reopen_visit, new_rows.reopen_visit):
        attempt = SimpleNamespace(id=5, order_id=7, evidence=evidence, status="FAILED", is_current=False,
                                  fail_reason="가짜 까닭", fail_detail="가짜 내용")
        sd = {"construction": "글자"}
        answer = reopen(_Visits(attempt), SimpleNamespace(id=7), sd, cycle)
        seen.append((answer, sd, vars(attempt)))
    assert seen[0] == seen[1]


@pytest.mark.parametrize("found, current", [(None, None), ({"order_id": 8}, None), ({}, "지금 방문 줄")])
def test_visit_that_cannot_reopen_is_left_alone_the_same(found, current) -> None:
    cycle = {"transitions": [{"command": "REMAKE_REGISTER", "payload": {"attempt_id": 5}}]}
    for reopen in (old_svc._reopen_visit, new_rows.reopen_visit):
        attempt = None if found is None else SimpleNamespace(**{"id": 5, "order_id": 7, "status": "REWORKED", **found})
        store = _Visits(attempt)
        store.first = lambda current=current: current
        sd = {}
        assert reopen(store, SimpleNamespace(id=7), sd, cycle) is None
        assert sd == {} and (attempt is None or attempt.status == "REWORKED")


@pytest.mark.parametrize("switch", ["true", "false"])
def test_day_table_condition_and_dates_follow_the_switch(client, monkeypatch, switch) -> None:
    monkeypatch.setenv(old_rs.FLAG, switch)
    column = Column("kind", String)
    assert str(new_board.kind_condition(column)) == str(old_board.kind_condition(column))
    order = SimpleNamespace(schedule_dates=[SimpleNamespace(kind=old_board.KIND, date="2026-12-20")])
    assert new_board.remake_visit_dates(order) == old_board.remake_visit_dates(order)
    assert new_board.build_remake_board(db_session, []) == old_board.build_remake_board(db_session, []) is None


def _day_rows() -> list:
    days = [[], ["2026-12-20"], ["2026-12-22", "2026-12-20"], ["2026-12-31"], ["2026-12-2글자"]]
    return [SimpleNamespace(schedule_dates=[SimpleNamespace(kind=old_board.KIND, date=d) for d in each])
            for each in days]


@pytest.mark.parametrize("asked", [
    {}, {"target_date": "2026-12-20"}, {"target_date": "2026-11-01"}, {"date_from": "2026-12-20"},
    {"date_from": "2026-12-20", "date_to": "2026-12-22"}, {"date_from": "2026-12-01", "date_to": "2026-12-31"},
    {"target_date": "2026-12-22", "date_from": "2026-12-01", "date_to": "2026-12-31"},
])
def test_day_table_visit_text_is_the_same(asked) -> None:
    old, new = _day_rows(), _day_rows()
    old_board.attach_remake_visit_text(old, **asked)
    new_board.attach_remake_visit_text(new, **asked)
    texts = [getattr(r, "schedule_as_visit_text", None) for r in new]
    assert texts == [getattr(r, "schedule_as_visit_text", None) for r in old]


class _Notices:
    """알림 저장이 되거나 안 되는 저장소."""

    def __init__(self, broken: tuple[str, ...]):
        self.broken, self.done = broken, []

    def __getattr__(self, name):
        def step(*_args):
            self.done.append(name)
            if name in self.broken:
                raise RuntimeError(f"가짜 {name} 실패")
        return step


def _warnings(caplog, head: str) -> list:
    return [(r.levelno, r.getMessage(), r.exc_info is not None) for r in caplog.records
            if r.getMessage().startswith(head)]


def _boom(*_args, **_kwargs):
    raise RuntimeError("가짜 실패")


@pytest.mark.parametrize("broken,push_fails", [
    (("flush",), False), (("commit", "rollback"), False), ((), True),
])
def test_notice_failures_are_the_same(monkeypatch, caplog, broken, push_fails) -> None:
    said, seen = [], []
    order = SimpleNamespace(id=7, customer_name="홍길동", structured_data={})
    for module in (old_notice, new_notice):
        monkeypatch.setattr(module, "send_drawing_room_message", lambda db, order, text: said.append(text))
        monkeypatch.setattr(module, "fan_out_new_notification", lambda *a, **kw: None)
        monkeypatch.setattr(module, "enqueue_push_for_notification", _boom if push_fails else lambda *a, **kw: None)
        db = _Notices(broken)
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            made = module.notify(db, order, "REMAKE_REGISTERED", no=1, items=["가짜 붙박이장"])
        seen.append((made, db.done, said[-1], _warnings(caplog, "[REMAKE_NOTICE]")))
    assert seen[0] == seen[1]
    assert seen[0][3]


def test_dashboard_cache_failure_is_the_same(client, monkeypatch, caplog) -> None:
    _login(client)
    monkeypatch.setattr(*patch_target("send_drawing_room_message"), lambda *a: None)
    for module in (old_api, new_api):
        monkeypatch.setattr(module, "invalidate_order_dashboard_families", _boom)
    logged = []

    def ask() -> list:
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            answer = _register(client, _order())
        logged.append(_warnings(caplog, "[REMAKE] cache"))
        return [answer]

    old, new = _both_views(client, monkeypatch, ask)
    assert old[0][0] == new[0][0] == 200
    assert _masked(old[0][1]["data"]["remake"]["status"]) == _masked(new[0][1]["data"]["remake"]["status"])
    assert old[0][1]["data"]["mutation_version"] == new[0][1]["data"]["mutation_version"]
    assert logged[0] == logged[1] and len(logged[0]) == 1


def _refusal(run) -> tuple:
    try:
        run()
    except (old_svc.RemakeError, new_svc.RemakeError) as exc:
        db_session.rollback()
        return exc.code, exc.message, exc.status_code
    return ()


def test_open_as_refuses_register_the_same(client, monkeypatch) -> None:
    actor = _login(client).id
    for module in (old_svc, new_svc):
        monkeypatch.setattr(module, "read_as_status", lambda order: "RECEIVED")
    seen = []
    for svc in (old_svc, new_svc):
        oid = _order()
        seen.append(_refusal(lambda: _call(svc, oid, *_REGISTER, actor)))
        assert "remake" not in _reload(oid).structured_data
    assert seen[0] == seen[1] and seen[0][0] == "AS_ACTIVE"


def test_pay_on_cancelled_remake_is_refused_the_same(client) -> None:
    actor = _login(client).id
    seen = []
    for svc in (old_svc, new_svc):
        oid = _order()
        _call(svc, oid, *_REGISTER, actor)
        _call(svc, oid, "cancel_remake", {}, actor)
        db_session.commit()
        cycle = _reload(oid).structured_data["remake"]["cycles"][-1]
        cycle_id = cycle["cycle_id"]
        seen.append(_refusal(lambda: svc.set_remake_pay(
            db_session, order_id=oid, actor_user_id=actor, actor_name="김철수", cycle_id=cycle_id, amount=1000,
            scope_hash=f"{oid}-pay", request_hash="같은 요청")))
        assert _reload(oid).structured_data["remake"]["cycles"][-1] == cycle
    assert seen[0] == seen[1] and seen[0][0] == "REMAKE_CANCELLED"
