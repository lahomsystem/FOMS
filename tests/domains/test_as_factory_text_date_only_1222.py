"""생산 첫 화면 AS 사유 — 돈 글을 뺀 뒤 날짜만 남으면 사유로 보이지 않는다(#6640 '12/18', 사장님 2026-12-22 "날짜만 남으면 안 보이기")."""
from __future__ import annotations

import pytest

from foms.services.orders.as_content_text import as_factory_text


def _sd(*memos: str, reception: str = "") -> dict:
    log = [{"type": "memo", "text": m, "ts": f"2026-12-1{i}T10:00:00"} for i, m in enumerate(memos)]
    return {"shipment": {"as_log": log, "as_content": reception}}


@pytest.mark.parametrize("memo", [
    "12/18<br>50,000원 입금", "12/18, 입금 완료", "12/18 / 입금 완료", "2026-12-18, 5만원", "12월 18일, 비용 5만원", "12/18(금), 결제함",
])
def test_date_only_leftover_is_not_a_reason(memo):
    assert as_factory_text(_sd(memo)) == ""


def test_date_only_newest_memo_falls_back_to_older_real_memo():
    assert as_factory_text(_sd("문짝 교체", "12/18, 입금 완료")) == "문짝 교체"


@pytest.mark.parametrize("memo,want", [
    ("12/18 문짝 교체, 5만원 입금", "12/18 문짝 교체"),   # 날짜가 붙은 진짜 사유는 그대로, 날짜가 '12, 18'로 깨지지 않는다
    ("800*2000, 입금 완료", "800*2000"),                    # 치수는 날짜가 아니다
    ("12/18<br>경첩 2개", "12/18\n경첩 2개"),
])
def test_real_reason_stays(memo, want):
    assert as_factory_text(_sd(memo)) == want


def test_date_only_reception_uses_memo():
    assert as_factory_text(_sd("서랍 레일 교체", reception="12/18")) == "서랍 레일 교체"
