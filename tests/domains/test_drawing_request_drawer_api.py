"""도면팀 받은 요청 서랍 API(설계서 2026-12-20-drawing-request-drawer §3 · §3-3 · §10).

A. 문 — 스위치 꺼짐 404 · 영업 403 · 협력사 · 쉬는 계정은 applies 거짓 · 관리자 · 도면팀은 200.
B. 짝 맞추기 — 공장 · 영업 · 고침 · 취소 · 옛 알림(짝 없음), 음성 대조군(다른 사람 · 120초 넘음 · 다른 주문),
   60초 간격 두 요청이 섞이지 않음 · 안 고친 요청에는 '고침' 알림이 붙지 않음.
C. 거르기 — 남의 알림 · 보관한 줄 · 시공일 지남 · 확인한 긴급.
D. 쿼리 3개 이하.
E. 시공일 D-day(영업일 — 금요일 → 월요일 = D-1) · 합친 줄의 알림 번호(note_ids)와 안 본 것 판정.
"""
from __future__ import annotations

import copy
import datetime
import re
from types import SimpleNamespace

import pytest
from sqlalchemy import event
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.drawing import request_drawer
from foms.services.drawing.request_drawer_rows import PAIR_WINDOW_SECONDS
from models import Notification, NotificationUserState, Order, User
from tests.support.drawing_fix_transfer_seed import login, make_order, make_user

URL = "/erp/api/drawing-workbench/request-drawer"
T0 = now_utc_naive().replace(microsecond=0) - datetime.timedelta(days=2)


def _at(sec: float) -> datetime.datetime:
    return T0 + datetime.timedelta(seconds=sec)


def _z(sec: float) -> str:
    return _at(sec).strftime("%Y-%m-%dT%H:%M:%SZ")


def _h(sec: float) -> str:
    return _at(sec).strftime("%Y-%m-%d %H:%M:%S")


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv(request_drawer.SWITCH_ENV, "1")


@pytest.fixture
def people():
    return SimpleNamespace(me=make_user("김도면", team="DRAWING"), other=make_user("오도면", team="DRAWING"),
                           sales=make_user("이영업", team="SALES"), maker=make_user("김재단", team="PRODUCTION"),
                           admin=make_user("한관리", team=None, role="ADMIN"))


def _set_sd(oid: int, **pieces) -> None:
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd.update(pieces)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _note(user_id: int, oid, ntype: str, sec: float, by=None, *, title="알림", message="글", read=False, ack=False,
          archived=False, by_name=None) -> int:
    n = Notification(order_id=oid, notification_type=ntype, target_type="ORDER" if oid else "USER", title=title,
                     message=message, created_by_user_id=getattr(by, "id", None),
                     created_by_name=by_name or getattr(by, "name", None), created_at=_at(sec))
    db_session.add(n)
    db_session.flush()
    db_session.add(NotificationUserState(notification_id=n.id, user_id=user_id, recipient_source="TEAM",
                                         read_at=_at(sec + 60) if read else None, ack_at=_at(sec + 60) if ack else None,
                                         archived_at=_at(sec + 90) if archived else None))
    db_session.commit()
    return n.id


def _factory_req(rid: str, by, sec: float, *, numbers=(2,), state="open", checked=False, pen_key=None, note="상판 깊이"):
    req = {"id": rid, "from": "factory", "targets": [f"sheet:s{n}" for n in numbers], "numbers": list(numbers),
           "note": note, "photos": [], "factory": 1, "by_user_id": by.id, "by_name": by.name, "at": _z(sec),
           "state": state}
    if checked:
        req.update(checked=True, checked_by_name="김도면", checked_at=_z(sec + 3600))
    if pen_key:
        req["pen"] = {"key": pen_key, "filename": "pen.png", "by": by.name, "at": _z(sec), "drawing_no": numbers[0]}
    return req


def _rev(by, sec: float, *, note="문 손잡이 위치", checked=False, numbers=(1,), **extra):
    entry = {"action": "REQUEST_REVISION", "by_user_id": by.id, "by_user_name": by.name, "at": _h(sec), "note": note,
             "files": [], "target_drawing_numbers": list(numbers), **extra}
    if checked:
        entry["review_check"] = {"checked": True, "checked_at": _h(sec + 600), "checked_by_name": "김도면"}
    return entry


