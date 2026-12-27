"""서버를 거쳐 첨부를 올리는 일이 옛 코드와 똑같이 움직인다.

같은 자료에서 시작해 같은 요청을 옛 코드와 새 코드에 한 번씩 보낸다. 답, DB 에 남은 줄, 쓰고 저장하고
저장소를 부른 차례, 오류 기록이 모두 같아야 한다. 저장소는 가짜라 파일은 어디로도 나가지 않는다.
"""
from __future__ import annotations

import io
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import pillow_heif
import pytest
from PIL import Image
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import foms.api.files.direct_upload as old_direct
import foms.api.files.order_routes as old_upload
import foms.services.storage as storage_mod
from db import db_session, engine
from foms.areas.attachments.service import direct_upload as new_direct
from foms.areas.attachments.service import upload as new_upload
from foms.platform.db_lock_timeout import LOCK_WAIT_MESSAGE, SAVE_FAILED_MESSAGE
from foms.services.common import dashboard_cache
from foms.services.orders import regional_auto_share
from models import Order
from tests.domains.test_attachments_new_routes import (  # noqa: F401 — world 는 pytest 가 이름으로 찾는다
    Answer,
    World,
    _ask,
    _broken_rollback,
    _steady,
    world,
)
from tests.support.company_admin_compare import read_rows, restore_rows

_LOGGERS = ("foms.error", "foms.api.files.order_routes")
_REAL = storage_mod.StorageAdapter
NO_RIGHT = "이 업로드를 수행할 권한이 없습니다."
MB = 1024 * 1024


@dataclass
class Bucket:
    """가짜 저장소. 부른 일을 ``steps`` 에 적는다."""

    steps: list[str] = field(default_factory=list)
    storage_type: str = "r2"
    bucket_name: str = "가짜통"
    stored: bool = True
    size: Any = 77
    place: Any = "https://가짜/올릴곳"
    upload_result: dict | None = None
    file_type: str = ""
    cannot_delete: bool = False
    meanwhile: Callable[[], None] | None = None

    def upload_file(self, file: Any, filename: str, folder: str) -> dict:
        self.steps.append(f"올림 {folder}/{filename} {len(file.read())}바이트 거래중={db_session().in_transaction()}")
        if self.meanwhile:
            self.meanwhile()
        return self.upload_result or {"success": True, "key": f"{folder}/k_{filename}"}

    def delete_file(self, key: str) -> None:
        self.steps.append(f"지움 {key}")
        if self.cannot_delete:
            raise RuntimeError("저장소가 멈춤")

    def object_exists(self, key: str) -> bool:
        self.steps.append(f"있나 {key}")
        return self.stored

    def get_file_type(self, filename: str) -> str:
        return self.file_type or _REAL.get_file_type(self, filename)

    def _get_content_type(self, filename: str) -> str:
        return "text/html" if filename.startswith("page") else _REAL._get_content_type(self, filename)

    def generate_direct_upload_key(self, filename: str, folder: str) -> str:
        return f"{folder}/k_{filename}"

    def generate_presigned_put_url(self, key: str, content_type: str, expires_in: int = 0) -> Any:
        self.steps.append(f"주소 {key} {content_type} {expires_in}초")
        return self.place

    @property
    def client(self) -> Any:
        def head_object(Bucket: str, Key: str) -> dict:  # noqa: N803 — 저장소가 쓰는 이름이다
            self.steps.append(f"크기 {Bucket} {Key}")
            if self.size == "오류":
                raise RuntimeError("크기를 모름")
            return {} if self.size is None else {"ContentLength": self.size}
        return SimpleNamespace(head_object=head_object)


def _lock_timeout() -> OperationalError:
    orig = RuntimeError("잠금을 기다리다 끊김")
    orig.sqlstate = "55P03"
    return OperationalError("INSERT", {}, orig)


class _Listener(logging.Handler):
    def __init__(self, lines: list[str]) -> None:
        super().__init__()
        self.lines = lines

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(f"{record.levelname} {record.getMessage()}")


