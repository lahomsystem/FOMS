"""종 · 급한 호출 · 휴대폰 상태에서 드물게 지나가는 갈래가 옛 코드와 새 코드에서 똑같은지 본다."""
from __future__ import annotations

import types

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from db import db_session
from foms.areas.alerts.queries.bell import order_data_of
from foms.areas.alerts.service import bell as new_bell
from foms.services.notifications.badge_cache import _badge_cache
from models import NotificationUserState
from tests.domains._alerts_same_support import NOW, Window, alert, both, order, people, swap

BELL = "/erp/api/notifications"
CALL = "/erp/api/urgent-call"
PUSH = "/erp/api/notifications/push"


def _boom(*_args, **_kwargs):
    raise RuntimeError("일부러 낸 오류")


def _on_pc(app, who):
    """마우스를 쓰는 넓은 창. 이 쿠키가 없으면 휴대폰으로 본다."""
    window = Window(app, who)
    for key, value in (("foms_ptr", "fine"), ("foms_vw", "wide")):
        window.client.set_cookie(key, value)
    return window


def test_freelancer_opens_the_phone_page(app, monkeypatch):
    """켜진 프리랜서는 PC 에서도 휴대폰 주문 화면으로 간다. 다른 직원은 주문 창으로 간다."""
    def story():
        who = people()
        number = alert([who["free"], who["sales"]], order_id=order(), notification_type="ORDER_UPDATED")
        links = []
        with monkeypatch.context() as patch:
            swap(patch, "could_be_freelancer", lambda user: user is not None)
            for name in ("free", "sales"):
                window = _on_pc(app, who[name])
                links += [row["deep_link_url"] for row in window.ask(BELL)["notifications"] if row["id"] == number]
                window.ask(f"/erp/notifications/{number}/open")
                links.append(window.said[-1][4])
        return links

    free, free_open, sales, sales_open = both(app, monkeypatch, story)["답"]
    assert "/mobile" in free and "/mobile" in free_open
    assert "/edit/" in sales and "/edit/" in sales_open


def test_confirm_alerts_start_at_korean_midnight(app, monkeypatch):
    """오늘은 한국 시각 0시부터다. 지금은 한국 낮 12시라 12시간 앞까지만 다시 띄운다."""
    def story():
        who = people()
        home = order()
        trashed = order("김철수", deleted_at=NOW)
        made = [alert([who["sales"]], order_id=number, notification_type="MEASURE_SAME_DAY_ADDED", minutes=minutes)
                for number, minutes in ((home, 5), (home, 11 * 60), (home, 12 * 60 + 1), (trashed, 5))]
        window = Window(app, who["sales"])
        shown = window.ask(BELL + "/pending-interrupts")["data"]["items"]
        return window.said, [item["notification_id"] in made and made.index(item["notification_id"]) for item in shown]

    shown = both(app, monkeypatch, story)["답"][1]
    assert sorted(at for at in shown if at is not False) == [0, 1]  # 주문을 넣을 때 저절로 생긴 알림은 세지 않는다


@pytest.mark.parametrize("left, kept", [(1, True), (0, False), (-1, False)])
def test_badge_memory_ends_on_time(app, monkeypatch, left, kept):
    """기억한 숫자는 끝나는 바로 그때부터 쓰지 않는다."""
    def story():
        who = people()
        alert([who["sales"]])
        with monkeypatch.context() as patch:
            patch.setattr("time.time", lambda: 1000.0)
            _badge_cache[who["sales"]] = (77, 1000.0 + left)
            window = Window(app, who["sales"])
            return window.ask(BELL + "/badge")["count"]

    assert both(app, monkeypatch, story)["답"] == (77 if kept else 1)


def test_nobody_has_no_badge(app):
    with app.app_context():
        assert new_bell.badge_count(None) == 0
        assert order_data_of(db_session, []) == {}


def test_account_vanishes_while_asking(app, monkeypatch):
    """창은 열려 있는데 계정을 못 찾으면 까닭을 알린다."""
    def story():
        who = people()
        window = Window(app, who["sales"])
        with monkeypatch.context() as patch:
            patch.setattr("foms.api.notifications.g", types.SimpleNamespace(current_user=None))
            for module in ("bell", "urgent"):
                patch.setattr(f"foms.areas.alerts.routes.{module}.current_user", lambda: None)
            for path in (BELL, "/erp/api/urgent-targets"):
                window.ask(path)
        return window.said

    assert [row[2] for row in both(app, monkeypatch, story)["답"]] == [404, 404]


def test_urgent_call_from_a_missing_account(app, monkeypatch):
    """보내는 사람의 계정이 없어졌으면 보내지 않는다."""
    def story():
        who = people()
        window = Window(app, who["sales"])
        with monkeypatch.context() as patch:
            for module in ("foms.api.notifications", "foms.areas.alerts.routes.urgent"):
                patch.setattr(f"{module}.session", {"user_id": 999999})
            window.ask(CALL, {"target_user_id": who["admin"], "message": "글"})
        return window.said

    result = both(app, monkeypatch, story)
    assert result["답"][0][2] == 404 and not result["저장"]["Notification"]


def test_urgent_call_on_a_hidden_order(app, monkeypatch):
    """볼 수 없는 주문으로는 급히 부를 수 없다."""
    def story():
        who = people()
        home = order()
        window = Window(app, who["sales"])
        with monkeypatch.context() as patch:
            swap(patch, "user_can_read_order", lambda *_args, **_kwargs: False)
            window.ask(CALL, {"target_user_id": who["admin"], "message": "글", "order_id": home})
        return window.said

    result = both(app, monkeypatch, story)
    assert result["답"][0][2] == 403 and "글" not in [row["message"] for row in result["저장"]["Notification"]]
    assert not [sent for sent in result["보냄"] if sent[0] == "화면" and sent[2].get("message") == "글"]


