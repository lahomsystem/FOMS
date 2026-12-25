"""작업실 목록의 줄 하나하나와 거르기 · 정렬 · 칸 숫자가 옛것과 같은지 견준다."""

from __future__ import annotations

import itertools
from collections.abc import Callable
from typing import Any

import pytest

import foms.web.drawing.workbench as old
from db import db_session
from models import Order, User
from tests.areas.drawing_workbench.board_sides import same, text
from tests.areas.drawing_workbench.drawer_world import as_round, person, revision, text_at
from tests.areas.drawing_workbench.list_world import CHANGES, FILES, WIZARD, made, make, make_all, sent

import foms.areas.drawing_workbench.service.list_filter as filters  # isort: skip
import foms.areas.drawing_workbench.service.list_row_events as events  # isort: skip
from tests.support.drawing_new_names import in_code

import foms.areas.drawing_workbench.service.list_rows as new  # isort: skip

pytestmark = pytest.mark.usefixtures("client", "fixed_now")


def _answer(call: Callable[[], Any]) -> Any:
    """답. 넘어지면 무엇 때문에 넘어졌는지."""
    try:
        return call()
    except Exception as error:  # noqa: BLE001 — 옛것과 똑같이 넘어지는지 본다
        return type(error).__name__, str(error)


def _rows(numbers: list[int], who: Any, *, production: set[int] = frozenset(), search: Any = None, scope: str = "drawing",  # type: ignore[assignment]
          confirmed: bool = True, mobile: bool = True) -> Any:
    """같은 주문으로 옛 줄과 새 줄을 만들어 견주고 새 줄을 준다."""
    def run(code: Any) -> Any:
        orders = [db_session.get(Order, number) for number in numbers]
        return _answer(lambda: in_code(code, "_build_workbench_rows")(
            orders, db=db_session, current_user=who and db_session.get(User, who.id), mine_scope=scope, mobile_v2_active=mobile,
            include_confirmed=confirmed, as_search_clause=search, production_id_set=set(production)))
    return same(lambda: run(old), lambda: run(new))[0]


# ---- 줄 --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("who", ["me", "other", "sales", "admin", "maker", "viewer", "nobody"])
def test_rows_for_every_viewer(staff: Any, who: str) -> None:
    names = make_all(staff)
    staff.viewer, staff.nobody = person("이영희", "DRAWING", "VIEWER"), None
    for scope, confirmed in itertools.product(("drawing", "sales", "all"), (True, False)):
        rows = _rows(list(names), getattr(staff, who), scope=scope, confirmed=confirmed)
        assert len(rows) == len({row["id"] for row in rows}) >= 12
    todo = {names[row["id"]] for row in rows if row["my_todo"]}
    assert {"me": {"내 작업", "공장 요청"} <= todo, "sales": {"전달함", "바뀐 주문"} <= todo}.get(who, True)
    can = {names[row["id"]] for row in rows if row["can_request_revision"]}
    assert bool(can) is (who in ("sales", "admin", "maker"))  # maker 는 영업 담당과 이름이 같다


def test_drawing_admin_can_review_but_drawing_team_cannot(staff: Any) -> None:
    """도면팀 사람은 영업 담당이어도 수령 확정을 못 한다. 관리자는 도면팀이어도 한다."""
    number = made("겸함", 5, staff.me, {"drawing_status": "TRANSFERRED",
                                       "parties": {"manager": {"name": "홍길동"}}, "columns": {"manager_name": "홍길동"}}, staff=staff)
    seen = [_rows([number], who)[0]["can_confirm_receipt_perm"]
            for who in (staff.me, person("김철수", " DRAWING ", "ADMIN"), person("홍길동", " DRAWING "), person("홍길동", "SALES"))]
    assert seen == [False, True, False, True]


@pytest.mark.parametrize("production", [True, False])
def test_rows_outside_the_queue(staff: Any, production: bool) -> None:
    """기본 목록 밖의 주문은 '생산 중' 칸에 들 때만 줄이 된다."""
    number = make(staff, "생산 요청")
    rows = _rows([number], staff.me, production={number} if production else set(), confirmed=False)
    assert [row["in_queue"] for row in rows] == ([False] if production else [])
    assert all(row["in_production_tab"] for row in rows)


