"""사용자 수정 화면 '보이는 메뉴' 칸 — 그려짐 · 저장 · 막기(설계서 docs/specs/2026-12-20-team-menu-choice_SPEC.md 6 · 7-2 · 8 · 9절).

- GET: 열한 줄 체크(``name="menu_on"``) · 숨은 칸 ``menu_form_present`` · 센 글 · 못 고르는 줄은 꺼짐과 이유 글 · 팀 칸 아래 안내(따로 고른 줄이 있을 때만 보임).
- POST: 팀 기본값에 더한 줄 · 뺀 줄만 저장 · 팀 기본값과 같으면 NULL · 못 고르는 줄은 값이 와도 무시 · 팀을 바꾸면 비움.
- 하나도 안 남기면 다른 칸도 저장하지 않고 방금 고른 체크 그대로 다시 그림. 숨은 칸이 없는 옛 폼은 지금 값을 지킴. 감사 글이 남는다.
되돌리면 실패: 칸이 없는 폼이 고른 줄을 지움 · 팀을 바꿔도 고른 줄이 남음 · 0개로 저장됨 · 권한 없는 줄이 저장됨. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

from db import db_session
from models import SecurityLog
from foms.services.common.menu_choice import MENU_IDS
from tests.domains.test_admin_user_production_part import (  # noqa: F401 — _reset_rate_limits 는 자동 fixture
    _admin_client,
    _edit,
    _make_user,
    _reset_rate_limits,
    _user,
)
from tests.support.company_admin_paths import _AUDITED_USER_FIELDS, _user_audit_snapshot

NO_PERMISSION = ("settlement", "partner_statements")  # 직원(STAFF)은 두 줄 권한이 없다
SELECTABLE = tuple(menu_id for menu_id in MENU_IDS if menu_id not in NO_PERMISSION)


def _page(admin, uid: int) -> str:
    resp = admin.get(f"/admin/users/edit/{uid}")
    assert resp.status_code == 200, resp.get_data(as_text=True)[:400]
    return resp.get_data(as_text=True)


def _checked(html: str) -> set[str]:
    found = set()
    for tag in re.findall(r"<input[^>]*name=\"menu_on\"[^>]*>", html):
        if " checked" in tag:
            found.add(re.search(r'value="([^"]+)"', tag).group(1))
    return found


def _except(*ids: str) -> list[str]:
    return [menu_id for menu_id in SELECTABLE if menu_id not in ids]


def _sales() -> int:
    return _make_user(team="SALES")


def test_form_draws_eleven_rows_with_count_and_no_permission_rows_off(app):
    admin = _admin_client(app)
    html = _page(admin, _sales())
    assert html.count('name="menu_on"') == 11
    assert 'name="menu_form_present" value="1"' in html
    assert "보이는 메뉴" in html and "11개 중 9개 보임" in html
    assert "영업팀 기본 메뉴를 따릅니다. 이 사람만 다르게 하려면 아래에서 고칩니다." in html
    assert "메뉴에서만 숨깁니다. 주소를 직접 열면 지금처럼 열립니다." in html
    assert "팀 기본값으로" in html and "권한이 없어 보이지 않습니다." in html
    assert _checked(html) == set(SELECTABLE)  # 권한 없는 두 줄은 켜져 있지 않다
    for menu_id in NO_PERMISSION:
        tag = re.search(rf"<input[^>]*value=\"{menu_id}\"[^>]*>", html).group(0)
        assert " disabled" in tag and " checked" not in tag
    assert "이 사람만 보임</span>" not in html and "이 사람만 숨김</span>" not in html  # 팀 기본값 그대로라 표시가 없다


def test_team_note_is_hidden_until_the_person_differs(app):
    admin = _admin_client(app)
    uid = _sales()
    note = re.compile(r"<div class=\"form-text foms-menu-choice__team-note\"[^>]*>")
    assert " hidden" in note.search(_page(admin, uid)).group(0)
    target = _user(uid)
    target.menu_choice = {"add": [], "remove": ["history"]}
    db_session.commit()
    html = _page(admin, uid)
    assert " hidden" not in note.search(html).group(0)
    assert "11개 중 8개 보임" in html and "이 사람만 숨김" in html
    assert "history" not in _checked(html)


def test_saving_removed_and_added_rows_stores_difference_from_team_default(app):
    admin = _admin_client(app)
    uid = _make_user(team="PRODUCTION")  # 생산팀 기본값은 대시보드 · 실측 · 이력이 숨김
    on = [menu_id for menu_id in SELECTABLE if menu_id not in ("production", "dashboard", "measurement", "history")]
    on.append("history")  # 더함: 이력 / 뺌: 생산
    resp = _edit(admin, uid, menu_form_present="1", menu_on=on)
    assert resp.status_code == 302, resp.get_data(as_text=True)[:400]
    assert _user(uid).menu_choice == {"add": ["history"], "remove": ["production"]}
    html = _page(admin, uid)
    assert _checked(html) == set(on)
    assert "이 사람만 보임" in html and "이 사람만 숨김" in html


def test_saving_same_as_team_default_stores_null(app):
    admin = _admin_client(app)
    uid = _sales()
    target = _user(uid)
    target.menu_choice = {"add": [], "remove": ["history"]}
    db_session.commit()
    resp = _edit(admin, uid, menu_form_present="1", menu_on=list(SELECTABLE))
    assert resp.status_code == 302
    assert _user(uid).menu_choice is None  # [팀 기본값으로] 뒤 저장 = 칸 비움


def test_rows_the_person_cannot_open_are_ignored_even_if_sent(app):
    admin = _admin_client(app)
    uid = _sales()
    resp = _edit(admin, uid, menu_form_present="1", menu_on=list(MENU_IDS))  # 권한 없는 두 줄까지 켜서 보냄
    assert resp.status_code == 302
    assert _user(uid).menu_choice is None  # 두 줄은 더함으로 남지 않는다
    resp = _edit(admin, uid, menu_form_present="1", menu_on=_except("history"))
    assert resp.status_code == 302
    assert _user(uid).menu_choice == {"add": [], "remove": ["history"]}  # 권한 없는 두 줄이 뺌에도 끼지 않는다


def test_construction_team_locked_rows_cannot_be_added(app):
    admin = _admin_client(app)
    uid = _make_user(team="CONSTRUCTION")
    resp = _edit(admin, uid, menu_form_present="1", menu_on=["dashboard", "history", "construction", "completion"])
    assert resp.status_code == 302
    # 시공팀 기본값 = 출고 · AS · 시공 · 완료(AS 는 AS 담당이 아니면 못 고르는 줄). 못 여는 줄은 켜서 보내도 더함에 못 낀다
    assert _user(uid).menu_choice == {"add": [], "remove": ["shipment"]}
    html = _page(admin, uid)
    assert "시공팀은 열 수 없는 화면입니다." in html


def test_changing_team_clears_the_choice_and_tells_and_audits(app):
    admin = _admin_client(app)
    uid = _sales()
    target = _user(uid)
    target.menu_choice = {"add": [], "remove": ["history"]}
    db_session.commit()
    resp = _edit(admin, uid, team="DRAWING", menu_form_present="1", menu_on=_except("history"))
    assert resp.status_code == 302
    assert _user(uid).menu_choice is None and _user(uid).team == "DRAWING"
    with admin.session_transaction() as sess:
        flashes = [message for _category, message in sess.get("_flashes", [])]
    assert "팀이 바뀌어 따로 고른 메뉴를 지웠습니다. 새 팀 기본 메뉴를 따릅니다." in flashes
    db_session.remove()
    row = db_session.query(SecurityLog).filter(SecurityLog.action == "USER_UPDATE", SecurityLog.target_id == uid).one()
    assert row.detail["changes"]["menu_choice"] == {"from": {"add": [], "remove": ["history"]}, "to": None}
    assert "보이는 메뉴 더함:" not in row.message and "보이는 메뉴 뺌: 이력 → 팀 기본값 그대로" in row.message


def test_changing_team_without_a_custom_choice_says_nothing_about_menus(app):
    admin = _admin_client(app)
    uid = _sales()
    resp = _edit(admin, uid, team="DRAWING", menu_form_present="1", menu_on=list(SELECTABLE))
    assert resp.status_code == 302
    with admin.session_transaction() as sess:
        flashes = [message for _category, message in sess.get("_flashes", [])]
    assert not [message for message in flashes if "따로 고른 메뉴" in message]


def test_zero_rows_saves_nothing_and_redraws_with_chosen_checks(app):
    admin = _admin_client(app)
    uid = _sales()
    resp = _edit(admin, uid, name="바뀌면 안 됨", menu_form_present="1")  # 켠 줄이 하나도 없다
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "보이는 메뉴를 하나 이상 남겨 주세요." in html
    assert _checked(html) == set()
    saved = _user(uid)
    assert saved.name != "바뀌면 안 됨" and saved.menu_choice is None


def test_only_unselectable_rows_sent_counts_as_zero(app):
    admin = _admin_client(app)
    uid = _sales()
    resp = _edit(admin, uid, menu_form_present="1", menu_on=list(NO_PERMISSION))
    assert resp.status_code == 200 and "보이는 메뉴를 하나 이상 남겨 주세요." in resp.get_data(as_text=True)


def test_old_form_without_the_hidden_field_keeps_current_value(app):
    admin = _admin_client(app)
    uid = _sales()
    target = _user(uid)
    target.menu_choice = {"add": [], "remove": ["history"]}
    db_session.commit()
    resp = _edit(admin, uid, name="이름만 바꿈")  # menu_form_present · menu_on 둘 다 없음
    assert resp.status_code == 302
    saved = _user(uid)
    assert saved.name == "이름만 바꿈" and saved.menu_choice == {"add": [], "remove": ["history"]}
    resp = _edit(admin, uid, team="DRAWING")  # 팀을 바꿔도 칸이 없는 폼은 건드리지 않는다
    assert resp.status_code == 302 and _user(uid).menu_choice == {"add": [], "remove": ["history"]}


def test_saving_other_fields_with_field_present_and_unchanged_keeps_value(app):
    admin = _admin_client(app)
    uid = _sales()
    target = _user(uid)
    target.menu_choice = {"add": [], "remove": ["history"]}
    db_session.commit()
    resp = _edit(admin, uid, menu_form_present="1", menu_on=_except("history"))
    assert resp.status_code == 302
    assert _user(uid).menu_choice == {"add": [], "remove": ["history"]}


def test_saving_writes_audit_line_with_names(app):
    admin = _admin_client(app)
    uid = _sales()
    resp = _edit(admin, uid, menu_form_present="1", menu_on=_except("dashboard", "measurement"))
    assert resp.status_code == 302
    db_session.remove()
    row = db_session.query(SecurityLog).filter(SecurityLog.action == "USER_UPDATE", SecurityLog.target_id == uid).one()
    assert "보이는 메뉴 팀 기본값 그대로 → 뺌: 대시보드 · 실측" in row.message
    assert row.detail["changes"]["menu_choice"] == {"from": None, "to": {"add": [], "remove": ["dashboard", "measurement"]}}


def test_menu_change_alone_does_not_end_the_session(app):
    admin = _admin_client(app)
    uid = _sales()
    before = _user(uid).session_version
    assert _edit(admin, uid, menu_form_present="1", menu_on=_except("history")).status_code == 302
    assert _user(uid).session_version == before


def test_audit_snapshot_carries_the_choice():
    assert "menu_choice" in _AUDITED_USER_FIELDS
    uid = _sales()
    assert _user_audit_snapshot(_user(uid))["menu_choice"] is None
    target = _user(uid)
    target.menu_choice = {"add": [], "remove": ["history"]}
    db_session.commit()
    assert _user_audit_snapshot(_user(uid))["menu_choice"] == {"add": [], "remove": ["history"]}
    target = _user(uid)
    target.menu_choice = {"add": [], "remove": []}  # 차이 없는 빈 값은 칸 비움과 같게 본다
    db_session.commit()
    assert _user_audit_snapshot(_user(uid))["menu_choice"] is None


def test_saving_keeps_entries_for_rows_that_are_not_selectable_right_now(app):
    """지금 못 고르는 줄(권한 없음)은 화면에 체크칸이 없다. 거기 이미 적힌 더함 · 뺌은 다른 줄을 고쳐 저장해도 남는다."""
    admin = _admin_client(app)
    uid = _sales()  # 직원은 정산 · 거래명세서 권한이 없어 두 줄을 못 고른다
    target = _user(uid)
    target.menu_choice = {"add": ["settlement"], "remove": ["history"]}
    db_session.commit()
    resp = _edit(admin, uid, menu_form_present="1", menu_on=_except("history", "dashboard"))  # 대시보드를 새로 뺌
    assert resp.status_code == 302, resp.get_data(as_text=True)[:400]
    saved = _user(uid).menu_choice
    assert saved["add"] == ["settlement"], saved  # 못 고르는 줄의 더함이 지워지지 않았다
    assert sorted(saved["remove"]) == ["dashboard", "history"], saved


def test_saving_keeps_unselectable_remove_entry_too(app):
    admin = _admin_client(app)
    uid = _make_user(team="CONSTRUCTION")  # AS 담당이 아니라 AS 줄을 못 고른다
    target = _user(uid)
    target.menu_choice = {"add": [], "remove": ["as"]}
    db_session.commit()
    resp = _edit(admin, uid, menu_form_present="1", menu_on=["dashboard", "history", "construction", "completion"])
    assert resp.status_code == 302, resp.get_data(as_text=True)[:400]
    saved = _user(uid).menu_choice
    assert "as" in saved["remove"] and "shipment" in saved["remove"], saved


def test_construction_as_alone_is_zero_rows_for_the_person_form(app):
    """시공팀 AS 줄은 때에 따라 보이는 줄이라 그것만 켜져 있으면 하나도 안 남긴 것으로 센다(설계서 8절)."""
    admin = _admin_client(app)
    uid = _make_user(team="CONSTRUCTION")
    target = _user(uid)
    target.as_installer = True  # AS 줄을 고를 수 있는 사람
    db_session.commit()
    resp = _edit(admin, uid, name="바뀌면 안 됨", menu_form_present="1", menu_on=["as"], as_installer="on")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "보이는 메뉴를 하나 이상 남겨 주세요." in html
    assert _user(uid).name != "바뀌면 안 됨"
    resp = _edit(admin, uid, menu_form_present="1", menu_on=["as", "construction"], as_installer="on")
    assert resp.status_code == 302  # AS 말고 다른 줄이 하나라도 남으면 저장된다


def test_edit_page_tells_the_script_which_rows_do_not_count(app):
    admin = _admin_client(app)
    construction = _make_user(team="CONSTRUCTION")
    assert "data-menu-conditional='[&#34;as&#34;]'" in _page(admin, construction) or "data-menu-conditional='[\"as\"]'" in _page(admin, construction)
    assert "data-menu-conditional='[]'" in _page(admin, _sales())
