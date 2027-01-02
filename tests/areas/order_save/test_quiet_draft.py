"""임시 저장 주소의 드문 갈래가 옛 코드와 같은지 견준다."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from flask import Flask

from db import db_session
from foms.areas.order_save.routes import draft as new_routes
from foms.areas.order_save.routes import policy_guard
from foms.services.orders import order_mutation_policy as old_policy
from tests.areas.order_save.test_same_s3 import FILLED, Desk, _raise, both  # noqa: F401 — both 는 시험 준비물


class _NoRollback:
    """되돌리기만 실패하는 DB 세션."""

    def __getattr__(self, name: str) -> Any:
        return getattr(db_session, name)

    def rollback(self) -> None:
        raise RuntimeError("되돌리기 실패")


def test_discard_when_rollback_fails_too(both: Any, caplog: pytest.LogCaptureFixture) -> None:
    def story(desk: Desk) -> Any:
        number = desk.seed()
        desk.mine("get_db", lambda: _NoRollback(), new_routes)
        desk.mine("_lock_my_draft", _raise(RuntimeError("터짐")), new_routes)
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            answer = desk.discard({"order_id": number})
        noted = [(r.levelname, r.getMessage()) for r in caplog.records if "rollback failed" in r.getMessage()]
        return [answer, noted]

    (answer, noted), _ = both(story)
    assert answer == ({"success": False, "message": "임시 저장한 주문을 버리지 못했습니다. 잠시 뒤 다시 해 주세요."}, 500)
    assert noted == [("WARNING", "draft discard: rollback failed: 되돌리기 실패")]


def test_nobody_logged_in_finds_no_draft(both: Any) -> None:
    def story(desk: Desk) -> Any:
        number = desk.seed()
        desk.cookie = {"user_id": ""}
        return [desk.discard({"draft_token": "seed"}), desk.discard({"order_id": number}), desk.offer()]

    answers, rows = both(story)
    assert [status for _, status in answers] == [200] * 3
    assert "DELETED" not in rows["orders"][0]


@pytest.mark.parametrize("press", ["save", "create"])
def test_forgets_a_draft_that_is_gone(both: Any, press: str) -> None:
    def story(desk: Desk) -> Any:
        desk.cookie = {"erp_draft_order_id": 555_555}
        answer = getattr(desk, press)({"structured_data": FILLED, "draft_token": "t"})
        return [answer, desk.cookie.get("erp_draft_order_id")]

    (answer, current), _ = both(story)
    assert answer[1] == 200 and current == answer[0]["order_id"]


def test_exempt_address_is_not_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    """검사를 건너뛰기로 적힌 주소는 옛 코드도 새 코드도 아무 답 없이 지나보낸다."""
    monkeypatch.setitem(old_policy._ROUTE_POLICY, "quiet.exempt", old_policy._EXEMPT)
    monkeypatch.setattr(policy_guard, "policy_id_for_endpoint", lambda _endpoint: policy_guard.EXEMPT)
    monkeypatch.delenv("FOMS_NEW_AREAS", raising=False)
    app = Flask(__name__)  # 함께 쓰는 앱은 첫 요청 뒤에는 주소를 더할 수 없다
    app.add_url_rule("/quiet-exempt", endpoint="quiet.exempt", view_func=lambda: "ok", methods=["POST"])
    for path in ("/quiet-exempt", "/quiet-nowhere"):  # 검사에서 뺀 주소 · 어디에도 없는 주소
        with app.test_request_context(path, method="POST"):
            assert old_policy.enforce_order_mutation_policy() is None
            assert policy_guard.enforce_order_mutation_policy() is None