def test_finished_orders_found_by_search(staff: Any) -> None:
    number = make(staff, "완료")
    assert _rows([number], staff.me, confirmed=False) == []
    assert len(_rows([number], staff.me, confirmed=False, search=Order.id > 0)) == 1
    returned = made("옛 요청", -9, staff.me, {"stage": "COMPLETED", "drawing_status": "RETURNED"}, staff=staff)
    assert _rows([returned], staff.me, confirmed=False) == []
    assert len(_rows([returned], staff.me, confirmed=False, search=Order.id > 0)) == 1


#: 이름 → 문서에 더할 것. 비었거나 깨진 값도 옛것과 똑같이 다룬다.
PIECES: dict[str, dict[str, Any]] = {
    "상태 소문자": {"drawing_status": "returned"},
    "모르는 상태": {"drawing_status": "WHAT"},
    "옛 작업중": {"drawing_status": "IN_PROGRESS"},
    "마법사 빈 대기": {"drawing_wizard": {"pending": {}, "sheets": [{"id": "s"}]}},
    "마법사 그림": {"drawing_wizard": {"sheets": ["깨짐", {"objects": [1]}]}},
    "마법사 대기": {"drawing_wizard": WIZARD},
    "마법사 깨짐": {"drawing_wizard": "깨짐"},
    "담당 여럿": {"drawing_assignees": [{"name": " 홍길동 "}, "김철수", {"name": ""}, " ", 3]},
    "담당 깨짐": {"drawing_assignees": 3},
    "파일 없음": {"drawing_current_files": None},
    "파일 여럿": {"drawing_current_files": FILES + ["깨짐", {"filename": "a.pdf"}]},
    "고객 없음": {"parties": {"customer": None}},
    "사람 깨짐": {"parties": "깨짐"},
    "사람 없음": {"parties": None},
    "이력 없음": {"drawing_transfer_history": None},
    "이력 깨짐": {"drawing_transfer_history": ["깨짐"]},
    "이력 숫자": {"drawing_transfer_history": 3},
    "제품 없음": {"items": None},
    "주문 변경 표시": {"drawing": {"order_change_pending": True}},
    "공장 요청 둘": {"drawing_fix": {"requests": [{"state": "open"}, {"state": "done"}, {"state": "open", "checked": True}]}},
}


@pytest.mark.parametrize("name", PIECES)
def test_odd_documents(staff: Any, name: str) -> None:
    number = made(name, 4, staff.me, dict(PIECES[name]), staff=staff)
    for who in (staff.me, staff.sales, staff.admin):
        assert _rows([number], who)


@pytest.mark.parametrize("due_in", [None, -7, -1, 0, 1, 2, 3, 6, 7, 30])
@pytest.mark.parametrize("status", ["PENDING", "RETURNED", "TRANSFERRED", "CONFIRMED"])
def test_days_left(staff: Any, status: str, due_in: int | None) -> None:
    row = _rows([made("날짜", due_in, None, {"drawing_status": status}, staff=staff)], staff.me)[0]
    working = status in ("PENDING", "RETURNED")
    assert row["is_overdue"] is (due_in is not None and due_in < 0 and working)
    assert row["construction_d3"] is (due_in in (0, 1, 2, 3)) and row["due_today"] is (due_in == 0)


