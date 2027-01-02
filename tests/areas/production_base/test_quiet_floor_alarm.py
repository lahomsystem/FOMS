"""현장 알람을 적거나 보내다 실패해도 새 코드가 옛 코드와 같이 넘기고 같은 기록을 남기는지 견준다."""
from __future__ import annotations

import datetime
import logging
from types import SimpleNamespace

import pytest

from foms.areas.production_base.service import floor_alarm as new
from foms.areas.production_base.service import floor_alarm_timed as new_timed
from foms.services.production import floor_alarm as old
from foms.services.production import floor_alarm_timed as old_timed

NOW = datetime.datetime(2027, 3, 10, 1, 0)


def _boom(*_args, **_kwargs):
    raise RuntimeError("막힘")


def _logged(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    rows = [(r.levelname, r.getMessage()) for r in caplog.records]
    caplog.clear()
    return rows


@pytest.mark.parametrize("name", ["note", "deliver", "timed_deliver", "empty_timed_deliver"])
def test_failed_alarm_step_is_swallowed_like_old_code(name: str, monkeypatch: pytest.MonkeyPatch,
                                                      caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    answers, sent = [], []
    for module, timed in ((old, old_timed), (new, new_timed)):
        monkeypatch.setattr(module, "enabled", lambda: True)
        monkeypatch.setattr(module, "_put", _boom)
        monkeypatch.setattr(module, "emit_erp_notification_to_users", _boom)
        outbox = module.Outbox()
        outbox.closed = {7: [1, 2]}
        if name == "note":
            module.note(None, "hold", 1, None)
        elif name == "deliver":
            module.deliver(None, outbox)
        elif name == "timed_deliver":
            timed.deliver(None, {"outbox": outbox})
        else:
            timed.deliver(None, {})
        answers.append(_logged(caplog))
    assert answers[1] == answers[0]
    assert bool(answers[1]) is (name != "empty_timed_deliver")
    assert sent == []


@pytest.mark.parametrize("rollback_fails", [False, True])
def test_failed_flush_rolls_back_and_sends_nothing_like_old_code(rollback_fails: bool, monkeypatch: pytest.MonkeyPatch,
                                                                 caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    item = {"kind": "hold", "order_id": 1, "by": 2, "by_name": "홍길동", "m": {}}
    reads = lambda *_args: SimpleNamespace(users=lambda _ids: None)  # noqa: E731
    answers = []
    for module, rules, planner in ((old, old.rules, old.rules), (new, new.rules, new.floor_alarm_rules)):
        calls: list[str] = []

        def rollback(calls=calls):
            calls.append("rollback")
            if rollback_fails:
                _boom()

        monkeypatch.setattr(module, "enabled", lambda: True)
        monkeypatch.setattr(module, "_clock", lambda: (NOW, NOW.date()))
        monkeypatch.setattr(rules, "Reads", reads)
        monkeypatch.setattr(planner, "plan", lambda *_args: None)
        monkeypatch.setattr(module, "save", lambda _db, _reads, _plan, out, **_kw: out.sent.append((1, {}, False)))
        monkeypatch.setattr(module, "deliver", lambda *_args, calls=calls: calls.append("deliver"))
        db = SimpleNamespace(info={module.POCKET: [dict(item)]}, commit=_boom, rollback=rollback)
        module.flush(db)
        answers.append((calls, db.info, _logged(caplog)))
    assert answers[1] == answers[0]
    assert answers[1][0] == ["rollback"]
