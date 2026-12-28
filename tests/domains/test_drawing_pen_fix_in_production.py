"""생산 · 시공 단계에서 최종 도면을 펜으로 이어서 고쳐 공장에 보내기(2026-12-28 사장님 "고쳐").

A. 생산 · 시공 단계에서도 펜 화면이 열리고, 전에 쓴 기록이 그대로 온다.
B. 공장에 남길 메모가 없으면 400, 열린 공장 요청이 있으면 400 — 그림을 올리기 전에 거절한다.
C. 작업 중인 도면 · 시공 대기 주문은 409 로 되묻고(글까지), 알고 보내면 지나간다.
D. 보내면 그 장만 바뀐 최종 도면이 되고 막힘이 풀리며, 마법사 시트 · 2공장 · 펜 기록이 새 줄로 이어진다.
E. 화면 — 고치는 중인 줄에만 펜 · 마법사 단추가 서고, 그림이 아닌 도면에는 펜 단추가 없다.
"""
from __future__ import annotations

import io
import json
from itertools import count

import pytest
from PIL import Image

from foms.services.orders import final_pen_save
from foms.services.orders.final_pen_save import PEN_BASE_FIELD
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401 — quiet · team 은 픽스처
    CapturingStorage,
    key,
    login,
    make_order,
    manual_key,
    put_mark,
    quiet,
    sd_of,
    team,
)

MEMO = "우측 깊이를 600으로 바꿨습니다"
LINE = {"type": "pen", "points": [10, 10, 200, 10], "stroke": "#e11d1d", "strokeWidth": 3}


class NumberedStorage(CapturingStorage):
    """올릴 때마다 key 가 겹치지 않는 가짜 저장소."""

    def __init__(self) -> None:
        super().__init__()
        self._seq = count(1)

    def upload_file(self, file_obj, filename, folder):
        new_key = f"{folder}/{next(self._seq)}_{filename}"
        self.store[new_key] = file_obj.read()
        return {"success": True, "key": new_key}


@pytest.fixture
def storage(monkeypatch):
    monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", "1")
    fake = NumberedStorage()
    monkeypatch.setattr(final_pen_save, "get_storage", lambda: fake)
    return fake


def _png(fill=(255, 255, 255, 255)) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", (40, 30), fill).save(out, "PNG")
    return out.getvalue()


def _put(client, oid: int, sheet_key: str, extra: dict):
    body = {"key": sheet_key, "seen_key": sheet_key, "objects": [LINE], "base_w": 1478, "base_h": 1035, **extra}
    data = {"payload": (io.BytesIO(json.dumps(body).encode("utf-8")), "payload.json"),
            "ink": (io.BytesIO(_png((225, 29, 29, 90))), "ink.png")}
    return client.put(f"/api/orders/{oid}/final-pen", data=data, content_type="multipart/form-data")


def _row(oid: int, sheet_key: str) -> dict:
    return next(f for f in sd_of(oid)["drawing_current_files"] if f["key"] == sheet_key)


def _order(storage, *, stage="PRODUCTION", extra=None, n=2, manual=()) -> int:
    oid = make_order(n, stage=stage, extra=extra, manual=manual)
    for f in sd_of(oid)["drawing_current_files"]:
        storage.store[f["key"]] = _png()
    return oid


def _start(client, oid: int, sheet_id: str) -> None:
    resp = client.post(f"/api/orders/{oid}/drawing/fix/start", json={"targets": [{"sheet_id": sheet_id}]})
    assert resp.status_code == 200, resp.get_json()


def _fix(client, oid: int, sheet_key: str, **extra):
    return _put(client, oid, sheet_key, {"note": MEMO, **extra})


def _fixing(oid: int) -> dict:
    return (sd_of(oid).get("drawing_fix") or {}).get("fixing") or {}


@pytest.mark.parametrize("stage", ["PRODUCTION", "CONSTRUCTION"])
def test_pen_opens_after_handover(client, quiet, team, storage, stage):
    oid = _order(storage, stage=stage)
    login(client, team.drawer)
    data = client.get(f"/api/orders/{oid}/final-pen").get_json()["data"]
    assert [s["key"] for s in data["sheets"]] == [key(oid, "s0"), key(oid, "s1")] and data["blocked"] == ""


