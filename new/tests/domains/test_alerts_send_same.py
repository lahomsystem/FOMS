"""관리자가 보내는 알림과 급한 호출이 옛 코드와 새 코드에서 똑같이 답하고 저장하고 보내는지 본다."""
from __future__ import annotations

import sys

import pytest

from db import db_session
from models import PartnerOrg, User
from tests.domains._alerts_same_support import Window, alert, both, order, people

SEND = "/erp/api/notifications/send"
CALL = "/erp/api/urgent-call"


def _boom(*_args, **_kwargs):
    raise RuntimeError("일부러 낸 오류")


def _turn_off(user_id: int, *keys: str) -> None:
    db_session.get(User, user_id).notification_off = list(keys)
    db_session.commit()


def test_sending_same(app, monkeypatch):
    """모두 · 팀 · 고른 사람에게 보내기와 거절하는 값."""
    def story():
        who, home = people(), order()
        _turn_off(who["plant"], "announcement")
        admin, manager, sales = (Window(app, who[k]) for k in ("admin", "manager", "sales"))
        bodies = [
            {"title": " 모두에게 ", "message": " 글 "}, {"title": "급함", "is_urgent": True, "target_type": "all", "order_id": str(home)},
            {"title": "일부", "target_type": "TEAM", "target_team": "sales"}, {"title": "일부", "is_urgent": 1, "target_type": "TEAM", "target_team": "CS"},
            {"title": "고름", "target_type": "USER", "target_user_ids": [who["sales"], str(who["sales"]), "글", who["admin"]]},
            {"title": "끈 사람", "target_type": "USER", "target_user_ids": [who["plant"], who["sales"]]},
            {"title": "모두 끔", "target_type": "USER", "target_user_ids": [who["plant"]], "order_id": "글"},
            {"title": "없음", "target_type": "USER", "target_user_ids": ["글"]}, {"title": "주문 글", "order_id": "글"},
            {"title": " "}, {}, {"title": "꼴", "target_type": "ROLE"}, {"title": "팀", "target_type": "TEAM"},
            {"title": "사람", "target_type": "USER"}, {"title": 5}, [1], {"title": "주문 0", "order_id": 0},
        ]
        for body in bodies:
            admin.ask(SEND, body)
        for window in (manager, sales, Window(app, None)):
            window.ask(SEND, bodies[0])
        admin.ask(SEND, bodies[0], headers={})
        return admin.said, manager.said, sales.said

    result = both(app, monkeypatch, story)
    admin, manager, sales = result["답"]
    assert [row[2] for row in admin] == [200] * 6 + [400, 400, 500, 400, 400, 400, 400, 400, 500, 500, 200, 403]
    assert "실시간 전송" in admin[2][3]["message"] and "실시간 전송" not in admin[0][3]["message"]
    assert manager[0][2] == 200 and sales[0][2] == 403
    assert {row[0] for row in result["보냄"]} == {"푸시", "화면"}
    assert {row["action"] for row in result["저장"]["SecurityLog"]} >= {"NOTIFICATION_SENT"}


def test_urgent_targets_same(app, monkeypatch):
    """부를 수 있는 사람 목록. 프리랜서에게는 직급 없이 자기 주문을 맡는 팀만 준다."""
    def story():
        who = people()
        db_session.add_all([
            User(username="s_x", password="x", name="홍길동", role="STAFF", team="모르는팀"),
            User(username="s_y", password="x", name="김철수", role="STAFF", team=None),
            User(username="s_ship", password="x", name="이영희", role="STAFF", team="SHIPMENT"),
            User(username="s_draw", password="x", name="김철수", role="STAFF", team="DRAWING"),
            User(username="s_draw2", password="x", name="김철수", role="STAFF", team="CS"),
        ])
        db_session.commit()
        said = []
        for name in ("admin", "sales", "free", "crew", None):
            window = Window(app, who.get(name))
            window.ask("/erp/api/urgent-targets")
            said += window.said
        return said

    admin, sales, free, *_ = both(app, monkeypatch, story)["답"]
    assert len(admin[3]["targets"]) > len(free[3]["targets"]) > 0
    assert all("role" in t for t in sales[3]["targets"]) and not any("role" in t for t in free[3]["targets"])


