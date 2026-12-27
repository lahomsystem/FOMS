"""도면 상세 화면이 옛것과 같은 값 · 같은 머리글 · 같은 SQL 로 그려지는지 견준다."""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from flask import g, session

import foms.web.drawing.workbench as old
from db import db_session
from models import Order, User
from tests.areas.drawing_detail.detail_world import full, made, make
from tests.areas.drawing_detail.moved_html import without_moved
from tests.areas.drawing_workbench.board_sides import Screen, text, with_sql
from tests.areas.drawing_workbench.list_world import made as listed_order
from tests.areas.drawing_workbench.list_world import scenes as listed_scenes

import foms.areas.drawing_detail.routes.detail_page as new  # isort: skip

SCENES = ("가득", "가득 · 수정 요청", "가득 · 확정", "도면 한 장", "요청이 더 나중", "바뀐 것을 모두 봄", "공장 요청", "공장과 영업 요청",
          "전달 기록이 없음", "다른 시트를 기다림", "시공 대기", "날이 갈림", "취소한 제품", "AS", "재시공", "아무것도 없음", "담당이 여럿",
          "번호가 글자", "파일 없는 전달", "다른 시트를 기다림 · RETURNED · PRODUCTION", "다른 시트를 기다림 · TRANSFERRED · PRODUCTION",
          "다른 시트를 기다림 · CONFIRMED · CONFIRM")
PEOPLE = ("me", "other", "sales", "maker", "admin", "stray", "outsider")
SHELL = {"X-FOMS-ERP-Shell": "1"}
#: 주소 뒤에 붙는 것. ``{number}`` 에는 주문 번호가 들어간다.
ASKS = ("", "tab=requests", "tab= REQUESTS ", "tab=compare", "tab=모르는탭", "target_no=1", "target_no=2", "target_no=9", "target_no=0", "target_no=-1",
        "target_no=글자", "drawing_key=orders/{number}/drawing/2신발장.pdf", "drawing_key=orders/{number}/drawing/1장롱.png&target_no=2",
        "drawing_key=없는도면", "drawing_key=없는도면&target_no=2", "drawing_key=drawing-4", "drawing_key= drawing-4 ", "event_id=없는기록", "fix=r1", "tab=requests&fix=r1",
        "tab=requests&fix=없음", "tab=requests&target_no=2")


@pytest.fixture
def screen(client: Any, monkeypatch: pytest.MonkeyPatch, fixed_now: None) -> Screen:
    """상세 화면의 옛 주소와 새 주소."""
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    monkeypatch.setenv("FOMS_PRODUCTION_DATE_SPLIT_ENABLED", "1")
    monkeypatch.setattr(Order, "__repr__", lambda row: f"<주문 {row.id}>")  # 물건마다 다른 자리 번호가 찍히지 않게
    sides = Screen(client, monkeypatch, "erp_drawing_workbench.erp_drawing_workbench_detail", (old, new))
    sides.draw = False
    sides.expected["page"] = without_moved
    return sides


def _open(screen: Screen, number: int, who: Any, ask: str = "", **more: Any) -> dict[str, Any]:
    """화면을 열어 견준 뒤, 템플릿에 넘긴 값을 풀어서 준다."""
    seen = screen.open(f"/erp/drawing-workbench/{number}?{ask.format(number=number)}", who, **more)
    return {name: json.loads(value) for name, value in seen["passed"].items()} if "passed" in seen else seen


@pytest.mark.parametrize("name", SCENES)
def test_every_scene_is_the_same_for_everyone(screen: Screen, staff: Any, name: str) -> None:
    number = made(staff, name)
    for who in PEOPLE:
        assert _open(screen, number, getattr(staff, who))["order"] == f"<주문 {number}>"


@pytest.mark.parametrize("name", ("담당 없음", "수정 요청", "공장 요청", "전달함", "최종 기다림", "넘길 준비", "협력사 희망", "협력사 확정", "AS",
                                  "생산", "생산 요청", "완료", "바뀐 주문"))
def test_every_listed_order_opens_the_same(screen: Screen, staff: Any, name: str) -> None:
    number = listed_order(name, *listed_scenes(staff)[name], staff=staff)
    for who in ("me", "sales", "admin"):
        _open(screen, number, getattr(staff, who))


@pytest.mark.parametrize("ask", ASKS)
def test_every_ask_is_the_same(screen: Screen, staff: Any, ask: str) -> None:
    for name in ("가득", "도면 한 장", "공장과 영업 요청", "요청이 더 나중", "취소한 제품", "번호가 글자"):
        _open(screen, made(staff, name), staff.me, ask)


