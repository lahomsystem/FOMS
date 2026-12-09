"""설치 시공비 3-A — '지난달 조정' 줄(설계서 §5.2.4 · §5.7.4).

- 돈을 드린 달에 시공일이 나중에 들어온 주문은 다음 달 조정 줄로 나온다(열린 달 화면에도 보인다).
- 다음 달을 마감한 뒤에는 같은 차액이 다시 나오지 않는다. 석 달보다 앞 달은 견주지 않는다.
- 마감만 하고 돈을 드리지 않은 사람은 조정 줄 대신 '마감을 풀고 고쳐 주세요' 알림.
- 지금 다시 셈한 값이 확인 필요에 걸리면 견주지 않고 알림만. 순서를 바꿔 마감해도 두 번 나오지 않는다.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
from datetime import date
from types import SimpleNamespace

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.installer_pay import month_view as mv
from foms.services.installer_pay.adjust import month_adjustments, months_around, shift_month
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — ctx · fakes 는 준비물
    MONTH,
    URL,
    _check_all,
    _close,
    _order,
    _person,
    _statements,
    _view,
    ctx,
    fakes,
    settings_payload,
)
from models import InstallerPayStatement, Order

APRIL, MAY = "2031-04", "2031-05"


def _paid(client, key, month=MONTH):
    resp = client.post(f"{URL}/statements/{_statements(month)[key].id}/paid")
    assert resp.status_code == 200, resp.get_json()


def _close_march_and_pay(ctx, *keys):
    _check_all(ctx.client)
    assert _close(ctx.client).status_code == 201
    for key in keys:
        _paid(ctx.client, key)


def test_late_order_in_paid_month_becomes_next_month_adjustment(ctx):
    _close_march_and_pay(ctx, "가가")
    before = _person(_view(ctx.client), "가가")["total"]
    late = _order("늦게 든 주문", day="2031-03-20", workers=("가가",))   # 마감 뒤 3월 시공일이 들어옴
    assert _person(_view(ctx.client), "가가")["total"] == before          # 3월 숫자는 그대로

    april = _view(ctx.client, APRIL)
    gaga = _person(april, "가가")
    assert len(gaga["adjustments"]) == 1
    line = gaga["adjustments"][0]
    assert (line["source_month"], line["kind"], line["order_id"], line["before"]) == (MONTH, "item", late, 0)
    assert line["amount"] > 0 and line["after"] == line["amount"]
    assert gaga["adjustment"] == line["amount"] and gaga["total"] == line["amount"]   # 4월 줄은 조정뿐
    assert april["closing"]["notices"] == []


def test_unpaid_month_gives_notice_not_adjustment(ctx):
    _close_march_and_pay(ctx, "가가")
    _order("늦게 든 주문", day="2031-03-20", workers=("나나",))   # 나나는 마감만 하고 아직 돈을 드리지 않음
    april = _view(ctx.client, APRIL)
    assert all(not p["adjustments"] for p in april["people"])
    notices = april["closing"]["notices"]
    assert [n["code"] for n in notices] == ["UNPAID_DIFF"]
    assert notices[0]["worker"] == "나나" and notices[0]["amount"] > 0
    assert notices[0]["reopenable"] is False   # 가가가 돈을 받아 3월은 풀 수 없다
    assert notices[0]["message"].startswith("3월 나나 님은 아직 돈을 드리지 않았습니다. 돈을 드린 것으로 표시하면")


def test_adjustment_counted_once_after_next_month_closes(ctx):
    _close_march_and_pay(ctx, "가가")
    _order("늦게 든 주문", day="2031-03-20", workers=("가가",))
    amount = _person(_view(ctx.client, APRIL), "가가")["adjustment"]
    assert amount > 0

    ctx.today["value"] = date(2031, 5, 2)
    _check_all(ctx.client, APRIL)
    assert _close(ctx.client, APRIL).status_code == 201
    frozen = _person(_view(ctx.client, APRIL), "가가")
    assert frozen["adjustment"] == amount and frozen["adjustments"][0]["source_month"] == MONTH   # 사본에 굳음

    may = _view(ctx.client, MAY)
    assert all(not p["adjustments"] for p in may["people"])   # 같은 차액이 다시 나오지 않는다
    assert may["closing"]["notices"] == []


def test_months_older_than_three_are_not_compared(ctx):
    _close_march_and_pay(ctx, "가가")
    _order("늦게 든 주문", day="2031-03-20", workers=("가가",))
    ctx.today["value"] = date(2031, 8, 1)
    assert _person(_view(ctx.client, "2031-06"), "가가")["adjustment"] > 0   # 석 달 뒤까지는 견준다
    july = _view(ctx.client, "2031-07")
    assert all(p["worker_key"] != "가가" or not p["adjustments"] for p in july["people"])
    # 석 달이 지난 3월에 아직 안 드린 나나 · 라라는 알림만 계속 뜬다(가가 차이는 견주지 않음)
    assert sorted((n["code"], n["worker"]) for n in july["closing"]["notices"]) == [
        ("OLD_UNPAID", "나나"), ("OLD_UNPAID", "라라")]


def test_adjustment_moves_the_fingerprint(ctx):
    _close_march_and_pay(ctx, "가가")
    april_before = _view(ctx.client, APRIL)
    assert all(p["worker_key"] != "가가" for p in april_before["people"])   # 4월엔 가가 줄이 없었다
    _order("늦게 든 주문", day="2031-03-20", workers=("가가",))
    gaga = _person(_view(ctx.client, APRIL), "가가")
    assert gaga["checked"] is False and gaga["can_check"] is True and gaga["fingerprint"]


# --------------------------------------------------------------------------- #
# 순수 계산(DB 없이)
# --------------------------------------------------------------------------- #
def _row(month, worker, status, person, gross=0):
    return SimpleNamespace(month=month, worker_name=worker, status=status, lines=person, gross=gross)


def _p(worker, amount, *, checks=(), adjustments=()):
    return {"worker": worker, "worker_key": worker, "adjustments": list(adjustments), "days": [{
        "day": "2031-03-05", "fill": None, "freight": None, "extras_total": 0, "as_lines": [],
        "lines": [{"order_id": 1, "item_ref": "u1", "item_name": "장", "amount": amount, "checks": list(checks)}]}]}


def test_month_helpers():
    assert shift_month("2031-01", -1) == "2030-12" and shift_month("2031-12", 1) == "2032-01"
    assert months_around("2031-03") == ["2030-12", "2031-01", "2031-02", "2031-03", "2031-04", "2031-05", "2031-06"]


def test_unsure_recompute_is_not_compared():
    rows = {"2031-03": [_row("2031-03", "가가", "PAID", _p("가가", 10_000))]}
    out, notices = month_adjustments("2031-04", statements_by_month=rows,
                                     recompute=lambda m: [_p("가가", None, checks=["확인"])], canon_key=str)
    assert out == {}
    assert [n["code"] for n in notices] == ["UNSURE_DIFF"]


def test_out_of_order_closing_does_not_double_count():
    """5월이 먼저 3월 차액을 받아 마감됐으면, 뒤에 4월을 볼 때 그 차액은 이미 나간 것으로 센다."""
    issued = {"source_month": "2031-03", "kind": "item", "day": "2031-03-05", "order_id": 1, "item_ref": "u1",
              "amount": 2_000}
    rows = {"2031-03": [_row("2031-03", "가가", "PAID", _p("가가", 10_000))],
            "2031-05": [_row("2031-05", "가가", "CLOSED", {"worker": "가가", "days": [], "adjustments": [issued]})]}
    out, notices = month_adjustments("2031-04", statements_by_month=rows,
                                     recompute=lambda m: [_p("가가", 12_000)], canon_key=str)
    assert out == {} and notices == []
    out, _ = month_adjustments("2031-04", statements_by_month=rows,
                               recompute=lambda m: [_p("가가", 15_000)], canon_key=str)
    assert [x["amount"] for x in out["가가"]["lines"]] == [3_000]


def test_new_person_in_paid_month_gets_adjustment():
    rows = {"2031-03": [_row("2031-03", "가가", "PAID", _p("가가", 10_000))]}
    out, notices = month_adjustments("2031-04", statements_by_month=rows,
                                     recompute=lambda m: [_p("가가", 10_000), _p("나나", 4_000)], canon_key=str)
    assert [x["amount"] for x in out["나나"]["lines"]] == [4_000] and notices == []


# --------------------------------------------------------------------------- #
# 마감 때 굳힌 셈 설정 — 설정만 바꾸면 조정이 나오지 않는다(주문이 바뀐 것만)
# --------------------------------------------------------------------------- #
def _save_settings(ctx, payload):
    version = ctx.client.get(f"{URL}/settings").get_json()["data"]["version"]
    resp = ctx.client.put(f"{URL}/settings", json={"base_version": version, "settings": payload})
    assert resp.status_code == 200, resp.get_json()


def _no_adjustment(client, month=APRIL):
    view = _view(client, month)
    assert all(not p["adjustments"] for p in view["people"]), [p["adjustments"] for p in view["people"]]
    assert view["closing"]["notices"] == []


def test_rule_added_after_paid_makes_no_adjustment(ctx):
    _close_march_and_pay(ctx, "가가", "나나", "라라")
    s = settings_payload(user_id=ctx.user.id)
    s["price_versions"][0]["rates"]["장"] = 5_000
    s["category_rules"] = [{"contains": "장", "category": "장"}, *s["category_rules"]]
    _save_settings(ctx, s)
    _no_adjustment(ctx.client)


def test_rate_edit_of_existing_version_makes_no_adjustment(ctx):
    _close_march_and_pay(ctx, "가가", "나나", "라라")
    _save_settings(ctx, settings_payload(9_000, user_id=ctx.user.id))   # 3월에 쓴 단가 묶음을 그대로 고침
    _no_adjustment(ctx.client)


def test_shipment_roster_change_makes_no_adjustment(ctx, monkeypatch):
    _close_march_and_pay(ctx, "가가", "나나", "라라")
    monkeypatch.setattr(mv, "_default_shipment_settings", lambda: {
        "construction_workers": ["나나", "라라"], "as_technicians": [],
        "separate_installers": [{"name": "가가", "kind": "outsource"}]})   # 가가를 외주 상자로 옮김
    _no_adjustment(ctx.client)


def test_order_change_is_counted_with_frozen_settings(ctx):
    _close_march_and_pay(ctx, "가가", "나나", "라라")
    _save_settings(ctx, settings_payload(9_000, user_id=ctx.user.id))
    order = db_session.get(Order, ctx.orders[0])
    sd = copy.deepcopy(order.structured_data)
    sd["items"][0]["spec_width"] = "6000"   # 10자 → 20자
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    gaga = _person(_view(ctx.client, APRIL), "가가")
    assert [x["amount"] for x in gaga["adjustments"]] == [10 * 1_000]   # 굳힌 단가(1,000)로 늘어난 10자만


def test_snapshot_without_settings_gives_notice(ctx):
    _close_march_and_pay(ctx, "가가", "나나", "라라")
    for row in db_session.query(InstallerPayStatement).filter_by(month=MONTH).all():
        lines = dict(row.lines)
        lines.pop("basis", None)
        row.lines = lines
    db_session.commit()
    _order("늦게 든 주문", day="2031-03-20", workers=("가가",))
    april = _view(ctx.client, APRIL)
    assert all(not p["adjustments"] for p in april["people"])
    assert [n["code"] for n in april["closing"]["notices"]] == ["NO_BASIS"]


def test_snapshot_keeps_settings_but_view_hides_them(ctx):
    _close_march_and_pay(ctx, "가가")
    row = db_session.query(InstallerPayStatement).filter_by(month=MONTH, worker_key="가가").one()
    basis = row.lines["basis"]
    assert basis["pay"]["price_versions"][0]["rates"] == {"붙박이장": 1_000}
    assert basis["shipment"]["construction_workers"] == ["가가", "나나", "라라"]
    assert "basis" not in _person(_view(ctx.client), "가가")


# --------------------------------------------------------------------------- #
# 드린 달 주문의 기사님을 지우거나 바꾸면 — 원래 분은 빼고 새 분은 더 드린다
# --------------------------------------------------------------------------- #
def _set_workers(order_id, workers):
    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["construction_workers"] = list(workers)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def test_worker_swapped_in_paid_month_moves_money(ctx):
    _close_march_and_pay(ctx, "가가", "나나", "라라")
    _set_workers(ctx.orders[0], ("나나",))   # 3월 가가 주문을 나나로 바꿈
    april = _view(ctx.client, APRIL)
    assert [x["amount"] for x in _person(april, "가가")["adjustments"]] == [-10_000]
    assert [x["amount"] for x in _person(april, "나나")["adjustments"]] == [10_000]


def test_worker_removed_in_paid_month_takes_money_back(ctx):
    _close_march_and_pay(ctx, "가가", "나나", "라라")
    _set_workers(ctx.orders[0], ())
    april = _view(ctx.client, APRIL)
    assert [x["amount"] for x in _person(april, "가가")["adjustments"]] == [-10_000]


# --------------------------------------------------------------------------- #
# 안 드린 기사님 알림 — 그 달을 풀 수 있는지에 따라 글이 다르다
# --------------------------------------------------------------------------- #
def test_unpaid_notice_says_reopen_when_month_can_reopen(ctx):
    _close_march_and_pay(ctx)   # 아무도 돈을 드리지 않음 → 마감을 풀 수 있다
    _order("늦게 든 주문", day="2031-03-20", workers=("나나",))
    notices = _view(ctx.client, APRIL)["closing"]["notices"]
    assert [(n["code"], n["reopenable"]) for n in notices] == [("UNPAID_DIFF", True)]
    assert notices[0]["message"].startswith("3월은 아직 돈을 드리지 않았습니다. 마감을 풀고 고쳐 주세요")


# --------------------------------------------------------------------------- #
# 마감 뒤 이름을 바꾸고 옛 이름을 별명으로 — 마감 달 거르기 · 한 사람 엑셀
# --------------------------------------------------------------------------- #
def test_closed_month_worker_filter_follows_rename(ctx, monkeypatch):
    _close_march_and_pay(ctx, "가가")
    s = settings_payload(user_id=ctx.user.id)
    s["workers"][0] = {"name": "가나", "aliases": ["가가"], "tax_type": "NONE", "user_id": ctx.user.id}
    _save_settings(ctx, s)
    monkeypatch.setattr(mv, "_default_shipment_settings",
                        lambda: {"construction_workers": ["가나", "나나", "라라"], "as_technicians": []})
    for name in ("가가", "가나"):
        resp = ctx.client.get(f"{URL}/month?month={MONTH}&worker={name}")
        assert [p["worker_key"] for p in resp.get_json()["data"]["people"]] == ["가가"], name
        assert ctx.client.get(f"{URL}/export?month={MONTH}&worker={name}").status_code == 200, name
