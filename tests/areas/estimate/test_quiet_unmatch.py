"""견적은 이미 끊었는데 주문 쪽 뒤처리가 실패해도 새 코드가 옛 코드와 똑같이 답하는지 견준다."""
from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from db import db_session
from models import Order, User
from tests.areas.estimate.test_same_as_before import BOTH, MINE, ONE, OTHERS, UNMATCH, _run


@pytest.fixture
def locked_orders(monkeypatch) -> None:
    """주문을 잠그고 다시 읽는 일만 실패하게 한다."""
    refresh = Session.refresh

    def refuse(self: Session, instance: Any, *args: Any, **kwargs: Any) -> None:
        if isinstance(instance, Order) and kwargs.get("with_for_update"):
            raise OperationalError("SELECT 1", {}, Exception("잠글 수 없음"))
        refresh(self, instance, *args, **kwargs)

    monkeypatch.setattr(Session, "refresh", refuse)


@pytest.mark.parametrize("steps", [
    [("POST", UNMATCH, {"estimate_id": ONE, "order_id": MINE})],
    [("POST", UNMATCH, {"order_id": MINE}), ("POST", UNMATCH, {"estimate_id": BOTH, "order_id": OTHERS})],
], ids=["하나만", "모두"])
def test_unlink_answers_even_when_the_order_cannot_be_cleaned(app, wd, modes, locked_orders, steps, caplog) -> None:
    user = User(username="estimate-quiet", password="x", role="ADMIN", name="관리자")
    db_session.add(user)
    db_session.commit()
    user_id, seen = user.id, []
    for mode in ("old", "all"):
        modes.update(estimate=mode, estimate_catalog=mode)
        caplog.clear()
        answers = _run(app, db_session.get(User, user_id), steps, None)
        notes = [(row.levelno, row.getMessage()) for row in caplog.records if "unmatch-order" in row.getMessage()]
        seen.append((answers, notes))
    assert seen[1] == seen[0]
    assert all(row[3] == 200 and '"success":true' in row[4].replace(" ", "") for row in seen[0][0])
    assert len(seen[0][1]) == len(steps), "뒤처리가 실패하지 않아 견줄 것이 없었다"
