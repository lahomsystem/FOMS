"""시공 배정 · 휴무 결과 · 시공 완료 알림이 옛 함수와 똑같이 남기는지 본다."""

import datetime as dt
import logging
import types

import pytest

from db import db_session
from foms.areas.notify.service import installer_notices as new, push_queue
from foms.services.notifications import installer_notices as old, push_sender
from tests.support.notify_same import order, person, same

pytestmark = pytest.mark.usefixtures("app")
OUTSIDE = logging.getLogger("outside")
KST = dt.timezone(dt.timedelta(hours=9))


def _note(name, fails=False):
    def call(*args, **options):
        OUTSIDE.info("%s %r", name, args)
        if fails:
            raise RuntimeError(name)
    return call


@pytest.fixture(autouse=True)
def _fixed(monkeypatch):
    for module in (push_sender, push_queue):
        monkeypatch.setattr(module, "enqueue_push_for_notification", _note("push"))
    for module in (old, new):
        monkeypatch.setattr(module, "emit_erp_notification_to_users", _note("screen"))
        monkeypatch.setattr(module, "now_kst", lambda: dt.datetime(2026, 3, 2, 10, 5, tzinfo=KST))
        monkeypatch.setattr(module, "get_today_kst", lambda: dt.date(2026, 3, 2))


def _site(workers=("홍길동",), manager="이영희", **people):
    """시공 주문 한 건과 알림을 받을 수 있는 사람들."""
    def seed():
        installer = person("hong", name="홍길동", team="CONSTRUCTION")
        person("hong2", name="홍길동", team="SALES")
        person("off", name="김철수", team="CONSTRUCTION", is_active=False)
        for login, team in {"ship": "SHIPMENT", "cs": "CS", "acc": "ACCOUNTING", "sales": "SALES", **people}.items():
            person(login, name="이영희" if login == "sales" else login, team=team)
        row = order(manager_name=manager)
        row.structured_data = {
            "parties": {"customer": {"name": "박손님"}, "manager": {"name": manager}},
            "schedule": {"construction": {"date": "2026-03-05"}},
            "shipment": {"construction_workers": list(workers)},
        }
        db_session.flush()
        return types.SimpleNamespace(order=row, installer=installer)
    return seed


def _outside(after):
    return [line[2].split(" ")[0] for line in after["logs"] if line[0] == "outside"]


def _both(monkeypatch, seed, call, **options):
    return same(monkeypatch, seed, lambda made: call(old, made), lambda made: call(new, made), **options)


@pytest.mark.parametrize(("names", "count"), [
    (["홍길동"], 1), (["홍길동", " 홍길동 "], 1), (["김철수"], 0), (["없는사람"], 0), ([], 0), (None, 0), (["", " "], 0),
])
def test_assigned(monkeypatch, names, count):
    after = _both(monkeypatch, _site(), lambda code, made: code.notify_installer_assigned(
        db_session, made.order, names, actor_user_id=None))
    assert after["answer"] == count
    assert _outside(after) == ["push"] * count
    assert len(after["states"]) == count


@pytest.mark.parametrize("fields", [
    {"status": "APPROVED"}, {"status": " approved "}, {"status": "REJECTED", "reject_reason": "그날은 일이 많아요"},
    {"status": "PENDING"}, {"status": None}, {"status": "APPROVED", "user_id": None}, {"status": "APPROVED", "dates": None},
    {"status": "APPROVED", "user_id": "숫자아님"},
])
def test_dayoff(monkeypatch, fields):
    def call(code, made):
        asked = {"id": 7, "user_id": made.installer.id, "dates": ["2026-03-04", "2026-03-05"], "reject_reason": None}
        return code.notify_dayoff_decided(db_session, types.SimpleNamespace(**{**asked, **fields}), actor_user_id=None)

    after = _both(monkeypatch, _site(), call)
    decided = str(fields["status"]).strip().upper() in ("APPROVED", "REJECTED") and "user_id" not in fields
    assert after["answer"] == int(decided)
    assert (("rollback",) in after["steps"]) == (fields.get("user_id") == "숫자아님")


