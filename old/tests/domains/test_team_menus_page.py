"""팀 기본 메뉴 화면(/admin/team-menus) — 설계서 docs/specs/2026-12-20-team-menu-choice_SPEC.md 6 · 7 · 8 · 9절 시험(SQLite 레인).

관리자만 쓴다 · 팀 여덟 곳이 다 그려진다 · 저장과 version 충돌 · 모르는 줄은 버린다 · 감사 한 줄 · 저장한 값이 ``visible_menu_ids`` 에 반영된다.
앱 teardown 이 세션을 닫으므로 요청 뒤에는 정수 id 로 다시 읽는다.
"""
from __future__ import annotations

import html as html_lib

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.common import menu_choice
from foms.services.common.menu_choice import MENU_IDS, team_defaults_snapshot, visible_menu_ids
from models import SecurityLog, SystemSetting, User
from tests.support.session_pin_login import login_pinned

_seq = 0
_CONFLICT = "그사이 다른 사람이 팀 기본 메뉴를 저장했습니다. 화면을 새로 고친 뒤 다시 해 주세요."
_ZERO = "메뉴를 하나 이상 골라 주세요."


@pytest.fixture(autouse=True)
def _fresh_cache():
    menu_choice.clear_cache()
    yield
    menu_choice.clear_cache()


def _make_user(*, role: str = "STAFF", team: str | None = "SALES", menu_choice_value=None, active: bool = True) -> int:
    global _seq
    _seq += 1
    user = User(username=f"tmenu_{_seq}", password=generate_password_hash("Abcdef12"), role=role, team=team,
                name=f"메뉴{_seq}", is_active=active, menu_choice=menu_choice_value)
    db_session.add(user)
    db_session.commit()
    return user.id


def _user(uid: int) -> User:
    db_session.remove()
    return db_session.get(User, uid)


def _client(app, *, role: str = "ADMIN", team: str | None = "CS"):
    client = app.test_client()
    login_pinned(client, _user(_make_user(role=role, team=team)))
    return client


def _admin(app):
    return _client(app)


def _save(client, team: str, shown, *, version: int = 0, **extra):
    data = {"team": team, "base_version": str(version), "menu": list(shown)}
    data.update(extra)
    return client.post("/admin/team-menus/save", data=data, follow_redirects=False)


def _all_but(*hidden: str) -> list[str]:
    return [m for m in MENU_IDS if m not in hidden]


def _audit_rows():
    db_session.remove()
    return db_session.query(SecurityLog).filter(SecurityLog.action == "TEAM_MENU_UPDATE").order_by(SecurityLog.id).all()


# --------------------------------------------------------------------------- #
# 누가 쓰나
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("role", ["STAFF", "MANAGER", "VIEWER"])
def test_non_admin_cannot_open_or_save(app, role):
    client = _client(app, role=role, team="SALES")
    assert client.get("/admin/team-menus").status_code == 302
    resp = _save(client, "SALES", _all_but("history"))
    assert resp.status_code == 302
    db_session.remove()
    assert db_session.query(SystemSetting).filter_by(setting_key=menu_choice.SETTINGS_KEY).count() == 0


def test_anonymous_is_sent_to_login(app):
    resp = app.test_client().get("/admin/team-menus")
    assert resp.status_code == 302
    assert "login" in resp.headers["Location"]


# --------------------------------------------------------------------------- #
# 화면
# --------------------------------------------------------------------------- #
def test_get_draws_every_team_box_with_counts(app):
    admin = _admin(app)
    _make_user(team="SALES")
    _make_user(team="SALES", menu_choice_value={"add": [], "remove": ["history"]})
    _make_user(team=None)
    resp = admin.get("/admin/team-menus")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    for name in ("CS(라홈팀/하우드팀)", "영업팀", "도면팀", "생산팀", "시공팀", "출고팀", "회계팀", "팀 없음"):
        assert name in html
    for key in (*menu_choice.TEAM_KEYS, menu_choice.NO_TEAM):
        assert f'id="team-{key}"' in html
    assert "팀 기본 메뉴" in html and "메뉴에서만 숨깁니다. 주소를 직접 열면 지금처럼 열립니다." in html
    assert "영업팀" in html and " · 2명 · " in html and "따로 고친 사람 1명" in html
    assert "11개 중 11개 보임" in html          # 영업팀 처음 기본값은 열한 줄 모두
    assert "11개 중 8개 보임" in html          # 생산팀 처음 기본값: 대시보드 · 실측 · 이력 숨김


