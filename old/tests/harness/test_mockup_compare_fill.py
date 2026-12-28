"""시안 비교 도구의 로그인 이름표 · 시작 주소 · 바깥 주소 막기 — 브라우저 없이 잰다."""
from __future__ import annotations

import argparse
from types import SimpleNamespace

import pytest

from tools.qa import fixtures as fx
from tools.qa import mockup_compare as mc


def _args(**kw) -> argparse.Namespace:
    base = {"mockup": None, "mock_state": "", "viewport": None, "url": None, "scope": None, "state": "",
            "login": None, "data": None, "base": "local"}
    return argparse.Namespace(**{**base, **kw})


def test_unknown_login_label_stops_instead_of_falling_back_to_admin():
    with pytest.raises(LookupError):
        mc.login_label(_args(login="root"))
    assert mc.login_label(_args()) == "admin"
    with pytest.raises(LookupError):
        mc.check_login(_args(login="installer"))  # 준비물 서버도 스테이징도 아닌데 관리자 아닌 이름표
    mc.check_login(_args(login="installer", data="installer_dayoff"))


def test_start_path_per_login():
    assert mc.start_path(_args(data="installer_dayoff", login="shipper")) == "/erp/shipment"
    assert mc.start_path(_args(data="installer_dayoff", login="installer")) == "/erp/construction/dashboard"
    assert mc.start_path(_args(data="installer_pay", login="admin")) == "/erp/settlement"


def test_login_labels_same_as_the_fixture_server():
    assert mc.LOGIN_LABELS == fx.LOGIN_LABELS


@pytest.mark.parametrize("method,kind,passed", [
    ("GET", "stylesheet", True), ("GET", "font", True), ("GET", "script", True), ("GET", "image", True),
    ("GET", "fetch", False), ("GET", "xhr", False), ("POST", "stylesheet", False), ("GET", "document", False),
])
def test_outside_lets_only_look_files_through(method, kind, passed):
    """바깥 주소는 꾸밈 파일만 받는다 — 꾸밈까지 막으면 실제 화면이 꾸밈 없이 찍힌다. 보내는 요청은 여전히 막는다."""
    seen = []
    route = SimpleNamespace(request=SimpleNamespace(method=method, resource_type=kind),
                            continue_=lambda: seen.append("go"), abort=lambda: seen.append("stop"))
    mc._outside(route)
    assert seen == ["go" if passed else "stop"]
