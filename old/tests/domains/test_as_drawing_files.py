"""AS 도면 파일 올려 보내기 (설계서 docs/specs/2026-12-24-as-request-drawer-flow_SPEC.md §3 · 시안 ②).

올리기 · 빼기 · 보내기에 함께 싣기 · 같은 이름 바꾸기 · 보내기 전에는 다른 사람에게 안 보이기.
"""

from __future__ import annotations

import copy
import io
import json

import pytest

from db import db_session
from foms.services.orders import as_drawing as asd
from foms.services.orders import as_drawing_drafts as asd_drafts
from foms.services.orders import as_drawing_files as asf
from foms.services.orders.drawing_key_safety import drawing_keys_in_use
from foms.services.orders.structured_form_projection import lock_server_owned_keys
from models import Order, SecurityLog
from tests.domains.test_as_drawing_round import (  # noqa: F401 - 픽스처도 함께 가져온다
    _as,
    _order,
    _put,
    _reset_cache_runtime,
    _sd,
    _sheet_png,
    _start,
    _user,
    storage,
)
from tests.support.drawing_as_paths import patch_target

PNG = b"\x89PNG\r\n\x1a\nFAKE"
JPG = b"\xff\xd8\xff\xe0FAKE"
PDF = b"%PDF-1.7 FAKE"


class _Store:
    """올린 key 와 지운 key 를 기억하는 저장소. ``fail_at`` 번째 올리기는 실패한다."""

    def __init__(self):
        self.files: dict[str, bytes] = {}
        self.deleted: list[str] = []
        self.calls = 0
        self.fail_at = 0

    def upload_file(self, file_obj, filename, folder="uploads"):
        self.calls += 1
        if self.calls == self.fail_at:
            return {"success": False}
        key = f"{folder}/{self.calls}_{filename}"
        self.files[key] = file_obj.read()
        return {"success": True, "key": key}

    def delete_file(self, key):
        self.deleted.append(key)
        self.files.pop(key, None)
        return True


@pytest.fixture
def store(monkeypatch, storage):  # noqa: F811 - 마법사 저장소도 함께 바꾼다
    fake = _Store()
    monkeypatch.setattr(*patch_target("get_storage"), lambda: fake)
    return fake


def _upload(client, oid, *files, key=None):
    return client.post(
        f"/api/orders/{oid}/drawing/as/files",
        data={"file": [(io.BytesIO(body), name) for name, body in files]},
        content_type="multipart/form-data", headers={"Idempotency-Key": key} if key else {},
    )


def _drop(client, oid, file_id):
    return client.delete(f"/api/orders/{oid}/drawing/as/files/{file_id}")


def _send(client, oid):
    return client.post(f"/api/orders/{oid}/drawing/as/transfer", json={})


def _started(client, username):
    """도면팀 직원이 AS 도면 1차를 시작한 주문."""
    user = _user(username)
    oid = _order(drawing_ids=[user.id])
    _as(client, user)
    assert _start(client, oid, memo="문짝", as_register={"content": "문 처짐"}).status_code == 200
    return user, oid


def _cur(oid):
    return asd.current_round(_sd(oid))


def _drafts(oid):
    return asd_drafts.round_drafts(_cur(oid))


def _force_status(oid, status):
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["as_drawing"]["rounds"][-1]["status"] = status
    order.structured_data = sd
    db_session.commit()


def _draw_sheet(client, oid, filename="as1.png"):
    """마법사에서 이번 차수 시트를 그려 대기함에 넣는다."""
    assert _put(client, oid, [{"id": "s-1", "name": "냉장고장", "form": {}, "objects": []},
                              {"id": "s-2", "name": "AS 문짝", "form": {}, "objects": []}]).status_code == 200
    assert _sheet_png(client, oid, "s-2", filename).status_code == 200


# --------------------------------------------------------------------------
# 올리기 — 상태 · 권한 · 파일 검사
# --------------------------------------------------------------------------

