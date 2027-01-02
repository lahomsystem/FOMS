"""협력사 AS 접수 · 고치기 · 파일 올리기 주소가 옛 코드와 새 코드에서 같게 도는지 본다. AS방 보내기는 가짜다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.api.partner import as_intake as old_api
from foms.areas.partner_portal.routes import as_intake as new_api
from models import Order, OrderAttachment
from tests.areas.partner_portal.routes_kit import boom, form_request, order_of, outside_for, status_of
from tests.security.partner_fixtures import _to_stage, world  # noqa: F401

REGISTER = (old_api.register_as, new_api.register_as)
EDIT = (old_api.edit_as, new_api.edit_as)
UPLOAD = (old_api.upload_as_file, new_api.upload_as_file)


def _done_order(app: Any, world: dict) -> int:
    order_id = order_of(app, world)
    _to_stage(order_id, "COMPLETED")
    db_session.expire_all()
    return order_id


def _outside(app: Any) -> Any:
    outside = outside_for(app)
    outside.twin.swap("foms.api.channel.channel_integration:run_manual_push",
                      lambda *_args, **_kwargs: ({"success": True}, 200))
    return outside


def _data(seen: Any) -> dict:
    return seen.result.get_json()["data"]


PHOTOS = {
    "none": ([], 0, False),
    "two": ([("photos", "a.jpg", b"x"), ("photos", "b.mp4", b"x")], 2, False),
    "heic": ([("photos", "a.jpg", b"x"), ("photos", "b.heic", b"not a picture")], 1, True),
    "extension": ([("photos", "a.exe", b"x")], 0, True),
    "no_extension": ([("photos", "abc", b"x")], 0, True),
    "too_big": ([("photos", "a.jpg", b"x" * 20)], 0, True),
}


@pytest.mark.parametrize("case", sorted(PHOTOS))
def test_register_with_photos(app, world, case):
    files, saved, has_error = PHOTOS[case]
    order_id = _done_order(app, world)
    outside = _outside(app)
    if case == "too_big":
        outside.twin.swap("foms.api.files.common:get_erp_media_max_size", lambda _name: 10)
    request = form_request([("content", "문짝이 처졌어요")], files)
    seen, _events = outside.same(REGISTER, order_id, request=request, user_id=world["partner_a"])
    assert status_of(seen) == 200
    assert _data(seen)["photos"] == saved and bool(_data(seen).get("photo_error")) is has_error


def test_register_when_photo_storage_fails(app, world):
    order_id = _done_order(app, world)
    outside = _outside(app)
    outside.storage.upload_answer = {"success": False}
    request = form_request([("content", "서랍 레일"), ("defer_push", "1")], [("photos", "a.jpg", b"x")])
    seen, _events = outside.same(REGISTER, order_id, request=request, user_id=world["partner_a"])
    assert _data(seen)["photos"] == 0 and "photo_error" in _data(seen) and "push_sent" not in _data(seen)


HQ_REFUSALS = {"bad_input": ({"success": False, "message": "날짜를 확인해 주세요."}, 400, 400),
               "no_message": ({"success": False}, 400, 400),
               "busy": ({"success": False, "message": "충돌"}, 409, 409),
               "broken": ({"success": False}, 500, 409),
               "ok_but_false": ({"success": False}, 200, 409)}


def _refuse(outside: Any, case: str) -> int:
    body, status, answer = HQ_REFUSALS[case]
    outside.twin.swap("foms.api.cs.as_orders:register_as_from_payload", lambda *_a, **_k: (dict(body), status))
    return answer


@pytest.mark.parametrize("case", sorted(HQ_REFUSALS))
def test_register_refused_by_headquarters(app, world, case):
    order_id = _done_order(app, world)
    outside = _outside(app)
    answer = _refuse(outside, case)
    seen, _events = outside.same(REGISTER, order_id, request=form_request([("content", "x")], []),
                                 user_id=world["partner_a"])
    assert status_of(seen) == answer


def _open_reception(app: Any, world: dict) -> tuple[int, str]:
    """AS 가 접수되어 진행 중인 주문과 지금 접수 줄 번호."""
    order_id = _done_order(app, world)
    outside = _outside(app)
    outside.same(REGISTER, order_id, request=form_request([("content", "처음 내용"), ("defer_push", "1")], []),
                 user_id=world["partner_a"])
    db_session.expire_all()
    log = db_session.get(Order, order_id).structured_data["shipment"]["as_log"]
    return order_id, str(next(e for e in log if e.get("type") == "reception")["id"])


@pytest.mark.parametrize("case", sorted(HQ_REFUSALS))
def test_edit_refused_by_headquarters(app, world, case):
    order_id, _log_id = _open_reception(app, world)
    outside = _outside(app)
    answer = _refuse(outside, case)
    request = form_request([("content", "고친 내용"), ("change_note", "내용을 고쳤습니다")], [])
    seen, _events = outside.same(EDIT, order_id, request=request, user_id=world["partner_a"])
    assert status_of(seen) == answer


UPLOADS = {"ok": ([("file", "a.jpg", b"x")], "3", 200), "bad_sort": ([("file", "a.jpg", b"x")], "x", 200),
           "no_file": ([], "0", 400), "extension": ([("file", "a.exe", b"x")], "0", 400),
           "storage": ([("file", "a.jpg", b"x")], "0", 502), "row": ([("file", "a.jpg", b"x")], "0", 500),
           "full": ([("file", "a.jpg", b"x")], "0", 400),
           "heic": ([("file", "a.heic", b"not a picture")], "0", 400),
           "too_big": ([("file", "a.jpg", b"x" * 20)], "0", 400)}


@pytest.mark.parametrize("case", sorted(UPLOADS))
def test_upload_file(app, world, case):
    files, sort_order, status = UPLOADS[case]
    order_id, log_id = _open_reception(app, world)
    outside = _outside(app)
    if case == "storage":
        outside.storage.upload_answer = {"success": False}
    if case == "row":
        outside.twin.swap("foms.api.files.order_routes:emit_attachment_event", boom(RuntimeError("DB 끊김")))
    if case == "too_big":
        outside.twin.swap("foms.api.files.common:get_erp_media_max_size", lambda _name: 10)
    if case == "full":
        db_session.add_all([OrderAttachment(order_id=order_id, filename=f"{n}.jpg", file_type="image", category="as",
                                            as_log_id=log_id, file_size=1, storage_key=f"k/{n}") for n in range(20)])
        db_session.commit()
    request = form_request([("as_log_id", log_id), ("sort_order", sort_order)], files)
    seen, _events = outside.same(UPLOAD, order_id, request=request, user_id=world["partner_a"])
    assert status_of(seen) == status


@pytest.mark.parametrize("log_id", ["", "다른-줄"])
def test_upload_to_another_line(app, world, log_id):
    order_id, _log_id = _open_reception(app, world)
    outside = _outside(app)
    request = form_request([("as_log_id", log_id)], [("file", "a.jpg", b"x")])
    seen, _events = outside.same(UPLOAD, order_id, request=request, user_id=world["partner_a"])
    assert status_of(seen) == 400
