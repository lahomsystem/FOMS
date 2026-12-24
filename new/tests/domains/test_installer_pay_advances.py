"""설치 시공비 가불(설계서 ``docs/specs/2026-12-19-installer-pay-phone-dashboard_SPEC.md`` §3.8, 2026-12-19 사장님).

- 세금(3.3% · 부가세 · 없음)은 가불 빼기 전 합계로 센다. 가불은 드린 달의 세후 받을 돈에서 뺀다.
- 넘치면 그 달은 0원, 남은 가불은 다음 달로 넘어간다(두 달 연속 넘을 수도 있다). 가불만 있는 분도 0원 행이 선다.
- 마감한 달은 가불 적기 · 지우기를 막는다. 가불을 적거나 지우면 그 기사님의 확인 끝이 풀린다.
- 마감 뒤에도 사본 값이 그대로이고, 다음 달은 사본의 넘김을 읽는다.
- 엑셀 · 한 해 보기 · 마감 미리 보기는 가불을 뺀 값(``pay_after_advance``)을 실지급액으로 쓴다.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다. 준비 방식은 ``test_installer_pay_closing.py`` 를 따른다.
"""
from __future__ import annotations

from datetime import date

import pytest

from db import db_session
from foms.services.installer_pay.days import tax_breakdown
from foms.services.installer_pay.export import build_export
from models import InstallerPayEntry
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes · ctx 는 픽스처
    DAY,
    DENIED,
    MONTH,
    URL,
    _check,
    _check_all,
    _client,
    _close,
    _order,
    _person,
    _view,
    ctx,
    fakes,
)
from tests.domains.test_installer_pay_export import _find, _read

APRIL, MAY = "2031-04", "2031-05"


def _advance(client, worker="가가", amount=100, day=DAY, memo="생활비"):
    return client.post(f"{URL}/entries", json={"kind": "ADVANCE", "work_date": day, "worker_name": worker,
                                               "amount": amount, "reason": memo})


def _made(resp):
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["data"]["entry"]["id"]


# --------------------------------------------------------------------------- #
# 적기 · 권한
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("role, team", DENIED)
def test_others_cannot_write_advance(app, ctx, role, team):
    client, _ = _client(app, role, team)
    assert _advance(client).status_code == 403
    assert db_session.query(InstallerPayEntry).filter_by(kind="ADVANCE").count() == 0


def test_advance_is_saved_with_memo_and_bad_amounts_refused(ctx):
    entry_id = _made(_advance(ctx.client, amount=300, memo="병원비"))
    db_session.expire_all()
    row = db_session.get(InstallerPayEntry, entry_id)
    assert (row.kind, row.worker_key, row.amount, row.reason, row.order_id) == ("ADVANCE", "가가", 300, "병원비", None)
    for amount in (0, -5, "abc"):
        assert _advance(ctx.client, amount=amount).status_code == 400
    assert ctx.client.post(f"{URL}/entries", json={"kind": "ADVANCE", "worker_name": "가가",
                                                   "amount": 100}).status_code == 400   # 날짜 없음


# --------------------------------------------------------------------------- #
# 셈
# --------------------------------------------------------------------------- #
def test_tax_is_counted_before_advance_and_advance_comes_off_pay(ctx):
    before = {p["worker_key"]: p for p in _view(ctx.client)["people"]}
    for key in ("가가", "나나", "라라"):
        assert before[key]["pay"] > 100
        _made(_advance(ctx.client, key, 100, memo=f"{key} 생활비"))
    view = _view(ctx.client)
    for key, tax_type in (("가가", "NONE"), ("나나", "WITHHOLD_3_3"), ("라라", "VAT_10")):
        p, old = _person(view, key), before[key]
        assert p["tax_type"] == tax_type
        assert (p["total"], p["tax"], p["pay"]) == (old["total"], old["tax"], old["pay"])   # 세금 · 세후는 그대로
        assert p["tax"] == tax_breakdown(old["total"], tax_type)
        assert p["pay_after_advance"] == old["pay"] - 100
        assert (p["advance_total"], p["advance_carry_in"], p["advance_carry_out"]) == (100, 0, 0)
        assert [(a["date"], a["amount"], a["memo"]) for a in p["advances"]] == [(DAY, 100, f"{key} 생활비")]
    summary = view["summary"]
    assert summary["pay_after_advance"] == sum(before[k]["pay"] for k in before) - 300
    assert summary["advance_total"] == 300


