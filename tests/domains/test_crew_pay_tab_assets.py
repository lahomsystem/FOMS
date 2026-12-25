"""정산 화면의 설치 시공비 탭이 스위치에 맞는 파일만 싣는지 본다. 옛 정산 화면과 새 정산 화면을 함께 본다."""

from __future__ import annotations

import re

import pytest

from foms.platform import area_switch
from tests.domains.test_settlement_commission_render import _login_allowed

OLD_FILES = 34 + 7   # 스크립트와 CSS
NEW_FILES = ["dist/crew-pay.css", "dist/crew-pay.js"]


@pytest.fixture()
def switches(monkeypatch) -> dict[str, str]:
    """시험이 고쳐 쓰는 스위치 값. 바꾸면 다음 요청부터 바로 먹는다."""
    chosen: dict[str, str] = {}
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_remembered", area_switch._remembered)  # 켜 둔 값이 남아 다음 시험을 새 코드로 보내지 않게 한다
    monkeypatch.setattr(area_switch, "_read", lambda: dict(chosen))
    return chosen


@pytest.mark.parametrize("settlement", ["old", "all"])
@pytest.mark.parametrize("query, headers", [("", {}), ("?view=fragment", {"X-FOMS-ERP-SHELL": "1"})])
def test_tab_loads_only_the_files_of_its_switch(client, app, switches, settlement, query, headers) -> None:
    _login_allowed(client, role="STAFF", team="ACCOUNTING")
    switches["settlement"] = settlement

    def page(crew_pay: str) -> str:
        switches["crew_pay"] = crew_pay
        answer = client.get(f"/erp/settlement{query}", headers=headers)
        assert answer.status_code == 200
        return answer.get_data(as_text=True)

    old, new = page("old"), page("all")
    assert len(set(_old_files(old))) == OLD_FILES and _new_files(old) == []
    assert _old_files(new) == [] and _new_files(new) == NEW_FILES
    assert re.search(r"<script[^>]*dist/crew-pay\.js\?v=[^>]*defer", new)
    for html in (old, new):
        assert html.count('id="foms-settle-ip-root"') == 1


def _old_files(html: str) -> list[str]:
    return re.findall(r"(?:js/settlement/installer-pay|css/settlement/settlement-installer-pay)[\w-]*\.(?:js|css)", html)


def _new_files(html: str) -> list[str]:
    return sorted(re.findall(r"dist/crew-pay\.(?:js|css)", html))
