"""AS 기록을 적고 · 고치고 · 지우고 · 해결 여부를 남기는 주소를 옛 코드와 새 코드로 견준다."""

from __future__ import annotations

import pytest

from foms.areas.as_visits.service.log import AS_LOG_TEXT_MAX
from foms.areas.as_visits.service.log_change import add_verdict, hide_log_entry, rewrite_log_entry
from foms.areas.as_visits.service.log_edit import AS_LOG_RAW_MAX, read_verdict
from tests.areas.as_visits.register_pair import add_order
from tests.areas.as_visits.visit_pair import (
    add_case,
    ask,
    broken,
    emptied,
    hide,
    pair,  # noqa: F401 — pytest 가 이름으로 찾는 준비
    rewrite,
    staff,  # noqa: F401 — pytest 가 이름으로 찾는 준비
)

LONG = "가" * (AS_LOG_TEXT_MAX + 1)
HUGE = "<b></b>" * (AS_LOG_RAW_MAX // 7 + 1)
CHANGES = [ask("log", type="memo", text="메모"), ask("verdict", verdict="resolved"), rewrite("m1", "고침"), hide("m1")]
NAMES = ["적기", "판정", "고치기", "지우기"]
#: 저장을 확정한 뒤에는 캐시만 비운다. 그리는 일은 확정하기 앞이다.
ENDING = {"적기": "_render_as_log_entry", "판정": "_render_as_log_entry", "고치기": "_render_as_log_entry",
          "지우기": "_render_as_timeline_cell"}


def _line(left, log_id):
    """저장된 기록 한 줄."""
    return next(line for line in left.document["shipment"]["as_log"] if line["id"] == log_id)


@pytest.mark.parametrize(("change", "name"), zip(CHANGES, NAMES), ids=NAMES)
def test_every_change_draws_then_saves_then_clears_caches(pair, staff, change, name):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    left = pair(staff["office"], change)
    assert left.status == 200 and left.body["success"] is True
    order = [call[0] for call in left.journal]
    drawn, cleared = order.index(ENDING[name]), order.index("_invalidate_shipment_asrec_caches")
    assert order.index("_audit_as") < drawn < cleared == len(order) - 1
    assert "저장" in order[drawn:cleared]
    assert left.journal[-1][1][-1] is (name == "판정")


@pytest.mark.parametrize("change", CHANGES, ids=NAMES)
@pytest.mark.parametrize("who", ["drawing", "installer", "admin", "sales"])
def test_every_change_by_other_people(pair, staff, change, who):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    pair(staff[who], change)


@pytest.mark.parametrize("change", [
    ask("log", order_id=9, text="메모"), ask("verdict", order_id=9, verdict="resolved"),
    rewrite("m1", "고침", order_id=9), hide("m1", order_id=9)], ids=NAMES)
def test_missing_order(pair, staff, change):  # noqa: F811 — pytest 준비를 받는다
    assert pair(staff["office"], change).status == 404


@pytest.mark.parametrize("change", CHANGES, ids=NAMES)
@pytest.mark.parametrize("err", [ValueError("맞지 않음"), RuntimeError("멈춤")], ids=["409", "500"])
def test_failed_save_is_rolled_back(pair, staff, change, err):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    left = pair(staff["office"], broken("_load_order_structured_data_for_update", err), change)
    assert left.status == (409 if isinstance(err, ValueError) else 500)
    assert not left.calls("_audit_as") and not left.calls("_invalidate_shipment_asrec_caches")


@pytest.mark.parametrize("change", [rewrite("m1", "고침"), hide("m1")], ids=["고치기", "지우기"])
def test_line_that_vanished_before_the_lock(pair, staff, change):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    left = pair(staff["office"], emptied, change)
    assert (left.status, left.body["message"]) == (409, "항목을 찾을 수 없습니다.")


@pytest.mark.parametrize("log_id", ["al_legacy_1", "none", "old", "s1", "v1", "m2", "gone"])
@pytest.mark.parametrize("who", ["office", "sales"])
@pytest.mark.parametrize("way", [lambda log_id: rewrite(log_id, "고침"), hide], ids=["고치기", "지우기"])
def test_lines_that_may_not_change(pair, staff, way, who, log_id):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    left = pair(staff[who], way(log_id))
    if log_id == "none":
        assert left.status == 404
    elif log_id == "m2":
        assert left.status == (200 if who == "office" else 403)
    elif log_id != "gone":
        assert left.status == 400


def test_hiding_twice_saves_once(pair, staff):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    left = pair(staff["office"], hide("m1"), hide("m1"))
    assert [status for status, _ in left.answers[1:]] == [200, 200]
    assert len(left.calls("_audit_as")) == 1 and left.answers[1][1] == left.answers[2][1]
    assert _line(left, "m1")["text"] == "전화함" and _line(left, "m1")["deleted_by"] == "이영희"


@pytest.mark.parametrize("text", [None, "", "<p></p>", LONG, HUGE, "<b>굵게</b><script>x()</script>", 7],
                         ids=["없음", "빈 글", "빈 줄", "긴 글", "아주 긴 글", "꾸민 글", "숫자"])
@pytest.mark.parametrize("way", ["log", "verdict", "patch"])
def test_text_rules(pair, staff, way, text):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    change = rewrite("m1", text) if way == "patch" else ask(way, type="memo", verdict="unresolved", text=text)
    left = pair(staff["office"], change)
    assert left.status == (400 if text in (LONG, HUGE) or (way != "verdict" and not text) else 200)


@pytest.mark.parametrize("kind", [None, "memo", "MEMO ", "call", "system", "verdict", "production", "action"])
def test_kinds_people_may_write(pair, staff, kind):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    pair(staff["office"], ask("log", type=kind, text="메모"))


def test_first_line_keeps_the_old_text(pair, staff):  # noqa: F811 — pytest 준비를 받는다
    add_order("COMPLETED", shipment={"as_content": "옛 글"})
    left = pair(staff["office"], ask("log", type="memo", text="메모"))
    assert len(left.document["shipment"]["as_log"]) == 2


@pytest.mark.parametrize(("change", "symptom"), [
    (rewrite("r1", "새 글"), "새 글"), (rewrite("r0", "새 글"), "문이 안 닫힘"), (rewrite("m1", "새 글"), "문이 안 닫힘"),
    (hide("r1"), "서랍도 흔들림"), (hide("r0"), "문이 안 닫힘"), (hide("m1"), "문이 안 닫힘")])
def test_symptom_follows_the_current_reception(pair, staff, change, symptom):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    assert pair(staff["office"], change).document["shipment"]["as_content"] == symptom


def test_hiding_every_reception_empties_the_symptom(pair, staff):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    assert pair(staff["office"], hide("r1"), hide("r2")).document["shipment"]["as_content"] == ""


@pytest.mark.parametrize("status", ["RECEIVED", "COMPLETED"])
@pytest.mark.parametrize("verdict", ["resolved", "unresolved", " Resolved ", "", "maybe", None])
@pytest.mark.parametrize("pending", [True, False])
def test_verdict_and_the_pending_mark(pair, staff, status, verdict, pending):  # noqa: F811 — pytest 준비를 받는다
    add_case(status, as_pending=pending)
    left = pair(staff["office"], ask("verdict", verdict=verdict, text="부품 없음"))
    if verdict in ("", "maybe", None):
        assert left.status == 400
        return
    answers = {"resolved": False, "unresolved": True if status == "RECEIVED" else pending}
    assert bool(left.document["shipment"]["as_pending"]) is answers[verdict.strip().lower()]
    assert left.body["entry"]["text"] == "부품 없음" and left.body["current_round"] >= 1


@pytest.mark.parametrize("change", [
    ask("log", key="k", type="memo", text="메모"), ask("verdict", key="k", verdict="resolved"),
    rewrite("m1", "고침", key="k")], ids=NAMES[:3])
def test_same_request_twice(app, pair, staff, change):  # noqa: F811 — pytest 준비를 받는다
    app.config["PROPAGATE_EXCEPTIONS"] = False
    add_case()
    left = pair(staff["office"], change, change)
    assert [status for status, _ in left.answers[1:]] == [200, 500]


def test_document_changes_without_a_person():
    sd = {"shipment": {"as_log": [{"id": "a", "type": "reception", "text": "가"}], "as_content": "가"}}
    line = rewrite_log_entry(sd, "a", "나", None)
    assert (line["text"], line["edited_by"], sd["shipment"]["as_content"]) == ("나", "", "가")
    hide_log_entry(sd, "a", None)
    assert (line["deleted"], line["deleted_by"], sd["shipment"]["as_content"]) == (True, "", "가")
    added = add_verdict(sd, "unresolved", "", None)
    assert (added["entry"]["by"], added["entry"]["by_id"], added["current_round"]) == ("", None, 2)
    for change in (rewrite_log_entry, hide_log_entry):
        with pytest.raises(ValueError, match="항목을 찾을 수 없습니다."):
            change({}, "a", *(("나", None) if change is rewrite_log_entry else (None,)))


def test_verdict_text_is_checked_before_the_verdict():
    assert read_verdict({"verdict": " RESOLVED "}) == ("resolved", "")
    assert read_verdict({"verdict": "unresolved", "text": "가" * AS_LOG_TEXT_MAX})[1] == "가" * AS_LOG_TEXT_MAX
    with pytest.raises(ValueError, match="너무 깁니다"):
        read_verdict({"verdict": "maybe", "text": LONG})
