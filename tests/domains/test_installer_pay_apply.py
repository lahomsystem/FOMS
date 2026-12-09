"""설치 시공비 2-B — 줄 입력을 계산에 붙이기 · 확인 필요 모아 보기(설계서 §5.1.6~§5.1.10 · §5.7.3).

앞쪽은 순수 계산(DB 없음), 뒤쪽은 줄 입력 행을 모델로 바로 넣고 달 화면 · 확인 필요 API 로 확인한다.
저장소가 공개라 단가 숫자는 모두 지어낸 값이다.
"""
from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.installer_pay.days import KIND_FILL, KIND_FREIGHT, REASON_NO_TAX_TYPE, DayOverride, Extra
from foms.services.installer_pay.entry_inputs import entries_to_inputs
from foms.services.installer_pay.issues import CORE_CODES, collect_issues
from foms.services.installer_pay.lines import (
    REASON_NO_WORKER,
    REASON_NOT_INSTALL,
    REASON_ORPHAN_OVERRIDE,
    LineOverride,
)
from models import InstallerPayEntry, Order
from tests.domains._installer_pay_support import D, calc, day_of, it, lines_of, od, person
from tests.domains.test_installer_pay_api import (
    MONTH,
    URL,
    _as_order,
    _client,
    _order,
    _save_settings,
    fakes,  # noqa: F401 — 준비물
)
from tests.support.query_count import count_queries

FREIGHT_RULE = {"free_km": 50, "base": 2_000, "step_km": 10, "step_pay": 300}


# --------------------------------------------------------------------------- #
# 순수 계산
# --------------------------------------------------------------------------- #
def test_not_install_line_is_left_out_of_day_units():
    """'시공비 아님'(철거) 줄은 하루 5자를 따질 때 자수에 넣지 않는다(2026-12-09 사장님 "빼고 계산")."""
    c = calc([od(1, it("a", 4), it("b", 3, name="철거"))])
    day = day_of(c, "김일")
    assert day.units == 4 and day.needs_fill
    assert (day.fill_auto, day.fill) == (10_000, 10_000)      # 붙박이 4자 40,000 × 1/4
    assert person(c, "김일").construction == 50_000
    tear = next(ln for ln in lines_of(c) if ln.item_ref == "b")
    assert REASON_NOT_INSTALL in tear.checks and not tear.counts_for_day

    only_tear = day_of(calc([od(1, it("b", 3, name="철거"))]), "김일")
    assert only_tear.units == 0 and not only_tear.has_product and only_tear.fill_auto is None


def test_units_override_on_not_install_line_never_counts_for_day():
    """'시공비 아님' 줄은 단가 · 자수로 고쳐도 돈만 준다 — 하루 5자에는 넣지 않는다(검토 결함 1-a)."""
    ov = LineOverride(D, "김일", 1, "b", units=1, unit_price=10_000, entry_id=7)
    c = calc([od(1, it("a", 4), it("b", 3, name="철거"))], overrides=[ov])
    tear = next(ln for ln in lines_of(c) if ln.item_ref == "b")
    assert not tear.counts_for_day and tear.units_overridden and tear.amount == 10_000 and not tear.checks
    day = day_of(c, "김일")
    assert day.units == 4 and day.fill_auto == 10_000          # 붙박이 4자 40,000 × 1/4 채움은 그대로
    assert person(c, "김일").construction == 60_000              # 40,000 + 철거 10,000 + 채움 10,000


def test_rate_only_override_keeps_units_as_they_were():
    """단가만 바꾸고 보이던 자수를 그대로 보내면 자수를 고친 것이 아니다(검토 결함 1-b)."""
    for shown in (4, "4.00"):
        c = calc([od(1, it("a", 4))], overrides=[LineOverride(D, "김일", 1, "a", units=shown, unit_price=11_000)])
        line = lines_of(c)[0]
        assert (line.units_overridden, line.amount) == (False, 44_000)
        assert day_of(c, "김일").fill_auto == 11_000                # 5자 채움은 그대로 남는다
    # 셋이 나눈 몫(10/3 = 3.333…)을 화면은 3.33 으로 보인다 — 그 값을 그대로 보내도 몫 그대로
    c = calc([od(1, it("a", 10, workers=("김일", "이이", "박삼")))],
             overrides=[LineOverride(D, "김일", 1, "a", units="3.33", unit_price=12_000)])
    line = next(ln for ln in lines_of(c) if ln.worker == "김일")
    assert not line.units_overridden and line.amount == 40_000      # 12,000 × 10/3