def _spy(patch: Any, steps: list[str]) -> None:
    """작은 그림 만들기 · 고객에게 보낼지 묻기 · 캐시 비우기를 적기만 하고 하지 않는다."""
    small, after = "schedule_order_attachment_thumbnail_generation", "schedule_order_attachment_post_upload"
    for module, name in ((old_upload, small), (new_upload, small), (old_direct, after), (new_direct, after)):
        patch.setattr(module, name, lambda file_id, key, name=name: steps.append(f"{name} {file_id} {key}"))
    patch.setattr(regional_auto_share, "_is_target",
                  lambda _db, order: steps.append(f"보낼지 묻기 {order.id}") or False)
    patch.setattr(dashboard_cache, "invalidate_dashboard_family", lambda name: steps.append(f"캐시 {name}") or 0)


def _said(app: Any, patch: Any) -> list[dict]:
    """주소가 한 답을 모은다. 500 은 화면에 나가기 전에 정해진 글로 바뀌므로 바뀌기 전의 것을 본다."""
    said: list[dict] = []
    real = app.json.response
    patch.setattr(app.json, "response", lambda *args, **more: said.append(args[0] if args else more) or real(*args, **more))
    return said


def _without_time(body: Any) -> Any:
    """초까지 적힌 올린 시각은 뺀다. 두 요청 사이에 초가 바뀔 수 있고, DB 의 줄에서 따로 견준다."""
    if isinstance(body, dict) and isinstance(body.get("attachment"), dict):
        body["attachment"].pop("created_at")
    return body


def _run(app: Any, monkeypatch: Any, code: str, bucket: Bucket, broken: tuple, ask: Callable[[], tuple]) -> Answer:
    steps, errors = bucket.steps, []

    def wrote(_conn, _cursor, statement, _params, _context, _many) -> None:
        if broken and broken[0] in statement:
            raise broken[1]
        if statement.startswith(("INSERT", "UPDATE", "DELETE")):
            steps.append(statement)

    hooks = {"before_cursor_execute": wrote, "commit": lambda _conn: steps.append("커밋"),
             "rollback": lambda _conn: steps.append("되돌리기")}
    listener = _Listener(errors)
    with monkeypatch.context() as patch:
        patch.setenv("FOMS_NEW_AREAS", "attachments" if code == "new" else "")
        patch.setenv("FOMS_NEW_AREAS_PARTIAL", "1")
        patch.setattr(storage_mod, "_storage_instance", bucket)
        _spy(patch, steps)
        said = _said(app, patch)
        for name, hook in hooks.items():
            event.listen(engine, name, hook)
        for name in _LOGGERS:
            logging.getLogger(name).addHandler(listener)
        try:
            status, body = ask()
            kept = steps[:-1] if steps[-1:] == ["되돌리기"] else list(steps)  # 요청이 끝나며 세션을 닫은 것
        finally:
            for name in _LOGGERS:
                logging.getLogger(name).removeHandler(listener)
            for name, hook in hooks.items():
                event.remove(engine, name, hook)
    body = said[-1] if status == 500 else body
    return Answer(status, _steady(_without_time(body)), _steady(read_rows()), kept, errors)


def send_both(app: Any, monkeypatch: Any, user_id: int | None, url: str, sent: Callable[[], dict], *,
              broken: tuple = (), **bucket: Any) -> Answer:
    """옛 코드와 새 코드에 같은 것을 올리고, 남긴 것이 모두 같은지 본 뒤 그 답을 돌려준다.

    ``broken`` 은 ``(SQL 조각, 낼 오류)`` 다. 끝나면 표를 처음 모습으로 되돌린다.
    """
    before = read_rows()
    answers = []
    for code in ("old", "new"):
        restore_rows(before)
        answers.append(_run(app, monkeypatch, code, Bucket(**bucket), broken,
                            lambda: _ask(app, user_id, "POST", url, sent())))
    restore_rows(before)
    old, new = answers
    assert new == old
    return new


def new_file(answer: Answer) -> dict[str, Any]:
    """새로 단 첨부의 줄."""
    return max(answer.rows["order_attachments"], key=lambda row: row["id"])


def stored_steps(answer: Answer) -> list[str]:
    """저장소를 부른 일만."""
    return [step for step in answer.steps if step.startswith(("올림", "지움", "있나", "주소", "크기"))]


def starter_round(world: World, who: str = "도면팀", **more: Any) -> None:  # noqa: F811
    """도면팀이 AS 접수까지 하고 도면을 그리는 중인 모습."""
    order = db_session.get(Order, world.orders["주문"])
    opened = {"round_id": "r2", "status": "IN_PROGRESS", "registered_as": True, "opened_by": world.people[who], **more}
    order.structured_data = {**order.structured_data, "as_drawing": {"current_round_id": "r2", "rounds": [opened]}}
    db_session.commit()