def test_memo_is_required_before_anything_is_uploaded(client, quiet, team, storage):
    oid = _order(storage)
    login(client, team.drawer)
    before = set(storage.store)
    for note in (None, "", "   ", 3):
        resp = _put(client, oid, key(oid, "s0"), {"note": note})
        assert resp.status_code == 400 and resp.get_json()["data"]["code"] == "NOTE_REQUIRED"
        assert resp.get_json()["error"] == "공장에 남길 메모를 적어 주세요."
    assert set(storage.store) == before


def test_open_factory_request_is_told_before_opening(client, quiet, team, storage):
    from foms.services.orders.drawing_fix_requests import add_request

    asked = json.loads(json.dumps(sd_of(_order(storage))))
    add_request(asked, [(1, asked["drawing_current_files"][0])], rid="r1", note="경첩 자리가 달라요", photos=[], user_id=1, by_name="김재단", at="2026-12-28T01:00:00Z")
    oid = _order(storage, extra={"drawing_fix": asked["drawing_fix"]})
    login(client, team.drawer)
    assert "공장 수정 요청을" in client.get(f"/api/orders/{oid}/final-pen").get_json()["data"]["blocked"]
    before = set(storage.store)
    resp = _fix(client, oid, key(oid, "s0"))
    assert resp.status_code == 400 and resp.get_json()["data"]["code"] == "FACTORY_REQUEST_OPEN"
    assert set(storage.store) == before


def test_fixed_drawing_goes_straight_to_factory_and_keeps_identity(client, quiet, team, storage):
    oid = _order(storage, extra={"drawing_factory": {"sheets": {"s0": 2}, "files": {}}})
    original, other = key(oid, "s0"), key(oid, "s1")
    login(client, team.drawer)
    _start(client, oid, "s0")
    assert _fixing(oid)

    resp = _fix(client, oid, original)

    assert resp.status_code == 200, resp.get_json()
    new_key = resp.get_json()["data"]["current_key"]
    sd = sd_of(oid)
    assert [f["key"] for f in sd["drawing_current_files"]] == [new_key, other]
    assert _row(oid, new_key)["sheet_id"] == "s0" and _row(oid, new_key)[PEN_BASE_FIELD] == original
    assert sd["drawing_status"] == "CONFIRMED" and sd["workflow"]["stage"] == "PRODUCTION"
    assert not _fixing(oid)
    sent = [h for h in sd["drawing_transfer_history"] if h["action"] == "TRANSFER"][-1]
    assert (sent["note"], sent["hotfix"], sent["changed"]) == (MEMO, True, {"replaced": [1], "added": [], "removed": []})
    assert [f.get("sheet_id") for f in sent["files"]] == ["s0"]   # 공장 '바뀜' 표시가 그 장 카드에만 붙는다
    # 2공장 지정은 시트 줄 하나로만 남는다. 파일 줄까지 남으면 1공장으로 옮겨도 2공장으로 되돌아간다
    assert sd["drawing_factory"]["sheets"] == {"s0": 2} and not sd["drawing_factory"].get("files")
    note = client.get(f"/api/orders/{oid}/final-pen?key={new_key}").get_json()["data"]["note"]
    assert note["objects"] == [LINE]

    _start(client, oid, "s0")   # 한 번 더 고쳐도 처음 원본 위에 얹는다
    again = _fix(client, oid, new_key).get_json()["data"]["current_key"]
    assert _row(oid, again)[PEN_BASE_FIELD] == original and _row(oid, again)["sheet_id"] == "s0"