def _get(client, user):
    login(client, user)
    resp = client.get(URL)
    return resp.status_code, resp.get_json()


def _by_id(items):
    return {it["id"]: it for it in items}


# --------------------------------------------------------------------------- A. 문
def test_switch_off_is_404(client, people):
    assert _get(client, people.me)[0] == 404


def test_sales_403_and_drawing_admin_200(client, on, people):
    status, body = _get(client, people.sales)
    assert status == 403 and body["success"] is False
    assert _get(client, people.admin)[0] == 200
    status, body = _get(client, people.me)
    assert status == 200 and body["success"] is True and body["error"] is None
    assert body["data"] == {"today": get_today_kst().isoformat(), "watch": False, "items": []}


def test_applies_refuses_partner_and_inactive(on):
    base = dict(role="STAFF", team="DRAWING", is_active=True, partner_org_id=None)
    assert request_drawer.applies(SimpleNamespace(**base)) is True
    assert request_drawer.applies(SimpleNamespace(**{**base, "partner_org_id": 7})) is False
    assert request_drawer.applies(SimpleNamespace(**{**base, "is_active": False})) is False
    assert request_drawer.applies(SimpleNamespace(**{**base, "role": "ADMIN", "team": None})) is True
    assert request_drawer.applies(None) is False


# --------------------------------------------------------------------------- B. 짝 맞추기
def test_pairing_states_and_negative_controls(client, on, people):
    me, maker, sales = people.me, people.maker, people.sales
    oid = make_order(3, stage="CONFIRM", assignees=[me.id])
    other_oid = make_order(3, assignees=[people.other.id])
    pen_key = f"orders/{oid}/drawing_gateway/pen_1.png"
    cancelled = _rev(sales, 400, note="취소할 요청")
    _set_sd(oid, drawing_fix={"requests": [
        _factory_req("r1", maker, 100, pen_key=pen_key),
        _factory_req("r2", maker, 200, numbers=(1, 3), checked=True),
        _factory_req("r3", maker, 250, state="rejected", **{}),
    ]}, drawing_transfer_history=[
        _rev(sales, 300, edited_at=_h(350), edited_by_user_id=sales.id, note="고친 사유"),
        {"action": "REVISION_CANCELLED", "at": _h(450), "by_user_id": sales.id, "by_user_name": sales.name,
         "reason": "고객이 그대로 간대요", "request": cancelled},
    ])
    n_open = _note(me.id, oid, "DRAWING_FACTORY_REQUEST", 101, maker)
    n_checked = _note(me.id, oid, "DRAWING_FACTORY_REQUEST", 200.4, maker)
    n_rev = _note(me.id, oid, "DRAWING_REVISION", 300.5, sales, title="도면 수정 요청")
    n_edit = _note(me.id, oid, "DRAWING_REVISION", 350.9, sales, title="도면 수정요청 고침")
    n_cancelled_first = _note(me.id, oid, "DRAWING_REVISION", 400.2, sales, title="도면 수정 요청")
    n_cancel = _note(me.id, oid, "DRAWING_REVISION_CANCELLED", 450.3, sales, title="수정 요청 취소")
    # 음성 대조군 — 다른 사람 · 시각 밀림 · 다른 주문 · 주문 기록에 요청이 없는 옛 알림
    n_wrong_by = _note(me.id, oid, "DRAWING_FACTORY_REQUEST", 250.2, people.other)
    n_late = _note(me.id, oid, "DRAWING_FACTORY_REQUEST", 250 + PAIR_WINDOW_SECONDS + 1, maker)
    n_other_order = _note(me.id, other_oid, "DRAWING_FACTORY_REQUEST", 100.5, maker)
    n_orphan = _note(me.id, oid, "DRAWING_REVISION", 10, sales, title="도면 수정 요청", read=True)
    n_confirmed = _note(me.id, oid, "DRAWING_CUSTOMER_CONFIRMED", 500)

    status, body = _get(client, me)
    assert status == 200
    items = _by_id(body["data"]["items"])

    it = items[n_open]
    assert (it["src"], it["status"], it["urgent"], it["mine"], it["target"]) == ("factory", "open", True, True, "도면 2")
    assert it["pen"]["url"] == f"/api/files/view/{pen_key}" and it["pen"]["by"] == "김재단"
    assert it["open_url"] == f"/erp/drawing-workbench/{oid}?tab=requests&fix=r1" and it["who"] == "김재단"  # 공장 요청 = 요청 번호를 싣는다
    assert items[n_checked]["open_url"].endswith("?tab=requests&fix=r2")
    assert items[n_edit]["open_url"].startswith(f"/erp/drawing-workbench/{oid}?tab=requests&event_id=0%3AREQUEST_REVISION%3A")  # 영업 요청 = 이력 열쇠
    assert items[n_wrong_by]["open_url"] == f"/erp/drawing-workbench/{oid}?tab=requests"  # 짝 못 찾은 공장 알림 = 번호 없이 칸만
    assert it["text"] == "상판 깊이" and it["customer"] == "정하늘" and it["at"].endswith("Z") and it["unseen"] is True

    it = items[n_checked]
    assert (it["status"], it["urgent"], it["target"], it["pen"]) == ("done", False, "도면 1 · 3", None)
    assert it["sub"][0] == "ok" and it["sub"][1].startswith("✓ 김도면 · ")

    # 고침 알림과 처음 알림은 한 줄(나중 시각 = 고친 쪽)
    assert n_rev not in items
    it = items[n_edit]
    assert (it["src"], it["status"], it["text"], it["target"]) == ("sales", "open", "고친 사유", "도면 1")

    # 취소 알림이 목록에 있으면 처음 알림은 감춘다
    assert n_cancelled_first not in items
    assert items[n_cancel]["status"] == "cancel" and items[n_cancel]["text"] == "고객이 그대로 간대요"

    # 음성 대조군 — 짝 없음 → 확인 전 / 확인함
    for nid in (n_wrong_by, n_late, n_other_order):
        assert items[nid]["status"] == "new" and items[nid]["sub"] is None and items[nid]["urgent"] is False, nid
    assert items[n_other_order]["mine"] is False
    assert items[n_orphan]["status"] == "seen" and items[n_orphan]["unseen"] is False

    assert n_confirmed not in items  # 고객컨펌 완료 알림은 서랍에서 뺐다(사장님 12-21 "수정 요청 등만")
    assert [i["id"] for i in body["data"]["items"]] == sorted(items, key=lambda k: (items[k]["at"], k), reverse=True)


