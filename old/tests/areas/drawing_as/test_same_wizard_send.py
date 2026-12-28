"""시공이 끝난 주문에서 마법사 [저장] 창으로 보낼 때 옛 주소와 새 주소가 똑같이 AS 도면으로 잇는지 견준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from flask import g, session

import app as _app  # noqa: F401 — 앱을 먼저 불러와야 순환 없이 열린다
import foms.api.drawing.erp_orders_drawing as old_handoff
import foms.api.drawing.wizard as old_wizard
import foms.areas.drawing_handoff.routes.transfer as new_handoff
import foms.areas.drawing_wizard.routes.pending as new_wizard
from db import db_session
from models import User
from tests.areas.drawing_as import test_same_commands as commands
from tests.areas.drawing_as.test_same_commands import (  # noqa: F401 — 준비물도 함께 가져온다
    _far_order_numbers,
    people,
)

SIDES = ((commands.OLD, SimpleNamespace(wizard=old_wizard, handoff=old_handoff)),
         (commands.NEW, SimpleNamespace(wizard=new_wizard, handoff=new_handoff)))
START, DRAW = commands.START, commands.DRAW
BODY = {"note": " 보냅니다 ", "pending_sheet_ids": ["a-1"]}
SAME_KEY = {"Idempotency-Key": "k-{oid}"}
STALE = {"If-Match": "77"}


def _save(where: str, **headers: str) -> dict[str, Any]:
    return {"do": where, "who": "drawer", "body": BODY, "headers": headers}


def _call_through(app: Any, doors: SimpleNamespace) -> Any:
    """[저장] 창 주소도 부를 줄 아는 부르기."""
    plain = commands._call

    def call(app_: Any, side: Any, oid: int, who: Any, step: dict[str, Any], removed: list[str]) -> list[Any]:
        if step["do"] not in ("wizard", "handoff"):
            return plain(app_, side, oid, who, step, removed)
        headers = {k: v.format(oid=oid) for k, v in step["headers"].items()}
        with app.test_request_context(f"/api/orders/{oid}/x", method="POST", headers=headers, json=step["body"]):
            g.current_user = db_session.get(User, who.id)
            session["user_id"] = who.id
            view = (doors.wizard.api_post_drawing_wizard_transfer_pending if step["do"] == "wizard"
                    else doors.handoff.api_order_transfer_drawing)
            answer = app.make_response(view(oid))
        return [answer.status_code, answer.get_json()]

    return call


@pytest.mark.parametrize("where", ["wizard", "handoff"])
@pytest.mark.parametrize(("before", "headers", "again", "status"), [
    ([START, DRAW], {}, False, 200),
    ([], {}, False, 400),
    ([START], {}, False, 400),
    ([START, DRAW], STALE, False, 409),
    ([START, DRAW], SAME_KEY, True, 200),
], ids=["보냄", "차수 없음", "보낼 것 없음", "버전이 다름", "같은 열쇠로 두 번"])
def test_wizard_send_is_the_same(app, monkeypatch, caplog, people, where, before, headers, again, status):  # noqa: F811 — 준비물 이름이다
    """답 · 저장 · 알림 · 영수증 · 차례가 같다."""
    steps = [*before, *[_save(where, **headers)] * (2 if again else 1)]
    seen = []
    for side, doors in SIDES:
        with monkeypatch.context() as patch:
            patch.setattr(commands, "_call", _call_through(app, doors))
            seen.append(commands._run(app, monkeypatch, caplog, side, people, {"steps": steps}))
    assert seen[0]["answers"][-1][0] == status
    assert seen[1] == seen[0]
    if again:
        # 두 번째는 다시 보내지 않는다. 옛 코드는 이때 장수를 0 으로 답하고, 새 코드도 그대로 둔다.
        assert [answer[1]["data"]["count"] for answer in seen[0]["answers"][-2:]] == [1, 0]