def test_event_in_the_address_is_highlighted_the_same(screen: Screen, staff: Any) -> None:
    number = made(staff, "가득")
    keys = [row["event_key"] for row in _open(screen, number, staff.me)["history"]]
    assert len(keys) == 18
    for tab in ("", "&tab=requests"):
        for key in keys:
            shown = _open(screen, number, staff.me, f"event_id={key}{tab}")
            lit = [row["event_key"] for row in shown["history"] if row["is_highlight"]]
            assert _open(screen, number, staff.me, f"event_id= {key} {tab}")["history"] == shown["history"]
            assert key in lit and len(lit) == (2 if tab and "REQUEST_REVISION" not in key else 1)


def test_page_text_is_the_same(screen: Screen, staff: Any) -> None:
    screen.draw = True
    for name, who in (("가득", staff.me), ("가득 · 수정 요청", staff.sales), ("가득 · 확정", staff.admin), ("재시공", staff.me), ("AS", staff.admin)):
        number = made(staff, name)
        for headers, piece in ((None, False), (SHELL, True)):
            page = screen.open(f"/erp/drawing-workbench/{number}?foms_shell=fragment", who, headers=headers)
            assert page["status"] == 200 and "CLAUDE-TEST-상세" in page["page"]
            assert ("fragment" in page["template"]) is piece and ("<html" in page["page"]) is not piece
        tag = {**SHELL, "If-None-Match": ", ".join(screen.tags)}
        assert screen.open(f"/erp/drawing-workbench/{number}?foms_shell=fragment", who, headers=tag)["status"] == 304


