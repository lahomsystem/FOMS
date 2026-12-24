"""휴무 신청 준비물 서버 — 역할 계정이 진짜 역할이고, 자료가 있고, 바깥 요청이 0이고, 끝나면 포트가 닫힌다.

설계서 2026-12-18-mockup-compare-root-fingerprint 8-3: 기사님 계정으로 출고 담당 API 를 부르면 403 이어야 준비물 역할이 진짜다.
"""
from __future__ import annotations

import re

import pytest
import requests

from tools.qa.fixtures import FixtureServer, port_is_open


@pytest.fixture(scope="module")
def srv():
    with FixtureServer("installer_dayoff") as s:
        yield s


def _login(srv, label: str) -> requests.Session:
    s = requests.Session()
    page = s.get(f"{srv.base_url}/login", timeout=20)
    user, password = srv.login_for(label)
    data = {"username": user, "password": password}
    m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.text)
    if m:
        data["csrf_token"] = m.group(1)
    s.post(f"{srv.base_url}/login", data=data, timeout=20, allow_redirects=True)
    return s


def test_installer_cannot_use_shipper_api_but_shipper_can(srv):
    assert _login(srv, "installer").get(f"{srv.base_url}/api/shipment/dayoff", timeout=30).status_code == 403
    r = _login(srv, "shipper").get(f"{srv.base_url}/api/shipment/dayoff", timeout=30)
    assert r.status_code == 200 and r.json().get("success") is True, r.text[:300]
    assert r.json()["data"], "휴무 신청 자료가 비어 있음"


def test_installer_sees_own_construction_screen(srv):
    r = _login(srv, "installer").get(f"{srv.base_url}/erp/construction/dashboard", timeout=60)
    assert r.status_code == 200 and "/login" not in r.url


def test_unknown_label_stops(srv):
    with pytest.raises(LookupError):
        srv.login_for("nobody")


def test_admin_login_still_works_and_no_outbound_requests(srv):
    s = _login(srv, "admin")
    assert s.get(f"{srv.base_url}/erp/construction/dashboard", timeout=60).status_code == 200
    assert srv.egress_requests() == []


def test_port_closes_after_stop():
    with FixtureServer("installer_dayoff") as s:
        port = s.port
        assert port_is_open(port)
    assert not port_is_open(port)
