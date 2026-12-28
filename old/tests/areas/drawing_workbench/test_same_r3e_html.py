"""작업실 목록의 새 템플릿이 옛 템플릿과 같은 화면을 그리는지, 기기와 갈래마다 견준다."""

from __future__ import annotations

import re
from typing import Any

import pytest

import foms.web.drawing.workbench as old
from tests.areas.drawing_workbench.board_sides import Screen
from tests.areas.drawing_workbench.drawer_world import person
from tests.areas.drawing_workbench.list_world import made, make_all

import foms.areas.drawing_workbench.routes.list_page as new  # isort: skip

URL = "/erp/drawing-workbench"
SHELL = {"X-FOMS-ERP-Shell": "1"}
#: 기기마다 브라우저가 적어 보내는 쿠키. (마우스인지 터치인지, 창의 너비)
DEVICES = {"처음 온 기기": (), "PC": ("fine", "wide"), "좁힌 PC": ("fine", "narrow"), "휴대폰": ("coarse", "narrow"), "태블릿": ("coarse", "wide")}
ASKS = ("", "list=1", "status=PRODUCTION", "status=RETURNED&sort=-id&q=수정", "include_confirmed=1&mine=1&unread=1&due_today=1", "q=없는글",
        "sort=id&list=1&status=TRANSFERRED", "sort=-unread&page=2")


@pytest.fixture
def screen(client: Any, monkeypatch: pytest.MonkeyPatch, fixed_now: None) -> Screen:
    """목록의 옛 주소와 새 주소. 화면까지 그려 견준다."""
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    return Screen(client, monkeypatch, "erp_drawing_workbench.erp_drawing_workbench_dashboard", (old, new))


