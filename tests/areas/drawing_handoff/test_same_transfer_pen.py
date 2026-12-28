"""펜으로 적은 최종 도면이 빠지는 전달을 옛 주소와 새 주소가 똑같이 되묻는지 견준다."""

from __future__ import annotations

from typing import Any

import pytest

import foms.areas.drawing_pen.service.final_pen_guard as new_guard
import foms.services.orders.final_pen_guard as old_guard
from tests.areas.drawing_handoff.transfer_sides import crew, drawn_order, sheets, transfer  # noqa: F401 — 준비물
from tests.support.drawing_fix_transfer_seed import key, patch, sd_of


def _pen(order_id: int, stamp: str = "20261227_233807") -> str:
    return f"orders/{order_id}/drawing/{stamp}_abcd_drawing1_final_pen.png"


def _made(drawer: Any, stage: str) -> int:
    oid = drawn_order("CONFIRMED", drawer, stage=stage)
    patch(oid, drawing_current_files=[{"key": _pen(oid), "filename": "도면1_최종.png", "sheet_id": "s0"},
                                      *sd_of(oid)["drawing_current_files"][1:]])
    return oid


@pytest.mark.parametrize("stage", ["CONFIRM", "PRODUCTION", "CONSTRUCTION"])
@pytest.mark.parametrize(("sent", "mode", "acked", "status"), [
    ("s0", "APPEND", False, 409), ("s0", "APPEND", True, 200), ("s1", "REPLACE_ALL", False, 409), ("s1", "APPEND", False, 200)])
def test_losing_a_pen_drawing(transfer: Any, crew: Any, stage: str, sent: str, mode: str, acked: bool, status: int) -> None:
    oid = _made(crew.drawer, stage)
    body = {"files": sheets(oid, sent), "note": "치수 고침", "mode": mode, "ack_order_made": True,
            "ack_worked": [f"pen:{_pen(oid)}"] if acked else []}
    code, answer = transfer.send(crew.drawer, oid, body)["answer"][-1][:2]
    assert code == status
    assert (answer.get("data") or {}).get("code") == ("PEN_FINAL_LOST" if status == 409 else None)


def test_same_marks() -> None:
    current = [{"key": _pen(7), "sheet_id": "s0"}, {"key": key(7, "s1"), "sheet_id": "s1"}, "이상한 줄"]
    pending = [{"sheet_id": sheet, "key": f"orders/7/drawing_wizard/exports/{stamp}_x.png"}
               for sheet in ("s0", "s1") for stamp in ("20261223_053941", "20261229_000000", "시각 없음")]
    marked = new_guard.mark_older_than_pen(pending, current)
    assert marked == old_guard.mark_older_than_pen(pending, current)
    assert [item["older_than_pen"] for item in marked] == [True, False, False, False, False, False]
