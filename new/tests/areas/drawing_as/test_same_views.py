"""AS 도면을 읽어 화면에 보여 주는 규칙을 옛 함수와 새 함수에 똑같이 시키고 견준다."""

from __future__ import annotations

import itertools
from types import SimpleNamespace
from typing import Any

import pytest

import app as _app  # noqa: F401 — 앱을 먼저 불러와야 순환 없이 열린다
from foms.api.drawing import as_drawing as old_routes
from foms.areas.drawing_as.service import drawing as new
from foms.areas.drawing_as.service import drawing_sent as new_sent
from foms.areas.drawing_as.service import drawing_steps as new_steps
from foms.areas.drawing_as.service import drawing_views as new_views
from foms.services.orders import as_drawing as old
from foms.services.orders import as_drawing_sent as old_sent
from foms.services.orders import as_drawing_views as old_views
from tests.areas.drawing_as.rule_sides import both
from tests.support.short_ids import short

NOW = "2026-12-01T00:00:00"
STATUSES = ["WAITING", "IN_PROGRESS", "TRANSFERRED", "RETURNED", "CONFIRMED", "CANCELLED", None]
FILES: dict[str, Any] = {
    "없음": None, "빈 목록": [], "쓸 수 없는 것뿐": ["글", {"key": "  "}, {"name": "자리 없음"}],
    "섞임": ["글", {"key": ""}, {"key": "a.png", "sheet_id": "s1"}, {"key": "b.pdf"}]}
SENT = {"action": "TRANSFER", "at": NOW, "by_name": "홍길동"}
HISTORIES: list[Any] = [None, "글", [], [{"action": "START"}], [SENT, None, {**SENT, "at": "나중", "by_name": None}, "글"]]
SHEETS = [{"id": "s1"}, {"id": "s2", "as_round_id": "r1"}, {"id": 3, "as_round_id": "r2"}, {"as_round_id": "r1"}, "글"]
CYCLES = {"current_cycle_id": "c1", "cycles": [{
    "cycle_id": "c1", "opened_at": NOW, "received_date": "2026-12-02", "classification": {},
    "transitions": [{"seq": 1, "command": "AS_REGISTER", "from": "NONE", "to": "RECEIVED", "payload": {}}]}]}


def _round(rid: str, status: Any, **more: Any) -> dict[str, Any]:
    return {"round_id": rid, "no": 5, "status": status, "memo": " 문짝 ", "opened_at": NOW, **more}


def _book(rounds: Any, current: Any = None, **more: Any) -> dict[str, Any]:
    return {"as_drawing": {"current_round_id": current, "rounds": rounds}, **more}


def _order(sd: Any, stage: Any = "COMPLETED", **more: Any) -> SimpleNamespace:
    return SimpleNamespace(structured_data=sd, erp_stage_code=stage, status=stage, **more)


def _read_everything(sd: Any) -> dict[str, Any]:
    """차수를 읽는 규칙에 모두 물어 견주고 답을 모은다."""
    rules = {"files": (old.as_drawing_files, new.as_drawing_files), "sent": (old_sent.sent_rounds, new_sent.sent_rounds),
             "latest": (old_sent.latest_round, new_sent.latest_round), "text": (old_views.status_text, new_views.status_text),
             "view": (old_views.status_view, new_views.status_view),
             "room": (old_views.room_push_round, new_views.room_push_round),
             "flat": (old._sync_flat_status, new.sync_flat_status)}
    seen = {name: both(was, now, sd) for name, (was, now) in rules.items()}
    for rnd in [*new.rounds(sd), {"round_id": "없음"}, {"round_id": "없음", "no": "7"}]:
        both(old.round_no, new.round_no, sd, rnd)
        both(old.round_view, new.round_view, sd, rnd)
        both(old_views.room_push_text, new_views.room_push_text, "CLAUDE-TEST-손님", sd, rnd)
    return seen


@pytest.mark.parametrize("files", FILES.values(), ids=FILES)
@pytest.mark.parametrize("first", STATUSES)
@pytest.mark.parametrize("second", STATUSES)
def test_two_rounds_are_read_the_same(first, second, files):
    """두 차수의 상태와 파일이 어떻게 섞여도 보일 차수 · 글 · 파일이 같다."""
    for current, history in itertools.product(["r1", "r2", None, "없음"], HISTORIES):
        rounds = [_round("r1", first, files=[{"key": "old.png"}], history=[SENT]), "글",
                  _round("r2", second, files=files, history=history)]
        _read_everything(_book(rounds, current, as_drawing_status="옛 값"))


def test_what_is_shown():
    """몇 가지는 답까지 못 박는다. 그만둔 차수는 건너뛰고, 열린 차수가 확인한 차수보다 먼저다."""
    done, open_, gone = _round("r1", "CONFIRMED", files=[{"key": "a"}]), _round("r2", "RETURNED"), _round("r3", "CANCELLED")
    seen = _read_everything(_book([done, open_, gone], "r2"))
    assert seen["view"] == {"title": "AS 도면 2차 · 고쳐 달라고 함", "words": ["2차", "고치는", "중"]}
    assert (seen["files"], seen["latest"], seen["room"]["round_id"]) == ([{"key": "a"}], open_, "r1")
    empty = _read_everything(_book([gone], "r3"))
    assert (empty["view"], empty["text"], empty["latest"], empty["sent"], empty["files"]) == (None, "", None, [], [])


@pytest.mark.parametrize("sd", [None, "글", [], {}, {"as_drawing": []}, {"as_drawing": {"rounds": {}}, "as_drawing_status": "남음"},
                                {"as_drawing": {"rounds": []}, "as_drawing_status": "남음"}], ids=short)
