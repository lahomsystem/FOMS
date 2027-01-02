"""도면 마감 알림이 일찍 끝나는 갈래와 작업 시트의 기록 줄이 옛 코드와 똑같은지 본다."""

import datetime as dt

import pytest

from db import db_session
from foms.areas.notify.service import drawing_deadline
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.notifications import drawing_deadline_alert
from models import Order, SystemSetting
from tests.support.notify_same import order, person, same

pytestmark = pytest.mark.usefixtures("app")
KST = dt.timezone(dt.timedelta(hours=9))
SWITCH = "FOMS_DRAWING_DEADLINE_ALERT_ENABLED"


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setenv(SWITCH, "1")
    monkeypatch.delenv("FOMS_DRAWING_DEADLINE_ALERT_ONLY_USERS", raising=False)
    yield
    for module in (drawing_deadline_alert, drawing_deadline):
        module.reset_process_memory()


def _at(hour, minute=0, day=23):
    return dt.datetime(2026, 11, day, hour, minute, tzinfo=KST)


def _seed():
    """마감이 11월 23일 월요일인 도면 대기 주문과 도면 담당."""
    user = person("kim", team="DRAWING", name="김철수")
    row = order(workflow={"stage": "DRAWING"}, schedule={"construction": {"date": "2026-11-25"}},
                assignments={"drawing_assignee_user_ids": [user.id]})
    row.is_erp_order, row.erp_stage_code, row.erp_construction_date = True, "DRAWING", "2026-11-25"


def _rounds(module, *times, restart=False):
    def call(_seeded):
        module.reset_process_memory()
        answers = []
        for now in times:
            if restart:
                module.reset_process_memory()
            answers.append(module.run_drawing_deadline_alerts(db_session, now=now))
            module.remember_committed(answers[-1])
        return answers
    return call


def _both(monkeypatch, *times, **options):
    return same(monkeypatch, _seed, _rounds(drawing_deadline_alert, *times, **options),
                _rounds(drawing_deadline, *times, **options))


def test_switch_off_reads_nothing(monkeypatch):
    monkeypatch.setenv(SWITCH, "0")
    seen = _both(monkeypatch, _at(8))
    assert seen["answer"][0]["enabled"] is False and not seen["steps"]


def test_day_off_reads_nothing(monkeypatch):
    seen = _both(monkeypatch, _at(8, day=28))
    assert not seen["answer"][0]["sent"] and not seen["steps"]


@pytest.mark.parametrize("restart", [False, True])
def test_second_round_of_the_same_morning_sends_nothing(monkeypatch, restart):
    first, second, third = _both(monkeypatch, _at(8), _at(8, 1), _at(8, 2), restart=restart)["answer"]
    assert first["sent"] and not second["sent"] and not third["sent"]


def _seed_outsourced():
    """마감이 걸렸지만 시공을 외주에 맡긴 주문 하나."""
    _seed()
    row = db_session.query(Order).one()
    row.structured_data = {**row.structured_data, "shipment": {"construction_workers": ["가짜외주"]}}
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, version=1, setting_value={
        "separate_installers": [{"name": "가짜외주", "kind": "outsource"}]}))


def test_outsourced_order_is_dropped_and_remembered(monkeypatch):
    seen = same(monkeypatch, _seed_outsourced, _rounds(drawing_deadline_alert, _at(8), _at(8, 1)),
                _rounds(drawing_deadline, _at(8), _at(8, 1)))
    first, second = seen["answer"]
    assert (first["checked"], first["due"], first["sent"]) == (second["checked"], 0, 0)
    assert second["due"] == 0 and drawing_deadline._memory(second["day"]).outsourced


def _sheet(module, sent_first, switch, monkeypatch):
    def call(_seeded):
        module.reset_process_memory()
        monkeypatch.setenv(SWITCH, "1")
        if sent_first:
            module.run_drawing_deadline_alerts(db_session, now=_at(8))
            db_session.flush()
        monkeypatch.setenv(SWITCH, switch)
        order_id = db_session.query(Order.id).scalar()
        return module.sheet_alert_line(db_session, order_id), module.sheet_alert_line(db_session, order_id + 1)
    return call


@pytest.mark.parametrize("sent_first, switch", [(True, "1"), (True, "0"), (False, "1")])
def test_line_on_the_work_sheet(monkeypatch, sent_first, switch):
    seen = same(monkeypatch, _seed, _sheet(drawing_deadline_alert, sent_first, switch, monkeypatch),
                _sheet(drawing_deadline, sent_first, switch, monkeypatch))
    line, other = seen["answer"]
    assert line.startswith("알림 보냄") is (sent_first and switch == "1") and other == ""
