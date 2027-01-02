"""커밋 앞뒤에 달리는 알림 갈고리가 옛 코드와 똑같은 차례로 같은 일을 하는지 본다.

새 갈고리는 앱에 달리지 않으므로 가짜 등록기로 함수만 받아 옛것과 나란히 불러 본다.
"""

import logging
import types

import pytest

from db import db_session
from foms.services import order_date_sync
from foms.areas.notify.service import measure_same_day, shipment_change
from foms.services.notifications import measure_same_day as old_day
from foms.services.notifications import shipment_change as old_shipment
from tests.support.notify_same import order, same

pytestmark = pytest.mark.usefixtures("app")
OUTSIDE = logging.getLogger("outside")
PENDING, STATE = "foms_meas_same_day_pending", "foms_meas_same_day_state"


def _wired(monkeypatch, module, register):
    """갈고리를 달아 보고 `{사건 이름: 함수}` 를 돌려준다."""
    heard = {}

    def listens_for(_target, name):
        return lambda func: heard.setdefault(name, func)

    monkeypatch.setattr(module, "event", types.SimpleNamespace(listens_for=listens_for))
    monkeypatch.setattr(module, "_LISTENERS_REGISTERED", False)
    getattr(module, register)()
    return heard


def _day_story(monkeypatch, module):
    def dispatch(notification_id, recipient_ids, payload):
        OUTSIDE.info("보냄 %s %s %s", notification_id, recipient_ids, payload)
        if notification_id == 5:
            raise RuntimeError("막힘")

    def call(_seeded):
        monkeypatch.setattr(module, "dispatch_measure_same_day_alert", dispatch)
        wired = _wired(monkeypatch, module, "register_measure_same_day_listener")
        session, kept = db_session(), []
        session.info.clear()
        jobs = {n: {"notification_id": n, "recipient_ids": [1], "payload": {}} for n in (5, 6)}
        with session.begin_nested():
            session.info.update({STATE: {1: {}}, PENDING: dict(jobs)})
            wired["before_commit"](session)
            wired["after_commit"](session)
            kept.append(sorted(session.info))
        wired["after_commit"](session)
        kept.append(sorted(session.info))
        wired["after_commit"](session)
        for nested in (True, False):
            session.info.update({STATE: {1: {}}, PENDING: dict(jobs)})
            wired["after_soft_rollback"](session, types.SimpleNamespace(nested=nested))
            kept.append(sorted(session.info))
        session.info.clear()
        return sorted(wired), kept
    return call


def test_same_day_measure_hooks(monkeypatch):
    seen = same(monkeypatch, lambda: None, _day_story(monkeypatch, old_day),
                _day_story(monkeypatch, measure_same_day))
    names, kept = seen["answer"]
    assert names == ["after_commit", "after_soft_rollback", "before_commit"]
    assert kept == [[PENDING, STATE], [], [PENDING, STATE], []]
    assert [line[2].split()[1] for line in seen["logs"] if line[0] == "outside"] == ["5", "6"]
    assert any("커밋 뒤 발송 실패(id=5)" in line[2] and line[3] for line in seen["logs"])


@pytest.mark.parametrize("module", [old_day, measure_same_day], ids=["옛 코드", "새 코드"])
def test_same_day_orders_are_gathered_before_commit(monkeypatch, module):
    asked: list[object] = []
    monkeypatch.setattr(module, "_collect_pending", asked.append)
    session = object()
    _wired(monkeypatch, module, "register_measure_same_day_listener")["before_commit"](session)
    assert asked == [session]


def _shipment_story(monkeypatch, module):
    steps = ("remember_item_dates", "_apply_pending_alerts", "forget_item_dates", "_finalize_pending_alerts",
             "send_date_changes", "forget_date_changes")

    def call(_seeded):
        for name in steps:
            monkeypatch.setattr(module, name, lambda session, name=name: OUTSIDE.info("%s", name))
        wired = _wired(monkeypatch, module, "register_shipment_change_alert_listener")
        session = types.SimpleNamespace(info={"foms_shipment_change_alert_dispatch": {1: 2}, "남김": 1})
        wired["before_flush"](session, None, None)
        wired["before_commit"](session)
        wired["after_commit"](session)
        wired["after_soft_rollback"](session, None)
        return sorted(wired), sorted(session.info)
    return call


def test_shipment_change_hooks(monkeypatch):
    seen = same(monkeypatch, lambda: None, _shipment_story(monkeypatch, old_shipment),
                _shipment_story(monkeypatch, shipment_change))
    assert seen["answer"][1] == ["남김"]
    assert [line[2] for line in seen["logs"] if line[0] == "outside"] == [
        "remember_item_dates", "_apply_pending_alerts", "forget_item_dates", "_finalize_pending_alerts",
        "send_date_changes", "forget_date_changes", "forget_item_dates"]


def _apply(monkeypatch, module, changed):
    def call(seeded):
        kept_id, done_id = seeded

        def applied(session, order_row, change, actor):
            OUTSIDE.info("도면팀 %s", order_row.id)

        def alert(session, order_row, **options):
            OUTSIDE.info("영업 %s %s", order_row.id, sorted(options))

        ids = [kept_id, done_id, done_id + 1000] if changed else []
        changes = {i: {"from": "2026-03-09", "to": "2026-03-10"} for i in ids}
        # 옛 코드는 함수 안에서 가져오고 새 코드는 파일 머리에서 가져오므로 두 곳을 모두 바꾼다.
        for target in (order_date_sync, module):
            monkeypatch.setattr(target, "pending_construction_date_changes", lambda _s: changes, raising=False)
        monkeypatch.setattr(module, "wish_kept_after_finish", lambda row, _change: row.id == done_id)
        monkeypatch.setattr(module, "apply_date_change", applied)
        monkeypatch.setattr(module, "apply_shipment_change_alert", alert)
        monkeypatch.setattr(module, "moved_item_days", lambda _s, _row: None)
        monkeypatch.setattr(module, "_resolve_actor", lambda _s: (None, ""))
        session = db_session()
        session.info.clear()
        module._apply_pending_alerts(session)
        return sorted(session.info)
    return call


@pytest.mark.parametrize("changed, reached", [(False, 0), (True, 2)])
def test_which_changed_orders_are_told(monkeypatch, changed, reached):
    seen = same(monkeypatch, lambda: (order().id, order().id),
                _apply(monkeypatch, old_shipment, changed), _apply(monkeypatch, shipment_change, changed))
    assert len([line for line in seen["logs"] if line[0] == "outside"]) == reached