@pytest.fixture
def post(app: Any, monkeypatch: Any, world: World) -> Callable[..., Answer]:  # noqa: F811
    """``post(누가, 파일 이름, 주문, 값…)``. 파일 이름이 None 이면 파일 칸을 뺀다."""

    def send(who: str = "관리자", name: str | None = "a.jpg", order: str | int = "주문", *, content: bytes = b"12345",
             options: dict | None = None, **form: Any) -> Answer:
        def sent() -> dict:
            files = {} if name is None else {"file": (io.BytesIO(content), name)}
            return {"data": {**form, **files}, "content_type": "multipart/form-data"}
        order_id = world.orders.get(order, order)
        return send_both(app, monkeypatch, world.people[who], f"/api/orders/{order_id}/attachments", sent,
                         **(options or {}))
    return send


# 누가 올리나


@pytest.mark.parametrize("category, allowed", [
    ("measurement", {"관리자", "매니저", "고객지원", "담당 영업", "다른 영업", "도면팀", "시공 기사"}),
    ("drawing", None), ("construction", None), ("as", None), ("production", None),
])
def test_every_kind_of_person_uploads_the_same(post, world, category, allowed):
    seen = {who: post(who, category=category, ack_drawing_final="1").status for who in world.people}
    assert (seen["관리자"], seen["보기만"], seen["손님"]) == (200, 403, 302)
    if allowed:
        assert {who for who, status in seen.items() if status == 200} >= allowed


def test_freelancer_sees_only_own_orders(post):
    assert post("프리랜서", order="주문").status != 200
    post("프리랜서", order="프리랜서")


@pytest.mark.parametrize("round_change, log_id, status", [
    ({}, "log1", 200), ({}, "", 403), ({"registered_as": False}, "log1", 403), ({"status": "TRANSFERRED"}, "log1", 403),
    ({"opened_by": -1}, "log1", 403), ({}, "없는기록", 400),
])
def test_drawing_team_adds_as_photos_only_while_starting_as_drawing(post, world, round_change, log_id, status):
    starter_round(world, **round_change)
    answer = post("도면팀", category="as", as_log_id=log_id)
    assert answer.status == status
    if status == 403:
        assert answer.body["message"] == NO_RIGHT and stored_steps(answer) == []


def test_order_without_details_is_refused_to_drawing_team(post, world):
    db_session.get(Order, world.orders["주문"]).structured_data = None
    db_session.commit()
    assert post("도면팀", category="as", as_log_id="log1").status == 403
    assert post("도면팀", category="as", as_log_id="log1", order=99999).status == 404


# 무엇을 받나


@pytest.mark.parametrize("name, form, status, message", [
    (None, {}, 400, "파일이 없습니다."),
    ("", {}, 400, None),
    ("a.heic", {}, 400, None),
    ("a.jpg", {"category": "모름"}, 400, "유효하지 않은 첨부 카테고리입니다."),
    ("a.jpg", {"item_index": "-1"}, 400, "item_index는 0 이상의 정수 또는 null 이어야 합니다."),
    ("a.pdf", {}, 400, "허용되지 않은 파일 형식입니다. 지원 형식: "
     "avi, gif, heic, heif, jpeg, jpg, mkv, mov, mp4, png, webm, webp"),
    ("a.exe", {"category": "drawing"}, 400, None),
    ("이름만", {}, 400, None),
    ("a.jpg", {"sort_order": "x"}, 400, None),
    ("a.jpg", {"category": "as", "as_log_id": "없는기록"}, 400, None),
    ("a.jpg", {"as_log_id": "log1"}, 400, None),
])
def test_wrong_requests_get_the_same_refusal(post, name, form, status, message):
    answer = post(name=name, **form)
    assert (answer.status, answer.body["success"]) == (status, False)
    assert message is None or answer.body["message"] == message
    assert stored_steps(answer) == []


def test_drawing_refusal_lists_drawing_files_too(post):
    message = post(name="a.exe", category="drawing").body["message"]
    assert "pdf" in message and "jpg" in message


