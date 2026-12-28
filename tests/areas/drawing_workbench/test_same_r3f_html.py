"""휴대폰 목록 · 태블릿 카드 모음 · 태블릿 옆 창의 새 템플릿이 옛것과 글자까지 같은 HTML 을 그리는지 견준다."""

from __future__ import annotations

import re
from typing import Any

import pytest
from bs4 import BeautifulSoup
from flask import render_template

import foms.web.drawing.tablet_sheet as old_sheet
from db import db_session
from models import User
from tests.areas.drawing_workbench.board_sides import Screen, changed_order
from tests.areas.drawing_workbench.list_world import WIZARD, make_all
from tests.support.session_login import login_user

import foms.areas.drawing_workbench.routes.list_page as list_page  # isort: skip
import foms.areas.drawing_workbench.routes.tablet_sheet as new_sheet  # isort: skip

URL = "/erp/drawing-workbench"
#: 일부러 바꾼 것은 싣는 파일과 담당자 단추의 누름뿐이다.
_FILES = re.compile(r'<link rel="stylesheet"[^>]*>|<script [^>]*src=[^>]*></script>')
_OLD_PRESS = re.compile(r'onclick="event\.preventDefault\(\); event\.stopPropagation\(\); openSingleAssignModal\((\d+)\)"')
STATS = {"total": 41, "WAITING": 3, "IN_PROGRESS": 5, "RETURNED": 7, "TRANSFERRED": 11, "HANDOVER_WAIT": 13, "PRODUCTION": 17,
         "overdue": 19, "unread": 23, "d3": 29, "pending_transfer": 31}
PAGES = {"한 쪽뿐": {"page": 1, "per_page": 50, "total_pages": 1, "total_count": 19, "has_next": False},
         "가운데 쪽": {"page": 2, "per_page": 10, "total_pages": 9, "total_count": 85, "has_next": True},
         "마지막 쪽": {"page": 3, "per_page": 10, "total_pages": 3, "total_count": 25, "has_next": False}}


def _drawn(app: Any, name: str, query: str = "", **values: Any) -> str:
    """새 템플릿이 그린 HTML. 옛 템플릿이 그린 것과 글자까지 같은지 본다."""
    with app.test_request_context(f"{URL}{query}"):
        was = render_template(f"drawing/partials/{name}.html", **values)
        now = render_template(f"drawing_workbench/{name}.html", **values)
    same = _OLD_PRESS.sub(r'data-dw-assign-order="\1"', was)
    assert _FILES.sub("<파일>", now) == _FILES.sub("<파일>", same)
    assert "onclick" not in now and "style=" not in now
    return now


