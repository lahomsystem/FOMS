"""새 코드의 화면 스크립트가 낸 오류를 브라우저가 알려 오면, 서버에서 난 오류와 함께 세어 그 구역을 옛 코드로 되돌리는지.

무엇을 알리고 무엇을 알리지 않는지는 ``tests/frontend/shell/screen-errors.test.ts`` 가 본다.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import Flask, g
from flask.testing import FlaskClient

from db import db_session
from foms.platform import area_return, area_switch
from foms.platform.new_areas import area_names, area_of_script
from foms.platform.request_limits import resolve_body_cap
from foms.services.sales_commission.settings import add_rate, load_settings, save_freelancer
from models import Notification, PartnerOrg, SecurityLog, SystemSetting
from tests.support.policy_fixtures import policy_on  # noqa: F401 — fixture
from tests.support.session_login import login_new_user
from tests.support.write_guard_fixture import guard_on  # noqa: F401 — fixture

URL = "/api/foms/screen-error"
SCREEN = "http://localhost/erp/completion?date=2027-01-02&q=홍길동"
TAG = "dist/screen-errors.js"
ROOT = Path(__file__).resolve().parents[2]
TAKEN = {"success": True, "data": None, "error": None}


def stored(key: str) -> dict:
    db_session.expire_all()
    row = db_session.get(SystemSetting, key)
    return row.setting_value if row else {}


@pytest.fixture()
def turn(app: Flask, monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    """DB 의 스위치를 켜고, 서버가 막 떠서 아직 읽지 않은 때로 돌린다."""
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)

    def turn(**modes: str) -> None:
        db_session.merge(SystemSetting(setting_key=area_switch.SETTING_KEY, setting_value=modes))
        db_session.commit()
        monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))

    return turn


@pytest.fixture()
def staff(client: FlaskClient) -> FlaskClient:
    login_new_user(client, "screen-staff", role="STAFF", team="SHIPMENT")
    return client


def tell(client: FlaskClient, script: object = "completion-board", kind: object = "TypeError", screen: str | None = SCREEN):
    return client.post(URL, json={"script": script, "kind": kind}, headers={"Referer": screen} if screen else {})


def whys(area: str = "completion") -> list[str]:
    return [seen["why"] for seen in stored(area_switch.FAILURES_KEY).get(area, {}).get("recent", [])]


def test_third_screen_error_brings_back_the_old_code(turn, staff) -> None:
    login_new_user(staff.application.test_client(), "screen-boss", role="ADMIN")
    turn(completion="all", history="all")

    answers = [tell(staff, kind=kind) for kind in ("TypeError", "RangeError", "TypeError", "TypeError")]

    assert [(answer.status_code, answer.json) for answer in answers] == [(200, TAKEN)] * 4
    assert stored(area_switch.SETTING_KEY) == {"completion": "old", "history": "all"}
    returned = stored(area_switch.FAILURES_KEY)["completion"]["returned"]
    assert returned["why"] == "화면에서 TypeError, /erp/completion · 화면에서 RangeError, /erp/completion" and returned["times"] == 3
    [alert] = db_session.query(Notification).filter_by(notification_type=area_return.NOTIFICATION_TYPE).all()
    assert alert.message.startswith("완료 화면의 새 코드에서 1시간 안에 오류가 3번 나서")
    assert db_session.query(SecurityLog).filter(SecurityLog.message.like("구역 스위치 completion:%")).count() == 1


@pytest.mark.parametrize("script, area", [
    ("completion", "completion"), ("completion-board", "completion"), ("order-edit-items-md", "order_edit"), ("naver-act-x", "naver_act"),
    ("crew-pay-my", "crew_pay"), ("as-board-list", "as_board"), ("completions-x", None), ("overlay-fab", None), ("screen-errors", None),
])
def test_file_name_tells_the_area(script, area) -> None:
    assert area_of_script(script) == area


def test_longest_area_name_wins(monkeypatch) -> None:
    monkeypatch.setattr("foms.platform.new_areas.area_names", lambda: ("naver", "naver_act", "naver_act_more", "zeta"))
    assert [area_of_script(name) for name in ("naver-act-x", "naver-action", "naver-act")] == ["naver_act", "naver", "naver_act"]


def test_every_built_script_belongs_to_its_own_folder() -> None:
    """남의 구역으로 세면 멀쩡한 구역이 옛 코드로 돌아간다."""
    areas, wrong = area_names(), []
    for table in (ROOT / "frontend").glob("*/entries.json"):
        groups = json.loads(table.read_text(encoding="utf-8"))
        owner = table.parent.name if table.parent.name in areas else None
        wrong += [name for group in ("shared", "screens") for name in groups.get(group, {}) if area_of_script(name) != owner]
    assert wrong == []


def test_only_areas_on_the_new_code_are_counted(turn, staff) -> None:
    turn(completion="old", history="all")
    for script in ("completion-board", "overlay-fab", "nowhere"):
        assert tell(staff, script).json == TAKEN
    assert stored(area_switch.FAILURES_KEY) == {}


@pytest.mark.parametrize("role, counted", [("STAFF", 0), ("ADMIN", 1)])
def test_admin_only_area_counts_only_admins(turn, client, role, counted) -> None:
    turn(completion="admin")
    login_new_user(client, "screen-someone", role=role)
    tell(client)
    assert len(whys()) == counted


def test_area_turned_on_for_comparing_is_not_counted(turn, staff, monkeypatch) -> None:
    turn(completion="all")
    monkeypatch.setenv(area_switch.LOCAL_ENV, "completion")
    tell(staff)
    assert stored(area_switch.FAILURES_KEY) == {}


@pytest.mark.parametrize("screen, why", [
    ("http://localhost/edit/48213?tab=2", "화면에서 TypeError, /edit/<번호>"),
    ("http://localhost/erp/completion", "화면에서 TypeError, /erp/completion"),
    ("http://localhost/없는-주소/홍길동", "화면에서 TypeError"),
    ("https://elsewhere.test/erp/completion", "화면에서 TypeError"),
    ("http://[localhost/erp/completion", "화면에서 TypeError"),
    (None, "화면에서 TypeError"),
])
def test_address_is_only_a_shape(turn, staff, screen, why) -> None:
    turn(completion="all")
    assert tell(staff, screen=screen).status_code == 200
    assert whys() == [why]


@pytest.mark.parametrize("body", [
    {"script": "Completion", "kind": "TypeError"}, {"script": "../completion", "kind": "TypeError"}, {"script": "", "kind": "TypeError"},
    {"script": "completion\n", "kind": "TypeError"}, {"script": "c" * 81, "kind": "TypeError"}, {"script": ["completion"], "kind": "TypeError"},
    {"script": "completion", "kind": "Error"}, {"script": "completion", "kind": ["TypeError"]}, {"script": "completion"}, ["completion"], "completion", None,
])
def test_anything_else_is_refused(turn, staff, body) -> None:
    turn(completion="all")
    answer = staff.post(URL, json=body)
    assert answer.status_code == 400
    assert answer.json == {"success": False, "data": None, "error": "받을 수 없는 내용입니다."}
    assert stored(area_switch.FAILURES_KEY) == {}


def test_body_may_only_be_small(staff) -> None:
    assert resolve_body_cap(URL) == resolve_body_cap("/api/foms/rum")._replace(route_pattern=rf"^{URL}$")
    assert staff.post(URL, json={"script": "completion", "kind": "TypeError", "more": "x" * 3000}).status_code == 413


@pytest.mark.parametrize("is_policy_on", [True, False])
def test_people_who_are_not_logged_in_are_refused(turn, client, request, is_policy_on) -> None:
    turn(completion="all")
    if is_policy_on:
        request.getfixturevalue("policy_on")
    assert tell(client).status_code == 401
    assert stored(area_switch.FAILURES_KEY) == {}


def test_forged_requests_are_refused(turn, staff, guard_on) -> None:  # noqa: F811
    turn(completion="all")
    assert tell(staff).status_code == 403
    assert stored(area_switch.FAILURES_KEY) == {}


def _partner(client: FlaskClient) -> None:
    org = PartnerOrg(name="시험 협력사", is_active=True)
    db_session.add(org)
    db_session.commit()
    login_new_user(client, "screen-partner", role="PARTNER", team=None, partner_org_id=org.id)


def _freelancer(client: FlaskClient) -> None:
    user_id = login_new_user(client, "screen-freelancer", role="STAFF", team="SALES")
    chosen = {"match_name": "김철수", "start_month": "2020-01", "tax_type": "NONE", "active": True}
    version, _settings, _changed = save_freelancer(db_session, user_id, chosen, base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    add_rate(db_session, user_id, {"effective_month": "2020-01", "lahom_bp": 400, "haud_bp": 600, "personal_bp": 800},
             base_version=version, actor_user_id=None)
    db_session.commit()


def _viewer(client: FlaskClient) -> None:
    login_new_user(client, "screen-viewer", role="VIEWER", team=None)


@pytest.mark.parametrize("log_in", [_partner, _freelancer, _viewer])
def test_everyone_who_sees_a_screen_can_tell(turn, client, policy_on, log_in) -> None:  # noqa: F811
    log_in(client)
    turn(completion="all")
    assert (tell(client).status_code, len(whys())) == (200, 1)


def _page(client: FlaskClient, path: str) -> str:
    answer = client.get(path)
    assert answer.status_code == 200
    return answer.get_data(as_text=True)


#: 틀을 함께 쓰는 화면과, 저마다 제 <head> 를 쓰는 화면.
@pytest.mark.parametrize("path", ["/erp/dashboard", "/map_view"])
@pytest.mark.parametrize("modes", [{"completion": "all"}, {"completion": "all", "frame": "all", "site_map": "all", "alerts": "all"}])
def test_screens_listen_before_any_other_script_of_ours(turn, staff, path, modes) -> None:
    turn(**modes)
    page = _page(staff, path)
    assert re.findall(r"dist/([\w-]+)\.js", page)[0] == "screen-errors" and page.count(TAG) == 1
    assert page.index("__FOMS_CSRF_BOUND = true") < page.index(TAG) < page.index("</head>")  # 위조를 막는 표시가 먼저 있어야 보낼 수 있다


def test_partner_screen_listens_too(turn, client) -> None:
    _partner(client)
    turn(completion="old")
    assert TAG not in _page(client, "/partner")
    turn(completion="all")
    assert TAG in _page(client, "/partner")


def test_screens_before_login_do_not_listen(turn, client) -> None:
    turn(completion="all", frame="all", account="all")
    assert TAG not in _page(client, "/login")


@pytest.mark.parametrize("modes, for_comparing", [({}, ""), ({"completion": "old", "history": "admin"}, ""), ({"completion": "all"}, "completion,frame")])
@pytest.mark.parametrize("csrf", ["partials/shared/csrf_bootstrap.html", "frame/head/csrf.html"])
def test_not_one_letter_changes_while_nothing_is_counted(app, turn, monkeypatch, csrf, modes, for_comparing) -> None:
    """모두 꺼졌거나, 나에게는 꺼졌거나, 견주느라 켠 것뿐이면 이 줄이 없던 때와 글자까지 같다."""
    turn(**modes)
    monkeypatch.setenv(area_switch.LOCAL_ENV, for_comparing)
    templates = app.jinja_env
    source, _file, _is_fresh = templates.loader.get_source(templates, csrf)
    with app.test_request_context("/"):
        page = {"current_user": SimpleNamespace(role="STAFF"), "csrf_token": lambda: "x"}
        g.current_user = page["current_user"]
        now = templates.get_template(csrf).render(page)
        before = templates.from_string(re.sub(r"\s*{% include 'frame/head/screen_errors.html' %}", "", source)).render(page)
    assert "screen_errors.html" in source and now == before