# ---- 누구 차례인지 ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("checked", [None, {}, {"checked": True}, {"checked": False}, "깨짐"])
@pytest.mark.parametrize("held", [True, False])
@pytest.mark.parametrize("status", ["PENDING", "RETURNED", "TRANSFERRED", "CONFIRMED"])
def test_buttons(staff: Any, status: str, held: bool, checked: Any) -> None:
    history = [sent(staff.me, 1), revision(staff.sales, 2, review_check=checked)]
    number = made("단추", 5, staff.me if held else None, {"drawing_status": status, "drawing_current_files": FILES,
                                                        "drawing_transfer_history": history}, staff=staff)
    labels = {name: _rows([number], getattr(staff, name))[0]["primary_action_label"] for name in ("me", "other", "sales", "admin")}
    assert labels["sales"] == ("고객컨펌 완료" if status == "TRANSFERRED" else "작업 열기")
    if held:
        done = isinstance(checked, dict) and bool(checked.get("checked"))
        assert labels["me"] == ("반영 체크" if status == "RETURNED" and not done else "도면 전달")
    assert _rows([number], staff.me)[0]["unread_count"] == (0 if checked == {"checked": True} else 1)


# ---- 최근 일 ---------------------------------------------------------------------------------------------
def _latest(sd: dict[str, Any], last: Any, history: list[Any], number: Any = 2) -> dict[str, Any]:
    asked = (sd, last, number, history, "메모", True)
    was, now = (_answer(lambda code=code: in_code(code, "_row_latest_fields")(*asked)) for code in (old, events))
    assert text(now) == text(was)
    return now


ACTIONS = ["TRANSFER", "REQUEST_REVISION", "REVISION_CANCELLED", "CANCEL_TRANSFER", "CONFIRM_RECEIPT", "ERP_ORDER_CHANGED", "REMOVE",
           "모르는 일", "", None]


@pytest.mark.parametrize("action", ACTIONS)
def test_latest_event(action: Any) -> None:
    for more in ({}, {"note": "글"}, {"note": None}, {"changes": CHANGES}, {"changes": [], "note": "글"},
                 {"changes": "깨짐", "note": "글"}, {"note": 3}):
        for when in ({}, {"at": text_at(1)}, {"at": "언젠가"}, {"transferred_at": text_at(9), "at": text_at(1)}):
            for sd in ({}, {"drawing_status": "TRANSFERRED"}):
                event = {"action": action, **more, **when}
                fields = _latest(sd, event, [event])
                assert bool(fields["latest_event_parts"]) is (action == "ERP_ORDER_CHANGED" and more.get("changes") == CHANGES)


def test_first_items_are_not_a_change_before_drawing_starts() -> None:
    """도면을 그리기 전에 처음 적은 제품은 바뀐 것으로 보이지 않는다."""
    event = {"action": "ERP_ORDER_CHANGED", "at": text_at(1), "changes": [
        {"label": "항목1 추가", "path": "items.0", "from": "", "to": "신발장"}, {"label": "색상", "from": "흰색", "to": "검정"}]}
    for started in ({}, {"drawing_status": "TRANSFERRED"}):
        fields = _latest(started, event, [event])
        assert ["신발장" in text(fields[name]) for name in ("latest_event_parts", "latest_event_note", "latest_event_note_full")] == (
            [bool(started)] * 3)


@pytest.mark.parametrize("last", [None, {}, "깨짐", 3])
def test_latest_event_without_history(last: Any) -> None:
    _latest({}, last, [])


def test_latest_transfer(staff: Any) -> None:
    whole, bare = sent(staff.me, 60), {"action": "TRANSFER"}
    lines = [_latest({}, {}, history, number)["latest_transfer_line"] for history, number in (
        ([bare, whole, "깨짐", {"action": "REMOVE"}], 2), ([whole], 0), ([whole, bare], 3), ([{**bare, "by_user_name": " 김철수 "}], None),
        ([{**bare, "by_user_name": 3}], 1),
        ([{**bare, "at": "언젠가"}], 1), ([], 1))]
    assert lines[0].startswith("2차 전달 · 03/08 ") and lines[0].endswith(" · 홍길동") and lines[1].startswith("전달 · ")
    assert lines[2:4] == ["3차 전달", "전달 · 김철수"] and lines[4] == "1차 전달 · 3" and lines[6] == ""


