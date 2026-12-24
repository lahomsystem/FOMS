"""도면팀 받은 요청 서랍 — AS 칸(설계서 2026-12-24-as-request-drawer-flow §2, 시안 ①).

A. 줄 만들기 — 차수마다 자기 상태 · 고쳐 달라면 다시 미완료 · 알림 합치기 · 짝 없는 옛 알림 · 취소 · AS 방문일.
B. AS 칸에 남는 기간 — 보낸 지 7일 경계 · [확인] 뒤 '끝남' · 확인한 뒤 다시 보내면 다시 보임 · 안 끝난 AS 는 [확인] 거절(409).
C. 화면(node) — 긴급 → AS → 시공일 지남 → 시공일별, 방문일 가까운 순, 완료는 맨 아래, '끝남' 칩, 0건이면 칸 없음.
"""
from __future__ import annotations

import datetime

import pytest
from sqlalchemy import event

from db import db_session
from foms.services.datetime_kst import get_today_kst, md_hm, now_utc_naive
from models import NotificationUserState, Order
from tests.domains.test_drawing_request_drawer_api import (  # noqa: F401 — on · people 은 픽스처
    _at, _by_id, _factory_req, _get, _note, _set_sd, on, people)
from tests.domains.test_drawing_request_drawer_dismiss import _dismiss
from tests.domains.test_drawing_request_drawer_screen import JS, ROOT, TODAY, _it, needs_node
from tests.support.drawing_fix_transfer_seed import make_order
from tests.support.js_source_helpers import node_eval

REQ, REV = "AS_DRAWING_REQUEST", "AS_DRAWING_REVISION"
DAY = 86400


def _iso(sec: float) -> str:
    """차수 이력에 실제로 적히는 꼴(UTC naive ISO)."""
    return _at(sec).isoformat()


def _act(action: str, sec: float, by, **extra) -> dict:
    return {"action": action, "at": _iso(sec), "by": by.id, "by_name": by.name, "note": "", **extra}


def _sent(sec: float, by, count: int = 1) -> dict:
    return _act("TRANSFER", sec, by, files=[{"key": f"k{sec}-{i}", "filename": "as.png"} for i in range(count)])


def _round(rid: str, status: str, by, sec: float, *acts: dict, memo: str = "문짝 다시", **extra) -> dict:
    return {"round_id": rid, "status": status, "opened_at": _iso(sec), "opened_by": by.id, "opened_by_name": by.name,
            "memo": memo, "files": [], "history": [_act("REQUEST", sec, by), *acts], **extra}


def _as_order(*rounds: dict, visit: str = "", **pieces) -> int:
    oid = make_order(1)
    if visit:
        pieces["schedule"] = {"as_visit": {"date": visit}}
    _set_sd(oid, as_drawing={"rounds": list(rounds)}, **pieces)
    return oid


def _rows(client, user) -> dict:
    status, body = _get(client, user)
    assert status == 200, body
    return _by_id(body["data"]["items"])


def _archive(note_id: int, user, at: datetime.datetime) -> None:
    state = db_session.query(NotificationUserState).filter_by(notification_id=note_id, user_id=user.id).one()
    state.archived_at = at
    db_session.commit()


# --------------------------------------------------------------------------- A. 줄 만들기
def test_two_rounds_keep_their_own_status(client, on, people):
    """1차 도면은 보냈고 2차는 아직이면 1차 줄만 완료다. 지금 상태 하나로 모든 줄을 칠하지 않는다."""
    me, sales = people.me, people.sales
    oid = _as_order(_round("r1", "CONFIRMED", sales, 0, _sent(600, me), memo="1차 문짝"),
                    _round("r2", "WAITING", sales, 9000, memo="2차 상판"))
    n1, n2 = _note(me.id, oid, REQ, 0.3, sales), _note(me.id, oid, REQ, 9000.3, sales)
    got = _rows(client, me)
    assert [(got[n]["status"], got[n]["text"], got[n]["as_box"]) for n in (n1, n2)] == [
        ("done", "1차 문짝", True), ("open", "2차 상판", False)]


