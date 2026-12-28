"""요청 서랍의 줄을 만드는 새 규칙이 옛 규칙과 같은 줄을 같은 차례로 주는지 견준다. DB 없이 돈다."""

from __future__ import annotations

import copy
import json
import random
from types import SimpleNamespace
from typing import Any

import pytest

import app as _app  # noqa: F401 — 구역 코드를 혼자 불러오면 서로 물고 도니 앱을 먼저 불러온다
import foms.areas.drawing_workbench.service.request_drawer_as as new_as
import foms.areas.drawing_workbench.service.request_drawer_rows as new
import foms.services.drawing.request_drawer_as as old_as
import foms.services.drawing.request_drawer_rows as old
from tests.areas.drawing_workbench import drawer_world as world
from tests.areas.drawing_workbench.drawer_world import (
    AS_AGAIN,
    AS_ASK,
    CANCELLED,
    DAY,
    FACTORY,
    REMAKE,
    REVISION,
    URGENT,
)

ME, SALES, MAKER, MATE = (SimpleNamespace(id=n, name=name) for n, name in enumerate(("홍길동", "이영희", "김철수", "김철수"), 1))
PARTNER = "김철수 (협력사)"
CONFIRMED, CHANGED, DUE = "DRAWING_CUSTOMER_CONFIRMED", "ERP_ORDER_CHANGED", "DRAWING_DEADLINE_DUE"


def _note(number: int, kind: str, sec: float | None, by: Any = SALES, order_id: int | None = 7, **more: Any) -> dict[str, Any]:
    return {"id": number, "type": kind, "title": "알림", "message": f"글 {number}", "by": getattr(by, "id", None),
            "by_name": getattr(by, "name", None), "created_at": None if sec is None else world.at(sec), "order_id": order_id,
            "read_at": None, "ack_at": None, "archived_at": None, **more}


def _order(due: Any = "2026-03-15", **pieces: Any) -> dict[str, Any]:
    return {"customer": "CLAUDE-TEST-손님", "due": due, "stage": "DRAWING", "history": [], "fix": {}, "assignments": {},
            "drawing_assignees": [], "as_drawing": {}, "remake": {}, "as_visit": {}, "as_log": [], "as_lifecycle": {}, **pieces}


def _made(rows: Any, as_rows: Any, notes: list[Any], orders: dict[int, Any]) -> tuple[list[Any], list[Any]]:
    given = copy.deepcopy((notes, orders))
    more = {"me_id": ME.id, "today": world.TODAY, "open_url_of": lambda n: f"/열기/{n['id']}"}
    made = rows.build_items(*given, **more), as_rows.build_as_items(*given, now=world.NOW, **more)
    assert given == (notes, orders)
    return made


def _same(notes: list[dict[str, Any]], order: Any = None, **orders: Any) -> dict[int, dict[str, Any]]:
    """옛것과 새것이 키 차례까지 같은지 보고 줄을 알림 번호로 찾게 준다. ``order`` 는 7번 주문이다."""
    table = {7: order or _order(), **{int(name[1:]): value for name, value in orders.items()}}
    was, now = _made(old, old_as, notes, table), _made(new, new_as, notes, table)
    assert json.dumps(now, ensure_ascii=False) == json.dumps(was, ensure_ascii=False)
    return {row["id"]: row for rows in now for row in rows}


def test_what_is_read() -> None:
    """서랍이 읽는 알림 종류와 주문 기록 조각의 차례."""
    assert (new.TYPES, new.SD_PIECES) == (old.TYPES, old.SD_PIECES)


# ---- 갈래와 상태 -----------------------------------------------------------------------------------
@pytest.mark.parametrize(("kind", "src", "status"), [
    (URGENT, "urgent", "new"), (FACTORY, "factory", "new"), (REVISION, "sales", "new"), (CANCELLED, "sales", "cancel"),
    (REMAKE, "remake", "done"), (CONFIRMED, "sales", "done"), (CHANGED, "sales", "new"), (DUE, "deadline", "new"),
    ("DRAWING_HANDOFF_DUE", "deadline", "new"), (AS_ASK, "as", "new"), (AS_AGAIN, "as", "new")])