def _call_bodies(who: dict[str, int], home: int) -> list:
    """앞의 넷은 받는 값이고 나머지는 거절하는 값이다."""
    pair = [who["sales"], str(who["plant"])]
    return [
        {"target_user_ids": [*pair, who["sales"]], "message": " 급해요 "}, {"target_user_id": who["sales"], "message": "급해요"},
        {"target_user_ids": pair, "message": "급해요", "order_id": str(home)}, {"target_user_id": who["manager"], "message": "가" * 500, "order_id": ""},
        *({"target_user_ids": v, "message": "글"} for v in (
            [], "글", None, [True], [1.5], ["글"], ["１"], ["-1"], [0], [2**63], ["9" * 20], list(range(1, 502)), [who["admin"]], [999],
            [who["gone"]], [who["crew"]], [who["partner"]], [who["gone"], who["crew"]], [who["partner"], who["crew"]])),
        {"target_user_ids": pair, "target_user_id": 1, "message": "글"}, {"message": "글"},
        *({"target_user_ids": pair, "message": v} for v in ("", " ", None, 5, "가" * 501)), {"target_user_ids": pair},
        {"target_user_ids": pair, "message": "글", "order_id": "글"}, {"target_user_ids": pair, "message": "글", "order_id": 999}, [1],
    ]


def _with_partner() -> dict[str, int]:
    """협력사 사람까지 더한 사람들."""
    who = people()
    org = PartnerOrg(name="협력사")
    db_session.add(org)
    db_session.flush()
    guest = User(username="s_partner", password="x", name="이영희", role="PARTNER", partner_org_id=org.id)
    db_session.add(guest)
    db_session.commit()
    return {**who, "partner": guest.id}


def test_urgent_call_same(app, monkeypatch):
    """급한 호출을 보내고, 거절하고, 대기열과 기록에 남기는 것까지."""
    def story():
        who, home = _with_partner(), order()
        admin, free = Window(app, who["admin"]), Window(app, who["free"])
        for body in _call_bodies(who, home):
            admin.ask(CALL, body)
        for name in ("sales", "admin", "manager"):
            free.ask(CALL, {"target_user_id": who[name], "message": "글"})
        admin.ask(CALL, {"target_user_id": who["sales"], "message": "글"}, headers={})
        Window(app, None).ask(CALL, {"target_user_id": who["sales"], "message": "글"})
        return admin.said, free.said

    result = both(app, monkeypatch, story)
    admin, free = result["답"]
    codes = [row[2] for row in admin]
    assert codes[:4] == [200] * 4 and set(codes[4:]) == {400, 403, 404, 422}
    assert {200, 422} == {row[2] for row in free}
    assert len(result["저장"]["DomainSideEffectOutbox"]) >= 6
    assert len([row for row in result["보냄"] if row[0] == "화면"]) >= 6


def test_urgent_call_limits_same(app, monkeypatch):
    """꺼 둔 사람 빼기와, 한 주문으로 한 시간에 다섯 명까지."""
    def story():
        who, home, other = people(), order(""), order()
        window = Window(app, who["admin"])
        for name in ("plant", "sales"):
            _turn_off(who[name], "urgent_mention")
        both_off = [who["plant"], who["sales"]]
        window.ask(CALL, {"target_user_ids": both_off, "message": "글"})
        window.ask(CALL, {"target_user_ids": [*both_off, who["manager"]], "message": "글", "order_id": home})
        kept = {"notification_type": "URGENT_MENTION", "order_id": home, "created_by_user_id": who["admin"]}
        for minutes in (61, 60, 30):
            alert([who["manager"]], minutes=minutes, **kept)
        for _ in range(4):
            window.ask(CALL, {"target_user_id": who["manager"], "message": "글", "order_id": home})
            # 방금 부른 것의 시각은 DB 가 진짜 시계로 적으므로 멈춘 시계에 맞는 호출을 하나 더 둔다.
            alert([who["manager"]], minutes=0, **kept)
        window.ask(CALL, {"target_user_id": who["manager"], "message": "글", "order_id": other})
        window.ask(CALL, {"target_user_id": who["manager"], "message": "글"})
        return window.said

    said = both(app, monkeypatch, story)["답"]
    assert said[0][3]["error"] == "ALL_TURNED_OFF" and said[1][3]["data"]["sent_count"] == 1
    assert [row[2] for row in said[2:]] == [200, 200, 200, 429, 200, 200]


@pytest.mark.parametrize("broken", ["fan_out_new_notification", "enqueue_side_effect", "invalidate_badge_cache_for_user_ids", "log_access"])
def test_failing_sends_same(app, monkeypatch, broken):
    """보내다가 오류가 나면 되돌린 것과 답이 같다. 저장을 마친 뒤의 오류면 저장한 것은 남는다."""
    def story():
        who, home = people(), order()
        window = Window(app, who["admin"])
        with monkeypatch.context() as patch:
            for name in ("foms.api.notifications", "foms.areas.alerts.service.send", "foms.areas.alerts.service.urgent"):
                patch.setattr(sys.modules[name], broken, _boom, raising=False)
            window.ask(SEND, {"title": "모두"})
            window.ask(CALL, {"target_user_id": who["sales"], "message": "글", "order_id": home})
        return window.said

    result = both(app, monkeypatch, story)
    assert 500 in {row[2] for row in result["답"]}