def test_phone_page_is_the_same(screen: Screen, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    screen.draw = True
    for module in (old, new):
        monkeypatch.setattr(module, "resolve_shell_variant_cached", lambda user_id: "v2" if user_id == staff.me.id else "v1")
    number = made(staff, "가득")
    for ask in ("", "target_no=2"):
        assert _open(screen, number, staff.me, ask)["mobile_handoff_active"] is True
        assert _open(screen, number, staff.admin, ask)["mobile_handoff_active"] is False


def test_missing_orders_go_back_to_the_list_the_same(screen: Screen, staff: Any) -> None:
    gone = make(full(staff), staff.me, columns={"is_erp_order": False})
    erased = listed_order("지운 주문", 5, staff.me, {"deleted": True}, staff=staff)
    for number in (gone, erased, 999999):
        seen = _open(screen, number, staff.me)
        assert (seen["status"], seen["where"]) == (302, "/erp/drawing-workbench")
    told = []
    for code in (old, new):
        with screen.client.session_transaction() as kept:
            kept.pop("_flashes", None)
        screen._once(code, "/erp/drawing-workbench/999999", None)
        with screen.client.session_transaction() as kept:
            told.append(kept.pop("_flashes"))
    assert told == [[("warning", "주문을 찾을 수 없습니다.")]] * 2


def test_page_without_a_viewer_is_the_same(screen: Screen, staff: Any) -> None:
    """로그인 문 안쪽에서 보는 사람이 비어 있어도 같은 값을 만든다."""
    number, seen = made(staff, "가득"), []
    for code in (old, new):
        passed: dict[str, Any] = {}
        screen.patch.setattr(code, "render_template", lambda name, **given: passed.update(given) or name)
        db_session.remove()
        with screen.client.application.test_request_context("/"):
            g.current_user = None
            seen.append(with_sql(lambda: code.erp_drawing_workbench_detail.__wrapped__(order_id=number).status_code))
            seen[-1] += ({name: text(value) for name, value in passed.items()},)
    db_session.remove()
    assert seen[0] == seen[1] and seen[0][2]["my_id"] == "0"


def _stopped(screen: Screen, code: Any, number: int, who: Any, ask: str) -> tuple[Any, Any]:
    """화면을 만들다 멈춘 까닭과 그때까지 나간 SQL. 멈추지 않으면 까닭이 None 이다."""
    def view() -> Any:
        try:
            code.erp_drawing_workbench_detail(order_id=number)
        except Exception as stop:  # noqa: BLE001 — 멈추는 까닭까지 같아야 한다
            return type(stop).__name__, str(stop)
        return None

    screen.patch.setattr(code, "render_template", lambda name, **_passed: name)
    db_session.remove()
    with screen.client.application.test_request_context(f"/?{ask}"):
        session["user_id"], g.current_user = who.id, db_session.get(User, who.id)
        seen = with_sql(view)
    db_session.remove()
    return seen


def _same_even_if_broken(screen: Screen, number: int, who: Any, ask: str = "") -> Any:
    """멈추면 같은 까닭으로 멈추고, 안 멈추면 같은 화면이 나오는지 본다. 멈춘 까닭을 준다."""
    was, now = (_stopped(screen, code, number, who, ask) for code in (old, new))
    assert now == was
    if was[0] is None:
        _open(screen, number, who, ask)
    return was[0]


@pytest.mark.parametrize(("broken", "stops"), [
    ({"parties": "글자"}, True), ({"items": "글자"}, False), ({"drawing_current_files": "글자"}, False),
    ({"drawing_transfer_history": {"action": "TRANSFER"}}, False), ({"drawing_transfer_history": [{"action": 3}]}, True),
    ({"drawing_transfer_history": [{"action": "REQUEST_REVISION", "target_drawing_number": "글자"}]}, True),
    ({"drawing_transfer_history": [{"action": "REQUEST_REVISION", "by_user_id": "²"}]}, True),
    ({"drawing_transfer_history": [{"action": "TRANSFER", "files": "글자", "by_user_id": "글자"}]}, False),
    ({"drawing_current_files": None, "drawing_transfer_history": None}, False), ({"assignments": "글자"}, True), ({"drawing": "글자"}, False)])
def test_broken_documents_answer_the_same(screen: Screen, staff: Any, broken: dict[str, Any], stops: bool) -> None:
    number = make(lambda _number: broken, staff.me)
    seen = [_same_even_if_broken(screen, number, staff.me, ask) for ask in ("", "target_no=1")]
    assert any(seen) is stops


def test_document_that_is_not_a_dict_opens_the_same(screen: Screen, staff: Any) -> None:
    number = make(lambda _number: {}, staff.me)
    seen = []
    for document in (None, [], '{"drawing_status": "CONFIRMED"}'):
        db_session.get(Order, number).structured_data = document
        db_session.commit()
        seen.append(_same_even_if_broken(screen, number, staff.admin))
    assert seen[:2] == [None, None] and seen[2][0] == "AttributeError"


def test_looking_changes_nothing(screen: Screen, staff: Any) -> None:
    number = made(staff, "가득")
    before = json.dumps(db_session.get(Order, number).structured_data, ensure_ascii=False)
    seen = screen.open(f"/erp/drawing-workbench/{number}?tab=requests", staff.me)
    assert all(re.match(r"\s*(SELECT|WITH)", sql) for sql, _values in seen["sql"])
    assert json.dumps(db_session.get(Order, number).structured_data, ensure_ascii=False) == before


def test_what_each_person_sees(screen: Screen, staff: Any) -> None:
    number = made(staff, "가득")
    mine, sales = _open(screen, number, staff.me), _open(screen, number, staff.sales)
    assert (mine["unread_count"], mine["unread_total"], mine["order_change_pending"]) == (3, 3, True)
    assert [row["no"] for row in mine["mobile_handoff_files"]] == [1, 2, 3, 4, 5]
    assert mine["assignee_text"] == "홍길동" and mine["can_cancel_transfer"] and not mine["can_request_revision"]
    assert len(mine["common_measure_photos"]) == 3 and mine["sheet_factory"]["by_sheet"] == {"s-2": 2}
    assert sum(bool(row.get("is_ack_target")) for row in mine["order_change_events"]) == 1
    assert [row["source_tag"] for row in mine["revision_requests"] if row["source_tag"]] == ["고객 요청 · 1차 · 카톡 답장"]
    assert sales["order_change_events"] == [] and not sales["can_ack_order_change"]
    assert all(row.get("action") != "ERP_ORDER_CHANGED" for row in sales["mobile_handoff_thread"])
    assert _open(screen, made(staff, "공장 요청"), staff.me)["unread_total"] == 1
    assert _open(screen, made(staff, "다른 시트를 기다림"), staff.me)["transfer_default_append"] is True
    assert _open(screen, made(staff, "날이 갈림"), staff.me)["item_link"]["items"]
    assert _open(screen, made(staff, "재시공"), staff.me)["remake"]["received"] is True
    assert _open(screen, made(staff, "AS"), staff.me)["as_drawing"]["show"] is True
    assert _open(screen, made(staff, "담당이 여럿"), staff.me)["assignee_text"] == "홍길동, 김철수"
    assert _open(screen, made(staff, "시공 대기"), staff.me)["fix_progress"]["made"] is True
