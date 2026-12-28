"""완료 화면을 여는 주소: 틀에 넘기는 값 · 온 화면과 조각 · 응답 머리글 · 로그인 · 조회."""
from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import quote

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.services.common import erp_navigation_contract as shell
from foms.services.common.ept_b7_profile import HEADER_RENDER_MS, HEADER_ROUTE
from models import PartnerOrg
from tests.support import completion_paths as paths
from tests.support.rendered_contexts import captured
from tests.security.test_freelancer_edit_guards import _freelancer
from tests.support.session_login import login_new_user, login_user
from tests.support.template_rendered_recorder import rendered

URL = "/erp/completion"
FRAGMENT_URL = f"{URL}?foms_shell=fragment"
SHELL_HEADERS = {"X-FOMS-ERP-SHELL": "1"}
_ORDERS_READ = re.compile(r"\b(?:FROM|JOIN)\s+orders\b", re.IGNORECASE)


def _login(app: Any, role: str = "ADMIN", team: str = "CS") -> Any:
    client = app.test_client()
    login_new_user(client, f"cmp_{role}_{team}", role, team, name="시험직원")
    return client


def _open(app: Any, client: Any, url: str = URL, **kwargs: Any) -> tuple[Any, dict[str, Any]]:
    """화면을 열고 (응답, 틀이 받은 값)을 준다."""
    with captured(app) as contexts:
        response = client.get(url, **kwargs)
    assert response.status_code == 200
    return response, next(context for context in contexts if "completion_view" in context)


def _data(response: Any, name: str) -> str:
    """화면 뿌리에 적힌 data-* 값."""
    found = re.findall(rf'\sdata-{name}="([^"]*)"', response.get_data(as_text=True))
    assert len(found) == 1, f"data-{name} 이(가) {len(found)}번 나왔습니다"
    return html.unescape(found[0])


@pytest.mark.parametrize(
    ("role", "team", "view", "construction", "mine", "can_upload"),
    [
        ("ADMIN", "CS", "boss", False, False, True),
        ("STAFF", "SALES", "sales", False, False, True),
        ("STAFF", "CONSTRUCTION", "field", True, True, True),
        ("ADMIN", "CONSTRUCTION", "boss", True, True, True),
        # 시공팀 표시는 팀 이름이 글자까지 같을 때만 켠다. 화면 갈래는 대소문자를 가리지 않는다.
        ("STAFF", "construction", "field", False, False, True),
        ("VIEWER", "CS", "boss", False, False, False),
    ],
)
def test_values_by_viewer(
    app: Any, role: str, team: str, view: str, construction: bool, mine: bool, can_upload: bool
) -> None:
    response, values = _open(app, _login(app, role, team))

    assert values["erp_sub_nav_active"] == "completion"
    assert values["completion_view"] == view
    assert values["is_construction_team"] is construction
    assert values["erp_mine_only"] is mine
    assert values["can_upload_construction"] is can_upload
    assert values["search_q"] == ""
    assert values["focus_order_id"] is None
    assert _data(response, "completion-view") == view
    assert _data(response, "is-construction-team") == str(construction).lower()
    assert _data(response, "can-upload") == str(can_upload).lower()
    assert _data(response, "search-q") == ""
    assert _data(response, "focus-order") == ""


@pytest.mark.parametrize(
    ("team", "query", "cookie", "mine"),
    [
        ("CS", "?mine=1", None, True),
        ("CS", "", "1", True),
        ("CS", "?mine=0", "1", False),
        ("CS", "?mine=1&focus_order=5", None, False),
        ("CONSTRUCTION", "?mine=0", None, True),
    ],
)
def test_mine_only(app: Any, team: str, query: str, cookie: str | None, mine: bool) -> None:
    client = _login(app, "STAFF", team)
    if cookie:
        client.set_cookie("erp_mine_only", cookie)

    _, values = _open(app, client, URL + query)

    assert values["erp_mine_only"] is mine


@pytest.mark.parametrize(
    ("query", "word"),
    [
        ("?q=%20%EC%8B%9C%ED%97%98%20", "시험"),
        ("?search=abc", "abc"),
        ("?q=abc&search=def", "abc"),
        ("?q=%20%20&search=def", "def"),
        ("?q=", ""),
    ],
)
def test_search_word(app: Any, query: str, word: str) -> None:
    response, values = _open(app, _login(app), URL + query)

    assert values["search_q"] == word
    assert _data(response, "search-q") == word


@pytest.mark.parametrize(("url", "headers"), [(URL, {}), (FRAGMENT_URL, SHELL_HEADERS)])
def test_search_word_with_markup_is_escaped(app: Any, url: str, headers: dict[str, str]) -> None:
    word = "\"'><img src=x onerror=alert(1)>"
    address = f"{url}{'&' if '?' in url else '?'}q={quote(word)}"

    response, values = _open(app, _login(app), address, headers=headers)

    assert values["search_q"] == word
    assert "<img src=x onerror" not in response.get_data(as_text=True)
    assert _data(response, "search-q") == word


