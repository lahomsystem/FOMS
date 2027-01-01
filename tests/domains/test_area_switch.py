"""구역 스위치: 켜고 끄기 · 관리자만 켜기. 한 작업의 처음과 끝은 test_area_job.py 가 본다."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from flask import Flask, g

from db import db_session
from foms.platform import area_switch
from models import SecurityLog, SystemSetting

ADMIN, STAFF = SimpleNamespace(role="ADMIN"), SimpleNamespace(role="STAFF")


@pytest.fixture(autouse=True)
def forget(monkeypatch):
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)


@pytest.fixture()
def small() -> Flask:
    """주소 하나짜리 앱. 옛 코드는 'old', 새 코드는 'new' 를 낸다."""
    small = Flask(__name__)
    small.add_url_rule("/x/<name>", "x", lambda name: f"old {name}")
    area_switch.install(small, "sample", "견본", {"x": lambda name: f"new {name}"})
    return small


def ask(small: Flask, user=None) -> str:
    with small.test_request_context("/x/a"):
        g.current_user = user
        return small.dispatch_request()


@pytest.mark.parametrize("mode, admin, staff, nobody", [
    (None, "old a", "old a", "old a"),
    ("old", "old a", "old a", "old a"),
    ("admin", "new a", "old a", "old a"),
    ("all", "new a", "new a", "new a"),
    ("모르는 값", "old a", "old a", "old a"),
])
def test_who_gets_the_new_code(monkeypatch, small, mode, admin, staff, nobody) -> None:
    monkeypatch.setattr(area_switch, "_read", lambda: {"sample": mode} if mode else {})
    assert [ask(small, u) for u in (ADMIN, STAFF, None)] == [admin, staff, nobody]


@pytest.mark.parametrize("mode, used", [(None, []), ("old", []), ("admin", ["sample"]), ("all", ["sample"]), ("모르는 값", [])])
def test_areas_someone_uses(monkeypatch, small, mode, used) -> None:
    monkeypatch.setattr(area_switch, "_read", lambda: {"sample": mode, "달지 않은 구역": "all"} if mode else {})
    assert area_switch.in_use(small) == used


def test_turning_takes_effect_and_back(app, small) -> None:
    def turn(mode: str) -> str:
        with small.app_context():
            return area_switch.turn(db_session, "sample", mode)

    assert turn("all") == "old"
    assert ask(small, STAFF) == "new a"
    assert turn("old") == "all"
    assert ask(small, STAFF) == "old a"
    with small.app_context():
        assert area_switch.switches() == [("sample", "견본", "old")]


def test_other_servers_follow_within_seconds(monkeypatch, small) -> None:
    clock, stored = [100.0], {"sample": "all"}
    monkeypatch.setattr(area_switch.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(area_switch, "_read", lambda: dict(stored))
    assert ask(small) == "new a"
    stored["sample"] = "old"
    assert ask(small) == "new a"
    clock[0] += area_switch.REMEMBER_SECONDS
    assert ask(small) == "old a"


def test_local_env_is_ignored_on_railway(monkeypatch, small) -> None:
    monkeypatch.setattr(area_switch, "_read", dict)
    monkeypatch.setenv(area_switch.LOCAL_ENV, "other,sample")
    assert ask(small) == "new a"
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "production")
    assert ask(small) == "old a"


def test_unknown_address_is_refused(small) -> None:
    with pytest.raises(KeyError):
        area_switch.install(small, "sample", "견본", {"nowhere": lambda: ""})


def test_page_turns_the_switch_and_leaves_a_record(app, auth_client, monkeypatch) -> None:
    monkeypatch.setitem(app.extensions, "area_switch", {"sample": "견본"})
    assert "견본" in auth_client.get("/admin/area-switches").get_data(as_text=True)
    sent = auth_client.post("/admin/area-switches", data={"area": "sample", "mode": "admin"})
    assert sent.status_code == 302
    assert db_session.get(SystemSetting, area_switch.SETTING_KEY).setting_value == {"sample": "admin"}
    assert "관리자만 새 코드" in db_session.query(SecurityLog).order_by(SecurityLog.id.desc()).first().message
    auth_client.post("/admin/area-switches", data={"area": "nowhere", "mode": "all"})
    db_session.expire_all()
    assert db_session.get(SystemSetting, area_switch.SETTING_KEY).setting_value == {"sample": "admin"}


def test_page_hides_a_computer_error(auth_client, monkeypatch) -> None:
    def broken(*_args) -> None:
        raise ValueError("invalid literal for int() with base 10: '가'")

    monkeypatch.setattr(area_switch, "turn", broken)
    page = auth_client.post("/admin/area-switches", data={"area": "sample", "mode": "admin"}, follow_redirects=True).text
    assert "바꾸지 못했습니다. 잠시 뒤 다시 해 주세요." in page and "invalid literal" not in page


def test_page_names_broken_areas_without_the_message(app, auth_client, monkeypatch) -> None:
    assert "불러오지 못한 구역" not in auth_client.get("/admin/area-switches").text
    monkeypatch.setitem(app.extensions, "foms_area_failures", {"sample": "OperationalError: postgresql://user:secret@host/db"})
    page = auth_client.get("/admin/area-switches").text
    assert "sample: OperationalError" in page
    assert "secret" not in page


@pytest.mark.parametrize(("endpoints", "told"), [({}, True), ({"old_page": "sample"}, False)])
def test_page_tells_what_admin_only_means_without_pages(app, auth_client, monkeypatch, endpoints, told) -> None:
    monkeypatch.setitem(app.extensions, "area_switch", {"sample": "견본"})
    monkeypatch.setitem(app.extensions, "area_switch_endpoints", endpoints)
    assert ("화면이 따로 없는 구역" in auth_client.get("/admin/area-switches").text) is told


def test_page_is_for_admins_only(client) -> None:
    assert client.get("/admin/area-switches").status_code == 302
    assert client.post("/admin/area-switches", data={"area": "sample", "mode": "all"}).status_code in {302, 401, 403}