def test_two_requests_a_minute_apart_pair_each_with_own_note(client, on, people):
    me, maker = people.me, people.maker
    oid = make_order(3, assignees=[me.id])
    _set_sd(oid, drawing_fix={"requests": [_factory_req("p1", maker, 100), _factory_req("p2", maker, 160, checked=True)]})
    first = _note(me.id, oid, "DRAWING_FACTORY_REQUEST", 100.5, maker)
    second = _note(me.id, oid, "DRAWING_FACTORY_REQUEST", 160.5, maker)
    items = _by_id(_get(client, me)[1]["data"]["items"])
    assert PAIR_WINDOW_SECONDS == 120.0
    assert items[first]["status"] == "open" and items[second]["status"] == "done"
    # 알림이 요청보다 먼저 만들어져도(시각 어긋남) 가까운 쪽끼리 짝이 된다
    other = make_order(3, assignees=[me.id])
    _set_sd(other, drawing_fix={"requests": [_factory_req("q1", maker, 100, checked=True), _factory_req("q2", maker, 160)]})
    a = _note(me.id, other, "DRAWING_FACTORY_REQUEST", 99, maker)
    b = _note(me.id, other, "DRAWING_FACTORY_REQUEST", 161, maker)
    items = _by_id(_get(client, me)[1]["data"]["items"])
    assert items[a]["status"] == "done" and items[b]["status"] == "open"


def test_edit_note_never_pairs_with_request_that_was_not_edited(client, on, people):
    me, sales = people.me, people.sales
    oid = make_order(3, assignees=[me.id])
    _set_sd(oid, drawing_transfer_history=[_rev(sales, 300, note="안 고친 요청")])
    first = _note(me.id, oid, "DRAWING_REVISION", 300.4, sales, title="도면 수정 요청")
    edit = _note(me.id, oid, "DRAWING_REVISION", 310, sales, title="도면 수정요청 고침")
    items = _by_id(_get(client, me)[1]["data"]["items"])
    assert items[first]["status"] == "open" and items[first]["note_ids"] == [first]
    assert items[edit]["status"] == "new" and items[edit]["note_ids"] == [edit]