def test_sent_line_uses_last_transfer_words(client, on, people):
    me, sales = people.me, people.sales
    oid = _as_order(_round("r1", "TRANSFERRED", sales, 0, _sent(600, people.other, 3),
                           _act("REQUEST_REVISION", 900, sales, note="손잡이"), _sent(1200, me, 2)))
    nid = _note(me.id, oid, REQ, 0, sales)
    row = _rows(client, me)[nid]
    assert row["sub"] == ["ok", f"김도면이 {md_hm(_iso(1200))}에 AS 도면 2장을 보냈습니다."]


def test_revision_reopens_and_merges_into_one_row(client, on, people):
    """처음 부탁과 고쳐 달라는 요청은 차수 하나 = 줄 하나. 글은 최신 부탁, 상태는 다시 미완료, 안 본 표시도 합친다."""
    me, sales = people.me, people.sales
    oid = _as_order(_round("r1", "RETURNED", sales, 0, _sent(600, me), _act("REQUEST_REVISION", 900, sales, note="손잡이 반대로")))
    first, second = _note(me.id, oid, REQ, 0, sales), _note(me.id, oid, REV, 900, sales, read=True)
    got = _rows(client, me)
    assert set(got) == {second}
    row = got[second]
    assert row["note_ids"] == [first, second] and row["unseen"] is True
    assert (row["status"], row["text"], row["title"], row["sub"]) == ("open", "손잡이 반대로", "AS 도면 고쳐 달라는 요청", None)
    assert row["at_text"] == md_hm(_iso(900)) and row["who"] == "이영업"


def test_unpaired_note_joins_nearest_earlier_round(client, on, people):
    """시각이 안 맞는 옛 알림은 가장 가까운 앞선 차수에 붙는다. 다른 차수 줄에는 섞이지 않는다."""
    me, sales = people.me, people.sales
    oid = _as_order(_round("r1", "CONFIRMED", sales, 0, _sent(600, me)), _round("r2", "IN_PROGRESS", sales, 9000))
    n1, stray, n2 = (_note(me.id, oid, REQ, 0, sales), _note(me.id, oid, REV, 5000, people.maker),
                     _note(me.id, oid, REQ, 9000, sales))
    got = _rows(client, me)
    assert set(got) == {stray, n2}
    assert got[stray]["note_ids"] == [n1, stray] and got[stray]["status"] == "done"
    assert got[n2]["note_ids"] == [n2] and got[n2]["status"] == "open"


def test_no_round_means_no_made_up_status(client, on, people):
    oid = _as_order()
    fresh, seen = _note(people.me.id, oid, REQ, 0, people.sales), _note(people.me.id, oid, REQ, 500, people.sales, ack=True, read=True)
    got = _rows(client, people.me)
    assert (got[fresh]["status"], got[seen]["status"]) == ("new", "seen")
    assert got[fresh]["sub"] is None and got[fresh]["as_box"] is False


def test_cancelled_round_is_cancel_row(client, on, people):
    me, sales = people.me, people.sales
    oid = _as_order(_round("r1", "CANCELLED", sales, 0, _act("CANCEL", 700, sales)))
    nid = _note(me.id, oid, REQ, 0, sales)
    row = _rows(client, me)[nid]
    assert row["status"] == "cancel" and row["as_box"] is False
    assert row["sub"][0] == "note" and "이영업" in row["sub"][1] and md_hm(_iso(700)) in row["sub"][1]


def test_visit_day_is_as_visit_not_construction_day(client, on, people):
    """AS 주문의 시공일은 이미 지났다 — 날짜는 AS 방문일, 없으면 미정이고 '시공일 지남'이 되지 않는다."""
    me, sales = people.me, people.sales
    visit = (get_today_kst() + datetime.timedelta(days=5)).isoformat()
    ids = []
    for day in (visit, ""):
        oid = _as_order(_round("r1", "WAITING", sales, 0), visit=day)
        db_session.get(Order, oid).erp_construction_date = (get_today_kst() - datetime.timedelta(days=30)).isoformat()
        db_session.commit()
        ids.append(_note(me.id, oid, REQ, 0, sales))
    got = _rows(client, me)
    assert [got[i]["visit"] for i in ids] == [visit, ""]
    assert all((got[i]["due"], got[i]["dday"], got[i]["late"]) == ("", None, False) for i in ids)


