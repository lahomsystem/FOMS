"""작업실 목록 화면이 옛것과 같은 값 · 같은 머리글 · 같은 SQL 로 그려지는지 견준다."""

from __future__ import annotations

import json
from typing import Any

import pytest

import foms.web.drawing.workbench as old
from db import db_session
from foms.services.common import dashboard_cache
from models import OrderFreelancerLink
from tests.areas.drawing_workbench.board_sides import Screen
from tests.areas.drawing_workbench.drawer_world import person
from tests.areas.drawing_workbench.list_world import made, make, make_all
from tests.support.freelancer_designate import designate

import foms.areas.drawing_workbench.queries.list_page as reads  # isort: skip
import foms.areas.drawing_workbench.routes.list_page as new  # isort: skip
from tests.support.drawing_new_names import in_code, name_in

import foms.areas.drawing_workbench.service.list_page as rules  # isort: skip

URL = "/erp/drawing-workbench"
SHELL = {"X-FOMS-ERP-Shell": "1"}
WAITING = {"담당 없음", "협력사 희망"}
DRAWING = {"내 작업", "지남", "오늘", "사흘 뒤", "그려 둠"}
HANDOVER = {"최종 기다림", "넘길 준비"}
RETURNED = {"수정 요청", "공장 요청"}
SENT = {"전달함", "바뀐 주문"}
OPEN = WAITING | DRAWING | HANDOVER | RETURNED | SENT | {"AS"}
CONFIRMED = {"확정", "협력사 확정", "생산", "생산 요청", "완료"}

#: 주소 뒤에 붙는 것 → 관리자에게 보이는 줄.
ASKS: dict[str, set[str]] = {
    "": OPEN,
    "status=returned": RETURNED,
    "status=TRANSFERRED": SENT,
    "status=IN_PROGRESS": DRAWING,
    "status=CONFIRMED": HANDOVER | CONFIRMED,
    "status=HANDOVER_WAIT": {"최종 기다림"},
    "status=PRODUCTION": {"생산", "생산 요청"},
    "status=NOTHING": set(),
    "unread=1": RETURNED | {"전달함"},
    "unread=0": OPEN,
    "due_today=1": {"오늘"},
    "overdue=1": {"지남", "AS"},
    "dday3=1": {"오늘", "사흘 뒤"},
    "pending=1": {"그려 둠"},
    "include_confirmed=1": OPEN | CONFIRMED,
    "assignee=김철수": {"오늘", "사흘 뒤", "수정 요청"},
    "assignee=없는사람": set(),
    "q=수정": {"수정 요청"},
    "search=완료": {"완료"},
    "q=claude-test-확정": {"확정"},
    "q=%23": set(),
    "status=PRODUCTION&q=요청": {"생산 요청"},
    "status=RETURNED&unread=1&assignee=김철수&sort=id": {"수정 요청"},
    "sort=-schedule&unread=1": RETURNED | {"전달함"},
    "page=3": OPEN,
    "page=글자": OPEN,
    "page=-1": OPEN,
}


@pytest.fixture
def screen(client: Any, monkeypatch: pytest.MonkeyPatch, fixed_now: None) -> Screen:
    """목록의 옛 주소와 새 주소. 캐시에 둘 열쇠와 값도 함께 견준다."""
    sides = Screen(client, monkeypatch, "erp_drawing_workbench.erp_drawing_workbench_dashboard", (old, new))

    def kept(key: str, ttl: int, compute: Any, **where: Any) -> Any:
        value = compute()
        sides.given["cache"] = (key, ttl, value, where)
        return value

    for module in (old, rules):
        monkeypatch.setattr(module, "get_or_compute_dashboard_slice", kept)
    return sides


def _open(screen: Screen, ask: str, who: Any, headers: dict[str, str] | None = None) -> dict[str, Any]:
    seen = screen.open(f"{URL}?{ask}", who, headers)
    assert seen["status"] == 200
    return {name: json.loads(value) for name, value in seen["passed"].items()}


def _shown(passed: dict[str, Any], names: dict[int, str]) -> set[str]:
    return {names[row["id"]] for row in passed["rows"]}


# ---- 고른 것과 보는 사람 ---------------------------------------------------------------------------------
def test_every_ask(screen: Screen, staff: Any) -> None:
    names = make_all(staff)
    screen.draw = False
    for ask, wanted in ASKS.items():
        assert _shown(_open(screen, ask, staff.admin), names) == wanted, ask


