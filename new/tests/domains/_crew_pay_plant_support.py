"""시공비 시험이 함께 쓰는 자료: 주문 · 설정 · 한 달치 줄을 심는다. 이름 · 주소 · 단가는 모두 꾸민 값이다."""
from __future__ import annotations

import io
import zipfile
from contextlib import contextmanager
from datetime import datetime
from types import SimpleNamespace

from sqlalchemy import event
from sqlalchemy.orm import Session

from db import db_session
from models import (
    Order,
    OrderScheduleDate, User,
)
from tests.domains._installer_pay_support import AS_DAY, D, M
from tests.support.session_login import login_user
from tests.domains._crew_pay_money_support import (
    TODAY,
    answer,
    boom,
    config,
    plain,
    step,
    user,
)



def item(name="붙박이장", width="3000", **kw) -> dict:
    return {"product_name": name, "spec_width": width, **kw}


def order(name="손님", *items, day=D, workers=("김일",), status="COMPLETED", sd=None, **kw) -> int:
    body = {"items": list(items) or [item()], "schedule": {"construction": {"date": day}},
            "shipment": {"construction_workers": list(workers)}}
    for key, value in (sd or {}).items():
        body[key] = {**body[key], **value} if isinstance(body.get(key), dict) else value
    row = Order(**{"received_date": "2026-11-01", "customer_name": name, "phone": "010-0000-0000",
                   "address": "가짜시 어딘가 1", "product": "붙박이장", "status": status, "is_erp_order": True,
                   "structured_data": body, **kw})
    db_session.add(row)
    db_session.commit()
    return int(row.id)


def as_order(name="에이에스", day=AS_DAY, workers=("김일",), status="AS_RECEIVED", **sd) -> int:
    return order(name, item(), day="2026-05-02", workers=workers, status=status,
                 sd={"schedule": {"as_visit": {"date": day}, "construction": {"date": "2026-05-02"}}, **sd})


def as_case(cid, visit=AS_DAY, **kw) -> dict:
    return {"cycle_id": cid, "transitions": [{"command": "AS_SCHEDULE", "payload": {"visit_date": visit}}], **kw}


def save_settings(service, actor=1, **over):
    cfg = {**config(), "origin": {"lat": 37.5, "lng": 127.0, "address": "가짜시 본사 1"}, **over}
    version = service("settings").load_settings(db_session)[0]
    said = step(service("settings").save_settings, db_session, cfg, base_version=version, actor_user_id=actor)
    assert "오류" not in said, said
    return said


SNAP = {"item_name": "붙박이장", "item_units": "10"}


