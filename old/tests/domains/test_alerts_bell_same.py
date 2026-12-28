"""종 알림을 읽고 표시하는 주소가 옛 코드와 새 코드에서 똑같이 답하고 똑같이 저장하는지 본다."""
from __future__ import annotations

import re
import sys

import pytest

from db import db_session
from models import User
from tests.domains._alerts_same_support import NOW, Window, alert, both, order, people

BELL = "/erp/api/notifications"


def _boom(*_args, **_kwargs):
    raise RuntimeError("일부러 낸 오류")


def _seed() -> tuple[dict[str, int], dict[str, int]]:
    """영업 직원이 종에서 만날 만한 알림을 갈래마다 하나씩 넣는다."""
    who = people()
    home, gone, cancelled = order(), order("김철수", status="DELETED"), order("이영희", status="CANCELLED")
    other_day = order("김철수", structured_data={"schedule": {"measurement": {"date": "2027-02-11"}}})
    me, team = who["sales"], [who["sales"], who["admin"], who["plant"], who["crew"]]
    ids = {
        "함께": alert(team, order_id=home, minutes=9),
        "나만": alert([me], target_type="USER", target_user_id=me, minutes=8),
        "남": alert([who["admin"]], minutes=7),
        "읽음": alert([me], state={"read_at": NOW}, minutes=6),
        "보관": alert([me], state={"archived_at": NOW}, minutes=5),
        "급함": alert(team, is_urgent=True, order_id=home, created_by_name="이영희", minutes=4),
        "급함 확인": alert([me], is_urgent=True, state={"ack_at": NOW}, minutes=3),
        "급함 끝냄": alert([me], is_urgent=True, state={"last_delivery_status": "resolved"}, target_type="USER", target_user_id=me),
        "급함 어제": alert(team, is_urgent=True, minutes=24 * 60 + 1),
        "현장": alert(team, is_urgent=True, notification_type="PRODUCTION_FLOOR_NEW_GIVEN", order_id=home, minutes=2),
        "도면": alert(team, notification_type="DRAWING_TRANSFERRED", order_id=home, title="도면", message=None),
    }
    for number in (gone, cancelled, other_day, 999, None, *[home] * 6):
        alert(team, notification_type="MEASURE_SAME_DAY_ADDED", order_id=number, created_by_name="홍길동", minutes=1)
    alert(team, notification_type="MEASURE_SAME_DAY_ADDED", order_id=home, minutes=60 * 24)
    alert(team, notification_type="MEASURE_SAME_DAY_ADDED", order_id=home, state={"ack_at": NOW})
    return who, ids


