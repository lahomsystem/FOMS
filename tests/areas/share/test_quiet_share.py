"""공유 링크: 기록이 실패하거나 일찍 끝나는 갈래가 옛 코드와 새 코드에서 같은지 견준다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import IntegrityError

import foms.api.share_sms_fallback as old_sweep
import foms.areas.share.service.bundle_send as new_bundle
import foms.areas.share.service.consult_sms as new_sweep
import foms.areas.share.service.regional_auto_share as new_regional
import foms.areas.share.service.send_record as new_record
import foms.services.orders.regional_auto_share as old_regional
import foms.services.orders.share_bundle_send as old_bundle
from tests.domains.test_share_new_send import _bundle, _order, world  # noqa: F401

_BUNDLES = (old_bundle, new_bundle)


class _Db:
    """부른 차례를 적는 가짜 저장소. 이름이 든 일은 실패한다."""

    def __init__(self, broken=(), order=None):
        self.calls = []
        self.broken = set(broken)
        self.order = order

    def _do(self, name, *given):
        self.calls.append((name, *given))
        if name in self.broken:
            raise RuntimeError(f"{name} 실패")

    def add(self, row):
        row.id = 41
        self._do("add", row.order_id, row.event_type, row.payload, row.created_by_user_id)

    def get(self, _model, order_id):
        self._do("get", order_id)
        return self.order

    def commit(self):
        self._do("commit")

    def rollback(self):
        self._do("rollback")


def _logs(caplog):
    return [(record.name, record.levelname, record.getMessage(),
             record.exc_info[0].__name__ if record.exc_info else None) for record in caplog.records]


def _twice(caplog, work, modules):
    """옛 모듈과 새 모듈로 같은 일을 시키고 결과와 로그를 돌려준다."""
    seen = []
    for module in modules:
        caplog.clear()
        seen.append((work(module), _logs(caplog)))
    assert seen[1] == seen[0]
    return seen[0]


def _fake_order():
    return SimpleNamespace(id=7, structured_data={})


@pytest.mark.parametrize("broken", [(), ("add",), ("commit",)], ids=str)
@pytest.mark.parametrize("outbox_id,to_phone", [(None, None), (3, "010-0000-0000")])
def test_early_failure_record(caplog, broken, outbox_id, to_phone):
    def work(module):
        db = _Db(broken)
        answer = module._record_early_failure(db, _fake_order(), trigger="drawing_transfer", error="no_phone",
                                              outbox_id=outbox_id, to_phone=to_phone)
        return answer, db.calls

    (answer, calls), logs = _twice(caplog, work, _BUNDLES)
    assert answer == (None if broken else 41)
    assert (calls[-1] == ("rollback",)) is bool(broken)
    assert bool(logs) is bool(broken)


@pytest.mark.parametrize("trigger,broken,order", [
    ("manual", (), _fake_order()),
    ("admin_ask", ("get",), _fake_order()),
    ("admin_ask", (), None),
    ("admin_ask", (), _fake_order()),
], ids=["manual", "unreadable", "gone", "saved"])
def test_failure_after_rollback(caplog, trigger, broken, order):
    def work(module):
        db = _Db(broken, order)
        answer = module.record_failure_after_rollback(db, 7, trigger=trigger, error="snapshot_too_large")
        return answer, db.calls

    (answer, calls), _logs_seen = _twice(caplog, work, _BUNDLES)
    saved = trigger != "manual" and not broken and order is not None
    assert answer == (41 if saved else None)
    assert (calls == []) is (trigger == "manual")


@pytest.mark.parametrize("trigger", ["manual", "drawing_transfer", "admin_ask"])
def test_second_claim_of_the_same_send(app, monkeypatch, world, trigger):  # noqa: F811
    def taken(*_args, **_kwargs):
        raise IntegrityError("insert", {}, Exception("dedupe"))

    for module in (old_bundle, new_record):
        monkeypatch.setattr(module, "enqueue_side_effect", taken)
    got = _bundle(app, monkeypatch, world, _order(), trigger)
    assert got.answer == {"ok": False, "status": "skipped", "error": "duplicate_send", "event_id": None,
                          "error_label": old_bundle.error_label("duplicate_send")}
    assert not [entry for entry in got.line if entry[0] == "알림톡"]


class _Locked:
    """잠그고 읽는 질의만 흉내 낸다."""

    def __init__(self, event):
        self.event = event
        self.calls = []

    def query(self, _model):
        return self

    def filter(self, *_where):
        return self

    def with_for_update(self):
        return self

    def populate_existing(self):
        return self

    def one_or_none(self):
        return self.event

    def rollback(self):
        self.calls.append("rollback")


@pytest.mark.parametrize("payload", [None, {"consult": {"kakao_result": "3000", "message_id": "M1"}}],
                         ids=["gone", "judged"])
def test_already_judged_send_is_left_alone(caplog, payload):
    def work(module):
        session = _Locked(None if payload is None else SimpleNamespace(payload=payload))
        answer = module._judge_one(session, 5, datetime.datetime(2026, 12, 16), pytest.fail)
        return answer, session.calls

    assert _twice(caplog, work, (old_sweep, new_sweep)) == (("skipped", ["rollback"]), [])


def _after(module, how, db):
    if how == "transfer":
        module.after_drawing_transfer(db, _fake_order())
    else:
        module.after_drawing_upload(db, _fake_order(), [1])
    return db.calls


@pytest.mark.parametrize("how", ["transfer", "upload"])
@pytest.mark.parametrize("broken", [(), ("rollback",)], ids=str)
def test_trouble_after_drawing_is_swallowed(monkeypatch, caplog, how, broken):
    def boom(*_args):
        raise ValueError("boom")

    for module in (old_regional, new_regional):
        monkeypatch.setattr(module, "_is_target", boom)
    calls, logs = _twice(caplog, lambda module: _after(module, how, _Db(broken)), (old_regional, new_regional))
    assert calls == [("rollback",)]
    assert len(logs) == 1 + len(broken)


def test_transfer_without_a_round_does_nothing(monkeypatch, caplog):
    for module in (old_regional, new_regional):
        monkeypatch.setattr(module, "_is_target", lambda *_args: True)
    work = lambda module: _after(module, "transfer", _Db())  # noqa: E731
    assert _twice(caplog, work, (old_regional, new_regional)) == ([], [])