def test_overflow_moves_to_next_months_and_month_pays_zero(ctx):
    march_pay = _person(_view(ctx.client), "가가")["pay"]
    _made(_advance(ctx.client, "가가", march_pay + 300, memo="이사 비용"))
    march = _person(_view(ctx.client), "가가")
    assert (march["pay_after_advance"], march["advance_carry_out"]) == (0, 300)
    assert _person(_view(ctx.client), "나나")["advance_carry_out"] == 0   # 사람마다 따로

    april = _person(_view(ctx.client, APRIL), "가가")   # 4월 일 없음 → 0원 행, 넘김이 그대로 또 넘어간다
    assert (april["pay"], april["pay_after_advance"], april["advance_carry_in"], april["advance_carry_out"]) == \
           (0, 0, 300, 300)
    assert {p["worker_key"] for p in _view(ctx.client, APRIL)["people"]} == {"가가"}

    _order("오월", day=f"{MAY}-07", workers=("가가",))
    may = _person(_view(ctx.client, MAY), "가가")
    assert may["pay"] > 300
    assert (may["advance_carry_in"], may["pay_after_advance"], may["advance_carry_out"]) == (300, may["pay"] - 300, 0)


def test_two_overflowing_months_in_a_row_add_up(ctx):
    ctx.today["value"] = date(2031, 4, 20)   # 앞날 가불은 막히므로 오늘을 4월 중순으로
    march_pay = _person(_view(ctx.client), "가가")["pay"]
    _made(_advance(ctx.client, "가가", march_pay + 200))
    _made(_advance(ctx.client, "가가", 50, day=f"{APRIL}-03", memo="사월 가불"))
    april = _person(_view(ctx.client, APRIL), "가가")
    assert (april["advance_carry_in"], april["advance_total"], april["advance_carry_out"]) == (200, 50, 250)
    assert [a["memo"] for a in april["advances"]] == ["사월 가불"]
    assert _person(_view(ctx.client, MAY), "가가")["advance_carry_in"] == 250


def test_advance_only_person_gets_zero_row(ctx):
    ctx.today["value"] = date(2031, 4, 20)
    _made(_advance(ctx.client, "나나", 700, day=f"{APRIL}-10", memo="급한 돈"))
    april = _view(ctx.client, APRIL)
    p = _person(april, "나나")
    assert (p["total"], p["pay"], p["pay_after_advance"], p["advance_total"], p["advance_carry_out"]) == (0, 0, 0, 700, 700)
    assert p["advances"][0]["memo"] == "급한 돈" and p["tax_type"] == "WITHHOLD_3_3" and p["checks"] == []


# --------------------------------------------------------------------------- #
# 마감 · 확인 끝
# --------------------------------------------------------------------------- #
def test_closed_month_refuses_advance_write_and_void(ctx):
    entry_id = _made(_advance(ctx.client, "가가", 100))
    _check_all(ctx.client)
    assert _close(ctx.client).status_code == 201
    assert _advance(ctx.client, "가가", 100).status_code == 409
    assert ctx.client.post(f"{URL}/entries/{entry_id}/void", json={"reason": "잘못 적음"}).status_code == 409
    assert db_session.query(InstallerPayEntry).filter_by(kind="ADVANCE", voided_at=None).count() == 1


def test_writing_or_voiding_advance_undoes_check(ctx):
    _check_all(ctx.client)
    entry_id = _made(_advance(ctx.client, "가가", 100))
    view = _view(ctx.client)
    assert _person(view, "가가")["checked"] is False and _person(view, "나나")["checked"] is True
    gaga = _person(view, "가가")
    assert _check(ctx.client, "가가", gaga["fingerprint"]).status_code == 200
    assert _person(_view(ctx.client), "가가")["checked"] is True
    assert ctx.client.post(f"{URL}/entries/{entry_id}/void", json={"reason": "잘못 적음"}).status_code == 200
    view = _view(ctx.client)
    assert _person(view, "가가")["checked"] is False and _person(view, "가가")["advance_total"] == 0