def test_cancelled_first_note_stays_when_cancel_note_missing(client, on, people):
    me, sales = people.me, people.sales
    oid = make_order(2, assignees=[me.id])
    _set_sd(oid, drawing_transfer_history=[{"action": "REVISION_CANCELLED", "at": _h(80), "by_user_id": sales.id,
                                            "reason": "", "request": _rev(sales, 50)}])
    nid = _note(me.id, oid, "DRAWING_REVISION", 50.8, sales, title="도면 수정 요청")
    items = _by_id(_get(client, me)[1]["data"]["items"])
    assert items[nid]["status"] == "cancel"


def test_partner_request_is_partner(client, on, people):
    me, sales = people.me, people.sales
    oid = make_order(2, assignees=[me.id])
    _set_sd(oid, drawing_transfer_history=[_rev(sales, 60, partner_org_id=3, by_user_name="박협력 (협력사)")])
    nid = _note(me.id, oid, "DRAWING_REVISION", 60.4, sales, title="협력사 도면 수정 요청", by_name="박협력 (협력사)")
    orphan = _note(me.id, oid, "DRAWING_REVISION", 5, None, title="협력사 도면 수정 요청", by_name="최협력 (협력사)")
    items = _by_id(_get(client, me)[1]["data"]["items"])
    assert (items[nid]["src"], items[nid]["status"]) == ("partner", "open")
    assert (items[orphan]["src"], items[orphan]["status"]) == ("partner", "new")


# --------------------------------------------------------------------------- C. 거르기
def test_filters_other_people_archive_late_and_acked_urgent(client, on, people):
    me, maker = people.me, people.maker
    past = (get_today_kst() - datetime.timedelta(days=1)).isoformat()
    oid = make_order(3, assignees=[me.id])
    late_oid = make_order(3, assignees=[me.id])
    db_session.get(Order, late_oid).erp_construction_date = past
    db_session.commit()
    _set_sd(oid, drawing_fix={"requests": [_factory_req("a1", maker, 100), _factory_req("a2", maker, 200, checked=True)]})
    _set_sd(late_oid, drawing_fix={"requests": [_factory_req("l1", maker, 100), _factory_req("l2", maker, 200, checked=True)]})

    theirs = _note(people.other.id, oid, "DRAWING_FACTORY_REQUEST", 100.2, maker)
    archived_open = _note(me.id, oid, "DRAWING_FACTORY_REQUEST", 100.3, maker, archived=True)
    archived_done = _note(me.id, oid, "DRAWING_FACTORY_REQUEST", 200.3, maker, archived=True)
    late_open = _note(me.id, late_oid, "DRAWING_FACTORY_REQUEST", 100.3, maker)
    late_done = _note(me.id, late_oid, "DRAWING_FACTORY_REQUEST", 200.3, maker)
    urgent_new = _note(me.id, None, "URGENT_MENTION", 300, people.other, title="긴급")
    urgent_acked = _note(me.id, None, "URGENT_MENTION", 310, people.other, title="긴급", ack=True)
    old = _note(me.id, oid, "DRAWING_DEADLINE_DUE", -60 * 86400)

    items = _by_id(_get(client, me)[1]["data"]["items"])
    assert theirs not in items and archived_done not in items and late_done not in items and old not in items
    assert items[archived_open]["status"] == "open"
    assert items[late_open]["late"] is True and items[late_open]["due"] == past
    assert items[urgent_new]["urgent"] is True and items[urgent_new]["mine"] is True
    assert items[urgent_acked]["urgent"] is False and items[urgent_acked]["status"] == "seen"
    assert items[urgent_new]["open_url"] and "tab=requests" not in items[urgent_new]["open_url"]