def test_note_alone(kind: str, src: str, status: str) -> None:
    """짝이 없는 알림. 읽거나 확인하면 본 것이 된다."""
    row = _same([_note(1, kind, 0)])[1]
    assert (row["src"], row["status"], row["who"], row["text"]) == (src, status, "이영희", "글 1")
    assert row["urgent"] is (kind == URGENT)
    for seen in ("read_at", "ack_at"):
        assert _same([_note(1, kind, 0, **{seen: world.at(9)})])[1]["status"] == ("seen" if status == "new" else status)
    loose = _same([_note(1, kind, 0, None, None)])
    assert (1 in loose) is not kind.startswith("AS_")
    assert not loose or (loose[1]["open_url"], loose[1]["who"], loose[1]["mine"]) == ("/열기/1", "FOMS", kind == URGENT)
    assert _same([_note(1, kind, 0, order_id=99)]) == {}
    bare = _same([_note(1, kind, 0, by_name=f" {PARTNER} ", title=None, message=None)], _order(customer=None))[1]
    assert (bare["who"], bare["customer"]) == (PARTNER, "") and bare["src"] == ("partner" if kind == REVISION else src) and bare["text"] == ""


@pytest.mark.parametrize(("stage", "status"), [("CONFIRM", "open"), ("DRAWING", "done"), (None, "done")])
def test_customer_confirmed(stage: str | None, status: str) -> None:
    assert _same([_note(1, CONFIRMED, 0)], _order(stage=stage))[1]["status"] == status


@pytest.mark.parametrize(("status", "shown"), [("RECEIVED", "open"), ("DRAWING_FIX", "open"), ("TO_FACTORY", "done")])
@pytest.mark.parametrize("visit", ["2026-03-12", "2026-03-01", ""])
def test_remake(status: str, shown: str, visit: str) -> None:
    """재시공은 처음 시공일이 지났어도 재방문 날로 본다."""
    rows = _same([_note(1, REMAKE, 0)], _order("2026-02-01", remake=world.remake(status, visit)))
    assert (1 in rows) is not (visit == "2026-03-01" and shown == "done")
    assert not rows or (rows[1]["status"], rows[1]["due"], rows[1]["late"]) == (shown, visit, visit == "2026-03-01")
    nothing = _same([_note(1, REMAKE, 0)], _order("2026-02-01", remake=world.remake("", visit)))[1]
    assert (nothing["status"], nothing["due"], nothing["dday"]) == ("done", "", None)


@pytest.mark.parametrize(("more", "status", "sub"), [
    ({}, "open", None), ({"checked": True, "checked_by_name": "홍길동", "checked_at": world.text_at(50)}, "done", "ok"),
    ({"state": "rejected", "rejected_by_name": "홍길동", "reject_note": "그대로"}, "", "note"), ({"state": "done"}, "done", None),
    ({"state": "done", "via": "stage_exit"}, "", "note"), ({"pen": {"key": "orders/7/drawing_gateway/p.png"}}, "open", None),
    ({"pen": {"key": "orders/8/drawing_gateway/p.png"}, "numbers": ["글", 3]}, "open", None), ({"numbers": None}, "open", None)])
def test_factory(more: dict[str, Any], status: str, sub: str | None) -> None:
    """공장 요청의 상태. 짝이 맞으면 요청 번호로 바로 연다."""
    row = _same([_note(1, FACTORY, 1, MAKER)], _order(fix={"requests": ["글", world.factory("a b", MAKER, 0, **more)]}))[1]
    assert (row["status"], row["text"], row["urgent"]) == (status, "상판 a b", status == "open")
    assert (row["sub"] or [None])[0] == sub and row["open_url"].endswith("&fix=a%20b")


