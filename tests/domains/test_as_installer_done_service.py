"""기사님 AS 완료 표시 순수 함수 단위 시험(DB 없음)."""
from __future__ import annotations

import datetime
from types import SimpleNamespace

from foms.services.datetime_kst import get_today_kst
from foms.services.orders import as_cycle_service
from foms.services.orders import as_log
from foms.services.orders.as_installer_done import (
    INSTALLER_DONE_KEY,
    can_modify_installer_done,
    installer_done_entry,
    mark_installer_done,
)

_TODAY = get_today_kst().strftime("%Y-%m-%d")
_YESTERDAY = (get_today_kst() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")


def _sd(*, status: str = "COMPLETED", completed_date: str | None = _TODAY) -> dict:
    cycle = {
        "cycle_id": "c1",
        "transitions": [{"seq": 1, "command": "AS_COMPLETE", "from": "RECEIVED", "to": status}],
    }
    if completed_date:
        cycle["completed_date"] = completed_date
    return {
        "as_lifecycle": {"current_cycle_id": "c1", "cycles": [cycle]},
        "shipment": {"as_log": []},
    }


def _done_sd(by_id: int = 7, **kwargs) -> tuple[dict, dict]:
    sd = _sd(**kwargs)
    entry = as_log.append_completion_log(sd, text="문틀 조정", by="송기사", by_id=by_id)
    mark_installer_done(sd, entry["id"])
    return sd, entry


def _user(uid: int, role: str = "USER", team: str = "CONSTRUCTION"):
    return SimpleNamespace(id=uid, role=role, team=team)


def test_append_completion_log_stamps_like_client_log():
    sd = _sd()
    entry = as_log.append_completion_log(sd, text="<script>x</script>처리", by="송기사", by_id=7)
    assert entry["type"] == "completion"
    assert "<script>" not in entry["text"]
    assert entry["cycle_id"] == "c1" and entry["round"] == 1 and entry["by_id"] == 7
    assert entry["id"].startswith("al_") and entry["ts"]
    assert sd["shipment"]["as_log"][-1] is entry
    assert as_log._TYPE_LABELS["completion"] == "AS 완료"


def test_completion_is_not_a_client_type():
    assert "completion" in as_log.AS_LOG_TYPES
    assert "completion" not in as_log._CLIENT_TYPES
    assert as_log.coerce_client_log_type("completion") == "memo"


def test_mark_and_entry_roundtrip():
    sd, entry = _done_sd()
    assert as_cycle_service.current_cycle(sd)[INSTALLER_DONE_KEY] == entry["id"]
    assert installer_done_entry(sd) is entry


def test_entry_none_without_key():
    sd = _sd()
    as_log.append_completion_log(sd, text="처리", by="송기사", by_id=7)
    assert installer_done_entry(sd) is None
    assert can_modify_installer_done(sd, _user(7), _TODAY) is False


def test_entry_none_when_not_completed_or_deleted():
    sd, entry = _done_sd(status="RECEIVED")
    assert installer_done_entry(sd) is None
    sd, entry = _done_sd()
    entry["deleted"] = True
    assert installer_done_entry(sd) is None


def test_author_can_modify_same_day():
    sd, _ = _done_sd(by_id=7)
    assert can_modify_installer_done(sd, _user(7), _TODAY) is True


def test_yesterday_completion_cannot_be_modified():
    sd, _ = _done_sd(by_id=7, completed_date=_YESTERDAY)
    assert can_modify_installer_done(sd, _user(7), _TODAY) is False
    assert can_modify_installer_done(sd, _user(1, role="ADMIN"), _TODAY) is False


def test_other_installer_cannot_modify():
    sd, _ = _done_sd(by_id=7)
    assert can_modify_installer_done(sd, _user(8), _TODAY) is False


def test_office_user_can_modify_same_day():
    sd, _ = _done_sd(by_id=7)
    assert can_modify_installer_done(sd, _user(1, role="ADMIN", team="OFFICE"), _TODAY) is True


def test_reopen_removes_key(monkeypatch):
    sd, _ = _done_sd()
    cycle = as_cycle_service.current_cycle(sd)
    assert INSTALLER_DONE_KEY in cycle
    order = SimpleNamespace(as_completed_date=_TODAY)

    def _fake_run(session, **kwargs):
        return kwargs["apply"](sd, order)

    monkeypatch.setattr(as_cycle_service, "_run_as_command", _fake_run)
    as_cycle_service.reopen_as_cycle(
        None, order_id=1, actor_user_id=7, reason="기사 완료 취소",
        scope_hash="s", request_hash="r")
    assert INSTALLER_DONE_KEY not in cycle
    assert "completed_date" not in cycle
    assert installer_done_entry(sd) is None
