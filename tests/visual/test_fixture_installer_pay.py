"""설치 시공비 준비물 서버 — 뜨고, 화면이 열리고, 바깥 요청이 0이고, 끝나면 포트가 닫힌다."""
from __future__ import annotations

import re

import pytest
import requests

from tools.qa.fixtures import FixtureServer, port_is_open


@pytest.fixture(scope="module")
def srv():
    with FixtureServer("installer_pay") as s:
        yield s


def _login(srv) -> requests.Session:
    s = requests.Session()
    page = s.get(f"{srv.base_url}/login", timeout=20)
    data = {"username": srv.login[0], "password": srv.login[1]}
    m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.text)
    if m:
        data["csrf_token"] = m.group(1)
    s.post(f"{srv.base_url}/login", data=data, timeout=20, allow_redirects=True)
    return s


def test_settlement_screen_opens_with_seeded_months(srv):
    s = _login(srv)
    r = s.get(f"{srv.base_url}/erp/settlement", timeout=60)
    assert r.status_code == 200 and "/login" not in r.url
    for month in ("2026-11", "2026-12"):
        j = s.get(f"{srv.base_url}/api/installer-pay/month", params={"month": month}, timeout=60)
        assert j.status_code == 200, j.text[:300]
        assert j.json().get("success") is True
        data = j.json()["data"]
        assert data["checks"], "확인 필요 줄이 없음"
        assert len(data["people"]) == 15


def test_no_outbound_requests(srv):
    _login(srv).get(f"{srv.base_url}/erp/settlement", timeout=60)
    assert srv.egress_requests() == []


def test_port_closes_after_stop():
    with FixtureServer("installer_pay") as s:
        port = s.port
        assert port_is_open(port)
    assert not port_is_open(port)
