"""기록 한 줄을 고치고, 감추고, 판정을 적는 함수를 문서만 주고 바로 불러 본다."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest

from foms.areas.as_visits.service.billing import read_billing_decision
from foms.areas.as_visits.service.log_change import add_verdict, hide_log_entry, rewrite_log_entry
from foms.areas.as_visits.service.log_edit import read_verdict

WHO = SimpleNamespace(id=7, name="김철수")


def _document(state: str = "RECEIVED") -> dict:
    """지난 건과 지금 건의 기록이 섞인 문서. 줄이 아닌 값도 하나 끼어 있다."""
    return {
        "as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "transitions": [{"to": state}]}]},
        "shipment": {"as_content": "처음", "as_log": [
            "글자",
            {"id": "old", "type": "reception", "cycle_id": "c0", "text": "지난 접수"},
            {"id": "first", "type": "reception", "cycle_id": "c1", "text": "첫 접수"},
            {"id": "memo", "type": "memo", "cycle_id": "c1", "text": "메모"},
            {"id": "last", "type": "reception", "cycle_id": "c1", "text": "다시 접수"},
        ]},
    }


@pytest.mark.parametrize(("log_id", "symptom"), [("old", "처음"), ("memo", "처음"), ("last", "새 글")])
def test_rewriting_moves_the_symptom_only_for_the_current_reception(log_id, symptom):
    sd = _document()
    line = rewrite_log_entry(sd, log_id, "새 글", WHO)
    assert line is next(e for e in sd["shipment"]["as_log"][1:] if e["id"] == log_id)
    assert (line["text"], line["edited_by"]) == ("새 글", "김철수")
    assert datetime.fromisoformat(line["edited_at"])
    assert sd["shipment"]["as_content"] == symptom


@pytest.mark.parametrize(("log_id", "symptom"), [("old", "처음"), ("memo", "처음"), ("last", "첫 접수")])
def test_hiding_moves_the_symptom_to_the_reception_that_is_left(log_id, symptom):
    sd = _document()
    hide_log_entry(sd, log_id, WHO)
    line = next(e for e in sd["shipment"]["as_log"][1:] if e["id"] == log_id)
    assert (line["deleted"], line["deleted_by"]) == (True, "김철수") and line["text"]
    assert datetime.fromisoformat(line["deleted_at"])
    assert sd["shipment"]["as_content"] == symptom


@pytest.mark.parametrize(("left_text", "symptom"), [(None, ""), (12, "12")])
def test_symptom_is_always_text(left_text, symptom):
    sd = _document()
    sd["shipment"]["as_log"][2]["text"] = left_text
    hide_log_entry(sd, "last", WHO)
    assert sd["shipment"]["as_content"] == symptom
    hide_log_entry(sd, "first", WHO)
    assert sd["shipment"]["as_content"] == ""


@pytest.mark.parametrize(("state", "verdict", "pending"), [
    ("RECEIVED", "unresolved", True), ("RECEIVED", "resolved", False),
    ("COMPLETED", "unresolved", None), ("COMPLETED", "resolved", False)])
def test_finished_case_is_not_marked_pending_again(state, verdict, pending):
    sd = _document(state)
    entry = add_verdict(sd, verdict, "부품 없음", WHO)["entry"]
    assert (entry["text"], entry["by"], entry["by_id"]) == ("부품 없음", "김철수", 7)
    assert sd["shipment"].get("as_pending") is pending


def test_missing_line_is_told_in_plain_words():
    for change in (lambda sd: rewrite_log_entry(sd, "none", "가", WHO), lambda sd: hide_log_entry(sd, "none", WHO)):
        with pytest.raises(ValueError, match=r"^항목을 찾을 수 없습니다\.$"):
            change(_document())


def test_billing_reason_is_needed_only_after_it_was_confirmed():
    before = {"shipment": {"as_billing": {"type": "paid", "amount": 3, "confirmed": False}}}
    assert read_billing_decision(before, {"type": "free", "reason": 5}) == ("free", "5")
    assert read_billing_decision(before, {"type": "free"}) == ("free", "")
    assert read_billing_decision(before, {"type": "paid"}) == ("paid", "")
    before["shipment"]["as_billing"]["confirmed"] = True
    with pytest.raises(ValueError, match=r"^판정 전환 시 사유는 필수입니다\.$"):
        read_billing_decision(before, {"type": "free"})
    for wrong in ({}, {"type": 7}):
        with pytest.raises(ValueError, match="판정 유형이 올바르지 않습니다"):
            read_billing_decision(before, wrong)


@pytest.mark.parametrize(("data", "message"), [
    ({}, "판정은 완결(resolved)/미결(unresolved)만 허용됩니다."),
    ({"verdict": 7}, "판정은 완결(resolved)/미결(unresolved)만 허용됩니다."),
    ({"verdict": "resolved", "text": "가" * 20_000}, "내용이 너무 깁니다."),
    ({"verdict": "resolved", "text": " " * 100_001}, "내용이 너무 깁니다."),
])
def test_verdict_requests_that_are_refused(data, message):
    with pytest.raises(ValueError) as refused:
        read_verdict(data)
    assert str(refused.value) == message
