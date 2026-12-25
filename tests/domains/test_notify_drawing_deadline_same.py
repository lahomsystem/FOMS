"""도면 마감 알림의 하루 기억 · 받는 사람 목록과 공장 수정 요청 글이 옛 코드와 똑같은지 본다."""

import datetime as dt

import pytest

from db import db_session
from foms.areas.notify.schemas import drawing_factory_request_push as new_request
from foms.areas.notify.service import drawing_deadline
from foms.core.company import company_id
from foms.services.notifications import drawing_deadline_alert, drawing_factory_request_push as old_request
from models import Notification, SystemSetting
from tests.support.notify_same import order, person, same

pytestmark = pytest.mark.usefixtures("app")
KST = dt.timezone(dt.timedelta(hours=9))


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setenv("FOMS_DRAWING_DEADLINE_ALERT_ENABLED", "1")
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
    return user.id


def _rounds(module, *times, commits=True, restart=False):
    """때마다 한 바퀴씩 돈다. `restart` 면 바퀴마다 프로그램을 다시 켠 것처럼 기억을 비운다."""
    def call(_seeded):
        module.reset_process_memory()
        answers = []
        for now in times:
            if restart:
                module.reset_process_memory()
            answers.append(module.run_drawing_deadline_alerts(db_session, now=now))
            if commits:
                module.remember_committed(answers[-1])
        db_session.expire_all()
        saved = db_session.get(SystemSetting, module.STATE_KEY)
        notes = [(n.target_user_id, n.title, n.message) for n in db_session.query(Notification).order_by(Notification.id)]
        return answers, saved and saved.setting_value, notes
    return call


def _both(monkeypatch, *times, **options):
    return same(monkeypatch, _seed, _rounds(drawing_deadline_alert, *times, **options),
                _rounds(drawing_deadline, *times, **options))


@pytest.mark.parametrize("options", [{}, {"commits": False}, {"restart": True}])
def test_once_a_day_and_again_the_next_day(monkeypatch, options):
    answers = _both(monkeypatch, _at(8), _at(8, 1), _at(11), _at(8, day=24), _at(8, 1, day=24), **options)["answer"][0]
    assert [answer["sent"] for answer in answers] == [1, 0, 0, 1, 0]


def test_missed_morning_is_logged_once(monkeypatch):
    seen = _both(monkeypatch, _at(7), _at(11), _at(11, 1))
    assert [answer["missed_slot"] for answer in seen["answer"][0]] == [0, 1, 0]
    assert len(seen["logs"]) == 1


def test_rounds_after_sending_read_nothing(monkeypatch):
    once = _both(monkeypatch, _at(8))
    assert len(_both(monkeypatch, _at(8), _at(8, 1), _at(11))["steps"]) == len(once["steps"])


@pytest.mark.parametrize("value, sent_to_someone", [(" ", True), ("", True), ("모름", False), ("999999", False)])
def test_only_listed_people(monkeypatch, value, sent_to_someone):
    monkeypatch.setenv("FOMS_DRAWING_DEADLINE_ALERT_ONLY_USERS", value)
    answer = _both(monkeypatch, _at(8))["answer"][0][0]
    assert bool(answer["notifications"]) is sent_to_someone
    assert drawing_deadline.only_user_ids() == drawing_deadline_alert.only_user_ids()


def test_each_company_remembers_its_own_day():
    result = {"sent": 1, "day": "2026-11-23"}
    drawing_deadline.remember_committed(result)
    token = company_id.set(company_id.get() + 1)
    try:
        assert not drawing_deadline._memory("2026-11-23").sent
    finally:
        company_id.reset(token)
    assert drawing_deadline._memory("2026-11-23").sent


@pytest.mark.parametrize("order_id", [None, 0, 12, "12", "열둘", -3, [1]])
@pytest.mark.parametrize("kind", ["DRAWING_FACTORY_REQUEST", " drawing_factory_request_rejected ", "모름", None])
def test_factory_request_words(kind, order_id):
    link = new_request.factory_request_deep_link(kind, order_id)
    assert link == old_request.factory_request_deep_link(kind, order_id)
    for name in ("홍길동", " ", None):
        assert new_request.factory_request_push_text(kind, order_id, name) == \
            old_request.factory_request_push_text(kind, order_id, name)
