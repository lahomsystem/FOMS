"""도면 한 장을 올리고 읽고 지우는 주소가 옛것과 같은 답 · 같은 저장 · 같은 기록을 남기는지 견준다."""

from __future__ import annotations

from typing import Any

import pytest

import foms.areas.drawing_detail.service.blueprint_backfill as new_fill
import foms.services.orders.blueprint_projection as old_fill
from db import db_session
from foms.services.orders.upload_ticket import UploadTicketError, UploadTicketForbidden
from tests.areas.drawing_confirm.revision_sides import people
from tests.areas.drawing_detail.blueprint_sides import BlueprintSides, document_of, waiting_ticket
from tests.areas.drawing_detail.detail_world import make


@pytest.fixture
def both(app: Any, monkeypatch: pytest.MonkeyPatch) -> BlueprintSides:
    """도면 한 장 주소의 옛 쪽과 새 쪽."""
    return BlueprintSides(app, monkeypatch)


@pytest.fixture
def staff(app: Any) -> Any:
    """시험에 나오는 사람들."""
    return people()


def _order(**pieces: Any) -> int:
    return make(lambda _number: pieces)


def _steps(seen: dict[str, Any], name: str) -> list[Any]:
    return [step for step in seen["trace"] if step[0] == name]


@pytest.mark.parametrize("filename", ["a.png", "a.JPG", "a.jpeg", "a.gif", "a.webp", "a.pdf", "점없음", "a.exe", " ", "", None, 3])
def test_asking_to_upload_is_the_same(both: BlueprintSides, staff: Any, filename: Any) -> None:
    seen = both.press("upload", staff.sales, _order(), {"filename": filename, "size": 10})
    assert seen["answer"][0][0] in (200, 400)
    if filename == "a.JPG":
        assert _steps(seen, "signed")[0][2] == "image/jpeg"


@pytest.mark.parametrize("size", [None, "글자", "12", 0, -1, 10**12])
def test_file_size_is_checked_the_same(both: BlueprintSides, staff: Any, size: Any) -> None:
    both.press("upload", staff.sales, _order(), {"filename": "a.png", "size": size})


def test_people_who_may_not_write_are_refused_the_same(both: BlueprintSides, staff: Any) -> None:
    number = _order()
    for action in ("upload", "complete", "delete"):
        assert both.press(action, staff.viewer, number, {"filename": "a.png", "size": 1})["answer"][0][0] == 403
        for who in (staff.drawer, staff.admin, staff.chief):
            both.press(action, who, number, {"filename": "a.png", "size": 1})


def test_missing_order_and_empty_body_are_the_same(both: BlueprintSides, staff: Any) -> None:
    for action in ("upload", "complete", "read", "delete"):
        assert both.press(action, staff.sales, 999999, {"filename": "a.png", "size": 1})["answer"][0][0] in (400, 404)
        both.press(action, staff.sales, _order())
        both.press(action, None, _order())


def test_finishing_the_first_upload_is_the_same(both: BlueprintSides, staff: Any) -> None:
    number = _order(blueprint={"customer": "그대로 둘 값"})
    seen = both.press("complete", staff.sales, number, waiting_ticket(both, staff.sales, number))
    assert seen["answer"][0][0] == 200 and "commit" in seen["trace"]
    assert _steps(seen, "log_access")[0][2]["action"] == "BLUEPRINT_UPLOADED"
    saved, url = document_of(number)
    assert saved["customer"] == "그대로 둘 값" and saved["current"]["view_url"] == url
    assert both.press("read", staff.viewer, number)["answer"][0][1]["url"] == url


def test_replacing_and_deleting_are_the_same(both: BlueprintSides, staff: Any) -> None:
    number = _order()
    first, second = (waiting_ticket(both, staff.sales, number, name) for name in ("a.png", "b.png"))
    both.press("complete", staff.sales, number, first)
    seen = both.press("complete", staff.admin, number, second)
    assert _steps(seen, "reserve")[0][1]["payload"]["object_key"] == first["key"]
    both.press("complete", staff.admin, number, second)  # 같은 것을 한 번 더 누름
    gone = both.press("delete", staff.sales, number)
    assert gone["answer"][0][1]["data"]["removed"] is True
    assert _steps(gone, "reserve")[0][1]["payload"]["object_key"] == second["key"]
    assert document_of(number) == ({}, None)
    assert both.press("delete", staff.sales, number)["answer"][0][1]["data"] == {"removed": False}


