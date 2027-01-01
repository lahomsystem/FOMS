"""나눈 보내기 코드가 옛 코드와 같은 답을 하고, 같은 글을 같은 차례로 보내고, 같은 줄을 남기는지 나란히 돌려 본다."""

from __future__ import annotations

from typing import Any

import pytest
from flask import Flask
from sqlalchemy import event
from sqlalchemy.orm import Session

from foms.areas.channel_push.service import dispatch
from foms.services import channel_client, channel_dispatch
from models import OrderEvent
from tests.areas.channel_push.push_desk import NO_NAMED_URL, NO_URL, ORDER, Desk, both

FIRST = {"cycle_id": "c1", "opened_at": "2026-09-01T00:00:00", "transitions": []}
SECOND = {"cycle_id": "c2", "opened_at": "2026-11-10T00:00:00", "transitions": []}
LONG = "가" * 4001


def as_doc(*cycles: dict[str, Any], history: dict[str, Any] | None = None, content: str = "문짝 처짐") -> dict[str, Any]:
    doc: dict[str, Any] = {"shipment": {"as_content": content}}
    if cycles:
        doc["as_lifecycle"] = {"current_cycle_id": cycles[-1]["cycle_id"], "cycles": list(cycles)}
    return {**doc, "channeltalk_push_as": history} if history is not None else doc


def drawing_doc(*names: str, **more: Any) -> dict[str, Any]:
    return {"drawing_current_files": [{"key": f"d/{name}", "filename": name} for name in names], **more}


def files(category: str, *names: str, **more: Any) -> list[dict[str, Any]]:
    return [{"category": category, "storage_key": f"d/{name}", **more} for name in names]


def round_doc(*sent: Any, status: str = "TRANSFERRED", memo: str = "오른쪽 문짝") -> dict[str, Any]:
    return {"as_drawing": {"current_round_id": "r1", "rounds": [
        {"round_id": "r1", "status": status, "memo": memo, "files": list(sent)}]}}


def messages(answers: list[Any]) -> list[tuple[int, str | None]]:
    return [(status, body.get("message")) for body, status in answers]


# 보내지 않고 끝나는 길


