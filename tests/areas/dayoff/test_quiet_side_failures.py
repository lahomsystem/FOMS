"""커밋한 뒤의 알림과 캐시 비우기가 실패할 때: 옛 코드와 새 코드가 같은 기록만 남기고 넘어간다."""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any

import pytest

from foms.api.construction import dayoff as old_mine
from foms.areas.dayoff.routes import mine as new_mine
from foms.areas.dayoff.service import removed as new_removed
from foms.services import installer_dayoff_removed as old_removed

REQUEST = SimpleNamespace(id=7, worker_name="가짜기사갑")


def _broken(*_args: Any, **_values: Any) -> None:
    raise RuntimeError("가짜 탈")


def _logged(caplog: Any) -> list[tuple]:
    # 기록을 남긴 모듈 이름은 코드를 옮기면서 달라질 수 있어 견주지 않는다.
    rows = [(r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records]
    caplog.clear()
    return rows


def _break_notices(monkeypatch: Any, code: Any) -> None:
    monkeypatch.setattr(code, "importlib", SimpleNamespace(import_module=_broken))


def _shipment_notice(monkeypatch: Any, code: Any) -> None:
    monkeypatch.setattr(code, "get_db", lambda: None)
    _break_notices(monkeypatch, code)
    code._notify_shipment(REQUEST, 1)


def _cache(monkeypatch: Any, code: Any) -> None:
    monkeypatch.setattr(code, "invalidate_dashboard_families", _broken)
    code._invalidate_caches()


def _removed_notice(monkeypatch: Any, code: Any) -> None:
    _break_notices(monkeypatch, code)
    code.tell_removed(None, [REQUEST], actor_user_id=1)


@pytest.mark.parametrize(("run", "old", "new", "message"), [
    (_shipment_notice, old_mine, new_mine, "[INSTALLER_DAYOFF] notify failed id=7"),
    (_cache, old_mine, new_mine, "[INSTALLER_DAYOFF] cache invalidate failed"),
    (_removed_notice, old_removed, new_removed, "[INSTALLER_DAYOFF] notify removed failed"),
], ids=["출고팀 알림", "캐시 비우기", "기사님 알림"])
def test_뒷일이_실패해도_기록만_남긴다(monkeypatch, caplog, run, old, new, message) -> None:
    caplog.set_level(logging.WARNING)
    run(monkeypatch, old)
    before = _logged(caplog)
    run(monkeypatch, new)
    assert _logged(caplog) == before
    assert [row[1] for row in before] == [message]
    assert before[0][2]
