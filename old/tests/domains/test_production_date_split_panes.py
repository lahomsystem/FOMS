"""날짜 나눔 주문 — 생산 탭 날짜 장에 묶음 날마다 따로 한 줄(설계서 2026-12-17-split-date-production §8-1 · §8-4 · §13).

되돌리면 실패: 6385 꼴(제품 넷 12/16 · 둘 12/17)이 날마다 그 날 제품만 쓴 줄로 선다 · 그 줄 도면은 그 묶음 도면만 ·
도면 카드 띠 열쇠는 그 도면이 보이는 가장 이른 묶음 날 · 날짜 완료 표시가 살아 있는 묶음은 '제작 완료' 칸 ·
음성 대조군 — 나눔이 아닌 주문 7가지는 스위치 켬/끔에서 결과가 한 글자도 다르지 않다.
"""

from __future__ import annotations

import copy
import datetime
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.api.production.orders import _PRODUCTION_STEP_DEFS
from foms.services.production.date_groups import group_files, write_date_done, date_groups
from foms.services.production.date_panes import key_slot
from foms.services.production.my_steps import strip_key
from foms.services.production_home_days import production_home_days
from foms.services.production_home_read_model import build_production_home
from models import Order, User

from tests.support import production_words_complete as complete_words

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"
D15, D16, D17 = datetime.date(2026, 12, 15), datetime.date(2026, 12, 16), datetime.date(2026, 12, 17)
#: 품목 uid 는 36자(uuid 꼴)여야 읽힌다.
U1, U2, U3, U4, U5, U6 = (f"00000000-0000-4000-8000-{n:012d}" for n in range(1, 7))
NAMES_16 = ("붙박이장", "신발장", "화장대", "책상")
NAMES_17 = ("드레스룸", "수납장")


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)  # 기본 켜짐