def test_units_override_changes_fill_but_amount_override_does_not():
    by_units = calc([od(1, it("a", 4))], overrides=[LineOverride(D, "김일", 1, "a", units=5, unit_price=10_000)])
    assert day_of(by_units, "김일").units == 5 and day_of(by_units, "김일").fill_auto is None
    line = lines_of(by_units)[0]
    assert (line.override_mode, line.units_overridden, line.amount, line.auto_amount) == ("RATE_UNITS", True,
                                                                                          50_000, 40_000)

    by_amount = calc([od(1, it("a", 4))], overrides=[LineOverride(D, "김일", 1, "a", amount=20_000, entry_id=3)])
    day = day_of(by_amount, "김일")
    assert day.units == 4 and day.needs_fill                 # 자수는 그대로 4 — 채움 판정이 그대로
    assert day.fill_auto == 5_000                            # 바탕은 쓰는 금액(20,000 × 1/4)
    line = lines_of(by_amount)[0]
    assert (line.overridden, line.override_mode, line.override_entry_id, line.units_overridden) == (
        True, "AMOUNT", 3, False)


def test_freight_override_keeps_amount_when_km_changes():
    config = {**_config_with_freight()}
    ov = [DayOverride(D, "김일", KIND_FREIGHT, 1_000, entry_id=11)]
    near = day_of(calc([od(1, it("a", 5))], config=config, distances={1: 60_000}, day_overrides=ov), "김일")
    far = day_of(calc([od(1, it("a", 5))], config=config, distances={1: 90_000}, day_overrides=ov), "김일")
    assert (near.freight, far.freight) == (1_000, 1_000)
    assert (near.freight_auto, far.freight_auto) == (2_300, 3_200)   # 자동 금액만 따라 움직인다
    assert near.freight_entry_id == 11 and near.freight_overridden


def _config_with_freight():
    from tests.domains._installer_pay_support import CONFIG

    versions = [dict(v, freight=FREIGHT_RULE) for v in CONFIG["price_versions"]]
    return dict(CONFIG, price_versions=versions)


def test_override_on_changed_item_becomes_orphan():
    ov = LineOverride(D, "김일", 1, "a", amount=99_000, entry_id=5, item_name="옛 품목", item_units="4")
    c = calc([od(1, it("a", 4))], overrides=[ov])
    line = lines_of(c)[0]
    assert REASON_ORPHAN_OVERRIDE in line.checks and not line.overridden and line.override_entry_id == 5
    assert line.amount == 40_000 and not line.countable          # 자동 금액도 합계에서 빠진다
    assert person(c, "김일").construction == 0

    same = calc([od(1, it("a", 4))], overrides=[LineOverride(D, "김일", 1, "a", amount=99_000,
                                                             item_name="붙박이장", item_units="4")])
    assert lines_of(same)[0].amount == 99_000


def test_fill_and_freight_override_without_place_are_orphans():
    ov = [DayOverride(D, "김일", KIND_FILL, 1_000, entry_id=21)]
    c = calc([od(1, it("b", 3, name="철거"))], day_overrides=ov)
    orphan = [ch for ch in c.day_checks if ch.reason == REASON_ORPHAN_OVERRIDE]
    assert [(ch.entry_id, ch.target) for ch in orphan] == [(21, "FILL")]
    assert day_of(c, "김일").fill is None

    c = calc([od(1, it("a", 5))], day_overrides=[DayOverride("2026-12-04", "김일", KIND_FREIGHT, 500, entry_id=22)])
    assert [(ch.entry_id, ch.target) for ch in c.day_checks if ch.reason == REASON_ORPHAN_OVERRIDE] == [
        (22, "FREIGHT")]


def test_extras_carry_entry_ids():
    c = calc([od(1, it("a", 5))], extras=[Extra(D, "김일", 1, "a", amount=3_000, entry_id=31)])
    day = day_of(c, "김일")
    assert day.extras_total == 3_000 and [(e.entry_id, amount) for e, amount in day.extras] == [(31, 3_000)]


def _row(**kw):
    base = dict(id=1, kind="EXTRA", override_target=None, override_mode=None, override_units=None,
                override_rate=None, as_item_key=None, issue_kind=None, snapshot=None, work_date=date(2026, 12, 3),
                worker_key="김일", worker_name="김일", order_id=None, item_ref=None, amount=0, voided_at=None)
    base.update(kw)
    return SimpleNamespace(**base)