def test_construction_box_dims_locked_rows_and_shows_notes(app):
    html = _admin(app).get("/admin/team-menus").get_data(as_text=True)
    box = html.split('id="team-CONSTRUCTION"', 1)[1].split("</form>", 1)[0]
    assert box.count("disabled") == 6
    assert "시공팀은 열 수 없는 화면입니다." in box
    assert "AS 담당이거나 본인에게 온 AS 가 있는 사람에게만 보입니다." in box
    sales = html.split('id="team-SALES"', 1)[1].split("</form>", 1)[0]
    assert "disabled" not in sales and "시공팀은 열 수 없는 화면입니다." not in sales
    assert sales.count("권한이 있는 사람에게만 보입니다.") == 2          # 정산 · 협력사 명세서(팀 공통)


def test_user_list_links_to_the_page(app):
    admin = _admin(app)
    _make_user(team="SALES")
    html = admin.get("/admin/users").get_data(as_text=True)
    assert "팀 기본 메뉴" in html and 'href="/admin/team-menus"' in html
    assert "/admin/team-menus#team-SALES" in html


def test_page_carries_clean_url_for_reload(app):
    """저장 뒤(?saved=) · 막힌 저장(/save) 화면을 새로 고쳐도 안내가 다시 뜨거나 다시 보낼지 묻지 않게, JS 가 주소를 이 값으로 바꾼다."""
    html = _admin(app).get("/admin/team-menus?saved=SALES").get_data(as_text=True)
    assert 'data-page-url="/admin/team-menus"' in html


# --------------------------------------------------------------------------- #
# 저장 · 반영 · 감사
# --------------------------------------------------------------------------- #
def test_save_stores_and_reaches_visible_menu_ids(app):
    admin = _admin(app)
    member = _make_user(team="SALES")
    resp = _save(admin, "SALES", _all_but("history", "completion"))
    assert resp.status_code == 302 and "saved=SALES" in resp.headers["Location"]
    menu_choice.clear_cache()
    version, hidden = team_defaults_snapshot()
    assert version == 1 and hidden["SALES"] == ("completion", "history")
    assert hidden["PRODUCTION"] == ("dashboard", "measurement", "history")   # 다른 팀은 그대로
    visible = visible_menu_ids(_user(member))
    assert "history" not in visible and "completion" not in visible and "dashboard" in visible
    html = admin.get("/admin/team-menus?saved=SALES").get_data(as_text=True)
    assert "영업팀 기본 메뉴를 저장했습니다. 직원 화면에는 30초쯤 뒤부터 바뀝니다." in html
    assert "11개 중 9개 보임" in html


def test_second_save_with_current_version_works_and_bumps_it(app):
    admin = _admin(app)
    _save(admin, "SALES", _all_but("history"))
    assert _save(admin, "DRAWING", _all_but("production"), version=1).status_code == 302
    menu_choice.clear_cache()
    version, hidden = team_defaults_snapshot()
    assert version == 2 and hidden["SALES"] == ("history",) and hidden["DRAWING"] == ("production",)


def test_stale_version_is_a_conflict_and_nothing_changes(app):
    admin = _admin(app)
    assert _save(admin, "SALES", _all_but("history")).status_code == 302
    resp = _save(admin, "SALES", _all_but("production"), version=0)
    assert resp.status_code == 409
    assert _CONFLICT in resp.get_data(as_text=True)
    menu_choice.clear_cache()
    assert team_defaults_snapshot()[1]["SALES"] == ("history",)
    assert len(_audit_rows()) == 1


