"""시공비 · 수수료의 쓰기 주소가 새 코드에서도 권한 문지기를 먼저 지나는지 본다.

문지기는 시험에서 꺼져 있어 여기서만 켠다. 주소마다 새 함수도 권한을 한 번 더 보므로, 거절이 문지기에서 났는지는
답에 붙는 ``X-Auth-Policy`` 로 가린다.
"""

from __future__ import annotations

import importlib
import re

import pytest

from tests.domains.test_auth_finance import _make_user
from tests.support.client_helpers import client_logged_in
from tests.support.policy_fixtures import policy_on  # noqa: F401 — fixture

AREAS = ("crew_pay", "commission")
#: 기사님 본인이 쓰는 주소. 회계가 아니라 시공팀이 지난다.
MINE = "installer_pay_api.create_my_inquiry"
#: 프리랜서 설정을 고치는 주소. 회계도 보기만 하고 관리자만 지난다.
ADMIN_ONLY = ("sales_freelancers_admin_api.save_freelancer", "sales_freelancers_admin_api.add_rate")


def _writes(app, area: str) -> list[tuple[str, str, str]]:
    """구역이 맡은 쓰기 주소의 (이름, 방법, 채운 길)."""
    views = importlib.import_module(f"foms.areas.{area}.routes").NEW_VIEWS
    return [
        (rule.endpoint, method, re.sub(r"<[^>]+>", "1", rule.rule))
        for rule in app.url_map.iter_rules() if rule.endpoint in views
        for method in sorted(rule.methods & {"POST", "PUT", "PATCH", "DELETE"})
    ]


def _denied(client, method: str, path: str) -> bool:
    answer = client.open(path, method=method, json={})
    return answer.status_code == 403 and answer.headers.get("X-Auth-Policy") == "denied"


@pytest.fixture(params=AREAS)
def writes(app, policy_on, monkeypatch, request):  # noqa: F811 — fixture 를 받는다
    monkeypatch.setenv("FOMS_NEW_AREAS", ",".join(AREAS))
    found = _writes(app, request.param)
    assert found, "쓰기 주소를 하나도 찾지 못했다"
    return found


def _names_denied(app, writes, role: str, team: str | None) -> set[str]:
    client = client_logged_in(app, _make_user(role, team))
    return {name for name, method, path in writes if _denied(client, method, path)}


def test_people_outside_are_stopped_at_the_door(app, writes):
    every = {name for name, _method, _path in writes}
    assert _names_denied(app, writes, "VIEWER", "ACCOUNTING") == every
    for role in ("STAFF", "MANAGER"):
        assert _names_denied(app, writes, role, "DRAWING") | {MINE} == every | {MINE}


def test_the_right_people_pass_the_door(app, writes):
    every = {name for name, _method, _path in writes}
    assert _names_denied(app, writes, "ADMIN", None) == set()
    assert _names_denied(app, writes, "STAFF", "ACCOUNTING") - {MINE} == every & set(ADMIN_ONLY)
    assert MINE not in _names_denied(app, writes, "STAFF", "CONSTRUCTION")