def test_entry_inputs_skip_voided_and_read_codes():
    rows = [
        _row(id=1, amount=1_000),
        _row(id=2, amount=9_000, voided_at=datetime(2026, 12, 4)),
        _row(id=3, kind="DISMISS", order_id=1, item_ref="a", issue_kind="NO_WORKER",
             snapshot={"item_name": "붙박이장", "item_units": "4"}),
        _row(id=4, kind="OVERRIDE", override_target="ITEM", override_mode="RATE_UNITS", order_id=1, item_ref="a",
             override_units=5, override_rate=10_000, amount=50_000),
        _row(id=5, kind="OVERRIDE", override_target="FILL", amount=700),
        _row(id=6, kind="AS_VISIT", order_id=9, as_item_key="as_basic", amount=1, snapshot={"slot_worker": ""}),
    ]
    got = entries_to_inputs(rows)
    assert [(e.entry_id, e.amount) for e in got["extras"]] == [(1, 1_000)]
    assert got["dismissals"][0].reason == REASON_NO_WORKER and got["dismissals"][0].entry_id == 3
    ov = got["overrides"][0]
    assert (ov.mode, ov.units, ov.unit_price, ov.entry_id) == ("RATE_UNITS", 5, 10_000, 4)
    assert got["day_overrides"][0] == DayOverride("2026-12-03", "김일", KIND_FILL, 700, entry_id=5)
    as_ok = got["as_confirms"][0]
    # 줄의 기사 칸이 빈 AS 줄의 확정은 빈 칸 그대로(기사님 이름으로 채우면 그 줄이 안 닫힌다)
    assert (as_ok.amount, as_ok.as_item_key, as_ok.slot_worker, as_ok.entry_id) == (None, "as_basic", "", 6)


def test_collect_issues_keeps_eight_kinds_and_marks_dismissable():
    checks = [
        {"reason": REASON_NO_WORKER, "day": D, "order_id": 1, "item_ref": "a", "source": "item"},
        {"reason": REASON_NOT_INSTALL, "day": D, "order_id": 1, "item_ref": "b", "worker": "김일", "source": "line"},
        {"reason": REASON_NO_TAX_TYPE, "day": None, "worker": "모르는분", "source": "person"},
        {"reason": "처음 보는 까닭", "day": D, "source": "line"},
    ]
    got = collect_issues(checks)
    codes = [k["code"] for k in got["kinds"]]
    assert codes[:8] == list(CORE_CODES) and got["total"] == 4
    by = {k["code"]: k for k in got["kinds"]}
    assert by["NO_WORKER"]["count"] == 1 and by["NO_WORKER"]["left_out"] == "ITEM"
    assert by["NO_WORKER"]["items"][0]["dismissable"] is True and by["NO_WORKER"]["dismissable"] is True
    assert by["NO_TAX_TYPE"]["left_out"] == "PAY" and by["ZERO_UNITS"]["count"] == 0
    assert by["NOT_INSTALL"]["count"] == 1 and by["NOT_INSTALL"]["items"][0]["dismissable"] is False
    assert by["OTHER"]["reason"] == "처음 보는 까닭"
    assert "NO_RATE" not in by                                  # 여덟 밖은 있을 때만


# --------------------------------------------------------------------------- #
# DB · API — 줄 입력 행을 모델로 바로 넣는다
# --------------------------------------------------------------------------- #
def _entry(user_id, **kw) -> InstallerPayEntry:
    base = dict(work_date=date.fromisoformat(kw.pop("day", "2031-03-05")), worker_name="가가", worker_key="가가",
                created_by_user_id=user_id, amount=0)
    base.update(kw)
    row = InstallerPayEntry(**base)
    db_session.add(row)
    return row


def _month(client, **params):
    query = "&".join(f"{k}={v}" for k, v in {"month": MONTH, **params}.items())
    body = client.get(f"{URL}/month?{query}").get_json()
    assert body["success"], body
    return body["data"]


def _gaga(data):
    return next(p for p in data["people"] if p["worker"] == "가가")


def _ready(app):
    client, user = _client(app)
    uid = user.id
    assert _save_settings(client).status_code == 200
    return client, uid