def test_json_request_gets_envelope_and_409(app):
    admin = _admin(app)
    ok = admin.post("/admin/team-menus/save", json={"team": "SHIPMENT", "base_version": 0, "menus": _all_but("history")})
    body = ok.get_json()
    assert ok.status_code == 200 and body["success"] is True and body["error"] is None
    assert body["data"]["version"] == 1 and body["data"]["newly_hidden"] == ["history"]
    stale = admin.post("/admin/team-menus/save", json={"team": "SHIPMENT", "base_version": 0, "menus": _all_but("as")})
    assert stale.status_code == 409
    assert stale.get_json() == {"success": False, "data": None, "error": _CONFLICT}
    bad_team = admin.post("/admin/team-menus/save", json={"team": "NOPE", "base_version": 1, "menus": ["as"]})
    assert bad_team.status_code == 400 and bad_team.get_json()["success"] is False


def test_unknown_ids_are_dropped_and_unknown_team_is_refused(app):
    admin = _admin(app)
    resp = _save(admin, "SALES", [*_all_but("history"), "no_such_menu", "<script>"])
    assert resp.status_code == 302
    menu_choice.clear_cache()
    assert team_defaults_snapshot()[1]["SALES"] == ("history",)
    before = team_defaults_snapshot()
    resp = _save(admin, "NOPE", _all_but("history"), version=before[0])
    assert resp.status_code == 302 and "team-menus" in resp.headers["Location"] and "saved" not in resp.headers["Location"]
    menu_choice.clear_cache()
    assert team_defaults_snapshot() == before


def test_audit_row_names_team_and_changes(app):
    admin = _admin(app)
    _save(admin, "PRODUCTION", [*_all_but("dashboard", "measurement"), "history"])  # 이력을 새로 보이게, 앞 둘은 그대로
    rows = _audit_rows()
    assert len(rows) == 1
    row = rows[0]
    assert row.target_type == "team" and "생산팀" in row.message
    assert row.detail["team"] == "생산팀" and row.detail["newly_shown"] == ["history"] and row.detail["newly_hidden"] == []


def test_no_audit_row_when_nothing_changed(app):
    admin = _admin(app)
    resp = _save(admin, "PRODUCTION", _all_but("dashboard", "measurement", "history"))  # 처음 기본값 그대로
    assert resp.status_code == 302
    assert _audit_rows() == []


def test_none_team_box_saves_for_users_without_team(app):
    admin = _admin(app)
    member = _make_user(team=None)
    assert _save(admin, "_NONE", _all_but("completion")).status_code == 302
    menu_choice.clear_cache()
    assert "completion" not in visible_menu_ids(_user(member))


# --------------------------------------------------------------------------- #
# 막는 것
# --------------------------------------------------------------------------- #
def test_zero_choice_is_refused(app):
    admin = _admin(app)
    resp = _save(admin, "SALES", [])
    assert resp.status_code == 400 and _ZERO in resp.get_data(as_text=True)
    resp = _save(admin, "SALES", ["bogus"])        # 모르는 줄만 보내도 0개
    assert resp.status_code == 400 and _ZERO in resp.get_data(as_text=True)
    db_session.remove()
    assert db_session.query(SystemSetting).filter_by(setting_key=menu_choice.SETTINGS_KEY).count() == 0


def test_save_that_leaves_someone_with_no_menu_is_refused_by_name(app):
    admin = _admin(app)
    # 이 사람은 이력만 남기고 전부 따로 뺐다 — 팀 기본값에서 이력까지 숨기면 보이는 메뉴가 0개가 된다.
    keep_only_history = {"add": [], "remove": _all_but("history")}
    uid = _make_user(team="SALES", menu_choice_value=keep_only_history)
    name = _user(uid).name
    resp = _save(admin, "SALES", _all_but("history"))
    assert resp.status_code == 400
    html = html_lib.unescape(resp.get_data(as_text=True))
    assert f"이렇게 저장하면 {name} 님에게 보이는 메뉴가 하나도 없습니다. 그 사람의 '보이는 메뉴'를 먼저 고쳐 주세요." in html
    db_session.remove()
    assert db_session.query(SystemSetting).filter_by(setting_key=menu_choice.SETTINGS_KEY).count() == 0
    # 이력을 남겨 두면 저장된다
    assert _save(admin, "SALES", _all_but("completion")).status_code == 302


def test_inactive_user_does_not_block_the_save(app):
    admin = _admin(app)
    _make_user(team="SALES", active=False, menu_choice_value={"add": [], "remove": _all_but("history")})
    assert _save(admin, "SALES", _all_but("history")).status_code == 302