@pytest.mark.parametrize(
    ("raw", "number", "written"),
    [("42", 42, "42"), ("abc", None, ""), ("", None, ""), ("4.5", None, "")],
)
def test_focus_order(app: Any, raw: str, number: int | None, written: str) -> None:
    response, values = _open(app, _login(app), f"{URL}?focus_order={raw}")

    assert values["focus_order_id"] == number
    assert _data(response, "focus-order") == written


def test_full_page(app: Any) -> None:
    client = _login(app)
    with rendered(app) as names:
        response = client.get(URL)

    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert paths.PAGE_TEMPLATE in names and paths.FRAGMENT_TEMPLATE not in names
    assert "<!DOCTYPE html>" in body and "data-completion-view" in body
    assert response.headers[HEADER_ROUTE] == "erp_completion_dashboard"
    assert re.fullmatch(r"\d+(\.\d+)?", response.headers[HEADER_RENDER_MS])
    assert shell.ERP_FRAGMENT_RESPONSE_HEADER not in response.headers
    assert "ETag" not in response.headers


@pytest.mark.parametrize(
    ("query", "headers"),
    [("?foms_shell=fragment", SHELL_HEADERS), ("?view=fragment", SHELL_HEADERS)],
)
def test_fragment(app: Any, query: str, headers: dict[str, str]) -> None:
    client = _login(app)
    with rendered(app) as names:
        response = client.get(URL + query, headers=headers)

    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert paths.FRAGMENT_TEMPLATE in names and paths.PAGE_TEMPLATE not in names
    assert "<!DOCTYPE" not in body and "data-completion-view" in body
    assert response.headers[HEADER_ROUTE] == "erp_completion_dashboard"
    wanted = [
        HEADER_ROUTE,
        HEADER_RENDER_MS,
        shell.ERP_FRAGMENT_RESPONSE_HEADER,
        shell.ERP_FRAGMENT_VIEW_TIER_HEADER,
        "ETag",
    ]
    assert [key for key in response.headers.keys() if key in wanted] == wanted

    again = client.get(URL + query, headers={**headers, "If-None-Match": response.headers["ETag"]})
    assert again.status_code == 304


def test_fragment_needs_shell_header(app: Any) -> None:
    client = _login(app)
    with rendered(app) as names:
        response = client.get(FRAGMENT_URL)

    assert response.status_code == 200
    assert paths.PAGE_TEMPLATE in names


def test_not_logged_in(app: Any) -> None:
    response = app.test_client().get(f"{URL}?q=abc")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login?next=/erp/completion?q%3Dabc"


def _statements(client: Any, url: str, headers: dict[str, str]) -> list[str]:
    """한 번 여는 동안 DB 에 보낸 문장. 새 코드 스위치를 읽는 문장은 뺀다."""
    seen: list[str] = []

    def record(conn: Any, cursor: Any, statement: str, parameters: Any, *args: Any) -> None:
        if "area_switches" not in str(parameters):
            seen.append(" ".join(statement.split()))

    event.listen(engine, "before_cursor_execute", record)
    try:
        assert client.get(url, headers=headers).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return seen


def test_freelancer(app: Any) -> None:
    client = app.test_client()
    login_user(client, _freelancer())

    response, values = _open(app, client)

    assert values["completion_view"] == "sales"
    assert values["is_construction_team"] is False
    # 프리랜서는 주소에 mine 이 없어도 제 것만 본다.
    assert values["erp_mine_only"] is True
    assert _data(response, "completion-view") == "sales"
    # 제 것이 아닌 주문 번호를 달고 오면 문지기가 화면을 열기 전에 막는다(없는 주문처럼 답한다).
    assert client.get(f"{URL}?focus_order=999999").status_code == 404


def test_partner_is_turned_away(app: Any) -> None:
    org = PartnerOrg(name="시험협력사")
    db_session.add(org)
    db_session.commit()
    client = app.test_client()
    login_new_user(client, "cmp_partner", "PARTNER", None, name="시험직원", partner_org_id=org.id)

    with captured(app) as contexts:
        response = client.get(URL)

    assert response.status_code == 302
    assert response.headers["Location"].startswith("/partner")
    assert not [context for context in contexts if "completion_view" in context]


@pytest.mark.parametrize(("role", "team"), [("ADMIN", "CS"), ("STAFF", "SALES"), ("STAFF", "CONSTRUCTION")])
def test_reads_no_orders(app: Any, role: str, team: str) -> None:
    client = _login(app, role, team)
    client.get(URL)  # 처음 한 번은 마지막 접속 시각을 적는다.

    for url, headers in [(URL, {}), (FRAGMENT_URL, SHELL_HEADERS)]:
        read = [line for line in _statements(client, url, headers) if _ORDERS_READ.search(line)]
        assert read == []


def test_fragment_reads_only_the_login_user(app: Any) -> None:
    client = _login(app)
    client.get(URL)

    seen = _statements(client, FRAGMENT_URL, SHELL_HEADERS)

    assert len(seen) == 1 and " FROM users " in seen[0], seen