def test_latest_request(staff: Any) -> None:
    for number in (None, 3, "4", "글자", [], 2.7):
        for more in ({}, {"source": "customer"}, {"note": None}):
            history = [revision(staff.sales, 1), revision(staff.sales, 2, target_drawing_number=number, **more), "깨짐", sent(staff.me, 3)]
            for found in (history, history[2:], []):
                assert old._latest_request_info(found) == events.latest_request_info(found)
                assert old._unchecked_revision_request_count(found) == events.unchecked_revision_request_count(found)


# ---- 거르기 · 정렬 · 칸 숫자 -------------------------------------------------------------------------------
def _made_up_rows() -> list[dict[str, Any]]:
    """거르는 값마다 있음 · 없음 · 빠짐이 섞인 줄."""
    keys: dict[str, list[Any]] = {
        "include_for_mine": [True, False], "unread_count": [2, 0, 1], "due_today": [False, True], "is_overdue": [True, False, False],
        "construction_d3": [True, True, False], "pending_count": [None, 1, "2", 0], "assignee_text": ["Hong", None, "kim"],
        "search_hay": ["가나 다라", None, "다"], "in_production_tab": [True, False, False], "in_queue": [True, False, True, True],
        "handover_badge": ["", "waiting", "ready"], "bucket": ["WAITING", "RETURNED", None, "CONFIRMED", "TRANSFERRED"],
        "drawing_status": ["RETURNED", "PENDING", "TRANSFERRED", "CONFIRMED", "WAITING", "WHAT"], "no_assignee": [True, False, False],
        "construction_days": [3, None, -1, 0, 8], "sla_level": ["정상", "지연", "임박", None], "latest_event_at": ["2026-03-01", None, "-"],
        "my_todo": [False, True, False], "post_drawing_receipt": [False, False, True], "order_change_pending": [True, False, False, False],
        "prod_sort": [(0, 5.0, 0, "2026-03-01", 1), None, (2, 0.0, 1, "", 3)],
    }
    rows: list[dict[str, Any]] = [{"id": n, **{key: values[(n + step) % len(values)] for step, (key, values) in enumerate(keys.items())}}
                                  for n in range(1, 61)]
    return [*rows, {"id": 61}, {"id": 62, "bucket": "RETURNED"}]


NONE_ASKED = {"focus_order_id": None, "mine_only": False, "unread_only": False, "due_today_only": False, "overdue_only": False,
              "dday3_only": False, "pending_only": False, "assignee_filter": "", "q": "", "production_tab": False, "status_filter": ""}
ONE_ASKED: list[dict[str, Any]] = [
    {}, {"mine_only": True}, {"unread_only": True}, {"due_today_only": True}, {"overdue_only": True}, {"dday3_only": True},
    {"pending_only": True}, {"assignee_filter": "hon"}, {"q": "다"}, {"production_tab": True, "status_filter": "PRODUCTION"},
    {"status_filter": "RETURNED"}, {"status_filter": "WAITING"}, {"status_filter": "HANDOVER_WAIT"}, {"status_filter": "WHAT"},
    {"focus_order_id": 7}, {"focus_order_id": 999},
]


def test_filters_alone_and_in_pairs() -> None:
    sizes = []
    for first, second in itertools.combinations_with_replacement(ONE_ASKED, 2):
        asked = {**NONE_ASKED, **first, **second}
        was, now = ([row["id"] for row in in_code(code, "_filter_workbench_rows")(_made_up_rows(), **asked)] for code in (old, filters))
        assert now == was, asked
        if first is second:
            sizes.append(len(now))
    assert sizes[0] == 62 and all(0 < size < 62 for size in sizes[1:13]) and sizes[13:] == [0, 1, 0]


@pytest.mark.parametrize("sort_by", ["", *(sign + name for name in ("sla", "status", "updated_at", "unread", "id", "schedule", "모름")
                                           for sign in ("", "-"))])
def test_sorting(sort_by: str) -> None:
    for production in (True, False):
        found = []
        for code in (old, filters):
            rows = _made_up_rows()
            in_code(code, "_sort_workbench_rows")(rows, sort_by, production)
            found.append([row["id"] for row in rows])
        assert found[0] == found[1] and len(found[1]) == 62