def _hold(screen: Screen, monkeypatch: pytest.MonkeyPatch, device: str, *, phone_frame: bool, board: bool = False) -> None:
    """기기를 든다. ``phone_frame`` 은 새 휴대폰 틀, ``board`` 는 날짜 판을 쓰는 사람인지다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true" if phone_frame else "false")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_ENABLED", "1" if board else "")
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_COHORT", "all")
    for name, value in zip(("foms_ptr", "foms_vw"), DEVICES[device]):
        screen.client.set_cookie(name, value)


@pytest.mark.parametrize("phone_frame", [True, False])
@pytest.mark.parametrize("device", DEVICES)
def test_every_device(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, device: str, phone_frame: bool) -> None:
    make_all(staff)
    _hold(screen, monkeypatch, device, phone_frame=phone_frame)
    seen = {ask: screen.open(f"{URL}?{ask}", staff.me)["page"] for ask in ASKS}
    has_table = not phone_frame or device != "휴대폰"
    assert ("erp-workbench-row" in seen[""]) is has_table
    assert ("erp-drawing-mobile-card" in seen[""]) is (not phone_frame or device not in ("PC", "태블릿"))
    assert ("foms-drawing-gallery-card" in seen[""]) is (phone_frame and device in ("태블릿", "처음 온 기기"))
    assert ("fa-inbox" in seen["q=없는글"]) is has_table
    assert ("workbench-fix.css" in seen["status=PRODUCTION"].split("drawing-base-")[1:][0] if has_table else True)


@pytest.mark.parametrize("device", ["PC", "휴대폰", "태블릿"])
@pytest.mark.parametrize("phone_frame", [True, False])
def test_board(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, device: str, phone_frame: bool) -> None:
    make_all(staff)
    monkeypatch.setenv("FOMS_DRAWING_TABLET_PC", "1")
    _hold(screen, monkeypatch, device, phone_frame=phone_frame, board=True)
    page = screen.open(URL, staff.me)["page"]
    assert ("data-board-rows" in page, "erp-workbench-row" in page) == ((True, False) if device != "휴대폰" else (False, not phone_frame))
    listed = screen.open(f"{URL}?list=1&status=WAITING", staff.me)["page"]
    assert "data-board-rows" not in listed and ('name="list" value="1"' in listed) is (device != "휴대폰" or not phone_frame)


@pytest.mark.parametrize("count", [0, 1, 3])
def test_remake_chip_on_board(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, count: int) -> None:
    """재시공이 하나면 바로 가는 링크, 둘부터는 펼치는 목록이다."""
    _hold(screen, monkeypatch, "PC", phone_frame=False, board=True)
    items = [{"id": n, "customer": "CLAUDE-TEST-재시공" if n else "", "href": f"/x/{n}"} for n in range(count)]
    chip = {"count": count, "href": "/x/0", "items": items} if count else None
    for module in (old, new):
        monkeypatch.setattr(module, "board_b4_for_request", lambda *asked, **more: {"rows_json": "[]", "meta_json": '{"가": "\\"<"}', "remake": chip})
    page = screen.open(URL, staff.me)["page"]
    assert (page.count("b4-remake-it"), "b4-remake-dd" in page) == ((3, True) if count == 3 else (0, False))
    assert ("workbench-remake" in page) is bool(count)


@pytest.mark.parametrize("who", ["me", "sales", "maker", "admin", "viewer"])
@pytest.mark.parametrize("tablet_pc", ["", "1"])
def test_every_viewer(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, who: str, tablet_pc: str) -> None:
    """요청 서랍은 도면팀과 관리자에게만, 태블릿 도면 모음은 PC 화면을 고르지 않은 사람에게만 나온다."""
    make_all(staff)
    staff.viewer = person("이영희", "DRAWING", "VIEWER")
    monkeypatch.setenv("FOMS_DRAWING_REQUEST_DRAWER", "1")
    monkeypatch.setenv("FOMS_DRAWING_TABLET_PC", tablet_pc)
    _hold(screen, monkeypatch, "태블릿", phone_frame=True)
    page = screen.open(URL, getattr(staff, who))["page"]
    assert ("data-dwrd-root" in page) is (who in ("me", "admin"))
    assert ("dw-pc-same" in page) is (tablet_pc == "1" and who in ("me", "admin"))


@pytest.mark.parametrize("phone_frame", [True, False])
@pytest.mark.parametrize("view", ["fragment", "critical", "heavy"])
def test_shell_pieces(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, view: str, phone_frame: bool) -> None:
    make_all(staff)
    _hold(screen, monkeypatch, "PC", phone_frame=phone_frame)
    page = screen.open(f"{URL}?foms_shell={view}", staff.me, SHELL)["page"]
    assert "<html" not in page and page.count("dist/drawing-workbench-dashboard.css") == 1 and "<style" not in page


def test_pages(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """쪽이 많을 때 앞뒤로 이어지는 점과 맨 끝 쪽까지."""
    for n in range(3):
        made(f"쪽{n}", 30, None, {}, staff=staff)
    _hold(screen, monkeypatch, "PC", phone_frame=False)
    for page, total in ((1, 9), (2, 9), (5, 9), (8, 9), (9, 9), (1, 2)):
        pages = {"page": page, "per_page": 25, "total_count": total * 25 - 1, "total_pages": total, "has_prev": page > 1, "has_next": page < total}
        screen.instead = {"pagination": pages}
        seen = screen.open(f"{URL}?sort=id&q=쪽", staff.me)["page"]
        assert 'aria-label="Page navigation"' in seen and f">{page}</a>" in seen


def test_nothing_on_the_tags(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """새 화면의 표에는 태그에 적은 모양과 움직임이 없다."""
    make_all(staff)
    _hold(screen, monkeypatch, "PC", phone_frame=False)
    page = screen.open(URL, staff.me)["page"]
    table = page[page.index('<div id="batch-action-bar"'):page.index("</table>")]
    assert not re.search(r"\s(?:style|on\w+)=", table)
    assert table.count("data-dw-assign-order=") == table.count("data-dw-pick>") == table.count("erp-workbench-row")
