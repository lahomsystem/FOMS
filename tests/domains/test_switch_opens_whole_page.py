"""구역 스위치가 바뀌었거나 모듈 파일을 못 받은 탭이 다음 화면을 통째로 여는지 본다.

셸은 화면을 옮길 때 새 HTML 만 갈아 끼우고 이미 읽은 스크립트는 탭에 남긴다. 스위치가 바뀐 뒤에 그렇게 하면 남은
스크립트가 다른 쪽 화면의 단추를 가로채 눌러도 움직이지 않는다. 그래서 서버는 켜진 구역의 표식을 릴리스 값에 붙여 알리고,
셸은 표식이 다르면 문서를 통째로 연다.

브라우저는 받지 못한 모듈 파일을 문서가 끝날 때까지 다시 받지 않는다. 조각만 갈아 끼우면 다른 화면에 다녀와도 그 단추들이
죽어 있으므로, 그런 탭도 통째로 연다.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from flask.testing import FlaskClient
from werkzeug.security import generate_password_hash

from db import db_session
from foms.platform import area_switch
from foms.services.common import fragment_revalidation as fr
from foms.services.common import release_watch
from foms.services.common.release_watch import RELEASE_HEADER, public_release_id
from models import User

ROOT = Path(__file__).resolve().parents[2]
RELEASE = "relAAAA1111"
PAGE_RELEASE = re.compile(r'data-foms-release="([^"]*)"')


@pytest.fixture(scope="module")
def tabs() -> dict[str, dict[str, Any]]:
    node = shutil.which("node")
    assert node, "node 가 PATH 에 있어야 한다"
    done = subprocess.run([node, "tests/support/erp_shell_switch_node_checks.js"], cwd=ROOT, capture_output=True,
                          text=True, encoding="utf-8", timeout=120, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    return json.loads(done.stdout)


SWAPPED = {"swaps": 1, "pushes": 1, "at": "/erp/shipment", "reloads": 0}
OPENED = {"swaps": 0, "pushes": 0, "at": "/erp/shipment", "reloads": 0}


@pytest.mark.parametrize("scene", ["same", "only_deploy_changed", "no_header", "kept_before"])
def test_swaps_when_the_switches_are_the_same(tabs: dict[str, dict[str, Any]], scene: str) -> None:
    assert tabs[scene] == SWAPPED


@pytest.mark.parametrize("scene, expected", [
    ("turned_on", {**OPENED, "at": "/erp/shipment?tab=day"}),
    ("turned_back", OPENED),
    ("other_area_turned_on", OPENED),
    ("kept_after", {**OPENED, "asked": 0}),
    ("back_button", {**OPENED, "at": "/erp/shipment#row-3", "reloads": 1}),
])
def test_opens_the_whole_page_when_a_switch_was_turned(tabs: dict[str, dict[str, Any]], scene: str, expected: dict[str, Any]) -> None:
    assert tabs[scene] == expected


def test_opens_the_whole_page_when_a_module_was_lost(tabs: dict[str, dict[str, Any]]) -> None:
    assert tabs["lost_module"] == {**OPENED, "asked": 0}
    assert tabs["who_leaves_the_mark"] == {"module": True, "script": False, "image": False, "nothing": False}


def test_the_head_listens_before_the_first_module(client: FlaskClient) -> None:
    _login(client, "STAFF")
    page = client.get("/erp/dashboard").get_data(as_text=True)
    assert page.index("window.FOMS_LOST_MODULE = true") < page.index("<script ") < page.index('type="module"')


@pytest.fixture()
def turn(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    """배포 식별자를 붙들어 두고 스위치만 바꾼다. 환경변수로 켜 둔 구역은 끄고, 켤 구역은 시험이 직접 정한다."""
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)
    monkeypatch.setattr(fr, "RELEASE_ID", RELEASE)
    monkeypatch.setattr(fr, "RELEASE_ID_SOURCE", "env")
    monkeypatch.setattr(release_watch, "new_areas_mark", area_switch.new_areas_mark)  # tests/conftest.py 가 재워 둔 것을 깨운다

    def turn(**modes: str) -> None:
        monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(time.monotonic(), modes))

    return turn


def _login(client: FlaskClient, role: str) -> None:
    user = User(username=f"switch_{role.lower()}", password=generate_password_hash("pw"), role=role, team="CS",
                name="홍길동", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as session:
        session.update(user_id=user.id, username=user.username, role=role)


def _told(client: FlaskClient) -> str:
    """문서 · 머리글 · 묻는 주소 · 셸 조각이 모두 같은 값을 알리는지 보고 그 값을 돌려준다."""
    page = client.get("/erp/dashboard")
    piece = client.get("/erp/dashboard?foms_shell=fragment", headers={"X-FOMS-ERP-SHELL": "1"})
    asked = client.get("/api/foms/release")
    assert (page.status_code, piece.status_code, asked.status_code) == (200, 200, 200)
    told = {page.headers[RELEASE_HEADER], piece.headers[RELEASE_HEADER], asked.headers[RELEASE_HEADER],
            asked.get_json()["data"]["release"], *PAGE_RELEASE.findall(page.get_data(as_text=True))}
    assert len(told) == 1, told
    return told.pop()


def test_the_value_changes_with_the_switches(client: FlaskClient, turn: Callable[..., None]) -> None:
    _login(client, "STAFF")
    turn()
    assert _told(client) == RELEASE, "켜진 구역이 없으면 배포 식별자 그대로다"
    turn(completion="old", settlement="admin")
    assert _told(client) == RELEASE, "관리자만 켠 구역은 다른 직원의 탭을 흔들지 않는다"
    turn(completion="all")
    one = _told(client)
    turn(completion="all", settlement="all")
    two = _told(client)
    assert all(re.fullmatch(RELEASE + r"\.areas-[0-9a-f]{8}", value) for value in (one, two)) and one != two
    turn(settlement="all", completion="all")
    assert _told(client) == two, "켠 차례와는 상관없다"
    turn(completion="all")
    assert _told(client) == one, "되돌리면 앞의 값으로 돌아온다"


def test_the_new_frame_tells_the_same_value(client: FlaskClient, turn: Callable[..., None]) -> None:
    _login(client, "STAFF")
    turn(frame="all")
    told = _told(client)
    assert re.fullmatch(RELEASE + r"\.areas-[0-9a-f]{8}", told)
    page = client.get("/erp/dashboard").get_data(as_text=True)
    assert "dist/frame" in page, "새 틀로 그린 화면이어야 한다"
    assert page.index("window.FOMS_LOST_MODULE = true") < page.index('type="module"')


def test_an_admin_sees_the_admin_only_switch(client: FlaskClient, turn: Callable[..., None]) -> None:
    _login(client, "ADMIN")
    turn(completion="admin")
    mine = _told(client)
    turn(completion="all")
    assert _told(client) == mine != RELEASE


def test_an_unknown_area_or_no_app_adds_nothing(app: Any, turn: Callable[..., None]) -> None:
    turn(**{"달지 않은 구역": "all"})
    with app.test_request_context("/"):
        assert public_release_id() == RELEASE
    turn(completion="all")
    assert public_release_id() == RELEASE, "앱 문맥이 없으면 누구의 화면인지 알 수 없다"
