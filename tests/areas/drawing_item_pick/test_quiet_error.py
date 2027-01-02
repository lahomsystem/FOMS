"""도면 제품을 고르다가 뜻밖의 오류가 나면 되돌리고 오류를 그대로 올려 보내는지 본다."""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from db import db_session
from tests.areas.drawing_item_pick.test_pick import U2, _order, _uids
from tests.support.drawing_fix_transfer_seed import key, login, team  # noqa: F401  team = 시험 준비물

routes = importlib.import_module("foms.areas.drawing_item_pick.routes.pick")


def test_unexpected_failure_rolls_back(client: Any, team: Any, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    oid = _order()
    login(client, team.drawer)
    before = _uids(oid)
    events: list[str] = []

    def _boom(*_a: Any, **_k: Any) -> Any:
        raise RuntimeError("고르다가 실패")

    rollback = db_session().rollback
    monkeypatch.setattr(routes, "pick_items", _boom)
    monkeypatch.setattr(db_session(), "rollback", lambda: (events.append("rollback"), rollback())[1])
    monkeypatch.setattr(db_session(), "commit", lambda: events.append("commit"))
    answer = client.post(f"/api/orders/{oid}/drawing/files/item", json={"key": key(oid, "s1"), "items": [U2]})
    assert answer.status_code == 500
    assert "rollback" in events and "commit" not in events
    monkeypatch.undo()
    assert _uids(oid) == before
