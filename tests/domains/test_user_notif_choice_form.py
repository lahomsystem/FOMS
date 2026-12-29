"""사용자 수정 화면 '받을 알림' 칸 — 그려짐 · 저장 · 막기(설계서 docs/specs/2026-12-18-user-notification-choice_SPEC.md §3 · §5 · §7).

- GET: 묶음 11개 · 줄마다 체크(``name="notif_on"``) · 숨은 칸 ``notif_form_present`` · 안내 글 · [모두 받기] · 꺼진 줄이 있는 묶음만 펼친 채.
- POST: 일부를 끄면 ``user.notification_off`` 에 그 줄 이름들 · 모두 켜면 None · 숨은 칸이 없는 옛 폼은 지금 값을 지킴.
- 막는 이유 글(``validate_off``)이 오면 다른 칸도 저장하지 않고 화면을 다시 그리며, 방금 고른 체크가 그대로 보인다.
- 관리자가 아니면 못 바꾼다. 감사 스냅샷에 칸이 들어 있다.
되돌리면 실패: 칸이 없는 폼이 알림을 다 켜 버림 · 막는 글이 와도 저장됨 · 관리자 아닌 사람이 바꿈. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

import pytest

from db import db_session
from models import User
from foms.services.notifications import choice_catalog
from foms.web.auth import routes as auth_routes
from foms.web.auth.routes import _AUDITED_USER_FIELDS, _user_audit_snapshot
from tests.domains.test_admin_user_production_part import (  # noqa: F401 — _reset_rate_limits 는 자동 fixture
    _admin_client,
    _edit,
    _login,
    _make_user,
    _reset_rate_limits,
    _user,
)

PAGE_TITLE = "받을 알림"
INTRO = "끈 알림은 이 사람에게 아예 가지 않습니다. 폰도 울리지 않고 종 목록에도 나오지 않습니다."
KEYS = sorted(choice_catalog.ALL_ITEM_KEYS)


@pytest.fixture(autouse=True)
def _order_hold_on(monkeypatch):
    """모든 줄을 그리게 스위치로 여는 줄까지 켠다."""
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")


def _page(admin, uid: int) -> str:
    resp = admin.get(f"/admin/users/edit/{uid}")
    assert resp.status_code == 200, resp.get_data(as_text=True)[:400]
    return resp.get_data(as_text=True)


def _saved_off(uid: int) -> set[str]:
    return set(_user(uid).notification_off or [])


def _checked_keys(html: str) -> set[str]:
    """화면에서 켜진(checked) 줄 이름들."""
    found = set()
    for tag in re.findall(r"<input[^>]*name=\"notif_on\"[^>]*>", html):
        value = re.search(r'value="([^"]+)"', tag).group(1)
        if " checked" in tag:
            found.add(value)
    return found


def test_form_draws_eleven_groups_and_every_item_check(app):
    admin = _admin_client(app)
    uid = _make_user(team="CS")
    html = _page(admin, uid)
    assert len(choice_catalog.GROUPS) == 11
    assert html.count("data-notif-group>") == 11
    assert html.count('name="notif_on"') == len(KEYS)
    assert 'name="notif_form_present" value="1"' in html
    assert PAGE_TITLE in html and INTRO in html and "모두 받기" in html
    for group in choice_catalog.GROUPS:
        assert group.label in html
        assert f"{len(group.items)}개 중 {len(group.items)}개 받음" in html
    assert _checked_keys(html) == set(KEYS)  # 아무것도 안 껐으면 전부 켜짐
    panels = re.findall(r"<div class=\"foms-notif-choice__items\"[^>]*>", html)
    assert len(panels) == 11 and all(" hidden" in p for p in panels)  # 접힘이 기본


def test_rows_of_a_feature_that_is_off_are_neither_drawn_nor_saved(app, monkeypatch):
    """주문 보류를 켜지 않았으면 그 줄은 화면에 없고, 저장해도 그 알림이 꺼지지 않는다."""
    monkeypatch.setenv("FOMS_ORDER_HOLD", "0")
    admin = _admin_client(app)
    uid = _make_user(team="CS")
    html = _page(admin, uid)
    assert "주문 보류" not in html and _checked_keys(html) == set(KEYS) - {"order_hold"}
    assert _edit(admin, uid, notif_form_present="1", notif_on=[]).status_code == 302
    assert _saved_off(uid) == set(KEYS) - {"order_hold"}


def test_group_with_an_off_item_starts_open_and_others_collapsed(app):
    admin = _admin_client(app)
    uid = _make_user(team="CS")
    first_group = choice_catalog.GROUPS[0]
    off_key = first_group.items[0].key
    target = _user(uid)
    target.notification_off = [off_key]
    db_session.commit()
    html = _page(admin, uid)
    assert off_key not in _checked_keys(html)
    assert f"{len(first_group.items)}개 중 {len(first_group.items) - 1}개 받음" in html
    panels = re.findall(r"<div class=\"foms-notif-choice__items\"[^>]*>", html)
    assert len(panels) == 11
    opened = [p for p in panels if " hidden" not in p]
    assert len(opened) == 1 and f"notif_items_{first_group.key}" in opened[0]


def test_saving_some_off_stores_those_keys_and_logs_them(app):
    admin = _admin_client(app)
    uid = _make_user(team="CS")
    off = {KEYS[0], KEYS[-1]}
    resp = _edit(admin, uid, notif_form_present="1", notif_on=[k for k in KEYS if k not in off])
    assert resp.status_code == 302, resp.get_data(as_text=True)[:400]
    assert _saved_off(uid) == off
    assert _checked_keys(_page(admin, uid)) == set(KEYS) - off  # 다시 열면 그대로 보임


def test_saving_everything_on_clears_the_column(app):
    admin = _admin_client(app)
    uid = _make_user(team="CS")
    target = _user(uid)
    target.notification_off = [KEYS[0]]
    db_session.commit()
    resp = _edit(admin, uid, notif_form_present="1", notif_on=KEYS)
    assert resp.status_code == 302
    assert _user(uid).notification_off is None  # [모두 받기] 뒤 저장 = 칸 비움


def test_old_form_without_the_hidden_field_keeps_current_value(app):
    admin = _admin_client(app)
    uid = _make_user(team="CS")
    target = _user(uid)
    target.notification_off = [KEYS[1]]
    db_session.commit()
    resp = _edit(admin, uid, name="이름만 바꿈")  # notif_form_present · notif_on 둘 다 없음
    assert resp.status_code == 302
    saved = _user(uid)
    assert saved.name == "이름만 바꿈" and set(saved.notification_off or []) == {KEYS[1]}


def test_refusal_sentence_saves_nothing_and_redraws_with_chosen_checks(app, monkeypatch):
    monkeypatch.setattr(auth_routes, "validate_notif_off", lambda db, user, off: "이 알림을 받는 관리자가 한 명은 있어야 합니다.")
    admin = _admin_client(app)
    uid = _make_user(team="CS")
    off = {KEYS[2]}
    resp = _edit(admin, uid, name="바뀌면 안 됨", notif_form_present="1", notif_on=[k for k in KEYS if k not in off])
    assert resp.status_code == 200  # 저장하지 않고 화면을 다시 그린다
    html = resp.get_data(as_text=True)
    assert "이 알림을 받는 관리자가 한 명은 있어야 합니다." in html
    assert _checked_keys(html) == set(KEYS) - off  # 방금 고른 모양 그대로
    saved = _user(uid)
    assert saved.name != "바뀌면 안 됨" and not saved.notification_off


def test_non_admin_cannot_open_or_save(app):
    staff = app.test_client()
    _login(staff, _make_user(role="STAFF", team="CS"))
    uid = _make_user(team="CS")
    assert staff.get(f"/admin/users/edit/{uid}").status_code == 302
    resp = _edit(staff, uid, notif_form_present="1", notif_on=[])
    assert resp.status_code == 302
    assert _saved_off(uid) == set()


def test_audit_snapshot_carries_the_off_list():
    assert "notification_off" in _AUDITED_USER_FIELDS
    uid = _make_user(team="CS")
    assert _user_audit_snapshot(_user(uid))["notification_off"] is None
    target = _user(uid)
    target.notification_off = [KEYS[3], KEYS[0]]
    db_session.commit()
    assert _user_audit_snapshot(_user(uid))["notification_off"] == sorted([KEYS[3], KEYS[0]])


def test_real_check_refuses_turning_off_the_last_admin_guarded_line(app):
    admin_id = _make_user(role="ADMIN", team="CS")
    admin = app.test_client()
    _login(admin, admin_id)
    for other in db_session.query(User).filter(User.role == "ADMIN", User.id != admin_id).all():
        other.is_active = False  # 활성 관리자는 이 사람 하나뿐
    db_session.commit()
    guarded = sorted(choice_catalog.ADMIN_GUARDED_KEYS)[0]
    resp = _edit(admin, admin_id, notif_form_present="1", notif_on=[k for k in KEYS if k != guarded])
    assert resp.status_code == 200 and "한 명은 있어야 합니다" in resp.get_data(as_text=True)
    assert not _saved_off(admin_id)