def test_old_as_case_does_not_borrow_new_case_visit_day(client, on, people):
    """방문일 칸은 주문에 하나라, 지난 AS 건의 차수에는 그 건의 기록에 남은 날을 쓴다."""
    me, sales = people.me, people.sales
    cycles = [{"cycle_id": "c1", "transitions": [{"command": "AS_SCHEDULE", "payload": {"visit_date": "2026-11-03"}}]},
              {"cycle_id": "c2", "transitions": []}]
    oid = _as_order(_round("r1", "CONFIRMED", sales, 0, _sent(600, me), cycle_id="c1"),
                    _round("r2", "WAITING", sales, 9000, cycle_id="c2"), visit="2026-12-30",
                    as_lifecycle={"current_cycle_id": "c2", "cycles": cycles})
    n1, n2 = _note(me.id, oid, REQ, 0, sales), _note(me.id, oid, REQ, 9000, sales)
    got = _rows(client, me)
    assert (got[n1]["visit"], got[n2]["visit"]) == ("2026-11-03", "2026-12-30")


def test_unsent_drafts_never_leave_the_server(client, on, people):
    me, sales = people.me, people.sales
    oid = _as_order(_round("r1", "IN_PROGRESS", sales, 0, drafts=[{"id": "d1", "key": "secret-draft-key", "filename": "몰래.png"}]))
    _note(me.id, oid, REQ, 0, sales)
    _get(client, me)
    text = client.get("/erp/api/drawing-workbench/request-drawer").get_data(as_text=True)
    assert "secret-draft-key" not in text and "drafts" not in text


# --------------------------------------------------------------------------- B. AS 칸에 남는 기간 · [확인]
@pytest.mark.parametrize("extra_sec, stays", [(-3600, True), (3600, False)])
def test_sent_row_stays_seven_days(client, on, people, extra_sec, stays):
    """마지막으로 보낸 지 7일 전까지는 AS 칸, 지나면 '끝남'(줄은 남되 as_box 가 꺼진다)."""
    me, sales = people.me, people.sales
    sent = (now_utc_naive() - _at(0)).total_seconds() - 7 * DAY - extra_sec
    oid = _as_order(_round("r1", "TRANSFERRED", sales, sent - 3600, _sent(sent, me)))
    nid = _note(me.id, oid, REQ, sent - 3600, sales)
    row = _rows(client, me)[nid]
    assert row["status"] == "done" and row["as_box"] is stays


def test_confirm_moves_to_done_then_resend_brings_it_back(client, on, people):
    me, sales = people.me, people.sales
    rnd = _round("r1", "TRANSFERRED", sales, 0, _sent(600, me))
    oid = _as_order(rnd)
    nid = _note(me.id, oid, REQ, 0, sales)
    db_session.add(NotificationUserState(notification_id=nid, user_id=people.other.id, recipient_source="TEAM"))
    db_session.commit()
    assert _rows(client, me)[nid]["as_box"] is True
    assert _dismiss(client, me, [nid]).status_code == 200
    row = _rows(client, me)[nid]
    assert row["status"] == "done" and row["as_box"] is False  # 사라지지 않고 '끝남'으로 간다
    assert _rows(client, people.other)[nid]["as_box"] is True  # 누른 사람의 서랍에서만
    # 그 뒤 고쳐 달라는 요청 → 다시 미완료로 보인다
    _archive(nid, me, _at(700))
    rnd = {**rnd, "status": "RETURNED", "history": [*rnd["history"], _act("REQUEST_REVISION", 900, sales, note="다시")]}
    _set_sd(oid, as_drawing={"rounds": [rnd]})
    assert _rows(client, me)[nid]["status"] == "open"
    # 다시 보냄 → 예전 [확인]은 이 완료를 숨기지 못한다. 한 번 더 누르면 다시 '끝남'
    rnd = {**rnd, "status": "TRANSFERRED", "history": [*rnd["history"], _sent(1200, me)]}
    _set_sd(oid, as_drawing={"rounds": [rnd]})
    assert _rows(client, me)[nid]["as_box"] is True
    assert _dismiss(client, me, [nid]).status_code == 200
    assert _rows(client, me)[nid]["as_box"] is False