def test_upload_from_waiting_moves_round_to_in_progress(client, store):
    admin = _user("asf_admin1", role="ADMIN", team="CS")
    drafter = _user("asf_draw1")
    oid = _order()
    _as(client, admin)
    assert client.post(f"/api/orders/{oid}/as/register",
                       json={"as_content": "문 처짐", "drawing_request": {"memo": "문짝"}}).status_code == 200
    assert _cur(oid)["status"] == asd.STATUS_WAITING
    _as(client, drafter)

    res = _upload(client, oid, ("문짝-수정.jpg", JPG), ("옆면-치수.pdf", PDF))

    body = res.get_json()
    assert res.status_code == 200 and body["success"] is True, body
    assert body["data"]["added"] == 2 and body["data"]["round"]["status"] == "IN_PROGRESS"
    assert body["data"]["round"]["files"] == []  # 아직 보내지 않았다
    sd = _sd(oid)
    assert sd[asd.AS_DRAWING_STATUS_KEY] == asd.STATUS_IN_PROGRESS
    drafts = _drafts(oid)
    assert [d["name"] for d in drafts] == ["문짝-수정.jpg", "옆면-치수.pdf"]
    assert drafts[0]["key"].endswith(".jpg") and drafts[1]["key"].endswith(".pdf")
    assert drafts[0]["by"] == drafter.id and drafts[0]["id"] != drafts[1]["id"]
    assert store.files[drafts[0]["key"]] == JPG  # 검사하느라 읽은 앞부분도 빠지지 않는다
    log = db_session.query(SecurityLog).order_by(SecurityLog.id.desc()).first()
    assert "문짝-수정.jpg" in json.dumps([log.message, getattr(log, "detail", None)], ensure_ascii=False, default=str)


@pytest.mark.parametrize("status", [asd.STATUS_IN_PROGRESS, asd.STATUS_RETURNED, asd.STATUS_TRANSFERRED])
def test_upload_keeps_other_open_statuses(client, store, status):
    _user_, oid = _started(client, f"asf_open_{status.lower()}")
    _force_status(oid, status)

    assert _upload(client, oid, ("a.png", PNG)).status_code == 200

    assert _cur(oid)["status"] == status and len(_drafts(oid)) == 1


@pytest.mark.parametrize("status", [asd.STATUS_CONFIRMED, asd.STATUS_CANCELLED])
def test_upload_refused_when_round_is_closed(client, store, status):
    _user_, oid = _started(client, f"asf_closed_{status.lower()}")
    _force_status(oid, status)

    res = _upload(client, oid, ("a.png", PNG))

    assert res.status_code == 409 and res.get_json()["code"] == "NO_OPEN_ROUND"
    assert store.calls == 0


def test_upload_and_drop_refused_for_other_teams(client, store):
    _drafter, oid = _started(client, "asf_draw2")
    assert _upload(client, oid, ("a.png", PNG)).status_code == 200
    draft = _drafts(oid)[0]
    _as(client, _user("asf_sales2", team="SALES"))

    assert _upload(client, oid, ("b.png", PNG)).status_code == 403
    assert _drop(client, oid, draft["id"]).status_code == 403

    assert [d["id"] for d in _drafts(oid)] == [draft["id"]] and store.calls == 1


@pytest.mark.parametrize("name, body, code", [
    ("도면.png", b"<html>hi</html>", "BAD_FILE_TYPE"),
    ("도면.pdf", PNG, "BAD_FILE_TYPE"),
    ("도면.png", PDF, "BAD_FILE_TYPE"),
    ("도면.exe", PNG, "BAD_FILE_TYPE"),
    ("도면.svg", b"<svg/>", "BAD_FILE_TYPE"),
    ("도면.png", b"", "EMPTY_FILE"),
])
def test_bad_file_refuses_the_whole_upload(client, store, name, body, code):
    _user_, oid = _started(client, "asf_draw3")

    res = _upload(client, oid, ("좋은것.png", PNG), (name, body))

    assert res.status_code == 400 and res.get_json()["code"] == code
    assert store.calls == 0 and _drafts(oid) == []


