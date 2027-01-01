"""저장소로 바로 올리는 길이 옛 코드와 똑같이 움직인다. 견주는 법은 test_attachments_new_upload.py 와 같다."""
from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy.orm import Session

from db import db_session
from foms.areas.attachments.service import direct_upload as new_direct
from foms.platform.db_lock_timeout import LOCK_WAIT_MESSAGE, SAVE_FAILED_MESSAGE
from models import Order, ProductionInspectPhoto
from tests.domains.test_attachments_new_upload import (  # noqa: F401 — world 는 pytest 가 이름으로 찾는다
    MB,
    NO_RIGHT,
    Answer,
    World,
    _broken_rollback,
    _lock_timeout,
    new_file,
    send_both,
    stored_steps,
    world,
)

ONE, MANY = "/api/upload/session", "/api/upload/session/batch"
_BROKEN = RuntimeError("DB 가 멈춤")


@pytest.fixture
def ask(app: Any, monkeypatch: Any, world: World) -> Callable[..., Answer]:  # noqa: F811
    """``ask(주소, 보낼 값, 누가, 가짜 저장소의 모습…)``."""

    def send(url: str, body: Any, who: str = "관리자", **options: Any) -> Answer:
        return send_both(app, monkeypatch, world.people[who], url, lambda: {"json": body}, **options)
    return send


@pytest.fixture
def complete(ask: Any, world: World) -> Callable[..., Answer]:  # noqa: F811
    """다 올렸다고 알린다. ``folder`` 는 올린 폴더, 나머지는 보낼 값이다."""

    def send(who: str = "관리자", folder: str = "attachments", order: str | int = "주문", options: dict | None = None,
             **body: Any) -> Answer:
        order_id = world.orders.get(order, order)
        sent = {"key": f"orders/{order_id}/{folder}/k.jpg", "filename": "a.jpg", "size": 9, **body}
        return ask(f"/api/orders/{order_id}/attachments/complete", sent, who, **(options or {}))
    return send


def _folder(world: World, name: str = "attachments", order: str = "주문") -> str:  # noqa: F811
    return f"orders/{world.orders[order]}/{name}"


def _wanted(url: str, folder: Any, **more: Any) -> dict:
    file = {"filename": more.pop("filename", "a.jpg"), "size": more.pop("size", 5)}
    return {"folder": folder, **more, **(file if url == ONE else {"files": [file]})}


# 올릴 자리


@pytest.mark.parametrize("url", [ONE, MANY])
@pytest.mark.parametrize("folder", ["attachments", "drawing", "construction", "as", "production"])
def test_every_kind_of_person_gets_the_same_place(ask, world, url, folder):
    body = _wanted(url, _folder(world, folder), ack_drawing_final=True)
    seen = {who: ask(url, body, who).status for who in world.people}
    assert (seen["관리자"], seen["보기만"], seen["손님"]) == (200, 403, 302)


def test_one_place(ask, world):
    key = f"{_folder(world)}/k_a.heic"
    answer = ask(ONE, _wanted(ONE, _folder(world), filename="a.heic"))
    assert answer.body == {"success": True, "upload_url": "https://가짜/올릴곳", "key": key, "content_type": "image/heic",
                           "expires_at": "지금+0시간"}
    assert stored_steps(answer) == [f"주소 {key} image/heic 900초"]


def test_place_closes_in_fifteen_minutes(monkeypatch):
    monkeypatch.setattr(new_direct, "now_utc_naive", lambda: dt.datetime(2026, 1, 5, 3, 0, 0, 7))
    assert new_direct._expires_at() == "2026-01-05T03:15:00.000007Z"


@pytest.mark.parametrize("change", [
    {"filename": ""}, {"filename": None}, {"size": 0}, {"size": -1}, {"size": "5"}, {"size": None}, {"size": 0.5},
    {"folder": ""}, {"folder": 7}, {"folder": "orders/x/attachments"}, {"folder": "orders/1/secret"}, {"folder": "../etc"},
    {"filename": 123}, {"filename": "a.exe"}, {"filename": "page.jpg"}, {"filename": "a.pdf"},
    {"size": 20 * MB}, {"size": 20 * MB + 1}, {"filename": "a.mp4", "size": 500 * MB + 1},
    {"filename": "a.exe", "size": 20 * MB + 1}, {"filename": "", "folder": "../etc"}, {"size": True},
])
@pytest.mark.parametrize("url", [ONE, MANY])
def test_odd_places_get_the_same_answer(ask, world, url, change):
    ask(url, _wanted(url, **{"folder": _folder(world), **change}))


