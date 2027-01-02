"""도면 요청 뒤 영발과 빠진 영발 챙겨 보내기가 옛 코드와 새 코드에서 같게 도는지 본다.

채널톡 보내기(``run_manual_push``)는 양쪽 다 가짜로 바꿔 아무것도 밖으로 나가지 않는다.
"""

from __future__ import annotations

import copy
import logging
from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError

from db import db_session
from foms.api.partner import channel_push as old_routes
from foms.areas.partner_portal.routes import channel_push as new_routes
from foms.areas.partner_portal.service import measure_push_try as new_try
from foms.services.partners import measure_push_try as old_try
from models import ChannelDeliveryLog, Order
from tests.security.partner_fixtures import _create, _to_stage, world  # noqa: F401
from tests.support.naver_twin import DB, Twin

PAIR = (old_routes.auto_measure_push, new_routes.auto_measure_push)
MISSING = (old_routes._send_missing_measure, new_routes._send_missing_measure)
RUN = "foms.api.channel.channel_integration:run_manual_push"


def _open_twin(app: Any, reply: Any) -> tuple[Twin, list]:
    """``reply`` 가 예외면 내고, 아니면 (답, 상태) 로 답하는 가짜 보내기를 단 견주기."""
    twin, calls = Twin(db_session, app), []

    def fake(_db: Any, payload: dict, _user: Any, *, pushed_by_name: str = "") -> tuple[dict, int]:
        calls.append((copy.deepcopy(payload), pushed_by_name))
        if isinstance(reply, Exception):
            raise reply
        return copy.deepcopy(reply)

    twin.swap(RUN, fake)
    return twin, calls


def _order(app: Any, world: dict, stage: str = "DRAWING", pushed: bool = False) -> int:
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_stage(order_id, stage)
    order = db_session.get(Order, order_id)
    data = dict(order.structured_data)
    data.pop("channeltalk_push", None)
    if pushed:
        data["channeltalk_push"] = {"pushed": True, "sent_at": "2026-09-01T10:00:00"}
    order.structured_data = data
    db_session.commit()
    return order_id


def _halves(calls: list) -> list:
    half = len(calls) // 2
    assert calls[:half] == calls[half:]
    return calls[half:]


def _same(twin: Twin, pair: tuple, calls: list, order_id: int, user_id: int | None, caplog: Any) -> Any:
    calls.clear()
    caplog.clear()
    caplog.set_level(logging.INFO)
    if pair is PAIR:
        user = db_session.get(new_routes.User, user_id)
        seen = twin.same(pair, DB, user, order_id)
    else:
        seen = twin.same(pair, DB, order_id, user_id)
    said = [(one.levelname, one.getMessage().split("\n")[0]) for one in caplog.records
            if one.levelname in ("ERROR", "WARNING", "INFO") and "order=" in one.getMessage()]
    half = len(said) // 2
    assert said[:half] == said[half:]
    return seen, _halves(calls)


SENT = ({"success": True}, 200)
REFUSED = ({"success": False, "message": "방이 없습니다."}, 400)
BROKEN = ({"success": False, "message": "연결 실패"}, 502)
MAYBE = ({"success": False, "message": "시간 초과", "maybe_sent": True}, 502)
GONE = ({"success": False, "error": "지운 주문"}, 410)


@pytest.mark.parametrize("reply", [SENT, REFUSED, BROKEN, MAYBE, GONE, RuntimeError("채널톡 끊김")])
@pytest.mark.parametrize("pushed", [False, True])
def test_measure_push_after_request(app, world, reply, pushed, caplog):
    order_id = _order(app, world, pushed=pushed)
    twin, calls = _open_twin(app, reply)
    seen, sent = _same(twin, PAIR, calls, order_id, world["partner_a"], caplog)
    assert len(sent) == 1
    assert seen.result


@pytest.mark.parametrize("stage", ["MEASURE", "RECEIVED"])
def test_measure_push_before_measuring(app, world, stage, caplog):
    order_id = _order(app, world, stage=stage)
    twin, calls = _open_twin(app, SENT)
    _seen, sent = _same(twin, PAIR, calls, order_id, world["partner_a"], caplog)
    assert sent == []


def test_measure_push_without_order(app, world, caplog):
    twin, calls = _open_twin(app, SENT)
    _seen, sent = _same(twin, PAIR, calls, 987654, world["partner_a"], caplog)
    assert sent == []


@pytest.mark.parametrize("reply", [SENT, REFUSED, BROKEN, MAYBE, GONE, RuntimeError("채널톡 끊김")])
def test_missing_measure(app, world, reply, caplog):
    order_id = _order(app, world)
    twin, calls = _open_twin(app, reply)
    _seen, sent = _same(twin, MISSING, calls, order_id, world["partner_a"], caplog)
    assert len(sent) == 1


@pytest.mark.parametrize("who", ["no_order", "no_user_id", "unknown_user", "already"])
def test_missing_measure_skips(app, world, who, caplog):
    order_id = _order(app, world, pushed=who == "already")
    twin, calls = _open_twin(app, SENT)
    user_id = {"no_user_id": None, "unknown_user": 987654}.get(who, world["partner_a"])
    _seen, sent = _same(twin, MISSING, calls, 987654 if who == "no_order" else order_id, user_id, caplog)
    assert sent == []


@pytest.mark.parametrize("module", [old_try, new_try])
def test_start_try_when_another_send_writes_first(app, world, module):
    """같은 순간에 다른 보내기가 먼저 적으면 양쪽 다 거짓을 주고 아무것도 남기지 않는다."""
    order_id = _order(app, world)

    def clash(session: Any, _context: Any, _instances: Any) -> None:
        if any(isinstance(row, ChannelDeliveryLog) for row in session.new):
            raise IntegrityError("insert", {}, Exception("겹친 줄"))

    order = db_session.get(Order, order_id)
    event.listen(db_session, "before_flush", clash)
    try:
        assert module.start_try(db_session, order) is False
    finally:
        event.remove(db_session, "before_flush", clash)
    assert db_session.query(ChannelDeliveryLog).count() == 0