def test_numbers_on_the_tabs() -> None:
    for blob in ({}, {"confirmed_count": "4"}, {"confirmed_count": None}):
        was, now = (in_code(code, "_workbench_stats")(_made_up_rows(), blob, 9) for code in (old, filters))
        assert text(now) == text(was) and now["PRODUCTION"] == 9
    assert all(now[name] for name in now if name != "CONFIRMED")


@pytest.mark.parametrize("flags", list(itertools.product((True, False), repeat=8)))
def test_in_queue(flags: tuple[bool, ...]) -> None:
    assert filters.workbench_row_in_queue(*flags) is old._workbench_row_in_queue(*flags)


@pytest.mark.parametrize("stage", ["DRAWING", "도면", "ON_HOLD", "PRODUCTION"])
def test_held_orders(staff: Any, stage: str) -> None:
    number = made("보류", 5, staff.me, {"stage": stage, "columns": {"status": "ON_HOLD"}}, staff=staff)
    assert _rows([number], staff.me, production={number})[0]["is_on_hold"] is (stage != "ON_HOLD")


def test_names_come_from_the_people_picked(staff: Any) -> None:
    """실측 담당을 계정으로 골라 두었으면 영업 담당 글자보다 그 사람 이름을 보인다."""
    number = made("실측 담당", 5, staff.me, {"assignments": {"sales_assignee_user_ids": [staff.other.id]}}, staff=staff)
    row = _rows([number], staff.me)[0]
    assert (row["measurement_assignee_text"], row["manager_name"]) == ("김철수", "이영희")


def test_filters_look_at_mine_and_at_empty_values() -> None:
    """짚은 주문도 '내 것만'이면 내 주문일 때만 보인다. 이름 · 검색 글이 빈 줄은 어떤 글자에도 걸리지 않는다."""
    lines = [{"id": 1, "include_for_mine": True, "handover_badge": "waiting"}, {"id": 2, "include_for_mine": False, "in_production_tab": 1}]
    found = []
    for asked in ({"focus_order_id": 1, "mine_only": True}, {"focus_order_id": 2, "mine_only": True}, {"assignee_filter": "x"}, {"q": "X"},
                  {"status_filter": "HANDOVER_WAIT"}):
        was, now = ([row["id"] for row in in_code(code, "_filter_workbench_rows")(lines, **{**NONE_ASKED, **asked})] for code in (old, filters))
        assert now == was, asked
        found.append(now)
    assert found == [[1], [], [], [], [1]]
    assert filters.is_in_tab(lines[1], True, "") is True and filters.is_in_tab(lines[0], False, "HANDOVER_WAIT") is True


def test_no_name_to_show(staff: Any) -> None:
    number = made("담당 없음", 5, None, {}, staff=staff)
    assert _rows([number], staff.me)[0]["measurement_assignee_text"] == "-"


def test_sent_as_drawing_waits_for_the_sales_owner(staff: Any) -> None:
    number = made("AS 전달", -30, staff.me, {
        "stage": "COMPLETED", "columns": {"as_axis_status": "OPEN"}, "as_drawing_status": "TRANSFERRED",
        "as_drawing": {"current_round_id": "a1", "rounds": [as_round("a1", "TRANSFERRED", staff.sales, 20)]}}, staff=staff)
    assert [_rows([number], who)[0]["my_todo"] for who in (staff.sales, staff.me)] == [True, False]


@pytest.mark.parametrize("status", ["returned", " TRANSFERRED ", "pending", "in_progress", None, 3, "WHAT"])
def test_tab_of_a_row(status: Any) -> None:
    for nobody, saved in itertools.product((True, False), repeat=2):
        row = {"drawing_status": status, "no_assignee": nobody, "has_saved_work": saved}
        bucket = filters.workbench_bucket(row)
        assert bucket == old._workbench_bucket(row)
        assert bucket == {"returned": "RETURNED", " TRANSFERRED ": "TRANSFERRED"}.get(str(status), bucket)