@pytest.mark.parametrize("change, message", [
    ({"size": 0}, "filename, size, folder 필수가 필요합니다."), ({"size": 20 * MB + 1}, "파일 크기가 너무 큽니다. 최대 20MB"),
    ({"filename": "a.pdf"}, "허용되지 않은 파일 형식입니다."), ({"filename": "page.jpg"}, "허용되지 않은 파일 형식입니다."),
])
def test_refused_place_tells_why(ask, world, change, message):
    answer = ask(ONE, _wanted(ONE, _folder(world), **change))
    assert (answer.status, answer.body) == (400, {"success": False, "message": message})


@pytest.mark.parametrize("url", [ONE, MANY])
@pytest.mark.parametrize("found, status", [(None, 400), ("", 500)])
def test_storage_without_direct_upload(ask, world, url, found, status):
    answer = ask(url, _wanted(url, _folder(world)), place=found)
    assert (answer.status, answer.body.get("sessions")) == ((status, None) if url == ONE else (200, []))


@pytest.mark.parametrize("url", [ONE, MANY])
@pytest.mark.parametrize("body", [None, [], [1], {}, {"files": "a"}, {"files": []}, {"files": ["a.jpg"]}])
def test_broken_bodies(ask, url, body):
    assert ask(url, body).status in (400, 500)


@pytest.mark.parametrize("url", [ONE, MANY])
@pytest.mark.parametrize("folder, category, used", [
    ("attachments", "drawing", "drawing"), ("attachments", " Drawing ", "drawing"), ("attachments", "as", "attachments"),
    ("attachments", None, "attachments"), ("attachments", 3, "attachments"), ("construction", "drawing", "construction"),
    ("attachments/more", "drawing", "attachments/more"),
])
def test_drawings_are_moved_to_the_drawing_folder(ask, world, url, folder, category, used):
    answer = ask(url, _wanted(url, _folder(world, folder), category=category, ack_drawing_final=True))
    place = answer.body if url == ONE else answer.body["sessions"][0]
    assert place["key"] == f"{_folder(world, used)}/k_a.jpg"


@pytest.mark.parametrize("folder", ["shops/1/attachments", "orders/x/attachments", " orders/1/attachments ", ["orders"]])
def test_drawing_with_a_strange_folder(ask, folder):
    ask(ONE, _wanted(ONE, folder, category="drawing", ack_drawing_final=True))


@pytest.mark.parametrize("url", [ONE, MANY])
def test_final_drawing_must_be_acknowledged_before_uploading(ask, world, url):
    drawing = _folder(world, "drawing")
    refused = ask(url, _wanted(url, drawing, filename="a.exe"))
    assert (refused.status, refused.body["error"], stored_steps(refused)) == (409, "DRAWING_FINAL_EXISTS", [])
    assert ask(url, _wanted(url, drawing), "도면팀").status == 200
    assert ask(url, _wanted(url, drawing, ack_drawing_final="1")).status == 200
    assert ask(url, _wanted(url, "orders/99999/drawing")).status == 200
    assert ask(url, _wanted(url, "orders/0/drawing")).status == 200
    assert ask(url, _wanted(url, _folder(world, "construction"))).status == 200


