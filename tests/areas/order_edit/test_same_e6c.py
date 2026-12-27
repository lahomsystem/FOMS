"""주문서 칸(할인 · 이름 뱃지 · 여러 날짜 · 보낸 기록)의 스타일이 옛것과 같은지 본다."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.areas.order_edit.test_same_e5c import _rules

ROOT = Path(__file__).resolve().parents[3]
OLD = ROOT / "static/css/orders"
NEW = ROOT / "frontend/order_edit/fields"

SHEETS = ("erp-date-multi.css", "erp-discount-items.css", "erp-name-chips.css", "erp-send-trace.css")


@pytest.mark.parametrize("name", SHEETS)
def test_rules_keep_their_order_and_values(name: str) -> None:
    text = (OLD / name).read_text(encoding="utf-8")
    if name == "erp-name-chips.css":
        # 원래 입력칸을 숨기는 줄은 우선 표시 없이도 화면이 같다(브라우저에서 견줌).
        assert text.count("display: none !important;") == 1
        text = text.replace("display: none !important;", "display: none;")
    old = _rules(text)
    assert old
    assert _rules((NEW / name).read_text(encoding="utf-8")) == old
