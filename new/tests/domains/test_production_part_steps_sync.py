"""파트 카드 표시 → 주문 공정 칸 동기화 · 파트 계정 공정 칸 직접 쓰기 막기 — 설계서 §15.5 · §15.4 끝 · §15.7(P15-6).

되돌리면 실패: 동기화 빼기(칸이 안 켜짐) · 모든 장 대신 한 장만 보기(2/3 에서 켜짐) · '안 고름'을 끝으로 치기(D57) ·
표시 없는 주문도 맞추기(손 값이 꺼짐) · 칸이 안 바뀌어도 버전 올리기 · 파트 계정 403 빼기 · 시트 단추 잠금 빼기.
대조군: 표시 줄 없는 주문의 손 값 · 칸이 안 바뀌는 쓰기의 버전 · 파트 없는 생산 · 관리자 · CS 의 공정 API 200 ·
대조군 계정의 시트 단추.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from itertools import count
from types import SimpleNamespace

import pytest
from bs4 import BeautifulSoup
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production.part_steps_sync import part_steps_after, plan_part_step_changes
from models import Order, OrderEvent, ProductionPartMark, ProductionRun, User
from tests.support.drawing_fix_transfer_seed import acked_idents
from tests.support.production_steps_read import steps_read
from tests.support.query_count import count_queries as _count
from tests.support.drawing_quiet_push import _quiet_push  # noqa: F401 — fixture

ONE = "/api/production/part-marks"
BULK = "/api/production/part-marks/basic"
UID_A = "aaaaaaaa-0000-4000-8000-0000000000a1"
UID_B = "bbbbbbbb-0000-4000-8000-0000000000b2"
_seq = count(1)


@dataclass(frozen=True)
class Person:
    id: int
    username: str
    role: str


def _user(name: str, *, team: str | None = "PRODUCTION", role: str = "STAFF", part: str | None = None,
          lead: bool | None = None) -> Person:
    user = User(username=f"ps_{next(_seq)}", password=generate_password_hash("x"), role=role, team=team, name=name,
                is_active=True, production_part=part, production_lead=lead)
    db_session.add(user)
    db_session.commit()
    return Person(user.id, user.username, user.role)


def _login(client, user: Person) -> None:
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    # 전체 화면 시트의 공정 단추는 태블릿(foms_ptr=coarse)에서만 그린다(PC 보기 전용, 설계서 2026-11-21-production-pc-viewer §5)
    client.set_cookie("foms_ptr", "coarse", domain="localhost")


def _order(n: int = 3, *, steps_done: tuple[str, ...] = (), extra: dict | None = None, run: bool = True) -> int:
    """제작 중(지금 회차 있음) 가짜 주문 — 회차 없는 제작대기 주문은 첫 카드가 제작을 시작해 버전이 오르므로(2026-11-23
    §4-8 B6), 공정 칸 동기화의 버전 계약을 보는 이 파일은 제작 중 주문으로 본다. 첫 카드 제작 시작은
    ``test_production_part_claim_rules.py``."""
    prefix = f"s{next(_seq)}"
    files = [{"key": f"{prefix}/d{j}.png", "filename": f"d{j}.png", "sheet_id": f"{prefix}-s{j}"} for j in range(n)]
    steps = [{"key": k, "label": k, "done": k in steps_done, "at": None, "by_name": "손" if k in steps_done else None}
             for k in ("cut", "edge", "assemble", "inspect")]
    sd = {"workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": "동기화고객"}},
          "drawing_current_files": files, "production": {"steps": steps}, **(extra or {})}
    order = Order(received_date=get_today_kst().isoformat(), customer_name="동기화고객", phone="010-0000-0000",
                  address="서울", product="거실장", status="PRODUCTION", is_erp_order=True, erp_stage_code="PRODUCTION",
                  structured_data=sd)
    db_session.add(order)
    db_session.commit()
    if run:
        db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
        db_session.commit()
    return order.id


def _fresh(oid: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, oid)


def _keys(oid: int) -> list[str]:
    return [f["key"] for f in _fresh(oid).structured_data["drawing_current_files"]]


def _step(oid: int, key: str) -> dict:
    return next(s for s in _fresh(oid).structured_data["production"]["steps"] if s["key"] == key)


def _mark(client, oid: int, j: int, part: str, action: str, seen: str):
    return client.post(ONE, json={"order_id": oid, "drawing_key": _keys(oid)[j], "part": part, "action": action,
                                  "seen": seen})


def _finish(client, oid: int, j: int, part: str):
    assert _mark(client, oid, j, part, "take", "none").status_code == 200
    return _mark(client, oid, j, part, "done", "need")


def _step_events(oid: int) -> list[OrderEvent]:
    return (db_session.query(OrderEvent).filter_by(order_id=oid, event_type="PRODUCTION_STEP_CHECKED")
            .order_by(OrderEvent.id).all())


def _seed_mark(oid: int, key: str, part: str, state: str, name: str = "김재단") -> None:
    now = now_utc_naive()
    db_session.add(ProductionPartMark(order_id=oid, drawing_key=key, part=part, state=state, done_by_name=name,
                                      done_at=now, updated_at=now))
    db_session.commit()


# --------------------------------------------------------------------------- #
# 순수 계산
# --------------------------------------------------------------------------- #
def test_pure_rules_only_parts_with_rows_and_never_on_zero_drawings():
    sd = {"drawing_current_files": [{"key": "a"}, {"key": "b"}]}
    row = lambda key, part, state: SimpleNamespace(drawing_key=key, part=part, state=state, done_by_name="x",
                                                   done_at=None)
    assert part_steps_after(sd, []) == {}  # 카드로 안 일한 주문은 건드리지 않는다
    # 2026-11-23 §4-2 B5′: NONE 줄만 있는 파트(맡았다 취소)는 카드를 안 쓴 것 — 건드리지 않는다. 옛 key 라도 NONE 이 아니면 표지
    assert part_steps_after(sd, [row("old", "edge", "NONE")]) == {}
    assert part_steps_after(sd, [row("old", "edge", "NEED")]) == {"edge": False}
    assert part_steps_after(sd, [row("a", "cut", "BASIC"), row("b", "cut", "DONE")]) == {"cut": True}
    assert part_steps_after(sd, [row("a", "edge", "BASIC"), row("b", "edge", "DONE")]) == {"edge": False}
    assert part_steps_after({"drawing_current_files": []}, [row("a", "cut", "DONE")]) == {}
    on = {"production": {"steps": [{"key": "cut", "done": True}]}, **sd}
    assert plan_part_step_changes(on, [row("a", "cut", "DONE"), row("b", "cut", "DONE")]) == []  # 이미 켜짐 → 바꿈 0


# --------------------------------------------------------------------------- #
# 표시 API 길
# --------------------------------------------------------------------------- #
def test_all_drawings_done_turns_step_on_once_with_last_person(client):
    oid = _order(3)
    _login(client, _user("박재단", part="cut"))
    for j in range(2):
        resp = _finish(client, oid, j, "cut")
        assert resp.status_code == 200 and resp.get_json()["data"]["order_step"] is None
    assert _step(oid, "cut")["done"] is False and _fresh(oid).mutation_version == 1  # 2/3 — 칸 · 버전 그대로
    _login(client, _user("김재단", part="cut"))
    resp = _finish(client, oid, 2, "cut")
    assert resp.get_json()["data"]["order_step"] == {"order_id": oid, "key": "cut", "done": True}
    cut = _step(oid, "cut")
    assert cut["done"] is True and cut["by_name"] == "김재단" and cut["at"]
    assert _fresh(oid).mutation_version == 2  # 한 번만 +1
    events = _step_events(oid)
    assert len(events) == 1 and events[0].payload["via"] == "part_marks" and events[0].payload["key"] == "cut"
    assert _step(oid, "edge")["done"] is False  # 다른 파트 칸은 그대로


def test_cut_basic_two_plus_done_one_turns_on_and_undo_turns_off(client):
    oid = _order(3)
    _login(client, _user("김재단", part="cut"))
    data = client.post(BULK, json={"part": "cut", "seen": "none", "items": [
        {"order_id": oid, "drawing_key": k} for k in _keys(oid)[:2]]}).get_json()["data"]
    assert data["order_steps"] == []
    assert _finish(client, oid, 2, "cut").get_json()["data"]["order_step"]["done"] is True
    assert _step(oid, "cut")["done"] is True
    undo = _mark(client, oid, 0, "cut", "undo", "basic")
    assert undo.get_json()["data"]["order_step"] == {"order_id": oid, "key": "cut", "done": False}
    cut = _step(oid, "cut")
    assert (cut["done"], cut["at"], cut["by_name"]) == (False, None, None)
    assert _fresh(oid).mutation_version == 3 and [e.payload["done"] for e in _step_events(oid)] == [True, False]


def test_bulk_turns_on_only_orders_whose_all_drawings_finished(client):
    full, partial = _order(2), _order(3)
    _login(client, _user("김재단", part="cut"))
    items = [{"order_id": full, "drawing_key": k} for k in _keys(full)]
    items += [{"order_id": partial, "drawing_key": k} for k in _keys(partial)[:2]]
    data = client.post(BULK, json={"part": "cut", "seen": "none", "items": items}).get_json()["data"]
    assert data["order_steps"] == [{"order_id": full, "key": "cut", "done": True}]
    assert _step(full, "cut")["done"] is True and _fresh(full).mutation_version == 2
    assert _step(partial, "cut")["done"] is False and _fresh(partial).mutation_version == 1


def test_assemble_unpicked_drawing_keeps_step_off_d57(client):
    """카드를 쓴 파트에서 아무도 안 고른 장 = '아직'(D57) — 1/3 · 2/3 끝이면 칸은 꺼진 채(바꿈 없음).
    엣지는 2026-12-10 부터 보기만이라 조립으로 본다."""
    oid = _order(3)
    _login(client, _user("최조립", part="assemble"))
    assert _mark(client, oid, 0, "assemble", "take", "none").get_json()["data"]["order_step"] is None  # 꺼진 칸 그대로
    assert _mark(client, oid, 0, "assemble", "done", "need").get_json()["data"]["order_step"] is None  # 1/3 끝 — 그대로
    _finish(client, oid, 1, "assemble")
    assert _step(oid, "assemble")["done"] is False  # 아직 1장 남음 — 바꿈 없음
    assert _step_events(oid) == []


def test_edge_is_view_only_marks_and_steps_refuse_with_403(client):
    """엣지는 보기만(사장님 2026-12-10) — 파트 표시 API 는 PART_VIEW_ONLY, 공정 칸 API 는 STEP_VIEW_ONLY 로 막고 아무것도 안 쓴다."""
    oid = _order(2)
    _login(client, _user("최엣지", part="edge"))
    resp = _mark(client, oid, 0, "edge", "take", "none")
    assert resp.status_code == 403 and resp.get_json()["data"]["code"] == "PART_VIEW_ONLY"
    assert db_session.query(ProductionPartMark).filter_by(order_id=oid).count() == 0
    _login(client, _user("관리", team="CS", role="ADMIN", lead=False))
    resp = client.post(f"/api/orders/{oid}/production/steps", json={"key": "edge", "done": True})
    assert resp.status_code == 403 and resp.get_json()["data"]["code"] == "STEP_VIEW_ONLY"
    assert _step(oid, "edge")["done"] is False and _step_events(oid) == []


def test_hand_checked_step_blocks_card_of_that_part(client):
    """2026-11-23 §4-2 B5′(칸 먼저 → 카드): 카드를 안 쓴 파트에 손으로 켠 칸이 있으면 그 파트 카드 쓰기는 409
    ``STEP_SET_BY_HAND`` — 2026-11-13 판은 맡기만 해도 손으로 켠 칸이 꺼졌다. 대조군: 다른 파트 카드는 그대로 된다."""
    oid = _order(3, steps_done=("assemble",))  # 사무실이 손으로 켜 둔 칸(by_name "손") — 엣지는 보기만이라 조립으로
    _login(client, _user("최조립", part="assemble"))
    take = _mark(client, oid, 0, "assemble", "take", "none")
    body = take.get_json()
    assert take.status_code == 409 and body["data"]["code"] == "STEP_SET_BY_HAND"
    assert body["error"] == "손이 작업 시트에서 조립 칸을 작업 완료 처리했어요. 다시 해야 하면 손에게 말해 주세요."
    assert _step(oid, "assemble")["done"] is True and _step_events(oid) == []
    assert db_session.query(ProductionPartMark).filter_by(order_id=oid).count() == 0
    _login(client, _user("김재단", part="cut"))
    assert _mark(client, oid, 0, "cut", "take", "none").status_code == 200  # 대조군


def test_control_no_marks_manual_step_stays_and_version_unchanged(client):
    manual = _order(2, steps_done=("cut", "edge"))
    other = _order(2)
    _login(client, _user("이조립", part="assemble"))
    _finish(client, other, 0, "assemble")  # 남의 주문 · 칸이 안 바뀌는 쓰기
    assert _fresh(other).mutation_version == 1
    sd = _fresh(manual).structured_data
    assert [s["done"] for s in sd["production"]["steps"]] == [True, True, False, False]
    assert _fresh(manual).mutation_version == 1


# --------------------------------------------------------------------------- #
# 도면 쓰기 셋
# --------------------------------------------------------------------------- #
def _drawing_order(*, assignee: int, current: int = 1, status: str = "CONFIRMED", history=None,
                   items: list | None = None, file_items: list | None = None) -> int:
    oid = _order(current, extra={
        "drawing_status": status,
        "assignments": {"drawing_assignee_user_ids": [assignee]},
        "parties": {"customer": {"name": "동기화고객"}, "manager": {"name": "영업동기"}},
    })
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    if file_items:
        for f, uids in zip(sd["drawing_current_files"], file_items):
            f["item_uids"] = uids
    if items is not None:
        sd["items"] = items
    sd["drawing_transfer_history"] = history if history is not None else [
        {"action": "TRANSFER", "by_user_id": assignee, "transferred_at": "2026-11-01 00:00:00",
         "files": sd["drawing_current_files"]}]
    order.structured_data = sd
    db_session.commit()
    return oid


def test_hotfix_transfer_new_key_turns_part_step_off(client):
    drawer = _user("도면", team="DRAWING")
    oid = _drawing_order(assignee=drawer.id)
    _login(client, _user("김재단", part="cut"))
    _finish(client, oid, 0, "cut")
    assert _step(oid, "cut")["done"] is True
    version = _fresh(oid).mutation_version
    _login(client, drawer)
    # 2026-11-25 D2: 생산 단계 수정본은 메모 · 고른 도면 · 보내기 전 확인(재단 끝난 도면 — ack)을 싣는다.
    resp = client.post(f"/api/orders/{oid}/transfer-drawing", json={
        "files": [{"key": f"orders/{oid}/drawing_wizard/exports/fix.png", "filename": "fix.png",
                   "replace_of": _keys(oid)[0]}], "note": "치수 고침", "ack_worked": acked_idents(oid)})
    assert resp.status_code == 200, resp.get_json()
    assert _keys(oid) == [f"orders/{oid}/drawing_wizard/exports/fix.png"]  # 한 장 교체(바로 반영)
    cut = _step(oid, "cut")
    assert (cut["done"], cut["by_name"]) == (False, None)
    assert _fresh(oid).mutation_version == version + 1  # 전달 쓰기 한 번 — 동기화가 따로 올리지 않는다
    last = _step_events(oid)[-1]
    assert last.payload["trigger"] == "drawing_transfer" and last.payload["done"] is False


def test_hotfix_transfer_replacing_every_drawing_turns_hand_step_off(client):
    """2026-11-25 D2 로 뜻이 바뀜(사장님 답 Q13 "고친 도면만 다시 할 일로"): 손으로 켠 칸(카드 0장)도 고친 도면이 오면 풀린다.
    한 장뿐인 도면을 고쳐 안 바뀐 장이 없으면 풀어 쓸 줄이 없어 칸만 끈다(전에는 손 값을 그대로 둬 새 판도 완료로 보였다).
    안 바뀐 장이 있는 경우(그 장은 완료로 남음)는 ``test_drawing_fix_transfer_writes.py``."""
    drawer = _user("도면", team="DRAWING")
    oid = _drawing_order(assignee=drawer.id)
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["production"]["steps"][0].update(done=True, by_name="사무실")
    order.structured_data = sd
    db_session.commit()
    _login(client, drawer)
    assert client.post(f"/api/orders/{oid}/transfer-drawing", json={
        "files": [{"key": f"orders/{oid}/drawing_wizard/exports/fix.png", "filename": "fix.png", "replace_of": _keys(oid)[0]}],
        "note": "치수 고침", "ack_worked": acked_idents(oid)}).status_code == 200
    assert _step(oid, "cut")["done"] is False
    last = _step_events(oid)[-1]
    assert last.payload["trigger"] == "drawing_transfer" and last.payload["done"] is False


def test_control_drawing_stage_transfer_keeps_manual_step(client):
    """대조: 생산 · 시공 단계가 아니면 공정 칸을 건드리지 않는다(지금 그대로)."""
    drawer = _user("도면", team="DRAWING")
    oid = _drawing_order(assignee=drawer.id)
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["production"]["steps"][0].update(done=True, by_name="사무실")
    sd["workflow"]["stage"] = "DRAWING"
    order.structured_data, order.erp_stage_code = sd, "DRAWING"
    db_session.commit()
    _login(client, drawer)
    assert client.post(f"/api/orders/{oid}/transfer-drawing", json={
        "files": [{"key": f"orders/{oid}/drawing_wizard/exports/fix.png", "filename": "fix.png"}]}).status_code == 200
    assert _step(oid, "cut")["done"] is True and _step(oid, "cut")["by_name"] == "사무실"
    assert _step_events(oid) == []


def test_item_cancel_after_confirm_leaves_all_finished_turns_on(client):
    sales = _user("영업동기", team="SALES", role="MANAGER")
    oid = _drawing_order(assignee=sales.id, current=2, items=[
        {"uid": UID_A, "product_name": "여닫이장"}, {"uid": UID_B, "product_name": "슬라이딩장"}],
        file_items=[[UID_A], [UID_B]])
    _login(client, _user("김재단", part="cut"))
    _finish(client, oid, 0, "cut")
    assert _step(oid, "cut")["done"] is False  # 2장 중 1장
    _login(client, sales)
    resp = client.post(f"/api/orders/{oid}/items/{UID_B}/cancel", json={"reason": "customer_change"})
    assert resp.status_code == 200, resp.get_json()
    assert len(_keys(oid)) == 1
    cut = _step(oid, "cut")
    assert (cut["done"], cut["by_name"]) == (True, "김재단")
    assert _step_events(oid)[-1].payload["trigger"] == "item_cancel_after_confirm"


def test_cancel_transfer_restores_finished_drawings_turns_on(client):
    admin = _user("관리", team="CS", role="ADMIN")
    oid = _order(1)
    old_key = _keys(oid)[0]
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    old_files = list(sd["drawing_current_files"])
    sd["drawing_current_files"] = [{"key": f"orders/{oid}/drawing_wizard/exports/new.png", "filename": "new.png"}]
    sd["drawing_status"] = "TRANSFERRED"
    sd["drawing_transfer_history"] = [{"action": "TRANSFER", "by_user_id": admin.id, "files":
                                       sd["drawing_current_files"], "previous_current_files": old_files}]
    order.structured_data = sd
    db_session.commit()
    _seed_mark(oid, old_key, "cut", "DONE")
    _login(client, admin)
    resp = client.post(f"/api/orders/{oid}/cancel-transfer", json={})
    assert resp.status_code == 200, resp.get_json()
    assert _keys(oid) == [old_key]
    assert _step(oid, "cut")["done"] is True and _step(oid, "cut")["by_name"] == "김재단"
    assert _step_events(oid)[-1].payload["trigger"] == "drawing_transfer_cancel"


# --------------------------------------------------------------------------- #
# 권한 — 파트 계정의 공정 칸 직접 쓰기
# --------------------------------------------------------------------------- #
def test_part_account_cannot_write_order_steps(client):
    oid = _order(1)
    _login(client, _user("김재단", part="cut"))
    resp = client.post(f"/api/orders/{oid}/production/steps", json={"key": "assemble", "done": True})
    body = resp.get_json()
    assert resp.status_code == 403 and body["data"]["code"] == "PART_ACCOUNT_USE_CARDS"
    assert body["error"] == "공정은 도면에서 작업해요"
    assert _step(oid, "assemble")["done"] is False and _fresh(oid).mutation_version == 1
    assert [steps_read(client, oid)[k] for k in ("locked", "locked_note")] == [True, "공정은 도면에서 작업해요"]


# CS 직원은 2026-11-21 부터 생산을 보기만 한다(설계서 production-pc-viewer §13 결정 2) — 대조군은 파트 없는 생산 매니저로 바꿨다.
# 2026-11-24(설계서 2026-11-23 '승인 때 고친 것' 5): 공정 칸 손 체크는 반장 · 관리자만 — 생산팀 대조군은 반장으로 체크한 계정.
@pytest.mark.parametrize("team,role,part", [("PRODUCTION", "STAFF", None), ("CS", "ADMIN", "cut"),
                                            ("PRODUCTION", "ADMIN", "cut"), ("PRODUCTION", "MANAGER", None)])
def test_control_non_part_accounts_still_write_steps(client, team, role, part):
    oid = _order(0)  # 도면 0장 — 도면이 있으면 켜기는 누구든 409(사장님 2026-11-27 "도면이 주, 작업 시트는 보기"); 여기는 권한 대조군
    _login(client, _user("대조", team=team, role=role, part=part, lead=role != "ADMIN"))
    resp = client.post(f"/api/orders/{oid}/production/steps", json={"key": "assemble", "done": True})
    assert resp.status_code == 200, resp.get_json()
    assert _step(oid, "assemble")["done"] is True
    assert steps_read(client, oid)["locked"] is False


@pytest.mark.parametrize("role", ["STAFF", "MANAGER"])
def test_production_account_without_parts_or_lead_cannot_write_steps(client, role):
    """파트도 반장도 아닌 생산팀 = 공정 칸 403 ``LEAD_REQUIRED`` · 새 글 하나 · 쓰기 0(설계서 2026-11-23 '승인 때 고친 것' 5)."""
    oid = _order(1)
    _login(client, _user("최보기", role=role))
    resp = client.post(f"/api/orders/{oid}/production/steps", json={"key": "assemble", "done": True})
    assert resp.status_code == 403 and resp.get_json() == {
        "success": False, "data": {"code": "LEAD_REQUIRED"}, "error": "반장으로 지정된 계정만 작업할 수 있어요."}
    assert _step(oid, "assemble")["done"] is False and _fresh(oid).mutation_version == 1
    got = steps_read(client, oid)
    assert got["locked"] is True and got["locked_note"] == "반장으로 지정된 계정만 작업할 수 있어요."


# --------------------------------------------------------------------------- #
# 시트 렌더 — 전체 화면(도면 0장 — 도면 있으면 보기 줄, 2026-11-27 "도면이 주" · test_production_steps_view_only_1127)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("url,n", [("/erp/production/sheet/{oid}", 0)])  # 옆 시트(tablet-sheet)는 2026-11-27 옛 보드와 함께 지움
def test_sheet_step_buttons_read_only_for_part_account(client, url, n):
    oid = _order(n, steps_done=("cut",))
    _login(client, _user("김재단", part="cut"))
    soup = BeautifulSoup(client.get(url.format(oid=oid)).get_data(as_text=True), "html.parser")
    buttons = soup.select("[data-foms-sheet-step]")  # 엣지는 보기만 — 칸 셋(2026-12-10)
    # 진짜 disabled 없이 aria-disabled — 누르면 잠금 글을 알린다(2026-11-22, test_production_sheet_tap_explains)
    assert len(buttons) == 3 and all(not b.has_attr("disabled") and b.get("aria-disabled") == "true" and "is-locked" in b["class"]
                                     for b in buttons)
    note = soup.select("[data-foms-sheet-steps-locked]")
    assert len(note) == 1 and note[0].get_text(strip=True) == "공정은 도면에서 작업해요"
    assert soup.select("[data-foms-sheet-defect-toggle]") and not soup.select('[data-tablet-sheet-action="production-hold"]')  # [보류]는 반장 · 관리자만(G10)


@pytest.mark.parametrize("url,n", [("/erp/production/sheet/{oid}", 0)])  # 옆 시트(tablet-sheet)는 2026-11-27 옛 보드와 함께 지움
def test_sheet_step_buttons_read_only_for_production_account_without_lead(client, url, n):
    oid = _order(n)
    _login(client, _user("최보기"))
    soup = BeautifulSoup(client.get(url.format(oid=oid)).get_data(as_text=True), "html.parser")
    buttons = soup.select("[data-foms-sheet-step]")  # 엣지는 보기만 — 칸 셋(2026-12-10)
    assert len(buttons) == 3 and all(b.get("aria-disabled") == "true" and "is-locked" in b["class"] for b in buttons)
    note = soup.select("[data-foms-sheet-steps-locked]")
    assert len(note) == 1 and note[0].get_text(strip=True) == "반장으로 지정된 계정만 작업할 수 있어요."
    assert soup.select("[data-foms-sheet-defect-toggle]") and not soup.select('[data-tablet-sheet-action="production-hold"]')  # [보류]는 반장 · 관리자만(G10)


@pytest.mark.parametrize("url,n", [("/erp/production/sheet/{oid}", 0)])  # 옆 시트(tablet-sheet)는 2026-11-27 옛 보드와 함께 지움
@pytest.mark.parametrize("team,role", [("PRODUCTION", "STAFF"), ("CS", "ADMIN")])
def test_control_sheet_step_buttons_unchanged(client, url, n, team, role):
    oid = _order(n)
    _login(client, _user("대조", team=team, role=role, part="cut" if role == "ADMIN" else None, lead=role != "ADMIN"))
    soup = BeautifulSoup(client.get(url.format(oid=oid)).get_data(as_text=True), "html.parser")
    buttons = soup.select("[data-foms-sheet-step]")  # 엣지는 보기만 — 칸 셋(2026-12-10)
    assert len(buttons) == 3 and not any(b.has_attr("disabled") or b.has_attr("aria-disabled") for b in buttons)
    assert not soup.select("[data-foms-sheet-steps-locked]") and "is-locked" not in str(soup)


# --------------------------------------------------------------------------- #
# 칸이 바뀌는 쓰기의 쿼리 수(안 바뀌는 쓰기는 test_production_part_marks_api.py 의 기존 상한 그대로)
# --------------------------------------------------------------------------- #


#: 실측(2026-11-13, SQLite 레인): 칸을 켜는 한 장 쓰기 = 15 — 안 바뀌는 쓰기 6 + 동기화 9(주문 다시 잠금 · 공정 이벤트 ·
#: structured_data 저장 훅 3(일정 날짜 · 설정 · 주문 다시 읽기 — 지금 공정 API 도 같다) · 주문 UPDATE · 영수증 · 읽기 자원).
STEP_CHANGE_ONE_CAP = 16
#: 실측: 칸을 켜는 일괄 — 주문 1 = 14, 주문 10 = 23. 주문 잠금 · 주문 UPDATE · 공정 이벤트는 한 번이고, 바뀐 주문마다
#: 영수증 읽기 자원 1줄(엔진 ``execute_order_mutation`` 몫)만 는다 → 차이 ≤ 바뀐 주문 수 - 1 + 2 · 절대 ≤ 26.
STEP_CHANGE_BULK_SLACK = 2
STEP_CHANGE_BULK_ABS_CAP = 26


def test_step_changing_write_query_counts(client):
    _login(client, _user("김재단", part="cut"))
    one = _order(1)
    assert _mark(client, one, 0, "cut", "take", "none").status_code == 200
    resp, n_one = _count(lambda: _mark(client, one, 0, "cut", "done", "need"))
    assert resp.get_json()["data"]["order_step"]["done"] is True and n_one <= STEP_CHANGE_ONE_CAP, n_one

    small, big = [_order(5)], [_order(5) for _ in range(10)]

    def _items(orders):
        return [{"order_id": o, "drawing_key": k} for o in orders for k in _keys(o)]

    items_small, items_big = _items(small), _items(big)
    resp_s, q_small = _count(lambda: client.post(BULK, json={"part": "cut", "seen": "none", "items": items_small}))
    resp_b, q_big = _count(lambda: client.post(BULK, json={"part": "cut", "seen": "none", "items": items_big}))
    assert len(resp_s.get_json()["data"]["order_steps"]) == 1 and len(resp_b.get_json()["data"]["order_steps"]) == 10
    assert q_big - q_small <= 9 + STEP_CHANGE_BULK_SLACK and q_big <= STEP_CHANGE_BULK_ABS_CAP, (q_small, q_big)


def test_same_clock_tick_last_person_is_the_one_who_just_finished(client, monkeypatch):
    """시계 눈금이 같아도(모든 쓰기가 같은 시각) 마지막 장을 끝낸 사람이 칸에 적힌다 — 흔들리던 시험의 원인 고정."""
    import foms.services.production.part_mark_write as part_mark_write  # 쓰기 몸통이 옮겨 간 곳(2026-11-23 §7)

    frozen = now_utc_naive()
    monkeypatch.setattr(part_mark_write, "now_utc_naive", lambda: frozen)
    oid = _order(3)
    _login(client, _user("박재단", part="cut"))
    for j in range(2):
        assert _finish(client, oid, j, "cut").status_code == 200
    _login(client, _user("김재단", part="cut"))
    assert _finish(client, oid, 2, "cut").get_json()["data"]["order_step"]["done"] is True
    assert _step(oid, "cut")["by_name"] == "김재단"


def test_pure_last_person_tie_break_on_identical_done_at():
    """같은 ``done_at`` — 저장 전(id 없음) 줄이 가장 늦고, 저장된 줄끼리는 id 큰 쪽이 늦다(줄 차례와 무관)."""
    at = now_utc_naive()
    sd = {"drawing_current_files": [{"key": "a"}, {"key": "b"}, {"key": "c"}]}
    row = lambda key, name, rid: SimpleNamespace(drawing_key=key, part="cut", state="DONE", done_by_name=name,
                                                 done_at=at, id=rid)
    pending_first = [row("c", "김재단", None), row("a", "박재단", 7), row("b", "박재단", 8)]
    assert plan_part_step_changes(sd, pending_first)[0].by_name == "김재단"
    assert plan_part_step_changes(sd, list(reversed(pending_first)))[0].by_name == "김재단"
    stored = [row("a", "최재단", 9), row("b", "박재단", 3), row("c", "이재단", 5)]
    assert plan_part_step_changes(sd, stored)[0].by_name == "최재단"
    assert plan_part_step_changes(sd, list(reversed(stored)))[0].by_name == "최재단"