@pytest.mark.parametrize("partner", ["요청", "이름", None])
@pytest.mark.parametrize("kind", ["요청", "확인", "취소", "취소 알림"])
def test_revision(kind: str, partner: str | None) -> None:
    """수정 요청과 그 취소. 협력사가 낸 것은 요청에 적힌 번호나 이름 꼬리로 안다."""
    asked = world.revision(SALES, 0, **({"partner_org_id": 3} if partner == "요청" else {}))
    if kind == "확인":
        asked["review_check"] = {"checked": True, "checked_by_name": "홍길동", "checked_at": world.text_at(40)}
    history = [world.cancel(SALES, 500, asked)] if kind.startswith("취소") else [{"action": "TRANSFER"}, "글", asked]
    said = {"by_name": PARTNER} if partner == "이름" else {}
    notes = [_note(1, REVISION, 1, **said)] + ([_note(2, CANCELLED, 501, **said)] if kind == "취소 알림" else [])
    rows = _same(notes, _order(history=history))
    row = rows[2 if kind == "취소 알림" else 1]
    assert len(rows) == 1 and row["src"] == ("partner" if partner else "sales")
    assert row["status"] == {"요청": "open", "확인": "done"}.get(kind, "cancel")
    assert ("event_id=2%3AREQUEST_REVISION" in row["open_url"]) is not kind.startswith("취소")
    assert row["note_ids"] == [note["id"] for note in notes]


@pytest.mark.parametrize("reason", ["그만두기로 함", "  ", None, 5])
@pytest.mark.parametrize("asked", [None, "글", {}])
def test_cancel_words(reason: Any, asked: Any) -> None:
    """취소한 까닭이 비면 알림의 글을 쓴다. 이름 꼬리가 협력사여도 취소 기록을 못 찾으면 영업 줄이다."""
    order = _order(history=[world.cancel(SALES, 0, asked, reason=reason)])
    row = _same([_note(1, CANCELLED, 1, by_name=PARTNER)], order)[1]
    assert (row["text"], row["src"]) == (str(reason or "").strip() or "글 1", "partner")
    assert _same([_note(1, CANCELLED, 900, by_name=PARTNER)], order)[1]["src"] == "sales"


# ---- 짝과 합치기 -----------------------------------------------------------------------------------
@pytest.mark.parametrize(("gap", "by", "paired"), [(120, MAKER, True), (-120, MAKER, True), (121, MAKER, False), (0, SALES, False),
                                                   (0, None, False), (None, MAKER, False)])
def test_pair_window(gap: float | None, by: Any, paired: bool) -> None:
    """같은 사람이 2분 안에 낸 요청만 짝이다."""
    note = _note(1, FACTORY, None if gap is None else 500 + gap, by)
    rows = _same([note], _order(fix={"requests": [world.factory("r1", MAKER, 500)]}))
    assert (rows[1]["status"] == "open") is paired


def test_near_requests_take_their_own_notes() -> None:
    """겹치는 요청은 가까운 것끼리 하나씩 짝이 된다."""
    rows = _same([_note(3, FACTORY, 90, MAKER), _note(2, FACTORY, 61, MAKER), _note(1, FACTORY, 2, MAKER)], _order(
        fix={"requests": [world.factory("r1", MAKER, 0), world.factory("r2", MAKER, 60, checked=True)]}))
    assert [rows[n]["text"] for n in (1, 2, 3)] == ["상판 r1", "상판 r2", "글 3"]


@pytest.mark.parametrize("read", [(), (1,), (1, 2), (1, 2, 3)])
@pytest.mark.parametrize("edited", [True, False])
def test_edit_notes_join(read: tuple[int, ...], edited: bool) -> None:
    """처음 알림과 고침 알림은 한 줄이고, 하나라도 안 읽었으면 안 본 줄이다. 고친 적이 없는 요청에는 붙지 않는다."""
    asked = world.revision(SALES, 0, **({"edited_at": world.text_at(900), "edited_by_user_id": MATE.id} if edited else {}))
    seen = {number: {"read_at": world.at(950)} for number in read}
    rows = _same([_note(3, REVISION, 901, MATE, title="도면 수정요청 고침", **seen.get(3, {})),
                  _note(2, REVISION, 400, title="도면 수정요청 고침 ", **seen.get(2, {})),
                  _note(1, REVISION, 1, **seen.get(1, {}))], _order(history=[asked]))
    assert [row["note_ids"] for row in rows.values()] == ([[1, 2, 3]] if edited else [[3], [2], [1]])
    assert rows[3]["unseen"] is (3 not in read if not edited else len(read) < 3)