@pytest.mark.parametrize(("manager", "people", "count"), [
    ("이영희", {}, 4), ("", {}, 3), ("ship", {}, 3), ("ship, 이영희", {}, 4), ("없는사람", {}, 3),
])
def test_done_and_undone(monkeypatch, manager, people, count):
    for call in (
        lambda code, made: code.notify_construction_done(db_session, made.order, ["홍길동"], actor_user_id=made.installer.id),
        lambda code, made: code.notify_construction_done(db_session, made.order, None),
        lambda code, made: code.notify_construction_undone(db_session, made.order, "홍길동", actor_user_id=made.installer.id),
    ):
        after = _both(monkeypatch, _site(manager=manager, **people), call)
        assert after["answer"] == count
        assert _outside(after) == ["push", "screen"] * count


def test_sales_name_that_reaches_nobody_is_still_written(monkeypatch):
    for module in (old, new):
        monkeypatch.setattr(module, "sales_names", lambda *_args: "없는사람, 김철수")
    after = _both(monkeypatch, _site(), lambda code, made: code.notify_construction_done(db_session, made.order, ["홍길동"]))
    assert after["answer"] == 4
    assert any("없는사람, 김철수" in step[2] for step in after["steps"] if step[0] == "sql")


@pytest.mark.parametrize("rollback_fails", [False, True])
@pytest.mark.parametrize("kind", ["assigned", "dayoff", "done", "undone"])
def test_a_failed_save_never_stops_the_work(monkeypatch, kind, rollback_fails):
    def call(code, made):
        def boom(*_args, **_options):
            raise RuntimeError("저장 실패")

        with monkeypatch.context() as patch:
            patch.setattr(code, "fan_out_new_notification", boom)
            if rollback_fails:
                patch.setattr(db_session(), "rollback", boom)
            if kind == "assigned":
                return code.notify_installer_assigned(db_session, made.order, ["홍길동"])
            if kind == "dayoff":
                asked = types.SimpleNamespace(id=7, user_id=made.installer.id, dates=[], status="APPROVED")
                return code.notify_dayoff_decided(db_session, asked)
            if kind == "done":
                return code.notify_construction_done(db_session, made.order, ["홍길동"])
            return code.notify_construction_undone(db_session, made.order, "홍길동")

    after = _both(monkeypatch, _site(), call)
    assert after["answer"] == 0
    assert _outside(after) == []
    assert (("rollback",) in after["steps"]) is not rollback_fails
    assert len([line for line in after["logs"] if line[1] == "WARNING"]) == 1 + rollback_fails


def test_a_failed_push_keeps_the_notice(monkeypatch):
    for module in (push_sender, push_queue):
        monkeypatch.setattr(module, "enqueue_push_for_notification", _note("push", fails=True))
    after = _both(monkeypatch, _site(), lambda code, made: code.notify_construction_done(db_session, made.order, ["홍길동"]))
    assert after["answer"] == 4
    assert _outside(after) == ["push"] * 4


def test_names_on_the_done_notice():
    def names(code):
        def of(workers, user=None):
            row = types.SimpleNamespace(structured_data={"shipment": {"construction_workers": workers}})
            return code.done_installer_names(row, user)

        return [of(["홍길동", "김철수"], types.SimpleNamespace(name="이영희")), of([], types.SimpleNamespace(name=" 이영희 ")),
                of([], types.SimpleNamespace(name=None)), of([]),
                code.added_names(["홍길동"], ["홍길동", "김철수", " 김철수"]), code.added_names(None, None)]

    assert names(new) == names(old)
    assert names(new)[:4] == [["홍길동", "김철수"], ["이영희"], [], []]


def test_customer_name_falls_back_to_the_order_column():
    for sd in (None, [], {}, {"parties": None}, {"parties": {"customer": {"name": " 박손님 "}}}):
        for column in (None, " 김철수 "):
            row = types.SimpleNamespace(structured_data=sd, customer_name=column)
            assert new._customer(row) == old._customer(row)