def test_admin_confirm_on_sent_row_is_admin_only(client, on, people):
    me, sales = people.me, people.sales
    nid = _note(me.id, _as_order(_round("r1", "TRANSFERRED", sales, 0, _sent(600, me))), REQ, 0, sales)
    assert _rows(client, people.admin)[nid]["as_box"] is True
    assert _dismiss(client, people.admin, [nid]).status_code == 200
    assert _rows(client, people.admin)[nid]["as_box"] is False
    assert _rows(client, me)[nid]["as_box"] is True


@pytest.mark.parametrize("status", ["WAITING", "IN_PROGRESS", "RETURNED"])
def test_unfinished_as_refuses_confirm(client, on, people, status):
    """안 끝난 AS 는 서버도 [확인]을 거절하고, 함께 보낸 다른 알림도 바꾸지 않는다."""
    me, sales = people.me, people.sales
    nid = _note(me.id, _as_order(_round("r1", status, sales, 0)), REQ, 0, sales)
    other = make_order(3, assignees=[me.id])
    _set_sd(other, drawing_fix={"requests": [_factory_req("d0", people.maker, 100)]})
    late = _note(me.id, other, "DRAWING_FACTORY_REQUEST", 100, people.maker)
    resp = _dismiss(client, me, [nid, late])
    assert resp.status_code == 409
    assert resp.get_json() == {"success": False, "data": None,
                               "error": "아직 끝나지 않은 AS 요청입니다. 도면을 보낸 뒤에 확인해 주세요."}
    db_session.expire_all()
    assert [s.archived_at for s in db_session.query(NotificationUserState).filter(
        NotificationUserState.notification_id.in_([nid, late]))] == [None, None]


def test_archived_unfinished_as_still_shows(client, on, people):
    """전에 보관한 AS 도 안 끝났으면 다시 나온다. 취소된 것은 보관한 대로 빠진다(음성 대조)."""
    me, sales = people.me, people.sales
    opened = _note(me.id, _as_order(_round("r1", "WAITING", sales, 0)), REQ, 0, sales, archived=True)
    gone = _note(me.id, _as_order(_round("r1", "CANCELLED", sales, 0, _act("CANCEL", 60, sales))), REQ, 0, sales, archived=True)
    got = _rows(client, me)
    assert got[opened]["status"] == "open" and gone not in got


def test_as_pieces_do_not_add_queries(client, on, people):
    """방문일 조각을 더 읽어도 알림 · 주문 조회는 한 번씩이고, 주문 기록을 통째로 읽지 않는다."""
    me, sales = people.me, people.sales
    for i in range(4):
        _note(me.id, _as_order(_round("r1", "WAITING", sales, i), visit="2026-12-30"), REQ, i, sales)
    _get(client, me)
    seen: list[str] = []
    listen = lambda conn, cur, stmt, *a: seen.append(stmt)  # noqa: E731
    event.listen(db_session.get_bind(), "before_cursor_execute", listen)
    try:
        client.get("/erp/api/drawing-workbench/request-drawer")
    finally:
        event.remove(db_session.get_bind(), "before_cursor_execute", listen)
    assert sum("notification_user_state" in s and "SELECT" in s.upper() for s in seen) == 1
    assert sum("FROM orders" in s for s in seen) == 1


# --------------------------------------------------------------------------- C. 화면(node)
ALL = "{src:'all',unseen:false,open:false,mine:false}"


def _as(i: int, **kw) -> dict:
    return _it(i, **{"src": "as", "title": "AS 도면 요청", "visit": "", "as_box": False, "sent_at": "", **kw})


SCREEN = [
    _it(1, src="urgent", title="긴급 호출", status="new", urgent=True, due="2026-12-28"),
    _it(2, due="2026-12-18", late=True),
    _it(3, due="2026-12-21"),
    _it(4),
    _as(11, visit="2026-12-29", at="2026-12-20T01:00:00Z"),
    _as(12, visit="", at="2026-12-20T09:00:00Z"),
    _as(13, visit="2026-12-22"),
    _as(14, status="done", as_box=True, sent_at="2026-12-19T01:00:00Z", visit="2026-12-21"),
    _as(15, status="done", as_box=True, sent_at="2026-12-20T01:00:00Z"),
    _as(16, status="done", visit="2026-12-21"),
    _as(17, status="cancel"),
    _as(18, visit="2026-12-29", at="2026-12-20T05:00:00Z"),
]