def test_file_size_and_count_limits(client, store, monkeypatch):
    _user_, oid = _started(client, "asf_draw4")
    monkeypatch.setattr(*patch_target("MAX_FILE_BYTES"), len(PNG))
    assert _upload(client, oid, ("a.png", PNG)).status_code == 200
    res = _upload(client, oid, ("b.png", PNG + b"x"))
    assert res.status_code == 413 and res.get_json()["code"] == "FILE_TOO_LARGE"
    monkeypatch.setattr(*patch_target("MAX_FILES_PER_UPLOAD"), 1)
    res = _upload(client, oid, ("c.png", PNG), ("d.png", PNG))
    assert res.status_code == 400 and res.get_json()["code"] == "TOO_MANY_FILES"
    assert _upload(client, oid).get_json()["code"] == "NO_FILE"
    assert [d["name"] for d in _drafts(oid)] == ["a.png"]


def test_renamed_image_is_stored_with_its_real_type(client, store):
    _user_, oid = _started(client, "asf_draw5")

    assert _upload(client, oid, ("카톡그림.jpg", PNG)).status_code == 200

    draft = _drafts(oid)[0]
    assert draft["name"] == "카톡그림.jpg" and draft["key"].endswith(".png")


# --------------------------------------------------------------------------
# 되돌리기 · 두 번 누름
# --------------------------------------------------------------------------

def test_partial_storage_failure_cleans_up_and_saves_nothing(client, store):
    _user_, oid = _started(client, "asf_draw6")
    store.fail_at = 2

    res = _upload(client, oid, ("a.png", PNG), ("b.png", PNG), ("c.png", PNG))

    assert res.status_code == 502 and res.get_json()["code"] == "UPLOAD_FAILED"
    assert store.files == {} and len(store.deleted) == 1 and store.calls == 2
    assert _drafts(oid) == []


def test_round_closed_while_uploading_cleans_up(client, store, monkeypatch):
    """저장소에 올리는 사이 차수가 닫히면 저장하지 않고 올린 파일도 치운다."""
    _user_, oid = _started(client, "asf_draw7")
    real = store.upload_file

    def _close_then_upload(file_obj, filename, folder="uploads"):
        _force_status(oid, asd.STATUS_CONFIRMED)
        return real(file_obj, filename, folder)

    monkeypatch.setattr(store, "upload_file", _close_then_upload)

    res = _upload(client, oid, ("a.png", PNG))

    assert res.status_code == 409 and store.files == {}


def test_same_request_twice_saves_once_and_other_content_conflicts(client, store):
    _user_, oid = _started(client, "asf_draw8")
    assert _upload(client, oid, ("a.png", PNG), key="asf-key-0001").status_code == 200
    kept = _drafts(oid)[0]["key"]

    assert _upload(client, oid, ("a.png", PNG), key="asf-key-0001").status_code == 200

    assert [d["key"] for d in _drafts(oid)] == [kept]
    assert list(store.files) == [kept]  # 두 번째에 올린 파일만 치웠다
    # 이름 · 크기가 같아도 내용이 다르면 다른 요청이다.
    res = _upload(client, oid, ("a.png", PNG[:-1] + b"X"), key="asf-key-0001")
    assert res.status_code >= 400 and list(store.files) == [kept]


# --------------------------------------------------------------------------
# 빼기 · key 보호
# --------------------------------------------------------------------------

