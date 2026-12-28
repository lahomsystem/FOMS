"""쉬는 날 저장이 거절되거나 탈이 났을 때: 옛 코드와 새 코드가 모두 되돌리고 같은 답을 준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from flask import g

from foms.api.construction import dayoff as old_mine
from foms.api.shipment import dayoff as old_admin
from foms.areas.dayoff.routes import admin as new_admin
from foms.areas.dayoff.routes import mine as new_mine

WORKER = SimpleNamespace(id=1, name="가짜기사갑", team="CONSTRUCTION", role="STAFF", is_active=True)
SHIPPER = SimpleNamespace(id=2, name="가짜출고", team="SHIPMENT", role="STAFF", is_active=True)

SAVES = {
    "신청": ("mine", "dayoff_create", (), "create_request", WORKER),
    "취소": ("mine", "dayoff_cancel", (1,), "cancel_request", WORKER),
    "받아 주기": ("admin", "dayoff_approve", (1,), "approve_request", SHIPPER),
    "안 됨": ("admin", "dayoff_reject", (1,), "reject_request", SHIPPER),
}
CODES = {"mine": (old_mine, new_mine), "admin": (old_admin, new_admin)}


class Database:
    """저장과 되돌리기를 부른 차례만 적는 가짜 DB."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def commit(self) -> None:
        self.calls.append("commit")

    def rollback(self) -> None:
        self.calls.append("rollback")


def _run(client: Any, monkeypatch: Any, code: Any, save: tuple, error: Exception) -> tuple:
    """저장 함수가 ``error`` 를 내게 하고 답 · 상태 · DB 에 한 일을 준다."""
    _, view, args, worker, user = save
    database = Database()

    def broken(*_args: Any, **_values: Any) -> None:
        raise error

    monkeypatch.setattr(code, "get_db", lambda: database)
    monkeypatch.setattr(code, worker, broken)
    with client.application.test_request_context(method="POST", json={"dates": ["2026-12-25"], "reason": "가짜"}):
        g.current_user = user
        # 권한 꾸밈은 다른 시험이 본다. 여기서는 안쪽 함수만 부른다.
        view_function = getattr(code, view)
        response, status = getattr(view_function, "__wrapped__", view_function)(*args)
        return response.get_json(), status, database.calls


@pytest.mark.parametrize("name", SAVES)
@pytest.mark.parametrize("refused", [True, False])
def test_저장하지_못하면_되돌린다(client, monkeypatch, name, refused) -> None:
    save = SAVES[name]
    results = []
    for code in CODES[save[0]]:
        error = code.DayoffError("가짜 거절", 409) if refused else RuntimeError("가짜 탈")
        results.append(_run(client, monkeypatch, code, save, error))
    old, new = results
    assert new == old
    assert new[1:] == (409 if refused else 500, ["rollback"])


@pytest.mark.parametrize(("user", "found"), [
    (None, False), (SimpleNamespace(is_active=False), False), (SimpleNamespace(is_active=None), True),
    (SimpleNamespace(), True), (WORKER, True),
])
def test_쉬는_계정은_로그인하지_않은_것으로_본다(client, user, found) -> None:
    with client.application.test_request_context():
        assert new_mine.current_user() is old_mine.current_user() is None
        g.current_user = user
        assert new_mine.current_user() is old_mine.current_user() is (user if found else None)