def test_sending_one_drawing_keeps_pen_notes_of_the_others(client, quiet, team, storage):
    """도면 1 을 펜으로 고쳐 보낸 뒤 도면 2 를 보내도, 도면 1 의 손글씨를 다시 지울 수 있어야 한다."""
    oid = _order(storage)
    original = key(oid, "s0")
    login(client, team.drawer)
    _start(client, oid, "s0")
    first = _fix(client, oid, original).get_json()["data"]["current_key"]
    before = _row(oid, first)

    _start(client, oid, "s1")
    assert _fix(client, oid, key(oid, "s1")).status_code == 200

    after = _row(oid, first)
    assert after["pen_base_key"] == before["pen_base_key"] == original
    assert after["pen_note_key"] == before["pen_note_key"]
    note = client.get(f"/api/orders/{oid}/final-pen?key={first}").get_json()["data"]["note"]
    assert note["objects"] == [LINE]


def test_customer_confirm_keeps_pen_notes():
    """고객컨펌 완료가 최종 도면 목록을 다시 적을 때도 펜 기록 표시를 남긴다."""
    from foms.services.drawing_confirm_cleanup import finalize_drawing_files_on_confirm

    row = {"key": "orders/1/drawing/a_final_pen.png", "filename": "a.png", "sheet_id": "s0",
           "pen_base_key": "orders/1/drawing/a.png", "pen_note_key": "orders/1/drawing/a_final_pen.json"}
    sd = {"drawing_current_files": [row, {"key": "orders/1/drawing/b.png", "filename": "b.png"}]}
    files, _deleted = finalize_drawing_files_on_confirm(None, 0, sd)
    for rows in (files, sd["drawing_current_files"]):
        assert (rows[0]["pen_base_key"], rows[0]["pen_note_key"]) == (row["pen_base_key"], row["pen_note_key"])
        assert "pen_base_key" not in rows[1] and "pen_note_key" not in rows[1]


def test_pdf_drawing_is_not_fixed_by_pen(client, quiet, team, storage):
    oid = _order(storage, manual=(0,))
    login(client, team.drawer)
    assert _fix(client, oid, manual_key(oid, "up0")).get_json()["data"]["code"] == "NOT_AN_IMAGE"   # PDF 는 펜으로 못 고친다


def test_working_drawing_is_asked_once_with_words(client, quiet, team, storage):
    oid = _order(storage)
    original = key(oid, "s0")
    put_mark(oid, original, "cut", "NEED", sheet_id="s0")
    login(client, team.drawer)
    before = set(storage.store)

    resp = _fix(client, oid, original)

    data = resp.get_json()["data"]
    assert resp.status_code == 409 and data["code"] == "WORKED_DRAWING"
    assert "도면 1" in data["warnings"][0]["text"] and set(storage.store) == before   # 올린 그림은 지운다
    assert _fix(client, oid, original, ack_worked=[data["warnings"][0]["ident"]]).status_code == 200


def test_order_waiting_for_construction_is_asked(client, quiet, team, storage):
    oid = _order(storage, stage="CONSTRUCTION")
    login(client, team.drawer)
    resp = _fix(client, oid, key(oid, "s0"))
    assert resp.status_code == 409 and resp.get_json()["data"]["code"] == "ORDER_MADE" and resp.get_json()["data"]["warnings"]
    assert _fix(client, oid, key(oid, "s0"), ack_order_made=True).status_code == 200


def test_buttons_stand_only_on_drawings_being_fixed(client, quiet, team, storage):
    oid = _order(storage)
    login(client, team.drawer)
    page = f"/erp/drawing-workbench/{oid}"
    before = client.get(page).get_data(as_text=True)
    assert "펜으로 이어서 고치기" not in before and "data-dw-final-pen " not in before
    _start(client, oid, "s1")
    after = client.get(page).get_data(as_text=True)
    assert after.count("펜으로 이어서 고치기</button>") == 1 and f'data-pen-key="{key(oid, "s1")}"' in after
    assert "/wizard?sheet=s1" in after and 'data-save-text="저장하고 공장에 보내기"' in after


def test_switch_off_leaves_the_wizard_way(client, quiet, team, storage, monkeypatch):
    monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", "0")
    oid = _order(storage)
    login(client, team.drawer)
    _start(client, oid, "s0")
    html = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)
    assert "마법사에서 고치기" in html and "펜으로 이어서 고치기" not in html