@pytest.mark.parametrize("who", ["me", "sales", "maker", "viewer", "freelancer"])
def test_every_viewer(screen: Screen, staff: Any, who: str) -> None:
    names = make_all(staff)
    staff.viewer, staff.freelancer = person("이영희", "DRAWING", "VIEWER"), person("김철수", "SALES")
    designate(staff.freelancer.id, "프리랜서")
    linked = {number for number, name in names.items() if name in ("내 작업", "완료")}
    db_session.add_all([OrderFreelancerLink(order_id=number, user_id=staff.freelancer.id, relation="CREATOR") for number in linked])
    db_session.commit()
    screen.draw = False
    for ask in ("", "mine=1", "mine=1&q=완료", "mine=1&status=PRODUCTION", "partner_org=all", "partner_org=99999", "status=CONFIRMED"):
        passed = _open(screen, ask, getattr(staff, who))
        if who == "freelancer":
            assert {row["id"] for row in passed["rows"]} <= linked and passed["erp_mine_only"]
            assert screen.given["cache"][0].count("freelancer") <= 1
        elif ask == "mine=1":
            assert _shown(passed, names) < OPEN and passed["filters"]["mine"] == "1"
        elif ask == "":
            assert _shown(passed, names) == OPEN


def test_partner_orders_only(screen: Screen, staff: Any) -> None:
    names = make_all(staff)
    screen.draw = False
    partner = next(db_session.get(old.Order, number).partner_org_id for number, name in names.items() if name == "협력사 희망")
    assert _shown(_open(screen, f"partner_org={partner}", staff.admin), names) == {"협력사 희망"}
    assert _shown(_open(screen, f"partner_org={partner}&include_confirmed=1", staff.admin), names) == {"협력사 희망", "협력사 확정"}


def test_holder_name_in_any_case(screen: Screen, staff: Any) -> None:
    screen.draw = False
    number = made("담당 이름", 30, None, {"drawing_assignees": [{"name": "홍길동 A"}]}, staff=staff)
    assert [row["id"] for row in _open(screen, "assignee=동 A", staff.admin)["rows"]] == [number]


def test_what_the_page_keeps_from_the_address(screen: Screen, staff: Any) -> None:
    """입력 칸에 돌려줄 글은 앞뒤 빈칸만 떼고, 정렬 글은 적힌 그대로 둔다."""
    screen.draw = False
    passed = _open(screen, "q= 가Ab &status= returned &assignee= Kim &sort= -ID &unread= 1 &due_today=1&overdue=1&dday3=1&pending=1", staff.me)
    assert passed["filters"] == {"q": "가Ab", "status": "RETURNED", "mine": "", "unread": "1", "due_today": "1", "overdue": "1",
                                 "assignee": "Kim", "dday3": "1", "pending": "1", "include_confirmed": "1"}
    assert passed["sort_by"] == " -ID "


# ---- 쪽 --------------------------------------------------------------------------------------------------
def test_pages(screen: Screen, staff: Any) -> None:
    screen.draw = False
    numbers = [made(f"쪽{n}", 30, None, {}, staff=staff) for n in range(24)]
    assert _open(screen, "", staff.admin)["pagination"]["total_pages"] == 1
    numbers += [made(f"쪽{n}", 30, None, {}, staff=staff) for n in (24, 25)]
    seen = {}
    for page in (1, 2, 9):
        passed = _open(screen, f"page={page}", staff.admin)
        seen[page] = ([row["id"] for row in passed["rows"]], passed["pagination"])
    assert seen[1] == (numbers[:0:-1], {"page": 1, "per_page": 25, "total_count": 26, "total_pages": 2, "has_prev": False, "has_next": True})
    assert seen[2] == seen[9] == (numbers[:1], {"page": 2, "per_page": 25, "total_count": 26, "total_pages": 2, "has_prev": True,
                                               "has_next": False})
    for ask, first in (("sort=id", numbers[0]), ("sort= ID ", numbers[0]), ("sort= -Id", numbers[-1])):
        assert _open(screen, ask, staff.admin)["rows"][0]["id"] == first


def test_empty_list(screen: Screen, staff: Any) -> None:
    passed = _open(screen, "", staff.me)
    assert passed["rows"] == [] and passed["pagination"]["total_pages"] == 1 and passed["stats"]["total"] == 0


# ---- 검색 카드가 짚은 주문 -------------------------------------------------------------------------------
@pytest.mark.parametrize(("name", "found"), [("내 작업", True), ("완료", False), ("AS", True)])
def test_focus_order(screen: Screen, staff: Any, name: str, found: bool) -> None:
    """목록에 없는 주문도 읽어 온다. 보이는 줄이 되는지는 목록의 규칙을 따른다."""
    names = make_all(staff)
    screen.draw = False
    number = next(number for number, was in names.items() if was == name)
    for more in ("", "&unread=1&q=딴글", "&mine=1", "&partner_org=99999"):
        for who in (staff.me, staff.other):
            passed = _open(screen, f"focus_order={number}{more}", who)
            assert len(passed["rows"]) <= 1
            if not more:
                assert bool(passed["rows"]) is found
    _open(screen, "focus_order=987654", staff.me)
    _open(screen, "focus_order=글자", staff.me)