@needs_node
def test_as_box_sits_between_urgent_and_late():
    got = node_eval(JS, f"v.groups(data, {ALL}).map(g => [g.kind, g.items.map(i => i.id)])", SCREEN)
    assert got == [
        ["urgent", [1]],
        # 방문일 가까운 순, 같은 날은 받은 시각 새것부터, 미정은 뒤, 완료는 맨 아래(최근에 보낸 것부터)
        ["as", [13, 18, 11, 12, 15, 14]],
        ["late", [2]],
        ["due", [3]],
        ["none", [4]],
    ]


@needs_node
def test_as_chip_done_chip_and_open_only():
    got = node_eval(JS, "[['as', false], ['done', false], ['all', true]].map(p => "
                        "v.groups(data, {src:p[0],unseen:false,open:p[1],mine:false}).map(g => [g.kind, g.items.map(i => i.id)]))", SCREEN)
    assert got[0] == [["as", [13, 18, 11, 12, 15, 14]]]
    assert got[1] == [["as-done", [17, 16]]]  # 확인했거나 7일 지난 완료 · 취소된 요청
    assert got[2][1] == ["as", [13, 18, 11, 12]]  # '미완료만'이면 완료 줄은 빠진다


@needs_node
def test_as_box_html_matches_mockup():
    items = [_as(1, visit="2026-12-29", text="<b>문짝</b>"), _as(2),
             _as(3, status="done", as_box=True, sub=["ok", "이도면이 12/24 14:10에 AS 도면 1장을 보냈습니다."])]
    html = node_eval(JS, f"v.listHtml(data, {ALL}, '{TODAY}')", items)
    assert html.startswith('<div class="dwrd-as-box"><div class="dwrd-as-head">AS 요청 2건<span>완료 1건</span></div>')
    assert '<b>#101 정하늘</b> · 김재단 · 12/20 09:00 · <span class="dwrd-visit">방문 12/29(화)</span>' in html
    assert html.count('<span class="dwrd-visit">방문일 미정</span>') == 2 and "dwrd-due" not in html
    assert '<span class="dwrd-st dwrd-st--done">완료</span>' in html and html.count('dwrd-st--open">미완료') == 2
    assert 'dwrd-it-sub is-ok">이도면이 12/24 14:10에 AS 도면 1장을 보냈습니다.' in html
    assert html.count('data-dwrd-dismiss="') == 1 and 'data-dwrd-dismiss="3"' in html  # [확인]은 완료 줄에만
    assert "&lt;b&gt;문짝" in html


@needs_node
def test_as_head_when_only_done_and_box_hidden_when_none():
    only_done = node_eval(JS, f"v.listHtml(data, {ALL}, '{TODAY}')", [_as(1, status="done", as_box=True)])
    assert '<div class="dwrd-as-head">AS 요청<span>완료 1건</span></div>' in only_done
    no_done = node_eval(JS, f"v.listHtml(data, {ALL}, '{TODAY}')", [_as(1)])
    assert '<div class="dwrd-as-head">AS 요청 1건</div>' in no_done
    assert "dwrd-as" not in node_eval(JS, f"v.listHtml(data, {ALL}, '{TODAY}')", [_it(1, due="2026-12-21")])


@needs_node
def test_done_chip_shows_as_card_without_box_or_confirm():
    html = node_eval(JS, f"v.listHtml(data, {{src:'done',unseen:false,open:false,mine:false}}, '{TODAY}')",
                     [_as(1, status="done"), _as(2, status="cancel")])
    assert "dwrd-as-box" not in html and "dwrd-sec" not in html and "data-dwrd-dismiss" not in html
    assert html.count("dwrd-src--as") == 2


@needs_node
def test_kept_as_counts_in_as_chip_not_done_chip():
    counts = node_eval(JS, "v.counts(data)", [_as(1, status="done", as_box=True, unseen=True), _as(2, status="done", unseen=True)])
    assert counts["chips"]["as"] == 1 and counts["chips"]["done"] == 1 and counts["unseen"] == 1 and counts["open"] == 0


def test_as_script_loads_before_the_drawer_script():
    src = (ROOT / "templates/drawing/partials/workbench_request_drawer.html").read_text(encoding="utf-8")
    assert src.index("workbench-request-drawer-as.js") < src.index("workbench-request-drawer.js")
