"""생산 도면 펜 기록 읽기 — 판 카드 ``note`` · ``note_old`` · 판 설정 ``pen`` · 작업 시트 · 주문 첨부 목록 '생산 · 바뀌기 전'
(설계서 2026-11-28 생산 도면 펜 기록 §3-4 · §5-3 · §8 '쿼리' · §9-5 약속 1 ~ 3 · 5).

되돌리면 실패: 꺼짐인데 기록 표를 읽음 · 꺼짐인데 판 설정에 ``pen`` 이 생김 · 바뀌기 전 기록을 못 찾음 · 다른 시트의 옛 기록을 바뀌기 전으로 봄 ·
먼저 보기를 켠 사람에게 원본을 줌 · '생산' 그림이 없는데도 기록 표를 읽음 · 지금 기록 그림을 '바뀌기 전'으로 적음.
대조군: 다른 시트 · 시트 없는 장의 다른 번호는 ``note_old`` 거짓 · 먼저 보기를 안 켠 사람은 원본 · 인쇄는 기록을 안 실음.
이름은 모두 지어낸 값이다(김재단 · 박반장 · 한검수 · 고객 정하늘 · 윤봄).
"""
from __future__ import annotations

import copy
import datetime
from itertools import count

import pytest
from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.areas.production_base.service import drawing_notes_read as new_read
from foms.areas.production_base.service import production_sheet_view as new_sheet_view
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production import drawing_notes_read as old_read, pen_record
from foms.services.production.drawing_notes_read import note_at, pen_config
from foms.services.production.part_board import build_part_board
from foms.services.production_home_days import production_home_days
from foms.services.production_home_read_model import build_production_home
from foms.services import production_sheet_view as old_sheet_view
from foms.services.production_sheet_view import build_production_sheet_view
from models import Order, OrderAttachment, OrderEvent, ProductionDrawingNote, User

from tests.support.production_open_sheet import SHEET
from tests.support.production_orders import lead, plain_order, put_mark, user_of, worker
from tests.support.production_steps_read import answer_and_rows

SWITCH = pen_record.SWITCH_ENV
_seq = count(1)


@pytest.fixture(autouse=True)
def _switch_off_by_default(monkeypatch):
    monkeypatch.delenv(SWITCH, raising=False)


def _user(name: str, *, team: str = "PRODUCTION", role: str = "STAFF", write: bool | None = None,
          first: bool | None = None) -> User:
    user = User(username=f"pr_{next(_seq)}", password=generate_password_hash("x"), role=role, team=team, name=name,
                is_active=True, production_pen_write=write, production_pen_first=first)
    db_session.add(user)
    db_session.commit()
    return user