def test_many_places_leave_out_wrong_files(ask, world):
    files = [
        {"filename": "a.jpg", "size": 5, "client_id": "가"}, {"filename": "b.exe", "size": 5}, {"filename": "c.jpg"},
        {"filename": "d.jpg", "size": 20 * MB + 1}, {"filename": "page.jpg", "size": 5}, {"size": 5},
        {"filename": "e.jpg", "size": 20 * MB, "client_id": "x" * 128}, {"filename": "f.mp4", "size": 1.5, "client_id": 3},
        {"filename": "g.jpg", "size": 5, "client_id": "x" * 129}, {"filename": "h.jpg", "size": 5, "client_id": ""},
    ]
    places = ask(MANY, {"folder": _folder(world), "files": files}).body["sessions"]
    assert [(place["filename"], len(place.get("client_id", ""))) for place in places] == [
        ("a.jpg", 1), ("e.jpg", 128), ("f.mp4", 0), ("g.jpg", 0), ("h.jpg", 0)]
    assert {place["expires_at"] for place in places} == {"지금+0시간"}


@pytest.mark.parametrize("url", [ONE, MANY])
def test_place_errors_are_logged(ask, world, url):
    answer = ask(url, _wanted(url, _folder(world, "drawing")), broken=("FROM orders", _BROKEN))
    assert answer.status == 500 and len(answer.errors) == 1
    assert answer.body["message"] == "파일을 올리지 못했습니다. 잠시 뒤 다시 해 주세요."


# 다 올린 뒤


@pytest.mark.parametrize("folder", ["attachments", "drawing", "construction", "as", "production"])
def test_every_kind_of_person_completes_the_same(complete, world, folder):
    seen = {who: complete(who, folder, ack_drawing_final=True).status for who in world.people}
    assert (seen["관리자"], seen["보기만"], seen["손님"]) == (200, 403, 302)


def test_completed_file_is_written_down(complete, world):
    answer = complete(category="construction", item_index=1)
    row, key = new_file(answer), f"{_folder(world)}/k.jpg"
    assert (row["filename"], row["file_type"], row["category"], row["item_index"], row["file_size"], row["storage_key"],
            row["thumbnail_key"], row["user_id"]) == (
        "a.jpg", "image", "construction", 1, 9, key, None, world.people["관리자"])
    assert answer.body["attachment"]["view_url"]
    assert answer.rows["order_events"][-1]["event_type"] == "ATTACHMENT_ADDED"
    assert stored_steps(answer) == [f"있나 {key}"] and any(step.startswith("캐시") for step in answer.steps)
    assert answer.steps[-1] == f"schedule_order_attachment_post_upload {row['id']} {key}"


@pytest.mark.parametrize("body, status, message", [
    ({"key": ""}, 400, "key, filename 필수가 필요합니다."), ({"filename": None}, 400, "key, filename 필수가 필요합니다."),
    ({"key": "", "item_index": "x"}, 400, "item_index는 0 이상의 정수 또는 null 이어야 합니다."),
    ({"key": 5}, 400, None), ({"key": "orders/99999/attachments/k.jpg"}, 400, None), ({"filename": 5}, 400, None),
    ({"filename": "a.exe"}, 400, "허용되지 않은 파일 형식입니다."), ({"category": "모름"}, 200, None),
    ({"category": None}, 200, None), ({"category": 3}, 500, None), ({"as_log_id": "없는기록", "category": "as"}, 400, None),
    ({"as_log_id": "없는기록", "category": "as", "sort_order": "x"}, 400, None), ({"sort_order": "x"}, 400, None),
    ({"filename": "a.pdf", "category": "drawing"}, 200, None), ({"filename": "a.mp4"}, 200, None),
])
def test_completed_bodies_get_the_same_answer(complete, body, status, message):
    answer = complete(**body)
    assert answer.status == status
    assert message is None or answer.body["message"] == message


@pytest.mark.parametrize("who, options, order, body, status", [
    ("보기만", {"stored": False}, "주문", {}, 403), ("관리자", {"stored": False}, "주문", {"filename": "a.exe"}, 404),
    ("관리자", {}, 99999, {"filename": "a.exe"}, 400), ("관리자", {}, 99999, {"sort_order": "x"}, 404),
    ("관리자", {}, "주문", {"folder": "drawing", "sort_order": "x"}, 409),
    ("관리자", {}, "주문", {"folder": "drawing", "category": "drawing", "as_log_id": "log1"}, 409),
])
def test_first_wrong_thing_is_told_first(complete, who, options, order, body, status):
    assert complete(who, order=order, options=options, **body).status == status


