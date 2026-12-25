"""설치 시공비 3-A — 모자란 돈 넘기기 · 석 달 지난 안 드린 달 알림 · 열린 달 엑셀 표시(설계서 §5.2.4).

- 지난달 조정으로 합계가 0 밑이면 이번 달은 0원을 드리고, 모자란 돈은 다음 달에 '지난달 남은 금액' 줄로 뺀다.
  그다음 달도 모자라면 또 넘긴다. 석 달 견줌 한도와 상관없이 끊기지 않는다.
- 마감 풀기 · 다시 마감 · 돈 드림 되돌리기 뒤에도 두 번 빠지지 않는다.
- 석 달이 지난 달에 아직 돈을 안 드린 기사님이 있으면 알림이 계속 뜬다.
- 열린 달 엑셀의 '모두' 장 위에 '마감 전 — 숫자가 바뀔 수 있습니다'.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다.
"""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from db import db_session
from tests.support.crew_pay_paths import month_adjustments
from models import Order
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
)
from tests.domains.test_installer_pay_export import _read

APRIL, MAY, JUNE = "2031-04", "2031-05", "2031-06"


def _paid(client, key, month=MONTH):
    resp = client.post(f"{URL}/statements/{_statements(month)[key].id}/paid")
    assert resp.status_code == 200, resp.get_json()


def _close_month(ctx, month, today):
    ctx.today["value"] = today
    _check_all(ctx.client, month)
    resp = _close(ctx.client, month)
    assert resp.status_code == 201, resp.get_json()


def _cancel(order_id):
    order = db_session.get(Order, order_id)
    order.status = "CANCELLED"
    db_session.commit()


def _negative_april(ctx):
    """3월 마감 · 모두 돈 드림 → 3월 가가 주문 취소 → 4월 가가 합계 −10,000."""
    _close_month(ctx, MONTH, date(2031, 4, 2))
    for key in ("가가", "나나", "라라"):
        _paid(ctx.client, key)
    _cancel(ctx.orders[0])


def _carries(person):
    return [(a["source_month"], a["amount"]) for a in person["adjustments"] if a["kind"] == "carry"]


def test_negative_total_pays_zero_and_says_it_moves_on(ctx):
    _negative_april(ctx)
    april = _view(ctx.client, APRIL)
    gaga = _person(april, "가가")
    assert (gaga["total"], gaga["pay"]) == (-10_000, 0)
    notice = next(n for n in april["closing"]["notices"] if n["code"] == "NEGATIVE_TOTAL")
    assert "다음 달" in notice["message"] and "따로 챙겨" not in notice["message"]
    assert notice["message"].endswith("니다.")   # 합니다체


def test_negative_total_is_carried_month_after_month(ctx):
    _negative_april(ctx)
    _close_month(ctx, APRIL, date(2031, 5, 2))
    assert _statements(APRIL)["가가"].gross == -10_000
    may = _person(_view(ctx.client, MAY), "가가")
    assert _carries(may) == [(APRIL, -10_000)] and may["total"] == -10_000 and may["pay"] == 0

    _close_month(ctx, MAY, date(2031, 6, 2))   # 5월도 모자람 → 또 넘김
    _order("6월 일", day="2031-06-10", workers=("가가",), width="9000")   # 30자
    june = _person(_view(ctx.client, JUNE), "가가")
    assert _carries(june) == [(MAY, -10_000)]
    assert june["total"] == 30_000 - 10_000


def test_carry_survives_beyond_the_three_month_window(ctx):
    _negative_april(ctx)
    _close_month(ctx, APRIL, date(2031, 5, 2))
    ctx.today["value"] = date(2031, 10, 2)
    september = _person(_view(ctx.client, "2031-09"), "가가")   # 5·6·7·8월은 아무도 마감하지 않음
    assert _carries(september) == [(APRIL, -10_000)]


def test_carry_is_not_taken_twice(ctx):
    _negative_april(ctx)
    _close_month(ctx, APRIL, date(2031, 5, 2))
    assert _carries(_person(_view(ctx.client, MAY), "가가")) == [(APRIL, -10_000)]

    # 4월 마감 풀기 → 5월에서 빠짐 → 다시 마감 → 한 번만
    resp = ctx.client.post(f"{URL}/closings/{APRIL}/reopen", json={"reason": "다시 봄"})
    assert resp.status_code == 200, resp.get_json()
    assert all(not _carries(p) for p in _view(ctx.client, MAY)["people"])
    _close_month(ctx, APRIL, date(2031, 5, 2))
    assert _carries(_person(_view(ctx.client, MAY), "가가")) == [(APRIL, -10_000)]

    # 돈 드림 · 되돌리기 뒤에도 한 번만
    _paid(ctx.client, "가가", APRIL)
    sid = _statements(APRIL)["가가"].id
    assert ctx.client.post(f"{URL}/statements/{sid}/paid/undo", json={"reason": "잘못 누름"}).status_code == 200
    assert _carries(_person(_view(ctx.client, MAY), "가가")) == [(APRIL, -10_000)]

    # 5월에 일을 해서 갚고 마감하면 6월에는 넘어오는 것이 없다
    _order("5월 일", day="2031-05-10", workers=("가가",), width="9000")
    _close_month(ctx, MAY, date(2031, 6, 2))
    assert _statements(MAY)["가가"].gross == 20_000
    june = _view(ctx.client, JUNE)
    assert all(not _carries(p) for p in june["people"])


