"""AS 도면 파일의 규칙과 주소를 옛 함수와 새 함수에 똑같이 시키고 견준다."""

from __future__ import annotations

import io
from types import SimpleNamespace
from typing import Any

import pytest
from flask import g

import app as _app  # noqa: F401 — 앱을 먼저 불러와야 순환 없이 열린다
from foms.areas.drawing_as.service import drawing as new
from foms.areas.drawing_as.service import drawing_drafts as new_drafts
from foms.areas.drawing_as.service import drawing_files as new_files
from foms.services.orders import as_drawing as old
from foms.services.orders import as_drawing_drafts as old_drafts
from foms.services.orders import as_drawing_files as old_files
from tests.areas.drawing_as import test_same_commands as commands
from tests.areas.drawing_as.rule_sides import both
from tests.areas.drawing_as.test_same_commands import (  # noqa: F401 — 준비물도 함께 가져온다
    DRAW,
    FIX,
    PNG,
    SEND,
    START,
    _far_order_numbers,
    _step,
    people,
)
from tests.support.short_ids import short

WHO = {"actor_id": 7, "actor_name": "홍길동", "now_iso": "2026-12-01T00:00:00"}
STALE = {"If-Match": "77"}
HEADS = {"png": PNG, "jpg": b"\xff\xd8\xff\xe0", "gif": b"GIF87a..", "gif89": b"GIF89a..", "webp": b"RIFF0000WEBPVP8 ",
         "소리": b"RIFF0000WAVEfmt ", "pdf": b"%PDF-1.7", "글": "가나다".encode(), "빈 것": b""}
NAMES = ["a.png", "A.JPG", "a.jpeg", "a.gif", "a.webp", "a.pdf", "a.PDF", "a.txt", "a", ".png", "C:\\그림\\b.png", "../c.pdf",
         "줄\n바꿈\x7f.png", "", None, "   ", "폴더/", "가" * 116 + ".png", "가" * 117 + ".png", "가.나" + "다" * 130, 7]


@pytest.mark.parametrize("head", HEADS.values(), ids=HEADS)
def test_file_check_is_the_same(head):
    """이름 · 내용 · 크기마다 받는지와 거절하는 글이 같다."""
    both(old_files.file_kind, new_files.file_kind, head)
    limit = new_files.MAX_FILE_BYTES
    assert limit == old_files.MAX_FILE_BYTES
    for name in NAMES:
        shown = both(old_files.display_name, new_files.display_name, name)
        assert len(shown) <= 120
        for size in (-1, 0, 1, limit, limit + 1):
            both(old_files.check_file, new_files.check_file, name, head, size)


def _open(status: str = "IN_PROGRESS", current: Any = "r1", **more: Any) -> dict[str, Any]:
    return {"as_drawing": {"current_round_id": current, "남": 1, "rounds": [
        {"round_id": "r0", "status": "CONFIRMED"}, "글", {"round_id": "r1", "status": status, "history": [], **more}]}}


def _draft(name: str, number: str = "d1") -> dict[str, Any]:
    return {"id": number, "key": f"k/{number}", "name": name, "filename": name}


DRAFTS: list[Any] = [None, "글", [], [_draft("a.png"), _draft("b.pdf", "d2")], ["글", {"id": "d1"}, {"key": "k"}, _draft("a.png")]]


@pytest.mark.parametrize("status", ["WAITING", "IN_PROGRESS", "TRANSFERRED", "RETURNED", "CONFIRMED", "CANCELLED"])
@pytest.mark.parametrize("drafts", DRAFTS, ids=short)
def test_drafts_come_and_go_the_same(status, drafts):
    """올려 두기 · 빼기 · 화면에 실을 때 감추기가 차수 상태마다 같다."""
    sd = _open(status, drafts=drafts)
    new_ones = [{"key": "k/1", "filename": "폴더/새.png"}, {"key": "k/2", "filename": "새.png"}]
    for files in (new_ones, []):
        both(old_files.add_drafts, new_files.add_drafts, sd, files, **WHO)
    for number in ("d1", "d2", "없음", ""):
        both(old_files.remove_draft, new_files.remove_draft, sd, number)
    hidden = both(old_files.without_drafts, new_files.without_drafts, sd)
    assert "drafts" not in hidden["as_drawing"]["rounds"][2] and hidden["as_drawing"]["남"] == 1