def plant_month(service) -> SimpleNamespace:
    """한 달에 있을 수 있는 줄을 한 벌씩 심는다(시공 · 나누기 · 지방 · AS · 재시공 · 직접 넣은 줄 · 입력 행 여덟 가지)."""
    user()
    save_settings(service)
    ids = SimpleNamespace()
    ids.two = order("둘이", item(), item("하프장", "1500"), workers=("김일", "이이"))
    ids.small = order("작은집", item(width="600"), workers=("김일",), day="2026-12-04")
    ids.far = order("먼집", item(), workers=("이이",), day="2026-12-05")
    ids.blind = order("못잰집", item(), workers=("박삼",), day="2026-12-05")
    ids.none = order("이름없는집", item(), item("이름모를것"), workers=())
    ids.odd = order("모르는분", item(), workers=("없는분", "외주팀"))
    ids.gone = order("취소", item(), status="CANCELLED")
    ids.draft = order("초안", item(), status="DRAFT")
    ids.trash = order("휴지통", item(), deleted_at=datetime(2026, 12, 2))
    ids.wait = order("아직", item(), status="CONSTRUCTION", day="2026-12-28", workers=("최사",))
    ids.region = order("지방", item(), day="2026-12-11", workers=("이이",), is_regional=True,
                       shipping_scheduled_date="2026-12-10")
    ids.fix = order("고칠집", item(), item("하프장", "1500"), item("리폼", "2400"), day="2026-12-07", workers=("김일",))
    ids.sized = order("크기", item("공틀", "1500"), item("홈바", "600"), item("이전", "2400"), day="2026-12-08",
                      workers=("박삼",))
    ids.remake = order("다시", item(), item("하프장", "1500"), day="2026-12-09", workers=("김일",), sd={"remake": {"cycles": [
        {"cycle_id": "r1", "no": 1, "status": "DONE", "items": [{"ref": "idx:0", "name": "붙박이장"}], "reason": "흠집",
         "visit": {"date": "2026-12-15", "workers": ["김하나", "이이"]}, "pay": {"amount": 33_333}},
        {"cycle_id": "r2", "no": 2, "status": "OPEN", "items": [{"ref": "idx:1", "name": "하프장"}],
         "first": {"day": "2026-12-09", "workers": ["김일"]}, "visit": {"date": "2026-12-16", "workers": ["박삼"]}},
        {"cycle_id": "r3", "no": 3, "status": "RECEIVED", "items": [{"uid": "u9", "name": "장"}, "이상한 값"]},
        {"cycle_id": "r4", "no": 4, "status": "CANCELLED", "visit": {"date": "2026-12-17", "workers": ["김일"]}},
        "이상한 값"]}})
    ids.a_free = as_order("무상", shipment={"as_billing": {"type": "free"}, "as_content": "<p>문  닫힘</p>"})
    ids.a_paid = as_order("유상", workers=("최에이", "이이"), shipment={"as_billing": {"type": "paid", "amount": 44_000}})
    ids.a_none = as_order("빈칸", workers=(), day="2026-12-12")
    ids.a_many = as_order("여러번", workers=("김일", "박삼"), shipment={"main_installers": ["김일"]}, as_lifecycle={
        "current_cycle_id": "c2", "cycles": [as_case("c1", "2026-11-02", billing_snapshot={"type": "undecided"}),
                                             as_case("c2", installer_fault={"value": True}), "이상한 값"]})
    ids.a_quit = as_order("헛걸음", day="2026-12-13", as_lifecycle={"current_cycle_id": "c1", "cycles": [
        as_case("c1", "2026-12-13", no_visit={"at": "x"})]})
    ids.acts = []
    put = service("entries").create_entry
    first = {"work_date": D, "worker_name": "김일"}
    fix = {"work_date": "2026-12-07", "worker_name": "김일", "order_id": ids.fix, "snapshot": SNAP, "reason": "협의"}
    for payload in (
        {**first, "kind": "EXTRA", "extra_key": "ladder", "qty": "1.5", "unit_price": "3,333", "reason": "사다리"},
        {**first, "kind": "EXTRA", "extra_key": "etc", "amount": 700, "order_id": ids.two, "item_ref": "idx:0"},
        {**fix, "kind": "OVERRIDE", "override_target": "ITEM", "item_ref": "idx:0", "amount": 77_777, "auto_amount": 100_010},
        {**fix, "kind": "OVERRIDE", "override_target": "ITEM", "item_ref": "idx:1", "override_mode": "RATE_UNITS",
         "override_units": "3.33", "override_rate": 1_001, "snapshot": {"item_name": "하프장", "item_units": "5"}},
        {**fix, "kind": "OVERRIDE", "override_target": "ITEM", "item_ref": "idx:9", "amount": 5},
        {**first, "work_date": "2026-12-04", "kind": "OVERRIDE", "override_target": "FILL", "amount": 4_321, "reason": "협의"},
        {**first, "work_date": "2026-12-05", "worker_name": "이이", "kind": "OVERRIDE", "override_target": "FREIGHT",
         "amount": 12_345, "reason": "협의"},
        {"work_date": D, "kind": "DISMISS", "issue_kind": "NO_WORKER", "order_id": ids.none, "item_ref": "idx:0",
         "snapshot": SNAP, "reason": "고객이 함"},
        {"work_date": D, "kind": "WORKER", "order_id": ids.odd, "item_ref": "idx:0", "workers": ["김하나", "박삼"], "snapshot": SNAP},
        {"work_date": "2026-12-08", "kind": "WORKER", "order_id": ids.sized, "item_ref": "idx:1", "cleared": True,
         "snapshot": {"item_name": "홈바", "item_units": "2"}},
        {"work_date": D, "kind": "CATEGORY", "order_id": ids.none, "item_ref": "idx:1", "category": "하프장",
         "snapshot": {"item_name": "이름모를것", "item_units": "10"}},
        {"work_date": AS_DAY, "worker_name": "이이", "kind": "AS_VISIT", "order_id": ids.a_paid, "as_item_key": "as_basic"},
        {"work_date": AS_DAY, "worker_name": "박삼", "kind": "AS_VISIT", "order_id": ids.a_many, "absent": True},
        {"work_date": "2026-12-12", "worker_name": "이이", "slot_worker": "", "kind": "AS_VISIT", "order_id": ids.a_none,
         "amount": 8_888},
        {**first, "kind": "ADVANCE", "amount": 50_000, "reason": "가불"},
        # 거절되는 것들 — 거절 글도 같아야 한다
        {**first, "kind": "EXTRA", "extra_key": "etc", "amount": 700, "order_id": ids.two, "item_ref": "idx:0"},
        {**first, "kind": "EXTRA", "item_ref": "idx:0", "amount": 1},
        {**first, "kind": "EXTRA"},
        {**first, "kind": "OVERRIDE", "override_target": "FILL", "amount": 1},
        {**first, "kind": "OVERRIDE", "override_target": "FILL", "override_mode": "RATE_UNITS", "amount": 1, "reason": "가"},
        {"work_date": D, "kind": "WORKER", "order_id": ids.odd, "item_ref": "idx:0", "workers": ["외주팀"], "snapshot": SNAP},
        {"work_date": D, "kind": "WORKER", "order_id": ids.odd, "item_ref": "idx:0", "workers": ["처음보는분"], "snapshot": SNAP},
        {"work_date": D, "kind": "CATEGORY", "order_id": ids.none, "item_ref": "idx:1", "category": "없는분류", "snapshot": SNAP},
        {"work_date": "2026-13-01", "kind": "ADVANCE", "worker_name": "김일", "amount": 1},
        {**first, "kind": "ADVANCE", "amount": 0},
        {**first, "kind": "EXTRA", "order_id": 9_999, "amount": 1},
        {**first, "kind": "모름"}, None,
    ):
        ids.acts.append(step(lambda p=payload: [None if e is None else service("entries").entry_dict(e)
                                                for e in put(db_session, p, actor_user_id=1)]))
    manual = {"work_date": D, "worker_name": "박삼", "order_id": ids.two, "work_amount": 9_999, "item_name": "직접 넣은 것",
              "units": "1.25", "freight_amount": 2_001}
    for payload in (manual, manual, {**manual, "work_date": "2026-12-20", "units": 0, "freight_amount": 0},
                    {**manual, "order_id": 9_999}, {**manual, "work_amount": -1}):
        ids.acts.append(step(lambda p=payload: service("manual_entries").manual_dict(
            service("manual_entries").create_manual(db_session, p, actor_user_id=1)[0])))
    tick = {"work_date": D, "worker_name": "이이", "order_id": ids.two, "item_ref": "idx:0",
            "snapshot": {"item_name": "붙박이장", "units": 5, "amount": 1}}
    for payload in (tick, tick, {**tick, "order_id": True}, {**tick, "replaces": 9_999}):
        ids.acts.append(step(lambda p=payload: plain(service("line_ticks").create_tick(db_session, p, actor_user_id=1)[0].snapshot)))
    return ids