@pytest.mark.parametrize("who, name, form, status", [
    ("보기만", "", {"category": "모름"}, 400),
    ("보기만", "a.exe", {"category": "모름"}, 400),
    ("보기만", "a.exe", {"item_index": "x"}, 403),
    ("도면팀", "a.exe", {"category": "as", "item_index": "x"}, 400),
    ("도면팀", "a.exe", {"category": "as"}, 400),
    ("관리자", "a.exe", {"item_index": "x"}, 400),
    ("관리자", "a.jpg", {"category": "drawing", "sort_order": "x"}, 409),
    ("관리자", "a.jpg", {"category": "drawing", "as_log_id": "log1"}, 409),
    ("관리자", "a.jpg", {"category": "as", "as_log_id": "없는기록", "sort_order": "x"}, 400),
])
def test_first_wrong_thing_is_told_first(post, who, name, form, status):
    assert post(who, name, **form).status == status


@pytest.mark.parametrize("name, limit", [("a.jpg", 20), ("a.mp4", 500)])
def test_file_size_limit(post, monkeypatch, name, limit):
    for module in (old_upload, new_upload):
        real = module.get_erp_media_max_size
        monkeypatch.setattr(module, "get_erp_media_max_size", lambda one, real=real: real(one) // MB)
    assert post(name=name, content=b"x" * limit).status == 200
    assert post(name=name, content=b"x" * (limit + 1)).status == 400


def test_too_large_file_is_told_the_limit(post):
    answer = post(content=b"x" * (20 * MB + 1), order=99999)
    assert answer.body == {"success": False, "message": "파일 크기가 너무 큽니다. 최대 20MB까지 업로드 가능합니다."}


@pytest.mark.parametrize("category, kind, message", [
    ("measurement", "file", "이미지/동영상만 업로드 가능합니다."), ("drawing", "file", None), ("drawing", "video", None),
    ("drawing", "소리", "지원되지 않는 도면 파일 형식입니다."), ("as", "video", None), ("as", "image", None),
])
def test_kind_of_file_is_checked_before_uploading(post, category, kind, message):
    answer = post(category=category, ack_drawing_final="1", options={"file_type": kind})
    assert answer.body.get("message") == message
    assert bool(stored_steps(answer)) == (message is None)


def test_iphone_photo_is_stored_as_jpg(post):
    photo = io.BytesIO()
    pillow_heif.from_pillow(Image.new("RGB", (64, 64), "red")).save(photo)
    answer = post(name="a.heic", content=photo.getvalue())
    assert answer.status == 200 and new_file(answer)["filename"] == "a.jpg"


# 도면 최종본


@pytest.mark.parametrize("who, order, ack, status", [
    ("관리자", "주문", "", 409), ("관리자", "주문", "1", 200), ("도면팀", "주문", "", 200), ("관리자", "다른", "", 200),
])
def test_final_drawing_must_be_acknowledged(post, who, order, ack, status):
    answer = post(who, order=order, category="drawing", ack_drawing_final=ack)
    assert answer.status == status
    if status == 409:
        assert answer.body["error"] == "DRAWING_FINAL_EXISTS" and stored_steps(answer) == []


@pytest.mark.parametrize("category, form, asked", [
    ("drawing", {}, True), ("drawing", {"drawing_transfer_upload": "1"}, False), ("construction", {}, False),
])
def test_only_drawings_uploaded_by_hand_ask_to_send(post, category, form, asked):
    answer = post("관리자", category=category, ack_drawing_final="1", **form)
    assert any(step.startswith("보낼지 묻기") for step in answer.steps) == asked


# 올리고 적기


def test_upload_is_written_down_after_the_file_is_stored(post, world):
    order_id = world.orders["주문"]
    answer = post(category=" Measurement ", item_index="2")
    row = new_file(answer)
    key = f"orders/{order_id}/attachments/k_a.jpg"
    assert (row["filename"], row["file_type"], row["category"], row["item_index"], row["file_size"], row["storage_key"],
            row["user_id"], row["as_log_id"], row["sort_order"], row["as_kind"]) == (
        "a.jpg", "image", "measurement", 2, 5, key, world.people["관리자"], None, None, None)
    assert answer.body["attachment"]["id"] == row["id"]
    assert answer.rows["order_events"][-1]["event_type"] == "ATTACHMENT_ADDED"
    assert stored_steps(answer) == [f"올림 orders/{order_id}/attachments/a.jpg 5바이트 거래중=False"]
    assert answer.steps[-1] == f"schedule_order_attachment_thumbnail_generation {row['id']} {key}"
    assert any(step.startswith("캐시") for step in answer.steps)


def test_drawing_goes_to_the_drawing_folder(post, world):
    answer = post(name="a.pdf", category="drawing", ack_drawing_final="on")
    assert new_file(answer)["storage_key"] == f"orders/{world.orders['주문']}/drawing/k_a.pdf"
    assert not any(step.startswith("schedule") for step in answer.steps)


@pytest.mark.parametrize("form, expected", [
    ({"as_log_id": "log1"}, ("log1", 2, None)), ({"as_log_id": "log1", "sort_order": "7"}, ("log1", 7, None)),
    ({"as_kind": "drawing"}, ("log1", 2, "drawing")), ({"as_kind": "photo"}, ("log1", 2, None)),
])
def test_as_files_join_a_record_in_order(post, form, expected):
    row = new_file(post(category="as", **form))
    assert (row["as_log_id"], row["sort_order"], row["as_kind"]) == expected


def test_as_order_is_locked_again_after_uploading(post, monkeypatch, world):
    seen = []
    for module in (old_upload, new_upload):
        monkeypatch.setattr(module, "lock_as_upload_anchor", lambda _db, order_id: seen.append(order_id))
    post(category="as", sort_order="3")
    post()
    assert len(seen) == 2
    assert seen == [world.orders["주문"]] * 2


@pytest.mark.parametrize("result, message", [
    ({"success": False, "message": "꽉 참"}, "파일 업로드 실패: 꽉 참"), ({"success": False}, "파일 업로드 실패: 알 수 없는 오류"),
])
def test_storage_refusal_leaves_nothing(post, world, result, message):
    answer = post(options={"upload_result": result})
    assert (answer.status, answer.body) == (500, {"success": False, "message": message})
    assert new_file(answer)["id"] == max(world.files.values())


@pytest.mark.parametrize("result", [{"success": True}, {"success": True, "key": ""}])
def test_storage_without_a_key(post, result):
    answer = post(options={"upload_result": result})
    assert not any(step.startswith(("schedule", "지움")) for step in answer.steps)


# 실패


@pytest.mark.parametrize("cannot_delete", [False, True])
def test_order_gone_while_uploading_removes_the_file(post, world, cannot_delete):
    order_id = world.orders["다른"]

    def remove_order() -> None:
        with engine.begin() as conn:
            conn.exec_driver_sql("DELETE FROM order_attachments WHERE order_id = ?", (order_id,))
            conn.exec_driver_sql("DELETE FROM orders WHERE id = ?", (order_id,))

    answer = post(order="다른", options={"meanwhile": remove_order, "cannot_delete": cannot_delete})
    assert (answer.status, answer.body["message"]) == (404, "주문을 찾을 수 없습니다.")
    assert stored_steps(answer)[-1] == f"지움 orders/{order_id}/attachments/k_a.jpg"
    assert len(answer.errors) == cannot_delete


def test_place_refused_after_uploading_removes_the_file(post, monkeypatch):
    for module in (old_upload, new_upload):
        replies = iter([(True, 0, None), (False, None, "차례가 틀림")])
        monkeypatch.setattr(module, "resolve_as_sort_order", lambda *_args, replies=replies: next(replies))
    answer = post()
    assert (answer.status, answer.body["message"]) == (400, "차례가 틀림")
    assert stored_steps(answer)[-1].startswith("지움")


@pytest.mark.parametrize("rollback_fails", [False, True])
@pytest.mark.parametrize("error, status, message", [
    (RuntimeError("DB 가 멈춤"), 500, SAVE_FAILED_MESSAGE), (_lock_timeout(), 503, LOCK_WAIT_MESSAGE),
])
def test_failed_save_is_undone_and_the_file_removed(post, monkeypatch, world, error, status, message, rollback_fails):
    if rollback_fails:
        monkeypatch.setattr(Session, "rollback", _broken_rollback)
    answer = post(options={"broken": ("INSERT INTO order_events", error)})
    assert (answer.status, answer.body) == (status, {"success": False, "error": message, "message": message})
    assert stored_steps(answer)[-1].startswith("지움") and new_file(answer)["id"] == max(world.files.values())
    assert len(answer.errors) == 1 + 2 * rollback_fails


def test_failure_before_uploading_never_touches_the_storage(post):
    answer = post(options={"broken": ("FROM orders", RuntimeError("DB 가 멈춤"))})
    assert answer.status == 500 and stored_steps(answer) == []