def test_carry_skips_a_month_whose_closing_was_undone(ctx):
    """5월은 마감했다가 풀었으니 마지막 마감 달은 4월이다. 석 달보다 뒤인 9월에도 4월의 모자란 돈이 넘어온다."""
    _negative_april(ctx)
    _close_month(ctx, APRIL, date(2031, 5, 2))
    _close_month(ctx, MAY, date(2031, 6, 2))
    resp = ctx.client.post(f"{URL}/closings/{MAY}/reopen", json={"reason": "다시 봄"})
    assert resp.status_code == 200, resp.get_json()
    _paid(ctx.client, "가가", APRIL)   # 돈까지 드린 달은 안 드린 달 알림으로 찾을 수 없다
    ctx.today["value"] = date(2031, 10, 2)
    assert _carries(_person(_view(ctx.client, "2031-09"), "가가")) == [(APRIL, -10_000)]


def test_carry_rows_show_in_excel(ctx):
    _negative_april(ctx)
    _close_month(ctx, APRIL, date(2031, 5, 2))
    resp = ctx.client.get(f"{URL}/export?month={MAY}&worker=가가")
    assert resp.status_code == 200
    rows = _read(resp.data)["가가"]
    carry = next(r for r in rows if r and r[0] == "지난달 남은 금액")
    assert carry[6] == -10_000.0 and "4월" in carry[7]


def test_carry_already_taken_by_a_later_closed_month_is_not_repeated():
    """순수 셈 — 4월 모자란 돈을 6월이 먼저 받아 마감했으면, 5월을 볼 때는 넘기지 않는다."""
    def row(month, worker, status, gross, adjustments=()):
        return SimpleNamespace(month=month, worker_name=worker, status=status, gross=gross,
                               lines={"worker": worker, "days": [], "adjustments": list(adjustments),
                                      "basis": {"pay": {}, "shipment": {}}})

    taken = {"source_month": APRIL, "kind": "carry", "day": None, "order_id": None, "item_ref": None,
             "amount": -10_000}
    rows = {APRIL: [row(APRIL, "가가", "CLOSED", -10_000)], JUNE: [row(JUNE, "가가", "CLOSED", 0, [taken])]}
    out, _ = month_adjustments(MAY, statements_by_month=rows, recompute=lambda m: [], canon_key=str)
    assert out == {}
    rows.pop(JUNE)
    out, _ = month_adjustments(MAY, statements_by_month=rows, recompute=lambda m: [], canon_key=str)
    assert [(x["kind"], x["amount"]) for x in out["가가"]["lines"]] == [("carry", -10_000)]


# --------------------------------------------------------------------------- #
# 석 달 지난 달에 아직 안 드린 기사님 — 알림이 계속 뜬다
# --------------------------------------------------------------------------- #
def test_old_unpaid_month_keeps_a_notice(ctx):
    _close_month(ctx, MONTH, date(2031, 4, 2))
    _paid(ctx.client, "가가")
    ctx.today["value"] = date(2031, 9, 1)
    for month in ("2031-07", "2031-08"):
        notices = _view(ctx.client, month)["closing"]["notices"]
        assert sorted((n["code"], n["worker"]) for n in notices) == [("OLD_UNPAID", "나나"), ("OLD_UNPAID", "라라")]
        assert all(n["message"].startswith("2031년 3월 ") for n in notices)
    _paid(ctx.client, "나나")
    _paid(ctx.client, "라라")
    assert _view(ctx.client, "2031-08")["closing"]["notices"] == []


# --------------------------------------------------------------------------- #
# 열린 달 엑셀 — '모두' 장 위에 마감 전 표시
# --------------------------------------------------------------------------- #
OPEN_MARK = "마감 전 — 숫자가 바뀔 수 있습니다"


def test_open_month_excel_says_numbers_may_change(ctx):
    rows = _read(ctx.client.get(f"{URL}/export?month={MONTH}").data)["모두"]
    assert rows[1] and rows[1][0] == OPEN_MARK
    _close_month(ctx, MONTH, date(2031, 4, 2))
    rows = _read(ctx.client.get(f"{URL}/export?month={MONTH}").data)["모두"]
    assert all(OPEN_MARK not in [c for c in r if isinstance(c, str)] for r in rows)
