"""바탕의 문을 거치게 바꾼 뒤에도 뒤에서 도는 알림이 옛 함수와 같은 SQL · 기록 · 답을 내는지 견준다."""

from __future__ import annotations

import datetime as dt
import logging
import types
from typing import Any

import pytest
from flask import current_app

from db import db_session
from foms.areas.alimtalk.service import send
from foms.areas.notify.service import drawing_handoff_due, measure_same_day, realtime
from foms.services import kakao_alimtalk
from foms.services.notifications import (
    drawing_handoff_due as old_handoff, measure_same_day as old_measure, realtime_notifications,
)
from models import SystemSetting
from tests.support.notify_same import order, person, same

DAY = dt.date(2026, 3, 2)


@pytest.fixture
def in_app(app: Any):
    with app.app_context():
        yield


def _waiting_order() -> int:
    """모레 시공인데 아직 고객 컨펌인 주문. 도면 담당 한 사람이 받는다."""
    drafter = person("drafter", role="STAFF", team="DRAWING", name="김철수")
    row = order(workflow={"stage": "CONFIRM"}, assignments={"drawing_assignee_user_ids": [drafter.id]})
    row.status = row.erp_stage_code = "CONFIRM"
    row.is_erp_order, row.erp_construction_date = True, (DAY + dt.timedelta(days=2)).isoformat()
    db_session.flush()
    return row.id


@pytest.mark.usefixtures("in_app")
def test_orders_not_handed_over_are_told_once_a_day(monkeypatch):
    times = [dt.datetime(2026, 3, 2, 8), dt.datetime(2026, 3, 2, 9), dt.datetime(2026, 3, 2, 10), dt.datetime(2026, 3, 3, 9)]

    def rounds(module: Any):
        def call(_order_id: int) -> tuple[list[int], tuple[Any, int, str | None]]:
            told = [module.remind_confirm_orders_near_construction(db_session, now=now)["reminded"] for now in times]
            row = db_session.get(SystemSetting, module.STATE_KEY)
            return told, (row.setting_value, row.version, row.description)
        return call

    told, (value, version, description) = same(monkeypatch, _waiting_order, rounds(old_handoff), rounds(drawing_handoff_due))["answer"]

    assert told == [0, 1, 0, 1] and len(value["alerted"]) == 2
    assert version == 1 and description


@pytest.mark.usefixtures("in_app")
@pytest.mark.parametrize("connected", [True, False])
@pytest.mark.parametrize("people", [[3, "4", "글", None], []])
def test_live_signal_goes_to_each_persons_room(monkeypatch, connected, people):
    outside = logging.getLogger("outside")
    socket = types.SimpleNamespace(emit=lambda *args, **options: outside.info("%s %s", args, options))
    monkeypatch.setitem(current_app.config, "_SOCKETIO_INSTANCE", socket if connected else None)

    def call(module: Any):
        return lambda _made: module.emit_erp_notification_to_users(people, {"title": "알림"})

    after = same(monkeypatch, lambda: None, call(realtime_notifications), call(realtime))

    assert after["answer"] == len([line for line in after["logs"] if line[0] == "outside"]) == (2 if connected and people else 0)


def test_live_signal_outside_the_app_stops_like_before():
    said = []
    for module in (realtime_notifications, realtime):
        with pytest.raises(RuntimeError) as stopped:
            module.emit_erp_notification_to_users([3])
        said.append(str(stopped.value))
        assert module.emit_production_drawing_changed(7) is False
    assert said[0] == said[1]


@pytest.mark.parametrize(("old", "new"), [(kakao_alimtalk, send), (old_measure, measure_same_day)], ids=["알림톡", "당일 실측"])
def test_the_separate_session_is_set_up_like_the_old_one(old, new):
    shown = []
    for module in (old, new):
        session = module._session_factory()
        shown.append((type(session).__name__, session.get_bind(), session.autoflush, session.expire_on_commit, session.autobegin))
        assert session is not db_session()
        session.close()
    assert shown[0] == shown[1]
