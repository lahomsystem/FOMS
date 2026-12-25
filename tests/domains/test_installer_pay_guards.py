"""설치 시공비 ② 검토 결함 고침 — 계산과 저장이 같은 줄을 같은 열쇠로 보게(2026-12-09 검토).

- 2: 한 AS 줄(날 · 주문 · 줄의 기사 칸)에 확정이 둘이면 하나를 고르지 않는다 · 저장은 409.
- 3: 별명으로 넣은 고침 · 추가 금액은 지금 이름으로 저장하고 계산도 지금 이름으로 묶는다.
- 4: 품목 고침 · 시공비 없음 확정은 품목 이름 · 자수(snapshot)가 꼭 있어야 한다.
- 5: 줄의 기사 칸이 빈 AS 줄은 빈 칸 그대로 확정해야 닫힌다.
- 6: ``absent`` — 줄에 적혔지만 안 간 기사님은 0원으로 닫고 운임에도 안 넣는다.
- 7: 같은 사람이 10초 안에 똑같은 추가 금액을 또 넣으면 409(두 번 눌림).
- 8: 자수가 0 인 품목은 금액만으로 고칠 수 없다(서버가 자수를 알 때만).
- 9: 시공비 없음 확정의 종류는 영문 열쇠로 와도 화면 글 하나로 저장한다.
- 11: 확인 필요 항목에 실린 ``item_units`` 를 그대로 보낸 확정이 그 확인 필요를 닫는다.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
from datetime import date, timedelta
from types import SimpleNamespace

from db import db_session
from tests.support.crew_pay_paths import (
    AsConfirm,
    DayOverride,
    LineOverride,
    OrderIn,
    REASON_AS_CHECK,
    REASON_ORPHAN_OVERRIDE,
    entries as entries_mod,
    entries_to_inputs,
)
from models import Order
from tests.domains._installer_pay_support import CONFIG, D, ROSTER, calc, day_of, it, lines_of, od, person
from tests.domains.test_installer_pay_api import fakes  # noqa: F401 — 준비물(출고 설정 · 거리 가짜)
from tests.domains.test_installer_pay_entries import (  # noqa: F401 — ctx 는 준비물
    DAY,
    PAY_SETTINGS,
    SNAP,
    URL,
    _client,
    _item_override,
    _live,
    _post,
    ctx,
)

FREIGHT = {"free_km": 50, "base": 2_000, "step_km": 10, "step_pay": 300}


def _cfg_with_freight():
    cfg = copy.deepcopy(CONFIG)
    cfg["price_versions"][0]["freight"] = FREIGHT
    return cfg


# --------------------------------------------------------------------------- #
# 순수 계산
# --------------------------------------------------------------------------- #
def test_two_confirms_on_one_as_slot_raise_a_check():
    """결함 2: 같은 AS 줄에 확정이 둘이면 들어온 차례와 상관없이 둘 다 확인 필요(돈에 안 든다)."""
    o = OrderIn(order_id=5, items=(), status="AS", as_visit_date=D, as_workers=("김일",))
    one = AsConfirm(D, 5, "김일", "김일", amount=7_000, entry_id=1)
    two = AsConfirm(D, 5, "김일", "이이", amount=9_000, entry_id=2)
    for confirms in ([one, two], [two, one]):
        c = calc([o], as_confirms=confirms)
        assert sorted((ln.entry_id, ln.confirmed, ln.checks) for ln in c.lines.as_lines) == [
            (1, False, (REASON_AS_CHECK,)), (2, False, (REASON_AS_CHECK,))]
        assert all(p.construction == 0 for p in c.people)


def test_item_override_saved_under_alias_and_name_is_not_picked():
    """결함 2 · 3: 지금 이름 · 옛 이름으로 같은 줄을 따로 고친 것이 남아 있으면 하나를 고르지 않는다."""
    ovs = [LineOverride(D, "김일", 1, "a", amount=1_000, entry_id=1),
           LineOverride(D, "김하나", 1, "a", amount=99_000, entry_id=2)]
    c = calc([od(1, it("a", 4))], overrides=ovs)
    line = lines_of(c)[0]
    assert REASON_ORPHAN_OVERRIDE in line.checks and line.amount == 40_000 and not line.countable
    assert sorted(x.entry_id for x in c.lines.checks if x.reason == REASON_ORPHAN_OVERRIDE) == [2]


def test_two_fill_overrides_for_one_day_hold_the_fill():
    ovs = [DayOverride(D, "김일", "fill", 0, entry_id=4), DayOverride(D, "김일 ", "fill", 3_000, entry_id=5)]
    c = calc([od(1, it("a", 4))], day_overrides=ovs)
    day = day_of(c, "김일")
    assert (day.fill, day.fill_held) == (None, REASON_ORPHAN_OVERRIDE)
    assert sorted(x.entry_id for x in c.day_checks if x.reason == REASON_ORPHAN_OVERRIDE) == [4, 5]
    assert REASON_ORPHAN_OVERRIDE in person(c, "김일").checks


def _row(**kw):
    base = dict(voided_at=None, work_date=date(2026, 12, 3), override_target=None, snapshot=None, order_id=None,
                as_item_key=None, item_ref=None, override_mode=None, override_units=None, override_rate=None,
                issue_kind=None, amount=0)
    base.update(kw)
    return SimpleNamespace(**base)


def test_entry_inputs_canon_puts_alias_rows_on_the_person():
    """결함 3: 달 화면은 별명으로 저장된 추가 금액 · 채움 고침도 지금 이름으로 묶는다."""
    rows = [_row(id=3, kind="EXTRA", worker_name="김하나", worker_key="김하나", amount=5_000),
            _row(id=4, kind="OVERRIDE", override_target="FILL", worker_name="김하나", worker_key="김하나")]
    inp = entries_to_inputs(rows, canon=ROSTER.canon)
    assert [x.worker for x in inp["extras"] + inp["day_overrides"]] == ["김일", "김일"]
    c = calc([od(1, it("a", 4))], extras=inp["extras"], day_overrides=inp["day_overrides"])
    assert [p.worker for p in c.people] == ["김일"] and day_of(c, "김일").fill == 0 and not c.day_checks
    assert person(c, "김일").total == 45_000


def test_blank_slot_as_line_closes_with_blank_slot_confirm():
    """결함 5: 이름 없는 AS 줄은 빈 칸으로 확정해야 닫힌다(기사님 이름으로 채우면 줄이 둘이 된다)."""
    rows = [_row(id=1, kind="AS_VISIT", order_id=5, worker_name="김일", worker_key="김일", amount=7_000,
                 snapshot={"slot_worker": ""})]
    inp = entries_to_inputs(rows)
    o = OrderIn(order_id=5, items=(), status="AS", as_visit_date=D, as_workers=())
    c = calc([o], as_confirms=inp["as_confirms"])
    assert [(ln.worker, ln.slot_worker, ln.amount, ln.confirmed) for ln in c.lines.as_lines] == [
        ("김일", "", 7_000, True)]


def test_absent_as_worker_closes_at_zero_without_freight():
    """결함 6: 줄에 적혔지만 안 간 기사님 — 0원으로 닫고, 그 현장은 그날 다녀온 곳에서 뺀다(운임 없음)."""
    o = OrderIn(order_id=5, items=(), status="AS", as_visit_date=D, as_workers=("김일, 이이",))
    rows = [_row(id=1, kind="AS_VISIT", order_id=5, worker_name="김일", worker_key="김일", amount=7_000,
                 snapshot={"slot_worker": "김일"}),
            _row(id=2, kind="AS_VISIT", order_id=5, worker_name="이이", worker_key="이이", amount=0,
                 snapshot={"slot_worker": "이이", "absent": True})]
    c = calc([o], config=_cfg_with_freight(), distances={5: 120_000},
             as_confirms=entries_to_inputs(rows)["as_confirms"])
    gone = next(ln for ln in c.lines.as_lines if ln.worker == "이이")
    assert (gone.amount, gone.confirmed, gone.absent, gone.checks) == (0, True, True, ())
    assert [p.worker for p in c.people] == ["김일"] and person(c, "김일").freight > 0
    assert not [x for x in c.day_checks if x.worker == "이이"]


# --------------------------------------------------------------------------- #
# 저장(API)
# --------------------------------------------------------------------------- #
def _as_visit(order_id, **kw):
    body = {"kind": "AS_VISIT", "work_date": DAY, "order_id": order_id, "worker_name": "가가", "slot_worker": "나나",
            "amount": 4_000}
    body.update(kw)
    return body


def test_as_slot_takes_one_confirm_but_replace_works(ctx):
    client, _user, order_id = ctx
    first = _post(client, _as_visit(order_id)).get_json()["data"]["entry"]["id"]
    assert _post(client, _as_visit(order_id, worker_name="다다")).status_code == 409
    resp = _post(client, _as_visit(order_id, worker_name="다다", replaces=first))
    assert resp.status_code == 201, resp.get_json()
    assert [r.worker_key for r in _live(kind="AS_VISIT")] == ["다다"]


def test_blank_slot_and_absent_are_saved_as_sent(ctx):
    """결함 5 · 6: 빈 줄 칸은 빈 칸 그대로, absent 는 0원 · 항목 없음으로."""
    client, _user, order_id = ctx
    assert _post(client, _as_visit(order_id, slot_worker="")).status_code == 201
    resp = _post(client, _as_visit(order_id, worker_name="라라", slot_worker="라라", absent=True,
                                   as_item_key="as_basic", amount=9_000))
    assert resp.status_code == 201, resp.get_json()
    rows = {r.worker_key: r for r in _live(kind="AS_VISIT")}
    assert rows["가가"].snapshot == {"slot_worker": ""}
    assert (rows["라라"].snapshot, rows["라라"].amount, rows["라라"].as_item_key) == (
        {"slot_worker": "라라", "absent": True}, 0, None)


def test_alias_is_saved_under_the_current_name(ctx):
    """결함 3: 설정에서 '가나'가 '가가'의 옛 이름이면 '가나'로 넣어도 '가가'로 저장된다."""
    client, _user, order_id = ctx
    workers = [{"name": "가가", "aliases": ["가나"], "tax_type": "NONE"}]
    assert client.put(f"{URL}/settings", json={"base_version": 1,
                                                "settings": {**PAY_SETTINGS, "workers": workers}}).status_code == 200
    assert _post(client, _item_override(order_id, worker_name="가나 ")).status_code == 201
    assert _post(client, _item_override(order_id, worker_name="가가")).status_code == 409   # 같은 사람 · 같은 줄
    extra = {"kind": "EXTRA", "work_date": DAY, "worker_name": "가나", "amount": 1_000}
    assert _post(client, extra).status_code == 201
    assert _post(client, _as_visit(order_id, worker_name="가나", slot_worker="가나")).status_code == 201
    assert {(r.kind, r.worker_name, r.worker_key) for r in _live()} == {
        ("OVERRIDE", "가가", "가가"), ("EXTRA", "가가", "가가"), ("AS_VISIT", "가가", "가가")}
    assert _live(kind="AS_VISIT")[0].snapshot == {"slot_worker": "가가"}


def test_item_override_and_dismiss_need_item_snapshot(ctx):
    """결함 4: 품목 이름 · 자수 없이 온 품목 고침 · 시공비 없음 확정은 400."""
    client, _user, order_id = ctx
    dismiss = {"kind": "DISMISS", "work_date": DAY, "order_id": order_id, "item_ref": "uid-1",
               "issue_kind": "자수 0", "reason": "시공비 없는 품목", "snapshot": dict(SNAP)}
    for body in (_item_override(order_id), dismiss):
        for bad in (None, {}, {"item_name": "  ", "item_units": "3"}, {"item_name": "붙박이장"},
                    {"item_name": "붙박이장", "item_units": ""}):
            assert _post(client, dict(body, snapshot=bad)).status_code == 400, (body["kind"], bad)
    assert _live() == []
    assert _post(client, _item_override(order_id)).status_code == 201
    assert _post(client, dict(dismiss, snapshot={"item_name": "붙박이장", "item_units": 0})).status_code == 201


def test_double_tap_extra_is_refused_for_ten_seconds(ctx, app, monkeypatch):
    """결함 7: 같은 사람 · 똑같은 추가 금액이 10초 안에 또 오면 409. 다른 사람 · 다른 금액 · 10초 뒤는 넣는다."""
    client, _user, _order_id = ctx
    extra = {"kind": "EXTRA", "work_date": DAY, "worker_name": "가가", "extra_key": "ladder", "amount": 5_000}
    assert _post(client, extra).status_code == 201
    resp = _post(client, extra)
    assert resp.status_code == 409 and "두 번" in resp.get_json()["error"]
    assert _post(client, dict(extra, amount=5_001)).status_code == 201
    other, _ = _client(app, "STAFF", "ACCOUNTING")
    assert _post(other, extra).status_code == 201
    later = entries_mod.now_utc_naive() + timedelta(seconds=11)
    monkeypatch.setattr(entries_mod, "now_utc_naive", lambda: later)
    assert _post(client, extra).status_code == 201
    assert len(_live(kind="EXTRA")) == 4


def test_same_extra_for_another_order_is_not_a_double_tap(ctx):
    """주문만 다르고 나머지가 똑같은 추가 금액은 두 번 누른 것이 아니다."""
    client, _user, order_id = ctx
    extra = {"kind": "EXTRA", "work_date": DAY, "worker_name": "가가", "extra_key": "ladder", "amount": 5_000}
    assert _post(client, extra).status_code == 201
    assert _post(client, dict(extra, order_id=order_id)).status_code == 201
    assert _post(client, dict(extra, order_id=order_id)).status_code == 409


def test_amount_override_on_zero_unit_item_is_refused(ctx):
    """결함 8: 서버가 아는 품목 자수가 0 이면 금액 고침은 400(계산이 쓰지 않는다). 단가 · 자수는 된다."""
    client, _user, order_id = ctx   # 준비물 주문의 품목은 폭이 없어 자수 0, 참조는 'idx:0'
    resp = _post(client, _item_override(order_id, item_ref="idx:0"))
    assert resp.status_code == 400 and "자수가 0" in resp.get_json()["error"]
    rate = _item_override(order_id, item_ref="idx:0", override_mode="RATE_UNITS", override_units="2",
                          override_rate=1_000, amount=None)
    assert _post(client, rate).status_code == 201
    assert _post(client, _item_override(order_id, item_ref="모르는-품목")).status_code == 201   # 모르면 막지 않는다


def test_dismiss_issue_kind_code_is_saved_as_reason_text(ctx):
    """결함 9: 'NO_WORKER' 로 와도 '시공자 없음' 으로 저장 — 같은 자리 둘째 확정은 글로 와도 409."""
    client, _user, order_id = ctx
    dismiss = {"kind": "DISMISS", "work_date": DAY, "order_id": order_id, "item_ref": "uid-1",
               "issue_kind": "no_worker", "reason": "드릴 것 없음", "snapshot": dict(SNAP)}
    assert _post(client, dismiss).status_code == 201
    assert _live(kind="DISMISS")[0].issue_kind == "시공자 없음"
    assert _post(client, dict(dismiss, issue_kind="시공자 없음")).status_code == 409


def test_issue_item_units_sent_back_closes_the_check(ctx, fakes):
    """11: 확인 필요 항목의 item_name · item_units 를 그대로 snapshot 에 담아 보낸 확정이 그 확인 필요를 닫는다."""
    client, _user, _order_id = ctx
    order = Order(received_date="2031-02-01", customer_name="빈 시공자", phone="010-0000-0000", address="서울 1",
                  product="붙박이장", status="COMPLETED", is_erp_order=True,
                  structured_data={"items": [{"product_name": "붙박이장", "spec_width": "750"}],
                                   "schedule": {"construction": {"date": DAY}}})
    db_session.add(order)
    db_session.commit()
    order_id = order.id

    def open_items():
        data = client.get(f"{URL}/issues?month={DAY[:7]}").get_json()["data"]
        kind = next(k for k in data["kinds"] if k["code"] == "NO_WORKER")
        return [x for x in kind["items"] if x["order_id"] == order_id]

    item = open_items()[0]
    assert item["item_units"] == "2.5" and item["dismissable"]     # 750 / 300
    body = {"kind": "DISMISS", "work_date": item["day"], "order_id": order_id, "item_ref": item["item_ref"],
            "issue_kind": "NO_WORKER", "reason": "드릴 것 없음",
            "snapshot": {"item_name": item["item_name"], "item_units": item["item_units"]}}
    assert _post(client, body).status_code == 201
    assert open_items() == []