@pytest.fixture
def rows(client: Any, staff: Any, fixed_now: None, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """목록 화면이 템플릿에 넘기는 줄. 있을 수 있는 주문이 모두 들어 있다."""
    names = make_all(staff)
    given: dict[str, Any] = {}

    def keep(_name: str, **values: Any) -> str:
        given.update(values)
        return ""

    monkeypatch.setattr(list_page, "render_template", keep)
    monkeypatch.setitem(client.application.view_functions, "erp_drawing_workbench.erp_drawing_workbench_dashboard",
                        list_page.erp_drawing_workbench_dashboard)
    login_user(client, db_session.get(User, staff.me.id))
    shown: list[dict[str, Any]] = []
    for query in ("?include_confirmed=1", "?status=PRODUCTION"):
        client.get(URL + query)
        shown += given["rows"]
    assert {row["id"] for row in shown} == set(names)
    return shown


# ---- 휴대폰 ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("edits", [True, False])
def test_phone_queue(app: Any, rows: list[dict[str, Any]], page: str, edits: bool) -> None:
    html = _drawn(app, "workbench_mobile_queue", "?q=가&page=2", rows=rows, pagination=PAGES[page], can_edit_erp=edits)
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select(".foms-drawing-queue-card")
    assert [card["data-order-id"] for card in cards] == [str(row["id"]) for row in rows]
    assert [button["data-dw-assign-order"] for button in soup.select(".foms-drawing-queue-card__assignee")] == [
        str(row["id"]) for row in rows]
    assert len(soup.select(".foms-drawing-queue-card__erp-edit")) == (len(rows) if edits else 0)
    assert soup.select(".dw-handover-badge.is-ready") and soup.select(".dw-handover-badge.is-waiting")


@pytest.mark.parametrize("mine", [[], [True], [False], [True, True, False], [False, True, False]])
def test_phone_queue_headings(app: Any, rows: list[dict[str, Any]], mine: list[bool]) -> None:
    """내 차례와 상대 차례가 갈리는 자리의 머리글. 줄이 없으면 빈 글을 보인다."""
    picked = [{**row, "my_todo": todo} for row, todo in zip(rows, mine, strict=False)]
    html = _drawn(app, "workbench_mobile_queue", rows=picked, pagination=PAGES["한 쪽뿐"])
    assert ("지금 바로 처리할 도면 작업이 없습니다." in html) is (not mine)
    _drawn(app, "workbench_mobile_queue_chunk", rows=picked, pagination=PAGES["가운데 쪽"])


@pytest.mark.parametrize("change", [
    {}, {"thumbnail_url": "/작은.png"}, {"is_self_measurement": True}, {"turn_tone": "done"}, {"is_on_hold": True}, {"round_text": "3차"},
    {"transfer_round": 2}, {"latest_request_is_customer": True, "latest_request_note": "<b>'고쳐' \"주세요\"</b>"}, {"target_no": 2},
    {"order_change_pending": True}, {"sla_level": "지연"}, {"sla_level": "임박"}, {"unread_count": 4}, {"construction_date": " 3/1, ,3/2"},
    {"primary_action_query": "?tab=files"}, {"latest_transfer_line": "1차 전달", "manager_name": "이영희"}])
def test_one_card(app: Any, change: dict[str, Any]) -> None:
    """값이 거의 없는 줄에 하나씩만 더해 갈래마다 견준다."""
    row = {"id": 7, "customer_name": "CLAUDE-TEST-<손님>", "file_count": 0, "unread_count": 0, "turn_tone": "mine", "turn_label": "내 차례",
           "construction_days": None, "drawing_files": [], **change}
    _drawn(app, "workbench_mobile_queue_card", r=row)
    if not change.get("thumbnail_url"):
        _gallery(app, [row])


@pytest.mark.parametrize("filters", [
    {}, {"q": "가&나"}, {"unread": "1"}, {"due_today": "1"}, {"mine": "1", "assignee": "김철수"}, {"unread": "0"},
    *({"status": status} for status in ("WAITING", "IN_PROGRESS", "RETURNED", "TRANSFERRED", "CONFIRMED", "HANDOVER_WAIT", "PRODUCTION")),
    {"status": "RETURNED", "q": "수정", "unread": "1", "due_today": "1"}])
def test_phone_controls(app: Any, filters: dict[str, str]) -> None:
    html = _drawn(app, "drawing_mobile_controls", filters=filters, stats=STATS)
    assert len(BeautifulSoup(html, "html.parser").select(".foms-chip")) == 9 and "erp-drawing-mobile-filter-drawer" in html
    _drawn(app, "drawing_mobile_controls", filters=filters, stats={"total": 1})


# ---- 태블릿 ------------------------------------------------------------------------------------------------
def _gallery(app: Any, rows: list[dict[str, Any]], query: str = "", **values: Any) -> str:
    return _drawn(app, "tablet_gallery_body", query,
                  **{"rows": rows, "filters": {}, "stats": STATS, "pagination": PAGES["한 쪽뿐"], "sort_by": "", **values})


@pytest.mark.parametrize("page", PAGES)
def test_tablet_gallery(app: Any, rows: list[dict[str, Any]], page: str) -> None:
    html = _gallery(app, rows, "?q=가&page=2&sort=-id", pagination=PAGES[page])
    soup = BeautifulSoup(html, "html.parser")
    assert len(soup.select("a[data-foms-sheet-url]")) == len(rows)
    assert len(soup.select(".foms-drawing-gallery-card--more")) == (1 if page == "가운데 쪽" else 0)


@pytest.mark.parametrize("values", [
    {"sort_by": "schedule"}, {"sort_by": "status"}, {"sort_by": "updated_at"}, {"sort_by": "unread"}, {"sort_by": None}, {"pagination": None},
    {"filters": {"status": "RETURNED", "mine": "1", "dday3": "1", "pending": "1", "q": "가&나"}}])
def test_tablet_gallery_filters(app: Any, values: dict[str, Any]) -> None:
    assert "조건에 맞는 도면 작업 건이 없습니다." in _gallery(app, [], **values)


@pytest.mark.parametrize("days", [None, -3, 0, 1, 2])
@pytest.mark.parametrize("files", [[], [{"view_url": "/원본.png", "mid_url": ""}], [{"view_url": "/원본'.png", "mid_url": "/중간.png"}]])
def test_tablet_card(app: Any, days: int | None, files: list[dict[str, str]]) -> None:
    row = {"id": 7, "customer_name": "CLAUDE-TEST-손님", "file_count": 1, "construction_days": days, "drawing_files": files,
           "thumbnail_url": "/작은.png", "drawing_status": "RETURNED" if files else "CONFIRMED", "pending_count": len(files),
           "can_confirm_receipt_perm": bool(files), "can_request_revision": not files, "my_todo": not files, "product_summary": "붙박이장"}
    _gallery(app, [row, {**row, "drawing_status": "WAITING", "construction_d3": True, "sla_level": "지연" if files else ""}])


def test_tablet_gallery_files(app: Any) -> None:
    """싣는 파일과 차례. 보내기 창을 만드는 것이 카드 모음보다 먼저 돌아야 한다."""
    tags = [re.sub(r'(dist/[\w-]+)[^"]*?(\.\w+)[^"]*"', r'\1\2"', tag) for tag in _FILES.findall(_gallery(app, []))]
    assert ["type=\"module\"" in tag for tag in tags] == [False, True, True, True, True]
    assert [re.search(r"dist/([\w.-]+)", tag)[1] for tag in tags] == [
        "drawing-base-workbench-fix.css", "drawing-base-fix-send.js", "drawing-base-pen-final.js",
        "drawing-workbench-tablet-gallery.js", "drawing-workbench-tablet-review.js"]


SHEET = {"sheet_not_found": False, "order_id": 7, "customer_name": "CLAUDE-TEST-손님", "sheet_count": 0, "timeline": [], "sheet_strip": [],
         "autofill": {"construction_date": "-", "spec_w300": "-", "logo": "-"}, "wizard_url": "/마법사", "detail_url": "/상세"}


@pytest.mark.parametrize("values", [
    {}, {"sheet_not_found": True}, {"show_transfer_assignee_only_hint": True}, {"can_transfer": True}, {"can_transfer": True, "has_pending": True},
    {"can_transfer": True, "has_pending": True, "transfer_replaced_count": 2, "construction_md": "3/1"},
    {"can_transfer": True, "transfer_block_reason": "까닭", "transfer_replaced_count": 2},
    {"can_transfer": True, "has_pending": True, "fix": {"changed_line": "바뀐 도면", "sheet_ids": ["s-1", "s-2"], "mode": "add"}},
    {"can_transfer": True, "fix": {"changed_line": "", "sheet_ids": [], "mode": ""}},
    {"sheet_strip": [{"sheet_name": "거실", "thumb_url": "/작은", "view_url": "/큰", "at": "3/1"}, {"sheet_name": "안방"}],
     "timeline": [{"kind": "autosave", "label": "자동 저장", "sheet_name": "거실", "at": "3/1", "by": "홍길동"}, {"kind": "snapshot"}]}])
def test_tablet_sheet(app: Any, values: dict[str, Any]) -> None:
    _drawn(app, "tablet_sheet_body", **{**SHEET, **values})


@pytest.mark.parametrize("found", [True, False])
def test_sheet_address_draws_the_new_template(client: Any, staff: Any, monkeypatch: pytest.MonkeyPatch, found: bool) -> None:
    screen = Screen(client, monkeypatch, "erp_drawing_workbench.erp_drawing_workbench_tablet_sheet", (old_sheet, new_sheet))
    number = changed_order(5, staff.me, drawing_wizard=WIZARD) if found else 987654
    page = screen.open(f"{URL}/tablet-sheet/{number}", staff.me)["page"]
    assert screen.drawn == "drawing_workbench/tablet_sheet_body.html" and ("찾을 수 없습니다" in page) is (not found)