def test_drop_removes_only_unsent_file(client, store):
    _user_, oid = _started(client, "asf_draw9")
    assert _upload(client, oid, ("a.png", PNG), ("b.pdf", PDF)).status_code == 200
    first, second = _drafts(oid)
    assert {first["key"], second["key"]} <= drawing_keys_in_use(_sd(oid))

    assert _drop(client, oid, first["id"]).status_code == 200

    assert [d["id"] for d in _drafts(oid)] == [second["id"]]
    assert store.deleted == [first["key"]]
    again = _drop(client, oid, first["id"])
    assert again.status_code == 404 and again.get_json()["code"] == "DRAFT_NOT_FOUND"
    assert _send(client, oid).status_code == 200
    assert _drop(client, oid, second["id"]).status_code == 404  # 보낸 파일은 뺄 수 없다
    assert second["key"] in store.files


def test_cancel_keeps_files_protected(client, store):
    _user_, oid = _started(client, "asf_draw10")
    assert _upload(client, oid, ("a.png", PNG)).status_code == 200
    key = _drafts(oid)[0]["key"]

    assert client.post(f"/api/orders/{oid}/drawing/as/cancel", json={}).status_code == 200

    assert key in store.files and key in drawing_keys_in_use(_sd(oid))


# --------------------------------------------------------------------------
# 보내기
# --------------------------------------------------------------------------

def test_send_refused_without_sheet_or_file(client, store):
    _user_, oid = _started(client, "asf_draw11")
    res = _send(client, oid)
    assert res.status_code == 400 and res.get_json()["code"] == "NOTHING_TO_SEND"


def test_send_uploaded_file_only(client, store):
    _user_, oid = _started(client, "asf_draw12")
    assert _upload(client, oid, ("문짝.pdf", PDF)).status_code == 200
    draft = _drafts(oid)[0]

    assert _send(client, oid).status_code == 200

    cur = _cur(oid)
    assert cur["status"] == asd.STATUS_TRANSFERRED and "drafts" not in cur
    assert [(f["name"], f["key"], f["upload_id"], "sheet_id" in f) for f in cur["files"]] == [
        ("문짝.pdf", draft["key"], draft["id"], False)]
    assert _sd(oid)["drawing_current_files"][0]["key"].endswith("orig.png")  # 원래 최종 도면은 그대로


def test_send_sheet_and_files_together_then_replace_same_name(client, store):
    drafter, oid = _started(client, "asf_draw13")
    _draw_sheet(client, oid)
    assert _upload(client, oid, ("문짝.jpg", JPG), ("옆면.pdf", PDF)).status_code == 200

    assert _send(client, oid).status_code == 200

    first = _cur(oid)["files"]
    assert first[0]["sheet_id"] == "s-2" and [f["name"] for f in first[1:]] == ["문짝.jpg", "옆면.pdf"]
    assert _send(client, oid).status_code == 400  # 두 번 눌러도 다시 나가지 않는다
    _as(client, _user("asf_admin13", role="ADMIN", team="CS"))
    assert client.post(f"/api/orders/{oid}/drawing/as/request-revision",
                       json={"reason": "문짝 높이"}).status_code == 200
    _as(client, drafter)

    assert _upload(client, oid, ("문짝.jpg", JPG)).status_code == 200
    assert _send(client, oid).status_code == 200

    cur = _cur(oid)
    assert [f["name"] for f in cur["files"][1:]] == ["문짝.jpg", "옆면.pdf"]
    assert cur["files"][0]["key"] == first[0]["key"] and cur["files"][2]["key"] == first[2]["key"]
    assert cur["files"][1]["key"] != first[1]["key"]
    last = cur["history"][-1]
    assert first[1]["key"] in [f["key"] for f in last["previous_files"]]
    assert [f["name"] for f in last["files"]] == ["문짝.jpg"]
    assert first[1]["key"] in drawing_keys_in_use(_sd(oid)) and first[1]["key"] in store.files