def test_strange_documents_are_read_the_same(sd):
    """차수가 하나도 없거나 꼴이 틀린 문서도 같게 읽는다."""
    _read_everything(sd)
    both(old.round_view, new.round_view, sd, None)
    both(old_views.wizard_config_view, new_views.wizard_config_view, _order(sd), sd)


@pytest.mark.parametrize("rnd", [None, "글", {}])
def test_last_transfer_without_a_round_is_the_same(rnd):
    """차수가 아니면 보낸 기록도 없다."""
    assert both(old_sent.last_transfer, new_sent.last_transfer, rnd) is None


@pytest.mark.parametrize("memo", [None, "", "  ", "한 줄", "가" * 200, "가" * 201], ids=short)
def test_room_text_is_the_same(memo):
    """도면방 글은 메모를 200자까지만 싣는다."""
    rnd = _round("r1", "TRANSFERRED", memo=memo)
    text = both(old_views.room_push_text, new_views.room_push_text, "CLAUDE-TEST-손님", _book([rnd], "r1"), rnd)
    assert text == "[AS] CLAUDE-TEST-손님 · AS 도면 1차" + (f"\n{memo[:200]}" if (memo or "").strip() else "")


SCHEDULES: list[Any] = [None, "글", {"construction": "글"}, {"construction": {"date": "2026-11-20"}}]


@pytest.mark.parametrize("stage", ["CS", "COMPLETED", "CONSTRUCTION", "DRAWING"])
@pytest.mark.parametrize("current", ["r1", "r2", None])
@pytest.mark.parametrize("cycle", [CYCLES, None], ids=["접수 열림", "접수 없음"])
def test_wizard_and_request_button_are_the_same(stage, current, cycle):
    """마법사에 넘기는 값과 [도면팀 부탁] 단추를 보일지가 단계 · 차수 · 접수마다 같다."""
    rounds = [_round("r1", "WAITING", opened_at=None, memo=None), _round("r2", "CONFIRMED")]
    for schedule in SCHEDULES:
        sd = _book(rounds, current, as_lifecycle=cycle, schedule=schedule, drawing_wizard={"sheets": SHEETS})
        seen = both(old_views.wizard_config_view, new_views.wizard_config_view, _order(sd, stage), sd)
        assert (seen is None) is (stage in ("CONSTRUCTION", "DRAWING"))
        if seen:
            assert seen["locked_sheet_ids"] == (["s1", "3"] if current == "r1" else ["s1", "s2", "3"])
            assert seen["as_received_date"] == ("2026-12-02" if cycle else "")
        may = both(old_views.can_request, new_views.can_request, _order(sd, stage))
        assert may is (seen is not None and cycle is not None and current != "r1")
        assert both(old_views.can_request, new_views.can_request, _order(sd, stage, partner_org_id=3)) is False
    assert both(old_views.can_request, new_views.can_request, _order(None, stage)) is False


@pytest.mark.parametrize("shipment", [None, "글", {}, {"as_content": "<p>문이 <b>안</b> 닫혀요</p>"}, {"as_content": "가" * 301}],
                         ids=short)
def test_open_reception_is_the_same(shipment):
    """열린 AS 접수의 내용은 300자까지만, 접수가 없으면 비운다."""
    seen = both(old_routes._open_as_view, new_steps.open_as_view, {"as_lifecycle": CYCLES, "shipment": shipment})
    assert seen["cycle_id"] == "c1" and len(seen["content"]) <= 300
    assert both(old_routes._open_as_view, new_steps.open_as_view, {"shipment": shipment}) is None


@pytest.mark.parametrize("stage", ["COMPLETED", "DRAWING"])
@pytest.mark.parametrize("current", ["r1", "r2", None])
@pytest.mark.parametrize("sheet", ["s1", "s2", "3", "새 시트"])
def test_why_a_sheet_picture_is_refused_is_the_same(stage, current, sheet):
    """시공이 끝난 주문에서 어느 시트의 그림을 막는지와 그 까닭이 같다."""
    sd = _book([_round("r1", "IN_PROGRESS"), _round("r2", "CANCELLED")], current, drawing_wizard={"sheets": SHEETS})
    why = both(old.sheet_png_block_reason, new.sheet_png_block_reason, _order(sd, stage), sd, sheet)
    assert (why is None) is (stage == "DRAWING" or (current == "r1" and sheet in ("s2", "새 시트")))


@pytest.mark.parametrize("team", ["DRAWING", " DRAWING ", "SALES", "PRODUCTION", None])
@pytest.mark.parametrize("status", ["WAITING", "IN_PROGRESS", "TRANSFERRED", None])
def test_who_may_upload_as_photos_is_the_same(team, status):
    """AS 접수까지 하고 시작한 도면팀 본인만, 작업 중일 때만 AS 사진을 올린다."""
    user = SimpleNamespace(team=team, id=7)
    for opened_by, registered, log_id in itertools.product([7, 8, None], [True, False], ["al_1", " ", None]):
        sd = _book([_round("r1", status, opened_by=opened_by, registered_as=registered)], "r1") if status else {}
        rules = (old.drawing_starter_may_upload_as_photo, new.drawing_starter_may_upload_as_photo)
        may = both(*rules, user, sd, log_id)
        assert may is bool(team and team.strip() == "DRAWING" and status == "IN_PROGRESS" and opened_by == 7
                           and registered and log_id == "al_1")
        assert both(*rules, None, sd, log_id) is False
