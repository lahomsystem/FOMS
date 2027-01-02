"""막는 까닭이 있을 때 AS 접수 · 도면 담당 맡기기 실행기가 옛 코드와 똑같이 되감고 막는지 본다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.api import erp_action_runners as old_handlers
from foms.areas.order_inbox.service import run_handlers as new_handlers
from foms.areas.order_inbox.service import runners as new_runners
from foms.services.erp_actions import runners as old_runners
from tests.areas.order_inbox.test_same_i1a import Seed, _outcome, _run_request, _use_check, both

__all__ = ["both"]


@pytest.mark.parametrize("name, role", [("register_as", "ADMIN"), ("assign_draftsman", "ADMIN"),
                                        ("assign_draftsman", "VIEWER")])
def test_blocked_before_the_body(both: Any, monkeypatch: pytest.MonkeyPatch, name: str, role: str) -> None:
    _use_check(monkeypatch, lambda action, order, params: "막는 까닭")

    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        actor = seed.user(role=role)
        order = seed.order("DRAWING")
        handlers, module = (new_handlers, new_runners) if is_new else (old_handlers, old_runners)
        db_session.refresh(actor)
        db_session.expunge(actor)
        request = _run_request(module, name, int(order.id), actor, user_ids=[1])
        return _outcome(call(getattr(handlers, f"run_{name}"), db_session, request))

    (status, message, _), log = both(story)
    assert status == "blocked" and "되돌리기" in log
    assert (message == "막는 까닭") is (role == "ADMIN")