@pytest.mark.parametrize("sd", [None, "글", {}, {"as_drawing": "글"}, _open()], ids=short)
def test_nothing_to_hide_is_the_same(sd):
    """감출 것이 없으면 받은 문서를 베끼지 않고 그대로 돌려준다."""
    assert old_files.without_drafts(sd) is new_files.without_drafts(sd) is sd


@pytest.mark.parametrize(("uploads", "expected"), [
    (["a.png"], ["u1"]), (["a.png"] * 2, ["u1", "u2"]), (["a.png"] * 3, ["u1", "u2"]), (["새.png", "b.pdf"], [""]), ([], [])])
def test_same_name_replaces_the_same_file(uploads, expected):
    """이름이 같은 올린 파일만 바꾸고, 마법사에서 그린 도면과 함께 보낸 파일은 남긴다."""
    files = [{"name": "a.png", "sheet_id": "s1"}, {"name": "a.png", "upload_id": "u1"}, {"name": "b.pdf"},
             {"name": "a.png", "upload_id": "u2"}]
    sent = [{"name": name, "upload_id": f"n{i}"} for i, name in enumerate(uploads)]
    assert both(old_drafts.merge_uploads, new_drafts.merge_uploads, files, sent) == expected


PENDING: list[Any] = [None, {"s1": "글"}, {"s1": {"key": " "}}, {"s1": {"key": " k/a.png ", "sig": "g"}, "s2": {"key": "k/b.png"}}]


@pytest.mark.parametrize("pending", PENDING, ids=short)
@pytest.mark.parametrize("current", ["r1", None])
def test_sending_a_round_is_the_same(pending, current):
    """대기함 그림과 올린 파일을 어떻게 모아 보내는지가 같다."""
    files = ["글", {"sheet_id": "s2", "key": "옛"}, {"name": "a.png", "upload_id": "u1", "key": "옛2"}]
    for drafts in DRAFTS:
        sd = _open(current=current, drafts=drafts, files=files)
        sd["drawing_wizard"] = {"pending": pending, "sheets": [{"id": "s1", "as_round_id": "r1"}, {"id": "s2", "as_round_id": "r1"}]}
        both(old.transfer_round, new.transfer_round, sd, **WHO, note=" 보냅니다 ")


@pytest.mark.parametrize("history", [None, "글", [], [None], [{"action": "START"}], [None, {"action": "TRANSFER"}],
                                     [{"n": n} for n in range(199)], [{"n": n} for n in range(200)]], ids=short)
def test_history_and_giving_up_are_the_same(history):
    """기록은 200줄까지만 남기고, 한 번이라도 보낸 차수는 그만두지 못한다."""
    rnd = {"round_id": "r1", "history": history}
    both(old._history_append, new.history_append, rnd, {"n": "새 줄"})
    new.history_append(rnd, {"n": "새 줄"})
    assert len(rnd["history"]) <= 200 and rnd["history"][-1] == {"n": "새 줄"}
    if history != "글":
        both(old.cancel_round, new.cancel_round, _open(history=history), **WHO, reason=" 필요 없음 ")
    both(old.cancel_round, new.cancel_round, _open(current=None), **WHO)


def _upload(*files: tuple[bytes, str], **more: Any) -> dict[str, Any]:
    """고른 파일을 올리는 한 걸음."""
    return _step("files-add", files=files, **more)


def _call(app: Any, side: SimpleNamespace, oid: int, who: Any, step: dict[str, Any], removed: list[str]) -> list[Any]:
    """파일을 골라 올리는 걸음도 부를 줄 아는 부르기."""
    if "files" not in step:
        return PLAIN_CALL(app, side, oid, who, step, removed)
    sent = {"file": [(io.BytesIO(body), name) for body, name in step["files"]]}
    with app.test_request_context("/", method="POST", headers=step.get("headers", {}), data=sent):
        g.current_user = who
        answer = app.make_response(side.files.api_as_drawing_files_add(step.get("order", oid)))
    return [answer.status_code, answer.get_json()]


PLAIN_CALL, PLAIN_PATCH = commands._call, commands._patch


def _fail(*_args: Any, **_named: Any) -> None:
    raise RuntimeError("바깥이 멈춤")