def test_extra_and_item_overrides_add_into_totals(app, fakes):
    client, uid = _ready(app)
    first = _order("한 곳", width="1500")                         # 5자 · 1,111 × 5 = 5,555
    second = _order("두 곳", width="1500")
    db_session.commit()
    first_id, second_id = first.id, second.id
    before = _gaga(_month(client))
    assert before["construction"] == 11_110
    ref = before["days"][0]["lines"][0]["item_ref"]

    _entry(uid, kind="EXTRA", order_id=first_id, item_ref=ref, amount=3_000, reason="사다리")
    amount_ov = _entry(uid, kind="OVERRIDE", override_target="ITEM", override_mode="AMOUNT", order_id=first_id,
                       item_ref=ref, amount=7_000, auto_amount=5_555, reason="현장 사정")
    rate_ov = _entry(uid, kind="OVERRIDE", override_target="ITEM", override_mode="RATE_UNITS", order_id=second_id,
                     item_ref=ref, override_units=6, override_rate=1_000, amount=6_000, reason="자수 다시 셈")
    _entry(uid, kind="EXTRA", amount=50_000, voided_at=datetime(2031, 3, 6), voided_by_user_id=uid, reason="무효")
    db_session.commit()
    amount_id, rate_id = amount_ov.id, rate_ov.id

    gaga = _gaga(_month(client))
    assert (gaga["construction"], gaga["extras"]) == (13_000, 3_000)   # 무효 행 50,000 은 없는 것
    day = gaga["days"][0]
    lines = {ln["order_id"]: ln for ln in day["lines"]}
    a, b = lines[first_id], lines[second_id]
    assert (a["amount"], a["auto_amount"], a["overridden"], a["override_mode"], a["override_entry_id"]) == (
        7_000, 5_555, True, "AMOUNT", amount_id)
    assert (b["amount"], b["units"], b["auto_units"], b["units_overridden"], b["override_entry_id"]) == (
        6_000, 6.0, 5.0, True, rate_id)
    assert day["units"] == 11.0 and day["fill"] is None
    assert [x["amount"] for x in day["extras"]] == [3_000] and day["extras_total"] == 3_000


def test_fill_freight_overrides_and_as_visit(app, fakes):
    client, uid = _ready(app)
    _order("작은 곳", width="900")                                # 3자 → 채움 날
    as_order = _as_order()
    db_session.commit()
    as_id = as_order.id
    day = _gaga(_month(client))["days"][0]
    assert day["fill_auto"] == round(3_333 * 2 / 3) and day["fill"] == day["fill_auto"]

    fill = _entry(uid, kind="OVERRIDE", override_target="FILL", override_mode="AMOUNT", amount=1_000, reason="협의")
    freight = _entry(uid, kind="OVERRIDE", override_target="FREIGHT", override_mode="AMOUNT", amount=2_000,
                     reason="먼 길")
    visit = _entry(uid, kind="AS_VISIT", order_id=as_id, worker_name="다다", worker_key="다다", amount=4_000,
                   snapshot={"slot_worker": "다다"}, reason="다녀옴")
    db_session.commit()
    fill_id, freight_id, visit_id = fill.id, freight.id, visit.id

    data = _month(client)
    gaga = _gaga(data)
    day = gaga["days"][0]
    assert (day["fill"], day["fill_overridden"], day["fill_entry_id"]) == (1_000, True, fill_id)
    assert (day["freight"], day["freight_auto"], day["freight_entry_id"]) == (2_000, 0, freight_id)
    assert gaga["construction"] == 3_333 + 1_000 and gaga["freight"] == 2_000
    dada = next(p for p in data["people"] if p["worker"] == "다다")
    as_line = dada["days"][0]["as_lines"][0]
    assert (as_line["confirmed"], as_line["amount"], as_line["entry_id"], as_line["checks"]) == (
        True, 4_000, visit_id, [])
    assert dada["construction"] == 4_000
    assert not any(c["order_id"] == as_id for c in data["checks"])


def test_dismiss_hides_check_and_reopens_when_item_changes(app, fakes):
    client, uid = _ready(app)
    order = _order("빈 시공자", workers=())
    db_session.commit()
    order_id = order.id
    check = next(c for c in _month(client)["checks"] if c["reason"] == REASON_NO_WORKER)
    assert check["code"] == "NO_WORKER" and check["source"] == "item"

    _entry(uid, kind="DISMISS", order_id=order_id, item_ref=check["item_ref"], issue_kind=REASON_NO_WORKER,
           worker_name=None, worker_key=None, snapshot={"item_name": check["item_name"], "item_units": "10"},
           reason="드릴 것 없음")
    db_session.commit()
    assert not any(c["reason"] == REASON_NO_WORKER for c in _month(client)["checks"])

    row = db_session.get(Order, order_id)
    sd = dict(row.structured_data)
    sd["items"] = [{"product_name": "붙박이장", "spec_width": "1500"}]   # 자수가 바뀌었다
    row.structured_data = sd
    db_session.commit()
    assert any(c["reason"] == REASON_NO_WORKER for c in _month(client)["checks"])