def test_cancel_hides_only_its_own_request() -> None:
    """취소 알림이 있으면 그 요청의 알림만 감추고 취소 줄에 합친다."""
    gone, kept, quiet = (world.revision(SALES, sec) for sec in (0, 1000, 2000))
    rows = _same([_note(4, CANCELLED, 601), _note(3, REVISION, 2001), _note(2, REVISION, 1001), _note(1, REVISION, 1)], _order(
        history=[world.cancel(SALES, 600, gone), kept, world.cancel(SALES, 9000, quiet)]))
    assert {n: (row["status"], row["note_ids"]) for n, row in rows.items()} == {
        4: ("cancel", [1, 4]), 3: ("cancel", [3]), 2: ("open", [2])}


# ---- 남는 줄과 빠지는 줄 -----------------------------------------------------------------------------
@pytest.mark.parametrize("due", ["2026-03-09", "2026-03-10", "2026-03-11", "2026-03-16", None, "글", world.TODAY, world.at(0)])
@pytest.mark.parametrize("state", ["open", "new", "seen", "done"])
@pytest.mark.parametrize("put", [None, "archived_at", "dismissed_at"])
def test_kept_rows(due: Any, state: str, put: str | None) -> None:
    """안 끝난 요청은 보관해도 남고, 시공일이 지난 뒤에는 [확인]을 누르면 빠진다."""
    kind, more = (FACTORY, {}) if state in ("open", "done") else (URGENT, {"read_at": world.at(9)} if state == "seen" else {})
    order = _order(due, fix={"requests": [world.factory("r1", MAKER, 0, checked=state == "done")]})
    rows = _same([_note(1, kind, 1, MAKER, **more, **({put: world.at(5)} if put else {}))], order)
    past = str(due)[:10] in ("2026-03-09", "2026-03-08")
    gone = (put == "archived_at" and state != "open") or (past and (state in ("seen", "done") or put is not None))
    assert (1 in rows) is not gone
    assert gone or rows[1]["late"] is past


def test_order_of_rows() -> None:
    """새 알림부터, 시각이 같으면 번호가 큰 것부터."""
    assert list(_same([_note(1, URGENT, 5), _note(3, URGENT, 5), _note(2, URGENT, 9), _note(4, URGENT, None)])) == [2, 3, 1, 4]


@pytest.mark.parametrize("order", [_order(assignments={"drawing_assignee_user_ids": [ME.id]}), _order(drawing_assignees=[{"id": ME.id}]),
                                   _order(assignments={"drawing_assignee_user_ids": [MATE.id]})])
def test_mine(order: dict[str, Any]) -> None:
    assert _same([_note(1, URGENT, 0)], order)[1]["mine"] is (MATE.id not in order["assignments"].get("drawing_assignee_user_ids", []))


# ---- AS --------------------------------------------------------------------------------------------
def test_as_rounds_keep_their_notes() -> None:
    """차수마다 한 줄이고, 고쳐 달라는 알림은 그 차수에 붙는다. 짝을 못 찾은 알림은 앞선 차수에 붙는다."""
    order = _order(as_drawing={"rounds": [
        world.as_round("r1", "RETURNED", SALES, 0, "글", world.act("TRANSFER", ME, 100), world.act("REQUEST_REVISION", SALES, 900, note="반대로")),
        world.as_round("r2", "WAITING", SALES, 5000), world.as_round("r3", "모름", SALES, 9000)]})
    rows = _same([_note(5, AS_ASK, 9001), _note(4, AS_ASK, 5001), _note(3, AS_AGAIN, 3000, MAKER), _note(2, AS_AGAIN, 901),
                  _note(1, AS_ASK, 1)], order)
    assert {n: (row["note_ids"], row["text"]) for n, row in rows.items()} == {
        5: ([4, 5], "문짝 r2"), 3: ([1, 2, 3], "반대로")}