def test_wrong_request(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.order()
        return [desk.press(order_id=ORDER, push_kind="estimate", text="글"), desk.press(text="글"), desk.press(order_id=ORDER),
                desk.press(order_id=ORDER, text="  \n "), desk.press(order_id=ORDER, text=LONG),
                desk.press(push_kind="as"), desk.press(push_kind="drawing"), desk.press(push_kind="measure_room")]

    answers, desk, _ = both(app, story)
    assert [status for _, status in answers] == [400] * 8 and not desk.sent
    assert [text for _, text in messages(answers)[:2]] == ["지원하지 않는 push_kind: estimate", "order_id가 없습니다."]
    assert messages(answers)[4][1] == "텍스트가 너무 깁니다 (최대 4000자)."


def test_text_of_exactly_the_limit_is_sent(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.order()
        return desk.press(order_id=ORDER, text=LONG[1:])

    (_, status), desk, _ = both(app, story)
    assert status == 200 and len(desk.sent) == 1


def test_not_ready(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        ask = {"order_id": ORDER, "text": "글"}
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(channel_client, "CHANNEL_ID", "")
            answers = [desk.press(**ask)]
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CHANNEL_GROUP_MEASUREMENT", "554075")
            patch.delenv("CHANNEL_GROUP_AS")
            answers += [desk.press(**ask), desk.press(**ask, push_kind="as")]
        desk.swap("get_routing_group_id", lambda *_: "")
        return [*answers, desk.press(**ask, push_kind="drawing"), desk.press(**ask, push_kind="drawing_room", as_drawing=True)]

    answers, desk, _ = both(app, story)
    assert [status for _, status in answers] == [503, 410, 503, 503, 503] and not desk.sent
    assert all(body["error"] == body["message"] for body, _ in answers)
    assert answers[3][0]["message"].startswith("CHANNEL_GROUP_DRAWING 환경변수")


def test_no_order(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.order(status="DELETED", deleted_at="2026-01-02 00:00:00")
        return [desk.press(order_id=ORDER, text="글"), desk.press(order_id="77", text="글", push_kind="drawing_room")]

    answers, desk, _ = both(app, story)
    assert messages(answers) == [(404, f"주문 #{ORDER}을 찾을 수 없습니다."), (404, "주문 #77을 찾을 수 없습니다.")] and not desk.sent


def test_manager_room_must_be_found_or_waived(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.user("이영희", room="2001")
        desk.order(1, drawing_doc("a.png"), files("drawing", "a.png"), manager_name="")
        desk.order(2, drawing_doc("a.png"), files("drawing", "a.png"), manager_name="이영희, 없는사람")
        return [desk.press(order_id=number, push_kind="drawing_room", allow_without_manager_room=allow)
                for number in (1, 2) for allow in (None, "true", True)]

    answers, desk, _ = both(app, story)
    assert [status for _, status in answers] == [409, 409, 200] * 2 and answers[0][0]["error"] == "manager_room_unresolved"
    assert "'없는사람'" in answers[3][0]["message"]
    assert [each["groupId"] for each in desk.sent] == ["1005", "1005", "2001"]
    assert [answers[i][0]["manager_room_sent"] for i in (2, 5)] == [False, False]
    assert answers[5][0]["message"].endswith("없는사람(사용자 계정 없음).")


def test_busy_slot_comes_before_text_and_resend(app: Flask) -> None:
    """자리를 못 잡았으면 뒤의 검사에 걸릴 주문이라도 '이미 전송 중' 이라고 답한다."""
    asked: list[Any] = []

    def busy(_db: Any, order_id: int, kind: str) -> bool:
        asked.append((order_id, kind))
        return False

    def story(desk: Desk) -> Any:
        desk.user("이영희", room="2001")
        desk.order(1, {"channeltalk_push": {"pushed": True}}, manager_name="")
        desk.swap("_try_claim_push_slot", busy)
        return [desk.press(order_id="1", text="글"), desk.press(order_id=1, push_kind="as"),
                desk.press(order_id=1, push_kind="drawing_room"),
                desk.press(order_id=1, push_kind="drawing_room", as_drawing=True, allow_without_manager_room=True)]

    answers, desk, _ = both(app, story)
    assert [body["error"] for body, _ in answers] == ["push_in_progress", "push_in_progress", "manager_room_unresolved", "push_in_progress"]
    assert [status for _, status in answers] == [409] * 4 and not desk.sent
    assert asked == [(1, "measurement"), (1, "as"), (1, "drawing_room")] * 2


def test_text_the_server_cannot_compose(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.order(1, as_doc(content=""))
        desk.order(2, {**as_doc(content=LONG), "notes": LONG})
        desk.order(3, drawing_doc("a.png"), files("drawing", "a.png"))
        first = [desk.press(order_id=1, push_kind="as"), desk.press(order_id=2, push_kind="as"),
                 desk.press(order_id=3, push_kind="drawing_room", as_drawing=True)]
        answers = []
        for text in ("", LONG):
            desk.swap("build_drawing_room_push_text", lambda _order, text=text: text)
            desk.swap("build_measure_push_text", lambda _doc, load_date, text=text: text + load_date)
            answers += [desk.press(order_id=3, push_kind="drawing_room"), desk.press(order_id=3, push_kind="measure_room")]
        return first + answers

    answers, desk, _ = both(app, story)
    assert [status for _, status in answers] == [400, 400, 400, 400, 200, 400, 400]
    assert [text.split(" (")[0] for _, text in messages(answers) if text and "너무" in text] == [
        "AS 접수 내용이 너무 깁니다", "도면방 본문이 너무 깁니다", "실측 PUSH 본문이 너무 깁니다"]
    assert len(desk.sent) == 1


def test_bad_attachment_choice(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.order(1, as_doc(FIRST), files("as", "a.png") + files("measurement", "b.png"))
        choices: list[Any] = ["1", {"a": 1}, [1] * 41, [True], ["1"], [1.0], [1, 2], [9]]
        return [desk.press(order_id=1, push_kind="as", attachment_ids=choice) for choice in choices]

    answers, desk, rows = both(app, story)
    assert [status for _, status in answers] == [400] * 8 and not desk.sent and "order_events" not in rows
    assert len({text for _, text in messages(answers)}) == 4


def test_drawing_room_without_drawings(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.order(1, {}, files("drawing", "a.png"))
        desk.order(2, drawing_doc("gone.png"), files("drawing", "a.png"))
        desk.order(3, {**drawing_doc("a.png"), **round_doc()}, files("drawing", "a.png"))
        return [desk.press(order_id=1, push_kind="drawing_room"), desk.press(order_id=2, push_kind="drawing_room"),
                desk.press(order_id=3, push_kind="drawing_room", as_drawing=True)]

    answers, desk, _ = both(app, story)
    assert [text.split(".")[0] for _, text in messages(answers) if text] == [
        "전달된 도면이 없습니다", "현재 전달본 도면을 첨부 목록에서 찾지 못했습니다", "도면방에 보낼 AS 도면이 없습니다"]
    assert not desk.sent


def test_broken_values_are_answered_with_500(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.order(1, {"channeltalk_push": ["깨진 이력"]})
        return [desk.press(order_id="번호", text="글"), desk.press(order_id=1, text=5), desk.press(order_id=1, text="글", change_note=5),
                desk.press(order_id=1, text="글", push_kind=["as"]), desk.press(order_id=1, text="글")]

    answers, desk, _ = both(app, story)
    assert [status for _, status in answers] == [500] * 5 and not desk.sent
    assert all(body == {"success": False, "message": body["error"], "error": "채널톡으로 보내지 못했습니다. 잠시 뒤 다시 해 주세요."}
               for body, _ in answers)


# 다시 보내기


def test_resend_needs_a_note(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.order(saved={"다른 칸": 1}, files=files("measurement", "a.png", "b.png"))
        ask = {"order_id": ORDER, "text": "**글**\n둘째 줄"}
        answers = [desk.press(**ask, change_note="처음이라 버리는 글" * 100), desk.press(**ask), desk.press(**ask, change_note="  "),
                   desk.press(**ask, change_note="가" * 501)]
        answers += [desk.press(by="협력사 직원", **ask, change_note="가"), desk.press(**ask, change_note="나" * 500)]
        return answers, desk.saved()

    (answers, saved), desk, rows = both(app, story)
    assert [status for _, status in answers] == [200, 400, 400, 400, 200, 200] and len(desk.sent) == 3
    history = saved["channeltalk_push"]
    assert list(history) == ["pushed", "message_id", "group_id", "sent_at", "is_modified", "change_log", "attachment_ids", "max_attachment_id"]
    assert [(line["by"], line["message_id"]) for line in history["change_log"]] == [("협력사 직원", "msg-2"), ("홍길동", "msg-3")]
    assert len(rows["order_events"]) == len(rows["order_mutation_receipts"]) == len(rows["domain_side_effect_outbox"]) == 3
    assert answers[0][0]["files_count"] == 2 and set(answers[0][0]) > {"success", "files_count"}


def test_new_as_case_is_not_a_resend(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        sent = {"pushed": True, "as_cycle_id": "c1", "sent_at": "2026-09-02T00:00:00+00:00", "max_attachment_id": 1}
        desk.order(1, as_doc(FIRST, SECOND, history=sent), files("as", "old.png", "new.png", "", f"{NO_URL}.png"))
        desk.order(2, as_doc(FIRST, history=sent))
        first = [desk.press(order_id=1, push_kind="as"), desk.press(order_id=1, push_kind="as"), desk.press(order_id=2, push_kind="as")]
        again = [desk.press(order_id=number, push_kind="as", text="쓰지 않는 글", change_note="고침") for number in (1, 2)]
        return first + again, desk.saved(1)["channeltalk_push_as"]

    (answers, history), desk, _ = both(app, story)
    assert [status for _, status in answers] == [200, 400, 400, 200, 200]
    assert desk.sent[0]["dto"]["plainText"].startswith("새 AS 접수 (2번째 AS)") and history["as_cycle_id"] == "c2"
    assert history["is_modified"] is True and history["max_attachment_id"] >= 2


# 첨부 고르기


def test_chosen_attachments_keep_their_order(app: Flask) -> None:
    names = [f"{number:02}.png" for number in range(1, 24)]

    def story(desk: Desk) -> Any:
        desk.order(1, as_doc(), files("as", *names, "표.pdf"))
        doc = []
        for chosen in ([3, 1, 3, 2], [], list(range(23, 0, -1)), None):
            desk.press(order_id=1, push_kind="as", attachment_ids=chosen, change_note="고침")
            doc.append(desk.saved(1)["channeltalk_push_as"])
        return [(each["attachment_ids"], each["max_attachment_id"]) for each in doc]

    seen, desk, _ = both(app, story)
    assert seen[:3] == [([3, 1, 2], 3), ([], 3), (list(range(23, 3, -1)), 23)]
    assert [[each["fileName"] for each in room["dto"]["files"]] for room in desk.sent[:2]] == [["03.png", "01.png", "02.png"], []]


def test_each_kind_sends_its_own_files(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        moved = {"drawing_transfer_history": [{"action": "TRANSFER", "files": [{"key": "d/old.png"}]}]}
        rows = files("measurement", "m.png", "m.pdf", f"{NO_URL}.png", "m.mp4") + files("drawing", "old.png", "now.png", "partner_draft/x.png")
        rows += files("measurement", "이름빈.png", filename="", file_type="") + files("construction", "c.png")
        desk.order(1, drawing_doc("now.png", **moved), rows)
        desk.order(2, None, files("measurement", *(f"{number}.png" for number in range(25))), is_regional=True,
                   construction_type="협력사", shipping_scheduled_date="2026-03-04")
        answers = [desk.press(order_id=1, text="글", push_kind=kind) for kind in ("measurement", "drawing", "measure_room")]
        return [*answers, desk.press(order_id=2, push_kind="measure_room"), desk.press(order_id=2, text="글")]

    answers, desk, _ = both(app, story)
    assert [body["files_count"] for body, _ in answers] == [4, 1, 4, 20, 20]
    assert [room["groupId"] for room in desk.sent] == ["1001", "1002", "1004", "1004", "1001"]
    assert [each["fileName"] for each in desk.sent[1]["dto"]["files"]] == ["now.png"]


def test_drawing_room_files_are_named_after_the_customer(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        names = ["2.png", f"{NO_URL}.png", f"{NO_NAMED_URL}.png", "1.pdf"]
        desk.order(1, drawing_doc(*names), files("drawing", *reversed(names), "옛것.png"), customer_name=' 김:철"수 ')
        desk.order(2, drawing_doc("1.png"), files("drawing", "1.png"), customer_name=" ")
        many = [f"{number}.png" for number in range(25)]
        desk.order(3, drawing_doc(*many), files("drawing", *many))
        return [desk.press(order_id=number, push_kind="drawing_room", text="쓰지 않는 글") for number in (1, 2, 3)]

    answers, desk, _ = both(app, story)
    assert [body["files_count"] for body, _ in answers] == [3, 1, 20]
    assert [each["fileName"] for each in desk.sent[0]["dto"]["files"]] == ["김철수1.png", "김철수2.png", "김철수3.pdf"]
    assert [each["url"].endswith("named=True") for each in desk.sent[0]["dto"]["files"]] == [True, False, True]
    assert desk.sent[1]["dto"]["files"][0]["fileName"] == "1.png"


@pytest.mark.parametrize("status", ["TRANSFERRED", "CONFIRMED"])
def test_as_drawing_goes_to_the_drawing_room(app: Flask, status: str) -> None:
    def story(desk: Desk) -> Any:
        sent = [{"key": "as/1.png", "filename": "문짝.png"}, "깨진 값", {"filename": "열쇠없음"}, {"key": "as/2.png"},
                *({"key": f"as/{number}.png"} for number in range(3, 25))]
        before = {"channeltalk_push_drawing_room": {"pushed": True}}
        desk.order(1, {**round_doc(*sent, status=status), **before}, files("drawing", "a.png"))
        ask = {"order_id": 1, "push_kind": "drawing_room", "as_drawing": True}
        return [desk.press(**ask), desk.press(**ask), desk.press(**ask, change_note="고침")], desk.saved(1)

    (answers, saved), desk, _ = both(app, story)
    assert [code for _, code in answers] == [200, 400, 200] and answers[0][0]["files_count"] == 20
    assert desk.sent[0]["dto"]["plainText"].startswith("[AS] 김철수 · AS 도면 1차\n오른쪽 문짝")
    assert saved["channeltalk_push_drawing_room"] == {"pushed": True}
    assert saved["channeltalk_push_as_drawing_room"]["attachment_ids"] == []


def test_as_drawing_keeps_its_own_name_without_a_customer(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        sent = [{"key": "as/1.pdf", "filename": "문짝.pdf"}, {"key": "as/2.png"}, {"key": 3, "filename": "서랍.png"}]
        desk.order(1, round_doc(*sent), customer_name=" ")
        desk.order(2, round_doc())
        return [desk.press(order_id=number, push_kind="drawing_room", as_drawing=True) for number in (1, 2)]

    answers, desk, _ = both(app, story)
    assert answers[0][0]["files_count"] == 3
    assert [each["fileName"] for each in desk.sent[0]["dto"]["files"]] == ["문짝.pdf", "AS.png", "서랍.png"]


def test_as_mark_counts_only_for_the_drawing_room(app: Flask) -> None:
    """도면방으로 보낼 때가 아니면 ``as_drawing`` 이 와도 고른 종류의 방과 이력 칸을 그대로 쓴다."""
    def story(desk: Desk) -> Any:
        desk.order(1, {})
        return desk.press(order_id=1, push_kind="measurement", text="글", as_drawing=True), desk.saved(1)

    ((_, status), saved), desk, _ = both(app, story)
    assert status == 200 and len(desk.sent) == 1
    assert "channeltalk_push_as_drawing_room" not in saved


def test_measure_room_text_comes_from_the_saved_order(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.order(1, {"parties": {"customer": {"name": "이영희", "phone": "010-0000-0000"}},
                       "site": {"address_full": "서울 어느 길 1"}})
        desk.order(2, None)
        return [desk.press(order_id=number, push_kind="measure_room") for number in (1, 2)]

    answers, desk, _ = both(app, story)
    assert answers[0][1] == 200 and "이영희" in desk.sent[0]["dto"]["plainText"]


def test_partner_draft_is_left_out_only_of_the_order_room(app: Flask) -> None:
    """협력사가 올린 초안은 발주방에 보낼 때만 뺀다."""
    def story(desk: Desk) -> Any:
        rows = [{"category": kind, "storage_key": f"d/partner_draft/{kind}.png"} for kind in ("measurement", "drawing")]
        desk.order(1, {}, rows)
        return [desk.press(order_id=1, text="글", push_kind=kind) for kind in ("measurement", "drawing")]

    answers, _, _ = both(app, story)
    assert [(status, body["files_count"]) for body, status in answers] == [(200, 1), (200, 0)]


def test_chosen_files_up_to_the_limit(app: Flask) -> None:
    """확인창에서 고른 번호는 딱 40개까지 받는다."""
    def story(desk: Desk) -> Any:
        desk.order(1, as_doc())
        return [desk.press(order_id=1, push_kind="as", attachment_ids=list(range(1, 1 + count))) for count in (41, 40)]

    answers, _, _ = both(app, story)
    assert answers[0][1] == 400 and "최대 40개" in answers[0][0]["message"]
    assert "최대 40개" not in str(answers[1][0].get("message"))


# 보내기와 담당자 개인방


def test_manager_rooms_after_the_shared_room(app: Flask) -> None:
    refused = {"error": {"message": "없는 방"}}

    def story(desk: Desk) -> Any:
        desk.user("이영희", room="2001")
        desk.user("김철수", room="2002")
        desk.user("방없는사람")
        answers = []
        # 도면방 → 이영희 → 김철수 차례로 채널톡이 돌려줄 답.
        for number, replies in enumerate(([], [{}, refused], [{}, RuntimeError("끊김"), ValueError("깨짐")]), start=1):
            desk.order(number, drawing_doc("a.png"), files("drawing", "a.png"), manager_name="이영희, 김철수")
            desk.answers = list(replies)
            answers.append(desk.press(order_id=number, push_kind="drawing_room"))
        desk.order(4, drawing_doc("a.png"), files("drawing", "a.png"), manager_name="방없는사람")
        desk.order(5, drawing_doc("a.png"), files("drawing", "a.png"), manager_name="이영희/방없는사람")
        return answers + [desk.press(order_id=number, push_kind="drawing_room") for number in (4, 5)]

    answers, desk, rows = both(app, story)
    assert [status for _, status in answers] == [200] * 5
    assert [each["groupId"] for each in desk.sent] == ["1005", "2001", "2002"] * 3 + ["1005", "1005", "2001"]
    assert [body["manager_room_sent"] for body, _ in answers] == [True, False, False, False, False]
    assert "message" not in answers[0][0]
    assert answers[1][0]["message"] == "도면방에는 보냈지만 담당자 '이영희, 김철수' 개인방 전송이 1곳 실패했습니다."
    assert "2곳" in answers[2][0]["message"]
    assert len(rows["order_events"]) == 5
    assert [line for line in desk.log if line.startswith("커밋")]


def test_manager_room_that_was_quietly_skipped_is_told(app: Flask) -> None:
    """오류 없이 '안 보냄'만 돌아와도 개인방에 보냈다고 적지 않는다."""
    results = [{"success": True, "message_id": "msg-1"}, {"success": False, "message_id": None}]

    def story(desk: Desk) -> Any:
        desk.user("이영희", "2001")
        desk.order(1, drawing_doc("a.png"), files("drawing", "a.png"), manager_name="이영희")
        left = list(results)
        desk.swap("dispatch_order_event", lambda **_: left.pop(0))
        return desk.press(order_id=1, push_kind="drawing_room")

    (body, status), _, _ = both(app, story)
    assert (status, body["manager_room_sent"]) == (200, False) and "실패" in body["message"]


def test_refused_send_is_answered_with_502_and_leaves_no_record(app: Flask) -> None:
    def story(desk: Desk) -> Any:
        desk.user("이영희", room="2001")
        desk.order(1, drawing_doc("a.png"), files("drawing", "a.png"), manager_name="이영희")
        desk.answers = [{"error": {"message": "없는 방"}}, RuntimeError("열쇠 없음")]
        answers = [desk.press(order_id=1, push_kind="drawing_room"), desk.press(order_id=1, text="글")]
        for place in (channel_dispatch, dispatch):
            desk.patch.setattr(place, "send_group_message", lambda **_: {"success": False, "message_id": None})
        answers.append(desk.press(order_id=1, text="글"))
        return answers

    answers, desk, rows = both(app, story)
    assert [status for _, status in answers] == [502] * 3 and len(desk.sent) == 2
    assert answers[0][0] == {"success": False, "message": "채널톡 API 오류: 없는 방", "error": "없는 방"}
    assert "order_events" not in rows and "order_mutation_receipts" not in rows


@pytest.mark.parametrize("failure", [TimeoutError("늦음"), RuntimeError("기록 못 함")])
def test_crash_while_sending_or_recording(app: Flask, failure: Exception) -> None:
    def fail(session: Session, *_: Any) -> None:
        if any(isinstance(row, OrderEvent) for row in session.new):
            raise failure

    def story(desk: Desk) -> Any:
        desk.order(1, {"앞": 1})
        desk.answers = [failure]
        answers = [desk.press(order_id=1, text="글")]
        event.listen(Session, "before_flush", fail)
        try:
            answers.append(desk.press(order_id=1, text="글"))
        finally:
            event.remove(Session, "before_flush", fail)
        return answers, desk.saved(1)

    (answers, saved), desk, rows = both(app, story)
    assert [status for _, status in answers] == [502 if isinstance(failure, RuntimeError) else 500, 502]
    assert [body.get("maybe_sent") for body, _ in answers] == [None, True]  # 나간 글을 또 보내지 않게 방부터 보라고 한다
    assert len(desk.sent) == 2 and saved == {"앞": 1} and "order_mutation_receipts" not in rows
    assert "되돌리기" in desk.log


def test_unknown_sender(app: Flask) -> None:
    """누구인지 모르는 요청은 글이 나간 뒤에 기록에서 막힌다."""
    def story(desk: Desk) -> Any:
        desk.order(1)
        return desk.press(0, order_id=1, text="글"), desk.press(0, by="협력사 직원", order_id=1, text="글")

    answers, desk, rows = both(app, story)
    assert [status for _, status in answers] == [502, 502] and len(desk.sent) == 2 and "order_events" not in rows
    assert all(body["maybe_sent"] for body, _ in answers)
    assert [room["dto"]["botName"] for room in desk.sent] == ["FOMS", "FOMS협력사 직원"]


# 보낸 기록


def test_record_of_one_send(app: Flask) -> None:
    old_log = [{"note": str(number)} for number in range(20)]

    def story(desk: Desk) -> Any:
        desk.order(saved={"channeltalk_push": {"pushed": True, "change_log": old_log, "attachment_ids": [7, 9]}})
        same = {"result": {"message_id": "m-1"}, "attachment_ids": [1, "2", True, 3], "is_resend": True, "change_note": "고침"}
        answers = [desk.record(**same), desk.record(**same)]
        first = desk.saved()["channeltalk_push"]
        answers += [desk.record(result=result) for result in ({}, {}, {"message_id": "긴" * 65}, {"message_id": "긴" * 64}, {"message_id": 5})]
        answers.append(desk.record(result={"message_id": "e-1"}, push_kind="estimate", history_key="channeltalk_push_estimate",
                                   attachment_ids=[], as_cycle_id="c9", group_id=None))
        return answers, first, desk.saved()

    (answers, first, saved), desk, rows = both(app, story)
    assert [each["replayed"] for each in answers] == [False, True] + [False] * 6
    assert len(first["change_log"]) == 20 and first["change_log"][-1]["note"] == "고침"
    assert first["attachment_ids"] == [1, 1, 3] and first["max_attachment_id"] == 9
    assert "attachment_ids" not in saved["channeltalk_push"] and saved["channeltalk_push_estimate"]["as_cycle_id"] == "c9"
    assert len(rows["order_events"]) == 7 and len(rows["domain_side_effect_outbox"]) == 4
    assert sum("dedupe 생략" in line for line in desk.log) == 1 and sum("message_id 미수신" in line for line in desk.log) == 2