def test_orphan_override_shows_in_issues(app, fakes):
    client, uid = _ready(app)
    order = _order("한 곳")
    db_session.commit()
    order_id = order.id
    orphan = _entry(uid, kind="OVERRIDE", override_target="ITEM", override_mode="AMOUNT", order_id=order_id,
                    item_ref="없는-품목", amount=9_000, reason="옛 품목")
    db_session.commit()
    orphan_id = orphan.id

    resp = client.get(f"{URL}/issues?month={MONTH}")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    by = {k["code"]: k for k in data["kinds"]}
    assert [k["code"] for k in data["kinds"][:8]] == list(CORE_CODES)
    assert by["ORPHAN_OVERRIDE"]["count"] == 1 and by["ORPHAN_OVERRIDE"]["items"][0]["entry_id"] == orphan_id
    assert by["ORPHAN_OVERRIDE"]["left_out"] == "OVERRIDE"
    assert by["ORPHAN_OVERRIDE"]["items"][0]["customer_name"] == "한 곳"   # 카드 머리 줄 — 고객 · 주소
    assert "address" in by["ORPHAN_OVERRIDE"]["items"][0]
    assert by["NO_TAX_TYPE"]["count"] == 0                     # 가가는 지급 방식이 있다
    assert _gaga(_month(client))["construction"] == 11_110       # 엉뚱한 줄에 붙지 않는다


def test_no_tax_type_person_is_an_issue(app, fakes):
    client, _uid = _ready(app)
    _order("나 손님", workers=("나나",))
    db_session.commit()
    data = client.get(f"{URL}/issues?month={MONTH}").get_json()["data"]
    kind = next(k for k in data["kinds"] if k["code"] == "NO_TAX_TYPE")
    assert kind["count"] == 1 and kind["items"][0]["worker"] == "나나" and kind["left_out"] == "PAY"


@pytest.mark.parametrize("role, team", [("VIEWER", None), ("STAFF", "SALES"), ("STAFF", "CONSTRUCTION")])
def test_issues_api_refuses_others(app, fakes, role, team):
    client, _ = _client(app, role, team)
    assert client.get(f"{URL}/issues?month={MONTH}").status_code == 403


def test_issues_api_bad_month_and_anonymous(app, fakes):
    client, _ = _client(app, "STAFF", "ACCOUNTING")
    assert client.get(f"{URL}/issues?month=2031-13").status_code == 400
    assert client.get(f"{URL}/issues").status_code == 200
    assert app.test_client().get(f"{URL}/issues?month={MONTH}").status_code in (401, 302)


def _queries_with_entries(app, n, month, version):
    client, user = _client(app)
    uid = user.id
    _save_settings(client, version=version)
    orders = [Order(
        received_date="2031-02-01", customer_name=f"손님{i}", phone="010-0000-0000", address=f"서울 {i}",
        product="붙박이장", status="COMPLETED", is_erp_order=True,
        structured_data={"items": [{"product_name": "붙박이장", "spec_width": "1500"}],
                         "schedule": {"construction": {"date": f"{month}-{1 + i % 28:02d}"}},
                         "shipment": {"construction_workers": ["가가" if i % 2 else "나나"]}},
    ) for i in range(n)]
    db_session.add_all(orders)
    db_session.commit()
    for i, o in enumerate(orders):
        _entry(uid, kind="EXTRA", order_id=o.id, amount=100, day=f"{month}-{1 + i % 28:02d}",
               worker_name="가가" if i % 2 else "나나", worker_key="가가" if i % 2 else "나나", reason="추가")
    db_session.commit()
    db_session.expire_all()
    resp, count = count_queries(lambda: client.get(f"{URL}/month?month={month}"))
    assert resp.status_code == 200
    people = resp.get_json()["data"]["people"]
    assert sum(p["extras"] for p in people) == 100 * n
    return count


def test_query_count_with_entries_does_not_grow(app, fakes):
    small = _queries_with_entries(app, 10, "2031-03", 0)
    large = _queries_with_entries(app, 300, "2031-04", 1)
    assert small == large, (small, large)