@pytest.mark.parametrize("name, path, codes", [
    ("sales", "/erp/api/urgent-targets", 500), ("admin", "/admin/api/users", 500), ("admin", PUSH + "/subscriptions-status", 500),
    ("sales", BELL + "/mobile-state", 500),
])
def test_lookup_breaks(app, monkeypatch, name, path, codes):
    """사람과 휴대폰을 읽다가 오류가 나면 까닭을 알린다."""
    def story():
        who = people()
        window = Window(app, who[name])
        with monkeypatch.context() as patch:
            for module in ("foms.web.admin.routes", "foms.api.notifications", "foms.api.notifications.push",
                           "foms.areas.alerts.routes.admin_send", "foms.areas.alerts.routes.urgent",
                           "foms.areas.alerts.routes.push"):
                patch.setattr(f"{module}.get_db", _boom)
            window.ask(path)
        return window.said

    assert both(app, monkeypatch, story)["답"][0][2] == codes


def test_open_even_when_read_mark_fails(app, monkeypatch):
    """읽음을 못 적어도 화면은 열고, 읽음은 되돌린다."""
    def story():
        who = people()
        number = alert([who["sales"]], order_id=order(), notification_type="ORDER_UPDATED")
        window = _on_pc(app, who["sales"])
        with monkeypatch.context() as patch:
            for module in ("foms.web.notification_open", "foms.areas.alerts.routes.open"):
                patch.setattr(f"{module}._record_event", _boom)
            window.ask(f"/erp/notifications/{number}/open")
        db_session.remove()
        return window.said, db_session.query(NotificationUserState.read_at).filter_by(notification_id=number).scalar()

    said, read_at = both(app, monkeypatch, story)["답"]
    assert said[0][2] == 302 and "/edit/" in said[0][4] and read_at is None


def test_rollback_fails_too(app, monkeypatch):
    """보내다 오류가 나고 되돌리기까지 실패해도 처음 까닭을 알린다."""
    def story():
        who = people()
        window = Window(app, who["sales"])
        with monkeypatch.context() as patch:
            swap(patch, "enqueue_side_effect", _boom)
            patch.setattr(Session, "rollback", lambda _session: (_ for _ in ()).throw(ValueError("되돌리기 실패")))
            window.ask(CALL, {"target_user_id": who["admin"], "message": "글"})
        return window.said

    row = both(app, monkeypatch, story)["답"][0]
    assert row[2] == 500 and "되돌리기 실패" not in row[3]["message"]


@pytest.mark.parametrize("state, workers, ready", [
    ("reachable", 1, True), ("reachable", 0, False), ("reachable", None, False), ("down", 2, False),
])
def test_push_is_ready_only_with_a_worker(app, monkeypatch, state, workers, ready):
    def story():
        who = people()
        window = Window(app, who["admin"])
        with monkeypatch.context() as patch:
            for key in ("VAPID_PRIVATE_KEY", "VAPID_PUBLIC_KEY"):
                patch.setenv(key, "k")
            patch.setenv("FOMS_WEB_PUSH_ENABLED", "1")
            swap(patch, "get_rq_runtime_status", lambda: {"state": state, "worker_count": workers})
            window.ask(PUSH + "/health")
        return window.said

    assert both(app, monkeypatch, story)["답"][0][3]["data"]["push_ready"] is ready


@pytest.mark.parametrize("values, day, measured", [
    ({}, "2027-02-10", True), ({}, "2027-02-11", False), ({"deleted_at": NOW}, "2027-02-10", False),
    ({"status": "deleted"}, "2027-02-10", False), ({"status": None}, "2027-02-10", True),
])
def test_measured_that_day(monkeypatch, values, day, measured):
    monkeypatch.setattr(new_bell, "collect_order_schedule_date_specs",
                        lambda _order: [{"kind": "construction", "date": day}, {"kind": "measurement", "date": "2027-02-10"}])
    assert new_bell._measured_on(types.SimpleNamespace(**values), day) is measured


@pytest.mark.parametrize("word", ["read-all", "archive-all"])
def test_mark_all_is_logged_on_my_newest_alert(app, monkeypatch, word):
    """더 새 알림이 남에게만 왔으면, 모두 읽음 · 모두 보관의 기록은 내 알림에 남는다."""
    ids = []

    def story():
        who = people()
        ids[:] = [alert([who["sales"]]), alert([who["admin"]])]
        window = Window(app, who["sales"])
        window.ask(f"{BELL}/{word}", {})
        return window.said

    saved = both(app, monkeypatch, story)["저장"]["NotificationEvent"]
    assert [row["notification_id"] for row in saved] == ids[:1]


def test_archive_and_its_log_are_saved_together(app, monkeypatch):
    """보관한 표시와 기록은 옛 코드와 같은 횟수로 저장된다."""
    def story():
        who = people()
        mine = alert([who["sales"]])
        window, saves = Window(app, who["sales"]), []

        def saved(_session):
            saves.append(1)

        event.listen(Session, "after_commit", saved)
        try:
            for path in (f"/{mine}/archive", "/archive-all"):
                window.ask(BELL + path, {})
        finally:
            event.remove(Session, "after_commit", saved)
        return window.said, len(saves)

    said, _saves = both(app, monkeypatch, story)["답"]
    assert [row[2] for row in said] == [200, 200]
