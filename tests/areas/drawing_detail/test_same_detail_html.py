"""상세 화면의 새 템플릿이 옛 템플릿과 같은 화면을 그리는지, 주문 · 보는 사람 · 기기마다 견준다."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Any

import pytest

import foms.web.drawing.workbench as old
from db import db_session
from models import Order, User
from tests.areas.drawing_detail.detail_world import made
from tests.areas.drawing_detail.moved_html import ACTS, without_moved
from tests.areas.drawing_detail.test_same_page import SCENES
from tests.areas.drawing_workbench.board_sides import Screen
from tests.areas.drawing_workbench.list_world import made as listed_order
from tests.areas.drawing_workbench.list_world import scenes as listed_scenes
from tests.domains.test_drawing_customer_send_status import _login, _order, _send, _user, ata  # noqa: F401

import foms.areas.drawing_detail.routes.detail_page as new  # isort: skip

#: 손님 칸이 비어(null) 있는 주문은 옛 템플릿에서도 열리지 않는다. 화면이 없으니 따로 본다.
DRAWN = tuple(name for name in SCENES if name != "아무것도 없음")
SHELL = {"X-FOMS-ERP-Shell": "1"}
#: 기기마다 브라우저가 적어 보내는 쿠키. (마우스인지 터치인지, 창의 너비)
DEVICES = {"PC": ("fine", "wide"), "좁힌 PC": ("fine", "narrow"), "휴대폰": ("coarse", "narrow"), "태블릿": ("coarse", "wide")}
#: ``data-dw-act`` 를 듣는 자리. 이 밖에 있는 단추는 눌러도 아무 일이 없다.
_HEARD = ("dw-legacy-detail", "dwTransferModal", "dwRevisionModal")
_NO_END = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Acts(HTMLParser):
    """화면의 ``data-dw-act`` 와, 태그에 적힌 스크립트 · 모양을 모은다."""

    def __init__(self) -> None:
        super().__init__()
        self.open: list[tuple[str, str]] = []
        self.acts: set[str] = set()
        self.unheard: list[str] = []
        self.inline: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        given = {name: value or "" for name, value in attrs}
        names = f"{given.get('class', '')} {given.get('id', '')}"
        if tag not in _NO_END:
            self.open.append((tag, names))
        here = " ".join(kept for _, kept in self.open).split()
        inside = any(name in here for name in _HEARD)
        if act := given.get("data-dw-act"):
            self.acts.add(act)
            if not inside:
                self.unheard.append(act)
        if inside:
            self.inline += [f"{tag} {name}={value}" for name, value in given.items() if name.startswith("on") or name == "style"]

    def handle_endtag(self, tag: str) -> None:
        for at in range(len(self.open) - 1, -1, -1):
            if self.open[at][0] == tag:
                del self.open[at:]
                return


@pytest.fixture
def screen(client: Any, monkeypatch: pytest.MonkeyPatch, fixed_now: None) -> Screen:
    """상세 화면의 옛 주소와 새 주소. 화면까지 그려 견준다."""
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    monkeypatch.setenv("FOMS_PRODUCTION_DATE_SPLIT_ENABLED", "1")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    monkeypatch.setattr(Order, "__repr__", lambda row: f"<주문 {row.id}>")
    sides = Screen(client, monkeypatch, "erp_drawing_workbench.erp_drawing_workbench_detail", (old, new))
    sides.expected["page"] = without_moved
    return sides


def _hold(screen: Screen, monkeypatch: pytest.MonkeyPatch, device: str, *, phone_frame: bool) -> None:
    """기기를 든다. ``phone_frame`` 은 새 휴대폰 틀을 쓰는지다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true" if phone_frame else "false")
    for name, value in zip(("foms_ptr", "foms_vw"), DEVICES[device], strict=True):
        screen.client.set_cookie(name, value)


def _pages(screen: Screen, number: int, who: Any, ask: str = "") -> tuple[str, str]:
    """주소로 바로 연 화면과, 다른 화면에서 넘어올 때 갈아 끼우는 조각."""
    whole = screen.open(f"/erp/drawing-workbench/{number}?{ask}", who)["page"]
    part = screen.open(f"/erp/drawing-workbench/{number}?{ask}&foms_shell=fragment", who, headers=SHELL)["page"]
    assert "<html" in whole and "<html" not in part
    return whole, part


