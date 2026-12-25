"""휴대폰 알림을 켜고 끄고 시험하는 주소가 옛 코드와 새 코드에서 똑같이 답하고 저장하는지 본다."""
from __future__ import annotations

import sys

import pytest

from tests.domains._alerts_same_support import Window, alert, both, people

PUSH = "/erp/api/notifications/push"
PHONE = "https://push.example.com/a"


@pytest.fixture(autouse=True)
def _keys(monkeypatch):
    """휴대폰 알림을 켠 서버."""
    monkeypatch.setenv("FOMS_WEB_PUSH_ENABLED", " On ")
    monkeypatch.setenv("VAPID_PUBLIC_KEY", " 공개키 ")
    monkeypatch.setenv("VAPID_PRIVATE_KEY", " ")


def _boom(*_args, **_kwargs):
    raise RuntimeError("일부러 낸 오류")


def _phone(end: str = "") -> dict:
    return {"endpoint": PHONE + end, "keys": {"p256dh": "ㄱ", "auth": "ㄴ"}, "user_agent": "가" * 600, "platform": "ios",
            "display_mode": "standalone", "permission_state": "granted"}


def test_devices_same(app, monkeypatch):
    """기기를 켜고, 다시 켜고, 끄고, 시험 알림을 보낸다. 남의 기기와 잘못 적은 주소는 거절한다."""
    def story():
        who = people()
        sales, admin = Window(app, who["sales"]), Window(app, who["admin"])
        said_by = {"sales": sales.said, "admin": admin.said}
        sales.ask(PUSH + "/test", {})
        for body in (_phone(), _phone(), _phone("2"), {"endpoint": PHONE + "3", "keys": "글"}, {}, [1], {"endpoint": 5},
                     {"endpoint": "http://push.example.com"}, _phone("가" * 2100)):
            sales.ask(PUSH + "/subscribe", body)
        admin.ask(PUSH + "/subscribe", _phone())
        for window in (sales, admin):
            for raw in (None, "", who["sales"], str(who["sales"]), who["admin"], who["plant"], "글"):
                window.ask(PUSH + "/test", {"user_id": raw})
            for path in ("/vapid-public-key", "/health", "/subscriptions-status", "/subscriptions-status?team=SALES"):
                window.ask(PUSH + path)
            window.ask("/erp/api/notifications/mobile-state")
        for window in (admin, sales, sales):
            for body in (_phone(), _phone("2"), _phone("9"), {}):
                window.ask(PUSH + "/subscribe", body, method="DELETE")
        sales.ask(PUSH + "/subscribe", _phone())
        sales.ask(PUSH + "/subscribe", _phone(), headers={})
        Window(app, None).ask(PUSH + "/subscribe", _phone())
        return said_by

    result = both(app, monkeypatch, story)
    sales, admin = result["답"].values()
    assert [row[2] for row in sales[:4]] == [404, 200, 200, 200] and admin[0][2] == 403
    assert {row[2] for row in sales} >= {200, 400, 403, 404}
    assert [row for row in result["보냄"] if row[0] == "시험"]
    assert any(row["revoked_at"] for row in result["저장"]["NotificationPushSubscription"])


def test_phone_events_same(app, monkeypatch):
    """휴대폰에서 연 것과 닫은 것. 확인했거나 끝낸 알림은 열어도 상태가 그대로다."""
    def story():
        who = people()
        me = [who["sales"]]
        ids = [alert(me), *(alert(me, state={"last_delivery_status": s}) for s in ("ack", "resolved", "sent")), alert([who["admin"]])]
        window = Window(app, who["sales"])
        for number in (*ids, str(ids[0]), 999, "글", None):
            for word in (" Closed ", "opened", "", "눌림"):
                window.ask(PUSH + "/event", {"notification_id": number, "event": word})
        window.ask(PUSH + "/event", [1])
        window.ask(PUSH + "/event", {"notification_id": ids[0], "event": 5})
        for name in ("sales", "crew", "admin"):
            phone = Window(app, who[name])
            phone.ask("/erp/api/notifications/mobile-state")
            window.said += phone.said
        return window.said

    result = both(app, monkeypatch, story)
    assert {row[2] for row in result["답"]} == {200, 400, 404, 500}
    assert [row["last_delivery_status"] for row in result["저장"]["NotificationUserState"]][:4] == ["opened", "ack", "resolved", "opened"]
    assert {row["event_type"] for row in result["저장"]["NotificationEvent"]} == {"opened", "closed"}


@pytest.mark.parametrize(("switch", "public"), [("", "키"), ("0", "키"), ("1", ""), ("yes", "키")])
def test_server_settings_same(app, monkeypatch, switch, public):
    """서버에서 휴대폰 알림을 껐을 때와 열쇠가 없을 때."""
    monkeypatch.setenv("FOMS_WEB_PUSH_ENABLED", switch)
    monkeypatch.setenv("VAPID_PUBLIC_KEY", public)
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "비밀")

    def story():
        who = people()
        said = []
        for name in ("admin", None):
            window = Window(app, who.get(name))
            for path in ("/vapid-public-key", "/health"):
                window.ask(PUSH + path)
            window.ask("/erp/api/notifications/mobile-state")
            for path in ("/subscribe", "/test", "/event"):
                window.ask(PUSH + path, {})
            said += window.said
        return said

    first = both(app, monkeypatch, story)["답"][0]
    assert first[2] == {"키": 200, "": 503}[public] if switch in ("1", "yes") else first[2] == 404


def test_failing_push_same(app, monkeypatch):
    """받다가 오류가 나면 되돌리고 까닭을 알려 준다. 남의 기기를 켜려 한 일은 같은 글로 서버 기록에 남는다."""
    def story():
        who = people()
        number = alert([who["sales"]])
        window = Window(app, who["sales"])
        window.ask(PUSH + "/subscribe", _phone())
        with monkeypatch.context() as patch:
            for name in ("foms.api.notifications.push", "foms.areas.alerts.service.push_subscriptions"):
                patch.setattr(sys.modules[name], "now_utc_naive", _boom)
                patch.setattr(sys.modules[name], "send_test_push", _boom)
            for method, path, body in (("POST", "/subscribe", _phone("2")), ("DELETE", "/subscribe", _phone()), ("POST", "/test", {}),
                                       ("POST", "/event", {"notification_id": number, "event": "opened"})):
                window.ask(PUSH + path, body, method=method)
        warned = []
        with monkeypatch.context() as patch:
            patch.setattr(app.logger, "warning", lambda text, *args, **_: warned.append(text % args))
            Window(app, who["admin"]).ask(PUSH + "/subscribe", _phone())
        return window.said, warned

    said, warned = both(app, monkeypatch, story)["답"]
    assert [row[2] for row in said] == [200, 500, 500, 500, 500]
    assert len(warned) == 1 and PHONE not in warned[0]