@pytest.mark.parametrize("body", [None, [], {}])
def test_empty_completion_is_refused(ask, world, body):
    answer = ask(f"/api/orders/{world.orders['주문']}/attachments/complete", body)
    assert (answer.status, answer.body["success"]) == (400, False)


def test_a_list_body_when_completing(ask, world):
    assert ask(f"/api/orders/{world.orders['주문']}/attachments/complete", [1]).status == 500


def test_refusals_when_completing_tell_why(complete):
    assert complete("보기만").body["message"] == NO_RIGHT
    missing = complete(options={"stored": False}).body["message"]
    assert missing == "업로드된 파일을 찾을 수 없습니다. 먼저 PUT으로 업로드하세요."


def test_inspect_photo_cannot_become_an_attachment(complete, world):
    order_id = world.orders["주문"]
    db_session.add(ProductionInspectPhoto(
        order_id=order_id, drawing_ident="a", drawing_key="a", factory=1, filename="k.jpg", file_size=1,
        storage_key=f"orders/{order_id}/drawing/k.jpg", created_at=dt.datetime(2026, 1, 5)))
    db_session.commit()
    answer = complete(folder="drawing")
    assert (answer.status, answer.body["message"]) == (400, "검수 사진은 첨부로 등록할 수 없습니다.")


@pytest.mark.parametrize("folder, body, status, asked", [
    ("drawing", {"category": "drawing"}, 409, False), ("drawing", {"category": "drawing", "ack_drawing_final": 1}, 200, True),
    ("drawing", {"category": "drawing", "ack_drawing_final": 1, "drawing_transfer_upload": True}, 200, False),
    ("drawing", {"category": "measurement"}, 409, False), ("attachments", {"category": "drawing"}, 200, True),
])
def test_completed_drawings(complete, folder, body, status, asked):
    answer = complete(folder=folder, **body)
    assert (answer.status, any(step.startswith("보낼지 묻기") for step in answer.steps)) == (status, asked)


@pytest.mark.parametrize("body, expected", [
    ({"as_log_id": "log1"}, ("log1", 2, None)), ({"sort_order": 7, "as_kind": "drawing"}, ("log1", 7, "drawing")),
])
def test_completed_as_files_join_a_record(complete, body, expected):
    row = new_file(complete(folder="as", category="as", **body))
    assert (row["as_log_id"], row["sort_order"], row["as_kind"]) == expected


@pytest.mark.parametrize("size, bucket, expected", [
    (0, {}, 0), ("12", {}, 12), (20 * MB, {}, 20 * MB), (20 * MB + 1, {}, 77), (-1, {}, 77), ("많음", {}, 77), ([1], {}, 77),
    (None, {}, 77), (None, {"storage_type": "s3"}, 77), (None, {"storage_type": "local"}, 0), (None, {"size": None}, 0),
    (None, {"size": "오류"}, 0),
])
def test_file_size_comes_from_the_screen_or_the_storage(complete, size, bucket, expected):
    answer = complete(size=size, options=bucket)
    assert (answer.status, new_file(answer)["file_size"]) == (200, expected)
    assert len(answer.errors) == (bucket.get("size") == "오류")


@pytest.mark.parametrize("rollback_fails", [False, True])
@pytest.mark.parametrize("error, status, message", [
    (_BROKEN, 500, SAVE_FAILED_MESSAGE), (_lock_timeout(), 503, LOCK_WAIT_MESSAGE),
])
def test_failed_completion_is_undone(complete, monkeypatch, world, error, status, message, rollback_fails):
    if rollback_fails:
        monkeypatch.setattr(Session, "rollback", _broken_rollback)
    answer = complete(options={"broken": ("INSERT INTO order_events", error)})
    assert (answer.status, answer.body) == (status, {"success": False, "error": message, "message": message})
    assert new_file(answer)["id"] == max(world.files.values()) and len(answer.errors) == 1 + rollback_fails


def test_completion_on_an_order_without_details(complete, world):
    db_session.get(Order, world.orders["주문"]).structured_data = None
    db_session.commit()
    assert complete(folder="drawing", category="drawing").status == 200