def _user() -> User:
    user = User(username="date_split_panes", password=generate_password_hash("pw"), role="STAFF", team="PRODUCTION",
                name="날짜나눔", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _item(uid, name, date=None, **extra):
    item = {"uid": uid, "product_name": name, "spec_width": "1200", "quantity": 1, **extra}
    if date is not None:
        item["construction_date"] = date
    return item


def _file(key, *uids):
    entry = {"key": key, "filename": f"{key}.png"}
    if uids:
        entry["item_uids"] = list(uids)
    return entry


def _order(name: str, items, files, order_date="2026-12-16, 2026-12-17", flat="2026-12-16") -> Order:
    sd = {
        "workflow": {"stage": "PRODUCTION"},
        "parties": {"customer": {"name": name, "phone": "010-0000-0000"}},
        "site": {"address_full": f"{name} 사는 곳"},
        "schedule": {"construction": {"date": order_date}},
        "items": items,
        "drawing_current_files": files,
        "production": {"steps": [{"key": k, "label": l, "done": False} for k, l in _PRODUCTION_STEP_DEFS]},
    }
    order = Order(received_date="2026-12-01", customer_name=name, phone="010-0000-0000", address=f"{name} 사는 곳",
                  product=items[0]["product_name"] if items else "", manager_name="관리", status="PRODUCTION",
                  is_erp_order=True, structured_data=sd, erp_stage_code="PRODUCTION", erp_construction_date=flat)
    db_session.add(order)
    db_session.commit()
    return order


def _items_6385():
    return [_item(U1, NAMES_16[0], "2026-12-16"), _item(U2, NAMES_16[1], "2026-12-16"),
            _item(U3, NAMES_16[2], "2026-12-16"), _item(U4, NAMES_16[3], "2026-12-16"),
            _item(U5, NAMES_17[0], "2026-12-17"), _item(U6, NAMES_17[1], "2026-12-17")]


def _files_6385():
    return [_file("k1", U1), _file("k2", U2, U3), _file("k3", U5), _file("k4", U6), _file("k9")]


def _rows_of(days, key, oid):
    pane = next(p for p in days["panes"] if p["key"] == key)
    every = [r for name in ("make_rows", "done_rows", "wait_rows") for r in pane.get(name) or []]
    return [r for r in every if r.get("id") == oid]


def _label_has(row, names) -> bool:
    return all(n in row["v3_product_label"] for n in names)


def test_6385_tomorrow_row_has_four_and_next_day_row_has_two(client):
    user = _user()
    order = _order("나눔고객", _items_6385(), _files_6385())
    rows, stats = build_production_home(db_session, user, today=D15)
    days = production_home_days(rows, D15, past_hidden=stats["past_hidden"])
    (r16,) = _rows_of(days, "2026-12-16", order.id)
    (r17,) = _rows_of(days, "2026-12-17", order.id)
    assert _label_has(r16, NAMES_16) and not any(n in r16["v3_product_label"] for n in NAMES_17)
    assert _label_has(r17, NAMES_17) and not any(n in r17["v3_product_label"] for n in NAMES_16)
    # 그 줄 도면은 그 묶음 도면만(안 이어진 k9 는 두 줄 다)
    files = order.structured_data["drawing_current_files"]
    assert [f["key"] for f in group_files(r16, files)] == ["k1", "k2", "k9"]
    assert [f["key"] for f in group_files(r17, files)] == ["k3", "k4", "k9"]
    # 줄 오른쪽 도면 수도 그 날 몫(주문 전체 5장이 아니라 그 줄 카드 판과 같은 3장)
    assert r16["drawing_label"] == "도면 3장" and r17["drawing_label"] == "도면 3장"
    # 도면 카드 띠 열쇠 — 그 도면이 보이는 가장 이른 묶음 날
    (row,) = [r for r in rows if r["id"] == order.id]
    assert strip_key(row, D15, "k3") == "2026-12-17" and strip_key(row, D15, "k9") == "2026-12-16"
    assert key_slot(row, "k1", D15) == ("2026-12-16", D16)
    assert key_slot(row, None, D15) == ("2026-12-16", D16)  # 도면을 모르면 행이 선 첫 장(지금 값)


def test_6385_today_group_follows_today_rule_and_next_day_row_has_two(client):
    user = _user()
    order = _order("나눔오늘", _items_6385(), _files_6385())
    rows, stats = build_production_home(db_session, user, today=D16)
    days = production_home_days(rows, D16, past_hidden=stats["past_hidden"])
    (r17,) = _rows_of(days, "2026-12-17", order.id)
    assert _label_has(r17, NAMES_17) and not any(n in r17["v3_product_label"] for n in NAMES_16)
    (recent,) = _rows_of(days, "recent", order.id)  # 오늘 묶음은 지금 규칙대로 '지난 7일' 장
    assert _label_has(recent, NAMES_16)
    assert "2026-12-16" not in {p["key"] for p in days["panes"]}  # 오늘 장은 없다(지금 그대로)


def test_date_done_group_stands_in_done_bucket(client):
    user = _user()
    order = _order("나눔완료", _items_6385(), _files_6385())
    sd = copy.deepcopy(order.structured_data)
    first = date_groups(sd)[0]
    write_date_done(sd, first, SimpleNamespace(id=user.id, name=user.name))
    order.structured_data = sd
    db_session.commit()
    rows, _stats = build_production_home(db_session, user, today=D15)
    days = production_home_days(rows, D15)
    (r16,) = _rows_of(days, "2026-12-16", order.id)
    (r17,) = _rows_of(days, "2026-12-17", order.id)
    assert r16["home_view"] == "done" and r16["home_stage"] == complete_words.COMPLETE
    assert r17["home_view"] == "prod"
    assert r16 in next(p for p in days["panes"] if p["key"] == "2026-12-16")["done_rows"]


def _control_orders():
    """설계서 §5 — 날짜 나눔이 아닌 주문 7가지."""
    k = [_file("k1", U1), _file("k2", U2)]
    _order("같은날", [_item(U1, "가", "2026-12-16"), _item(U2, "나", "2026-12-16")], k, order_date="2026-12-16")
    _order("주문날물림", [_item(U1, "가"), _item(U2, "나")], k)  # 주문 날 "16,17" 을 둘 다 물려받음 → 첫 날 하나
    _order("여러날", [_item(U1, "가", "2026-12-16"), _item(U2, "나", "2026-12-16, 2026-12-17")], k)
    _order("도면없음", [_item(U1, "가", "2026-12-16"), _item(U2, "운임", "2026-12-17", no_drawing=True)], k[:1])
    _order("취소", [_item(U1, "가", "2026-12-16"), _item(U2, "나", "2026-12-17", cancel={"reason": "other"})], k)
    _order("도면0장", [_item(U1, "가", "2026-12-16"), _item(U2, "나", "2026-12-17")], [])


def _days_text(user, today):
    rows, stats = build_production_home(db_session, user, today=today)
    assert not any("date_groups" in r or "date_view" in r for r in rows)
    return repr(production_home_days(rows, today, past_hidden=stats["past_hidden"]))


@pytest.mark.parametrize("today", [D15, D16])
def test_negative_control_is_byte_identical_with_switch_on_and_off(client, monkeypatch, today):
    user = _user()
    _control_orders()
    on = _days_text(user, today)
    monkeypatch.setenv(FLAG, "0")
    off = _days_text(user, today)
    assert on == off


def test_switch_off_6385_is_the_old_one_row_per_day(client, monkeypatch):
    monkeypatch.setenv(FLAG, "0")  # 7번째 대조군 — 스위치를 끄면 나눔 주문도 옛 길(줄마다 제품 6개 전부)
    user = _user()
    order = _order("나눔끔", _items_6385(), _files_6385())
    rows, _stats = build_production_home(db_session, user, today=D15)
    assert not any("date_groups" in r for r in rows)
    days = production_home_days(rows, D15)
    for key in ("2026-12-16", "2026-12-17"):
        (row,) = _rows_of(days, key, order.id)
        assert "date_group" not in row and _label_has(row, NAMES_16 + NAMES_17)
    monkeypatch.delenv(FLAG)  # 대조군이 실제로 가르는지 — 같은 주문이 켬에서는 달라진다
    rows_on, _ = build_production_home(db_session, user, today=D15)
    assert repr(production_home_days(rows_on, D15)) != repr(days)


def _factory_order(name: str) -> Order:
    """6385 운영 꼴 — 12/17 제품 장(k3 · k4)만 2공장, 나머지는 1공장(안 이어진 k9 는 두 날 다)."""
    order = _order(name, _items_6385(), _files_6385())
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_factory"] = {"files": {"k3": 2, "k4": 2}}
    order.structured_data = sd
    db_session.commit()
    return order


def _factory_days(user, today, *, group=None):
    from foms.services.production.factory_home import attach_factory_rows
    from foms.services.production.factory_item_chips import attach_item_factory_chips

    rows, stats = build_production_home(db_session, user, today=today)
    attach_factory_rows(rows, viewer=1, group=group)  # 웹 화면과 같은 차례 — 날짜로 나누기 전 주문 한 줄에 단다
    attach_item_factory_chips(rows)
    return rows, production_home_days(rows, today, past_hidden=stats["past_hidden"])


def test_factory_cells_count_only_that_days_drawings(client):
    """운영 2026-12-16: 12/17 줄에 첫날 제품 칩 · '1공장 4장 완료'가 같이 보였다 — 공장 칸도 그 날 몫만."""
    user = _user()
    order = _factory_order("나눔공장")
    rows, days = _factory_days(user, D15)
    (r16,) = _rows_of(days, "2026-12-16", order.id)
    (r17,) = _rows_of(days, "2026-12-17", order.id)
    assert r17["fac_dw"]["pc"] == "1공장 1장 · 2공장 2장"  # k9(1공장) + k3 · k4(2공장)
    assert r16["fac_dw"]["pc"] == "1공장 3장"  # k1 · k2 · k9
    assert [i["name"] for i in r17["fac_items"]] == list(NAMES_17)
    assert all(i["labels"] == ["2공장"] for i in r17["fac_items"])
    assert not any(i["name"] in NAMES_17 for i in r16["fac_items"])
    (whole,) = [r for r in rows if r["id"] == order.id]  # 주문 한 줄(사본의 바탕)은 그대로 주문 전체
    assert whole["fac_dw"]["pc"] == "1공장 3장 · 2공장 2장" and len(whole["fac_items"]) == 6


def test_factory_account_sees_first_day_as_other_factory(client):
    """2공장 계정 — 첫날 몫은 2공장 장이 없어 '1공장 작업' 묶음, 둘째 날은 내 줄."""
    user = _user()
    order = _factory_order("나눔공장계정")
    _rows, days = _factory_days(user, D15, group=2)
    pane16 = next(p for p in days["panes"] if p["key"] == "2026-12-16")
    (r16,) = [r for r in pane16["elsewhere_rows"] if r["id"] == order.id]  # 만들 것 끝 '1공장 작업' 묶음
    (r17,) = _rows_of(days, "2026-12-17", order.id)
    assert r16.get("fac_elsewhere") == "1공장" and not r17.get("fac_elsewhere")
    pane17 = next(p for p in days["panes"] if p["key"] == "2026-12-17")
    assert r17 in pane17["make_rows"]


def test_part_cells_count_only_that_days_drawings(monkeypatch):
    """줄의 "재단 4/6" 도 그 날 몫 도면만 센다(date_group 의 keys 를 part_progress 에 넘긴다)."""
    from foms.services.production import part_holders as ph

    seen = []
    real = ph.part_progress

    def spy(sd, marks, part, **kw):
        seen.append(kw.get("keys"))
        return real(sd, marks, part, **kw)

    monkeypatch.setattr(ph, "part_progress", spy)
    steps = [{"key": k, "label": l, "done": False} for k, l in _PRODUCTION_STEP_DEFS]
    split = {"id": 1, "home_view": "prod", "home_steps": steps, "structured_data": {},
             "date_group": {"day": "2026-12-17", "uids": [U5], "keys": ["k3"]}}
    plain = {"id": 2, "home_view": "prod", "home_steps": steps, "structured_data": {}}
    ph.attach_part_holders([split, plain], {}, D15)
    assert seen[: len(steps)] == [["k3"]] * len(steps) and seen[len(steps):] == [None] * len(steps)


def test_factory_stage_counts_only_that_days_drawings(client, monkeypatch):
    """'2공장 제작 완료만 남음'도 그 날 몫 장만 본다(12-16 사장님 "공장 단계 글자도 날짜별로")."""
    from foms.services.production import factory_home as fh

    order = _factory_order("나눔공장단계")
    sd = order.structured_data
    finished = {"k3", "k4"}  # 12/17 몫 2공장 장은 다 끝남
    seen = []

    def fake(_sd, _marks, _part, *, factory=None, keys=None):
        seen.append((factory, sorted(keys)))
        return {"done": set(keys) <= finished}

    monkeypatch.setattr(fh, "part_progress", fake)

    def row(keys):
        return {"id": order.id, "structured_data": sd, "fac_dw": {"pc": "x"}, "home_has_run": True,
                "date_group": {"day": "2026-12-17", "uids": [], "keys": keys}}

    r17, r16, half = row(["k3", "k4", "k9"]), row(["k1", "k2", "k9"]), row(["k3", "k4", "k5"])
    finished_half = row(["k3"])
    fh.attach_factory_stage([r17, r16, finished_half], [], 2)
    assert r17["fac_stage"] == "2공장 제작 완료만 남음"
    assert "fac_stage" not in r16  # 그 날 몫에 2공장 장이 없다
    assert finished_half["fac_stage"] == "2공장 제작 완료만 남음"
    assert all(f == 2 and set(k) <= {"k3", "k4"} for f, k in seen)  # 2공장 장 중 그 날 몫만 넘긴다
    finished.discard("k4")
    fh.attach_factory_stage([half], [], 2)
    assert "fac_stage" not in half  # 그 날 몫 2공장 장 k4 가 아직