def test_as_request_is_as(client, on, people):
    me = people.me
    oid = make_order(2, stage="CS", assignees=[me.id])
    _set_sd(oid, as_drawing={"current_round_id": "R1", "rounds": [
        {"round_id": "R1", "status": "WAITING", "memo": "문짝 다시", "source": "AS_REQUEST"}]})
    nid = _note(me.id, oid, "AS_DRAWING_REQUEST", 30, people.sales, message="AS 도면 부탁")
    items = _by_id(_get(client, me)[1]["data"]["items"])
    assert (items[nid]["src"], items[nid]["status"], items[nid]["text"]) == ("as", "open", "문짝 다시")


# --------------------------------------------------------------------------- D. 쿼리 수
def test_drawer_data_uses_at_most_three_queries(app, on, people):
    me, maker = people.me, people.maker
    for i in range(4):
        oid = make_order(2, assignees=[me.id])
        _set_sd(oid, drawing_fix={"requests": [_factory_req(f"q{i}", maker, 100 + i)]})
        _note(me.id, oid, "DRAWING_FACTORY_REQUEST", 100.2 + i, maker)
    seen: list[str] = []
    engine = db_session.get_bind()

    def _listen(_conn, _cursor, statement, *_args):
        seen.append(statement)

    user = db_session.get(User, me.id)
    db_session.expire_all()
    event.listen(engine, "before_cursor_execute", _listen)
    try:
        data = request_drawer.drawer_data(db_session, user)
    finally:
        event.remove(engine, "before_cursor_execute", _listen)
    assert len(data["items"]) == 4
    assert len(seen) <= 3, seen
    # 주문 기록 통째(structured_data 칸 그대로)는 고르지 않는다 — 조각만
    bare = re.compile(r"(SELECT|,)\s*orders\.structured_data\s*(,|FROM|AS)", re.I)
    assert any("FROM orders" in s for s in seen) and not any(bare.search(s) for s in seen)


# --------------------------------------------------------------------------- E. D-day · 합친 줄 읽음
def test_dday_counts_business_days_like_the_workbench_list(client, on, people):
    from foms.services.common.business_calendar import business_days_until
    from foms.services.drawing.request_drawer_rows import build_items

    friday = datetime.date(2026, 12, 18)
    note = {"id": 1, "type": "DRAWING_DEADLINE_DUE", "title": "마감", "message": "글", "by": None, "by_name": None,
            "created_at": datetime.datetime(2026, 12, 17, 1, 0), "order_id": 7, "read_at": None, "ack_at": None,
            "archived_at": None}
    monday = {"customer": "정하늘", "due": datetime.date(2026, 12, 21), "stage": "DRAWING"}
    got = build_items([note], {7: monday}, me_id=1, today=friday, open_url_of=lambda n: "/x")
    assert got[0]["due"] == "2026-12-21" and got[0]["dday"] == 1  # 달력으로는 3일, 영업일로는 D-1
    nodue = build_items([note], {7: {"customer": "정하늘", "due": None, "stage": "DRAWING"}}, me_id=1, today=friday,
                        open_url_of=lambda n: "/x")
    assert nodue[0]["dday"] is None
    # 화면으로 나가는 값도 작업실 목록이 쓰는 함수와 같다
    me = people.me
    oid = make_order(4, assignees=[me.id])
    nid = _note(me.id, oid, "URGENT_MENTION", 30)
    it = _by_id(_get(client, me)[1]["data"]["items"])[nid]
    assert it["dday"] == business_days_until(it["due"], today=get_today_kst())


def test_merged_line_carries_every_note_id_and_unseen_if_any_unread(client, on, people):
    me, sales = people.me, people.sales
    oid = make_order(3, assignees=[me.id])
    cancelled = _rev(sales, 700, note="취소할 요청")
    _set_sd(oid, drawing_transfer_history=[
        _rev(sales, 300, edited_at=_h(350), edited_by_user_id=sales.id),
        {"action": "REVISION_CANCELLED", "at": _h(750), "by_user_id": sales.id, "by_user_name": sales.name,
         "reason": "취소", "request": cancelled}])
    first_read = _note(me.id, oid, "DRAWING_REVISION", 300.4, sales, title="도면 수정 요청", read=True)
    edit_new = _note(me.id, oid, "DRAWING_REVISION", 350.6, sales, title="도면 수정요청 고침")
    hidden_new = _note(me.id, oid, "DRAWING_REVISION", 700.3, sales, title="도면 수정 요청")
    cancel_read = _note(me.id, oid, "DRAWING_REVISION_CANCELLED", 750.2, sales, title="수정 요청 취소", read=True)
    items = _by_id(_get(client, me)[1]["data"]["items"])
    # 처음 알림은 읽었어도 고침 알림이 안 읽혔으면 줄은 '안 본 것'이다
    assert first_read not in items
    assert items[edit_new]["note_ids"] == sorted([first_read, edit_new]) and items[edit_new]["unseen"] is True
    # 취소 줄은 감춘 처음 알림까지 싣고, 그것이 안 읽혔으면 안 본 것이다
    assert hidden_new not in items
    assert items[cancel_read]["note_ids"] == sorted([hidden_new, cancel_read]) and items[cancel_read]["unseen"] is True