def test_construction_locked_rows_are_forced_hidden(app):
    admin = _admin(app)
    resp = _save(admin, "CONSTRUCTION", list(MENU_IDS))       # 막힌 여섯 줄까지 보내도
    assert resp.status_code == 302
    menu_choice.clear_cache()
    hidden = set(team_defaults_snapshot()[1]["CONSTRUCTION"])
    assert hidden == {"dashboard", "measurement", "drawing_workbench", "history", "settlement", "partner_statements"}
    only_locked = _save(admin, "CONSTRUCTION", ["dashboard", "history"], version=1)
    assert only_locked.status_code == 400 and _ZERO in only_locked.get_data(as_text=True)


def _box(resp, team: str) -> str:
    return resp.get_data(as_text=True).split(f'id="team-{team}"', 1)[1].split("</form>", 1)[0]


def _is_checked(box: str, menu_id: str) -> bool:
    row = box.split(f'value="{menu_id}"', 1)[1].split("</label>", 1)[0]
    return "checked" in row.split(">", 1)[0]


def test_conflict_render_shows_stored_values_and_new_version(app):
    """낡은 화면으로 저장하면 409 — 다시 그린 상자는 저장된 값과 새 version 이어야 한다(내 체크 + 새 version 이면 두 번째 [저장] 이 남의 저장을 덮는다)."""
    admin = _admin(app)
    _save(admin, "SALES", _all_but("history"))                                   # 다른 관리자가 먼저 저장(version 1)
    resp = _save(admin, "SALES", _all_but("production"), version=0)               # 낡은 화면(version 0)의 저장
    assert resp.status_code == 409 and _CONFLICT in html_lib.unescape(resp.get_data(as_text=True))
    box = _box(resp, "SALES")
    assert 'name="base_version" value="1"' in box
    assert "11개 중 10개 보임" in box
    assert _is_checked(box, "production") and not _is_checked(box, "history")     # 저장된 값(이력만 숨김)이지 내 체크가 아니다
    # 새로 그려진 상자를 그대로 한 번 더 저장해도 먼저 저장한 값이 그대로다.
    again = _save(admin, "SALES", [m for m in MENU_IDS if _is_checked(box, m)], version=1)
    assert again.status_code == 302
    menu_choice.clear_cache()
    assert team_defaults_snapshot()[1]["SALES"] == ("history",)


def test_stale_version_is_a_conflict_even_when_the_choice_is_also_refused(app):
    """낡은 화면 + 0개 선택이어도 거절 이유는 충돌이다(0개 안내 뒤 새 version 이 붙으면 같은 덮어쓰기가 난다)."""
    admin = _admin(app)
    _save(admin, "SALES", _all_but("history"))
    resp = _save(admin, "SALES", [], version=0)
    assert resp.status_code == 409 and _CONFLICT in html_lib.unescape(resp.get_data(as_text=True))
    assert _is_checked(_box(resp, "SALES"), "production") and not _is_checked(_box(resp, "SALES"), "history")


def test_refusal_render_keeps_the_choice_when_version_is_current(app):
    admin = _admin(app)
    keep_only_history = {"add": [], "remove": _all_but("history")}
    _make_user(team="SALES", menu_choice_value=keep_only_history)
    _save(admin, "DRAWING", _all_but("completion"))                                # version 1
    resp = _save(admin, "SALES", _all_but("history"), version=1)                   # 그 사람이 0개가 된다 → 거절
    assert resp.status_code == 400
    box = _box(resp, "SALES")
    assert 'name="base_version" value="1"' in box and not _is_checked(box, "history") and _is_checked(box, "production")


def test_construction_as_alone_does_not_count_as_a_visible_menu(app):
    """시공팀 AS 는 때에 따라 보이는 줄이라 '하나 이상' 에 세지 않는다(설계서 8절)."""
    admin = _admin(app)
    resp = _save(admin, "CONSTRUCTION", ["as"])
    assert resp.status_code == 400 and _ZERO in resp.get_data(as_text=True)
    db_session.remove()
    assert db_session.query(SystemSetting).filter_by(setting_key=menu_choice.SETTINGS_KEY).count() == 0
    assert _save(admin, "CONSTRUCTION", ["as", "shipment"]).status_code == 302