@pytest.mark.parametrize("name", DRAWN)
def test_every_scene_for_everyone(screen: Screen, staff: Any, name: str) -> None:
    number = made(staff, name)
    for who in (staff.me, staff.sales, staff.maker, staff.admin, staff.outsider):
        _pages(screen, number, who)


@pytest.mark.parametrize("name", ["담당 없음", "수정 요청", "공장 요청", "전달함", "최종 기다림", "넘길 준비", "협력사 희망", "협력사 확정", "AS",
                                  "생산", "생산 요청", "완료", "바뀐 주문"])
def test_every_listed_order(screen: Screen, staff: Any, name: str) -> None:
    number = listed_order(name, *listed_scenes(staff)[name], staff=staff)
    for who in (staff.me, staff.sales):
        _pages(screen, number, who)


@pytest.mark.parametrize("phone_frame", [True, False])
@pytest.mark.parametrize("device", DEVICES)
def test_every_device(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, device: str, phone_frame: bool) -> None:
    _hold(screen, monkeypatch, device, phone_frame=phone_frame)
    for name in ("가득", "가득 · 수정 요청", "AS", "재시공"):
        for ask in ("", "tab=requests", "tab=compare", "target_no=2"):
            _pages(screen, made(staff, name), staff.me, ask)


#: 작은 조각 이름 → 그 조각이 그려졌을 때만 화면에 있는 글.
PIECES = {"AS 카드": 'id="dw-as-card"', "재시공 카드": 'id="rmk-card"', "펜 최종 확인": "data-dw-final-pen",
          "공장 진행": "data-dwp ", "공장 요청": "data-dfr ", "확정 뒤": "data-confirm-result",
          "휴대폰 상세": "foms-drawing-handoff", "공장 고르기": "data-dsf-sel", "바로 반영 공장": "data-hfp"}


def test_every_small_piece_is_drawn_the_same(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", "1")
    _hold(screen, monkeypatch, "휴대폰", phone_frame=True)
    numbers = [made(staff, name) for name in ("AS", "재시공", "다른 시트를 기다림 · CONFIRMED · CONFIRM")]
    numbers += [listed_order(name, *listed_scenes(staff)[name], staff=staff) for name in ("최종 기다림", "생산 요청")]
    drawn = "".join(_pages(screen, number, who)[0] for number in numbers for who in (staff.me, staff.sales))
    assert [name for name, mark in PIECES.items() if mark not in drawn] == []


def test_warning_before_cancelling_a_sent_drawing(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch,
                                                  ata: dict[str, Any]) -> None:
    _hold(screen, monkeypatch, "휴대폰", phone_frame=True)
    _login(screen.client, _user("st_warn"))
    number = _order()
    assert _send(screen.client, number)[1].status_code == 200
    whole = _pages(screen, number, staff.admin)[0]
    assert "dwCancelWarnMobileModal" in whole


def test_order_that_does_not_open_fails_the_same(screen: Screen, staff: Any) -> None:
    screen.expected["page"] = lambda page: re.sub(r"오류 코드: \w+", "", page)
    for headers in (None, SHELL):
        assert screen.open(f"/erp/drawing-workbench/{made(staff, '아무것도 없음')}?foms_shell=fragment", staff.me, headers=headers)["status"] == 500


def test_viewer_who_can_only_look(screen: Screen, staff: Any) -> None:
    row = db_session.get(User, staff.me.id)
    row.role = "VIEWER"
    db_session.commit()
    _pages(screen, made(staff, "가득"), staff.me)


def test_every_act_is_heard_and_nothing_is_written_in_tags(screen: Screen, staff: Any) -> None:
    seen: set[str] = set()
    for name in DRAWN:
        number = made(staff, name)
        for who in (staff.me, staff.sales, staff.admin):
            for page in _pages(screen, number, who):
                found = _Acts()
                found.feed(page)
                assert not found.unheard, (name, found.unheard)
                assert not found.inline, (name, found.inline)
                seen |= found.acts
    assert seen == set(ACTS.values())