def test_snapshot_keeps_advance_values_after_close(ctx):
    march_pay = _person(_view(ctx.client), "가가")["pay"]
    _made(_advance(ctx.client, "가가", march_pay + 400, memo="차 수리"))
    keys = ("pay", "pay_after_advance", "advance_total", "advance_carry_in", "advance_carry_out")
    open_view = _person(_view(ctx.client), "가가")
    _check_all(ctx.client)
    assert _close(ctx.client).status_code == 201
    closed = _view(ctx.client)
    assert closed["closed"] is True
    shut = _person(closed, "가가")
    assert {k: shut[k] for k in keys} == {k: open_view[k] for k in keys}
    assert [a["memo"] for a in shut["advances"]] == ["차 수리"]
    assert _person(_view(ctx.client, APRIL), "가가")["advance_carry_in"] == 400   # 다음 달은 사본의 넘김을 읽는다
    preview = ctx.client.get(f"{URL}/closings/preview?month={MONTH}").get_json()["data"]
    assert next(p for p in preview["people"] if p["worker_key"] == "가가")["pay_after_advance"] == 0


# --------------------------------------------------------------------------- #
# 엑셀 · 한 해 보기
# --------------------------------------------------------------------------- #
def test_export_and_year_use_pay_after_advance(ctx):
    _made(_advance(ctx.client, "나나", 100, memo="점심값"))
    view = _view(ctx.client)
    nana = _person(view, "나나")
    rows = _read(build_export(view))["나나"]
    assert _find(rows, "가불")[6] == -100.0 and _find(rows, "가불")[7] == "점심값"
    assert _find(rows, "실지급액")[6] == float(nana["pay"] - 100)
    assert _find(rows, "소득세")[6] == float(nana["tax"]["tax_income"])   # 세금은 가불 빼기 전 합계로

    year = ctx.client.get(f"{URL}/year?year=2031").get_json()["data"]
    months = {m["month"]: m for m in year["months"]}
    people = {p["name"]: p for p in year["people"]}
    assert months[MONTH]["net"] == view["summary"]["pay_after_advance"]
    assert people["나나"]["net"] == nana["pay"] - 100


# --------------------------------------------------------------------------- #
# 쓰기 안전 — 앞날 가불 · 뒤 달이 마감된 달
# --------------------------------------------------------------------------- #
def test_future_dated_advance_is_refused_but_today_passes(ctx):
    """오늘(KST)보다 뒤 날짜 가불은 400, 오늘 날짜는 통과."""
    ctx.today["value"] = date(2031, 3, 10)
    resp = _advance(ctx.client, "가가", 100, day="2031-03-11")
    assert resp.status_code == 400 and resp.get_json()["error"] == "앞날 가불은 적을 수 없습니다."
    assert db_session.query(InstallerPayEntry).filter_by(kind="ADVANCE").count() == 0
    _made(_advance(ctx.client, "가가", 100, day="2031-03-10"))


def test_advance_write_and_void_refused_when_a_later_month_is_closed(ctx):
    """뒤 달이 이미 마감됐으면 앞 달 가불은 적기 · 지우기 모두 409 — 마감 사본의 넘김이 어긋나기 때문."""
    entry_id = _made(_advance(ctx.client, "가가", 100))
    ctx.today["value"] = date(2031, 5, 10)
    _order("사월", day=f"{APRIL}-07", workers=("가가",))
    _check_all(ctx.client, APRIL)
    assert _close(ctx.client, APRIL).status_code == 201
    msg = "뒤 달이 이미 마감돼서 이 달 가불은 고칠 수 없습니다."
    resp = _advance(ctx.client, "가가", 50)
    assert resp.status_code == 409 and resp.get_json()["error"] == msg
    resp = ctx.client.post(f"{URL}/entries/{entry_id}/void", json={"reason": "잘못 적음"})
    assert resp.status_code == 409 and resp.get_json()["error"] == msg
    assert db_session.query(InstallerPayEntry).filter_by(kind="ADVANCE", voided_at=None).count() == 1