def test_merged_line_is_seen_only_when_all_notes_read(client, on, people):
    me, sales = people.me, people.sales
    oid = make_order(3, assignees=[me.id])
    _set_sd(oid, drawing_transfer_history=[_rev(sales, 300, edited_at=_h(350), edited_by_user_id=sales.id)])
    _note(me.id, oid, "DRAWING_REVISION", 300.4, sales, title="도면 수정 요청", read=True)
    edit = _note(me.id, oid, "DRAWING_REVISION", 350.6, sales, title="도면 수정요청 고침", read=True)
    assert _by_id(_get(client, me)[1]["data"]["items"])[edit]["unseen"] is False


# --------------------------------------------------------------------------- F. 열기 주소(공장 요청 번호)
def test_open_url_carries_factory_request_id_only_for_factory_rows():
    from foms.services.drawing.request_drawer_rows import _open_url

    base = "/erp/drawing-workbench/7?tab=requests"
    assert _open_url(7, "factory", {"req": {"id": "ab12"}}) == base + "&fix=ab12"
    assert _open_url(7, "factory", {"req": {"id": "a b&c"}}) == base + "&fix=a%20b%26c"  # 주소에 안전하게
    assert _open_url(7, "factory", {"req": {}}) == base and _open_url(7, "factory", None) == base  # 번호 없음 = 칸만
    assert _open_url(7, "sales", {"req": {"id": "ab12"}}) == base and _open_url(7, "partner", None) == base  # 열쇠 없는 영업 · 협력사는 칸만


def test_sales_and_partner_rows_open_their_own_request_card():
    """영업 · 협력사 요청 줄은 작업실 상세의 이력 열쇠를 ``&event_id=`` 로 싣는다 — 작업실이 만드는 열쇠와 글자까지 같아야 그 카드로 간다."""
    from foms.services.drawing.request_drawer_rows import _open_url, _sales_requests
    from foms.web.drawing.workbench import _build_detail_history

    history = [
        {"action": "TRANSFER", "transferred_at": "2026-12-19T01:00:00Z", "by_user_id": 5, "files": []},
        {"action": "REQUEST_REVISION", "at": "2026-12-19T02:00:00Z", "by_user_id": 9, "partner_org_id": 3, "note": "가"},
        {"action": "REQUEST_REVISION", "at": "2026-12-19T03:00:00Z", "by_user_id": 7, "note": "나"},
    ]
    reqs, _ = _sales_requests(7, {"history": history})
    page_keys = [h["event_key"] for h in _build_detail_history(7, history, []) if h["action"] == "REQUEST_REVISION"]
    assert [r["event_key"] for r in reqs] == page_keys
    from urllib.parse import parse_qs, urlparse
    for src, cand in (("partner", reqs[0]), ("sales", reqs[1])):
        url = _open_url(7, src, cand)
        assert parse_qs(urlparse(url).query)["event_id"] == [cand["event_key"]]
    assert "event_id" not in _open_url(7, "as", reqs[0])  # 다른 줄은 그대로


