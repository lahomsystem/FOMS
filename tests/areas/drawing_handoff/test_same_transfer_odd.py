"""드물게 생기는 주문으로 전달한 것과, 작은 규칙 함수의 답이 옛것과 같은지 본다."""

from __future__ import annotations

import copy
import itertools
import json
from typing import Any

import pytest

import foms.api.drawing.erp_orders_drawing as old
import foms.areas.drawing_handoff.service.transfer_hotfix as new_hotfix
import foms.areas.drawing_handoff.service.transfer_marks as new_marks
from tests.areas.drawing_confirm.revision_sides import asked, row, steps
from tests.areas.drawing_handoff.transfer_sides import crew, drawn_order, sheets, transfer, upload  # noqa: F401 — 준비물
from tests.support.drawing_fix_transfer_seed import patch, sd_of, seed_pending
from tests.support.drawing_new_names import in_code


def _status(seen: dict[str, Any]) -> int:
    return seen["answer"][-1][0]


def test_request_left_open_after_status_moved_on(transfer: Any, crew: Any) -> None:
    oid = drawn_order("TRANSFERRED", crew.drawer, requests=[asked(crew.sales.id)])
    assert _status(transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0"), "mode": "APPEND"})) == 200


def test_sheet_and_file_together_after_install(transfer: Any, crew: Any) -> None:
    oid = drawn_order("CONFIRMED", crew.drawer, stage="COMPLETED")
    seen = transfer.send(crew.drawer, oid, {"files": [upload(oid, "a"), *sheets(oid, "s0")]})
    assert seen["answer"][0][1]["error"] == "USE_AS_TRANSFER"


@pytest.mark.parametrize("extra", [
    {"drawing_status": None, "drawing_transfer_history": []}, {"parties": None}, {"channeltalk_push_drawing": {"pushed": False}},
    {"channeltalk_push_drawing": "글자"}, {"channeltalk_push_drawing": {"pushed": True}}])
@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
def test_odd_documents(transfer: Any, crew: Any, extra: dict[str, Any], stage: str) -> None:
    oid = drawn_order("PENDING", crew.drawer, stage=stage)
    patch(oid, **extra)
    assert _status(transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0"), "note": "고침", "mode": "APPEND"})) == 200


@pytest.mark.parametrize("sig", ["v1:abcdef0123456789", "", None])
def test_saved_sheet_keeps_its_mark(transfer: Any, crew: Any, sig: str | None) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    seed_pending(oid, "s0")
    wizard = copy.deepcopy(sd_of(oid)["drawing_wizard"])
    wizard["pending"]["s0"]["sig"] = sig
    patch(oid, drawing_wizard=wizard)
    seen = transfer.send(crew.drawer, oid, {"pending_sheet_ids": ["s0"], "mode": "APPEND"})
    assert _status(seen) == 200 and (row(seen, oid)["drawing_current_files"][0].get("sig") or "") == (sig or "")


def test_more_than_twenty_drawings(transfer: Any, crew: Any) -> None:
    oid = drawn_order("CONFIRMED", crew.drawer, stage="PRODUCTION", sheets=23)
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, *(f"s{n}" for n in range(23))), "note": "모두 고침"})
    assert _status(seen) == 200
    assert max(len((n["facts"] or {}).get("sheets") or []) for n in seen["tables"]["notifications"]) == 20


def test_factory_hears_about_every_transfer(transfer: Any, crew: Any) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0")})
    assert steps(seen, "apply_production_change_alert")[0][1][1:] == ["drawing", "도면 재전달"]


def test_who_was_told() -> None:
    for target in itertools.product((None, "", "SALES", "DRAWING", "CS"), (None, "", "홍길동"), (None, "ADMIN")):
        assert new_marks.transfer_target_info(*target) == old._transfer_target_info(*target), target


FILES = ([], [{"key": "a"}], [{"key": " a "}], [{"key": "b"}], [{"key": None}], [None], [{}], [{"key": "a"}, {"key": "b"}])


@pytest.mark.parametrize("push", [None, "글자", {}, {"pushed": False}, {"pushed": True}, {"pushed": True, "stale_drawing_at": "전"}])
def test_channel_message_gets_old(push: Any) -> None:
    for was, now in itertools.product(FILES, FILES):
        found = []
        for module in (old, new_marks):
            document = {"channeltalk_push_drawing": copy.deepcopy(push), "다른 칸": 1}
            answer = module._mark_order_push_stale(document, was, now, "2026-11-28 03:00:00")
            found.append(json.dumps([answer, document], ensure_ascii=False))
        assert found[0] == found[1], (was, now)


@pytest.mark.parametrize("team", [None, "", "DRAWING", "PRODUCTION", "없는 팀"])
@pytest.mark.parametrize("changed", [None, {}, {"replaced": [2], "added": [3], "removed": [1]}])
def test_words_for_the_factory(crew: Any, team: Any, changed: Any) -> None:
    crew.drawer.team = team
    for who, answered, note in itertools.product((crew.drawer, None), (True, False), ("", " ", "고침", None)):
        found = [in_code(module, "_hotfix_production_detail")(who, "이영희", answered_revision=answered, changed=changed, note=note)
                 for module in (old, new_hotfix)]
        assert found[0] == found[1]
