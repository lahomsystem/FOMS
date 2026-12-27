"""정산 화면을 여는 주소가 옛 코드와 새 코드에서 똑같이 답하는지 본다. 화면 모양은 `tools/qa/same_styles.py` 로 견준다."""

from __future__ import annotations

import re
from typing import Any

import pytest

from foms.areas.settlement.routes import page
from foms.platform import area_switch
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_new_areas import ACCOUNTS

URL = "/erp/settlement"
SHELL = {"X-FOMS-ERP-SHELL": "1"}
BODY_URL = f"{URL}?foms_shell=fragment"
#: 부를 때마다 달라지는 머리글.
CHANGING = {"Content-Length", "Date", "ETag", "Server-Timing", "Set-Cookie", "X-FOMS-REQ-DIAG", "X-Request-ID"}
TABS = ["summary", "ops", "analytics", "products", "channel", "commission", "installer-pay"]
DEPARTMENTS = ["영업", "도면", "공장(생산)", "시공팀", "고객"]


@pytest.fixture(autouse=True)
def mode(monkeypatch) -> dict[str, str]:
    """시험이 고쳐 쓰는 스위치 값. 바꾸면 다음 요청부터 바로 먹는다."""
    chosen: dict[str, str] = {}
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_read", lambda: dict(chosen))
    return chosen


@pytest.fixture()
def ask_both(client, mode, monkeypatch):
    """같은 요청을 옛 코드와 새 코드에 보내 번호와 머리글이 같은지 보고, 두 답을 돌려준다."""
    calls: list[int] = []
    real = page.current_user
    monkeypatch.setattr(page, "current_user", lambda: (calls.append(1), real())[1])

    def ask(url: str = URL, headers: dict[str, str] | None = None, reaches: int = 1) -> tuple[Any, Any]:
        answers = []
        for area_mode, expected in (("old", 0), ("all", reaches)):
            mode["settlement"] = area_mode
            calls.clear()
            answers.append(client.get(url, headers=headers))
            assert len(calls) == expected
        old, new = answers
        assert (new.status_code, new.location, _headers(new)) == (old.status_code, old.location, _headers(old))
        return old, new

    return ask


def _headers(answer) -> dict[str, str]:
    return {name: value for name, value in answer.headers.items() if name not in CHANGING}


def _tabs(answer) -> list[str]:
    return re.findall(r'data-settlement-pane="([^"]+)"', answer.get_data(as_text=True))


@pytest.mark.parametrize("role, team, status", ACCOUNTS)
def test_who_can_open(client, ask_both, role, team, status) -> None:
    _login(client, _make_user(role, team))
    if team == "CONSTRUCTION":  # 시공팀은 이 주소에 닿기 전에 자기 화면으로 돌아간다.
        assert ask_both(reaches=0)[1].status_code == 302
    else:
        assert ask_both()[1].status_code == status


def test_logged_out_goes_to_login(client, mode) -> None:
    answers = []
    for area_mode in ("old", "all"):
        mode["settlement"] = area_mode
        answers.append(client.get(URL))
    old, new = answers
    assert (new.status_code, new.location, new.data) == (old.status_code, old.location, old.data)
    assert "/login" in new.location


@pytest.mark.parametrize("url, headers, whole", [
    (URL, None, True), (URL, SHELL, True), (BODY_URL, None, True), (BODY_URL, SHELL, False),
])
def test_whole_page_or_only_the_body(client, ask_both, url, headers, whole) -> None:
    _login(client, _make_user("ADMIN"))
    for answer in ask_both(url, headers=headers):
        assert ("<html" in answer.get_data(as_text=True)) is whole
        assert ("ETag" in answer.headers) is not whole
        assert _tabs(answer) == TABS


def test_unchanged_body_is_not_sent_again(client, ask_both) -> None:
    _login(client, _make_user("ADMIN"))
    first = ask_both(BODY_URL, headers=SHELL)[1]
    again = client.get(BODY_URL, headers={**SHELL, "If-None-Match": first.headers["ETag"]})
    assert (again.status_code, again.data) == (304, b"")


@pytest.mark.parametrize("partner", ["1", "모름", "all"])
def test_naver_tab_leaves_while_a_partner_is_chosen(client, ask_both, partner) -> None:
    _login(client, _make_user("STAFF", "ACCOUNTING"))
    for answer in ask_both(f"{URL}?partner_org={partner}"):
        text = answer.get_data(as_text=True)
        assert _tabs(answer) == [name for name in TABS if name != "channel"]
        assert "data-partner-channel-notice" in text
        assert not re.search(r'(?:href|src)="[^"]*settlement[-/]channel', text)


def test_departments_for_a_deduction(client, ask_both) -> None:
    _login(client, _make_user("ADMIN"))
    for answer in ask_both():
        text = answer.get_data(as_text=True)
        places = [text.find(f">{name}<") for name in DEPARTMENTS]
        assert -1 not in places and places == sorted(places)