def test_merge_uploads_never_touches_sheets_or_each_other():
    files = [{"key": "k1", "name": "1.png", "sheet_id": "s-1"}, {"key": "k2", "name": "image.jpg", "upload_id": "u0"}]

    replaced = asd_drafts.merge_uploads(files, [{"key": "n1", "name": "1.png", "upload_id": "u1"},
                                         {"key": "n2", "name": "image.jpg", "upload_id": "u2"},
                                         {"key": "n3", "name": "image.jpg", "upload_id": "u3"}])

    assert [f["key"] for f in files] == ["k1", "n2", "n1", "n3"] and replaced == ["u0"]


# --------------------------------------------------------------------------
# 보내기 전에는 다른 화면에 나오지 않는다 · 카드
# --------------------------------------------------------------------------

def test_unsent_files_do_not_leak(client, store):
    _drafter, oid = _started(client, "asf_draw14")
    assert _upload(client, oid, ("비밀초안.png", PNG)).status_code == 200
    key, draft_id = _drafts(oid)[0]["key"], _drafts(oid)[0]["id"]
    _as(client, _user("asf_admin14", role="ADMIN", team="CS"))
    paths = [f"/api/orders/{oid}/structured", f"/api/orders/{oid}/drawing/as", f"/edit/{oid}"]
    for path in paths:
        res = client.get(path)
        text = res.get_data(as_text=True)
        assert res.status_code == 200, path
        assert "asd_" in text or path.startswith("/edit"), path  # 음성 대조: 차수는 실려 있다
        for secret in (key, draft_id, "비밀초안", json.dumps("비밀초안")[1:-1]):
            assert secret not in text, path
    _as(client, _user("asf_sales14", team="SALES"))
    card = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)
    assert "AS 도면 1차" in card  # 음성 대조: 카드는 보인다
    assert key not in card and "비밀초안" not in card and "data-dw-as-file-pick" not in card
    # 화면이 받은 값(올려 둔 파일이 빠진 값)으로 주문을 저장해도 올려 둔 파일은 남는다.
    saved = _sd(oid)
    shown = copy.deepcopy(asf.without_drafts(saved))
    assert "drafts" not in shown["as_drawing"]["rounds"][0]
    lock_server_owned_keys(saved, shown)
    assert [d["key"] for d in asd_drafts.round_drafts(asd.current_round(shown))] == [key]


def _card(client, oid):
    body = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)
    start = body.index('id="dw-as-card"')
    return body[start: body.index("</section>", start)]


def test_card_lists_what_will_be_sent(client, store):
    _user_, oid = _started(client, "asf_draw15")
    card = _card(client, oid)
    assert "도면 파일 올리기" in card and "dw-as-send" not in card and 'data-dw-as-act="transfer"' not in card
    assert "문 처짐 · 방문일 미정" in card and "도면팀 작업중" in card

    _draw_sheet(client, oid)
    assert _upload(client, oid, ("<b>문짝.jpg", JPG), ("옆면.pdf", PDF)).status_code == 200
    card = _card(client, oid)

    assert 'data-dw-as-send-count>3</span>장</div>' in card
    assert 'AS 도면 보내기 (<span data-dw-as-send-count>3</span>장)' in card and 'data-count="3"' in card
    assert card.count("ERP에서 그림") == 1 and card.count("data-dw-as-file-drop=") == 2
    assert card.count("<b>PDF</b>") == 1
    assert "&lt;b&gt;문짝.jpg" in card and "<b>문짝" not in card
    assert "보내기 전에는 다른 사람에게 보이지 않습니다." in card
    order = [card.index(t) for t in ("AS 도면 그리기", "도면 파일 올리기", "AS 도면 보내기", "AS 도면 그만두기")]
    assert order == sorted(order)

    assert _send(client, oid).status_code == 200
    card = _card(client, oid)
    assert "보냈어요 · 확인 기다림" in card and "주문 이미지 섹션 AS와 생산 탭에 나옵니다." in card
    assert "dw-as-send" not in card and 'data-dw-as-act="transfer"' not in card
    assert card.count('class="dw-as-files__pdf"') == 1