def see(service, month=M, **kw):
    return answer(service("month_view").month_view, db_session, month, today=TODAY, **kw)


def sheet_text(data: bytes) -> dict:
    """엑셀 바이트 → 속 파일마다 글(만든 시각이 든 파일은 뺀다)."""
    with zipfile.ZipFile(io.BytesIO(data)) as box:
        return {n: box.read(n).decode("utf-8") for n in sorted(box.namelist()) if not n.startswith("docProps")}


def check_all(service, month) -> list:
    closing = service("closing")
    out = []
    for person in see(service, month)["people"]:
        out.append(step(closing.set_check, db_session, {"month": month, "worker_key": person["worker_key"], "checked": True,
                                                        "fingerprint": person["fingerprint"]}, actor_user_id=1, today=TODAY))
    return out


def place(n: int, *, state="success", stored_hash=None, day="2027-02-15", **kw) -> int:
    from foms.services.geocode_helpers import compute_address_hash

    address = f"가짜시 거리로 {n}"
    number = order(f"거리손님{n}", item(), day=day, address=address, lat=36 + n / 100, lng=127.5, geocode_status=state,
                   address_hash=compute_address_hash(address) if stored_hash is None else stored_hash, **kw)
    db_session.query(OrderScheduleDate).filter_by(order_id=number).delete()
    db_session.add(OrderScheduleDate(order_id=number, kind="construction", date=day, source="test"))
    db_session.commit()
    return number


# ── 기사님 폰 · 옛 명세서 글 ─────────────────────────────────────────────────


def _ln(name="붙박이장", amount=30_001, **kw) -> dict:
    return {"item_name": name, "amount": amount, "units": 3, "unit_price": 10_001, "order_id": 1, **kw}