def _order(name: str, files: list[dict]) -> Order:
    when = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    sd = {"workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": name}}, "schedule": {"construction": {"date": when}},
          "items": [{"product_name": "거실장", "spec_width": "3100"}], "drawing_current_files": files}
    order = Order(received_date=when, customer_name=name, phone="010-0000-0000", address="가짜시", product="거실장",
                  status="PRODUCTION", is_erp_order=True, erp_stage_code="PRODUCTION", erp_construction_date=when, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order


def _picture(order: Order, key: str, *, deleted: bool = False) -> OrderAttachment:
    att = OrderAttachment(order_id=order.id, filename="도면1_생산기록.png", file_type="image", category="production", file_size=10,
                          storage_key=key, deleted_at=now_utc_naive() if deleted else None)
    db_session.add(att)
    db_session.commit()
    return att


def _note(order: Order, key: str, *, sheet: str | None, no: int, attachment: OrderAttachment | None = None,
          version: int = 1, by: str = "김재단", owner: User | None = None,
          at: datetime.datetime = datetime.datetime(2026, 11, 27, 7, 40)) -> None:
    """기록 한 줄 — 주인(``owner``)을 안 주면 ``by`` 이름의 생산팀 직원을 새로 만들어 주인으로(사람마다 한 줄)."""
    owner = owner or _user(by)
    db_session.add(ProductionDrawingNote(order_id=order.id, drawing_key=key, sheet_id=sheet, drawing_no=no, objects=[{"type": "pen"}],
                                         base_w=1478, base_h=1040, version=version, updated_by_name=by,
                                         owner_user_id=owner.id, owner_name=by,
                                         attachment_id=attachment.id if attachment else None, updated_at=at))
    db_session.commit()


def _world():
    """주문 하나: 지금 장 A(시트 s-a · 기록 있음) · B(시트 s-b · 옛 key 에 기록 = 바뀌기 전) · C(시트 없음 · 옛 3번 장 기록).
    대조군 주문: D(시트 s-d) 옆에 다른 시트(s-x)의 옛 1번 기록 — 바뀌기 전이 아니다."""
    files = [{"key": "orders/7/drawing/a2.png", "filename": "a2.png", "sheet_id": "s-a"},
             {"key": "orders/7/drawing/b2.png", "filename": "b2.png", "sheet_id": "s-b"},
             {"key": "orders/7/drawing/c2.png", "filename": "c2.png"}]
    order = _order("정하늘", files)
    current = _picture(order, f"orders/{order.id}/production/a_now.png")
    old_b = _picture(order, f"orders/{order.id}/production/b_old.png")
    _note(order, files[0]["key"], sheet="s-a", no=1, attachment=current, version=3)
    _note(order, "orders/7/drawing/b1.png", sheet="s-b", no=2, attachment=old_b)
    _note(order, "orders/7/drawing/c1.png", sheet=None, no=3)
    other = _order("윤봄", [{"key": "orders/8/drawing/d2.png", "filename": "d2.png", "sheet_id": "s-d"}])
    _note(other, "orders/8/drawing/d1.png", sheet="s-x", no=1)
    return order, other, current, old_b


def _cards(user: User) -> dict[str, dict]:
    rows, stats = build_production_home(db_session, user)
    days = production_home_days(rows, get_today_kst(), None, past_hidden=stats["past_hidden"])
    board = build_part_board(db_session, user, days)
    pane = board["panes"][(get_today_kst() + datetime.timedelta(days=1)).isoformat()]
    return {c["key"]: c for c in pane["cards"]}


def _counting(fn):
    seen = {"notes": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        seen["notes"] += "production_drawing_notes" in statement

    event.listen(engine, "before_cursor_execute", _before)
    try:
        return fn(), seen["notes"]
    finally:
        event.remove(engine, "before_cursor_execute", _before)


# --------------------------------------------------------------------------- #
# 판 카드(약속 1)
# --------------------------------------------------------------------------- #
def test_board_cards_carry_note_and_old_twin(app, monkeypatch):
    order, _other, current, _old = _world()
    admin = _user("관리자", role="ADMIN", team="CS")
    off, reads_off = _counting(lambda: _cards(admin))
    assert reads_off == 0  # 꺼짐 = 기록 표를 읽지 않는다
    assert all(c["note"] is None and c["note_old"] is False for c in off.values())
    monkeypatch.setenv(SWITCH, "on")
    cards, reads_on = _counting(lambda: _cards(admin))
    assert reads_on == 1  # 켬 = 판 한 번에 한 번
    a, b, c, d = (cards[k] for k in ("orders/7/drawing/a2.png", "orders/7/drawing/b2.png", "orders/7/drawing/c2.png",
                                      "orders/8/drawing/d2.png"))
    owner_id = db_session.query(ProductionDrawingNote.owner_user_id).filter_by(drawing_key="orders/7/drawing/a2.png").scalar()
    note_id = db_session.query(ProductionDrawingNote.id).filter_by(drawing_key="orders/7/drawing/a2.png").scalar()
    assert a["note"] == {"id": note_id, "owner_id": owner_id, "version": 3, "by": "김재단", "at": "11/27 16:40",
                         "view_url": f"/api/files/view/{current.storage_key}"}
    assert a["notes"] == [a["note"]] and a["note_old"] is False
    assert (b["note"], b["notes"], b["note_old"]) == (None, [], True)  # 같은 시트(s-b)의 옛 key 기록
    assert (c["note"], c["note_old"]) == (None, True)  # 시트 없는 장 = 같은 번호(3)
    assert (d["note"], d["note_old"]) == (None, False)  # 대조군: 다른 시트(s-x)의 옛 1번 기록은 아니다
    assert [n["view_url"] for n in b["old_notes"]] == [f"/api/files/view/{_old.storage_key}"] and a["old_notes"] == d["old_notes"] == []


@pytest.mark.parametrize("read", [old_read, new_read])
def test_old_notes_follow_the_replaced_file_and_stay_beside_my_new_note(app, monkeypatch, read):
    """도면팀이 파일을 두 번 바꾼 장(k1 → k2 → k3)과 자리가 바뀐 장. 새 기록을 써도 이전 기록은 남는다(사장님 2026-12-31)."""
    files = [{"key": "k3.png"}, {"key": "m2.png"}, {"key": "n1.png"}]
    order = _order("정하늘", files)
    lee = _user("이용석")
    for key, no, day in (("k1.png", 1, 1), ("k2.png", 1, 2), ("m1.png", 3, 3), ("k3.png", 1, 4)):
        _note(order, key, sheet=None, no=no, owner=lee, by="이용석", attachment=_picture(order, f"p/{key}"), at=datetime.datetime(2026, 12, day, 1))
    index = read.index_notes(read.fetch_note_heads(db_session, [order.id]))
    chain = {"k2.png": "k1.png", "k3.png": "k2.png", "m2.png": "m1.png"}
    got = [read.note_fields(index, order.id, f, n, {f["key"] for f in files}, lee.id, chain) for n, f in enumerate(files, 1)]
    assert [[n["view_url"][-6:] for n in g["old_notes"]] for g in got] == [["k2.png", "k1.png"], ["m1.png"], []]  # 3번 장은 옛 3번(m1)을 제 것으로 보지 않는다
    assert got[0]["note"]["view_url"].endswith("k3.png") and got[0]["note_old"] is False and got[1]["note_old"] is True


def test_note_without_live_picture_keeps_note_with_empty_url(app, monkeypatch):
    monkeypatch.setenv(SWITCH, "on")
    order = _order("정하늘", [{"key": "orders/9/drawing/a.png", "filename": "a.png", "sheet_id": "s1"}])
    gone = _picture(order, f"orders/{order.id}/production/gone.png", deleted=True)  # 첨부 탭에서 그림만 지움
    _note(order, "orders/9/drawing/a.png", sheet="s1", no=1, attachment=gone)
    card = _cards(_user("관리자", role="ADMIN", team="CS"))["orders/9/drawing/a.png"]
    assert card["note"]["version"] == 1 and card["note"]["view_url"] == ""


def test_pen_config_only_when_switch_on(app, monkeypatch):
    writer, reader = _user("김재단", write=True), _user("한검수", team="CS", first=True)
    lead_first = _user("박반장", write=True, first=True)
    assert pen_config(writer) == {} and pen_config(lead_first) == {}  # 꺼짐 = 키 자체가 없다
    monkeypatch.setenv(SWITCH, "on")
    assert pen_config(writer) == {"pen": {"on": True, "can_write": True, "first": False}}
    assert pen_config(reader) == {"pen": {"on": True, "can_write": False, "first": False}}  # 다른 팀은 칸이 있어도 아님
    assert pen_config(lead_first) == {"pen": {"on": True, "can_write": True, "first": True}}


def test_note_at_is_kst_minutes():
    assert note_at(datetime.datetime(2026, 11, 27, 7, 40)) == "11/27 16:40"
    assert note_at(datetime.datetime(2026, 1, 4, 15, 5)) == "1/5 00:05"
    assert note_at(None) == ""


# --------------------------------------------------------------------------- #
# 작업 시트(약속 3)
# --------------------------------------------------------------------------- #
def test_sheet_items_get_note_and_first_viewer_gets_composed_picture(app, monkeypatch):
    order, _other, current, _old = _world()
    first, plain = _user("박반장", first=True), _user("김재단")
    original = "/api/files/view/orders/7/drawing/a2.png"
    sheet_off, reads = _counting(lambda: build_production_sheet_view(db_session, order, first, full=True, notes=True))
    assert reads == 0 and [f["note"] for f in sheet_off["drawing_files"]] == [None, None, None]
    assert sheet_off["drawing_files"][0]["view"] == original
    monkeypatch.setenv(SWITCH, "on")
    sheet, reads = _counting(lambda: build_production_sheet_view(db_session, order, first, full=True, notes=True))
    assert reads == 1
    a, b, _c = sheet["drawing_files"]
    assert a["note"]["view_url"] == f"/api/files/view/{current.storage_key}" and a["view"] == a["note"]["view_url"]
    assert a["thumb"] != a["view"] and b["note"] is None  # 작은 그림은 원본(1차 — 딱지만), 기록 없는 장은 원본
    other = build_production_sheet_view(db_session, order, plain, full=True, notes=True)["drawing_files"][0]
    assert other["note"]["version"] == 3 and other["view"] == original  # 대조군: 먼저 보기를 안 켠 사람은 원본
    printed, reads = _counting(lambda: build_production_sheet_view(db_session, order, first, full=True))
    assert reads == 0 and "note" not in printed["drawing_files"][0]  # 인쇄는 기록을 안 싣는다


def test_sheet_page_shows_composed_picture_first_for_first_viewer(app, client, monkeypatch):
    monkeypatch.setenv(SWITCH, "on")
    order, _other, current, _old = _world()
    order_id, composed = order.id, f"/api/files/view/{current.storage_key}"
    viewer = _user("박반장", first=True)
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = viewer.id, viewer.username, viewer.role
    html = client.get(f"{SHEET}/{order_id}").get_data(as_text=True)
    assert f'data-foms-sheet-dwg-main src="{composed}"' in html


def test_two_people_on_one_sheet_list_latest_first_and_show_mine_first(app, monkeypatch):
    """사람마다 한 장(설계서 2026-12-19 §5-2) — 카드 · 시트 모두 목록은 늦게 저장한 순, 처음 보일 기록은 내 것 → 없으면 가장 최근."""
    monkeypatch.setenv(SWITCH, "on")
    key = "orders/11/drawing/a.png"
    order = _order("정하늘", [{"key": key, "filename": "a.png", "sheet_id": "s1"}])
    kim, oh, park = _user("김재단", first=True), _user("오재단", first=True), _user("박반장", first=True)
    kim_pic = _picture(order, f"orders/{order.id}/production/kim.png")
    oh_pic = _picture(order, f"orders/{order.id}/production/oh.png")
    _note(order, key, sheet="s1", no=1, attachment=kim_pic, by="김재단", owner=kim, at=datetime.datetime(2026, 11, 27, 7, 40))
    _note(order, key, sheet="s1", no=1, attachment=oh_pic, by="오재단", owner=oh, at=datetime.datetime(2026, 11, 27, 8, 5))
    card, reads = _counting(lambda: _cards(kim)[key])
    assert reads == 1  # 두 사람 기록이어도 판 한 번에 한 번
    assert [(n["owner_id"], n["by"], n["at"]) for n in card["notes"]] == [(oh.id, "오재단", "11/27 17:05"), (kim.id, "김재단", "11/27 16:40")]
    assert card["note"]["owner_id"] == kim.id  # 내 기록이 먼저(가장 최근이 아니어도)
    assert _cards(park)[key]["note"]["owner_id"] == oh.id  # 내 기록 없음 → 가장 최근
    sheet = build_production_sheet_view(db_session, order, kim, full=True, notes=True)["drawing_files"][0]
    assert [n["by"] for n in sheet["notes"]] == ["오재단", "김재단"]
    assert sheet["view"] == f"/api/files/view/{kim_pic.storage_key}"  # 먼저 보기 = 내 기록 그림
    sheet_park = build_production_sheet_view(db_session, order, park, full=True, notes=True)["drawing_files"][0]
    assert sheet_park["view"] == f"/api/files/view/{oh_pic.storage_key}"


# --------------------------------------------------------------------------- #
# 주문 첨부 목록 '생산 · 바뀌기 전'(§5-3)
# --------------------------------------------------------------------------- #
def _attachments(client, order_id: int):
    return _counting(lambda: client.get(f"/api/orders/{order_id}/attachments"))


def test_attachment_list_marks_old_production_pictures(app, client, monkeypatch):
    order, other, current, old_b = _world()
    order_id, other_id, current_id, old_id = order.id, other.id, current.id, old_b.id
    admin = _user("관리자", role="ADMIN", team="CS")
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = admin.id, admin.username, admin.role
    resp, reads = _attachments(client, order_id)
    items = {i["id"]: i for i in resp.get_json()["attachments"]}
    assert reads == 0 and all("production_old" not in i for i in items.values())  # 꺼짐 = 지금 그대로
    monkeypatch.setenv(SWITCH, "on")
    resp, reads = _attachments(client, order_id)
    items = {i["id"]: i for i in resp.get_json()["attachments"]}
    assert reads == 1
    assert (items[old_id]["production_old"], items[old_id]["production_label"]) == (True, "생산 · 바뀌기 전")
    assert "production_old" not in items[current_id]  # 지금 기록의 그림은 그냥 '생산'
    _resp, reads = _attachments(client, other_id)  # '생산' 그림이 없는 주문 — 기록 표를 읽지 않는다
    assert reads == 0


# --------------------------------------------------------------------------- #
# 옛 코드와 새 코드가 같은 작업 시트를 만든다
# --------------------------------------------------------------------------- #
_DAYS = ("2026-12-16", "2026-12-17")
_TODAY = datetime.date(2026, 12, 15)


def _rich(sd: dict) -> None:
    """시트의 칸을 두루 채운다. 확정 뒤 취소한 품목, 보류, 수정 제작, 불량, 막힌 도면이 모두 있다."""
    sd["items"] += [{"product_name": "화장대", "spec_width": "900", "cancel": {"at": "2026-11-20", "source": "after_confirm"}}]
    sd["notes"] = " 모서리 둥글게 "
    sd["shipment"] = {"construction_workers": ["홍길동", {"name": "김철수"}]}
    sd["drawing_fix"] = {"fixing": {f"sheet:{sd['drawing_current_files'][0]['sheet_id']}": {"no": 1, "by_name": "김도면"}}}
    sd["production"] = {**sd.get("production", {}), "hold": {"active": True, "reason": " 자재 기다림 "}, "hold_history": [{"reason": "자재 기다림"}],
                        "rework": {"active": True, "reason": "치수 다름", "count": 2},
                        "defects": [{"reason": "파손", "at": "2026-11-08T08:05:00+00:00", "by_name": "이영희"}]}


def _split(sd: dict) -> None:
    """시공일이 둘이고 두 공장이 나눠 만드는 주문."""
    uids = [f"00000000-0000-4000-8000-{n:012d}" for n in (1, 2)]
    sd["items"] = [{"uid": uid, "product_name": name, "spec_width": "2400", "construction_date": day}
                   for uid, name, day in zip(uids, ("붙박이장", "신발장"), _DAYS)]
    for entry, uid in zip(sd["drawing_current_files"], uids):
        entry["item_uids"] = [uid]
    sd["schedule"] = {"construction": {"date": _DAYS[0]}}
    sd["drawing_factory"] = {"sheets": {sd["drawing_current_files"][1]["sheet_id"]: 2}, "files": {}}


def _as_drawing(sd: dict) -> None:
    sd["shipment"] = {"as_content": "문짝 교체"}
    sd["as_drawing"] = {"rounds": [{"round_id": "asd_1", "status": "TRANSFERRED", "files": [{"key": "as/1.png", "filename": "as.png"}]}]}


#: 이름: (plain_order 에 줄 값, 주문 자료를 고치는 함수, 그 경우를 정말 지났는지 보는 칸)
_SAME_SHEETS = {
    "빈 주문": ({"sheets": 0, "started": False, "day": "none"}, None, lambda s: s["stage"] == "제작대기" and not s["drawing_files"]),
    "두루 채운 주문": ({"sheets": 2}, _rich, lambda s: s["hold_reason"] and s["rework_count"] == 2 and s["fix_confirm"] and s["cancelled_rows_view"] and s["uses_cards"]),
    "바뀐 것이 있는 주문": ({"sheets": 1}, None, lambda s: s["has_changes"]),
    "제작을 끝낸 주문": ({"sheets": 2, "stage": "CONSTRUCTION"}, None, lambda s: s["rework_pick"]["kind"] == "drawings"),
    "도면 없이 끝낸 주문": ({"sheets": 0, "stage": "CONSTRUCTION"}, None, lambda s: s["rework_pick"]["kind"] == "steps"),
    "날짜와 공장을 나눈 주문": ({"sheets": 2}, _split, lambda s: s["day_pick"] and s["date_sheet"] and s["factory_sheet"]),
    "도면을 기다리는 주문": ({"sheets": 0, "stage": "DRAWING"}, None, lambda s: s["dw_wait"]),
    "AS 주문": ({"sheets": 1, "stage": "AS_RECEIVED"}, _as_drawing, lambda s: s["is_as"] and len(s["drawing_files"]) == 2),
}


@pytest.mark.parametrize("case", _SAME_SHEETS)
def test_new_code_makes_the_same_sheet(app, monkeypatch, case):
    given, change, reached = _SAME_SHEETS[case]
    seed, boss, hand = plain_order(**given), user_of(lead(name="박반장")), user_of(worker("inspect", name="한검수"))
    order = db_session.get(Order, seed.id)
    if change:
        sd = copy.deepcopy(order.structured_data)
        change(sd)
        order.structured_data = sd
    if case == "바뀐 것이 있는 주문":
        # 주문을 만든 때는 이 컴퓨터의 시간대로 적힌다. 한국 시간이면 바뀐 때보다 늦어지니 앞선 때로 맞춘다.
        order.created_at = now_utc_naive() - datetime.timedelta(hours=1)
        db_session.add(OrderEvent(order_id=order.id, event_type="CONSTRUCTION_DATE_CHANGED", payload={"from": _DAYS[0], "to": _DAYS[1]}, created_by_user_id=boss.id))
    if case == "두루 채운 주문":
        put_mark(seed, 1, "cut", "DONE")
    db_session.commit()
    if seed.keys:
        _note(order, seed.keys[0], sheet=None, no=1, attachment=_picture(order, "orders/1/production/n1.png"))
    monkeypatch.setenv(SWITCH, "on")

    def sheets(module):
        return [module.build_production_sheet_view(db_session, db_session.get(Order, seed.id), user, today=_TODAY, **how)
                for user in (boss, hand, None)
                for how in ({}, {"full": True, "notes": True, "day": _DAYS[1]}, {"full": True, "lang": "en"}, {"full": True, "day": "2027-01-01"})]

    old, new = (answer_and_rows(monkeypatch, lambda module=module: sheets(module)) for module in (old_sheet_view, new_sheet_view))
    assert new == old
    assert reached(new[0][1]), "이 경우가 겨눈 칸이 비어 있다"
