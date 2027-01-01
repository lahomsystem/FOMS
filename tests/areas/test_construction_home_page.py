"""시공 화면을 옛 코드와 새 코드로 같은 자료 · 같은 주소에서 열어 그림 · 머리글 · 쿼리 · 캐시 지문을 견준다."""
from __future__ import annotations

import datetime as dt
import os
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote

import pytest
import time_machine
from flask import g, template_rendered
from sqlalchemy import event

from db import db_session, engine
from foms.areas.construction_home.service import counts as new_counts
from foms.services.common import dashboard_cache, menu_choice
from foms.services.common import erp_navigation_contract as contract
from foms.services.common.partner_order_filter import PARTNER_FILTER_COOKIE
from foms.services.construction import as_tab_access
from foms.web import installer_pay
from foms.web.construction import dashboard as old_page
from models import Order
from tests.areas._construction_home_rewritten import as_new
from tests.support.dashboard_cache_reset import reset_dashboard_cache  # noqa: F401 — 시험마다 캐시를 비운다
from tests.support.production_factory_seed import set_cookies
from tests.support.session_pin_login import login_pinned
from tests.support.users import create_user
from tools.qa.fixtures import construction as fixture

_URL = "/erp/construction/dashboard"
_NOW = dt.datetime.fromisoformat("2026-12-16T14:00:00+09:00")
_DEVICES = {
    "pc": {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"},
    "tablet": {"foms_ptr": "coarse", "foms_vw": "wide", "foms_scr": "1280"},
    "phone": {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"},
}
#: 틀 안에서 화면만 갈아 끼울 때 붙는 머리글.
_SHELL_HEADER = {contract.ERP_SHELL_REQUEST_HEADER: contract.ERP_SHELL_REQUEST_HEADER_ACTIVE}
_PEOPLE = ("admin", "installer", "as_installer", "sales", "freelancer")
_STAGES = ("시공대기", "시공중", "시공완료")
#: 걸린 시간이라 열 때마다 다르거나, 빈 줄 수를 따라 바뀌는 것.
_TIMED_HEADERS = {"Content-Length", "X-FOMS-EPT-B7-RENDER-MS", "X-FOMS-REQ-DIAG", "X-Request-ID", "Server-Timing"}
#: 걸린 시간이 섞여 있어 숫자만 지우고 이름과 차례를 견준다.
_NAMED_HEADERS = {"X-FOMS-DASH-SLICES", "X-FOMS-EPT-B7-PHASES"}

_STAGE_NAMES = ("waiting", "working", "finished")
#: 모든 계정이 여는 주소. 뒤에 mine 을 붙이면 내 것만 본다.
_COMMON = {
    "first": "",
    "fragment": "view=fragment",
    "fragment_list": "foms_shell=fragment&view=list",
    "list": "view=list",
    "waiting": f"stage={quote(_STAGES[0])}",
    "working": f"stage={quote(_STAGES[1])}",
    "finished": f"stage={quote(_STAGES[2])}",
    "found": f"q={quote('시공손님')}",
    "day": "date=2026-12-17",
    "undated": "undated=1",
    "mine": "mine=1",
    "mine_list": "mine=1&view=list",
    "mine_day": "mine=1&date=2026-12-17",
    "mine_waiting": f"mine=1&stage={quote(_STAGES[0])}",
}
#: 관리자만 여는 주소. 계정에 따라 달라지지 않는 갈래다.
_MORE = {
    "not_found": f"q={quote('없는이름')}",
    "sorted": "sort=construction_date&dir=desc&view=list",
    "sorted_stage": f"stage={quote(_STAGES[0])}&sort=measure_date",
    "page_2": "page=2&view=list",
    "page_bad": "page=abc&view=list",
    "found_page_2": f"q={quote('손님')}&page=2",
    "day_bad": "date=bad",
    "worker": f"date=2026-12-16&worker={quote(fixture.HELPER)}",
    "undated_worker": f"undated=1&worker={quote(fixture.INSTALLER)}",
    "partner": "partner_org=all",
    "partner_list": "partner_org=all&view=list",
    "focus_missing": "focus_order=999999",
}
#: 휴대폰에서 첫 화면이 아니라 옛 목록으로 가는 주소.
_PHONE_LISTS = {"list", "fragment_list", "mine_list", "partner_list", *_STAGE_NAMES, "mine_waiting", "found", "not_found", "sorted", "sorted_stage",
                "page_2", "page_bad", "found_page_2"}
#: 번호로 여는 집. 단계 · 날짜 · 나눠 시공 · AS 가 저마다 다르다.
_HOUSES = (
    "시공손님오전", "시공손님남의집", "시공손님날짜없음", "시공손님생산중", "시공손님도면대기", "협력손님희망오늘", "시공손님시작",
    "시공손님오늘끝", "시공손님어제끝", "시공손님불가오늘", "나눔손님첫날", "나눔손님둘째날", "나눔손님생산중", "다시손님방문",
    "에이손님내것", "에이손님담당", "에이손님날짜없음", "에이손님오늘끝", "에이손님완결",
)
#: 시공 단계 앞이라 PC 에서는 번호로 열어도 줄이 없는 집.
_TOO_EARLY = {"시공손님생산중", "시공손님도면대기"}

_FILE_TAG = re.compile(r"""<link rel="stylesheet" href="(?P<style>[^"]+)">|<script[^>]* src="(?P<script>[^"]+)"[^>]*></script>""")
#: 묶음 안으로 옮긴 옛 파일 → 묶음.
_BUNDLED = dict.fromkeys(
    ("css/components/foms-construction-mobile-card.css", "css/components/foms-complete-gate.css",
     "css/components/foms-field-construction.css"),
    "dist/construction-home.css",
) | dict.fromkeys(
    ("css/contexts/construction/tablet-first.css", "css/contexts/construction/dashboard.css"),
    "dist/construction-home-list.css",
) | dict.fromkeys(
    ("js/construction/foms-visit-items.js", "js/construction/foms-cgate-products.js",
     "js/construction/foms-cgate-thumbs.js", "js/construction/foms-complete-gate.js",
     "js/construction/foms-field-home.js", "js/construction/foms-as-done.js", "js/construction/foms-as-left.js",
     "js/construction/foms-cons-undo.js", "js/construction/dashboard.js", "js/foms/tablet-construction-workmode.js"),
    "dist/construction-home.js",
)

_NEW_TEMPLATES = {
    "construction/dashboard.html": "construction_home/page.html",
    "construction/partials/dashboard_fragment.html": "construction_home/fragment.html",
}


@dataclass
class Seen:
    """화면을 한 번 연 결과."""

    status: int = 0
    html: str = ""
    headers: list[tuple[str, str]] = field(default_factory=list)
    queries: list[tuple[str, str]] = field(default_factory=list)
    prints: list[Any] = field(default_factory=list)
    template: str = ""
    values: dict[str, Any] = field(default_factory=dict)

    @property
    def mode(self) -> str:
        """어느 갈래를 그렸는지."""
        tablet, phone = self.values["cons_tablet"]["mode"], self.values["cons_phone"]["mode"]
        return f"tablet:{tablet}" if tablet else f"phone:{phone}" if phone else "list"


@pytest.fixture
def people(app: Any, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    """견주기 도구와 같은 자료를 심고 계정을 준다. 자료가 바꿔 놓은 환경 값은 끝나고 되돌린다."""
    before = dict(os.environ)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(app.config, "WRITE_GUARD_ENABLED", True)  # 자료가 켜 놓은 값도 끝나면 되돌린다
    with app.app_context():
        admin = create_user("qa_admin", role="ADMIN", name="이영희", password="x")
        users = {key: create_user(who["username"], role=who["role"], team=who["team"], name=who["name"], password="x")
                 for key, who in fixture.LOGINS.items()}
        os.environ.update(fixture.ENV)
        fixture.seed(SimpleNamespace(flask_app=app, db_session=db_session, user=admin, users=users))
        try:
            with time_machine.travel(_NOW, tick=False):
                yield {**users, "admin": admin}
        finally:
            os.environ.clear()
            os.environ.update(before)


def _open(client: Any, query: str, module: Any) -> Seen:
    """화면을 한 번 연다. ``module`` 은 캐시 이름을 짓는 자리이고, 그것으로 옛 코드와 새 코드를 고른다."""
    seen = Seen()
    make_key: Callable[..., str] = module.build_dashboard_cache_key

    def key_spy(page: str, slice_name: str, fingerprint: dict[str, Any]) -> str:
        """지문을 적어 두고 원래 함수를 부른다."""
        seen.prints.append((page, slice_name, fingerprint, make_key(page, slice_name, fingerprint)))
        return seen.prints[-1][-1]

    def on_sql(_conn: Any, _cursor: Any, statement: str, params: Any, *_rest: Any) -> None:
        """쿼리를 차례대로 적는다."""
        seen.queries.append((statement, repr(params)))

    def on_render(_app: Any, template: Any, context: dict[str, Any], **_rest: Any) -> None:
        """시공 화면을 그린 템플릿과 넘어온 값을 적는다."""
        if "cons_tablet" in context:
            seen.template, seen.values = template.name, context

    dashboard_cache.reset_dashboard_cache_runtime_for_tests()
    # 메뉴 설정은 30초, 기사님 명세서 표와 AS 탭을 볼 사람인지는 60초마다 다시 읽는다. 두 코드를 여는 사이에 그때가 되면 한쪽만 쿼리가 하나 는다.
    menu_choice.clear_cache()
    installer_pay.reset_linked_cache_for_tests()
    as_tab_access.clear_cache()
    client.delete_cookie(PARTNER_FILTER_COOKIE)  # 협력사만 보는 주소를 열면 남아 다음 주소까지 거른다
    db_session.remove()
    vars(g).clear()  # 시험 도구가 앱 맥락을 이어 쓴다. 진짜 요청처럼 새 그릇에서 시작한다.
    with pytest.MonkeyPatch.context() as patch, template_rendered.connected_to(on_render, client.application):
        patch.setenv("FOMS_NEW_AREAS", "construction_home" if module is new_counts else "")
        patch.setenv("FOMS_NEW_AREAS_PARTIAL", "1")
        patch.setattr(module, "build_dashboard_cache_key", key_spy)
        event.listen(engine, "before_cursor_execute", on_sql)
        try:
            response = client.get(f"{_URL}?{query}", headers=_SHELL_HEADER if "fragment" in query else None)
        finally:
            event.remove(engine, "before_cursor_execute", on_sql)
    seen.status, seen.html = response.status_code, response.get_data(as_text=True)
    # 본문의 지문(ETag)은 스타일 링크가 묶음으로 바뀌어 달라진다. 붙었는지만 보고 본문은 _compare 가 줄마다 견준다.
    seen.headers = [(name, "있음" if name == "ETag" else re.sub(r"\d+", "0", value) if name in _NAMED_HEADERS else value)
                    for name, value in response.headers if name not in _TIMED_HEADERS]
    return seen


def _compare(client: Any, query: str) -> tuple[Seen, list[str]]:
    """두 코드로 열어 새 코드의 결과와 다른 것의 이름을 준다."""
    old, new = _open(client, query, old_page), _open(client, query, new_counts)
    assert old.prints and new.prints, f"{query}: 고른 코드가 돌지 않았다"
    names = ("status", "headers", "queries", "prints")
    wrong = [name for name in names if getattr(old, name) != getattr(new, name)]
    if _filled_lines(as_new(old.html)) != _filled_lines(new.html):
        wrong.append("html")
    if _files(old.html) != _files(new.html):
        wrong.append("files")
    if _NEW_TEMPLATES[old.template] != new.template:
        wrong.append("template")
    return new, wrong


def _filled_lines(html: str) -> list[str]:
    """빈 줄과 스타일 · 스크립트 줄을 뺀 줄. 스타일과 스크립트는 묶음으로 바뀌어 ``_files`` 로 따로 본다."""
    lines = (_FILE_TAG.sub("", line).strip() for line in html.splitlines())
    return [line for line in lines if line]


def _files(html: str) -> set[tuple[bool, str]]:
    """화면이 싣는 스타일과 스크립트의 (머리에 있는지, 이름). 묶음 안으로 옮긴 옛 파일은 묶음 이름으로 센다.

    본문에서 실은 것은 다른 화면으로 옮기면 사라지고 머리에서 실은 것은 남으므로 자리도 함께 본다.
    """
    head = html.find("</head>")
    names = ((tag.start() < head, re.sub(r"^/static/|\?.*$", "", tag["style"] or tag["script"])) for tag in _FILE_TAG.finditer(html))
    return {(in_head, _BUNDLED.get(name, name)) for in_head, name in names}


def _addresses(who: str) -> dict[str, str]:
    """그 계정으로 열 주소. 이름 → 물음표 뒤 글자."""
    found = dict(_COMMON)
    if who == "admin":
        found |= _MORE
    if who in ("admin", "installer"):
        ids = {name: number for number, name in db_session.query(Order.id, Order.customer_name)}
        found |= {name: f"focus_order={ids[name]}" for name in _HOUSES}
    return found


def _expected_mode(device: str, name: str) -> str:
    """그 기기에서 그 주소가 그려야 할 갈래."""
    focused = name in _HOUSES or name == "focus_missing"
    if device == "pc":
        return "list"
    if device == "phone":
        return "phone:site" if focused else "list" if name in _PHONE_LISTS else "phone:home"
    if focused:
        return "tablet:detail"
    if name in ("found", "not_found", "found_page_2"):
        return "tablet:search"
    return "tablet:undated" if name in ("undated", "undated_worker") else "tablet:first"


def _open_all(client: Any, people: dict[str, Any], device: str) -> dict[tuple[str, str], Seen]:
    """한 기기로 계정마다 주소를 모두 연다. 두 코드의 결과가 하나라도 다르면 여기서 멈춘다."""
    set_cookies(client, _DEVICES[device])
    seen, wrong = {}, {}
    for who in _PEOPLE:
        login_pinned(client, db_session.merge(people[who]))
        addresses = _addresses(who)
        _open(client, "", old_page)  # 계정마다 처음 한 번만 하는 일(설정 읽기 등)을 먼저 끝낸다
        for name, query in addresses.items():
            seen[who, name], different = _compare(client, query)
            if different:
                wrong[who, name] = different
    assert wrong == {}, "옛 코드와 새 코드가 다르다"
    assert {seen_one.status for seen_one in seen.values()} == {200}
    modes = {key: one.mode for key, one in seen.items()}
    assert modes == {key: _expected_mode(device, key[1]) for key in seen}, "다른 갈래를 그렸다"
    return seen


def _names(seen: Seen) -> set[str]:
    """목록에 나온 손님 이름."""
    return {row["customer_name"] for row in seen.values["orders"]}


def test_pc_screen_is_the_same(client: Any, people: dict[str, Any]) -> None:
    """PC 목록이 계정 · 주소마다 옛 코드와 같고, 갈래마다 볼 집이 있다."""
    seen = _open_all(client, people, "pc")
    empty = {name for (who, name), one in seen.items() if who == "admin" and not one.values["orders"]}
    assert empty == {"not_found", "focus_missing", *_TOO_EARLY}
    first = seen["admin", "first"]
    assert 0 < seen["admin", "mine"].values["total_orders"] < first.values["total_orders"], "내 것만 보면 줄어야 한다"
    assert _names(seen["installer", "first"]) != _names(seen["as_installer", "first"])
    assert not _names(seen["freelancer", "first"]), "맡은 집이 없는 프리랜서에게는 아무 집도 보이지 않는다"
    assert "시공손님남의집" not in _names(seen["installer", "시공손님남의집"]), "남의 집은 번호로도 열리지 않는다"
    assert 0 < seen["admin", "partner"].values["total_orders"] < first.values["total_orders"]
    assert seen["admin", "page_2"].values["page"] == 2 and not _names(seen["admin", "page_2"]) & _names(first)
    assert first.template == "construction_home/page.html"
    assert seen["admin", "fragment"].template == "construction_home/fragment.html"
    for name, stage in zip(_STAGE_NAMES, _STAGES, strict=True):
        assert {row["stage"] for row in seen["admin", name].values["orders"]} == {stage}


def test_tablet_screen_is_the_same(client: Any, people: dict[str, Any]) -> None:
    """태블릿 가로 화면이 계정 · 주소마다 옛 코드와 같고, 갈래마다 볼 집이 있다."""
    seen = _open_all(client, people, "tablet")
    empty = {name for (who, name), one in seen.items() if who == "admin" and not one.values["orders"]}
    assert empty == {"not_found", "focus_missing"}
    tablets = {key: one.values["cons_tablet"] for key, one in seen.items()}
    assert all(tablets["admin", name]["detail"] for name in (*_HOUSES, "undated", "undated_worker"))
    assert "detail" not in tablets["admin", "focus_missing"]
    assert "detail" not in tablets["installer", "시공손님남의집"]
    assert tablets["admin", "first"]["first"] != tablets["admin", "day"]["first"], "날짜를 고르면 달라져야 한다"
    assert tablets["admin", "first"]["first"] != tablets["admin", "mine"]["first"], "내 것만 보면 달라져야 한다"
    assert tablets["admin", "first"]["first"] != tablets["admin", "partner"]["first"], "협력사만 보면 달라져야 한다"


def test_phone_screen_is_the_same(client: Any, people: dict[str, Any]) -> None:
    """휴대폰 화면이 계정 · 주소마다 옛 코드와 같고, 갈래마다 볼 집이 있다."""
    seen = _open_all(client, people, "phone")
    phones = {key: one.values["cons_phone"] for key, one in seen.items()}
    cards = {key: {card["id"] for card in phone["home"]["cards"]} for key, phone in phones.items() if "home" in phone}
    assert cards["admin", "first"] and cards["admin", "day"] and cards["admin", "first"] != cards["admin", "day"]
    assert cards["admin", "mine"] < cards["admin", "first"]
    assert cards["admin", "partner"] and cards["admin", "partner"] < cards["admin", "first"]
    assert cards["installer", "first"] and cards["as_installer", "first"] and not cards["freelancer", "first"]
    assert phones["installer", "first"]["failed_today"], "이 사람이 오늘 시공하지 못한 집이 있어야 한다"
    assert all(phones["admin", name]["site"] for name in _HOUSES)
    assert "site" not in phones["installer", "시공손님남의집"]
    assert "site_hidden_views" in phones["installer", "시공손님오전"] and "site_hidden_views" not in phones["admin", "시공손님오전"]
    assert any("as_done" in phones["admin", name]["site"] for name in _HOUSES)
    assert any("done_photos" in phones["admin", name]["site"] for name in _HOUSES)