def test_wrong_tickets_are_refused_the_same(both: BlueprintSides, staff: Any) -> None:
    number, other = _order(), _order()
    ask = waiting_ticket(both, staff.sales, number)
    for body in ({**ask, "ticket_id": 999999}, {**ask, "ticket_id": "글자"}, {**ask, "key": ask["key"] + "x"}, {**ask, "key": " "},
                 {**ask, "key": None}, {"key": ask["key"]}):
        assert both.press("complete", staff.sales, number, body)["answer"][0][0] == 400
    assert both.press("complete", staff.sales, other, ask)["answer"][0][0] == 400
    assert document_of(number) == document_of(other) == (None, None)


def test_old_address_only_is_read_and_deleted_the_same(both: BlueprintSides, staff: Any) -> None:
    number = make(lambda _number: {"blueprint": "글자"}, columns={"blueprint_image_url": "https://example.com/a.png"})
    assert both.press("read", staff.sales, number)["answer"][0][1]["url"] == "https://example.com/a.png"
    both.press("delete", staff.sales, number)
    for current in ({"object_key": None, "view_url": "/a"}, {"object_key": "k", "attachment_id": 999}, {}):
        kept = _order(blueprint={"current": current})
        both.press("read", staff.sales, kept)
        both.press("delete", staff.sales, kept)


@pytest.mark.parametrize("error", [RuntimeError("멈춤"), UploadTicketError("올릴 수 없음"), UploadTicketForbidden("권한 없음")])
def test_stops_in_the_middle_are_the_same(both: BlueprintSides, staff: Any, error: Exception) -> None:
    number = _order()
    ask = waiting_ticket(both, staff.sales, number)
    both.press("complete", staff.sales, number, ask)
    again = waiting_ticket(both, staff.sales, number, "b.png")
    both.broken("order_audit_context", error)
    want = {UploadTicketError: 400, UploadTicketForbidden: 403}.get(type(error), 500)
    seen = both.press("complete", staff.sales, number, again)
    assert seen["answer"][0][0] == want and "commit" not in seen["trace"]
    assert len(_steps(seen, "log_handled_exception")) == (want == 500)
    assert both.press("delete", staff.sales, number)["answer"][0][0] == 500
    both.broken("issue_ticket", error)
    assert both.press("upload", staff.sales, number, {"filename": "a.png", "size": 1})["answer"][0][0] == want
    both.broken("get_current_blueprint", error)
    assert both.press("read", staff.sales, number)["answer"][0][0] == 500


def test_failing_to_save_is_the_same(both: BlueprintSides, staff: Any) -> None:
    number = _order()
    ask = waiting_ticket(both, staff.sales, number)
    both.fail_commit = True
    for action, body in (("upload", {"filename": "a.png", "size": 1}), ("complete", ask)):
        assert both.press(action, staff.sales, number, body)["answer"][0][0] == 500


def test_filling_from_the_old_column_is_the_same(both: BlueprintSides) -> None:
    for url in ("https://example.com/a.png", "", None):
        make(lambda _number: {}, columns={"blueprint_image_url": url})
    number = _order()
    make(lambda _number: {"blueprint": {"current": {"object_key": "k"}}}, columns={"blueprint_image_url": "/api/files/view/k"})
    db_session.get(old_fill.Order, number).blueprint_image_url = f"/api/files/view/orders/{number}/blueprint/a.png"
    db_session.commit()

    def run(code: Any) -> list[Any]:
        seen = [vars(code.verify_blueprint_coverage(db_session))]
        for apply in (False, True, True):
            seen.append(vars(code.apply_blueprint_backfill(db_session, apply=apply)))
            seen.append(vars(code.verify_blueprint_coverage(db_session)))
        seen.append([(row.id, row.structured_data.get("blueprint")) for row in db_session.query(old_fill.Order).order_by(old_fill.Order.id)])
        seen.append(code.remove_backfill_projection(db_session))
        db_session.commit()
        return seen

    both.patch.setattr(new_fill, "now_utc_naive", old_fill.now_utc_naive)
    seen = both.compare(lambda: run(old_fill), lambda: run(new_fill))["answer"]
    assert seen[1] == {"total": 3, "exact": 1, "ambiguous": 1, "projected": 2, "already_present": 1, "applied": False}
    assert seen[-1] == 2 and seen[-3]["coverage_complete"] is True
