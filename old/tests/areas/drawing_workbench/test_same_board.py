"""PC 첫 화면의 날짜 판과 재시공 칩 · 카드, 생산 넘김 배지가 옛것과 같은 값 · 같은 SQL 을 내는지 견준다."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

import foms.web.drawing.workbench as old_page
import foms.web.drawing.workbench_board as old
import foms.web.drawing.workbench_handover_badge as old_badge
from db import db_session
from models import Order, User
from tests.areas.drawing_workbench.board_sides import Screen, attach, changed_order, same
from tests.areas.drawing_workbench.drawer_world import TODAY, person, text_at
from tests.areas.drawing_workbench.list_world import FILES, made, make, make_all, sent

import foms.areas.drawing_workbench.routes.list_page as new_page  # isort: skip
import foms.areas.drawing_workbench.service.board as new  # isort: skip
import foms.areas.drawing_workbench.service.handover_badge as new_badge  # isort: skip

URL = "/erp/drawing-workbench"
URLS = {"detail": "/d/{id}", "production": "/p", "list": "/l"}


@pytest.fixture
def board(client: Any, monkeypatch: pytest.MonkeyPatch, fixed_now: None) -> Screen:
    """날짜 판을 켠 목록의 옛 주소와 새 주소."""
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_ENABLED", "1")
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_COHORT", "all")
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    screen = Screen(client, monkeypatch, "erp_drawing_workbench.erp_drawing_workbench_dashboard", (old_page, new_page))
    screen.draw = False
    return screen


def _open(board: Screen, who: Any, ask: str = "") -> Any:
    """템플릿에 넘긴 날짜 판. 줄과 머리 값은 풀어서 준다."""
    found = json.loads(board.open(f"{URL}?{ask}", who)["passed"]["board_b4"])
    if found:
        found.update(rows=json.loads(found.pop("rows_json")), meta=json.loads(found.pop("meta_json")))
    return found


# ---- 날짜 판 ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("who", ["me", "sales", "admin", "maker", "measure"])
def test_board_for_every_viewer(board: Screen, staff: Any, who: str) -> None:
    names = make_all(staff)
    staff.measure = person("김철수", "MEASURE")
    found = _open(board, getattr(staff, who))
    states = {names[row["id"]]: row["st"] for row in found["rows"]}
    assert len(states) == len(found["rows"])
    assert (states["최종 기다림"], states["넘길 준비"], states["생산"], states["생산 요청"]) == ("FINAL_WAIT", "READY", "PRODUCTION", "PRODUCTION")
    assert "완료" not in states and "확정" not in states
    assert found["meta"]["role"] == {"me": "DRAWING", "sales": "SALES", "admin": "ADMIN", "maker": "OTHER", "measure": "SALES"}[who]
    assert found["meta"]["can_assign"] is (who in ("me", "admin")) and found["meta"]["today"] == TODAY.isoformat()
    mine = {names[row["id"]] for row in found["rows"] if row["mine"]}
    assert ("내 작업" in mine, "전달함" in mine) == {"me": (True, True), "sales": (True, True)}.get(who, (False, False))
    assert {names[row["id"]] for row in found["rows"] if row.get("act")} == (
        {"최종 기다림", "넘길 준비"} if who in ("me", "admin") else set())


def test_an_order_stands_in_one_place(board: Screen, staff: Any) -> None:
    """생산 단계에서 다시 보낸 도면은 큐의 줄로만 보인다."""
    number = made("다시 보냄", 9, staff.me, {"stage": "PRODUCTION", "drawing_status": "TRANSFERRED", "drawing_current_files": FILES,
                                         "drawing_transfer_history": [sent(staff.me, 1)]}, staff=staff)
    far = made("먼 생산", 200, staff.me, {"stage": "PRODUCTION", "drawing_status": "CONFIRMED"}, staff=staff)
    rows = _open(board, staff.me)["rows"]
    assert [(row["id"], row["st"]) for row in rows] == [(number, "TRANSFERRED")] and far != number


@pytest.mark.parametrize("ask", ["status=RETURNED", "q=가", "search=가", "page=1", "sort=id", "focus_order=1", "unread=1", "due_today=1",
                                 "overdue=1", "dday3=1", "pending=1", "include_confirmed=1", "assignee=가"])
def test_no_board_when_the_list_is_shaped(board: Screen, staff: Any, ask: str) -> None:
    make(staff, "내 작업")
    assert _open(board, staff.me, ask) is None


@pytest.mark.parametrize("ask", ["list=1", "mine=1", "status=", "page= ", "view=1"])
def test_board_stays(board: Screen, staff: Any, ask: str) -> None:
    make(staff, "내 작업")
    assert len(_open(board, staff.me, ask)["rows"]) == 1


@pytest.mark.parametrize("same_as_pc", [True, False])
@pytest.mark.parametrize(("pointer", "width"), [("fine", "narrow"), ("coarse", "narrow"), ("coarse", "wide")])
def test_board_by_screen(board: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, pointer: str, width: str, same_as_pc: bool) -> None:
    """휴대폰에는 없다. 태블릿 가로는 PC 화면을 쓰는 사람에게만 보인다."""
    make(staff, "내 작업")
    monkeypatch.setenv("FOMS_DRAWING_TABLET_PC", "1" if same_as_pc else "")
    board.client.set_cookie("foms_ptr", pointer, domain="localhost")
    board.client.set_cookie("foms_vw", width, domain="localhost")
    shown = [bool(_open(board, who)) for who in (staff.me, staff.sales)]
    assert shown == {"fine": [True, True], "coarse": [width == "wide" and same_as_pc, False]}[pointer]


def test_no_board_when_switched_off(board: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_ENABLED", "")
    assert _open(board, staff.me) is None


def test_values_the_board_is_made_from() -> None:
    """줄 · 주문 · 생산 줄을 바로 넣어, 겹치는 번호와 빠진 주문까지 견준다."""
    base = {"customer_name": "가", "manager_name": "-", "assignee_text": "미지정", "bucket": "WAITING"}
    rows = [{**base, "id": 1}, {**base, "id": "2", "in_queue": None}, {**base, "id": 3, "in_queue": False}, {**base, "id": 4, "bucket": "CONFIRMED"},
            {**base, "id": 5, "as_round_no": 2, "bucket": "RETURNED"}, {**base, "id": 6, "as_round_no": 1, "bucket": "CONFIRMED"}]
    orders = [SimpleNamespace(id=n, structured_data={"schedule": {"construction": {"date": "2026-03-20"}}}, is_regional=False,
                              shipping_scheduled_date=None, partner_org_id=None, erp_stage_code="DRAWING") for n in (1, 3, 4, 5)]
    made_of = {"sd": {"schedule": {"construction": {"date": "2026-03-20"}}}, "stage": "PRODUCTION", "stage_updated_at": text_at(1),
               "parties": {"customer": {"name": "나"}}, "drawing_assignees": [{"name": "홍길동"}, "김철수", 3]}
    passed = [{**made_of, "id": n} for n in (1, 7, 7, 8)] + [{**made_of, "id": 9, "sd": None}, {**made_of, "id": 10, "stage": "CONSTRUCTION"}]
    for user in (None, SimpleNamespace(id=1, name="홍길동", role="STAFF", team="DRAWING"), SimpleNamespace(id=1, name=None, role="ADMIN", team=None)):
        asked = {"user": user, "today": TODAY, "production_count": 3, "urls": URLS}
        for more in ({}, {"production_rows": passed}):
            was, now = (code.build_board_b4(iter(rows), iter(orders), **asked, **more) for code in (old, new))
            assert now == was
    shown = json.loads(now["rows_json"])
    assert [row["id"] for row in shown] == [1, 2, 5, 7, 8, 10] and shown[0]["url"] == "/d/1"


# ---- 재시공 ----------------------------------------------------------------------------------------------
def _remake(status: str = "RECEIVED", **more: Any) -> dict[str, Any]:
    cycle = {"cycle_id": "c1", "no": 2, "status": status, "reason": "make", "opened_at": text_at(1), "opened_by": "홍길동", **more}
    return {"remake": {"current_cycle_id": "c1", "cycles": [cycle]}}


@pytest.mark.parametrize("on", ["1", ""])
def test_remake_chip(board: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch, on: str) -> None:
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", on)
    assert _open(board, staff.me)["remake"] is None
    first, second, _other = (changed_order(columns={"remake_status": status, "customer_name": name}) for status, name in (
        ("RECEIVED", " CLAUDE-TEST-가 "), ("RECEIVED", ""), ("DRAWING_FIX", "CLAUDE-TEST-나")))
    chip = _open(board, staff.me)["remake"]
    assert chip == ({"count": 2, "href": f"{URL}/{first}", "items": [
        {"id": first, "customer": "CLAUDE-TEST-가", "href": f"{URL}/{first}"}, {"id": second, "customer": "", "href": f"{URL}/{second}"}]}
        if on else None)
    assert new.remake_chip(None, "/{id}") is old.remake_chip(None, "/{id}") is None


def _card(number: int, who: Any) -> Any:
    def run(code: Any) -> Any:
        row = db_session.get(Order, number)
        return code.remake_card_view(db_session, row, row.structured_data, db_session.get(User, who.id))
    return same(lambda: run(old), lambda: run(new))[0]


@pytest.mark.parametrize("reason", ["make", "drawing", "measure", "unknown", "모름", None])
def test_remake_card(board: Screen, staff: Any, reason: str | None) -> None:
    number, stranger = changed_order(stage="PRODUCTION"), changed_order()
    photos = [attach(number, "a.png"), attach(number, "b.png", filename=""), attach(number, ""), attach(stranger, "c.png")]
    items = [{"name": "문짝", "spec": "600 x 400"}, {"name": "상판"}, {}, "깨짐"]
    row = db_session.get(Order, number)
    row.structured_data = {**row.structured_data, "drawing_current_files": FILES, **_remake(
        reason=reason, photo_ids=[str(photos[1]), *photos, "글자", 999], items=items, note="글", rest_installed=False,
        first_installers={"workers": ["김철수", " ", None, "이영희"]})}
    db_session.commit()
    card = _card(number, staff.me)
    assert [photo["url"].rsplit("/", 1)[-1] for photo in card["photos"]] == ["b.png", "a.png", "b.png"]
    assert card["items_text"].startswith("문짝 (600 × 400), 상판") and card["installer"] == "김철수, 이영희"
    assert card["sheet_count"] == 2 and card["rest_text"] == "설치 못 함"
    assert _card(number, staff.sales)["can_decide"] is not card["can_decide"]


def test_remake_card_only_on_the_drawing_team_turn(board: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    shown = {status: _card(changed_order(**_remake(status)), staff.me) for status in ("RECEIVED", "DRAWING_FIX", "MAKING", "DONE")}
    assert [status for status, card in shown.items() if card] == ["RECEIVED", "DRAWING_FIX"]
    assert shown["RECEIVED"]["received"] and not shown["DRAWING_FIX"]["received"] and shown["RECEIVED"]["photos"] == []
    assert _card(changed_order(), staff.me) is None
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "")
    assert _card(changed_order(**_remake()), staff.me) is None


# ---- 생산 넘김 배지 ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("partner", [None, 3])
@pytest.mark.parametrize("stage", ["CONFIRM", "고객컨펌", "DRAWING", "PRODUCTION", None])
@pytest.mark.parametrize("status", ["CONFIRMED", "TRANSFERRED"])
def test_handover_badge(staff: Any, status: str, stage: str | None, partner: int | None) -> None:
    order = SimpleNamespace(partner_org_id=partner, structured_data={})
    for final, wanted in ((True, "ready"), (False, "waiting")):
        sd = {"drawing_status": status, "drawing_current_files": FILES, "drawing_transfer_history": [sent(staff.me, 1, final_upload=final)]}
        was, now = (code.handover_badge_fields(order, sd, stage) for code in (old_badge, new_badge))
        assert now == was
        shows = status == "CONFIRMED" and partner is None and new_badge.is_confirm_stage(stage)
        assert now["handover_badge"] == (wanted if shows else "")


def test_board_values_given_as_other_kinds() -> None:
    """이름이 글자가 아니거나 숫자가 비어도, 번호가 글자인 줄도 같은 값을 만든다."""
    order = SimpleNamespace(id="1", structured_data={"schedule": {"construction": {"date": "2026-03-20"}}}, is_regional=False,
                            shipping_scheduled_date=None, partner_org_id=None, erp_stage_code="DRAWING")
    row = {"id": "1", "customer_name": "가", "manager_name": "-", "assignee_text": "미지정", "bucket": "WAITING"}
    passed = {"id": "7", "sd": order.structured_data, "stage": "PRODUCTION", "stage_updated_at": text_at(1), "parties": {}, "drawing_assignees": []}
    metas = []
    for name, count in ((7, None), (None, "3"), ("홍길동", 2.0)):
        user = SimpleNamespace(id=1, role="STAFF", team="DRAWING", **({} if name is None else {"name": name}))
        was, now = (code.build_board_b4([row], [order], user=user, today=TODAY, production_count=count, urls=URLS,
                                         production_rows=[passed, {**passed, "id": "1"}])
                    for code in (old, new))
        assert now == was
        metas.append(json.loads(now["meta_json"]))
    assert [item["id"] for item in json.loads(now["rows_json"])] == [1, 7]
    assert [(meta["me"], meta["production_count"]) for meta in metas] == [("7", 0), ("", 3), ("홍길동", 2)]