def test_focus_order_with_mine_forced(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """'내 것만'이 켜진 채 목록에 없는 주문을 짚으면 내 주문일 때만 읽은 주문에 더한다."""
    numbers = [make(staff, name) for name in ("내 작업", "오늘")]
    for module in (old, reads):
        monkeypatch.setattr(module, "fetch_drawing_seed_order_ids", lambda *asked, **more: [])
    for module in (old, new):
        monkeypatch.setattr(module, "erp_mine_only_from_request", lambda _request: True)
    built: list[int] = []
    for module in (old, new):
        real = in_code(module, "_build_workbench_rows")
        monkeypatch.setattr(module, name_in(module, "_build_workbench_rows"), lambda orders, real=real, **more: built.append(len(orders)) or real(orders, **more))
    screen.draw = False
    assert [bool(_open(screen, f"focus_order={number}", staff.me)["rows"]) for number in numbers] == [True, False]
    assert built == [1, 1, 1, 0, 0, 0]
    for module in (old, new):
        monkeypatch.setattr(module, "erp_mine_only_from_request", lambda _request: False)
    assert [bool(_open(screen, f"focus_order={number}", staff.me)["rows"]) for number in numbers] == [True, True]


# ---- 캐시 ------------------------------------------------------------------------------------------------
def test_keys_differ_by_what_changes_the_list(screen: Screen, staff: Any) -> None:
    make_all(staff)
    screen.draw = False
    plain = "mine=&partner_org="  # 앞에서 고른 것이 쿠키에 남으므로 비운다고 적는다
    keys = [screen.open(f"{URL}?{ask}", who)["cache"][0] for who, ask in (
        (staff.me, plain), (staff.other, plain), (staff.me, "mine=1&partner_org="), (staff.me, "mine=&partner_org=all"),
        (staff.me, f"{plain}&include_confirmed=1"), (staff.me, f"{plain}&q=가"), (staff.me, f"{plain}&q=나"))]
    assert len(set(keys)) == len(keys)
    assert screen.open(f"{URL}?{plain}&unread=1&page=2&sort=id", staff.me)["cache"][0] == keys[0]


@pytest.mark.parametrize("kept", [{}, {"order_ids": None, "confirmed_count": None}, {"order_ids": ["{one}"], "confirmed_count": "7"}])
def test_list_from_what_was_kept(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, kept: dict[str, Any]) -> None:
    """캐시에 둔 값이 있으면 주문 번호를 다시 고르지 않는다. 옛 모양이거나 비어 있어도 화면은 열린다."""
    number = make(staff, "내 작업")
    make(staff, "수정 요청")
    if kept.get("order_ids"):
        kept = {**kept, "order_ids": [str(number)]}
    for module in (old, rules):
        monkeypatch.setattr(module, "get_or_compute_dashboard_slice", lambda *asked, **more: kept)
    passed = _open(screen, "", staff.me)
    assert [row["id"] for row in passed["rows"]] == ([number] if kept.get("order_ids") else [])
    assert passed["stats"]["CONFIRMED"] == int(kept.get("confirmed_count") or 0)


def test_real_cache_is_used(client: Any, staff: Any, monkeypatch: pytest.MonkeyPatch, fixed_now: None) -> None:
    """한쪽이 데워 둔 값을 다른 쪽이 그대로 읽는다. 스위치를 넘겨도 캐시를 비울 일이 없다."""
    shelf: dict[str, Any] = {}

    class Shelf:
        def get(self, key: str) -> Any:
            return shelf.get(key)

        def setex(self, key: str, _ttl: int, value: Any) -> None:
            shelf[key] = value

        def set(self, key: str, value: Any, **_more: Any) -> bool:
            shelf.setdefault(key, value)
            return True

        def scan_iter(self, **_match: Any) -> list[str]:
            return []

        def delete(self, *keys: str) -> None:
            for key in keys:
                shelf.pop(key, None)

    monkeypatch.setattr(dashboard_cache, "is_dashboard_micro_cache_enabled", lambda: True)
    monkeypatch.setattr(dashboard_cache, "get_dashboard_redis", Shelf)
    make_all(staff)
    sides = Screen(client, monkeypatch, "erp_drawing_workbench.erp_drawing_workbench_dashboard", (old, new))
    sides.draw = False
    sides.open(URL, staff.me)
    assert len([key for key in shelf if "workbench_queue_ids" in key]) == 1


# ---- '생산 중' 칸 · 그 밖의 값 -----------------------------------------------------------------------------
def test_production_tab(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    names = make_all(staff)
    passed = _open(screen, "status=PRODUCTION", staff.admin)
    assert [names[row["id"]] for row in passed["rows"]] == ["생산 요청", "생산"]
    assert passed["production_tab"] and passed["stats"]["PRODUCTION"] == 2
    for module in (old, rules):
        monkeypatch.setattr(module, "fetch_production_tab_order_ids", lambda *asked, **more: {"order_ids": None, "hidden": "3"})
    passed = _open(screen, "status=PRODUCTION", staff.admin)
    assert (passed["production_hidden"], passed["rows"]) == (3, [])
    assert _open(screen, "", staff.admin)["production_hidden"] == 0


@pytest.mark.parametrize("on", [True, False])
def test_viewer_marks(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, on: bool) -> None:
    """태블릿에서 PC 화면을 쓰는 사람인지, 고칠 수 있는 사람인지, 줄에 그림을 실을지."""
    number = make(staff, "수정 요청")
    monkeypatch.setenv("FOMS_DRAWING_TABLET_PC", "1" if on else "")
    for module in (old, new):
        monkeypatch.setattr(module, "is_mobile_v2_shell", lambda _variant: on)
    for who, edits, pc in ((staff.admin, True, on), (staff.me, False, on), (staff.sales, True, False)):
        passed = _open(screen, "", who)
        assert (passed["can_edit_erp"], passed["dw_pc_same"]) == (edits, pc)
        assert [row["id"] for row in passed["rows"]] == [number] and len(passed["rows"][0]["drawing_files"]) == (2 if on else 0)


# ---- 셸 조각 · 로그인 --------------------------------------------------------------------------------------
@pytest.mark.parametrize("view", ["fragment", "critical", "heavy"])
@pytest.mark.parametrize("name", ["foms_shell", "view"])
def test_fragment(screen: Screen, staff: Any, name: str, view: str) -> None:
    make_all(staff)
    seen = screen.open(f"{URL}?{name}={view}", staff.me, SHELL)
    assert screen.drawn == "drawing_workbench/workbench_dashboard_fragment.html" and "<html" not in seen["page"]
    assert len(set(screen.tags)) == 2
    again = screen.open(f"{URL}?{name}={view}", staff.me, {**SHELL, "If-None-Match": ", ".join(screen.tags)})
    assert (again["status"], again["page"]) == (304, "")


def test_whole_page(screen: Screen, staff: Any) -> None:
    make_all(staff)
    for headers in (None, SHELL):
        seen = screen.open(URL, staff.me, headers)
        assert screen.drawn == "drawing_workbench/workbench_dashboard.html" and "ETag" not in dict(seen["headers"])
    phases = " ".join(value for name, value in seen["headers"])
    assert "erp_drawing_workbench_dashboard" in phases
    assert [phases.index(name) for name in ("seed", "hydrate", "rows", "filter_sort")] == sorted(
        phases.index(name) for name in ("seed", "hydrate", "rows", "filter_sort"))


def test_login_is_needed(screen: Screen) -> None:
    seen = screen.open(URL, None)
    assert seen["status"] in (302, 401) and "template" not in seen


def test_broken_documents(screen: Screen, staff: Any) -> None:
    """문서가 비었거나 묶음이 아닌 주문이 섞여도 옛것과 똑같이 보인다."""
    for broken in (None, [], ["깨짐"], {}):
        made("깨진 문서", 5, None, {"columns": {"structured_data": broken}}, staff=staff)
    make(staff, "내 작업")
    screen.draw = False
    assert len(_open(screen, "", staff.admin)["rows"]) >= 1


def test_nothing_is_mine_without_a_way_to_tell(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """누구 것인지 가릴 조건이 하나도 없으면 '내 것만'은 빈 목록이다."""
    make_all(staff)
    screen.draw = False
    for module in (old, reads):
        monkeypatch.setattr(module, "build_mine_sql_filter", lambda user, scope=None: [])
    assert _open(screen, "mine=1", staff.me)["rows"] == []


def test_time_taken_and_the_screen_of_the_viewer(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """걸린 시간은 이 요청에서 잰 것이고, 화면 종류는 보는 사람의 것으로 정한다."""
    took: list[tuple[str, float]] = []
    asked: list[Any] = []
    for module in (old, new):
        headers = module.apply_ept_b7_render_headers
        monkeypatch.setattr(module, "resolve_shell_variant_cached", asked.append)
        monkeypatch.setattr(module, "apply_ept_b7_render_headers", lambda answer, headers=headers, **more: (
            took.append(("render", more["render_ms"])), headers(answer, **more)))
    for module in (old, new, rules):
        monkeypatch.setattr(module, "record_phase", lambda name, ms: took.append((name, ms)))
    screen.draw = False
    _open(screen, "", staff.me)
    assert asked == [staff.me.id] * 3
    assert [name for name, _ms in took] == ["seed", "hydrate", "rows", "filter_sort", "render"] * 3 and all(0 <= ms < 60_000 for _name, ms in took)
