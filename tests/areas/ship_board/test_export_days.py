"""기간 보기 엑셀이 줄마다 적는 날이 옛 코드와 같은지 본다."""
from __future__ import annotations

from datetime import date
from types import ModuleType
from typing import Any

import pytest
from flask import Flask

from foms.areas.ship_board.routes import page
from foms.web.shipment import dashboard

SPAN = ("2026-12-10", "2026-12-20")


class _Line:
    """날짜만 있는 줄."""

    def __init__(self, *days: Any) -> None:
        self.days = days


def _days(monkeypatch: pytest.MonkeyPatch, code: ModuleType, lines: list[_Line], *rest: Any) -> list[str]:
    """엑셀을 만드는 함수가 받은 '줄의 날' 함수로 줄마다 날을 묻는다."""
    monkeypatch.setattr(code, "extract_dashboard_target_dates", lambda line: line.days)
    asked: list[str] = []

    def fake(rows: list[_Line], day_of: Any) -> bytes:
        asked.extend(day_of(row) for row in rows)
        return b"x"

    monkeypatch.setattr(code, "build_shipment_xlsx", fake)
    with Flask(__name__).test_request_context():
        code._shipment_xlsx_response(lines, *rest)
    return asked


@pytest.mark.parametrize("code", [dashboard, page], ids=["old", "new"])
def test_day_of_each_line(monkeypatch: pytest.MonkeyPatch, code: ModuleType) -> None:
    dated = _Line(date(2026, 12, 18), "2026-12-12", date(2026, 12, 1))
    hoped, bare = _Line(), _Line("2027-01-05")
    lines = [dated, hoped, bare]
    assert _days(monkeypatch, code, lines, None, SPAN, {hoped: date(2026, 12, 15)}) == ["2026-12-12", "2026-12-15", SPAN[0]]
    assert _days(monkeypatch, code, lines, "2026-12-16", None, {}) == ["2026-12-16"] * 3
