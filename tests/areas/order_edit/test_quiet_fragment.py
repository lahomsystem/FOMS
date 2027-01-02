"""옆 창에 끼우는 주문 고치기 본문이 옛 주소와 같은 답을 내는지 본다. 권한이 없는 사람과 나눠 보는 화면 갈래다."""

from __future__ import annotations

import re
from typing import Any

import pytest
from flask import Flask, session
from sqlalchemy import event
from werkzeug.exceptions import HTTPException

from db import db_session, engine
from foms.api import fragment as old
from foms.areas.order_edit.routes import fragment as new
from models import Order, User

ORDER, ADMIN, VIEWER = 1_185_101, 1_085_101, 1_085_102
_ADDRESS = re.compile(r" at 0x[0-9a-fA-F]+")


@pytest.fixture
def desk(app: Flask) -> Any:
    for number, role, team in ((ADMIN, "ADMIN", "CS"), (VIEWER, "STAFF", "PRODUCTION")):
        db_session.add(User(id=number, username=f"quiet_fragment_{number}", password="x", name="홍길동", role=role, team=team))
    db_session.add(Order(id=ORDER, received_date="2026-01-01", customer_name="김철수", phone="010-0000-0000",
                         address="서울", product="장", status="RECEIVED", is_erp_order=True,
                         erp_stage_code="RECEIVED", structured_data={"workflow": {"stage": "RECEIVED"}}))
    db_session.commit()
    return app


def _warm(app: Flask) -> None:
    """처음 읽을 때 심는 설정 줄이 한쪽 기록에만 남지 않게 옛 주소를 한 번 부른다."""
    _run(old, app, ADMIN, True)


def _run(module: Any, app: Flask, who: int, split: bool) -> tuple[Any, list[str]]:
    drawn: list[Any] = []
    log: list[str] = []

    def ran(_conn: Any, _cursor: Any, statement: str, values: Any, _context: Any, _many: bool) -> None:
        log.append(statement)

    def draw(template: str, **values: Any) -> str:
        drawn.append((template.rsplit("/", 1)[-1], _ADDRESS.sub("", repr(sorted(values.items())))))
        return "본문"

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(module, "render_template", draw)
        patch.setattr(module, "is_mobile_v2_shell", lambda _variant: split)
        patch.setattr(module, "is_enabled_for_user", lambda *_a, **_k: split)
        db_session.remove()
        event.listen(engine, "after_cursor_execute", ran)
        try:
            with app.test_request_context(f"/x/{ORDER}?status=RECEIVED&q=김"):
                session["user_id"] = who
                try:
                    reply = module._order_edit_fragment_response(ORDER)
                    answer: Any = (reply.status_code, sorted(reply.headers.items()), reply.get_data())
                except HTTPException as error:
                    answer = ("중단", error.code)
        finally:
            event.remove(engine, "after_cursor_execute", ran)
            db_session.remove()
    return (answer, drawn), log


@pytest.mark.parametrize("who,split", [(VIEWER, False), (VIEWER, True), (ADMIN, True), (ADMIN, False)])
def test_fragment_is_the_same(desk: Flask, who: int, split: bool) -> None:
    _warm(desk)
    was, was_log = _run(old, desk, who, split)
    now, now_log = _run(new, desk, who, split)
    assert now == was
    assert now_log == was_log
    assert now[0][0] == ("중단" if who == VIEWER else 200)