def _patch(patch: Any, side: SimpleNamespace, case: dict[str, Any], events: list[Any]) -> None:
    """바깥 일을 적기만 하게 바꾼 뒤, 정한 곳에서 넘어지게 한다."""
    PLAIN_PATCH(patch, side, case, events)
    trouble = case.get("trouble")
    if trouble == "cache":
        patch.setattr(side.cache, "invalidate_dashboard_families", _fail)
    elif trouble == "check":
        patch.setattr(side.storage, "split_deletable_keys", _fail)
    elif trouble:
        storage = side.storage.get_storage()
        if trouble == "delete":
            storage.delete_file = _fail
        else:
            keep = storage.upload_file
            storage.upload_file = lambda *a: _fail() if any(e[0] == "upload" for e in events) else keep(*a)
        patch.setattr(side.storage, "get_storage", lambda: storage)


ONE, PDF = (PNG, "가짜.png"), (b"%PDF-1.7", "가짜.pdf")
CASES: dict[str, tuple[dict[str, Any], int]] = {
    "보낸 도면 보기": ({"steps": [START, DRAW, SEND, _step("get", "sales")]}, 200),
    "로그인 없이 보기": ({"steps": [{**_step("get"), "who": None}]}, 401),
    "협력사가 보기": ({"steps": [START, _step("get", "partner")]}, 403),
    "없는 주문 보기": ({"steps": [_step("get", order=99_999_999)]}, 404),
    "여러 장 올리기": ({"steps": [START, _upload(ONE, PDF), SEND, FIX, _upload(ONE), SEND]}, 200),
    "로그인 없이 올리기": ({"steps": [START, {**_upload(ONE), "who": None}]}, 401),
    "영업이 올리기": ({"steps": [START, _upload(ONE, who="sales")]}, 403),
    "없는 주문에 올리기": ({"steps": [_upload(ONE, order=99_999_999)]}, 404),
    "차수 없이 올리기": ({"steps": [_upload(ONE)]}, 409),
    "파일 없이 올리기": ({"steps": [START, _upload()]}, 400),
    "딱 스무 장": ({"steps": [START, _upload(*[ONE] * 20)]}, 200),
    "스물한 장": ({"steps": [START, _upload(*[ONE] * 21)]}, 400),
    "빈 파일이 섞임": ({"steps": [START, _upload(ONE, (b"", "빈.png"))]}, 400),
    "글 파일": ({"steps": [START, _upload((b"abc", "글.txt"))]}, 400),
    "영업이 빼기": ({"steps": [START, _step("file-remove", "sales")]}, 403),
    "없는 주문에서 빼기": ({"steps": [START, _step("file-remove", order=99_999_999)]}, 404),
    "없는 파일 빼기": ({"steps": [START, _step("file-remove")]}, 404),
    "보낸 파일 빼기": ({"steps": [START, _upload(ONE), SEND, _step("file-remove")]}, 404),
    "둘째를 올리다 넘어짐": ({"trouble": "upload", "steps": [START, _upload(ONE, PDF)]}, 502),
    "치우다 넘어짐": ({"trouble": "delete", "steps": [START, _upload(ONE, headers=STALE)]}, 409),
    "써도 되는지 보다 넘어짐": ({"trouble": "check", "steps": [START, _upload(ONE), _step("file-remove")]}, 200),
    "화면을 비우다 넘어짐": ({"trouble": "cache", "steps": [START]}, 200),
}


@pytest.mark.parametrize(("case", "status"), CASES.values(), ids=CASES)
def test_file_commands_are_the_same(app, monkeypatch, caplog, people, case, status):  # noqa: F811 — 준비물 이름이다
    """답 · 저장 · 저장소에 한 일 · 남긴 기록이 같다. 바깥이 멈춰도 답은 그대로다."""
    people.partner = SimpleNamespace(id=9_999, role="PARTNER", team=None, name="김철수", is_active=True)
    monkeypatch.setattr(commands, "_call", _call)
    monkeypatch.setattr(commands, "_patch", _patch)
    old_seen, new_seen = (commands._run(app, monkeypatch, caplog, side, people, case) for side in (commands.OLD, commands.NEW))
    assert old_seen["answers"][-1][0] == status
    assert bool(old_seen["problems"]) is ("trouble" in case)
    assert new_seen == old_seen