def test_as_revision_picks_round_by_person() -> None:
    """앞 차수를 뒤늦게 고쳐 달라고 한 알림은 가까운 차수가 아니라 그 요청이 적힌 차수에 붙는다."""
    order = _order(as_drawing={"rounds": [
        world.as_round("r1", "RETURNED", SALES, 0, world.act("REQUEST_REVISION", MAKER, 7000, note="앞 차수")),
        world.as_round("r2", "WAITING", SALES, 5000), {**world.as_round("r3", "WAITING", SALES, 90000), "history": None}]})
    assert _same([_note(1, AS_AGAIN, 7001, MAKER)], order)[1]["text"] == "앞 차수"
    assert _same([_note(1, AS_AGAIN, 7001, SALES)], order)[1]["text"] == "문짝 r2"


@pytest.mark.parametrize("sent", [0, -5 * DAY, -5 * DAY - 1, 100])
@pytest.mark.parametrize("status", ["TRANSFERRED", "CONFIRMED", "CANCELLED", "IN_PROGRESS"])
@pytest.mark.parametrize("put", [{}, {"archived_at": world.at(50)}, {"dismissed_at": world.at(50)}])
def test_as_sent(sent: float, status: str, put: dict[str, Any]) -> None:
    """보낸 지 이레가 지났거나, 보낸 뒤에 [확인]을 눌렀으면 AS 칸에서 빠진다. START 는 이틀 앞이다."""
    order = _order(as_drawing={"rounds": [world.as_round("r1", status, SALES, -9 * DAY, world.act("TRANSFER", ME, sent, files=[1]))]})
    rows = _same([_note(1, AS_ASK, -9 * DAY, **put)], order)
    if status == "CANCELLED":
        assert (1 in rows) is not bool(put)
        return
    done = status != "IN_PROGRESS"
    assert rows[1]["as_box"] is (done and sent > -5 * DAY and (not put or sent == 100))


# ---- 마구 섞은 자료 ---------------------------------------------------------------------------------
def _mixed(pick: random.Random) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    """좁은 시간에 요청과 알림을 몰아넣어 짝이 자주 겹치게 한다."""
    people, sec = (SALES, MAKER, MATE), lambda: pick.choice((0, 60, 100, 130, 300, 420, 600, 5000))
    orders = {}
    for number in (7, 8):
        asked = [world.revision(pick.choice(people), sec(), **pick.choice(({}, {}, {"edited_at": world.text_at(sec())},
                 {"edited_at": world.text_at(sec()), "edited_by_user_id": pick.choice(people).id}))) for _ in range(4)]
        history = [world.cancel(pick.choice(people), sec(), one) if pick.random() < 0.4 else one for one in asked]
        fix = [world.factory(f"r{n}", pick.choice(people), sec(), checked=pick.random() < 0.3) for n in range(3)]
        rounds = [world.as_round(f"a{n}", pick.choice(("WAITING", "RETURNED", "TRANSFERRED", "CANCELLED")), pick.choice(people), sec(),
                                 world.act(pick.choice(("REQUEST_REVISION", "TRANSFER")), pick.choice(people), sec())) for n in range(3)]
        orders[number] = _order(pick.choice(("2026-03-01", "2026-03-10", "2026-03-20", None)), history=history, fix={"requests": fix},
                                as_drawing={"rounds": rounds}, remake=world.remake(pick.choice(("RECEIVED", "TO_FACTORY"))))
    kinds = (FACTORY, REVISION, REVISION, REVISION, CANCELLED, CANCELLED, URGENT, REMAKE, AS_ASK, AS_AGAIN)
    states = ("read_at", "ack_at", "archived_at", "dismissed_at")
    notes = [_note(n, pick.choice(kinds), sec() + pick.choice((0, 1, -1)), pick.choice(people), pick.choice((7, 7, 7, 8, 9, None)),
                   title=pick.choice(("도면 수정 요청", "도면 수정요청 고침")),
                   **{name: world.at(700) for name in states if pick.random() < 0.2}) for n in range(1, 26)]
    notes.sort(key=lambda note: (note["created_at"], note["id"]), reverse=True)
    return notes, orders


@pytest.mark.parametrize("seed", range(120))
def test_mixed(seed: int) -> None:
    notes, orders = _mixed(random.Random(seed))
    assert _same(notes, orders[7], o8=orders[8])