def test_reading_the_bell_same(app, monkeypatch):
    """목록 · 종 숫자 · 다시 띄울 알림. 팀과 등급마다, 휴대폰과 프리랜서까지. SQL 차례도 같다."""
    def story():
        who, _ = _seed()
        said = []
        for name in ("sales", "admin", "plant", "crew", "free", "gone", None):
            window = Window(app, who.get(name))
            for path in ("", "?unread_only=TRUE&limit=3", "?limit=글", "?limit=0", "/badge", "/badge", "/pending-interrupts", "/pending-urgent"):
                window.ask(BELL + path)
            said.append(window.said)
        phone = Window(app, who["sales"])
        phone.ask(BELL, headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile"})
        return said, phone.said

    said, _ = both(app, monkeypatch, story)["답"]
    listed, unread, wrong, _, first, again, asked, urgent = said[0]
    assert listed[3]["unread_count"] == first[3]["count"] == again[3]["count"] > 0
    assert len(unread[3]["notifications"]) == 3 and wrong[2] == 500
    assert not any("notification" in line for line in again[5]), "30초 안에 다시 물으면 알림을 세지 않는다"
    assert len(asked[3]["data"]["items"]) == 5
    assert len(urgent[3]["data"]["items"]) == 3 and len(said[1][7][3]["data"]["items"]) == 1
    assert said[3][0][3]["notifications"] == []


def test_marking_alerts_same(app, monkeypatch):
    """읽음 · 보관 · 확인. 이미 한 것, 남의 것, 없는 것과 헤더 없는 요청까지."""
    def story():
        who, ids = _seed()
        window, admin, stranger = Window(app, who["sales"]), Window(app, who["admin"]), Window(app, None)
        window.ask(BELL + "/badge")
        for word in ("read", "archive", "ack"):
            for number in (*ids.values(), ids["함께"], 999):
                window.ask(f"{BELL}/{number}/{word}", {})
                window.ask(BELL + "/badge")
            window.ask(f"{BELL}/{ids['함께']}/{word}", {}, headers={})
            stranger.ask(f"{BELL}/{ids['함께']}/{word}", {})
        for word in ("read-all", "archive-all"):
            admin.ask(f"{BELL}/{word}", {}, headers={})
            admin.ask(BELL + "/badge")
            admin.ask(f"{BELL}/{word}", {})
            admin.ask(f"{BELL}/{word}", {})
            admin.ask(BELL + "/badge")
        return window.said, admin.said, stranger.said

    result = both(app, monkeypatch, story)
    codes = {row[2] for row in result["답"][0]}
    assert codes == {200, 403, 404}
    events = {row["event_type"] for row in result["저장"]["NotificationEvent"]}
    assert {"read", "archive", "ack"} <= events
    assert any(row["is_read"] and row["read_by_user_id"] for row in result["저장"]["Notification"])


def test_read_all_alone_same(app, monkeypatch):
    """아무것도 하지 않은 사람이 모두 읽음, 모두 보관을 차례로 누른다."""
    def story():
        who, _ = _seed()
        window = Window(app, who["plant"])
        for word in ("read-all", "archive-all"):
            window.ask(f"{BELL}/{word}", {})
        return window.said

    first, second = both(app, monkeypatch, story)["답"]
    assert first[3]["count"] > 0 and second[3]["count"] > 0


@pytest.mark.parametrize("broken", ["_record_event", "_invalidate_badge_cache"])
def test_failing_marks_same(app, monkeypatch, broken):
    """적다가, 또는 저장한 뒤에 오류가 나면 되돌린 것과 답이 같다."""
    def story():
        who, ids = _seed()
        window = Window(app, who["sales"])
        with monkeypatch.context() as patch:
            for name in ("foms.api.notifications", "foms.areas.alerts.service.bell_marks"):
                patch.setattr(sys.modules[name], broken, _boom)
            for path in (f"/{ids['나만']}/read", f"/{ids['함께']}/archive", f"/{ids['급함']}/ack", "/read-all", "/archive-all"):
                window.ask(BELL + path, {})
        return window.said

    assert {row[2] for row in both(app, monkeypatch, story)["답"]} == {500}


def test_failing_reads_same(app, monkeypatch):
    """읽다가 오류가 나면 종 숫자는 0, 나머지는 까닭을 알려 준다."""
    def story():
        who, _ = _seed()
        window = Window(app, who["sales"])
        with monkeypatch.context() as patch:
            for name in ("foms.api.notifications", "foms.areas.alerts.service.bell", "foms.areas.alerts.routes.bell"):
                patch.setattr(sys.modules[name], "get_db", _boom)
            for path in ("", "/badge", "/pending-interrupts", "/pending-urgent"):
                window.ask(BELL + path)
        return window.said

    assert [row[2] for row in both(app, monkeypatch, story)["답"]] == [500, 200, 500, 500]


def _send_form(html):
    """알림 보내기 화면에서 적어 넣는 칸만 꺼낸다. 스크립트와 둘레 틀은 옛것과 새것이 다르다."""
    form = re.search(r'<form[^>]*id="notifSendForm".*?</form>', str(html), re.S)
    return " ".join(re.sub(r"<!--.*?-->", "", form.group(), flags=re.S).split()) if form else ""


def test_opening_and_admin_pages_same(app, monkeypatch):
    """알림을 눌러 여는 주소와 관리자가 알림을 보내는 화면."""
    def story():
        who, ids = _seed()
        window = Window(app, who["sales"])
        for number in (*ids.values(), ids["함께"], 999):
            window.ask(f"/erp/notifications/{number}/open")
        said = [window.said]
        for name in ("admin", "manager", "sales", None):
            page = Window(app, who.get(name))
            page.ask("/admin/api/users")
            page.ask("/admin/notifications")
            said.append([(*row[:3], row[3] if isinstance(row[3], dict) else _send_form(row[3]), *row[4:]) for row in page.said])
        return said

    result = both(app, monkeypatch, story)
    opened, admin, manager, sales, stranger = result["답"]
    assert {row[2] for row in opened} == {302}
    assert [row[2] for row in admin] == [row[2] for row in manager] == [200, 200]
    assert admin[1][3] and manager[1][3]
    assert 200 not in [row[2] for row in sales + stranger]


def test_gone_user_reads_nothing(app, monkeypatch):
    """로그인한 뒤에 계정이 꺼진 사람은 표시도 할 수 없다."""
    def story():
        who, ids = _seed()
        window = Window(app, who["sales"])
        db_session.get(User, who["sales"]).is_active = False
        db_session.commit()
        window.ask(f"{BELL}/{ids['함께']}/read", {})
        return window.said

    assert both(app, monkeypatch, story)["답"][0][2] != 200
