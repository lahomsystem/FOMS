"""사용자 목록의 차례와 거르기, 가입 신청을 거절해 사용자를 지울 때 남의 알림을 건드리지 않는지를 옛 코드와 새 코드에 견준다."""
from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.core.auth import TEAMS
from models import (
    Notification,
    NotificationEvent,
    NotificationUserState,
    PasswordResetRequest,
    ProductionPartMark,
)
from tests.support import company_admin_people as people
from tests.support.company_admin_compare import Both, ask_both

LIST = "/admin/users"


@pytest.fixture
def ask(app, monkeypatch):
    boss = people.add_admin()

    def send(method: str, url: str, form: dict[str, Any] | None = None) -> Both:
        both = ask_both(app, monkeypatch, boss, method, url, form)
        assert both.new == both.old
        return both

    return send


def _sent_to(both: Both, prefix: str) -> list[int]:
    """화면에서 ``prefix`` 로 보내는 폼의 번호를 위에서부터 읽는다."""
    actions = [action or "" for action, _method in both.new.page["forms"]]
    return [int(action.removeprefix(prefix).split("/")[0]) for action in actions if action.startswith(prefix)]


def test_waiting_people_are_listed_by_team_then_name_then_username(ask):
    first, *_, last = TEAMS
    # (아이디, 팀, 이름). 만드는 차례는 일부러 화면 차례와 다르게 둔다.
    rows = [("p1", last, "가"), ("p2", None, "가"), ("p3", "NO_SUCH_TEAM", "나"),
            ("p4", first, "다"), ("p6", first, "나"), ("p5", first, "나"), ("p7", first, "라")]
    ids = {username: people.add_waiting(username, team=team, name=name) for username, team, name in rows}
    shown = _sent_to(ask("GET", LIST), f"{LIST}/approve/")
    assert shown == [ids[one] for one in ("p5", "p6", "p4", "p7", "p1", "p2", "p3")]


def test_handled_reset_requests_are_not_listed(ask):
    user_id = people.add_person("forgot")
    waiting = people.add_reset_request(user_id)
    for status in ("DONE", "DISMISSED"):
        handled = people.add_reset_request(user_id)
        db_session.get(PasswordResetRequest, handled).status = status
    db_session.commit()
    # 요청 한 건에 폼이 둘(처리 · 무시)이다.
    assert set(_sent_to(ask("GET", LIST), "/admin/password-reset/")) == {waiting}


def test_handling_a_reset_request_closes_only_that_one(ask):
    user_id = people.add_person("forgot")
    other, chosen = people.add_reset_request(user_id), people.add_reset_request(user_id)
    both = ask("POST", f"/admin/password-reset/{chosen}/handle", {"action": "done"})
    statuses = {row["id"]: row["status"] for row in both.new.rows["password_reset_requests"]}
    assert statuses == {other: "PENDING", chosen: "DONE"}


def test_factory_move_counts_a_drawing_that_only_has_the_picker(ask):
    """함께 작업하는 사람 목록이 없는 옛 줄은 맡은 사람 칸만으로 센다."""
    user_id = people.add_person("maker", team="PRODUCTION")
    people.add_held_marks(user_id, count=0)
    order_id = db_session.query(ProductionPartMark).one().order_id
    db_session.add(ProductionPartMark(order_id=order_id, drawing_key="old-row", part="edge", state="NEED",
                                      picked_by_user_id=user_id, picked_by_name="maker 가짜"))
    db_session.commit()
    form = {"username": "maker", "name": "maker 가짜", "role": "STAFF", "team": "PRODUCTION",
            "is_active": "on", "production_factory": "2"}
    both = ask("POST", f"{LIST}/edit/{user_id}", form)
    assert any("작업 중인 장이 1장 있어요" in text for _kind, text in both.new.notices)


def _add_read_notice(user_id: int) -> int:
    """이 사람이 받은 알림 하나와 그 알림의 기록 한 줄을 만들고, 받은 줄의 번호를 돌려준다."""
    note = Notification(notification_type="NOTICE", target_type="USER", title="가짜 알림", message="가짜 글")
    db_session.add(note)
    db_session.flush()
    state = NotificationUserState(notification_id=note.id, user_id=user_id, recipient_source="TEAM")
    db_session.add(state)
    db_session.flush()
    db_session.add(NotificationEvent(notification_id=note.id, user_state_id=state.id, event_type="READ"))
    db_session.commit()
    return state.id


def test_rejecting_a_signup_leaves_other_peoples_notices_alone(ask):
    gone, stays = people.add_waiting(), people.add_person("keeper")
    gone_state, kept_state = _add_read_notice(gone), _add_read_notice(stays)
    rows = ask("POST", f"{LIST}/reject/{gone}").new.rows
    assert [row["id"] for row in rows["notification_user_states"]] == [kept_state]
    assert sorted(row["user_state_id"] or 0 for row in rows["notification_events"]) == [0, kept_state]
    assert gone_state != kept_state and gone not in [row["id"] for row in rows["users"]]