# --------------------------------------------------------------------------- F. 관리자 보기(사장님 12-21)
def test_admin_sees_team_notes_once_without_own_state(client, on, people):
    """관리자는 받은 도면 알림이 없어도 도면팀이 받은 알림을 한 번씩 본다 — 둘이 받은 알림도 한 줄."""
    me, other, maker = people.me, people.other, people.maker
    oid = make_order(2, assignees=[me.id])
    _set_sd(oid, drawing_fix={"requests": [_factory_req("w1", maker, 100)]})
    both_a = _note(me.id, oid, "URGENT_MENTION", 400, people.sales, title="긴급")
    db_session.add(NotificationUserState(notification_id=both_a, user_id=other.id, recipient_source="TEAM",
                                         read_at=_at(460)))
    db_session.commit()
    only_other = _note(other.id, oid, "DRAWING_FACTORY_REQUEST", 100.2, maker)
    sales_only = _note(people.sales.id, oid, "URGENT_MENTION", 500, people.sales)  # 음성 대조군: 도면팀 아닌 사람만 받음

    status, body = _get(client, people.admin)
    assert status == 200 and body["data"]["watch"] is True
    items = _by_id(body["data"]["items"])
    assert both_a in items and only_other in items and sales_only not in items
    assert items[both_a]["unseen"] is False  # 도면팀 누가 읽었으면 읽은 것
    assert items[only_other]["unseen"] is True
    assert len([i for i in body["data"]["items"] if i["id"] == both_a]) == 1
    # 관리자가 봐도 도면팀 읽음 상태는 그대로 · 관리자 몫 상태 줄은 생기지 않는다
    assert db_session.query(NotificationUserState).filter_by(user_id=people.admin.id).count() == 0


def test_drawing_member_still_sees_only_own_notes(client, on, people):
    """음성 대조군 — 도면팀은 지금처럼 자기가 받은 것만(watch 거짓)."""
    oid = make_order(2, assignees=[people.me.id])
    theirs = _note(people.other.id, oid, "URGENT_MENTION", 300, people.sales)
    body = _get(client, people.me)[1]
    assert body["data"]["watch"] is False and theirs not in _by_id(body["data"]["items"])


def test_js_skips_read_marking_in_admin_view():
    from pathlib import Path

    src = Path("static/js/drawing/workbench-request-drawer.js").read_text(encoding="utf-8")
    assert "S.watch = !!data.data.watch;" in src and "if (it.unseen && !S.watch) {" in src


def test_admin_view_merges_per_person_twin_notes(client, on, people):
    """사람마다 따로 만든 같은 알림은 관리자 보기에서 한 줄. 다른 주문은 따로(음성 대조군)."""
    oid = make_order(2, assignees=[people.me.id])
    oid2 = make_order(2, assignees=[people.me.id])
    a = _note(people.me.id, oid, "URGENT_MENTION", 600.0, title="긴급 호출")
    b = _note(people.other.id, oid, "URGENT_MENTION", 600.1, title="긴급 호출")
    c = _note(people.other.id, oid2, "URGENT_MENTION", 600.1, title="긴급 호출")
    ids = {i["id"] for i in _get(client, people.admin)[1]["data"]["items"]}
    assert len(ids & {a, b}) == 1 and c in ids


# --------------------------------------------------------------------------- G. 요청만(사장님 12-21)
def test_drawer_shows_requests_only_not_order_changes_confirms_or_deadlines(client, on, people):
    """사장님 12-21 "주문 내용 변경 이런 잡스러운건 다 빼고, 수정 요청 등만" — 긴급 · AS 는 남긴다."""
    me = people.me
    oid = make_order(2, assignees=[me.id])
    gone = [_note(me.id, oid, t, 100 + i, people.sales) for i, t in enumerate(
        ("ERP_ORDER_CHANGED", "DRAWING_CUSTOMER_CONFIRMED", "DRAWING_DEADLINE_DUE", "DRAWING_HANDOFF_DUE"))]
    kept = [_note(me.id, oid, t, 200 + i, people.sales) for i, t in enumerate(
        ("URGENT_MENTION", "DRAWING_REVISION", "AS_DRAWING_REQUEST", "DRAWING_FACTORY_REQUEST"))]
    ids = {i["id"] for i in _get(client, me)[1]["data"]["items"]}
    assert not ids & set(gone)
    assert set(kept) <= ids  # 음성 대조군 — 요청 알림은 그대로 보인다


def test_js_has_no_deadline_chip():
    from pathlib import Path

    src = Path("static/js/drawing/workbench-request-drawer.js").read_text(encoding="utf-8")
    assert "var CHIPS = ['all', 'urgent', 'factory', 'sales', 'partner', 'as', 'remake', 'done'];" in src