#: 폰 화면이 그릴 수 있는 줄을 한 벌씩 담은 날들.
FULL_DAYS = [
    {"day": "2027-01-05", "units": 6, "units_filled": 5.5, "fill": 0, "lines": [
        _ln(co_workers=[{"worker": "이이"}, {"worker": ""}, "이상한 값"], item_units="6"), _ln("하프장", item_units=""),
        _ln("고친 것", overridden=True), _ln("자수 고친 것", units_overridden=True, item_units="7", co_workers=[{"worker": "박삼"}]),
        _ln("", units=None, order_id=None), _ln("절반", remake_half=True, unit_price=None), _ln("보류", None, order_id=None),
        _ln("확인", checks=["NO_WORKER"]), _ln("시공비 아님", None, counts_for_day=False), "이상한 값"]},
    # 채움: 한 집 · 여러 집 · 단가가 둘 · 하루 단위 · 채운 자수 없음 · 고친 채움
    {"day": "2027-01-06", "units": 3, "units_filled": 5, "units_floor": 5, "min_units": 5, "fill": 20_002, "lines": [_ln()]},
    {"day": "2027-01-07", "units": 6, "units_filled": 10, "units_floor": 10, "min_units": 5, "fill": 40_004,
     "lines": [_ln(), _ln(order_id=2)]},
    {"day": "2027-01-08", "units": 3, "units_filled": 5, "units_floor": 5, "fill": 20_002,
     "lines": [_ln(units=1), _ln(units=2, unit_price=9_999)]},
    {"day": "2027-01-09", "units": 3, "units_filled": 4.5, "min_units": 4.5, "fill": 15_001, "lines": [_ln()]},
    {"day": "2027-01-11", "units": 5, "units_filled": 5, "min_units": 5, "fill": 7, "lines": [_ln(units=5)]},
    {"day": "2027-01-12", "units": 3, "units_filled": 5, "units_floor": 5, "min_units": 5, "fill": 4_321,
     "fill_overridden": True, "lines": [_ln()]},
    {"day": "2027-01-13", "units": 0, "lines": [], "as_lines": [
        {"worker": "김일", "amount": 7_001, "order_id": 9, "as_content": " 문 닫힘 "}, {"worker": "김일", "amount": 7_001, "absent": True},
        {"worker": "", "amount": 7_001}, {"worker": "김일", "amount": None, "order_id": 10},
        {"worker": "김일", "amount": 7_001, "checks": ["AS_BILLING"]}, "이상한 값"],
     "remake_lines": [{"decided": True, "amount": 33_333, "items": ["붙박이장", "", "하프장"], "order_id": 4},
                      {"decided": True, "amount": 0, "items": []}, {"decided": False, "amount": 5, "order_id": 4}, "이상한 값"]},
    {"day": "2027-01-14", "units": 0, "lines": [], "freight": 12_345, "far_km": 61, "extras": [
        {"amount": 700, "order_id": 2}, {"amount": 0}, {"amount": -300}, "이상한 값"],
     "manuals": [{"item_name": "직접 넣은 것", "work": 9_999, "units": "1.25", "order_id": 5, "freight": 2_001},
                      {"item_name": "", "work": 1, "units": 0}]},
    {"day": "2027-01-15", "units": 0, "lines": [], "freight": 5_005, "units_filled": "글자"},
    {"day": "2027-01-16", "lines": []}, {"lines": [_ln()]}, "이상한 값", {"day": "언젠가", "lines": [_ln(amount="글자")]},
]


def person(**kw) -> dict:
    return {"worker": "김일", "worker_key": "김일", "construction": 300_003, "extras": 400, "freight": 17_350,
            "adjustment": -5_000, "total": 312_753, "units_filled": 41.25, "tax_type": "WITHHOLD_3_3", "pay": 302_433,
            "tax": {"gross": 312_753, "tax_income": 9_382, "tax_local": 938, "vat": 31_275, "net": 302_433}, "days": FULL_DAYS,
            "adjustments": [
                {"amount": -9_000, "source_month": "2026-12", "order_id": 3, "before": 10, "after": 5, "kind": "item",
                 "item_name": "붙박이장"},
                {"amount": 4_000, "source_month": "", "kind": "as"}, {"amount": 0}, "이상한 값", {"amount": 1, "kind": "모름"},
                {"amount": -1_000, "source_month": "2026-12", "kind": "carry"}, {"amount": -2, "kind": "carry", "source_month": "x"},
                {"amount": 3, "source_month": "2026-13", "kind": "day", "before": 1}], **kw}


# ── 설정 ─────────────────────────────────────────────────────────────────────


def _w(name="김일", **kw) -> dict:
    return {"name": name, "aliases": [], "tax_type": "NONE", **kw}


# ── 주소 ─────────────────────────────────────────────────────────────────────


@contextmanager
def broken_commit(error):
    """저장하는 순간에 ``error`` 가 나게 한다."""
    fail = boom(error)
    event.listen(Session, "before_commit", fail)
    try:
        yield
    finally:
        event.remove(Session, "before_commit", fail)


def web(app, who=None):
    """``who`` 로 로그인한 창. 부르면 (번호, 답)을 준다 — 화면은 글, 파일은 속 글까지."""
    client = app.test_client()
    if who:
        login_user(client, db_session.get(User, who))

    def ask(path, body=None, method=None, base="/api/installer-pay", **kw):
        said = client.open(base + path, method=method or ("GET" if body is None else "POST"), json=body, **kw)
        if said.is_json:
            data = said.get_json()
            if isinstance(data.get("error"), dict):
                data["error"].pop("request_id", None)
            return said.status_code, data
        if said.mimetype.endswith("sheet"):
            return said.status_code, said.headers["Content-Disposition"], said.headers["Cache-Control"], sheet_text(said.data)
        return said.status_code, said.get_data(as_text=True)
    return ask
